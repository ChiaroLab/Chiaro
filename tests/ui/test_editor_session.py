"""EditorSession preview scheduling (job lifetime)."""

from pathlib import Path

import shiboken6
from PySide6.QtCore import Qt, QThread, QThreadPool
from PySide6.QtGui import QPixmap
from pytestqt.qtbot import QtBot

from photoai.core.image_io import load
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
