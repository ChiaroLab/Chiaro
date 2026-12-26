"""Centred crop rectangles for the Adjust panel's aspect presets."""

from typing import Final

# Preset label -> width / height; None keeps the full frame.
CROP_PRESETS: Final[dict[str, float | None]] = {
    "Original": None,
    "1:1": 1.0,
    "4:5": 4 / 5,
    "16:9": 16 / 9,
}
DEFAULT_CROP_PRESET: Final = "Original"


def centered_crop(width: int, height: int, aspect: float | None) -> dict[str, float]:
    """Return the largest centred crop of ``aspect`` as normalized crop-op params.

    ``aspect`` is width / height; None returns the full frame. The keys match
    the ``crop`` op's params: left, top, right, bottom in [0, 1].
    """
    if width <= 0 or height <= 0:
        msg = f"Image size must be positive, got {width}x{height}"
        raise ValueError(msg)
    if aspect is None:
        return {"left": 0.0, "top": 0.0, "right": 1.0, "bottom": 1.0}
    if aspect <= 0:
        msg = f"Aspect ratio must be positive, got {aspect}"
        raise ValueError(msg)

    image_aspect = width / height
    if aspect < image_aspect:
        # Target is narrower than the image: keep full height, trim the sides.
        margin = (1.0 - aspect / image_aspect) / 2.0
        return {"left": margin, "top": 0.0, "right": 1.0 - margin, "bottom": 1.0}
    margin = (1.0 - image_aspect / aspect) / 2.0
    return {"left": 0.0, "top": margin, "right": 1.0, "bottom": 1.0 - margin}
