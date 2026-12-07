from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from snaptranslate.core.translation.translation_model_manager import (
    TranslationModelManager,
    TranslationModelSpec,
)


def m2m100_spec() -> dict:
    return {
        "model_id": "m2m100-1-2b-int8",
        "label": "M2M100 1.2B INT8",
        "upstream_model": "facebook/m2m100_1.2B",
        "upstream_revision": "a" * 40,
        "license": "MIT",
        "runtime": "ctranslate2-m2m100",
        "archive_url": None,
        "archive_sha256": None,
    }


def create_m2m100_package(root: Path, *, runtime="CTranslate2") -> Path:
    package = root / "m2m100-1-2b-int8"
    model = package / "model"
    tokenizer = package / "tokenizer"
    model.mkdir(parents=True)
    tokenizer.mkdir(parents=True)
    (model / "model.bin").write_bytes(b"weights")
    (model / "config.json").write_text("{}", encoding="utf-8")
    for name in ("tokenizer_config.json", "vocab.json", "sentencepiece.bpe.model"):
        (tokenizer / name).write_text("{}", encoding="utf-8")
    metadata = {
        "model_id": "m2m100-1-2b-int8",
        "upstream_revision": "a" * 40,
        "license": "MIT",
        "runtime": runtime,
        "compute_type": "int8",
        "device": "cpu",
    }
    (package / "package.json").write_text(
        json.dumps(metadata), encoding="utf-8"
    )
    manifest = {
        item.relative_to(package).as_posix(): hashlib.sha256(item.read_bytes()).hexdigest()
        for item in package.rglob("*") if item.is_file()
    }
    (package / "files.sha256.json").write_text(json.dumps(manifest), encoding="utf-8")
    return package


def make_manager(tmp_path: Path) -> TranslationModelManager:
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps({"schema_version": 1, "models": [m2m100_spec()]}),
        encoding="utf-8",
    )
    return TranslationModelManager(tmp_path / "models", catalog)


def test_m2m100_spec_does_not_require_language_direction():
    spec = TranslationModelSpec.from_dict(m2m100_spec())

    assert spec.runtime == "ctranslate2-m2m100"
    assert spec.source == ""
    assert spec.target == ""


def test_m2m100_package_is_discovered_by_stable_model_id(tmp_path: Path):
    manager = make_manager(tmp_path)
    create_m2m100_package(tmp_path / "models")

    assert manager.installed_models() == ["m2m100-1-2b-int8"]


def test_m2m100_package_requires_all_runtime_files(tmp_path: Path):
    manager = make_manager(tmp_path)
    package = create_m2m100_package(tmp_path / "models")
    (package / "tokenizer" / "sentencepiece.bpe.model").unlink()

    assert manager.installed_models() == []


def test_m2m100_package_rejects_wrong_runtime_metadata(tmp_path: Path):
    manager = make_manager(tmp_path)
    create_m2m100_package(tmp_path / "models", runtime="OtherRuntime")

    assert manager.installed_models() == []


def test_m2m100_package_can_be_removed_safely(tmp_path: Path):
    manager = make_manager(tmp_path)
    create_m2m100_package(tmp_path / "models")

    assert manager.remove("m2m100-1-2b-int8") is True
    assert manager.installed_models() == []


def test_default_model_cannot_be_removed(tmp_path: Path):
    spec = m2m100_spec()
    spec["is_default"] = True
    catalog = tmp_path / "catalog.json"
    catalog.write_text(
        json.dumps({"schema_version": 1, "models": [spec]}),
        encoding="utf-8",
    )
    manager = TranslationModelManager(tmp_path / "models", catalog)
    create_m2m100_package(tmp_path / "models")

    with pytest.raises(RuntimeError, match="默认基础模型"):
        manager.remove("m2m100-1-2b-int8")
    assert manager.installed_models() == ["m2m100-1-2b-int8"]


def test_m2m100_package_rejects_modified_file_manifest(tmp_path: Path):
    manager = make_manager(tmp_path)
    package = create_m2m100_package(tmp_path / "models")
    (package / "model" / "model.bin").write_bytes(b"modified")

    assert manager.installed_models() == []
