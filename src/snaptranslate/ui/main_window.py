"""Main application window and first-pass navigation."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QHBoxLayout,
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
        page_definitions = [
            ("截图翻译", "截图识别与离线翻译将在后续开发阶段接入。"),
            ("文本翻译", "文本输入、语言选择和翻译结果将在后续开发阶段接入。"),
            ("历史记录", "本地翻译历史将在数据库阶段接入。"),
            ("设置", "语言、快捷键和模型设置将在后续开发阶段接入。"),
        ]

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(190)
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(16, 24, 16, 16)
        sidebar_layout.setSpacing(8)

        brand = QLabel("SnapTranslate")
        brand.setStyleSheet("font-size: 19px; font-weight: 700; padding: 8px 4px 20px;")
        sidebar_layout.addWidget(brand)

        for index, (title, description) in enumerate(page_definitions):
            self.pages.addWidget(self._make_page(title, description))
            button = QPushButton(title)
            button.setCursor(__import__("PySide6.QtCore", fromlist=["Qt"]).Qt.CursorShape.PointingHandCursor)
            button.setCheckable(True)
            button.clicked.connect(lambda checked=False, page=index: self.pages.setCurrentIndex(page))
            button.setStyleSheet(
                "QPushButton { text-align: left; padding: 11px 12px; border: 0; "
                "border-radius: 6px; }"
                "QPushButton:checked { background: #e8eefc; color: #2457b2; "
                "font-weight: 600; }"
            )
            sidebar_layout.addWidget(button)
            if index == 0:
                button.setChecked(True)
            self._nav_buttons = getattr(self, "_nav_buttons", [])
            self._nav_buttons.append(button)
            button.clicked.connect(
                lambda checked=False, selected=index: self._select_navigation(selected)
            )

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

    def _select_navigation(self, index: int) -> None:
        self.pages.setCurrentIndex(index)
        for button_index, button in enumerate(self._nav_buttons):
            button.setChecked(button_index == index)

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
