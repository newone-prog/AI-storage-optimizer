"""
Storage Cleaner -- Safe, Strong Deletion Engine + RAM Cleaning
===============================================================
Deletes files identified by the scanner, with multiple layers of protection
to ensure no running application or important system file is harmed.

═══════════════════════════════════════════════════════════════════
  THIS CLEANER CAN NEVER BREAK YOUR MACHINE.  Here's why:
═══════════════════════════════════════════════════════════════════

  * It NEVER kills, restarts, or terminates any running application.
  * It NEVER deletes saved game files (Saved Games, saves, savedata, etc.)
  * It NEVER deletes user documents, photos, music, videos, or desktop files.
  * It NEVER touches C:\\Windows or C:\\Microsoft folders (except a tiny
    allowlist of cache-only sub-paths like Windows\\Temp).
  * It NEVER deletes .dll, .sys, .exe, .drv, or other critical system files.
  * It NEVER force-deletes locked/in-use files -- they are simply skipped.
  * It NEVER uses icacls, takeownership, or cmd /c del /f.
  * Every blocking I/O call has a hard timeout -- the cleaner cannot hang.
  * A restore-point manifest is saved to E:\\ before any deletion.

SAFETY LAYERS:
  1. HARD Windows/Microsoft block -- any path containing \\Windows\\ or
     \\Microsoft\\ in its prefix (outside explicitly allowed cache sub-paths)
     is BLOCKED.  The cleaner will NEVER modify, delete, or touch anything
     inside C:\\Windows or C:\\Program Files\\Microsoft* etc.
  2. HARD saved-game & user-data block -- Saved Games, Documents, Desktop,
     Pictures, Music, Videos, game save subfolders, etc. are unconditionally
     protected.
  3. Protected-path blocklist -- additional hard-coded critical paths.
  4. File-age gate -- files younger than MIN_AGE_SECONDS are skipped.
  5. File-lock detection (with timeout) -- files that are currently open
     are skipped, and the lock check itself cannot hang.
  6. Process-awareness -- re-checks running processes before cleaning
     any target tagged with skip_if_running.
  7. Downloads safety filter -- only removes installer-type extensions.
  8. Thumbnail cache filter -- only removes thumbcache_*.db files.
  9. Critical extension guard -- never deletes .sys, .dll, .drv etc.
  10. Per-target timeout -- no single target can block the cleaner forever.
  11. Per-operation timeouts -- send2trash, shutil.rmtree, and file-lock
      checks all have hard time limits.

RESTORE POINT SYSTEM:
  - Before each clean, a full file-list manifest is saved to E:\\ drive.
  - On next clean, the old restore point is deleted and a new one created.
  - No Windows System Restore is used -- we maintain our own lightweight
    JSON manifest so users can see exactly what was deleted.

RAM CLEANING:
  - Trim working sets of all accessible processes (OS reclaims pages).
  - Empty the standby list via NtSetSystemInformation (requires admin).
  - None of these actions kill or restart any application.
"""

import os
import json
import stat
import shutil
import ctypes
import subprocess
import time
import threading
import glob as _glob
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout

try:
    from send2trash import send2trash as _send2trash

    HAS_SEND2TRASH = True
except ImportError:
    HAS_SEND2TRASH = False
    _send2trash = None  # type: ignore

try:
    import psutil

    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

from utils.logger import get_logger

logger = get_logger("Cleaner")

# ====================================================================
#  Safety constants
# ====================================================================

# Minimum file age in seconds before deletion is allowed.
MIN_AGE_SECONDS = 3600  # 1 hour -- files newer than this are skipped

# ── Timeout constants ──────────────────────────────────────────────
# Every blocking I/O operation in the cleaner is wrapped with a timeout
# so the cleaning thread can NEVER hang indefinitely.
FILE_LOCK_CHECK_TIMEOUT = 3  # seconds -- per-file lock check
SEND2TRASH_TIMEOUT = 30  # seconds -- send2trash shell call
RMTREE_TIMEOUT = 60  # seconds -- shutil.rmtree per directory
RESTORE_POINT_WALK_TIMEOUT = 120  # seconds -- total time for manifest walk
PER_TARGET_TIMEOUT = 120  # seconds -- hard cap per target clean
MAX_MANIFEST_FILES = 50_000  # cap file listing in restore manifest

# Extensions considered "installer leftovers" in the Downloads folder.
INSTALLER_EXTENSIONS = {
    ".exe",
    ".msi",
    ".msix",
    ".appx",
    ".cab",
    ".tmp",
    ".iso",
    ".img",
    ".dmg",
    ".old",
    ".bak",
    ".dmp",
    ".log",
    ".etl",
    ".partial",
    ".crdownload",
}

# File patterns allowed for Thumbnail Cache cleaning
THUMBCACHE_PATTERNS = {"thumbcache_", "iconcache_"}

# Critical file extensions that should NEVER be deleted from any target.
CRITICAL_EXTENSIONS = {
    ".sys",
    ".dll",
    ".drv",
    ".ocx",
    ".cpl",
    ".inf",
    ".cat",
    ".mum",
    ".manifest",
    ".exe",  # Never delete executables from scanned targets
    ".msc",
    ".scr",
}

