"""Adjust panel: catalog grouping, group reset, crop presets, collapse rail."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QPushButton, QToolButton
from pytestqt.qtbot import QtBot

from photoai.core.ops import beginner_catalog
from photoai.core.registry import get
from photoai.ui.panels.adjustments import PANEL_WIDTH, RAIL_WIDTH, AdjustmentsPanel, AdjustRail
from photoai.ui.panels.histogram import HistogramMode, HistogramWidget


def _reset_buttons(panel: AdjustmentsPanel) -> list[QPushButton]:
    return [b for b in panel.findChildren(QPushButton) if b.text() == "Reset"]


def test_groups_follow_the_catalog(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)

    assert panel.group_titles() == ["Light", "Color", "Detail", "Geometry"]
    assert panel.width() == PANEL_WIDTH


def test_every_non_crop_param_has_a_slider_at_its_default(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)

    for entry in beginner_catalog():
        if entry.op == "crop":
            continue
        for param in get(entry.op).params:
            assert panel.slider_for(entry.op, param.name).is_default()


def test_crop_has_presets_instead_of_sliders(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)

    with pytest.raises(KeyError, match=r"No slider for crop\.left"):
        panel.slider_for("crop", "left")
    assert panel.crop_preset() == "Original"


def test_slider_change_emits_param_changed(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)

    with qtbot.waitSignal(panel.param_changed) as blocker:
        panel.slider_for("white_balance", "tint").setValue(120)

    assert blocker.args == ["white_balance", "tint", 20.0]


def test_group_reset_link_appears_only_when_changed(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)
    panel.show()
    assert all(button.isHidden() for button in _reset_buttons(panel))

    panel.slider_for("contrast", "amount").setValue(150)

    assert [button.isHidden() for button in _reset_buttons(panel)] == [False, True, True, True]


def test_group_reset_restores_only_that_group(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)
    panel.show()
    contrast = panel.slider_for("contrast", "amount")
    exposure = panel.slider_for("exposure", "ev")
    saturation = panel.slider_for("saturation", "amount")
    contrast.setValue(150)
    exposure.setValue(40)
    saturation.setValue(10)

    emitted: list[tuple[str, str, float]] = []
    panel.param_changed.connect(lambda op, name, value: emitted.append((op, name, value)))
    qtbot.mouseClick(_reset_buttons(panel)[0], Qt.MouseButton.LeftButton)

    assert contrast.is_default()
    assert exposure.is_default()
    assert not saturation.is_default()
    assert ("contrast", "amount", 0.0) in emitted
    assert ("exposure", "ev", 0.0) in emitted
    assert _reset_buttons(panel)[0].isHidden()


def test_reset_group_unknown_title_raises(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)

    with pytest.raises(KeyError):
        panel.reset_group("Nope")


def test_crop_preset_click_emits_key(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)
    panel.show()
    square = next(b for b in panel.findChildren(QPushButton) if b.text() == "1:1")

    with qtbot.waitSignal(panel.crop_preset_selected) as blocker:
        qtbot.mouseClick(square, Qt.MouseButton.LeftButton)

    assert blocker.args == ["1:1"]
    assert panel.crop_preset() == "1:1"


def test_controls_can_be_disabled_until_a_photo_is_open(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)

    panel.set_controls_enabled(False)
    assert not panel.slider_for("exposure", "ev").isEnabled()

    panel.set_controls_enabled(True)
    assert panel.slider_for("exposure", "ev").isEnabled()


def test_collapse_button_emits(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)
    collapse = next(b for b in panel.findChildren(QToolButton) if b.toolTip() == "Collapse panel")

    with qtbot.waitSignal(panel.collapse_requested):
        collapse.click()


def test_rail_expand_button_emits(qtbot: QtBot) -> None:
    rail = AdjustRail()
    qtbot.addWidget(rail)
    expand = rail.findChild(QToolButton)
    assert expand is not None
    assert rail.width() == RAIL_WIDTH

    with qtbot.waitSignal(rail.expand_requested):
        expand.click()
    assert not rail.grab().isNull()


@pytest.mark.parametrize("label", ["Luma", "Both", "RGB"])
def test_histogram_toggle_sets_the_widget_mode(qtbot: QtBot, label: str) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)
    histogram = panel.findChild(HistogramWidget)
    button = next(b for b in panel.findChildren(QPushButton) if b.text() == label)

    qtbot.mouseClick(button, Qt.MouseButton.LeftButton)

    assert histogram is not None
    assert histogram.mode() is HistogramMode(label.lower())
