"""Application bootstrap and process-level configuration."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from snaptranslate.ui.main_window import MainWindow


class StartupSplash(QWidget):
    """Small animated startup window shown while local engines initialize."""

    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
        self.setFixedSize(440, 230)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        frame = QFrame(self)
        frame.setObjectName("splashCard")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(30, 28, 30, 26)
        layout.setSpacing(12)

        brand = QLabel("SnapTranslate")
        brand.setObjectName("splashBrand")
        subtitle = QLabel("OFFLINE TRANSLATION")
        subtitle.setObjectName("splashSubtitle")
        self.status = QLabel("正在启动本地翻译环境")
        self.status.setObjectName("splashStatus")
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(7)
        self.detail = QLabel("首次启动需要加载本地模型，请稍候")
        self.detail.setObjectName("splashDetail")

        layout.addWidget(brand)
        layout.addWidget(subtitle)
        layout.addSpacing(12)
        layout.addWidget(self.status)
        layout.addWidget(self.progress)
        layout.addWidget(self.detail)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        self.setStyleSheet("""
            #splashCard {
                background: #ffffff;
                border: 1px solid #e6ebf2;
                border-radius: 16px;
            }
            #splashBrand {
                color: #17243a;
                font-size: 23pt;
                font-weight: 700;
            }
            #splashSubtitle {
                color: #8b96a8;
                font-size: 8pt;
                letter-spacing: 2px;
            }
            #splashStatus {
                color: #344054;
                font-size: 10pt;
                font-weight: 600;
            }
            QProgressBar {
                border: 0;
                border-radius: 3px;
                background: #eaf0f8;
            }
            QProgressBar::chunk {
                border-radius: 3px;
                background: #326bd1;
            }
            #splashDetail {
                color: #8993a3;
                font-size: 9pt;
            }
        """)
        self._dots = 0
        self._base_status = "正在启动本地翻译环境"
        self._animation = QTimer(self)
        self._animation.setInterval(360)
        self._animation.timeout.connect(self._animate)
        self._animation.start()

    def set_status(self, message: str) -> None:
        if message == "启动完成":
            self.status.setText(message)
            self._animation.stop()
            self.progress.setRange(0, 1)
            self.progress.setValue(1)
            return
        self._base_status = message
        self._dots = 0
        self.status.setText(message)

    def _animate(self) -> None:
        self._dots = (self._dots + 1) % 4
        self.status.setText(self._base_status + "." * self._dots)


def main() -> int:
    """Create the application and show an animated splash during initialization."""
    app = QApplication(sys.argv)
    app.setApplicationName("SnapTranslate")
    app.setOrganizationName("SnapTranslate")

    splash = StartupSplash()
    window = MainWindow(auto_startup=False)
    window.startup_progress.connect(splash.set_status)
    window.startup_finished.connect(splash.close)
    window.startup_finished.connect(window.show)
    splash.show()
    app.processEvents()
    window.begin_startup()

    return app.exec()
