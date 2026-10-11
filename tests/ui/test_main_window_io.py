"""pytest-qt smoke tests for Open/Save UI wiring."""

from __future__ import annotations

import numpy as np
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData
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
