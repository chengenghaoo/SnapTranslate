"""Background workers for offline screenshot and text translation."""

from __future__ import annotations

from pathlib import Path
import threading

from PySide6.QtCore import QObject, Signal, Slot
from PySide6.QtWidgets import QLabel, QPlainTextEdit

from snaptranslate.core.ocr.paddle_ocr_engine import PaddleOCREngine
from snaptranslate.core.translation.engine import TranslationEngine


class OCRPreloadWorker(QObject):
    ready = Signal()
    failed = Signal(str)
    progress = Signal(str)

    def __init__(self, engine: PaddleOCREngine) -> None:
        super().__init__()
        self.engine = engine

    @Slot()
    def run(self) -> None:
        try:
            self.engine.initialize(progress_callback=self.progress.emit)
            self.ready.emit()
        except Exception as exc:
            self.failed.emit(str(exc))


class TranslationPreloadWorker(QObject):
    ready = Signal(str)
    failed = Signal(str)

    def __init__(self, engine) -> None:
        super().__init__()
        self.engine = engine

    @Slot()
    def run(self) -> None:
        try:
            self.ready.emit(self.engine.initialize())
        except Exception as exc:
            self.failed.emit(str(exc))


class ScreenshotTranslationWorker(QObject):
    ocr_finished = Signal(str)
    translation_finished = Signal(str)
    failed = Signal(str)
    progress = Signal(str)

    def __init__(
        self,
        image_path: Path,
        ocr_engine: PaddleOCREngine,
        translation_engine: TranslationEngine,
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
            self.progress.emit("正在准备 OCR…")
            regions = self.ocr_engine.recognize(
                self.image_path,
                progress_callback=self.progress.emit,
            )
            original = "\n".join(region.text for region in regions)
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
        engine: TranslationEngine,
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
    """Install, import, remove, and inspect catalogued model packages by model ID."""

    progress = Signal(str)
    catalog_ready = Signal(object)
    failed = Signal(str)

    def __init__(
        self,
        action: str,
        model_id: str = "",
        archive_path: Path | None = None,
        active_model_id: str = "",
    ) -> None:
        super().__init__()
        self.action = action
        self.model_id = model_id
        self.archive_path = archive_path
        self.active_model_id = active_model_id
        self.cancel_event = threading.Event()

    def cancel(self) -> None:
        """Request a safe stop; the installer preserves its resumable .part file."""
        self.cancel_event.set()

    @Slot()
    def run(self) -> None:
        from PySide6.QtCore import QStandardPaths

        from snaptranslate.core.translation.translation_model_manager import (
            TranslationModelManager,
        )

        try:
            app_data = Path(
                QStandardPaths.writableLocation(
                    QStandardPaths.StandardLocation.AppLocalDataLocation
                )
            )
            model_root = app_data / "models" / "translation"
            catalog_path = (
                Path(__file__).resolve().parents[3]
                / "models"
                / "translation_catalog.json"
            )
            manager = TranslationModelManager(model_root, catalog_path)
            specs = manager.list_models()
            selected = next(
                (spec for spec in specs if spec.model_id == self.model_id),
                None,
            )

            if self.action in ("install", "import", "remove"):
                if selected is None:
                    raise ValueError(f"模型目录中不存在：{self.model_id}")
                if self.action == "import":
                    if self.archive_path is None:
                        raise ValueError("未选择模型 ZIP 文件。")
                    self.progress.emit(f"正在验证并导入 {selected.label}…")
                    manager.import_archive(selected.model_id, self.archive_path)
                    self.progress.emit(f"{selected.label} 导入并验证成功。")
                elif self.action == "install":
                    def report_progress(downloaded: int, total: int) -> None:
                        if total > 0:
                            percent = min(100, int(downloaded * 100 / total))
                            self.progress.emit(
                                f"正在下载 {selected.label}：{percent}% "
                                f"({downloaded // (1024 * 1024)} / "
                                f"{total // (1024 * 1024)} MiB)"
                            )
                        else:
                            self.progress.emit(
                                f"正在下载 {selected.label}："
                                f"{downloaded // (1024 * 1024)} MiB"
                            )

                    self.progress.emit(f"正在准备安装 {selected.label}…")
                    manager.install(
                        selected.model_id,
                        progress_callback=report_progress,
                        cancel_token=self.cancel_event,
                    )
                    self.progress.emit(f"{selected.label} 安装并验证成功。")
                else:
                    self.progress.emit(f"正在卸载 {selected.label}…")
                    manager.remove(
                        selected.model_id,
                        active_model_id=self.active_model_id,
                    )
                    self.progress.emit(f"{selected.label} 已卸载。")

            installed_ids = set(manager.installed_models())
            rows = [
                (
                    spec.model_id,
                    spec.label,
                    (
                        "已安装" if spec.model_id in installed_ids
                        else "可下载" if spec.archive_url and spec.archive_sha256
                        else "待发布"
                    ),
                    spec.is_default,
                    spec.runtime,
                )
                for spec in specs
            ]
            self.catalog_ready.emit(rows)
        except Exception as exc:
            self.failed.emit(str(exc))
