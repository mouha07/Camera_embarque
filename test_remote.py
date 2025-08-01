#!/usr/bin/env python3
"""
🧪 Test du système de contrôle à distance
Validation : Connexion Pi + Contrôle + Interface web
"""

import requests
import json
import time
import threading
from datetime import datetime

# Configuration de test
SERVERS = {
    "remote_server": {
        "url": "http://localhost:5001",
        "name": "Serveur de contrôle"
    },
    "pi_camera": {
        "url": "http://localhost:5000", 
        "name": "Raspberry Pi (simulé)"
    }
}

def test_color(text, color="green"):
    """Affichage coloré pour les tests"""
    colors = {
        "green": "\033[92m",
        "red": "\033[91m",
        "yellow": "\033[93m",
        "blue": "\033[94m",
        "purple": "\033[95m",
        "cyan": "\033[96m",
        "end": "\033[0m"
    }
    return f"{colors.get(color, '')}{text}{colors['end']}"

def test_server_connection(server_name, url):
    """Test la connexion à un serveur"""
    print(f"\n🔗 Test connexion: {server_name}")
    print(f"   URL: {url}")
    
    try:
        response = requests.get(url, timeout=3)
        if response.status_code == 200:
            print(test_color(f"   ✅ {server_name} accessible", "green"))
            return True
        else:
            print(test_color(f"   ❌ {server_name} erreur HTTP {response.status_code}", "red"))
            return False
    except requests.exceptions.ConnectionError:
        print(test_color(f"   ❌ {server_name} inaccessible", "red"))
        return False
    except requests.exceptions.Timeout:
        print(test_color(f"   ⏱️ {server_name} timeout", "yellow"))
        return False
    except Exception as e:
        print(test_color(f"   ❌ {server_name} erreur: {e}", "red"))
        return False

def test_pi_api(base_url):
    """Test l'API du Raspberry Pi"""
    print(f"\n📡 Test API Raspberry Pi: {base_url}")
    
    endpoints = [
        ("/api/info", "GET", "Informations"),
        ("/api/status", "GET", "Statut"),
        ("/api/start", "POST", "Démarrer enregistrement"),
        ("/api/stop", "POST", "Arrêter enregistrement")
    ]
    
    results = {}
    
    for endpoint, method, description in endpoints:
        try:
            url = f"{base_url}{endpoint}"
            
            if method == "GET":
                response = requests.get(url, timeout=5)
            else:
                response = requests.post(url, timeout=5)
            
            if response.status_code == 200:
                data = response.json()
                results[endpoint] = data
                print(test_color(f"   ✅ {description}: OK", "green"))
                
                # Afficher détails pour certains endpoints
                if endpoint == "/api/status":
                    status = data.get('status', {})
                    recording = status.get('recording', False)
                    print(f"      📊 Enregistrement: {'🔴 Actif' if recording else '⚪ Inactif'}")
                    if status.get('current_file'):
                        print(f"      📁 Fichier: {status['current_file']}")
                
            else:
                print(test_color(f"   ❌ {description}: HTTP {response.status_code}", "red"))
                results[endpoint] = None
        
        except Exception as e:
            print(test_color(f"   ❌ {description}: {e}", "red"))
            results[endpoint] = None
    
    return results

def test_server_control(server_url):
    """Test les fonctionnalités de contrôle du serveur"""
    print(f"\n🎮 Test contrôle serveur: {server_url}")
    
    # Test liste des Pi
    try:
        response = requests.get(f"{server_url}/api/pis", timeout=5)
        if response.status_code == 200:
            data = response.json()
            pis = data.get('raspberry_pis', [])
            print(test_color(f"   ✅ Liste Pi: {len(pis)} configurés", "green"))
            
            for pi in pis:
                status = "🟢 En ligne" if pi.get('online') else "🔴 Hors ligne"
                print(f"      📹 {pi['name']} ({pi['id']}): {status}")
        else:
            print(test_color(f"   ❌ Liste Pi: HTTP {response.status_code}", "red"))
    except Exception as e:
        print(test_color(f"   ❌ Liste Pi: {e}", "red"))
    
    # Test contrôle d'un Pi (si disponible)
    pi_id = "pi_camera_01"  # Pi configuré par défaut
    
    for action in ["start", "stop"]:
        try:
            response = requests.post(f"{server_url}/control/{pi_id}/{action}", timeout=5)
            if response.status_code == 200:
                data = response.json()
                success = data.get('success', False)
                status = "✅ Succès" if success else "❌ Échec"
                message = data.get('message', data.get('error', 'Pas de message'))
                print(test_color(f"   {status} Contrôle {action}: {message}", "green" if success else "yellow"))
            else:
                print(test_color(f"   ❌ Contrôle {action}: HTTP {response.status_code}", "red"))
        except Exception as e:
            print(test_color(f"   ❌ Contrôle {action}: {e}", "red"))
        
        time.sleep(1)  # Pause entre les actions

