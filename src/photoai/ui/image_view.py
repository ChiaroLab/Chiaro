"""Simple fitted image preview widget."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap, QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget


class ImageView(QLabel):
    """Display a float32 RGB image scaled to fit the widget."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(200, 200)
        self.setText("Open an image to begin")
        self._pixmap: QPixmap | None = None

    def set_image(self, pixels: npt.NDArray[np.floating]) -> None:
        """Show float32 RGB [0, 1] pixels."""
        if pixels.ndim != 3 or pixels.shape[2] != 3:
            msg = f"Expected HxWx3 RGB array, got shape {pixels.shape}"
            raise ValueError(msg)

        uint8 = np.ascontiguousarray(np.clip(np.asarray(pixels) * 255.0, 0, 255).astype(np.uint8))
        height, width, _ = uint8.shape
        bytes_per_line = 3 * width
        qimage = QImage(
            uint8.data,
            width,
            height,
            bytes_per_line,
            QImage.Format.Format_RGB888,
        ).copy()
        self._pixmap = QPixmap.fromImage(qimage)
        self.setText("")
        self._update_scaled()

    def clear_image(self) -> None:
        """Reset to the empty placeholder."""
        self._pixmap = None
        self.clear()
        self.setText("Open an image to begin")

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 — Qt override
        super().resizeEvent(event)
        self._update_scaled()

    def _update_scaled(self) -> None:
        if self._pixmap is None or self._pixmap.isNull():
            return
        scaled = self._pixmap.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(scaled)
