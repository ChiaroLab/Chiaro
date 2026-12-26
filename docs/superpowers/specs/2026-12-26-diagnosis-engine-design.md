# Phase 2 diagnosis engine (roadmap 2.1–2.3): design and plan

## Context

Chiaro can edit photos but cannot yet say what is wrong with one. This adds a fast, explainable
check: measure the preview, turn the numbers into diagnoses, and suggest starting fixes with
existing ops. It feeds the "Auto fix" button (2.4) and is the fallback for the Phase 3 advisor.

**Goals:** each fixture gets its expected problem, the controls get none, and analysis takes under
300 ms on the 1600 px preview.

**Non-goals:** the Auto fix button or any UI (2.4), a denoise op, TOML overrides for thresholds,
diagnosing saturation.

**Anti-goal:** suggesting fixes a good photo doesn't need.

## Decisions

Chosen by the user:
- Noise is reported with an empty `suggested_steps`, because no denoise op exists.
- Slider values are calculated from the metrics. Rejected: severity × fixed maximum (arbitrary
  values); render, re-measure, adjust (too slow for 300 ms).

My calls, to correct if wrong:
- Saturation is measured but not diagnosed: no fixture covers it.
- Tests check that the expected problem is *among* those found; controls must give exactly none.
  All four count as controls: `01_good`, `01_good_1`, `good`, `good_1`.
- Color cast is judged by direction, not distance from gray: the good portrait is further from
  gray (~13) than its blue-cast version (~8).
- Cast is not checked when highlights are blown out. `03_overexposed_1` otherwise gets a false
  cast, and masking the clipped pixels makes that worse (b* 20 → 61).
- Sharpness is Laplacian variance divided by luma variance, so dark or flat photos don't look blurry.

## Design

### `src/photoai/analysis/metrics.py`
`compute_metrics(preview: npt.NDArray[np.float32]) -> ImageMetrics`, built from one pure function
per measurement. It expects the preview size (values depend on resolution) and raises `ValueError`
for an empty array or one that isn't `(H, W, 3)`. Frozen dataclass, all floats:

| Field | Measurement |
| --- | --- |
| `mean_luma`, `p95_luma` | brightness |
| `clipped_shadows`, `clipped_highlights` | share of pixels with all channels ≤ 0.01 / ≥ 0.99 |
| `luma_std`, `luma_spread` | contrast; spread is p95 − p5 |
| `cast_a`, `cast_b` | mean Lab a\*, b\* |
| `mean_chroma` | saturation |
| `sharpness` | Laplacian variance / luma variance; 0 for a uniform image |
| `noise_sigma` | MAD of a high-pass filter in the flattest 20% of unclipped pixels |
| `tilt_degrees`, `tilt_line_length`, `tilt_agreement` | Hough on a 600 px copy: angle of the strongest ±1° group of lines within ±20°, its total length in image widths, and its share of all such lines |

`tilt_degrees` uses the sign of the `rotate` op's `angle`, so it is the correction itself.

### `src/photoai/analysis/diagnose.py`
- `Problem(StrEnum)`: `UNDEREXPOSED`, `OVEREXPOSED`, `LOW_CONTRAST`, `COLOR_CAST`, `NOISE`, `BLUR`, `TILT`.
- `Diagnosis`, frozen dataclass: `problem`, `severity` (0–1), `evidence: dict[str, float]`,
  `suggested_steps: list[Step]`.
- `THRESHOLDS: Final[dict[str, float]]` holds every limit, target and gain.
- `diagnose(metrics: ImageMetrics, *, preview_scale: float = 1.0) -> list[Diagnosis]` runs one small rule per problem, in the order above.
- Severity rises linearly from the trigger limit (0) to a "severe" value (1).
- Steps have `source="ai"` and a plain-language `reason`. They go through `validate_recipe`, which
  clamps values and fills in defaults.

