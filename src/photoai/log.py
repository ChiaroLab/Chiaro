"""Simple logging helpers."""

import logging

from photoai.config import LogLevelName

_LEVEL_BY_NAME: dict[LogLevelName, int] = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}


def get_logger(name: str) -> logging.Logger:
    """Return a named logger (prefer ``__name__``)."""
    return logging.getLogger(name)


def setup_logging(level: int | LogLevelName = logging.INFO) -> None:
    """Configure root logging once for the app."""
    root = logging.getLogger()
    if root.handlers:
        return
    resolved = _LEVEL_BY_NAME[level] if isinstance(level, str) else level
    logging.basicConfig(
        level=resolved,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%H:%M:%S",
    )
