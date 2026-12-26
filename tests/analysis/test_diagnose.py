"""Tests for the diagnosis rules, on hand-built metrics and on the sample photos."""

from dataclasses import replace
from functools import lru_cache
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

from photoai.analysis.diagnose import Diagnosis, Problem, diagnose
from photoai.analysis.metrics import ImageMetrics, compute_metrics
from photoai.core.image_io import load
from photoai.core.ops.rotate import rotate
from photoai.core.pipeline import Renderer, downscale_for_preview
from photoai.core.recipe import Recipe
from photoai.core.registry import clear_registry, get

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "images"

HEALTHY = ImageMetrics(
    mean_luma=0.45,
    p95_luma=0.85,
    clipped_shadows=0.0,
    clipped_highlights=0.0,
    luma_std=0.2,
    luma_spread=0.6,
    cast_a=0.0,
    cast_b=0.0,
    mean_chroma=15.0,
    sharpness=0.07,
    noise_sigma=0.001,
    tilt_degrees=0.0,
    tilt_line_length=0.0,
    tilt_agreement=0.0,
)
DARK = replace(HEALTHY, mean_luma=0.1, p95_luma=0.2, luma_spread=0.18)
# Its tones stay far enough apart after darkening.
BRIGHT = replace(HEALTHY, mean_luma=0.8, luma_spread=0.75)
LEVEL_LINES = replace(HEALTHY, tilt_line_length=2.0, tilt_agreement=0.8)

ONE_PROBLEM_EACH = {
    Problem.UNDEREXPOSED: DARK,
    Problem.OVEREXPOSED: replace(HEALTHY, mean_luma=0.8, clipped_highlights=0.3),
    Problem.LOW_CONTRAST: replace(HEALTHY, luma_spread=0.25),
    Problem.COLOR_CAST: replace(HEALTHY, cast_b=-12.0),
    Problem.NOISE: replace(HEALTHY, noise_sigma=0.02),
    Problem.BLUR: replace(HEALTHY, sharpness=0.004),
    Problem.TILT: replace(LEVEL_LINES, tilt_degrees=-5.0),
}


def _problems(metrics: ImageMetrics) -> list[Problem]:
    return [diagnosis.problem for diagnosis in diagnose(metrics)]


def _only_diagnosis(metrics: ImageMetrics) -> Diagnosis:
    (diagnosis,) = diagnose(metrics)
    return diagnosis


def _fix_params(metrics: ImageMetrics) -> dict[str, dict[str, float]]:
    return {step.op: step.params for step in _only_diagnosis(metrics).suggested_steps}


def test_healthy_metrics_give_no_diagnosis() -> None:
    assert diagnose(HEALTHY) == []


@pytest.mark.parametrize("problem", list(Problem))
def test_each_problem_is_diagnosed_on_its_own(problem: Problem) -> None:
    assert _problems(ONE_PROBLEM_EACH[problem]) == [problem]


