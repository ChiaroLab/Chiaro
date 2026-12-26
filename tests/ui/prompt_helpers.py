"""Stand-in for the user's answer to the unsaved-edits prompt."""

from collections.abc import Callable
from dataclasses import dataclass, field

from PySide6.QtWidgets import QMessageBox


@dataclass
class UnsavedEditsPrompt:
    """Records each prompt and gives the chosen answer."""

    answer: QMessageBox.StandardButton = QMessageBox.StandardButton.Discard
    shown: list[str] = field(default_factory=list)

    def as_exec(self) -> Callable[[QMessageBox], QMessageBox.StandardButton]:
        """Return a replacement for ``QMessageBox.exec``."""

        def exec_(box: QMessageBox) -> QMessageBox.StandardButton:
            self.shown.append(box.text())
            return self.answer

        return exec_
