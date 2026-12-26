"""Themed slider: custom-painted track, fill, default notch and thumb, plus a labelled row."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QHBoxLayout, QSlider, QStyle, QVBoxLayout, QWidget

from photoai.core.recipe import Param
from photoai.ui.theme import qcolor
from photoai.ui.widgets.labels import make_label

_HEIGHT: Final = 20
_THUMB: Final = 18
_TRACK_HEIGHT: Final = 4
_NOTCH_WIDTH: Final = 2
_NOTCH_HEIGHT: Final = 12
_NOTCH_ALPHA: Final = 0.75
_DISABLED_OPACITY: Final = 0.45

# Unit shown after the value for params whose registry entry carries no unit.
_SUFFIXES: Final[dict[tuple[str, str], str]] = {
    ("exposure", "ev"): " EV",
    ("rotate", "angle"): "°",
}


@dataclass(frozen=True)
class ValueFormat:
    """How a slider value is written in its value pill."""

    decimals: int = 0
    signed: bool = False
    suffix: str = ""


def format_value(value: float, value_format: ValueFormat) -> str:
    """Format ``value`` for display, e.g. ``+0.5 EV`` or ``85%``."""
    # Adding 0.0 turns a rounded -0.0 into 0.0 so zero never shows a minus sign.
    rounded = round(value, value_format.decimals) + 0.0
    sign = "+" if value_format.signed and rounded > 0 else ""
    return f"{sign}{rounded:.{value_format.decimals}f}{value_format.suffix}"


def format_for_param(param: Param, op: str | None = None) -> ValueFormat:
    """Derive a display format from a param's range and step."""
    exponent = Decimal(str(param.step)).normalize().as_tuple().exponent
    decimals = max(0, -exponent) if isinstance(exponent, int) else 0
    suffix = _SUFFIXES.get((op, param.name), "") if op is not None else ""
    return ValueFormat(decimals=decimals, signed=param.min < 0, suffix=suffix)


def ticks_for(param: Param, value: float) -> int:
    """Convert a param value to the slider's integer tick position."""
    return int(round((value - param.min) / param.step))


def value_for(param: Param, ticks: int) -> float:
    """Convert a slider tick position back to a param value."""
    return float(param.min + ticks * param.step)