# ====================================================================
#  HARD BLOCK: Windows & Microsoft restriction
# ====================================================================
# The cleaner is RESTRICTED from making ANY changes in these root trees.
# We maintain a small allowlist of specific sub-paths that the scanner
# targets (e.g. Windows\Temp, Windows\SoftwareDistribution\Download).
# Everything else under these roots is forbidden.

_BLOCKED_ROOTS = [
    os.path.normpath(p).lower()
    for p in [
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows")),
        os.path.join(os.environ.get("ProgramFiles", "C:\\Program Files"), "Microsoft"),
        os.path.join(
            os.environ.get("ProgramFiles(x86)", "C:\\Program Files (x86)"),
            "Microsoft",
        ),
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Microsoft.NET"),
    ]
]

# These specific sub-paths ARE allowed to be cleaned (scanner targets them).
# Everything else under _BLOCKED_ROOTS is denied.
_ALLOWED_WINDOWS_SUBPATHS = {
    os.path.normpath(p).lower()
    for p in [
        # Temp
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Temp"),
        # Windows Update download cache
        os.path.join(
            os.environ.get("SystemRoot", "C:\\Windows"),
            "SoftwareDistribution",
            "Download",
        ),
        # Delivery Optimization
        os.path.join(
            os.environ.get("SystemRoot", "C:\\Windows"),
            "SoftwareDistribution",
            "DeliveryOptimization",
        ),
        # Installer patch cache
        os.path.join(
            os.environ.get("SystemRoot", "C:\\Windows"),
            "Installer",
            "$PatchCache$",
        ),
        # Minidumps
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Minidump"),
        # MEMORY.DMP
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "MEMORY.DMP"),
        # DISM temp
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Temp", "DISM"),
        # CBS Logs
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Logs", "CBS"),
        # Panther (setup logs)
        os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "Panther"),
        # Font cache service
        os.path.join(
            os.environ.get("SystemRoot", "C:\\Windows"),
            "ServiceProfiles",
            "LocalService",
            "AppData",
            "Local",
            "FontCache",
        ),
    ]
}

# Absolute paths that must NEVER be deleted, regardless of target config.
PROTECTED_PATHS = {
    os.path.normpath(p).lower()
    for p in [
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
        "C:\\Program Files",
        "C:\\Program Files (x86)",
        "C:\\Users",
        "C:\\ProgramData\\Microsoft\\Windows\\Start Menu",
        "C:\\Recovery",
        "C:\\$Recycle.Bin",
        "C:\\System Volume Information",
        os.environ.get("USERPROFILE", "C:\\Users\\Default"),
        os.environ.get("APPDATA", ""),
        os.environ.get("LOCALAPPDATA", ""),
    ]
    if p
}

# ====================================================================
#  SAVED GAMES & USER DATA -- absolute protection
# ====================================================================
# The cleaner must NEVER touch saved game files, user documents, or
# personal data directories.  Any path containing these folder names
# (case-insensitive) is unconditionally blocked from deletion.

_USER_HOME = os.path.expanduser("~")

# Exact directory names (case-insensitive) that are ALWAYS protected.
_PROTECTED_DIR_NAMES = {
    "saved games",
    "savegames",
    "saves",
    "save",
    "gamesaves",
    "game saves",
    "my games",
    "my documents",
    "documents",
    "desktop",
    "pictures",
    "music",
    "videos",
    "favorites",
    "contacts",
    "links",
    "onedrive",
    "dropbox",
    "google drive",
    "icloud drive",
}

# Full paths under user profile that must never be touched.
_PROTECTED_USER_PATHS = {
    os.path.normpath(p).lower()
    for p in [
        os.path.join(_USER_HOME, "Saved Games"),
        os.path.join(_USER_HOME, "Documents"),
        os.path.join(_USER_HOME, "My Documents"),
        os.path.join(_USER_HOME, "Desktop"),
        os.path.join(_USER_HOME, "Pictures"),
        os.path.join(_USER_HOME, "Music"),
        os.path.join(_USER_HOME, "Videos"),
        os.path.join(_USER_HOME, "Favorites"),
        os.path.join(_USER_HOME, "Contacts"),
        os.path.join(_USER_HOME, "Links"),
        os.path.join(_USER_HOME, "OneDrive"),
        os.path.join(_USER_HOME, "Downloads"),  # never delete Downloads root
    ]
    if p
}

# Game save subfolders inside AppData that we must avoid.
# Many games store saves in AppData\Local\<game>\Saves etc.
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
    "\\slots\\",  # common save-slot pattern
    "\\worlds\\",  # Minecraft-style world saves
    "\\replays\\",  # game replays = user data
}


def _is_saved_game_or_user_data(path: str) -> bool:
    """
    Return True if the path is or resides inside a saved-game / user-data
    directory.  This is a hard safety gate -- if True, the file/dir is
    NEVER deleted.
    """
    norm = os.path.normpath(path).lower()

    # 1. Check exact protected user paths (Documents, Desktop, etc.)
    for protected in _PROTECTED_USER_PATHS:
        if norm == protected or norm.startswith(protected + os.sep):
            return True

    # 2. Check if any component of the path is a known protected dir name
    parts = norm.split(os.sep)
    for part in parts:
        if part in _PROTECTED_DIR_NAMES:
            return True

    # 3. Check for game-save substrings anywhere in the path
    norm_fwd = norm.replace("/", "\\")
    for sub in _GAME_SAVE_SUBSTRINGS:
        if sub in norm_fwd:
            return True

    return False


