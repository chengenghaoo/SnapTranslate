from __future__ import annotations

import sys
import types

from snaptranslate.core.translation.argos_engine import (
    ArgosTranslationEngine,
    detect_source_language,
)


class FakeTranslation:
    def __init__(self, prefix: str) -> None:
        self.prefix = prefix

    def translate(self, text: str) -> str:
        return f"{self.prefix}({text})"


class FakeLanguage:
    def __init__(self, code: str, translations: dict[str, FakeTranslation]) -> None:
        self.code = code
        self.translations = translations

    def get_translation(self, target: "FakeLanguage") -> FakeTranslation | None:
        return self.translations.get(target.code)


def install_fake_argos(monkeypatch, languages: list[FakeLanguage]) -> None:
    package = types.ModuleType("argostranslate")
    package.__path__ = []
    translate = types.ModuleType("argostranslate.translate")
    translate.get_installed_languages = lambda: languages
    package.translate = translate
    monkeypatch.setitem(sys.modules, "argostranslate", package)
    monkeypatch.setitem(sys.modules, "argostranslate.translate", translate)


def test_translation_engine_uses_direct_language_pair(monkeypatch) -> None:
    zh = FakeLanguage("zh", {"en": FakeTranslation("zh-en")})
    en = FakeLanguage("en", {})
    install_fake_argos(monkeypatch, [zh, en])

    result = ArgosTranslationEngine().translate("你好", "zh", "en")

    assert result == "zh-en(你好)"


def test_translation_engine_pivots_through_english(monkeypatch) -> None:
    zh = FakeLanguage("zh", {"en": FakeTranslation("zh-en")})
    en = FakeLanguage("en", {"ja": FakeTranslation("en-ja")})
    ja = FakeLanguage("ja", {})
    install_fake_argos(monkeypatch, [zh, en, ja])

    result = ArgosTranslationEngine().translate("你好", "zh", "ja")

    assert result == "en-ja(zh-en(你好))"


def test_translation_engine_returns_input_for_same_language() -> None:
    assert ArgosTranslationEngine().translate("hello", "en", "en") == "hello"


def test_translation_engine_reports_missing_language_packages(monkeypatch) -> None:
    install_fake_argos(monkeypatch, [FakeLanguage("en", {})])

    try:
        ArgosTranslationEngine().translate("你好", "zh", "en")
    except RuntimeError as exc:
        assert "缺少本地翻译语言包" in str(exc)
    else:
        raise AssertionError("Expected missing language package error")



def test_detect_source_language_for_supported_scripts() -> None:
    assert detect_source_language("これは日本語です") == "ja"
    assert detect_source_language("这是中文") == "zh"
    assert detect_source_language("Hello world") == "en"



def test_translation_engine_auto_detects_chinese_and_translates_to_english(monkeypatch) -> None:
    zh = FakeLanguage("zh", {"en": FakeTranslation("zh-en")})
    en = FakeLanguage("en", {})
    install_fake_argos(monkeypatch, [zh, en])

    assert ArgosTranslationEngine().translate("你好", "auto", "en") == "zh-en(你好)"


def test_translation_engine_auto_detects_english_and_keeps_english_target(monkeypatch) -> None:
    en = FakeLanguage("en", {})
    install_fake_argos(monkeypatch, [en])

    assert ArgosTranslationEngine().translate("Hello", "auto", "en") == "Hello"



def test_translation_engine_does_not_pivot_when_direct_pair_missing(monkeypatch) -> None:
    zh = FakeLanguage("zh", {"en": FakeTranslation("zh-en")})
    en = FakeLanguage("en", {"ja": FakeTranslation("en-ja")})
    ja = FakeLanguage("ja", {})
    install_fake_argos(monkeypatch, [zh, en, ja])

    try:
        ArgosTranslationEngine().translate("你好", "zh", "ja")
    except RuntimeError as exc:
        assert "直译模型" in str(exc)
    else:
        raise AssertionError("Translation must not silently pivot through English")
