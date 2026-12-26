"""Connects the AI checklist to photo analysis and to the recipe."""

from collections.abc import Sequence
from typing import Final

import shiboken6
from PySide6.QtCore import QObject, QThreadPool, Signal

from photoai.analysis.diagnose import Diagnosis, Problem
from photoai.core.image_io import ImageData
from photoai.core.recipe import Recipe, Step
from photoai.core.strength import scaled_step, strength_of
from photoai.log import get_logger
from photoai.ui.editor_session import EditorSession
from photoai.ui.panels.ai_checklist import AiChecklistPanel, ChecklistState
from photoai.ui.workers import AnalyzeJob

_PROBLEM_LABELS: Final[dict[Problem, str]] = {
    Problem.UNDEREXPOSED: "Too dark",
    Problem.OVEREXPOSED: "Too bright",
    Problem.LOW_CONTRAST: "Low contrast",
    Problem.COLOR_CAST: "Color tint",
    Problem.NOISE: "Noise",
    Problem.BLUR: "Blurry",
    Problem.TILT: "Tilted",
}
_FULL_STRENGTH_PERCENT: Final = 100.0
logger = get_logger(__name__)


class FixSuggestions(QObject):
    """Analyzes the photo and turns what the user does in the checklist into recipe steps.

    A fix is on while its recipe step has ``source="ai"``, so the checklist also follows
    undo, redo and saved edits.
    """

    steps_requested = Signal(object)  # list[Step] to put in the recipe
    error = Signal(str)

    def __init__(
        self,
        panel: AiChecklistPanel,
        session: EditorSession,
        pool: QThreadPool,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._panel = panel
        self._session = session
        self._pool = pool
        self._image: ImageData | None = None
        self._suggested: list[Step] = []
        self._replaced: dict[str, Step] = {}  # op -> the user's step a fix took the place of
        self._current_job: AnalyzeJob | None = None
        # Keep jobs alive until their signals arrive, also after a cancel.
        self._inflight: set[AnalyzeJob] = set()

        panel.analyze_requested.connect(self._analyze)
        panel.cancel_requested.connect(self._cancel)
        panel.apply_all_requested.connect(self._apply_all)
        panel.reset_requested.connect(self._reset_to_suggested)
        panel.fix_toggled.connect(self._on_fix_toggled)
        panel.strength_changed.connect(self._on_strength_changed)
        panel.fix_param_changed.connect(self._on_param_changed)
        session.recipe_changed.connect(self._show_recipe)

    def set_image(self, image: ImageData) -> None:
        """Start over for a new photo, dropping any suggestions and running analysis."""
        self._image = image
        self._suggested = []
        self._replaced = {}
        self._current_job = None

    def _analyze(self) -> None:
        if self._image is None:
            return
        job = AnalyzeJob(self._image)
        self._current_job = job
        self._inflight.add(job)
        job.signals.finished.connect(lambda diagnoses, j=job: self._on_finished(diagnoses, j))
        job.signals.error.connect(lambda message, j=job: self._on_error(message, j))
        self._panel.set_progress(0.0, "Checking light, color and detail")
        self._panel.set_state(ChecklistState.ANALYZING)
        self._pool.start(job)

    def _cancel(self) -> None:
        """Stop waiting; the job can't be interrupted, so its result is ignored instead."""
        self._current_job = None
        self._panel.set_state(ChecklistState.LOADED)

    def _on_finished(self, diagnoses: list[Diagnosis], job: AnalyzeJob) -> None:
        if not self._finish(job):
            return
        self._suggested = [step for found in diagnoses for step in found.suggested_steps]
        shown = [
            step.model_copy(update={"enabled": self._is_on(step.op)}) for step in self._suggested
        ]
        labels = [_PROBLEM_LABELS[found.problem] for found in diagnoses]
        self._panel.set_results(_summary(diagnoses), labels, shown)
        self._show_recipe(self._session.recipe)

    def _on_error(self, message: str, job: AnalyzeJob) -> None:
        if self._finish(job):
            self._panel.set_state(ChecklistState.LOADED)
            self.error.emit(message)

    def _finish(self, job: AnalyzeJob) -> bool:
        """Forget ``job``; return whether its result is still wanted."""
        if not shiboken6.isValid(self):
            return False  # the window closed while the photo was being analyzed
        self._inflight.discard(job)
        if job is not self._current_job:
            return False
        self._current_job = None
        return True

    def _on_fix_toggled(self, index: int, enabled: bool) -> None:
        suggested = self._suggested[index]
        if enabled:
            self._switch_on([suggested])
        else:
            unedited = Step(op=suggested.op)
            self.steps_requested.emit([self._replaced.get(suggested.op, unedited)])

    def _apply_all(self) -> None:
        self._switch_on([step for step in self._suggested if not self._is_on(step.op)])

    def _switch_on(self, steps: list[Step]) -> None:
        for step in steps:
            self._replaced[step.op] = self._recipe_step(step.op)
        self.steps_requested.emit(steps)

    def _reset_to_suggested(self) -> None:
        self.steps_requested.emit([step for step in self._suggested if self._is_on(step.op)])

    def _on_strength_changed(self, index: int, percent: float) -> None:
        strength = percent / _FULL_STRENGTH_PERCENT
        self.steps_requested.emit([scaled_step(self._suggested[index], strength)])

    def _on_param_changed(self, index: int, name: str, value: float) -> None:
        current = self._recipe_step(self._suggested[index].op)
        params = {**current.params, name: value}
        self.steps_requested.emit([current.model_copy(update={"params": params})])

    def _show_recipe(self, recipe: Recipe) -> None:
        """Show which fixes ``recipe`` holds and how strongly they are applied."""
        steps_by_op = {step.op: step for step in recipe.steps}
        for index, suggested in enumerate(self._suggested):
            current = steps_by_op[suggested.op]
            enabled = current.source == "ai"
            shown = current if enabled else suggested
            self._panel.set_fix_enabled(index, enabled)
            self._panel.show_fix_values(
                index,
                shown.params,
                strength_percent=strength_of(shown, suggested) * _FULL_STRENGTH_PERCENT,
            )

    def _is_on(self, op: str) -> bool:
        return self._recipe_step(op).source == "ai"

    def _recipe_step(self, op: str) -> Step:
        return next(step for step in self._session.recipe.steps if step.op == op)


def _summary(diagnoses: Sequence[Diagnosis]) -> str:
    if not diagnoses:
        return "No problems found."
    count = len(diagnoses)
    summary = f"Found {count} problem{'' if count == 1 else 's'}."
    if any(found.problem is Problem.NOISE for found in diagnoses):
        summary += " Chiaro can't reduce noise yet."
    return summary
