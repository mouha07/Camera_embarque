#!/bin/bash

# 🎥 Script d'installation automatique - Caméra Raspberry Pi 3
# Usage: ./install.sh

echo "🎬 Installation de l'application Caméra Raspberry Pi 3"
echo "=================================================="

# Vérifier qu'on est sur un Raspberry Pi
if ! command -v raspi-config &> /dev/null; then
    echo "❌ Ce script doit être exécuté sur un Raspberry Pi"
    exit 1
fi

# Mettre à jour le système
echo "📦 Mise à jour du système..."
sudo apt update && sudo apt upgrade -y

# Installer les dépendances système
echo "🔧 Installation des dépendances système..."
sudo apt install -y python3 python3-pip python3-opencv libopencv-dev

# Vérifier que Python 3 est installé
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 n'est pas installé"
    exit 1
fi

# Créer le dossier d'installation si nécessaire
APP_DIR="/home/pi/camera-app"
if [ ! -d "$APP_DIR" ]; then
    echo "📁 Création du dossier d'application..."
    mkdir -p "$APP_DIR"
fi

cd "$APP_DIR"

# Installer les dépendances Python
echo "🐍 Installation des dépendances Python..."
pip3 install -r requirements.txt

# Créer le dossier vidéos
echo "📹 Création du dossier vidéos..."
mkdir -p videos

# Vérifier la configuration de la caméra
echo "📷 Vérification de la caméra..."
if sudo dmesg | grep -i camera | grep -q "detected"; then
    echo "✅ Caméra détectée"
else
    echo "⚠️  Caméra non détectée - Vérifiez la configuration"
    echo "   Utilisez: sudo raspi-config -> Interface Options -> Camera -> Enable"
fi

# Créer un service systemd optionnel
echo "🔧 Création du service systemd (optionnel)..."
sudo tee /etc/systemd/system/camera-app.service > /dev/null << EOF
[Unit]
Description=Camera App Raspberry Pi
After=network.target

[Service]
Type=simple
User=pi
WorkingDirectory=$APP_DIR
Environment=PATH=/usr/bin:/usr/local/bin
ExecStart=/usr/bin/python3 $APP_DIR/app.py --host 0.0.0.0
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Instructions finales
echo ""
echo "🎉 Installation terminée!"
echo "======================"
echo ""
echo "🚀 Pour démarrer l'application:"
echo "   cd $APP_DIR"
echo "   python3 app.py"
echo ""
echo "🌐 Ou pour démarrer avec accès réseau:"
echo "   python3 app.py --host 0.0.0.0"
echo ""
echo "🔧 Pour démarrer automatiquement au boot:"
echo "   sudo systemctl enable camera-app"
echo "   sudo systemctl start camera-app"
echo ""
echo "📱 Interface web: http://[IP_DU_PI]:5000"
echo ""
echo "⚠️  N'oubliez pas d'activer la caméra si ce n'est pas fait:"
echo "   sudo raspi-config -> Interface Options -> Camera -> Enable"
echo "   Puis redémarrer: sudo reboot"
echo ""

# Test de la caméra
echo "🧪 Test rapide de la caméra..."
if command -v libcamera-hello &> /dev/null; then
    echo "✅ libcamera disponible - Test possible avec: libcamera-hello --timeout 2000"
elif command -v raspistill &> /dev/null; then
    echo "✅ raspistill disponible - Test possible avec: raspistill -o test.jpg"
else
    echo "⚠️  Aucun utilitaire de test caméra trouvé"
fi

echo ""
echo "✨ Prêt à utiliser! Bon streaming! 🎬"
