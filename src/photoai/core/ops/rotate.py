"""Rotate / straighten by an arbitrary angle in degrees."""

import math

import cv2
import numpy as np
import numpy.typing as npt

from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="angle", min=-180, max=180, default=0, step=0.1, label="Straighten"),)

# Keeps float error from rounding an exact size, as at 90 degrees, down by a pixel.
_SIZE_TOLERANCE_PX = 1e-6


def nearest_quarter_turn(angle: float) -> float:
    """Return the multiple of 90 degrees closest to ``angle``."""
    return 90.0 * round(angle / 90.0)


def rotated_size(width: int, height: int, angle: float) -> tuple[int, int]:
    """Return the (width, height) ``rotate`` gives a photo of this size.

    It is the largest upright rectangle inside the rotated photo.
    """
    sin = abs(math.sin(math.radians(angle)))
    cos = abs(math.cos(math.radians(angle)))
    short_side = min(width, height)
    if short_side <= 2.0 * sin * cos * max(width, height):
        # Only the photo's long edges limit the rectangle, which touches them with two corners.
        across, along = short_side / (2.0 * sin), short_side / (2.0 * cos)
        inner_width, inner_height = (across, along) if width >= height else (along, across)
    else:
        cos_double = cos**2 - sin**2
        inner_width = (width * cos - height * sin) / cos_double
        inner_height = (height * cos - width * sin) / cos_double
    return _whole_pixels(inner_width), _whole_pixels(inner_height)


def _whole_pixels(length: float) -> int:
    return max(1, math.floor(length + _SIZE_TOLERANCE_PX))


def rotate(
    img: npt.NDArray[np.float32],
    *,
    angle: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Rotate counterclockwise by ``angle`` degrees and trim the empty corners."""
    if angle == 0.0:
        return img.copy()

    h, w = img.shape[:2]
    new_w, new_h = rotated_size(w, h, angle)
    # Pixel centers sit on whole coordinates, so the middle of a row is (w - 1) / 2.
    matrix = cv2.getRotationMatrix2D(((w - 1) / 2.0, (h - 1) / 2.0), float(angle), 1.0)
    matrix[0, 2] += (new_w - w) / 2.0
    matrix[1, 2] += (new_h - h) / 2.0
    out = cv2.warpAffine(
        img,
        matrix,
        (new_w, new_h),
        flags=cv2.INTER_LINEAR,
        # Rounding can sample a hair outside the photo; black there would darken the edge.
        borderMode=cv2.BORDER_REPLICATE,
    )
    return out.astype(np.float32, copy=False)


def register() -> None:
    register_op("rotate", params=_PARAMS)(rotate)


register()
