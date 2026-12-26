"""Analyzing a photo from the checklist and switching the suggested fixes on and off."""

from collections.abc import Callable
from pathlib import Path

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QPushButton
from pytestqt.qtbot import QtBot

from photoai.analysis.diagnose import Diagnosis, Problem
from photoai.config import load_config, reset_config
from photoai.core.image_io import ImageData
from photoai.core.recipe import Recipe, Step
from photoai.ui import workers
from photoai.ui.main_window import MainWindow
from photoai.ui.panels.ai_checklist import ChecklistState
from photoai.ui.widgets.check_toggle import CheckToggle
from photoai.ui.widgets.slider import LabeledSlider

# A smooth dark gradient is too dark and has no fine detail.
_EXPOSURE, _SHARPEN = 0, 1


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    main_window = MainWindow()

    def drain_jobs(closing: MainWindow) -> None:
        session = closing.session
        qtbot.waitUntil(
            lambda: (
                not (
                    session._debounce.isActive()
                    or session._render_running
                    or session._pending_render
                    or closing._fix_suggestions._inflight
                )
            ),
            timeout=10_000,
        )

    qtbot.addWidget(main_window, before_close_func=drain_jobs)
    main_window.show()
    qtbot.waitExposed(main_window)
    return main_window


def _gradient(darkest: float, brightest: float) -> ImageData:
    ramp = np.linspace(darkest, brightest, 300, dtype=np.float32)
    return ImageData(pixels=np.repeat(np.tile(ramp, (200, 1))[..., None], 3, axis=2))


def _good_photo() -> ImageData:
    """Coarse gray tiles: bright and dark tones, sharp edges and flat areas without noise."""
    tiles = np.random.default_rng(seed=0).uniform(0.1, 0.9, (20, 30)).astype(np.float32)
    luma = tiles.repeat(10, axis=0).repeat(10, axis=1)
    return ImageData(pixels=np.repeat(luma[..., None], 3, axis=2))


def _button(window: MainWindow, text: str) -> QPushButton:
    return next(b for b in window._checklist.findChildren(QPushButton) if b.text() == text)


def _analyze(qtbot: QtBot, window: MainWindow, image: ImageData) -> None:
    window.set_image(image)
    _button(window, "Analyze photo").click()
    qtbot.waitUntil(lambda: window._checklist.state() is ChecklistState.RESULTS, timeout=10_000)


def _toggle(qtbot: QtBot, window: MainWindow, index: int) -> None:
    toggles = [
        toggle
        for toggle in window._checklist.findChildren(CheckToggle)
        if toggle.focusPolicy() != Qt.FocusPolicy.NoFocus
    ]
    qtbot.mouseClick(toggles[index], Qt.MouseButton.LeftButton)


def _step(window: MainWindow, op: str) -> Step:
    return next(step for step in window.session.recipe.steps if step.op == op)


def _strength(window: MainWindow) -> LabeledSlider:
    return next(s for s in window._checklist.findChildren(LabeledSlider) if s.isVisible())


@pytest.fixture
def analyzed(qtbot: QtBot, window: MainWindow) -> MainWindow:
    _analyze(qtbot, window, _gradient(0.0, 0.25))
    return window


def test_the_checklist_is_visible_and_can_analyze(window: MainWindow) -> None:
    assert window._checklist.isVisible()

    window.set_image(_gradient(0.0, 0.25))

    assert _button(window, "Analyze photo").isEnabled()


def test_analysis_lists_fixes_without_changing_the_photo(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_gradient(0.0, 0.25))
    before = window.session.recipe

    _analyze(qtbot, window, _gradient(0.0, 0.25))

    assert window._checklist.problems() == ["Too dark", "Blurry"]
    assert window._checklist.summary() == "Found 2 problems."
    assert window._checklist.fix_count() == 2
    assert window._checklist.enabled_fix_count() == 0
    assert window.session.recipe == before
    assert not window.session.can_undo


def test_a_good_photo_has_no_problems(qtbot: QtBot, window: MainWindow) -> None:
    _analyze(qtbot, window, _good_photo())

    assert window._checklist.summary() == "No problems found."
    assert window._checklist.fix_count() == 0
    assert not _button(window, "Apply all").isVisible()


