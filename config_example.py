# 🎥 Configuration de l'application Caméra Raspberry Pi 3
# Copiez ce fichier en config.py pour personnaliser les paramètres

# === PARAMÈTRES VIDÉO ===

# Résolution pour le streaming (optimisé Pi 3)
STREAM_WIDTH = 640
STREAM_HEIGHT = 480

# Résolution pour l'enregistrement 
RECORD_WIDTH = 1280
RECORD_HEIGHT = 720

# Images par seconde (FPS)
STREAM_FPS = 15
RECORD_FPS = 15

# Qualité JPEG pour le streaming (1-100)
JPEG_QUALITY = 70

# === PARAMÈTRES SERVEUR ===

# Port du serveur web
SERVER_PORT = 5000

# Host par défaut ('127.0.0.1' pour local seulement, '0.0.0.0' pour réseau)
SERVER_HOST = '127.0.0.1'

# === PARAMÈTRES DE STOCKAGE ===

# Dossier de sauvegarde des vidéos
VIDEO_DIRECTORY = "videos"

# Format des noms de fichiers (utilise strftime)
FILENAME_FORMAT = "video_%Y%m%d_%H%M%S.mp4"

# === PARAMÈTRES CAMÉRA ===

# Index de la caméra (0 pour CSI, 1+ pour USB)
CAMERA_INDEX = 0

# Codec vidéo pour l'enregistrement
VIDEO_CODEC = 'mp4v'  # Ou 'XVID', 'MJPG'

# === PARAMÈTRES AVANCÉS ===

# Activer le mode debug Flask
DEBUG_MODE = False

# Nombre de threads pour Flask
THREADED = True

# Timeout pour les opérations caméra (secondes)
CAMERA_TIMEOUT = 5

# === EXEMPLES DE CONFIGURATIONS ===

# Configuration pour Pi 3 (performances)
"""
STREAM_WIDTH = 320
STREAM_HEIGHT = 240
RECORD_WIDTH = 640
RECORD_HEIGHT = 480
STREAM_FPS = 10
RECORD_FPS = 10
JPEG_QUALITY = 60
"""

# Configuration pour Pi 4 (qualité)
"""
STREAM_WIDTH = 800
STREAM_HEIGHT = 600
RECORD_WIDTH = 1920
RECORD_HEIGHT = 1080
STREAM_FPS = 20
RECORD_FPS = 20
JPEG_QUALITY = 80
"""

# Configuration pour caméra USB
"""
CAMERA_INDEX = 1  # Première caméra USB
"""
