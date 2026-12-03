"""Run a local PaddleOCR smoke test against an image file."""

from __future__ import annotations

import argparse

from snaptranslate.core.ocr import PaddleOCREngine


def main() -> int:
    parser = argparse.ArgumentParser(description="Recognize text in a local image.")
    parser.add_argument("image", help="Path to a PNG, JPG, or other supported image")
    args = parser.parse_args()

    engine = PaddleOCREngine()
    regions = engine.recognize(args.image)

    if not regions:
        print("No text was recognized.")
        return 1

    for region in regions:
        print(
            f"{region.text}\tconfidence={region.confidence:.3f}"
            f"\tpolygon={region.polygon}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
