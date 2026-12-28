"""Rules that turn image metrics into problems with suggested fixes."""

import math
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from photoai.analysis.metrics import ImageMetrics
from photoai.core.ops import ensure_ops_registered
from photoai.core.recipe import Recipe, Step
from photoai.core.registry import validate_recipe

# "_limit" triggers the problem and "_severe" is where its severity reaches 1. Limits were set on
# two scenes (tests/fixtures/images), so expect to tune them on more photos.
THRESHOLDS: Final[dict[str, float]] = {
    "dark_mean_limit": 0.25,
    "dark_mean_severe": 0.05,
    "dark_p95_limit": 0.5,  # a dark photo with bright areas is likely meant to be dark
    "dark_mean_target": 0.4,
    "dark_p95_max": 0.95,
    "bright_clipped_limit": 0.05,
    "bright_clipped_severe": 0.5,
    "bright_mean_limit": 0.75,
    "bright_mean_severe": 0.95,
    "bright_mean_target": 0.5,
    "bright_ev_min_change": 0.1,  # one step of the slider; less would not be visible
    # Pure white holds no detail to recover, so darkening it further only turns it gray.
    "white_after_fix_min": 0.85,
    "highlights_per_clipped_share": -200.0,
    "highlights_amount_min": -33.0,  # leaves pure white at about white_after_fix_min
    "spread_limit": 0.4,
    "spread_severe": 0.1,
    "spread_target": 0.6,
    "contrast_per_gain": 125.0,
    "blue_cast_limit": 5.0,  # lower than for other casts: good photos are often warm, rarely blue
    "blue_cast_severe": 25.0,
    "other_cast_limit": 18.0,
    "other_cast_severe": 40.0,
    "temperature_per_cast_b": -4.0,
    "tint_per_cast_a": -6.0,
    "noise_sigma_limit": 2.0 / 255.0,
    "noise_sigma_severe": 10.0 / 255.0,
    "sharpness_limit": 0.015,
    "sharpness_severe": 0.001,
    "sharpness_min_luma_std": 0.02,
    "sharpen_amount_mild": 50.0,
    "sharpen_amount_severe": 150.0,
    "sharpen_radius_px": 2.0,  # in the analyzed preview
    "tilt_degrees_limit": 1.0,
    "tilt_degrees_severe": 10.0,
    "tilt_degrees_max": 15.0,  # steeper lines are more likely a slope or a deliberate angle
    "tilt_min_line_length": 0.5,
    "tilt_min_agreement": 0.3,
}

_MIN_LUMA: Final = 1e-3  # keeps the gains finite for black or uniform images


class Problem(StrEnum):
    """What can be wrong with a photo."""

    UNDEREXPOSED = "underexposed"
    OVEREXPOSED = "overexposed"
    LOW_CONTRAST = "low_contrast"
    COLOR_CAST = "color_cast"
    NOISE = "noise"
    BLUR = "blur"
    TILT = "tilt"


@dataclass(frozen=True)
class Diagnosis:
    """One problem, the metrics that show it and the steps that would start fixing it."""

    problem: Problem
    severity: float  # 0 (barely noticeable) to 1
    evidence: dict[str, float]  # ImageMetrics field name -> value
    suggested_steps: list[Step]


def diagnose(metrics: ImageMetrics, *, preview_scale: float = 1.0) -> list[Diagnosis]:
    """Return the problems found, in a fixed order; empty for a good photo.

    ``preview_scale`` is the size of the measured image relative to the full photo.
    """
    exposure_problem = _underexposed(metrics) or _overexposed(metrics)
    found = (
        exposure_problem,
        _low_contrast(metrics, exposure_problem),
        _color_cast(metrics),
        _noise(metrics),
        _blur(metrics, preview_scale),
        _tilt(metrics),
    )
    return [diagnosis for diagnosis in found if diagnosis is not None]


def _underexposed(metrics: ImageMetrics) -> Diagnosis | None:
    if not _is_dark(metrics):
        return None
    return Diagnosis(
        problem=Problem.UNDEREXPOSED,
        severity=_severity(metrics.mean_luma, "dark_mean"),
        evidence=_evidence(metrics, "mean_luma", "p95_luma"),
        suggested_steps=_steps(
            _step("exposure", "The photo looks dark, so this brightens it.", ev=_dark_ev(metrics))
        ),
    )


