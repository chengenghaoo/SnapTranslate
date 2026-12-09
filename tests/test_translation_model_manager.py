from __future__ import annotations

import hashlib
import io
import json
import threading
import zipfile
import urllib.error
from pathlib import Path

import pytest

from snaptranslate.core.translation.translation_model_manager import TranslationModelManager


class FakeResponse:
    def __init__(self, data: bytes, *, status=200, headers=None, fail_after=None):
        self.data = io.BytesIO(data)
        self.status = status
        self.headers = headers or {"Content-Length": str(len(data))}
        self.fail_after = fail_after
        self.bytes_read = 0


    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.data.close()

    def read(self, size=-1):
        if self.fail_after is not None:
            if self.bytes_read >= self.fail_after:
                raise ConnectionError("simulated network interruption")
            size = min(size, self.fail_after - self.bytes_read)
        chunk = self.data.read(size)
        self.bytes_read += len(chunk)
        return chunk


def make_archive(model_id="m2m100-1-2b-int8", revision="a" * 40):
    files = {
        "model/model.bin": b"model weights",
        "model/config.json": b"{}",
        "tokenizer/tokenizer_config.json": b"{}",
        "tokenizer/vocab.json": b"{}",
        "tokenizer/sentencepiece.bpe.model": b"sentencepiece",
    }
    metadata = {
        "schema_version": 1,
        "model_id": model_id,
        "upstream_revision": revision,
        "license": "MIT",
        "runtime": "CTranslate2",
        "compute_type": "int8",
        "device": "cpu",
    }
    files["package.json"] = json.dumps(metadata).encode("utf-8")
    manifest = {
        name: hashlib.sha256(content).hexdigest()
        for name, content in files.items()
    }
    files["files.sha256.json"] = json.dumps(manifest).encode("utf-8")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return stream.getvalue()


def write_catalog(path: Path, archive: bytes, *, url="https://models.example.test/m2m100.zip"):
    path.parent.mkdir(parents=True, exist_ok=True)
    spec = {
        "model_id": "m2m100-1-2b-int8",
        "label": "M2M100 1.2B INT8",
        "upstream_model": "facebook/m2m100_1.2B",
        "upstream_revision": "a" * 40,
        "license": "MIT",
        "runtime": "ctranslate2-m2m100",
        "archive_url": url,
        "archive_sha256": hashlib.sha256(archive).hexdigest(),
        "archive_size": len(archive),
    }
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
    assert manager.install("m2m100-1-2b-int8", lambda done, total: progress.append((done, total)))
    assert manager.installed_models() == ["m2m100-1-2b-int8"]
    assert progress[-1] == (len(archive), len(archive))
    assert (tmp_path / "models" / "m2m100-1-2b-int8" / "model" / "config.json").is_file()


def test_install_is_idempotent(tmp_path: Path):
    manager, _ = make_manager(tmp_path, make_archive())
    assert manager.install("m2m100-1-2b-int8") is True
    assert manager.install("m2m100-1-2b-int8") is False


def test_corrupt_download_is_rejected_without_installing(tmp_path: Path):
    archive = make_archive()
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog, archive)
    manager = TranslationModelManager(
        tmp_path / "models", catalog,
        opener=lambda *_args, **_kwargs: FakeResponse(archive + b"tampered"),
    )
    with pytest.raises(ValueError, match="SHA-256"):
        manager.install("m2m100-1-2b-int8")
    assert not (tmp_path / "models" / "m2m100-1-2b-int8").exists()


def test_cancelled_download_does_not_install(tmp_path: Path):
    manager, _ = make_manager(tmp_path, make_archive())
    token = threading.Event()
    token.set()
    with pytest.raises(InterruptedError, match="取消"):
        manager.install("m2m100-1-2b-int8", cancel_token=token)
    assert not (tmp_path / "models" / "m2m100-1-2b-int8").exists()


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
        manager.install("m2m100-1-2b-int8")


