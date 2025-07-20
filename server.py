#!/usr/bin/env python3
"""
🖥️ Serveur Flask pour gestion vidéos Raspberry Pi 3
Fonctionnalités : Upload, stockage BD, API REST
"""

import os
import json
import sqlite3
import hashlib
import mimetypes
from datetime import datetime
from pathlib import Path
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge
from flask import Flask, request, jsonify, send_file, render_template_string

# Configuration
CONFIG = {
    "database": {
        "path": "database/videos.db",
        "schema": "database/schema.sql"
    },
    "storage": {
        "upload_folder": "uploads/videos",
        "max_size_mb": 500,
        "allowed_extensions": {'.mp4', '.avi', '.mov', '.mkv'}
    },
    "server": {
        "host": "0.0.0.0",
        "port": 5001,  # Port différent de l'app caméra
        "debug": False
    }
}

# Initialisation Flask
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = CONFIG['storage']['max_size_mb'] * 1024 * 1024

# Créer les dossiers nécessaires
os.makedirs(CONFIG['storage']['upload_folder'], exist_ok=True)
os.makedirs('database', exist_ok=True)

class VideoDatabase:
    """Gestionnaire de base de données pour les vidéos"""
    
    def __init__(self, db_path):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialiser la base de données"""
        try:
            # Créer la base si elle n'existe pas
            conn = sqlite3.connect(self.db_path)
            
            # Exécuter le schema si le fichier existe
            schema_path = CONFIG['database']['schema']
            if os.path.exists(schema_path):
                with open(schema_path, 'r', encoding='utf-8') as f:
                    conn.executescript(f.read())
            
            conn.commit()
            conn.close()
            print(f"✅ Base de données initialisée: {self.db_path}")
            
        except Exception as e:
            print(f"❌ Erreur initialisation BD: {e}")
    
    def get_connection(self):
        """Obtenir une connexion à la base"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def insert_video(self, video_data):
        """Insérer une nouvelle vidéo"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute("""
                INSERT INTO videos (
                    filename, original_filename, file_path, file_url,
                    duration, file_size, resolution, fps, agent_id,
                    status, upload_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                video_data['filename'],
                video_data.get('original_filename'),
                video_data['file_path'],
                video_data.get('file_url'),
                video_data.get('duration', 0),
                video_data.get('file_size', 0),
                video_data.get('resolution'),
                video_data.get('fps', 15),
                video_data['agent_id'],
                video_data.get('status', 'uploaded'),
                datetime.now()
            ))
            
            video_id = cursor.lastrowid
            
            # Mettre à jour last_seen de l'agent
            cursor.execute("""
                INSERT OR REPLACE INTO agents (id, name, last_seen, status)
                VALUES (?, ?, ?, 'active')
            """, (
                video_data['agent_id'],
                video_data.get('agent_name', video_data['agent_id']),
                datetime.now()
            ))
            
            conn.commit()
            conn.close()
            
            return video_id
            
        except Exception as e:
            print(f"❌ Erreur insertion vidéo: {e}")
            return None
    
    def get_videos(self, agent_id=None, status=None, limit=50, offset=0):
        """Récupérer la liste des vidéos"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            query = "SELECT * FROM videos WHERE 1=1"
            params = []
            
            if agent_id:
                query += " AND agent_id = ?"
                params.append(agent_id)
            
            if status:
                query += " AND status = ?"
                params.append(status)
            
            query += " ORDER BY created_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])
            
            cursor.execute(query, params)
            videos = [dict(row) for row in cursor.fetchall()]
            
            conn.close()
            return videos
            
        except Exception as e:
            print(f"❌ Erreur récupération vidéos: {e}")
            return []
    
    def get_video(self, video_id):
        """Récupérer une vidéo par ID"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            cursor.execute("SELECT * FROM videos WHERE id = ?", (video_id,))
            video = cursor.fetchone()
            
            conn.close()
            return dict(video) if video else None
            
        except Exception as e:
            print(f"❌ Erreur récupération vidéo {video_id}: {e}")
            return None
    
    def get_stats(self):
        """Obtenir les statistiques"""
        try:
            conn = self.get_connection()
            cursor = conn.cursor()
            
            # Stats globales
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_videos,
                    SUM(file_size) as total_size,
                    SUM(duration) as total_duration,
                    COUNT(DISTINCT agent_id) as total_agents
                FROM videos
            """)
            global_stats = dict(cursor.fetchone())
            
            # Stats par agent
            cursor.execute("SELECT * FROM video_stats")
            agent_stats = [dict(row) for row in cursor.fetchall()]
            
            conn.close()
            
            return {
                'global': global_stats,
                'agents': agent_stats
            }
            
        except Exception as e:
            print(f"❌ Erreur récupération stats: {e}")
            return {'global': {}, 'agents': []}

class VideoUploadManager:
    """Gestionnaire d'upload et stockage des vidéos"""
    
    def __init__(self, upload_folder, db):
        self.upload_folder = Path(upload_folder)
        self.upload_folder.mkdir(parents=True, exist_ok=True)
        self.db = db
    
    def is_allowed_file(self, filename):
        """Vérifier si le fichier est autorisé"""
        return Path(filename).suffix.lower() in CONFIG['storage']['allowed_extensions']
    
    def generate_unique_filename(self, original_filename, agent_id):
        """Générer un nom de fichier unique"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_ext = Path(original_filename).suffix
        
        # Hash pour éviter les collisions
        hash_input = f"{agent_id}_{timestamp}_{original_filename}"
        file_hash = hashlib.md5(hash_input.encode()).hexdigest()[:8]
        
        return f"{agent_id}_{timestamp}_{file_hash}{file_ext}"
    
    def save_uploaded_file(self, file, agent_id, metadata=None):
        """Sauvegarder un fichier uploadé"""
        try:
            if not file or not file.filename:
                return None, "Aucun fichier fourni"
            
            if not self.is_allowed_file(file.filename):
                return None, f"Type de fichier non autorisé: {file.filename}"
            
            # Générer nom unique
            original_filename = secure_filename(file.filename)
            unique_filename = self.generate_unique_filename(original_filename, agent_id)
            file_path = self.upload_folder / unique_filename
            
            # Sauvegarder le fichier
            file.save(file_path)
            file_size = file_path.stat().st_size
            
            # Préparer les métadonnées pour la BD
            video_data = {
                'filename': unique_filename,
                'original_filename': original_filename,
                'file_path': str(file_path),
                'file_url': f"/api/download/{unique_filename}",
                'file_size': file_size,
                'agent_id': agent_id,
                'status': 'uploaded'
            }
            
            # Ajouter métadonnées optionnelles
            if metadata:
                video_data.update({
                    'duration': metadata.get('duration', 0),
                    'resolution': metadata.get('resolution'),
                    'fps': metadata.get('fps', 15),
                    'agent_name': metadata.get('agent_name')
                })
            
            # Insérer en base
            video_id = self.db.insert_video(video_data)
            
            if video_id:
                return video_id, "Upload réussi"
            else:
                # Supprimer le fichier si erreur BD
                file_path.unlink(missing_ok=True)
                return None, "Erreur sauvegarde base de données"
                
        except RequestEntityTooLarge:
            return None, "Fichier trop volumineux"
        except Exception as e:
            return None, f"Erreur upload: {str(e)}"

# Initialisation des services
db = VideoDatabase(CONFIG['database']['path'])
upload_manager = VideoUploadManager(CONFIG['storage']['upload_folder'], db)

# Routes API

@app.route('/')
def index():
    """Page d'accueil avec interface simple"""
    html_template = """
    <!DOCTYPE html>
    <html>
    <head>
        <title>🎥 Serveur Vidéo Raspberry Pi</title>
        <style>
            body { font-family: Arial; margin: 40px; background: #f5f5f5; }
            .container { max-width: 800px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }
            .stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin: 20px 0; }
            .stat-card { background: #007bff; color: white; padding: 20px; border-radius: 8px; text-align: center; }
            .endpoint { background: #f8f9fa; padding: 15px; margin: 10px 0; border-radius: 5px; }
            .method { color: #28a745; font-weight: bold; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🎥 Serveur Vidéo Raspberry Pi 3</h1>
            <p>Serveur de gestion et stockage des vidéos capturées</p>
            
            <h2>📊 Statistiques</h2>
            <div class="stats" id="stats">
                <div class="stat-card">
                    <h3 id="total-videos">-</h3>
                    <p>Vidéos totales</p>
                </div>
                <div class="stat-card">
                    <h3 id="total-size">-</h3>
                    <p>Taille totale</p>
                </div>
                <div class="stat-card">
                    <h3 id="total-agents">-</h3>
                    <p>Agents actifs</p>
                </div>
            </div>
            
            <h2>🔗 Endpoints API</h2>
            <div class="endpoint">
                <span class="method">POST</span> /api/upload - Upload vidéo + métadonnées
            </div>
            <div class="endpoint">
                <span class="method">GET</span> /api/videos - Liste des vidéos
            </div>
            <div class="endpoint">
                <span class="method">GET</span> /api/videos/&lt;id&gt; - Détails d'une vidéo
            </div>
            <div class="endpoint">
                <span class="method">GET</span> /api/download/&lt;filename&gt; - Télécharger vidéo
            </div>
            <div class="endpoint">
                <span class="method">GET</span> /api/stats - Statistiques complètes
            </div>
        </div>
        
        <script>
            // Charger les stats
            fetch('/api/stats')
                .then(r => r.json())
                .then(data => {
                    if (data.success) {
                        document.getElementById('total-videos').textContent = data.stats.global.total_videos || 0;
                        document.getElementById('total-size').textContent = 
                            Math.round((data.stats.global.total_size || 0) / 1024 / 1024) + ' MB';
                        document.getElementById('total-agents').textContent = data.stats.global.total_agents || 0;
                    }
                });
        </script>
    </body>
    </html>
    """
    return html_template

