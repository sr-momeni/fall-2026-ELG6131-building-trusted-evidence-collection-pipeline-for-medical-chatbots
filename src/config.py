"""Read local application configuration without exposing credentials."""

import os
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"


def setting(name, default=""):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    try:
        values = dotenv_values(ENV_FILE, encoding="utf-8-sig", interpolate=False)
    except (OSError, UnicodeError):
        raise ValueError("Cannot read the project-root .env file as UTF-8.") from None
    return (values.get(name) or "").strip() or default


def gemini_api_key():
    # Read on every new client; do not retain file credentials in os.environ.
    key = setting("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY is missing or empty. Save it in the project-root .env file, then click Ask again.")
    return key


def gemini_model():
    return setting("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
