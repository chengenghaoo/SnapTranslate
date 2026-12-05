from pathlib import Path

from snaptranslate.core.ocr.paddle_ocr_engine import PaddleOCREngine


def test_recognize_reports_pipeline_and_inference_progress(monkeypatch, tmp_path: Path) -> None:
    image_path = tmp_path / "sample.png"
    image_path.write_bytes(b"image")
    messages: list[str] = []

    class FakePipeline:
        def predict(self, path: str):
            assert path == str(image_path)
            return [{"res": {"rec_texts": ["hello"], "rec_scores": [0.9]}}]

    engine = PaddleOCREngine()
    monkeypatch.setattr(engine, "_load", lambda progress_callback=None: FakePipeline())

    regions = engine.recognize(image_path, progress_callback=messages.append)

    assert [region.text for region in regions] == ["hello"]
    assert "正在检测并识别截图文字…" in messages
    assert "OCR 推理完成，正在整理识别结果…" in messages
