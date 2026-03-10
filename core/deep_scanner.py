import os
try:
    import xxhash
    HAS_XXHASH = True
except ImportError:
    import hashlib
    HAS_XXHASH = False

from utils.logger import get_logger

logger = get_logger("DeepScanner")

class DeepScanner:
    """Advanced FileSystem engine for duplicates and anomalies."""
    
    def __init__(self):
        self.large_file_threshold = 50 * 1024 * 1024 # 50 MB
        
    def hash_file(self, filepath: str, chunk_size=8192) -> str:
        """Fast hash using xxHash if available, otherwise fallback to MD5."""
        if HAS_XXHASH:
            h = xxhash.xxh64()
        else:
            h = hashlib.md5()
            
        try:
            with open(filepath, 'rb') as f:
                while chunk := f.read(chunk_size):
                    h.update(chunk)
            return h.hexdigest()
        except Exception:
            return None

    def scan_for_large_orphans(self, search_paths: list) -> list:
        """Finds massive files that might be forgotten ISOs or Model Weights."""
        logger.info("Scanning for large files / anomalies...")
        orphans = []
        target_exts = {'.iso', '.zip', '.rar', '.safetensors', '.bin', '.mp4'}
        
        for root_dir in search_paths:
            if not os.path.exists(root_dir):
                continue
                
            for root, _, files in os.walk(root_dir):
                for f in files:
                    ext = os.path.splitext(f)[1].lower()
                    if ext in target_exts:
                        fp = os.path.join(root, f)
                        try:
                            size = os.path.getsize(fp)
                            if size > self.large_file_threshold:
                                orphans.append({"path": fp, "size": size, "type": "Gigantic Archive / Media"})
                        except:
                            pass
        return orphans
        
    def scan_duplicates(self, search_paths: list) -> list:
        """Finds duplicate files based strictly on fast hashing of large files."""
        # This can be slow, normally driven by an explicit UI toggle.
        logger.info("Deep scanning for large duplicates...")
        hash_map = {}
        duplicates = []
        
        for root_dir in search_paths:
            if not os.path.exists(root_dir): continue
            
            for root, _, files in os.walk(root_dir):
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        size = os.path.getsize(fp)
                        if size > self.large_file_threshold:
                            file_hash = self.hash_file(fp)
                            if not file_hash: continue
                            
                            if file_hash in hash_map:
                                duplicates.append({
                                    "original": hash_map[file_hash],
                                    "duplicate": fp,
                                    "size": size
                                })
                            else:
                                hash_map[file_hash] = fp
                    except:
                        pass
        return duplicates
