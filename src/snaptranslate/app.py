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
from snaptranslate.ui.branding import StartupLogo, create_app_icon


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

        # Mirror the real main-window sidebar: brand, tagline, navigation and badge.
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(204)
        sidebar.setStyleSheet("background:#ffffff;border-right:1px solid #e7ebf2;")
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 24, 18, 18)
        side.setSpacing(8)

        brand_row = QFrame()
        brand_row.setFixedHeight(38)
        brand_row.setStyleSheet("background:transparent;")
        brand_layout = QHBoxLayout(brand_row)
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(9)
        brand_mark = QFrame()
        brand_mark.setFixedSize(34, 28)
        brand_mark.setStyleSheet("background:#dce8ff;border-radius:8px;")
        brand_layout.addWidget(brand_mark)
        brand_text = QFrame()
        brand_text.setFixedSize(112, 25)
        brand_text.setStyleSheet("background:#e9edf4;border-radius:6px;")
        brand_layout.addWidget(brand_text)
        brand_layout.addStretch()
        side.addWidget(brand_row)

        tagline = QFrame()
        tagline.setFixedSize(118, 12)
        tagline.setStyleSheet("background:#edf0f5;border-radius:5px;")
        side.addWidget(tagline)
        side.addSpacing(28)

        for _ in range(4):
            item = QFrame()
            item.setFixedHeight(42)
            item.setStyleSheet("background:#f0f2f6;border-radius:9px;")
            side.addWidget(item)
        side.addStretch()
        local_badge = QFrame()
        local_badge.setFixedHeight(36)
        local_badge.setStyleSheet("background:#eaf7f0;border-radius:8px;")
        side.addWidget(local_badge)
        root.addWidget(sidebar)

        # Match the screenshot-translation page's real margins and vertical rhythm.
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 26, 30, 22)
        content_layout.setSpacing(16)

        title = QFrame()
        title.setFixedSize(150, 34)
        title.setStyleSheet("background:#e9edf4;border-radius:7px;")
        content_layout.addWidget(title)

        subtitle = QFrame()
        subtitle.setFixedSize(340, 14)
        subtitle.setStyleSheet("background:#edf0f5;border-radius:6px;")
        content_layout.addWidget(subtitle)

        toolbar = QFrame()
        toolbar.setFixedHeight(42)
        toolbar.setStyleSheet("background:transparent;")
        toolbar_layout = QHBoxLayout(toolbar)
        toolbar_layout.setContentsMargins(0, 0, 0, 0)
        toolbar_layout.setSpacing(10)
        action = QFrame()
        action.setFixedSize(190, 40)
        action.setStyleSheet("background:#dce8ff;border-radius:8px;")
        toolbar_layout.addWidget(action)
        toolbar_layout.addStretch()
        for width in (68, 112, 18, 68, 112):
            control = QFrame()
            control.setFixedSize(width, 36)
            control.setStyleSheet("background:#ffffff;border:1px solid #e7ebf2;border-radius:7px;")
            toolbar_layout.addWidget(control)
        content_layout.addWidget(toolbar)

        panels = QHBoxLayout()
        panels.setSpacing(14)
        for _ in range(2):
            panel = QFrame()
            panel.setStyleSheet("background:#ffffff;border:1px solid #e7ebf2;border-radius:12px;")
            panel_layout = QVBoxLayout(panel)
            panel_layout.setContentsMargins(16, 14, 16, 14)
            panel_layout.setSpacing(10)
            panel_title = QFrame()
            panel_title.setFixedSize(86, 14)
            panel_title.setStyleSheet("background:#e9edf4;border-radius:5px;")
            panel_layout.addWidget(panel_title)
            panel_subtitle = QFrame()
            panel_subtitle.setFixedSize(130, 11)
            panel_subtitle.setStyleSheet("background:#edf0f5;border-radius:5px;")
            panel_layout.addWidget(panel_subtitle)
            editor = QFrame()
            editor.setStyleSheet("background:#fbfcfe;border:1px solid #e6eaf0;border-radius:8px;")
            panel_layout.addWidget(editor, 1)
            actions = QFrame()
            actions.setFixedHeight(28)
            actions.setStyleSheet("background:transparent;")
            panel_layout.addWidget(actions)
            panels.addWidget(panel, 1)
        content_layout.addLayout(panels, 1)

        footer = QFrame()
        footer.setFixedHeight(32)
        footer.setStyleSheet("background:transparent;")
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
        self._brand_effect.setOpacity(1.0)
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
    app.setStyle("Fusion")
    app.setApplicationName("SnapTranslate")
    app.setOrganizationName("SnapTranslate")
    app_icon = create_app_icon()
    app.setWindowIcon(app_icon)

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
        window.raise_()
        window.activateWindow()

        # Keep the skeleton underneath until the real window has fully faded in.
        fade = QPropertyAnimation(window, b"windowOpacity", window)
        fade.setDuration(900)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.InOutCubic)
        window._startup_fade_animation = fade
        fade.finished.connect(splash.close)
        fade.start()

    # 250ms white -> 520ms logo fade-in -> 760ms skeleton crossfade -> app.
    QTimer.singleShot(1100, splash.reveal_skeleton)
    QTimer.singleShot(2200, reveal_main_window)
    return app.exec()
