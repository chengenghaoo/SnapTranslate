from __future__ import annotations

import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_translation_catalog_contains_only_the_two_supported_models() -> None:
    catalog = json.loads(
        (ROOT / "models" / "translation_catalog.json").read_text(encoding="utf-8")
    )
    models = catalog["models"]

    assert [item["model_id"] for item in models] == [
        "m2m100-418m-int8",
        "m2m100-1-2b-int8",
    ]
    assert models[0]["is_default"] is True
    assert models[0]["runtime"] == "ctranslate2-m2m100"
    assert models[1]["is_default"] is False
    assert models[1]["runtime"] == "ctranslate2-m2m100"


def test_optional_high_accuracy_model_has_a_verified_release_asset() -> None:
    catalog = json.loads(
        (ROOT / "models" / "translation_catalog.json").read_text(encoding="utf-8")
    )
    model = next(item for item in catalog["models"] if item["model_id"] == "m2m100-1-2b-int8")

    assert model["archive_url"].startswith("https://")
    assert len(model["archive_sha256"]) == 64
    assert model["archive_size"] == 1258726422
