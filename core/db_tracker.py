import sqlite3
import os
import time
from utils.logger import get_logger

logger = get_logger("StorageTracker")

class StorageTelemetryDB:
    """SQLite tracking for Historical Storage growth (Feeding future LSTM models)."""
    
    def __init__(self, db_path="telemetry.db"):
        appdata = os.environ.get("LOCALAPPDATA", "")
        self.db_dir = os.path.join(appdata, "StorageOptimizer")
        os.makedirs(self.db_dir, exist_ok=True)
        self.db_file = os.path.join(self.db_dir, db_path)
        self._init_db()
        
    def _init_db(self):
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.cursor()
                # Existing storage snapshots
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS storage_snapshots (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp REAL,
                        total_c_free REAL,
                        total_c_used REAL,
                        scan_freeable_temp REAL,
                        dev_env_size REAL
                    )
                ''')
                # Application-specific storage usage
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS app_usage (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp REAL,
                        app_name TEXT,
                        storage_path TEXT,
                        size_bytes INTEGER
                    )
                ''')
                # System-wide metrics (Digital Twin context)
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS system_metrics (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        timestamp REAL,
                        cpu_percent REAL,
                        gpu_percent REAL,
                        ram_used_gb REAL,
                        disk_io_mbs REAL
                    )
                ''')
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to initialize telemetry DB: {e}")

    def log_snapshot(self, c_free_gb: float, c_used_gb: float, temp_gb: float, dev_gb: float):
        """Records a point in time for LSTM forecasting."""
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO storage_snapshots (timestamp, total_c_free, total_c_used, scan_freeable_temp, dev_env_size)
                    VALUES (?, ?, ?, ?, ?)
                ''', (time.time(), c_free_gb, c_used_gb, temp_gb, dev_gb))
                conn.commit()
                logger.info("Storage telemetry snapshot recorded.")
        except Exception as e:
            logger.error(f"Failed to log snapshot: {e}")

    def log_app_usage(self, app_name: str, storage_path: str, size_bytes: int):
        """Records storage usage for a specific application."""
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO app_usage (timestamp, app_name, storage_path, size_bytes)
                    VALUES (?, ?, ?, ?)
                ''', (time.time(), app_name, storage_path, size_bytes))
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to log app usage: {e}")

    def log_system_metrics(self, cpu: float, gpu: float, ram: float, io: float):
        """Records system-wide metrics for behavioral modeling."""
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO system_metrics (timestamp, cpu_percent, gpu_percent, ram_used_gb, disk_io_mbs)
                    VALUES (?, ?, ?, ?, ?)
                ''', (time.time(), cpu, gpu, ram, io))
                conn.commit()
        except Exception as e:
            logger.error(f"Failed to log system metrics: {e}")

    def get_latest_metrics(self):
        """Retrieves the most recent system metrics for UI / Digital Twin."""
        try:
            with sqlite3.connect(self.db_file) as conn:
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM system_metrics ORDER BY timestamp DESC LIMIT 1')
                return cursor.fetchone()
        except Exception:
            return None
