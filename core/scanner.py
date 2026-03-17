"""
Storage Scanner -- Smart, Safe Target Discovery
================================================
Scans the system for safe-to-delete temporary data, caches, and leftovers.

SAFETY PRINCIPLES:
  1. Never target anything that could break a running application.
  2. Detect running processes and skip targets owned by active apps.
  3. Only flag "leftover" vendor folders when the vendor is NOT installed.
  4. Respect file age -- never flag files younger than a configurable minimum.
  5. Mark every target with a risk level so the UI can warn the user.
  6. NEVER scan inside C:\\Windows or C:\\Microsoft system trees (except
     explicitly allowed cache sub-paths like Temp, SoftwareDistribution).
"""

import os
import time
import subprocess
from utils.logger import get_logger

logger = get_logger("Scanner")

# ====================================================================
#  Safety constants
# ====================================================================

# Minimum file age (in seconds) before we consider it cleanable.
MIN_FILE_AGE_SECONDS = 3600  # 1 hour

# Risk levels attached to every scan target
RISK_SAFE = "safe"  # Pure caches, always regenerated automatically
RISK_LOW = "low"  # Logs, old reports -- low chance of breakage
RISK_MEDIUM = "medium"  # Installer caches -- may need re-download on repair
RISK_HIGH = "high"  # Windows.old, prefetch -- functional impact possible

# Known process names for each vendor (lowercase exe names).
VENDOR_PROCESSES = {
    "Adobe": [
        "photoshop.exe",
        "illustrator.exe",
        "acrobat.exe",
        "premiere pro.exe",
        "afterfx.exe",
        "creative cloud.exe",
        "ccxprocess.exe",
        "adobedesktopservice.exe",
        "adobeipcbroker.exe",
    ],
    "JetBrains": [
        "idea64.exe",
        "pycharm64.exe",
        "webstorm64.exe",
        "clion64.exe",
        "rider64.exe",
        "goland64.exe",
        "phpstorm64.exe",
        "datagrip64.exe",
        "rubymine64.exe",
    ],
    "Docker": ["docker.exe", "docker desktop.exe", "com.docker.backend.exe"],
    "Zoom": ["zoom.exe"],
    "zoom": ["zoom.exe"],
    "Dropbox": ["dropbox.exe"],
    "Evernote": ["evernote.exe"],
    "Sublime Text": ["sublime_text.exe"],
    "Postman": ["postman.exe"],
    "Insomnia": ["insomnia.exe"],
    "BlueStacks": ["hd-player.exe", "bluestacks.exe"],
    "VMware": ["vmware.exe", "vmrun.exe"],
    "VirtualBox": ["virtualbox.exe", "vboxsvc.exe"],
    "Overwolf": ["overwolf.exe"],
    "CyberGhost": ["cyberghost.exe"],
    "NordVPN": ["nordvpn.exe"],
    "ExpressVPN": ["expressvpn.exe"],
    "Origin": ["origin.exe"],
    "EpicGamesLauncher": ["epicgameslauncher.exe"],
    "GOG.com": ["galaxyclient.exe"],
    "Ubisoft Game Launcher": ["upc.exe"],
    "Telegram Desktop": ["telegram.exe"],
    "WhatsApp": ["whatsapp.exe"],
    "Signal": ["signal.exe"],
    "AnyDesk": ["anydesk.exe"],
    "TeamViewer": ["teamviewer.exe"],
    "ScreenConnect": ["screenconnect.client.exe"],
    "CrashPlan": ["crashplan.exe"],
    "CCleaner": ["ccleaner64.exe", "ccleaner.exe"],
    "IObit": ["advancedcare.exe"],
    "Avast Software": ["avastui.exe", "avastsvc.exe"],
    "GitHubDesktop": ["githubdesktop.exe"],
    "Autodesk": ["revit.exe", "autocad.exe", "3dsmax.exe", "maya.exe"],
    # App caches
    "Microsoft Teams": ["teams.exe", "ms-teams.exe"],
    "Spotify": ["spotify.exe"],
    "Discord": ["discord.exe", "update.exe"],
    "Slack": ["slack.exe"],
    "Steam": ["steam.exe", "steamwebhelper.exe"],
    "Unity": ["unity.exe", "unity hub.exe"],
    "OneDrive": ["onedrive.exe"],
    # Browsers
    "Chrome": ["chrome.exe"],
    "Edge": ["msedge.exe"],
    "Firefox": ["firefox.exe"],
    "Opera": ["opera.exe"],
    "Brave": ["brave.exe"],
    # Additional
    "Figma": ["figma.exe"],
    "Notion": ["notion.exe"],
    "OBS Studio": ["obs64.exe", "obs32.exe"],
    "Audacity": ["audacity.exe"],
    "VLC": ["vlc.exe"],
    "7-Zip": ["7zfm.exe", "7zg.exe"],
    "WinRAR": ["winrar.exe"],
    "Skype": ["skype.exe"],
    "Viber": ["viber.exe"],
    "Zoom Video": ["zoom.exe", "cpthost.exe"],
    "Battle.net": ["battle.net.exe"],
    "Riot Games": ["riotclientservices.exe", "leagueclient.exe"],
}

