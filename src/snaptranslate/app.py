"""Application bootstrap and process-level configuration."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from snaptranslate.ui.main_window import MainWindow


def main() -> int:
    """Create and run the SnapTranslate desktop application."""
    app = QApplication(sys.argv)
    app.setApplicationName("SnapTranslate")
    app.setOrganizationName("SnapTranslate")

    window = MainWindow()
    window.show()

    return app.exec()
