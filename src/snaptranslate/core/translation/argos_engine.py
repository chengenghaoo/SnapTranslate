"""Offline translation adapter backed by locally installed Argos Translate packages."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any


LANGUAGES = {
    "自动识别": "auto",
    "中文": "zh",
    "English": "en",
    "日本語": "ja",
}


@dataclass(frozen=True, slots=True)
class TranslationStatus:
    available: bool
    installed_languages: tuple[str, ...]


def detect_source_language(text: str) -> str:
    """Detect the primary language among Chinese, English, and Japanese."""
    if re.search(r"[\u3040-\u30ff]", text):
        return "ja"
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    if re.search(r"[A-Za-z]", text):
        return "en"
    raise RuntimeError("无法自动判断原文语言，请在语言列表中手动选择。")


class ArgosTranslationEngine:
    """Translate locally without network access after language packages are installed."""

    def __init__(self) -> None:
        self._argostranslate: Any | None = None

    def _load(self) -> Any:
        if self._argostranslate is None:
            try:
                import argostranslate.translate as translate
            except ImportError as exc:
                raise RuntimeError(
                    '离线翻译组件未安装。请运行：py -m pip install -e ".[translation]"'
                ) from exc
            self._argostranslate = translate
        return self._argostranslate

    def status(self) -> TranslationStatus:
        try:
            translate = self._load()
        except RuntimeError:
            return TranslationStatus(False, ())
        languages = tuple(language.code for language in translate.get_installed_languages())
        return TranslationStatus(True, languages)

    def translate(self, text: str, source: str, target: str) -> str:
        """Translate using a direct package or pivot through English."""
        content = text.strip()
        if not content:
            return ""
        if source == "auto":
            source = detect_source_language(content)
        if target == "auto_zh_en":
            if source == "zh":
                target = "en"
            elif source == "en":
                target = "zh"
            else:
                raise RuntimeError("自动中英互译仅支持中文和英文，请选择明确的目标语言。")
        if source == target:
            return content

        translate = self._load()
        languages = {language.code: language for language in translate.get_installed_languages()}
        if source not in languages or target not in languages:
            missing = [code for code in (source, target) if code not in languages]
            raise RuntimeError(
                "缺少本地翻译语言包（" + ", ".join(missing) +
                "）。请先运行：py scripts/install_translation_models.py"
            )

        direct = languages[source].get_translation(languages[target])
        if direct is not None:
            return direct.translate(content)

        if source != "en" and target != "en":
            if "en" not in languages:
                raise RuntimeError("缺少英文中转语言包，无法完成中文与日文互译。")
            to_english = languages[source].get_translation(languages["en"])
            from_english = languages["en"].get_translation(languages[target])
            if to_english is not None and from_english is not None:
                return from_english.translate(to_english.translate(content))

        raise RuntimeError(
            f"当前未安装 {source} → {target} 的可用离线翻译路径。"
            "请检查语言包是否完整安装。"
        )
