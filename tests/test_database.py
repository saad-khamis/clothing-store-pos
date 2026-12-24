"""Tables, columns, rows, constraints and sales."""

import sqlite3
import threading
from datetime import date, timedelta

import pytest

import paths


def line(pid, price=500.0, quantity=1):
    return dict(product_id=pid, unit_price=price, quantity=quantity)


def raw(sql, params=()):
    conn = sqlite3.connect(paths.db_path())
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        rows = conn.execute(sql, params).fetchall()
        conn.commit()
        return rows
    finally:
        conn.close()


# ------------------------------------------------------------------ schema

COLUMNS = {
    "products": {"id": "INTEGER", "name": "TEXT", "description": "TEXT", "category": "TEXT", "fabric": "TEXT",
                 "size": "TEXT", "price": "REAL", "quantity": "INTEGER", "image_path": "TEXT", "created_at": "TEXT"},
    "sales": {"id": "INTEGER", "total": "REAL", "item_count": "INTEGER", "invoice_path": "TEXT", "created_at": "TEXT"},
    "sale_items": {"id": "INTEGER", "sale_id": "INTEGER", "product_id": "INTEGER", "name": "TEXT", "size": "TEXT",
                   "unit_price": "REAL", "quantity": "INTEGER", "line_total": "REAL"},
}


@pytest.mark.parametrize("table", COLUMNS)
def test_table_has_the_right_columns_and_types(db, table):
    assert {r[1]: r[2] for r in raw(f"PRAGMA table_info({table})")} == COLUMNS[table]


@pytest.mark.parametrize("table,required", [
    ("products", {"name", "category", "size", "price", "quantity", "created_at"}),
    ("sales", {"total", "item_count", "created_at"}),
    ("sale_items", {"sale_id", "name", "size", "unit_price", "quantity", "line_total"}),
])
def test_required_columns_are_not_null(db, table, required):
    assert {r[1] for r in raw(f"PRAGMA table_info({table})") if r[3]} == required


def test_foreign_keys_and_indexes(db):
    assert {(r[2], r[3], r[6]) for r in raw("PRAGMA foreign_key_list(sale_items)")} == {
        ("sales", "sale_id", "CASCADE"), ("products", "product_id", "SET NULL")}
    names = {r[0] for r in raw("SELECT name FROM sqlite_master WHERE type = 'index'")}
    assert {"idx_sale_items_sale", "idx_products_category", "idx_sales_created"} <= names


def test_starting_twice_keeps_the_data(db, add):
    add()
    db.init_db()
    assert len(db.list_products()) == 1


@pytest.mark.parametrize("column,value", [("price", -1), ("quantity", -1)])
def test_the_database_itself_refuses_negative_values(db, add, column, value):
    add()
    with pytest.raises(sqlite3.IntegrityError):
        raw(f"UPDATE products SET {column} = ?", (value,))


# ---------------------------------------------------------------- products

def test_every_product_column_is_saved_and_read_back(db, add):
    pid = add("تيشيرت ابيض", 399.99, 7, description="قطن مصري", category="T-Shirt", fabric="Linen", size="XL",
              image_path="a.jpg")
    row = dict(db.get_product(pid))
    assert row.pop("created_at")
    assert row == dict(id=pid, name="تيشيرت ابيض", description="قطن مصري", category="T-Shirt", fabric="Linen",
                       size="XL", price=399.99, quantity=7, image_path="a.jpg")


def test_update_changes_only_the_given_columns(db, add):
    pid = add()
    before = dict(db.get_product(pid))
    db.update_product(pid, price=650, quantity=3)
    assert dict(db.get_product(pid)) == {**before, "price": 650.0, "quantity": 3}


@pytest.mark.parametrize("bad", [
    dict(name="  "), dict(category=""), dict(size=""), dict(price=-1), dict(price=float("inf")),
    dict(price=float("nan")), dict(price=2_000_000), dict(quantity=-1), dict(quantity=1.5), dict(quantity=10**9),
])
def test_bad_product_values_are_refused(db, add, bad):
    with pytest.raises(ValueError):
        add(**bad)
    pid = add("Good")
    with pytest.raises(ValueError):
        db.update_product(pid, **bad)
    assert len(db.list_products()) == 1


def test_unknown_column_and_deleted_product_are_refused(db, add):
    pid = add()
    with pytest.raises(ValueError):
        db.update_product(pid, **{"price = 0; --": 1})
    db.delete_product(pid)
    with pytest.raises(ValueError):
        db.update_product(pid, price=5)


