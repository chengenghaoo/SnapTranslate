from __future__ import annotations

import hashlib
import io
import json
import threading
import zipfile
from pathlib import Path

import pytest

from snaptranslate.core.translation.translation_model_manager import TranslationModelManager


class FakeResponse:
    def __init__(self, data: bytes):
        self.data = io.BytesIO(data)
        self.headers = {"Content-Length": str(len(data))}

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.data.close()

    def read(self, size=-1):
        return self.data.read(size)


def make_archive(model_id="opus-mt-zh-en", source="zh", target="en", revision="a" * 40):
    stream = io.BytesIO()
    metadata = {"schema_version": 1, "model_id": model_id, "source": source,
                "target": target, "upstream_revision": revision, "license": "CC-BY-4.0",
                "source_prefix": ""}
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("model/config.json", "{}")
        archive.writestr("tokenizer/tokenizer_config.json", "{}")
        archive.writestr("tokenizer/vocab.json", "{}")
        archive.writestr("tokenizer/source.spm", "source")
        archive.writestr("tokenizer/target.spm", "target")
        archive.writestr("package.json", json.dumps(metadata))
    return stream.getvalue()


def write_catalog(path: Path, archive: bytes, *, url="https://models.example.test/zh-en.zip"):
    path.parent.mkdir(parents=True, exist_ok=True)
    spec = {"model_id": "opus-mt-zh-en", "source": "zh", "target": "en",
            "label": "中文 → 英文", "upstream_model": "Helsinki-NLP/opus-mt-zh-en",
            "upstream_revision": "a" * 40, "license": "CC-BY-4.0", "source_prefix": "",
            "archive_url": url, "archive_sha256": hashlib.sha256(archive).hexdigest(),
            "archive_size": len(archive)}
    path.write_text(json.dumps({"schema_version": 1, "models": [spec]}), encoding="utf-8")


def make_manager(tmp_path, archive):
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog, archive)
    manager = TranslationModelManager(
        tmp_path / "models", catalog,
        opener=lambda *_args, **_kwargs: FakeResponse(archive),
    )
    return manager, catalog


def test_install_verifies_extracts_and_reports_progress(tmp_path: Path):
    archive = make_archive()
    manager, _ = make_manager(tmp_path, archive)
    progress = []
    assert manager.install("opus-mt-zh-en", lambda done, total: progress.append((done, total)))
    assert manager.installed_models() == ["opus-mt-zh-en"]
    assert progress[-1] == (len(archive), len(archive))
    assert (tmp_path / "models" / "zh-en" / "model" / "config.json").is_file()


def test_install_is_idempotent(tmp_path: Path):
    manager, _ = make_manager(tmp_path, make_archive())
    assert manager.install("opus-mt-zh-en") is True
    assert manager.install("opus-mt-zh-en") is False


def test_corrupt_download_is_rejected_without_installing(tmp_path: Path):
    archive = make_archive()
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog, archive)
    manager = TranslationModelManager(
        tmp_path / "models", catalog,
        opener=lambda *_args, **_kwargs: FakeResponse(archive + b"tampered"),
    )
    with pytest.raises(ValueError, match="SHA-256"):
        manager.install("opus-mt-zh-en")
    assert not (tmp_path / "models" / "zh-en").exists()


def test_cancelled_download_does_not_install(tmp_path: Path):
    manager, _ = make_manager(tmp_path, make_archive())
    token = threading.Event()
    token.set()
    with pytest.raises(InterruptedError, match="取消"):
        manager.install("opus-mt-zh-en", cancel_token=token)
    assert not (tmp_path / "models" / "zh-en").exists()


def test_archive_path_traversal_is_rejected(tmp_path: Path):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("../escape.txt", "bad")
    archive_path = tmp_path / "unsafe.zip"
    archive_path.write_bytes(stream.getvalue())
    destination = tmp_path / "extract"
    destination.mkdir()
    with pytest.raises(ValueError, match="不安全路径"):
        TranslationModelManager._safe_extract(archive_path, destination)


def test_unpublished_catalog_entry_has_clear_error(tmp_path: Path):
    manager, catalog = make_manager(tmp_path, make_archive())
    data = json.loads(catalog.read_text(encoding="utf-8"))
    data["models"][0]["archive_url"] = None
    data["models"][0]["archive_sha256"] = None
    catalog.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(RuntimeError, match="尚未发布"):
        manager.install("opus-mt-zh-en")


def test_import_archive_installs_valid_local_zip(tmp_path: Path):
    archive = make_archive()
    manager, _ = make_manager(tmp_path, archive)
    source = tmp_path / "downloaded-model.zip"
    source.write_bytes(archive)

    assert manager.import_archive("opus-mt-zh-en", source) is True
    assert manager.installed_models() == ["opus-mt-zh-en"]
    assert (tmp_path / "models" / "zh-en" / "model" / "config.json").is_file()


def test_import_archive_rejects_wrong_model_metadata(tmp_path: Path):
    archive = make_archive(model_id="opus-mt-en-zh", source="en", target="zh")
    manager, _ = make_manager(tmp_path, make_archive())
    source = tmp_path / "wrong-model.zip"
    source.write_bytes(archive)

    with pytest.raises(ValueError, match="不完整|不匹配"):
        manager.import_archive("opus-mt-zh-en", source)
    assert not (tmp_path / "models" / "zh-en").exists()


def test_remove_only_removes_validated_package(tmp_path: Path):
    manager, _ = make_manager(tmp_path, make_archive())
    assert manager.install("opus-mt-zh-en")
    assert manager.remove("opus-mt-zh-en") is True
    assert manager.remove("opus-mt-zh-en") is False
