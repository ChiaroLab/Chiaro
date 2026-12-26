"""AI checklist: analyze step plus one toggleable, tunable step per suggested fix.

The panel is a view. It reports what the user did through signals and never
edits the recipe or scales params itself.
"""

from collections.abc import Mapping, Sequence
from enum import Enum
from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QProgressBar,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from photoai.core.ops import ensure_ops_registered
from photoai.core.recipe import Param, Step
from photoai.core.registry import get
from photoai.core.strength import MAX_STRENGTH
from photoai.ui.icons import icon
from photoai.ui.theme import qcolor, set_style_property
from photoai.ui.widgets.buttons import make_button
from photoai.ui.widgets.check_toggle import CheckToggle
from photoai.ui.widgets.flow_layout import FlowLayout
from photoai.ui.widgets.labels import make_badge, make_chip, make_label
from photoai.ui.widgets.slider import LabeledSlider, ValueFormat, format_for_param

PANEL_WIDTH: Final = 340
_CIRCLE_SIZE: Final = 26
_SKELETON_TITLE_WIDTHS: Final = (52, 64, 46, 58)  # percent of the row width
_SKELETON_OPACITY_STEP: Final = 0.12
_STRENGTH: Final = Param(
    name="strength", min=0, max=100 * MAX_STRENGTH, default=100, step=1, label="Strength"
)
_ANALYZE_HINT: Final = "I'll check light, color, sharpness, straightness and noise."


class ChecklistState(Enum):
    """What the checklist currently shows."""

    EMPTY = "empty"  # no photo open
    LOADED = "loaded"  # photo open, not analyzed
    ANALYZING = "analyzing"
    RESULTS = "results"


def _connector() -> QFrame:
    line = QFrame()
    line.setObjectName("connector")
    line.setFixedWidth(2)
    line.setMinimumHeight(12)
    return line


def _marker_column(circle: QWidget, *, with_connector: bool) -> QVBoxLayout:
    """Stack a step circle over the line that links it to the next step."""
    column = QVBoxLayout()
    column.setSpacing(6)
    column.addWidget(circle, 0, Qt.AlignmentFlag.AlignHCenter)
    if with_connector:
        column.addWidget(_connector(), 1, Qt.AlignmentFlag.AlignHCenter)
    else:
        column.addStretch(1)
    return column


class _RowHeader(QFrame):
    """Clickable, keyboard-focusable area holding a fix's name and reason."""

    clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 — Qt override
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 — Qt override
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.clicked.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — Qt override
        super().paintEvent(event)
        if not self.hasFocus():
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(qcolor("ring"), 2))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 4, 4)


