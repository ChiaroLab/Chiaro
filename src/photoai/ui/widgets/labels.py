"""Factories for the themed label roles defined in ``assets/theme.qss``."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QLabel, QSizePolicy

from photoai.ui.icons import icon_pixmap

_SECTION_TRACKING_PERCENT = 108  # the design's 0.08em letter spacing


def make_label(text: str, role: str | None = None, *, wrap: bool = False) -> QLabel:
    """Return a label with an optional style ``role`` (heading, title, muted, small, faint)."""
    label = QLabel(text)
    if role is not None:
        label.setProperty("role", role)
    label.setWordWrap(wrap)
    return label


def make_section_label(text: str) -> QLabel:
    """Return an uppercase, letter-spaced section heading."""
    label = make_label(text.upper(), "section")
    # Style sheets support neither text-transform nor letter-spacing.
    font = label.font()
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, _SECTION_TRACKING_PERCENT)
    label.setFont(font)
    return label


def make_badge(text: str = "AI") -> QLabel:
    """Return the small accent-tinted badge that marks AI content."""
    label = make_label(text, "badge")
    label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return label


def make_chip(text: str, *, muted: bool = False) -> QLabel:
    """Return a rounded chip; ``muted`` uses the quieter drop-zone colours."""
    label = make_label(text, "chip")
    if muted:
        label.setProperty("tone", "muted")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
    return label


def make_icon_label(name: str, color: QColor, size: int = 18, stroke: float = 1.6) -> QLabel:
    """Return a fixed-size label showing icon ``name``."""
    label = QLabel()
    label.setPixmap(icon_pixmap(name, color, size, stroke))
    label.setFixedSize(size, size)
    return label
