"""Main application window with Open / Save As."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThreadPool
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QToolBar,
)

from photoai.core.image_io import ImageData
from photoai.ui.image_view import ImageView
from photoai.ui.workers import LoadImageJob, SaveImageJob

_IMAGE_FILTER = "Images (*.jpg *.jpeg *.png *.tif *.tiff)"
_SAVE_FILTERS = "JPEG (*.jpg *.jpeg);;PNG (*.png);;TIFF (*.tif *.tiff)"


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Photo AI Editor")
        self.resize(1280, 800)

        self._image: ImageData | None = None
        self._busy = False
        self._pool = QThreadPool.globalInstance()

        self._view = ImageView()
        self.setCentralWidget(self._view)

        self._open_action = QAction("Open…", self)
        self._open_action.setShortcut(QKeySequence.StandardKey.Open)
        self._open_action.triggered.connect(self.open_image)

        self._save_action = QAction("Save As…", self)
        self._save_action.setShortcut(QKeySequence.StandardKey.SaveAs)
        self._save_action.setEnabled(False)
        self._save_action.triggered.connect(self.save_image_as)

        toolbar = QToolBar("File")
        toolbar.setMovable(False)
        toolbar.addAction(self._open_action)
        toolbar.addAction(self._save_action)
        self.addToolBar(toolbar)

        file_menu = self.menuBar().addMenu("&File")
        file_menu.addAction(self._open_action)
        file_menu.addAction(self._save_action)

    @property
    def image(self) -> ImageData | None:
        """Currently loaded image, if any."""
        return self._image

    def set_image(self, data: ImageData) -> None:
        """Display image data and enable Save (for tests and workers)."""
        self._image = data
        self._view.set_image(data.pixels)
        self._save_action.setEnabled(True)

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
