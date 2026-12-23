"""Prompt that protects unsaved edits when closing the window or opening another photo."""

from pathlib import Path

import numpy as np
import pytest
from prompt_helpers import UnsavedEditsPrompt
from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDropEvent
from PySide6.QtWidgets import QFileDialog, QMessageBox
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData, save
from photoai.core.sidecar import load_recipe, sidecar_path
from photoai.ui.main_window import MainWindow

_SAVE = QMessageBox.StandardButton.Save
_DISCARD = QMessageBox.StandardButton.Discard
_CANCEL = QMessageBox.StandardButton.Cancel


@pytest.fixture
def photo(tmp_path: Path) -> Path:
    path = tmp_path / "beach.png"
    save(path, _image())
    return path


@pytest.fixture
def other_photo(tmp_path: Path) -> Path:
    path = tmp_path / "other.png"
    save(path, _image())
    return path


def _image() -> ImageData:
    return ImageData(pixels=np.full((16, 24, 3), 0.5, dtype=np.float32))


def _open_window(qtbot: QtBot, path: Path) -> MainWindow:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_image(_image(), path)
    return window


def _edited_window(qtbot: QtBot, path: Path) -> MainWindow:
    window = _open_window(qtbot, path)
    window.session.set_param("exposure", "ev", 0.5)
    return window


def _choose_in_dialog(monkeypatch: pytest.MonkeyPatch, path: Path) -> None:
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(path), ""))


def test_closing_without_edits_does_not_ask(
    qtbot: QtBot, photo: Path, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    window = _open_window(qtbot, photo)

    assert window.close()
    assert unsaved_edits_prompt.shown == []


def test_cancel_keeps_the_window_open(
    qtbot: QtBot, photo: Path, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    window = _edited_window(qtbot, photo)
    unsaved_edits_prompt.answer = _CANCEL

    assert not window.close()
    assert len(unsaved_edits_prompt.shown) == 1
    assert "beach.png" in unsaved_edits_prompt.shown[0]


def test_save_writes_the_edits_and_closes(
    qtbot: QtBot, photo: Path, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    window = _edited_window(qtbot, photo)
    unsaved_edits_prompt.answer = _SAVE

    assert window.close()
    assert load_recipe(photo) == window.session.recipe


def test_discard_closes_without_saving(
    qtbot: QtBot, photo: Path, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    window = _edited_window(qtbot, photo)
    unsaved_edits_prompt.answer = _DISCARD

    assert window.close()
    assert len(unsaved_edits_prompt.shown) == 1
    assert not sidecar_path(photo).exists()


def test_window_stays_open_when_saving_fails(
    qtbot: QtBot,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    unsaved_edits_prompt: UnsavedEditsPrompt,
) -> None:
    errors: list[str] = []
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: errors.append(args[2]))
    window = _edited_window(qtbot, tmp_path / "missing" / "beach.png")
    unsaved_edits_prompt.answer = _SAVE

    assert not window.close()
    assert len(errors) == 1


def test_saved_edits_do_not_ask_again_until_changed(
    qtbot: QtBot, photo: Path, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    window = _edited_window(qtbot, photo)
    window.save_edits()
    unsaved_edits_prompt.answer = _CANCEL
    window.session.set_param("exposure", "ev", 1.0)
    assert not window.close()

    window._undo_action.trigger()

    assert window.close()
    assert len(unsaved_edits_prompt.shown) == 1


def test_restored_edits_count_as_saved(
    qtbot: QtBot, photo: Path, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    _edited_window(qtbot, photo).save_edits()

    assert _open_window(qtbot, photo).close()
    assert unsaved_edits_prompt.shown == []


def test_cancel_keeps_the_current_photo_when_opening_another(
    qtbot: QtBot,
    photo: Path,
    other_photo: Path,
    monkeypatch: pytest.MonkeyPatch,
    unsaved_edits_prompt: UnsavedEditsPrompt,
) -> None:
    window = _edited_window(qtbot, photo)
    _choose_in_dialog(monkeypatch, other_photo)
    unsaved_edits_prompt.answer = _CANCEL

    window.open_image()

    assert len(unsaved_edits_prompt.shown) == 1
    assert not window._busy
    assert window._file_label.text() == "beach.png"


def test_discard_opens_the_other_photo(
    qtbot: QtBot, photo: Path, other_photo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window = _edited_window(qtbot, photo)
    _choose_in_dialog(monkeypatch, other_photo)

    window.open_image()

    qtbot.waitUntil(lambda: window._file_label.text() == "other.png", timeout=10_000)
    assert not sidecar_path(photo).exists()


def test_dropping_a_photo_asks_first(
    qtbot: QtBot, photo: Path, other_photo: Path, unsaved_edits_prompt: UnsavedEditsPrompt
) -> None:
    window = _edited_window(qtbot, photo)
    unsaved_edits_prompt.answer = _CANCEL
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(other_photo))])

    window.dropEvent(
        QDropEvent(
            QPointF(10, 10),
            Qt.DropAction.CopyAction,
            mime,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
    )

    qtbot.waitUntil(lambda: len(unsaved_edits_prompt.shown) == 1, timeout=5000)
    assert not window._busy
    assert window._file_label.text() == "beach.png"
