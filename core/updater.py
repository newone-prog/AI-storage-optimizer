"""
Over-The-Air (OTA) Updater for AI Storage Optimizer.

Pulls the latest source files directly from the GitHub repository,
compares them against a local manifest, downloads only changed / new
files, removes deleted files, and relaunches the application.

Flow:
  1. Fetch the latest commit SHA on the default branch (master).
  2. Fetch the full Git tree (recursive) for that commit.
  3. Compare each blob SHA against the local manifest to find changes.
  4. Download changed / new files via the GitHub raw content API.
  5. Write files to a staging directory.
  6. Launch a batch helper that waits for the app to close, copies the
     staged files over the install directory, cleans up removed files,
     and relaunches the exe.

The app runs elevated (admin) so the updater has write access to the
install directory under Program Files.
"""

import os
import sys
import json
import shutil
import hashlib
import tempfile
import subprocess
import urllib.request
import urllib.error
import py_compile
from pathlib import Path

from core.version import APP_VERSION, GITHUB_REPO
from utils.logger import get_logger

log = get_logger(__name__)

_BRANCH = "master"
_API_BASE = f"https://api.github.com/repos/{GITHUB_REPO}"
_RAW_BASE = f"https://raw.githubusercontent.com/{GITHUB_REPO}/{_BRANCH}"

# Files and directories that the updater should manage.
# Only these top-level paths from the repo are synced into the install dir.
# Everything else (build artifacts, test files, etc.) is ignored.
_SYNC_PATHS = (
    "core/",
    "gui/",
    "utils/",
    "main.py",
    "requirements.txt",
    "icon.ico",
    "icon.png",
)

# Files to never overwrite (user data, local config, etc.)
_NEVER_OVERWRITE = {
    "crash_report.txt",
    "logs/",
}


# Where we store the local manifest of file SHAs after each successful update.
def _manifest_path() -> Path:
    appdata = os.environ.get("APPDATA", "")
    return Path(appdata) / "StorageOptimizer" / "update_manifest.json"


def _install_dir() -> Path:
    """Return the directory that contains the running exe (or the project root
    when running from source)."""
    if getattr(sys, "frozen", False):
        # Frozen exe lives in e.g. C:\Program Files\AI Storage Optimizer\
        # but the Python source lives inside _internal/
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent


