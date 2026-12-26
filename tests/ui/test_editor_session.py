"""EditorSession preview scheduling (job lifetime)."""

from pathlib import Path
from threading import Event

import numpy as np
import pytest
import shiboken6
from PySide6.QtCore import Qt, QThread, QThreadPool
from PySide6.QtGui import QPixmap
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData, load
from photoai.core.pipeline import Renderer
from photoai.core.recipe import Step
from photoai.ui import workers
from photoai.ui.editor_session import EditorSession

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "images" / "01_good.jpg"


def test_preview_pixmaps_are_built_on_the_main_thread(qtbot: QtBot) -> None:
    session = EditorSession()
    threads: list[QThread] = []
    session.preview_ready.connect(
        lambda *_: threads.append(QThread.currentThread()), Qt.ConnectionType.DirectConnection
    )

    with qtbot.waitSignal(session.preview_ready, timeout=10_000):
        session.set_source(load(_FIXTURE))

    assert threads == [session.thread()]


def test_set_source_emits_preview_ready(qtbot: QtBot) -> None:
    session = EditorSession()
    data = load(_FIXTURE)

    with qtbot.waitSignal(session.preview_ready, timeout=10_000) as blocker:
        session.set_source(data)

    before, after = blocker.args
    assert isinstance(before, QPixmap)
    assert isinstance(after, QPixmap)
    assert not before.isNull()
    assert not after.isNull()
    assert before.size() == after.size()


def _ev(session: EditorSession) -> float:
    step = next(s for s in session.recipe.steps if s.op == "exposure")
    return step.params["ev"]


def test_each_set_param_outside_a_group_is_one_undo_step(qtbot: QtBot) -> None:
    session = EditorSession()

    session.set_param("exposure", "ev", 0.5)
    session.set_param("exposure", "ev", 1.0)
    session.undo()

    assert _ev(session) == 0.5


def test_a_group_of_changes_is_one_undo_step(qtbot: QtBot) -> None:
    session = EditorSession()

    with session.edit_group():
        session.set_param("exposure", "ev", 0.5)
        session.set_param("exposure", "ev", 1.0)
        session.set_param("contrast", "amount", 20.0)
    session.undo()

    assert _ev(session) == 0.0
    assert not session.can_undo


def test_nested_groups_commit_once_when_the_outermost_ends(qtbot: QtBot) -> None:
    session = EditorSession()

    session.begin_edit()
    session.begin_edit()
    session.set_param("exposure", "ev", 1.0)
    session.end_edit()
    assert not session.can_undo
    session.end_edit()

    assert session.can_undo


def test_undo_and_redo_restore_the_recipe_and_announce_it(qtbot: QtBot) -> None:
    session = EditorSession()
    session.set_param("exposure", "ev", 1.0)

    with qtbot.waitSignal(session.recipe_changed):
        session.undo()
    assert _ev(session) == 0.0

    with qtbot.waitSignal(session.recipe_changed):
        session.redo()
    assert _ev(session) == 1.0


def test_history_changed_reports_availability(qtbot: QtBot) -> None:
    session = EditorSession()

    with qtbot.waitSignal(session.history_changed) as blocker:
        session.set_param("exposure", "ev", 1.0)
    assert blocker.args == [True, False]

    with qtbot.waitSignal(session.history_changed) as blocker:
        session.undo()
    assert blocker.args == [False, True]


def test_reset_history_makes_the_current_recipe_the_baseline(qtbot: QtBot) -> None:
    session = EditorSession()
    session.set_param("exposure", "ev", 1.0)

    session.reset_history()

    assert not session.can_undo
    assert _ev(session) == 1.0


def test_set_recipe_replaces_recipe_and_emits(qtbot: QtBot) -> None:
    session = EditorSession()
    replacement = session.recipe.model_copy(
        update={
            "steps": [
                s.model_copy(update={"params": {**s.params, "ev": 0.5}})
                if s.op == "exposure"
                else s
                for s in session.recipe.steps
            ]
        }
    )

    with qtbot.waitSignal(session.recipe_changed):
        session.set_recipe(replacement)

    assert _ev(session) == 0.5


def test_set_recipe_clears_undo_history(qtbot: QtBot) -> None:
    session = EditorSession()
    session.set_param("exposure", "ev", 1.0)
    assert session.can_undo

    session.set_recipe(session.recipe)

    assert not session.can_undo


def test_reset_recipe_restores_defaults(qtbot: QtBot) -> None:
    session = EditorSession()
    session.set_param("exposure", "ev", 1.0)

    session.reset_recipe()

    assert _ev(session) == 0.0
    assert not session.can_undo


def test_preview_finishing_after_the_session_is_deleted_is_ignored(qtbot: QtBot) -> None:
    session = EditorSession()
    session.set_source(load(_FIXTURE))
    qtbot.waitUntil(lambda: session._render_running, timeout=5000)

    with qtbot.captureExceptions() as exceptions:
        shiboken6.delete(session)
        QThreadPool.globalInstance().waitForDone()
        qtbot.wait(50)  # deliver the finished signal

    assert exceptions == []