def test_noise_is_reported_without_a_fix(qtbot: QtBot, window: MainWindow) -> None:
    noisy = _good_photo()
    noise = np.random.default_rng(seed=1).normal(0.0, 0.04, noisy.pixels.shape[:2])
    pixels = np.clip(noisy.pixels + noise[..., None], 0.0, 1.0).astype(np.float32)

    _analyze(qtbot, window, ImageData(pixels=pixels))

    assert window._checklist.problems() == ["Noise"]
    assert window._checklist.summary() == "Found 1 problem. Chiaro can't reduce noise yet."
    assert window._checklist.fix_count() == 0


def test_switching_a_fix_on_moves_the_sliders(qtbot: QtBot, analyzed: MainWindow) -> None:
    _toggle(qtbot, analyzed, _EXPOSURE)

    exposure = _step(analyzed, "exposure")
    assert exposure.source == "ai"
    assert exposure.params["ev"] > 1.0
    slider = analyzed._adjustments_panel.slider_for("exposure", "ev")
    assert slider.value() > slider.default_ticks
    assert _step(analyzed, "sharpen").params["amount"] == 0.0
    assert analyzed._fixes_label.text() == "1 of 2 fixes on"


def test_switching_a_fix_off_restores_the_values_from_before(
    qtbot: QtBot, analyzed: MainWindow
) -> None:
    analyzed.session.set_param("exposure", "ev", 0.5)
    before = _step(analyzed, "exposure")

    _toggle(qtbot, analyzed, _EXPOSURE)
    assert _step(analyzed, "exposure") != before
    _toggle(qtbot, analyzed, _EXPOSURE)

    assert _step(analyzed, "exposure") == before


def test_apply_all_is_one_undo_step_that_the_checklist_follows(
    qtbot: QtBot, analyzed: MainWindow
) -> None:
    _button(analyzed, "Apply all").click()
    assert analyzed._checklist.enabled_fix_count() == 2

    analyzed._undo_action.trigger()
    assert analyzed._checklist.enabled_fix_count() == 0
    assert not analyzed.session.can_undo

    analyzed._redo_action.trigger()
    assert analyzed._checklist.enabled_fix_count() == 2


def test_apply_all_keeps_the_tuning_of_fixes_that_are_on(
    qtbot: QtBot, analyzed: MainWindow
) -> None:
    _toggle(qtbot, analyzed, _EXPOSURE)
    _strength(analyzed).set_value(50)
    tuned = _step(analyzed, "exposure")

    _button(analyzed, "Apply all").click()

    assert _step(analyzed, "exposure") == tuned
    assert _step(analyzed, "sharpen").source == "ai"


def test_strength_scales_the_fix_and_reset_restores_it(qtbot: QtBot, analyzed: MainWindow) -> None:
    _toggle(qtbot, analyzed, _EXPOSURE)
    suggested_ev = _step(analyzed, "exposure").params["ev"]

    _strength(analyzed).set_value(50)
    assert _step(analyzed, "exposure").params["ev"] == pytest.approx(suggested_ev / 2)
    assert _strength(analyzed).value() == 50

    _button(analyzed, "Reset to AI suggestion").click()
    assert _step(analyzed, "exposure").params["ev"] == pytest.approx(suggested_ev)
    assert _strength(analyzed).value() == 100
    assert _step(analyzed, "sharpen").source == "user"


def test_a_strength_drag_is_one_undo_step(qtbot: QtBot, analyzed: MainWindow) -> None:
    _toggle(qtbot, analyzed, _EXPOSURE)
    applied = _step(analyzed, "exposure")
    slider = _strength(analyzed).slider

    slider.setSliderDown(True)
    slider.setValue(80)
    slider.setValue(60)
    slider.setSliderDown(False)
    analyzed._undo_action.trigger()

    assert _step(analyzed, "exposure") == applied
    assert _strength(analyzed).value() == 100


