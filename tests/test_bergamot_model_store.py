from snaptranslate.core.translation.bergamot_model_store import (
    BergamotModelStore,
    parse_model_registry,
    select_released_models,
)


def registry_fixture():
    return {
        "baseUrl": "https://models.example.test",
        "models": {
            "en-ja": [
                {
                    "architecture": "base",
                    "releaseStatus": None,
                    "sourceLanguage": "en",
                    "targetLanguage": "ja",
                    "files": {"model": {"path": "models/en-ja/base/model.bin.gz"}},
                },
                {
                    "architecture": "base-memory",
                    "releaseStatus": "Release",
                    "sourceLanguage": "en",
                    "targetLanguage": "ja",
                    "files": {
                        "model": {
                            "path": "models/en-ja/base-memory/model.bin.gz",
                            "uncompressedSize": 100,
                            "uncompressedHash": "abc",
                        },
                        "vocab": {"path": "models/en-ja/base-memory/vocab.spm.gz"},
                    },
                },
            ],
            "ja-en": [
                {
                    "architecture": "base",
                    "releaseStatus": "Release Desktop",
                    "sourceLanguage": "ja",
                    "targetLanguage": "en",
                    "files": {
                        "model": {"path": "models/ja-en/base/model.bin.gz"}
                    },
                }
            ],
            "zh-en": [
                {
                    "architecture": "tiny",
                    "releaseStatus": "Nightly",
                    "sourceLanguage": "zh",
                    "targetLanguage": "en",
                    "files": {"model": {"path": "models/zh-en/tiny/model.bin.gz"}},
                }
            ],
        },
    }


def test_registry_parser_filters_non_release_models_and_builds_artifact_urls():
    models = parse_model_registry(registry_fixture())
    assert {(model.source, model.target) for model in models} == {
        ("en", "ja"),
        ("ja", "en"),
    }
    en_ja = next(model for model in models if model.direction == ("en", "ja"))
    assert en_ja.artifacts[0].url.startswith("https://models.example.test/")
    assert en_ja.artifacts[0].filename == "model.bin"


def test_catalog_selects_one_stable_model_per_direction():
    selected = select_released_models(parse_model_registry(registry_fixture()))
    en_ja = next(model for model in selected if model.direction == ("en", "ja"))
    ja_en = next(model for model in selected if model.direction == ("ja", "en"))
    assert en_ja.architecture == "base-memory"
    assert ja_en.architecture == "base"


def test_catalog_does_not_invent_unsupported_direct_pairs():
    selected = select_released_models(parse_model_registry(registry_fixture()))
    assert ("zh", "ja") not in {model.direction for model in selected}
    assert ("ja", "zh") not in {model.direction for model in selected}


def test_model_store_uses_separate_directory_per_direction(tmp_path):
    models = select_released_models(parse_model_registry(registry_fixture()))
    store = BergamotModelStore(tmp_path)
    en_ja = next(model for model in models if model.direction == ("en", "ja"))
    ja_en = next(model for model in models if model.direction == ("ja", "en"))
    assert store.model_path(en_ja) != store.model_path(ja_en)
