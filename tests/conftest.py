import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def db(tmp_path, monkeypatch):
    """The real database module on an empty, temporary data folder."""
    monkeypatch.setenv("M4_DATA_DIR", str(tmp_path / "data"))
    import database
    database.init_db()
    return database


@pytest.fixture
def add(db):
    def _add(name="Hoodie", price=500.0, quantity=10, **kw):
        fields = dict(description="", category="Sweater", fabric="Cotton", size="M", image_path="")
        return db.add_product(name=name, price=price, quantity=quantity, **{**fields, **kw})
    return _add


@pytest.fixture
def photo(tmp_path):
    from PIL import Image
    path = tmp_path / "photo.jpg"
    Image.new("RGB", (1600, 1200), "#884422").save(path)
    return str(path)
