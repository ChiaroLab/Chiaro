"""Simple logging helpers."""

from __future__ import annotations

import logging


def get_logger(name: str) -> logging.Logger:
    """Return a named logger (prefer ``__name__``)."""
    return logging.getLogger(name)


def setup_logging(level: int = logging.INFO) -> None:
    """Configure root logging once for the app."""
    root = logging.getLogger()
    if root.handlers:
        return
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%H:%M:%S",
    )
