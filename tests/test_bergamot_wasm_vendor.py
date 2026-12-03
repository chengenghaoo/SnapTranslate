from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_vendored_bergamot_glue_is_pinned_to_firefox_v060():
    glue = (ROOT / "vendor/bergamot/bergamot-translator.js").read_text(
        encoding="utf-8"
    )
    assert 'BERGAMOT_VERSION_FULL = "v0.6.0+eea6e5a8"' in glue
    assert "Mozilla Public License" in glue


def test_vendored_bergamot_mpl_license_is_present():
    license_text = (ROOT / "vendor/bergamot/MPL-2.0.txt").read_text(
        encoding="utf-8"
    )
    assert license_text.startswith("Mozilla Public License Version 2.0")
