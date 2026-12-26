# 1.4 Pipeline Design

## Goal

`Renderer.render(img, recipe, preview=...)` applies a `Recipe` in order with a cached
downscaled preview (long edge ~1600 px) and prefix per-step result caching so slider
edits only re-run from the changed step onward.

## Scope

**In:** `core/pipeline.py` (`Renderer`, preview downscale, preview step cache); pytest coverage.

**Out:** UI workers, debounce, history/undo, canvas, histogram; full-res per-step cache;
module-global cache; throwaway module-level `render()` helper.

## Architecture

```
src/photoai/core/pipeline.py
  PREVIEW_LONG_EDGE = 1600
  downscale_for_preview(img) -> img   # public helper for tests / consistency checks
  Renderer
    render(img, recipe, *, preview=True) -> img
    clear() -> None
```

- No Qt imports. UI holds one `Renderer` per open image session.
- Images remain float32 RGB `[0, 1]`. Never mutate the input.
- `validate_recipe` then `registry.get(step.op).func` for enabled steps.

## Behavior

### Preview (`preview=True`)

1. If `img is not` the previously bound source, clear step caches and rebuild the
   downscaled base (`max(H, W) == 1600` via OpenCV `INTER_AREA`; no upscale if
   already ≤ 1600).
2. Fingerprint each recipe step as `(op, enabled, sorted params)`.
3. Find the first index where the fingerprint differs from the cache; truncate from
   there; re-apply from that index on the preview base / prior cached result.
4. Disabled steps skip the op (pass previous pixels through) but still occupy a
   fingerprint slot so toggling `enabled` invalidates from that index.
5. Return a **copy** of the final result so callers cannot corrupt the cache.

### Full-res (`preview=False`)

- Ignore the preview step cache.
- Apply all enabled steps end-to-end on the full-resolution `img`.
- No per-step full-res cache (export is a single final action after tweaking).

### `clear()`

Drop source binding, preview base, fingerprints, and step results.

## Testing

`tests/core/test_pipeline.py` using fixtures under `tests/fixtures/images` plus
synthetic arrays for size control:

- Ordering / disabled steps vs manual op chain
- Preview long-edge == 1600; small images unchanged
- Prefix cache: changing step N only re-invokes ops from N onward
- Preview path matches manual downscale + ops
- `preview=False` keeps full H×W
- Mutating the returned array does not corrupt the next cached render
