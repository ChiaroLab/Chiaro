"""Top bar: title, Open, history, compare mode, zoom, and Export."""

from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QToolButton, QWidget

from photoai.ui.canvas import CompareMode
from photoai.ui.icons import icon
from photoai.ui.theme import qcolor
from photoai.ui.widgets.buttons import bind_action, make_button, make_icon_button
from photoai.ui.widgets.labels import make_label
from photoai.ui.widgets.segmented import SegmentedControl

BAR_HEIGHT: Final = 52
_NO_ZOOM_TEXT: Final = "—"
_FIT_KEY: Final = "fit"
_ACTUAL_SIZE_KEY: Final = "100"
_SCALE_TOLERANCE: Final = 1e-3
_COMPARE_ORDER: Final = (CompareMode.BEFORE, CompareMode.AFTER, CompareMode.SPLIT)


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    line.setFixedSize(1, 20)
    return line


class TopBar(QFrame):
    """Single toolbar across the top of the window."""

    compare_selected = Signal(object)  # CompareMode
    zoom_in_requested = Signal()
    zoom_out_requested = Signal()

    # One keyword-only action per toolbar button; bundling them would only add a wrapper type.
    def __init__(  # noqa: PLR0913
        self,
        title: str,
        *,
        open_action: QAction,
        export_action: QAction,
        fit_action: QAction,
        zoom_100_action: QAction,
        undo_action: QAction,
        redo_action: QAction,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("topBar")
        self.setFixedHeight(BAR_HEIGHT)
        self._fit_action = fit_action
        self._zoom_100_action = zoom_100_action

        left = self._build_left(title, open_action)
        centre = self._build_centre(undo_action, redo_action)
        right = self._build_right(export_action)
        # Equal side widths keep the centre group in the middle of the window.
        side_width = max(left.sizeHint().width(), right.sizeHint().width())
        left.setMinimumWidth(side_width)
        right.setMinimumWidth(side_width)

        layout = QGridLayout(self)
        layout.setContentsMargins(16, 0, 14, 0)
        layout.setHorizontalSpacing(12)
        layout.addWidget(left, 0, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(centre, 0, 1, Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(right, 0, 2, Qt.AlignmentFlag.AlignRight)
        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(2, 1)

        self.set_photo_loaded(False)
        self.set_zoom(None, fitted=False)

    def set_photo_loaded(self, loaded: bool) -> None:
        """Enable the compare and zoom controls once a photo is open."""
        for widget in (self._compare, self._zoom_out, self._zoom_in, self._zoom_quick):
            widget.setEnabled(loaded)
        self._zoom_label.setEnabled(loaded)

    def set_zoom(self, scale: float | None, *, fitted: bool) -> None:
        """Show the zoom level; ``scale`` 1.0 is 100%, None means no photo."""
        if scale is None:
            self._zoom_label.setText(_NO_ZOOM_TEXT)
            self._zoom_quick.set_current(None)
            return
        self._zoom_label.setText(f"{round(scale * 100)}%")
        if fitted:
            self._zoom_quick.set_current(_FIT_KEY)
        elif abs(scale - 1.0) < _SCALE_TOLERANCE:
            self._zoom_quick.set_current(_ACTUAL_SIZE_KEY)
        else:
            self._zoom_quick.set_current(None)

    def set_compare_mode(self, mode: CompareMode) -> None:
        """Reflect the canvas compare mode without emitting ``compare_selected``."""
        self._compare.set_current(mode.value)

    def zoom_text(self) -> str:
        """Text of the zoom readout."""
        return self._zoom_label.text()

    def _build_left(self, title: str, open_action: QAction) -> QWidget:
        self._open_button = make_button(
            "Open", "ghost", icon=icon("open", qcolor("text"), 17), icon_size=17
        )
        bind_action(self._open_button, open_action)

        group = QWidget()
        layout = QHBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(make_label(title, "title"))
        layout.addWidget(self._open_button)
        return group

    def _build_centre(self, undo_action: QAction, redo_action: QAction) -> QWidget:
        history = self._build_history(undo_action, redo_action)

        self._compare = SegmentedControl(
            [(mode.value, mode.value.capitalize()) for mode in _COMPARE_ORDER]
        )
        self._compare.set_current(CompareMode.AFTER.value)
        self._compare.selected.connect(lambda key: self.compare_selected.emit(CompareMode(key)))

        zoom = self._build_zoom()

        group = QWidget()
        layout = QHBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)
        layout.addLayout(history)
        layout.addWidget(_divider())
        layout.addWidget(self._compare)
        layout.addWidget(_divider())
        layout.addLayout(zoom)
        return group

    def _build_history(self, undo_action: QAction, redo_action: QAction) -> QHBoxLayout:
        self._undo = make_icon_button(icon("undo", qcolor("text")), "Undo")
        self._redo = make_icon_button(icon("redo", qcolor("text")), "Redo")
        bind_action(self._undo, undo_action)
        bind_action(self._redo, redo_action)

        history = QHBoxLayout()
        history.setSpacing(2)
        history.addWidget(self._undo)
        history.addWidget(self._redo)
        return history

    def _build_zoom(self) -> QHBoxLayout:
        self._zoom_out = self._zoom_button("minus", "Zoom out")
        self._zoom_out.clicked.connect(self.zoom_out_requested)
        self._zoom_in = self._zoom_button("plus", "Zoom in")
        self._zoom_in.clicked.connect(self.zoom_in_requested)
        self._zoom_label = make_label(_NO_ZOOM_TEXT, "strong")
        self._zoom_label.setMinimumWidth(46)
        self._zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._zoom_quick = SegmentedControl(
            [(_FIT_KEY, "Fit"), (_ACTUAL_SIZE_KEY, "100%")], flat=True
        )
        self._zoom_quick.selected.connect(self._on_zoom_quick)

        zoom = QHBoxLayout()
        zoom.setSpacing(2)
        zoom.addWidget(self._zoom_out)
        zoom.addWidget(self._zoom_label)
        zoom.addWidget(self._zoom_in)
        zoom.addSpacing(4)
        zoom.addWidget(self._zoom_quick)
        return zoom

    def _build_right(self, export_action: QAction) -> QWidget:
        self._export_button = make_button(
            "Export", "primary", icon=icon("export", qcolor("onAccent"), 16, 1.8)
        )
        bind_action(self._export_button, export_action)

        group = QWidget()
        layout = QHBoxLayout(group)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch(1)
        layout.addWidget(self._export_button)
        return group

    def _zoom_button(self, icon_name: str, tooltip: str) -> QToolButton:
        return make_icon_button(
            icon(icon_name, qcolor("text"), 16, 1.8), tooltip, size=30, icon_size=16
        )

    def _on_zoom_quick(self, key: str) -> None:
        action = self._fit_action if key == _FIT_KEY else self._zoom_100_action
        action.trigger()
