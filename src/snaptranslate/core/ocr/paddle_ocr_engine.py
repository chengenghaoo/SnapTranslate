"PaddleOCR 3.x adapter using the PaddlePaddle CPU inference backend."

from __future__ import annotations

from dataclasses import dataclass
import logging
from pathlib import Path
from time import perf_counter
from typing import Any, Callable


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


logger = logging.getLogger(__name__)


class PaddleOCREngine:
    """Lazy-loaded PaddleOCR 3.x engine backed by PaddlePaddle on CPU.

    The first prediction downloads the configured pretrained models unless they
    are already present in PaddleX's model cache. Subsequent inference can run
    without network access when the models are cached locally.
    """

    def __init__(self) -> None:
        self._pipeline: Any | None = None

    def _load(self, progress_callback: Callable[[str], None] | None = None) -> Any:
        if self._pipeline is not None:
            return self._pipeline

        started = perf_counter()
        if progress_callback is not None:
            progress_callback("正在初始化 OCR 模型（首次加载可能需要一些时间）…")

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

        try:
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
        except Exception as exc:
            # PaddleOCR swallows the PaddleX failure and reports a generic
            # "dependency error", so surface the real cause instead.
            raise RuntimeError(f"OCR 模型初始化失败：{exc.__cause__ or exc}") from exc
        elapsed = perf_counter() - started
        logger.info("PaddleOCR pipeline initialization completed in %.3f seconds", elapsed)
        if progress_callback is not None:
            progress_callback(f"OCR 模型已就绪（初始化 {elapsed:.1f} 秒），正在识别文字…")
        return self._pipeline

    def initialize(self, progress_callback: Callable[[str], None] | None = None) -> None:
        """Load OCR models without running inference; safe to call repeatedly."""
        self._load(progress_callback)

    def recognize(
        self,
        image_path: str | Path,
        progress_callback: Callable[[str], None] | None = None,
    ) -> list[OCRTextRegion]:
        """Recognize text in an image file and return text, polygons, and scores."""
        path = Path(image_path).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"OCR image does not exist: {path}")

        total_started = perf_counter()
        pipeline = self._load(progress_callback)

        predict_started = perf_counter()
        if progress_callback is not None:
            progress_callback("正在检测并识别截图文字…")
        predictions = pipeline.predict(str(path))
        predict_elapsed = perf_counter() - predict_started
        logger.info("PaddleOCR image prediction completed in %.3f seconds", predict_elapsed)
        if progress_callback is not None:
            progress_callback("OCR 推理完成，正在整理识别结果…")

        parse_started = perf_counter()
        regions: list[OCRTextRegion] = []
        prediction_count = 0
        logger.info(
            "PaddleOCR result parsing started: container_type=%s",
            type(predictions).__name__,
        )
        prediction_iterator = iter(predictions)
        while True:
            logger.info("PaddleOCR waiting for prediction result %d", prediction_count + 1)
            try:
                prediction = next(prediction_iterator)
            except StopIteration:
                break
            prediction_count += 1
            item_started = perf_counter()
            logger.info(
                "PaddleOCR parsing prediction %d: type=%s",
                prediction_count,
                type(prediction).__name__,
            )
            parsed = parse_paddle_result(prediction)
            regions.extend(parsed)
            logger.info(
                "PaddleOCR prediction %d parsed in %.3fs: regions=%d",
                prediction_count,
                perf_counter() - item_started,
                len(parsed),
            )
        parse_elapsed = perf_counter() - parse_started
        total_elapsed = perf_counter() - total_started
        logger.info(
            "PaddleOCR timing: inference=%.3fs, parse=%.3fs, total=%.3fs, regions=%d",
            predict_elapsed,
            parse_elapsed,
            total_elapsed,
            len(regions),
        )
        return regions
