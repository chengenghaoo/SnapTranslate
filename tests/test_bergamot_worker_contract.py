from pathlib import Path


def test_worker_uses_pinned_bergamot_translation_model_signature():
    worker = (
        Path(__file__).resolve().parents[1]
        / "vendor"
        / "bergamot"
        / "translation-worker.js"
    ).read_text(encoding="utf-8")

    expected_constructor = """new engine.TranslationModel(
    source,
    target,
    config,
    memories.model,
    memories.lex,
    vocabularies,
    null
  )"""
    assert expected_constructor in worker
    assert "buildModel(\n          String(message.source)," in worker
    assert "String(message.target)," in worker
