"""Centred crop rectangles for aspect presets."""

import pytest

from photoai.ui.crop_presets import CROP_PRESETS, DEFAULT_CROP_PRESET, centered_crop


def test_original_keeps_full_frame() -> None:
    assert centered_crop(3000, 2000, None) == {
        "left": 0.0,
        "top": 0.0,
        "right": 1.0,
        "bottom": 1.0,
    }


def test_narrower_target_trims_the_sides() -> None:
    crop = centered_crop(3000, 2000, 1.0)

    assert crop["top"] == 0.0
    assert crop["bottom"] == 1.0
    assert crop["left"] == pytest.approx(1 / 6)
    assert crop["right"] == pytest.approx(5 / 6)


def test_wider_target_trims_top_and_bottom() -> None:
    crop = centered_crop(3000, 2000, 16 / 9)

    assert crop["left"] == 0.0
    assert crop["right"] == 1.0
    assert crop["top"] == pytest.approx(crop["bottom"] * -1 + 1)
    cropped_aspect = 3000 / (2000 * (crop["bottom"] - crop["top"]))
    assert cropped_aspect == pytest.approx(16 / 9)


@pytest.mark.parametrize("aspect", [value for value in CROP_PRESETS.values() if value is not None])
@pytest.mark.parametrize(("width", "height"), [(3000, 2000), (2000, 3000), (1000, 1000)])
def test_result_has_requested_aspect_and_stays_in_frame(
    width: int, height: int, aspect: float
) -> None:
    crop = centered_crop(width, height, aspect)

    assert 0.0 <= crop["left"] < crop["right"] <= 1.0
    assert 0.0 <= crop["top"] < crop["bottom"] <= 1.0
    cropped_width = width * (crop["right"] - crop["left"])
    cropped_height = height * (crop["bottom"] - crop["top"])
    assert cropped_width / cropped_height == pytest.approx(aspect)


def test_matching_aspect_is_full_frame() -> None:
    assert centered_crop(1600, 900, 16 / 9) == pytest.approx(
        {"left": 0.0, "top": 0.0, "right": 1.0, "bottom": 1.0}
    )


@pytest.mark.parametrize(("width", "height"), [(0, 100), (100, 0), (-5, 100)])
def test_non_positive_size_raises(width: int, height: int) -> None:
    with pytest.raises(ValueError, match="Image size must be positive"):
        centered_crop(width, height, 1.0)


@pytest.mark.parametrize("aspect", [0.0, -1.5])
def test_non_positive_aspect_raises(aspect: float) -> None:
    with pytest.raises(ValueError, match="Aspect ratio must be positive"):
        centered_crop(100, 100, aspect)


def test_default_preset_is_the_full_frame() -> None:
    assert CROP_PRESETS[DEFAULT_CROP_PRESET] is None
