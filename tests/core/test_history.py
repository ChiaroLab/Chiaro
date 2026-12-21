"""Undo/redo stack of recipe snapshots."""

from photoai.core.history import MAX_HISTORY_ENTRIES, History
from photoai.core.recipe import Recipe, Step


def _recipe(ev: float) -> Recipe:
    return Recipe(steps=[Step(op="exposure", params={"ev": ev})])


def test_undo_and_redo_walk_the_committed_recipes() -> None:
    history = History(_recipe(0.0))
    history.commit(_recipe(1.0))
    history.commit(_recipe(2.0))

    assert history.undo() == _recipe(1.0)
    assert history.undo() == _recipe(0.0)
    assert history.redo() == _recipe(1.0)
    assert history.current == _recipe(1.0)


def test_undo_and_redo_report_availability() -> None:
    history = History(_recipe(0.0))
    assert not history.can_undo
    assert not history.can_redo

    history.commit(_recipe(1.0))
    assert history.can_undo
    assert not history.can_redo

    history.undo()
    assert not history.can_undo
    assert history.can_redo


def test_undo_at_the_start_and_redo_at_the_end_return_none() -> None:
    history = History(_recipe(0.0))

    assert history.undo() is None
    assert history.redo() is None
    assert history.current == _recipe(0.0)


def test_commit_after_undo_drops_the_redo_tail() -> None:
    history = History(_recipe(0.0))
    history.commit(_recipe(1.0))
    history.undo()

    history.commit(_recipe(5.0))

    assert not history.can_redo
    assert history.undo() == _recipe(0.0)


def test_committing_the_current_recipe_adds_no_entry() -> None:
    history = History(_recipe(0.0))

    history.commit(_recipe(0.0))

    assert not history.can_undo


def test_oldest_entries_are_dropped_beyond_the_cap() -> None:
    history = History(_recipe(0.0))
    for index in range(1, MAX_HISTORY_ENTRIES + 10):
        history.commit(_recipe(float(index)))

    undone = 0
    while history.undo() is not None:
        undone += 1

    assert undone == MAX_HISTORY_ENTRIES - 1


def test_reset_makes_the_recipe_the_only_entry() -> None:
    history = History(_recipe(0.0))
    history.commit(_recipe(1.0))

    history.reset(_recipe(3.0))

    assert history.current == _recipe(3.0)
    assert not history.can_undo
    assert not history.can_redo
