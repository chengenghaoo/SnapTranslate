"""Shared SnapTranslate brand mark and native application icon."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget


def _draw_ribbon(painter: QPainter, width: int, height: int, phase: float = 0.0) -> None:
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.translate(width / 2, height / 2)
    painter.rotate((phase - 0.5) * 7.0)
    scale = min(width / 88.0, height / 72.0)
    painter.scale(scale, scale)
    for index, offset in enumerate((-12, 0, 12)):
        path = QPainterPath()
        path.moveTo(-29, offset + 15)
        path.cubicTo(-11, offset - 27, 11, offset + 27, 29, offset - 15)
        pen = QPen(QColor("#326bd1" if index != 1 else "#78a5f4"), 6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawPath(path)


class StartupLogo(QWidget):
    """Static approved blue ribbon mark shared by startup and the main interface."""

    def __init__(self, parent: QWidget | None = None, size: tuple[int, int] = (88, 72)) -> None:
        super().__init__(parent)
        self.setFixedSize(*size)

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        _draw_ribbon(painter, self.width(), self.height())


def create_app_icon() -> QIcon:
    """Create the native window/taskbar icon from the approved ribbon mark."""
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    _draw_ribbon(painter, 128, 128)
    painter.end()
    return QIcon(pixmap)
