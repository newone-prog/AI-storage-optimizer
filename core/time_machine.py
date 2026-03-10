import sqlite3
import os
import time
from core.db_tracker import StorageTelemetryDB
from utils.logger import get_logger

logger = get_logger("TimeMachine")

class StorageTimeMachine:
    """
    Analyzes historical data to find growth trends and specific culprits.
    Performs 'Differential Scans' between two points in time.
    """
    
    def __init__(self):
        self.db_tracker = StorageTelemetryDB()

    def get_growth_report(self, days=7):
        """Calculates storage growth over the last N days."""
        try:
            with sqlite3.connect(self.db_tracker.db_file) as conn:
                cursor = conn.cursor()
                limit_ts = time.time() - (days * 86400)
                
                # Get oldest and newest snapshots within range
                cursor.execute('''
                    SELECT total_c_used, timestamp FROM storage_snapshots 
                    WHERE timestamp >= ? ORDER BY timestamp ASC LIMIT 1
                ''', (limit_ts,))
                oldest = cursor.fetchone()
                
                cursor.execute('''
                    SELECT total_c_used, timestamp FROM storage_snapshots 
                    ORDER BY timestamp DESC LIMIT 1
                ''', )
                newest = cursor.fetchone()
                
                if oldest and newest:
                    delta = newest[0] - oldest[0]
                    return {
                        "growth_gb": delta,
                        "days": (newest[1] - oldest[1]) / 86400,
                        "start_size": oldest[0],
                        "end_size": newest[0]
                    }
                return None
        except Exception as e:
            logger.error(f"Time Machine failed to generate growth report: {e}")
            return None

    def find_culprits(self):
        """Compares app usage snapshots to find the fastest growing application."""
        try:
            with sqlite3.connect(self.db_tracker.db_file) as conn:
                cursor = conn.cursor()
                
                # Get apps and their sizes from 24h ago vs now
                yesterday = time.time() - 86400
                
                cursor.execute('''
                    SELECT app_name, size_bytes FROM app_usage 
                    WHERE timestamp >= ? GROUP BY app_name ORDER BY timestamp ASC
                ''', (yesterday,))
                old_apps = dict(cursor.fetchall())
                
                cursor.execute('''
                    SELECT app_name, size_bytes FROM app_usage 
                    GROUP BY app_name ORDER BY timestamp DESC
                ''')
                new_apps = dict(cursor.fetchall())
                
                growth_list = []
                for app, new_size in new_apps.items():
                    old_size = old_apps.get(app, new_size) # Fallback to current size if first seen
                    diff = new_size - old_size
                    if diff > 0:
                        growth_list.append((app, diff))
                
                return sorted(growth_list, key=lambda x: x[1], reverse=True)
        except Exception as e:
            logger.error(f"Time Machine failed to identify culprits: {e}")
            return []

    def get_timeline_data(self, limit=10):
        """Returns raw historical data for the Timeline Chart."""
        try:
            with sqlite3.connect(self.db_tracker.db_file) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT timestamp, total_c_used FROM storage_snapshots 
                    ORDER BY timestamp DESC LIMIT ?
                ''', (limit,))
                data = cursor.fetchall()
                # Return in ascending order for charting
                return sorted(data, key=lambda x: x[0])
        except Exception:
            return []
