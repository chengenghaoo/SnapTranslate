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



def test_generated_sample_ground_truth_matches_every_drawn_text(monkeypatch) -> None:
    from scripts import generate_ocr_realworld_samples as samples

    builders = [
        samples.draw_webpage,
        samples.draw_software_dialog,
        samples.draw_game_scene,
    ]

    for builder in builders:
        rendered: list[str] = []
        original_draw_label = samples.draw_label

        def recording_draw_label(draw, rendered_text, xy, text, *, font, fill):
            rendered.append(text)
            original_draw_label(draw, rendered_text, xy, text, font=font, fill=fill)

        monkeypatch.setattr(samples, "draw_label", recording_draw_label)
        case, _image = builder()
        assert case["expected"].splitlines() == rendered
        assert case["expected"] == "\\n".join(rendered)
        monkeypatch.setattr(samples, "draw_label", original_draw_label)


def test_sample_generator_routes_all_visible_text_through_draw_label() -> None:
    import ast
    from pathlib import Path

    source = Path("scripts/generate_ocr_realworld_samples.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    direct_draw_calls = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "draw"
        and node.func.attr == "text"
    ]
    assert len(direct_draw_calls) == 1
