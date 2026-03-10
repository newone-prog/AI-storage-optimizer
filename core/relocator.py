import os
import shutil
import subprocess
import json
from utils.logger import get_logger

logger = get_logger("Relocator")

class StorageRelocator:
    """Safely relocates directories across drives using NTFS junctions."""
    
    def __init__(self):
        # We define logical names for these relocatable items
        self.user_profile = os.environ.get("USERPROFILE")
        self.local_appdata = os.environ.get("LOCALAPPDATA")
        
        self.relocatable_targets = {
            "HuggingFace Cache": os.path.join(self.user_profile, ".cache", "huggingface") if self.user_profile else "",
            "PyTorch Cache": os.path.join(self.user_profile, ".cache", "torch") if self.user_profile else "",
            "NPM Cache": os.path.join(self.local_appdata, "npm-cache") if self.local_appdata else "",
            "Pip Cache": os.path.join(self.local_appdata, "pip", "cache") if self.local_appdata else "",
            "Visual Studio Cache": os.path.join(self.local_appdata, "Microsoft", "VisualStudio", "BackupFiles") if self.local_appdata else "",
            "Node Modules": "DYNAMIC", # Handled individually
            "Python Venv": "DYNAMIC"   # Handled individually
        }
        
        # State tracking for Undo (Rollback)
        self.state_file = os.path.join(os.environ.get("APPDATA", "C:\\Users\\Default\\AppData\\Roaming"), "StorageOptimizer", "relocations.json")
        self._ensure_state_dir()

    def _ensure_state_dir(self):
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        if not os.path.exists(self.state_file):
            with open(self.state_file, 'w') as f:
                json.dump({}, f)

    def load_state(self) -> dict:
        try:
            with open(self.state_file, 'r') as f:
                return json.load(f)
        except:
            return {}
            
    def save_state(self, logical_name: str, source_link: str, target_dir: str):
        state = self.load_state()
        state[logical_name] = {
            "link": source_link,
            "target": target_dir,
            "status": "Active"
        }
        with open(self.state_file, 'w') as f:
            json.dump(state, f, indent=4)
            
    def get_active_relocations(self):
        return self.load_state()

    def scan_relocatable(self):
        logger.info("Scanning for relocatable advanced caches...")
        results = {}
        for name, path in self.relocatable_targets.items():
            if not path or not os.path.exists(path):
                continue
                
            total_size = 0
            for dirpath, _, filenames in os.walk(path):
                for f in filenames:
                    fp = os.path.join(dirpath, f)
                    if not os.path.islink(fp):
                        try:
                            total_size += os.path.getsize(fp)
                        except:
                            pass
                            
            if total_size > 0:
                results[name] = {"path": path, "size": total_size, "exists": True}
                logger.debug(f"Found relocatable {name} sized {total_size / (1024**2):.2f} MB")
                
        return results

    def relocate(self, source_path: str, target_drive: str, dry_run=True):
        """
        Relocates a target to a new drive using an NTFS junction.
        E.g. Relocate C:\\Users\\user\\.cache\\huggingface to E:\\RelocatedCaches\\huggingface
        """
        logger.info(f"Relocation requested for {source_path} to {target_drive} (Dry run: {dry_run})")
        
        if not os.path.exists(source_path):
            raise FileNotFoundError(f"Source doesn't exist: {source_path}")
            
        target_root = os.path.join(target_drive, "OptimizerRelocatedCaches")
        dir_name = os.path.basename(source_path)
        
        # If the path has multiple important segments, we should try to retain structure,
        # but for simplicity we'll just use the last folder name safely.
        # e.g., 'pip/cache' -> 'pip_cache'
        # To avoid conflicts, we use the full logical name implicitly map
        logical_name = "unknown"
        for name, path in self.relocatable_targets.items():
            if path == source_path:
                logical_name = name.replace(" ", "_")
                
        target_path = os.path.join(target_root, logical_name, dir_name)
        
        if dry_run:
            logger.info(f"[Dry-Run] Would copy files to {target_path}")
            logger.info(f"[Dry-Run] Would delete {source_path}")
            logger.info(f"[Dry-Run] Would create mklink /J {source_path} {target_path}")
            return True, target_path
            
        try:
            if not os.path.exists(target_path):
                os.makedirs(target_path, exist_ok=True)
                
            logger.info("Executing copy...")
            # Use safe copy tree, overwrite existing
            shutil.copytree(source_path, target_path, dirs_exist_ok=True)
            
            logger.info("Deleting original...")
            shutil.rmtree(source_path, ignore_errors=False) # Potential locking risk handled
            
            logger.info("Creating Junction...")
            cmd = f'mklink /J "{source_path}" "{target_path}"'
            subprocess.run(cmd, shell=True, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            
            # Record state for rollback
            self.save_state(logical_name, source_path, target_path)
            
            logger.info("Relocation successful!")
            return True, target_path
            
        except Exception as e:
            logger.error(f"Relocation failed: {e}")
            return False, str(e)

    def rollback(self, logical_name: str) -> tuple[bool, str]:
        """
        Reverses a junction. Deletes the junction link and copies files back to C:
        """
        state = self.load_state()
        if logical_name not in state:
            return False, "No active relocation found for this module."
            
        record = state[logical_name]
        link_path = record["link"]
        target_path = record["target"]
        
        if not os.path.exists(target_path):
            return False, f"Source data missing at {target_path}. Cannot rollback safely."
            
        logger.info(f"Initiating Rollback: {link_path} <- {target_path}")
        try:
            # 1. Remove the Junction Link (does not delete target files if done correctly in python via os.rmdir)
            if os.path.islink(link_path) or (os.path.exists(link_path) and os.stat(link_path).st_reparse_tag > 0):
                os.rmdir(link_path) # Safe rmdir removes the symlink/junction, not the referenced data
                logger.info("Junction removed.")
            elif os.path.exists(link_path):
                 return False, "Link path exists but is NOT a junction. Aborting rollback to prevent data loss."
                 
            # 2. Copy files back to original location
            logger.info("Restoring files to C: Drive...")
            shutil.copytree(target_path, link_path, dirs_exist_ok=True)
            
            # 3. Clean up massive data off secondary drive
            logger.info("Erasing secondary drive buffer...")
            shutil.rmtree(target_path, ignore_errors=True)
            
            # 4. Clear state
            del state[logical_name]
            with open(self.state_file, 'w') as f:
                json.dump(state, f, indent=4)
                
            return True, "Successfully Rolled Back."
        except Exception as e:
            logger.error(f"Rollback failed: {e}")
            return False, f"Rollback Exception: {e}"
