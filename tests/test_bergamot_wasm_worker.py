from __future__ import annotations

from pathlib import Path


WORKER_PATH = (
    Path(__file__).resolve().parents[1]
    / "vendor"
    / "bergamot"
    / "translation-worker.js"
)


def test_worker_loads_the_pinned_local_glue_script():
    worker = WORKER_PATH.read_text(encoding="utf-8")
    assert 'importScripts("./bergamot-translator.js")' in worker
    assert "loadBergamot(moduleOptions)" in worker
    assert "wasmBinary" in worker


def test_worker_uses_the_supported_bergamot_wasm_api():
    worker = WORKER_PATH.read_text(encoding="utf-8")
    for api in (
        "BlockingService",
        "AlignedMemory",
        "AlignedMemoryList",
        "TranslationModel",
        "VectorString",
        "VectorResponseOptions",
        "getTranslatedText",
    ):
        assert api in worker


def test_worker_loads_direct_models_without_pivoting_or_network_access():
    worker = WORKER_PATH.read_text(encoding="utf-8")
    assert 'case "load-model"' in worker
    assert 'case "translate"' in worker
    assert "source + target" in worker
    assert "translateViaPivoting" not in worker
    assert "fetch(" not in worker
    assert "XMLHttpRequest" not in worker


def test_worker_releases_temporary_translation_vectors():
    worker = WORKER_PATH.read_text(encoding="utf-8")
    assert "responses.delete()" in worker
    assert "options.delete()" in worker
    assert "input.delete()" in worker
