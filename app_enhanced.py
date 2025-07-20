#!/usr/bin/env python3
"""
🎥 Application caméra Raspberry Pi 3 avec upload automatique
Fonctionnalités : Enregistrement + Streaming + Upload vers serveur
"""

import os
import json
import time
import threading
from datetime import datetime
from pathlib import Path
from flask import Flask, render_template, Response, jsonify, request, send_file
import cv2

# Import du client uploader
try:
    from client_uploader import VideoUploader
    UPLOADER_AVAILABLE = True
except ImportError:
    print("⚠️ Module client_uploader non disponible - Upload désactivé")
    UPLOADER_AVAILABLE = False

# Configuration
VIDEO_DIR = "videos"
STREAM_QUALITY = (640, 480)  # Résolution optimisée pour Pi 3
RECORD_QUALITY = (1280, 720)  # 720p pour enregistrement

# Configuration upload (modifiable via config.json)
UPLOAD_CONFIG = {
    "enabled": False,
    "server_url": "http://localhost:5001",
    "agent_id": "pi_camera_01",
    "auto_upload": True,
    "delete_after_upload": False
}

# Charger config si elle existe
if os.path.exists("config.json"):
    try:
        with open("config.json", 'r') as f:
            user_config = json.load(f)
            UPLOAD_CONFIG.update(user_config.get('upload', {}))
    except Exception as e:
        print(f"⚠️ Erreur chargement config: {e}")

# Créer le dossier vidéos s'il n'existe pas
os.makedirs(VIDEO_DIR, exist_ok=True)

app = Flask(__name__)

