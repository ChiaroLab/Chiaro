"""Startup of the application."""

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
