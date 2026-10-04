"""Application entry point for Photo AI Editor."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from photoai.ui.main_window import MainWindow


def main() -> None:
    """Launch the Photo AI Editor desktop application."""
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    raise SystemExit(app.exec())
