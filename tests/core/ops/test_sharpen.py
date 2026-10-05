"""Tests for sharpen op."""

import cv2
import numpy as np
import numpy.typing as npt
from helpers import apply_op, assert_noop, luma

from photoai.core.ops.sharpen import sharpen


def _laplacian_var(img: npt.NDArray[np.float32]) -> float:
    gray = (luma(img) * 255.0).astype(np.float32)
    return float(cv2.Laplacian(gray, cv2.CV_32F).var())


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(sharpen, sample_img))


def test_positive_amount_raises_laplacian_variance(
    sample_img: npt.NDArray[np.float32],
) -> None:
    out = apply_op(sharpen, sample_img, amount=150, radius=1.0)
    assert _laplacian_var(out) > _laplacian_var(sample_img)
