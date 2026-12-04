from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

from snaptranslate.core.translation.ctranslate2_engine import (
    CTranslate2TranslationEngine,
)
from snaptranslate.core.translation.engine import TranslationEngine


def make_package(root: Path, source: str = "zh", target: str = "en") -> Path:
    package = root / f"{source}-{target}"
    model = package / "model"
    tokenizer = package / "tokenizer"
    model.mkdir(parents=True)
    tokenizer.mkdir(parents=True)
    (model / "config.json").write_text("{}", encoding="utf-8")
    (package / "package.json").write_text('{"model_id":"opus-mt-zh-en","source":"zh","target":"en","source_prefix":""}', encoding="utf-8")
    for name in ("tokenizer_config.json", "vocab.json", "source.spm", "target.spm"):
        (tokenizer / name).write_text("{}", encoding="utf-8")
    return package


class FakeTokenizer:
    @classmethod
    def from_pretrained(cls, path, local_files_only=False):
        assert Path(path).is_dir()
        assert local_files_only is True
        return cls()

    def encode(self, text, add_special_tokens=True):
        assert add_special_tokens is True
        return [1, 2, 3]

    def convert_ids_to_tokens(self, token_ids):
        return [f"input-{item}" for item in token_ids]

    def convert_tokens_to_ids(self, tokens):
        return [10, 11]

    def decode(self, token_ids, skip_special_tokens=True):
        assert skip_special_tokens is True
        return "translated text"


class FakeTranslator:
    instances = []

    def __init__(self, model_path, **kwargs):
        self.model_path = model_path
        self.kwargs = kwargs
        self.calls = []
        self.__class__.instances.append(self)

    def translate_batch(self, batches, **kwargs):
        self.calls.append((batches, kwargs))
        hypothesis = types.SimpleNamespace(hypotheses=[["output", "tokens"]])
        return [hypothesis]


def install_fake_runtime(monkeypatch):
    FakeTranslator.instances.clear()
    ctranslate2 = types.ModuleType("ctranslate2")
    ctranslate2.__version__ = "test"
    ctranslate2.Translator = FakeTranslator
    transformers = types.ModuleType("transformers")
    transformers.MarianTokenizer = FakeTokenizer
    monkeypatch.setitem(sys.modules, "ctranslate2", ctranslate2)
    monkeypatch.setitem(sys.modules, "transformers", transformers)


def test_ctranslate2_engine_implements_provider_neutral_contract(tmp_path: Path):
    engine = CTranslate2TranslationEngine(tmp_path)
    assert isinstance(engine, TranslationEngine)


def test_engine_discovers_only_complete_direct_packages(tmp_path: Path):
    make_package(tmp_path, "zh", "en")
    incomplete = tmp_path / "en-zh"
    incomplete.mkdir()

    engine = CTranslate2TranslationEngine(tmp_path)

    assert engine.available_directions() == {("zh", "en")}


def test_engine_runs_cpu_int8_and_reuses_loaded_model(tmp_path: Path, monkeypatch):
    package = make_package(tmp_path)
    install_fake_runtime(monkeypatch)
    engine = CTranslate2TranslationEngine(tmp_path, intra_threads=3)

    assert engine.translate("你好", "zh", "en") == "translated text"
    assert engine.translate("再见", "zh", "en") == "translated text"

    assert len(FakeTranslator.instances) == 1
    translator = FakeTranslator.instances[0]
    assert translator.kwargs == {
        "device": "cpu",
        "compute_type": "int8",
        "intra_threads": 3,
    }
    assert translator.model_path == str(package / "model")
    assert len(translator.calls) == 2


def test_engine_auto_detects_language_and_keeps_direct_routing(tmp_path: Path, monkeypatch):
    make_package(tmp_path, "zh", "en")
    install_fake_runtime(monkeypatch)
    engine = CTranslate2TranslationEngine(tmp_path)

    assert engine.translate("这是中文", "auto", "en") == "translated text"


def test_engine_does_not_pivot_when_direct_package_is_missing(
    tmp_path: Path, monkeypatch
):
    make_package(tmp_path, "en", "ja")
    install_fake_runtime(monkeypatch)
    engine = CTranslate2TranslationEngine(tmp_path)

    with pytest.raises(RuntimeError, match="尚未安装 zh → ja"):
        engine.translate("你好", "zh", "ja")

    assert FakeTranslator.instances == []


def test_engine_empty_and_same_language_input_do_not_load_runtime(tmp_path: Path):
    engine = CTranslate2TranslationEngine(tmp_path)

    assert engine.translate("  ", "zh", "en") == ""
    assert engine.translate(" hello ", "en", "en") == "hello"
    assert engine._loaded == {}
