"""RGB histogram computation and widget."""

from pathlib import Path

import numpy as np
import pytest
from PySide6.QtGui import QColor, QImage, QPixmap
from pytestqt.qtbot import QtBot

from photoai.ui.panels.histogram import (
    HISTOGRAM_BINS,
    HistogramMode,
    HistogramWidget,
    compute_histogram,
)

_FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "images"


def _solid(width: int, height: int, color: QColor) -> QImage:
    image = QImage(width, height, QImage.Format.Format_RGB888)
    image.fill(color)
    return image


def test_solid_colour_fills_one_bin_per_channel(qtbot: QtBot) -> None:
    bins = compute_histogram(_solid(40, 30, QColor(255, 0, 128)))

    assert bins.shape == (4, HISTOGRAM_BINS)
    red, green, blue, _ = bins
    assert red[-1] == 1.0
    assert red[:-1].sum() == 0.0
    assert green[0] == 1.0
    assert green[1:].sum() == 0.0
    assert blue[HISTOGRAM_BINS // 2] == 1.0


def test_width_not_multiple_of_four_ignores_row_padding(qtbot: QtBot) -> None:
    # 5 px * 3 bytes = 15 bytes per row, padded to 16: the pad byte must not be counted.
    bins = compute_histogram(_solid(5, 7, QColor(255, 255, 255)))

    assert np.array_equal(bins[:, -1], [1.0, 1.0, 1.0, 1.0])
    assert bins[:, :-1].sum() == 0.0


def test_heights_share_one_scale(qtbot: QtBot) -> None:
    image = _solid(10, 10, QColor(0, 0, 0))
    for x in range(5):
        for y in range(10):
            image.setPixelColor(x, y, QColor(255, 0, 0))

    red, green, _, _ = compute_histogram(image)

    # Red splits 50/50 between its end bins; green is entirely in bin 0.
    assert green[0] == 1.0
    assert red[0] == 0.5
    assert red[-1] == 0.5


def test_null_image_gives_zeros(qtbot: QtBot) -> None:
    bins = compute_histogram(QImage())

    assert bins.shape == (4, HISTOGRAM_BINS)
    assert not bins.any()


def test_non_rgb888_input_is_converted(qtbot: QtBot) -> None:
    image = QImage(8, 8, QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 255, 0))

    red, green, blue, _ = compute_histogram(image)

    assert green[-1] == 1.0
    assert red[0] == 1.0
    assert blue[0] == 1.0


def test_underexposed_fixture_is_darker_than_overexposed(qtbot: QtBot) -> None:
    centres = np.arange(HISTOGRAM_BINS)

    def mean_bin(name: str) -> float:
        bins = compute_histogram(QImage(str(_FIXTURES / name)))[3]
        return float((bins * centres).sum() / bins.sum())

    assert mean_bin("02_underexposed.jpg") < mean_bin("03_overexposed.jpg")


def test_widget_updates_and_clears(qtbot: QtBot) -> None:
    widget = HistogramWidget()
    qtbot.addWidget(widget)
    assert not widget.bins().any()

    widget.set_pixmap(QPixmap.fromImage(_solid(800, 600, QColor(255, 255, 255))))
    assert widget.bins()[:, -1].tolist() == [1.0, 1.0, 1.0, 1.0]
    assert not widget.grab().isNull()

    widget.set_pixmap(None)
    assert not widget.bins().any()


@pytest.mark.parametrize("mode", list(HistogramMode))
def test_every_mode_renders(qtbot: QtBot, mode: HistogramMode) -> None:
    widget = HistogramWidget()
    qtbot.addWidget(widget)
    widget.set_pixmap(QPixmap.fromImage(_solid(64, 64, QColor(200, 100, 50))))

    widget.set_mode(mode)

    assert widget.mode() is mode
    assert not widget.grab().isNull()


def test_default_mode_is_rgb(qtbot: QtBot) -> None:
    widget = HistogramWidget()
    qtbot.addWidget(widget)

    assert widget.mode() is HistogramMode.RGB
