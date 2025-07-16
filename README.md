# 🎥 Prototype Caméra Raspberry Pi 3

Application simple pour enregistrement vidéo local et streaming en temps réel sur Raspberry Pi 3.

## 📋 Fonctionnalités

### ✅ Enregistrement vidéo
- Capture vidéo depuis caméra CSI Raspberry Pi
- Sauvegarde en fichiers MP4 locaux (720p)
- Boutons Start/Stop via interface web

### ✅ Streaming en direct
- Diffusion du flux vidéo en temps réel (640x480)
- Format MJPEG pour compatibilité navigateur
- Optimisé pour les performances du Pi 3

### ✅ Interface web simple
- Interface responsive et moderne
- Visualisation du flux live
- Liste des vidéos avec téléchargement/suppression
- Statut en temps réel

## 🛠️ Installation

### 1. Prérequis système

```bash
# Mettre à jour le système
sudo apt update && sudo apt upgrade -y

# Installer Python 3 et pip (normalement déjà installés)
sudo apt install python3 python3-pip -y

# Installer les dépendances système pour OpenCV
sudo apt install python3-opencv libopencv-dev -y

# Activer la caméra CSI
sudo raspi-config
# Naviguer vers: Interfacing Options > Camera > Enable
```

### 2. Installation du projet

```bash
# Cloner ou copier le projet
cd /home/pi
mkdir camera-app
cd camera-app

# Copier les fichiers du projet
# (app.py, templates/index.html, requirements.txt)

# Installer les dépendances Python
pip3 install -r requirements.txt

# Créer le dossier vidéos
mkdir videos
```

### 3. Test de la caméra

```bash
# Tester que la caméra fonctionne
libcamera-hello --timeout 5000

# Ou avec l'ancienne méthode
raspistill -o test.jpg
```

## 🚀 Utilisation

### Démarrage local
```bash
cd /home/pi/camera-app
python3 app.py
```

### Démarrage avec accès réseau
```bash
python3 app.py --host 0.0.0.0
```

### Accès à l'interface

- **Local**: http://localhost:5000
- **Réseau local**: http://[IP_DU_PI]:5000
- **Stream direct**: http://[IP_DU_PI]:5000/stream

## 🎮 Utilisation de l'interface

### 1. Page d'accueil
- Visualisation du flux vidéo en direct
- Contrôles d'enregistrement (Start/Stop)
- Statut en temps réel
- Liste des vidéos enregistrées

### 2. Enregistrement
1. Cliquer sur "▶️ Démarrer l'enregistrement"
2. Le statut passe à "🔴 Enregistrement: video_YYYYMMDD_HHMMSS.mp4"
3. Cliquer sur "⏹️ Arrêter l'enregistrement" pour terminer

### 3. Gestion des vidéos
- **Télécharger**: Clic sur "⬇️ Télécharger"
- **Supprimer**: Clic sur "🗑️ Supprimer" (avec confirmation)
- **Actualiser**: Clic sur "🔄 Actualiser la liste"

## 📁 Structure du projet

```
camera-app/
├── app.py                 # Application principale Flask
├── templates/
│   └── index.html        # Interface web
├── requirements.txt      # Dépendances Python
├── videos/              # Dossier des vidéos (créé automatiquement)
└── README.md           # Ce fichier
```

## 🔧 Configuration

### Qualité vidéo (dans app.py)

```python
# Streaming (optimisé pour Pi 3)
STREAM_QUALITY = (640, 480)    # Résolution streaming
FPS = 15                       # Images par seconde

# Enregistrement
RECORD_QUALITY = (1280, 720)   # 720p HD
```

### Port et accès réseau

```python
# Dans app.py, ligne de démarrage
app.run(host='0.0.0.0', port=5000)
```

## 🚨 Dépannage

### Caméra non détectée

```bash
# Vérifier que la caméra est activée
sudo raspi-config

# Tester la caméra
libcamera-hello --timeout 2000

# Vérifier les connexions CSI
sudo dmesg | grep -i camera
```

### Erreur OpenCV

```bash
# Réinstaller OpenCV (version optimisée Pi 3)
sudo apt remove python3-opencv
sudo apt install python3-opencv libopencv-dev

# Ou installer via pip (version légère recommandée)
pip3 install opencv-python==4.5.1.48
```

### Performance lente

1. **Réduire la résolution** dans `app.py`:
   ```python
   STREAM_QUALITY = (320, 240)  # Plus petit
   RECORD_QUALITY = (640, 480)  # HD réduit
   ```

2. **Réduire les FPS**:
   ```python
   FPS = 10  # Au lieu de 15
   ```

3. **Vérifier la température**:
   ```bash
   vcgencmd measure_temp
   # Si > 70°C, ajouter un ventilateur
   ```

### Erreur de permissions

```bash
# Donner les bonnes permissions
sudo chown -R pi:pi /home/pi/camera-app
chmod +x app.py
```

## 🔒 Sécurité

⚠️ **ATTENTION**: Cette application est conçue pour un usage local/privé.

Pour un déploiement en production:
- Ajouter une authentification
- Utiliser HTTPS
- Limiter l'accès réseau avec un firewall
- Changer le port par défaut

## 📊 API REST

### Endpoints disponibles

| Méthode | Endpoint | Description |
|---------|----------|-------------|
| GET | `/` | Interface web |
| POST | `/start` | Démarrer enregistrement |
| POST | `/stop` | Arrêter enregistrement |
| GET | `/status` | Statut actuel |
| GET | `/stream` | Flux vidéo MJPEG |
| GET | `/videos` | Liste des vidéos |
| GET | `/download/<filename>` | Télécharger vidéo |
| POST | `/delete/<filename>` | Supprimer vidéo |

### Exemples d'utilisation

```bash
# Démarrer enregistrement
curl -X POST http://localhost:5000/start

# Obtenir le statut
curl http://localhost:5000/status

# Lister les vidéos
curl http://localhost:5000/videos
```

## 🎯 Optimisations pour Pi 3

### Réglages appliqués
- Résolution streaming réduite (640x480)
- FPS limité à 15
- Compression JPEG à 70%
- Threading simple sans complexité
- Pas de buffer vidéo important
- **OpenCV 4.5.1.48** : Version légère optimisée pour Pi 3

### Conseils supplémentaires
- Utiliser une carte SD rapide (Class 10 minimum)
- Éviter de lancer d'autres applications lourdes
- Surveiller la température du CPU
- Utiliser un bon adaptateur secteur (≥2.5A)

## 📝 Licence

Ce projet est fourni "tel quel" pour usage éducatif et prototype.

## 🤝 Support

Pour les problèmes spécifiques au Raspberry Pi:
- Documentation officielle: https://www.raspberrypi.org/documentation/
- Forum communautaire: https://www.raspberrypi.org/forums/

---

**✨ Prototype prêt à utiliser! Bon streaming! 🎬**
