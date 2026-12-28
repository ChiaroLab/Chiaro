"""Startup of the application."""

import ctypes
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox
from pytestqt.qtbot import QtBot

from photoai import app
from photoai.config import AppConfig, get_config, reset_config


@pytest.fixture
def settings_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qapp: QApplication
) -> Iterator[Path]:
    """Let ``app.main`` run inside the test process with its own settings file."""
    path = tmp_path / "photoai.toml"
    monkeypatch.setenv("PHOTOAI_CONFIG", str(path))
    monkeypatch.delenv("PHOTOAI_LOG_LEVEL", raising=False)
    monkeypatch.setattr(app, "QApplication", lambda argv: qapp)
    monkeypatch.setattr(app, "apply_theme", lambda application: None)
    monkeypatch.setattr(app.faulthandler, "enable", lambda: None)
    monkeypatch.setattr(QApplication, "exec", lambda *args: 0)
    reset_config()
    yield path
    reset_config()


@pytest.fixture
def warnings(qtbot: QtBot, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    shown: list[str] = []

    def warning(parent, title: str, text: str) -> None:
        assert parent.isVisible()
        shown.append(text)

    monkeypatch.setattr(QMessageBox, "warning", warning)
    return shown


def test_invalid_settings_are_reported_and_the_defaults_used(
    settings_file: Path, warnings: list[str]
) -> None:
    settings_file.write_text("[pipeline]\npreview_long_edge = 0\n", encoding="utf-8")

    with pytest.raises(SystemExit) as exit_info:
        app.main()

    assert exit_info.value.code == 0
    assert len(warnings) == 1
    assert "default settings" in warnings[0]
    assert str(settings_file) in warnings[0]
    assert get_config() == AppConfig()


def test_valid_settings_are_used_without_a_message(
    settings_file: Path, warnings: list[str]
) -> None:
    settings_file.write_text("[pipeline]\npreview_long_edge = 800\n", encoding="utf-8")

    with pytest.raises(SystemExit):
        app.main()

    assert warnings == []
    assert get_config().pipeline.preview_long_edge == 800


@pytest.mark.skipif(sys.platform != "win32", reason="The taskbar identity is Windows-only")
def test_windows_taskbar_identity_is_set_before_the_application_is_created(
    settings_file: Path, qapp: QApplication, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Without valid settings, app.main() opens a modal warning that nobody would close.
    settings_file.write_text("[pipeline]\npreview_long_edge = 800\n", encoding="utf-8")
    # The ID is process-wide, so clear what an earlier test's app.main() may have left.
    ctypes.oledll.shell32.SetCurrentProcessExplicitAppUserModelID("Chiaro.Tests")
    ids_at_creation: list[str | None] = []

    def create_application(argv: list[str]) -> QApplication:
        ids_at_creation.append(_windows_app_id())
        return qapp

    monkeypatch.setattr(app, "QApplication", create_application)

    with pytest.raises(SystemExit):
        app.main()

    assert ids_at_creation == ["Chiaro.PhotoEditor"]


def _windows_app_id() -> str | None:
    app_id = ctypes.c_wchar_p()
    ctypes.oledll.shell32.GetCurrentProcessExplicitAppUserModelID(ctypes.byref(app_id))
    value = app_id.value
    ctypes.windll.ole32.CoTaskMemFree(app_id)
    return value
