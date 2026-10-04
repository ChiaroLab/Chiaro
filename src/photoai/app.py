"""Application entry point for Photo AI Editor."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication, QMainWindow, QWidget


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Photo AI Editor")
        self.resize(1280, 800)
        self.setCentralWidget(QWidget())


def main() -> None:
    """Launch the Photo AI Editor desktop application."""
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    raise SystemExit(app.exec())
