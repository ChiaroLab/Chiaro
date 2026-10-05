"""Tests for highlights op."""

import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop, luma

from photoai.core.ops.highlights import highlights


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(highlights, sample_img))


def test_negative_highlights_lowers_bright_percentile(
    sample_img: npt.NDArray[np.float32],
) -> None:
    out = apply_op(highlights, sample_img, amount=-80)
    assert float(np.percentile(luma(out), 95)) < float(np.percentile(luma(sample_img), 95))
