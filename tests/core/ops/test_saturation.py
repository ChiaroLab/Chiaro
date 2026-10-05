"""Tests for saturation op."""

import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop, chroma

from photoai.core.ops.saturation import saturation


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(saturation, sample_img))


def test_positive_saturation_raises_mean_chroma(sample_img: npt.NDArray[np.float32]) -> None:
    out = apply_op(saturation, sample_img, amount=60)
    assert float(chroma(out).mean()) > float(chroma(sample_img).mean())