def test_fine_tuning_changes_one_param_of_the_fix(qtbot: QtBot, analyzed: MainWindow) -> None:
    _toggle(qtbot, analyzed, _SHARPEN)
    radius = _step(analyzed, "sharpen").params["radius"]

    analyzed._checklist.fix_param_changed.emit(_SHARPEN, "amount", 20.0)

    assert _step(analyzed, "sharpen").params == {"amount": 20.0, "radius": radius}
    assert analyzed._checklist.enabled_fix_count() == 1


def test_the_checklist_follows_the_adjust_panel(qtbot: QtBot, analyzed: MainWindow) -> None:
    _toggle(qtbot, analyzed, _EXPOSURE)
    suggested_ev = _step(analyzed, "exposure").params["ev"]

    analyzed.session.set_param("exposure", "ev", suggested_ev / 4)

    assert _strength(analyzed).value() == 25


def test_a_straighten_fix_recalculates_the_crop_preset(window: MainWindow) -> None:
    window.set_image(_good_photo())
    window._apply_crop_preset("1:1")
    window._adjustments_panel.show_crop_preset("1:1")
    crop = _step(window, "crop").params

    window._apply_steps([Step(op="rotate", params={"angle": 10.0}, source="ai")])

    assert _step(window, "crop").params != crop
    window._undo_action.trigger()
    assert _step(window, "crop").params == crop
    assert _step(window, "rotate").params["angle"] == 0.0


def test_a_fix_from_saved_edits_is_shown_as_on(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_gradient(0.0, 0.25))
    window.session.set_recipe(
        Recipe(
            steps=[
                step.model_copy(update={"params": {"ev": 1.0}, "source": "ai"})
                if step.op == "exposure"
                else step
                for step in window.session.recipe.steps
            ]
        )
    )

    _button(window, "Analyze photo").click()
    qtbot.waitUntil(lambda: window._checklist.state() is ChecklistState.RESULTS, timeout=10_000)
    assert window._checklist.enabled_fix_count() == 1
    _toggle(qtbot, window, _EXPOSURE)

    assert _step(window, "exposure").params["ev"] == 0.0


def _after_analysis_jobs(qtbot: QtBot, window: MainWindow) -> None:
    qtbot.waitUntil(lambda: not window._fix_suggestions._inflight, timeout=10_000)


@pytest.mark.parametrize(
    "interrupt",
    [
        lambda window: _button(window, "Cancel").click(),
        lambda window: window.set_image(_good_photo()),
    ],
    ids=["cancel", "new-photo"],
)
def test_an_interrupted_analysis_shows_no_results(
    qtbot: QtBot, window: MainWindow, interrupt: Callable[[MainWindow], None]
) -> None:
    window.set_image(_gradient(0.0, 0.25))
    _button(window, "Analyze photo").click()
    assert window._checklist.state() is ChecklistState.ANALYZING

    interrupt(window)
    _after_analysis_jobs(qtbot, window)

    assert window._checklist.state() is ChecklistState.LOADED


def test_a_new_photo_forgets_the_old_suggestions(qtbot: QtBot, analyzed: MainWindow) -> None:
    _toggle(qtbot, analyzed, _EXPOSURE)

    analyzed.set_image(_good_photo())

    assert analyzed._checklist.state() is ChecklistState.LOADED
    assert _step(analyzed, "exposure").source == "user"
    assert analyzed._fixes_label.text() == ""


def test_a_failed_analysis_is_reported_and_can_be_retried(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    messages: list[str] = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: messages.append(args[2]))

    def fail(_: object) -> None:
        raise ValueError("broken")

    monkeypatch.setattr(workers, "compute_metrics", fail)
    window.set_image(_gradient(0.0, 0.25))

    _button(window, "Analyze photo").click()
    qtbot.waitUntil(lambda: bool(messages), timeout=10_000)

    assert messages == ["broken"]
    assert window._checklist.state() is ChecklistState.LOADED


def test_strength_keeps_a_fine_tuned_param(qtbot: QtBot, analyzed: MainWindow) -> None:
    _toggle(qtbot, analyzed, _SHARPEN)
    amount = _step(analyzed, "sharpen").params["amount"]
    analyzed._checklist.fix_param_changed.emit(_SHARPEN, "radius", 0.8)

    analyzed._checklist.strength_changed.emit(_SHARPEN, 50.0)

    params = _step(analyzed, "sharpen").params
    assert params == pytest.approx({"amount": amount / 2, "radius": 0.8})


