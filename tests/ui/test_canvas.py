"""pytest-qt tests for Canvas zoom modes and before/after."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPixmap, QWheelEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from photoai.ui.canvas import Canvas


def _solid_pixmap(w: int, h: int, rgb: tuple[int, int, int]) -> QPixmap:
    img = QImage(w, h, QImage.Format.Format_RGB888)
    img.fill(QColor(*rgb))
    return QPixmap.fromImage(img)


def test_fit_then_100_percent(qtbot: QtBot) -> None:
    canvas = Canvas()
    qtbot.addWidget(canvas)
    canvas.resize(200, 200)
    canvas.show()
    qtbot.waitExposed(canvas)
    big = _solid_pixmap(800, 600, (10, 20, 30))
    canvas.set_images(big, big)
    canvas.fit_to_window()
    assert canvas.transform_scale() != pytest.approx(1.0, abs=1e-3)
    canvas.zoom_100()
    assert canvas.transform_scale() == pytest.approx(1.0, abs=1e-3)


def test_before_after_backslash(qtbot: QtBot) -> None:
    canvas = Canvas()
    qtbot.addWidget(canvas)
    canvas.resize(200, 200)
    before = _solid_pixmap(64, 64, (255, 0, 0))
    after = _solid_pixmap(64, 64, (0, 255, 0))
    canvas.set_images(before, after)
    current = canvas.current_pixmap()
    assert current is not None
    assert current.cacheKey() == after.cacheKey()
    scale = canvas.transform_scale()
    qtbot.keyPress(canvas, Qt.Key.Key_Backslash)
    current = canvas.current_pixmap()
    assert current is not None
    assert current.cacheKey() == before.cacheKey()
    assert canvas.transform_scale() == pytest.approx(scale)
    qtbot.keyRelease(canvas, Qt.Key.Key_Backslash)
    current = canvas.current_pixmap()
    assert current is not None
    assert current.cacheKey() == after.cacheKey()


def test_wheel_zoom_to_cursor(qtbot: QtBot) -> None:
    canvas = Canvas()
    qtbot.addWidget(canvas)
    canvas.resize(300, 300)
    canvas.show()
    qtbot.waitExposed(canvas)
    pm = _solid_pixmap(200, 200, (0, 0, 0))
    canvas.set_images(pm, pm)
    canvas.zoom_100()
    before_scale = canvas.transform_scale()

    center = canvas.viewport().rect().center()
    global_pos = canvas.viewport().mapToGlobal(center)
    event = QWheelEvent(
        center,
        global_pos,
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    QApplication.sendEvent(canvas.viewport(), event)

    assert canvas.transform_scale() > before_scale
