import hashlib
import json
import re
from pathlib import Path

from scripts.fetch_bergamot_runtime import load_lock


ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "vendor/bergamot/engine.lock.json"


def test_vendored_bergamot_glue_is_pinned_to_firefox_v060():
    glue_path = ROOT / "vendor/bergamot/bergamot-translator.js"
    glue = glue_path.read_text(encoding="utf-8")
    assert 'BERGAMOT_VERSION_FULL = "v0.6.0+eea6e5a8"' in glue
    assert re.search(r"Mozilla Public\s+\*\s+License", glue)
    expected = load_lock()["glue"]["sha256"]
    assert hashlib.sha256(glue_path.read_bytes()).hexdigest() == expected


def test_vendored_bergamot_mpl_license_is_present():
    license_text = (ROOT / "vendor/bergamot/MPL-2.0.txt").read_text(
        encoding="utf-8"
    )
    assert license_text.startswith("Mozilla Public License Version 2.0")


def test_runtime_lock_pins_compatible_mozilla_wasm_and_model_majors():
    lock = load_lock()
    assert lock["wasmMajorVersion"] == 4
    assert lock["modelMajorVersion"] == 3
    assert lock["remoteSettingsCollection"] == "translations-wasm-v2"
    assert lock["attachment"]["filename"].endswith(".zst")
    assert len(lock["attachment"]["sha256"]) == 64
    assert len(lock["decompressed"]["sha256"]) == 64


def test_runtime_lock_matches_the_vendored_glue_metadata():
    lock = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    assert lock["glue"]["filename"] == "bergamot-translator.js"
    assert lock["glue"]["versionString"] == "v0.6.0+eea6e5a8"
    assert lock["glue"]["source"].endswith(
        "/48d55cf7ec80093903e2ef7f58b61a84a22ef716/"
        "toolkit/components/translations/bergamot-translator/bergamot-translator.js"
    )
