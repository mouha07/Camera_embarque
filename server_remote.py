#!/usr/bin/env python3
"""
🖥️ Serveur central avec contrôle à distance Raspberry Pi
Fonctionnalités : Contrôle caméras + Streaming centralisé + Base de données
"""

import os
import json
import sqlite3
import hashlib
import mimetypes
import requests
from datetime import datetime
from pathlib import Path
from werkzeug.utils import secure_filename
from werkzeug.exceptions import RequestEntityTooLarge
from flask import Flask, request, jsonify, send_file, Response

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
        "port": 5001,
        "debug": False
    },
    "raspberry_pis": [
        {
            "id": "pi_camera_01",
            "name": "Caméra Raspberry Pi 01",
            "ip": "192.168.1.100",
            "port": 5000,
            "location": "Bureau"
        }
    ]
}

# Charger configuration si elle existe
if os.path.exists("server_config.json"):
    try:
        with open("server_config.json", 'r') as f:
            user_config = json.load(f)
            CONFIG.update(user_config)
    except Exception as e:
        print(f"⚠️ Erreur chargement config serveur: {e}")

# Initialisation Flask
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = CONFIG['storage']['max_size_mb'] * 1024 * 1024

# Créer les dossiers nécessaires
os.makedirs(CONFIG['storage']['upload_folder'], exist_ok=True)
os.makedirs('database', exist_ok=True)

class VideoDatabase:
    """Gestionnaire de base de données (identique au serveur original)"""
    
    def __init__(self, db_path):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Initialiser la base de données"""
        try:
            conn = sqlite3.connect(self.db_path)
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
            
            # Mettre à jour agent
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

class RaspberryPiManager:
    """Gestionnaire des Raspberry Pi connectés"""
    
    def __init__(self, pi_configs):
        self.pis = {pi['id']: pi for pi in pi_configs}
        self.timeout = 5  # Timeout pour les requêtes
    
    def get_pi_url(self, pi_id):
        """Obtenir l'URL base d'un Pi"""
        if pi_id not in self.pis:
            return None
        pi = self.pis[pi_id]
        return f"http://{pi['ip']}:{pi['port']}"
    
    def ping_pi(self, pi_id):
        """Vérifier si un Pi est accessible"""
        url = self.get_pi_url(pi_id)
        if not url:
            return False
        
        try:
            response = requests.get(f"{url}/api/info", timeout=self.timeout)
            return response.status_code == 200
        except:
            return False
    
    def get_pi_status(self, pi_id):
        """Obtenir le statut d'un Pi"""
        url = self.get_pi_url(pi_id)
        if not url:
            return {'error': 'Pi non configuré'}
        
        try:
            response = requests.get(f"{url}/api/status", timeout=self.timeout)
            if response.status_code == 200:
                return response.json()
            else:
                return {'error': f'Erreur HTTP {response.status_code}'}
        except requests.exceptions.Timeout:
            return {'error': 'Timeout'}
        except requests.exceptions.ConnectionError:
            return {'error': 'Pi inaccessible'}
        except Exception as e:
            return {'error': str(e)}
    
    def control_pi(self, pi_id, action):
        """Contrôler un Pi (start/stop recording)"""
        url = self.get_pi_url(pi_id)
        if not url:
            return {'success': False, 'error': 'Pi non configuré'}
        
        try:
            response = requests.post(f"{url}/api/{action}", timeout=self.timeout)
            if response.status_code == 200:
                return response.json()
            else:
                return {'success': False, 'error': f'Erreur HTTP {response.status_code}'}
        except requests.exceptions.Timeout:
            return {'success': False, 'error': 'Timeout'}
        except requests.exceptions.ConnectionError:
            return {'success': False, 'error': 'Pi inaccessible'}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def proxy_stream(self, pi_id):
        """Proxifier le stream d'un Pi"""
        url = self.get_pi_url(pi_id)
        if not url:
            return None
        
        try:
            # Retourner l'URL du stream, pas le contenu
            return f"{url}/api/stream"
        except Exception as e:
            print(f"Erreur proxy stream {pi_id}: {e}")
            return None