@pytest.mark.parametrize(
    ("inside", "outside"),
    [
        (
            replace(DARK, mean_luma=0.24, p95_luma=0.45, luma_spread=0.42),
            replace(DARK, mean_luma=0.26, p95_luma=0.45, luma_spread=0.42),
        ),
        (
            replace(DARK, p95_luma=0.49, luma_spread=0.45),
            replace(DARK, p95_luma=0.51, luma_spread=0.45),
        ),
        (replace(HEALTHY, clipped_highlights=0.06), replace(HEALTHY, clipped_highlights=0.04)),
        (replace(BRIGHT, mean_luma=0.76), replace(BRIGHT, mean_luma=0.74)),
        (replace(HEALTHY, luma_spread=0.39), replace(HEALTHY, luma_spread=0.41)),
        (replace(HEALTHY, cast_b=-5.1), replace(HEALTHY, cast_b=-4.9)),
        (replace(HEALTHY, cast_b=18.1), replace(HEALTHY, cast_b=17.9)),
        (replace(HEALTHY, cast_a=18.1), replace(HEALTHY, cast_a=17.9)),
        (replace(HEALTHY, cast_a=-18.1), replace(HEALTHY, cast_a=-17.9)),
        (replace(HEALTHY, noise_sigma=2.1 / 255), replace(HEALTHY, noise_sigma=1.9 / 255)),
        (replace(HEALTHY, sharpness=0.014), replace(HEALTHY, sharpness=0.016)),
        (replace(LEVEL_LINES, tilt_degrees=1.1), replace(LEVEL_LINES, tilt_degrees=0.9)),
        (replace(LEVEL_LINES, tilt_degrees=14.9), replace(LEVEL_LINES, tilt_degrees=15.1)),
        (
            replace(LEVEL_LINES, tilt_degrees=5.0, tilt_line_length=0.51),
            replace(LEVEL_LINES, tilt_degrees=5.0, tilt_line_length=0.49),
        ),
        (
            replace(LEVEL_LINES, tilt_degrees=5.0, tilt_agreement=0.31),
            replace(LEVEL_LINES, tilt_degrees=5.0, tilt_agreement=0.29),
        ),
    ],
    ids=[
        "dark-mean",
        "dark-p95",
        "clipped-highlights",
        "bright-mean",
        "contrast",
        "blue",
        "yellow",
        "magenta",
        "green",
        "noise",
        "blur",
        "small-tilt",
        "large-tilt",
        "tilt-line-length",
        "tilt-agreement",
    ],
)
def test_rules_trigger_only_past_their_limit(inside: ImageMetrics, outside: ImageMetrics) -> None:
    assert len(diagnose(inside)) == 1
    assert diagnose(outside) == []


def test_exposure_fix_brings_the_mean_to_the_target() -> None:
    ev = _fix_params(DARK)["exposure"]["ev"]

    assert DARK.mean_luma * 2**ev == pytest.approx(0.4)


def test_exposure_fix_does_not_push_highlights_to_white() -> None:
    metrics = replace(DARK, p95_luma=0.45, luma_spread=0.43)

    ev = _fix_params(metrics)["exposure"]["ev"]

    assert metrics.p95_luma * 2**ev == pytest.approx(0.95)


def test_flat_tones_that_exposure_will_stretch_are_not_low_contrast() -> None:
    assert Problem.LOW_CONTRAST not in _problems(DARK)
    assert Problem.LOW_CONTRAST in _problems(replace(DARK, luma_spread=0.05))


def test_a_very_dark_photo_that_stays_flat_after_brightening_is_low_contrast() -> None:
    metrics = replace(DARK, mean_luma=0.02, p95_luma=0.04, luma_spread=0.035)

    assert _problems(metrics) == [Problem.UNDEREXPOSED, Problem.LOW_CONTRAST]


def test_a_bright_photo_that_darkening_makes_flat_is_low_contrast() -> None:
    metrics = replace(HEALTHY, mean_luma=0.85, luma_spread=0.5)

    assert _problems(metrics) == [Problem.OVEREXPOSED, Problem.LOW_CONTRAST]


def test_clipping_is_softened_when_darkening_would_barely_show() -> None:
    fix = _fix_params(replace(HEALTHY, mean_luma=0.51, clipped_highlights=0.2))

    assert list(fix) == ["highlights"]
    assert fix["highlights"]["amount"] == pytest.approx(-33.0)


def test_blown_highlights_in_a_dark_photo_are_not_darkened_further() -> None:
    fix = _fix_params(replace(HEALTHY, mean_luma=0.4, clipped_highlights=0.1))

    assert list(fix) == ["highlights"]
    assert fix["highlights"]["amount"] == pytest.approx(-20.0)


def test_a_bright_photo_without_clipping_only_needs_exposure() -> None:
    fix = _fix_params(BRIGHT)

    assert list(fix) == ["exposure"]
    assert 0.8 * 2 ** fix["exposure"]["ev"] == pytest.approx(0.5)


def test_the_more_is_pure_white_the_less_a_bright_photo_is_darkened() -> None:
    white_after_fix = [
        2 ** _fix_params(replace(BRIGHT, clipped_highlights=share))["exposure"]["ev"]
        for share in (0.0, 0.02, 0.05, 0.5)
    ]

    assert white_after_fix[0] < white_after_fix[1] < white_after_fix[2]
    assert white_after_fix[2:] == pytest.approx([0.85, 0.85])


