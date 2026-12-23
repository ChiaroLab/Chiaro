"""Empty-canvas prompt shown until a photo is opened."""

from collections.abc import Sequence
from typing import Final

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from photoai.ui.icons import icon_pixmap
from photoai.ui.theme import qcolor
from photoai.ui.widgets.labels import make_chip, make_label

_CARD_SIZE: Final = QSize(640, 427)  # the design's 3:2 card
_MIN_CARD_SIZE: Final = QSize(360, 300)
_CORNER_RADIUS: Final = 12
_BORDER_WIDTH: Final = 1.5
_OUTER_MARGIN: Final = 48


class _DropCard(QAbstractButton):
    """Dashed card with the prompt text; behaves as one large button."""

    def __init__(self, formats: Sequence[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setMinimumSize(_MIN_CARD_SIZE)
        self.setAccessibleName("Open a photo")

        tile = QLabel()
        tile.setProperty("role", "tile")
        tile.setFixedSize(60, 60)
        tile.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tile.setPixmap(icon_pixmap("image", qcolor("text2"), 28, 1.5))

        chips = QHBoxLayout()
        chips.setSpacing(6)
        chips.addStretch(1)
        for name in formats:
            chips.addWidget(make_chip(name, muted=True))
        chips.addStretch(1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(14)
        layout.addStretch(1)
        layout.addWidget(tile, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(6)
        layout.addWidget(
            make_label("Drop a photo here or click Open", "hero"), 0, Qt.AlignmentFlag.AlignHCenter
        )
        layout.addWidget(
            make_label(
                "Adjust light, color and detail. Your photo never leaves this computer.", "lead"
            ),
            0,
            Qt.AlignmentFlag.AlignHCenter,
        )
        layout.addSpacing(8)
        layout.addLayout(chips)
        layout.addStretch(1)

    def sizeHint(self) -> QSize:  # noqa: N802 — Qt override
        return _CARD_SIZE

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        inset = _BORDER_WIDTH / 2
        rect = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        border = qcolor("ring") if self.hasFocus() else qcolor("line2")
        painter.setPen(QPen(border, _BORDER_WIDTH, Qt.PenStyle.DashLine))
        painter.setBrush(qcolor("hover") if self.underMouse() else Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, _CORNER_RADIUS, _CORNER_RADIUS)


class DropZone(QWidget):
    """Centred drop card; ``open_requested`` fires when the card is clicked."""

    open_requested = Signal()

    def __init__(self, formats: Sequence[str], parent: QWidget | None = None) -> None:
        """Build the prompt listing the supported ``formats`` as chips."""
        super().__init__(parent)
        self._card = _DropCard(formats)
        self._card.setMaximumSize(_CARD_SIZE)
        self._card.clicked.connect(self.open_requested)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(_OUTER_MARGIN, _OUTER_MARGIN, _OUTER_MARGIN, _OUTER_MARGIN)
        layout.addWidget(self._card, 0, Qt.AlignmentFlag.AlignCenter)

    @property
    def card(self) -> QAbstractButton:
        """The clickable card (for tests)."""
        return self._card