# Initialisation des services
db = VideoDatabase(CONFIG['database']['path'])
pi_manager = RaspberryPiManager(CONFIG['raspberry_pis'])

# ==========================================
# INTERFACE WEB PRINCIPALE
# ==========================================

@app.route('/')
def dashboard():
    """Dashboard principal avec contrôle des Pi"""
    
    # Vérifier le statut de tous les Pi
    pi_statuses = {}
    for pi_id in pi_manager.pis.keys():
        pi_statuses[pi_id] = pi_manager.get_pi_status(pi_id)
    
    html_template = f"""
    <!DOCTYPE html>
    <html lang="fr">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>🎥 Contrôle Caméras Raspberry Pi</title>
        <style>
            body {{ font-family: 'Segoe UI', sans-serif; margin: 0; padding: 20px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); }}
            .container {{ max-width: 1400px; margin: 0 auto; background: white; border-radius: 15px; box-shadow: 0 10px 30px rgba(0,0,0,0.2); overflow: hidden; }}
            .header {{ background: linear-gradient(45deg, #ff6b6b, #ee5a24); color: white; padding: 20px; text-align: center; }}
            .content {{ padding: 30px; }}
            .pi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(600px, 1fr)); gap: 30px; }}
            .pi-card {{ background: #f8f9fa; border-radius: 10px; padding: 20px; border: 2px solid #e9ecef; }}
            .pi-card.online {{ border-color: #28a745; }}
            .pi-card.offline {{ border-color: #dc3545; }}
            .pi-card.recording {{ border-color: #ffc107; background: #fff8e1; }}
            .pi-header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }}
            .pi-name {{ font-size: 1.5em; font-weight: bold; }}
            .pi-status {{ padding: 5px 10px; border-radius: 5px; font-size: 0.9em; font-weight: bold; }}
            .status-online {{ background: #d4edda; color: #155724; }}
            .status-offline {{ background: #f8d7da; color: #721c24; }}
            .status-recording {{ background: #fff3cd; color: #856404; }}
            .controls {{ display: flex; gap: 10px; margin: 15px 0; }}
            .btn {{ padding: 10px 20px; border: none; border-radius: 5px; cursor: pointer; font-weight: bold; transition: all 0.3s; }}
            .btn-start {{ background: #28a745; color: white; }}
            .btn-stop {{ background: #dc3545; color: white; }}
            .btn-refresh {{ background: #007bff; color: white; }}
            .btn:hover {{ transform: translateY(-2px); }}
            .btn:disabled {{ opacity: 0.6; cursor: not-allowed; transform: none; }}
            .stream-container {{ margin: 20px 0; text-align: center; }}
            .stream-container img {{ max-width: 100%; height: auto; border-radius: 8px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); }}
            .pi-info {{ background: white; padding: 15px; border-radius: 8px; margin: 10px 0; }}
            .loading {{ text-align: center; color: #6c757d; padding: 20px; }}
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>🎥 Contrôle Caméras Raspberry Pi</h1>
                <p>Gestion centralisée • Streaming en temps réel • Contrôle à distance</p>
            </div>
            
            <div class="content">
                <div class="pi-grid">
                    {generate_pi_cards()}
                </div>
            </div>
        </div>

        <script>
            // Fonctions de contrôle
            async function controlPi(piId, action) {{
                try {{
                    const btn = event.target;
                    btn.disabled = true;
                    btn.textContent = action === 'start' ? '🔄 Démarrage...' : '🔄 Arrêt...';
                    
                    const response = await fetch(`/control/${{piId}}/${{action}}`, {{
                        method: 'POST'
                    }});
                    
                    const data = await response.json();
                    
                    if (data.success) {{
                        alert('✅ ' + data.message);
                        setTimeout(() => location.reload(), 1000);
                    }} else {{
                        alert('❌ ' + (data.error || 'Erreur inconnue'));
                    }}
                }} catch (error) {{
                    alert('❌ Erreur de connexion: ' + error.message);
                }} finally {{
                    setTimeout(() => location.reload(), 2000);
                }}
            }}
            
            function refreshStatus() {{
                location.reload();
            }}
            
            // Auto-refresh toutes les 30 secondes
            setInterval(refreshStatus, 30000);
        </script>
    </body>
    </html>
    """
    
    def generate_pi_cards():
        cards_html = ""
        
        for pi_id, pi_config in pi_manager.pis.items():
            status = pi_statuses.get(pi_id, {})
            
            # Déterminer l'état du Pi
            if 'error' in status:
                pi_state = 'offline'
                pi_status_text = f'❌ {status["error"]}'
                status_class = 'status-offline'
            elif status.get('success') and status.get('status', {}).get('recording'):
                pi_state = 'recording'
                pi_status_text = '🔴 Enregistrement en cours'
                status_class = 'status-recording'
            elif status.get('success'):
                pi_state = 'online'
                pi_status_text = '✅ En ligne'
                status_class = 'status-online'
            else:
                pi_state = 'offline'
                pi_status_text = '❌ Hors ligne'
                status_class = 'status-offline'
            
            # Boutons de contrôle
            recording = status.get('status', {}).get('recording', False) if status.get('success') else False
            
            start_disabled = 'disabled' if (pi_state == 'offline' or recording) else ''
            stop_disabled = 'disabled' if (pi_state == 'offline' or not recording) else ''
            
            # URL du stream
            stream_url = pi_manager.proxy_stream(pi_id) if pi_state != 'offline' else None
            
            cards_html += f"""
            <div class="pi-card {pi_state}">
                <div class="pi-header">
                    <div class="pi-name">📹 {pi_config['name']}</div>
                    <div class="pi-status {status_class}">{pi_status_text}</div>
                </div>
                
                <div class="pi-info">
                    <strong>📍 Localisation:</strong> {pi_config.get('location', 'Non spécifiée')}<br>
                    <strong>🌐 Adresse:</strong> {pi_config['ip']}:{pi_config['port']}<br>
                    <strong>🏷️ ID:</strong> {pi_config['id']}
                    {f"<br><strong>📁 Fichier actuel:</strong> {status.get('status', {}).get('current_file', 'Aucun')}" if status.get('success') else ""}
                </div>
                
                <div class="controls">
                    <button class="btn btn-start" onclick="controlPi('{pi_id}', 'start')" {start_disabled}>
                        ▶️ Démarrer enregistrement
                    </button>
                    <button class="btn btn-stop" onclick="controlPi('{pi_id}', 'stop')" {stop_disabled}>
                        ⏹️ Arrêter enregistrement
                    </button>
                    <button class="btn btn-refresh" onclick="refreshStatus()">
                        🔄 Actualiser
                    </button>
                </div>
                
                <div class="stream-container">
                    <h4>📹 Streaming en direct</h4>
                    {f'<img src="{stream_url}" alt="Flux vidéo {pi_config["name"]}" onerror="this.src=\\'data:image/svg+xml;base64,PHN2ZyB3aWR0aD0iNjQwIiBoZWlnaHQ9IjQ4MCIgdmlld0JveD0iMCAwIDY0MCA0ODAiIGZpbGw9Im5vbmUiIHhtbG5zPSJodHRwOi8vd3d3LnczLm9yZy8yMDAwL3N2ZyI+CjxyZWN0IHdpZHRoPSI2NDAiIGhlaWdodD0iNDgwIiBmaWxsPSIjZjhlOWZhIi8+Cjx0ZXh0IHg9IjMyMCIgeT0iMjQwIiBmaWxsPSIjNjM2ZTcyIiB0ZXh0LWFuY2hvcj0ibWlkZGxlIiBmb250LXNpemU9IjI0cHgiPkNhbWVyYSBob3JzIGxpZ25lPC90ZXh0Pjwvc3ZnPg==\\';">' if stream_url else '<div class="loading">📵 Caméra hors ligne</div>'}
                </div>
            </div>
            """
        
        return cards_html
    
    return html_template

