"""Background jobs for image I/O."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, Signal, Slot

from photoai.core.image_io import ImageData, load, save


class WorkerSignals(QObject):
    """Signals emitted by I/O workers."""

    loaded = Signal(object)  # ImageData
    saved = Signal(object)  # Path
    error = Signal(str)


class LoadImageJob(QRunnable):
    """Load an image path on a worker thread."""

    def __init__(self, path: Path) -> None:
        super().__init__()
        self.path = Path(path)
        self.signals = WorkerSignals()

    @Slot()
    def run(self) -> None:
        try:
            data = load(self.path)
        except Exception as exc:  # noqa: BLE001 — surface any I/O failure to UI
            self.signals.error.emit(str(exc))
            return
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
        try:
            save(self.path, self.image, quality=self.quality)
        except Exception as exc:  # noqa: BLE001 — surface any I/O failure to UI
            self.signals.error.emit(str(exc))
            return
        self.signals.saved.emit(self.path)