@app.route('/api/upload', methods=['POST'])
def upload_video():
    """Upload d'une vidéo avec métadonnées"""
    try:
        # Vérifier la présence du fichier
        if 'video' not in request.files:
            return jsonify({
                'success': False,
                'error': 'Aucun fichier vidéo fourni'
            }), 400
        
        file = request.files['video']
        agent_id = request.form.get('agent_id')
        
        if not agent_id:
            return jsonify({
                'success': False,
                'error': 'agent_id requis'
            }), 400
        
        # Métadonnées optionnelles
        metadata = {
            'duration': request.form.get('duration', type=int),
            'resolution': request.form.get('resolution'),
            'fps': request.form.get('fps', type=int),
            'agent_name': request.form.get('agent_name')
        }
        
        # Sauvegarder le fichier
        video_id, message = upload_manager.save_uploaded_file(file, agent_id, metadata)
        
        if video_id:
            # Récupérer les infos de la vidéo sauvegardée
            video_info = db.get_video(video_id)
            
            return jsonify({
                'success': True,
                'message': message,
                'video_id': video_id,
                'video': video_info
            })
        else:
            return jsonify({
                'success': False,
                'error': message
            }), 400
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Erreur serveur: {str(e)}'
        }), 500

@app.route('/api/videos', methods=['GET'])
def list_videos():
    """Lister les vidéos avec filtres optionnels"""
    try:
        agent_id = request.args.get('agent_id')
        status = request.args.get('status')
        limit = request.args.get('limit', 50, type=int)
        offset = request.args.get('offset', 0, type=int)
        
        videos = db.get_videos(agent_id, status, limit, offset)
        
        return jsonify({
            'success': True,
            'videos': videos,
            'count': len(videos),
            'limit': limit,
            'offset': offset
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Erreur serveur: {str(e)}'
        }), 500

