from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.verify_m2m100_package import verify_manifest


def write_manifest(package_dir: Path, relative: str, content: bytes) -> None:
    target = package_dir / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content)
    import hashlib

    digest = hashlib.sha256(content).hexdigest()
    (package_dir / "files.sha256.json").write_text(
        json.dumps({relative: digest}), encoding="utf-8"
    )


def test_manifest_verifies_package_file_hashes(tmp_path: Path):
    write_manifest(tmp_path, "tokenizer/vocab.json", b'{"hello": 1}')

    assert verify_manifest(tmp_path) == 1


def test_manifest_rejects_modified_package_file(tmp_path: Path):
    write_manifest(tmp_path, "model/model.bin", b"model weights")
    (tmp_path / "model/model.bin").write_bytes(b"modified weights")

    with pytest.raises(RuntimeError, match="SHA-256"):
        verify_manifest(tmp_path)


def test_manifest_rejects_missing_package_file(tmp_path: Path):
    (tmp_path / "files.sha256.json").write_text(
        json.dumps({"tokenizer/sentencepiece.bpe.model": "a" * 64}),
        encoding="utf-8",
    )

    with pytest.raises(RuntimeError, match="缺失"):
        verify_manifest(tmp_path)
