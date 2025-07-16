#!/bin/bash

# 🚀 Script de démarrage de l'application caméra
# Usage: ./start.sh [--local|--network]

cd "$(dirname "$0")"

echo "🎥 Démarrage de l'application Caméra Raspberry Pi 3"
echo "================================================="

# Vérifier que les fichiers existent
if [ ! -f "app.py" ]; then
    echo "❌ Fichier app.py introuvable"
    exit 1
fi

if [ ! -f "requirements.txt" ]; then
    echo "❌ Fichier requirements.txt introuvable"
    exit 1
fi

# Créer le dossier vidéos s'il n'existe pas
mkdir -p videos

# Vérifier les dépendances Python
echo "🔍 Vérification des dépendances..."
if ! python3 -c "import flask, cv2" 2>/dev/null; then
    echo "📦 Installation des dépendances manquantes..."
    pip3 install -r requirements.txt
fi

# Démarrer l'application
echo "🚀 Démarrage de l'application..."

if [ "$1" = "--local" ]; then
    echo "🏠 Mode local uniquement (127.0.0.1:5000)"
    python3 app.py
elif [ "$1" = "--network" ]; then
    echo "🌐 Mode réseau (0.0.0.0:5000)"
    python3 app.py --host 0.0.0.0
else
    echo "🏠 Mode local par défaut"
    echo "   Pour accès réseau, utilisez: ./start.sh --network"
    python3 app.py
fi
