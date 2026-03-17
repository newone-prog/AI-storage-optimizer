"""
Shared Gemini REST API client for Storage Optimizer.

Uses urllib.request directly (NOT the google-generativeai SDK) to avoid
gRPC hanging issues on this machine. Both SLMProcessor and AICopilot
import from here to call Gemini 2.0 Flash.
"""

import json
import time
import urllib.request
import urllib.error
from typing import Optional

from utils.logger import get_logger

logger = get_logger("GeminiClient")

# ── Configuration ─────────────────────────────────────────────────────
# Fallback key baked in; overridden at call time by app_settings if available.
_FALLBACK_API_KEY = "AIzaSyDFwfcc43dyzLK7PuOMQ8FxJ_TT8BbwDTs"
GEMINI_MODEL = "gemini-2.0-flash"
DEFAULT_TIMEOUT = 15  # seconds
MAX_RETRIES = 2
RETRY_BACKOFF = 2  # seconds between retries


def _get_api_key() -> str:
    """Return the Gemini API key from settings, falling back to the built-in key."""
    try:
        from core import app_settings

        key = app_settings.get("gemini_api_key", "")
        if key:
            return key
    except Exception:
        pass
    return _FALLBACK_API_KEY


def _build_endpoint(api_key: str) -> str:
    return (
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}"
        f":generateContent?key={api_key}"
    )


def generate(
    prompt: str,
    *,
    max_tokens: int = 256,
    temperature: float = 0.7,
    timeout: int = DEFAULT_TIMEOUT,
    system_instruction: Optional[str] = None,
) -> Optional[str]:
    """
    Send a prompt to Gemini 2.0 Flash and return the text response.

    Returns None on any failure (rate-limit, network error, timeout, etc.)
    so callers can fall back to template-based responses.
    """
    # Build request body
    contents = [{"parts": [{"text": prompt}]}]

    body: dict = {
        "contents": contents,
        "generationConfig": {
            "maxOutputTokens": max_tokens,
            "temperature": temperature,
        },
    }

    if system_instruction:
        body["systemInstruction"] = {"parts": [{"text": system_instruction}]}

    data = json.dumps(body).encode("utf-8")

    endpoint = _build_endpoint(_get_api_key())

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            req = urllib.request.Request(
                endpoint,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                result = json.loads(resp.read().decode("utf-8"))

            # Extract text from response
            candidates = result.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    text = parts[0].get("text", "").strip()
                    if text:
                        return text

            logger.warning("Gemini returned empty response on attempt %d", attempt)
            return None

        except urllib.error.HTTPError as e:
            if e.code == 429:
                # Rate limited — back off and retry
                logger.warning(
                    "Gemini rate limited (429) on attempt %d/%d, retrying in %ds...",
                    attempt,
                    MAX_RETRIES,
                    RETRY_BACKOFF * attempt,
                )
                if attempt < MAX_RETRIES:
                    time.sleep(RETRY_BACKOFF * attempt)
                    continue
                else:
                    logger.error(
                        "Gemini rate limit exhausted after %d attempts", MAX_RETRIES
                    )
                    return None
            else:
                logger.error("Gemini HTTP error %d: %s", e.code, e.reason)
                return None

        except (urllib.error.URLError, OSError) as e:
            logger.error("Gemini network error on attempt %d: %s", attempt, e)
            if attempt < MAX_RETRIES:
                time.sleep(RETRY_BACKOFF)
                continue
            return None

        except Exception as e:
            logger.error("Gemini unexpected error: %s", e)
            return None

    return None
