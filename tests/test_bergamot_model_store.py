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
                        "lexicalShortlist": {
                            "path": "models/en-ja/base-memory/lex.bin.gz"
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
                        "model": {"path": "models/ja-en/base/model.bin.gz"},
                        "lexicalShortlist": {
                            "path": "models/ja-en/base/lex.bin.gz"
                        },
                        "vocab": {"path": "models/ja-en/base/vocab.spm.gz"},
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
            "en-zh": [
                {
                    "architecture": "base-memory",
                    "releaseStatus": "Release",
                    "sourceLanguage": "en",
                    "targetLanguage": "zh",
                    "files": {
                        "model": {"path": "models/en-zh/base-memory/model.bin.gz"},
                        "lexicalShortlist": {
                            "path": "models/en-zh/base-memory/lex.bin.gz"
                        },
                        "srcVocab": {
                            "path": "models/en-zh/base-memory/srcvocab.spm.gz"
                        },
                        "trgVocab": {
                            "path": "models/en-zh/base-memory/trgvocab.spm.gz"
                        },
                    },
                }
            ],
        },
    }


def test_registry_parser_normalizes_mozilla_file_names_and_builds_urls():
    models = parse_model_registry(registry_fixture())
    assert {(model.source, model.target) for model in models} == {
        ("en", "ja"),
        ("ja", "en"),
        ("en", "zh"),
    }
    en_ja = next(model for model in models if model.direction == ("en", "ja"))
    assert {item.name for item in en_ja.artifacts} == {"model", "lex", "vocab"}
    lex = next(item for item in en_ja.artifacts if item.name == "lex")
    assert lex.url.endswith("/models/en-ja/base-memory/lex.bin.gz")
    assert lex.filename == "lex.bin"


def test_registry_parser_supports_split_source_and_target_vocabularies():
    models = parse_model_registry(registry_fixture())
    en_zh = next(model for model in models if model.direction == ("en", "zh"))
    assert {item.name for item in en_zh.artifacts} == {
        "model", "lex", "srcvocab", "trgvocab"
    }


def test_registry_parser_rejects_entries_missing_required_model_files():
    payload = {
        "baseUrl": "https://models.example.test",
        "models": {
            "zh-en": [{
                "architecture": "base",
                "releaseStatus": "Release",
                "sourceLanguage": "zh",
                "targetLanguage": "en",
                "files": {
                    "model": {"path": "model.bin.gz"},
                    "vocab": {"path": "vocab.spm.gz"},
                },
            }]
        },
    }
    assert parse_model_registry(payload) == []


def test_catalog_selects_one_stable_model_per_direction():
    selected = select_released_models(parse_model_registry(registry_fixture()))
    en_ja = next(model for model in selected if model.direction == ("en", "ja"))
    ja_en = next(model for model in selected if model.direction == ("ja", "en"))
    assert en_ja.architecture == "base-memory"
    assert ja_en.architecture == "base"


def test_catalog_does_not_invent_unsupported_direct_pairs():
    selected = select_released_models(parse_model_registry(registry_fixture()))
    directions = {model.direction for model in selected}
    assert ("zh", "ja") not in directions
    assert ("ja", "zh") not in directions


def test_catalog_selects_released_english_to_chinese_split_vocab_model():
    selected = select_released_models(parse_model_registry(registry_fixture()))
    model = next(item for item in selected if item.direction == ("en", "zh"))

    assert model.architecture == "base-memory"
    assert model.release_status == "Release"
    assert {item.name for item in model.artifacts} == {
        "model", "lex", "srcvocab", "trgvocab"
    }


def test_model_store_uses_separate_directory_per_direction(tmp_path):
    models = select_released_models(parse_model_registry(registry_fixture()))
    store = BergamotModelStore(tmp_path)
    en_ja = next(model for model in models if model.direction == ("en", "ja"))
    ja_en = next(model for model in models if model.direction == ("ja", "en"))
    assert store.model_path(en_ja) != store.model_path(ja_en)


