"""Tests for shadows op."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops.shadows import shadows
from tests.core.ops.helpers import assert_noop, luma


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, shadows(sample_img))


def test_positive_shadows_lifts_dark_percentile(sample_img: npt.NDArray[np.float32]) -> None:
    out = shadows(sample_img, amount=80)
    assert float(np.percentile(luma(out), 5)) > float(np.percentile(luma(sample_img), 5))
