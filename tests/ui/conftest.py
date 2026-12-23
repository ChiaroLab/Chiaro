"""Shared fixtures for UI tests."""

import pytest
from prompt_helpers import UnsavedEditsPrompt
from PySide6.QtWidgets import QMessageBox


@pytest.fixture(autouse=True)
def unsaved_edits_prompt(monkeypatch: pytest.MonkeyPatch) -> UnsavedEditsPrompt:
    """Answer the prompt, which would otherwise block when a test's window closes."""
    prompt = UnsavedEditsPrompt()
    monkeypatch.setattr(QMessageBox, "exec", prompt.as_exec())
    return prompt
