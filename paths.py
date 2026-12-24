"""Where the app keeps its files.

Installed app: %LOCALAPPDATA%\\4M Store, so a reinstall or an update never
touches the shop's data. Run from source: the project folder, as before.
Set M4_DATA_DIR to use another folder (the tests do).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "4M Store"
FROZEN = bool(getattr(sys, "frozen", False))
SOURCE_DIR = Path(__file__).resolve().parent


def resource(*parts: str) -> str:
    """A file shipped with the app (fonts, icons)."""
    base = Path(getattr(sys, "_MEIPASS", SOURCE_DIR))
    return str(base.joinpath(*parts))


def data_dir() -> Path:
    override = os.environ.get("M4_DATA_DIR")
    if override:
        path = Path(override)
    elif FROZEN:
        path = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / APP_NAME
    else:
        path = SOURCE_DIR
    path.mkdir(parents=True, exist_ok=True)
    return path


def _sub(name: str) -> Path:
    path = data_dir() / name
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_path() -> Path:
    return data_dir() / "inventory.db"


def images_dir() -> Path:
    return _sub("product_images")


def invoices_dir() -> Path:
    return _sub("invoices")


def backups_dir() -> Path:
    return _sub("backups")


def log_path() -> Path:
    return data_dir() / "app.log"
