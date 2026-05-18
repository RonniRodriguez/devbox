from __future__ import annotations

import os
from pathlib import Path

API_HOST = os.environ.get("DEVBOX_API_HOST", "0.0.0.0")
API_PORT = int(os.environ.get("DEVBOX_API_PORT", "8080"))
API_TOKEN = os.environ.get("DEVBOX_API_TOKEN", "")  # empty = no auth (local dev)

PROJECT_ROOT = Path(__file__).resolve().parents[2]  # repo root (Devbox/)
DEFAULT_SQLITE = PROJECT_ROOT / ".devbox" / "api.db"

STORE_BACKEND = os.environ.get("DEVBOX_STORE", "sqlite")  # sqlite | dynamodb
DYNAMODB_TABLE = os.environ.get("DEVBOX_DYNAMODB_TABLE", "devbox-devboxes")
SQLITE_PATH = Path(os.environ.get("DEVBOX_SQLITE_PATH", DEFAULT_SQLITE))

TERRAFORM_DIR = Path(__file__).resolve().parents[2] / "terraform"
DEVBOX_DIR = Path.home() / ".devbox"
KEY_PRIVATE = DEVBOX_DIR / "devbox"
KEY_PUBLIC = DEVBOX_DIR / "devbox.pub"
