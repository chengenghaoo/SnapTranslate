"""Generate reproducible multilingual OCR samples and validate PaddleOCR accuracy.

Run from the repository root:
    py scripts/ocr_validation.py

The script creates PNG samples and a JSON report under artifacts/ocr_validation/.
Pillow is installed as a PaddleOCR dependency; no extra package is required.
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "artifacts" / "ocr_validation"
IMAGE_DIR = OUTPUT_DIR / "samples"
REPORT_PATH = OUTPUT_DIR / "report.json"
CER_TARGET = 0.05

CASES = {
    "chinese": {
        "text": "这是 SnapTranslate 的中文识别测试。我们正在验证离线文字识别。",
        "font_candidates": [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\simsun.ttc",
        ],
        "remove_whitespace": True,
    },
    "english": {
        "text": "SnapTranslate offline OCR validation. The quick brown fox jumps over the lazy dog.",
        "font_candidates": [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\calibri.ttf"],
        "remove_whitespace": False,
    },
    "japanese": {
        "text": "これは SnapTranslate の日本語認識テストです。文字認識の精度を確認します。",
        "font_candidates": [
            r"C:\Windows\Fonts\meiryo.ttc",
            r"C:\Windows\Fonts\YuGothM.ttc",
            r"C:\Windows\Fonts\msgothic.ttc",
            r"C:\Windows\Fonts\msyh.ttc",
        ],
        "remove_whitespace": True,
    },
}


def normalize_text(value: str, *, remove_whitespace: bool) -> str:
    """Normalize OCR output without hiding punctuation or character errors."""
    value = unicodedata.normalize("NFC", value)
    if remove_whitespace:
        return re.sub(r"\s+", "", value)
    return " ".join(value.split()).casefold()


def edit_distance(reference: str, hypothesis: str) -> int:
    """Return Levenshtein distance using O(min(n, m)) memory."""
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference
    previous = list(range(len(hypothesis) + 1))
    for row, ref_char in enumerate(reference, start=1):
        current = [row]
        for column, hyp_char in enumerate(hypothesis, start=1):
            current.append(
                min(
                    current[-1] + 1,
                    previous[column] + 1,
                    previous[column - 1] + (ref_char != hyp_char),
                )
            )
        previous = current
    return previous[-1]


def calculate_cer(expected: str, actual: str, *, remove_whitespace: bool) -> dict[str, float | int]:
    reference = normalize_text(expected, remove_whitespace=remove_whitespace)
    hypothesis = normalize_text(actual, remove_whitespace=remove_whitespace)
    errors = edit_distance(reference, hypothesis)
    denominator = len(reference)
    rate = errors / denominator if denominator else (0.0 if not hypothesis else 1.0)
    return {"errors": errors, "characters": denominator, "cer": rate}


def find_font(candidates: Iterable[str]) -> str:
    for candidate in candidates:
        if Path(candidate).is_file():
            return candidate
    attempted = ", ".join(candidates)
    raise FileNotFoundError(
        "No suitable Windows font was found. Checked: "
        + attempted
        + ". Install a Chinese/Japanese font or update the font_candidates in this script."
    )


def generate_samples() -> dict[str, Path]:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    generated: dict[str, Path] = {}
    for language, case in CASES.items():
        font_path = find_font(case["font_candidates"])
        font = ImageFont.truetype(font_path, 42)
        image = Image.new("RGB", (1900, 180), "white")
        draw = ImageDraw.Draw(image)
        draw.text((45, 52), case["text"], font=font, fill="black", stroke_width=0)
        image_path = IMAGE_DIR / f"{language}.png"
        image.save(image_path, format="PNG")
        generated[language] = image_path
        print(f"[sample] {language}: {image_path.name} (font: {Path(font_path).name})")
    return generated


def main() -> int:
    try:
        from snaptranslate.core.ocr import PaddleOCREngine
    except ImportError as exc:
        print("Cannot import SnapTranslate OCR service. Run this from the repository root.", file=sys.stderr)
        raise SystemExit(2) from exc

    print("Generating Chinese, English, and Japanese OCR samples...")
    image_paths = generate_samples()
    engine = PaddleOCREngine()

    print("\nLoading OCR models and warming up the engine (first run may download models)...")
    warmup_start = time.perf_counter()
    engine.recognize(image_paths["chinese"])
    warmup_seconds = time.perf_counter() - warmup_start
    print(f"Model load + warm-up: {warmup_seconds:.2f}s")

    results: dict[str, dict[str, object]] = {}
    all_passed = True
    for language, case in CASES.items():
        started = time.perf_counter()
        regions = engine.recognize(image_paths[language])
        elapsed = time.perf_counter() - started
        actual = " ".join(region.text for region in regions)
        metrics = calculate_cer(
            case["text"],
            actual,
            remove_whitespace=bool(case["remove_whitespace"]),
        )
        passed = float(metrics["cer"]) <= CER_TARGET
        all_passed = all_passed and passed
        results[language] = {
            "expected": case["text"],
            "actual": actual,
            "elapsed_seconds": round(elapsed, 3),
            "region_count": len(regions),
            **metrics,
            "passed_target": passed,
        }
        print(f"\n[{language.upper()}] {'PASS' if passed else 'CHECK'}")
        print(f"Expected: {case['text']}")
        print(f"Actual:   {actual or '(no text detected)'}")
        print(
            f"CER: {float(metrics['cer']) * 100:.2f}% "
            f"({metrics['errors']}/{metrics['characters']} edits), "
            f"time: {elapsed:.2f}s, regions: {len(regions)}"
        )

    report = {
        "target_cer": CER_TARGET,
        "warmup_seconds": round(warmup_seconds, 3),
        "all_languages_passed": all_passed,
        "languages": results,
        "notes": [
            "CER is computed after Unicode NFC normalization.",
            "Whitespace is ignored for Chinese and Japanese; English whitespace is collapsed and case-folded.",
            "The 5% CER threshold is a project acceptance target, not a PaddleOCR guarantee.",
            "This test uses clean, digitally rendered text and does not represent all real-world image conditions.",
        ],
    }
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nReport saved: {REPORT_PATH.relative_to(ROOT)}")
    print(f"Overall: {'PASS' if all_passed else 'NEEDS REVIEW'} (target CER <= {CER_TARGET * 100:.0f}%)")
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