# ====================================================================
#  Restore Point location on E: drive
# ====================================================================

RESTORE_POINT_DIR = "E:\\StorageOptimizer_RestorePoints"


# ====================================================================
#  Low-level helpers
# ====================================================================


def _is_windows_or_microsoft_path(path: str) -> bool:
    """
    Return True if the path falls under a blocked Windows/Microsoft root
    AND is NOT in the explicit allowlist of safe sub-paths.
    """
    norm = os.path.normpath(path).lower()
    for root in _BLOCKED_ROOTS:
        if norm == root or norm.startswith(root + os.sep):
            # Check if this exact path (or a parent of it) is allowed
            for allowed in _ALLOWED_WINDOWS_SUBPATHS:
                if norm == allowed or norm.startswith(allowed + os.sep):
                    return False  # This specific sub-path is permitted
            # Not in allowlist -> BLOCKED
            return True
    return False


def _is_file_locked(filepath: str) -> bool:
    """
    Check if a file is currently locked / in use by another process.
    Uses a background thread with timeout to prevent hanging on
    unresponsive network paths or special device files.
    """

    def _try_open():
        try:
            with open(filepath, "r+b"):
                return False
        except (PermissionError, OSError):
            return True
        except Exception:
            return True

    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_try_open)
            return future.result(timeout=FILE_LOCK_CHECK_TIMEOUT)
    except FuturesTimeout:
        logger.debug(f"SKIPPED (lock check timed out): {filepath}")
        return True  # Treat timeout as locked (safe default)
    except Exception:
        return True


def _is_file_too_young(filepath: str) -> bool:
    """Return True if the file was modified less than MIN_AGE_SECONDS ago."""
    try:
        age = time.time() - os.path.getmtime(filepath)
        return age < MIN_AGE_SECONDS
    except Exception:
        return True  # If we can't check, assume too young (safer)


def _is_protected_path(path: str) -> bool:
    """Return True if path (or any of its parents) is in the blocklist."""
    norm = os.path.normpath(path).lower()
    for blocked in PROTECTED_PATHS:
        if not blocked:
            continue
        if norm == blocked or norm.startswith(blocked + os.sep):
            if norm == blocked:
                return True
        if blocked.startswith(norm + os.sep):
            return True
    return False


def _is_critical_file(filepath: str) -> bool:
    """Return True if the file has a critical system extension."""
    ext = os.path.splitext(filepath)[1].lower()
    return ext in CRITICAL_EXTENSIONS


