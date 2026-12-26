"""Main application window: top bar, AI checklist, canvas, Adjust panel and status bar."""

import math
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from PySide6.QtCore import QLocale, QMimeData, Qt, QThreadPool, QTimer
from PySide6.QtGui import (
    QAction,
    QCloseEvent,
    QDragEnterEvent,
    QDropEvent,
    QKeySequence,
    QPixmap,
)
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from photoai.core.image_io import SUPPORTED_SUFFIXES, ImageData, LoadLoss
from photoai.core.ops.rotate import rotated_size
from photoai.core.recipe import Recipe, Step
from photoai.core.sidecar import load_recipe, save_recipe
from photoai.exceptions import SidecarError
from photoai.log import get_logger
from photoai.ui.canvas import Canvas
from photoai.ui.crop_presets import CROP_PRESETS, DEFAULT_CROP_PRESET, centered_crop
from photoai.ui.editor_session import EditorSession
from photoai.ui.empty_state import DropZone
from photoai.ui.export_dialog import ExportDialog, ExportOptions
from photoai.ui.fix_suggestions import FixSuggestions
from photoai.ui.panels.adjustments import AdjustmentsPanel, AdjustRail
from photoai.ui.panels.ai_checklist import AiChecklistPanel, ChecklistState
from photoai.ui.theme import set_style_property
from photoai.ui.top_bar import TopBar
from photoai.ui.widgets.toast import Toast
from photoai.ui.workers import LoadImageJob, SaveImageJob

