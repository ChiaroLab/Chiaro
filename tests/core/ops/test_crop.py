"""Tests for crop op."""

import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop

from photoai.core.ops.crop import crop


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(crop, sample_img))


def test_partial_crop_shrinks_shape(sample_img: npt.NDArray[np.float32]) -> None:
    h, w = sample_img.shape[:2]
    out = apply_op(crop, sample_img, left=0.25, top=0.25, right=0.75, bottom=0.75)
    assert out.shape[0] < h
    assert out.shape[1] < w
    # Half-frame crop; allow ±1 px from rounding of both edges.
    assert abs(out.shape[0] - h // 2) <= 1
    assert abs(out.shape[1] - w // 2) <= 1


def test_inverted_rect_clamps_without_raise(sample_img: npt.NDArray[np.float32]) -> None:
    out = apply_op(crop, sample_img, left=0.8, top=0.7, right=0.2, bottom=0.3)
    assert out.shape[0] >= 1
    assert out.shape[1] >= 1
    assert out.shape[2] == 3


def test_collapsed_rect_clamps_to_at_least_one_px(
    sample_img: npt.NDArray[np.float32],
) -> None:
    out = apply_op(crop, sample_img, left=0.5, top=0.5, right=0.5, bottom=0.5)
    assert out.shape[0] >= 1
    assert out.shape[1] >= 1
    assert out.shape[2] == 3