def test_import_archive_installs_valid_local_zip(tmp_path: Path):
    archive = make_archive()
    manager, _ = make_manager(tmp_path, archive)
    source = tmp_path / "downloaded-model.zip"
    source.write_bytes(archive)

    assert manager.import_archive("m2m100-1-2b-int8", source) is True
    assert manager.installed_models() == ["m2m100-1-2b-int8"]
    assert (tmp_path / "models" / "m2m100-1-2b-int8" / "model" / "config.json").is_file()


def test_import_archive_rejects_wrong_model_metadata(tmp_path: Path):
    archive = make_archive(model_id="m2m100-418m-int8")
    manager, _ = make_manager(tmp_path, make_archive())
    source = tmp_path / "wrong-model.zip"
    source.write_bytes(archive)

    with pytest.raises(ValueError, match="不完整|不匹配"):
        manager.import_archive("m2m100-1-2b-int8", source)
    assert not (tmp_path / "models" / "m2m100-1-2b-int8").exists()


def test_remove_cleans_model_directory_and_managed_archives(tmp_path: Path):
    manager, _ = make_manager(tmp_path, make_archive())
    assert manager.install("m2m100-1-2b-int8")

    completed_archive = manager.download_root / "m2m100-1-2b-int8.zip"
    partial_archive = manager.download_root / "m2m100-1-2b-int8.zip.part"
    completed_archive.write_bytes(b"completed zip")
    partial_archive.write_bytes(b"partial download")

    assert manager.remove("m2m100-1-2b-int8", active_model_id="m2m100-418m-int8") is True
    assert not (tmp_path / "models" / "m2m100-1-2b-int8").exists()
    assert not completed_archive.exists()
    assert not partial_archive.exists()
    assert manager.remove("m2m100-1-2b-int8", active_model_id="m2m100-418m-int8") is False