def _large_photo() -> ImageData:
    return ImageData(pixels=np.full((900, 1800, 3), 0.25, dtype=np.float32))


def _session_with_preview(qtbot: QtBot) -> EditorSession:
    session = EditorSession()
    with qtbot.waitSignal(session.preview_ready, timeout=10_000):
        session.set_source(_large_photo())
    return session


def _red(pixmap: QPixmap) -> int:
    return pixmap.toImage().pixelColor(5, 5).red()


def test_full_detail_renders_the_whole_photo(qtbot: QtBot) -> None:
    session = _session_with_preview(qtbot)

    with qtbot.waitSignal(session.full_ready, timeout=10_000) as blocker:
        session.set_full_detail(True)

    before, after = blocker.args
    assert before.size().toTuple() == after.size().toTuple() == (1800, 900)


def test_full_detail_follows_edits(qtbot: QtBot) -> None:
    session = _session_with_preview(qtbot)
    with qtbot.waitSignal(session.full_ready, timeout=10_000):
        session.set_full_detail(True)

    with qtbot.waitSignal(session.full_ready, timeout=10_000) as blocker:
        session.set_param("exposure", "ev", 1.0)

    before, after = blocker.args
    assert _red(before) == 64
    assert _red(after) > 80


def test_no_full_render_unless_wanted(qtbot: QtBot) -> None:
    session = _session_with_preview(qtbot)
    session.set_full_detail(True)
    session.set_full_detail(False)

    with qtbot.assertNotEmitted(session.full_ready, wait=600):
        session.set_param("exposure", "ev", 1.0)


@pytest.mark.parametrize("change", ["edit", "zoom out and in"])
def test_outdated_full_render_is_replaced(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    session = _session_with_preview(qtbot)
    started, proceed = Event(), Event()
    full_renders: list[float] = []

    class HeldRenderer(Renderer):
        def render(self, img, recipe, *, preview=True):
            full_renders.append(recipe.steps[0].params["ev"])
            started.set()
            proceed.wait(5)
            return super().render(img, recipe, preview=preview)

    monkeypatch.setattr(workers, "Renderer", HeldRenderer)
    results: list[tuple[QPixmap, QPixmap]] = []
    session.full_ready.connect(lambda before, after: results.append((before, after)))
    session.set_full_detail(True)
    qtbot.waitUntil(started.is_set, timeout=5000)

    if change == "edit":
        session.set_param("exposure", "ev", 1.0)
    else:
        session.set_full_detail(False)
        session.set_full_detail(True)
    qtbot.wait(500)  # let the next full render become due while the first is running
    proceed.set()
    qtbot.waitUntil(lambda: len(results) > 0, timeout=10_000)
    qtbot.wait(100)

    assert len(full_renders) == 2
    assert len(results) == 1
    assert not results[0][0].isNull()
    assert (_red(results[0][1]) > 80) == (change == "edit")


def test_failed_full_render_is_reported(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> None:
    session = _session_with_preview(qtbot)

    class FailingRenderer(Renderer):
        def render(self, img, recipe, *, preview=True):
            raise MemoryError("no memory left")

    monkeypatch.setattr(workers, "Renderer", FailingRenderer)

    with qtbot.waitSignal(session.error, timeout=5000) as blocker:
        session.set_full_detail(True)

    assert blocker.args == ["no memory left"]


def test_full_render_finishing_after_the_session_is_deleted_is_ignored(qtbot: QtBot) -> None:
    session = _session_with_preview(qtbot)
    session.set_full_detail(True)
    qtbot.waitUntil(lambda: session._full_running, timeout=5000)

    with qtbot.captureExceptions() as exceptions:
        shiboken6.delete(session)
        QThreadPool.globalInstance().waitForDone()
        qtbot.wait(50)  # deliver the finished signal

    assert exceptions == []


def test_replacing_steps_is_one_undo_step_and_keeps_the_others(qtbot: QtBot) -> None:
    session = EditorSession()
    session.set_param("saturation", "amount", 10.0)
    order = [step.op for step in session.recipe.steps]

    session.replace_steps(
        [
            Step(op="contrast", params={"amount": 500.0}, source="ai"),
            Step(op="exposure", params={"ev": 1.0}, source="ai"),
        ]
    )

    by_op = {step.op: step for step in session.recipe.steps}
    assert [step.op for step in session.recipe.steps] == order
    assert by_op["exposure"].params == {"ev": 1.0}
    assert by_op["exposure"].source == "ai"
    assert by_op["contrast"].params == {"amount": 100.0}  # clamped
    assert by_op["saturation"].params == {"amount": 10.0}

    session.undo()
    by_op = {step.op: step for step in session.recipe.steps}
    assert by_op["exposure"].params == {"ev": 0.0}
    assert by_op["contrast"].params == {"amount": 0.0}
    assert by_op["saturation"].params == {"amount": 10.0}


def test_replacing_a_step_that_is_not_in_the_recipe_raises(qtbot: QtBot) -> None:
    with pytest.raises(KeyError, match="no_such_op"):
        EditorSession().replace_steps([Step(op="no_such_op")])
