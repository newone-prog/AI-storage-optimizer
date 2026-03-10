import os
import psutil
import time
from core.db_tracker import StorageTelemetryDB
from utils.logger import get_logger

logger = get_logger("DigitalTwin")

class PCStateTwin:
    """
    Digital Twin representation of the user's PC.
    Tracks hardware patterns and application storage ownership.
    """
    
    def __init__(self):
        self.db = StorageTelemetryDB()
        self.app_map = {
            "Chrome": [os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "User Data")],
            "Discord": [os.path.join(os.environ.get("LOCALAPPDATA", ""), "discord")],
            "VS Code": [os.path.join(os.environ.get("APPDATA", ""), "Code")],
            "NVIDIA": [os.path.join(os.environ.get("LOCALAPPDATA", ""), "NVIDIA")],
            "Steam": [os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Steam")]
        }

    def capture_system_state(self):
        """Captures current CPU, RAM, Disk IO, and GPU usage (if possible)."""
        try:
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().used / (1024**3)
            # Simplified Disk IO - just the delta for simplicity in this version
            io = psutil.disk_io_counters().read_bytes + psutil.disk_io_counters().write_bytes
            io_mb = io / (1024**2)
            
            # Placeholder for GPU - requires specific libs like GPUtil or pynvml
            gpu = 0.0 
            
            self.db.log_system_metrics(cpu, gpu, ram, io_mb)
            logger.info(f"Digital Twin captured state: CPU {cpu}%, RAM {ram:.2f}GB")
        except Exception as e:
            logger.error(f"Failed to capture system state: {e}")

    def capture_app_storage(self):
        """Calculates storage footprint for tracked applications."""
        for app_name, paths in self.app_map.items():
            total_size = 0
            for path in paths:
                if os.path.exists(path):
                    total_size += self._get_dir_size(path)
            
            if total_size > 0:
                self.db.log_app_usage(app_name, str(paths), total_size)
                logger.info(f"Digital Twin tracked: {app_name} usage is {total_size / (1024**2):.2f} MB")

    def _get_dir_size(self, path):
        """Helper to get directory size quickly."""
        total = 0
        try:
            with os.scandir(path) as it:
                for entry in it:
                    if entry.is_file():
                        total += entry.stat().st_size
                    elif entry.is_dir():
                        total += self._get_dir_size(entry.path)
        except (PermissionError, OSError):
            pass
        return total

    def get_behavioral_score(self):
        """
        Analyzes recent telemetry to generate a 'System Calmness' score.
        High IO + High CPU = System is busy, avoid heavy optimization.
        """
        metrics = self.db.get_latest_metrics()
        if not metrics:
            return 1.0 # Default calm
            
        # timestamp, cpu, gpu, ram, io
        _, ts, cpu, gpu, ram, io = metrics
        
        # Heuristic: If CPU > 70% or IO is high, system is busy
        if cpu > 70 or io > 500: # 500MB+ IO
            return 0.2 # "Aggressive" - not a good time
        return 0.8 # "Steady"
