"""RGB and luminance histogram counting for 8-bit images."""

from typing import Final

import numpy as np
import numpy.typing as npt

HISTOGRAM_BINS: Final = 56
_CHANNELS: Final = 3
_LEVELS: Final = 256
_REC709_LUMA_WEIGHTS: Final = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def _bin_counts(values: npt.NDArray[np.number], bins: int) -> npt.NDArray[np.float64]:
    return np.histogram(values, bins=bins, range=(0, _LEVELS))[0].astype(np.float64)


def _normalized(counts: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    peak = counts.max()
    return counts / peak if peak > 0 else counts


def histogram_bins(
    rgb: npt.NDArray[np.uint8], bins: int = HISTOGRAM_BINS
) -> npt.NDArray[np.float64]:
    """Return R, G, B and luma bin heights in [0, 1], shape ``(4, bins)``.

    ``rgb`` holds uint8 pixels shaped ``(H, W, 3)`` or ``(N, 3)``. The R, G, B
    rows share one scale (the tallest of them is 1); the luma row (Rec. 709
    weights) is scaled by its own peak so it reads clearly on its own. No pixels
    give all zeros.
    """
    pixels = rgb.reshape(-1, _CHANNELS)
    channel_counts = np.stack(
        [_bin_counts(pixels[:, channel], bins) for channel in range(_CHANNELS)]
    )
    luma_counts = _bin_counts(pixels.astype(np.float32) @ _REC709_LUMA_WEIGHTS, bins)
    return np.vstack([_normalized(channel_counts), _normalized(luma_counts)])