| Problem | Triggers when | Starting fix |
| --- | --- | --- |
| Underexposed | mean < 0.25 and p95 < 0.5 | `exposure`: ev = log2(0.4 / mean), capped so p95 stays ≤ 0.95 |
| Overexposed | clipped highlights > 5% or mean > 0.75 | `exposure` down toward mean 0.5 or, when that would darken by less than 0.1 EV, `highlights` = −200 × clipped share. Both keep large pure white areas at about 85% or brighter |
| Low contrast | spread < 0.4 after the suggested exposure step, up or down and within the op's limits; that step is ignored when highlights are blown out, because contrast would undo the darkening | `contrast`, from target spread 0.6 / spread |
| Color cast | b\* < −5, b\* > 18 or \|a\*\| > 18, highlights not blown out | `white_balance`: temperature = −4 × b\* or tint = −6 × a\*, only for the axis that triggered |
| Noise | sigma > 2/255 | none |
| Blur | sharpness < 0.015 and the photo has some tonal variation | `sharpen`: amount from severity, radius 2 px in the analyzed preview, converted to full-size pixels (at most 10) |
| Tilt | 1°–15°, line length ≥ 0.5, agreement ≥ 0.3 | `rotate`: angle = `tilt_degrees` |

### Reuse
- `luma` from `core/ops/_color.py`
- `downscale_for_preview` from `core/pipeline.py` (tests)
- `validate_recipe` from `core/registry.py`, `ensure_ops_registered` from `core/ops/__init__.py`
- `Step`, `Recipe` from `core/recipe.py`

## Evidence and known limits

- The implementation gives every fixture its expected problem and nothing else, and every control none.
- Worst full pass was 181 ms (median 120 ms) on the development machine.
- All fixtures come from two scenes, so the thresholds are starting points.
- Both tilt fixtures have black corners from being rotated. On the landscape rotated with our own `rotate`
  op (no corners), all 12 tilts tried from 2° to 12° are found, within 1°.
- Good photos with a lot of blue sky or sunset are reported as tinted. Mean b\* is −7.6 and −13.6 for
  the two blue-cast fixtures and −7.6 to −13.5 for the controls with a painted-in sky. Judging near-gray
  pixels or thirds of the tonal range doesn't separate them either, so "Apply all" leaves this fix out.
- `07_blurry_1` is too blurred for sharpening to clear the diagnosis.
- Pure white areas hold no detail, so heavily overexposed photos can only be darkened a little.
- The contrast op at its maximum only partly fixes the low-contrast fixtures (spread 0.25 → 0.29 and 0.24 → 0.35).

## Steps

1. Create `feature/diagnosis-engine` from `develop`. Save this design as
   `docs/superpowers/specs/2026-12-26-diagnosis-engine-design.md`.
2. Metrics, test first: `tests/analysis/test_metrics.py`, then `metrics.py`. Use small synthetic
   arrays: known brightness and clipping, a blue tint, added noise with a fixed seed, blur lowering
   sharpness, a drawn line at a known angle, solid black and solid gray without errors, bad shapes rejected.
3. Rules, test first: `tests/analysis/test_diagnose.py`, then `diagnose.py`. Use hand-built
   `ImageMetrics`: each rule just inside and outside its limit, severity within 0–1, step params within
   registry limits, noise without steps, no cast when highlights are blown out.
4. Fixture tests in `test_diagnose.py`, with metrics computed once per photo and cached:
   - all 14 problem photos and 4 controls
   - applying the steps clears the diagnosis for exposure, cast and tilt, and raises spread for low contrast
   - the landscape rotated by ±4° without black corners is diagnosed as tilted, with the angle within 1°
5. Update `docs/development.md` (`analysis/` is no longer a placeholder) and tick 2.1–2.3 in `docs/ROADMAP.md`.

If a fixture fails, fix the metric or threshold; don't loosen the test. No commits unless you ask.

## Verification

- `uv run pytest -q tests/analysis`, then the full `uv run pytest -q`
- `uv run ruff check --fix . && uv run ruff format .` and `uv run ty check`
- A one-off timing of `compute_metrics` + `diagnose` on all fixture previews, reported against 300 ms.
  It won't be a test, because timing limits are unreliable in CI.
