"""Shared color helpers for tonal/color ops."""

import numpy as np
import numpy.typing as npt

_REC709_RED = 0.2126
_REC709_GREEN = 0.7152
_REC709_BLUE = 0.0722
# Luma where the soft highlight/shadow masks start ramping up from zero.
_HIGHLIGHT_START = 0.4
_SHADOW_END = 0.6
_MASK_RAMP_WIDTH = 0.6


def luma(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Rec. 709 luminance."""
    return (
        _REC709_RED * img[..., 0] + _REC709_GREEN * img[..., 1] + _REC709_BLUE * img[..., 2]
    ).astype(np.float32, copy=False)


def soft_highlight_mask(y: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Smooth weight in [0, 1] favoring bright pixels."""
    return _eased(np.clip((y - _HIGHLIGHT_START) / _MASK_RAMP_WIDTH, 0.0, 1.0))


def soft_shadow_mask(y: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Smooth weight in [0, 1] favoring dark pixels."""
    return _eased(np.clip((_SHADOW_END - y) / _MASK_RAMP_WIDTH, 0.0, 1.0))


def _eased(ramp: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Return ``ramp ** 1.5``; the square root is much faster than a general power."""
    return ramp * np.sqrt(ramp)


def compress_highlights(y: npt.NDArray[np.float32], strength: float) -> npt.NDArray[np.float32]:
    """Darken bright luma smoothly without reversing tones; at strength 1 all stays below 1."""
    above = np.maximum(y - _HIGHLIGHT_START, 0.0)
    return np.where(
        above > 0.0,
        _HIGHLIGHT_START + above / (1.0 + strength * above / _MASK_RAMP_WIDTH),
        y,
    ).astype(np.float32)


def clip_negative(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    """Drop values below black; values above white stay, so later ops can recover them."""
    return np.maximum(img, 0.0).astype(np.float32, copy=False)


def clip01(img: npt.NDArray[np.float32]) -> npt.NDArray[np.float32]:
    return np.clip(img, 0.0, 1.0).astype(np.float32, copy=False)
