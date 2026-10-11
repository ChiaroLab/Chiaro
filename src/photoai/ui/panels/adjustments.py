"""Scrollable adjustments panel auto-generated from the op registry."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QLabel,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from photoai.core.ops import BUILTIN_OP_NAMES, ensure_ops_registered
from photoai.core.recipe import Param
from photoai.core.registry import get


def _ticks_for(param: Param, value: float) -> int:
    return int(round((value - param.min) / param.step))


def _value_for(param: Param, ticks: int) -> float:
    return float(param.min + ticks * param.step)


class _ResetSlider(QSlider):
    """Horizontal slider that resets to a default tick value on double-click."""

    def __init__(self, default_ticks: int, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._default_ticks = default_ticks

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt
        self.setValue(self._default_ticks)
        super().mouseDoubleClickEvent(event)


class AdjustmentsPanel(QWidget):
    """One labeled slider per registered param, grouped by op."""

    param_changed = Signal(str, str, float)  # op, name, value

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        ensure_ops_registered()

        self._sliders: dict[tuple[str, str], QSlider] = {}

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        for op_name in BUILTIN_OP_NAMES:
            registered = get(op_name)
            group = QGroupBox(op_name.replace("_", " ").title())
            form = QFormLayout(group)
            for param in registered.params:
                slider = self._make_slider(op_name, param)
                form.addRow(QLabel(param.label), slider)
                self._sliders[(op_name, param.name)] = slider
            layout.addWidget(group)

        layout.addStretch(1)
        scroll.setWidget(container)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

    def slider_for(self, op: str, name: str) -> QSlider:
        """Return the slider for ``op``/``name`` (for tests)."""
        try:
            return self._sliders[(op, name)]
        except KeyError as exc:
            msg = f"No slider for {op}.{name}"
            raise KeyError(msg) from exc

    def _make_slider(self, op_name: str, param: Param) -> QSlider:
        max_ticks = _ticks_for(param, param.max)
        default_ticks = _ticks_for(param, param.default)
        slider = _ResetSlider(default_ticks)
        slider.setMinimum(0)
        slider.setMaximum(max_ticks)
        slider.setValue(default_ticks)
        slider.setSingleStep(1)
        slider.setPageStep(max(1, max_ticks // 10))

        def on_value(ticks: int, op: str = op_name, p: Param = param) -> None:
            self.param_changed.emit(op, p.name, _value_for(p, ticks))

        slider.valueChanged.connect(on_value)
        return slider
