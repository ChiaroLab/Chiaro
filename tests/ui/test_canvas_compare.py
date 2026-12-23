"""Canvas compare modes, split divider, zoom steps, scan overlay, and the drop zone."""

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QImage, QPixmap, QWheelEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from photoai.ui.canvas import ZOOM_STEPS, Canvas, CompareMode
from photoai.ui.empty_state import DropZone

_RED = (255, 0, 0)
_GREEN = (0, 255, 0)


def _solid_pixmap(w: int, h: int, rgb: tuple[int, int, int]) -> QPixmap:
    img = QImage(w, h, QImage.Format.Format_RGB888)
    img.fill(QColor(*rgb))
    return QPixmap.fromImage(img)


def _canvas(
    qtbot: QtBot, image_size: tuple[int, int] = (200, 200)
) -> tuple[Canvas, QPixmap, QPixmap]:
    canvas = Canvas()
    qtbot.addWidget(canvas)
    canvas.resize(400, 400)
    canvas.show()
    qtbot.waitExposed(canvas)
    before = _solid_pixmap(*image_size, _RED)
    after = _solid_pixmap(*image_size, _GREEN)
    canvas.set_images(before, after)
    return canvas, before, after


def _shown(canvas: Canvas) -> int:
    pixmap = canvas.current_pixmap()
    assert pixmap is not None
    return pixmap.cacheKey()


def test_compare_mode_switches_the_shown_pixmap(qtbot: QtBot) -> None:
    canvas, before, after = _canvas(qtbot)
    assert canvas.compare_mode() is CompareMode.AFTER
    assert _shown(canvas) == after.cacheKey()

    canvas.set_compare_mode(CompareMode.BEFORE)
    assert _shown(canvas) == before.cacheKey()

    canvas.set_compare_mode(CompareMode.AFTER)
    assert _shown(canvas) == after.cacheKey()


def test_split_shows_before_on_the_left_part(qtbot: QtBot) -> None:
    canvas, _, after = _canvas(qtbot)
    assert canvas.split_clip_rect().isEmpty()

    canvas.set_compare_mode(CompareMode.SPLIT)

    assert _shown(canvas) == after.cacheKey()
    assert canvas.split_clip_rect().width() == pytest.approx(100)
    assert canvas.split_clip_rect().height() == pytest.approx(200)

    canvas.set_split_position(0.25)
    assert canvas.split_clip_rect().width() == pytest.approx(50)


def test_split_renders_both_halves(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot)
    canvas.zoom_100()
    canvas.set_compare_mode(CompareMode.SPLIT)

    image = canvas.viewport().grab().toImage()
    centre = canvas.viewport().rect().center()

    left = image.pixelColor(centre.x() - 60, centre.y() + 60)
    right = image.pixelColor(centre.x() + 60, centre.y() + 60)
    assert (left.red(), left.green()) == (255, 0)
    assert (right.red(), right.green()) == (0, 255)


@pytest.mark.parametrize(("requested", "expected"), [(-1.0, 0.02), (5.0, 0.98), (0.4, 0.4)])
def test_split_position_is_clamped(qtbot: QtBot, requested: float, expected: float) -> None:
    canvas, _, _ = _canvas(qtbot)

    canvas.set_split_position(requested)

    assert canvas.split_position() == pytest.approx(expected)


def test_dragging_the_divider_moves_the_split(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot)
    canvas.zoom_100()
    canvas.set_compare_mode(CompareMode.SPLIT)
    viewport = canvas.viewport()
    centre = viewport.rect().center()

    qtbot.mousePress(viewport, Qt.MouseButton.LeftButton, pos=centre)
    qtbot.mouseMove(viewport, QPoint(centre.x() + 40, centre.y()))
    qtbot.mouseRelease(viewport, Qt.MouseButton.LeftButton, pos=QPoint(centre.x() + 40, centre.y()))

    # 40 px on a 200 px wide image at 100% is a fifth of the width.
    assert canvas.split_position() == pytest.approx(0.7, abs=0.01)

    # After release, moving the pointer no longer drags.
    qtbot.mouseMove(viewport, QPoint(centre.x() - 60, centre.y()))
    assert canvas.split_position() == pytest.approx(0.7, abs=0.01)


def test_press_away_from_the_divider_does_not_move_it(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot)
    canvas.zoom_100()
    canvas.set_compare_mode(CompareMode.SPLIT)
    viewport = canvas.viewport()
    away = QPoint(viewport.rect().center().x() + 80, viewport.rect().center().y())

    qtbot.mouseClick(viewport, Qt.MouseButton.LeftButton, pos=away)

    assert canvas.split_position() == pytest.approx(0.5)


def test_backslash_in_split_mode_shows_the_whole_before(qtbot: QtBot) -> None:
    canvas, before, after = _canvas(qtbot)
    canvas.set_compare_mode(CompareMode.SPLIT)

    qtbot.keyPress(canvas, Qt.Key.Key_Backslash)
    assert _shown(canvas) == before.cacheKey()
    assert canvas.split_clip_rect().isEmpty()

    qtbot.keyRelease(canvas, Qt.Key.Key_Backslash)
    assert _shown(canvas) == after.cacheKey()
    assert not canvas.split_clip_rect().isEmpty()


