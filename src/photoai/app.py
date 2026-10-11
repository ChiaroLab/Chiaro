"""Application entry point for Photo AI Editor."""

import faulthandler
import sys

from PySide6.QtWidgets import QApplication

from photoai.config import load_config
from photoai.log import get_logger, setup_logging
from photoai.ui.main_window import MainWindow

logger = get_logger(__name__)


def main() -> None:
    """Launch the Photo AI Editor desktop application."""
    faulthandler.enable()
    cfg = load_config()
    setup_logging(cfg.logging.level)
    logger.info("Starting Photo AI Editor (log level=%s)", cfg.logging.level)
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    raise SystemExit(app.exec())
