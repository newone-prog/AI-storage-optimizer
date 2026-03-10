import os
import hashlib
try:
    import requests
    HAS_REQ = True
except ImportError:
    HAS_REQ = False
from utils.logger import get_logger

logger = get_logger("CloudIntel")

class CloudIntelligence:
    """Privacy-first hash-based cloud intelligence (VirusTotal simulated/API)"""
    
    def __init__(self, api_key=None):
        self.api_key = api_key
        # We only upload Hashes, NEVER user files.
        
    def get_sha256(self, filepath: str) -> str:
        h = hashlib.sha256()
        try:
            with open(filepath, 'rb') as f:
                while chunk := f.read(8192):
                    h.update(chunk)
            return h.hexdigest()
        except:
            return None
            
    def query_reputation(self, filepath: str) -> dict:
        """Securely queries file reputation without transferring data."""
        hash_val = self.get_sha256(filepath)
        if not hash_val:
            return {"status": "error", "message": "Failed to hash file."}
            
        logger.info(f"Querying reputation for hash: {hash_val[:8]}...")
        
        if self.api_key and HAS_REQ:
            # Reaching out to VirusTotal API for real
            try:
                headers = {"x-apikey": self.api_key}
                resp = requests.get(f"https://www.virustotal.com/api/v3/files/{hash_val}", headers=headers, timeout=5)
                if resp.status_code == 200:
                    data = resp.json()
                    stats = data['data']['attributes']['last_analysis_stats']
                    malicious = stats['malicious']
                    return {
                        "status": "success", 
                        "malicious_hits": malicious,
                        "risk": "High" if malicious > 0 else "Low"
                    }
                else:
                    return {"status": "error", "message": "API Quota/Error"}
            except:
                return {"status": "error", "message": "Network error"}
        else:
            # Simulated local reputation engine (offline)
            # In a real build, we map against a static offline sqlite DB of known threats
            # For this architecture, we just simulate safe detection.
            return {
                "status": "simulated",
                "malicious_hits": 0,
                "risk": "Low",
                "message": "Simulated Safe"
            }
