"""Load and save images as float32 RGB with EXIF handling."""

import io
import struct
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from uuid import uuid4

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageCms, ImageFile, ImageOps, TiffImagePlugin

from photoai.log import get_logger

logger = get_logger(__name__)

_JPEG_SUFFIXES = {".jpg", ".jpeg"}
_PNG_SUFFIXES = {".png"}
_TIFF_SUFFIXES = {".tif", ".tiff"}
SUPPORTED_SUFFIXES = frozenset(_JPEG_SUFFIXES | _PNG_SUFFIXES | _TIFF_SUFFIXES)

_ORIENTATION_TAG = 0x0112
_EXIF_IFD_TAG = 0x8769
_TIFF_SUBFILE_TYPE_TAG = 0x00FE
_TIFF_THUMBNAIL_FLAG = 1
_MAKER_NOTE_TAG = 0x927C
# Blocks that can name the place a photo was taken: GPS, XMP, IPTC and Photoshop.
_LOCATION_TAGS = (0x8825, 0x02BC, 0x83BB, 0x8649)
_EXIF_ERRORS = (OSError, SyntaxError, TypeError, ValueError, struct.error)
# Each pixel takes 12 bytes, and an export needs several copies of the photo.
_MAX_PIXELS = 160_000_000
_OPAQUE = 255
_UINT8_MAX = 255.0
_UINT16_MAX = 65535.0
_GRAY_16_BIT_MODE_PREFIX = "I;16"  # Pillow adds a byte-order suffix, as in "I;16B"
_GRAY_32_BIT_MODES = {"I", "F"}
_GRAY_8_BIT_MODES = {"1", "L", "LA", "La"}
_SRGB_PROFILE = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB"))


class MetadataPolicy(Enum):
    """Which EXIF data an export keeps; an sRGB color profile is always embedded."""

    KEEP_ALL = "keep_all"
    NO_LOCATION = "no_location"
    NONE = "none"


class LoadLoss(Enum):
    """What a photo lost when it was opened."""

    TRANSPARENCY = "transparency"
    HIGH_BIT_DEPTH = "high_bit_depth"
    OTHER_PAGES = "other_pages"


@dataclass(frozen=True)
class ImageData:
    """Decoded image plus metadata retained for export."""

    pixels: npt.NDArray[np.float32]  # (H, W, 3), sRGB, [0, 1]
    exif: bytes | None = None
    losses: tuple[LoadLoss, ...] = ()


def load(path: Path) -> ImageData:
    """Load JPEG/PNG/TIFF to float32 sRGB, honoring EXIF orientation and the color profile."""
    path = Path(path)
    with Image.open(path) as img:
        _check_size(img)
        has_16_bit_color = _has_16_bit_color(img)
        icc_profile = img.info.get("icc_profile")
        oriented = ImageOps.exif_transpose(img)
        # exif_transpose may return None in older Pillow; treat as no-op.
        if oriented is None:
            oriented = img

        exif_bytes = _exif_bytes_with_normal_orientation(oriented)

        opaque = _blend_onto_white(oriented)
        pixels = _to_rgb_float32(_to_srgb(opaque, icc_profile) if icc_profile else opaque)

    losses: list[LoadLoss] = []
    if opaque is not oriented:
        losses.append(LoadLoss.TRANSPARENCY)
    if has_16_bit_color:
        losses.append(LoadLoss.HIGH_BIT_DEPTH)
    if _has_other_pages(path):
        losses.append(LoadLoss.OTHER_PAGES)
    return ImageData(pixels=pixels, exif=exif_bytes, losses=tuple(losses))


def _check_size(img: Image.Image) -> None:
    if img.width * img.height > _MAX_PIXELS:
        msg = (
            f"This photo is too large: {img.width} × {img.height} pixels. "
            f"The limit is {_MAX_PIXELS // 1_000_000} megapixels."
        )
        raise ValueError(msg)


def _is_high_bit_depth_gray(img: Image.Image) -> bool:
    return img.mode in _GRAY_32_BIT_MODES or img.mode.startswith(_GRAY_16_BIT_MODE_PREFIX)


