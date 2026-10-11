"""Application entry point for Chiaro."""

import faulthandler
import sys

from PySide6.QtWidgets import QApplication

from photoai.config import load_config
from photoai.log import get_logger, setup_logging
from photoai.ui.main_window import MainWindow
from photoai.ui.theme import app_icon, apply_theme

logger = get_logger(__name__)


def main() -> None:
    """Launch the Chiaro desktop application."""
    faulthandler.enable()
    cfg = load_config()
    setup_logging(cfg.logging.level)
    logger.info("Starting Chiaro (log level=%s)", cfg.logging.level)
    app = QApplication(sys.argv)
    apply_theme(app)
    app.setWindowIcon(app_icon())
    window = MainWindow()
    window.show()
    raise SystemExit(app.exec())
