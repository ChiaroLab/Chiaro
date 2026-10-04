"""Smoke tests for the main application window."""

from __future__ import annotations

from photoai.ui.main_window import MainWindow


def test_window_opens(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()

    assert window.windowTitle() == "Photo AI Editor"
    assert window.width() == 1280
    assert window.height() == 800
    assert window.centralWidget() is not None
