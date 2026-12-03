from snaptranslate.core.ocr.paddle_ocr_engine import (
    PaddleOCREngine,
    parse_paddle_result,
)


def test_parse_paddle_result_extracts_text_polygon_and_confidence() -> None:
    payload = {
        "res": {
            "rec_texts": [" Hello ", "你好"],
            "rec_scores": [0.98, 0.875],
            "rec_polys": [
                [[1.2, 2.4], [30, 2], [30, 18], [1, 18]],
                [[4, 20], [44, 20], [44, 40], [4, 40]],
            ],
        }
    }

    regions = parse_paddle_result(payload)

    assert len(regions) == 2
    assert regions[0].text == "Hello"
    assert regions[0].polygon == ((1, 2), (30, 2), (30, 18), (1, 18))
    assert regions[0].confidence == 0.98
    assert regions[1].text == "你好"


def test_parse_paddle_result_accepts_result_object_json_property() -> None:
    class Result:
        json = {
            "res": {
                "rec_texts": ["日本語"],
                "rec_scores": [0.91],
                "dt_polys": [[[0, 0], [10, 0], [10, 10], [0, 10]]],
            }
        }

    regions = parse_paddle_result(Result())

    assert regions[0].text == "日本語"
    assert regions[0].confidence == 0.91


def test_parse_paddle_result_handles_empty_payload() -> None:
    assert parse_paddle_result({}) == []


def test_engine_rejects_invalid_cpu_thread_count() -> None:
    try:
        PaddleOCREngine(cpu_threads=0)
    except ValueError as exc:
        assert "cpu_threads" in str(exc)
    else:
        raise AssertionError("Expected ValueError")
