import os
from utils.logger import get_logger

logger = get_logger("SecurityScanner")

class SecurityScanner:
    """Read-only analysis of system health and potential malware persistence."""
    
    def __init__(self):
        self.user_startup = os.path.join(os.environ.get("APPDATA", ""), 
                                        "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
        self.common_startup = os.path.join(os.environ.get("PROGRAMDATA", ""), 
                                        "Microsoft", "Windows", "Start Menu", "Programs", "Startup")

    def analyze_startup_anomalies(self) -> list:
        """Finds weird files executing at boot."""
        logger.info("Scanning Autostart persistence (Startup folder)")
        findings = []
        
        folders_to_check = [self.user_startup, self.common_startup]
        for folder in folders_to_check:
            if not os.path.exists(folder):
                continue
                
            for root, _, files in os.walk(folder):
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        ext = os.path.splitext(f)[1].lower()
                        # LNKs are normal, but raw EXEs, VBS, or BATs in startup are yellow flags
                        if ext in ['.exe', '.vbs', '.bat', '.ps1', '.cmd']:
                            findings.append({
                                "type": "Startup Anomaly",
                                "risk": "Medium",
                                "path": fp,
                                "message": f"Raw script or executable found in Startup: {f}. This is abnormal behavior often used by mal-actors."
                            })
                    except:
                        pass
        return findings

    def find_broken_shortcuts(self, search_paths: list) -> list:
        """Finds .lnk files pointing to non-existent binaries."""
        import win32com.client
        logger.info("Scanning for broken Registry/Shortcut paths")
        broken = []
        try:
            shell = win32com.client.Dispatch("WScript.Shell")
            
            for path in search_paths:
                if not os.path.exists(path): continue
                for root, _, files in os.walk(path):
                    for f in files:
                        if f.lower().endswith(".lnk"):
                            fp = os.path.join(root, f)
                            try:
                                shortcut = shell.CreateShortCut(fp)
                                target = shortcut.Targetpath
                                if target and not os.path.exists(target):
                                    broken.append({
                                        "type": "Broken Path",
                                        "risk": "Low",
                                        "path": fp,
                                        "message": f"Broken shortcut '{f}' points to deleted target: {target}"
                                    })
                            except:
                                pass
        except Exception as e:
            logger.error(f"Failed loading WScript Shell for shortcut analysis: {e}")
            
        return broken
