"""Generate the Windows ICO from the exact mark used in the app sidebar."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from snaptranslate.ui.branding import _draw_ribbon  # noqa: E402


def main() -> None:
    assets_dir = ROOT / "installer" / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    png_path = assets_dir / "SnapTranslate-icon-preview.png"
    ico_path = assets_dir / "SnapTranslate.ico"

    image = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    _draw_ribbon(painter, 256, 256)
    painter.end()

    if not image.save(str(png_path), "PNG"):
        raise RuntimeError("Could not render the SnapTranslate application icon.")

    try:
        with Image.open(png_path) as rendered:
            rendered.convert("RGBA").save(
                ico_path,
                format="ICO",
                sizes=[
                    (16, 16), (24, 24), (32, 32), (48, 48),
                    (64, 64), (128, 128), (256, 256),
                ],
            )
    finally:
        png_path.unlink(missing_ok=True)

    if not ico_path.is_file() or ico_path.stat().st_size == 0:
        raise RuntimeError("The Windows icon file was not generated.")

    print(f"Windows icon generated: {ico_path}")


if __name__ == "__main__":
    main()
