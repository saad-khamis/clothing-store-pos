"""Takes the README screenshots with demo data:  python tools/screenshots.py docs"""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["M4_DATA_DIR"] = tempfile.mkdtemp()

import customtkinter as ctk
from PIL import ImageGrab

import database as db
from image_utils import save_product_image
from invoice import generate_invoice
from main import App
from ui.add_product_dialog import AddProductDialog

PRODUCTS = [
    ("تيشيرت ابيض", "T-Shirt", "Cotton", "L", 400, 20, "tee"),
    ("سويت شيرت", "Sweater", "Cotton", "M", 500, 15, "black"),
    ("سويت شيرت بني", "Sweater", "Cotton", "L", 650, 5, "brown"),
    ("سويت شيرت نص سسته", "Sweater", "Blend", "XL", 800, 9, "zip"),
    ("تيشيرت ابيض", "T-Shirt", "Cotton", "XL", 400, 1, "tee"),
    ("سويت شيرت بني", "Sweater", "Cotton", "M", 650, 12, "brown"),
]
SALES = [[(0, 2)], [(3, 1), (1, 1)], [(2, 1), (0, 1)], [(4, 1)]]


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    db.init_db()
    ids = [db.add_product(name=n, description="", category=c, fabric=f, size=s, price=p, quantity=q,
                          image_path=save_product_image(str(ROOT / "docs" / "demo" / f"{photo}.jpg")))
           for n, c, f, s, p, q, photo in PRODUCTS]
    for sale in SALES:
        sale_id = db.record_sale([dict(product_id=ids[i], unit_price=float(PRODUCTS[i][4]), quantity=q) for i, q in sale])
        row, lines = db.get_sale(sale_id)
        db.update_sale_invoice_path(sale_id, generate_invoice(sale_id, [dict(x) for x in lines], row["total"], row["local_time"]))

    ctk.set_appearance_mode("light")
    app = App()
    app.geometry("1280x740+30+20")
    app.attributes("-topmost", True)

    def snap(name: str) -> None:
        for _ in range(15):
            app.update()
            app.after(40)
        x, y = app.winfo_rootx(), app.winfo_rooty()
        frame, title = x - app.winfo_x(), y - app.winfo_y()
        box = (x, y - (title - frame if title > frame else 0), x + app.winfo_width(), y + app.winfo_height())
        ImageGrab.grab(box).save(out / f"{name}.png")
        print(name, box)

    for pid in (ids[3], ids[1], ids[1]):
        app.sales_screen._add_to_cart(pid)
    snap("sales")
    app.show("inventory")
    snap("inventory")
    dialog = AddProductDialog(app, lambda: None, dict(db.get_product(ids[1])))
    dialog.attributes("-topmost", True)
    snap("edit-product")
    dialog.destroy()
    app.show("history")
    app.history_screen.tree.selection_set("3")
    snap("history")
    app.destroy()


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "docs"))
