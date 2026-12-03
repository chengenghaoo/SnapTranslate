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


class ModelManagementWorker(QObject):
    """Refresh the optional model catalog or install one selected direction."""

    progress = Signal(str)
    catalog_ready = Signal(object)
    failed = Signal(str)

    def __init__(self, action: str, source: str = "", target: str = "") -> None:
        super().__init__()
        self.action = action
        self.source = source
        self.target = target

    @Slot()
    def run(self) -> None:
        from snaptranslate.core.translation.argos_package_manager import (
            ArgosPackageManager,
            SUPPORTED_DIRECTIONS,
        )

        manager = ArgosPackageManager()
        try:
            self.progress.emit("正在连接模型目录…")
            manager.refresh_catalog()
            if self.action == "install":
                self.progress.emit("正在准备下载所选语言模型…")
                manager.install_direction(
                    self.source,
                    self.target,
                    on_status=self.progress.emit,
                )
            installed = manager.installed_directions()
            available = manager.available_directions()
            rows = []
            for direction in SUPPORTED_DIRECTIONS:
                pair = (direction.source, direction.target)
                status = (
                    "已安装" if pair in installed
                    else "可下载" if pair in available
                    else "暂不可用"
                )
                rows.append((direction.source, direction.target, direction.label, status))
            self.catalog_ready.emit(rows)
            self.progress.emit("模型列表已更新")
        except Exception as exc:
            self.failed.emit(str(exc))
