"""AI checklist panel: the four states, fix rows built from Steps, and its signals."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QProgressBar, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from photoai.core.recipe import Step
from photoai.exceptions import UnknownOpError
from photoai.ui.panels.ai_checklist import PANEL_WIDTH, AiChecklistPanel, ChecklistState
from photoai.ui.widgets.check_toggle import CheckToggle
from photoai.ui.widgets.slider import LabeledSlider

_STEPS = (
    Step(op="shadows", params={"amount": 45}, source="ai", reason="The foreground is dark."),
    Step(
        op="white_balance",
        params={"temperature": 22, "tint": 6},
        source="ai",
        reason="Everything looks a little too blue.",
    ),
    Step(op="rotate", params={"angle": 1.8}, source="ai", reason="The horizon dips left."),
    Step(op="sharpen", enabled=False, source="ai", reason="Slightly soft."),
)
_SUMMARY = "Backlit landscape, foreground too dark, cool color cast."
_PROBLEMS = ("Underexposed", "Blue cast", "Slight tilt")


def _panel(qtbot: QtBot, *, with_results: bool = False) -> AiChecklistPanel:
    panel = AiChecklistPanel()
    qtbot.addWidget(panel)
    panel.resize(PANEL_WIDTH, 800)
    panel.show()
    qtbot.waitExposed(panel)
    if with_results:
        panel.set_results(_SUMMARY, _PROBLEMS, _STEPS)
    return panel


def _button(panel: QWidget, text: str) -> QPushButton:
    return next(b for b in panel.findChildren(QPushButton) if b.text() == text)


def _visible_texts(panel: AiChecklistPanel) -> set[str]:
    return {label.text() for label in panel.findChildren(QLabel) if label.isVisible()}


def _fix_toggles(panel: AiChecklistPanel) -> list[CheckToggle]:
    """Toggles of the fix rows, in order (the analyze step's circle is display-only)."""
    return [
        toggle
        for toggle in panel.findChildren(CheckToggle)
        if toggle.focusPolicy() != Qt.FocusPolicy.NoFocus
    ]


def _visible_sliders(panel: AiChecklistPanel) -> list[LabeledSlider]:
    return [slider for slider in panel.findChildren(LabeledSlider) if slider.isVisible()]


def test_starts_empty_and_asks_for_a_photo(qtbot: QtBot) -> None:
    panel = _panel(qtbot)

    assert panel.state() is ChecklistState.EMPTY
    assert panel.width() == PANEL_WIDTH
    assert "Open a photo first." in _visible_texts(panel)
    assert _button(panel, "Open photo…").isVisible()
    assert not _button(panel, "Analyze photo").isVisible()
    assert not _button(panel, "Apply all").isVisible()

    with qtbot.waitSignal(panel.open_requested):
        _button(panel, "Open photo…").click()


def test_loaded_state_offers_analyze(qtbot: QtBot) -> None:
    panel = _panel(qtbot)

    panel.set_state(ChecklistState.LOADED)

    analyze = _button(panel, "Analyze photo")
    assert analyze.isVisible()
    assert not _button(panel, "Open photo…").isVisible()
    with qtbot.waitSignal(panel.analyze_requested):
        analyze.click()


def test_analyzing_state_shows_progress_and_cancel(qtbot: QtBot) -> None:
    panel = _panel(qtbot)

    panel.set_state(ChecklistState.ANALYZING)
    panel.set_progress(40, "Reading the colors")

    texts = _visible_texts(panel)
    assert "Looking at your photo…" in texts
    assert "Reading the colors" in texts
    with qtbot.waitSignal(panel.cancel_requested):
        _button(panel, "Cancel").click()


@pytest.mark.parametrize(("percent", "expected"), [(-5.0, 0), (40.4, 40), (250.0, 100)])
def test_progress_is_clamped(qtbot: QtBot, percent: float, expected: int) -> None:
    panel = _panel(qtbot)
    panel.set_state(ChecklistState.ANALYZING)

    panel.set_progress(percent, "Working")

    visible = next(bar for bar in panel.findChildren(QProgressBar) if bar.isVisible())
    assert visible.value() == expected


def test_results_build_one_row_per_step(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    assert panel.state() is ChecklistState.RESULTS
    assert panel.summary() == _SUMMARY
    assert panel.problems() == list(_PROBLEMS)
    assert panel.fix_count() == 4
    assert panel.enabled_fix_count() == 3
    texts = _visible_texts(panel)
    assert {"Shadows", "White Balance", "Rotate", "Sharpen"} <= texts
    assert "The horizon dips left." in texts
    assert "3 of 4 fixes on" in texts
    assert "3/4" in texts
    assert {"On", "Off"} <= texts
    assert _button(panel, "Apply all").isVisible()
    assert [toggle.isChecked() for toggle in _fix_toggles(panel)] == [True, True, True, False]


def test_toggling_a_fix_emits_and_updates_the_count(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)
    counts: list[tuple[int, int]] = []
    panel.fixes_on_changed.connect(lambda on, total: counts.append((on, total)))

    with qtbot.waitSignal(panel.fix_toggled) as blocker:
        qtbot.mouseClick(_fix_toggles(panel)[3], Qt.MouseButton.LeftButton)

    assert blocker.args == [3, True]
    assert panel.enabled_fix_count() == 4
    assert counts == [(4, 4)]
    assert "4 of 4 fixes on" in _visible_texts(panel)


def test_set_fix_enabled_is_silent(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    with qtbot.assertNotEmitted(panel.fix_toggled):
        panel.set_fix_enabled(0, False)

    assert panel.enabled_fix_count() == 2
    assert not _fix_toggles(panel)[0].isChecked()


def test_showing_fix_values_moves_the_sliders_silently(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)
    panel.select_fix(1)
    next(
        b for b in panel.findChildren(QPushButton) if b.text() == "Fine-tune" and b.isVisible()
    ).click()

    with (
        qtbot.assertNotEmitted(panel.strength_changed),
        qtbot.assertNotEmitted(panel.fix_param_changed),
    ):
        panel.show_fix_values(1, {"temperature": 11, "tint": 3}, strength_percent=50)

    assert [slider.value() for slider in _visible_sliders(panel)] == [50, 11, 3]


def test_dragging_a_fix_slider_reports_its_start_and_end(qtbot: QtBot) -> None:
    slider = _visible_sliders(panel := _panel(qtbot, with_results=True))[0].slider

    with qtbot.waitSignal(panel.edit_started):
        slider.setSliderDown(True)
    with qtbot.waitSignal(panel.edit_finished):
        slider.setSliderDown(False)


def test_first_fix_starts_expanded_with_a_strength_slider(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    assert panel.selected_fix() == 0
    sliders = _visible_sliders(panel)
    assert len(sliders) == 1
    assert sliders[0].value() == 100
    assert sliders[0].value_text() == "100%"

    with qtbot.waitSignal(panel.strength_changed) as blocker:
        sliders[0].set_value(60)
    assert blocker.args == [0, 60.0]


def test_clicking_a_row_selects_it_and_clicking_again_collapses(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)
    reason = next(
        label for label in panel.findChildren(QLabel) if label.text() == "The horizon dips left."
    )
    header = reason.parentWidget()
    assert header is not None

    qtbot.mouseClick(header, Qt.MouseButton.LeftButton)
    assert panel.selected_fix() == 2

    qtbot.mouseClick(header, Qt.MouseButton.LeftButton)
    assert panel.selected_fix() is None
    assert _visible_sliders(panel) == []


def test_fine_tune_reveals_param_sliders_seeded_from_the_step(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)
    panel.select_fix(1)
    fine_tune = next(
        b for b in panel.findChildren(QPushButton) if b.text() == "Fine-tune" and b.isVisible()
    )

    fine_tune.click()

    sliders = _visible_sliders(panel)
    # Strength, then the white balance op's two params from the registry.
    assert [slider.value() for slider in sliders] == [100, 22, 6]
    assert [slider.value_text() for slider in sliders] == ["100%", "+22", "+6"]

    with qtbot.waitSignal(panel.fix_param_changed) as blocker:
        sliders[1].set_value(40)
    assert blocker.args == [1, "temperature", 40.0]

    fine_tune.click()
    assert len(_visible_sliders(panel)) == 1


def test_switched_off_fix_disables_its_controls(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    panel.select_fix(3)

    strength = _visible_sliders(panel)[0]
    fine_tune = next(
        b for b in panel.findChildren(QPushButton) if b.text() == "Fine-tune" and b.isVisible()
    )
    assert not strength.isEnabled()
    assert not fine_tune.isEnabled()


def test_footer_buttons_emit_requests(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    with qtbot.waitSignal(panel.apply_all_requested):
        _button(panel, "Apply all").click()
    with qtbot.waitSignal(panel.reset_requested):
        _button(panel, "Reset to AI suggestion").click()


def test_new_results_replace_the_old_rows(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    panel.set_results("Looks good.", [], _STEPS[:1])

    assert panel.fix_count() == 1
    assert panel.problems() == []
    assert panel.selected_fix() == 0
    assert "1 of 1 fixes on" in _visible_texts(panel)


def test_results_without_fixes_select_nothing(qtbot: QtBot) -> None:
    panel = _panel(qtbot)

    panel.set_results("Nothing to fix.", [], [])

    assert panel.fix_count() == 0
    assert panel.selected_fix() is None
    assert "0 of 0 fixes on" not in _visible_texts(panel)
    assert not _button(panel, "Apply all").isVisible()


def test_unknown_op_raises_and_keeps_existing_rows(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    with pytest.raises(UnknownOpError):
        panel.set_results("Bad", [], [Step(op="no_such_op", source="ai")])

    assert panel.fix_count() == 4


def test_select_fix_out_of_range_raises(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    with pytest.raises(IndexError, match="No fix at index 9"):
        panel.select_fix(9)


def test_leaving_results_hides_rows_and_footer(qtbot: QtBot) -> None:
    panel = _panel(qtbot, with_results=True)

    panel.set_state(ChecklistState.ANALYZING)

    assert not _button(panel, "Apply all").isVisible()
    assert "Shadows" not in _visible_texts(panel)
    assert "3 of 4 fixes on" not in _visible_texts(panel)