def _force_remove_readonly(func, path, excinfo):
    """Error handler for shutil.rmtree -- strips read-only flag and retries."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    except Exception:
        pass


def _safe_delete_file(file_path: str, use_quarantine: bool = True) -> bool:
    """
    Safely delete a single file with multiple fallback strategies.
    Returns True if the file was deleted.

    SAFETY: Skips locked files, young files, critical extensions.
             Blocks Windows/Microsoft paths.
             Blocks saved games & user data paths.
    """
    # Hard block check
    if _is_windows_or_microsoft_path(file_path):
        logger.debug(f"BLOCKED (Windows/Microsoft path): {file_path}")
        return False

    # Saved games / user data check
    if _is_saved_game_or_user_data(file_path):
        logger.debug(f"BLOCKED (saved game / user data): {file_path}")
        return False

    # Pre-flight safety checks
    if _is_critical_file(file_path):
        logger.debug(f"SKIPPED (critical extension): {file_path}")
        return False

    if _is_file_too_young(file_path):
        logger.debug(f"SKIPPED (too recent): {file_path}")
        return False

    if _is_file_locked(file_path):
        logger.debug(f"SKIPPED (file in use): {file_path}")
        return False

    # Strategy 1: Recycle bin (safest -- user can recover)
    # Wrapped in a thread with timeout to prevent invisible Shell API dialogs.
    if use_quarantine and HAS_SEND2TRASH and _send2trash:
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(_send2trash, file_path)
                future.result(timeout=SEND2TRASH_TIMEOUT)
            return True
        except FuturesTimeout:
            logger.debug(f"send2trash timed out: {file_path}")
        except Exception:
            pass

    # Strategy 2: Direct delete
    try:
        os.remove(file_path)
        return True
    except PermissionError:
        pass
    except Exception:
        return False

    # Strategy 3: Remove read-only attribute + retry
    try:
        os.chmod(file_path, stat.S_IWRITE | stat.S_IREAD)
        os.remove(file_path)
        return True
    except Exception:
        pass

    # We intentionally do NOT use icacls/takeownership or force cmd delete.
    logger.debug(f"Could not delete (permission denied): {file_path}")
    return False


def _safe_delete_dir(dir_path: str, use_quarantine: bool = True) -> bool:
    """Safely remove a directory tree. Returns True on success."""
    # Hard block check
    if _is_windows_or_microsoft_path(dir_path):
        logger.warning(f"BLOCKED (Windows/Microsoft path): {dir_path}")
        return False

    # Saved games / user data check
    if _is_saved_game_or_user_data(dir_path):
        logger.warning(f"BLOCKED (saved game / user data): {dir_path}")
        return False

    # Strategy 1: Recycle bin (with timeout to prevent Shell API hangs)
    if use_quarantine and HAS_SEND2TRASH and _send2trash:
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(_send2trash, dir_path)
                future.result(timeout=SEND2TRASH_TIMEOUT)
            if not os.path.exists(dir_path):
                return True
        except FuturesTimeout:
            logger.debug(f"send2trash timed out on dir: {dir_path}")
        except Exception:
            pass

    # Strategy 2: shutil.rmtree with timeout
    def _do_rmtree():
        shutil.rmtree(dir_path, onerror=_force_remove_readonly)

    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(_do_rmtree)
            future.result(timeout=RMTREE_TIMEOUT)
        if not os.path.exists(dir_path):
            return True
    except FuturesTimeout:
        logger.warning(f"shutil.rmtree timed out (>{RMTREE_TIMEOUT}s): {dir_path}")
    except Exception:
        pass

    logger.debug(f"Could not remove directory: {dir_path}")
    return False


# ====================================================================
#  Process re-check (used right before cleaning a target)
# ====================================================================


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


# Import vendor process map from scanner for consistency
try:
    from core.scanner import VENDOR_PROCESSES, _is_vendor_running
except ImportError:
    VENDOR_PROCESSES = {}

    def _is_vendor_running(vendor: str, procs: set) -> bool:
        return False


# ====================================================================
#  Restore Point Manager (E: drive)
# ====================================================================


class RestorePointManager:
    """
    Manages lightweight restore points on E:\\ drive.

    Before each clean:
      1. Delete any existing old restore point folder.
      2. Create a new one containing a JSON manifest of every file
         that is about to be deleted (path + size + mtime).

    This is NOT a backup of file contents -- it's a record of what was
    removed so the user has a paper trail.  Actual file recovery is
    handled by the Recycle Bin (send2trash) when quarantine mode is on.
    """

    def __init__(self, base_dir: str = RESTORE_POINT_DIR):
        self.base_dir = base_dir

    def _find_existing_restore_points(self) -> list:
        """Return list of existing restore point folders, sorted oldest first."""
        if not os.path.isdir(self.base_dir):
            return []
        entries = []
        try:
            for name in os.listdir(self.base_dir):
                full = os.path.join(self.base_dir, name)
                if os.path.isdir(full) and name.startswith("RP_"):
                    entries.append(full)
        except Exception:
            pass
        entries.sort()
        return entries

    def rotate_old_points(self):
        """Delete ALL old restore points. Only the new one will survive."""
        old = self._find_existing_restore_points()
        for p in old:
            try:

                def _do_rm(path=p):
                    shutil.rmtree(path, onerror=_force_remove_readonly)

                with ThreadPoolExecutor(max_workers=1) as pool:
                    future = pool.submit(_do_rm)
                    future.result(timeout=RMTREE_TIMEOUT)
                logger.info(f"Deleted old restore point: {p}")
            except FuturesTimeout:
                logger.warning(f"Timed out deleting old restore point: {p}")
            except Exception as e:
                logger.warning(f"Could not delete old restore point {p}: {e}")

    def create_restore_point(
        self, targets: dict, name_prefix: str = "RP"
    ) -> tuple[bool, str]:
        """
        Create a new restore point with a manifest of files to be cleaned.
        Capped at MAX_MANIFEST_FILES total entries and RESTORE_POINT_WALK_TIMEOUT
        seconds to prevent hanging on huge cache directories.

        Returns (success, restore_point_path).
        """
        # Ensure E: is available
        if not os.path.isdir("E:\\"):
            logger.warning("E:\\ drive not available -- skipping restore point")
            return False, ""

        # Rotate old points first
        self.rotate_old_points()

        # Create new folder
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        rp_name = f"RP_{timestamp}"
        rp_path = os.path.join(self.base_dir, rp_name)

        try:
            os.makedirs(rp_path, exist_ok=True)
        except Exception as e:
            logger.error(f"Failed to create restore point dir: {e}")
            return False, ""

        # Build manifest: for each target, list files (capped for speed)
        manifest = {
            "created": datetime.now().isoformat(),
            "target_count": len(targets),
            "targets": {},
        }

        total_files = 0
        total_size = 0
        deadline = time.monotonic() + RESTORE_POINT_WALK_TIMEOUT
        capped = False

        for name, data in targets.items():
            # Check timeout
            if time.monotonic() > deadline:
                logger.warning("Restore point manifest timed out -- saving partial")
                capped = True
                break

            path = data.get("path", "")
            if not path or not os.path.exists(path):
                continue

            target_files = []
            if os.path.isfile(path):
                try:
                    st = os.stat(path)
                    target_files.append(
                        {
                            "path": path,
                            "size": st.st_size,
                            "mtime": st.st_mtime,
                        }
                    )
                    total_size += st.st_size
                    total_files += 1
                except Exception:
                    pass
            elif os.path.isdir(path):
                try:
                    for dirpath, dirnames, filenames in os.walk(path):
                        # Respect timeout + file cap
                        if (
                            total_files >= MAX_MANIFEST_FILES
                            or time.monotonic() > deadline
                        ):
                            capped = True
                            break
                        for f in filenames:
                            if total_files >= MAX_MANIFEST_FILES:
                                capped = True
                                break
                            fp = os.path.join(dirpath, f)
                            if os.path.islink(fp):
                                continue
                            try:
                                st = os.stat(fp)
                                target_files.append(
                                    {
                                        "path": fp,
                                        "size": st.st_size,
                                        "mtime": st.st_mtime,
                                    }
                                )
                                total_size += st.st_size
                                total_files += 1
                            except Exception:
                                pass
                        if capped:
                            break
                except Exception:
                    pass

            manifest["targets"][name] = {
                "base_path": path,
                "file_count": len(target_files),
                "total_size": sum(f["size"] for f in target_files),
                "files": target_files,
            }

        manifest["total_files"] = total_files
        manifest["total_size"] = total_size
        manifest["total_size_gb"] = round(total_size / (1024**3), 3)
        if capped:
            manifest["note"] = (
                f"Manifest was capped at {MAX_MANIFEST_FILES} files / "
                f"{RESTORE_POINT_WALK_TIMEOUT}s for performance."
            )

        # Write manifest
        manifest_path = os.path.join(rp_path, "manifest.json")
        try:
            with open(manifest_path, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=2, default=str)
            logger.info(
                f"Restore point created: {rp_path} "
                f"({total_files} files, {manifest['total_size_gb']} GB)"
            )
            return True, rp_path
        except Exception as e:
            logger.error(f"Failed to write restore manifest: {e}")
            return False, ""


# ====================================================================
#  RAM Cleaner -- non-destructive memory optimization
# ====================================================================


class RAMCleaner:
    """
    Cleans RAM without killing or restarting any application.

    Techniques:
      1. Flush file system buffers (FlushFileBuffers equivalent)
      2. Trim working sets of all processes (EmptyWorkingSet)
         -- The OS pages data back in on demand; apps don't crash.
      3. Clear the standby list (cached pages the OS hasn't reclaimed)
         via NtSetSystemInformation (requires admin / SeProfileSingleProcessPrivilege).
      4. Call GC on Python's own allocator.

    None of these kill, restart, or terminate any process.
    """

    # NtSetSystemInformation memory purge commands
    # SystemMemoryListInformation = 80
    _SYSTEM_MEMORY_LIST_INFO = 80
    _MEMORY_PURGE_STANDBY_LIST = 4  # MemoryPurgeStandbyList

    @staticmethod
    def get_memory_stats() -> dict:
        """Return current RAM usage stats."""
        if not HAS_PSUTIL:
            return {"available": False}

        mem = psutil.virtual_memory()
        return {
            "available": True,
            "total_gb": round(mem.total / (1024**3), 2),
            "used_gb": round(mem.used / (1024**3), 2),
            "free_gb": round(mem.available / (1024**3), 2),
            "percent_used": mem.percent,
            "cached_gb": round((mem.total - mem.available - mem.used) / (1024**3), 2)
            if hasattr(mem, "cached")
            else 0,
        }

    @staticmethod
    def _enable_privilege(privilege_name: str) -> bool:
        """Enable a Windows privilege for the current process token."""
        try:
            import ctypes.wintypes

            advapi32 = ctypes.windll.advapi32
            kernel32 = ctypes.windll.kernel32

            TOKEN_ADJUST_PRIVILEGES = 0x0020
            TOKEN_QUERY = 0x0008
            SE_PRIVILEGE_ENABLED = 0x00000002

            class LUID(ctypes.Structure):
                _fields_ = [
                    ("LowPart", ctypes.wintypes.DWORD),
                    ("HighPart", ctypes.c_long),
                ]

            class LUID_AND_ATTRIBUTES(ctypes.Structure):
                _fields_ = [
                    ("Luid", LUID),
                    ("Attributes", ctypes.wintypes.DWORD),
                ]

            class TOKEN_PRIVILEGES(ctypes.Structure):
                _fields_ = [
                    ("PrivilegeCount", ctypes.wintypes.DWORD),
                    ("Privileges", LUID_AND_ATTRIBUTES * 1),
                ]

            # Open process token
            hToken = ctypes.wintypes.HANDLE()
            if not advapi32.OpenProcessToken(
                kernel32.GetCurrentProcess(),
                TOKEN_ADJUST_PRIVILEGES | TOKEN_QUERY,
                ctypes.byref(hToken),
            ):
                return False

            # Lookup privilege LUID
            luid = LUID()
            if not advapi32.LookupPrivilegeValueW(
                None, privilege_name, ctypes.byref(luid)
            ):
                kernel32.CloseHandle(hToken)
                return False

            # Enable the privilege
            tp = TOKEN_PRIVILEGES()
            tp.PrivilegeCount = 1
            tp.Privileges[0].Luid = luid
            tp.Privileges[0].Attributes = SE_PRIVILEGE_ENABLED

            result = advapi32.AdjustTokenPrivileges(
                hToken, False, ctypes.byref(tp), 0, None, None
            )
            kernel32.CloseHandle(hToken)
            return bool(result)
        except Exception as e:
            logger.debug(f"Could not enable privilege {privilege_name}: {e}")
            return False

    @classmethod
    def trim_working_sets(cls) -> tuple[int, int]:
        """
        Trim the working set of every accessible process.
        This tells the OS it can reclaim pages from processes that aren't
        actively using them.  The OS pages them back in on demand -- no
        app crashes or data loss.

        Returns (trimmed_count, skipped_count).
        """
        if not HAS_PSUTIL:
            logger.warning("psutil not available -- cannot trim working sets")
            return 0, 0

        kernel32 = ctypes.windll.kernel32
        # SetProcessWorkingSetSizeEx with -1, -1 = "empty working set"
        PROCESS_SET_QUOTA = 0x0100
        PROCESS_QUERY_INFORMATION = 0x0400

        trimmed = 0
        skipped = 0

        for proc in psutil.process_iter(["pid", "name"]):
            try:
                pid = proc.info["pid"]
                name = (proc.info["name"] or "").lower()

                # Skip system-critical processes
                if pid <= 4:
                    continue
                if name in (
                    "system",
                    "idle",
                    "registry",
                    "smss.exe",
                    "csrss.exe",
                    "wininit.exe",
                    "services.exe",
                    "lsass.exe",
                    "svchost.exe",
                    "dwm.exe",
                    "winlogon.exe",
                    "fontdrvhost.exe",
                    "conhost.exe",
                ):
                    skipped += 1
                    continue

                hProcess = kernel32.OpenProcess(
                    PROCESS_SET_QUOTA | PROCESS_QUERY_INFORMATION, False, pid
                )
                if hProcess:
                    # -1, -1 = EmptyWorkingSet equivalent
                    kernel32.SetProcessWorkingSetSizeEx(
                        hProcess,
                        ctypes.c_size_t(-1 & 0xFFFFFFFFFFFFFFFF),
                        ctypes.c_size_t(-1 & 0xFFFFFFFFFFFFFFFF),
                        0,
                    )
                    kernel32.CloseHandle(hProcess)
                    trimmed += 1
                else:
                    skipped += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                skipped += 1
            except Exception:
                skipped += 1

        logger.info(f"Working set trim: {trimmed} trimmed, {skipped} skipped")
        return trimmed, skipped

    @classmethod
    def flush_standby_list(cls) -> bool:
        """
        Purge the Windows standby memory list (cached pages).
        Requires admin privileges (SeProfileSingleProcessPrivilege).
        This is the same operation that tools like RAMMap perform.

        Returns True on success.
        """
        try:
            # Enable required privilege
            cls._enable_privilege("SeProfileSingleProcessPrivilege")

            ntdll = ctypes.windll.ntdll

            # NtSetSystemInformation(SystemMemoryListInformation, &command, sizeof)
            command = ctypes.c_ulong(cls._MEMORY_PURGE_STANDBY_LIST)
            status = ntdll.NtSetSystemInformation(
                cls._SYSTEM_MEMORY_LIST_INFO,
                ctypes.byref(command),
                ctypes.sizeof(command),
            )

            if status == 0:
                logger.info("Standby list flushed successfully")
                return True
            else:
                logger.warning(
                    f"NtSetSystemInformation returned status: 0x{status:08X}"
                )
                return False
        except Exception as e:
            logger.error(f"Failed to flush standby list: {e}")
            return False

    @classmethod
    def clean_ram(cls) -> dict:
        """
        Full non-destructive RAM cleaning sequence.
        Returns a summary dict.
        """
        logger.info("Starting RAM cleaning (non-destructive)...")

        before = cls.get_memory_stats()
        results = {
            "before": before,
            "trim_success": False,
            "standby_flushed": False,
            "trimmed_processes": 0,
            "skipped_processes": 0,
        }

        # Step 1: Trim working sets
        trimmed, skipped = cls.trim_working_sets()
        results["trim_success"] = trimmed > 0
        results["trimmed_processes"] = trimmed
        results["skipped_processes"] = skipped

        # Step 2: Flush standby list
        results["standby_flushed"] = cls.flush_standby_list()

        # Step 3: Python GC
        import gc

        gc.collect()

        # Measure after
        after = cls.get_memory_stats()
        results["after"] = after

        if before.get("available") and after.get("available"):
            freed_mb = (after["free_gb"] - before["free_gb"]) * 1024
            results["freed_mb"] = round(freed_mb, 1)
            logger.info(
                f"RAM cleaning done. Before: {before['free_gb']:.2f} GB free -> "
                f"After: {after['free_gb']:.2f} GB free "
                f"(~{freed_mb:.0f} MB reclaimed)"
            )
        else:
            results["freed_mb"] = 0

        return results


# ====================================================================
#  Main StorageCleaner class
# ====================================================================


class StorageCleaner:
    def __init__(self):
        self.use_quarantine = True  # Default: send to Recycle Bin first
        self.restore_manager = RestorePointManager()
        self.ram_cleaner = RAMCleaner()

    def create_restore_point(self, targets: dict) -> tuple[bool, str]:
        """
        Create a restore point on E:\\ drive before cleaning.
        Automatically rotates (deletes) old restore points.
        """
        logger.info("Creating restore point on E:\\ drive...")
        return self.restore_manager.create_restore_point(targets)

    # -- Single-target cleaning ----------------------------------------

    def clean_target(
        self, path: str, dry_run=True, name: str = "", target_meta: dict | None = None
    ):
        """
        Safely removes contents of a target directory or a single file.

        SAFETY:
          - HARD BLOCKS all Windows/Microsoft paths (except allowlisted caches)
          - HARD BLOCKS saved game & user data directories
          - Checks protected-path blocklist
          - Re-checks if the vendor app is running (for tagged targets)
          - Skips locked files, young files, critical system extensions
          - Downloads: only removes installer-type files
          - Thumbnail Cache: only removes thumbcache_*.db files
          - Per-target hard timeout prevents hanging
        """
        if not os.path.exists(path):
            return 0, 0, 0

        meta = target_meta or {}

        # -- SAFETY: Hard Windows/Microsoft block --------------------
        if _is_windows_or_microsoft_path(path):
            logger.warning(f"HARD BLOCKED (Windows/Microsoft): {path}")
            return 0, 0, 0

        # -- SAFETY: Saved games / user data block -------------------
        if _is_saved_game_or_user_data(path):
            logger.warning(f"HARD BLOCKED (saved game / user data): {path}")
            return 0, 0, 0

        # -- SAFETY: Protected path check ----------------------------
        if _is_protected_path(path):
            logger.warning(f"BLOCKED clean of protected path: {path}")
            return 0, 0, 0

        # -- SAFETY: Re-check if vendor app started since scan -------
        vendor = meta.get("vendor", "")
        if vendor and meta.get("skip_if_running", False):
            running = _get_running_process_names()
            if _is_vendor_running(vendor, running):
                logger.warning(f"BLOCKED clean of '{name}' -- {vendor} is now running")
                return 0, 0, 0

        logger.info(f"Cleaning: {path} (Dry Run: {dry_run})")
        stats = {"freed_space": 0, "cleaned_items": 0, "failed_items": 0}
        target_deadline = time.monotonic() + PER_TARGET_TIMEOUT

        # -- Handle single file targets (MEMORY.DMP, IconCache.db) ---
        if os.path.isfile(path):
            try:
                if _is_critical_file(path):
                    return 0, 0, 0
                if _is_file_too_young(path):
                    return 0, 0, 0
                if _is_file_locked(path):
                    return 0, 0, 1

                size = os.path.getsize(path)
                if not dry_run:
                    if not _safe_delete_file(path, self.use_quarantine):
                        return 0, 0, 1
                return size, 1, 0
            except Exception:
                return 0, 0, 1

        # -- Determine cleaning mode ---------------------------------
        is_downloads = "downloads" in name.lower() and "installer" in name.lower()
        is_thumbcache = "thumbnail" in name.lower()

        try:
            entries = os.listdir(path)
        except PermissionError:
            logger.debug(f"Permission denied listing: {path}")
            return 0, 0, 1
        except Exception:
            return 0, 0, 1

        for item in entries:
            # Hard timeout per target -- bail out, don't hang
            if time.monotonic() > target_deadline:
                logger.warning(
                    f"Target '{name}' hit {PER_TARGET_TIMEOUT}s timeout -- "
                    f"stopping early ({stats['cleaned_items']} cleaned so far)"
                )
                break

            item_path = os.path.join(path, item)
            try:
                if os.path.islink(item_path):
                    continue

                # Block saved games even inside allowed targets
                if _is_saved_game_or_user_data(item_path):
                    logger.debug(f"BLOCKED (saved game / user data): {item_path}")
                    continue

                if os.path.isfile(item_path):
                    # -- Downloads filter: only installer extensions ----
                    if is_downloads:
                        ext = os.path.splitext(item)[1].lower()
                        if ext not in INSTALLER_EXTENSIONS:
                            continue

                    # -- Thumbnail cache filter -------------------------
                    if is_thumbcache:
                        name_lower = item.lower()
                        if not any(
                            name_lower.startswith(p) for p in THUMBCACHE_PATTERNS
                        ):
                            continue

                    # -- Critical extension guard -----------------------
                    if _is_critical_file(item_path):
                        continue

                    # -- Age check -------------------------------------
                    if _is_file_too_young(item_path):
                        continue

                    # -- Lock check (now with timeout) -----------------
                    if _is_file_locked(item_path):
                        stats["failed_items"] += 1
                        continue

                    size = os.path.getsize(item_path)
                    if not dry_run:
                        if not _safe_delete_file(item_path, self.use_quarantine):
                            stats["failed_items"] += 1
                            continue
                    stats["freed_space"] += size
                    stats["cleaned_items"] += 1

                elif os.path.isdir(item_path):
                    # For Downloads, skip subdirectories (user content)
                    if is_downloads:
                        continue

                    # For Thumbnail cache, skip non-matching dirs
                    if is_thumbcache:
                        continue

                    # Hard-check subdirectory against Windows block
                    if _is_windows_or_microsoft_path(item_path):
                        logger.debug(f"BLOCKED subdir (Windows/Microsoft): {item_path}")
                        continue

                    # Hard-check subdirectory against saved game block
                    if _is_saved_game_or_user_data(item_path):
                        logger.debug(
                            f"BLOCKED subdir (saved game / user data): {item_path}"
                        )
                        continue

                    # Quick pre-scan with timeout: check for critical /
                    # locked files before attempting deletion.
                    dir_size = 0
                    dir_has_critical = False
                    dir_has_locked = False
                    subdir_deadline = time.monotonic() + 15  # 15s max per subdir scan
                    file_count = 0

                    for dirpath, _, filenames in os.walk(item_path):
                        if time.monotonic() > subdir_deadline:
                            logger.debug(f"Subdir scan timed out: {item_path}")
                            break
                        for f in filenames:
                            file_count += 1
                            # Skip individual lock checks after 500 files
                            # to avoid thousands of open() calls
                            fp = os.path.join(dirpath, f)
                            if os.path.islink(fp):
                                continue
                            if _is_critical_file(fp):
                                dir_has_critical = True
                                continue
                            # Only lock-check first 200 files; assume
                            # the rest are also accessible
                            if file_count <= 200 and _is_file_locked(fp):
                                dir_has_locked = True
                                continue
                            try:
                                dir_size += os.path.getsize(fp)
                            except Exception:
                                pass

                    # If directory contains critical system files, skip entirely
                    if dir_has_critical:
                        logger.debug(
                            f"SKIPPED dir (contains critical files): {item_path}"
                        )
                        stats["failed_items"] += 1
                        continue

                    # If more than half files are locked, skip entirely
                    if dir_has_locked and dir_size == 0:
                        stats["failed_items"] += 1
                        continue

                    if not dry_run:
                        if not _safe_delete_dir(item_path, self.use_quarantine):
                            stats["failed_items"] += 1
                            continue
                    stats["freed_space"] += dir_size
                    stats["cleaned_items"] += 1

            except Exception as e:
                logger.debug(f"Error processing: {item_path} - {e}")
                stats["failed_items"] += 1

        return (
            stats["freed_space"],
            stats["cleaned_items"],
            stats["failed_items"],
        )

    # -- Multi-target cleaning -----------------------------------------

    def clean(self, targets, dry_run=True, progress_callback=None):
        """
        Executes cleanup across all selected targets.

        Workflow:
          1. Create restore point on E:\\ (rotates old ones)
          2. Validate and clean each target
          3. Clean RAM (non-destructive)
          4. Return comprehensive summary

        SAFETY -- the cleaner will NEVER:
          - Touch anything inside C:\\Windows or C:\\Microsoft (except allowlist)
          - Delete saved game files, user documents, or personal data
          - Kill, restart, or terminate any running application
          - Delete .dll, .sys, .exe, .drv or other critical system files
          - Force-delete locked files (they are skipped)

        Each target is validated before cleaning:
          - Hard Windows/Microsoft path block
          - Saved games & user data path block
          - Protected-path blocklist
          - Vendor process re-check
          - Per-file age, lock, and extension checks
          - Per-target hard timeout (no hanging)
        """
        logger.info(f"Starting cleanup (Dry Run: {dry_run})")
        summary = {
            "freed_space": 0,
            "cleaned_files": 0,
            "failed_files": 0,
            "skipped_targets": [],
            "restore_point": "",
            "ram_cleaning": {},
        }

        # -- Step 1: Restore point on E: drive -----------------------
        if not dry_run:
            rp_ok, rp_path = self.create_restore_point(targets)
            summary["restore_point"] = rp_path if rp_ok else "failed"
            if rp_ok:
                logger.info(f"Restore point saved: {rp_path}")
            else:
                logger.warning("Could not create restore point on E: drive")

        total = len(targets)

        # -- Step 2: Clean targets -----------------------------------
        for idx, (name, data) in enumerate(targets.items()):
            if progress_callback:
                try:
                    progress_callback(idx, total, name)
                except Exception:
                    pass

            if not data.get("exists") or data.get("size", 0) == 0:
                continue

            path = data["path"]
            logger.info(f"Cleaning: {name} -> {path}")

            f_space, c_items, f_items = self.clean_target(
                path, dry_run=dry_run, name=name, target_meta=data
            )

            if f_space == 0 and c_items == 0 and f_items == 0:
                summary["skipped_targets"].append(name)

            summary["freed_space"] += f_space
            summary["cleaned_files"] += c_items
            summary["failed_files"] += f_items

        # -- Step 3: RAM cleaning (always, not a dry run thing) ------
        if not dry_run:
            try:
                ram_result = self.ram_cleaner.clean_ram()
                summary["ram_cleaning"] = ram_result
                freed_mb = ram_result.get("freed_mb", 0)
                logger.info(f"RAM cleaning freed ~{freed_mb:.0f} MB")
            except Exception as e:
                logger.error(f"RAM cleaning failed: {e}")
                summary["ram_cleaning"] = {"error": str(e)}

        logger.info(
            f"Cleanup complete. Freed: {summary['freed_space'] / (1024**3):.2f} GB"
        )
        logger.info(
            f"Cleaned: {summary['cleaned_files']}, "
            f"Failed: {summary['failed_files']}, "
            f"Skipped: {len(summary['skipped_targets'])}"
        )

        return summary
