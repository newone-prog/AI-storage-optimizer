"""
SLM Processor — provides natural language explanations for storage anomalies.

Uses Gemini 2.0 Flash via REST API for high-quality explanations,
with a robust template-based fallback if the API is unavailable.
"""

import os
from utils.logger import get_logger

logger = get_logger("SLMProcessor")


# ── Template-based fallback responses ─────────────────────────────────
_TEMPLATES = {
    "Stale Cache": (
        "Stale cache files ({size_gb:.2f} GB) in {location} are leftover "
        "temporary data that Windows and applications no longer need. "
        "Deleting them is safe and will free up disk space without affecting "
        "application functionality - caches are rebuilt automatically as needed."
    ),
    "Node/Pip Dependencies": (
        "Developer dependency folders ({size_gb:.2f} GB) in {location} contain "
        "packages from previous projects. These can be safely removed and "
        "reinstalled with 'npm install' or 'pip install' when needed. "
        "Removing unused node_modules and .venv folders is a common cleanup step."
    ),
    "Orphaned File": (
        "This orphaned file ({size_gb:.2f} GB at {location}) appears to belong "
        "to a program that has been uninstalled. It is no longer serving any "
        "purpose and can be safely deleted to reclaim disk space."
    ),
}

_DEFAULT_TEMPLATE = (
    "These {anomaly_type} files are consuming {size_gb:.2f} GB at {location}. "
    "They can be safely removed to free up disk space."
)


class SLMProcessor:
    """Provides natural language explanations for storage anomalies using Gemini AI."""

    def __init__(self):
        self.is_loaded = True  # Always ready — no model to load
        logger.info("SLM Processor initialized (Gemini 2.0 Flash backend)")

    def _template_fallback(
        self, anomaly_type: str, item_path: str, size_gb: float
    ) -> str:
        """Generate a template-based explanation when the API is unavailable."""
        location = os.path.basename(item_path)
        template = _TEMPLATES.get(anomaly_type, _DEFAULT_TEMPLATE)
        return template.format(
            anomaly_type=anomaly_type,
            size_gb=size_gb,
            location=location,
        )

    def generate_explanation(
        self, anomaly_type: str, item_path: str, size_gb: float
    ) -> str:
        """Translates technical storage telemetry into human-readable advice."""
        # Try Gemini first
        try:
            from core.gemini_client import generate as gemini_generate

            prompt = (
                f"You are a Windows storage optimization expert. In 1-2 concise sentences, "
                f"explain why it is safe for a user to delete {size_gb:.2f} GB of "
                f"{anomaly_type} files located at '{os.path.basename(item_path)}'. "
                f"Be reassuring and specific about why these files are safe to remove."
            )

            response = gemini_generate(
                prompt,
                max_tokens=80,
                temperature=0.7,
                timeout=10,
            )

            if response and len(response) > 15:
                # Capitalize first letter and return
                return response[0].upper() + response[1:]

        except Exception as e:
            logger.warning(f"Gemini call failed, using template fallback: {e}")

        # Fallback to templates
        return self._template_fallback(anomaly_type, item_path, size_gb)

    def release_model(self):
        """No-op — no local model to release. Kept for API compatibility."""
        pass
