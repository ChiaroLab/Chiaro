"""Tests for contrast op."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops.contrast import contrast
from tests.core.ops.helpers import assert_noop, luma


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, contrast(sample_img))


def test_positive_contrast_spreads_luma(sample_img: npt.NDArray[np.float32]) -> None:
    out = contrast(sample_img, amount=50)
    assert float(luma(out).std()) > float(luma(sample_img).std())
