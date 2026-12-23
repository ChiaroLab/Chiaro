"""Editable recipe of non-destructive image operations."""

from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator


class Param(BaseModel):
    """Schema for one op parameter (UI slider + validation bounds)."""

    name: str
    min: float
    max: float
    default: float
    step: float = 1.0
    label: str
    is_pixel_length: bool = False  # full-resolution pixels; previews scale it down

    @model_validator(mode="after")
    def _check_bounds(self) -> Self:
        if self.min > self.max:
            msg = f"Param '{self.name}': min ({self.min}) > max ({self.max})"
            raise ValueError(msg)
        if not self.min <= self.default <= self.max:
            msg = f"Param '{self.name}': default ({self.default}) not in [{self.min}, {self.max}]"
            raise ValueError(msg)
        if self.step <= 0:
            msg = f"Param '{self.name}': step must be > 0, got {self.step}"
            raise ValueError(msg)
        return self


class Step(BaseModel):
    """One operation in a recipe."""

    op: str
    enabled: bool = True
    params: dict[str, float] = Field(default_factory=dict)
    source: Literal["user", "ai"] = "user"
    reason: str | None = None


class Recipe(BaseModel):
    """Ordered list of steps rendered by the pipeline."""

    steps: list[Step] = Field(default_factory=list)

    def to_json(self) -> str:
        """Serialize to a JSON string."""
        return self.model_dump_json()

    @classmethod
    def from_json(cls, data: str) -> Self:
        """Deserialize from a JSON string."""
        return cls.model_validate_json(data)
