"""Deterministic image measurements used to diagnose a photo."""

from dataclasses import dataclass
from typing import Final, NamedTuple

import cv2
import numpy as np
import numpy.typing as npt

from photoai.core.ops._color import luma

# The size the diagnosis limits were tuned at.
ANALYSIS_LONG_EDGE_PX: Final = 1600

_CLIPPED_BLACK: Final = 0.01
_CLIPPED_WHITE: Final = 0.99
_MIN_LUMA_VARIANCE: Final = 1e-8  # below this the image has no detail to judge

# Second-difference filter that ignores gradual tones; the divisor keeps noise at its own scale.
_NOISE_FILTER: Final = (
    np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], dtype=np.float32) / 6.0
).astype(np.float32)
_MAD_TO_SIGMA: Final = 1.4826  # for normally distributed noise
_FLAT_AREA_PERCENT: Final = 20
_FLATNESS_BLUR_SIGMA_PX: Final = 2.0
# Clipping hides noise, so near-black and near-white pixels would make a photo look clean.
_NOISE_LUMA_RANGE: Final = (0.05, 0.95)

_TILT_LONG_EDGE_PX: Final = 600
_CANNY_LIMITS: Final = (50, 150)
_HOUGH_ANGLE_STEP_RADIANS: Final = np.pi / 720
_HOUGH_VOTES: Final = 60
_HOUGH_MAX_GAP_PX: Final = 8
_MIN_LINE_WIDTH_SHARE: Final = 0.2
_MAX_TILT_DEGREES: Final = 20.0
_SAME_ANGLE_DEGREES: Final = 1.0


@dataclass(frozen=True)
class ImageMetrics:
    """Measurements of one photo. Luma and noise use the image's [0, 1] scale."""

    mean_luma: float
    p95_luma: float
    clipped_shadows: float  # share of pixels
    clipped_highlights: float  # share of pixels
    luma_std: float
    luma_spread: float  # 95th minus 5th percentile
    cast_a: float  # mean Lab a*: green (-) to magenta (+)
    cast_b: float  # mean Lab b*: blue (-) to yellow (+)
    mean_chroma: float
    sharpness: float  # Laplacian variance relative to the luma variance
    noise_sigma: float
    tilt_degrees: float  # the ``rotate`` angle that levels the photo
    tilt_line_length: float  # total length of the lines at that angle, in image widths
    tilt_agreement: float  # their share of the length of all near-horizontal lines


class _Tilt(NamedTuple):
    degrees: float
    line_length: float
    agreement: float


_NO_TILT: Final = _Tilt(0.0, 0.0, 0.0)


def compute_metrics(preview: npt.NDArray[np.float32]) -> ImageMetrics:
    """Measure an RGB image in [0, 1].

    Sharpness, noise and tilt depend on the resolution, so pass an image whose long edge is
    ``ANALYSIS_LONG_EDGE_PX``, or a smaller photo as it is.
    """
    if preview.ndim != 3 or preview.shape[2] != 3 or preview.size == 0:
        msg = f"Expected a non-empty HxWx3 RGB array, got shape {preview.shape}"
        raise ValueError(msg)

    y = luma(preview)
    p5_luma, p95_luma = (float(value) for value in np.percentile(y, (5, 95)))
    clipped_shadows, clipped_highlights = _clipped_shares(preview)
    cast_a, cast_b, mean_chroma = _lab_color(preview)
    tilt = _tilt(y)
    return ImageMetrics(
        mean_luma=float(y.mean()),
        p95_luma=p95_luma,
        clipped_shadows=clipped_shadows,
        clipped_highlights=clipped_highlights,
        luma_std=float(y.std()),
        luma_spread=p95_luma - p5_luma,
        cast_a=cast_a,
        cast_b=cast_b,
        mean_chroma=mean_chroma,
        sharpness=_sharpness(y),
        noise_sigma=_noise_sigma(y),
        tilt_degrees=tilt.degrees,
        tilt_line_length=tilt.line_length,
        tilt_agreement=tilt.agreement,
    )


