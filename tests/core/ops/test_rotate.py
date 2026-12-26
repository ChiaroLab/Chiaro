"""Tests for rotate op."""

import numpy as np
import numpy.typing as npt
import pytest
from helpers import apply_op, assert_noop

from photoai.core.ops.rotate import rotate


def test_default_is_noop(sample_img: npt.NDArray[np.float32]) -> None:
    assert_noop(sample_img, apply_op(rotate, sample_img))


def test_ninety_degrees_swaps_dimensions(sample_img: npt.NDArray[np.float32]) -> None:
    h, w = sample_img.shape[:2]
    out = apply_op(rotate, sample_img, angle=90)
    assert out.shape[0] == w
    assert out.shape[1] == h


@pytest.mark.parametrize("shape", [(300, 400, 3), (400, 300, 3), (100, 900, 3)])
@pytest.mark.parametrize("angle", [0.1, 5, -30, 45, 90, 135, -180])
def test_no_black_is_added(shape: tuple[int, int, int], angle: float) -> None:
    white = np.ones(shape, dtype=np.float32)

    out = apply_op(rotate, white, angle=angle)

    assert float(out.min()) > 0.999


@pytest.mark.parametrize("shape", [(300, 400, 3), (400, 300, 3), (100, 900, 3)])
@pytest.mark.parametrize("angle", [0.1, 5, -30, 45, 90, 135, -180])
def test_output_fits_inside_the_rotated_photo(shape: tuple[int, int, int], angle: float) -> None:
    height, width = shape[:2]

    out_height, out_width = rotate(np.ones(shape, dtype=np.float32), angle=angle).shape[:2]

    # Turned back, the output's bounding box must lie within the photo.
    cos, sin = abs(np.cos(np.radians(angle))), abs(np.sin(np.radians(angle)))
    assert out_width * cos + out_height * sin <= width + 1e-3
    assert out_width * sin + out_height * cos <= height + 1e-3


def test_small_rotation_keeps_most_of_the_photo() -> None:
    img = np.ones((300, 400, 3), dtype=np.float32)

    height, width = apply_op(rotate, img, angle=5).shape[:2]

    # Largest rectangle inside a 400x300 frame turned by 5 degrees.
    assert (width, height) == (378, 268)


@pytest.mark.parametrize(("angle", "quarter_turns"), [(90, 1), (-90, -1), (180, 2)])
def test_quarter_turns_keep_every_pixel(
    sample_img: npt.NDArray[np.float32], angle: float, quarter_turns: int
) -> None:
    out = apply_op(rotate, sample_img, angle=angle)

    np.testing.assert_allclose(out, np.rot90(sample_img, k=quarter_turns), atol=1e-6)