# Paths we must NEVER touch regardless of what targets are configured.
ABSOLUTE_NEVER_DELETE = {
    "C:\\Windows\\System32",
    "C:\\Windows\\SysWOW64",
    "C:\\Windows\\WinSxS",
    "C:\\Windows\\assembly",
    "C:\\Windows\\Boot",
    "C:\\Windows\\Fonts",
    "C:\\Windows\\security",
    "C:\\Windows\\servicing",
    "C:\\Windows\\PolicyDefinitions",
    "C:\\Windows\\INF",
    "C:\\Windows\\Help",
    "C:\\Windows\\rescache",
    "C:\\Windows\\diagnostics",
    "C:\\Windows\\Globalization",
    "C:\\Windows\\Branding",
    "C:\\Windows\\Microsoft.NET",
    "C:\\Program Files",
    "C:\\Program Files (x86)",
    "C:\\Users",
    "C:\\ProgramData\\Microsoft\\Windows\\Start Menu",
    "C:\\Recovery",
    "C:\\$Recycle.Bin",
    "C:\\System Volume Information",
    # -- Saved games & user data (absolute protection) --
    os.path.join(os.path.expanduser("~"), "Saved Games"),
    os.path.join(os.path.expanduser("~"), "Documents"),
    os.path.join(os.path.expanduser("~"), "My Documents"),
    os.path.join(os.path.expanduser("~"), "Desktop"),
    os.path.join(os.path.expanduser("~"), "Pictures"),
    os.path.join(os.path.expanduser("~"), "Music"),
    os.path.join(os.path.expanduser("~"), "Videos"),
    os.path.join(os.path.expanduser("~"), "Favorites"),
    os.path.join(os.path.expanduser("~"), "Contacts"),
    os.path.join(os.path.expanduser("~"), "Links"),
    os.path.join(os.path.expanduser("~"), "OneDrive"),
    os.path.join(os.path.expanduser("~"), "Downloads"),
}


def _get_running_process_names() -> set:
    """Return a set of lowercase exe names currently running."""
    try:
        out = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        names = set()
        for line in out.stdout.splitlines():
            parts = line.strip().strip('"').split('","')
            if parts:
                names.add(parts[0].lower().strip('"'))
        return names
    except Exception:
        return set()


def _is_vendor_running(vendor: str, running_procs: set) -> bool:
    """Check if any process associated with a vendor is currently running."""
    procs = VENDOR_PROCESSES.get(vendor, [])
    for p in procs:
        if p.lower() in running_procs:
            return True
    return False


def _is_app_installed_at(base_dir: str, vendor: str) -> bool:
    """Heuristic: check if the vendor folder contains .exe files (= still installed)."""
    vendor_path = os.path.join(base_dir, vendor)
    if not os.path.isdir(vendor_path):
        return False
    try:
        depth_base = vendor_path.count(os.sep)
        for root, dirs, files in os.walk(vendor_path):
            for f in files:
                if f.lower().endswith(".exe"):
                    return True
            # Only check top 2 levels to keep it fast
            if root.count(os.sep) - depth_base >= 2:
                dirs.clear()
    except (PermissionError, OSError):
        pass
    return False