def test_remove_rejects_default_model_and_preserves_its_files(tmp_path: Path):
    archive = make_archive()
    manager, catalog = make_manager(tmp_path, archive)
    data = json.loads(catalog.read_text(encoding="utf-8"))
    data["models"][0]["is_default"] = True
    catalog.write_text(json.dumps(data), encoding="utf-8")
    target = tmp_path / "models" / "m2m100-1-2b-int8"
    target.mkdir(parents=True)
    (target / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(RuntimeError, match="默认基础模型"):
        manager.remove("m2m100-1-2b-int8")
    assert (target / "keep.txt").is_file()


def test_remove_rejects_active_model_and_preserves_its_files(tmp_path: Path):
    manager, _ = make_manager(tmp_path, make_archive())
    assert manager.install("m2m100-1-2b-int8")
    partial_archive = manager.download_root / "m2m100-1-2b-int8.zip.part"
    partial_archive.write_bytes(b"partial download")
    with pytest.raises(RuntimeError, match="当前正在使用"):
        manager.remove(
            "m2m100-1-2b-int8",
            active_model_id="m2m100-1-2b-int8",
        )
    assert (tmp_path / "models" / "m2m100-1-2b-int8").is_dir()
    assert partial_archive.is_file()


def test_cancelled_download_preserves_partial_file_for_resume(tmp_path: Path):
    archive = make_archive()
    manager, _ = make_manager(tmp_path, archive)
    token = threading.Event()
    progress = []

    def cancel_after_first_chunk(downloaded: int, total: int) -> None:
        progress.append((downloaded, total))
        token.set()

    with pytest.raises(InterruptedError, match="保留"):
        manager.install(
            "m2m100-1-2b-int8",
            progress_callback=cancel_after_first_chunk,
            cancel_token=token,
        )

    partial = tmp_path / "models" / ".downloads" / "m2m100-1-2b-int8.zip.part"
    assert partial.is_file()
    assert partial.stat().st_size > 0
    assert progress

    # A subsequent run resumes the retained partial file and completes validation.
    assert manager.install("m2m100-1-2b-int8") is True
    assert manager.installed_models() == ["m2m100-1-2b-int8"]
    assert not partial.exists()


def test_download_resumes_partial_file_with_http_range(tmp_path: Path):
    archive = make_archive()
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog, archive)
    partial_size = max(1, len(archive) // 3)
    requests = []

    def opener(request, **_kwargs):
        requests.append(request)
        if len(requests) == 1:
            return FakeResponse(archive, fail_after=partial_size)
        assert request.get_header("Range") == f"bytes={partial_size}-"
        remaining = archive[partial_size:]
        return FakeResponse(
            remaining,
            status=206,
            headers={
                "Content-Length": str(len(remaining)),
                "Content-Range": f"bytes {partial_size}-{len(archive) - 1}/{len(archive)}",
            },
        )

    manager = TranslationModelManager(tmp_path / "models", catalog, opener=opener)
    with pytest.raises(ConnectionError, match="interruption"):
        manager.install("m2m100-1-2b-int8")

    partial = tmp_path / "models" / ".downloads" / "m2m100-1-2b-int8.zip.part"
    assert partial.stat().st_size == partial_size
    assert manager.install("m2m100-1-2b-int8") is True
    assert requests[1].get_header("Range") == f"bytes={partial_size}-"
    assert manager.installed_models() == ["m2m100-1-2b-int8"]
    assert not partial.exists()


def test_download_restarts_when_server_ignores_range(tmp_path: Path):
    archive = make_archive()
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog, archive)
    calls = 0

    def opener(request, **_kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            return FakeResponse(archive, fail_after=max(1, len(archive) // 4))
        assert request.get_header("Range") is not None
        # HTTP 200 means the server ignored Range; downloader must truncate and restart.
        return FakeResponse(archive, status=200)

    manager = TranslationModelManager(tmp_path / "models", catalog, opener=opener)
    with pytest.raises(ConnectionError):
        manager.install("m2m100-1-2b-int8")
    assert manager.install("m2m100-1-2b-int8") is True
    assert manager.installed_models() == ["m2m100-1-2b-int8"]


def test_download_rejects_wrong_content_range_without_corrupt_append(tmp_path: Path):
    archive = make_archive()
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog, archive)
    partial_size = max(1, len(archive) // 4)
    calls = 0

    def opener(request, **_kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            return FakeResponse(archive, fail_after=partial_size)
        return FakeResponse(
            archive[partial_size:],
            status=206,
            headers={
                "Content-Length": str(len(archive) - partial_size),
                "Content-Range": f"bytes 0-{len(archive) - partial_size - 1}/{len(archive)}",
            },
        )

    manager = TranslationModelManager(tmp_path / "models", catalog, opener=opener)
    with pytest.raises(ConnectionError):
        manager.install("m2m100-1-2b-int8")
    with pytest.raises(ValueError, match="断点续传范围"):
        manager.install("m2m100-1-2b-int8")
    partial = tmp_path / "models" / ".downloads" / "m2m100-1-2b-int8.zip.part"
    assert not partial.exists()


def test_download_accepts_complete_partial_file_after_http_416(tmp_path: Path):
    archive = make_archive()
    catalog = tmp_path / "catalog.json"
    write_catalog(catalog, archive)
    data = json.loads(catalog.read_text(encoding="utf-8"))
    data["models"][0]["archive_size"] = None
    catalog.write_text(json.dumps(data), encoding="utf-8")
    calls = 0

    def opener(request, **_kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            return FakeResponse(archive, fail_after=len(archive))
        assert request.get_header("Range") == f"bytes={len(archive)}-"
        raise urllib.error.HTTPError(
            "https://models.example.test/zh-en.zip",
            416,
            "Range Not Satisfiable",
            {},
            None,
        )

    manager = TranslationModelManager(tmp_path / "models", catalog, opener=opener)
    with pytest.raises(ConnectionError):
        manager.install("m2m100-1-2b-int8")
    assert manager.install("m2m100-1-2b-int8") is True
    assert manager.installed_models() == ["m2m100-1-2b-int8"]