_IMAGE_FILTER: Final = f"Images ({' '.join(f'*{suffix}' for suffix in sorted(SUPPORTED_SUFFIXES))})"
_FORMAT_NAMES: Final = ("JPEG", "PNG", "TIFF")
_SAVE_FILTER_BY_SUFFIX: Final = {
    ".jpg": "JPEG (*.jpg *.jpeg)",
    ".png": "PNG (*.png)",
    ".tif": "TIFF (*.tif *.tiff)",
}
_CROP_OP: Final = "crop"
_ROTATE_OP: Final = "rotate"
# Crop params are recomputed floats; this is far below one pixel on any photo.
_CROP_MATCH_TOLERANCE: Final = 1e-6
_NO_PHOTO_TEXT: Final = "No photo open"
_UNTITLED: Final = "Untitled"
_LOSS_MESSAGES: Final = {
    LoadLoss.TRANSPARENCY: "Transparent areas are now white",
    LoadLoss.HIGH_BIT_DEPTH: "16-bit color was reduced to 8-bit",
    LoadLoss.OTHER_PAGES: "Only the first page was opened",
}
# Longer than a confirmation, because these messages are unexpected.
_NOTICE_DURATION_MS: Final = 6000
logger = get_logger(__name__)


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Chiaro")
        self.resize(1280, 800)
        self.setAcceptDrops(True)

        self._image: ImageData | None = None
        self._image_path: Path | None = None
        self._saved_recipe: Recipe | None = None
        self._busy = False
        self._close_when_idle = False
        self._pool = QThreadPool.globalInstance()
        # Retain I/O jobs until signals fire (same lifetime issue as preview jobs).
        self._io_jobs: set[LoadImageJob | SaveImageJob] = set()

        self._session = EditorSession(pool=self._pool, parent=self)
        self._view = Canvas()
        self._drop_zone = DropZone(_FORMAT_NAMES)
        self._checklist = AiChecklistPanel()
        self._fix_suggestions = FixSuggestions(self._checklist, self._session, self._pool, self)
        self._adjustments_panel = AdjustmentsPanel()
        self._adjust_rail = AdjustRail()
        self._adjust_rail.hide()

        self._build_actions()
        self._top_bar = TopBar(
            self.windowTitle(),
            open_action=self._open_action,
            export_action=self._save_action,
            fit_action=self._fit_action,
            zoom_100_action=self._zoom_100_action,
            undo_action=self._undo_action,
            redo_action=self._redo_action,
        )
        central = self._build_body()
        self._build_status_bar()
        self._toast = Toast(central)
        self._connect_signals()
        self._set_photo_loaded(False)
        # Qt would otherwise focus the first button and draw its keyboard focus
        # ring before the user has pressed Tab.
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFocus()

    @property
    def session(self) -> EditorSession:
        """Shared editor session (recipe + preview)."""
        return self._session

    @property
    def image(self) -> ImageData | None:
        """Currently loaded image, if any."""
        return self._image

    def set_image(self, data: ImageData, path: Path | None = None) -> None:
        """Display image data and enable Export (for tests and workers)."""
        logger.info("set_image shape=%s", data.pixels.shape)
        self._image = data
        self._image_path = path
        self._fix_suggestions.set_image(data)
        self._session.set_source(data)
        notices = [_LOSS_MESSAGES[loss] for loss in data.losses]
        if self._restore_saved_recipe(path, notices):
            self._show_crop_preset_of_recipe()
        else:
            # A preset's rectangle depends on the photo's shape, so recompute it.
            preset = self._adjustments_panel.crop_preset()
            if preset != DEFAULT_CROP_PRESET:
                self._apply_crop_preset(preset)
        # Undo must not cross photos, nor undo the preset recompute above.
        self._session.reset_history()
        self._saved_recipe = self._session.recipe
        self._save_action.setEnabled(True)
        self._save_edits_action.setEnabled(path is not None)
        self._set_photo_loaded(True)
        if notices:
            self._toast.show_message(". ".join(notices), _NOTICE_DURATION_MS)

    def _restore_saved_recipe(self, path: Path | None, notices: list[str]) -> bool:
        """Apply the photo's sidecar recipe; return False when a fresh recipe was used.

        Adds a message to ``notices`` when the sidecar cannot be read.
        """
        saved = None
        if path is not None:
            try:
                saved = load_recipe(path)
            except SidecarError as exc:
                logger.error("Ignoring recipe sidecar: %s", exc)
                notices.append("Saved edits could not be read; starting fresh")
        if saved is None:
            self._session.reset_recipe()
            return False
        self._session.set_recipe(saved)
        return True

    def save_edits(self) -> bool:
        """Write the current recipe to the photo's sidecar file; return whether it was saved."""
        if self._image_path is None:
            return False
        recipe = self._session.recipe
        try:
            save_recipe(self._image_path, recipe)
        except SidecarError as exc:
            logger.error("Saving edits failed: %s", exc)
            QMessageBox.critical(self, "Save edits", str(exc))
            return False
        self._saved_recipe = recipe
        self._toast.show_message("Saved edits")
        return True

    def _may_discard_edits(self) -> bool:
        """Offer to save unsaved edits; return False when the user wants to keep editing."""
        if self._image_path is None or self._session.recipe == self._saved_recipe:
            return True
        answer = _ask_to_save_edits(self, self._image_path.name)
        if answer == QMessageBox.StandardButton.Save:
            return self.save_edits()
        return answer == QMessageBox.StandardButton.Discard

    def open_image(self) -> None:
        """Prompt for a path and load it in a worker."""
        if self._busy:
            return
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            "Open Image",
            "",
            _IMAGE_FILTER,
        )
        if not path_str:
            return
        self._open_path(Path(path_str))

    def _open_path(self, path: Path) -> None:
        if not self._busy and self._may_discard_edits():
            self._start_load(path)

    def save_image_as(self) -> None:
        """Ask for export options and a destination, then save in a worker."""
        if self._busy or self._image is None:
            return
        height, width = self._image.pixels.shape[:2]
        dialog = ExportDialog(self._default_export_name(), (width, height), self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        options = dialog.options()

        file_name = f"{options.name}{options.suffix}"
        directory = self._image_path.parent if self._image_path is not None else Path()
        path_str, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export photo",
            str(directory / file_name),
            _SAVE_FILTER_BY_SUFFIX[options.suffix],
        )
        if not path_str:
            return
        path = _ensure_suffix(Path(path_str), selected_filter)
        if self._image_path is not None and _is_same_file(path, self._image_path):
            QMessageBox.warning(
                self,
                "Export photo",
                "This would replace your original photo. Choose another name or folder.",
            )
            return
        self._start_save(path, options)

    def _build_actions(self) -> None:
        self._open_action = QAction("Open…", self)
        self._open_action.setShortcut(QKeySequence.StandardKey.Open)
        self._open_action.triggered.connect(self.open_image)

        self._save_action = QAction("Export…", self)
        self._save_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        self._save_action.setEnabled(False)
        self._save_action.triggered.connect(self.save_image_as)

        self._save_edits_action = QAction("Save edits", self)
        self._save_edits_action.setShortcut(QKeySequence.StandardKey.Save)
        self._save_edits_action.setEnabled(False)
        self._save_edits_action.triggered.connect(self.save_edits)

        self._fit_action = QAction("Fit to Window", self)
        self._fit_action.setShortcut(QKeySequence("Ctrl+0"))
        self._fit_action.triggered.connect(self._view.fit_to_window)

        self._zoom_100_action = QAction("Actual Size", self)
        self._zoom_100_action.setShortcut(QKeySequence("Ctrl+1"))
        self._zoom_100_action.triggered.connect(self._view.zoom_100)

        self._undo_action = QAction("Undo", self)
        self._undo_action.setShortcut(QKeySequence.StandardKey.Undo)
        self._undo_action.setEnabled(False)
        self._undo_action.triggered.connect(self._undo)

        self._redo_action = QAction("Redo", self)
        # Windows' standard Redo is Ctrl+Y; Ctrl+Shift+Z works everywhere.
        redo_keys = [QKeySequence("Ctrl+Shift+Z"), QKeySequence(QKeySequence.StandardKey.Redo)]
        self._redo_action.setShortcuts(list(dict.fromkeys(redo_keys)))
        self._redo_action.setEnabled(False)
        self._redo_action.triggered.connect(self._redo)

        # Without a menu bar, shortcuts only fire for actions owned by the window.
        self.addActions(
            [
                self._open_action,
                self._save_action,
                self._save_edits_action,
                self._fit_action,
                self._zoom_100_action,
                self._undo_action,
                self._redo_action,
            ]
        )

    def _build_body(self) -> QWidget:
        self._canvas_stack = QStackedWidget()
        self._canvas_stack.addWidget(self._drop_zone)
        self._canvas_stack.addWidget(self._view)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(self._checklist)
        body.addWidget(self._canvas_stack, 1)
        body.addWidget(self._adjust_rail)
        body.addWidget(self._adjustments_panel)

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._top_bar)
        root.addLayout(body, 1)
        self.setCentralWidget(central)
        return central

    def _build_status_bar(self) -> None:
        self._file_label = QLabel()
        self._dimensions_label = QLabel()
        self._file_size_label = QLabel()
        self._fixes_label = QLabel()
        self._zoom_label = QLabel()

        bar = self.statusBar()
        bar.setSizeGripEnabled(False)
        for label in (self._file_label, self._dimensions_label, self._file_size_label):
            bar.addWidget(label)
        for label in (self._fixes_label, self._zoom_label):
            bar.addPermanentWidget(label)

    def _connect_signals(self) -> None:
        self._session.preview_ready.connect(self._on_preview_ready)
        self._session.full_ready.connect(self._view.set_full_images)
        self._session.error.connect(self._on_preview_error)

        self._session.recipe_changed.connect(self._adjustments_panel.show_recipe)
        self._session.history_changed.connect(self._on_history_changed)

        self._adjustments_panel.param_changed.connect(self._on_param_changed)
        self._adjustments_panel.edit_started.connect(self._session.begin_edit)
        self._adjustments_panel.edit_finished.connect(self._session.end_edit)
        self._adjustments_panel.crop_preset_selected.connect(self._apply_crop_preset)
        self._adjustments_panel.collapse_requested.connect(lambda: self._set_adjust_collapsed(True))
        self._adjust_rail.expand_requested.connect(lambda: self._set_adjust_collapsed(False))

        self._top_bar.compare_selected.connect(self._view.set_compare_mode)
        self._top_bar.zoom_in_requested.connect(self._view.zoom_in)
        self._top_bar.zoom_out_requested.connect(self._view.zoom_out)
        self._view.zoom_changed.connect(self._on_zoom_changed)
        self._view.full_detail_wanted.connect(self._session.set_full_detail)

        self._drop_zone.open_requested.connect(self.open_image)
        self._checklist.open_requested.connect(self.open_image)
        self._checklist.fixes_on_changed.connect(self._on_fixes_on_changed)
        self._checklist.edit_started.connect(self._session.begin_edit)
        self._checklist.edit_finished.connect(self._session.end_edit)
        self._fix_suggestions.steps_requested.connect(self._apply_steps)
        self._fix_suggestions.error.connect(self._on_analysis_error)

    def _set_photo_loaded(self, loaded: bool) -> None:
        self._canvas_stack.setCurrentWidget(self._view if loaded else self._drop_zone)
        self._top_bar.set_photo_loaded(loaded)
        self._adjustments_panel.set_controls_enabled(loaded)
        # Suggestions belong to one photo, so a new photo starts the checklist over.
        self._checklist.set_state(ChecklistState.LOADED if loaded else ChecklistState.EMPTY)
        self._fixes_label.clear()
        if loaded:
            # The canvas owns the Space (pan) and backslash (before) keys.
            self._view.setFocus()
        else:
            self._top_bar.set_zoom(None, fitted=False)
            self._zoom_label.setText("Zoom —")
        self._refresh_file_info()

    def _refresh_file_info(self) -> None:
        if self._image is None:
            set_style_property(self._file_label, "role", None)
            self._file_label.setText(_NO_PHOTO_TEXT)
            self._dimensions_label.clear()
            self._file_size_label.clear()
            return
        height, width = self._image.pixels.shape[:2]
        path = self._image_path
        set_style_property(self._file_label, "role", "file")
        self._file_label.setText(path.name if path is not None else _UNTITLED)
        self._dimensions_label.setText(f"{width} × {height} px")
        self._file_size_label.setText(_file_size_text(path) if path is not None else "")

    def _default_export_name(self) -> str:
        stem = self._image_path.stem if self._image_path is not None else "photo"
        return f"{stem}-edited"

    def _on_param_changed(self, op: str, name: str, value: float) -> None:
        with self._session.edit_group():
            self._session.set_param(op, name, value)
            if op == _ROTATE_OP:
                self._refit_crop_preset()

    def _apply_steps(self, steps: Sequence[Step]) -> None:
        with self._session.edit_group():
            self._session.replace_steps(steps)
            if any(step.op == _ROTATE_OP for step in steps):
                self._refit_crop_preset()

    def _refit_crop_preset(self) -> None:
        """Recompute the crop; rotating changes the frame's shape, which its preset depends on."""
        preset = self._adjustments_panel.crop_preset()
        if preset != DEFAULT_CROP_PRESET:
            self._apply_crop_preset(preset)

    def _step_params(self, op: str) -> dict[str, float]:
        return next(step.params for step in self._session.recipe.steps if step.op == op)

    def _size_before_crop(self, image: ImageData) -> tuple[int, int]:
        """Return the (width, height) the crop op receives, after any rotation."""
        height, width = image.pixels.shape[:2]
        return rotated_size(width, height, self._step_params(_ROTATE_OP)["angle"])

    def _apply_crop_preset(self, preset: str) -> None:
        if self._image is None:
            return
        width, height = self._size_before_crop(self._image)
        crop = centered_crop(width, height, CROP_PRESETS[preset])
        # The four updates share one debounced render and one undo step.
        with self._session.edit_group():
            for name, value in crop.items():
                self._session.set_param(_CROP_OP, name, value)

    def _undo(self) -> None:
        self._session.undo()
        self._show_crop_preset_of_recipe()

    def _redo(self) -> None:
        self._session.redo()
        self._show_crop_preset_of_recipe()

    def _show_crop_preset_of_recipe(self) -> None:
        """Select the preset whose rectangle the restored crop params match, else the default."""
        selected = DEFAULT_CROP_PRESET
        if self._image is not None:
            width, height = self._size_before_crop(self._image)
            restored = self._step_params(_CROP_OP)
            for key, aspect in CROP_PRESETS.items():
                expected = centered_crop(width, height, aspect)
                if all(
                    math.isclose(restored[name], value, abs_tol=_CROP_MATCH_TOLERANCE)
                    for name, value in expected.items()
                ):
                    selected = key
                    break
        self._adjustments_panel.show_crop_preset(selected)

    def _on_history_changed(self, can_undo: bool, can_redo: bool) -> None:
        photo_open = self._image is not None
        self._undo_action.setEnabled(photo_open and can_undo)
        self._redo_action.setEnabled(photo_open and can_redo)

    def _set_adjust_collapsed(self, collapsed: bool) -> None:
        self._adjustments_panel.setVisible(not collapsed)
        self._adjust_rail.setVisible(collapsed)
        # The canvas just changed width; show the whole photo again.
        self._view.fit_to_window()

    def _start_load(self, path: Path) -> None:
        logger.info("Starting load file=%s", path.name)
        self._set_busy(True)
        job = LoadImageJob(path)
        self._io_jobs.add(job)
        job.signals.loaded.connect(lambda data, j=job: self._on_loaded(data, j))
        job.signals.error.connect(lambda message, j=job: self._on_io_error(message, j))
        self._pool.start(job)

    def _start_save(self, path: Path, options: ExportOptions) -> None:
        assert self._image is not None
        logger.info("Starting save file=%s quality=%d", path.name, options.quality)
        self._set_busy(True)
        job = SaveImageJob(
            path,
            self._image,
            self._session.recipe,
            metadata=options.metadata,
            quality=options.quality,
        )
        self._io_jobs.add(job)
        job.signals.saved.connect(lambda p, j=job: self._on_saved(p, j))
        job.signals.error.connect(lambda message, j=job: self._on_io_error(message, j))
        self._pool.start(job)

    def _on_loaded(self, data: object, job: LoadImageJob) -> None:
        self._io_jobs.discard(job)
        self._set_busy(False)
        if isinstance(data, ImageData):
            self.set_image(data, job.path)
        self._close_if_requested()

    def _on_saved(self, path: object, job: SaveImageJob) -> None:
        self._io_jobs.discard(job)
        self._set_busy(False)
        name = path.name if isinstance(path, Path) else str(path)
        self._toast.show_message(f"Exported {name}")
        self._close_if_requested()

    def _on_io_error(self, message: str, job: LoadImageJob | SaveImageJob) -> None:
        self._io_jobs.discard(job)
        self._set_busy(False)
        # The user may want to try again, so a failure cancels a waiting close.
        self._close_when_idle = False
        logger.error("I/O error: %s", message)
        QMessageBox.critical(self, "Image I/O Error", message)

    def _on_preview_ready(self, before: object, after: object) -> None:
        if self._image is None:
            return
        if isinstance(before, QPixmap) and isinstance(after, QPixmap):
            logger.info("Updating canvas from preview size=%sx%s", after.width(), after.height())
            photo_long_edge = max(self._image.pixels.shape[:2])
            photo_scale = photo_long_edge / max(before.width(), before.height())
            self._view.set_images(before, after, photo_scale=photo_scale)
            self._adjustments_panel.set_preview(after)

    def _on_preview_error(self, message: str) -> None:
        logger.error("Preview error: %s", message)
        QMessageBox.critical(self, "Preview Error", message)

    def _on_analysis_error(self, message: str) -> None:
        QMessageBox.critical(self, "Analysis Error", message)

    def _on_zoom_changed(self, scale: float) -> None:
        self._top_bar.set_zoom(scale, fitted=self._view.is_fitted())
        self._zoom_label.setText(f"Zoom {round(scale * 100)}%")

    def _on_fixes_on_changed(self, enabled: int, total: int) -> None:
        self._fixes_label.setText(f"{enabled} of {total} fixes on" if total else "")

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._open_action.setEnabled(not busy)
        self._save_action.setEnabled(not busy and self._image is not None)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802 — Qt override
        if not self._busy and _dropped_image_path(event.mimeData()) is not None:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802 — Qt override
        path = _dropped_image_path(event.mimeData())
        if self._busy or path is None:
            event.ignore()
            return
        event.acceptProposedAction()
        # The app the photo was dragged from waits for this handler, so prompt after it returns.
        QTimer.singleShot(0, self, lambda: self._open_path(path))

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 — Qt override
        if self._busy:
            # Closing now would lose the result, including any error message.
            self._close_when_idle = True
            self._toast.show_message(
                "Chiaro will close when the photo is finished", _NOTICE_DURATION_MS
            )
            event.ignore()
            return
        if not self._may_discard_edits():
            event.ignore()
            return
        self._pool.waitForDone(1000)
        super().closeEvent(event)

    def _close_if_requested(self) -> None:
        if self._close_when_idle:
            self._close_when_idle = False
            self.close()


