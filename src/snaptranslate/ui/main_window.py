"""Main application window and screenshot-to-OCR workflow."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, QSettings, Qt
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QStackedWidget, QTextEdit, QVBoxLayout, QWidget,
)

from snaptranslate.core.capture.screen_capture import capture_region
from snaptranslate.core.ocr.paddle_ocr_engine import PaddleOCREngine
from snaptranslate.ui.global_hotkey import GlobalHotkey
from snaptranslate.ui.ocr_worker import OCRWorker
from snaptranslate.ui.screenshot_overlay import ScreenshotOverlay


class MainWindow(QMainWindow):
    """SnapTranslate desktop shell with screenshot OCR and configurable hotkey."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SnapTranslate")
        self.resize(960, 640)
        self.setMinimumSize(720, 480)

        self.settings = QSettings("SnapTranslate", "SnapTranslate")
        self.ocr_engine = PaddleOCREngine()
        self._overlay: ScreenshotOverlay | None = None
        self._hotkey: GlobalHotkey | None = None
        self._ocr_thread: QThread | None = None
        self._ocr_worker: OCRWorker | None = None
        self._temporary_image: Path | None = None

        self.pages = QStackedWidget()
        self._nav_buttons: list[QPushButton] = []
        self.pages.addWidget(self._build_capture_page())
        self.pages.addWidget(self._make_placeholder("文本翻译", "文本翻译将在后续阶段接入。"))
        self.pages.addWidget(self._make_placeholder("历史记录", "本地翻译历史将在后续阶段接入。"))
        self.pages.addWidget(self._build_settings_page())

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(190)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(16, 24, 16, 16)
        sidebar_layout.setSpacing(8)
        brand = QLabel("SnapTranslate")
        brand.setStyleSheet("font-size: 19px; font-weight: 700; padding: 8px 4px 20px;")
        sidebar_layout.addWidget(brand)

        for index, title in enumerate(("截图翻译", "文本翻译", "历史记录", "设置")):
            button = QPushButton(title)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, selected=index: self._select_navigation(selected))
            button.setStyleSheet(
                "QPushButton { text-align: left; padding: 11px 12px; border: 0; border-radius: 6px; }"
                "QPushButton:checked { background: #e8eefc; color: #2457b2; font-weight: 600; }"
            )
            sidebar_layout.addWidget(button)
            self._nav_buttons.append(button)
        self._nav_buttons[0].setChecked(True)
        sidebar_layout.addStretch()

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.addWidget(self.pages)
        central = QWidget()
        root_layout = QHBoxLayout(central)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        root_layout.addWidget(sidebar)
        root_layout.addWidget(content, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage("SnapTranslate · 离线桌面应用开发中")
        self._register_global_hotkey(self._saved_hotkey())

    def _build_capture_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 36, 40, 36)
        layout.setSpacing(14)
        heading = QLabel("截图识别")
        heading.setStyleSheet("font-size: 24px; font-weight: 600;")
        description = QLabel("框选屏幕区域，使用本地 PaddleOCR 识别文字。")
        description.setStyleSheet("color: #777;")
        self.capture_button = QPushButton("开始截图识别")
        self.capture_button.setMinimumHeight(42)
        self.capture_button.clicked.connect(self.start_screenshot)
        self.ocr_output = QTextEdit()
        self.ocr_output.setPlaceholderText("识别结果会显示在这里……")
        self.ocr_output.setAcceptRichText(False)
        copy_button = QPushButton("复制识别结果")
        copy_button.clicked.connect(lambda: self._copy_result())
        layout.addWidget(heading)
        layout.addWidget(description)
        layout.addWidget(self.capture_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(self.ocr_output, 1)
        layout.addWidget(copy_button, 0, Qt.AlignmentFlag.AlignRight)
        return page

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 36, 40, 36)
        layout.setSpacing(14)
        heading = QLabel("设置")
        heading.setStyleSheet("font-size: 24px; font-weight: 600;")
        label = QLabel("全局截图快捷键")
        hint = QLabel("应用在后台运行时也可触发截图。默认 Ctrl+Shift+S。")
        hint.setStyleSheet("color: #777;")
        self.hotkey_input = QLineEdit(self._saved_hotkey())
        self.hotkey_input.setPlaceholderText("例如 Ctrl+Shift+S")
        self.hotkey_input.setMaximumWidth(300)
        save_button = QPushButton("保存快捷键")
        save_button.clicked.connect(self.save_hotkey)
        layout.addWidget(heading)
        layout.addWidget(label)
        layout.addWidget(self.hotkey_input)
        layout.addWidget(hint)
        layout.addWidget(save_button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch()
        return page

    @staticmethod
    def _make_placeholder(title: str, description: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 36, 40, 36)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 24px; font-weight: 600;")
        detail = QLabel(description)
        detail.setWordWrap(True)
        detail.setStyleSheet("color: #777;")
        layout.addWidget(heading)
        layout.addWidget(detail)
        layout.addStretch()
        return page

    def _saved_hotkey(self) -> str:
        return str(self.settings.value("shortcuts/screenshot", "Ctrl+Shift+S"))

    def _register_global_hotkey(self, shortcut: str) -> None:
        try:
            hotkey = GlobalHotkey(shortcut)
            hotkey.activated.connect(self.start_screenshot)
            self._hotkey = hotkey
            self.statusBar().showMessage(f"全局截图快捷键：{shortcut}")
        except (RuntimeError, ValueError, OSError) as exc:
            self._hotkey = None
            self.statusBar().showMessage(f"全局快捷键不可用：{exc}", 10000)

    def save_hotkey(self) -> None:
        shortcut = self.hotkey_input.text().strip()
        old_hotkey = self._hotkey
        try:
            candidate = GlobalHotkey(shortcut)
        except (RuntimeError, ValueError, OSError) as exc:
            QMessageBox.warning(self, "快捷键设置失败", str(exc))
            return
        candidate.activated.connect(self.start_screenshot)
        self._hotkey = candidate
        self.settings.setValue("shortcuts/screenshot", shortcut)
        self.settings.sync()
        if old_hotkey is not None:
            old_hotkey.close()
        self.statusBar().showMessage(f"已保存全局截图快捷键：{shortcut}", 5000)

    def start_screenshot(self) -> None:
        if self._overlay is not None:
            return
        if self._ocr_thread is not None and self._ocr_thread.isRunning():
            self.statusBar().showMessage("请等待当前截图识别完成", 3000)
            return
        self.hide()
        self._overlay = ScreenshotOverlay()
        self._overlay.region_selected.connect(self._on_region_selected)
        self._overlay.cancelled.connect(self._on_capture_cancelled)
        self._overlay.show()
        self._overlay.activateWindow()
        self._overlay.setFocus()

    def _on_capture_cancelled(self) -> None:
        self._overlay = None
        self.show()
        self.raise_()
        self.activateWindow()
        self.statusBar().showMessage("已取消截图", 3000)

    def _on_region_selected(self, left: int, top: int, width: int, height: int) -> None:
        self._overlay = None
        self.show()
        self.raise_()
        self.activateWindow()
        try:
            self._temporary_image = capture_region(left, top, width, height)
        except Exception as exc:
            QMessageBox.critical(self, "截图失败", str(exc))
            return
        self._run_ocr(self._temporary_image)

    def _run_ocr(self, image_path: Path) -> None:
        if self._ocr_thread is not None and self._ocr_thread.isRunning():
            QMessageBox.information(self, "请稍候", "上一张截图仍在识别中。")
            return
        self.capture_button.setEnabled(False)
        self.ocr_output.setPlainText("正在识别……")
        thread = QThread(self)
        worker = OCRWorker(image_path, self.ocr_engine)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_ocr_finished)
        worker.failed.connect(self._on_ocr_failed)
        worker.finished.connect(thread.quit)
        worker.failed.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(self._on_ocr_thread_finished)
        thread.finished.connect(thread.deleteLater)
        self._ocr_thread = thread
        self._ocr_worker = worker
        thread.start()

    def _on_ocr_finished(self, text: str) -> None:
        self.ocr_output.setPlainText(text or "未识别到文字。")

    def _on_ocr_failed(self, message: str) -> None:
        self.ocr_output.setPlainText("")
        QMessageBox.critical(self, "OCR 识别失败", message)

    def _on_ocr_thread_finished(self) -> None:
        self.capture_button.setEnabled(True)
        if self._temporary_image is not None:
            self._temporary_image.unlink(missing_ok=True)
            self._temporary_image = None
        self._ocr_thread = None
        self._ocr_worker = None

    def _copy_result(self) -> None:
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.ocr_output.toPlainText())
        self.statusBar().showMessage("识别结果已复制", 2500)

    def _select_navigation(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for button_index, button in enumerate(self._nav_buttons):
            button.setChecked(button_index == index)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._hotkey is not None:
            self._hotkey.close()
        if self._ocr_thread is not None and self._ocr_thread.isRunning():
            self._ocr_thread.quit()
            self._ocr_thread.wait()
        super().closeEvent(event)
