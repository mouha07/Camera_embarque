#!/usr/bin/env python3
"""
📱 Application caméra Raspberry Pi 3 - Version API Remote
Fonctionnalités : API REST uniquement + Streaming + Upload
Contrôle déporté vers le serveur central
"""

import os
import json
import time
import threading
from datetime import datetime
from pathlib import Path
from flask import Flask, Response, jsonify, request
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
    "auto_upload": True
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

class RemoteCamera:
    """Caméra contrôlée à distance (API seulement)"""
    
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
            
            print(f"🔴 Enregistrement démarré: {os.path.basename(self.current_filename)}")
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
            
            print(f"⏹️ Enregistrement arrêté: {filename}")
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
    
    def get_status(self):
        """Obtenir le statut complet de la caméra"""
        upload_status = {}
        
        if self.uploader:
            try:
                queue_status = self.uploader.get_queue_status()
                upload_status = {
                    'enabled': True,
                    'server_url': UPLOAD_CONFIG['server_url'],
                    'agent_id': UPLOAD_CONFIG['agent_id'],
                    'queue_status': queue_status
                }
            except Exception as e:
                upload_status = {
                    'enabled': True,
                    'error': str(e)
                }
        else:
            upload_status = {
                'enabled': False,
                'message': 'Upload non configuré'
            }
        
        return {
            'recording': self.recording,
            'current_file': os.path.basename(self.current_filename) if self.current_filename else None,
            'camera_initialized': self.camera is not None and self.camera.isOpened(),
            'upload': upload_status,
            'agent_id': UPLOAD_CONFIG['agent_id'],
            'timestamp': datetime.now().isoformat()
        }
    
    def cleanup(self):
        """Nettoyer les ressources"""
        self.stop_recording()
        if self.camera:
            self.camera.release()

# Instance globale de la caméra
camera = RemoteCamera()

def generate_stream():
    """Générateur pour le flux vidéo"""
    while True:
        frame = camera.get_frame()
        if frame:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        time.sleep(1/15)  # Limiter à 15 FPS

# ==========================================
# API ENDPOINTS (pas d'interface web)
# ==========================================

@app.route('/api/info', methods=['GET'])
def get_info():
    """Information générale du Pi"""
    return jsonify({
        'success': True,
        'agent_id': UPLOAD_CONFIG['agent_id'],
        'version': '1.0-remote',
        'capabilities': ['recording', 'streaming', 'upload'],
        'endpoints': [
            'GET /api/info',
            'GET /api/status', 
            'POST /api/start',
            'POST /api/stop',
            'GET /api/stream',
            'GET /api/videos'
        ]
    })

