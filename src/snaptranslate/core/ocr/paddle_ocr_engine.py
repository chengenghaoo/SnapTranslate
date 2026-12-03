"PaddleOCR 3.x adapter using the PaddlePaddle CPU inference backend."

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
    raw_polygons = data.get("rec_polys")
    if raw_polygons is None:
        raw_polygons = data.get("dt_polys")
    polygons = _as_list(raw_polygons)

    regions: list[OCRTextRegion] = []
    for index, text in enumerate(texts):
        normalized_text = str(text).strip()
        if not normalized_text:
            continue

        raw_polygon = polygons[index] if index < len(polygons) else []
        points: list[tuple[int, int]] = []
        for point in _as_list(raw_polygon):
            coordinates = _as_list(point)
            if len(coordinates) >= 2:
                points.append(
                    (int(round(float(coordinates[0]))), int(round(float(coordinates[1]))))
                )

        raw_score = scores[index] if index < len(scores) else 0.0
        try:
            confidence = max(0.0, min(1.0, float(raw_score)))
        except (TypeError, ValueError):
            confidence = 0.0

        regions.append(
            OCRTextRegion(
                text=normalized_text,
                polygon=tuple(points),
                confidence=confidence,
            )
        )
    return regions


class PaddleOCREngine:
    """Lazy-loaded PaddleOCR 3.x engine backed by PaddlePaddle on CPU.

    The first prediction downloads the configured pretrained models unless they
    are already present in PaddleX's model cache. Subsequent inference can run
    without network access when the models are cached locally.
    """

    def __init__(self) -> None:
        self._pipeline: Any | None = None

    def _load(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline

        try:
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise RuntimeError(
                'PaddleOCR is not installed. Install OCR with: py -m pip install -e ".[ocr]".'
            ) from exc

        try:
            import paddle  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                'PaddlePaddle CPU is not installed. Install OCR dependencies with: '
                'py -m pip install -e ".[ocr]".'
            ) from exc

        self._pipeline = PaddleOCR(
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
            device="cpu",
            engine="paddle",
            cpu_threads=6,
            text_detection_model_name="PP-OCRv5_mobile_det",
            text_recognition_model_name="PP-OCRv5_mobile_rec",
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