class EnhancedCamera:
    """Caméra améliorée avec support upload"""
    
    def __init__(self):
        self.camera = None
        self.recording = False
        self.video_writer = None
        self.current_filename = None
        self.lock = threading.Lock()
        
        # Initialiser l'uploader si disponible et activé
        self.uploader = None
        if UPLOADER_AVAILABLE and UPLOAD_CONFIG.get('enabled', False):
            try:
                self.uploader = VideoUploader(
                    UPLOAD_CONFIG['server_url'],
                    UPLOAD_CONFIG['agent_id']
                )
                
                # Démarrer service auto si configuré
                if UPLOAD_CONFIG.get('auto_upload', True):
                    self.uploader.start_auto_upload_service(60)
                    print("✅ Service d'upload automatique démarré")
                    
            except Exception as e:
                print(f"⚠️ Erreur initialisation uploader: {e}")
                self.uploader = None
        
    def init_camera(self):
        """Initialiser la caméra"""
        try:
            # Essayer d'utiliser la caméra CSI (index 0)
            self.camera = cv2.VideoCapture(0)
            if not self.camera.isOpened():
                raise Exception("Impossible d'ouvrir la caméra")
            
            # Configuration de la caméra pour le streaming
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, STREAM_QUALITY[0])
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, STREAM_QUALITY[1])
            self.camera.set(cv2.CAP_PROP_FPS, 15)  # FPS réduit pour Pi 3
            
            return True
        except Exception as e:
            print(f"Erreur initialisation caméra: {e}")
            return False
    
    def start_recording(self):
        """Démarrer l'enregistrement vidéo"""
        with self.lock:
            if self.recording:
                return False, "Enregistrement déjà en cours"
            
            if not self.camera or not self.camera.isOpened():
                if not self.init_camera():
                    return False, "Impossible d'initialiser la caméra"
            
            # Créer le nom de fichier avec timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.current_filename = os.path.join(VIDEO_DIR, f"video_{timestamp}.mp4")
            
            # Configurer l'encodeur vidéo
            fourcc = cv2.VideoWriter_fourcc(*'mp4v')
            
            # Changer temporairement la résolution pour l'enregistrement
            self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, RECORD_QUALITY[0])
            self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, RECORD_QUALITY[1])
            
            self.video_writer = cv2.VideoWriter(
                self.current_filename, 
                fourcc, 
                15.0,  # FPS
                RECORD_QUALITY
            )
            
            if not self.video_writer.isOpened():
                return False, "Impossible de créer le fichier vidéo"
            
            self.recording = True
            
            # Démarrer l'enregistrement en thread séparé
            threading.Thread(target=self._record_loop, daemon=True).start()
            
            return True, f"Enregistrement démarré: {os.path.basename(self.current_filename)}"
    
    def stop_recording(self):
        """Arrêter l'enregistrement vidéo"""
        with self.lock:
            if not self.recording:
                return False, "Aucun enregistrement en cours"
            
            self.recording = False
            
            # Attendre un peu pour que le thread se termine
            time.sleep(0.5)
            
            if self.video_writer:
                self.video_writer.release()
                self.video_writer = None
            
            # Remettre la résolution de streaming
            if self.camera and self.camera.isOpened():
                self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, STREAM_QUALITY[0])
                self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, STREAM_QUALITY[1])
            
            filename = os.path.basename(self.current_filename) if self.current_filename else "fichier"
            
            # Ajouter à la queue d'upload si l'uploader est disponible
            if self.uploader and self.current_filename and os.path.exists(self.current_filename):
                try:
                    success, message = self.uploader.add_to_queue(self.current_filename)
                    if success:
                        print(f"📤 Vidéo ajoutée à la queue d'upload: {filename}")
                    else:
                        print(f"⚠️ Erreur ajout upload queue: {message}")
                except Exception as e:
                    print(f"⚠️ Erreur upload queue: {e}")
            
            return True, f"Enregistrement arrêté: {filename}"
    
    def _record_loop(self):
        """Boucle d'enregistrement (thread séparé)"""
        while self.recording and self.camera and self.camera.isOpened():
            ret, frame = self.camera.read()
            if ret and self.video_writer:
                self.video_writer.write(frame)
            time.sleep(1/15)  # Limiter à 15 FPS
    
    def get_frame(self):
        """Obtenir une frame pour le streaming"""
        if not self.camera or not self.camera.isOpened():
            if not self.init_camera():
                return None
        
        ret, frame = self.camera.read()
        if ret:
            # Encoder en JPEG pour le streaming
            _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            return buffer.tobytes()
        return None
    
    def get_upload_status(self):
        """Obtenir le statut des uploads"""
        if not self.uploader:
            return {
                'enabled': False,
                'message': 'Upload non configuré'
            }
        
        try:
            status = self.uploader.get_queue_status()
            return {
                'enabled': True,
                'server_url': UPLOAD_CONFIG['server_url'],
                'agent_id': UPLOAD_CONFIG['agent_id'],
                'queue_status': status
            }
        except Exception as e:
            return {
                'enabled': True,
                'error': str(e)
            }
    
    def cleanup(self):
        """Nettoyer les ressources"""
        self.stop_recording()
        if self.camera:
            self.camera.release()

# Instance globale de la caméra
camera = EnhancedCamera()

def generate_stream():
    """Générateur pour le flux vidéo"""
    while True:
        frame = camera.get_frame()
        if frame:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        time.sleep(1/15)  # Limiter à 15 FPS

@app.route('/')
def index():
    """Page d'accueil"""
    return render_template('index_enhanced.html')

@app.route('/start', methods=['POST'])
def start_recording():
    """API: Démarrer l'enregistrement"""
    success, message = camera.start_recording()
    return jsonify({
        'success': success,
        'message': message,
        'recording': camera.recording
    })

@app.route('/stop', methods=['POST'])
def stop_recording():
    """API: Arrêter l'enregistrement"""
    success, message = camera.stop_recording()
    return jsonify({
        'success': success,
        'message': message,
        'recording': camera.recording
    })

