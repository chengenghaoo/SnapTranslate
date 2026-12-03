"""Main application window and first-pass navigation."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class MainWindow(QMainWindow):
    """Minimal desktop shell used to validate the Phase 1 environment."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SnapTranslate")
        self.resize(960, 640)
        self.setMinimumSize(720, 480)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._make_page(
            "截图翻译",
            "截图识别与离线翻译将在后续开发阶段接入。",
        ))
        self.pages.addWidget(self._make_page(
            "文本翻译",
            "文本输入、语言选择和翻译结果将在后续开发阶段接入。",
        ))
        self.pages.addWidget(self._make_page(
            "历史记录",
            "本地翻译历史将在数据库阶段接入。",
        ))
        self.pages.addWidget(self._make_page(
            "设置",
            "语言、快捷键和模型设置将在后续开发阶段接入。",
        ))

        self.setCentralWidget(self.pages)
        self.statusBar().showMessage("SnapTranslate · 离线桌面应用开发中")

    @staticmethod
    def _make_page(title: str, description: str) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(40, 36, 40, 36)
        layout.setSpacing(12)

        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        heading.setStyleSheet("font-size: 24px; font-weight: 600;")

        detail = QLabel(description)
        detail.setObjectName("pageDescription")
        detail.setWordWrap(True)
        detail.setStyleSheet("font-size: 14px; color: #777;")

        layout.addWidget(heading)
        layout.addWidget(detail)
        layout.addStretch()
        return page