@app.route('/api/videos/<int:video_id>', methods=['GET'])
def get_video_details(video_id):
    """Obtenir les détails d'une vidéo"""
    try:
        video = db.get_video(video_id)
        
        if video:
            return jsonify({
                'success': True,
                'video': video
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Vidéo non trouvée'
            }), 404
            
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Erreur serveur: {str(e)}'
        }), 500

@app.route('/api/download/<filename>', methods=['GET'])
def download_video(filename):
    """Télécharger un fichier vidéo"""
    try:
        file_path = Path(CONFIG['storage']['upload_folder']) / secure_filename(filename)
        
        if not file_path.exists():
            return jsonify({
                'success': False,
                'error': 'Fichier non trouvé'
            }), 404
        
        mimetype = mimetypes.guess_type(str(file_path))[0] or 'application/octet-stream'
        
        return send_file(
            file_path,
            mimetype=mimetype,
            as_attachment=True,
            download_name=filename
        )
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Erreur téléchargement: {str(e)}'
        }), 500

@app.route('/api/stats', methods=['GET'])
def get_statistics():
    """Obtenir les statistiques complètes"""
    try:
        stats = db.get_stats()
        
        return jsonify({
            'success': True,
            'stats': stats
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Erreur serveur: {str(e)}'
        }), 500

@app.errorhandler(413)
def too_large(e):
    return jsonify({
        'success': False,
        'error': f'Fichier trop volumineux. Maximum: {CONFIG["storage"]["max_size_mb"]}MB'
    }), 413

@app.errorhandler(404)
def not_found(e):
    return jsonify({
        'success': False,
        'error': 'Endpoint non trouvé'
    }), 404

@app.errorhandler(500)
def server_error(e):
    return jsonify({
        'success': False,
        'error': 'Erreur interne du serveur'
    }), 500

if __name__ == '__main__':
    print("🖥️ Démarrage du serveur vidéo Raspberry Pi 3")
    print(f"📁 Dossier uploads: {os.path.abspath(CONFIG['storage']['upload_folder'])}")
    print(f"🗄️ Base de données: {os.path.abspath(CONFIG['database']['path'])}")
    print(f"🌐 Interface web: http://localhost:{CONFIG['server']['port']}")
    print(f"🔗 API: http://localhost:{CONFIG['server']['port']}/api/")
    print("📱 Pour accès réseau, l'host est déjà configuré sur 0.0.0.0")
    
    try:
        app.run(
            host=CONFIG['server']['host'],
            port=CONFIG['server']['port'],
            debug=CONFIG['server']['debug'],
            threaded=True
        )
    except KeyboardInterrupt:
        print("\n🛑 Arrêt du serveur...")
    except Exception as e:
        print(f"❌ Erreur démarrage serveur: {e}")
