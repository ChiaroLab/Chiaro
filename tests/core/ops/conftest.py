"""Shared fixtures for core ops tests."""

from pathlib import Path

import numpy as np
import numpy.typing as npt
import pytest

from photoai.core.image_io import load
from photoai.core.ops import ensure_ops_registered

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "images"
SAMPLE = FIXTURES / "01_good_1.jpg"


@pytest.fixture(autouse=True)
def _ops_registered() -> None:
    ensure_ops_registered()


@pytest.fixture(scope="module")
def sample_img() -> npt.NDArray[np.float32]:
    return load(SAMPLE).pixels
