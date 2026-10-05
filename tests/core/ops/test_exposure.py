"""Tests for exposure op."""

import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop, luma

from photoai.core.ops.exposure import exposure


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(exposure, sample_img))


def test_positive_ev_raises_mean_luma(sample_img: npt.NDArray[np.float32]) -> None:
    out = apply_op(exposure, sample_img, ev=1.0)
    assert float(luma(out).mean()) > float(luma(sample_img).mean())