# ==========================================
# API DE CONTRÔLE DES PI
# ==========================================

@app.route('/control/<pi_id>/start', methods=['POST'])
def control_start_recording(pi_id):
    """Démarrer l'enregistrement sur un Pi"""
    result = pi_manager.control_pi(pi_id, 'start')
    return jsonify(result)

@app.route('/control/<pi_id>/stop', methods=['POST'])
def control_stop_recording(pi_id):
    """Arrêter l'enregistrement sur un Pi"""
    result = pi_manager.control_pi(pi_id, 'stop')
    return jsonify(result)

@app.route('/control/<pi_id>/status', methods=['GET'])
def control_get_status(pi_id):
    """Obtenir le statut d'un Pi"""
    result = pi_manager.get_pi_status(pi_id)
    return jsonify(result)

@app.route('/control/<pi_id>/stream')
def control_proxy_stream(pi_id):
    """Proxifier le stream d'un Pi"""
    url = pi_manager.proxy_stream(pi_id)
    if url:
        # Rediriger vers le stream du Pi
        try:
            response = requests.get(url, stream=True, timeout=10)
            return Response(
                response.iter_content(chunk_size=1024),
                content_type=response.headers.get('content-type', 'multipart/x-mixed-replace')
            )
        except Exception as e:
            return f"Erreur stream: {e}", 500
    else:
        return "Pi non accessible", 404

