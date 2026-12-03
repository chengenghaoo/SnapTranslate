from scripts.ocr_validation import calculate_cer, edit_distance, normalize_text


def test_edit_distance_counts_insertions_deletions_and_substitutions() -> None:
    assert edit_distance("kitten", "sitting") == 3


def test_cer_ignores_cjk_whitespace() -> None:
    result = calculate_cer("你好 世界", "你 好世界", remove_whitespace=True)
    assert result == {"errors": 0, "characters": 4, "cer": 0.0}


def test_english_cer_collapses_whitespace_and_casefolds() -> None:
    result = calculate_cer("Hello   World", "hello world", remove_whitespace=False)
    assert result == {"errors": 0, "characters": 11, "cer": 0.0}


def test_normalization_preserves_punctuation() -> None:
    assert normalize_text("你好，世界！", remove_whitespace=True) == "你好，世界！"
