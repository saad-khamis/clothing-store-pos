"""Product photos: copied into the data folder, so the original can be moved or deleted."""

from __future__ import annotations

import os
import uuid
from functools import lru_cache
from pathlib import Path
from typing import Optional

from PIL import Image, ImageOps

import paths

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}
MAX_SIDE = 1000


def image_file(name: str) -> Optional[Path]:
    """Full path of a stored photo, or None if there is none."""
    if not name:
        return None
    path = paths.images_dir() / name
    return path if path.is_file() else None


def save_product_image(source_path: str) -> str:
    """Store a copy of the photo under a new unique name and return that name.
    Large photos are made smaller, so the product list stays fast."""
    if not source_path or not os.path.isfile(source_path):
        raise ValueError("The photo was not found.")
    if Path(source_path).suffix.lower() not in ALLOWED_EXT:
        raise ValueError("This file type is not supported. Use JPG, PNG or WEBP.")
    try:
        with Image.open(source_path) as raw:
            img = ImageOps.exif_transpose(raw)  # phone photos carry their rotation separately
            keep_alpha = "A" in img.getbands() or "transparency" in img.info
            img = img.convert("RGBA" if keep_alpha else "RGB")
    except Exception as exc:
        raise ValueError("This file is not a valid photo.") from exc
    img.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    name = uuid.uuid4().hex + (".png" if keep_alpha else ".jpg")
    img.save(paths.images_dir() / name, **({} if keep_alpha else {"quality": 88}))
    return name


def delete_product_image(name: str) -> None:
    path = image_file(name)
    if path:
        try:
            path.unlink()
        except OSError:
            pass


@lru_cache(maxsize=400)
def _thumbnail(path: str, _modified: float, size: tuple[int, int]) -> Optional[Image.Image]:
    try:
        with Image.open(path) as raw:
            img = ImageOps.exif_transpose(raw).convert("RGBA")
        img.thumbnail(size, Image.Resampling.LANCZOS)
        return img
    except Exception:
        return None


def load_thumbnail(path: str | Path | None, size: tuple[int, int]) -> Optional[Image.Image]:
    """A small version of a photo, or None if the file is missing or damaged."""
    if not path or not os.path.isfile(path):
        return None
    return _thumbnail(str(path), os.path.getmtime(path), size)
