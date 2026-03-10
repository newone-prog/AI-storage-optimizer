import os
from utils.logger import get_logger

logger = get_logger("DevMode")

class DevScanner:
    def __init__(self):
        self.drives = [d + ":\\" for d in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(d + ":\\")]
        
    def find_large_dev_folders(self, search_path="C:\\Users"):
        """Scans for large node_modules or Python venvs"""
        logger.info(f"Scanning for dev modules in {search_path}...")
        results = []
        try:
            for root, dirs, files in os.walk(search_path, topdown=True):
                # Ignore some paths to speed up
                if 'AppData' in dirs:
                    dirs.remove('AppData')
                    
                for d in dirs:
                    if d == "node_modules" or d == ".venv" or d == "venv":
                        target_dir = os.path.join(root, d)
                        size = self.get_dir_size(target_dir)
                        if size > 100 * 1024 * 1024: # > 100 MB
                            results.append({"path": target_dir, "size": size})
                            logger.info(f"Found large dev folder: {target_dir} ({size / (1024**3):.2f} GB)")
        except Exception as e:
            logger.error(f"Error scanning dev folders: {e}")
            
        return results

    def get_dir_size(self, path):
        total_size = 0
        try:
            for dirpath, _, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    if not os.path.islink(fp):
                        total_size += os.path.getsize(fp)
        except Exception:
            pass
        return total_size