def _has_16_bit_color(img: ImageFile.ImageFile) -> bool:
    """Return whether Pillow will reduce ``img`` to 8 bits; call before it is decoded."""
    if _is_high_bit_depth_gray(img):
        return False  # these modes keep their full depth
    # Only the decoder arguments name the file's own depth, as in "RGB;16B".
    decoder_args = [tile.args for tile in img.tile]
    raw_modes = [args[0] if isinstance(args, tuple) else args for args in decoder_args]
    return any(";16" in str(raw_mode) for raw_mode in raw_modes)


def _has_other_pages(path: Path) -> bool:
    """Return whether a TIFF holds more pages than the first, not counting thumbnails."""
    # A separate handle, because moving between pages changes the image it is read from.
    with Image.open(path) as img:
        if not isinstance(img, TiffImagePlugin.TiffImageFile):
            return False
        try:
            for page in range(1, img.n_frames):
                img.seek(page)
                if not img.tag_v2.get(_TIFF_SUBFILE_TYPE_TAG, 0) & _TIFF_THUMBNAIL_FLAG:
                    return True
        except (EOFError, *_EXIF_ERRORS):
            logger.warning("Ignoring unreadable extra TIFF pages", exc_info=True)
    return False


def _blend_onto_white(img: Image.Image) -> Image.Image:
    """Return ``img`` without transparency, or ``img`` itself when it is fully opaque."""
    if not img.has_transparency_data or _is_high_bit_depth_gray(img):
        return img
    # Staying in grayscale keeps a grayscale color profile usable.
    opaque_mode, alpha_mode = ("L", "LA") if img.mode in _GRAY_8_BIT_MODES else ("RGB", "RGBA")
    with_alpha = img.convert(alpha_mode)
    alpha = with_alpha.getchannel("A")
    if alpha.getextrema() == (_OPAQUE, _OPAQUE):
        return img
    blended = Image.new(opaque_mode, img.size, "white")
    blended.paste(with_alpha.convert(opaque_mode), mask=alpha)
    return blended


def _to_srgb(img: Image.Image, icc_profile: bytes) -> Image.Image:
    """Convert to sRGB, or return ``img`` as it is when its profile cannot be used."""
    try:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(icc_profile))
        color_space = profile.profile.xcolor_space.strip()
        source = _in_color_space(img, color_space)
        if source is None:
            logger.warning("Ignoring %s color profile on a %s image", color_space, img.mode)
            return img
        transform = ImageCms.buildTransform(
            profile,
            _SRGB_PROFILE,
            source.mode,
            "RGB",
            ImageCms.Intent.RELATIVE_COLORIMETRIC,
            ImageCms.Flags.BLACKPOINTCOMPENSATION,
        )
    except OSError, ImageCms.PyCMSError:
        logger.warning("Ignoring unreadable color profile", exc_info=True)
        return img
    return transform.apply(source)


def _in_color_space(img: Image.Image, color_space: str) -> Image.Image | None:
    """Return ``img`` in the mode a profile of ``color_space`` describes, or None if unsuited."""
    if _is_high_bit_depth_gray(img):
        return None  # Pillow would clip these modes to 8 bits
    if color_space == "RGB" and img.mode != "CMYK":
        return img.convert("RGB")
    if color_space == "GRAY" and img.mode in _GRAY_8_BIT_MODES:
        return img.convert("L")
    if color_space == "CMYK" and img.mode == "CMYK":
        return img
    return None


def _to_rgb_float32(img: Image.Image) -> npt.NDArray[np.float32]:
    """Return the pixels as (H, W, 3) RGB in [0, 1]."""
    if img.mode in _GRAY_32_BIT_MODES:
        # Files do not say which value is white, so any scaling would be a guess.
        msg = "32-bit grayscale images are not supported. Convert the image to 8 or 16 bits."
        raise ValueError(msg)
    if img.mode.startswith(_GRAY_16_BIT_MODE_PREFIX):
        # convert("RGB") would clip 16-bit values at 255 instead of scaling them.
        gray = np.asarray(img).astype(np.float32) / _UINT16_MAX
        return np.repeat(gray[..., np.newaxis], 3, axis=2)
    pixels = np.asarray(img.convert("RGB")).astype(np.float32)
    pixels /= _UINT8_MAX
    return pixels


