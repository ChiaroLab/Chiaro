"""pytest-qt: adjustments panel updates the recipe."""

from pytestqt.qtbot import QtBot

from photoai.ui.main_window import MainWindow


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
