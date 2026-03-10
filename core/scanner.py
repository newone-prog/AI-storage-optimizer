import os
import glob as globmod
import shutil
from utils.logger import get_logger

logger = get_logger("Scanner")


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

        # ── Build comprehensive scan targets ────────────────────────────
        self.scan_targets = {}
        self._build_temp_targets()
        self._build_windows_cache_targets()
        self._build_browser_cache_targets()
        self._build_dev_tool_targets()
        self._build_installer_cache_targets()
        self._build_log_targets()
        self._build_old_software_targets()
        self._build_misc_cache_targets()

    # ════════════════════════════════════════════════════════════════════
    #  Category builders — each adds entries to self.scan_targets
    # ════════════════════════════════════════════════════════════════════

    def _build_temp_targets(self):
        """Temporary file directories."""
        targets = {
            "User Temp": os.path.join(self.local_appdata, "Temp")
            if self.local_appdata
            else "",
            "Windows Temp": os.path.join(self.windir, "Temp"),
            "Crash Dumps": os.path.join(self.local_appdata, "CrashDumps")
            if self.local_appdata
            else "",
            "Recent Items": os.path.join(self.appdata, "Microsoft", "Windows", "Recent")
            if self.appdata
            else "",
        }
        self.scan_targets.update(targets)

    def _build_windows_cache_targets(self):
        """Windows OS caches and delivery optimization data."""
        targets = {
            "Windows Update Cache": os.path.join(
                self.windir, "SoftwareDistribution", "Download"
            ),
            "Windows Error Reporting (User)": os.path.join(
                self.local_appdata, "Microsoft", "Windows", "WER", "ReportArchive"
            )
            if self.local_appdata
            else "",
            "Windows Error Reporting (System)": os.path.join(
                self.program_data, "Microsoft", "Windows", "WER", "ReportArchive"
            )
            if self.program_data
            else "",
            "Windows Prefetch": os.path.join(self.windir, "Prefetch"),
            "Thumbnail Cache": os.path.join(
                self.local_appdata, "Microsoft", "Windows", "Explorer"
            )
            if self.local_appdata
            else "",
            "Icon Cache": os.path.join(self.local_appdata, "IconCache.db")
            if self.local_appdata
            else "",
            "Font Cache": os.path.join(
                self.windir,
                "ServiceProfiles",
                "LocalService",
                "AppData",
                "Local",
                "FontCache",
            ),
            "Delivery Optimization": os.path.join(
                self.windir, "SoftwareDistribution", "DeliveryOptimization"
            ),
            "Windows Installer Patches": os.path.join(
                self.windir, "Installer", "$PatchCache$"
            ),
            "Windows Log Files": os.path.join(self.windir, "Logs"),
            "Windows Debug Dumps": os.path.join(self.windir, "Minidump"),
            "Windows Memory Dumps": os.path.join(self.windir, "MEMORY.DMP"),
            "DISM Temp": os.path.join(self.windir, "Temp", "DISM"),
            "CBS Logs": os.path.join(self.windir, "Logs", "CBS"),
            "Panther Logs": os.path.join(self.windir, "Panther"),
        }
        self.scan_targets.update(targets)

    def _build_browser_cache_targets(self):
        """Browser caches — typically the biggest space hogs (1-3GB each)."""
        la = self.local_appdata
        if not la:
            return

        targets = {
            "Chrome Cache": os.path.join(
                la, "Google", "Chrome", "User Data", "Default", "Cache"
            ),
            "Chrome Code Cache": os.path.join(
                la, "Google", "Chrome", "User Data", "Default", "Code Cache"
            ),
            "Chrome GPU Cache": os.path.join(
                la, "Google", "Chrome", "User Data", "ShaderCache"
            ),
            "Chrome Service Worker": os.path.join(
                la,
                "Google",
                "Chrome",
                "User Data",
                "Default",
                "Service Worker",
                "CacheStorage",
            ),
            "Edge Cache": os.path.join(
                la, "Microsoft", "Edge", "User Data", "Default", "Cache"
            ),
            "Edge Code Cache": os.path.join(
                la, "Microsoft", "Edge", "User Data", "Default", "Code Cache"
            ),
            "Edge GPU Cache": os.path.join(
                la, "Microsoft", "Edge", "User Data", "ShaderCache"
            ),
            "Firefox Crash Reports": os.path.join(
                la, "Mozilla", "Firefox", "Crash Reports"
            ),
            "Opera Cache": os.path.join(la, "Opera Software", "Opera Stable", "Cache"),
            "Brave Cache": os.path.join(
                la, "BraveSoftware", "Brave-Browser", "User Data", "Default", "Cache"
            ),
        }
        self.scan_targets.update(targets)

    def _build_dev_tool_targets(self):
        """Developer tool caches — npm, pip, NuGet, Gradle, etc."""
        la = self.local_appdata
        ap = self.appdata
        up = self.user_profile

        targets = {}
        if la:
            targets.update(
                {
                    "Pip Cache": os.path.join(la, "pip", "cache"),
                    "NPM Cache": os.path.join(la, "npm-cache"),
                    "NuGet Cache": os.path.join(la, "NuGet", "v3-cache"),
                    "NuGet HTTP Cache": os.path.join(la, "NuGet", "plugins-cache"),
                    "Yarn Cache": os.path.join(la, "Yarn", "Cache"),
                    "NVIDIA Shader Cache (DXCache)": os.path.join(
                        la, "NVIDIA", "DXCache"
                    ),
                    "NVIDIA Shader Cache (GLCache)": os.path.join(
                        la, "NVIDIA", "GLCache"
                    ),
                    "AMD Shader Cache": os.path.join(la, "AMD", "DxCache"),
                    "Intel Shader Cache": os.path.join(la, "Intel", "ShaderCache"),
                    "VS Code Cache": os.path.join(
                        la, "Programs", "Microsoft VS Code", "Cache"
                    ),
                    "VS Code CachedData": os.path.join(
                        la, "Programs", "Microsoft VS Code", "CachedData"
                    ),
                    "VS Code CachedExtensions": os.path.join(
                        la, "Programs", "Microsoft VS Code", "CachedExtensions"
                    ),
                    "Electron Cache": os.path.join(la, "electron", "Cache"),
                    "TypeScript Build Info": os.path.join(
                        la, "Microsoft", "TypeScript"
                    ),
                }
            )
        if ap:
            targets.update(
                {
                    "VS Code User Cache": os.path.join(ap, "Code", "Cache"),
                    "VS Code User CachedData": os.path.join(ap, "Code", "CachedData"),
                    "VS Code Logs": os.path.join(ap, "Code", "logs"),
                    "Composer Cache": os.path.join(ap, "Composer", "cache"),
                }
            )
        if up:
            targets.update(
                {
                    "Gradle Cache": os.path.join(up, ".gradle", "caches"),
                    "Maven Cache": os.path.join(up, ".m2", "repository"),
                    "Cargo Cache": os.path.join(up, ".cargo", "registry"),
                    "Go Module Cache": os.path.join(up, "go", "pkg", "mod", "cache"),
                    "Conda Packages Cache": os.path.join(up, ".conda", "pkgs"),
                    "PyPI Wheel Cache": os.path.join(up, ".cache", "pip"),
                }
            )
        self.scan_targets.update(targets)

    def _build_installer_cache_targets(self):
        """Installer caches and downloaded setup files."""
        la = self.local_appdata
        pd = self.program_data
        up = self.user_profile

        targets = {}
        if la:
            targets.update(
                {
                    "Microsoft Teams Cache": os.path.join(
                        la, "Microsoft", "Teams", "Cache"
                    ),
                    "Microsoft Teams Blob Storage": os.path.join(
                        la, "Microsoft", "Teams", "blob_storage"
                    ),
                    "Microsoft Teams GPU Cache": os.path.join(
                        la, "Microsoft", "Teams", "GPUCache"
                    ),
                    "OneDrive Temp": os.path.join(la, "Microsoft", "OneDrive", "logs"),
                    "Spotify Cache": os.path.join(la, "Spotify", "Storage"),
                    "Discord Cache": os.path.join(la, "Discord", "Cache"),
                    "Discord Code Cache": os.path.join(la, "Discord", "Code Cache"),
                    "Slack Cache": os.path.join(la, "Slack", "Cache"),
                    "Steam HTML Cache": os.path.join(la, "Steam", "htmlcache"),
                    "Unity Cache": os.path.join(la, "Unity", "cache"),
                }
            )
        if pd:
            targets.update(
                {
                    "Package Cache": os.path.join(pd, "Package Cache"),
                    "Microsoft Setup Logs": os.path.join(
                        pd, "Microsoft", "VisualStudio", "Packages"
                    ),
                    "Chocolatey Cache": os.path.join(pd, "chocolatey", ".cache"),
                }
            )
        if up:
            targets.update(
                {
                    "Downloads Installer Leftovers": os.path.join(up, "Downloads"),
                }
            )
        self.scan_targets.update(targets)

    def _build_log_targets(self):
        """Various application and system log files."""
        la = self.local_appdata
        ap = self.appdata
        pd = self.program_data

        targets = {}
        if la:
            targets.update(
                {
                    "IIS Log Files": os.path.join(
                        self.windows_drive + "\\", "inetpub", "logs"
                    ),
                    "Temp Internet Files": os.path.join(
                        la, "Microsoft", "Windows", "INetCache"
                    ),
                    "Windows Notifications": os.path.join(
                        la, "Microsoft", "Windows", "Notifications"
                    ),
                }
            )
        if pd:
            targets.update(
                {
                    "Windows Defender Scan Logs": os.path.join(
                        pd, "Microsoft", "Windows Defender", "Scans", "History"
                    ),
                    "USOShared Logs": os.path.join(pd, "USOShared", "Logs"),
                }
            )
        self.scan_targets.update(targets)

    def _build_old_software_targets(self):
        """Leftover folders from uninstalled applications."""
        la = self.local_appdata
        ap = self.appdata

        # Common leftover folders from uninstalled software
        # We only check for known vendor folders that persist after uninstall
        leftover_vendors_local = [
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
        ]

        targets = {}
        if la:
            for vendor in leftover_vendors_local:
                path = os.path.join(la, vendor)
                key = f"Leftover: {vendor}"
                targets[key] = path
        if ap:
            for vendor in leftover_vendors_local:
                path = os.path.join(ap, vendor)
                key = f"Leftover (Roaming): {vendor}"
                targets[key] = path
        self.scan_targets.update(targets)

    def _build_misc_cache_targets(self):
        """Miscellaneous caches and temp data."""
        la = self.local_appdata
        up = self.user_profile

        targets = {}
        if la:
            targets.update(
                {
                    "D3DSCache": os.path.join(la, "D3DSCache"),
                    "Microsoft Edge WebView2": os.path.join(
                        la, "Microsoft", "Edge SxS", "User Data", "Default", "Cache"
                    ),
                    "Connected Devices Platform": os.path.join(
                        la, "ConnectedDevicesPlatform"
                    ),
                    "Comms Cache": os.path.join(la, "Comms"),
                    "Windows Defender Temp": os.path.join(
                        self.program_data, "Microsoft", "Windows Defender", "LocalCopy"
                    )
                    if self.program_data
                    else "",
                }
            )
        if up:
            targets.update(
                {
                    "Recycle Bin (C:)": os.path.join(
                        self.windows_drive + "\\", "$Recycle.Bin"
                    ),
                }
            )
        # Old Windows installations (huge space savings)
        targets["Windows.old"] = os.path.join(self.windows_drive + "\\", "Windows.old")
        self.scan_targets.update(targets)

    # ════════════════════════════════════════════════════════════════════
    #  Core scan methods
    # ════════════════════════════════════════════════════════════════════

    def get_dir_size(self, path):
        total_size = 0
        file_count = 0
        error_count = 0
        if not os.path.exists(path):
            return 0, 0, 0

        # Handle single file (e.g. MEMORY.DMP, IconCache.db)
        if os.path.isfile(path):
            try:
                return os.path.getsize(path), 1, 0
            except Exception:
                return 0, 0, 1

        for dirpath, dirnames, filenames in os.walk(path):
            for f in filenames:
                fp = os.path.join(dirpath, f)
                if not os.path.islink(fp):
                    try:
                        total_size += os.path.getsize(fp)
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
            k in name_lower for k in ["chrome", "edge", "firefox", "opera", "brave"]
        ):
            return "Browser Caches"
        if any(k in name_lower for k in ["temp", "crash", "dump", "memory.dmp"]):
            return "Temporary Files"
        if any(
            k in name_lower
            for k in [
                "windows",
                "prefetch",
                "delivery",
                "installer",
                "cbs",
                "panther",
                "dism",
                "font cache",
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
            ]
        ):
            return "Developer Caches"
        if any(
            k in name_lower
            for k in [
                "teams",
                "spotify",
                "discord",
                "slack",
                "steam",
                "unity",
                "package cache",
                "chocolatey",
                "onedrive",
            ]
        ):
            return "Application Caches"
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
            ]
        ):
            return "Miscellaneous"
        return "Other"

    def scan(self, progress_callback=None):
        """
        Full system scan across all targets.
        Returns (results_dict, total_bytes).
        Optional progress_callback(current_index, total_count, target_name).
        """
        logger.info("Starting comprehensive storage scan...")
        results = {}
        total_freed_bytes = 0
        total = len(self.scan_targets)

        for idx, (name, path) in enumerate(self.scan_targets.items()):
            if progress_callback:
                try:
                    progress_callback(idx, total, name)
                except Exception:
                    pass

            if not path or not os.path.exists(path):
                results[name] = {
                    "size": 0,
                    "files": 0,
                    "errors": 0,
                    "path": path,
                    "exists": False,
                    "category": self._categorize_target(name),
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
            }
            total_freed_bytes += size

        # Filter out non-existent targets from final output for cleanliness
        existing = {k: v for k, v in results.items() if v["exists"] and v["size"] > 0}
        non_existing = {
            k: v for k, v in results.items() if not v["exists"] or v["size"] == 0
        }

        logger.info(f"Scan complete. Found {len(existing)} active targets.")
        logger.info(f"Potential freeable space: {total_freed_bytes / (1024**3):.2f} GB")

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
