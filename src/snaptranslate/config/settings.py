"""Paths for persistent user data, kept outside the installation directory."""

from __future__ import annotations

import os
from pathlib import Path


def get_user_data_dir() -> Path:
    """Return the per-user SnapTranslate data directory."""
    base = os.environ.get("LOCALAPPDATA")
    if base:
        return Path(base) / "SnapTranslate"
    return Path.home() / ".snaptranslate"
