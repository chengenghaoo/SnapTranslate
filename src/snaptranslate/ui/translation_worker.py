"""Background workers for offline screenshot and text translation."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWidgets import QLabel, QPlainTextEdit

from snaptranslate.core.ocr.paddle_ocr_engine import PaddleOCREngine
from snaptranslate.core.translation.argos_engine import ArgosTranslationEngine


class ScreenshotTranslationWorker(QObject):
    ocr_finished = Signal(str)
    translation_finished = Signal(str)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(
        self,
        image_path: Path,
        ocr_engine: PaddleOCREngine,
        translation_engine: ArgosTranslationEngine,
        source: str,
        target: str,
    ) -> None:
        super().__init__()
        self.image_path = image_path
        self.ocr_engine = ocr_engine
        self.translation_engine = translation_engine
        self.source = source
        self.target = target

    @Slot()
    def run(self) -> None:
        try:
            self.progress.emit("正在识别截图文字…")
            regions = self.ocr_engine.recognize(self.image_path)
            original = "\\n".join(region.text for region in regions)
            self.ocr_finished.emit(original)
            if not original.strip():
                self.translation_finished.emit("")
                return
            self.progress.emit("文字识别完成，正在本地翻译…")
            translated = self.translation_engine.translate(
                original, self.source, self.target
            )
            self.translation_finished.emit(translated)
        except Exception as exc:
            self.failed.emit(str(exc))


class TextTranslationWorker(QObject):
    finished = Signal(str)
    failed = Signal(str)

    def __init__(
        self,
        text: str,
        engine: ArgosTranslationEngine,
        source: str,
        target: str,
        output: QPlainTextEdit,
        status: QLabel,
    ) -> None:
        super().__init__()
        self.text = text
        self.engine = engine
        self.source = source
        self.target = target
        self.output = output
        self.status = status

    @Slot()
    def run(self) -> None:
        try:
            self.finished.emit(self.engine.translate(self.text, self.source, self.target))
        except Exception as exc:
            self.failed.emit(str(exc))