def test_download_decompresses_verifies_and_writes_manifest(tmp_path, monkeypatch):
    import gzip
    import hashlib
    import io
    import json

    import snaptranslate.core.translation.bergamot_model_store as store_module
    from snaptranslate.core.translation.bergamot_model_store import (
        BergamotArtifact,
        BergamotModel,
    )

    payload = b"small model payload"
    compressed = gzip.compress(payload)

    class FakeResponse:
        headers = {"Content-Length": str(len(compressed))}

        def __init__(self):
            self._stream = io.BytesIO(compressed)

        def read(self, size=-1):
            return self._stream.read(size)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            self._stream.close()

    monkeypatch.setattr(store_module, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    model = BergamotModel(
        source="en",
        target="ja",
        architecture="base-memory",
        release_status="Release",
        artifacts=(
            BergamotArtifact(
                name="model",
                url="https://models.example.test/model.bin.gz",
                filename="model.bin",
                uncompressed_size=len(payload),
                uncompressed_sha256=hashlib.sha256(payload).hexdigest(),
            ),
        ),
        model_size=len(payload),
        model_sha256=hashlib.sha256(payload).hexdigest(),
        base_url="https://models.example.test",
    )
    store = BergamotModelStore(tmp_path)
    destination = store.download(model)

    assert (destination / "model.bin").read_bytes() == payload
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["license"] == "MPL-2.0"
    assert manifest["files"]["model"] == "model.bin"
    assert store.is_installed(model)


def test_download_rejects_invalid_model_hash(tmp_path, monkeypatch):
    import gzip
    import io

    import snaptranslate.core.translation.bergamot_model_store as store_module
    from snaptranslate.core.translation.bergamot_model_store import (
        BergamotArtifact,
        BergamotModel,
    )

    compressed = gzip.compress(b"not the expected model")

    class FakeResponse:
        headers = {"Content-Length": str(len(compressed))}

        def __init__(self):
            self._stream = io.BytesIO(compressed)

        def read(self, size=-1):
            return self._stream.read(size)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            self._stream.close()

    monkeypatch.setattr(store_module, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    model = BergamotModel(
        source="ja",
        target="en",
        architecture="base",
        release_status="Release Desktop",
        artifacts=(
            BergamotArtifact(
                name="model",
                url="https://models.example.test/model.bin.gz",
                filename="model.bin",
                uncompressed_sha256="0" * 64,
            ),
        ),
        model_size=None,
        model_sha256="0" * 64,
        base_url="https://models.example.test",
    )

    import pytest

    with pytest.raises(RuntimeError, match="SHA-256"):
        BergamotModelStore(tmp_path).download(model)
    assert not (tmp_path / "ja-en" / "base").exists()


def test_download_rejects_uncompressed_size_mismatch(tmp_path, monkeypatch):
    import gzip
    import io

    import snaptranslate.core.translation.bergamot_model_store as store_module
    from snaptranslate.core.translation.bergamot_model_store import (
        BergamotArtifact,
        BergamotModel,
    )

    compressed = gzip.compress(b"actual")

    class FakeResponse:
        headers = {"Content-Length": str(len(compressed))}

        def __init__(self):
            self._stream = io.BytesIO(compressed)

        def read(self, size=-1):
            return self._stream.read(size)

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            self._stream.close()

    monkeypatch.setattr(store_module, "urlopen", lambda *_args, **_kwargs: FakeResponse())
    model = BergamotModel(
        source="zh",
        target="en",
        architecture="base",
        release_status="Release Desktop",
        artifacts=(
            BergamotArtifact(
                name="model",
                url="https://models.example.test/model.bin.gz",
                filename="model.bin",
                uncompressed_size=999,
            ),
        ),
        model_size=999,
        model_sha256=None,
        base_url="https://models.example.test",
    )

    import pytest

    with pytest.raises(RuntimeError, match="大小校验失败"):
        BergamotModelStore(tmp_path).download(model)
    assert not (tmp_path / "zh-en" / "base").exists()
