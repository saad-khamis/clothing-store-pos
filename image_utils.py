"""Helpers for storing product images locally on disk."""

from __future__ import annotations

import os
import shutil
import uuid
from typing import Optional

from PIL import Image

IMAGE_DIR_NAME = "product_images"
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}


def images_dir() -> str:
    base = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, IMAGE_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def save_product_image(source_path: str) -> str:
    """Copy a user-selected image into ./product_images/ and return the new path.

    The image is renamed to a unique filename so collisions are impossible.
    Returns an absolute path to the stored copy.
    """
    if not source_path or not os.path.isfile(source_path):
        raise FileNotFoundError(f"Image not found: {source_path}")

    ext = os.path.splitext(source_path)[1].lower()
    if ext not in ALLOWED_EXT:
        raise ValueError(f"Unsupported image type: {ext}")

    unique = f"{uuid.uuid4().hex}{ext}"
    target = os.path.join(images_dir(), unique)
    shutil.copy2(source_path, target)
    return target


def load_thumbnail(path: str, size: tuple[int, int]) -> Optional[Image.Image]:
    """Open an image and return a thumbnail. Returns None if the file is missing."""
    if not path or not os.path.isfile(path):
        return None
    try:
        img = Image.open(path)
        img.thumbnail(size, Image.Resampling.LANCZOS)
        return img
    except Exception:
        return None
