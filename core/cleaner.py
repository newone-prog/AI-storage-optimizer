"""
Storage Cleaner — Safe Deletion Engine
========================================
Deletes files identified by the scanner, with multiple layers of protection
to ensure no running application or important system file is harmed.

SAFETY LAYERS:
  1. Protected-path blocklist — hard-coded paths that can never be deleted.
  2. File-age gate — files younger than MIN_AGE_SECONDS are skipped.
  3. File-lock detection — files that are currently open are skipped.
  4. Process-awareness — re-checks running processes before cleaning
     any target tagged with skip_if_running.
  5. Downloads safety filter — only removes installer-type extensions.
  6. Thumbnail cache filter — only removes thumbcache_*.db files.
  7. Recycle-bin first — uses send2trash when available for recoverability.
"""

import os
import stat
import shutil
import subprocess
import time

try:
    from send2trash import send2trash as _send2trash

    HAS_SEND2TRASH = True
except ImportError:
    HAS_SEND2TRASH = False
    _send2trash = None  # type: ignore

from utils.logger import get_logger

logger = get_logger("Cleaner")

# ════════════════════════════════════════════════════════════════════════
#  Safety constants
# ════════════════════════════════════════════════════════════════════════

# Minimum file age in seconds before deletion is allowed.
MIN_AGE_SECONDS = 3600  # 1 hour — files newer than this are skipped

# Extensions considered "installer leftovers" in the Downloads folder.
# We will ONLY delete files matching these extensions from Downloads.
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
}

# File patterns allowed for Thumbnail Cache cleaning
# (only thumbcache db files, not the full Explorer directory)
THUMBCACHE_PATTERNS = {"thumbcache_", "iconcache_"}

# Absolute paths that must NEVER be deleted, regardless of target config.
PROTECTED_PATHS = {
    os.path.normpath(p).lower()
    for p in [
        "C:\\Windows\\System32",
        "C:\\Windows\\SysWOW64",
        "C:\\Windows\\WinSxS",
        "C:\\Program Files",
        "C:\\Program Files (x86)",
        "C:\\Users",
        "C:\\ProgramData\\Microsoft\\Windows\\Start Menu",
        os.environ.get("USERPROFILE", "C:\\Users\\Default"),
        os.environ.get("APPDATA", ""),
        os.environ.get("LOCALAPPDATA", ""),
    ]
    if p
}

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
}


# ════════════════════════════════════════════════════════════════════════
#  Low-level helpers
# ════════════════════════════════════════════════════════════════════════


def _is_file_locked(filepath: str) -> bool:
    """Check if a file is currently locked / in use by another process."""
    try:
        with open(filepath, "r+b"):
            return False
    except (PermissionError, OSError):
        return True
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
            # path is the blocked dir itself or something inside it at root level
            # We block the dir itself, but allow cleaning contents OF targets
            if norm == blocked:
                return True
        # Block if path is a PARENT of a protected path
        if blocked.startswith(norm + os.sep):
            return True
    return False


def _is_critical_file(filepath: str) -> bool:
    """Return True if the file has a critical system extension."""
    ext = os.path.splitext(filepath)[1].lower()
    return ext in CRITICAL_EXTENSIONS


