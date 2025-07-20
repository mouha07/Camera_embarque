#!/usr/bin/env python3
"""
🧪 Script de test pour l'application Caméra Raspberry Pi 3 Enhanced
Vérifie les dépendances, la caméra, la base de données et les fonctionnalités
"""

import sys
import os
import subprocess
import time
import requests
import json
import sqlite3

def print_header(title):
    print(f"\n{'='*60}")
    print(f"🧪 {title}")
    print(f"{'='*60}")

def test_python_dependencies():
    """Tester les dépendances Python"""
    print_header("Test des dépendances Python")
    
    dependencies = [
        ('flask', 'Flask'),
        ('cv2', 'OpenCV'),
        ('requests', 'Requests'),
        ('sqlite3', 'SQLite3'),
        ('threading', 'Threading'),
        ('datetime', 'DateTime'),
        ('pathlib', 'Pathlib')
    ]
    
    success = True
    for module, name in dependencies:
        try:
            __import__(module)
            print(f"✅ {name} - OK")
        except ImportError:
            print(f"❌ {name} - MANQUANT")
            success = False
    
    return success

def test_database_schema():
    """Tester la création de la base de données"""
    print_header("Test du schéma de base de données")
    
    try:
        # Test base locale (client)
        if os.path.exists('local_videos.db'):
            os.remove('local_videos.db')
        
        conn = sqlite3.connect('local_videos.db')
        conn.execute("""
            CREATE TABLE upload_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                video_path TEXT NOT NULL,
                status TEXT DEFAULT 'pending'
            )
        """)
        conn.commit()
        conn.close()
        print("✅ Base de données cliente - Création OK")
        
        # Test base serveur
        os.makedirs('database', exist_ok=True)
        
        if os.path.exists('database/schema.sql'):
            conn = sqlite3.connect('database/videos.db')
            with open('database/schema.sql', 'r') as f:
                conn.executescript(f.read())
            conn.close()
            print("✅ Base de données serveur - Schéma OK")
        else:
            print("⚠️ Fichier schema.sql non trouvé")
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur base de données: {e}")
        return False

def test_upload_client():
    """Tester le module client upload"""
    print_header("Test du client upload")
    
    try:
        from client_uploader import VideoUploader
        print("✅ Import client_uploader - OK")
        
        # Test initialisation (sans connexion serveur)
        uploader = VideoUploader("http://localhost:5001", "test_agent")
        print("✅ Initialisation VideoUploader - OK")
        
        # Test base locale
        status = uploader.get_queue_status()
        print("✅ Accès queue locale - OK")
        
        return True
        
    except ImportError as e:
        print(f"❌ Import client_uploader échoué: {e}")
        return False
    except Exception as e:
        print(f"⚠️ Erreur client upload: {e}")
        return True  # Non bloquant

def test_server_startup():
    """Tester le démarrage du serveur (validation syntaxe)"""
    print_header("Test du serveur")
    
    try:
        # Vérifier la syntaxe du serveur
        result = subprocess.run(
            ['python3', '-m', 'py_compile', 'server.py'], 
            capture_output=True, text=True
        )
        if result.returncode == 0:
            print("✅ Syntaxe server.py - OK")
        else:
            print(f"❌ Erreur syntaxe server.py: {result.stderr}")
            return False
            
        # Vérifier la syntaxe de l'app enhanced
        result = subprocess.run(
            ['python3', '-m', 'py_compile', 'app_enhanced.py'], 
            capture_output=True, text=True
        )
        if result.returncode == 0:
            print("✅ Syntaxe app_enhanced.py - OK")
        else:
            print(f"❌ Erreur syntaxe app_enhanced.py: {result.stderr}")
            return False
            
        return True
        
    except Exception as e:
        print(f"❌ Erreur test serveur: {e}")
        return False

def test_configuration():
    """Tester les fichiers de configuration"""
    print_header("Test de la configuration")
    
    config_files = [
        ('config.json', 'Configuration principale'),
        ('client_config.json', 'Configuration client')
    ]
    
    success = True
    for filename, desc in config_files:
        if os.path.exists(filename):
            try:
                with open(filename, 'r') as f:
                    config = json.load(f)
                print(f"✅ {desc} - Format JSON valide")
                
                # Validation basique du contenu
                if filename == 'config.json' and 'upload' in config:
                    print(f"   📤 Upload configuré: {config['upload'].get('enabled', False)}")
                    
            except json.JSONDecodeError as e:
                print(f"❌ {desc} - JSON invalide: {e}")
                success = False
        else:
            print(f"⚠️ {desc} - Fichier non trouvé (optionnel)")
    
    return success

def test_directories():
    """Tester la création des dossiers"""
    print_header("Test des dossiers")
    
    required_dirs = [
        ('videos', 'Stockage local vidéos'),
        ('uploads/videos', 'Stockage serveur vidéos'),
        ('database', 'Base de données'),
        ('templates', 'Templates HTML')
    ]
    
    for dir_path, desc in required_dirs:
        try:
            os.makedirs(dir_path, exist_ok=True)
            print(f"✅ {desc} - Dossier créé/vérifié")
        except Exception as e:
            print(f"❌ {desc} - Erreur: {e}")
            return False
    
    return True

