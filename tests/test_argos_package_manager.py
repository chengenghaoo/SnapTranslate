from __future__ import annotations

from types import SimpleNamespace

import pytest

from snaptranslate.core.translation.argos_package_manager import (
    ArgosPackageManager,
    SUPPORTED_DIRECTIONS,
)


class FakeTranslation:
    def translate(self, text: str) -> str:
        return text


class FakeLanguage:
    def __init__(self, code: str, pairs: set[str] | None = None) -> None:
        self.code = code
        self.pairs = pairs or set()

    def get_translation(self, target: "FakeLanguage") -> FakeTranslation | None:
        return FakeTranslation() if target.code in self.pairs else None


class FakePackageInfo:
    def __init__(self, source: str, target: str) -> None:
        self.from_code = source
        self.to_code = target

    def download(self) -> str:
        return f"{self.from_code}-{self.to_code}.argosmodel"


class FakePackageModule:
    def __init__(self, available: list[FakePackageInfo]) -> None:
        self.available = available
        self.installed_paths: list[str] = []
        self.index_updates = 0
        self.languages: list[FakeLanguage] = []

    def update_package_index(self) -> None:
        self.index_updates += 1

    def get_available_packages(self) -> list[FakePackageInfo]:
        return self.available

    def install_from_path(self, path: str) -> None:
        self.installed_paths.append(path)
        source, target = path.removesuffix(".argosmodel").split("-")
        by_code = {language.code: language for language in self.languages}
        if source not in by_code:
            by_code[source] = FakeLanguage(source)
            self.languages.append(by_code[source])
        if target not in by_code:
            by_code[target] = FakeLanguage(target)
            self.languages.append(by_code[target])
        by_code[source].pairs.add(target)


class FakeTranslateModule:
    def __init__(self, package_module: FakePackageModule) -> None:
        self.package_module = package_module

    def get_installed_languages(self) -> list[FakeLanguage]:
        return self.package_module.languages


def make_manager(available: list[FakePackageInfo], installed=None):
    package = FakePackageModule(available)
    package.languages = installed or []
    translate = FakeTranslateModule(package)
    return ArgosPackageManager(package, translate), package


def test_supported_directions_are_explicit_and_one_way() -> None:
    assert ("zh", "en") in {
        (item.source, item.target) for item in SUPPORTED_DIRECTIONS
    }
    assert ("en", "zh") in {
        (item.source, item.target) for item in SUPPORTED_DIRECTIONS
    }


def test_refresh_catalog_updates_index_once() -> None:
    manager, package = make_manager([FakePackageInfo("zh", "en")])

    manager.refresh_catalog()

    assert package.index_updates == 1
    assert manager.available_directions() == {("zh", "en")}


def test_install_direction_installs_only_requested_pair() -> None:
    manager, package = make_manager([
        FakePackageInfo("zh", "en"),
        FakePackageInfo("ja", "en"),
    ])
    manager.refresh_catalog()

    installed = manager.install_direction("zh", "en")

    assert installed is True
    assert package.installed_paths == ["zh-en.argosmodel"]
    assert manager.installed_directions() == {("zh", "en")}


def test_installed_direction_is_skipped() -> None:
    zh = FakeLanguage("zh", {"en"})
    en = FakeLanguage("en")
    manager, package = make_manager(
        [FakePackageInfo("zh", "en")],
        installed=[zh, en],
    )
    manager.refresh_catalog()

    installed = manager.install_direction("zh", "en")

    assert installed is False
    assert package.installed_paths == []


def test_missing_direction_has_clear_error() -> None:
    manager, _package = make_manager([])
    manager.refresh_catalog()

    with pytest.raises(RuntimeError, match="没有 zh → en"):
        manager.install_direction("zh", "en")


def test_unsupported_direction_is_rejected() -> None:
    manager, _package = make_manager([])

    with pytest.raises(ValueError, match="不支持的翻译方向"):
        manager.install_direction("fr", "en")
