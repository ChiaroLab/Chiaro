
## Clean code
 
### Design
- One function, one job. Split it when it mixes I/O, computation and UI, or grows past about 40 lines.
- Keep logic out of widgets: `ui/` collects input and shows results, the lower layers do the computing.
- Prefer plain functions and dataclasses. Add a class or abstraction only when it has a real use today.
- Search `core/` for an existing helper before writing a new one.
 
### Naming and types
- Use descriptive names that state units or color space where it matters (`exposure_ev`, `luma`, `img_linear`).
- Type-hint every function signature. Annotate images as `npt.NDArray[np.float32]`.
- Name constants and thresholds instead of using magic numbers.
 
### NumPy
- Vectorize; no per-pixel Python loops.
- Ops return float32 and never go below 0. Tonal ops keep values above 1 so later ops can recover them; `Renderer` clips the result to [0, 1]. Watch for silent upcasts to float64.
 
### Errors and logging
- Catch specific exceptions. No bare `except:` and no silently swallowed errors.
- Validate external input (files, saved recipes, AI model output) where it enters. Check recipe params against the registry limits.
- Use `logging`, not `print`. Never log image data.
- Chiaro is local-only: no network calls, telemetry or automatic downloads.
 
### Comments
- Comments explain why, not what. Add a short docstring to public functions whose behavior isn't obvious from the signature.
- Delete dead and commented-out code.
 
### Before finishing a change
- Keep the diff focused: no unrelated refactors or reformatting.
- Run lint/format, types and tests (see Commands in `docs/development.md`) and fix what fails.
- Don't silence a lint or type error without a comment giving the reason.
 