@app.route('/api/status', methods=['GET'])
def api_get_status():
    """API: Obtenir le statut complet"""
    try:
        status = camera.get_status()
        return jsonify({
            'success': True,
            'status': status
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/start', methods=['POST'])
def api_start_recording():
    """API: Démarrer l'enregistrement"""
    try:
        success, message = camera.start_recording()
        return jsonify({
            'success': success,
            'message': message,
            'recording': camera.recording,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/stop', methods=['POST'])
def api_stop_recording():
    """API: Arrêter l'enregistrement"""
    try:
        success, message = camera.stop_recording()
        return jsonify({
            'success': success,
            'message': message,
            'recording': camera.recording,
            'timestamp': datetime.now().isoformat()
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/stream')
def api_video_stream():
    """API: Flux vidéo en streaming MJPEG"""
    return Response(generate_stream(),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

@app.route('/api/videos', methods=['GET'])
def api_list_videos():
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
                    'size': size,
                    'size_mb': f"{size / (1024*1024):.1f} MB",
                    'date': datetime.fromtimestamp(mtime).isoformat(),
                    'date_formatted': datetime.fromtimestamp(mtime).strftime("%Y-%m-%d %H:%M:%S")
                })
        
        # Trier par date de création (plus récent en premier)
        videos.sort(key=lambda x: x['date'], reverse=True)
        
        return jsonify({
            'success': True,
            'videos': videos,
            'count': len(videos)
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/api/upload/queue', methods=['GET'])
def api_get_upload_queue():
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
        }), 500

@app.route('/api/upload/retry', methods=['POST'])
def api_retry_uploads():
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
        }), 500

# ==========================================
# PAGE SIMPLE POUR DEBUG (optionnel)
# ==========================================

@app.route('/')
def simple_info():
    """Page d'information simple (pas d'interface de contrôle)"""
    status = camera.get_status()
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>📱 Pi Camera Remote API</title>
        <style>
            body {{ font-family: Arial; margin: 40px; background: #f5f5f5; }}
            .container {{ max-width: 600px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; }}
            .status {{ padding: 15px; margin: 10px 0; border-radius: 5px; }}
            .recording {{ background: #ffebee; color: #c62828; }}
            .stopped {{ background: #e8f5e8; color: #2e7d32; }}
            .endpoint {{ background: #f8f9fa; padding: 10px; margin: 5px 0; border-radius: 3px; font-family: monospace; }}
        </style>
    </head>
    <body>
        <div class="container">
            <h1>📱 Raspberry Pi Camera - Remote API</h1>
            <p><strong>Agent ID:</strong> {status.get('agent_id', 'N/A')}</p>
            
            <div class="status {'recording' if status.get('recording') else 'stopped'}">
                <strong>Statut:</strong> {'🔴 Enregistrement en cours' if status.get('recording') else '⏹️ Prêt'}
                {f'<br><strong>Fichier:</strong> {status.get("current_file")}' if status.get('current_file') else ''}
            </div>
            
            <h3>🔗 Endpoints API disponibles</h3>
            <div class="endpoint">GET /api/info - Informations générales</div>
            <div class="endpoint">GET /api/status - Statut détaillé</div>
            <div class="endpoint">POST /api/start - Démarrer enregistrement</div>
            <div class="endpoint">POST /api/stop - Arrêter enregistrement</div>
            <div class="endpoint">GET /api/stream - Flux vidéo MJPEG</div>
            <div class="endpoint">GET /api/videos - Liste des vidéos locales</div>
            
            <h3>📹 Streaming</h3>
            <p><a href="/api/stream" target="_blank">Voir le flux vidéo</a></p>
            
            <h3>🎮 Contrôle</h3>
            <p><strong>Interface de contrôle disponible sur le serveur central (port 5001)</strong></p>
            
            <p style="margin-top: 30px; color: #666; font-size: 0.9em;">
                ⚡ Version API Remote - Contrôlé depuis le serveur central<br>
                🔄 Dernière mise à jour: {status.get('timestamp', 'N/A')}
            </p>
        </div>
    </body>
    </html>
    """
    
    return html

if __name__ == '__main__':
    try:
        print("📱 Démarrage de l'application caméra Raspberry Pi 3 (Remote API)")
        print(f"📁 Dossier vidéos: {os.path.abspath(VIDEO_DIR)}")
        print("🔗 API accessible sur: http://localhost:5000/api/")
        print("🌐 Streaming: http://localhost:5000/api/stream")
        print("ℹ️ Info page: http://localhost:5000/")
        
        if UPLOAD_CONFIG.get('enabled', False):
            print(f"📤 Upload activé vers: {UPLOAD_CONFIG['server_url']}")
            print(f"🏷️ Agent ID: {UPLOAD_CONFIG['agent_id']}")
        else:
            print("📤 Upload désactivé")
        
        print("\n🎮 CONTRÔLE À DISTANCE ACTIVÉ")
        print("👉 Utilisez l'interface du serveur central pour contrôler cette caméra")
        print("📱 Pour accès réseau, utilisez: python app_remote.py --host 0.0.0.0")
        
        # Démarrer le serveur Flask
        import sys
        if '--host' in sys.argv:
            host_index = sys.argv.index('--host')
            host = sys.argv[host_index + 1] if host_index + 1 < len(sys.argv) else '0.0.0.0'
        else:
            host = '0.0.0.0'  # Par défaut accessible réseau pour contrôle distant
        
        app.run(host=host, port=5000, debug=False, threaded=True)
        
    except KeyboardInterrupt:
        print("\n🛑 Arrêt de l'application...")
    finally:
        camera.cleanup()
        print("✅ Nettoyage terminé")