class _FixRow(QFrame):
    """One suggested fix: toggle, name, reason, strength and fine-tune sliders."""

    toggled = Signal(bool)
    select_requested = Signal()
    strength_changed = Signal(float)
    param_changed = Signal(str, float)  # param name, value
    edit_started = Signal()  # a slider drag began
    edit_finished = Signal()  # the drag ended

    def __init__(self, step: Step, number: int, *, last: bool) -> None:
        super().__init__()
        self.setObjectName("fixRow")
        name = step.op.replace("_", " ").title()

        self._toggle = CheckToggle(_CIRCLE_SIZE, _CIRCLE_SIZE / 2, number)
        self._toggle.setAccessibleName(name)
        self._toggle.setChecked(step.enabled)

        self._name = make_label(name, "title")
        self._badge = make_badge()
        self._status = make_label("", "faint")
        self._reason = make_label(step.reason or "", "small", wrap=True)
        self._header = self._build_header()

        self._strength = LabeledSlider(_STRENGTH, ValueFormat(suffix="%"))
        self._fine_tune_button = make_button("Fine-tune", "disclosure", height=24)
        self._param_sliders: dict[str, LabeledSlider] = {}
        self._fine_tune = self._build_fine_tune(step)
        self._fine_tune_open = False

        content = QVBoxLayout()
        content.setContentsMargins(0, 3, 0, 0)
        content.setSpacing(10)
        content.addWidget(self._header)
        content.addWidget(self._strength)
        content.addWidget(self._fine_tune_button, 0, Qt.AlignmentFlag.AlignLeft)
        content.addWidget(self._fine_tune)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(12)
        layout.addLayout(_marker_column(self._toggle, with_connector=not last))
        layout.addLayout(content, 1)

        self._toggle.toggled.connect(self._on_toggled)
        self._header.clicked.connect(self.select_requested)
        self._strength.value_changed.connect(self._on_strength_changed)
        for slider in (self._strength, *self._param_sliders.values()):
            slider.drag_started.connect(self.edit_started)
            slider.drag_finished.connect(self.edit_finished)
        self._fine_tune_button.clicked.connect(self._toggle_fine_tune)
        self._selected = False
        self._showing_values = False
        self._refresh()

    def is_on(self) -> bool:
        return self._toggle.isChecked()

    def set_on(self, enabled: bool) -> None:
        """Set the toggle without emitting ``toggled``."""
        self._toggle.blockSignals(True)
        self._toggle.setChecked(enabled)
        self._toggle.blockSignals(False)
        self._refresh()

    def show_values(self, params: Mapping[str, float], strength_percent: float) -> None:
        """Move the sliders without reporting the moves as user edits."""
        self._showing_values = True
        try:
            self._strength.set_value(strength_percent)
            for name, value in params.items():
                self._param_sliders[name].set_value(value)
        finally:
            self._showing_values = False

    def set_selected(self, selected: bool) -> None:
        self._selected = selected
        set_style_property(self, "selected", selected)
        self._refresh()

    def _build_header(self) -> _RowHeader:
        title = QHBoxLayout()
        title.setSpacing(7)
        title.addWidget(self._name)
        title.addWidget(self._badge)
        title.addStretch(1)
        title.addWidget(self._status)

        header = _RowHeader()
        layout = QVBoxLayout(header)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        layout.addLayout(title)
        layout.addWidget(self._reason)
        return header

    def _build_fine_tune(self, step: Step) -> QFrame:
        frame = QFrame()
        frame.setObjectName("fineTune")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(14)
        for param in get(step.op).params:
            row = LabeledSlider(param, format_for_param(param, step.op))
            row.set_value(step.params.get(param.name, param.default))
            row.value_changed.connect(
                lambda value, name=param.name: self._on_param_changed(name, value)
            )
            self._param_sliders[param.name] = row
            layout.addWidget(row)
        return frame

    def _on_strength_changed(self, percent: float) -> None:
        if not self._showing_values:
            self.strength_changed.emit(percent)

    def _on_param_changed(self, name: str, value: float) -> None:
        if not self._showing_values:
            self.param_changed.emit(name, value)

    def _on_toggled(self, checked: bool) -> None:
        self._refresh()
        self.toggled.emit(checked)

    def _toggle_fine_tune(self) -> None:
        self._fine_tune_open = not self._fine_tune_open
        self._refresh()

    def _refresh(self) -> None:
        on = self.is_on()
        self._status.setText("On" if on else "Off")
        for label in (self._name, self._badge, self._reason):
            set_style_property(label, "dim", not on)
        self._strength.setVisible(self._selected)
        self._strength.setEnabled(on)
        self._fine_tune_button.setVisible(self._selected)
        self._fine_tune_button.setEnabled(on)
        fine_tune_shown = self._selected and self._fine_tune_open and on
        self._fine_tune.setVisible(fine_tune_shown)
        chevron = "chevron_down" if fine_tune_shown else "chevron_right"
        self._fine_tune_button.setIcon(icon(chevron, qcolor("text2"), 14, 2.0))


