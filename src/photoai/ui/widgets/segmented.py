"""Segmented control: a row of mutually exclusive toggle buttons."""

from collections.abc import Sequence

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QWidget,
)


class SegmentedControl(QFrame):
    """Pick one of several options; emits ``selected`` when the user clicks one."""

    selected = Signal(str)

    def __init__(
        self,
        options: Sequence[tuple[str, str]],
        *,
        flat: bool = False,
        equal_width: bool = False,
        button_height: int = 28,
        parent: QWidget | None = None,
    ) -> None:
        """Build one button per ``(key, label)`` option.

        ``flat`` drops the card background; ``equal_width`` stretches every
        button to the same width.
        """
        super().__init__(parent)
        self.setObjectName("segmented")
        self.setProperty("flat", flat)

        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[str, QPushButton] = {}

        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        for key, label in options:
            button = QPushButton(label)
            button.setCheckable(True)
            button.setFixedHeight(button_height)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self._group.addButton(button)
            self._buttons[key] = button
            layout.addWidget(button, 1 if equal_width else 0)

        self._group.buttonClicked.connect(self._on_clicked)

    def current(self) -> str | None:
        """Key of the checked option, or None when nothing is checked."""
        for key, button in self._buttons.items():
            if button.isChecked():
                return key
        return None

    def set_current(self, key: str | None) -> None:
        """Check option ``key`` without emitting ``selected``; None clears the selection."""
        if key is None:
            # An exclusive group refuses to uncheck its last checked button.
            self._group.setExclusive(False)
            for button in self._buttons.values():
                button.setChecked(False)
            self._group.setExclusive(True)
            return
        self.button(key).setChecked(True)

    def button(self, key: str) -> QPushButton:
        """Return the button for ``key``; raise KeyError if unknown."""
        return self._buttons[key]

    def _on_clicked(self, clicked: QAbstractButton) -> None:
        for key, button in self._buttons.items():
            if button is clicked:
                self.selected.emit(key)
                return