@app.route('/status')
def get_status():
    """API: Obtenir le statut complet"""
    upload_status = camera.get_upload_status()
    
    return jsonify({
        'recording': camera.recording,
        'current_file': os.path.basename(camera.current_filename) if camera.current_filename else None,
        'upload': upload_status
    })

@app.route('/stream')
def video_stream():
    """Flux vidéo en streaming"""
    return Response(generate_stream(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/videos')
def list_videos():
    """API: Lister les vidéos locales"""
    try:
        videos = []
        for filename in os.listdir(VIDEO_DIR):
            if filename.endswith('.mp4'):
                filepath = os.path.join(VIDEO_DIR, filename)
                size = os.path.getsize(filepath)
                mtime = os.path.getmtime(filepath)
                videos.append({
                    'filename': filename,
                    'size': f"{size / (1024*1024):.1f} MB",
                    'date': datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                })
        
        # Trier par date de création (plus récent en premier)
        videos.sort(key=lambda x: x['date'], reverse=True)
        
        return jsonify({
            'success': True,
            'videos': videos
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/upload/queue')
def get_upload_queue():
    """API: Obtenir le statut de la queue d'upload"""
    if not camera.uploader:
        return jsonify({
            'success': False,
            'error': 'Upload non configuré'
        })
    
    try:
        local_videos = camera.uploader.get_local_videos(limit=20)
        queue_status = camera.uploader.get_queue_status()
        
        return jsonify({
            'success': True,
            'local_videos': local_videos,
            'queue_status': queue_status
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/upload/retry', methods=['POST'])
def retry_uploads():
    """API: Relancer les uploads échoués"""
    if not camera.uploader:
        return jsonify({
            'success': False,
            'error': 'Upload non configuré'
        })
    
    try:
        success, message = camera.uploader.retry_failed_uploads()
        return jsonify({
            'success': success,
            'message': message
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

@app.route('/download/<filename>')
def download_video(filename):
    """Télécharger une vidéo locale"""
    try:
        filepath = os.path.join(VIDEO_DIR, filename)
        if os.path.exists(filepath) and filename.endswith('.mp4'):
            return send_file(filepath, as_attachment=True)
        else:
            return "Fichier non trouvé", 404
    except Exception as e:
        return f"Erreur: {str(e)}", 500

@app.route('/delete/<filename>', methods=['POST'])
def delete_video(filename):
    """Supprimer une vidéo locale"""
    try:
        filepath = os.path.join(VIDEO_DIR, filename)
        if os.path.exists(filepath) and filename.endswith('.mp4'):
            os.remove(filepath)
            return jsonify({
                'success': True,
                'message': f'Vidéo {filename} supprimée'
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Fichier non trouvé'
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        })

if __name__ == '__main__':
    try:
        print("🎥 Démarrage de l'application caméra Raspberry Pi 3 (Enhanced)")
        print(f"📁 Dossier vidéos: {os.path.abspath(VIDEO_DIR)}")
        print("🌐 Interface web: http://localhost:5000")
        print("🌐 Streaming: http://localhost:5000/stream")
        
        if UPLOAD_CONFIG.get('enabled', False):
            print(f"📤 Upload activé vers: {UPLOAD_CONFIG['server_url']}")
            print(f"🏷️ Agent ID: {UPLOAD_CONFIG['agent_id']}")
        else:
            print("📤 Upload désactivé")
        
        print("📱 Pour accès réseau local, utilisez: python app_enhanced.py --host 0.0.0.0")
        
        # Démarrer le serveur Flask
        import sys
        if '--host' in sys.argv:
            host_index = sys.argv.index('--host')
            host = sys.argv[host_index + 1] if host_index + 1 < len(sys.argv) else '0.0.0.0'
        else:
            host = '127.0.0.1'
        
        app.run(host=host, port=5000, debug=False, threaded=True)
        
    except KeyboardInterrupt:
        print("\n🛑 Arrêt de l'application...")
    finally:
        camera.cleanup()
        print("✅ Nettoyage terminé")
