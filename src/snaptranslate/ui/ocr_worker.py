"""Background OCR worker."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from snaptranslate.core.ocr.paddle_ocr_engine import PaddleOCREngine


class OCRWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)

    def __init__(self, image_path: Path, engine: PaddleOCREngine) -> None:
        super().__init__()
        self.image_path = image_path
        self.engine = engine

    @Slot()
    def run(self) -> None:
        try:
            regions = self.engine.recognize(self.image_path)
            self.finished.emit("\n".join(region.text for region in regions))
        except Exception as exc:  # surface runtime/model errors in the UI
            self.failed.emit(str(exc))
