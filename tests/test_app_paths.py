import sys

from snaptranslate.app_paths import resource_path, resource_root


def test_source_resource_root_contains_translation_catalog():
    catalog = resource_path("models/translation_catalog.json")

    assert catalog.is_file()
    assert catalog.parent == resource_root() / "models"


def test_frozen_resource_root_uses_pyinstaller_bundle(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)

    assert resource_root() == tmp_path
    assert resource_path("models/translation_catalog.json") == (
        tmp_path / "models" / "translation_catalog.json"
    )
