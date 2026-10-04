"""Application entry point for Photo AI Editor."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from photoai.log import get_logger, setup_logging
from photoai.ui.main_window import MainWindow

logger = get_logger(__name__)


def main() -> None:
    """Launch the Photo AI Editor desktop application."""
    setup_logging()
    logger.info("Starting Photo AI Editor")
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    raise SystemExit(app.exec())
