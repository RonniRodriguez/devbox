from __future__ import annotations

from pathlib import Path

WEB_DIST = Path(__file__).resolve().parents[2] / "web" / "dist"


def web_dist_exists() -> bool:
    return WEB_DIST.is_dir() and (WEB_DIST / "index.html").exists()