@pytest.mark.parametrize("mean_luma", [0.4, 0.55, 0.9])
@pytest.mark.parametrize("clipped_highlights", [0.06, 0.3, 0.9])
def test_large_white_areas_do_not_turn_gray(mean_luma: float, clipped_highlights: float) -> None:
    metrics = replace(HEALTHY, mean_luma=mean_luma, clipped_highlights=clipped_highlights)
    white = np.ones((4, 4, 3), dtype=np.float32)

    steps = _only_diagnosis(metrics).suggested_steps
    fixed = Renderer().render(white, Recipe(steps=steps), preview=False)

    assert 0.84 < float(fixed.min()) < 1.0


def test_blown_highlights_hide_the_color_cast() -> None:
    metrics = replace(HEALTHY, cast_b=25.0, clipped_highlights=0.3)

    assert _problems(metrics) == [Problem.OVEREXPOSED]


@pytest.mark.parametrize(
    ("metrics", "param", "sign"),
    [
        (replace(HEALTHY, cast_b=-12.0), "temperature", 1),
        (replace(HEALTHY, cast_b=20.0), "temperature", -1),
        (replace(HEALTHY, cast_a=20.0), "tint", -1),
        (replace(HEALTHY, cast_a=-20.0), "tint", 1),
    ],
    ids=["blue", "yellow", "magenta", "green"],
)
def test_cast_fix_only_corrects_the_axis_that_triggered(
    metrics: ImageMetrics, param: str, sign: int
) -> None:
    params = _fix_params(metrics)["white_balance"]

    assert sign * params.pop(param) > 0
    assert list(params.values()) == [0.0]


def test_noise_has_no_fix_yet() -> None:
    assert _only_diagnosis(ONE_PROBLEM_EACH[Problem.NOISE]).suggested_steps == []


def test_blurrier_photos_get_more_sharpening() -> None:
    mild = _fix_params(replace(HEALTHY, sharpness=0.012))["sharpen"]["amount"]
    severe = _fix_params(replace(HEALTHY, sharpness=0.002))["sharpen"]["amount"]

    assert 0 < mild < severe


@pytest.mark.parametrize(("preview_scale", "radius"), [(1.0, 2.0), (0.5, 4.0), (0.01, 10.0)])
def test_sharpening_is_as_wide_as_the_blur_seen_in_the_preview(
    preview_scale: float, radius: float
) -> None:
    (diagnosis,) = diagnose(ONE_PROBLEM_EACH[Problem.BLUR], preview_scale=preview_scale)

    assert diagnosis.suggested_steps[0].params["radius"] == pytest.approx(radius)


def test_an_image_without_detail_is_not_blurry() -> None:
    assert Problem.BLUR not in _problems(replace(HEALTHY, sharpness=0.0, luma_std=0.001))


def test_severity_grows_with_the_problem_and_stays_within_one() -> None:
    severities = [
        _only_diagnosis(replace(HEALTHY, noise_sigma=sigma)).severity for sigma in (0.01, 0.02, 0.5)
    ]

    assert 0 < severities[0] < severities[1] < severities[2] == 1.0


@pytest.mark.parametrize("problem", list(Problem))
def test_evidence_quotes_the_metrics(problem: Problem) -> None:
    metrics = ONE_PROBLEM_EACH[problem]

    evidence = _only_diagnosis(metrics).evidence

    assert evidence
    assert all(getattr(metrics, name) == value for name, value in evidence.items())


@pytest.mark.parametrize("level", [0.0, 0.5, 1.0])
def test_fixes_for_uniform_images_are_complete_and_within_limits(level: float) -> None:
    img = np.full((50, 50, 3), level, dtype=np.float32)

    steps = [step for d in diagnose(compute_metrics(img)) for step in d.suggested_steps]

    assert steps
    for step in steps:
        assert step.source == "ai"
        assert step.reason
        limits = {param.name: param for param in get(step.op).params}
        assert set(step.params) == set(limits)
        assert all(limits[k].min <= v <= limits[k].max for k, v in step.params.items())


