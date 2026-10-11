"""Main application window with Open / Save As."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QToolBar,
)

from photoai.core.image_io import ImageData
from photoai.core.pipeline import Renderer
from photoai.core.recipe import Recipe
from photoai.ui.canvas import Canvas
from photoai.ui.workers import LoadImageJob, RenderPreviewJob, SaveImageJob

_IMAGE_FILTER = "Images (*.jpg *.jpeg *.png *.tif *.tiff)"
_SAVE_FILTERS = "JPEG (*.jpg *.jpeg);;PNG (*.png);;TIFF (*.tif *.tiff)"


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Photo AI Editor")
        self.resize(1280, 800)

        self._image: ImageData | None = None
        self._recipe = Recipe()
        self._renderer = Renderer()
        self._render_generation = 0
        self._render_running = False
        self._busy = False
        self._pool = QThreadPool.globalInstance()

        self._view = Canvas()
        self.setCentralWidget(self._view)

        self._open_action = QAction("Open…", self)
        self._open_action.setShortcut(QKeySequence.StandardKey.Open)
        self._open_action.triggered.connect(self.open_image)

        self._save_action = QAction("Save As…", self)
        self._save_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        self._save_action.setEnabled(False)
        self._save_action.triggered.connect(self.save_image_as)

        self._fit_action = QAction("Fit to Window", self)
        self._fit_action.setShortcut(QKeySequence("Ctrl+0"))
        self._fit_action.triggered.connect(self._view.fit_to_window)

        self._zoom_100_action = QAction("Actual Size", self)
        self._zoom_100_action.setShortcut(QKeySequence("Ctrl+1"))
        self._zoom_100_action.triggered.connect(self._view.zoom_100)

        file_toolbar = QToolBar("File")
        file_toolbar.setMovable(False)
        file_toolbar.addAction(self._open_action)
        file_toolbar.addAction(self._save_action)
        self.addToolBar(file_toolbar)

        view_toolbar = QToolBar("View")
        view_toolbar.setMovable(False)
        view_toolbar.addAction(self._fit_action)
        view_toolbar.addAction(self._zoom_100_action)
        self.addToolBar(view_toolbar)

        file_menu = self.menuBar().addMenu("&File")
        file_menu.addAction(self._open_action)
        file_menu.addAction(self._save_action)

        view_menu = self.menuBar().addMenu("&View")
        view_menu.addAction(self._fit_action)
        view_menu.addAction(self._zoom_100_action)

    @property
    def image(self) -> ImageData | None:
        """Currently loaded image, if any."""
        return self._image

    def set_image(self, data: ImageData) -> None:
        """Display image data and enable Save (for tests and workers)."""
        self._image = data
        self._save_action.setEnabled(True)
        self._start_preview_render(clear_first=True)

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
        self._start_load(Path(path_str))

    def save_image_as(self) -> None:
        """Prompt for a destination and save in a worker."""
        if self._busy or self._image is None:
            return
        path_str, selected_filter = QFileDialog.getSaveFileName(
            self,
            "Save Image As",
            "",
            _SAVE_FILTERS,
        )
        if not path_str:
            return
        path = Path(path_str)
        path = _ensure_suffix(path, selected_filter)

        quality = 95
        if path.suffix.lower() in {".jpg", ".jpeg"}:
            value, ok = QInputDialog.getInt(
                self,
                "JPEG Quality",
                "Quality (1–100):",
                95,
                1,
                100,
            )
            if not ok:
                return
            quality = value

        self._start_save(path, quality)

    def _start_load(self, path: Path) -> None:
        self._set_busy(True)
        job = LoadImageJob(path)
        job.signals.loaded.connect(self._on_loaded)
        job.signals.error.connect(self._on_io_error)
        self._pool.start(job)

    def _start_save(self, path: Path, quality: int) -> None:
        assert self._image is not None
        self._set_busy(True)
        job = SaveImageJob(path, self._image, quality=quality)
        job.signals.saved.connect(self._on_saved)
        job.signals.error.connect(self._on_io_error)
        self._pool.start(job)

    def _start_preview_render(self, *, clear_first: bool) -> None:
        if self._image is None:
            return
        if self._render_running:
            return
        self._render_generation += 1
        generation = self._render_generation
        self._render_running = True
        job = RenderPreviewJob(
            self._image,
            self._recipe,
            self._renderer,
            generation=generation,
            clear_first=clear_first,
        )
        job.signals.finished.connect(self._on_preview_finished)
        job.signals.error.connect(self._on_preview_error)
        self._pool.start(job)

    def _on_loaded(self, data: object) -> None:
        self._set_busy(False)
        if isinstance(data, ImageData):
            self.set_image(data)

    def _on_saved(self, path: object) -> None:
        self._set_busy(False)
        self.statusBar().showMessage(f"Saved {path}", 5000)

    def _on_io_error(self, message: str) -> None:
        self._set_busy(False)
        QMessageBox.critical(self, "Image I/O Error", message)

    def _on_preview_finished(self, generation: int, before: object, after: object) -> None:
        self._render_running = False
        if generation != self._render_generation:
            return
        if isinstance(before, QPixmap) and isinstance(after, QPixmap):
            self._view.set_images(before, after)

    def _on_preview_error(self, message: str) -> None:
        self._render_running = False
        QMessageBox.critical(self, "Preview Error", message)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._open_action.setEnabled(not busy)
        self._save_action.setEnabled(not busy and self._image is not None)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 — Qt override
        self._pool.waitForDone(1000)
        super().closeEvent(event)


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
