"""Product photos and PDF invoices."""

from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

import image_utils as iu
from invoice import generate_invoice


def test_photo_is_copied_and_made_smaller(db, photo):
    name = iu.save_product_image(photo)
    assert "/" not in name and "\\" not in name
    Path(photo).unlink()  # the original can be deleted
    with Image.open(iu.image_file(name)) as img:
        assert img.size == (1000, 750)
    iu.delete_product_image(name)
    assert iu.image_file(name) is None


def test_phone_photo_is_turned_the_right_way(db, tmp_path):
    img, exif = Image.new("RGB", (400, 200)), Image.Exif()
    exif[0x0112] = 6  # taken in portrait
    img.save(tmp_path / "phone.jpg", exif=exif)
    with Image.open(iu.image_file(iu.save_product_image(str(tmp_path / "phone.jpg")))) as saved:
        assert saved.size == (200, 400)


@pytest.mark.parametrize("name", ["fake.jpg", "notes.txt", "missing.png"])
def test_a_file_that_is_not_a_photo_is_refused(db, tmp_path, name):
    if name != "missing.png":
        (tmp_path / name).write_text("hello")
    with pytest.raises(ValueError):
        iu.save_product_image(str(tmp_path / name))
    assert iu.load_thumbnail(tmp_path / name, (100, 100)) is None


def text_of(path):
    return "\n".join(p.extract_text() for p in PdfReader(path).pages)


def item(name, price=500.0, quantity=1):
    return dict(name=name, size="M", unit_price=price, quantity=quantity, line_total=price * quantity)


def test_invoice_has_the_sale_details(db):
    path = generate_invoice(12, [item("Hoodie", 1250, 2), item("سويت شيرت نص سسته")], 3000)
    text = text_of(path)
    assert Path(path).name.startswith("invoice_000012")
    for part in ("INV-000012", "Hoodie", "2,500.00", "3,000.00", "EGP"):
        assert part in text
    assert "$" not in text


def test_long_invoice_continues_on_a_new_page(db):
    path = generate_invoice(1, [item(f"Product {i} " + "long name " * 12) for i in range(80)], 40000)
    assert len(PdfReader(path).pages) > 1
    text = text_of(path)
    assert "Product 0" in text and "Product 79" in text and "40,000.00" in text
