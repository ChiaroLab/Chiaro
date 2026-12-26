"""Transient confirmation message shown at the bottom centre of its parent."""

from typing import Final

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QWidget

from photoai.ui.theme import qcolor
from photoai.ui.widgets.labels import make_icon_label

DEFAULT_DURATION_MS: Final = 2600
_BOTTOM_MARGIN: Final = 20


class Toast(QFrame):
    """Pill with a check icon and one line of text that hides itself after a delay."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("toast")

        self._text = QLabel()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 16, 10)
        layout.setSpacing(9)
        layout.addWidget(make_icon_label("check", qcolor("accent"), 16, 2.2))
        layout.addWidget(self._text)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 128))
        self.setGraphicsEffect(shadow)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

        # Keep the toast centred when the window is resized while it is visible.
        parent.installEventFilter(self)
        self.hide()

    def show_message(self, text: str, duration_ms: int = DEFAULT_DURATION_MS) -> None:
        """Show ``text`` and hide again after ``duration_ms``."""
        self._text.setText(text)
        self.adjustSize()
        self._reposition()
        self.show()
        self.raise_()
        self._timer.start(duration_ms)

    def text(self) -> str:
        """Message currently (or most recently) shown."""
        return self._text.text()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802 — Qt override
        if watched is self.parent() and event.type() == QEvent.Type.Resize:
            self._reposition()
        return False

    def _reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        x = (parent.width() - self.width()) // 2
        y = parent.height() - self.height() - _BOTTOM_MARGIN
        self.move(x, y)
