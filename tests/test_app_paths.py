from snaptranslate.app_paths import resource_path, resource_root


def test_source_resource_root_contains_translation_catalog():
    catalog = resource_path("models/translation_catalog.json")

    assert catalog.is_file()
    assert catalog.parent == resource_root() / "models"