def test_diagnosing_registers_missing_ops() -> None:
    clear_registry()

    assert diagnose(DARK)


@lru_cache(maxsize=None)
def _preview(name: str) -> npt.NDArray[np.float32]:
    preview = downscale_for_preview(load(FIXTURES / f"{name}.jpg").pixels)
    preview.setflags(write=False)  # shared between tests
    return preview


@lru_cache(maxsize=None)
def _fixture_metrics(name: str) -> ImageMetrics:
    return compute_metrics(_preview(name))


def _metrics_after_fix(name: str) -> ImageMetrics:
    steps = [step for d in diagnose(_fixture_metrics(name)) for step in d.suggested_steps]
    return compute_metrics(Renderer().render(_preview(name), Recipe(steps=steps), preview=False))


@pytest.mark.parametrize("name", ["01_good", "01_good_1", "good", "good_1"])
def test_good_photos_trigger_nothing(name: str) -> None:
    assert _problems(_fixture_metrics(name)) == []


@pytest.mark.parametrize("suffix", ["", "_1"])
@pytest.mark.parametrize(
    ("name", "problem"),
    [
        ("02_underexposed", Problem.UNDEREXPOSED),
        ("03_overexposed", Problem.OVEREXPOSED),
        ("04_low_contrast", Problem.LOW_CONTRAST),
        ("05_blue_cast", Problem.COLOR_CAST),
        ("06_noisy", Problem.NOISE),
        ("07_blurry", Problem.BLUR),
        ("08_tilted", Problem.TILT),
    ],
)
def test_sample_photos_trigger_their_problem(name: str, suffix: str, problem: Problem) -> None:
    assert problem in _problems(_fixture_metrics(name + suffix))


@pytest.mark.parametrize("suffix", ["", "_1"])
@pytest.mark.parametrize(
    ("name", "problem"),
    [
        ("02_underexposed", Problem.UNDEREXPOSED),
        ("03_overexposed", Problem.OVEREXPOSED),
        ("05_blue_cast", Problem.COLOR_CAST),
        ("08_tilted", Problem.TILT),
    ],
)
def test_suggested_steps_fix_the_problem(name: str, suffix: str, problem: Problem) -> None:
    assert problem not in _problems(_metrics_after_fix(name + suffix))


@pytest.mark.parametrize("name", ["03_overexposed", "03_overexposed_1"])
def test_blown_out_areas_of_sample_photos_stay_bright(name: str) -> None:
    preview = _preview(name)
    blown_out = preview.min(axis=-1) >= 0.99
    steps = [step for d in diagnose(_fixture_metrics(name)) for step in d.suggested_steps]

    fixed = Renderer().render(preview, Recipe(steps=steps), preview=False)

    assert float(fixed[blown_out].mean()) > 0.8


@pytest.mark.parametrize("name", ["04_low_contrast", "04_low_contrast_1"])
def test_suggested_steps_raise_contrast(name: str) -> None:
    assert _metrics_after_fix(name).luma_spread > 1.1 * _fixture_metrics(name).luma_spread


def test_suggested_steps_visibly_sharpen_a_large_photo() -> None:
    photo = load(FIXTURES / "07_blurry.jpg").pixels
    before = _fixture_metrics("07_blurry")
    preview_scale = max(_preview("07_blurry").shape) / max(photo.shape)
    steps = [
        step for d in diagnose(before, preview_scale=preview_scale) for step in d.suggested_steps
    ]

    fixed = Renderer().render(photo, Recipe(steps=steps), preview=False)

    assert compute_metrics(downscale_for_preview(fixed)).sharpness > 3 * before.sharpness


@pytest.mark.parametrize("angle", [-4.0, 4.0])
def test_a_tilted_horizon_is_found_without_black_corners(angle: float) -> None:
    tilted = rotate(_preview("01_good_1"), angle=angle)

    diagnosis = _only_diagnosis(compute_metrics(tilted))

    assert diagnosis.problem is Problem.TILT
    assert diagnosis.suggested_steps[0].params["angle"] == pytest.approx(-angle, abs=1.0)
