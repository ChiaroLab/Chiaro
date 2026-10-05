"""Shared helpers for core ops tests."""

from collections.abc import Callable

import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import luma

NO_OP_TOL = 1e-4

OpCall = Callable[..., npt.NDArray[np.float32]]


def chroma(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    y = luma(img)[..., None]
    return np.sqrt(((img - y) ** 2).sum(axis=-1)).astype(np.float32)


def apply_op(
    op: OpCall,
    img: npt.NDArray[np.float32],
    **params: float,
) -> npt.NDArray[np.float32]:
    """Run ``op`` and assert the input buffer was not mutated."""
    before = img.copy()
    out = op(img, **params)
    assert np.array_equal(img, before)
    return out


def assert_noop(original: npt.NDArray[np.float32], result: npt.NDArray[np.float32]) -> None:
    assert result.shape == original.shape
    assert result.dtype == np.float32
    assert float(np.max(np.abs(result - original))) < NO_OP_TOL
