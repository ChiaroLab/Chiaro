"""Beginner UI catalog: groups and param visibility for adjustments panel."""

from pydantic import BaseModel, ConfigDict, Field


class OpCatalogEntry(BaseModel):
    """Presentation hints for one registered op (not used by validation)."""

    model_config = ConfigDict(frozen=True)

    op: str
    group: str
    beginner_params: frozenset[str] = Field(default_factory=frozenset)
    more_params: frozenset[str] = Field(default_factory=frozenset)


def beginner_catalog() -> tuple[OpCatalogEntry, ...]:
    """Return catalog entries covering every basic op."""
    return (
        OpCatalogEntry(
            op="exposure",
            group="Light",
            beginner_params=frozenset({"ev"}),
        ),
        OpCatalogEntry(
            op="contrast",
            group="Light",
            beginner_params=frozenset({"amount"}),
        ),
        OpCatalogEntry(
            op="highlights",
            group="Light",
            more_params=frozenset({"amount"}),
        ),
        OpCatalogEntry(
            op="shadows",
            group="Light",
            more_params=frozenset({"amount"}),
        ),
        OpCatalogEntry(
            op="white_balance",
            group="Color",
            beginner_params=frozenset({"temperature"}),
            more_params=frozenset({"tint"}),
        ),
        OpCatalogEntry(
            op="saturation",
            group="Color",
            beginner_params=frozenset({"amount"}),
        ),
        OpCatalogEntry(
            op="vibrance",
            group="Color",
            more_params=frozenset({"amount"}),
        ),
        OpCatalogEntry(
            op="sharpen",
            group="Detail",
            beginner_params=frozenset({"amount"}),
            more_params=frozenset({"radius"}),
        ),
        OpCatalogEntry(
            op="rotate",
            group="Geometry",
            beginner_params=frozenset({"angle"}),
        ),
        OpCatalogEntry(
            op="crop",
            group="Geometry",
            beginner_params=frozenset({"left", "top", "right", "bottom"}),
        ),
    )
