"""Background jobs for image I/O and preview rendering."""

from pathlib import Path

import numpy as np
import numpy.typing as npt
from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from photoai.core.image_io import ImageData, load, save
from photoai.core.pipeline import Renderer
from photoai.core.recipe import Recipe
from photoai.log import get_logger

logger = get_logger(__name__)


class WorkerSignals(QObject):
    """Signals emitted by I/O workers."""

    loaded = Signal(object)  # ImageData
    saved = Signal(object)  # Path
    error = Signal(str)


class PreviewSignals(QObject):
    """Signals emitted by preview render workers."""

    finished = Signal(object)  # npt.NDArray[np.float32]
    error = Signal(str)


class LoadImageJob(QRunnable):
    """Load an image path on a worker thread."""

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = Path(path)
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        logger.info("LoadImageJob start path=%s", self.path)
        try:
            data = load(self.path)
        except Exception as exc:  # noqa: BLE001 — surface any I/O failure to UI
            logger.exception("LoadImageJob failed path=%s", self.path)
            self.signals.error.emit(str(exc))
            return
        logger.info(
            "LoadImageJob done path=%s shape=%s dtype=%s",
            self.path,
            data.pixels.shape,
            data.pixels.dtype,
        )
        self.signals.loaded.emit(data)


class SaveImageJob(QRunnable):
    """Save an image on a worker thread."""

    def __init__(self, path: Path, image: ImageData, *, quality: int = 95) -> None:
        super().__init__()
        self.path = Path(path)
        self.image = image
        self.quality = quality
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        logger.info("SaveImageJob start path=%s quality=%d", self.path, self.quality)
        try:
            save(self.path, self.image, quality=self.quality)
        except Exception as exc:  # noqa: BLE001 — surface any I/O failure to UI
            logger.exception("SaveImageJob failed path=%s", self.path)
            self.signals.error.emit(str(exc))
            return
        logger.info("SaveImageJob done path=%s", self.path)
        self.signals.saved.emit(self.path)


class RenderPreviewJob(QRunnable):
    """Render a recipe preview on a worker thread."""

    def __init__(
        self,
        pixels: npt.NDArray[np.float32],
        recipe: Recipe,
    ) -> None:
        super().__init__()
        self.pixels = pixels
        self.recipe = recipe
        self.signals = PreviewSignals()

    @Slot()
    def run(self) -> None:
        logger.debug(
            "RenderPreviewJob start shape=%s steps=%d",
            self.pixels.shape,
            len(self.recipe.steps),
        )
        try:
            out = Renderer().render(self.pixels, self.recipe, preview=True)
        except Exception as exc:  # noqa: BLE001 — surface any failure to UI
            logger.exception("RenderPreviewJob failed")
            self.signals.error.emit(str(exc))
            return
        logger.debug("RenderPreviewJob done shape=%s", out.shape)
        self.signals.finished.emit(out)
