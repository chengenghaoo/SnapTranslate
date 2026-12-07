"""Application bootstrap and process-level configuration."""

from __future__ import annotations

import sys

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QGraphicsOpacityEffect,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from snaptranslate.ui.main_window import MainWindow


class StartupLogo(QWidget):
    """Minimal animated blue ribbon mark for the startup screen."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(76, 64)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._advance)
        self._timer.start()

    def _advance(self) -> None:
        self._phase = (self._phase + 0.035) % 1.0
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate((self._phase - 0.5) * 5.0)
        paths = []
        for offset in (-10, 0, 10):
            path = QPainterPath()
            path.moveTo(-25, offset + 13)
            path.cubicTo(-8, offset - 25, 8, offset + 25, 25, offset - 13)
            paths.append(path)
        for index, path in enumerate(paths):
            pen = QPen(QColor("#326bd1" if index != 1 else "#6b9cf0"), 5.5)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(path)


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

        logo = StartupLogo()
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

        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(1)
        layout.addWidget(logo, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(brand)
        layout.addWidget(subtitle)
        layout.addStretch(1)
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
    """Show the shell quickly while local engines continue initializing."""
    app = QApplication(sys.argv)
    app.setApplicationName("SnapTranslate")
    app.setOrganizationName("SnapTranslate")

    splash = StartupSplash()
    splash.show()
    screen = app.primaryScreen()
    if screen is not None:
        splash.move(screen.availableGeometry().center() - splash.rect().center())
    app.processEvents()

    # Construct the heavier main window only after the splash is already visible.
    window = MainWindow(auto_startup=False)
    window.startup_progress.connect(splash.set_status)
    window.begin_startup()

    def reveal_main_window() -> None:
        splash.close()
        window.show()
        effect = QGraphicsOpacityEffect(window)
        window.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", window)
        animation.setDuration(520)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        window._startup_fade_animation = animation
        animation.start()

    # Briefly show the centered brand before fading in the main shell.
    QTimer.singleShot(850, reveal_main_window)
    return app.exec()
