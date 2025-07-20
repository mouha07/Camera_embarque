-- 🎥 Schema de base de données pour Caméra Raspberry Pi 3
-- Version: SQLite (simple pour prototype)

-- Table des agents (caméras/utilisateurs)
CREATE TABLE
IF NOT EXISTS agents
(
    id VARCHAR
(100) PRIMARY KEY,
    name VARCHAR
(255) NOT NULL,
    location VARCHAR
(255),
    last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR
(50) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table principale des vidéos
CREATE TABLE
IF NOT EXISTS videos
(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    filename VARCHAR
(255) NOT NULL,
    original_filename VARCHAR
(255),
    file_path VARCHAR
(500) NOT NULL,
    file_url VARCHAR
(500),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    duration INTEGER DEFAULT 0,
    file_size BIGINT DEFAULT 0,
    resolution VARCHAR
(20),
    fps INTEGER DEFAULT 15,
    agent_id VARCHAR
(100) NOT NULL,
    status VARCHAR
(50) DEFAULT 'local',
    upload_date TIMESTAMP,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY
(agent_id) REFERENCES agents
(id)
);

-- Index pour optimisation des requêtes
CREATE INDEX
IF NOT EXISTS idx_videos_agent_id ON videos
(agent_id);
CREATE INDEX
IF NOT EXISTS idx_videos_status ON videos
(status);
CREATE INDEX
IF NOT EXISTS idx_videos_timestamp ON videos
(timestamp);
CREATE INDEX
IF NOT EXISTS idx_agents_status ON agents
(status);

-- Données d'exemple
INSERT OR
IGNORE INTO agents (id, name, location, status)
VALUES
    ('pi_camera_01', 'Raspberry Pi Caméra 01', 'Bureau Principal', 'active'),
    ('pi_camera_02', 'Raspberry Pi Caméra 02', 'Atelier', 'active'),
    ('pi_camera_test', 'Caméra de Test', 'Laboratoire', 'testing');

-- Données d'exemple vidéos (pour tests)
INSERT OR
IGNORE INTO videos (filename, file_path, agent_id, status, duration, file_size)
VALUES
    ('video_20241217_140000.mp4', '/uploads/videos/video_20241217_140000.mp4', 'pi_camera_01', 'uploaded', 120, 15728640),
    ('video_20241217_141500.mp4', '/uploads/videos/video_20241217_141500.mp4', 'pi_camera_01', 'uploaded', 95, 12582912),
    ('video_20241217_143000.mp4', '/uploads/videos/video_20241217_143000.mp4', 'pi_camera_02', 'local', 180, 23068672);

-- Vue pour statistiques rapides
CREATE VIEW
IF NOT EXISTS video_stats AS
SELECT
    agent_id,
    COUNT(*) as total_videos,
    SUM(file_size) as total_size_bytes,
    ROUND(SUM(file_size) / 1024.0 / 1024.0, 2) as total_size_mb,
    SUM(duration) as total_duration_seconds,
    COUNT(CASE WHEN status = 'uploaded' THEN 1 END) as uploaded_count,
    COUNT(CASE WHEN status = 'local' THEN 1 END) as local_count,
    COUNT(CASE WHEN status = 'error' THEN 1 END) as error_count
FROM videos
GROUP BY agent_id;
