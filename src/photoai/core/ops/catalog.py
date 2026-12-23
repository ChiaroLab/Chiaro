"""Beginner UI catalog: op groups for the adjustments panel."""

from pydantic import BaseModel, ConfigDict


class OpCatalogEntry(BaseModel):
    """Presentation hints for one registered op (not used by validation)."""

    model_config = ConfigDict(frozen=True)

    op: str
    group: str


def beginner_catalog() -> tuple[OpCatalogEntry, ...]:
    """Return catalog entries covering every basic op."""
    return (
        OpCatalogEntry(op="exposure", group="Light"),
        OpCatalogEntry(op="contrast", group="Light"),
        OpCatalogEntry(op="highlights", group="Light"),
        OpCatalogEntry(op="shadows", group="Light"),
        OpCatalogEntry(op="white_balance", group="Color"),
        OpCatalogEntry(op="saturation", group="Color"),
        OpCatalogEntry(op="vibrance", group="Color"),
        OpCatalogEntry(op="sharpen", group="Detail"),
        OpCatalogEntry(op="rotate", group="Geometry"),
        OpCatalogEntry(op="crop", group="Geometry"),
    )
