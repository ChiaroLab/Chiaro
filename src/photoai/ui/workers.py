"""Background jobs for image I/O, preview rendering and photo analysis."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import numpy.typing as npt
from PySide6.QtCore import QObject, QRunnable, Signal, Slot
from PySide6.QtGui import QImage

from photoai.analysis.diagnose import diagnose
from photoai.analysis.metrics import ANALYSIS_LONG_EDGE_PX, compute_metrics
from photoai.core.image_io import ImageData, MetadataPolicy, load, save, to_uint8
from photoai.core.pipeline import Renderer, downscale_for_preview
from photoai.core.recipe import Recipe
from photoai.log import get_logger

logger = get_logger(__name__)


class WorkerSignals(QObject):
    """Signals emitted by I/O workers."""

    loaded = Signal(object)  # ImageData
    saved = Signal(object)  # Path
    error = Signal(str)


class RenderPreviewSignals(QObject):
    """Signals emitted by preview render workers."""

    finished = Signal(int, object, object)  # generation or version, before QImage, after QImage
    error = Signal(str)


class AnalyzeSignals(QObject):
    """Signals emitted by photo analysis workers."""

    finished = Signal(object)  # list[Diagnosis]
    error = Signal(str)


def pixels_to_qimage(pixels: npt.NDArray[np.floating]) -> QImage:
    """Convert float32 RGB [0, 1] pixels to a QImage, which is safe to build in a worker."""
    if pixels.ndim != 3 or pixels.shape[2] != 3:
        msg = f"Expected HxWx3 RGB array, got shape {pixels.shape}"
        raise ValueError(msg)

    uint8 = to_uint8(pixels)
    height, width, _ = uint8.shape
    bytes_per_line = 3 * width
    # The copy owns its pixels; the original only borrows the array's buffer.
    return QImage(
        uint8.data,
        width,
        height,
        bytes_per_line,
        QImage.Format.Format_RGB888,
    ).copy()


class LoadImageJob(QRunnable):
    """Load an image path on a worker thread."""

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = Path(path)
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        logger.info("LoadImageJob start file=%s", self.path.name)
        try:
            data = load(self.path)
        except Exception as exc:  # noqa: BLE001 — surface any I/O failure to UI
            logger.exception("LoadImageJob failed path=%s", self.path)
            self.signals.error.emit(str(exc))
            return
        logger.info(
            "LoadImageJob done file=%s shape=%s dtype=%s",
            self.path.name,
            data.pixels.shape,
            data.pixels.dtype,
        )
        self.signals.loaded.emit(data)


class SaveImageJob(QRunnable):
    """Render the recipe at full resolution and save the result on a worker thread."""

    def __init__(
        self,
        path: Path,
        image: ImageData,
        recipe: Recipe,
        *,
        metadata: MetadataPolicy,
        quality: int = 95,
    ) -> None:
        super().__init__()
        self.path = Path(path)
        self.image = image
        self.recipe = recipe
        self.metadata = metadata
        self.quality = quality
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        logger.info("SaveImageJob start file=%s quality=%d", self.path.name, self.quality)
        try:
            pixels = Renderer().render(self.image.pixels, self.recipe, preview=False)
            edited = replace(self.image, pixels=pixels)
            save(self.path, edited, quality=self.quality, metadata=self.metadata)
        except Exception as exc:  # noqa: BLE001 — surface any render or I/O failure to UI
            logger.exception("SaveImageJob failed path=%s", self.path)
            self.signals.error.emit(str(exc))
            return
        logger.info("SaveImageJob done file=%s", self.path.name)
        self.signals.saved.emit(self.path)


class RenderPreviewJob(QRunnable):
    """Render before/after preview images on a worker thread."""

    def __init__(
        self,
        image: ImageData,
        recipe: Recipe,
        renderer: Renderer,
        *,
        generation: int,
        clear_first: bool = False,
    ) -> None:
        super().__init__()
        self.image = image
        self.recipe = recipe
        self.renderer = renderer
        self.generation = generation
        self.clear_first = clear_first
        self.signals = RenderPreviewSignals()

    @Slot()
    def run(self) -> None:
        logger.debug(
            "RenderPreviewJob start generation=%d shape=%s steps=%d clear=%s",
            self.generation,
            self.image.pixels.shape,
            len(self.recipe.steps),
            self.clear_first,
        )
        try:
            if self.clear_first:
                self.renderer.clear()
            pixels = self.image.pixels
            before_pixels = self.renderer.preview_base(pixels)
            after_pixels = self.renderer.render(pixels, self.recipe, preview=True)
            before = pixels_to_qimage(before_pixels)
            after = pixels_to_qimage(after_pixels)
        except Exception as exc:  # noqa: BLE001 — surface any render failure to UI
            logger.exception("RenderPreviewJob failed generation=%d", self.generation)
            self.signals.error.emit(str(exc))
            return
        logger.debug(
            "RenderPreviewJob done generation=%d before=%sx%s after=%sx%s",
            self.generation,
            before.width(),
            before.height(),
            after.width(),
            after.height(),
        )
        self.signals.finished.emit(self.generation, before, after)


class AnalyzeJob(QRunnable):
    """Diagnose the unedited photo at a fixed, reduced size on a worker thread."""

    def __init__(self, image: ImageData) -> None:
        super().__init__()
        self.image = image
        self.signals = AnalyzeSignals()

    @Slot()
    def run(self) -> None:
        try:
            pixels = self.image.pixels
            preview = downscale_for_preview(pixels, ANALYSIS_LONG_EDGE_PX)
            preview_scale = max(preview.shape[:2]) / max(pixels.shape[:2])
            diagnoses = diagnose(compute_metrics(preview), preview_scale=preview_scale)
        except Exception as exc:  # noqa: BLE001 — surface any analysis failure to UI
            logger.exception("AnalyzeJob failed")
            self.signals.error.emit(str(exc))
            return
        logger.info("AnalyzeJob found %s", [str(found.problem) for found in diagnoses])
        self.signals.finished.emit(diagnoses)


class RenderFullJob(QRunnable):
    """Render before/after images of the whole photo at full size on a worker thread."""

    def __init__(
        self, image: ImageData, recipe: Recipe, *, version: int, include_before: bool
    ) -> None:
        super().__init__()
        self.image = image
        self.recipe = recipe
        self.version = version
        self.include_before = include_before
        self.signals = RenderPreviewSignals()

    @Slot()
    def run(self) -> None:
        try:
            pixels = self.image.pixels
            before = pixels_to_qimage(pixels) if self.include_before else None
            after = pixels_to_qimage(Renderer().render(pixels, self.recipe, preview=False))
        except Exception as exc:  # noqa: BLE001 — surface any render failure to UI
            logger.exception("RenderFullJob failed version=%d", self.version)
            self.signals.error.emit(str(exc))
            return
        self.signals.finished.emit(self.version, before, after)