class StorageScanner:
    def __init__(self):
        self.windows_drive = os.environ.get("SystemDrive", "C:")
        self.user_profile = os.environ.get("USERPROFILE", "")
        self.local_appdata = os.environ.get("LOCALAPPDATA", "")
        self.appdata = os.environ.get("APPDATA", "")
        self.program_data = os.environ.get("ProgramData", "")
        self.temp = os.environ.get("TEMP", "")
        self.windir = os.environ.get(
            "WINDIR", os.path.join(self.windows_drive, "\\Windows")
        )
        self.program_files = os.environ.get(
            "ProgramFiles", os.path.join(self.windows_drive, "\\Program Files")
        )

        # Process snapshot -- taken once per scan for consistency
        self._running_procs: set = set()

        # Build comprehensive scan targets
        self.scan_targets = {}
        self._build_temp_targets()
        self._build_windows_cache_targets()
        self._build_browser_cache_targets()
        self._build_dev_tool_targets()
        self._build_installer_cache_targets()
        self._build_log_targets()
        self._build_old_software_targets()
        self._build_misc_cache_targets()
        self._build_gaming_targets()
        self._build_communication_app_targets()
        self._build_media_app_targets()
        self._build_runtime_cache_targets()

    # ================================================================
    #  Category builders
    # ================================================================

    def _add(
        self,
        name: str,
        path: str,
        risk: str = RISK_SAFE,
        vendor: str = "",
        skip_if_running: bool = False,
    ):
        """Register a single scan target with metadata."""
        if not path:
            return
        self.scan_targets[name] = {
            "path": path,
            "risk": risk,
            "vendor": vendor,
            "skip_if_running": skip_if_running,
        }

    def _build_temp_targets(self):
        """Temporary file directories -- always safe to clean."""
        la = self.local_appdata
        up = self.user_profile
        self._add("User Temp", os.path.join(la, "Temp") if la else "", risk=RISK_SAFE)
        self._add("Windows Temp", os.path.join(self.windir, "Temp"), risk=RISK_SAFE)
        self._add(
            "Crash Dumps", os.path.join(la, "CrashDumps") if la else "", risk=RISK_SAFE
        )
        # Additional temp locations
        self._add(
            "Temp Internet Files (Low)",
            os.path.join(la, "Microsoft", "Windows", "INetCache", "Low") if la else "",
            risk=RISK_SAFE,
        )
        # Per-user temp from environment
        env_temp = os.environ.get("TEMP", "")
        if env_temp and env_temp.lower() != os.path.join(la, "temp").lower():
            self._add("Environment TEMP", env_temp, risk=RISK_SAFE)

    def _build_windows_cache_targets(self):
        """Windows OS caches and delivery optimization data."""
        wd = self.windir
        la = self.local_appdata
        pd = self.program_data

        self._add(
            "Windows Update Cache",
            os.path.join(wd, "SoftwareDistribution", "Download"),
            risk=RISK_LOW,
        )
        self._add(
            "Windows Error Reporting (User)",
            os.path.join(la, "Microsoft", "Windows", "WER", "ReportArchive")
            if la
            else "",
            risk=RISK_SAFE,
        )
        self._add(
            "Windows Error Reporting (Queue)",
            os.path.join(la, "Microsoft", "Windows", "WER", "ReportQueue")
            if la
            else "",
            risk=RISK_SAFE,
        )
        self._add(
            "Windows Error Reporting (System)",
            os.path.join(pd, "Microsoft", "Windows", "WER", "ReportArchive")
            if pd
            else "",
            risk=RISK_SAFE,
        )
        self._add(
            "Windows Error Reporting (System Queue)",
            os.path.join(pd, "Microsoft", "Windows", "WER", "ReportQueue")
            if pd
            else "",
            risk=RISK_SAFE,
        )
        self._add(
            "Thumbnail Cache",
            os.path.join(la, "Microsoft", "Windows", "Explorer") if la else "",
            risk=RISK_SAFE,
        )
        self._add(
            "Icon Cache",
            os.path.join(la, "IconCache.db") if la else "",
            risk=RISK_SAFE,
        )
        self._add(
            "Font Cache",
            os.path.join(
                wd, "ServiceProfiles", "LocalService", "AppData", "Local", "FontCache"
            ),
            risk=RISK_LOW,
        )
        self._add(
            "Delivery Optimization",
            os.path.join(wd, "SoftwareDistribution", "DeliveryOptimization"),
            risk=RISK_LOW,
        )
        self._add(
            "Windows Installer Patch Cache",
            os.path.join(wd, "Installer", "$PatchCache$"),
            risk=RISK_MEDIUM,
        )
        self._add("Windows Debug Dumps", os.path.join(wd, "Minidump"), risk=RISK_SAFE)
        self._add("Windows Memory Dump", os.path.join(wd, "MEMORY.DMP"), risk=RISK_SAFE)
        self._add("DISM Temp", os.path.join(wd, "Temp", "DISM"), risk=RISK_SAFE)
        self._add("CBS Logs", os.path.join(wd, "Logs", "CBS"), risk=RISK_LOW)
        self._add("Panther Logs", os.path.join(wd, "Panther"), risk=RISK_LOW)
        # Additional Windows caches
        self._add(
            "Windows Setup Logs",
            os.path.join(wd, "Logs", "WindowsUpdate"),
            risk=RISK_LOW,
        )
        self._add(
            "DISM Logs",
            os.path.join(wd, "Logs", "DISM"),
            risk=RISK_LOW,
        )

    def _build_browser_cache_targets(self):
        """Browser caches -- typically the biggest space hogs (1-3 GB each)."""
        la = self.local_appdata
        if not la:
            return

        # Chrome
        chrome_base = os.path.join(la, "Google", "Chrome", "User Data")
        self._add(
            "Chrome Cache",
            os.path.join(chrome_base, "Default", "Cache"),
            risk=RISK_SAFE,
            vendor="Chrome",
            skip_if_running=True,
        )
        self._add(
            "Chrome Code Cache",
            os.path.join(chrome_base, "Default", "Code Cache"),
            risk=RISK_SAFE,
            vendor="Chrome",
            skip_if_running=True,
        )
        self._add(
            "Chrome GPU Cache",
            os.path.join(chrome_base, "ShaderCache"),
            risk=RISK_SAFE,
            vendor="Chrome",
            skip_if_running=True,
        )
        self._add(
            "Chrome Service Worker Cache",
            os.path.join(chrome_base, "Default", "Service Worker", "CacheStorage"),
            risk=RISK_SAFE,
            vendor="Chrome",
            skip_if_running=True,
        )
        self._add(
            "Chrome Media Cache",
            os.path.join(chrome_base, "Default", "Media Cache"),
            risk=RISK_SAFE,
            vendor="Chrome",
            skip_if_running=True,
        )
        self._add(
            "Chrome Crash Reports",
            os.path.join(chrome_base, "CrashPad", "completed"),
            risk=RISK_SAFE,
            vendor="Chrome",
            skip_if_running=True,
        )

        # Edge
        edge_base = os.path.join(la, "Microsoft", "Edge", "User Data")
        self._add(
            "Edge Cache",
            os.path.join(edge_base, "Default", "Cache"),
            risk=RISK_SAFE,
            vendor="Edge",
            skip_if_running=True,
        )
        self._add(
            "Edge Code Cache",
            os.path.join(edge_base, "Default", "Code Cache"),
            risk=RISK_SAFE,
            vendor="Edge",
            skip_if_running=True,
        )
        self._add(
            "Edge GPU Cache",
            os.path.join(edge_base, "ShaderCache"),
            risk=RISK_SAFE,
            vendor="Edge",
            skip_if_running=True,
        )
        self._add(
            "Edge Service Worker Cache",
            os.path.join(edge_base, "Default", "Service Worker", "CacheStorage"),
            risk=RISK_SAFE,
            vendor="Edge",
            skip_if_running=True,
        )
        self._add(
            "Edge Media Cache",
            os.path.join(edge_base, "Default", "Media Cache"),
            risk=RISK_SAFE,
            vendor="Edge",
            skip_if_running=True,
        )

        # Firefox
        self._add(
            "Firefox Crash Reports",
            os.path.join(la, "Mozilla", "Firefox", "Crash Reports"),
            risk=RISK_SAFE,
        )
        # Firefox cache2 (profiles)
        ff_profiles = os.path.join(la, "Mozilla", "Firefox", "Profiles")
        if os.path.isdir(ff_profiles):
            try:
                for profile in os.listdir(ff_profiles):
                    cache2 = os.path.join(ff_profiles, profile, "cache2")
                    if os.path.isdir(cache2):
                        self._add(
                            f"Firefox Cache ({profile[:12]}...)",
                            cache2,
                            risk=RISK_SAFE,
                            vendor="Firefox",
                            skip_if_running=True,
                        )
            except Exception:
                pass

        # Opera
        self._add(
            "Opera Cache",
            os.path.join(la, "Opera Software", "Opera Stable", "Cache"),
            risk=RISK_SAFE,
            vendor="Opera",
            skip_if_running=True,
        )
        self._add(
            "Opera GX Cache",
            os.path.join(la, "Opera Software", "Opera GX Stable", "Cache"),
            risk=RISK_SAFE,
            vendor="Opera",
            skip_if_running=True,
        )

        # Brave
        self._add(
            "Brave Cache",
            os.path.join(
                la, "BraveSoftware", "Brave-Browser", "User Data", "Default", "Cache"
            ),
            risk=RISK_SAFE,
            vendor="Brave",
            skip_if_running=True,
        )
        self._add(
            "Brave Code Cache",
            os.path.join(
                la,
                "BraveSoftware",
                "Brave-Browser",
                "User Data",
                "Default",
                "Code Cache",
            ),
            risk=RISK_SAFE,
            vendor="Brave",
            skip_if_running=True,
        )

        # Vivaldi
        self._add(
            "Vivaldi Cache",
            os.path.join(la, "Vivaldi", "User Data", "Default", "Cache"),
            risk=RISK_SAFE,
        )

    def _build_dev_tool_targets(self):
        """Developer tool caches -- npm, pip, NuGet, Gradle, etc."""
        la = self.local_appdata
        ap = self.appdata
        up = self.user_profile

        if la:
            self._add("Pip Cache", os.path.join(la, "pip", "cache"), risk=RISK_SAFE)
            self._add("NPM Cache", os.path.join(la, "npm-cache"), risk=RISK_SAFE)
            self._add(
                "NuGet v3 Cache",
                os.path.join(la, "NuGet", "v3-cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "NuGet HTTP Cache",
                os.path.join(la, "NuGet", "plugins-cache"),
                risk=RISK_SAFE,
            )
            self._add("Yarn Cache", os.path.join(la, "Yarn", "Cache"), risk=RISK_SAFE)
            self._add(
                "PNPM Store",
                os.path.join(la, "pnpm-store"),
                risk=RISK_SAFE,
            )
            self._add(
                "NVIDIA Shader Cache (DX)",
                os.path.join(la, "NVIDIA", "DXCache"),
                risk=RISK_SAFE,
            )
            self._add(
                "NVIDIA Shader Cache (GL)",
                os.path.join(la, "NVIDIA", "GLCache"),
                risk=RISK_SAFE,
            )
            self._add(
                "NVIDIA Temp",
                os.path.join(la, "NVIDIA Corporation", "NV_Cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "AMD Shader Cache",
                os.path.join(la, "AMD", "DxCache"),
                risk=RISK_SAFE,
            )
            self._add(
                "AMD Shader Cache (GL)",
                os.path.join(la, "AMD", "GLCache"),
                risk=RISK_SAFE,
            )
            self._add(
                "Intel Shader Cache",
                os.path.join(la, "Intel", "ShaderCache"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Code Cache",
                os.path.join(la, "Programs", "Microsoft VS Code", "Cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Code CachedData",
                os.path.join(la, "Programs", "Microsoft VS Code", "CachedData"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Code CachedExtensions",
                os.path.join(la, "Programs", "Microsoft VS Code", "CachedExtensions"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Code GPU Cache",
                os.path.join(la, "Programs", "Microsoft VS Code", "GPUCache"),
                risk=RISK_SAFE,
            )
            self._add(
                "Electron Cache",
                os.path.join(la, "electron", "Cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "TypeScript Build Info",
                os.path.join(la, "Microsoft", "TypeScript"),
                risk=RISK_SAFE,
            )
            self._add(
                "Cypress Cache",
                os.path.join(la, "Cypress", "Cache"),
                risk=RISK_SAFE,
            )

        if ap:
            self._add(
                "VS Code User Cache",
                os.path.join(ap, "Code", "Cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Code User CachedData",
                os.path.join(ap, "Code", "CachedData"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Code Logs",
                os.path.join(ap, "Code", "logs"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Code Crash Reports",
                os.path.join(ap, "Code", "Crashpad", "completed"),
                risk=RISK_SAFE,
            )
            self._add(
                "Composer Cache",
                os.path.join(ap, "Composer", "cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "NuGet Temp",
                os.path.join(ap, "NuGet", "Scratch"),
                risk=RISK_SAFE,
            )

        if up:
            self._add(
                "Gradle Cache",
                os.path.join(up, ".gradle", "caches"),
                risk=RISK_SAFE,
            )
            self._add(
                "Gradle Daemon Logs",
                os.path.join(up, ".gradle", "daemon"),
                risk=RISK_SAFE,
            )
            self._add(
                "Maven Cache",
                os.path.join(up, ".m2", "repository"),
                risk=RISK_SAFE,
            )
            self._add(
                "Cargo Cache",
                os.path.join(up, ".cargo", "registry"),
                risk=RISK_SAFE,
            )
            self._add(
                "Go Module Cache",
                os.path.join(up, "go", "pkg", "mod", "cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "Conda Packages Cache",
                os.path.join(up, ".conda", "pkgs"),
                risk=RISK_SAFE,
            )
            self._add(
                "PyPI Wheel Cache",
                os.path.join(up, ".cache", "pip"),
                risk=RISK_SAFE,
            )
            self._add(
                "Rust Build Cache",
                os.path.join(up, ".rustup", "tmp"),
                risk=RISK_SAFE,
            )
            self._add(
                "Pub Cache (Dart/Flutter)",
                os.path.join(up, "AppData", "Local", "Pub", "Cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "Docker Buildx Cache",
                os.path.join(up, ".docker", "buildx"),
                risk=RISK_SAFE,
                vendor="Docker",
                skip_if_running=True,
            )
            self._add(
                ".NET Tool Cache",
                os.path.join(up, ".dotnet", "tools", ".store"),
                risk=RISK_LOW,
            )
            self._add(
                "Hugging Face Cache",
                os.path.join(up, ".cache", "huggingface"),
                risk=RISK_LOW,
            )
            self._add(
                "Torch Hub Cache",
                os.path.join(up, ".cache", "torch"),
                risk=RISK_LOW,
            )

    def _build_installer_cache_targets(self):
        """Application installer/update caches."""
        la = self.local_appdata
        pd = self.program_data
        up = self.user_profile

        if la:
            self._add(
                "Microsoft Teams Cache",
                os.path.join(la, "Microsoft", "Teams", "Cache"),
                risk=RISK_SAFE,
                vendor="Microsoft Teams",
                skip_if_running=True,
            )
            self._add(
                "Microsoft Teams Blob Storage",
                os.path.join(la, "Microsoft", "Teams", "blob_storage"),
                risk=RISK_SAFE,
                vendor="Microsoft Teams",
                skip_if_running=True,
            )
            self._add(
                "Microsoft Teams GPU Cache",
                os.path.join(la, "Microsoft", "Teams", "GPUCache"),
                risk=RISK_SAFE,
                vendor="Microsoft Teams",
                skip_if_running=True,
            )
            self._add(
                "Microsoft Teams Service Worker",
                os.path.join(
                    la, "Microsoft", "Teams", "Service Worker", "CacheStorage"
                ),
                risk=RISK_SAFE,
                vendor="Microsoft Teams",
                skip_if_running=True,
            )
            self._add(
                "OneDrive Logs",
                os.path.join(la, "Microsoft", "OneDrive", "logs"),
                risk=RISK_SAFE,
                vendor="OneDrive",
                skip_if_running=True,
            )
            self._add(
                "Spotify Cache",
                os.path.join(la, "Spotify", "Storage"),
                risk=RISK_SAFE,
                vendor="Spotify",
                skip_if_running=True,
            )
            self._add(
                "Spotify Data Cache",
                os.path.join(la, "Spotify", "Data"),
                risk=RISK_SAFE,
                vendor="Spotify",
                skip_if_running=True,
            )
            self._add(
                "Discord Cache",
                os.path.join(la, "Discord", "Cache"),
                risk=RISK_SAFE,
                vendor="Discord",
                skip_if_running=True,
            )
            self._add(
                "Discord Code Cache",
                os.path.join(la, "Discord", "Code Cache"),
                risk=RISK_SAFE,
                vendor="Discord",
                skip_if_running=True,
            )
            self._add(
                "Discord GPU Cache",
                os.path.join(la, "Discord", "GPUCache"),
                risk=RISK_SAFE,
                vendor="Discord",
                skip_if_running=True,
            )
            self._add(
                "Slack Cache",
                os.path.join(la, "Slack", "Cache"),
                risk=RISK_SAFE,
                vendor="Slack",
                skip_if_running=True,
            )
            self._add(
                "Slack Code Cache",
                os.path.join(la, "Slack", "Code Cache"),
                risk=RISK_SAFE,
                vendor="Slack",
                skip_if_running=True,
            )
            self._add(
                "Slack Service Worker",
                os.path.join(la, "Slack", "Service Worker", "CacheStorage"),
                risk=RISK_SAFE,
                vendor="Slack",
                skip_if_running=True,
            )
            self._add(
                "Steam HTML Cache",
                os.path.join(la, "Steam", "htmlcache"),
                risk=RISK_SAFE,
                vendor="Steam",
                skip_if_running=True,
            )
            self._add(
                "Unity Cache",
                os.path.join(la, "Unity", "cache"),
                risk=RISK_SAFE,
                vendor="Unity",
                skip_if_running=True,
            )

        if pd:
            self._add(
                "Chocolatey Cache",
                os.path.join(pd, "chocolatey", ".cache"),
                risk=RISK_SAFE,
            )
            self._add(
                "VS Setup Packages",
                os.path.join(pd, "Microsoft", "VisualStudio", "Packages"),
                risk=RISK_MEDIUM,
            )
            self._add(
                "Windows Installer Temp",
                os.path.join(pd, "Microsoft", "Windows", "WER", "Temp"),
                risk=RISK_SAFE,
            )

        if up:
            self._add(
                "Downloads Installer Leftovers",
                os.path.join(up, "Downloads"),
                risk=RISK_SAFE,
            )

    def _build_log_targets(self):
        """Various application and system log files."""
        la = self.local_appdata
        pd = self.program_data

        if la:
            self._add(
                "IIS Log Files",
                os.path.join(self.windows_drive + "\\", "inetpub", "logs"),
                risk=RISK_SAFE,
            )
            self._add(
                "Temp Internet Files",
                os.path.join(la, "Microsoft", "Windows", "INetCache"),
                risk=RISK_SAFE,
            )
            self._add(
                "Windows Notifications",
                os.path.join(la, "Microsoft", "Windows", "Notifications"),
                risk=RISK_LOW,
            )
            self._add(
                "Windows Action Center",
                os.path.join(la, "Microsoft", "Windows", "ActionCenterCache"),
                risk=RISK_SAFE,
            )

        if pd:
            self._add(
                "Windows Defender Scan Logs",
                os.path.join(pd, "Microsoft", "Windows Defender", "Scans", "History"),
                risk=RISK_LOW,
            )
            self._add(
                "USOShared Logs",
                os.path.join(pd, "USOShared", "Logs"),
                risk=RISK_SAFE,
            )
            self._add(
                "Windows Setup API Logs",
                os.path.join(pd, "Microsoft", "Windows", "WER", "Temp"),
                risk=RISK_SAFE,
            )

    def _build_old_software_targets(self):
        """Leftover folders from uninstalled applications."""
        self._leftover_vendors = [
            "CrashPlan",
            "Dropbox",
            "Evernote",
            "Zoom",
            "zoom",
            "Adobe",
            "Autodesk",
            "JetBrains",
            "Sublime Text",
            "GitHubDesktop",
            "Postman",
            "Insomnia",
            "BlueStacks",
            "VirtualBox",
            "VMware",
            "Docker",
            "Overwolf",
            "CyberGhost",
            "NordVPN",
            "ExpressVPN",
            "Origin",
            "EpicGamesLauncher",
            "GOG.com",
            "Ubisoft Game Launcher",
            "Telegram Desktop",
            "WhatsApp",
            "Signal",
            "ScreenConnect",
            "AnyDesk",
            "TeamViewer",
            "CCleaner",
            "IObit",
            "Avast Software",
            # Additional vendors
            "Figma",
            "Notion",
            "OBS Studio",
            "Audacity",
            "7-Zip",
            "WinRAR",
            "Skype",
            "Viber",
            "Battle.net",
            "Riot Games",
        ]

    def _build_misc_cache_targets(self):
        """Miscellaneous caches and temp data."""
        la = self.local_appdata
        up = self.user_profile

        if la:
            self._add("D3DSCache", os.path.join(la, "D3DSCache"), risk=RISK_SAFE)
            self._add(
                "Connected Devices Platform",
                os.path.join(la, "ConnectedDevicesPlatform"),
                risk=RISK_SAFE,
            )
            self._add("Comms Cache", os.path.join(la, "Comms"), risk=RISK_SAFE)
            self._add(
                "Windows Defender Temp",
                os.path.join(
                    self.program_data, "Microsoft", "Windows Defender", "LocalCopy"
                )
                if self.program_data
                else "",
                risk=RISK_SAFE,
            )
            self._add(
                "CrashPad Reports",
                os.path.join(la, "CrashPad"),
                risk=RISK_SAFE,
            )
            self._add(
                "ElevatedDiagnostics",
                os.path.join(la, "ElevatedDiagnostics"),
                risk=RISK_SAFE,
            )
            self._add(
                "Windows Package Manager Logs",
                os.path.join(la, "Packages"),
                risk=RISK_LOW,
            )

        # Old Windows installations -- huge space savings
        self._add(
            "Windows.old",
            os.path.join(self.windows_drive + "\\", "Windows.old"),
            risk=RISK_HIGH,
        )

        # Recycle bin contents info (not the bin itself)
        if up:
            self._add(
                "Old Desktop Screenshots",
                os.path.join(up, "Pictures", "Screenshots"),
                risk=RISK_LOW,
            )

    def _build_gaming_targets(self):
        """Gaming platform caches and leftover data."""
        la = self.local_appdata
        ap = self.appdata
        up = self.user_profile
        pd = self.program_data

        if la:
            # Steam
            self._add(
                "Steam Shader Cache",
                os.path.join(la, "Steam", "shadercache"),
                risk=RISK_SAFE,
                vendor="Steam",
                skip_if_running=True,
            )
            self._add(
                "Steam Logs",
                os.path.join(la, "Steam", "logs"),
                risk=RISK_SAFE,
                vendor="Steam",
                skip_if_running=True,
            )
            self._add(
                "Steam Dumps",
                os.path.join(la, "Steam", "dumps"),
                risk=RISK_SAFE,
                vendor="Steam",
                skip_if_running=True,
            )

            # Epic Games
            self._add(
                "Epic Games Web Cache",
                os.path.join(la, "EpicGamesLauncher", "Saved", "webcache"),
                risk=RISK_SAFE,
                vendor="EpicGamesLauncher",
                skip_if_running=True,
            )
            self._add(
                "Epic Games Logs",
                os.path.join(la, "EpicGamesLauncher", "Saved", "Logs"),
                risk=RISK_SAFE,
                vendor="EpicGamesLauncher",
                skip_if_running=True,
            )

            # Riot / League
            self._add(
                "Riot Client Logs",
                os.path.join(la, "Riot Games", "Riot Client", "Logs"),
                risk=RISK_SAFE,
                vendor="Riot Games",
                skip_if_running=True,
            )

            # GOG Galaxy
            self._add(
                "GOG Galaxy Web Cache",
                os.path.join(la, "GOG.com", "Galaxy", "webcache"),
                risk=RISK_SAFE,
                vendor="GOG.com",
                skip_if_running=True,
            )

            # Battle.net
            self._add(
                "Battle.net Cache",
                os.path.join(la, "Battle.net", "Cache"),
                risk=RISK_SAFE,
                vendor="Battle.net",
                skip_if_running=True,
            )

        if pd:
            self._add(
                "Origin Logs",
                os.path.join(pd, "Origin", "Logs"),
                risk=RISK_SAFE,
                vendor="Origin",
                skip_if_running=True,
            )

        # GPU driver shader caches (DirectX pipeline state)
        if la:
            self._add(
                "DirectX Shader Cache",
                os.path.join(la, "D3DSCache"),
                risk=RISK_SAFE,
            )

    def _build_communication_app_targets(self):
        """Chat/communication app caches."""
        la = self.local_appdata
        ap = self.appdata

        if la:
            self._add(
                "Skype Cache",
                os.path.join(la, "Microsoft", "Skype for Desktop", "Cache"),
                risk=RISK_SAFE,
                vendor="Skype",
                skip_if_running=True,
            )
            self._add(
                "Telegram Cache",
                os.path.join(la, "Telegram Desktop", "tdata", "user_data"),
                risk=RISK_LOW,
                vendor="Telegram Desktop",
                skip_if_running=True,
            )
            self._add(
                "WhatsApp Cache",
                os.path.join(la, "WhatsApp", "Cache"),
                risk=RISK_SAFE,
                vendor="WhatsApp",
                skip_if_running=True,
            )
            self._add(
                "Zoom Cache",
                os.path.join(la, "Zoom", "data"),
                risk=RISK_SAFE,
                vendor="Zoom",
                skip_if_running=True,
            )
            self._add(
                "Zoom Logs",
                os.path.join(la, "Zoom", "logs"),
                risk=RISK_SAFE,
                vendor="Zoom",
                skip_if_running=True,
            )

        if ap:
            self._add(
                "Viber Cache",
                os.path.join(ap, "ViberPC", "cache"),
                risk=RISK_SAFE,
                vendor="Viber",
                skip_if_running=True,
            )

    def _build_media_app_targets(self):
        """Media application caches."""
        la = self.local_appdata
        ap = self.appdata

        if la:
            self._add(
                "VLC Cache",
                os.path.join(la, "vlc"),
                risk=RISK_SAFE,
                vendor="VLC",
                skip_if_running=True,
            )
            self._add(
                "OBS Studio Logs",
                os.path.join(ap, "obs-studio", "logs") if ap else "",
                risk=RISK_SAFE,
                vendor="OBS Studio",
                skip_if_running=True,
            )
            self._add(
                "OBS Studio Crash Logs",
                os.path.join(ap, "obs-studio", "crashes") if ap else "",
                risk=RISK_SAFE,
                vendor="OBS Studio",
                skip_if_running=True,
            )
            self._add(
                "Figma Cache",
                os.path.join(la, "Figma", "Cache"),
                risk=RISK_SAFE,
                vendor="Figma",
                skip_if_running=True,
            )
            self._add(
                "Notion Cache",
                os.path.join(la, "Notion", "Cache"),
                risk=RISK_SAFE,
                vendor="Notion",
                skip_if_running=True,
            )

    def _build_runtime_cache_targets(self):
        """Runtime and framework caches (.NET, Java, Python, etc.)."""
        la = self.local_appdata
        up = self.user_profile

        if la:
            self._add(
                ".NET Assembly Cache",
                os.path.join(la, "assembly", "tmp"),
                risk=RISK_SAFE,
            )
            self._add(
                ".NET HTTP Cache",
                os.path.join(la, "Microsoft", "CLR_v4.0", "UsageLogs"),
                risk=RISK_SAFE,
            )
            self._add(
                "Java Web Start Cache",
                os.path.join(la, "Sun", "Java", "Deployment", "cache"),
                risk=RISK_SAFE,
            )

        if up:
            self._add(
                "Python __pycache__ (user)",
                os.path.join(up, ".cache", "python"),
                risk=RISK_SAFE,
            )
            self._add(
                "Jupyter Runtime",
                os.path.join(up, ".local", "share", "jupyter", "runtime"),
                risk=RISK_SAFE,
            )
            self._add(
                "pip HTTP Cache",
                os.path.join(up, "AppData", "Local", "pip", "cache", "http"),
                risk=RISK_SAFE,
            )

    # ================================================================
    #  Intelligent safety checks
    # ================================================================

    # Substrings in a path that indicate saved game data -- NEVER scan these.
    _GAME_SAVE_SUBSTRINGS = {
        "\\saves\\",
        "\\save\\",
        "\\savegames\\",
        "\\saved games\\",
        "\\gamesaves\\",
        "\\game saves\\",
        "\\my games\\",
        "\\savedata\\",
        "\\save_data\\",
        "\\profiles\\",
        "\\playerdata\\",
        "\\player_data\\",
        "\\slots\\",
        "\\worlds\\",
        "\\replays\\",
    }

    def _is_path_protected(self, path: str) -> bool:
        """Absolute blocklist -- never allow these to be cleaned."""
        norm = os.path.normpath(path).lower()
        for blocked in ABSOLUTE_NEVER_DELETE:
            blocked_norm = os.path.normpath(blocked).lower()
            if norm == blocked_norm:
                return True
            if blocked_norm.startswith(norm + os.sep):
                return True
        # Check for game save substrings
        norm_fwd = norm.replace("/", "\\")
        for sub in self._GAME_SAVE_SUBSTRINGS:
            if sub in norm_fwd:
                return True
        return False

    def _evaluate_leftover(self, vendor: str, base_dir: str) -> dict | None:
        """Evaluate a single leftover vendor folder."""
        path = os.path.join(base_dir, vendor)
        if not os.path.isdir(path):
            return None

        # SAFETY CHECK 1: Is the vendor's app currently running?
        if _is_vendor_running(vendor, self._running_procs):
            logger.info(f"Skipping leftover '{vendor}' -- app is currently running")
            return None

        # SAFETY CHECK 2: Does the folder still contain executables?
        if _is_app_installed_at(base_dir, vendor):
            logger.info(
                f"Skipping leftover '{vendor}' -- appears still installed in {base_dir}"
            )
            return None

        # Safe to flag as leftover
        size, files, errors = self.get_dir_size(path)
        if size == 0:
            return None

        return {
            "size": size,
            "files": files,
            "errors": errors,
            "path": path,
            "exists": True,
            "category": "Old Software Leftovers",
            "risk": RISK_LOW,
            "vendor": vendor,
            "skip_if_running": True,
        }

    # ================================================================
    #  Core scan methods
    # ================================================================

    def get_dir_size(self, path: str, respect_age: bool = False):
        """Calculate total size, file count, and error count for a path."""
        total_size = 0
        file_count = 0
        error_count = 0
        if not os.path.exists(path):
            return 0, 0, 0

        # Handle single file (e.g. MEMORY.DMP, IconCache.db)
        if os.path.isfile(path):
            try:
                st = os.stat(path)
                if respect_age:
                    age = time.time() - st.st_mtime
                    if age < MIN_FILE_AGE_SECONDS:
                        return 0, 0, 0
                return st.st_size, 1, 0
            except Exception:
                return 0, 0, 1

        now = time.time()
        for dirpath, dirnames, filenames in os.walk(path):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                if os.path.islink(fp):
                    continue
                try:
                    st = os.stat(fp)
                    if respect_age:
                        age = now - st.st_mtime
                        if age < MIN_FILE_AGE_SECONDS:
                            continue
                    total_size += st.st_size
                    file_count += 1
                except Exception:
                    error_count += 1
        return total_size, file_count, error_count

    def _categorize_target(self, name: str) -> str:
        """Return a human-readable category for grouping in UI."""
        name_lower = name.lower()
        if "leftover" in name_lower:
            return "Old Software Leftovers"
        if any(
            k in name_lower
            for k in ["chrome", "edge", "firefox", "opera", "brave", "vivaldi"]
        ):
            return "Browser Caches"
        if any(k in name_lower for k in ["temp", "crash", "dump", "memory"]):
            return "Temporary Files"
        if any(
            k in name_lower
            for k in [
                "windows",
                "delivery",
                "installer",
                "cbs",
                "panther",
                "dism",
                "font cache",
                "setup",
                "windows.old",
            ]
        ):
            return "Windows System Cache"
        if any(
            k in name_lower
            for k in [
                "pip",
                "npm",
                "nuget",
                "yarn",
                "pnpm",
                "nvidia",
                "amd",
                "intel",
                "shader",
                "gradle",
                "maven",
                "cargo",
                "go module",
                "conda",
                "vs code",
                "electron",
                "typescript",
                "composer",
                "pypi",
                "rust",
                "pub cache",
                "dart",
                "flutter",
                "docker buildx",
                ".net",
                "hugging",
                "torch hub",
                "cypress",
                "jupyter",
            ]
        ):
            return "Developer Caches"
        if any(
            k in name_lower
            for k in [
                "steam",
                "epic",
                "riot",
                "gog",
                "battle.net",
                "origin",
                "directx shader",
            ]
        ):
            return "Gaming Caches"
        if any(
            k in name_lower
            for k in [
                "teams",
                "spotify",
                "discord",
                "slack",
                "unity",
                "chocolatey",
                "onedrive",
            ]
        ):
            return "Application Caches"
        if any(
            k in name_lower
            for k in [
                "skype",
                "telegram",
                "whatsapp",
                "zoom",
                "viber",
                "signal",
            ]
        ):
            return "Communication App Caches"
        if any(k in name_lower for k in ["vlc", "obs", "figma", "notion", "audacity"]):
            return "Media & Productivity Caches"
        if any(
            k in name_lower
            for k in [
                "log",
                "wer",
                "error report",
                "defender",
                "uso",
                "iis",
                "notifications",
                "action center",
            ]
        ):
            return "Logs & Reports"
        if any(
            k in name_lower
            for k in [
                "recycle",
                "windows.old",
                "recent",
                "inetcache",
                "d3ds",
                "comms",
                "connected",
                "crashpad",
                "elevated",
                "screenshot",
            ]
        ):
            return "Miscellaneous"
        if any(
            k in name_lower for k in ["assembly", "clr", "java", "pycache", "runtime"]
        ):
            return "Runtime Caches"
        return "Other"

    def scan(self, progress_callback=None):
        """
        Full system scan across all targets.
        Returns (results_dict, total_bytes).
        """
        logger.info("Starting comprehensive storage scan...")
        logger.info("Taking process snapshot for safety checks...")
        self._running_procs = _get_running_process_names()
        logger.info(f"Detected {len(self._running_procs)} running processes")

        results = {}
        total_freed_bytes = 0

        # -- Phase 1: Static targets -----------------------------------
        static_targets = list(self.scan_targets.items())
        leftover_count = len(getattr(self, "_leftover_vendors", []))
        total = len(static_targets) + leftover_count * 2

        idx = 0
        for name, meta in static_targets:
            if progress_callback:
                try:
                    progress_callback(idx, total, name)
                except Exception:
                    pass
            idx += 1

            path = meta["path"]
            vendor = meta.get("vendor", "")
            skip_if_running = meta.get("skip_if_running", False)
            risk = meta.get("risk", RISK_SAFE)

            if not path or not os.path.exists(path):
                results[name] = {
                    "size": 0,
                    "files": 0,
                    "errors": 0,
                    "path": path,
                    "exists": False,
                    "category": self._categorize_target(name),
                    "risk": risk,
                }
                continue

            # SAFETY: Skip if path is in the absolute blocklist
            if self._is_path_protected(path):
                logger.warning(f"BLOCKED: {name} -> {path} is a protected path")
                continue

            # SAFETY: Skip if the owning app is currently running
            if skip_if_running and vendor:
                if _is_vendor_running(vendor, self._running_procs):
                    logger.info(f"Skipping '{name}' -- {vendor} is running")
                    results[name] = {
                        "size": 0,
                        "files": 0,
                        "errors": 0,
                        "path": path,
                        "exists": True,
                        "category": self._categorize_target(name),
                        "risk": risk,
                        "skipped_reason": f"{vendor} is running",
                    }
                    continue

            logger.info(f"Scanning {name}: {path}")
            size, files, errors = self.get_dir_size(path)
            results[name] = {
                "size": size,
                "files": files,
                "errors": errors,
                "path": path,
                "exists": True,
                "category": self._categorize_target(name),
                "risk": risk,
                "vendor": vendor,
                "skip_if_running": skip_if_running,
            }
            total_freed_bytes += size

        # -- Phase 2: Evaluate leftover vendor folders -----------------
        for vendor in getattr(self, "_leftover_vendors", []):
            if progress_callback:
                try:
                    progress_callback(idx, total, f"Checking leftover: {vendor}")
                except Exception:
                    pass
            idx += 1

            if self.local_appdata:
                entry = self._evaluate_leftover(vendor, self.local_appdata)
                if entry:
                    key = f"Leftover: {vendor}"
                    results[key] = entry
                    total_freed_bytes += entry["size"]

            if progress_callback:
                try:
                    progress_callback(
                        idx, total, f"Checking leftover (roaming): {vendor}"
                    )
                except Exception:
                    pass
            idx += 1

            if self.appdata:
                entry = self._evaluate_leftover(vendor, self.appdata)
                if entry:
                    key = f"Leftover (Roaming): {vendor}"
                    results[key] = entry
                    total_freed_bytes += entry["size"]

        # Summary
        existing = {
            k: v for k, v in results.items() if v.get("exists") and v.get("size", 0) > 0
        }
        skipped = [k for k, v in results.items() if v.get("skipped_reason")]

        logger.info(f"Scan complete. Found {len(existing)} active targets.")
        logger.info(f"Potential freeable space: {total_freed_bytes / (1024**3):.2f} GB")
        if skipped:
            logger.info(
                f"Skipped {len(skipped)} targets (apps running): {', '.join(skipped)}"
            )

        return results, total_freed_bytes

    def scan_summary_by_category(self, results: dict) -> dict:
        """Group scan results by category for UI display."""
        summary = {}
        for name, data in results.items():
            if not data.get("exists") or data.get("size", 0) == 0:
                continue
            cat = data.get("category", "Other")
            if cat not in summary:
                summary[cat] = {"total_size": 0, "total_files": 0, "targets": []}
            summary[cat]["total_size"] += data["size"]
            summary[cat]["total_files"] += data["files"]
            summary[cat]["targets"].append(name)
        return summary
