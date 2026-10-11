"""Factories for the themed button variants defined in ``assets/theme.qss``."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QAbstractButton, QPushButton, QToolButton

NOT_AVAILABLE_TOOLTIP = "Not available yet"


def make_button(
    text: str,
    variant: str,
    *,
    height: int = 32,
    icon: QIcon | None = None,
    icon_size: int = 16,
) -> QPushButton:
    """Return a text button styled as ``variant`` (primary, outline, ghost, link, disclosure)."""
    button = QPushButton(text)
    button.setProperty("variant", variant)
    button.setFixedHeight(height)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    # Tab-only focus keeps the focus ring for keyboard users, like :focus-visible.
    button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    if icon is not None:
        button.setIcon(icon)
        button.setIconSize(QSize(icon_size, icon_size))
    return button


def make_icon_button(
    icon: QIcon, tooltip: str, *, size: int = 32, icon_size: int = 18
) -> QToolButton:
    """Return a square icon-only button with an accessible name."""
    button = QToolButton()
    button.setProperty("variant", "icon")
    button.setIcon(icon)
    button.setIconSize(QSize(icon_size, icon_size))
    button.setFixedSize(size, size)
    button.setToolTip(tooltip)
    button.setAccessibleName(tooltip)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
    return button


def bind_action(button: QAbstractButton, action: QAction) -> None:
    """Make ``button`` trigger ``action`` and follow its enabled state."""
    button.setEnabled(action.isEnabled())
    button.clicked.connect(action.trigger)
    action.enabledChanged.connect(button.setEnabled)


def mark_unavailable(button: QAbstractButton) -> None:
    """Disable a control whose feature has no backend yet, and say so."""
    button.setEnabled(False)
    button.setToolTip(NOT_AVAILABLE_TOOLTIP)
