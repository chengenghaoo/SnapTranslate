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
        self.setFixedSize(400, 176)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        frame = QFrame(self)
        frame.setObjectName("splashCard")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(18)

        logo = StartupLogo()
        brand = QLabel("SnapTranslate")
        brand.setObjectName("splashBrand")
        brand.setObjectName("splashBrand")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addStretch(1)
        layout.addWidget(logo, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(brand)
        layout.addStretch(1)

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
        """)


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
        effect = QGraphicsOpacityEffect(window)
        effect.setOpacity(0.0)
        window.setGraphicsEffect(effect)
        window.show()
        animation = QPropertyAnimation(effect, b"opacity", window)
        animation.setDuration(520)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        window._startup_fade_animation = animation
        animation.start()

    # Briefly show the centered brand before fading in the main shell.
    QTimer.singleShot(1350, reveal_main_window)
    return app.exec()
