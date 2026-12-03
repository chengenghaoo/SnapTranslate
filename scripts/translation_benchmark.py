"""Run the fixed multilingual translation smoke corpus and save a review report."""

from __future__ import annotations

import json
from pathlib import Path
from time import perf_counter

from snaptranslate.core.translation.argos_engine import ArgosTranslationEngine
from snaptranslate.core.translation.argos_package_manager import ArgosPackageManager

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "tests" / "data" / "translation_benchmark.json"
OUTPUT = ROOT / "artifacts" / "translation_benchmark" / "report.json"


def main() -> int:
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))
    engine = ArgosTranslationEngine()
    manager = ArgosPackageManager()
    installed = manager.installed_directions()
    results = []
    for case in corpus["cases"]:
        source, target = case["source"], case["target"]
        direct = (source, target) in installed
        pivot = (
            source != "en"
            and target != "en"
            and (source, "en") in installed
            and ("en", target) in installed
        )
        started = perf_counter()
        try:
            actual = engine.translate(case["input"], source, target)
            error = None
        except Exception as exc:
            actual = None
            error = str(exc)
        elapsed = perf_counter() - started
        route = "direct" if direct else "english-pivot" if pivot else "unavailable"
        results.append({
            **case,
            "actual": actual,
            "route": route,
            "elapsed_seconds": round(elapsed, 3),
            "error": error,
        })
        status = "OK" if actual is not None else "SKIP/ERROR"
        print(f"[{status}] {case['id']} ({route}) {elapsed:.2f}s", flush=True)
        if actual is not None:
            print(f"  原文：{case['input']}")
            print(f"  译文：{actual}")
            print(f"  参考：{case['reference']}")
        elif error:
            print(f"  原因：{error}")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    report = {"version": corpus["version"], "results": results}
    OUTPUT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    completed = sum(item["actual"] is not None for item in results)
    print(f"完成：{completed}/{len(results)} 条；报告：{OUTPUT}", flush=True)
    return 0 if completed else 1


if __name__ == "__main__":
    raise SystemExit(main())
