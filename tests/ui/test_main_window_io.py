"""pytest-qt smoke tests for Open/Save UI wiring."""

from pathlib import Path

import numpy as np
import pytest
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData, LoadLoss, save
from photoai.core.recipe import Recipe, Step
from photoai.core.sidecar import save_recipe, sidecar_path
from photoai.ui import main_window as main_window_module
from photoai.ui.export_dialog import ExportOptions
from photoai.ui.main_window import MainWindow


def test_save_disabled_until_image_loaded(qtbot: QtBot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)

    assert window._open_action.isEnabled()
    assert not window._save_action.isEnabled()
    assert window.image is None

    pixels = np.zeros((16, 24, 3), dtype=np.float32)
    pixels[:, :, 1] = 0.5
    window.set_image(ImageData(pixels=pixels))

    qtbot.waitUntil(lambda: window._view.current_pixmap() is not None, timeout=5000)

    assert window.image is not None
    assert window._save_action.isEnabled()
    pixmap = window._view.current_pixmap()
    assert pixmap is not None
    assert not pixmap.isNull()


_EV_STEP_TICKS = 35  # ev 0.5 on a -3..3 slider with step 0.1


def _photo() -> ImageData:
    return ImageData(pixels=np.full((16, 24, 3), 0.5, dtype=np.float32))


def _ev(window: MainWindow) -> float:
    return next(s for s in window.session.recipe.steps if s.op == "exposure").params["ev"]


def _loaded_window(qtbot: QtBot, path: Path) -> MainWindow:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_image(_photo(), path)
    return window


def test_save_edits_disabled_until_photo_loaded(qtbot: QtBot, tmp_path: Path) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    assert not window._save_edits_action.isEnabled()

    window.set_image(_photo(), tmp_path / "p.png")

    assert window._save_edits_action.isEnabled()


def test_save_edits_writes_sidecar(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "p.png"
    window = _loaded_window(qtbot, path)
    window.session.set_param("exposure", "ev", 0.5)

    window.save_edits()

    assert sidecar_path(path).exists()


def test_reopen_restores_edits(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "p.png"
    first = _loaded_window(qtbot, path)
    first.session.set_param("exposure", "ev", 0.5)
    first.save_edits()

    second = _loaded_window(qtbot, path)

    assert _ev(second) == 0.5
    assert second._adjustments_panel.slider_for("exposure", "ev").value() == _EV_STEP_TICKS
    assert not second.session.can_undo


def test_photo_without_sidecar_does_not_inherit_previous_edits(
    qtbot: QtBot, tmp_path: Path
) -> None:
    path_a = tmp_path / "a.png"
    window = _loaded_window(qtbot, path_a)
    window.session.set_param("exposure", "ev", 0.5)
    window.save_edits()
    window.set_image(_photo(), path_a)
    assert _ev(window) == 0.5

    window.set_image(_photo(), tmp_path / "b.png")

    assert _ev(window) == 0.0


def test_bad_sidecar_still_opens_photo_and_keeps_file(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "p.png"
    sidecar_path(path).write_text("{", encoding="utf-8")

    window = _loaded_window(qtbot, path)

    assert window.image is not None
    assert _ev(window) == 0.0
    assert sidecar_path(path).read_text(encoding="utf-8") == "{"


def test_save_edits_failure_shows_error(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[str] = []
    monkeypatch.setattr(
        main_window_module.QMessageBox, "critical", lambda *args: shown.append(str(args[2]))
    )
    window = _loaded_window(qtbot, tmp_path / "missing" / "p.png")

    window.save_edits()

    assert len(shown) == 1


def test_sidecar_with_invalid_utf8_still_opens_photo(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "p.png"
    sidecar_path(path).write_bytes(b"\xff\xfe\x80")

    window = _loaded_window(qtbot, path)

    assert window._save_action.isEnabled()
    assert _ev(window) == 0.0


def test_sidecar_with_missing_steps_opens_and_stays_editable(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "p.png"
    save_recipe(path, Recipe(steps=[Step(op="contrast", params={"amount": 10})]))

    window = _loaded_window(qtbot, path)
    window.session.set_param("exposure", "ev", 0.5)

    assert window._save_action.isEnabled()
    assert _ev(window) == 0.5


def test_opening_a_photo_reports_what_was_lost(qtbot: QtBot, tmp_path: Path) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    losses = tuple(LoadLoss)

    window.set_image(ImageData(pixels=_photo().pixels, losses=losses), tmp_path / "p.png")

    assert "Transparent" in window._toast.text()
    assert "16-bit" in window._toast.text()
    assert "first page" in window._toast.text()


def test_loss_message_does_not_hide_unreadable_edits(qtbot: QtBot, tmp_path: Path) -> None:
    path = tmp_path / "p.png"
    sidecar_path(path).write_text("{", encoding="utf-8")
    window = MainWindow()
    qtbot.addWidget(window)

    window.set_image(ImageData(pixels=_photo().pixels, losses=(LoadLoss.TRANSPARENCY,)), path)

    assert "Saved edits could not be read" in window._toast.text()
    assert "Transparent" in window._toast.text()


def test_opening_an_ordinary_photo_shows_no_message(qtbot: QtBot, tmp_path: Path) -> None:
    window = _loaded_window(qtbot, tmp_path / "p.png")

    assert window._toast.isHidden()


def test_logs_name_files_without_their_folder(
    qtbot: QtBot, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    source = tmp_path / "source.png"
    save(source, _photo())
    window = MainWindow()
    qtbot.addWidget(window)

    with caplog.at_level("INFO"):
        window._start_load(source)
        qtbot.waitUntil(lambda: window.image is not None, timeout=5000)
        window.save_edits()
        window._start_save(
            tmp_path / "export.png", ExportOptions(name="export", suffix=".png", quality=95)
        )
        qtbot.waitUntil(lambda: window._toast.text() == "Exported export.png", timeout=5000)

    messages = [record.getMessage() for record in caplog.records]
    for name in ("source.png", "source.png.photoai.json", "export.png"):
        assert any(name in message for message in messages)
    assert not any(tmp_path.name in message for message in messages)