def _source_dir() -> Path:
    """Return the directory where Python source files live.
    In a PyInstaller onedir build this is <install>/_internal/.
    When running from source, this is the project root."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent / "_internal"
    return Path(__file__).resolve().parent.parent


# ──────────────────────────────────────────────────────────────────────
# HTTP helpers
# ──────────────────────────────────────────────────────────────────────


def _api_get(url: str, timeout: int = 30):
    """GET a GitHub API endpoint and return parsed JSON."""
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "AIStorageOptimizer-Updater",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _download_raw(path: str, timeout: int = 30) -> bytes:
    """Download a single file from the repo via raw.githubusercontent.com."""
    url = f"{_RAW_BASE}/{path}"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "AIStorageOptimizer-Updater",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


# ──────────────────────────────────────────────────────────────────────
# Manifest management
# ──────────────────────────────────────────────────────────────────────


def _load_manifest() -> dict:
    """Load the local file manifest: {relative_path: git_blob_sha}."""
    p = _manifest_path()
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def _save_manifest(manifest: dict):
    """Persist the manifest to disk."""
    p = _manifest_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


# ──────────────────────────────────────────────────────────────────────
# Step 1 – Check for changes
# ──────────────────────────────────────────────────────────────────────


def _should_sync(path: str) -> bool:
    """Return True if a repo path falls under our sync scope."""
    for prefix in _SYNC_PATHS:
        if prefix.endswith("/"):
            if path.startswith(prefix):
                return True
        else:
            if path == prefix:
                return True
    return False


def check_for_update(progress_callback=None) -> dict | None:
    """Compare the remote repo tree against the local manifest.

    Returns a dict with:
        - ``commit_sha``: the latest commit hash
        - ``changed``: list of {path, sha} dicts for new/modified files
        - ``deleted``: list of path strings for removed files
        - ``total_changed``: int count
        - ``remote_tree``: full {path: sha} map (used later by apply)

    Returns None if everything is up to date or on error.
    """
    try:
        # 1. Get latest commit SHA on the branch
        branch_url = f"{_API_BASE}/branches/{_BRANCH}"
        branch_data = _api_get(branch_url)
        commit_sha = branch_data["commit"]["sha"]
        tree_sha = branch_data["commit"]["commit"]["tree"]["sha"]

        if progress_callback:
            progress_callback("Fetching file tree...")

        # 2. Get the full recursive tree
        tree_url = f"{_API_BASE}/git/trees/{tree_sha}?recursive=1"
        tree_data = _api_get(tree_url)

        # Build remote map: {path: sha} for blobs only
        remote_tree = {}
        for item in tree_data.get("tree", []):
            if item["type"] == "blob" and _should_sync(item["path"]):
                remote_tree[item["path"]] = item["sha"]

        # 3. Compare against local manifest
        local_manifest = _load_manifest()

        changed = []
        for path, sha in remote_tree.items():
            if local_manifest.get(path) != sha:
                changed.append({"path": path, "sha": sha})

        deleted = []
        for path in local_manifest:
            if path not in remote_tree and _should_sync(path):
                deleted.append(path)

        if not changed and not deleted:
            log.info("App is up to date (commit %s)", commit_sha[:8])
            return None

        log.info(
            "Update available: %d changed, %d deleted (commit %s)",
            len(changed),
            len(deleted),
            commit_sha[:8],
        )

        return {
            "commit_sha": commit_sha,
            "changed": changed,
            "deleted": deleted,
            "total_changed": len(changed),
            "remote_tree": remote_tree,
        }

    except Exception as exc:
        log.warning("Update check failed: %s", exc)
        return None


# ──────────────────────────────────────────────────────────────────────
# Step 2 – Download changed files
# ──────────────────────────────────────────────────────────────────────


def download_updates(
    update_info: dict,
    progress_callback=None,
) -> Path:
    """Download all changed files into a staging directory.

    *progress_callback* is called with (files_done, total_files).

    Returns the path to the staging directory.
    """
    staging = Path(tempfile.gettempdir()) / "AIStorageOptimizer_staging"

    # Clean previous staging
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    changed = update_info["changed"]
    total = len(changed)
    is_frozen = getattr(sys, "frozen", False)

    for i, item in enumerate(changed, 1):
        rel_path = item["path"]
        log.info("Downloading [%d/%d]: %s", i, total, rel_path)

        try:
            content = _download_raw(rel_path)
        except Exception as exc:
            log.error("Failed to download %s: %s", rel_path, exc)
            raise

        dest = staging / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)

        # For frozen builds: compile .py files to .pyc so they override
        # the existing bytecode in _internal/.  PyInstaller with
        # noarchive=True stores individual .pyc files on disk; replacing
        # those is the only reliable way to update code.
        if is_frozen and rel_path.endswith(".py"):
            try:
                pyc_path = dest.with_suffix(".pyc")
                py_compile.compile(str(dest), cfile=str(pyc_path), doraise=True)
                log.info("Compiled %s -> .pyc", rel_path)
            except py_compile.PyCompileError as exc:
                log.warning(
                    "Failed to compile %s: %s (will copy .py as-is)", rel_path, exc
                )

        if progress_callback:
            progress_callback(i, total)

    # Write a metadata file so the batch script knows what to delete
    deleted = update_info.get("deleted", [])
    meta = {
        "commit_sha": update_info["commit_sha"],
        "deleted": deleted,
        "remote_tree": update_info["remote_tree"],
    }
    (staging / "_update_meta.json").write_text(
        json.dumps(meta, indent=2), encoding="utf-8"
    )

    log.info("All %d files staged at %s", total, staging)
    return staging


# ──────────────────────────────────────────────────────────────────────
# Step 3 – Apply (swap files and relaunch)
# ──────────────────────────────────────────────────────────────────────


def apply_update(staging_dir: Path) -> None:
    """Copy staged files into the install directory, delete removed files,
    update the manifest, and relaunch the app.

    After calling this function, the current process will exit.
    """
    source_dir = _source_dir()
    install_dir = _install_dir()

    # Read metadata
    meta_file = staging_dir / "_update_meta.json"
    meta = json.loads(meta_file.read_text(encoding="utf-8"))
    deleted_files = meta.get("deleted", [])
    remote_tree = meta.get("remote_tree", {})
    commit_sha = meta.get("commit_sha", "unknown")

    # Remove the metadata file so it doesn't get copied
    meta_file.unlink(missing_ok=True)

    pid = os.getpid()
    exe_name = "AIStorageOptimizer.exe"
    exe_path = install_dir / exe_name

    # Build the list of delete commands for removed files
    delete_cmds = ""
    for rel_path in deleted_files:
        # In frozen builds, source files are under _internal/
        if getattr(sys, "frozen", False):
            abs_path = source_dir / rel_path
        else:
            abs_path = source_dir / rel_path
        delete_cmds += f'if exist "{abs_path}" del /f /q "{abs_path}"\n'
        # Also delete the .pyc companion in frozen builds
        if getattr(sys, "frozen", False) and rel_path.endswith(".py"):
            pyc_path = abs_path.with_suffix(".pyc")
            delete_cmds += f'if exist "{pyc_path}" del /f /q "{pyc_path}"\n'

    # Determine the copy target: _internal/ for frozen, project root for source
    copy_target = source_dir

    # Write the batch script
    script_path = install_dir / "_apply_update.bat"
    bat_content = f"""@echo off
title AI Storage Optimizer - Applying Update...
echo ============================================
echo   AI Storage Optimizer -- OTA Update
echo ============================================
echo.
echo Waiting for application to close (PID {pid})...

:waitloop
tasklist /FI "PID eq {pid}" 2>NUL | find "{pid}" >NUL
if %ERRORLEVEL%==0 (
    timeout /t 1 /nobreak >NUL
    goto waitloop
)

echo Application closed. Applying update...

rem -- Copy new and changed files --
xcopy "{staging_dir}\\*" "{copy_target}\\" /E /Y /I /Q
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: File copy failed with code %ERRORLEVEL%
    pause
    exit /b 1
)

rem -- Delete removed files --
{delete_cmds}

rem -- Clean up staging directory --
rmdir /s /q "{staging_dir}" 2>NUL

echo.
echo Update applied successfully (commit {commit_sha[:8]}).
echo Restarting AI Storage Optimizer...
echo.

start "" "{exe_path}"

rem -- Self-delete this script --
del "%~f0"
"""

    script_path.write_text(bat_content, encoding="utf-8")

    # Save the updated manifest BEFORE exiting so the next launch sees it.
    _save_manifest(remote_tree)

    log.info("Launching update script and exiting (commit %s)...", commit_sha[:8])

    # Launch the batch script in a fully detached process
    subprocess.Popen(
        ["cmd.exe", "/c", str(script_path)],
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS,
        close_fds=True,
    )

    # Exit the app so the script can overwrite locked files
    sys.exit(0)
