"""PaddleOCR 3.x adapter using ONNX Runtime for Python 3.14 on Windows."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True, slots=True)
class OCRTextRegion:
    """A recognized text line and its geometry."""

    text: str
    polygon: tuple[tuple[int, int], ...]
    confidence: float


def _as_list(value: Any) -> list[Any]:
    """Convert common array-like PaddleX values to ordinary Python lists."""
    if value is None:
        return []
    if hasattr(value, "tolist"):
        return value.tolist()
    if isinstance(value, (list, tuple)):
        return list(value)
    return []


def parse_paddle_result(result: Any) -> list[OCRTextRegion]:
    """Normalize one PaddleOCR 3.x prediction result."""
    payload = getattr(result, "json", result)
    if callable(payload):
        payload = payload()
    if not isinstance(payload, dict):
        return []

    data = payload.get("res", payload)
    if not isinstance(data, dict):
        return []

    texts = _as_list(data.get("rec_texts"))
    scores = _as_list(data.get("rec_scores"))
    polygons = _as_list(data.get("rec_polys") or data.get("dt_polys"))

    regions: list[OCRTextRegion] = []
    for index, text in enumerate(texts):
        normalized_text = str(text).strip()
        if not normalized_text:
            continue

        raw_polygon = polygons[index] if index < len(polygons) else []
        polygon = tuple(
            (int(round(float(point[0]))), int(round(float(point[1]))))
            for point in _as_list(raw_polygon)
            if isinstance(point, (list, tuple)) and len(point) >= 2
        )
        raw_score = scores[index] if index < len(scores) else 0.0
        try:
            confidence = max(0.0, min(1.0, float(raw_score)))
        except (TypeError, ValueError):
            confidence = 0.0

        regions.append(
            OCRTextRegion(
                text=normalized_text,
                polygon=polygon,
                confidence=confidence,
            )
        )
    return regions


class PaddleOCREngine:
    """Lazy-loaded PaddleOCR 3.x engine backed by ONNX Runtime on CPU.

    The first prediction downloads the configured pretrained models unless they
    are already present in PaddleX's model cache. Subsequent inference can run
    without network access when the models are cached locally.
    """

    def __init__(self, cpu_threads: int = 4) -> None:
        if cpu_threads < 1:
            raise ValueError("cpu_threads must be at least 1")
        self.cpu_threads = cpu_threads
        self._pipeline: Any | None = None

    def _load(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline

        try:
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise RuntimeError(
                "PaddleOCR is not installed. Install the OCR extra with "
                "'py -m pip install -e ".[dev,ocr]"'."
            ) from exc

        self._pipeline = PaddleOCR(
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            device="cpu",
            engine="onnxruntime",
        )
        return self._pipeline

    def recognize(self, image_path: str | Path) -> list[OCRTextRegion]:
        """Recognize text in an image file and return text, polygons, and scores."""
        path = Path(image_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"OCR image does not exist: {path}")

        pipeline = self._load()
        predictions = pipeline.predict(str(path))
        regions: list[OCRTextRegion] = []
        for prediction in predictions:
            regions.extend(parse_paddle_result(prediction))
        return regions
