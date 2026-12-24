"""Tests for beginner ops catalog."""

import photoai.core.ops  # noqa: F401 — register ops
from photoai.core.ops.catalog import beginner_catalog
from photoai.core.registry import names


def test_catalog_covers_every_registered_op() -> None:
    catalog_ops = {entry.op for entry in beginner_catalog()}
    assert catalog_ops == set(names())