@pytest.mark.parametrize("text,found", [
    ("hood", ["50% Hoodie", "Hoodie"]), ("%", ["50% Hoodie"]), ("_", ["a_b"]), ("\\", []), ("سويت", ["سويت شيرت"]),
    ("zipper", ["Hoodie"]), ("'; DROP TABLE products; --", []),
])
def test_search_matches_what_was_typed(db, add, text, found):
    add("Hoodie", description="with zipper"); add("50% Hoodie"); add("a_b"); add("سويت شيرت")
    assert sorted(p["name"] for p in db.list_products(search=text)) == sorted(found)


def test_category_filter_and_summary(db, add):
    add("A", quantity=0); add("B", quantity=4); add("C", quantity=5, category="Pants")
    assert [p["name"] for p in db.list_products(category="Pants")] == ["C"]
    assert len(db.list_products(category="All")) == 3
    assert [p["name"] for p in db.list_products(in_stock_only=True)] == ["B", "C"]
    assert dict(db.stock_summary(5)) == dict(products=3, pieces=9, low=1, out_of_stock=1)
    assert db.list_categories() == ["Pants", "Sweater"]


def test_same_product_is_found_but_not_itself(db, add):
    pid = add("Hoodie")
    assert db.find_same_product(" hoodie ", "Sweater", "M")["id"] == pid
    assert db.find_same_product("Hoodie", "Sweater", "M", pid) is None
    assert db.find_same_product("Hoodie", "Sweater", "L") is None


# ------------------------------------------------------------------- sales

def test_sale_rows_and_stock(db, add):
    a, b = add("A", 100.10, 5), add("B", 33.33, 5, size="L")
    sid = db.record_sale([line(a, 100.10, 3), line(b, 33.33, 2)])
    sale, items = db.get_sale(sid)
    assert (sale["total"], sale["item_count"]) == (366.96, 5)
    assert [tuple(i)[1:] for i in items] == [
        (sid, a, "A", "M", 100.10, 3, 300.30), (sid, b, "B", "L", 33.33, 2, 66.66)]
    assert (db.get_product(a)["quantity"], db.get_product(b)["quantity"]) == (2, 3)
    assert db.check_database() == []


def test_failed_sale_saves_nothing(db, add):
    a, b = add("A", quantity=5), add("B", quantity=1)
    for cart in ([line(a), line(b, quantity=2)], [line(a), line(999)], [line(a, 499)], [line(a, quantity=0)],
                 [line(a, quantity=-3)], [line(a, quantity=1.5)], [line(a, quantity=3), line(a, quantity=3)], []):
        with pytest.raises(db.SaleError):
            db.record_sale(cart)
    assert [p["quantity"] for p in db.list_products()] == [5, 1]
    assert raw("SELECT COUNT(*) FROM sales") == raw("SELECT COUNT(*) FROM sale_items") == [(0,)]


def test_crash_in_the_middle_of_a_sale_saves_nothing(db, add):
    pid = add(quantity=5)
    raw("CREATE TRIGGER crash BEFORE UPDATE OF quantity ON products BEGIN SELECT RAISE(ABORT, 'crash'); END")
    with pytest.raises(sqlite3.Error):
        db.record_sale([line(pid)])
    raw("DROP TRIGGER crash")
    assert raw("SELECT COUNT(*) FROM sales") == raw("SELECT COUNT(*) FROM sale_items") == [(0,)]
    assert db.get_product(pid)["quantity"] == 5


