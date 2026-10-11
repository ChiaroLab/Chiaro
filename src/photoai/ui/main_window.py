"""Main application window with Open / Save As and adjustments dock."""

from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QDockWidget,
    QFileDialog,
    QInputDialog,
    QMainWindow,
    QMessageBox,
    QToolBar,
)

from photoai.core.image_io import ImageData
from photoai.log import get_logger
from photoai.ui.canvas import Canvas
from photoai.ui.editor_session import EditorSession
from photoai.ui.panels.adjustments import AdjustmentsPanel
from photoai.ui.workers import LoadImageJob, SaveImageJob

_IMAGE_FILTER = "Images (*.jpg *.jpeg *.png *.tif *.tiff)"
_SAVE_FILTERS = "JPEG (*.jpg *.jpeg);;PNG (*.png);;TIFF (*.tif *.tiff)"
logger = get_logger(__name__)


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Photo AI Editor")
        self.resize(1280, 800)

        self._image: ImageData | None = None
        self._busy = False
        self._pool = QThreadPool.globalInstance()
        # Retain I/O jobs until signals fire (same lifetime issue as preview jobs).
        self._io_jobs: set[LoadImageJob | SaveImageJob] = set()

        self._session = EditorSession(pool=self._pool, parent=self)
        self._session.preview_ready.connect(self._on_preview_ready)
        self._session.error.connect(self._on_preview_error)

        self._view = Canvas()
        self.setCentralWidget(self._view)

        self._adjustments_panel = AdjustmentsPanel()
        self._adjustments_panel.param_changed.connect(self._session.set_param)
        dock = QDockWidget("Adjustments", self)
        dock.setObjectName("adjustmentsDock")
        dock.setWidget(self._adjustments_panel)
        dock.setAllowedAreas(
            Qt.DockWidgetArea.LeftDockWidgetArea | Qt.DockWidgetArea.RightDockWidgetArea
        )
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, dock)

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
    def session(self) -> EditorSession:
        """Shared editor session (recipe + preview)."""
        return self._session

    @property
    def image(self) -> ImageData | None:
        """Currently loaded image, if any."""
        return self._image

    def set_image(self, data: ImageData) -> None:
        """Display image data and enable Save (for tests and workers)."""
        logger.info("set_image shape=%s", data.pixels.shape)
        self._image = data
        self._session.set_source(data)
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
        logger.info("Starting load path=%s", path)
        self._set_busy(True)
        job = LoadImageJob(path)
        self._io_jobs.add(job)
        job.signals.loaded.connect(lambda data, j=job: self._on_loaded(data, j))
        job.signals.error.connect(lambda message, j=job: self._on_io_error(message, j))
        self._pool.start(job)

    def _start_save(self, path: Path, quality: int) -> None:
        assert self._image is not None
        logger.info("Starting save path=%s quality=%d", path, quality)
        self._set_busy(True)
        job = SaveImageJob(path, self._image, quality=quality)
        self._io_jobs.add(job)
        job.signals.saved.connect(lambda p, j=job: self._on_saved(p, j))
        job.signals.error.connect(lambda message, j=job: self._on_io_error(message, j))
        self._pool.start(job)

    def _on_loaded(self, data: object, job: LoadImageJob) -> None:
        self._io_jobs.discard(job)
        self._set_busy(False)
        if isinstance(data, ImageData):
            self.set_image(data)

    def _on_saved(self, path: object, job: SaveImageJob) -> None:
        self._io_jobs.discard(job)
        self._set_busy(False)
        self.statusBar().showMessage(f"Saved {path}", 5000)

    def _on_io_error(self, message: str, job: LoadImageJob | SaveImageJob) -> None:
        self._io_jobs.discard(job)
        self._set_busy(False)
        logger.error("I/O error: %s", message)
        QMessageBox.critical(self, "Image I/O Error", message)

    def _on_preview_ready(self, before: object, after: object) -> None:
        if isinstance(before, QPixmap) and isinstance(after, QPixmap):
            logger.info("Updating canvas from preview size=%sx%s", after.width(), after.height())
            self._view.set_images(before, after)

    def _on_preview_error(self, message: str) -> None:
        logger.error("Preview error: %s", message)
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
