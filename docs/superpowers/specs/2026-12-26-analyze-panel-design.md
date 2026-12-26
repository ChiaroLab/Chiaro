# Analyze panel (roadmap 2.4): design

## Intent
Let the user run the diagnosis from the app and choose which suggested fixes to use.

## Goals / non-goals
- Goals: analyze in the background; review, switch, tune and undo each fix; "Apply all" in one undo step.
- Non-goals: a denoise op, analyzing the edited photo, progress per measurement.
- Anti-goal: changing the photo before the user asks for it.

## Approaches
- **A (chosen):** use the existing checklist panel. Fixes start switched off.
- B: one "Auto fix" button. Smaller, but fixes can't be reviewed first. Rejected.
- C: the panel, with every fix applied right after analysis. Replaces slider values unasked. Rejected.

## Design
- `ui/workers.py`: `AnalyzeJob` measures and diagnoses the original photo at 1600 px, whatever
  the configured preview size, because the limits were tuned there.
- `core/strength.py`: scale a step between its defaults and the suggestion, and the reverse.
- `EditorSession.replace_steps(steps)`: swap steps by op as one undo step.
- `ui/fix_suggestions.py`: `FixSuggestions` connects the panel, the job and the session.
- A fix is on when its recipe step has `source="ai"`. Undo, redo and saved edits therefore
  keep the panel right without separate state.
- Switching a fix off restores the step it replaced, or the defaults when that is unknown.
- Strength is read back from the recipe, so it follows Fine-tune and the Adjust panel.
- Changing the strength keeps params that don't match the current strength, because the user tuned them.
  The first param the fix changes always follows, since the strength is read from it.
- "Apply all" leaves out white balance: a sky or sunset can look like a color tint.
- Straightening keeps quarter turns and replaces smaller angles, because the tilt is measured on the
  unedited photo.
- "Reset to AI suggestion" restores the suggested values of the fixes that are on.
- Problems without a fix (noise) get a chip and a sentence in the summary, but no row.
- Straightening through a fix recalculates the crop preset, like the Straighten slider.
