from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_ctranslate2_smoke_targets_opus_mt_zh_en_and_cpu_int8() -> None:
    script = (ROOT / "scripts" / "ctranslate2_opus_smoke.py").read_text(encoding="utf-8")

    assert 'MODEL_ID = "Helsinki-NLP/opus-mt-zh-en"' in script
    assert '"device=cpu"' not in script  # Runtime receives device as a keyword argument.
    assert 'device="cpu"' in script
    assert 'compute_type="int8"' in script
    assert '"--quantization", "int8"' in script
    assert '"--local-files-only"' in script


def test_ctranslate2_optional_extras_are_separate_from_base_install() -> None:
    project = (ROOT / "pyproject.toml").read_text(encoding="utf-8")

    assert 'translation-ctranslate2 = [' in project
    assert '"ctranslate2==4.9.1"' in project
    assert 'translation-convert = [' in project
    assert '"torch>=2.7,<3"' in project
    base_dependencies = project.split("[project.optional-dependencies]", 1)[0]
    assert "ctranslate2" not in base_dependencies
    assert "torch" not in base_dependencies
