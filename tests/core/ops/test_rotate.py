"""Tests for rotate op."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops.rotate import rotate
from tests.core.ops.helpers import assert_noop


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, rotate(sample_img))


def test_ninety_degrees_swaps_dimensions(sample_img: npt.NDArray[np.float32]) -> None:
    h, w = sample_img.shape[:2]
    out = rotate(sample_img, angle=90)
    assert out.shape[0] == w
    assert out.shape[1] == h
