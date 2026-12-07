from __future__ import annotations

import json
from pathlib import Path

import pytest

from snaptranslate.core.translation.bergamot_engine import (
    BergamotTranslationEngine,
    write_model_config,
)


def make_model_dir(root: Path, source: str = "en", target: str = "ja") -> Path:
    model_dir = root / f"{source}-{target}" / "base"
    model_dir.mkdir(parents=True)
    names = {
        "model": "model.enja.intgemm.alphas.bin",
        "srcvocab": "srcvocab.enja.spm",
        "trgvocab": "trgvocab.enja.spm",
        "lex": "lex.50.50.enja.s2t.bin",
    }
    for filename in names.values():
        (model_dir / filename).write_bytes(b"test")
    (model_dir / "manifest.json").write_text(
        json.dumps({"source": source, "target": target, "files": names}),
        encoding="utf-8",
    )
    return model_dir


def test_write_model_config_uses_direction_files_and_alpha_precision(tmp_path: Path):
    model_dir = make_model_dir(tmp_path)
    config = write_model_config(model_dir).read_text(encoding="utf-8")

    assert "models:\n- model.enja.intgemm.alphas.bin" in config
    assert "- srcvocab.enja.spm" in config
    assert "- trgvocab.enja.spm" in config
    assert "gemm-precision: int8shiftAlphaAll" in config
    assert "relative-paths: true" in config


def test_write_model_config_reuses_shared_vocabulary(tmp_path: Path):
    model_dir = tmp_path / "ja-en" / "base"
    model_dir.mkdir(parents=True)
    files = {
        "model": "model.jaen.intgemm8.bin",
        "vocab": "vocab.jaen.spm",
        "lex": "lex.50.50.jaen.s2t.bin",
    }
    for filename in files.values():
        (model_dir / filename).write_bytes(b"test")
    (model_dir / "manifest.json").write_text(
        json.dumps({"source": "ja", "target": "en", "files": files}),
        encoding="utf-8",
    )

    config = write_model_config(model_dir).read_text(encoding="utf-8")
    assert config.count("- vocab.jaen.spm") == 2
    assert "gemm-precision: int8shiftAll" in config


def test_write_model_config_rejects_incomplete_model(tmp_path: Path):
    model_dir = tmp_path / "en-ja" / "base"
    model_dir.mkdir(parents=True)
    (model_dir / "manifest.json").write_text(
        json.dumps({"files": {"model": "missing.bin"}}),
        encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="模型文件不完整"):
        write_model_config(model_dir)


class FakeResponse:
    def __init__(self, text: str):
        self.target = type("Target", (), {"text": text})()


class FakeVector(list):
    def append(self, value):
        super().append(value)


class FakeService:
    def __init__(self, _config):
        self.loaded = []

    def modelFromConfigPath(self, path):
        self.loaded.append(path)
        return path

    def translate(self, _model, inputs, _options):
        return [FakeResponse(f"translated:{inputs[0]}")]


class FakeNative:
    VectorString = FakeVector
    ResponseOptions = staticmethod(lambda: object())
    ServiceConfig = staticmethod(lambda **kwargs: kwargs)
    Service = FakeService


def test_engine_loads_and_reuses_direct_model(tmp_path: Path):
    make_model_dir(tmp_path)
    engine = BergamotTranslationEngine(tmp_path, native_module=FakeNative)

    assert engine.translate("hello", "en", "ja") == "translated:hello"
    assert engine.translate("good morning", "en", "ja") == "translated:good morning"
    assert len(engine._service.loaded) == 1


def test_engine_does_not_pivot_when_direct_model_is_missing(tmp_path: Path):
    make_model_dir(tmp_path, "en", "ja")
    engine = BergamotTranslationEngine(tmp_path, native_module=FakeNative)

    with pytest.raises(RuntimeError, match="尚未安装 zh → ja"):
        engine.translate("你好", "zh", "ja")


def test_engine_returns_empty_or_same_language_without_loading_runtime(tmp_path: Path):
    engine = BergamotTranslationEngine(tmp_path)

    assert engine.translate("  ", "zh", "en") == ""
    assert engine.translate("hello", "en", "en") == "hello"
    assert engine._service is None