class ParamSlider(QSlider):
    """Horizontal slider painted like the design; double-click resets to the default."""

    def __init__(
        self,
        default_ticks: int,
        origin_ticks: int | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._default_ticks = default_ticks
        # Tick the fill grows from; None means the left edge (one-sided ranges).
        self._origin_ticks = origin_ticks
        self.setFixedHeight(_HEIGHT)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip("Double-click to reset")

    @property
    def default_ticks(self) -> int:
        """Tick position the slider resets to."""
        return self._default_ticks

    def is_default(self) -> bool:
        """Return True when the slider sits on its default."""
        return self.value() == self._default_ticks

    def reset(self) -> None:
        """Move the slider back to its default."""
        self.setValue(self._default_ticks)

    def _span(self) -> int:
        # The thumb centre travels between half a thumb from each edge.
        return max(1, self.width() - _THUMB)

    def _x_for(self, ticks: int) -> float:
        offset = QStyle.sliderPositionFromValue(self.minimum(), self.maximum(), ticks, self._span())
        return _THUMB / 2 + offset

    def _set_from_x(self, x: float) -> None:
        position = round(x - _THUMB / 2)
        self.setValue(
            QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), position, self._span())
        )

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        if not self.isEnabled():
            painter.setOpacity(_DISABLED_OPACITY)

        centre_y = self.height() / 2
        x_value = self._x_for(self.value())
        self._paint_track(painter, centre_y, x_value)
        # A notch at the minimum would only clutter the track's end.
        if self._default_ticks > self.minimum():
            self._paint_default_notch(painter, centre_y)
        self._paint_thumb(painter, QPointF(x_value, centre_y))

    def _paint_track(self, painter: QPainter, centre_y: float, x_value: float) -> None:
        track_top = centre_y - _TRACK_HEIGHT / 2
        radius = _TRACK_HEIGHT / 2
        painter.setBrush(qcolor("track"))
        painter.drawRoundedRect(QRectF(0, track_top, self.width(), _TRACK_HEIGHT), radius, radius)

        x_origin = 0.0 if self._origin_ticks is None else self._x_for(self._origin_ticks)
        painter.setBrush(qcolor("fill"))
        painter.drawRoundedRect(
            QRectF(min(x_origin, x_value), track_top, abs(x_value - x_origin), _TRACK_HEIGHT),
            radius,
            radius,
        )

    def _paint_default_notch(self, painter: QPainter, centre_y: float) -> None:
        notch = qcolor("text3")
        notch.setAlphaF(_NOTCH_ALPHA)
        painter.setBrush(notch)
        painter.drawRoundedRect(
            QRectF(
                self._x_for(self._default_ticks) - _NOTCH_WIDTH / 2,
                centre_y - _NOTCH_HEIGHT / 2,
                _NOTCH_WIDTH,
                _NOTCH_HEIGHT,
            ),
            1,
            1,
        )

    def _paint_thumb(self, painter: QPainter, centre: QPointF) -> None:
        focused = self.hasFocus()
        painter.setBrush(qcolor("ring") if focused else qcolor("thumbEdge"))
        painter.drawEllipse(centre, _HEIGHT / 2, _HEIGHT / 2)
        thumb_radius = _THUMB / 2 - (1 if focused else 0)
        painter.setBrush(qcolor("thumb"))
        painter.drawEllipse(centre, thumb_radius, thumb_radius)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return
        # Jump to the pointer, like an HTML range input, instead of page-stepping.
        self.setSliderDown(True)
        self._set_from_x(event.position().x())
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        if not self.isSliderDown():
            super().mouseMoveEvent(event)
            return
        self._set_from_x(event.position().x())
        event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        if event.button() != Qt.MouseButton.LeftButton:
            super().mouseReleaseEvent(event)
            return
        self.setSliderDown(False)
        event.accept()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        # Not forwarded to QSlider: its handler treats the second click as a
        # press, which would move the handle off the default again.
        self.reset()
        event.accept()


class LabeledSlider(QWidget):
    """A param slider with its label on the left and a value pill on the right."""

    value_changed = Signal(float)
    drag_started = Signal()
    drag_finished = Signal()

    def __init__(
        self,
        param: Param,
        value_format: ValueFormat,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._param = param
        self._value_format = value_format

        origin_ticks = ticks_for(param, 0.0) if param.min < 0 else None
        self._slider = ParamSlider(ticks_for(param, param.default), origin_ticks)
        self._slider.setMinimum(0)
        max_ticks = ticks_for(param, param.max)
        self._slider.setMaximum(max_ticks)
        self._slider.setSingleStep(1)
        self._slider.setPageStep(max(1, max_ticks // 10))
        self._slider.setAccessibleName(param.label)
        self._slider.setValue(self._slider.default_ticks)

        self._pill = make_label(format_value(param.default, value_format), "pill")
        self._pill.setAlignment(Qt.AlignmentFlag.AlignCenter)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.addWidget(make_label(param.label, "small"))
        header.addStretch(1)
        header.addWidget(self._pill)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addLayout(header)
        layout.addWidget(self._slider)

        self._slider.valueChanged.connect(self._on_ticks_changed)
        self._slider.sliderPressed.connect(self.drag_started)
        self._slider.sliderReleased.connect(self.drag_finished)

    @property
    def slider(self) -> ParamSlider:
        """The underlying slider (tick-based)."""
        return self._slider

    def value(self) -> float:
        """Current value in param units."""
        return value_for(self._param, self._slider.value())

    def set_value(self, value: float) -> None:
        """Move the slider to ``value`` (clamped to the param range)."""
        clamped = min(self._param.max, max(self._param.min, value))
        self._slider.setValue(ticks_for(self._param, clamped))

    def value_text(self) -> str:
        """Text currently shown in the value pill."""
        return self._pill.text()

    def _on_ticks_changed(self, ticks: int) -> None:
        value = value_for(self._param, ticks)
        self._pill.setText(format_value(value, self._value_format))
        self.value_changed.emit(value)