class _SkeletonRow(QWidget):
    """Placeholder for a fix that has not been suggested yet."""

    def __init__(self, title_width_percent: int, opacity: float) -> None:
        super().__init__()
        circle = QFrame()
        circle.setObjectName("skeletonCircle")
        circle.setFixedSize(_CIRCLE_SIZE, _CIRCLE_SIZE)

        bars = QVBoxLayout()
        bars.setContentsMargins(0, 4, 0, 0)
        bars.setSpacing(8)
        bars.addLayout(self._bar(10, title_width_percent))
        bars.addLayout(self._bar(8, 88))
        bars.addStretch(1)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 12, 8, 12)
        layout.setSpacing(12)
        layout.addWidget(circle, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(bars, 1)

        effect = QGraphicsOpacityEffect(self)
        effect.setOpacity(opacity)
        self.setGraphicsEffect(effect)

    @staticmethod
    def _bar(height: int, width_percent: int) -> QHBoxLayout:
        bar = QFrame()
        bar.setObjectName("skeleton")
        bar.setFixedHeight(height)
        row = QHBoxLayout()
        row.setSpacing(0)
        row.addWidget(bar, width_percent)
        row.addStretch(100 - width_percent)
        return row


class AiChecklistPanel(QFrame):
    """Left panel of the guided layout."""

    open_requested = Signal()
    analyze_requested = Signal()
    cancel_requested = Signal()
    apply_all_requested = Signal()
    reset_requested = Signal()
    fix_toggled = Signal(int, bool)  # fix index, enabled
    strength_changed = Signal(int, float)  # fix index, percent
    fix_param_changed = Signal(int, str, float)  # fix index, param name, value
    edit_started = Signal()  # a drag of a fix slider began
    edit_finished = Signal()  # the drag ended
    fixes_on_changed = Signal(int, int)  # enabled count, total

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        ensure_ops_registered()
        self.setObjectName("aiChecklist")
        self.setFixedWidth(PANEL_WIDTH)

        self._state = ChecklistState.EMPTY
        self._rows: list[_FixRow] = []
        self._problem_texts: list[str] = []
        self._selected: int | None = None

        self._init_count_widgets()
        self._init_analyze_widgets()
        self._state_blocks = self._build_state_blocks()

        self._rows_layout = QVBoxLayout()
        self._rows_layout.setSpacing(2)
        self._skeletons = [
            _SkeletonRow(width, 1.0 - index * _SKELETON_OPACITY_STEP)
            for index, width in enumerate(_SKELETON_TITLE_WIDTHS)
        ]
        self._footer = self._build_footer()

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())
        root.addWidget(self._build_scroll(), 1)
        root.addWidget(self._footer)

        self._refresh_state()

    def _init_count_widgets(self) -> None:
        self._count_label = make_label("", "small")
        self._count_fraction = make_label("", "strong")
        self._count_bar = QProgressBar()
        self._count_bar.setTextVisible(False)
        self._count_block = QWidget()

    def _init_analyze_widgets(self) -> None:
        self._analyze_circle = CheckToggle(_CIRCLE_SIZE, _CIRCLE_SIZE / 2, 1)
        self._analyze_circle.set_display_only()
        self._analyze_button = make_button(
            "Analyze photo",
            "primary",
            height=44,
            icon=icon("sparkle", qcolor("onAccent"), 18),
            icon_size=18,
        )
        self._analyze_button.setProperty("size", "large")
        self._progress_bar = QProgressBar()
        self._progress_bar.setTextVisible(False)
        self._progress_step = make_label("", "small")
        self._summary = make_label("", "muted", wrap=True)
        self._problems = QWidget()
        self._problems_layout = FlowLayout(self._problems)

    def state(self) -> ChecklistState:
        """Return the state currently shown."""
        return self._state

    def set_state(self, state: ChecklistState) -> None:
        """Switch between the empty, loaded, analyzing and results views."""
        self._state = state
        self._refresh_state()

    def set_progress(self, percent: float, step_text: str) -> None:
        """Update the analyzing progress bar and the line describing the current step."""
        self._progress_bar.setValue(round(min(100.0, max(0.0, percent))))
        self._progress_step.setText(step_text)

    def set_results(self, summary: str, problems: Sequence[str], steps: Sequence[Step]) -> None:
        """Show the analysis: a summary, problem chips, and one row per suggested step.

        Switches the panel to the results state. Raises UnknownOpError when a
        step names an op that is not registered.
        """
        self._summary.setText(summary)
        self._replace_problems(problems)
        self._replace_rows(steps)
        self._state = ChecklistState.RESULTS
        self._refresh_state()
        self._refresh_count()

    def summary(self) -> str:
        """Scene summary shown under the analyze step."""
        return self._summary.text()

    def problems(self) -> list[str]:
        """Texts of the problem chips."""
        return list(self._problem_texts)

    def fix_count(self) -> int:
        """Number of fix rows shown."""
        return len(self._rows)

    def enabled_fix_count(self) -> int:
        """Number of fixes currently switched on."""
        return sum(row.is_on() for row in self._rows)

    def set_fix_enabled(self, index: int, enabled: bool) -> None:
        """Switch fix ``index`` on or off without emitting ``fix_toggled``."""
        self._rows[index].set_on(enabled)
        self._refresh_count()

    def show_fix_values(
        self, index: int, params: Mapping[str, float], *, strength_percent: float
    ) -> None:
        """Move the sliders of fix ``index`` without emitting change signals."""
        self._rows[index].show_values(params, strength_percent)

    def selected_fix(self) -> int | None:
        """Index of the expanded fix row, if any."""
        return self._selected

    def select_fix(self, index: int | None) -> None:
        """Expand fix ``index`` (showing its sliders); None collapses all rows."""
        if index is not None and not 0 <= index < len(self._rows):
            msg = f"No fix at index {index}"
            raise IndexError(msg)
        self._selected = index
        for row_index, row in enumerate(self._rows):
            row.set_selected(row_index == index)

    def _build_header(self) -> QFrame:
        title = QHBoxLayout()
        title.setSpacing(8)
        title.addWidget(make_label("AI checklist", "heading"))
        title.addWidget(make_badge())
        title.addStretch(1)

        count_row = QHBoxLayout()
        count_row.addWidget(self._count_label)
        count_row.addStretch(1)
        count_row.addWidget(self._count_fraction)
        count = QVBoxLayout(self._count_block)
        count.setContentsMargins(0, 4, 0, 0)
        count.setSpacing(7)
        count.addLayout(count_row)
        count.addWidget(self._count_bar)

        header = QFrame()
        header.setObjectName("panelHeader")
        layout = QVBoxLayout(header)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(10)
        layout.addLayout(title)
        layout.addWidget(
            make_label("Go through the steps in order. Every fix is optional.", "small", wrap=True)
        )
        layout.addWidget(self._count_block)
        return header

    def _build_state_blocks(self) -> dict[ChecklistState, QWidget]:
        open_button = make_button("Open photo…", "outline", height=34)
        open_button.clicked.connect(self.open_requested)
        empty, empty_layout = self._state_block()
        empty_layout.addWidget(make_label("Open a photo first.", "small"))
        empty_layout.addWidget(open_button, 0, Qt.AlignmentFlag.AlignLeft)

        self._analyze_button.clicked.connect(self.analyze_requested)
        loaded, loaded_layout = self._state_block()
        loaded_layout.addWidget(make_label(_ANALYZE_HINT, "small", wrap=True))
        loaded_layout.addWidget(self._analyze_button)

        cancel = make_button("Cancel", "link", height=18)
        cancel.clicked.connect(self.cancel_requested)
        progress_row = QHBoxLayout()
        progress_row.addWidget(self._progress_step, 1)
        progress_row.addWidget(cancel)
        analyzing, analyzing_layout = self._state_block()
        analyzing_layout.addWidget(make_label("Looking at your photo…"))
        analyzing_layout.addWidget(self._progress_bar)
        analyzing_layout.addLayout(progress_row)

        results, results_layout = self._state_block()
        results_layout.addWidget(self._summary)
        results_layout.addWidget(self._problems)

        return {
            ChecklistState.EMPTY: empty,
            ChecklistState.LOADED: loaded,
            ChecklistState.ANALYZING: analyzing,
            ChecklistState.RESULTS: results,
        }

    @staticmethod
    def _state_block() -> tuple[QWidget, QVBoxLayout]:
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        return block, layout

    def _build_scroll(self) -> QScrollArea:
        analyze = QVBoxLayout()
        analyze.setContentsMargins(0, 3, 0, 0)
        analyze.setSpacing(8)
        analyze.addWidget(make_label("Analyze photo", "title"))
        for block in self._state_blocks.values():
            analyze.addWidget(block)

        first_step = QHBoxLayout()
        first_step.setContentsMargins(8, 12, 8, 12)
        first_step.setSpacing(12)
        first_step.addLayout(_marker_column(self._analyze_circle, with_connector=True))
        first_step.addLayout(analyze, 1)

        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(10, 8, 10, 16)
        layout.setSpacing(2)
        layout.addLayout(first_step)
        layout.addLayout(self._rows_layout)
        for skeleton in self._skeletons:
            layout.addWidget(skeleton)
        layout.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(container)
        return scroll

    def _build_footer(self) -> QFrame:
        reset = make_button("Reset to AI suggestion", "outline", height=38)
        reset.clicked.connect(self.reset_requested)
        apply_all = make_button("Apply all", "primary", height=38)
        apply_all.clicked.connect(self.apply_all_requested)

        footer = QFrame()
        footer.setObjectName("panelFooter")
        layout = QHBoxLayout(footer)
        layout.setContentsMargins(16, 12, 16, 12)
        layout.setSpacing(8)
        layout.addWidget(reset, 1)
        layout.addWidget(apply_all, 1)
        return footer

    def _replace_problems(self, problems: Sequence[str]) -> None:
        while (item := self._problems_layout.takeAt(0)) is not None:
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._problem_texts = list(problems)
        for problem in self._problem_texts:
            self._problems_layout.addWidget(make_chip(problem))
        self._problems.setVisible(bool(problems))

    def _replace_rows(self, steps: Sequence[Step]) -> None:
        # Build the new rows first so an unknown op leaves the old ones intact.
        new_rows = [
            _FixRow(step, number=index + 2, last=index == len(steps) - 1)
            for index, step in enumerate(steps)
        ]
        for row in self._rows:
            self._rows_layout.removeWidget(row)
            row.deleteLater()
        self._rows = new_rows
        for index, row in enumerate(new_rows):
            self._rows_layout.addWidget(row)
            row.toggled.connect(lambda enabled, i=index: self._on_row_toggled(i, enabled))
            row.select_requested.connect(lambda i=index: self._on_row_clicked(i))
            row.strength_changed.connect(
                lambda value, i=index: self.strength_changed.emit(i, value)
            )
            row.param_changed.connect(
                lambda name, value, i=index: self.fix_param_changed.emit(i, name, value)
            )
            row.edit_started.connect(self.edit_started)
            row.edit_finished.connect(self.edit_finished)
        # Start with the first fix expanded so its sliders are discoverable.
        self.select_fix(0 if new_rows else None)

    def _on_row_toggled(self, index: int, enabled: bool) -> None:
        self._refresh_count()
        self.fix_toggled.emit(index, enabled)

    def _on_row_clicked(self, index: int) -> None:
        self.select_fix(None if self._selected == index else index)

    def _refresh_count(self) -> None:
        total = len(self._rows)
        enabled = self.enabled_fix_count()
        self._count_label.setText(f"{enabled} of {total} fixes on")
        self._count_fraction.setText(f"{enabled}/{total}")
        self._count_bar.setMaximum(max(1, total))
        self._count_bar.setValue(enabled)
        self.fixes_on_changed.emit(enabled, total)

    def _refresh_state(self) -> None:
        results = self._state is ChecklistState.RESULTS
        for state, block in self._state_blocks.items():
            block.setVisible(state is self._state)
        self._analyze_circle.setChecked(results)
        has_fixes = results and bool(self._rows)
        self._count_block.setVisible(has_fixes)
        self._footer.setVisible(has_fixes)
        for row in self._rows:
            row.setVisible(results)
        for skeleton in self._skeletons:
            skeleton.setVisible(not results)
