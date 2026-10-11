"""Segmented control, check toggle, toast, and button/label factories."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from photoai.ui.theme import qcolor
from photoai.ui.widgets.buttons import (
    NOT_AVAILABLE_TOOLTIP,
    bind_action,
    make_button,
    mark_unavailable,
)
from photoai.ui.widgets.check_toggle import CheckToggle
from photoai.ui.widgets.labels import make_section_label
from photoai.ui.widgets.segmented import SegmentedControl
from photoai.ui.widgets.toast import Toast

_OPTIONS = (("before", "Before"), ("after", "After"), ("split", "Split"))


def test_segmented_click_selects_and_emits(qtbot: QtBot) -> None:
    control = SegmentedControl(_OPTIONS)
    qtbot.addWidget(control)
    assert control.current() is None

    with qtbot.waitSignal(control.selected) as blocker:
        qtbot.mouseClick(control.button("split"), Qt.MouseButton.LeftButton)

    assert blocker.args == ["split"]
    assert control.current() == "split"


def test_segmented_is_exclusive(qtbot: QtBot) -> None:
    control = SegmentedControl(_OPTIONS)
    qtbot.addWidget(control)

    control.set_current("before")
    control.set_current("after")

    assert control.current() == "after"
    assert not control.button("before").isChecked()


def test_segmented_set_current_is_silent_and_clearable(qtbot: QtBot) -> None:
    control = SegmentedControl(_OPTIONS)
    qtbot.addWidget(control)

    with qtbot.assertNotEmitted(control.selected):
        control.set_current("after")
        control.set_current(None)

    assert control.current() is None


def test_segmented_unknown_key_raises(qtbot: QtBot) -> None:
    control = SegmentedControl(_OPTIONS)
    qtbot.addWidget(control)

    with pytest.raises(KeyError):
        control.set_current("nope")


def test_check_toggle_click_toggles(qtbot: QtBot) -> None:
    toggle = CheckToggle(26, 13, number=2)
    qtbot.addWidget(toggle)
    toggle.show()
    assert not toggle.isChecked()

    with qtbot.waitSignal(toggle.toggled) as blocker:
        qtbot.mouseClick(toggle, Qt.MouseButton.LeftButton)

    assert blocker.args == [True]


def test_check_toggle_paints_accent_only_when_checked(qtbot: QtBot) -> None:
    toggle = CheckToggle(26, 13, number=2)
    qtbot.addWidget(toggle)
    toggle.show()
    accent = qcolor("accent").rgb()
    # A point inside the circle but clear of both the tick and the number.
    probe = (13, 4)

    assert toggle.grab().toImage().pixelColor(*probe).rgb() != accent

    toggle.setChecked(True)

    assert toggle.grab().toImage().pixelColor(*probe).rgb() == accent


def test_display_only_check_toggle_ignores_clicks(qtbot: QtBot) -> None:
    toggle = CheckToggle(26, 13, number=1)
    toggle.set_display_only()
    qtbot.addWidget(toggle)
    toggle.show()

    qtbot.mouseClick(toggle, Qt.MouseButton.LeftButton)

    assert not toggle.isChecked()
    assert toggle.focusPolicy() == Qt.FocusPolicy.NoFocus


def test_toast_shows_then_hides(qtbot: QtBot) -> None:
    parent = QWidget()
    parent.resize(600, 400)
    qtbot.addWidget(parent)
    parent.show()
    toast = Toast(parent)
    assert toast.isHidden()

    toast.show_message("Exported photo.jpg", duration_ms=50)

    assert toast.isVisible()
    assert toast.text() == "Exported photo.jpg"
    # Horizontally centred, sitting above the bottom edge.
    assert abs(toast.geometry().center().x() - parent.width() // 2) <= 1
    assert toast.geometry().bottom() < parent.height()
    qtbot.waitUntil(toast.isHidden, timeout=2000)


def test_toast_stays_centred_on_resize(qtbot: QtBot) -> None:
    parent = QWidget()
    parent.resize(600, 400)
    qtbot.addWidget(parent)
    parent.show()
    toast = Toast(parent)
    toast.show_message("Saved", duration_ms=5000)

    parent.resize(900, 500)
    qtbot.waitUntil(lambda: abs(toast.geometry().center().x() - 450) <= 1, timeout=2000)


def test_bind_action_triggers_and_follows_enabled_state(qtbot: QtBot) -> None:
    owner = QWidget()
    qtbot.addWidget(owner)
    action = QAction("Open", owner)
    action.setEnabled(False)
    button = make_button("Open", "ghost")
    qtbot.addWidget(button)

    bind_action(button, action)
    assert not button.isEnabled()

    action.setEnabled(True)
    assert button.isEnabled()
    with qtbot.waitSignal(action.triggered):
        button.click()


def test_mark_unavailable_disables_with_tooltip(qtbot: QtBot) -> None:
    button = make_button("Undo", "ghost")
    qtbot.addWidget(button)

    mark_unavailable(button)

    assert not button.isEnabled()
    assert button.toolTip() == NOT_AVAILABLE_TOOLTIP


def test_section_label_is_uppercase(qtbot: QtBot) -> None:
    label = make_section_label("Light")
    qtbot.addWidget(label)

    assert label.text() == "LIGHT"
