"""Validate PaddleOCR against user-provided real-world screenshots.

Run from the repository root:
    py scripts/ocr_realworld_validation.py

Place screenshots and a manifest.json in artifacts/ocr_realworld/samples/.
The script never uploads images; it reads local files and writes a local report.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IMAGE_DIR = ROOT / "artifacts" / "ocr_realworld" / "samples"
DEFAULT_MANIFEST = DEFAULT_IMAGE_DIR / "manifest.json"
DEFAULT_REPORT = ROOT / "artifacts" / "ocr_realworld" / "report.json"
SUPPORTED_SUFFIXES = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
CJK_LANGUAGES = {"zh", "ja", "chinese", "japanese"}


def normalize_text(value: str, *, remove_whitespace: bool) -> str:
    value = unicodedata.normalize("NFC", value)
    if remove_whitespace:
        return re.sub(r"\s+", "", value)
    return " ".join(value.split()).casefold()


def edit_distance(reference: str, hypothesis: str) -> int:
    if len(reference) < len(hypothesis):
        reference, hypothesis = hypothesis, reference
    previous = list(range(len(hypothesis) + 1))
    for row, ref_char in enumerate(reference, start=1):
        current = [row]
        for column, hyp_char in enumerate(hypothesis, start=1):
            current.append(min(
                current[-1] + 1,
                previous[column] + 1,
                previous[column - 1] + (ref_char != hyp_char),
            ))
        previous = current
    return previous[-1]


def calculate_cer(expected: str, actual: str, *, remove_whitespace: bool) -> dict[str, float | int]:
    reference = normalize_text(expected, remove_whitespace=remove_whitespace)
    hypothesis = normalize_text(actual, remove_whitespace=remove_whitespace)
    errors = edit_distance(reference, hypothesis)
    characters = len(reference)
    cer = errors / characters if characters else (0.0 if not hypothesis else 1.0)
    return {"errors": errors, "characters": characters, "cer": cer}


def load_manifest(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    cases = data.get("cases") if isinstance(data, dict) else None
    if not isinstance(cases, list) or not cases:
        raise ValueError("manifest.json must contain a non-empty 'cases' array.")

    validated: list[dict[str, Any]] = []
    for index, case in enumerate(cases, start=1):
        if not isinstance(case, dict):
            raise ValueError(f"Case {index} must be a JSON object.")
        image_name = case.get("image")
        expected = case.get("expected")
        language = str(case.get("language", "other")).lower()
        if not isinstance(image_name, str) or not image_name.strip():
            raise ValueError(f"Case {index}: 'image' must be a filename.")
        image_path = Path(image_name)
        if image_path.is_absolute() or len(image_path.parts) != 1 or image_path.suffix.lower() not in SUPPORTED_SUFFIXES:
            raise ValueError(f"Case {index}: image must be a supported filename in the samples folder.")
        if not isinstance(expected, str) or not expected.strip():
            raise ValueError(f"Case {index}: 'expected' must contain the exact visible text.")
        validated.append({
            "image": image_name,
            "language": language,
            "expected": expected,
            "remove_whitespace": bool(case.get("remove_whitespace", language in CJK_LANGUAGES)),
        })
    return validated


def create_manifest_template(image_dir: Path, manifest_path: Path) -> None:
    image_dir.mkdir(parents=True, exist_ok=True)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    template = {
        "cases": [
            {
                "image": "replace-with-your-screenshot.png",
                "language": "zh",
                "expected": "在这里填写截图中实际可见的文字",
                "remove_whitespace": True,
            }
        ]
    }
    manifest_path.write_text(json.dumps(template, ensure_ascii=False, indent=2), encoding="utf-8")


def run_validation(image_dir: Path, manifest_path: Path, report_path: Path, target_cer: float) -> int:
    if not manifest_path.is_file():
        create_manifest_template(image_dir, manifest_path)
        print(f"Created manifest template: {manifest_path}")
        print("Copy 1–5 real screenshots into this folder, then edit manifest.json:")
        print(f"  {image_dir}")
        return 2

    cases = load_manifest(manifest_path)
    prepared: list[tuple[dict[str, Any], Path]] = []
    for case in cases:
        image_path = image_dir / case["image"]
        if not image_path.is_file():
            raise FileNotFoundError(f"Screenshot not found: {image_path}")
        prepared.append((case, image_path))

    try:
        from snaptranslate.core.ocr import PaddleOCREngine
    except ImportError as exc:
        print("Cannot import SnapTranslate OCR service. Run from the repository root.", file=sys.stderr)
        raise SystemExit(2) from exc

    engine = PaddleOCREngine()
    results: list[dict[str, Any]] = []
    all_passed = True
    for index, (case, image_path) in enumerate(prepared, start=1):
        started = time.perf_counter()
        regions = engine.recognize(image_path)
        elapsed = time.perf_counter() - started
        actual = "\n".join(region.text for region in regions)
        metrics = calculate_cer(
            case["expected"], actual,
            remove_whitespace=case["remove_whitespace"],
        )
        passed = float(metrics["cer"]) <= target_cer
        all_passed = all_passed and passed
        confidences = [float(region.confidence) for region in regions]
        result = {
            "image": case["image"],
            "language": case["language"],
            "expected": case["expected"],
            "actual": actual,
            "elapsed_seconds": round(elapsed, 3),
            "region_count": len(regions),
            "mean_confidence": round(sum(confidences) / len(confidences), 4) if confidences else None,
            **metrics,
            "passed_target": passed,
        }
        results.append(result)
        print(f"\n[{index}/{len(prepared)}] {case['image']} — {'PASS' if passed else 'REVIEW'}")
        print(f"Language: {case['language']} | regions: {len(regions)} | time: {elapsed:.2f}s")
        print(f"CER: {float(metrics['cer']) * 100:.2f}% ({metrics['errors']}/{metrics['characters']} edits)")
        print(f"Recognized: {actual or '(no text detected)'}")

    report = {
        "target_cer": target_cer,
        "case_count": len(results),
        "all_cases_passed": all_passed,
        "results": results,
        "notes": [
            "Screenshots and reports are processed locally; this script does not upload them.",
            "CER is calculated against the manually transcribed expected text after NFC normalization.",
            "Chinese/Japanese whitespace is ignored by default; set remove_whitespace=false to count it.",
            "A numeric CER target is a project-specific signal, not a universal measure of screenshot usability.",
            "Review recognized text and screenshots manually, especially layout order, small text, and omitted regions.",
        ],
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nReport saved: {report_path}")
    print(f"Overall: {'PASS' if all_passed else 'NEEDS REVIEW'} (target CER <= {target_cer * 100:.1f}%)")
    return 0 if all_passed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate OCR on real screenshots.")
    parser.add_argument("--images-dir", type=Path, default=DEFAULT_IMAGE_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--target-cer", type=float, default=0.05)
    args = parser.parse_args()
    if not 0 <= args.target_cer <= 1:
        parser.error("--target-cer must be between 0 and 1.")
    try:
        return run_validation(args.images_dir.resolve(), args.manifest.resolve(), args.output.resolve(), args.target_cer)
    except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
        print(f"Validation setup error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
