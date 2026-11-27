"""Centralized configuration for the LSB v3.0 PoC web application."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    APP_VERSION = "3.0"
    REPO_URL = "https://github.com/ujjcl/LSB"

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    OUTPUT_FOLDER = BASE_DIR / "static" / "output"
    ALLOWED_IMAGE_EXTENSIONS = frozenset({"png", "jpg", "jpeg", "bmp", "webp"})
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB upload limit
    MAX_TEXT_FILE_BYTES = 1 * 1024 * 1024  # 1 MB .txt file limit

    FILE_TTL_HOURS = 24
    CLEANUP_INTERVAL_SECONDS = 3600
    IMMUNE_FILES = frozenset({"encrypted_demo.png", ".gitkeep"})

    DEMO_FILENAME = "encrypted_demo.png"
    DEMO_KEY = "lut2ZA-TScpDl3wS8g7RJ2B3F7r5DwcfVEikuCpqhWQ="
