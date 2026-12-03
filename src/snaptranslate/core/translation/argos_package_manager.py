"""Manage optional Argos translation packages one direction at a time."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


@dataclass(frozen=True, slots=True)
class TranslationDirection:
    source: str
    target: str
    label: str


SUPPORTED_DIRECTIONS = (
    TranslationDirection("zh", "en", "中文 → 英文"),
    TranslationDirection("en", "zh", "英文 → 中文"),
    TranslationDirection("ja", "en", "日文 → 英文"),
    TranslationDirection("en", "ja", "英文 → 日文"),
    TranslationDirection("zh", "ja", "中文 → 日文"),
    TranslationDirection("ja", "zh", "日文 → 中文"),
)


class ArgosPackageManager:
    """Install and inspect individual offline translation directions."""

    def __init__(
        self,
        package_module: Any | None = None,
        translate_module: Any | None = None,
    ) -> None:
        self._package = package_module
        self._translate = translate_module
        self._available: list[Any] | None = None

    def _load(self) -> tuple[Any, Any]:
        if self._package is None or self._translate is None:
            try:
                import argostranslate.package as package
                import argostranslate.translate as translate
            except ImportError as exc:
                raise RuntimeError(
                    '翻译组件未安装。请运行：py -m pip install -e ".[translation]"'
                ) from exc
            self._package = package
            self._translate = translate
        return self._package, self._translate

    def refresh_catalog(self) -> list[Any]:
        package, _ = self._load()
        package.update_package_index()
        self._available = package.get_available_packages()
        return self._available

    def installed_directions(self) -> set[tuple[str, str]]:
        _, translate = self._load()
        languages = {
            language.code: language for language in translate.get_installed_languages()
        }
        installed: set[tuple[str, str]] = set()
        for direction in SUPPORTED_DIRECTIONS:
            source = languages.get(direction.source)
            target = languages.get(direction.target)
            if source is not None and target is not None:
                if source.get_translation(target) is not None:
                    installed.add((direction.source, direction.target))
        return installed

    def available_directions(self) -> set[tuple[str, str]]:
        if self._available is None:
            self.refresh_catalog()
        assert self._available is not None
        available_pairs = {
            (item.from_code, item.to_code) for item in self._available
        }
        return {
            (direction.source, direction.target)
            for direction in SUPPORTED_DIRECTIONS
            if (direction.source, direction.target) in available_pairs
        }

    def install_direction(
        self,
        source: str,
        target: str,
        on_status: Callable[[str], None] | None = None,
    ) -> bool:
        """Install one pair. Return False when it was already installed."""
        pair = (source, target)
        supported = {
            (direction.source, direction.target) for direction in SUPPORTED_DIRECTIONS
        }
        if pair not in supported:
            raise ValueError(f"不支持的翻译方向：{source} → {target}")

        report = on_status or (lambda _message: None)
        if pair in self.installed_directions():
            report(f"{source} → {target} 已安装，跳过。")
            return False

        if self._available is None:
            self.refresh_catalog()
        assert self._available is not None
        package_info = next(
            (
                item for item in self._available
                if item.from_code == source and item.to_code == target
            ),
            None,
        )
        if package_info is None:
            raise RuntimeError(f"模型目录中没有 {source} → {target} 的语言包。")

        package, _ = self._load()
        report(f"开始下载 {source} → {target} 语言包……")
        package_path = package_info.download()
        report("下载完成，正在安装语言包……")
        package.install_from_path(package_path)

        if pair not in self.installed_directions():
            raise RuntimeError(f"{source} → {target} 安装后未能验证，请检查模型文件。")
        report(f"{source} → {target} 安装并验证成功。")
        return True
