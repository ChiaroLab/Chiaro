"""Tests for the image metrics, on small synthetic images with known properties."""

import dataclasses
import math

import cv2
import numpy as np
import numpy.typing as npt
import pytest

from photoai.analysis.metrics import compute_metrics
from photoai.core.ops.rotate import rotate

_SIZE = 200


def _solid(red: float, green: float, blue: float) -> npt.NDArray[np.float32]:
    return np.full((_SIZE, _SIZE, 3), (red, green, blue), dtype=np.float32)


def _gray(values: npt.NDArray[np.floating]) -> npt.NDArray[np.float32]:
    return np.repeat(values[..., None], 3, axis=2).astype(np.float32)


def _texture() -> npt.NDArray[np.float32]:
    values = np.random.default_rng(seed=0).uniform(0.2, 0.8, (_SIZE, _SIZE))
    return _gray(values)


def _horizon(slope_degrees: float) -> npt.NDArray[np.float32]:
    """Bright sky over dark ground; the horizon goes down to the right by ``slope_degrees``."""
    rows, columns = np.mgrid[0:600, 0:600]
    horizon_row = 300 + (columns - 300) * math.tan(math.radians(slope_degrees))
    return _gray(np.where(rows < horizon_row, 0.8, 0.2))


def test_brightness_and_contrast_of_a_two_tone_image() -> None:
    img = _solid(0.2, 0.2, 0.2)
    img[: _SIZE // 2] = 0.8

    metrics = compute_metrics(img)

    assert metrics.mean_luma == pytest.approx(0.5, abs=1e-4)
    assert metrics.p95_luma == pytest.approx(0.8, abs=1e-4)
    assert metrics.luma_spread == pytest.approx(0.6, abs=1e-4)
    assert metrics.luma_std == pytest.approx(0.3, abs=1e-4)


def test_clipping_is_the_share_of_black_and_white_pixels() -> None:
    img = _solid(0.5, 0.5, 0.5)
    img[: _SIZE // 4] = 0.0
    img[_SIZE // 2 :] = 1.0

    metrics = compute_metrics(img)

    assert metrics.clipped_shadows == pytest.approx(0.25)
    assert metrics.clipped_highlights == pytest.approx(0.5)


def test_a_saturated_color_is_not_clipped() -> None:
    metrics = compute_metrics(_solid(1.0, 0.0, 0.0))

    assert metrics.clipped_shadows == 0.0
    assert metrics.clipped_highlights == 0.0


@pytest.mark.parametrize(
    ("color", "field", "sign"),
    [
        ((0.4, 0.4, 0.6), "cast_b", -1),
        ((0.6, 0.6, 0.4), "cast_b", 1),
        ((0.4, 0.6, 0.4), "cast_a", -1),
        ((0.6, 0.4, 0.6), "cast_a", 1),
    ],
    ids=["blue", "yellow", "green", "magenta"],
)
def test_cast_points_toward_the_tint(
    color: tuple[float, float, float], field: str, sign: int
) -> None:
    assert sign * getattr(compute_metrics(_solid(*color)), field) > 5.0


def test_gray_has_no_cast_and_no_chroma() -> None:
    metrics = compute_metrics(_solid(0.5, 0.5, 0.5))

    assert metrics.cast_a == pytest.approx(0.0, abs=0.1)
    assert metrics.cast_b == pytest.approx(0.0, abs=0.1)
    assert metrics.mean_chroma == pytest.approx(0.0, abs=0.1)


def test_opposite_colors_have_chroma_without_a_blue_yellow_cast() -> None:
    img = _solid(0.4, 0.4, 0.6)
    img[: _SIZE // 2] = (0.55, 0.55, 0.38)

    metrics = compute_metrics(img)

    assert metrics.mean_chroma > 15.0
    assert abs(metrics.cast_b) < 5.0


def test_blur_lowers_sharpness() -> None:
    sharp = _texture()
    blurred = np.asarray(cv2.GaussianBlur(sharp, (0, 0), 2.0), dtype=np.float32)

    assert compute_metrics(blurred).sharpness < 0.1 * compute_metrics(sharp).sharpness


def test_darkening_does_not_change_sharpness() -> None:
    img = _texture()

    dark = compute_metrics(img * np.float32(0.25))

    assert dark.sharpness == pytest.approx(compute_metrics(img).sharpness, rel=0.01)


@pytest.mark.parametrize("sigma", [0.01, 0.03])
def test_noise_sigma_matches_the_added_noise(sigma: float) -> None:
    noise = np.random.default_rng(seed=0).normal(0.0, sigma, (_SIZE, _SIZE))

    metrics = compute_metrics(_gray(0.5 + noise))

    assert metrics.noise_sigma == pytest.approx(sigma, rel=0.15)


def test_a_clean_edge_is_not_noise() -> None:
    assert compute_metrics(_horizon(5.0)).noise_sigma < 0.001


@pytest.mark.parametrize("slope_degrees", [-12.0, -4.0, 0.0, 4.0, 12.0])
def test_tilt_is_the_slope_of_the_horizon(slope_degrees: float) -> None:
    metrics = compute_metrics(_horizon(slope_degrees))

    assert metrics.tilt_degrees == pytest.approx(slope_degrees, abs=0.5)
    assert metrics.tilt_line_length > 0.5
    assert metrics.tilt_agreement > 0.9


def test_rotating_by_the_tilt_levels_the_horizon() -> None:
    img = _horizon(6.0)

    leveled = rotate(img, angle=compute_metrics(img).tilt_degrees)

    assert compute_metrics(leveled).tilt_degrees == pytest.approx(0.0, abs=0.5)


def test_steep_lines_are_not_tilt() -> None:
    metrics = compute_metrics(_horizon(40.0))

    assert (metrics.tilt_degrees, metrics.tilt_line_length, metrics.tilt_agreement) == (0, 0, 0)


@pytest.mark.parametrize("level", [0.0, 0.5, 1.0])
def test_a_uniform_image_gives_finite_metrics_without_detail(level: float) -> None:
    metrics = compute_metrics(_solid(level, level, level))

    assert all(math.isfinite(value) for value in dataclasses.astuple(metrics))
    assert metrics.sharpness == 0.0
    assert metrics.noise_sigma == pytest.approx(0.0, abs=1e-6)
    assert metrics.tilt_line_length == 0.0


@pytest.mark.parametrize("shape", [(10, 10), (10, 10, 4), (0, 10, 3)])
def test_rejects_anything_but_a_non_empty_rgb_image(shape: tuple[int, ...]) -> None:
    with pytest.raises(ValueError, match="RGB"):
        compute_metrics(np.zeros(shape, dtype=np.float32))
