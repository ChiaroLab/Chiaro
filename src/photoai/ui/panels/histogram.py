"""RGB histogram of the preview image."""

from typing import Final

import numpy as np
import numpy.typing as npt
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPaintEvent, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from photoai.core.histogram import HISTOGRAM_BINS, histogram_bins
from photoai.ui.theme import qcolor

# Long edge the preview is reduced to before counting, which bounds the work
# done on the UI thread to about 65k pixels.
_MAX_EDGE: Final = 256
_HEIGHT: Final = 84
_CORNER_RADIUS: Final = 8
_BAR_GAP: Final = 1.0
_MIN_BAR_FRACTION: Final = 0.02
_CHANNEL_OPACITY: Final = 0.62
_CHANNEL_COLORS: Final = (QColor("#ff5a4f"), QColor("#3fcf6a"), QColor("#4f8cff"))


def compute_histogram(image: QImage, bins: int = HISTOGRAM_BINS) -> npt.NDArray[np.float64]:
    """Return R, G, B bin heights for ``image``; a null image gives all zeros."""
    if image.isNull():
        return histogram_bins(np.empty((0, 3), dtype=np.uint8), bins)

    rgb = image.convertToFormat(QImage.Format.Format_RGB888)
    # Scanlines are padded to 4-byte boundaries; drop the padding per row.
    rows = np.frombuffer(rgb.constBits(), dtype=np.uint8).reshape(rgb.height(), rgb.bytesPerLine())
    pixels = rows[:, : rgb.width() * 3].reshape(-1, 3)
    return histogram_bins(pixels, bins)


class HistogramWidget(QWidget):
    """Card showing overlapping red, green and blue histograms."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(_HEIGHT)
        self._bins = np.zeros((3, HISTOGRAM_BINS), dtype=np.float64)

    def bins(self) -> npt.NDArray[np.float64]:
        """Bin heights currently drawn, shape ``(3, HISTOGRAM_BINS)``."""
        return self._bins

    def set_pixmap(self, pixmap: QPixmap | None) -> None:
        """Recompute the histogram from ``pixmap``; None or a null pixmap clears it."""
        if pixmap is None or pixmap.isNull():
            image = QImage()
        else:
            image = pixmap.toImage()
            if max(image.width(), image.height()) > _MAX_EDGE:
                image = image.scaled(
                    _MAX_EDGE,
                    _MAX_EDGE,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
        self._bins = compute_histogram(image)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 — Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        card = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setPen(QPen(qcolor("line"), 1))
        painter.setBrush(qcolor("card"))
        painter.drawRoundedRect(card, _CORNER_RADIUS, _CORNER_RADIUS)

        if not self._bins.any():
            return
        plot = QRectF(self.rect()).adjusted(8, 10, -8, -6)
        bar_width = (plot.width() - _BAR_GAP * (HISTOGRAM_BINS - 1)) / HISTOGRAM_BINS
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setOpacity(_CHANNEL_OPACITY)
        # Screen blending makes overlapping channels add up towards white.
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
        for color, heights in zip(_CHANNEL_COLORS, self._bins, strict=True):
            painter.setBrush(color)
            for index, height in enumerate(heights):
                bar_height = max(_MIN_BAR_FRACTION, float(height)) * plot.height()
                x = plot.left() + index * (bar_width + _BAR_GAP)
                painter.drawRect(QRectF(x, plot.bottom() - bar_height, bar_width, bar_height))
