"""Tests for core.histogram."""

import numpy as np
import pytest

from photoai.core.histogram import HISTOGRAM_BINS, histogram_bins


def test_solid_color_peaks_in_one_bin_per_channel() -> None:
    rgb = np.zeros((4, 5, 3), dtype=np.uint8)
    rgb[..., 0] = 255
    bins = histogram_bins(rgb)
    assert bins.shape == (3, HISTOGRAM_BINS)
    assert bins[0, -1] == 1.0
    assert bins[1, 0] == 1.0
    assert bins[2, 0] == 1.0


def test_no_pixels_gives_all_zeros() -> None:
    bins = histogram_bins(np.empty((0, 3), dtype=np.uint8))
    assert bins.shape == (3, HISTOGRAM_BINS)
    assert not bins.any()


def test_heights_share_one_scale() -> None:
    rgb = np.zeros((2, 2, 3), dtype=np.uint8)
    rgb[0, 0] = (255, 255, 255)
    bins = histogram_bins(rgb)
    assert bins[0, 0] == 1.0
    assert bins[0, -1] == pytest.approx(1 / 3)