def _clipped_shares(img: npt.NDArray[np.float32]) -> tuple[float, float]:
    """Return the shares of pixels with every channel at black and at white."""
    # Much faster than taking the minimum and maximum along the channel axis.
    red, green, blue = cv2.split(img)
    brightest = cv2.max(cv2.max(red, green), blue)
    darkest = cv2.min(cv2.min(red, green), blue)
    return float((brightest <= _CLIPPED_BLACK).mean()), float((darkest >= _CLIPPED_WHITE).mean())


def _lab_color(img: npt.NDArray[np.float32]) -> tuple[float, float, float]:
    """Return the mean Lab a*, b* and chroma."""
    _, a, b = cv2.split(cv2.cvtColor(img, cv2.COLOR_RGB2LAB))
    return float(a.mean()), float(b.mean()), float(cv2.magnitude(a, b).mean())


def _sharpness(y: npt.NDArray[np.float32]) -> float:
    """Return fine detail relative to overall contrast, so dark photos don't look blurry."""
    luma_variance = float(y.var())
    if luma_variance < _MIN_LUMA_VARIANCE:
        return 0.0
    return float(cv2.Laplacian(y, cv2.CV_32F).var()) / luma_variance


def _noise_sigma(y: npt.NDArray[np.float32]) -> float:
    """Estimate the noise level from the flattest areas, where texture can't pass for noise."""
    darkest, brightest = _NOISE_LUMA_RANGE
    usable = (y > darkest) & (y < brightest)
    if not usable.any():
        return 0.0
    smooth = cv2.GaussianBlur(y, (0, 0), _FLATNESS_BLUR_SIGMA_PX)
    gradient = cv2.magnitude(
        cv2.Sobel(smooth, cv2.CV_32F, 1, 0), cv2.Sobel(smooth, cv2.CV_32F, 0, 1)
    )
    flat = usable & (gradient <= np.percentile(gradient[usable], _FLAT_AREA_PERCENT))
    high_pass = cv2.filter2D(y, cv2.CV_32F, _NOISE_FILTER)
    return float(np.median(np.abs(high_pass[flat]))) * _MAD_TO_SIGMA


def _tilt(y: npt.NDArray[np.float32]) -> _Tilt:
    """Find the angle that most near-horizontal line length agrees on."""
    small = _shrunk_to(y, _TILT_LONG_EDGE_PX)
    width = small.shape[1]
    degrees, lengths = _near_horizontal_lines(small)
    if degrees.size == 0:
        return _NO_TILT

    same_angle = np.abs(degrees[:, None] - degrees) <= _SAME_ANGLE_DEGREES
    group = same_angle[(same_angle @ lengths).argmax()]
    group_length = float(lengths[group].sum())
    return _Tilt(
        degrees=float(np.average(degrees[group], weights=lengths[group])),
        line_length=group_length / width,
        agreement=group_length / float(lengths.sum()),
    )


def _shrunk_to(y: npt.NDArray[np.float32], long_edge_px: int) -> npt.NDArray[np.float32]:
    scale = long_edge_px / max(y.shape)
    if scale >= 1.0:
        return y
    height, width = y.shape
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return np.asarray(cv2.resize(y, size, interpolation=cv2.INTER_AREA), dtype=np.float32)


def _near_horizontal_lines(
    y: npt.NDArray[np.float32],
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Return the angles (degrees, positive when falling to the right) and lengths (px)."""
    edges = cv2.Canny((np.clip(y, 0.0, 1.0) * 255.0).astype(np.uint8), *_CANNY_LIMITS)
    segments = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=_HOUGH_ANGLE_STEP_RADIANS,
        threshold=_HOUGH_VOTES,
        minLineLength=y.shape[1] * _MIN_LINE_WIDTH_SHARE,
        maxLineGap=_HOUGH_MAX_GAP_PX,
    )
    if segments is None:
        return np.empty(0), np.empty(0)
    x0, y0, x1, y1 = np.asarray(segments, dtype=np.float64).reshape(-1, 4).T
    degrees = np.degrees(np.arctan2(y1 - y0, x1 - x0))
    lengths = np.hypot(x1 - x0, y1 - y0)
    near_horizontal = np.abs(degrees) <= _MAX_TILT_DEGREES
    return degrees[near_horizontal], lengths[near_horizontal]
