"""Shared color helpers for tonal/color ops."""

import numpy as np
import numpy.typing as npt


def luma(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Rec. 709 luminance."""
    return (0.2126 * img[..., 0] + 0.7152 * img[..., 1] + 0.0722 * img[..., 2]).astype(np.float32)


def soft_highlight_mask(y: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Smooth weight in [0, 1] favoring bright pixels."""
    return np.clip((y - 0.4) / 0.6, 0.0, 1.0).astype(np.float32) ** 1.5


def soft_shadow_mask(y: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Smooth weight in [0, 1] favoring dark pixels."""
    return np.clip((0.6 - y) / 0.6, 0.0, 1.0).astype(np.float32) ** 1.5


def clip01(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    return np.clip(img, 0.0, 1.0).astype(np.float32)
