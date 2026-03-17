"""
Centralized application settings with JSON persistence.
All subsystems read from this module at operation time.
"""

import os
import json
from utils.logger import get_logger

logger = get_logger("AppSettings")

SETTINGS_FILE = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")),
    "StorageOptimizer",
    "settings.json",
)

# Defaults
DEFAULT_SETTINGS = {
    "theme": "dark",
    "acrylic_effect": True,
    "gpu_enabled": True,
    "vram_budget_gb": 4,
    "embedding_model": "all-MiniLM-L6-v2",
    "anomaly_sensitivity": 0.05,
    "lazy_loading": True,
    "auto_restore_point": True,
    "quarantine_mode": True,
    "gemini_api_key": "AIzaSyDFwfcc43dyzLK7PuOMQ8FxJ_TT8BbwDTs",
}

_current_settings = dict(DEFAULT_SETTINGS)


def load_settings() -> dict:
    """Load settings from disk, returning defaults for any missing keys."""
    global _current_settings
    try:
        if os.path.exists(SETTINGS_FILE):
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                stored = json.load(f)
            # Merge with defaults so new keys are always present
            merged = dict(DEFAULT_SETTINGS)
            merged.update(stored)
            _current_settings = merged
            logger.info(f"Settings loaded from {SETTINGS_FILE}")
        else:
            _current_settings = dict(DEFAULT_SETTINGS)
            logger.info("No saved settings found — using defaults.")
    except Exception as e:
        logger.error(f"Failed to load settings: {e}")
        _current_settings = dict(DEFAULT_SETTINGS)
    return _current_settings


def save_settings(settings: dict):
    """Persist settings to disk."""
    global _current_settings
    _current_settings.update(settings)
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(_current_settings, f, indent=2)
        logger.info(f"Settings saved to {SETTINGS_FILE}")
    except Exception as e:
        logger.error(f"Failed to save settings: {e}")


def get(key: str, default=None):
    """Get a single setting value."""
    return _current_settings.get(key, DEFAULT_SETTINGS.get(key, default))


def get_all() -> dict:
    """Return all current settings."""
    return dict(_current_settings)


# Auto-load on import
load_settings()
