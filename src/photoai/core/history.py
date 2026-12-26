"""Undo/redo stack of recipe snapshots."""

from typing import Final

from photoai.core.recipe import Recipe

MAX_HISTORY_ENTRIES: Final = 100


class History:
    """Linear stack of recipes with a cursor; committing after an undo drops the redo tail."""

    def __init__(self, initial: Recipe) -> None:
        self._entries: list[Recipe] = [initial]
        self._cursor = 0

    @property
    def current(self) -> Recipe:
        """Recipe at the cursor."""
        return self._entries[self._cursor]

    @property
    def can_undo(self) -> bool:
        return self._cursor > 0

    @property
    def can_redo(self) -> bool:
        return self._cursor < len(self._entries) - 1

    def commit(self, recipe: Recipe) -> None:
        """Record ``recipe`` as the new current state; ignored when nothing changed."""
        if recipe == self.current:
            return
        del self._entries[self._cursor + 1 :]
        self._entries.append(recipe)
        if len(self._entries) > MAX_HISTORY_ENTRIES:
            del self._entries[0]
        self._cursor = len(self._entries) - 1

    def undo(self) -> Recipe | None:
        """Step back and return the restored recipe, or None at the oldest entry."""
        if not self.can_undo:
            return None
        self._cursor -= 1
        return self.current

    def redo(self) -> Recipe | None:
        """Step forward and return the restored recipe, or None at the newest entry."""
        if not self.can_redo:
            return None
        self._cursor += 1
        return self.current

    def reset(self, recipe: Recipe) -> None:
        """Forget all entries and start again from ``recipe``."""
        self._entries = [recipe]
        self._cursor = 0
