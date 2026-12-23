"""Tests for core.image_io load/save."""

import struct
from pathlib import Path

import cv2
import numpy as np
import numpy.typing as npt
import pytest
from PIL import Image, ImageCms

from photoai.core import image_io
from photoai.core.image_io import (
    ImageData,
    LoadLoss,
    MetadataPolicy,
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


def test_to_uint8_rounds_to_the_nearest_level() -> None:
    pixels = np.array([[[10.4, 10.6, 254.9]]], dtype=np.float32) / 255

    assert to_uint8(pixels).tolist() == [[[10, 11, 255]]]


def test_to_uint8_clips_and_scales() -> None:
    pixels = np.array([[[-0.5, 0.0, 1.0], [0.5, 2.0, 1.0]]], dtype=np.float32)
    result = to_uint8(pixels)
    assert result.dtype == np.uint8
    assert result.flags["C_CONTIGUOUS"]
    assert result.tolist() == [[[0, 0, 255], [128, 255, 255]]]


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


_LOCATION_MARKER = b"Springfield"


def _photo_with_location(tmp_path: Path) -> ImageData:
    """Load a JPEG that names its location in every EXIF field that can hold one."""
    exif = Image.Exif()
    exif[0x010F] = "PhotoAITestMake"
    exif[0x02BC] = b"<xmp>" + _LOCATION_MARKER  # XMP
    exif[0x83BB] = b"IPTC" + _LOCATION_MARKER
    exif[0x8649] = b"8BIM" + _LOCATION_MARKER  # Photoshop
    exif.get_ifd(0x8769)[0x927C] = b"Note" + _LOCATION_MARKER  # camera maker note
    exif.get_ifd(0x8825)[1] = "N"
    exif.get_ifd(0x8825)[2] = (45.0, 4.0, 0.0)
    path = tmp_path / "source.jpg"
    Image.new("RGB", (12, 8)).save(path, exif=exif)
    return load(path)


@pytest.mark.parametrize("suffix", [".jpg", ".png", ".tif"])
def test_no_location_policy_removes_every_trace_of_the_location(
    tmp_path: Path, suffix: str
) -> None:
    out = tmp_path / f"out{suffix}"

    save(out, _photo_with_location(tmp_path), metadata=MetadataPolicy.NO_LOCATION)

    assert _LOCATION_MARKER not in out.read_bytes()
    with Image.open(out) as exported:
        assert not exported.getexif().get_ifd(0x8825)
        assert exported.getexif().get(0x010F) == "PhotoAITestMake"


def test_keep_all_policy_keeps_the_location(tmp_path: Path) -> None:
    out = tmp_path / "out.jpg"

    save(out, _photo_with_location(tmp_path), metadata=MetadataPolicy.KEEP_ALL)

    with Image.open(out) as exported:
        assert exported.getexif().get_ifd(0x8825)[2] == (45.0, 4.0, 0.0)


def test_none_policy_still_embeds_the_color_profile(tmp_path: Path) -> None:
    out = tmp_path / "out.jpg"

    save(out, _photo_with_location(tmp_path), metadata=MetadataPolicy.NONE)

    with Image.open(out) as exported:
        assert not exported.getexif()
        assert _is_tagged_srgb(exported)


def test_unreadable_exif_is_dropped_when_location_must_go(tmp_path: Path) -> None:
    out = tmp_path / "out.jpg"
    pixels = np.zeros((4, 4, 3), dtype=np.float32)
    image = ImageData(pixels=pixels, exif=b"Exif\x00\x00garbage" + _LOCATION_MARKER)

    save(out, image, metadata=MetadataPolicy.NO_LOCATION)

    assert _LOCATION_MARKER not in out.read_bytes()


_UINT16_MAX = 65535


def _gray_gradient_uint16() -> npt.NDArray[np.uint16]:
    return np.linspace(0, _UINT16_MAX, 64 * 32).astype(np.uint16).reshape(32, 64)


def _assert_gray_pixels(
    pixels: npt.NDArray[np.float32], expected_gray: npt.NDArray[np.uint16]
) -> None:
    assert pixels.dtype == np.float32
    assert pixels.shape == (*expected_gray.shape, 3)
    expected = expected_gray[..., np.newaxis] / _UINT16_MAX
    np.testing.assert_allclose(pixels, np.broadcast_to(expected, pixels.shape), atol=1e-6)


@pytest.mark.parametrize("name", ["gray.png", "gray.tif"])
def test_16_bit_grayscale_keeps_its_tones(tmp_path: Path, name: str) -> None:
    gray = _gray_gradient_uint16()
    Image.fromarray(gray).save(tmp_path / name)

    _assert_gray_pixels(load(tmp_path / name).pixels, gray)


def test_big_endian_16_bit_grayscale_keeps_its_tones(tmp_path: Path) -> None:
    gray = _gray_gradient_uint16()
    path = tmp_path / "gray.tif"
    height, width = gray.shape
    Image.frombytes("I;16B", (width, height), gray.astype(">u2").tobytes()).save(path)

    _assert_gray_pixels(load(path).pixels, gray)


def test_16_bit_grayscale_honors_exif_orientation(tmp_path: Path) -> None:
    gray = _gray_gradient_uint16()
    exif = Image.Exif()
    exif[_ORIENTATION_TAG] = 6  # rotate 90 degrees clockwise to display
    path = tmp_path / "gray.png"
    Image.fromarray(gray).save(path, exif=exif)

    _assert_gray_pixels(load(path).pixels, np.rot90(gray, k=-1))


@pytest.mark.parametrize("dtype", [np.int32, np.float32])
def test_32_bit_grayscale_is_refused(tmp_path: Path, dtype: type[np.generic]) -> None:
    path = tmp_path / "gray.tif"
    Image.fromarray(np.ones((8, 8), dtype=dtype)).save(path)

    with pytest.raises(ValueError, match="32-bit"):
        load(path)


_ICC_HEADER_SIZE = 128
_ICC_COLOR_SPACE_OFFSET = 16
# Display P3 primaries adapted to the D50 white point that ICC profiles use.
_DISPLAY_P3_PRIMARIES = {
    b"rXYZ": (0.5151, 0.2412, -0.0011),
    b"gXYZ": (0.2920, 0.6922, 0.0419),
    b"bXYZ": (0.1571, 0.0666, 0.7841),
}


def _srgb_profile() -> bytearray:
    return bytearray(ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())


def _is_tagged_srgb(img: Image.Image) -> bool:
    # The header holds a creation date, so compare only what follows it.
    embedded = img.info.get("icc_profile", b"")
    return embedded[_ICC_HEADER_SIZE:] == _srgb_profile()[_ICC_HEADER_SIZE:]


def _icc_tag_entries(profile: bytearray) -> dict[bytes, tuple[int, int]]:
    """Map each tag name to the offsets of its table entry and of its data."""
    (count,) = struct.unpack_from(">I", profile, _ICC_HEADER_SIZE)
    entries = {}
    for index in range(count):
        entry_offset = _ICC_HEADER_SIZE + 4 + 12 * index
        name, data_offset, _size = struct.unpack_from(">4sII", profile, entry_offset)
        entries[name] = (entry_offset, data_offset)
    return entries


def _display_p3_profile() -> bytes:
    """Return the sRGB profile with its primaries replaced; both share one tone curve."""
    profile = _srgb_profile()
    entries = _icc_tag_entries(profile)
    for name, xyz in _DISPLAY_P3_PRIMARIES.items():
        fixed_point = (round(value * 65536) for value in xyz)
        struct.pack_into(">3i", profile, entries[name][1] + 8, *fixed_point)
    return bytes(profile)


def _linear_gray_profile() -> bytes:
    """Return a grayscale profile with gamma 1, made from the sRGB profile."""
    profile = _srgb_profile()
    entry_offset, data_offset = _icc_tag_entries(profile)[b"rTRC"]
    struct.pack_into(">4s", profile, _ICC_COLOR_SPACE_OFFSET, b"GRAY")
    struct.pack_into(">4s", profile, entry_offset, b"kTRC")
    struct.pack_into(">4sIIH", profile, data_offset, b"curv", 0, 1, 0x0100)
    return bytes(profile)


def _first_pixel_uint8(data: ImageData) -> list[int]:
    return [round(float(value) * 255) for value in data.pixels[0, 0]]


@pytest.mark.parametrize("suffix", [".png", ".tif"])
def test_wide_gamut_colors_are_converted_to_srgb(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / f"p3{suffix}"
    Image.new("RGB", (4, 4), (200, 100, 50)).save(path, icc_profile=_display_p3_profile())

    # Expected values come from the published Display P3 to sRGB matrix.
    np.testing.assert_allclose(_first_pixel_uint8(load(path)), [215, 93, 31], atol=1)


def test_grayscale_photo_with_an_rgb_profile_is_converted(tmp_path: Path) -> None:
    path = tmp_path / "gray.png"
    Image.new("L", (4, 4), 100).save(path, icc_profile=_display_p3_profile())

    np.testing.assert_allclose(_first_pixel_uint8(load(path)), [100, 100, 100], atol=1)


def test_grayscale_profile_is_applied(tmp_path: Path) -> None:
    path = tmp_path / "gray.png"
    Image.new("L", (4, 4), 128).save(path, icc_profile=_linear_gray_profile())

    # Linear 128/255 is 188 once encoded with the sRGB curve.
    np.testing.assert_allclose(_first_pixel_uint8(load(path)), [188, 188, 188], atol=1)


@pytest.mark.parametrize("icc_profile", [b"broken", _linear_gray_profile()])
def test_unusable_profile_is_ignored_and_logged(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, icc_profile: bytes
) -> None:
    path = tmp_path / "photo.png"
    Image.new("RGB", (4, 4), (200, 100, 50)).save(path, icc_profile=icc_profile)

    with caplog.at_level("WARNING"):
        data = load(path)

    assert _first_pixel_uint8(data) == [200, 100, 50]
    assert "color profile" in caplog.text


# CIELAB colors in the 8-bit encoding of ICC profiles.
_LAB_WHITE = (255, 128, 128)
_LAB_BLACK = (0, 128, 128)
_LAB_CYAN_INK = (145, 118, 96)
# _LAB_CYAN_INK in sRGB; converting without the profile would give (0, 255, 255).
_SRGB_CYAN_INK = [80, 144, 192]


def _cmyk_profile() -> bytes:
    """Return a minimal printer profile: paper is white, cyan ink is a dull blue."""
    grid = [_LAB_BLACK] * 16  # one color for each on/off combination of C, M, Y and K
    grid[0b0000] = _LAB_WHITE
    grid[0b1000] = _LAB_CYAN_INK
    identity_matrix = (65536, 0, 0, 0, 65536, 0, 0, 0, 65536)
    identity_curve = bytes(range(256))
    lookup_table = (
        struct.pack(">4sI4B9i", b"mft1", 0, 4, 3, 2, 0, *identity_matrix)
        + identity_curve * 4
        + bytes(value for color in grid for value in color)
        + identity_curve * 3
    )
    data_offset = _ICC_HEADER_SIZE + 4 + 12
    header = bytearray(_srgb_profile()[:_ICC_HEADER_SIZE])
    struct.pack_into(">I", header, 0, data_offset + len(lookup_table))
    # Version 2.4, printer class, CMYK device colors, CIELAB connection space.
    struct.pack_into(">I4s4s4s", header, 8, 0x02400000, b"prtr", b"CMYK", b"Lab ")
    tag_table = struct.pack(">I4sII", 1, b"A2B0", data_offset, len(lookup_table))
    return bytes(header) + tag_table + lookup_table


@pytest.mark.parametrize("suffix", [".jpg", ".tif"])
def test_cmyk_colors_are_converted_with_their_profile(tmp_path: Path, suffix: str) -> None:
    path = tmp_path / f"print{suffix}"
    img = Image.new("CMYK", (32, 16), (255, 0, 0, 0))
    img.paste((0, 0, 0, 0), (16, 0, 32, 16))
    img.save(path, icc_profile=_cmyk_profile())

    data = load(path)

    np.testing.assert_allclose(_first_pixel_uint8(data), _SRGB_CYAN_INK, atol=2)
    np.testing.assert_allclose(data.pixels[0, -1], 1.0, atol=1 / 255)


@pytest.mark.parametrize("mode", ["RGB", "CMYK"])
@pytest.mark.parametrize("suffix", [".jpg", ".png", ".tif"])
def test_export_is_tagged_as_srgb(tmp_path: Path, mode: str, suffix: str) -> None:
    source = tmp_path / "source.tif"
    Image.new(mode, (4, 4)).save(source, icc_profile=_display_p3_profile())
    out = tmp_path / f"out{suffix}"

    save(out, load(source))

    with Image.open(out) as exported:
        assert _is_tagged_srgb(exported)


def test_oversized_photo_is_refused_before_decoding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "huge.png"
    Image.new("RGB", (20, 10)).save(path)
    monkeypatch.setattr(image_io, "_MAX_PIXELS", 199)
    monkeypatch.setattr(Image.Image, "convert", lambda *_: pytest.fail("decoded the photo"))

    with pytest.raises(ValueError, match="too large"):
        load(path)


def _half_transparent_photo(mode: str) -> Image.Image:
    """Return a 2x1 image: a visible dark pixel, then a hidden one."""
    img = Image.new("RGBA", (2, 1), (40, 40, 40, 255))
    img.putpixel((1, 0), (40, 40, 40, 0))
    return img.convert(mode)


@pytest.mark.parametrize("mode", ["RGBA", "LA"])
@pytest.mark.parametrize("suffix", [".png", ".tif"])
def test_transparent_areas_become_white(tmp_path: Path, mode: str, suffix: str) -> None:
    path = tmp_path / f"photo{suffix}"
    _half_transparent_photo(mode).save(path)

    data = load(path)

    assert _first_pixel_uint8(data) == [40, 40, 40]
    assert data.pixels[0, 1].tolist() == [1.0, 1.0, 1.0]
    assert data.losses == (LoadLoss.TRANSPARENCY,)


def test_transparent_palette_color_becomes_white(tmp_path: Path) -> None:
    img = Image.new("P", (2, 1), 0)
    img.putpalette([200, 100, 50, 0, 0, 0])
    img.putpixel((1, 0), 1)
    img.save(tmp_path / "photo.png", transparency=1)

    data = load(tmp_path / "photo.png")

    assert _first_pixel_uint8(data) == [200, 100, 50]
    assert data.pixels[0, 1].tolist() == [1.0, 1.0, 1.0]


def test_partly_transparent_pixels_blend_with_white(tmp_path: Path) -> None:
    Image.new("RGBA", (1, 1), (0, 0, 0, 51)).save(tmp_path / "photo.png")

    assert _first_pixel_uint8(load(tmp_path / "photo.png")) == [204, 204, 204]


def test_opaque_alpha_channel_loses_nothing(tmp_path: Path) -> None:
    Image.new("RGBA", (2, 2), (200, 100, 50, 255)).save(tmp_path / "photo.png")

    data = load(tmp_path / "photo.png")

    assert _first_pixel_uint8(data) == [200, 100, 50]
    assert data.losses == ()


def test_transparent_grayscale_photo_keeps_its_color_profile(tmp_path: Path) -> None:
    img = Image.new("LA", (2, 1), (128, 255))
    img.putpixel((1, 0), (128, 0))
    img.save(tmp_path / "photo.png", icc_profile=_linear_gray_profile())

    data = load(tmp_path / "photo.png")

    np.testing.assert_allclose(_first_pixel_uint8(data), [188, 188, 188], atol=1)
    np.testing.assert_allclose(data.pixels[0, 1], 1.0, atol=1 / 255)


@pytest.mark.parametrize("suffix", [".png", ".tif"])
def test_16_bit_color_is_reported_as_reduced(tmp_path: Path, suffix: str) -> None:
    pixels = np.full((4, 4, 3), 0x8000, dtype=np.uint16)
    path = tmp_path / f"photo{suffix}"
    path.write_bytes(cv2.imencode(suffix, pixels)[1].tobytes())

    data = load(path)

    np.testing.assert_allclose(data.pixels, 0.5, atol=1 / 255)
    assert data.losses == (LoadLoss.HIGH_BIT_DEPTH,)


def test_photos_loaded_in_full_report_no_loss(tmp_path: Path) -> None:
    Image.fromarray(_gray_gradient_uint16()).save(tmp_path / "gray.png")

    assert load(tmp_path / "gray.png").losses == ()
    assert load(SAMPLE_JPEG).losses == ()


_SUBFILE_TYPE_TAG = 254


def _save_two_page_tiff(path: Path, second_page_type: int) -> None:
    first, second = (Image.new("RGB", (4, 4), color) for color in ("red", "blue"))
    second.encoderinfo = {"tiffinfo": {_SUBFILE_TYPE_TAG: second_page_type}}
    first.save(path, save_all=True, append_images=[second])


def test_extra_tiff_pages_are_reported(tmp_path: Path) -> None:
    path = tmp_path / "scan.tif"
    _save_two_page_tiff(path, second_page_type=0)

    data = load(path)

    assert _first_pixel_uint8(data) == [255, 0, 0]
    assert data.losses == (LoadLoss.OTHER_PAGES,)


def test_embedded_tiff_thumbnail_is_not_a_page(tmp_path: Path) -> None:
    path = tmp_path / "photo.tif"
    _save_two_page_tiff(path, second_page_type=1)
    with Image.open(path) as saved:
        saved.seek(1)
        assert saved.tag_v2[_SUBFILE_TYPE_TAG] == 1

    assert load(path).losses == ()


@pytest.mark.filterwarnings("ignore:Corrupt EXIF data")
def test_damaged_second_page_does_not_stop_the_first_from_opening(tmp_path: Path) -> None:
    path = tmp_path / "scan.tif"
    Image.new("RGB", (4, 4), "red").save(path)
    content = bytearray(path.read_bytes())
    (directory,) = struct.unpack_from("<I", content, 4)
    (entry_count,) = struct.unpack_from("<H", content, directory)
    struct.pack_into("<I", content, directory + 2 + 12 * entry_count, len(content) - 1)
    path.write_bytes(content)

    assert _first_pixel_uint8(load(path)) == [255, 0, 0]
