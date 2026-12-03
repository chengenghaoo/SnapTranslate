from __future__ import annotations

import json
from pathlib import Path


def test_translation_benchmark_corpus_has_all_six_directions() -> None:
    path = Path(__file__).parent / "data" / "translation_benchmark.json"
    corpus = json.loads(path.read_text(encoding="utf-8"))
    pairs = {(case["source"], case["target"]) for case in corpus["cases"]}
    expected = {
        ("zh", "en"), ("en", "zh"), ("ja", "en"),
        ("en", "ja"), ("zh", "ja"), ("ja", "zh"),
    }
    assert expected <= pairs
    assert all(case.get("input") and case.get("reference") for case in corpus["cases"])
