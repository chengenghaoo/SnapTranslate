"""Application bootstrap and process-level configuration."""

from __future__ import annotations

import sys

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from snaptranslate.ui.main_window import MainWindow


class StartupLogo(QWidget):
    """Animated blue ribbon mark used on the startup screen."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(88, 72)
        self._phase = 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(32)
        self._timer.timeout.connect(self._advance)
        self._timer.start()

    def _advance(self) -> None:
        self._phase = (self._phase + 0.025) % 1.0
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate((self._phase - 0.5) * 7.0)
        for index, offset in enumerate((-12, 0, 12)):
            path = QPainterPath()
            path.moveTo(-29, offset + 15)
            path.cubicTo(-11, offset - 27, 11, offset + 27, 29, offset - 15)
            pen = QPen(QColor("#326bd1" if index != 1 else "#78a5f4"), 6)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawPath(path)


class StartupSplash(QWidget):
    """Full-size skeleton-style startup screen."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint,
        )
        self.setFixedSize(1180, 760)
        self.setStyleSheet("""
            QWidget#startupRoot { background: #f5f7fb; }
            QFrame#startupSidebar { background: #ffffff; border-right: 1px solid #e7ebf2; }
            QFrame.skeleton { background: #e9edf4; border: 0; border-radius: 8px; }
            QFrame.skeletonPanel { background: #ffffff; border: 1px solid #e7ebf2; border-radius: 12px; }
            QLabel#startupBrand { color: #17243a; font-size: 25pt; font-weight: 700; }
        """)
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("startupSidebar")
        sidebar.setFixedWidth(204)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 28, 18, 22)
        side.setSpacing(18)
        side_brand = QFrame()
        side_brand.setFixedHeight(34)
        side_brand.setProperty("class", "skeleton")
        side_brand.setStyleSheet("background:#e9edf4;border-radius:7px;")
        side.addWidget(side_brand)
        for width in (142, 126, 136, 118):
            bar = QFrame()
            bar.setFixedSize(width, 38)
            bar.setStyleSheet("background:#f0f2f6;border-radius:8px;")
            side.addWidget(bar)
        side.addStretch()
        badge = QFrame()
        badge.setFixedHeight(34)
        badge.setStyleSheet("background:#edf5f0;border-radius:8px;")
        side.addWidget(badge)
        root.addWidget(sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 28, 30, 24)
        content_layout.setSpacing(18)
        heading = QFrame()
        heading.setFixedSize(230, 38)
        heading.setStyleSheet("background:#e9edf4;border-radius:7px;")
        content_layout.addWidget(heading)
        subheading = QFrame()
        subheading.setFixedSize(360, 16)
        subheading.setStyleSheet("background:#edf0f5;border-radius:6px;")
        content_layout.addWidget(subheading)
        toolbar = QFrame()
        toolbar.setFixedHeight(52)
        toolbar.setStyleSheet("background:#ffffff;border:1px solid #e7ebf2;border-radius:10px;")
        content_layout.addWidget(toolbar)
        panels = QHBoxLayout()
        panels.setSpacing(14)
        for _ in range(2):
            panel = QFrame()
            panel.setProperty("class", "skeletonPanel")
            panel.setStyleSheet("background:#ffffff;border:1px solid #e7ebf2;border-radius:12px;")
            panels.addWidget(panel, 1)
        content_layout.addLayout(panels, 1)
        footer = QFrame()
        footer.setFixedHeight(24)
        footer.setStyleSheet("background:#edf0f5;border-radius:6px;")
        content_layout.addWidget(footer)
        root.addWidget(content, 1)

        # Brand is deliberately kept as a single horizontal lockup to prevent overlap.
        brand_lockup = QWidget(self)
        brand_lockup.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lockup = QHBoxLayout(brand_lockup)
        lockup.setContentsMargins(0, 0, 0, 0)
        lockup.setSpacing(18)
        lockup.addWidget(StartupLogo())
        brand = QLabel("SnapTranslate")
        brand.setObjectName("startupBrand")
        lockup.addWidget(brand)
        brand_lockup.adjustSize()
        brand_lockup.move(
            (self.width() - brand_lockup.width()) // 2,
            (self.height() - brand_lockup.height()) // 2,
        )


def main() -> int:
    """Show the startup shell briefly while local engines initialize."""
    app = QApplication(sys.argv)
    app.setApplicationName("SnapTranslate")
    app.setOrganizationName("SnapTranslate")

    splash = StartupSplash()
    screen = app.primaryScreen()
    if screen is not None:
        splash.move(screen.availableGeometry().center() - splash.rect().center())
    splash.show()
    app.processEvents()

    # Build the real window after the splash has painted, then preload in background.
    window = MainWindow(auto_startup=False)
    window.begin_startup()

    def reveal_main_window() -> None:
        splash.close()
        window.setWindowOpacity(0.0)
        window.show()
        fade = QPropertyAnimation(window, b"windowOpacity", window)
        fade.setDuration(520)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        window._startup_fade_animation = fade
        fade.start()

    # About 0.5s longer than the previous brand animation.
    QTimer.singleShot(1850, reveal_main_window)
    return app.exec()
