"""Main window assembly: regions, status bar, panel wiring, drag and drop, export."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from PySide6.QtCore import QMimeData, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QDragEnterEvent, QDropEvent, QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QDockWidget,
    QFileDialog,
    QMenuBar,
    QMessageBox,
    QPushButton,
    QToolBar,
)
from pytestqt.qtbot import QtBot

from photoai.core.image_io import ImageData, MetadataPolicy, load
from photoai.core.pipeline import Renderer
from photoai.core.sidecar import save_recipe
from photoai.ui.canvas import CompareMode
from photoai.ui.empty_state import DropZone
from photoai.ui.export_dialog import ExportDialog, ExportOptions
from photoai.ui.main_window import MainWindow
from photoai.ui.panels.ai_checklist import ChecklistState
from photoai.ui.panels.histogram import HistogramWidget

_FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "images" / "01_good.jpg"
_GPS_IFD = 0x8825


@pytest.fixture
def window(qtbot: QtBot) -> MainWindow:
    main_window = MainWindow()

    def drain_previews(closing: MainWindow) -> None:
        # A preview result that arrives after its session is deleted raises
        # inside the Qt event loop and fails whichever test is running by then,
        # so let in-flight renders finish before the window is destroyed.
        session = closing.session
        qtbot.waitUntil(
            lambda: (
                not (
                    session._debounce.isActive()
                    or session._render_running
                    or session._pending_render
                )
            ),
            timeout=10_000,
        )

    qtbot.addWidget(main_window, before_close_func=drain_previews)
    main_window.show()
    qtbot.waitExposed(main_window)
    return main_window


def _image(width: int, height: int) -> ImageData:
    pixels = np.zeros((height, width, 3), dtype=np.float32)
    pixels[:, :, 1] = 0.5
    return ImageData(pixels=pixels)


def _crop_params(window: MainWindow) -> dict[str, float]:
    return next(step.params for step in window.session.recipe.steps if step.op == "crop")


def _wait_for_preview(qtbot: QtBot, window: MainWindow) -> None:
    qtbot.waitUntil(lambda: window._view.current_pixmap() is not None, timeout=5000)


def _mime_for(*urls: QUrl) -> QMimeData:
    mime = QMimeData()
    mime.setUrls(list(urls))
    return mime


def _drop(window: MainWindow, mime: QMimeData) -> QDropEvent:
    event = QDropEvent(
        QPointF(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.dropEvent(event)
    return event


def _drag_enter(window: MainWindow, mime: QMimeData) -> QDragEnterEvent:
    event = QDragEnterEvent(
        QPoint(10, 10),
        Qt.DropAction.CopyAction,
        mime,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
    )
    window.dragEnterEvent(event)
    return event


def test_single_top_bar_replaces_menus_toolbars_and_dock(qtbot: QtBot, window: MainWindow) -> None:

    assert window.findChild(QMenuBar) is None
    assert window.findChildren(QToolBar) == []
    assert window.findChildren(QDockWidget) == []
    assert window._top_bar.isVisible()
    assert window._adjustments_panel.isVisible()


def test_checklist_stays_hidden_while_analysis_is_unavailable(
    qtbot: QtBot, window: MainWindow
) -> None:
    assert not window._checklist.isVisible()

    window.set_image(_image(24, 16))

    assert not window._checklist.isVisible()


def test_shortcuts_survive_without_a_menu_bar(qtbot: QtBot, window: MainWindow) -> None:

    shortcuts = {action.shortcut().toString() for action in window.actions()}

    assert QKeySequence(QKeySequence.StandardKey.Open).toString() in shortcuts
    assert QKeySequence(QKeySequence.StandardKey.SaveAs).toString() in shortcuts
    assert {"Ctrl+0", "Ctrl+1"} <= shortcuts
    assert QKeySequence(QKeySequence.StandardKey.Undo).toString() in shortcuts
    assert "Ctrl+Shift+Z" in shortcuts


def test_empty_window_shows_the_drop_zone(qtbot: QtBot, window: MainWindow) -> None:

    assert isinstance(window._canvas_stack.currentWidget(), DropZone)
    assert window._file_label.text() == "No photo open"
    assert window._zoom_label.text() == "Zoom —"
    assert window._checklist.state() is ChecklistState.EMPTY
    assert not window._adjustments_panel.slider_for("exposure", "ev").isEnabled()
    analyze = next(b for b in window.findChildren(QPushButton) if b.text() == "Analyze photo")
    assert not analyze.isEnabled()


def test_setting_an_image_switches_to_the_canvas(qtbot: QtBot, window: MainWindow) -> None:

    window.set_image(_image(24, 16))
    _wait_for_preview(qtbot, window)

    assert window._canvas_stack.currentWidget() is window._view
    assert window._file_label.text() == "Untitled"
    assert window._dimensions_label.text() == "24 × 16 px"
    assert window._file_size_label.text() == ""
    assert window._checklist.state() is ChecklistState.LOADED
    assert window._adjustments_panel.slider_for("exposure", "ev").isEnabled()
    assert window._zoom_label.text().startswith("Zoom ")
    assert window._zoom_label.text().endswith("%")
    assert window._top_bar.zoom_text().endswith("%")


def test_image_with_a_path_shows_name_and_size(qtbot: QtBot, window: MainWindow) -> None:

    window.set_image(load(_FIXTURE), _FIXTURE)

    assert window._file_label.text() == "01_good.jpg"
    assert window._file_label.property("role") == "file"
    assert window._file_size_label.text() != ""


def test_missing_source_file_leaves_the_size_blank(
    qtbot: QtBot, window: MainWindow, tmp_path: Path
) -> None:

    window.set_image(_image(24, 16), tmp_path / "gone.jpg")

    assert window._file_label.text() == "gone.jpg"
    assert window._file_size_label.text() == ""


def test_preview_feeds_the_histogram(qtbot: QtBot, window: MainWindow) -> None:
    histogram = window.findChild(HistogramWidget)
    assert histogram is not None
    assert not histogram.bins().any()

    window.set_image(_image(24, 16))
    _wait_for_preview(qtbot, window)

    qtbot.waitUntil(lambda: bool(histogram.bins().any()), timeout=5000)


def test_adjust_panel_collapses_to_a_rail_and_back(qtbot: QtBot, window: MainWindow) -> None:
    assert window._adjust_rail.isHidden()

    window._adjustments_panel.collapse_requested.emit()
    assert window._adjustments_panel.isHidden()
    assert window._adjust_rail.isVisible()

    window._adjust_rail.expand_requested.emit()
    assert window._adjustments_panel.isVisible()
    assert window._adjust_rail.isHidden()


def test_compare_selection_reaches_the_canvas(qtbot: QtBot, window: MainWindow) -> None:

    window._top_bar.compare_selected.emit(CompareMode.SPLIT)

    assert window._view.compare_mode() is CompareMode.SPLIT


def test_zoom_buttons_drive_the_canvas(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(2400, 1600))
    _wait_for_preview(qtbot, window)
    fitted = window._view.transform_scale()

    window._top_bar.zoom_in_requested.emit()

    assert window._view.transform_scale() > fitted
    assert window._zoom_label.text() == f"Zoom {round(window._view.transform_scale() * 100)}%"


def test_zoom_percentage_refers_to_the_full_photo(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(3200, 1600))
    _wait_for_preview(qtbot, window)

    window._zoom_100_action.trigger()

    assert window._zoom_label.text() == "Zoom 100%"
    assert window._view.sceneRect().width() == pytest.approx(3200)


def test_100_percent_shows_the_exact_pixels_of_the_photo(qtbot: QtBot, window: MainWindow) -> None:
    levels = np.random.default_rng(0).integers(0, 256, (1700, 3200, 3))
    window.set_image(ImageData(pixels=(levels / 255).astype(np.float32)))
    _wait_for_preview(qtbot, window)
    view = window._view

    window._zoom_100_action.trigger()
    qtbot.waitUntil(lambda: view.current_pixmap().width() == 3200, timeout=10_000)

    shown = view.viewport().grab().toImage()
    corner = view.mapToScene(QPoint(0, 0)).toPoint()
    for offset in (50, 111, 300):
        color = shown.pixelColor(offset, offset)
        expected = levels[corner.y() + offset, corner.x() + offset]
        assert [color.red(), color.green(), color.blue()] == expected.tolist()


def test_crop_preset_sets_a_centred_crop_on_the_recipe(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(300, 200))
    square = next(b for b in window.findChildren(QPushButton) if b.text() == "1:1")

    qtbot.mouseClick(square, Qt.MouseButton.LeftButton)

    assert _crop_params(window) == pytest.approx(
        {"left": 1 / 6, "top": 0.0, "right": 5 / 6, "bottom": 1.0}
    )


def test_crop_preset_is_recomputed_for_a_new_photo(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(300, 200))
    window._adjustments_panel._crop.button("1:1").click()
    square = next(b for b in window.findChildren(QPushButton) if b.text() == "1:1")
    qtbot.mouseClick(square, Qt.MouseButton.LeftButton)

    window.set_image(_image(200, 300))

    assert _crop_params(window) == pytest.approx(
        {"left": 0.0, "top": 1 / 6, "right": 1.0, "bottom": 5 / 6}
    )


def test_crop_preset_without_a_photo_changes_nothing(qtbot: QtBot, window: MainWindow) -> None:
    before = dict(_crop_params(window))

    window._adjustments_panel._crop.button("1:1").click()

    assert _crop_params(window) == before


def _rendered_aspect(window: MainWindow) -> float:
    assert window.image is not None
    out = Renderer().render(window.image.pixels, window.session.recipe, preview=False)
    return out.shape[1] / out.shape[0]


@pytest.mark.parametrize("angle", [5.0, 90.0])
@pytest.mark.parametrize(("preset", "aspect"), [("1:1", 1.0), ("4:5", 4 / 5), ("16:9", 16 / 9)])
def test_crop_preset_keeps_its_shape_on_a_rotated_photo(
    qtbot: QtBot, window: MainWindow, angle: float, preset: str, aspect: float
) -> None:
    window.set_image(_image(400, 300))
    window._adjustments_panel.param_changed.emit("rotate", "angle", angle)

    window._adjustments_panel._crop.button(preset).click()

    assert _rendered_aspect(window) == pytest.approx(aspect, rel=0.02)


def test_rotating_after_a_crop_preset_keeps_the_shape_in_one_undo_step(
    qtbot: QtBot, window: MainWindow
) -> None:
    window.set_image(_image(400, 300))
    window._adjustments_panel._crop.button("1:1").click()
    crop_before = _crop_params(window)

    window._adjustments_panel.param_changed.emit("rotate", "angle", 90.0)
    assert _rendered_aspect(window) == pytest.approx(1.0, rel=0.02)
    assert window._adjustments_panel.crop_preset() == "1:1"

    window._undo_action.trigger()
    assert _crop_params(window) == crop_before
    assert _rendered_aspect(window) == pytest.approx(1.0, rel=0.02)


def test_crop_preset_of_a_rotated_photo_is_selected_on_reopen(
    qtbot: QtBot, window: MainWindow, tmp_path: Path
) -> None:
    path = tmp_path / "photo.png"
    window.set_image(_image(400, 300))
    window._adjustments_panel.param_changed.emit("rotate", "angle", 90.0)
    window._adjustments_panel._crop.button("16:9").click()
    save_recipe(path, window.session.recipe)
    window._adjustments_panel._crop.button("Original").click()

    window.set_image(_image(400, 300), path)

    assert window._adjustments_panel.crop_preset() == "16:9"
    assert _rendered_aspect(window) == pytest.approx(16 / 9, rel=0.02)


def test_dropping_a_supported_image_loads_it(qtbot: QtBot, window: MainWindow) -> None:
    mime = _mime_for(QUrl.fromLocalFile(str(_FIXTURE)))

    assert _drag_enter(window, mime).isAccepted()
    assert _drop(window, mime).isAccepted()

    qtbot.waitUntil(lambda: window.image is not None, timeout=10_000)
    assert window._file_label.text() == _FIXTURE.name


def test_unusable_drops_are_ignored(
    qtbot: QtBot, window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[Path] = []
    monkeypatch.setattr(window, "_start_load", started.append)
    notes = tmp_path / "notes.txt"
    notes.write_text("not an image")
    candidates = [
        QMimeData(),
        _mime_for(QUrl.fromLocalFile(str(notes))),
        _mime_for(QUrl.fromLocalFile(str(tmp_path / "missing.jpg"))),
        _mime_for(QUrl("https://example.com/photo.jpg")),
    ]

    for mime in candidates:
        assert not _drag_enter(window, mime).isAccepted()
        assert not _drop(window, mime).isAccepted()

    assert started == []


def test_drops_are_ignored_while_busy(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[Path] = []
    monkeypatch.setattr(window, "_start_load", started.append)
    window._set_busy(True)
    mime = _mime_for(QUrl.fromLocalFile(str(_FIXTURE)))

    assert not _drag_enter(window, mime).isAccepted()
    assert not _drop(window, mime).isAccepted()
    assert started == []


def test_export_writes_the_file_and_confirms_with_a_toast(
    qtbot: QtBot, window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.set_image(load(_FIXTURE), _FIXTURE)
    suggested: list[str] = []

    def fake_save_dialog(_parent, _title, path: str, file_filter: str) -> tuple[str, str]:
        suggested.append(path)
        # No suffix typed: the window must add the one for the chosen format.
        return str(tmp_path / "out"), file_filter

    monkeypatch.setattr(ExportDialog, "exec", lambda _self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(
        ExportDialog,
        "options",
        lambda _self: ExportOptions(name="01_good-edited", suffix=".png", quality=80),
    )
    monkeypatch.setattr(QFileDialog, "getSaveFileName", fake_save_dialog)

    window.save_image_as()

    qtbot.waitUntil((tmp_path / "out.png").is_file, timeout=10_000)
    qtbot.waitUntil(lambda: window._toast.text() == "Exported out.png", timeout=5000)
    assert suggested == [str(_FIXTURE.parent / "01_good-edited.png")]
    assert window._toast.isVisible()


def test_cancelled_export_dialog_saves_nothing(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.set_image(_image(24, 16))
    saves: list[tuple[Path, int]] = []
    monkeypatch.setattr(window, "_start_save", lambda path, quality: saves.append((path, quality)))
    monkeypatch.setattr(ExportDialog, "exec", lambda _self: QDialog.DialogCode.Rejected)

    def fail_save_dialog(*_args: object) -> tuple[str, str]:
        raise AssertionError("the file dialog must not open after Cancel")

    monkeypatch.setattr(QFileDialog, "getSaveFileName", fail_save_dialog)

    window.save_image_as()

    assert saves == []


def test_cancelled_file_dialog_saves_nothing(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.set_image(_image(24, 16))
    saves: list[tuple[Path, int]] = []
    monkeypatch.setattr(window, "_start_save", lambda path, quality: saves.append((path, quality)))
    monkeypatch.setattr(ExportDialog, "exec", lambda _self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_args: ("", ""))

    window.save_image_as()

    assert saves == []


def test_export_without_a_photo_does_nothing(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:

    def fail_exec(_self: ExportDialog) -> int:
        raise AssertionError("the export dialog must not open without a photo")

    monkeypatch.setattr(ExportDialog, "exec", fail_exec)

    window.save_image_as()


def test_export_default_name_comes_from_the_source_file(
    qtbot: QtBot, window: MainWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    names: list[str] = []

    def record_exec(dialog: ExportDialog) -> int:
        names.append(dialog.options().name)
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(ExportDialog, "exec", record_exec)

    window.set_image(_image(24, 16))
    window.save_image_as()
    window.set_image(_image(24, 16), Path("/photos/lakeside_dusk.jpg"))
    window.save_image_as()

    assert names == ["photo-edited", "lakeside_dusk-edited"]


def _exposure_ticks(window: MainWindow) -> int:
    return window._adjustments_panel.slider_for("exposure", "ev").value()


def test_undo_and_redo_are_disabled_until_there_is_something_to_step(
    qtbot: QtBot, window: MainWindow
) -> None:
    window.set_image(_image(40, 30))
    assert not window._undo_action.isEnabled()
    assert not window._redo_action.isEnabled()

    window.session.set_param("exposure", "ev", 1.0)
    assert window._undo_action.isEnabled()
    assert not window._redo_action.isEnabled()

    window._undo_action.trigger()
    assert not window._undo_action.isEnabled()
    assert window._redo_action.isEnabled()


def test_undo_moves_the_slider_back_and_redo_forward(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(40, 30))
    slider = window._adjustments_panel.slider_for("exposure", "ev")
    start = slider.value()

    slider.setValue(35)
    window._undo_action.trigger()
    assert slider.value() == start

    window._redo_action.trigger()
    assert slider.value() == 35


def test_a_slider_drag_is_one_undo_step(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(40, 30))
    slider = window._adjustments_panel.slider_for("exposure", "ev")
    start = slider.value()

    slider.setSliderDown(True)
    slider.setValue(10)
    slider.setValue(35)
    slider.setSliderDown(False)
    window._undo_action.trigger()

    assert slider.value() == start
    assert not window._undo_action.isEnabled()


def test_a_crop_preset_is_one_undo_step(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(400, 300))
    before = _crop_params(window)

    window._adjustments_panel._crop.button("1:1").click()
    assert _crop_params(window) != before
    window._undo_action.trigger()

    assert _crop_params(window) == before
    assert not window._undo_action.isEnabled()
    assert window._adjustments_panel.crop_preset() == "Original"

    window._redo_action.trigger()
    assert window._adjustments_panel.crop_preset() == "1:1"


def test_opening_a_photo_clears_the_undo_history(qtbot: QtBot, window: MainWindow) -> None:
    window.set_image(_image(40, 30))
    window.session.set_param("exposure", "ev", 1.0)

    window.set_image(_image(50, 40))

    assert not window._undo_action.isEnabled()


def _choose_export_path(monkeypatch: pytest.MonkeyPatch, path: Path) -> None:
    """Answer both export dialogs so that the photo is exported to ``path``."""
    monkeypatch.setattr(ExportDialog, "exec", lambda _self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_args: (str(path), ""))


def test_export_applies_the_edits_at_full_resolution(
    qtbot: QtBot, window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.set_image(_image(2400, 1800))  # larger than the preview
    window.session.set_param("exposure", "ev", -1.0)
    window._adjustments_panel._crop.button("1:1").click()
    target = tmp_path / "out.png"
    _choose_export_path(monkeypatch, target)

    window.save_image_as()
    qtbot.waitUntil(lambda: window._toast.text() == "Exported out.png", timeout=10_000)

    exported = load(target).pixels
    assert exported.shape == (1800, 1800, 3)
    # One stop down halves the photo's green value of 0.5.
    assert exported[0, 0] == pytest.approx([0.0, 0.25, 0.0], abs=1 / 255)


def test_export_onto_the_open_photo_is_refused(
    qtbot: QtBot, window: MainWindow, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "photo.jpg"
    original = _FIXTURE.read_bytes()
    source.write_bytes(original)
    window.set_image(load(source), source)
    _choose_export_path(monkeypatch, source)
    warnings: list[str] = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))

    window.save_image_as()
    qtbot.waitUntil(lambda: not window._busy, timeout=10_000)

    assert len(warnings) == 1
    assert source.read_bytes() == original


@pytest.mark.parametrize(
    ("policy", "has_location"),
    [(MetadataPolicy.NO_LOCATION, False), (MetadataPolicy.KEEP_ALL, True)],
)
def test_export_follows_the_chosen_metadata_policy(  # noqa: PLR0913 — fixtures and parameters
    qtbot: QtBot,
    window: MainWindow,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    policy: MetadataPolicy,
    has_location: bool,
) -> None:
    exif = Image.Exif()
    exif.get_ifd(_GPS_IFD)[1] = "N"
    source = tmp_path / "source.jpg"
    Image.new("RGB", (24, 16)).save(source, exif=exif)
    window.set_image(load(source), source)
    target = tmp_path / "out.jpg"
    _choose_export_path(monkeypatch, target)
    options = ExportOptions(name="out", suffix=".jpg", quality=90, metadata=policy)
    monkeypatch.setattr(ExportDialog, "options", lambda _self: options)

    window.save_image_as()
    qtbot.waitUntil(lambda: window._toast.text() == "Exported out.jpg", timeout=10_000)

    with Image.open(target) as exported:
        assert bool(exported.getexif().get_ifd(_GPS_IFD)) is has_location
