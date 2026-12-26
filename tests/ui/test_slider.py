"""Themed slider: value formatting, mouse behaviour, and the labelled row."""

import pytest
from PySide6.QtCore import QPoint, Qt
from pytestqt.qtbot import QtBot

from photoai.core.recipe import Param
from photoai.ui.theme import qcolor
from photoai.ui.widgets.slider import (
    LabeledSlider,
    ParamSlider,
    ValueFormat,
    format_for_param,
    format_value,
    ticks_for,
    value_for,
)

# Width 218 leaves a 200px travel for the thumb centre (9px inset on each side).
_WIDTH = 218
_INSET = 9


def _slider(qtbot: QtBot, default_ticks: int = 100, maximum: int = 200) -> ParamSlider:
    slider = ParamSlider(default_ticks, origin_ticks=default_ticks)
    slider.setMinimum(0)
    slider.setMaximum(maximum)
    slider.setValue(default_ticks)
    slider.setFixedWidth(_WIDTH)
    qtbot.addWidget(slider)
    slider.show()
    qtbot.waitExposed(slider)
    return slider


@pytest.mark.parametrize(
    ("value", "value_format", "expected"),
    [
        (0.5, ValueFormat(decimals=1, signed=True, suffix=" EV"), "+0.5 EV"),
        (-12.0, ValueFormat(signed=True), "-12"),
        (0.0, ValueFormat(signed=True), "0"),
        (-0.04, ValueFormat(decimals=1, signed=True), "0.0"),
        (85.0, ValueFormat(suffix="%"), "85%"),
        (1.8, ValueFormat(decimals=1, signed=True, suffix="°"), "+1.8°"),
        (30.0, ValueFormat(), "30"),
    ],
)
def test_format_value(value: float, value_format: ValueFormat, expected: str) -> None:
    assert format_value(value, value_format) == expected


def test_format_for_param_derives_sign_decimals_and_unit() -> None:
    ev = Param(name="ev", min=-3, max=3, default=0, step=0.1, label="Brightness")
    amount = Param(name="amount", min=0, max=200, default=0, step=1, label="Sharpen")
    crop = Param(name="left", min=0, max=1, default=0, step=0.01, label="Crop Left")
    angle = Param(name="angle", min=-180, max=180, default=0, step=0.1, label="Straighten")

    assert format_for_param(ev, "exposure") == ValueFormat(decimals=1, signed=True, suffix=" EV")
    assert format_for_param(amount, "sharpen") == ValueFormat()
    assert format_for_param(crop) == ValueFormat(decimals=2)
    assert format_for_param(angle, "rotate") == ValueFormat(decimals=1, signed=True, suffix="°")


def test_ticks_round_trip() -> None:
    ev = Param(name="ev", min=-3, max=3, default=0, step=0.1, label="Brightness")

    assert ticks_for(ev, 0.5) == 35
    assert value_for(ev, 35) == 0.5
    assert ticks_for(ev, ev.max) == 60


def test_click_jumps_to_pointer(qtbot: QtBot) -> None:
    slider = _slider(qtbot)

    qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(_INSET + 150, 10))

    assert slider.value() == 150


def test_click_outside_travel_clamps_to_range(qtbot: QtBot) -> None:
    slider = _slider(qtbot)

    qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(0, 10))
    assert slider.value() == 0

    qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(_WIDTH - 1, 10))
    assert slider.value() == 200


def test_drag_follows_pointer(qtbot: QtBot) -> None:
    slider = _slider(qtbot)

    qtbot.mousePress(slider, Qt.MouseButton.LeftButton, pos=QPoint(_INSET + 20, 10))
    qtbot.mouseMove(slider, QPoint(_INSET + 60, 10))
    assert slider.value() == 60
    qtbot.mouseRelease(slider, Qt.MouseButton.LeftButton, pos=QPoint(_INSET + 60, 10))

    assert slider.value() == 60
    assert not slider.isSliderDown()


def test_double_click_resets_and_stays_on_default(qtbot: QtBot) -> None:
    slider = _slider(qtbot)
    slider.setValue(170)

    qtbot.mouseDClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(_INSET + 180, 10))

    assert slider.value() == slider.default_ticks
    assert slider.is_default()


def test_disabled_slider_ignores_mouse(qtbot: QtBot) -> None:
    slider = _slider(qtbot)
    slider.setEnabled(False)

    qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(_INSET + 150, 10))

    assert slider.value() == 100


def test_thumb_is_painted_at_value(qtbot: QtBot) -> None:
    slider = _slider(qtbot)
    slider.setValue(50)

    image = slider.grab().toImage()

    assert image.pixelColor(_INSET + 50, 10).rgb() == qcolor("thumb").rgb()
    # Left of the origin the track is filled; right of it the bare track shows.
    assert image.pixelColor(_INSET + 80, 10).rgb() == qcolor("fill").rgb()
    assert image.pixelColor(_INSET + 150, 10).rgb() == qcolor("track").rgb()


def test_labeled_slider_shows_and_emits_values(qtbot: QtBot) -> None:
    ev = Param(name="ev", min=-3, max=3, default=0, step=0.1, label="Brightness")
    row = LabeledSlider(ev, format_for_param(ev, "exposure"))
    qtbot.addWidget(row)
    assert row.value_text() == "0.0 EV"

    with qtbot.waitSignal(row.value_changed) as blocker:
        row.slider.setValue(35)

    assert blocker.args == [0.5]
    assert row.value() == 0.5
    assert row.value_text() == "+0.5 EV"


def test_labeled_slider_set_value_clamps(qtbot: QtBot) -> None:
    strength = Param(name="strength", min=0, max=150, default=100, step=1, label="Strength")
    row = LabeledSlider(strength, ValueFormat(suffix="%"))
    qtbot.addWidget(row)
    assert row.value() == 100

    row.set_value(999)

    assert row.value() == 150
    assert row.value_text() == "150%"
