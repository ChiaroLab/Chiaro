"""Tests for white_balance op."""

import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop

from photoai.core.ops.white_balance import white_balance


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(white_balance, sample_img))


def test_positive_temperature_raises_red_over_blue(
    sample_img: npt.NDArray[np.float32],
) -> None:
    out = apply_op(white_balance, sample_img, temperature=80)
    src_ratio = float(sample_img[..., 0].mean() / max(sample_img[..., 2].mean(), 1e-6))
    out_ratio = float(out[..., 0].mean() / max(out[..., 2].mean(), 1e-6))
    assert out_ratio > src_ratio
