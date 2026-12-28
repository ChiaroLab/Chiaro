"""Unsharp-mask sharpening."""

import cv2
import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip01
from photoai.core.recipe import Param
from photoai.core.registry import register_op

# Below this sigma a sampled Gaussian loses most of its spread.
_MIN_SAMPLED_SIGMA = 0.5

_PARAMS = (
    Param(name="amount", min=0, max=200, default=0, step=1, label="Sharpen"),
    Param(
        name="radius",
        min=0.5,
        max=10,
        default=1.0,
        step=0.1,
        label="Radius",
        is_pixel_length=True,
    ),
)


def _gaussian_blur(img: npt.NDArray[np.float32], sigma: float) -> npt.NDArray[np.float32]:
    if sigma < _MIN_SAMPLED_SIGMA:
        # Three taps whose variance is exactly sigma squared.
        side = sigma**2 / 2.0
        kernel = np.array([side, 1.0 - 2.0 * side, side], dtype=np.float32)
        return np.asarray(cv2.sepFilter2D(img, -1, kernel, kernel), dtype=np.float32)
    size = max(3, int(round(sigma * 6)) | 1)
    blurred = cv2.GaussianBlur(img, (size, size), sigmaX=sigma, sigmaY=sigma)
    return np.asarray(blurred, dtype=np.float32)


def sharpen(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
    radius: float = 1.0,
) -> npt.NDArray[np.float32]:
    """Unsharp mask. ``amount=0`` is a no-op regardless of radius."""
    if amount == 0.0:
        return img.copy()
    # Values above white would widen the halos around bright edges.
    clipped = clip01(img)
    blurred = _gaussian_blur(clipped, float(radius))
    strength = float(amount) / 100.0
    # Reusing the blurred buffer saves two full-size copies.
    sharpened = cv2.addWeighted(clipped, 1.0 + strength, blurred, -strength, 0.0, dst=blurred)
    return np.asarray(np.clip(sharpened, 0.0, 1.0, out=sharpened), dtype=np.float32)


def register() -> None:
    register_op("sharpen", params=_PARAMS)(sharpen)


register()
