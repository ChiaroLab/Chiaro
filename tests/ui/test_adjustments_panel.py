"""pytest-qt: adjustments panel updates the recipe."""

from pytestqt.qtbot import QtBot

from photoai.core.recipe import Recipe
from photoai.ui.editor_session import EditorSession
from photoai.ui.main_window import MainWindow
from photoai.ui.panels.adjustments import AdjustmentsPanel


def test_moving_exposure_slider_changes_recipe(qtbot: QtBot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    exposure_step = next(s for s in window.session.recipe.steps if s.op == "exposure")
    assert exposure_step.params["ev"] == 0.0

    slider = window._adjustments_panel.slider_for("exposure", "ev")
    # ticks = round((value - min) / step); 0.5 → (0.5 - (-3)) / 0.1 = 35
    slider.setValue(35)

    exposure_step = next(s for s in window.session.recipe.steps if s.op == "exposure")
    assert exposure_step.params["ev"] == 0.5


def test_dragging_a_slider_brackets_the_edit(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)
    slider = panel.slider_for("exposure", "ev")

    with qtbot.waitSignal(panel.edit_started):
        slider.setSliderDown(True)
    with qtbot.waitSignal(panel.edit_finished):
        slider.setSliderDown(False)


def test_show_recipe_moves_sliders_without_reporting_changes(qtbot: QtBot) -> None:
    panel = AdjustmentsPanel()
    qtbot.addWidget(panel)
    recipe = _recipe_with(exposure_ev=0.5)
    reported: list[tuple[str, str, float]] = []
    panel.param_changed.connect(lambda op, name, value: reported.append((op, name, value)))

    panel.show_recipe(recipe)

    # ticks = round((value - min) / step); 0.5 -> (0.5 - (-3)) / 0.1 = 35
    assert panel.slider_for("exposure", "ev").value() == 35
    assert reported == []


def test_undoing_a_drag_in_one_step_moves_the_slider_back(qtbot: QtBot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    slider = window._adjustments_panel.slider_for("exposure", "ev")

    slider.setSliderDown(True)
    slider.setValue(10)
    slider.setValue(35)
    slider.setSliderDown(False)
    window.session.undo()

    assert slider.value() == slider.default_ticks
    assert not window.session.can_undo


def _recipe_with(exposure_ev: float) -> Recipe:
    session = EditorSession()
    session.set_param("exposure", "ev", exposure_ev)
    return session.recipe