def _analyze_with_suggestion(
    qtbot: QtBot,
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
    problem: Problem,
    step: Step,
) -> None:
    diagnosis = Diagnosis(problem=problem, severity=0.5, evidence={}, suggested_steps=[step])
    monkeypatch.setattr(workers, "diagnose", lambda *_args, **_kwargs: [diagnosis])
    _button(window, "Analyze photo").click()
    qtbot.waitUntil(lambda: window._checklist.state() is ChecklistState.RESULTS, timeout=10_000)


def _angle(window: MainWindow) -> float:
    return _step(window, "rotate").params["angle"]


_STRAIGHTEN = Step(op="rotate", params={"angle": 3.0}, source="ai")


@pytest.mark.parametrize(
    ("angle_before", "straightened"),
    [(0.0, 3.0), (2.0, 3.0), (90.0, 93.0), (-90.0, -87.0), (180.0, -177.0)],
)
def test_straightening_keeps_quarter_turns(
    qtbot: QtBot,
    window: MainWindow,
    monkeypatch: pytest.MonkeyPatch,
    angle_before: float,
    straightened: float,
) -> None:
    window.set_image(_good_photo())
    window.session.set_param("rotate", "angle", angle_before)
    _analyze_with_suggestion(qtbot, window, monkeypatch, Problem.TILT, _STRAIGHTEN)

    _button(window, "Apply all").click()
    assert _angle(window) == pytest.approx(straightened)
    assert _strength(window).value() == 100

    _button(window, "Reset to AI suggestion").click()
    assert _angle(window) == pytest.approx(straightened)

    _toggle(qtbot, window, 0)
    assert _angle(window) == angle_before


def test_strength_scales_only_the_tilt_of_a_turned_photo(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.set_image(_good_photo())
    window.session.set_param("rotate", "angle", 90.0)
    _analyze_with_suggestion(qtbot, window, monkeypatch, Problem.TILT, _STRAIGHTEN)
    _toggle(qtbot, window, 0)

    _strength(window).set_value(50)

    assert _angle(window) == pytest.approx(91.5)
    assert _strength(window).value() == 50


def test_switching_off_a_saved_straighten_fix_keeps_the_quarter_turn(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.set_image(_good_photo())
    saved = _STRAIGHTEN.model_copy(update={"params": {"angle": 93.0}})
    window.session.replace_steps([saved])
    _analyze_with_suggestion(qtbot, window, monkeypatch, Problem.TILT, _STRAIGHTEN)

    _toggle(qtbot, window, 0)

    assert _angle(window) == 90.0


def test_apply_all_leaves_a_possible_color_tint_to_the_user(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.set_image(_good_photo())
    warmer = Step(op="white_balance", params={"temperature": 40.0, "tint": 0.0}, source="ai")
    _analyze_with_suggestion(qtbot, window, monkeypatch, Problem.COLOR_CAST, warmer)

    _button(window, "Apply all").click()
    assert _step(window, "white_balance").params["temperature"] == 0.0

    _toggle(qtbot, window, 0)
    assert _step(window, "white_balance").params["temperature"] == 40.0
    _button(window, "Apply all").click()
    assert _step(window, "white_balance").params["temperature"] == 40.0


def test_the_preview_size_setting_does_not_change_the_analysis(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "photoai.toml").write_text(
        "[pipeline]\npreview_long_edge = 800\n", encoding="utf-8"
    )
    analyzed_shapes: list[tuple[int, ...]] = []
    preview_scales: list[float] = []
    monkeypatch.setattr(workers, "compute_metrics", lambda img: analyzed_shapes.append(img.shape))
    monkeypatch.setattr(
        workers,
        "diagnose",
        lambda _metrics, *, preview_scale: preview_scales.append(preview_scale) or [],
    )
    load_config(cwd=tmp_path, environ={})
    try:
        workers.AnalyzeJob(ImageData(pixels=np.zeros((1600, 3200, 3), dtype=np.float32))).run()
    finally:
        reset_config()

    assert analyzed_shapes == [(800, 1600, 3)]
    assert preview_scales == [0.5]
