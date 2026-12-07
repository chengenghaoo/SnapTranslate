"""Transparent virtual-desktop overlay used to select a screenshot region."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget


class ScreenshotOverlay(QWidget):
    """Drag a rectangle across the virtual desktop; Escape cancels."""

    region_selected = Signal(int, int, int, int)
    cancelled = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setGeometry(self._virtual_geometry())
        self._origin: QPoint | None = None
        self._current: QPoint | None = None

    @staticmethod
    def _virtual_geometry() -> QRect:
        geometry = QRect()
        for screen in QGuiApplication.screens():
            geometry = geometry.united(screen.geometry())
        return geometry

    def _draw_instruction(self, painter: QPainter) -> None:
        if self._origin is not None:
            return
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen is None:
            return
        screen_rect = screen.geometry()
        local_center_x = screen_rect.center().x() - self.geometry().left()
        local_top = screen_rect.top() - self.geometry().top() + 18
        text = "拖拽框选要翻译的区域"
        font = QFont("Segoe UI", 9)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(text)
        key_font = QFont("Cascadia Mono", 8)
        key_width = QFont("Cascadia Mono", 8)
        key_metrics = painter.fontMetrics()
        key_metrics = metrics
        key_label_width = 22
        gap = 14
        total_width = text_width + gap + key_label_width + 34
        bar = QRect(
            local_center_x - total_width // 2,
            local_top,
            total_width,
            34,
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1B1F24"))
        painter.drawRoundedRect(bar, 7, 7)
        painter.setPen(QColor("#E6E8EB"))
        text_y = bar.top() + (bar.height() + metrics.ascent() - metrics.descent()) // 2
        painter.drawText(bar.left() + 12, text_y, text)
        key_rect = QRect(bar.left() + 12 + text_width + gap, bar.top() + 6, key_label_width, 22)
        painter.setPen(QPen(QColor("#6C737D"), 1))
        painter.setBrush(QColor("#2E343C"))
        painter.drawRoundedRect(key_rect, 4, 4)
        painter.setPen(QColor("#FFFFFF"))
        painter.setFont(key_font)
        painter.drawText(key_rect, Qt.AlignmentFlag.AlignCenter, "Esc")
        painter.setFont(font)
        painter.setPen(QColor("#8E959F"))
        painter.drawText(key_rect.right() + 8, text_y, "取消")

    def _draw_selection(self, painter: QPainter) -> None:
        if self._origin is None or self._current is None:
            return
        rect = QRect(self._origin, self._current).normalized()
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear)
        painter.fillRect(rect, Qt.GlobalColor.transparent)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#FFFFFF"), 1))
        painter.drawRect(rect.adjusted(0, 0, -1, -1))
        painter.setPen(QPen(QColor("#F26A2E"), 2))
        painter.drawRect(rect.adjusted(2, 2, -2, -2))

        painter.setPen(QPen(QColor("#C2410C"), 1))
        painter.setBrush(QColor("#FFFFFF"))
        for point in (
            rect.topLeft(),
            rect.topRight(),
            rect.bottomLeft(),
            rect.bottomRight(),
        ):
            painter.drawRect(QRect(point.x() - 3, point.y() - 3, 6, 6))

        size_text = f"{rect.width()} × {rect.height()}"
        badge_font = QFont("Cascadia Mono", 8)
        painter.setFont(badge_font)
        metrics = painter.fontMetrics()
        badge_width = metrics.horizontalAdvance(size_text) + 16
        badge_height = 22
        badge_x = rect.left()
        badge_y = rect.top() - badge_height - 8
        if badge_y < 4:
            badge_y = rect.top() + 8
        badge = QRect(badge_x, badge_y, badge_width, badge_height)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1B1F24"))
        painter.drawRoundedRect(badge, 4, 4)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(
            badge.adjusted(8, 0, -8, 0),
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            size_text,
        )

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(20, 22, 26, 115))
        self._draw_instruction(painter)
        self._draw_selection(painter)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._current = self._origin
            self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._origin is not None:
            self._current = event.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton or self._origin is None:
            return
        end = event.position().toPoint()
        rect = QRect(self._origin, end).normalized()
        if rect.width() < 2 or rect.height() < 2:
            self.cancelled.emit()
        else:
            global_top_left = self.mapToGlobal(rect.topLeft())
            self.region_selected.emit(
                global_top_left.x(), global_top_left.y(), rect.width(), rect.height()
            )
        self.close()

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            self.close()
        else:
            super().keyPressEvent(event)
