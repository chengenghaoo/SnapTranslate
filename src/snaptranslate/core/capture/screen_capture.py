"""Capture a selected virtual-desktop rectangle to a temporary PNG."""

from __future__ import annotations

import tempfile
from pathlib import Path

import mss
from PIL import Image


def capture_region(left: int, top: int, width: int, height: int) -> Path:
    """Capture a screen rectangle, including coordinates on multi-monitor desktops."""
    if width <= 0 or height <= 0:
        raise ValueError("Screenshot width and height must be positive.")

    with mss.mss() as screen:
        shot = screen.grab({"left": left, "top": top, "width": width, "height": height})
        image = Image.frombytes("RGB", shot.size, shot.rgb)
        handle = tempfile.NamedTemporaryFile(prefix="snaptranslate_", suffix=".png", delete=False)
        path = Path(handle.name)
        handle.close()
        image.save(path, format="PNG")
    return path
