"""pytest-qt tests for Canvas zoom modes and before/after."""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPixmap, QWheelEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from photoai.ui.canvas import Canvas, CompareMode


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


def _canvas_with_reduced_preview(qtbot: QtBot) -> Canvas:
    """Show a 200x150 preview of an 800x600 photo."""
    canvas = Canvas()
    qtbot.addWidget(canvas)
    canvas.resize(464, 464)
    canvas.show()
    qtbot.waitExposed(canvas)
    preview = _solid_pixmap(200, 150, (10, 20, 30))
    canvas.set_images(preview, preview, photo_scale=4.0)
    return canvas


def test_zoom_is_relative_to_the_photo_not_the_preview(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)

    assert canvas.transform_scale() == pytest.approx(400 / 800)
    assert canvas.sceneRect().width() == pytest.approx(800)


def test_100_percent_is_one_photo_pixel_per_screen_pixel(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    monkeypatch.setattr(canvas, "devicePixelRatioF", lambda: 1.5)

    canvas.zoom_100()

    assert canvas.transform_scale() == pytest.approx(1.0)
    assert canvas.transform().m11() == pytest.approx(1 / 1.5)


def test_fit_fills_the_window_on_a_scaled_display(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    monkeypatch.setattr(canvas, "devicePixelRatioF", lambda: 1.5)

    canvas.fit_to_window()

    assert canvas.transform().m11() == pytest.approx(400 / 800)
    assert canvas.transform_scale() == pytest.approx(1.5 * 400 / 800)


def test_photo_with_the_same_preview_size_is_fitted_again(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    larger = _solid_pixmap(200, 150, (10, 20, 30))

    canvas.set_images(larger, larger, photo_scale=8.0)

    assert canvas.transform_scale() == pytest.approx(400 / 1600)


_FULL_COLOR = (90, 20, 30)


def _full_pixmap() -> QPixmap:
    return _solid_pixmap(800, 600, _FULL_COLOR)


def _shown_width(canvas: Canvas) -> int:
    pixmap = canvas.current_pixmap()
    assert pixmap is not None
    return pixmap.width()


def test_full_detail_is_wanted_only_beyond_the_detail_of_the_preview(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    wanted: list[bool] = []
    canvas.full_detail_wanted.connect(wanted.append)

    canvas._set_scale(0.25)
    assert wanted == []
    canvas.zoom_100()
    canvas.zoom_in()
    assert wanted == [True]
    canvas.fit_to_window()
    assert wanted == [True, False]


def test_full_detail_is_never_wanted_for_an_unreduced_photo(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    photo = _full_pixmap()
    canvas.set_images(photo, photo)

    with qtbot.assertNotEmitted(canvas.full_detail_wanted):
        canvas.zoom_100()
        canvas.zoom_in()


def test_full_images_replace_the_preview_in_place(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    canvas.zoom_100()
    canvas.centerOn(500, 200)
    corner = canvas.mapToScene(QPoint(0, 0))

    canvas.set_full_images(_full_pixmap(), _full_pixmap())

    assert _shown_width(canvas) == 800
    assert canvas.mapToScene(QPoint(0, 0)) == corner
    assert canvas.transform_scale() == pytest.approx(1.0)
    canvas.fit_to_window()
    assert _shown_width(canvas) == 200


def test_new_preview_replaces_outdated_full_images(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    canvas.zoom_100()
    canvas.set_full_images(_full_pixmap(), _full_pixmap())
    preview = _solid_pixmap(200, 150, (1, 2, 3))

    canvas.set_images(preview, preview, photo_scale=4.0)

    assert _shown_width(canvas) == 200
    assert canvas.transform_scale() == pytest.approx(1.0)


def test_full_images_arriving_after_zooming_out_are_ignored(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)

    canvas.set_full_images(_full_pixmap(), _full_pixmap())

    assert _shown_width(canvas) == 200


def test_split_uses_the_full_images_on_both_sides(qtbot: QtBot) -> None:
    canvas = _canvas_with_reduced_preview(qtbot)
    canvas.zoom_100()
    canvas.set_compare_mode(CompareMode.SPLIT)
    before = _solid_pixmap(800, 600, (0, 0, 255))

    canvas.set_full_images(before, _full_pixmap())

    assert canvas.split_clip_rect().width() == pytest.approx(400)
    image = canvas.viewport().grab().toImage()
    y = image.height() // 4
    assert image.pixelColor(image.width() // 2 - 40, y) == QColor(0, 0, 255)
    assert image.pixelColor(image.width() // 2 + 40, y) == QColor(*_FULL_COLOR)
