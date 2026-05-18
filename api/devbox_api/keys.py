from __future__ import annotations

import subprocess
from pathlib import Path

from .config import DEVBOX_DIR, KEY_PRIVATE, KEY_PUBLIC


def keys_exist() -> bool:
    return KEY_PRIVATE.exists() and KEY_PUBLIC.exists()


def ensure_ssh_keys() -> str:
    """Create ~/.devbox SSH key pair if missing (same as `devbox init`). Returns public key."""
    if keys_exist():
        return KEY_PUBLIC.read_text().strip()

    try:
        DEVBOX_DIR.mkdir(parents=True, exist_ok=True)
        DEVBOX_DIR.chmod(0o700)
    except OSError as e:
        raise RuntimeError(f"Cannot create {DEVBOX_DIR}: {e}") from e

    result = subprocess.run(
        ["ssh-keygen", "-t", "ed25519", "-f", str(KEY_PRIVATE), "-N", "", "-C", "devbox"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "ssh-keygen failed").strip()
        raise RuntimeError(f"ssh-keygen failed: {err}")

    if not KEY_PUBLIC.exists():
        raise RuntimeError(f"ssh-keygen did not create {KEY_PUBLIC}")

    KEY_PRIVATE.chmod(0o600)
    return KEY_PUBLIC.read_text().strip()


def public_key_path() -> Path:
    return KEY_PUBLIC
