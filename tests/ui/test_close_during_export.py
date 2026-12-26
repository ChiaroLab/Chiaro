"""Closing the window while an export is still being written."""

from collections.abc import Iterator
from pathlib import Path
from threading import Event

import numpy as np
import pytest
from prompt_helpers import UnsavedEditsPrompt
from PySide6.QtWidgets import QMessageBox
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData
from photoai.ui import workers
from photoai.ui.export_dialog import ExportOptions
from photoai.ui.main_window import MainWindow

_TIMEOUT_MS = 5000
_OPTIONS = ExportOptions(name="export", suffix=".png", quality=95)


@pytest.fixture
def finish_export(monkeypatch: pytest.MonkeyPatch) -> Iterator[Event]:
    """Hold every export until the event is set."""
    event = Event()
    save = workers.save

    def held_save(*args, **kwargs) -> None:
        event.wait(_TIMEOUT_MS / 1000)
        save(*args, **kwargs)

    monkeypatch.setattr(workers, "save", held_save)
    yield event
    event.set()


def _exporting_window(qtbot: QtBot, target: Path) -> MainWindow:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_image(
        ImageData(pixels=np.full((16, 24, 3), 0.5, dtype=np.float32)), target.with_name("p.png")
    )
    window.show()
    window._start_save(target, _OPTIONS)
    return window


def test_window_closes_once_the_export_is_written(
    qtbot: QtBot, tmp_path: Path, finish_export: Event
) -> None:
    target = tmp_path / "export.png"
    window = _exporting_window(qtbot, target)

    assert not window.close()
    assert window.isVisible()
    assert "close" in window._toast.text()

    finish_export.set()
    qtbot.waitUntil(lambda: not window.isVisible(), timeout=_TIMEOUT_MS)
    assert target.is_file()


def test_failed_export_is_reported_and_keeps_the_window_open(
    qtbot: QtBot, tmp_path: Path, finish_export: Event, monkeypatch: pytest.MonkeyPatch
) -> None:
    errors: list[str] = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: errors.append(args[2]))
    window = _exporting_window(qtbot, tmp_path / "missing" / "export.png")
    assert not window.close()

    finish_export.set()
    qtbot.waitUntil(lambda: len(errors) == 1, timeout=_TIMEOUT_MS)

    assert window.isVisible()
    window._start_save(tmp_path / "export.png", _OPTIONS)
    qtbot.waitUntil(lambda: window._toast.text() == "Exported export.png", timeout=_TIMEOUT_MS)
    assert window.isVisible()


def test_unsaved_edits_are_asked_about_once_after_the_export(
    qtbot: QtBot, tmp_path: Path, finish_export: Event, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    window = _exporting_window(qtbot, tmp_path / "export.png")
    window.session.set_param("exposure", "ev", 1.0)

    assert not window.close()
    assert unsaved_edits_prompt.shown == []

    finish_export.set()
    qtbot.waitUntil(lambda: not window.isVisible(), timeout=_TIMEOUT_MS)
    assert len(unsaved_edits_prompt.shown) == 1
