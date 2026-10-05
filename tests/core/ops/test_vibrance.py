"""Tests for vibrance op."""

import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop, chroma

from photoai.core.ops.vibrance import vibrance


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(vibrance, sample_img))


def test_positive_vibrance_prefers_low_chroma() -> None:
    img = np.zeros((1, 2, 3), dtype=np.float32)
    img[0, 0] = [0.50, 0.48, 0.52]  # low chroma
    img[0, 1] = [0.85, 0.15, 0.15]  # high chroma
    c0 = chroma(img)
    out = apply_op(vibrance, img, amount=80)
    c1 = chroma(out)
    assert float(c1[0, 0] / c0[0, 0]) > float(c1[0, 1] / c0[0, 1])
