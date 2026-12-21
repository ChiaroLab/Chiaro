"""Top bar: action buttons, compare selector, zoom readout."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QPushButton, QToolButton, QWidget
from pytestqt.qtbot import QtBot

from photoai.ui.canvas import CompareMode
from photoai.ui.top_bar import BAR_HEIGHT, TopBar


class _Bar:
    """A top bar plus the actions it was built with."""

    def __init__(self, qtbot: QtBot) -> None:
        self.owner = QWidget()
        qtbot.addWidget(self.owner)
        self.open = QAction("Open", self.owner)
        self.export = QAction("Export", self.owner)
        self.export.setEnabled(False)
        self.fit = QAction("Fit", self.owner)
        self.actual = QAction("100%", self.owner)
        self.undo = QAction("Undo", self.owner)
        self.undo.setEnabled(False)
        self.redo = QAction("Redo", self.owner)
        self.redo.setEnabled(False)
        self.bar = TopBar(
            "Chiaro",
            open_action=self.open,
            export_action=self.export,
            fit_action=self.fit,
            zoom_100_action=self.actual,
            undo_action=self.undo,
            redo_action=self.redo,
            parent=self.owner,
        )

    def push_button(self, text: str) -> QPushButton:
        return next(b for b in self.bar.findChildren(QPushButton) if b.text() == text)

    def tool_button(self, name: str) -> QToolButton:
        return next(b for b in self.bar.findChildren(QToolButton) if b.accessibleName() == name)


def test_bar_has_design_height(qtbot: QtBot) -> None:
    assert _Bar(qtbot).bar.height() == BAR_HEIGHT


def test_open_and_export_buttons_trigger_their_actions(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)

    with qtbot.waitSignal(fixture.open.triggered):
        fixture.push_button("Open").click()

    assert not fixture.push_button("Export").isEnabled()
    fixture.export.setEnabled(True)
    with qtbot.waitSignal(fixture.export.triggered):
        fixture.push_button("Export").click()


def test_controls_are_disabled_until_a_photo_is_loaded(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)
    assert not fixture.push_button("Split").isEnabled()
    assert not fixture.tool_button("Zoom in").isEnabled()
    assert fixture.bar.zoom_text() == "—"

    fixture.bar.set_photo_loaded(True)

    assert fixture.push_button("Split").isEnabled()
    assert fixture.tool_button("Zoom in").isEnabled()
    assert fixture.push_button("Fit").isEnabled()


def test_undo_and_redo_buttons_follow_and_trigger_their_actions(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)
    fixture.bar.set_photo_loaded(True)
    assert not fixture.tool_button("Undo").isEnabled()
    assert not fixture.tool_button("Redo").isEnabled()

    fixture.undo.setEnabled(True)
    fixture.redo.setEnabled(True)

    with qtbot.waitSignal(fixture.undo.triggered):
        fixture.tool_button("Undo").click()
    with qtbot.waitSignal(fixture.redo.triggered):
        fixture.tool_button("Redo").click()


def test_compare_selector_starts_on_after_and_emits_the_mode(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)
    fixture.bar.set_photo_loaded(True)
    assert fixture.push_button("After").isChecked()

    with qtbot.waitSignal(fixture.bar.compare_selected) as blocker:
        qtbot.mouseClick(fixture.push_button("Split"), Qt.MouseButton.LeftButton)

    assert blocker.args == [CompareMode.SPLIT]


def test_set_compare_mode_is_silent(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)

    with qtbot.assertNotEmitted(fixture.bar.compare_selected):
        fixture.bar.set_compare_mode(CompareMode.BEFORE)

    assert fixture.push_button("Before").isChecked()


def test_zoom_buttons_emit_requests(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)
    fixture.bar.set_photo_loaded(True)

    with qtbot.waitSignal(fixture.bar.zoom_in_requested):
        fixture.tool_button("Zoom in").click()
    with qtbot.waitSignal(fixture.bar.zoom_out_requested):
        fixture.tool_button("Zoom out").click()


def test_fit_and_actual_size_buttons_trigger_their_actions(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)
    fixture.bar.set_photo_loaded(True)

    with qtbot.waitSignal(fixture.fit.triggered):
        qtbot.mouseClick(fixture.push_button("Fit"), Qt.MouseButton.LeftButton)
    with qtbot.waitSignal(fixture.actual.triggered):
        qtbot.mouseClick(fixture.push_button("100%"), Qt.MouseButton.LeftButton)


def test_zoom_readout_and_quick_buttons_follow_the_scale(qtbot: QtBot) -> None:
    fixture = _Bar(qtbot)
    fit, actual = fixture.push_button("Fit"), fixture.push_button("100%")

    fixture.bar.set_zoom(0.4236, fitted=True)
    assert fixture.bar.zoom_text() == "42%"
    assert fit.isChecked()
    assert not actual.isChecked()

    fixture.bar.set_zoom(1.0, fitted=False)
    assert fixture.bar.zoom_text() == "100%"
    assert actual.isChecked()
    assert not fit.isChecked()

    fixture.bar.set_zoom(2.0, fitted=False)
    assert fixture.bar.zoom_text() == "200%"
    assert not fit.isChecked()
    assert not actual.isChecked()

    fixture.bar.set_zoom(None, fitted=False)
    assert fixture.bar.zoom_text() == "—"