def test_before_mode_draws_a_tag_over_the_photo(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot)
    canvas.zoom_100()
    centre = canvas.viewport().rect().center()
    # Inside the tag: 12 px margin from the photo's top-left corner, plus a little.
    probe = QPoint(centre.x() - 100 + 15, centre.y() - 100 + 15)

    untagged = canvas.viewport().grab().toImage().pixelColor(probe)
    canvas.set_compare_mode(CompareMode.BEFORE)
    tagged = canvas.viewport().grab().toImage().pixelColor(probe)

    assert (untagged.red(), untagged.green()) == (0, 255)
    assert tagged.red() < 255


def test_fit_leaves_a_margin_around_the_photo(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot, image_size=(800, 600))

    canvas.fit_to_window()

    assert canvas.is_fitted()
    shown_width = 800 * canvas.transform_scale()
    assert shown_width == pytest.approx(canvas.viewport().width() - 64, abs=1)


def test_zoom_in_and_out_walk_the_preset_steps(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot, image_size=(800, 600))
    fit_scale = canvas.transform_scale()
    assert fit_scale < 0.5

    seen = []
    for _ in range(5):
        canvas.zoom_in()
        seen.append(canvas.transform_scale())
    # Stepping past the last preset stays on it.
    assert seen == pytest.approx([0.5, 1.0, 2.0, 4.0, 4.0])
    assert not canvas.is_fitted()

    seen = []
    for _ in range(4):
        canvas.zoom_out()
        seen.append(canvas.transform_scale())
    # 25% is below the fit scale, so the last step snaps back to fit.
    assert seen == pytest.approx([2.0, 1.0, 0.5, fit_scale])
    assert canvas.is_fitted()
    assert ZOOM_STEPS[0] < fit_scale


def test_zoom_changes_are_announced(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot, image_size=(800, 600))

    with qtbot.waitSignal(canvas.zoom_changed) as blocker:
        canvas.zoom_100()
    assert blocker.args == [pytest.approx(1.0)]

    with qtbot.waitSignal(canvas.zoom_changed) as blocker:
        canvas.zoom_in()
    assert blocker.args == [pytest.approx(2.0)]

    with qtbot.waitSignal(canvas.zoom_changed):
        canvas.fit_to_window()

    centre = canvas.viewport().rect().center()
    wheel = QWheelEvent(
        centre,
        canvas.viewport().mapToGlobal(centre),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    with qtbot.waitSignal(canvas.zoom_changed):
        QApplication.sendEvent(canvas.viewport(), wheel)


def test_zoom_steps_without_a_photo_do_nothing(qtbot: QtBot) -> None:
    canvas = Canvas()
    qtbot.addWidget(canvas)

    with qtbot.assertNotEmitted(canvas.zoom_changed):
        canvas.zoom_in()
        canvas.zoom_out()

    assert canvas.transform_scale() == pytest.approx(1.0)


def test_clear_images_drops_the_split_overlay(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot)
    canvas.set_compare_mode(CompareMode.SPLIT)

    canvas.clear_images()

    assert canvas.current_pixmap() is None
    assert canvas.split_clip_rect().isEmpty()


def test_scan_overlay_toggles_and_dims_the_photo(qtbot: QtBot) -> None:
    canvas, _, _ = _canvas(qtbot)
    canvas.zoom_100()
    centre = canvas.viewport().rect().center()
    assert not canvas.is_scanning()

    canvas.set_scanning(True)
    assert canvas.is_scanning()
    dimmed = canvas.viewport().grab().toImage().pixelColor(centre.x(), centre.y() + 80)
    assert dimmed.green() < 255

    canvas.set_scanning(False)
    assert not canvas.is_scanning()
    clear = canvas.viewport().grab().toImage().pixelColor(centre.x(), centre.y() + 80)
    assert clear.green() == 255


def test_drop_zone_click_requests_open(qtbot: QtBot) -> None:
    zone = DropZone(["JPEG", "PNG", "TIFF"])
    qtbot.addWidget(zone)
    zone.resize(900, 700)
    zone.show()

    with qtbot.waitSignal(zone.open_requested):
        qtbot.mouseClick(zone.card, Qt.MouseButton.LeftButton)

    assert zone.card.width() <= 640
    assert not zone.grab().isNull()


def test_split_follows_the_divider_on_a_reduced_preview(qtbot: QtBot) -> None:
    canvas, before, after = _canvas(qtbot)
    canvas.set_images(before, after, photo_scale=4.0)
    canvas.set_compare_mode(CompareMode.SPLIT)

    canvas._set_split_from_x(canvas.viewport().width() / 4)

    assert canvas.split_position() == pytest.approx(0.2, abs=0.03)
    image = canvas.viewport().grab().toImage()
    y = image.height() // 3
    divider = image.width() // 4
    assert image.pixelColor(divider - 12, y) == QColor(*_RED)
    assert image.pixelColor(divider + 12, y) == QColor(*_GREEN)
