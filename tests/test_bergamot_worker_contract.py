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



def test_model_smoke_cli_has_interrupt_and_hard_exit_handling():
    script = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "bergamot_model_smoke.py"
    ).read_text(encoding="utf-8")

    assert "signal.signal(signal.SIGINT, force_interrupt)" in script
    assert "os._exit(130)" in script
    assert "os._exit(exit_code)" in script



def test_model_smoke_cli_accepts_direction_and_custom_text():
    script = (
        Path(__file__).resolve().parents[1]
        / "scripts"
        / "bergamot_model_smoke.py"
    ).read_text(encoding="utf-8")

    assert 'parser.add_argument("--source", default=DEFAULT_SOURCE' in script
    assert 'parser.add_argument("--target", default=DEFAULT_TARGET' in script
    assert 'parser.add_argument(\n        "--text"' in script
    assert '("en", "zh"): "Hello, welcome to SnapTranslate.' in script
    assert "direction = (source, target)" in script
    assert "build_html(file_map, precision, source, target, sample_text)" in script