def _ask_to_save_edits(parent: QWidget, photo_name: str) -> QMessageBox.StandardButton:
    """Ask what to do with unsaved edits; closing the prompt counts as Cancel."""
    buttons = QMessageBox.StandardButton
    box = QMessageBox(
        QMessageBox.Icon.Warning,
        "Unsaved edits",
        f"Save your edits to {photo_name}?",
        buttons.Save | buttons.Discard | buttons.Cancel,
        parent,
    )
    box.setInformativeText(
        "If you don't save, your edits will be lost. The photo itself is never changed."
    )
    box.button(buttons.Discard).setText("Don't save")
    box.setDefaultButton(buttons.Save)
    return buttons(box.exec())


def _ensure_suffix(path: Path, selected_filter: str) -> Path:
    """Append a suffix from the chosen filter when the path has none."""
    if path.suffix:
        return path
    lowered = selected_filter.lower()
    if "jpeg" in lowered or "jpg" in lowered:
        return path.with_suffix(".jpg")
    if "png" in lowered:
        return path.with_suffix(".png")
    if "tiff" in lowered or "tif" in lowered:
        return path.with_suffix(".tif")
    return path


def _is_same_file(first: Path, second: Path) -> bool:
    """Return True when both paths exist and name the same file, also through links."""
    return first.exists() and second.exists() and first.samefile(second)


def _dropped_image_path(mime: QMimeData) -> Path | None:
    """Return the first dropped file when it is a local image we can load."""
    if not mime.hasUrls():
        return None
    url = mime.urls()[0]
    if not url.isLocalFile():
        return None
    path = Path(url.toLocalFile())
    if path.suffix.lower() not in SUPPORTED_SUFFIXES or not path.is_file():
        return None
    return path


def _file_size_text(path: Path) -> str:
    """Return a human-readable size for ``path``, or "" when it cannot be read."""
    try:
        size = path.stat().st_size
    except OSError as exc:
        logger.warning("Could not read size of %s: %s", path, exc)
        return ""
    return QLocale().formattedDataSize(size, 1, QLocale.DataSizeFormat.DataSizeSIFormat)
