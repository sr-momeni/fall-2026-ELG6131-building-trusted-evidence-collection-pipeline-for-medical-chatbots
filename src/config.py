"""Read local application configuration without exposing credentials."""

import os
from pathlib import Path

from dotenv import dotenv_values

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
# Verified against https://platform.claude.com/docs/en/models/overview
DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"


def setting(name, default=""):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    try:
        values = dotenv_values(ENV_FILE, encoding="utf-8-sig", interpolate=False)
    except (OSError, UnicodeError):
        raise ValueError("Cannot read the project-root .env file as UTF-8.") from None
    return (values.get(name) or "").strip() or default


def anthropic_api_key():
    # Read on every new client; do not retain file credentials in os.environ.
    key = setting("ANTHROPIC_API_KEY")
    if not key:
        raise ValueError("ANTHROPIC_API_KEY is missing or empty. Save it in the project-root .env file, then click Ask again.")
    return key


def anthropic_model():
    return setting("ANTHROPIC_MODEL", DEFAULT_ANTHROPIC_MODEL)