def _force_remove_readonly(func, path, excinfo):
    """Error handler for shutil.rmtree — strips read-only flag and retries."""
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
    """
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

    # Strategy 1: Recycle bin (safest — user can recover)
    if use_quarantine and HAS_SEND2TRASH and _send2trash:
        try:
            _send2trash(file_path)
            return True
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
    # If the file can't be deleted normally, it's likely in use or
    # system-protected — leave it alone.
    logger.debug(f"Could not delete (permission denied): {file_path}")
    return False


def _safe_delete_dir(dir_path: str, use_quarantine: bool = True) -> bool:
    """Safely remove a directory tree. Returns True on success."""
    # Strategy 1: Recycle bin
    if use_quarantine and HAS_SEND2TRASH and _send2trash:
        try:
            _send2trash(dir_path)
            if not os.path.exists(dir_path):
                return True
        except Exception:
            pass

    # Strategy 2: shutil.rmtree with readonly handler
    try:
        shutil.rmtree(dir_path, onerror=_force_remove_readonly)
        if not os.path.exists(dir_path):
            return True
    except Exception:
        pass

    # We intentionally do NOT use icacls/takeownership or cmd rd /s /q.
    # If the directory can't be removed, something is actively using it.
    logger.debug(f"Could not remove directory: {dir_path}")
    return False


# ════════════════════════════════════════════════════════════════════════
#  Process re-check (used right before cleaning a target)
# ════════════════════════════════════════════════════════════════════════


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


# ════════════════════════════════════════════════════════════════════════
#  Main StorageCleaner class
# ════════════════════════════════════════════════════════════════════════


class StorageCleaner:
    def __init__(self):
        self.use_quarantine = True  # Default: send to Recycle Bin first

    def create_restore_point(self, name="PreOptimization"):
        """Creates a Windows System Restore point before proceeding."""
        logger.info(f"Creating System Restore Point: {name}...")
        try:
            cmd = (
                f"powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "
                f"\"Checkpoint-Computer -Description '{name}' "
                f"-RestorePointType 'MODIFY_SETTINGS'\""
            )
            result = subprocess.run(
                cmd, shell=True, capture_output=True, text=True, check=True
            )
            logger.info("Restore point created successfully.")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to create restore point: {e.stderr}")
            return False
        except Exception as e:
            logger.error(f"Error creating restore point: {e}")
            return False

    # ── Single-target cleaning ───────────────────────────────────

    def clean_target(
        self, path: str, dry_run=True, name: str = "", target_meta: dict | None = None
    ):
        """
        Safely removes contents of a target directory or a single file.

        SAFETY:
          - Checks protected-path blocklist
          - Re-checks if the vendor app is running (for tagged targets)
          - Skips locked files, young files, critical system extensions
          - Downloads: only removes installer-type files
          - Thumbnail Cache: only removes thumbcache_*.db files
        """
        if not os.path.exists(path):
            return 0, 0, 0

        meta = target_meta or {}

        # ── SAFETY: Protected path check ──────────────────────────
        if _is_protected_path(path):
            logger.warning(f"BLOCKED clean of protected path: {path}")
            return 0, 0, 0

        # ── SAFETY: Re-check if vendor app started since scan ─────
        vendor = meta.get("vendor", "")
        if vendor and meta.get("skip_if_running", False):
            running = _get_running_process_names()
            if _is_vendor_running(vendor, running):
                logger.warning(f"BLOCKED clean of '{name}' — {vendor} is now running")
                return 0, 0, 0

        logger.info(f"Cleaning: {path} (Dry Run: {dry_run})")
        stats = {"freed_space": 0, "cleaned_items": 0, "failed_items": 0}

        # ── Handle single file targets (MEMORY.DMP, IconCache.db) ─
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

        # ── Determine cleaning mode ──────────────────────────────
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
            item_path = os.path.join(path, item)
            try:
                if os.path.islink(item_path):
                    continue

                if os.path.isfile(item_path):
                    # ── Downloads filter: only installer extensions ──
                    if is_downloads:
                        ext = os.path.splitext(item)[1].lower()
                        if ext not in INSTALLER_EXTENSIONS:
                            continue

                    # ── Thumbnail cache filter ───────────────────────
                    if is_thumbcache:
                        name_lower = item.lower()
                        if not any(
                            name_lower.startswith(p) for p in THUMBCACHE_PATTERNS
                        ):
                            continue

                    # ── Critical extension guard ─────────────────────
                    if _is_critical_file(item_path):
                        continue

                    # ── Age check ────────────────────────────────────
                    if _is_file_too_young(item_path):
                        continue

                    # ── Lock check ───────────────────────────────────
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

                    dir_size = 0
                    dir_has_locked = False
                    for dirpath, _, filenames in os.walk(item_path):
                        for f in filenames:
                            fp = os.path.join(dirpath, f)
                            if os.path.islink(fp):
                                continue
                            # Skip critical files inside directories
                            if _is_critical_file(fp):
                                dir_has_locked = True
                                continue
                            try:
                                dir_size += os.path.getsize(fp)
                            except Exception:
                                pass

                    # If the directory contains critical system files,
                    # skip it entirely rather than risk partial deletion.
                    if dir_has_locked:
                        logger.debug(
                            f"SKIPPED dir (contains critical files): {item_path}"
                        )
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

    # ── Multi-target cleaning ────────────────────────────────────

    def clean(self, targets, dry_run=True, progress_callback=None):
        """
        Executes cleanup across all selected targets.

        Each target is validated before cleaning:
          - Protected-path blocklist
          - Vendor process re-check
          - Per-file age, lock, and extension checks

        Optional progress_callback(current_index, total_count, target_name).
        """
        logger.info(f"Starting cleanup (Dry Run: {dry_run})")
        summary = {
            "freed_space": 0,
            "cleaned_files": 0,
            "failed_files": 0,
            "skipped_targets": [],
        }
        total = len(targets)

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
                # Target was blocked by safety checks
                summary["skipped_targets"].append(name)

            summary["freed_space"] += f_space
            summary["cleaned_files"] += c_items
            summary["failed_files"] += f_items

        logger.info(
            f"Cleanup complete. Freed: {summary['freed_space'] / (1024**3):.2f} GB"
        )
        logger.info(
            f"Cleaned: {summary['cleaned_files']}, "
            f"Failed: {summary['failed_files']}, "
            f"Skipped: {len(summary['skipped_targets'])}"
        )

        return summary