def test_stream_access(server_url, pi_id="pi_camera_01"):
    """Test l'accès au streaming"""
    print(f"\n📹 Test streaming: {server_url}")
    
    try:
        stream_url = f"{server_url}/control/{pi_id}/stream"
        response = requests.get(stream_url, timeout=5, stream=True)
        
        if response.status_code == 200:
            content_type = response.headers.get('content-type', '')
            print(test_color(f"   ✅ Stream accessible", "green"))
            print(f"      📊 Content-Type: {content_type}")
            
            # Lire quelques octets pour vérifier
            chunk = next(response.iter_content(1024), None)
            if chunk:
                print(f"      📦 Données reçues: {len(chunk)} octets")
            else:
                print(test_color(f"      ⚠️ Aucune donnée stream", "yellow"))
        else:
            print(test_color(f"   ❌ Stream: HTTP {response.status_code}", "red"))
    
    except Exception as e:
        print(test_color(f"   ❌ Stream: {e}", "red"))

def run_performance_test():
    """Test de performance sur les API"""
    print(f"\n⚡ Test de performance")
    
    server_url = SERVERS["remote_server"]["url"]
    
    # Test multiple requêtes
    start_time = time.time()
    success_count = 0
    total_requests = 10
    
    for i in range(total_requests):
        try:
            response = requests.get(f"{server_url}/api/pis", timeout=2)
            if response.status_code == 200:
                success_count += 1
        except:
            pass
    
    end_time = time.time()
    duration = end_time - start_time
    
    print(f"   📊 {success_count}/{total_requests} requêtes réussies")
    print(f"   ⏱️ Temps total: {duration:.2f}s")
    print(f"   ⚡ Moyenne: {duration/total_requests:.3f}s/requête")
    
    if success_count == total_requests and duration < 5:
        print(test_color("   ✅ Performance acceptable", "green"))
    else:
        print(test_color("   ⚠️ Performance dégradée", "yellow"))

def main():
    """Test principal du système"""
    print(test_color("🧪 TESTS DU SYSTÈME DE CONTRÔLE À DISTANCE", "cyan"))
    print("=" * 60)
    
    # Test 1: Connexion aux serveurs
    print(test_color("\n1️⃣ TESTS DE CONNEXION", "blue"))
    server_statuses = {}
    
    for key, server in SERVERS.items():
        server_statuses[key] = test_server_connection(server["name"], server["url"])
    
    # Test 2: API Raspberry Pi (si accessible)
    if server_statuses.get("pi_camera"):
        print(test_color("\n2️⃣ TESTS API RASPBERRY PI", "blue"))
        pi_results = test_pi_api(SERVERS["pi_camera"]["url"])
    else:
        print(test_color("\n2️⃣ RASPBERRY PI INACCESSIBLE - Tests ignorés", "yellow"))
    
    # Test 3: Contrôle depuis le serveur
    if server_statuses.get("remote_server"):
        print(test_color("\n3️⃣ TESTS CONTRÔLE SERVEUR", "blue"))
        test_server_control(SERVERS["remote_server"]["url"])
        
        print(test_color("\n4️⃣ TESTS STREAMING", "blue"))
        test_stream_access(SERVERS["remote_server"]["url"])
        
        print(test_color("\n5️⃣ TESTS PERFORMANCE", "blue"))
        run_performance_test()
    else:
        print(test_color("\n3️⃣ SERVEUR INACCESSIBLE - Tests ignorés", "yellow"))
    
    # Résumé
    print(test_color("\n📋 RÉSUMÉ DES TESTS", "purple"))
    print("=" * 40)
    
    total_servers = len(SERVERS)
    online_servers = sum(server_statuses.values())
    
    print(f"🖥️ Serveurs en ligne: {online_servers}/{total_servers}")
    
    if online_servers == total_servers:
        print(test_color("✅ Système opérationnel", "green"))
    elif online_servers > 0:
        print(test_color("⚠️ Système partiellement opérationnel", "yellow"))
    else:
        print(test_color("❌ Système hors ligne", "red"))
    
    print(f"\n💡 Conseils:")
    
    if not server_statuses.get("pi_camera"):
        print("   • Démarrer le Raspberry Pi: python app_remote.py")
    
    if not server_statuses.get("remote_server"):
        print("   • Démarrer le serveur: python server_remote.py")
    
    print("   • Interface web: http://localhost:5001")
    print("   • API Pi direct: http://localhost:5000/api/")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(test_color("\n\n🛑 Tests interrompus par l'utilisateur", "yellow"))
    except Exception as e:
        print(test_color(f"\n\n❌ Erreur durant les tests: {e}", "red"))