def _overexposed(metrics: ImageMetrics) -> Diagnosis | None:
    if (
        metrics.mean_luma <= THRESHOLDS["bright_mean_limit"]
        and metrics.clipped_highlights <= THRESHOLDS["bright_clipped_limit"]
    ):
        return None
    # Both steps dim pure white, so using them together would turn it gray.
    ev = _bright_ev(metrics)
    if ev <= -THRESHOLDS["bright_ev_min_change"]:
        step = _step("exposure", "The photo looks too bright, so this darkens it.", ev=ev)
    else:
        amount = THRESHOLDS["highlights_per_clipped_share"] * metrics.clipped_highlights
        step = _step(
            "highlights",
            "Some areas are pure white, so this softens them.",
            amount=max(amount, THRESHOLDS["highlights_amount_min"]),
        )
    return Diagnosis(
        problem=Problem.OVEREXPOSED,
        severity=max(
            _severity(metrics.mean_luma, "bright_mean"),
            _severity(metrics.clipped_highlights, "bright_clipped"),
        ),
        evidence=_evidence(metrics, "mean_luma", "clipped_highlights"),
        suggested_steps=_steps(step),
    )


def _suggested_exposure_gain(exposure_problem: Diagnosis | None) -> float:
    if exposure_problem is None:
        return 1.0
    evs = [step.params["ev"] for step in exposure_problem.suggested_steps if step.op == "exposure"]
    return 2.0 ** sum(evs)


def _low_contrast(metrics: ImageMetrics, exposure_problem: Diagnosis | None) -> Diagnosis | None:
    spread = metrics.luma_spread
    # The exposure fix stretches or squeezes the tones, so judge what is left after it. With large
    # white areas, more contrast would only undo the darkening.
    if metrics.clipped_highlights <= THRESHOLDS["bright_clipped_limit"]:
        spread *= _suggested_exposure_gain(exposure_problem)
    if spread >= THRESHOLDS["spread_limit"]:
        return None
    missing_gain = THRESHOLDS["spread_target"] / max(spread, _MIN_LUMA) - 1.0
    return Diagnosis(
        problem=Problem.LOW_CONTRAST,
        severity=_severity(spread, "spread"),
        evidence=_evidence(metrics, "luma_spread", "luma_std"),
        suggested_steps=_steps(
            _step(
                "contrast",
                "The tones are close together, so this separates darks and lights.",
                amount=THRESHOLDS["contrast_per_gain"] * missing_gain,
            )
        ),
    )


def _color_cast(metrics: ImageMetrics) -> Diagnosis | None:
    if metrics.clipped_highlights > THRESHOLDS["bright_clipped_limit"]:
        return None  # clipping shifts the remaining colors, which looks like a cast
    params: dict[str, float] = {}
    severity = 0.0
    kind = "blue_cast" if metrics.cast_b < 0.0 else "other_cast"
    if abs(metrics.cast_b) > THRESHOLDS[f"{kind}_limit"]:
        params["temperature"] = THRESHOLDS["temperature_per_cast_b"] * metrics.cast_b
        severity = _severity(abs(metrics.cast_b), kind)
    if abs(metrics.cast_a) > THRESHOLDS["other_cast_limit"]:
        params["tint"] = THRESHOLDS["tint_per_cast_a"] * metrics.cast_a
        severity = max(severity, _severity(abs(metrics.cast_a), "other_cast"))
    if not params:
        return None
    return Diagnosis(
        problem=Problem.COLOR_CAST,
        severity=severity,
        evidence=_evidence(metrics, "cast_a", "cast_b"),
        suggested_steps=_steps(
            _step(
                "white_balance",
                "The photo may have a color tint. Skip this if the color is real.",
                **params,
            )
        ),
    )


