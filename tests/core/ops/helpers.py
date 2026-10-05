"""Shared helpers for core ops tests."""

import numpy as np
import numpy.typing as npt

NO_OP_TOL = 1e-4


def luma(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    return 0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]


def assert_noop(original: npt.NDArray[np.float32], result: npt.NDArray[np.float32]) -> None:
    assert result.shape == original.shape
    assert result.dtype == np.float32
    assert float(np.max(np.abs(result - original))) < NO_OP_TOL
