"""Tests for highlights op."""

import numpy as np
import numpy.typing as npt
import pytest
from helpers import apply_op, assert_noop, luma

from photoai.core.ops.highlights import highlights


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(highlights, sample_img))


def test_negative_highlights_lowers_bright_percentile(
    sample_img: npt.NDArray[np.float32],
) -> None:
    out = apply_op(highlights, sample_img, amount=-80)
    assert float(np.percentile(luma(out), 95)) < float(np.percentile(luma(sample_img), 95))


@pytest.mark.parametrize("amount", [-40, -60, -80, -100])
def test_negative_highlights_never_reverse_tones(amount: float) -> None:
    ramp = np.linspace(0.0, 4.0, 401, dtype=np.float32)
    gray = np.repeat(ramp[np.newaxis, :, np.newaxis], 3, axis=2)

    out = apply_op(highlights, gray, amount=amount)

    assert np.all(np.diff(out[0, :, 0]) > 0)


def test_strongest_recovery_brings_every_tone_below_white() -> None:
    overexposed = np.full((1, 1, 3), 8.0, dtype=np.float32)

    assert float(apply_op(highlights, overexposed, amount=-100).max()) < 1.0
