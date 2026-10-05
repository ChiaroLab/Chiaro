"""Rotate / straighten by an arbitrary angle in degrees."""

import cv2
import numpy as np
import numpy.typing as npt

from photoai.core.recipe import Param
from photoai.core.registry import register_op

_PARAMS = (Param(name="angle", min=-180, max=180, default=0, step=0.1, label="Straighten"),)


def rotate(
    img: npt.NDArray[np.float32],
    *,
    angle: float = 0.0,
) -> npt.NDArray[np.float32]:
    """Rotate counterclockwise by ``angle`` degrees; expand canvas, fill black."""
    if angle == 0.0:
        return img.copy()

    h, w = img.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), float(angle), 1.0)
    cos = abs(matrix[0, 0])
    sin = abs(matrix[0, 1])
    new_w = int(h * sin + w * cos)
    new_h = int(h * cos + w * sin)
    matrix[0, 2] += (new_w - w) / 2.0
    matrix[1, 2] += (new_h - h) / 2.0
    out = cv2.warpAffine(
        img,
        matrix,
        (new_w, new_h),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(0.0, 0.0, 0.0),
    )
    return out.astype(np.float32, copy=False)


def register() -> None:
    register_op("rotate", params=_PARAMS)(rotate)


register()
