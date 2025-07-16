#!/usr/bin/env python3
"""
🧪 Script de test pour l'application Caméra Raspberry Pi 3
Vérifie les dépendances, la caméra et les fonctionnalités de base
"""

import sys
import os
import subprocess
import time
import requests

def print_header(title):
    print(f"\n{'='*50}")
    print(f"🧪 {title}")
    print(f"{'='*50}")

def test_python_dependencies():
    """Tester les dépendances Python"""
    print_header("Test des dépendances Python")
    
    dependencies = [
        ('flask', 'Flask'),
        ('cv2', 'OpenCV'),
        ('threading', 'Threading'),
        ('datetime', 'DateTime'),
        ('os', 'OS'),
        ('time', 'Time')
    ]
    
    for module, name in dependencies:
        try:
            __import__(module)
            print(f"✅ {name} - OK")
        except ImportError:
            print(f"❌ {name} - MANQUANT")
            return False
    
    return True

def test_system_commands():
    """Tester les commandes système"""
    print_header("Test des commandes système")
    
    commands = [
        ('python3 --version', 'Python 3'),
        ('pip3 --version', 'Pip 3')
    ]
    
    for cmd, name in commands:
        try:
            result = subprocess.run(cmd.split(), capture_output=True, text=True)
            if result.returncode == 0:
                print(f"✅ {name} - {result.stdout.strip()}")
            else:
                print(f"❌ {name} - Erreur")
        except Exception:
            print(f"❌ {name} - Non trouvé")

def test_camera_detection():
    """Tester la détection de la caméra"""
    print_header("Test de détection de la caméra")
    
    try:
        import cv2
        
        # Tester la caméra index 0 (CSI)
        cap = cv2.VideoCapture(0)
        if cap.isOpened():
            ret, frame = cap.read()
            if ret:
                print("✅ Caméra CSI (index 0) - Détectée et fonctionnelle")
                print(f"   Résolution: {frame.shape[1]}x{frame.shape[0]}")
            else:
                print("⚠️  Caméra CSI (index 0) - Détectée mais pas de signal")
            cap.release()
        else:
            print("❌ Caméra CSI (index 0) - Non détectée")
            
            # Tester caméra USB
            cap_usb = cv2.VideoCapture(1)
            if cap_usb.isOpened():
                print("✅ Caméra USB (index 1) - Détectée")
                cap_usb.release()
            else:
                print("❌ Aucune caméra USB détectée")
                
    except Exception as e:
        print(f"❌ Erreur lors du test caméra: {e}")

def test_file_structure():
    """Tester la structure des fichiers"""
    print_header("Test de la structure des fichiers")
    
    required_files = [
        'app.py',
        'requirements.txt',
        'README.md',
        'templates/index.html'
    ]
    
    for file_path in required_files:
        if os.path.exists(file_path):
            size = os.path.getsize(file_path)
            print(f"✅ {file_path} - OK ({size} bytes)")
        else:
            print(f"❌ {file_path} - MANQUANT")

def test_video_directory():
    """Tester le dossier vidéos"""
    print_header("Test du dossier vidéos")
    
    video_dir = "videos"
    
    if not os.path.exists(video_dir):
        try:
            os.makedirs(video_dir)
            print(f"✅ Dossier {video_dir} créé")
        except Exception as e:
            print(f"❌ Impossible de créer {video_dir}: {e}")
            return False
    else:
        print(f"✅ Dossier {video_dir} existe")
    
    # Tester les permissions d'écriture
    try:
        test_file = os.path.join(video_dir, "test.txt")
        with open(test_file, 'w') as f:
            f.write("test")
        os.remove(test_file)
        print(f"✅ Permissions d'écriture - OK")
    except Exception as e:
        print(f"❌ Permissions d'écriture - Erreur: {e}")
        return False
    
    return True

def test_application_startup():
    """Tester le démarrage de l'application (sans la lancer)"""
    print_header("Test de validation du code")
    
    try:
        # Vérifier la syntaxe Python
        result = subprocess.run(['python3', '-m', 'py_compile', 'app.py'], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            print("✅ Syntaxe Python - OK")
        else:
            print(f"❌ Erreur de syntaxe: {result.stderr}")
            return False
    except Exception as e:
        print(f"❌ Impossible de valider la syntaxe: {e}")
        return False
    
    return True

def test_network_connectivity():
    """Tester la connectivité réseau locale"""
    print_header("Test de connectivité réseau")
    
    try:
        # Obtenir l'IP locale
        import socket
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        print(f"✅ IP locale: {local_ip}")
        print(f"✅ Nom d'hôte: {hostname}")
    except Exception as e:
        print(f"⚠️  Impossible d'obtenir l'IP locale: {e}")

def print_recommendations():
    """Afficher les recommandations"""
    print_header("Recommandations")
    
    print("📋 Pour un fonctionnement optimal sur Raspberry Pi 3:")
    print("   • Utilisez une carte SD rapide (Class 10+)")
    print("   • Surveillez la température (vcgencmd measure_temp)")
    print("   • Utilisez un adaptateur secteur ≥2.5A")
    print("   • Activez la caméra: sudo raspi-config")
    print("")
    print("🚀 Pour démarrer l'application:")
    print("   python3 app.py")
    print("   ou")
    print("   ./start.sh --network")
    print("")
    print("🌐 Interface web: http://localhost:5000")

def main():
    """Fonction principale"""
    print("🎥 Test de l'application Caméra Raspberry Pi 3")
    print("=" * 50)
    
    all_tests_passed = True
    
    # Exécuter tous les tests
    tests = [
        test_python_dependencies,
        test_file_structure,
        test_video_directory,
        test_application_startup,
        test_camera_detection,
        test_network_connectivity
    ]
    
    for test_func in tests:
        try:
            result = test_func()
            if result is False:
                all_tests_passed = False
        except Exception as e:
            print(f"❌ Erreur lors du test {test_func.__name__}: {e}")
            all_tests_passed = False
    
    test_system_commands()
    
    # Résumé final
    print_header("Résumé des tests")
    if all_tests_passed:
        print("✅ Tous les tests sont passés avec succès!")
        print("🎉 L'application est prête à être utilisée.")
    else:
        print("⚠️  Certains tests ont échoué.")
        print("📖 Consultez le README.md pour les instructions détaillées.")
    
    print_recommendations()

if __name__ == "__main__":
    main()