def test_two_windows_cannot_sell_the_last_piece_twice(db, add):
    pid, results = add(quantity=1), []

    def sell():
        try:
            results.append(db.record_sale([line(pid)]))
        except db.SaleError:
            results.append(None)
    threads = [threading.Thread(target=sell) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len([r for r in results if r]) == 1 and len(results) == 8
    assert db.get_product(pid)["quantity"] == 0


def test_old_sales_survive_price_changes_and_deleting_the_product(db, add):
    pid = add("Hoodie", 500)
    sid = db.record_sale([line(pid)])
    db.update_product(pid, price=900, name="New name")
    db.delete_product(pid)
    sale, items = db.get_sale(sid)
    assert (sale["total"], items[0]["name"], items[0]["unit_price"], items[0]["product_id"]) == (500, "Hoodie", 500, None)
    assert db.check_database() == []


def test_periods(db, add):
    pid, today = add(price=100, quantity=50), date.today()
    for days in (0, 0, 3, 8, 400):
        sid = db.record_sale([line(pid, 100)])
        raw("UPDATE sales SET created_at = datetime(?, 'utc') WHERE id = ?", (f"{today - timedelta(days=days)} 12:00:00", sid))
    count = {p: db.sales_summary(p)["sales"] for p in db.PERIODS}
    assert (count["Today"], count["Last 7 days"], count["All time"]) == (2, 3, 5)
    assert count["This month"] == sum((today - timedelta(days=d)).strftime("%Y%m") == today.strftime("%Y%m") for d in (0, 0, 3, 8, 400))
    assert all(len(db.list_sales(p)) == n for p, n in count.items())
    assert db.sales_summary("Today")["total"] == 200


# ------------------------------------------------------- checks and backups

def test_check_database_finds_problems(db, add):
    sid = db.record_sale([line(add())])
    raw("UPDATE sales SET total = 1 WHERE id = ?", (sid,))
    assert any("total" in p for p in db.check_database())
    raw("ALTER TABLE products DROP COLUMN fabric")
    assert any("fabric" in p for p in db.check_database())


def test_daily_backup_is_complete_and_old_ones_are_removed(db, add):
    add("Saved")
    for i in range(20):
        (paths.backups_dir() / f"inventory_2020-01-{i + 1:02d}.db").write_bytes(b"old")
    target = db.backup_today()
    assert db.backup_today() is None
    assert len(list(paths.backups_dir().glob("*.db"))) == db.BACKUPS_TO_KEEP and target.exists()
    copy = sqlite3.connect(target)
    assert copy.execute("SELECT name FROM products").fetchall() == [("Saved",)]
    copy.close()


# ---------------------------------------------------- data of older versions

@pytest.fixture
def old_folder(tmp_path):
    """A folder as version 1 left it: full Windows paths for photos and invoices."""
    folder = tmp_path / "old app"
    (folder / "product_images").mkdir(parents=True)
    (folder / "invoices").mkdir()
    (folder / "product_images" / "p1.png").write_bytes(b"photo")
    (folder / "invoices" / "INV-000001.pdf").write_bytes(b"pdf")
    conn = sqlite3.connect(folder / "inventory.db")
    conn.executescript(r"""
        CREATE TABLE products (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, description TEXT DEFAULT '',
            category TEXT NOT NULL, fabric TEXT DEFAULT '', size TEXT NOT NULL, price REAL NOT NULL CHECK (price >= 0),
            quantity INTEGER NOT NULL CHECK (quantity >= 0), image_path TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT (datetime('now')));
        CREATE TABLE sales (id INTEGER PRIMARY KEY AUTOINCREMENT, total REAL NOT NULL, item_count INTEGER NOT NULL,
            invoice_path TEXT DEFAULT '', created_at TEXT NOT NULL DEFAULT (datetime('now')));
        CREATE TABLE sale_items (id INTEGER PRIMARY KEY AUTOINCREMENT, sale_id INTEGER NOT NULL, product_id INTEGER,
            name TEXT NOT NULL, size TEXT NOT NULL, unit_price REAL NOT NULL, quantity INTEGER NOT NULL,
            line_total REAL NOT NULL, FOREIGN KEY (sale_id) REFERENCES sales(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL);
        INSERT INTO products (name, category, size, price, quantity, image_path)
            VALUES ('سويت شيرت', 'Sweater', 'M', 500, 14, 'C:\Users\PC\pos\product_images\p1.png');
        INSERT INTO sales (total, item_count, invoice_path) VALUES (500, 1, 'C:\Users\PC\pos\invoices\INV-000001.pdf');
        INSERT INTO sale_items (sale_id, product_id, name, size, unit_price, quantity, line_total)
            VALUES (1, 1, 'سويت شيرت', 'M', 500, 1, 500);
    """)
    conn.close()
    return folder


def test_old_data_is_imported_completely(db, old_folder):
    before = (old_folder / "inventory.db").read_bytes()
    assert db.import_old_data(str(old_folder)) == {"products": 1, "sales": 1}
    product, (sale, items) = db.list_products()[0], db.get_sale(1)
    assert (product["name"], product["quantity"], product["image_path"]) == ("سويت شيرت", 14, "p1.png")
    assert (sale["invoice_path"], items[0]["line_total"]) == ("INV-000001.pdf", 500)
    assert (paths.images_dir() / "p1.png").read_bytes() == b"photo"
    assert (paths.invoices_dir() / "INV-000001.pdf").read_bytes() == b"pdf"
    assert db.check_database() == []
    assert (old_folder / "inventory.db").read_bytes() == before


def test_import_never_replaces_existing_data(db, add, old_folder):
    add("Mine")
    with pytest.raises(ValueError):
        db.import_old_data(str(old_folder))
    assert [p["name"] for p in db.list_products()] == ["Mine"]


@pytest.mark.parametrize("content", [None, b"not a database at all, just text", b""])
def test_import_refuses_a_wrong_folder(db, tmp_path, content):
    folder = tmp_path / "wrong"
    folder.mkdir()
    if content is not None:
        (folder / "inventory.db").write_bytes(content)
    with pytest.raises(ValueError):
        db.import_old_data(str(folder))
    assert db.is_empty()