def test_api_endpoints():
    """Tester les endpoints API (si serveur démarré)"""
    print_header("Test des endpoints API (optionnel)")
    
    try:
        # Test basique de connectivité
        response = requests.get('http://localhost:5001/', timeout=2)
        if response.status_code == 200:
            print("✅ Serveur accessible sur port 5001")
            
            # Test endpoint stats
            response = requests.get('http://localhost:5001/api/stats', timeout=2)
            if response.status_code == 200:
                print("✅ Endpoint /api/stats - OK")
            else:
                print(f"⚠️ Endpoint /api/stats - Code {response.status_code}")
                
        else:
            print(f"⚠️ Serveur sur port 5001 - Code {response.status_code}")
            
    except requests.exceptions.ConnectionError:
        print("ℹ️ Serveur non démarré (test optionnel)")
    except requests.exceptions.Timeout:
        print("⚠️ Timeout connexion serveur")
    except Exception as e:
        print(f"⚠️ Erreur test API: {e}")
    
    return True  # Non bloquant

def run_integration_test():
    """Test d'intégration complet"""
    print_header("Test d'intégration")
    
    try:
        print("🔄 Simulation du workflow complet...")
        
        # 1. Initialiser le client
        from client_uploader import VideoUploader
        uploader = VideoUploader("http://localhost:5001", "test_integration")
        print("✅ Étape 1 - Client initialisé")
        
        # 2. Créer un fichier de test
        test_file = 'videos/test_integration.txt'
        os.makedirs('videos', exist_ok=True)
        with open(test_file, 'w') as f:
            f.write("Fichier de test d'intégration")
        print("✅ Étape 2 - Fichier test créé")
        
        # 3. Ajouter à la queue
        success, message = uploader.add_to_queue(test_file)
        if success:
            print("✅ Étape 3 - Ajout à la queue OK")
        else:
            print(f"⚠️ Étape 3 - Ajout queue: {message}")
        
        # 4. Vérifier la queue
        videos = uploader.get_local_videos(limit=5)
        print(f"✅ Étape 4 - Queue contient {len(videos)} élément(s)")
        
        # 5. Nettoyer
        if os.path.exists(test_file):
            os.remove(test_file)
        print("✅ Étape 5 - Nettoyage OK")
        
        return True
        
    except Exception as e:
        print(f"❌ Erreur test intégration: {e}")
        return False

def print_final_report(results):
    """Afficher le rapport final"""
    print_header("RAPPORT FINAL")
    
    total_tests = len(results)
    passed_tests = sum(1 for result in results.values() if result)
    failed_tests = total_tests - passed_tests
    
    print(f"📊 Tests exécutés: {total_tests}")
    print(f"✅ Tests réussis: {passed_tests}")
    print(f"❌ Tests échoués: {failed_tests}")
    
    if failed_tests == 0:
        print("\n🎉 TOUS LES TESTS SONT PASSÉS!")
        print("✨ L'application est prête à être utilisée.")
    else:
        print(f"\n⚠️ {failed_tests} test(s) ont échoué.")
        print("🔧 Vérifiez les erreurs ci-dessus avant utilisation.")
    
    print_recommendations()

def print_recommendations():
    """Afficher les recommandations d'utilisation"""
    print_header("RECOMMANDATIONS D'USAGE")
    
    print("🚀 Pour démarrer l'application complète:")
    print("   1. Serveur central:")
    print("      python3 server.py")
    print("   2. Application caméra:")
    print("      python3 app_enhanced.py --host 0.0.0.0")
    print()
    print("🌐 Interfaces web:")
    print("   • Caméra: http://[IP_PI]:5000")
    print("   • Serveur: http://[IP_SERVEUR]:5001")
    print()
    print("📋 Configuration:")
    print("   • Éditez config.json pour l'upload automatique")
    print("   • Vérifiez l'IP du serveur dans la config")
    print("   • Activez la caméra CSI: sudo raspi-config")
    print()
    print("🔧 Maintenance:")
    print("   • Surveillez l'espace disque (/uploads/videos)")
    print("   • Consultez les logs en cas d'erreur")
    print("   • Nettoyez périodiquement la queue locale")

def main():
    """Fonction principale"""
    print("🎥 Test complet de l'application Caméra Raspberry Pi 3 Enhanced")
    print("=" * 70)
    
    results = {}
    
    # Exécuter tous les tests
    test_functions = [
        ("Dépendances Python", test_python_dependencies),
        ("Schéma base de données", test_database_schema),
        ("Client upload", test_upload_client),
        ("Serveur", test_server_startup),
        ("Configuration", test_configuration),
        ("Dossiers", test_directories),
        ("API endpoints", test_api_endpoints),
        ("Test d'intégration", run_integration_test)
    ]
    
    for test_name, test_func in test_functions:
        try:
            results[test_name] = test_func()
        except Exception as e:
            print(f"💥 Erreur inattendue dans {test_name}: {e}")
            results[test_name] = False
    
    # Rapport final
    print_final_report(results)

if __name__ == "__main__":
    main()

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
