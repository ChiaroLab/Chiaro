"""Tests for core.image_io load/save."""

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from photoai.core.image_io import (
    ImageData,
    _exif_bytes_with_normal_orientation,
    load,
    save,
    to_uint8,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "images"
SAMPLE_JPEG = FIXTURES / "01_good_1.jpg"

_ORIENTATION_TAG = 0x0112


def test_load_jpeg_float32_rgb() -> None:
    data = load(SAMPLE_JPEG)
    assert data.pixels.dtype == np.float32
    assert data.pixels.ndim == 3
    assert data.pixels.shape[2] == 3
    assert data.pixels.min() >= 0.0
    assert data.pixels.max() <= 1.0


def test_load_honors_exif_orientation(tmp_path: Path) -> None:
    # 40x80 image with Orientation=6 (rotate 90 CW) → displayed as 80x40.
    arr = np.zeros((40, 80, 3), dtype=np.uint8)
    arr[:20, :40] = (255, 0, 0)
    arr[:20, 40:] = (0, 255, 0)
    arr[20:, :40] = (0, 0, 255)
    img = Image.fromarray(arr, mode="RGB")
    exif = Image.Exif()
    exif[_ORIENTATION_TAG] = 6
    path = tmp_path / "oriented.jpg"
    img.save(path, format="JPEG", quality=95, exif=exif)

    data = load(path)
    assert data.pixels.shape == (80, 40, 3)
    # Orientation 6: former bottom-left (blue) lands near the top-left.
    top_left = data.pixels[5, 5]
    assert top_left[2] > 0.5  # blue channel dominant


def test_round_trip_jpeg_png_tiff(tmp_path: Path) -> None:
    original = load(SAMPLE_JPEG)
    for name in ("out.jpg", "out.png", "out.tif"):
        out = tmp_path / name
        save(out, original, quality=90)
        reloaded = load(out)
        assert reloaded.pixels.shape == original.pixels.shape
        # Lossy JPEG needs a looser tolerance; PNG/TIFF should be near-exact after uint8.
        tol = 0.05 if out.suffix == ".jpg" else 1 / 255 + 1e-6
        assert np.mean(np.abs(reloaded.pixels - original.pixels)) < tol


def test_jpeg_quality_option(tmp_path: Path) -> None:
    original = load(SAMPLE_JPEG)
    hi = tmp_path / "hi.jpg"
    lo = tmp_path / "lo.jpg"
    save(hi, original, quality=95)
    save(lo, original, quality=10)
    assert hi.stat().st_size > lo.stat().st_size


def test_exif_preserved_on_jpeg_export(tmp_path: Path) -> None:
    arr = np.full((8, 12, 3), 128, dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    exif = Image.Exif()
    exif[_ORIENTATION_TAG] = 1
    exif[0x010F] = "PhotoAITestMake"  # Make
    src = tmp_path / "with_exif.jpg"
    img.save(src, format="JPEG", exif=exif)

    data = load(src)
    assert data.exif is not None

    out = tmp_path / "exported.jpg"
    save(out, data, quality=95)
    with Image.open(out) as exported:
        exported_exif = exported.getexif()
        assert exported_exif.get(0x010F) == "PhotoAITestMake"
        assert exported_exif.get(_ORIENTATION_TAG, 1) == 1


def test_save_bare_array(tmp_path: Path) -> None:
    pixels = np.zeros((4, 6, 3), dtype=np.float32)
    pixels[:, :, 0] = 1.0
    out = tmp_path / "bare.png"
    save(out, pixels)
    reloaded = load(out)
    assert reloaded.pixels.shape == (4, 6, 3)
    assert reloaded.pixels[0, 0, 0] == pytest.approx(1.0, abs=1 / 255)


def test_unsupported_suffix_raises(tmp_path: Path) -> None:
    pixels = np.zeros((2, 2, 3), dtype=np.float32)
    with pytest.raises(ValueError, match="Unsupported"):
        save(tmp_path / "out.bmp", ImageData(pixels=pixels))


def test_to_uint8_clips_and_scales() -> None:
    pixels = np.array([[[-0.5, 0.0, 1.0], [0.5, 2.0, 1.0]]], dtype=np.float32)
    result = to_uint8(pixels)
    assert result.dtype == np.uint8
    assert result.flags["C_CONTIGUOUS"]
    assert result.tolist() == [[[0, 0, 255], [127, 255, 255]]]


def test_malformed_exif_is_ignored_and_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    img = Image.new("RGB", (2, 2))

    def raise_value_error() -> None:
        raise ValueError("bad exif")

    monkeypatch.setattr(img, "getexif", raise_value_error)
    with caplog.at_level("WARNING"):
        assert _exif_bytes_with_normal_orientation(img) is None
    assert "unreadable EXIF" in caplog.text


def test_failed_save_keeps_the_existing_file(tmp_path: Path) -> None:
    target = tmp_path / "photo.jpg"
    target.write_bytes(b"precious")
    # JPEG cannot store an EXIF block this large, so encoding fails partway.
    oversized_exif = b"Exif\x00\x00" + bytes(70_000)
    image = ImageData(pixels=np.zeros((8, 8, 3), dtype=np.float32), exif=oversized_exif)

    with pytest.raises(ValueError, match="EXIF"):
        save(target, image)

    assert target.read_bytes() == b"precious"
    assert list(tmp_path.iterdir()) == [target]
