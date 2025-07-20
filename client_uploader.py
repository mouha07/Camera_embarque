#!/usr/bin/env python3
"""
📱 Client Raspberry Pi pour upload vidéos vers serveur
Fonctionnalités : Upload, queue locale, retry automatique
"""

import os
import json
import time
import sqlite3
import hashlib
import requests
from datetime import datetime
from pathlib import Path
from threading import Thread, Lock
import cv2

class VideoUploader:
    """Client d'upload vidéo pour Raspberry Pi"""
    
    def __init__(self, server_url, agent_id, config_file="client_config.json"):
        self.server_url = server_url.rstrip('/')
        self.agent_id = agent_id
        self.config = self.load_config(config_file)
        
        # Base de données locale pour queue
        self.local_db_path = self.config.get('local_db', 'local_videos.db')
        self.upload_lock = Lock()
        
        # Statistiques
        self.stats = {
            'total_uploads': 0,
            'successful_uploads': 0,
            'failed_uploads': 0,
            'retry_count': 0
        }
        
        self.init_local_database()
        
        print(f"📱 Client uploader initialisé")
        print(f"🖥️ Serveur: {self.server_url}")
        print(f"🏷️ Agent ID: {self.agent_id}")
    
    def load_config(self, config_file):
        """Charger la configuration du client"""
        default_config = {
            "local_db": "local_videos.db",
            "max_retries": 3,
            "retry_delay": 30,
            "upload_timeout": 300,
            "chunk_size": 1024 * 1024,
            "auto_retry": True,
            "delete_after_upload": False
        }
        
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    user_config = json.load(f)
                default_config.update(user_config)
            except Exception as e:
                print(f"⚠️ Erreur chargement config: {e}")
        
        return default_config
    
    def init_local_database(self):
        """Initialiser la base de données locale"""
        try:
            conn = sqlite3.connect(self.local_db_path)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS upload_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    video_path TEXT NOT NULL,
                    original_filename TEXT,
                    file_size INTEGER,
                    duration INTEGER,
                    resolution TEXT,
                    fps INTEGER,
                    status TEXT DEFAULT 'pending',
                    retry_count INTEGER DEFAULT 0,
                    error_message TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    uploaded_at TIMESTAMP,
                    server_video_id INTEGER
                )
            """)
            conn.commit()
            conn.close()
            print(f"✅ Base locale initialisée: {self.local_db_path}")
        except Exception as e:
            print(f"❌ Erreur init base locale: {e}")
    
    def get_video_metadata(self, video_path):
        """Extraire les métadonnées d'une vidéo"""
        try:
            cap = cv2.VideoCapture(str(video_path))
            
            if not cap.isOpened():
                return None
            
            # Obtenir les propriétés
            fps = cap.get(cv2.CAP_PROP_FPS)
            frame_count = cap.get(cv2.CAP_PROP_FRAME_COUNT)
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            
            duration = int(frame_count / fps) if fps > 0 else 0
            resolution = f"{width}x{height}"
            
            cap.release()
            
            return {
                'duration': duration,
                'resolution': resolution,
                'fps': int(fps),
                'width': width,
                'height': height
            }
            
        except Exception as e:
            print(f"⚠️ Erreur extraction métadonnées {video_path}: {e}")
            return None
    
    def add_to_queue(self, video_path):
        """Ajouter une vidéo à la queue d'upload"""
        try:
            video_path = Path(video_path)
            
            if not video_path.exists():
                return False, "Fichier vidéo non trouvé"
            
            # Obtenir infos fichier
            file_size = video_path.stat().st_size
            metadata = self.get_video_metadata(video_path)
            
            # Insérer dans la queue
            conn = sqlite3.connect(self.local_db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO upload_queue 
                (video_path, original_filename, file_size, duration, resolution, fps, status)
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """, (
                str(video_path),
                video_path.name,
                file_size,
                metadata.get('duration', 0) if metadata else 0,
                metadata.get('resolution') if metadata else None,
                metadata.get('fps', 15) if metadata else 15
            ))
            
            queue_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            print(f"✅ Vidéo ajoutée à la queue: {video_path.name} (ID: {queue_id})")
            return True, f"Ajouté à la queue avec ID {queue_id}"
            
        except Exception as e:
            print(f"❌ Erreur ajout queue: {e}")
            return False, str(e)
    
    def upload_video(self, video_path, metadata=None):
        """Upload une vidéo vers le serveur"""
        try:
            video_path = Path(video_path)
            
            if not video_path.exists():
                return False, "Fichier non trouvé"
            
            # Préparer les données
            files = {
                'video': (video_path.name, open(video_path, 'rb'), 'video/mp4')
            }
            
            data = {
                'agent_id': self.agent_id,
                'agent_name': f'Raspberry Pi {self.agent_id}'
            }
            
            # Ajouter métadonnées si disponibles
            if metadata:
                data.update({
                    'duration': metadata.get('duration', 0),
                    'resolution': metadata.get('resolution'),
                    'fps': metadata.get('fps', 15)
                })
            
            print(f"🚀 Upload en cours: {video_path.name}")
            
            # Envoyer la requête
            response = requests.post(
                f"{self.server_url}/api/upload",
                files=files,
                data=data,
                timeout=self.config['upload_timeout']
            )
            
            files['video'][1].close()  # Fermer le fichier
            
            if response.status_code == 200:
                result = response.json()
                if result.get('success'):
                    print(f"✅ Upload réussi: {video_path.name} (ID serveur: {result.get('video_id')})")
                    return True, result
                else:
                    return False, result.get('error', 'Erreur inconnue')
            else:
                error_msg = f"Erreur HTTP {response.status_code}"
                try:
                    error_detail = response.json().get('error', '')
                    if error_detail:
                        error_msg += f": {error_detail}"
                except:
                    pass
                
                return False, error_msg
                
        except requests.exceptions.Timeout:
            return False, "Timeout de connexion"
        except requests.exceptions.ConnectionError:
            return False, "Erreur de connexion au serveur"
        except Exception as e:
            return False, f"Erreur upload: {str(e)}"
    
    def process_queue(self):
        """Traiter la queue d'upload"""
        with self.upload_lock:
            try:
                conn = sqlite3.connect(self.local_db_path)
                conn.row_factory = sqlite3.Row
                cursor = conn.cursor()
                
                # Récupérer les vidéos en attente
                cursor.execute("""
                    SELECT * FROM upload_queue 
                    WHERE status IN ('pending', 'error') 
                    AND retry_count < ?
                    ORDER BY created_at ASC
                    LIMIT 5
                """, (self.config['max_retries'],))
                
                pending_videos = cursor.fetchall()
                conn.close()
                
                if not pending_videos:
                    return True, "Queue vide"
                
                print(f"📦 Traitement de {len(pending_videos)} vidéo(s) en attente")
                
                for video in pending_videos:
                    self.process_single_video(dict(video))
                
                return True, f"Traité {len(pending_videos)} vidéo(s)"
                
            except Exception as e:
                print(f"❌ Erreur traitement queue: {e}")
                return False, str(e)
    
    def process_single_video(self, video_record):
        """Traiter une vidéo individuelle"""
        try:
            video_id = video_record['id']
            video_path = Path(video_record['video_path'])
            
            if not video_path.exists():
                self.update_queue_status(video_id, 'error', 'Fichier non trouvé')
                return
            
            # Préparer métadonnées
            metadata = {
                'duration': video_record['duration'],
                'resolution': video_record['resolution'],
                'fps': video_record['fps']
            }
            
            # Tenter l'upload
            success, result = self.upload_video(video_path, metadata)
            
            if success:
                # Upload réussi
                server_video_id = result.get('video_id')
                self.update_queue_status(
                    video_id, 'uploaded', None, 
                    server_video_id=server_video_id,
                    uploaded_at=datetime.now()
                )
                
                self.stats['successful_uploads'] += 1
                
                # Supprimer le fichier si configuré
                if self.config.get('delete_after_upload', False):
                    try:
                        video_path.unlink()
                        print(f"🗑️ Fichier local supprimé: {video_path.name}")
                    except Exception as e:
                        print(f"⚠️ Erreur suppression {video_path.name}: {e}")
            
            else:
                # Upload échoué
                retry_count = video_record['retry_count'] + 1
                self.update_queue_status(video_id, 'error', result, retry_count=retry_count)
                self.stats['failed_uploads'] += 1
                
                if retry_count < self.config['max_retries']:
                    print(f"🔄 Retry {retry_count}/{self.config['max_retries']} pour {video_path.name}")
                else:
                    print(f"❌ Abandon après {retry_count} tentatives: {video_path.name}")
            
            self.stats['total_uploads'] += 1
            
        except Exception as e:
            print(f"❌ Erreur traitement vidéo {video_record.get('id')}: {e}")
            self.update_queue_status(video_record['id'], 'error', str(e))
    
    def update_queue_status(self, video_id, status, error_message=None, 
                          retry_count=None, server_video_id=None, uploaded_at=None):
        """Mettre à jour le statut d'une vidéo dans la queue"""
        try:
            conn = sqlite3.connect(self.local_db_path)
            cursor = conn.cursor()
            
            update_parts = ["status = ?"]
            params = [status]
            
            if error_message is not None:
                update_parts.append("error_message = ?")
                params.append(error_message)
            
            if retry_count is not None:
                update_parts.append("retry_count = ?")
                params.append(retry_count)
            
            if server_video_id is not None:
                update_parts.append("server_video_id = ?")
                params.append(server_video_id)
            
            if uploaded_at is not None:
                update_parts.append("uploaded_at = ?")
                params.append(uploaded_at)
            
            params.append(video_id)
            
            query = f"UPDATE upload_queue SET {', '.join(update_parts)} WHERE id = ?"
            cursor.execute(query, params)
            
            conn.commit()
            conn.close()
            
        except Exception as e:
            print(f"❌ Erreur update statut queue: {e}")
    
    def get_queue_status(self):
        """Obtenir le statut de la queue"""
        try:
            conn = sqlite3.connect(self.local_db_path)
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT 
                    status,
                    COUNT(*) as count,
                    SUM(file_size) as total_size
                FROM upload_queue 
                GROUP BY status
            """)
            
            status_counts = {}
            total_size_by_status = {}
            
            for row in cursor.fetchall():
                status, count, total_size = row
                status_counts[status] = count
                total_size_by_status[status] = total_size or 0
            
            conn.close()
            
            return {
                'status_counts': status_counts,
                'total_size_by_status': total_size_by_status,
                'upload_stats': self.stats
            }
            
        except Exception as e:
            print(f"❌ Erreur statut queue: {e}")
            return {}
    
    def get_local_videos(self, status=None, limit=20):
        """Lister les vidéos stockées localement"""
        try:
            conn = sqlite3.connect(self.local_db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            query = "SELECT * FROM upload_queue WHERE 1=1"
            params = []
            
            if status:
                query += " AND status = ?"
                params.append(status)
            
            query += " ORDER BY created_at DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            videos = [dict(row) for row in cursor.fetchall()]
            
            conn.close()
            return videos
            
        except Exception as e:
            print(f"❌ Erreur liste vidéos locales: {e}")
            return []
    
    def retry_failed_uploads(self):
        """Relancer les uploads échoués"""
        try:
            conn = sqlite3.connect(self.local_db_path)
            cursor = conn.cursor()
            
            # Remettre les erreurs en pending si retry possible
            cursor.execute("""
                UPDATE upload_queue 
                SET status = 'pending', error_message = NULL
                WHERE status = 'error' 
                AND retry_count < ?
            """, (self.config['max_retries'],))
            
            updated_count = cursor.rowcount
            conn.commit()
            conn.close()
            
            if updated_count > 0:
                print(f"🔄 {updated_count} upload(s) remis en queue")
                return self.process_queue()
            else:
                return True, "Aucun upload à relancer"
                
        except Exception as e:
            print(f"❌ Erreur retry uploads: {e}")
            return False, str(e)
    
    def start_auto_upload_service(self, interval=60):
        """Démarrer le service d'upload automatique"""
        def upload_worker():
            print(f"🔄 Service d'upload automatique démarré (intervalle: {interval}s)")
            
            while True:
                try:
                    if self.config.get('auto_retry', True):
                        self.process_queue()
                    time.sleep(interval)
                    
                except KeyboardInterrupt:
                    print("🛑 Arrêt service upload automatique")
                    break
                except Exception as e:
                    print(f"❌ Erreur service upload: {e}")
                    time.sleep(interval)
        
        # Démarrer en thread
        upload_thread = Thread(target=upload_worker, daemon=True)
        upload_thread.start()
        
        return upload_thread

def main():
    """Fonction principale pour test"""
    
    # Configuration par défaut
    SERVER_URL = "http://localhost:5001"
    AGENT_ID = "pi_camera_01"
    
    # Créer le client
    uploader = VideoUploader(SERVER_URL, AGENT_ID)
    
    print("🎥 Client Upload Raspberry Pi 3 - Mode Test")
    print("=" * 50)
    
    while True:
        print("\n🎮 Actions disponibles:")
        print("1. Ajouter vidéo à la queue")
        print("2. Traiter la queue")
        print("3. Statut de la queue") 
        print("4. Lister vidéos locales")
        print("5. Retry uploads échoués")
        print("6. Démarrer service auto")
        print("0. Quitter")
        
        choice = input("\n👉 Votre choix: ").strip()
        
        if choice == "1":
            video_path = input("📁 Chemin vers la vidéo: ").strip()
            success, message = uploader.add_to_queue(video_path)
            print(f"{'✅' if success else '❌'} {message}")
        
        elif choice == "2":
            print("🚀 Traitement de la queue...")
            success, message = uploader.process_queue()
            print(f"{'✅' if success else '❌'} {message}")
        
        elif choice == "3":
            status = uploader.get_queue_status()
            print("📊 Statut de la queue:")
            print(json.dumps(status, indent=2, default=str))
        
        elif choice == "4":
            videos = uploader.get_local_videos()
            print(f"📁 {len(videos)} vidéo(s) locale(s):")
            for video in videos[:5]:
                print(f"  • {video['original_filename']} - {video['status']}")
        
        elif choice == "5":
            success, message = uploader.retry_failed_uploads()
            print(f"{'✅' if success else '❌'} {message}")
        
        elif choice == "6":
            print("🔄 Démarrage du service automatique...")
            uploader.start_auto_upload_service(30)
            print("Service démarré. Appuyez sur Ctrl+C pour arrêter.")
            try:
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                print("\n🛑 Service arrêté")
        
        elif choice == "0":
            print("👋 Au revoir!")
            break
        
        else:
            print("❌ Choix invalide")

if __name__ == '__main__':
    main()
