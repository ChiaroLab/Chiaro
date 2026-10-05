"""Unsharp-mask sharpening."""

import cv2
import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import clip01
from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (
    Param(name="amount", min=0, max=200, default=0, step=1, label="Sharpen"),
    Param(name="radius", min=0.5, max=3, default=1.0, step=0.1, label="Radius"),
)


def sharpen(
    img: npt.NDArray[np.float32],
    *,
    amount: float = 0.0,
    radius: float = 1.0,
) -> npt.NDArray[np.float32]:
    """Unsharp mask. ``amount=0`` is a no-op regardless of radius."""
    if amount == 0.0:
        return img.copy()
    sigma = max(float(radius), 0.5)
    k = max(3, int(round(sigma * 6)) | 1)
    blurred = cv2.GaussianBlur(img, (k, k), sigmaX=sigma, sigmaY=sigma)
    strength = float(amount) / 100.0
    return clip01(img + (img - blurred) * strength)


def register() -> None:
    register_op("sharpen", params=_PARAMS)(sharpen)


register()
