from scripts.ocr_realworld_validation import calculate_cer, edit_distance, normalize_text


def test_edit_distance_handles_real_world_ocr_errors() -> None:
    assert edit_distance("SnapTranslate", "SnapTransIate") == 1


def test_cer_ignores_cjk_whitespace_by_default() -> None:
    assert calculate_cer("你好 世界", "你 好世界", remove_whitespace=True) == {
        "errors": 0, "characters": 4, "cer": 0.0
    }


def test_english_cer_normalizes_case_and_repeated_whitespace() -> None:
    assert calculate_cer("Hello   World", "hello world", remove_whitespace=False) == {
        "errors": 0, "characters": 11, "cer": 0.0
    }


def test_punctuation_is_not_removed() -> None:
    assert normalize_text("你好，世界！", remove_whitespace=True) == "你好，世界！"
