"""Adjust panel: histogram, grouped sliders generated from the op registry, crop presets."""

from typing import Final

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QFont, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from photoai.core.ops import beginner_catalog, ensure_ops_registered
from photoai.core.recipe import Recipe
from photoai.core.registry import get
from photoai.ui.crop_presets import CROP_PRESETS, DEFAULT_CROP_PRESET
from photoai.ui.icons import icon
from photoai.ui.panels.histogram import HistogramMode, HistogramWidget
from photoai.ui.theme import qcolor
from photoai.ui.widgets.buttons import make_button, make_icon_button
from photoai.ui.widgets.labels import make_icon_label, make_label, make_section_label
from photoai.ui.widgets.segmented import SegmentedControl
from photoai.ui.widgets.slider import LabeledSlider, ParamSlider, format_for_param

PANEL_WIDTH: Final = 300
RAIL_WIDTH: Final = 48
_HEADER_HEIGHT: Final = 46
_HISTOGRAM_MODE_LABELS: Final = {
    HistogramMode.RGB: "RGB",
    HistogramMode.LUMA: "Luma",
    HistogramMode.BOTH: "Both",
}
# Crop is driven by the aspect presets, not by its four raw params.
_CROP_OP: Final = "crop"


class _SliderGroup:
    """Sliders of one catalog group and the Reset link that restores them."""

    def __init__(self, reset_button: QPushButton) -> None:
        self._reset_button = reset_button
        self._sliders: list[ParamSlider] = []
        reset_button.clicked.connect(self.reset)
        self._refresh()

    def add(self, slider: ParamSlider) -> None:
        self._sliders.append(slider)
        slider.valueChanged.connect(self._refresh)

    def reset(self) -> None:
        for slider in self._sliders:
            slider.reset()

    def _refresh(self) -> None:
        changed = any(not slider.is_default() for slider in self._sliders)
        self._reset_button.setVisible(changed)


