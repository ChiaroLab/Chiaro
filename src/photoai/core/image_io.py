"""Load and save images as float32 RGB with EXIF handling."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageOps

_JPEG_SUFFIXES = {".jpg", ".jpeg"}
_PNG_SUFFIXES = {".png"}
_TIFF_SUFFIXES = {".tif", ".tiff"}
_SUPPORTED_SUFFIXES = _JPEG_SUFFIXES | _PNG_SUFFIXES | _TIFF_SUFFIXES

_ORIENTATION_TAG = 0x0112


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


def save(
    path: Path,
    image: ImageData | npt.NDArray[np.floating],
    *,
    quality: int = 95,
) -> None:
    """Save float32 RGB to JPEG/PNG/TIFF; preserve EXIF/ICC when available."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in _SUPPORTED_SUFFIXES:
        supported = ", ".join(sorted(_SUPPORTED_SUFFIXES))
        msg = f"Unsupported image format '{suffix}'. Supported: {supported}"
        raise ValueError(msg)

    if isinstance(image, ImageData):
        pixels = image.pixels
        exif = image.exif
        icc_profile = image.icc_profile
    else:
        pixels = image
        exif = None
        icc_profile = None

    if pixels.ndim != 3 or pixels.shape[2] != 3:
        msg = f"Expected HxWx3 RGB array, got shape {pixels.shape}"
        raise ValueError(msg)

    uint8 = np.clip(np.asarray(pixels) * 255.0, 0, 255).astype(np.uint8)
    pil_img = Image.fromarray(uint8, mode="RGB")

    save_kwargs: dict[str, object] = {}
    if icc_profile is not None:
        save_kwargs["icc_profile"] = icc_profile
    if exif is not None:
        save_kwargs["exif"] = exif

    if suffix in _JPEG_SUFFIXES:
        q = max(1, min(100, int(quality)))
        save_kwargs["quality"] = q
        pil_img.save(path, format="JPEG", **save_kwargs)
    elif suffix in _PNG_SUFFIXES:
        pil_img.save(path, format="PNG", **save_kwargs)
    else:
        pil_img.save(path, format="TIFF", **save_kwargs)


def _exif_bytes_with_normal_orientation(img: Image.Image) -> bytes | None:
    """Return EXIF bytes with Orientation forced to 1, or None if absent."""
    try:
        exif = img.getexif()
    except Exception:  # noqa: BLE001 — Pillow may raise for malformed EXIF
        return None

    if not exif:
        # Fall back to raw bytes from info if present.
        raw = img.info.get("exif")
        return raw if isinstance(raw, bytes) else None

    exif[_ORIENTATION_TAG] = 1
    try:
        return exif.tobytes()
    except Exception:  # noqa: BLE001
        raw = img.info.get("exif")
        return raw if isinstance(raw, bytes) else None
