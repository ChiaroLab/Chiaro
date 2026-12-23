"""Application entry point for Chiaro."""

import faulthandler
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from photoai.config import ConfigError, get_config, load_config
from photoai.log import get_logger, setup_logging
from photoai.ui.main_window import MainWindow
from photoai.ui.theme import app_icon, apply_theme

logger = get_logger(__name__)


def main() -> None:
    """Launch the Chiaro desktop application."""
    faulthandler.enable()
    config_error = _load_config_error()
    log_level = get_config().logging.level
    setup_logging(log_level)
    logger.info("Starting Chiaro (log level=%s)", log_level)
    app = QApplication(sys.argv)
    apply_theme(app)
    app.setWindowIcon(app_icon())
    window = MainWindow()
    window.show()
    if config_error is not None:
        logger.error("Using default settings: %s", config_error)
        QMessageBox.warning(
            window,
            "Settings",
            "Chiaro is using its default settings, because yours could not be read.\n\n"
            f"{config_error}",
        )
    raise SystemExit(app.exec())


def _load_config_error() -> ConfigError | None:
    """Load the settings; return the problem when the defaults stay in use instead."""
    try:
        load_config()
    except ConfigError as exc:
        return exc
    return None
