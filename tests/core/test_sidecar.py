"""Recipe sidecar file: path, atomic save, validated load."""

import json
from pathlib import Path

import pytest

from photoai.core.ops import ensure_ops_registered
from photoai.core.recipe import Recipe, Step
from photoai.core.sidecar import load_recipe, save_recipe, sidecar_path
from photoai.exceptions import SidecarError

_EXPOSURE_MAX = 3.0


@pytest.fixture(autouse=True)
def _ops() -> None:
    ensure_ops_registered()


def _recipe(ev: float = 0.5) -> Recipe:
    return Recipe(steps=[Step(op="exposure", params={"ev": ev})])


def _write(image_path: Path, content: str) -> Path:
    path = sidecar_path(image_path)
    path.write_text(content, encoding="utf-8")
    return path


def test_sidecar_path_appends_suffix() -> None:
    assert sidecar_path(Path("a/photo.jpg")) == Path("a/photo.jpg.photoai.json")


def test_round_trip(tmp_path: Path) -> None:
    image_path = tmp_path / "photo.jpg"
    save_recipe(image_path, _recipe(0.5))

    loaded = load_recipe(image_path)

    assert loaded is not None
    assert loaded.steps[0].params["ev"] == 0.5


def test_missing_file_returns_none(tmp_path: Path) -> None:
    assert load_recipe(tmp_path / "photo.jpg") is None


def test_save_leaves_no_temp_file(tmp_path: Path) -> None:
    image_path = tmp_path / "photo.jpg"
    save_recipe(image_path, _recipe())

    assert list(tmp_path.iterdir()) == [sidecar_path(image_path)]


@pytest.mark.parametrize(
    "content",
    [
        "{",
        "[]",
        json.dumps({"version": 1}),
        json.dumps({"version": 99, "recipe": {"steps": []}}),
        json.dumps({"version": 1, "recipe": {"steps": [{"op": "nope"}]}}),
        json.dumps({"version": 1, "recipe": {"steps": [{"op": "exposure", "params": {"x": 1}}]}}),
    ],
)
def test_bad_sidecar_raises_and_is_left_untouched(tmp_path: Path, content: str) -> None:
    image_path = tmp_path / "photo.jpg"
    path = _write(image_path, content)

    with pytest.raises(SidecarError):
        load_recipe(image_path)

    assert path.read_text(encoding="utf-8") == content


def test_out_of_range_param_is_clamped(tmp_path: Path) -> None:
    image_path = tmp_path / "photo.jpg"
    _write(image_path, json.dumps({"version": 1, "recipe": _recipe(99).model_dump()}))

    loaded = load_recipe(image_path)

    assert loaded is not None
    assert loaded.steps[0].params["ev"] == _EXPOSURE_MAX


def test_save_into_missing_folder_raises_sidecar_error(tmp_path: Path) -> None:
    with pytest.raises(SidecarError):
        save_recipe(tmp_path / "missing" / "photo.jpg", _recipe())
