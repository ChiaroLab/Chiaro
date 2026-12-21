"""RGB histogram counting for 8-bit images."""

from typing import Final

import numpy as np
import numpy.typing as npt

HISTOGRAM_BINS: Final = 56
_CHANNELS: Final = 3
_LEVELS: Final = 256


def histogram_bins(
    rgb: npt.NDArray[np.uint8], bins: int = HISTOGRAM_BINS
) -> npt.NDArray[np.float64]:
    """Return R, G, B bin heights scaled to [0, 1], shape ``(3, bins)``.

    ``rgb`` holds uint8 pixels shaped ``(H, W, 3)`` or ``(N, 3)``. Heights share
    one scale (the tallest bin of any channel is 1). No pixels give all zeros.
    """
    pixels = rgb.reshape(-1, _CHANNELS)
    counts = np.stack(
        [
            np.histogram(pixels[:, channel], bins=bins, range=(0, _LEVELS))[0]
            for channel in range(_CHANNELS)
        ]
    ).astype(np.float64)
    peak = counts.max()
    return counts / peak if peak > 0 else counts
