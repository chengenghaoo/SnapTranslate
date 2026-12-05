from __future__ import annotations

import hashlib
import json
from pathlib import Path

from snaptranslate.core.translation.model_based_engine import ModelBasedTranslationEngine
from snaptranslate.core.translation.language import M2M100_LANGUAGE_NAMES


def write_catalog(path: Path) -> None:
    path.write_text(json.dumps({
        "schema_version": 1,
        "models": [{
            "model_id": "m2m100-418m-int8",
            "label": "M2M100 418M INT8",
            "upstream_model": "facebook/m2m100_418M",
            "upstream_revision": "a" * 40,
            "license": "MIT",
            "runtime": "ctranslate2-m2m100",
            "is_default": True,
        }],
    }), encoding="utf-8")


def make_package(root: Path) -> None:
    package = root / "m2m100-418m-int8"
    model = package / "model"
    tokenizer = package / "tokenizer"
    model.mkdir(parents=True)
    tokenizer.mkdir(parents=True)
    (model / "model.bin").write_bytes(b"weights")
    for name in ("tokenizer_config.json", "vocab.json", "sentencepiece.bpe.model"):
        (tokenizer / name).write_text("{}", encoding="utf-8")
    (package / "package.json").write_text(json.dumps({
        "model_id": "m2m100-418m-int8",
        "upstream_revision": "a" * 40,
        "license": "MIT",
        "runtime": "CTranslate2",
        "compute_type": "int8",
        "device": "cpu",
    }), encoding="utf-8")
    manifest = {
        item.relative_to(package).as_posix(): hashlib.sha256(item.read_bytes()).hexdigest()
        for item in package.rglob("*") if item.is_file()
    }
    (package / "files.sha256.json").write_text(json.dumps(manifest), encoding="utf-8")


def test_default_multilingual_model_is_selected_and_routes_to_m2m100(tmp_path, monkeypatch):
    catalog = tmp_path / "catalog.json"
    model_root = tmp_path / "models"
    write_catalog(catalog)
    make_package(model_root)
    calls = []

    class FakeM2M100:
        def __init__(self, package_dir):
            calls.append(("init", Path(package_dir).name))
        def translate(self, text, source, target):
            calls.append(("translate", source, target))
            return "translated:" + text

    monkeypatch.setattr(
        "snaptranslate.core.translation.model_based_engine.M2M100TranslationEngine",
        FakeM2M100,
    )
    engine = ModelBasedTranslationEngine(model_root, catalog)

    assert engine.selected_model_id == "m2m100-418m-int8"
    assert engine.is_model_installed is True
    assert engine.translate("hello", "en", "zh") == "translated:hello"
    assert calls == [("init", "m2m100-418m-int8"), ("translate", "en", "zh")]


def test_model_cannot_be_selected_before_installation(tmp_path):
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog)
    engine = ModelBasedTranslationEngine(tmp_path / "models", catalog)

    try:
        engine.set_model_id("m2m100-418m-int8")
    except RuntimeError as exc:
        assert "尚未安装" in str(exc)
    else:
        raise AssertionError("uninstalled model should not become active")


def test_m2m100_language_catalog_contains_100_unique_codes():
    assert len(M2M100_LANGUAGE_NAMES) == 100
    assert len(set(M2M100_LANGUAGE_NAMES)) == 100


def test_installed_m2m100_exposes_9900_direct_directions(tmp_path):
    catalog = tmp_path / "catalog.json"
    model_root = tmp_path / "models"
    write_catalog(catalog)
    make_package(model_root)
    engine = ModelBasedTranslationEngine(model_root, catalog)

    assert len(engine.available_directions()) == 9900
