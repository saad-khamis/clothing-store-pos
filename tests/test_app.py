"""The real window, used the way a cashier uses it. Message boxes are answered by the test."""

from types import SimpleNamespace

import pytest

import paths


@pytest.fixture
def boxes(monkeypatch):
    from tkinter import messagebox
    seen = SimpleNamespace(answer=True, messages=[])

    def ask(title, message="", **_):
        seen.messages.append((title, message))
        return seen.answer
    for name in ("askyesno", "showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(messagebox, name, ask)
    return seen


@pytest.fixture
def make_app(db, boxes):
    import customtkinter as ctk
    from main import App
    apps = []

    def _make():
        ctk.set_appearance_mode("light")
        app = App()
        app.errors = []
        app.report_callback_exception = lambda *e: app.errors.append(e[1])
        app.geometry("1300x760+0+0")
        app.update()
        apps.append(app)
        return app
    yield _make
    for app in apps:
        assert app.errors == []
        app.destroy()


def texts(widget):
    out = []
    for w in widget.winfo_children():
        try:
            out.append(w.cget("text"))
        except Exception:
            pass
        out += texts(w)
    return [x for x in out if x]


def dialog(app, kind):
    app.update()
    return next(w for w in app.winfo_children() if isinstance(w, kind))


def test_empty_shop_shows_how_to_start(make_app):
    app = make_app()
    assert "No products yet" in texts(app.sales_screen)
    assert app.sales_screen.checkout_btn.cget("state") == "disabled"
    for key in ("inventory", "history", "sales"):
        app.show(key)
        app.update()


def test_a_whole_sale(make_app, add, db):
    a, b = add("تيشيرت", 400, 3), add("Jeans", 900, 1)
    app = make_app()
    s = app.sales_screen
    for pid in (a, a, b):
        s._add_to_cart(pid)
    assert s.total_label.cget("text") == "1,700.00 EGP"
    s.checkout_btn.invoke()
    app.update()
    from ui.sales_screen import SaleDone
    done = dialog(app, SaleDone)
    assert "Invoice INV-000001" in texts(done)
    done.destroy()

    sale, items = db.get_sale(1)
    assert (sale["total"], [(i["name"], i["quantity"]) for i in items]) == (1700, [("تيشيرت", 2), ("Jeans", 1)])
    assert (paths.invoices_dir() / sale["invoice_path"]).is_file()
    assert (db.get_product(a)["quantity"], db.get_product(b)["quantity"]) == (1, 0)
    assert s.cart == {} and "Sold out" in sum((texts(c) for c in s.cards), [])

    app.show("history")
    app.update()
    assert app.history_screen.tiles.values["Total sales"].cget("text") == "1,700.00 EGP"
    assert "INV-000001" in texts(app.history_screen.panel)


def test_saying_no_does_not_sell(make_app, add, db, boxes):
    pid = add(quantity=2)
    app = make_app()
    app.sales_screen._add_to_cart(pid)
    boxes.answer = False
    app.sales_screen.checkout_btn.invoke()
    assert len(app.sales_screen.cart) == 1 and db.sales_summary("All time")["sales"] == 0


def test_cart_stops_at_the_stock(make_app, add, boxes):
    pid = add(quantity=2)
    s = make_app().sales_screen
    for _ in range(4):
        s._add_to_cart(pid)
    s._change_qty(pid, 1)
    assert s.cart[pid]["quantity"] == 2 and boxes.messages[-1][0] == "No more in stock"
    s._change_qty(pid, -1)
    s._change_qty(pid, -1)
    assert s.cart == {}


def test_cart_follows_changes_in_the_inventory(make_app, add, db, boxes):
    a, b = add("A", 100, 5), add("B", 100, 5)
    app = make_app()
    s = app.sales_screen
    for pid in (a, a, a, b):
        s._add_to_cart(pid)
    db.update_product(a, price=150, quantity=2)
    db.delete_product(b)
    app.show("sales")
    assert list(s.cart) == [a] and s._total() == 300
    assert boxes.messages[-1][0] == "Cart updated"


def test_price_changed_at_the_last_moment(make_app, add, db, boxes):
    pid = add("A", 100, 5)
    app = make_app()
    app.sales_screen._add_to_cart(pid)
    db.update_product(pid, price=200)
    app.sales_screen.checkout_btn.invoke()
    assert boxes.messages[-1][0] == "Sale not completed"
    assert db.sales_summary("All time")["sales"] == 0 and app.sales_screen._total() == 200


def test_sale_is_kept_when_the_invoice_fails(make_app, add, db, monkeypatch):
    pid = add(quantity=2)
    app = make_app()
    import ui.sales_screen as screen

    def fail(*_a, **_k):
        raise OSError("disk full")
    monkeypatch.setattr(screen, "generate_invoice", fail)
    app.sales_screen._add_to_cart(pid)
    app.sales_screen.checkout_btn.invoke()
    app.update()
    assert db.sales_summary("All time")["sales"] == 1 and db.get_product(pid)["quantity"] == 1
    opened = []
    monkeypatch.setattr("ui.theme.open_file", opened.append)
    app.show("history")
    app.history_screen._open_invoice()  # makes the missing PDF again
    assert opened and opened[0] and db.get_sale(1)[0]["invoice_path"].startswith("invoice_000001")


def test_search_and_category(make_app, add):
    add("Hoodie"); add("Jeans", category="Pants")
    app = make_app()
    s = app.sales_screen
    s.search.set("jea")
    s._new_search()
    assert [p["name"] for p in s.products] == ["Jeans"]
    s.cat_var.set("Sweater")
    s._new_search()
    assert "No product matches your search" in texts(s.grid_frame)
    s._clear_search()
    assert len(s.products) == 2


def test_no_card_is_cut_off_at_any_width(make_app, add):
    for i in range(9):
        add(f"P{i}")
    app = make_app()
    for width in (1060, 1180, 1300):
        app.geometry(f"{width}x700+0+0")
        for _ in range(5):
            app.update()
        s = app.sales_screen
        canvas = s.grid_frame._parent_canvas
        right = canvas.winfo_rootx() + canvas.winfo_width()
        assert all(c.winfo_rootx() + c.winfo_width() <= right + 1 for c in s.cards), width
        assert s.columns >= 2


def test_many_products_are_shown_in_pages(make_app, add):
    for i in range(60):
        add(f"P{i:03d}")
    s = make_app().sales_screen
    assert len(s.cards) == 48
    s._show_more()
    assert len(s.cards) == 60 and s.more_btn is None


def test_cards_are_reused_and_always_current(make_app, add, db):
    ids = [add(f"P{i}", quantity=5) for i in range(5)]
    app = make_app()
    s = app.sales_screen
    first = list(s.cards)
    s.search.set("P1")
    s._new_search()
    s._clear_search()
    assert s.cards == first
    db.update_product(ids[2], price=75, quantity=1)
    db.delete_product(ids[0])
    app.show("sales")
    assert [c for c in s.cards if c in first] == [first[1], first[3], first[4]]
    assert {"75.00 EGP", "1 left"} <= set(texts(s.cards[1]))
    assert len(s.built) == 4


def fill(d, name="Coat", quantity="4", price="1,250.50"):
    for entry, value in ((d.name_entry, name), (d.qty_entry, quantity), (d.price_entry, price)):
        entry.delete(0, "end")
        entry.insert(0, value)


def test_add_edit_and_delete_a_product(make_app, db, photo, monkeypatch):
    from image_utils import image_file
    from ui.add_product_dialog import AddProductDialog
    monkeypatch.setattr("tkinter.filedialog.askopenfilename", lambda **_: photo)
    app = make_app()
    inv = app.inventory_screen
    app.show("inventory")
    inv.add()
    d = dialog(app, AddProductDialog)
    fill(d)
    d._pick_image()
    d.save_btn.invoke()
    app.update()
    p = db.list_products()[0]
    assert (p["name"], p["quantity"], p["price"], p["category"], p["fabric"]) == ("Coat", 4, 1250.5, "T-Shirt", "Cotton")
    first = p["image_path"]
    assert image_file(first)

    inv.tree.selection_set(str(p["id"]))
    inv._edit_selected()
    d = dialog(app, AddProductDialog)
    assert d.price_entry.get() == "1250.50"
    fill(d, "Coat 2", "0", "0")
    d._clear_image()
    d.save_btn.invoke()
    app.update()
    p = db.list_products()[0]
    assert (p["name"], p["quantity"], p["price"], p["image_path"]) == ("Coat 2", 0, 0, "")
    assert image_file(first) is None  # the unused photo is cleaned up
    assert inv.tree.item(str(p["id"]), "tags") == ("zero",) or inv.tree.item(str(p["id"]), "tags")[0] == "zero"

    inv.tree.selection_set(str(p["id"]))
    inv._delete_selected()
    assert db.list_products() == []


@pytest.mark.parametrize("bad", [dict(name=" "), dict(quantity="-1"), dict(quantity="2.5"), dict(quantity=""),
                                 dict(price="abc"), dict(price="-5"), dict(price="inf"), dict(price="nan")])
def test_form_explains_wrong_values(make_app, db, bad):
    from ui.add_product_dialog import AddProductDialog
    app = make_app()
    app.inventory_screen.add()
    d = dialog(app, AddProductDialog)
    fill(d, **bad)
    d.save_btn.invoke()
    assert d.winfo_exists() and d.error.cget("text") and db.list_products() == []
    d.destroy()


def test_arabic_digits_and_unusual_values(make_app, db, add):
    from ui.add_product_dialog import AddProductDialog
    pid = add("Scarf", category="Winter", size="46", fabric="Cashmere")
    app = make_app()
    app.show("inventory")
    app.inventory_screen.tree.selection_set(str(pid))
    app.inventory_screen._edit_selected()
    d = dialog(app, AddProductDialog)
    fill(d, "Scarf", "١٢", "٣٥٠٫٥")
    d.save_btn.invoke()
    p = db.get_product(pid)
    assert (p["quantity"], p["price"], p["category"], p["size"], p["fabric"]) == (12, 350.5, "Winter", "46", "Cashmere")


def test_same_product_twice_asks_first(make_app, db, add, boxes):
    from ui.add_product_dialog import AddProductDialog
    add("Coat", category="T-Shirt")
    app = make_app()
    app.inventory_screen.add()
    d = dialog(app, AddProductDialog)
    fill(d)
    boxes.answer = False
    d.save_btn.invoke()
    assert len(db.list_products()) == 1 and boxes.messages[-1][0] == "Product already exists"
    d.destroy()


def test_inventory_sorting(make_app, add):
    for name, price in (("B", 100), ("A", 900), ("C", 20)):
        add(name, price)
    inv = make_app().inventory_screen
    inv.refresh()

    def order():
        return [inv.tree.set(i, "name") for i in inv.tree.get_children()]
    assert order() == ["A", "B", "C"]
    inv._sort("price")
    assert order() == ["C", "B", "A"]
    inv._sort("price")
    assert order() == ["A", "B", "C"]


def test_packaged_self_test(tmp_path, monkeypatch, boxes):
    monkeypatch.setenv("M4_DATA_DIR", str(tmp_path / "x"))
    monkeypatch.chdir(tmp_path)
    from self_test import run
    assert run() == 0, (tmp_path / "self-test.txt").read_text(encoding="utf-8")