def _noise(metrics: ImageMetrics) -> Diagnosis | None:
    if metrics.noise_sigma <= THRESHOLDS["noise_sigma_limit"]:
        return None
    return Diagnosis(
        problem=Problem.NOISE,
        severity=_severity(metrics.noise_sigma, "noise_sigma"),
        evidence=_evidence(metrics, "noise_sigma"),
        suggested_steps=[],  # no op reduces noise yet
    )


def _blur(metrics: ImageMetrics, preview_scale: float) -> Diagnosis | None:
    if (
        metrics.sharpness >= THRESHOLDS["sharpness_limit"]
        or metrics.luma_std < THRESHOLDS["sharpness_min_luma_std"]
    ):
        return None
    severity = _severity(metrics.sharpness, "sharpness")
    mild, severe = THRESHOLDS["sharpen_amount_mild"], THRESHOLDS["sharpen_amount_severe"]
    return Diagnosis(
        problem=Problem.BLUR,
        severity=severity,
        evidence=_evidence(metrics, "sharpness"),
        suggested_steps=_steps(
            _step(
                "sharpen",
                "The photo looks soft, so this sharpens its edges.",
                amount=mild + severity * (severe - mild),
                radius=THRESHOLDS["sharpen_radius_px"] / preview_scale,
            )
        ),
    )


def _tilt(metrics: ImageMetrics) -> Diagnosis | None:
    tilt_size = abs(metrics.tilt_degrees)
    if (
        not THRESHOLDS["tilt_degrees_limit"] <= tilt_size <= THRESHOLDS["tilt_degrees_max"]
        or metrics.tilt_line_length < THRESHOLDS["tilt_min_line_length"]
        or metrics.tilt_agreement < THRESHOLDS["tilt_min_agreement"]
    ):
        return None
    return Diagnosis(
        problem=Problem.TILT,
        severity=_severity(tilt_size, "tilt_degrees"),
        evidence=_evidence(metrics, "tilt_degrees", "tilt_line_length", "tilt_agreement"),
        suggested_steps=_steps(
            _step(
                "rotate",
                "The horizon looks tilted, so this straightens it.",
                angle=metrics.tilt_degrees,
            )
        ),
    )


def _is_dark(metrics: ImageMetrics) -> bool:
    return (
        metrics.mean_luma < THRESHOLDS["dark_mean_limit"]
        and metrics.p95_luma < THRESHOLDS["dark_p95_limit"]
    )


def _dark_ev(metrics: ImageMetrics) -> float:
    """Return the brightening that reaches the target mean without blowing out highlights."""
    gain_to_target = THRESHOLDS["dark_mean_target"] / max(metrics.mean_luma, _MIN_LUMA)
    gain_to_white = THRESHOLDS["dark_p95_max"] / max(metrics.p95_luma, _MIN_LUMA)
    return math.log2(min(gain_to_target, gain_to_white))


def _bright_ev(metrics: ImageMetrics) -> float:
    """Return the darkening that reaches the target mean, or less the more is pure white."""
    ev_to_target = math.log2(THRESHOLDS["bright_mean_target"] / metrics.mean_luma)
    ev_keeping_white = max(ev_to_target, math.log2(THRESHOLDS["white_after_fix_min"]))
    white_weight = min(1.0, metrics.clipped_highlights / THRESHOLDS["bright_clipped_limit"])
    return ev_to_target + white_weight * (ev_keeping_white - ev_to_target)


def _severity(value: float, threshold: str) -> float:
    """Return how far ``value`` is from the threshold's limit (0) to its severe value (1)."""
    limit, severe = THRESHOLDS[f"{threshold}_limit"], THRESHOLDS[f"{threshold}_severe"]
    return min(1.0, max(0.0, (value - limit) / (severe - limit)))


def _evidence(metrics: ImageMetrics, *names: str) -> dict[str, float]:
    return {name: getattr(metrics, name) for name in names}


def _step(op: str, reason: str, **params: float) -> Step:
    return Step(op=op, params=params, source="ai", reason=reason)


def _steps(*steps: Step) -> list[Step]:
    """Return the steps with every param filled in and within the op's limits."""
    ensure_ops_registered()
    return validate_recipe(Recipe(steps=list(steps))).steps
