"""Load and save images as float32 RGB with EXIF handling."""

import struct
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageOps

from photoai.log import get_logger

logger = get_logger(__name__)

_JPEG_SUFFIXES = {".jpg", ".jpeg"}
_PNG_SUFFIXES = {".png"}
_TIFF_SUFFIXES = {".tif", ".tiff"}
_SUPPORTED_SUFFIXES = _JPEG_SUFFIXES | _PNG_SUFFIXES | _TIFF_SUFFIXES

_ORIENTATION_TAG = 0x0112
_EXIF_ERRORS = (OSError, SyntaxError, TypeError, ValueError, struct.error)
_UINT8_MAX = 255.0


@dataclass(frozen=True)
class ImageData:
    """Decoded image plus metadata retained for export."""

    pixels: npt.NDArray[np.float32]  # (H, W, 3), RGB, [0, 1]
    exif: bytes | None = None
    icc_profile: bytes | None = None


def load(path: Path) -> ImageData:
    """Load JPEG/PNG/TIFF to float32 RGB, honoring EXIF orientation."""
    path = Path(path)
    with Image.open(path) as img:
        icc_profile = img.info.get("icc_profile")
        if isinstance(icc_profile, bytes):
            icc: bytes | None = icc_profile
        else:
            icc = None

        oriented = ImageOps.exif_transpose(img)
        # exif_transpose may return None in older Pillow; treat as no-op.
        if oriented is None:
            oriented = img

        exif_bytes = _exif_bytes_with_normal_orientation(oriented)

        rgb = oriented.convert("RGB")
        arr = np.asarray(rgb, dtype=np.float32) / 255.0
        pixels = np.clip(arr, 0.0, 1.0).astype(np.float32, copy=False)

    return ImageData(pixels=pixels, exif=exif_bytes, icc_profile=icc)


def to_uint8(pixels: npt.NDArray[np.floating]) -> npt.NDArray[np.uint8]:
    """Convert float RGB in [0, 1] to a C-contiguous uint8 array."""
    return np.ascontiguousarray(np.clip(np.asarray(pixels) * _UINT8_MAX, 0, _UINT8_MAX).astype(np.uint8))


def save(
    path: Path,
    image: ImageData | npt.NDArray[np.floating],
    *,
    quality: int = 95,
) -> None:
    """Save float32 RGB to JPEG/PNG/TIFF; preserve EXIF/ICC when available.

    An existing file at ``path`` is replaced only once the new one is complete.
    """
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in _SUPPORTED_SUFFIXES:
        supported = ", ".join(sorted(_SUPPORTED_SUFFIXES))
        msg = f"Unsupported image format '{suffix}'. Supported: {supported}"
        raise ValueError(msg)

    pixels, exif, icc_profile = _unpack(image)

    if pixels.ndim != 3 or pixels.shape[2] != 3:
        msg = f"Expected HxWx3 RGB array, got shape {pixels.shape}"
        raise ValueError(msg)

    pil_img = Image.fromarray(to_uint8(pixels), mode="RGB")

    # Same folder, so the final replace stays on one filesystem and is atomic.
    temp_path = path.with_name(f".{uuid4().hex}{suffix}")
    try:
        _write(pil_img, temp_path, exif=exif, icc_profile=icc_profile, quality=quality)
        temp_path.replace(path)
    finally:
        temp_path.unlink(missing_ok=True)


def _unpack(
    image: ImageData | npt.NDArray[np.floating],
) -> tuple[npt.NDArray[np.floating], bytes | None, bytes | None]:
    """Return ``(pixels, exif, icc_profile)``; a bare array carries no metadata."""
    if isinstance(image, ImageData):
        return image.pixels, image.exif, image.icc_profile
    return image, None, None


def _write(
    pil_img: Image.Image,
    path: Path,
    *,
    exif: bytes | None,
    icc_profile: bytes | None,
    quality: int,
) -> None:
    save_kwargs: dict[str, object] = {}
    if icc_profile is not None:
        save_kwargs["icc_profile"] = icc_profile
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
