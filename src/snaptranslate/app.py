"""Application bootstrap and process-level configuration."""

from __future__ import annotations

import sys

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer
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


class StartupSplash(QWidget):
    """White startup canvas that reveals a skeleton before the real window."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint,
        )
        self.setFixedSize(1180, 760)
        self.setStyleSheet("background: #ffffff;")

        # Keep the base canvas pure white; only this child is faded in.
        skeleton = QWidget(self)
        skeleton.setGeometry(self.rect())
        skeleton.setStyleSheet("background: #f5f7fb;")
        self._skeleton_effect = QGraphicsOpacityEffect(skeleton)
        self._skeleton_effect.setOpacity(0.0)
        skeleton.setGraphicsEffect(self._skeleton_effect)
        self._skeleton_animation: QPropertyAnimation | None = None

        root = QHBoxLayout(skeleton)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        sidebar = QFrame()
        sidebar.setFixedWidth(204)
        sidebar.setStyleSheet(
            "background:#ffffff;border-right:1px solid #e7ebf2;"
        )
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

    def reveal_skeleton(self) -> None:
        self._skeleton_animation = QPropertyAnimation(
            self._skeleton_effect, b"opacity", self
        )
        self._skeleton_animation.setDuration(700)
        self._skeleton_animation.setStartValue(0.0)
        self._skeleton_animation.setEndValue(1.0)
        self._skeleton_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._skeleton_animation.start()


def main() -> int:
    """Reveal white, skeleton, then the live application while models preload."""
    app = QApplication(sys.argv)
    app.setApplicationName("SnapTranslate")
    app.setOrganizationName("SnapTranslate")

    splash = StartupSplash()
    screen = app.primaryScreen()
    if screen is not None:
        splash.move(screen.availableGeometry().center() - splash.rect().center())
    splash.show()
    app.processEvents()

    # Construct the main window only after the white startup canvas is visible.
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

    # 350ms pure white -> 700ms skeleton fade -> short hold -> live UI fade.
    QTimer.singleShot(350, splash.reveal_skeleton)
    QTimer.singleShot(1550, reveal_main_window)
    return app.exec()