def to_uint8(pixels: npt.NDArray[np.floating]) -> npt.NDArray[np.uint8]:
    """Convert float RGB in [0, 1] to a C-contiguous uint8 array."""
    scaled = np.asarray(pixels) * _UINT8_MAX
    np.clip(scaled, 0, _UINT8_MAX, out=scaled)
    np.rint(scaled, out=scaled)
    return np.ascontiguousarray(scaled.astype(np.uint8))


def save(
    path: Path,
    image: ImageData | npt.NDArray[np.floating],
    *,
    quality: int = 95,
    metadata: MetadataPolicy = MetadataPolicy.KEEP_ALL,
) -> None:
    """Save float32 sRGB to JPEG/PNG/TIFF with the EXIF data ``metadata`` allows.

    An existing file at ``path`` is replaced only once the new one is complete.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        supported = ", ".join(sorted(SUPPORTED_SUFFIXES))
        msg = f"Unsupported image format '{suffix}'. Supported: {supported}"
        raise ValueError(msg)

    pixels, exif = _unpack(image)
    exif = _exif_allowed_by(metadata, exif)

    if pixels.ndim != 3 or pixels.shape[2] != 3:
        msg = f"Expected HxWx3 RGB array, got shape {pixels.shape}"
        raise ValueError(msg)

    pil_img = Image.fromarray(to_uint8(pixels), mode="RGB")

    # Same folder, so the final replace stays on one filesystem and is atomic.
    temp_path = path.with_name(f".{uuid4().hex}{suffix}")
    try:
        _write(pil_img, temp_path, exif=exif, quality=quality)
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def _unpack(
    image: ImageData | npt.NDArray[np.floating],
) -> tuple[npt.NDArray[np.floating], bytes | None]:
    """Return ``(pixels, exif)``; a bare array carries no metadata."""
    if isinstance(image, ImageData):
        return image.pixels, image.exif
    return image, None


def _write(
    pil_img: Image.Image,
    path: Path,
    *,
    exif: bytes | None,
    quality: int,
) -> None:
    save_kwargs: dict[str, object] = {"icc_profile": _SRGB_PROFILE.tobytes()}
    if exif is not None:
        save_kwargs["exif"] = exif

    suffix = path.suffix.lower()
    if suffix in _JPEG_SUFFIXES:
        save_kwargs["quality"] = max(1, min(100, int(quality)))
        pil_img.save(path, format="JPEG", **save_kwargs)
    elif suffix in _PNG_SUFFIXES:
        pil_img.save(path, format="PNG", **save_kwargs)
    else:
        pil_img.save(path, format="TIFF", **save_kwargs)


def _exif_allowed_by(policy: MetadataPolicy, exif: bytes | None) -> bytes | None:
    if exif is None or policy is MetadataPolicy.NONE:
        return None
    if policy is MetadataPolicy.NO_LOCATION:
        return _exif_without_location(exif)
    return exif


def _exif_without_location(exif_bytes: bytes) -> bytes | None:
    """Return the EXIF block without location data, or None when it cannot be parsed."""
    exif = Image.Exif()
    try:
        exif.load(exif_bytes)
        for tag in _LOCATION_TAGS:
            exif.pop(tag, None)
        # Some cameras write place names into their private maker note.
        exif.get_ifd(_EXIF_IFD_TAG).pop(_MAKER_NOTE_TAG, None)
        return exif.tobytes()
    except _EXIF_ERRORS:
        logger.warning("Dropping EXIF whose location data cannot be removed", exc_info=True)
        return None


def _exif_bytes_with_normal_orientation(img: Image.Image) -> bytes | None:
    """Return EXIF bytes with Orientation forced to 1, or None if absent."""
    try:
        exif = img.getexif()
    except _EXIF_ERRORS:
        logger.warning("Ignoring unreadable EXIF block", exc_info=True)
        return None

    if not exif:
        # Fall back to raw bytes from info if present.
        raw = img.info.get("exif")
        return raw if isinstance(raw, bytes) else None

    exif[_ORIENTATION_TAG] = 1
    try:
        return exif.tobytes()
    except _EXIF_ERRORS:
        logger.warning("Re-encoding EXIF failed; keeping raw bytes", exc_info=True)
        raw = img.info.get("exif")
        return raw if isinstance(raw, bytes) else None
