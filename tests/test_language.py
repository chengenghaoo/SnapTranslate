from __future__ import annotations

import pytest

from snaptranslate.core.translation.language import detect_source_language


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("これは日本語です", "ja"),
        ("这是中文", "zh"),
        ("Hello world", "en"),
    ],
)
def test_detect_source_language_for_supported_scripts(text: str, expected: str) -> None:
    assert detect_source_language(text) == expected


def test_detect_source_language_rejects_unrecognized_text() -> None:
    with pytest.raises(RuntimeError, match="无法自动判断"):
        detect_source_language("12345")
