"""Checkable mark used for checklist steps (round) and checkboxes (rounded square)."""

from typing import Final

from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QWidget

from photoai.ui.icons import icon_pixmap
from photoai.ui.theme import qcolor

_OUTLINE_WIDTH: Final = 1.5
_RING_WIDTH: Final = 2.0
_CHECK_SCALE: Final = 0.58
_CHECK_STROKE: Final = 2.4
_NUMBER_PX: Final = 12
_DISABLED_OPACITY: Final = 0.45


class CheckToggle(QAbstractButton):
    """Accent fill with a tick when checked; an outline, optionally numbered, when not."""

    def __init__(
        self,
        size: int,
        corner_radius: float,
        number: int | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._size = size
        self._corner_radius = corner_radius
        self._number = number
        self._display_only = False
        self.setCheckable(True)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def set_display_only(self) -> None:
        """Show state without reacting to the mouse or keyboard."""
        self._display_only = True
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.unsetCursor()

    def hitButton(self, pos: QPoint) -> bool:  # noqa: N802 — Qt override
        return not self._display_only and super().hitButton(pos)

    def sizeHint(self) -> QSize:  # noqa: N802 — Qt override
        return QSize(self._size, self._size)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.isEnabled():
            painter.setOpacity(_DISABLED_OPACITY)

        # Inset by half the widest pen so strokes are not clipped at the edge.
        inset = _RING_WIDTH / 2
        rect = QRectF(self.rect()).adjusted(inset, inset, -inset, -inset)
        radius = max(0.0, self._corner_radius - inset)

        if self.isChecked():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(qcolor("accent"))
            painter.drawRoundedRect(rect, radius, radius)
            check_size = round(self._size * _CHECK_SCALE)
            offset = (self._size - check_size) // 2
            painter.drawPixmap(
                offset,
                offset,
                icon_pixmap("check", qcolor("onAccent"), check_size, _CHECK_STROKE),
            )
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(qcolor("line2"), _OUTLINE_WIDTH))
            painter.drawRoundedRect(rect, radius, radius)
            if self._number is not None:
                font = painter.font()
                font.setPixelSize(_NUMBER_PX)
                font.setBold(True)
                painter.setFont(font)
                painter.setPen(qcolor("text2"))
                painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, str(self._number))

        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(qcolor("ring"), _RING_WIDTH))
            painter.drawRoundedRect(rect, radius, radius)
