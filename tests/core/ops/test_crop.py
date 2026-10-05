"""Tests for crop op."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops.crop import crop
from tests.core.ops.helpers import assert_noop


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, crop(sample_img))


def test_partial_crop_shrinks_shape(sample_img: npt.NDArray[np.float32]) -> None:
    h, w = sample_img.shape[:2]
    out = crop(sample_img, left=0.25, top=0.25, right=0.75, bottom=0.75)
    assert out.shape[0] < h
    assert out.shape[1] < w
    # Half-frame crop; allow ±1 px from rounding of both edges.
    assert abs(out.shape[0] - h // 2) <= 1
    assert abs(out.shape[1] - w // 2) <= 1
