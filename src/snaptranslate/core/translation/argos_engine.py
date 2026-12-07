"""Offline translation adapter backed by locally installed Argos Translate packages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from snaptranslate.core.translation.engine import TranslationDirection
from snaptranslate.core.translation.language import M2M100_LANGUAGE_NAMES, detect_source_language


LANGUAGES = {"自动识别": "auto", **{name: code for code, name in M2M100_LANGUAGE_NAMES.items()}}


@dataclass(frozen=True, slots=True)
class TranslationStatus:
    available: bool
    installed_languages: tuple[str, ...]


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

    def available_directions(self) -> set[TranslationDirection]:
        """Return installed direct Argos pairs without performing a translation."""
        try:
            translate = self._load()
        except RuntimeError:
            return set()
        languages = {
            language.code: language for language in translate.get_installed_languages()
        }
        directions: set[TranslationDirection] = set()
        for source, language in languages.items():
            for target in languages:
                if source != target and language.get_translation(languages[target]) is not None:
                    directions.add((source, target))
        return directions

    def translate(self, text: str, source: str, target: str) -> str:
        """Translate only through a directly installed language pair."""
        content = text.strip()
        if not content:
            return ""
        if source == "auto":
            source = detect_source_language(content)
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

        raise RuntimeError(
            f"当前未安装 {source} → {target} 的直译模型。"
            "SnapTranslate 不会自动通过其他语言中转，请在模型管理中安装对应方向。"
        )
