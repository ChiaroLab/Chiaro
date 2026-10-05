"""Tests for beginner ops catalog."""

import photoai.core.ops  # noqa: F401 — register ops
from photoai.core.ops.catalog import beginner_catalog
from photoai.core.registry import get, names


def test_catalog_covers_every_registered_op() -> None:
    catalog_ops = {entry.op for entry in beginner_catalog()}
    assert catalog_ops == set(names())


def test_beginner_visible_params_exist_on_ops() -> None:
    for entry in beginner_catalog():
        registered = get(entry.op)
        param_names = {p.name for p in registered.params}
        assert entry.beginner_params or entry.more_params
        assert entry.beginner_params <= param_names
        assert entry.more_params <= param_names
        assert entry.beginner_params.isdisjoint(entry.more_params)
        assert entry.beginner_params | entry.more_params == param_names