# ==========================================
# API SERVEUR ORIGINALE (Upload, etc.)
# ==========================================

@app.route('/api/upload', methods=['POST'])
def upload_video():
    """Upload d'une vidéo avec métadonnées (API originale)"""
    try:
        if 'video' not in request.files:
            return jsonify({'success': False, 'error': 'Aucun fichier vidéo fourni'}), 400
        
        file = request.files['video']
        agent_id = request.form.get('agent_id')
        
        if not agent_id:
            return jsonify({'success': False, 'error': 'agent_id requis'}), 400
        
        # Code upload identique au serveur original...
        # (Raccourci pour cette démo - utilisez le code du server.py original)
        
        return jsonify({'success': True, 'message': 'Upload simulé - Implémentation complète à faire'})
        
    except Exception as e:
        return jsonify({'success': False, 'error': f'Erreur serveur: {str(e)}'}), 500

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
        return jsonify({'success': False, 'error': f'Erreur serveur: {str(e)}'}), 500

@app.route('/api/pis', methods=['GET'])
def list_pis():
    """Lister tous les Pi configurés avec leur statut"""
    try:
        pi_list = []
        for pi_id, pi_config in pi_manager.pis.items():
            status = pi_manager.get_pi_status(pi_id)
            pi_info = {
                'id': pi_id,
                'name': pi_config['name'],
                'ip': pi_config['ip'],
                'port': pi_config['port'],
                'location': pi_config.get('location'),
                'online': not ('error' in status),
                'status': status
            }
            pi_list.append(pi_info)
        
        return jsonify({
            'success': True,
            'raspberry_pis': pi_list,
            'count': len(pi_list)
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': f'Erreur serveur: {str(e)}'}), 500

if __name__ == '__main__':
    print("🖥️ Démarrage du serveur de contrôle Raspberry Pi")
    print(f"🗄️ Base de données: {os.path.abspath(CONFIG['database']['path'])}")
    print(f"🌐 Interface web: http://localhost:{CONFIG['server']['port']}")
    print(f"🔗 API: http://localhost:{CONFIG['server']['port']}/api/")
    
    print(f"\n📱 Raspberry Pi configurés:")
    for pi in CONFIG['raspberry_pis']:
        print(f"   • {pi['name']} ({pi['id']}) - {pi['ip']}:{pi['port']}")
    
    print(f"\n🎮 CONTRÔLE À DISTANCE ACTIVÉ")
    print("👉 Interface de contrôle disponible sur l'adresse ci-dessus")
    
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
