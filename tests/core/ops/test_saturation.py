"""Tests for saturation op."""

import numpy as np
import numpy.typing as npt

from photoai.core.ops.saturation import saturation
from tests.core.ops.helpers import assert_noop, luma


def _chroma(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    y = luma(img)[..., None]
    return np.sqrt(((img - y) ** 2).sum(axis=-1))


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, saturation(sample_img))


def test_positive_saturation_raises_mean_chroma(sample_img: npt.NDArray[np.float32]) -> None:
    out = saturation(sample_img, amount=60)
    assert float(_chroma(out).mean()) > float(_chroma(sample_img).mean())
