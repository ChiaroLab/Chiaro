# 1.3 Basic Ops Design

## Goal

Implement Lightroom-quality image ops in `core/ops/`, registered via `@register_op`, plus a beginner UI catalog for later use by the adjustments panel (1.6).

## Scope

**In:** exposure, contrast, highlights, shadows, white_balance, saturation, vibrance, sharpen, rotate, crop; shared color helpers; beginner catalog; pytest coverage.

**Out:** pipeline render (1.4), adjustments UI (1.6), history, new dependencies.

## Architecture

```
src/photoai/core/ops/
  __init__.py       # import all op modules → registration side effects
  catalog.py        # beginner groups / visibility hints (presentation only)
  _color.py         # shared luma + soft-mask helpers
  <op>.py           # one module per operation
```

- Each op is a pure function `op(img, **params) -> img` on float32 RGB `[0, 1]`.
- Never mutate the input; clip tonal/color outputs to `[0, 1]`.
- Vectorize with NumPy/OpenCV; convert to BGR/uint8 only inside an op when required, then convert back.
- Importing `photoai.core.ops` registers all ops. Registry validation stays unchanged.

## Op contracts

| Op | Params | Default (no-op) | Algorithm |
|---|---|---|---|
| `exposure` | `ev` −3..3 step 0.1 | 0 | `img * 2**ev`, clip |
| `contrast` | `amount` −100..100 | 0 | Soft S-curve around mid-gray |
| `highlights` | `amount` −100..100 | 0 | Soft bright-luma mask |
| `shadows` | `amount` −100..100 | 0 | Soft dark-luma mask |
| `white_balance` | `temperature`, `tint` −100..100 | 0, 0 | Warm/cool + magenta/green gains; preserve mid luma |
| `saturation` | `amount` −100..100 | 0 | Uniform chroma scale |
| `vibrance` | `amount` −100..100 | 0 | Chroma scale biased toward low-sat pixels |
| `sharpen` | `amount` 0..200; `radius` 0.5..3 | 0, 1.0 | Unsharp mask |
| `rotate` | `angle` −180..180 | 0 | Affine rotate, expand canvas, black fill |
| `crop` | `left, top, right, bottom` 0..1 | 0, 0, 1, 1 | Normalized rect; clamp to valid ≥1×1 px |

Friendly `Param.label`s (e.g. Brightness, Warmth, Straighten).

## Beginner catalog

Presentation metadata in `catalog.py` (not used by validation/pipeline):

- **Light:** exposure, contrast visible; highlights, shadows → More
- **Color:** WB temperature + saturation visible; tint, vibrance → More
- **Detail:** sharpen amount visible; radius → More
- **Geometry:** rotate, crop visible

Full param surface remains registered for AI and advanced UI.

## Testing

Per op:

1. Default params are a no-op (max abs diff &lt; 1e-4) against a fixture image.
2. One directional test (luma, percentiles, color ratio, sharpness, or shape).

Catalog: every registered op appears; beginner-visible params exist on that op.

## Error / edge handling

- `crop` clamps inverted/collapsed rects to a valid ≥1×1 region (no raise).
- `rotate` at angle 0 is identity; non-zero may change H×W.
