"""Tests for rotate op."""

import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop

from photoai.core.ops.rotate import rotate


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(rotate, sample_img))


def test_ninety_degrees_swaps_dimensions(sample_img: npt.NDArray[np.float32]) -> None:
    h, w = sample_img.shape[:2]
    out = apply_op(rotate, sample_img, angle=90)
    assert out.shape[0] == w
    assert out.shape[1] == h