class AdjustmentsPanel(QFrame):
    """Manual adjustments: one labelled slider per registered param, grouped by purpose."""

    param_changed = Signal(str, str, float)  # op, name, value
    edit_started = Signal()  # a slider drag began
    edit_finished = Signal()  # the drag ended
    crop_preset_selected = Signal(str)  # key of CROP_PRESETS
    collapse_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        ensure_ops_registered()
        self.setObjectName("adjustPanel")
        self.setFixedWidth(PANEL_WIDTH)

        self._sliders: dict[tuple[str, str], ParamSlider] = {}
        self._rows: dict[tuple[str, str], LabeledSlider] = {}
        self._groups: dict[str, _SliderGroup] = {}
        self._showing_recipe = False
        self._histogram = HistogramWidget()
        self._crop = SegmentedControl(
            [(key, key) for key in CROP_PRESETS], equal_width=True, button_height=30
        )
        self._crop.set_current(DEFAULT_CROP_PRESET)
        self._crop.selected.connect(self.crop_preset_selected)

        self._body = self._build_body()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(self._body)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addWidget(scroll, 1)

    def slider_for(self, op: str, name: str) -> ParamSlider:
        """Return the slider for ``op``/``name`` (for tests)."""
        try:
            return self._sliders[(op, name)]
        except KeyError as exc:
            msg = f"No slider for {op}.{name}"
            raise KeyError(msg) from exc

    def group_titles(self) -> list[str]:
        """Group titles in display order."""
        return list(self._groups)

    def reset_group(self, title: str) -> None:
        """Reset every slider in group ``title`` to its default."""
        self._groups[title].reset()

    def show_recipe(self, recipe: Recipe) -> None:
        """Move the sliders to ``recipe`` without reporting the moves as user edits."""
        self._showing_recipe = True
        try:
            for step in recipe.steps:
                for name, value in step.params.items():
                    row = self._rows.get((step.op, name))
                    if row is not None:
                        row.set_value(value)
        finally:
            self._showing_recipe = False

    def show_crop_preset(self, key: str) -> None:
        """Select crop preset ``key`` without emitting ``crop_preset_selected``."""
        self._crop.set_current(key)

    def crop_preset(self) -> str:
        """Key of the selected crop preset."""
        return self._crop.current() or DEFAULT_CROP_PRESET

    def set_preview(self, pixmap: QPixmap | None) -> None:
        """Update the histogram from the rendered preview."""
        self._histogram.set_pixmap(pixmap)

    def set_controls_enabled(self, enabled: bool) -> None:
        """Enable the sliders and presets; they are inert until a photo is open."""
        self._body.setEnabled(enabled)

    def _build_header(self) -> QFrame:
        header = QFrame()
        header.setObjectName("panelHeader")
        header.setFixedHeight(_HEADER_HEIGHT)
        collapse = make_icon_button(
            icon("chevron_right", qcolor("text"), 17, 1.7), "Collapse panel", icon_size=17
        )
        collapse.clicked.connect(self.collapse_requested)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(16, 0, 8, 0)
        layout.addWidget(make_label("Adjust", "strong"))
        layout.addStretch(1)
        layout.addWidget(collapse)
        return header

    def _build_body(self) -> QWidget:
        body = QWidget()
        layout = QVBoxLayout(body)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(22)
        layout.addLayout(self._build_histogram_block())

        ops_by_group: dict[str, list[str]] = {}
        for entry in beginner_catalog():
            ops_by_group.setdefault(entry.group, []).append(entry.op)
        for title, ops in ops_by_group.items():
            layout.addLayout(self._build_group(title, ops))

        layout.addStretch(1)
        return body

    def _build_histogram_block(self) -> QVBoxLayout:
        hint = QHBoxLayout()
        hint.setSpacing(6)
        hint.addWidget(make_icon_label("info", qcolor("text3"), 14, 1.7))
        hint.addWidget(make_label("Double-click any slider to reset it.", "faint"), 1)

        mode = SegmentedControl(
            [(m.value, label) for m, label in _HISTOGRAM_MODE_LABELS.items()],
            equal_width=True,
            button_height=24,
        )
        mode.set_current(self._histogram.mode().value)
        mode.selected.connect(lambda key: self._histogram.set_mode(HistogramMode(key)))

        block = QVBoxLayout()
        block.setSpacing(8)
        block.addWidget(mode)
        block.addWidget(self._histogram)
        block.addLayout(hint)
        return block

    def _build_group(self, title: str, ops: list[str]) -> QVBoxLayout:
        reset_button = make_button("Reset", "link", height=18)
        # Hiding the link must not make the header row jump.
        policy = reset_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        reset_button.setSizePolicy(policy)
        group = _SliderGroup(reset_button)
        self._groups[title] = group

        header = QHBoxLayout()
        header.addWidget(make_section_label(title))
        header.addStretch(1)
        header.addWidget(reset_button)

        block = QVBoxLayout()
        block.setSpacing(14)
        block.addLayout(header)
        for op_name in ops:
            if op_name == _CROP_OP:
                block.addLayout(self._build_crop_block())
                continue
            for param in get(op_name).params:
                row = LabeledSlider(param, format_for_param(param, op_name))
                row.value_changed.connect(
                    lambda value, op=op_name, name=param.name: self._on_value_changed(
                        op, name, value
                    )
                )
                row.drag_started.connect(self.edit_started)
                row.drag_finished.connect(self.edit_finished)
                self._rows[(op_name, param.name)] = row
                self._sliders[(op_name, param.name)] = row.slider
                group.add(row.slider)
                block.addWidget(row)
        return block

    def _on_value_changed(self, op: str, name: str, value: float) -> None:
        if not self._showing_recipe:
            self.param_changed.emit(op, name, value)

    def _build_crop_block(self) -> QVBoxLayout:
        block = QVBoxLayout()
        block.setSpacing(8)
        block.addWidget(make_label("Crop", "small"))
        block.addWidget(self._crop)
        return block


class _VerticalLabel(QWidget):
    """Text rotated a quarter turn clockwise, reading top to bottom."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = text
        font = self.font()
        font.setPixelSize(12)
        font.setWeight(QFont.Weight.DemiBold)
        self.setFont(font)
        self.setFixedSize(self.sizeHint())

    def sizeHint(self) -> QSize:  # noqa: N802 — Qt override
        metrics = self.fontMetrics()
        return QSize(metrics.height(), metrics.horizontalAdvance(self._text) + 4)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — Qt override
        painter = QPainter(self)
        painter.setPen(qcolor("text2"))
        painter.translate(self.width(), 0)
        painter.rotate(90)
        painter.drawText(
            0, 0, self.height(), self.width(), Qt.AlignmentFlag.AlignCenter, self._text
        )


class AdjustRail(QFrame):
    """Narrow strip shown in place of the Adjust panel while it is collapsed."""

    expand_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("adjustRail")
        self.setFixedWidth(RAIL_WIDTH)

        expand = make_icon_button(
            icon("chevron_left", qcolor("text"), 17, 1.7), "Show Adjust panel", icon_size=17
        )
        expand.clicked.connect(self.expand_requested)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(expand, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(_VerticalLabel("Adjust"), 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
