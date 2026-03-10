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
#  Extensions considered "installer leftovers" in the Downloads folder
# ════════════════════════════════════════════════════════════════════════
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


# ════════════════════════════════════════════════════════════════════════
#  Low-level deletion helpers
# ════════════════════════════════════════════════════════════════════════


def _force_remove_readonly(func, path, excinfo):
    """Error handler for shutil.rmtree — strips read-only flag and retries."""
    try:
        os.chmod(path, stat.S_IWRITE | stat.S_IREAD)
        func(path)
    except Exception:
        pass


def _take_ownership(path: str):
    """Use icacls to grant full control to the current user via admin shell."""
    try:
        subprocess.run(
            ["icacls", path, "/grant", f"{os.environ.get('USERNAME', 'Everyone')}:F"],
            capture_output=True,
            timeout=5,
        )
    except Exception:
        pass


def _force_delete_file(file_path: str) -> bool:
    """
    Aggressively try to delete a single file using multiple strategies:
    1. Normal os.remove
    2. Strip read-only flag + retry
    3. Take ownership via icacls + retry
    4. Force delete via cmd (del /f)
    """
    # Strategy 1: Direct delete
    try:
        os.remove(file_path)
        return True
    except PermissionError:
        pass
    except Exception:
        return False

    # Strategy 2: Remove read-only attribute
    try:
        os.chmod(file_path, stat.S_IWRITE | stat.S_IREAD)
        os.remove(file_path)
        return True
    except Exception:
        pass

    # Strategy 3: Take ownership and retry
    try:
        _take_ownership(file_path)
        os.chmod(file_path, stat.S_IWRITE | stat.S_IREAD)
        os.remove(file_path)
        return True
    except Exception:
        pass

    # Strategy 4: Force delete via cmd
    try:
        subprocess.run(
            ["cmd", "/c", "del", "/f", "/q", file_path], capture_output=True, timeout=5
        )
        if not os.path.exists(file_path):
            return True
    except Exception:
        pass

    return False


def _force_delete_dir(dir_path: str) -> bool:
    """Aggressively try to remove a directory."""
    # Strategy 1: shutil with force handler
    try:
        shutil.rmtree(dir_path, onerror=_force_remove_readonly)
        if not os.path.exists(dir_path):
            return True
    except Exception:
        pass

    # Strategy 2: Take ownership recursively + force delete
    try:
        subprocess.run(
            [
                "icacls",
                dir_path,
                "/grant",
                f"{os.environ.get('USERNAME', 'Everyone')}:F",
                "/T",
            ],
            capture_output=True,
            timeout=10,
        )
        subprocess.run(
            ["cmd", "/c", "rd", "/s", "/q", dir_path], capture_output=True, timeout=10
        )
        if not os.path.exists(dir_path):
            return True
    except Exception:
        pass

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

    def clean_target(self, path: str, dry_run=True, name: str = ""):
        """
        Safely removes contents of a target directory or a single file.
        Special handling for 'Downloads Installer Leftovers' — only removes
        installer-type files, not user documents.
        """
        if not os.path.exists(path):
            return 0, 0, 0

        logger.info(f"Targeting: {path} (Dry Run: {dry_run})")
        stats = {"freed_space": 0, "cleaned_items": 0, "failed_items": 0}

        # ── Handle single file targets (MEMORY.DMP, IconCache.db, etc.) ──
        if os.path.isfile(path):
            try:
                size = os.path.getsize(path)
                if not dry_run:
                    if not _force_delete_file(path):
                        return 0, 0, 1
                stats["freed_space"] = size
                stats["cleaned_items"] = 1
                return (
                    stats["freed_space"],
                    stats["cleaned_items"],
                    stats["failed_items"],
                )
            except Exception:
                return 0, 0, 1

        # ── Special mode for Downloads — only clean installer leftovers ──
        is_downloads = "downloads" in name.lower() and "installer" in name.lower()

        try:
            entries = os.listdir(path)
        except PermissionError:
            _take_ownership(path)
            try:
                entries = os.listdir(path)
            except Exception:
                return 0, 0, 1

        for item in entries:
            item_path = os.path.join(path, item)
            try:
                if os.path.islink(item_path):
                    continue

                if os.path.isfile(item_path):
                    # For Downloads, only clean installer-type extensions
                    if is_downloads:
                        ext = os.path.splitext(item)[1].lower()
                        if ext not in INSTALLER_EXTENSIONS:
                            continue

                    size = os.path.getsize(item_path)
                    if not dry_run:
                        deleted = False
                        if self.use_quarantine and HAS_SEND2TRASH and _send2trash:
                            try:
                                _send2trash(item_path)
                                deleted = True
                            except Exception:
                                pass
                        if not deleted:
                            if not _force_delete_file(item_path):
                                stats["failed_items"] += 1
                                continue
                    stats["freed_space"] += size
                    stats["cleaned_items"] += 1

                elif os.path.isdir(item_path):
                    # For Downloads, skip subdirectories (user content)
                    if is_downloads:
                        continue

                    dir_size = 0
                    for dirpath, _, filenames in os.walk(item_path):
                        for f in filenames:
                            fp = os.path.join(dirpath, f)
                            if not os.path.islink(fp):
                                try:
                                    dir_size += os.path.getsize(fp)
                                except Exception:
                                    pass

                    if not dry_run:
                        deleted = False
                        if self.use_quarantine and HAS_SEND2TRASH and _send2trash:
                            try:
                                _send2trash(item_path)
                                deleted = True
                            except Exception:
                                pass
                        if not deleted:
                            if not _force_delete_dir(item_path):
                                stats["failed_items"] += 1
                                continue
                    stats["freed_space"] += dir_size
                    stats["cleaned_items"] += 1

            except Exception as e:
                logger.debug(f"Locked: {item_path} - {e}")
                stats["failed_items"] += 1

        return stats["freed_space"], stats["cleaned_items"], stats["failed_items"]

    # ── Multi-target cleaning ────────────────────────────────────

    def clean(self, targets, dry_run=True, progress_callback=None):
        """
        Executes cleanup with full access. Falls back to force-delete
        strategies when standard deletion fails.

        Optional progress_callback(current_index, total_count, target_name).
        """
        logger.info(f"Starting cleanup (Dry Run: {dry_run}, Force Mode: ON)")
        summary = {"freed_space": 0, "cleaned_files": 0, "failed_files": 0}
        total = len(targets)

        for idx, (name, data) in enumerate(targets.items()):
            if progress_callback:
                try:
                    progress_callback(idx, total, name)
                except Exception:
                    pass

            if not data.get("exists") or data.get("size") == 0:
                continue

            path = data["path"]
            logger.info(f"Cleaning: {name} -> {path}")

            f_space, c_items, f_items = self.clean_target(
                path, dry_run=dry_run, name=name
            )

            summary["freed_space"] += f_space
            summary["cleaned_files"] += c_items
            summary["failed_files"] += f_items

        logger.info(
            f"Cleanup complete. Freed: {summary['freed_space'] / (1024**3):.2f} GB"
        )
        logger.info(
            f"Cleaned: {summary['cleaned_files']}, Failed: {summary['failed_files']}"
        )

        return summary
