"""Application bootstrap and process-level configuration."""

from __future__ import annotations

import sys

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from snaptranslate.ui.main_window import MainWindow


class StartupLogo(QWidget):
    """Animated ribbon mark for the SnapTranslate startup lockup."""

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
    """White canvas, animated brand lockup, then a full-window skeleton."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint,
        )
        self.setFixedSize(1180, 760)
        self.setStyleSheet("background: #ffffff;")

        skeleton = QWidget(self)
        skeleton.setGeometry(self.rect())
        skeleton.setStyleSheet("background: #f5f7fb;")
        self._skeleton_effect = QGraphicsOpacityEffect(skeleton)
        self._skeleton_effect.setOpacity(0.0)
        skeleton.setGraphicsEffect(self._skeleton_effect)
        self._skeleton_animation: QPropertyAnimation | None = None
        self._brand_animations: list[QPropertyAnimation] = []

        root = QHBoxLayout(skeleton)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setFixedWidth(204)
        sidebar.setStyleSheet("background:#ffffff;border-right:1px solid #e7ebf2;")
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 28, 18, 22)
        side.setSpacing(18)

        brand_placeholder = QFrame()
        brand_placeholder.setFixedSize(142, 34)
        brand_placeholder.setStyleSheet("background:#e9edf4;border-radius:7px;")
        side.addWidget(brand_placeholder)
        for width in (142, 126, 136, 118):
            item = QFrame()
            item.setFixedSize(width, 38)
            item.setStyleSheet("background:#f0f2f6;border-radius:8px;")
            side.addWidget(item)
        side.addStretch()
        local_badge = QFrame()
        local_badge.setFixedHeight(34)
        local_badge.setStyleSheet("background:#edf5f0;border-radius:8px;")
        side.addWidget(local_badge)
        root.addWidget(sidebar)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 28, 30, 24)
        content_layout.setSpacing(18)

        title = QFrame()
        title.setFixedSize(230, 38)
        title.setStyleSheet("background:#e9edf4;border-radius:7px;")
        content_layout.addWidget(title)

        subtitle = QFrame()
        subtitle.setFixedSize(360, 16)
        subtitle.setStyleSheet("background:#edf0f5;border-radius:6px;")
        content_layout.addWidget(subtitle)

        toolbar = QFrame()
        toolbar.setFixedHeight(52)
        toolbar.setStyleSheet(
            "background:#ffffff;border:1px solid #e7ebf2;border-radius:10px;"
        )
        content_layout.addWidget(toolbar)

        panels = QHBoxLayout()
        panels.setSpacing(14)
        for _ in range(2):
            panel = QFrame()
            panel.setStyleSheet(
                "background:#ffffff;border:1px solid #e7ebf2;border-radius:12px;"
            )
            panels.addWidget(panel, 1)
        content_layout.addLayout(panels, 1)

        footer = QFrame()
        footer.setFixedHeight(24)
        footer.setStyleSheet("background:#edf0f5;border-radius:6px;")
        content_layout.addWidget(footer)
        root.addWidget(content, 1)

        # A separate centered brand layer sits above the white canvas.
        self.brand_lockup = QWidget(self)
        self.brand_lockup.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lockup = QHBoxLayout(self.brand_lockup)
        lockup.setContentsMargins(0, 0, 0, 0)
        lockup.setSpacing(18)
        lockup.addWidget(StartupLogo())
        brand = QLabel("SnapTranslate")
        brand.setStyleSheet(
            "color:#17243a;font-size:25pt;font-weight:700;background:transparent;"
        )
        lockup.addWidget(brand)
        self.brand_lockup.adjustSize()
        self.brand_lockup.move(
            (self.width() - self.brand_lockup.width()) // 2,
            (self.height() - self.brand_lockup.height()) // 2,
        )
        self._brand_effect = QGraphicsOpacityEffect(self.brand_lockup)
        self._brand_effect.setOpacity(0.0)
        self.brand_lockup.setGraphicsEffect(self._brand_effect)

    def _animate_opacity(
        self, effect: QGraphicsOpacityEffect, start: float, end: float, duration: int
    ) -> QPropertyAnimation:
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(duration)
        animation.setStartValue(start)
        animation.setEndValue(end)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.start()
        return animation

    def reveal_brand(self) -> None:
        self._brand_animations.append(
            self._animate_opacity(self._brand_effect, 0.0, 1.0, 520)
        )

    def reveal_skeleton(self) -> None:
        # Crossfade the centered logo/wordmark into the full-window skeleton.
        skeleton_fade = self._animate_opacity(
            self._skeleton_effect, 0.0, 1.0, 760
        )
        brand_fade = self._animate_opacity(
            self._brand_effect, 1.0, 0.0, 420
        )
        self._skeleton_animation = skeleton_fade
        self._brand_animations.append(brand_fade)


def main() -> int:
    """Reveal white, brand, skeleton, then the live app while models preload."""
    app = QApplication(sys.argv)
    app.setApplicationName("SnapTranslate")
    app.setOrganizationName("SnapTranslate")

    splash = StartupSplash()
    screen = app.primaryScreen()
    if screen is not None:
        splash.move(screen.availableGeometry().center() - splash.rect().center())
    splash.show()
    app.processEvents()

    # Build the main window after the white canvas has been painted.
    window = MainWindow(auto_startup=False)
    window.begin_startup()

    def reveal_main_window() -> None:
        window.move(splash.pos())
        window.setWindowOpacity(0.0)
        window.show()
        splash.hide()

        fade = QPropertyAnimation(window, b"windowOpacity", window)
        fade.setDuration(650)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        window._startup_fade_animation = fade
        fade.start()
        fade.finished.connect(splash.close)

    # 250ms white -> 520ms logo fade-in -> 760ms skeleton crossfade -> app.
    QTimer.singleShot(250, splash.reveal_brand)
    QTimer.singleShot(1250, splash.reveal_skeleton)
    QTimer.singleShot(2350, reveal_main_window)
    return app.exec()
