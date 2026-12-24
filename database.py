"""SQLite database layer for the offline POS.

Every write is one transaction: it is saved completely or not at all.
Connections use WAL journaling and synchronous=FULL, so a finished sale
survives a crash or a power cut.
"""

from __future__ import annotations

import math
import shutil
import sqlite3
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from typing import Iterable, Iterator, Optional

import paths

SCHEMA_VERSION = 1
BACKUPS_TO_KEEP = 14
MAX_PRICE = 1_000_000
MAX_QUANTITY = 100_000

# What the database must look like. check_database() compares against this.
EXPECTED_COLUMNS = {
    "products": ["id", "name", "description", "category", "fabric", "size",
                 "price", "quantity", "image_path", "created_at"],
    "sales": ["id", "total", "item_count", "invoice_path", "created_at"],
    "sale_items": ["id", "sale_id", "product_id", "name", "size",
                   "unit_price", "quantity", "line_total"],
}
PRODUCT_FIELDS = {"name", "description", "category", "fabric", "size", "price", "quantity", "image_path"}


class SaleError(ValueError):
    """The sale cannot be completed. Nothing was saved."""


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(paths.db_path(), timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")
    return conn


@contextmanager
def get_conn(write: bool = False) -> Iterator[sqlite3.Connection]:
    """Open a connection. With write=True, take the write lock before reading,
    so stock that was checked cannot change before it is updated."""
    conn = _connect()
    try:
        if write:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create the tables if they don't exist, and bring older databases up to date."""
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS products (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                name        TEXT    NOT NULL,
                description TEXT    DEFAULT '',
                category    TEXT    NOT NULL,
                fabric      TEXT    DEFAULT '',
                size        TEXT    NOT NULL,
                price       REAL    NOT NULL CHECK (price >= 0),
                quantity    INTEGER NOT NULL CHECK (quantity >= 0),
                image_path  TEXT    DEFAULT '',
                created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS sales (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                total         REAL    NOT NULL,
                item_count    INTEGER NOT NULL,
                invoice_path  TEXT    DEFAULT '',
                created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS sale_items (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                sale_id     INTEGER NOT NULL,
                product_id  INTEGER,
                name        TEXT    NOT NULL,
                size        TEXT    NOT NULL,
                unit_price  REAL    NOT NULL,
                quantity    INTEGER NOT NULL,
                line_total  REAL    NOT NULL,
                FOREIGN KEY (sale_id)    REFERENCES sales(id)    ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_sale_items_sale ON sale_items(sale_id);
            CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
            CREATE INDEX IF NOT EXISTS idx_sales_created ON sales(created_at);
            """
        )
    _migrate()


def _file_name(path: str) -> str:
    """Last part of a Windows or Linux path."""
    return (path or "").replace("\\", "/").rsplit("/", 1)[-1]


def _migrate() -> None:
    """Version 1: older versions stored full paths to photos and invoices, which
    broke when the folder moved. Keep only the file name."""
    with get_conn(write=True) as conn:
        if conn.execute("PRAGMA user_version").fetchone()[0] >= SCHEMA_VERSION:
            return
        for table, column in (("products", "image_path"), ("sales", "invoice_path")):
            for row in conn.execute(f"SELECT id, {column} AS p FROM {table}").fetchall():
                if row["p"] and row["p"] != _file_name(row["p"]):
                    conn.execute(f"UPDATE {table} SET {column} = ? WHERE id = ?",
                                 (_file_name(row["p"]), row["id"]))
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------

def _clean(fields: dict) -> dict:
    """Validate product fields. This is the last check before the database."""
    unknown = set(fields) - PRODUCT_FIELDS
    if unknown:
        raise ValueError(f"Unknown product field: {', '.join(sorted(unknown))}")
    out = dict(fields)
    for key in ("name", "category", "size"):
        if key in out:
            out[key] = str(out[key]).strip()
            if not out[key]:
                raise ValueError(f"{key.capitalize()} is required.")
    if "price" in out:
        price = float(out["price"])
        if not math.isfinite(price) or not 0 <= price <= MAX_PRICE:
            raise ValueError(f"Price must be between 0 and {MAX_PRICE:,}.")
        out["price"] = round(price, 2)
    if "quantity" in out:
        quantity = out["quantity"]
        if isinstance(quantity, bool) or int(quantity) != quantity or not 0 <= quantity <= MAX_QUANTITY:
            raise ValueError(f"Quantity must be a whole number between 0 and {MAX_QUANTITY:,}.")
        out["quantity"] = int(quantity)
    if "image_path" in out:
        out["image_path"] = _file_name(out["image_path"])
    return out


def add_product(*, name: str, description: str, category: str, fabric: str, size: str,
                price: float, quantity: int, image_path: str) -> int:
    f = _clean(dict(name=name, description=description, category=category, fabric=fabric,
                    size=size, price=price, quantity=quantity, image_path=image_path))
    with get_conn(write=True) as conn:
        cur = conn.execute(
            """
            INSERT INTO products (name, description, category, fabric, size, price, quantity, image_path)
            VALUES (:name, :description, :category, :fabric, :size, :price, :quantity, :image_path)
            """, f)
        return int(cur.lastrowid or 0)


def update_product(product_id: int, **fields) -> None:
    if not fields:
        return
    f = _clean(fields)
    cols = ", ".join(f"{k} = :{k}" for k in f)
    with get_conn(write=True) as conn:
        cur = conn.execute(f"UPDATE products SET {cols} WHERE id = :_id", {**f, "_id": product_id})
        if cur.rowcount == 0:
            raise ValueError("This product no longer exists.")


def delete_product(product_id: int) -> None:
    """Delete a product. Its past sales keep their own copy of the name and price."""
    with get_conn(write=True) as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))


def list_products(*, category: Optional[str] = None, search: Optional[str] = None,
                  in_stock_only: bool = False) -> list[sqlite3.Row]:
    sql = "SELECT * FROM products WHERE 1=1"
    params: list = []
    if category and category != "All":
        sql += " AND category = ?"
        params.append(category)
    if search:
        # % and _ are wildcards in LIKE. Escape them so they match as typed.
        text = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        sql += " AND (name LIKE ? ESCAPE '\\' OR description LIKE ? ESCAPE '\\')"
        params.extend([f"%{text}%"] * 2)
    if in_stock_only:
        sql += " AND quantity > 0"
    sql += " ORDER BY name COLLATE NOCASE, size, id"
    with get_conn() as conn:
        return conn.execute(sql, params).fetchall()


def get_product(product_id: int) -> Optional[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()


def find_same_product(name: str, category: str, size: str, exclude_id: int | None = None) -> Optional[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM products WHERE name = ? COLLATE NOCASE AND category = ? AND size = ? AND id != ?",
            (name.strip(), category, size, exclude_id or 0)).fetchone()


def list_categories() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute("SELECT DISTINCT category FROM products ORDER BY category COLLATE NOCASE").fetchall()
    return [r["category"] for r in rows if r["category"]]


def image_in_use(file_name: str) -> bool:
    with get_conn() as conn:
        return conn.execute("SELECT 1 FROM products WHERE image_path = ? LIMIT 1",
                            (file_name,)).fetchone() is not None


def stock_summary(low: int = 5) -> sqlite3.Row:
    with get_conn() as conn:
        return conn.execute(
            """SELECT COUNT(*) AS products, COALESCE(SUM(quantity), 0) AS pieces,
                      COALESCE(SUM(quantity > 0 AND quantity < ?), 0) AS low,
                      COALESCE(SUM(quantity = 0), 0) AS out_of_stock
               FROM products""", (low,)).fetchone()


# ---------------------------------------------------------------------------
# Sales
# ---------------------------------------------------------------------------

def record_sale(cart_items: Iterable[dict], invoice_path: str = "") -> int:
    """Save a sale and take its items out of stock, in one transaction.

    `cart_items` is an iterable of dicts with keys product_id, unit_price and
    quantity. Name, size and price are read from the database, so the sale
    always matches the product as it is now.
    """
    items = list(cart_items)
    if not items:
        raise SaleError("The cart is empty.")

    wanted: dict[int, int] = {}
    for it in items:
        q = it["quantity"]
        if isinstance(q, bool) or not isinstance(q, int) or q <= 0:
            raise SaleError("Every quantity must be a whole number above zero.")
        wanted[it["product_id"]] = wanted.get(it["product_id"], 0) + q

    with get_conn(write=True) as conn:
        lines = []
        for it in items:
            row = conn.execute("SELECT * FROM products WHERE id = ?", (it["product_id"],)).fetchone()
            if row is None:
                raise SaleError(f"{it.get('name', 'A product')} is no longer in the inventory.")
            if row["quantity"] < wanted[row["id"]]:
                raise SaleError(f"Only {row['quantity']} of {row['name']} left, and the cart has {wanted[row['id']]}.")
            if abs(row["price"] - it["unit_price"]) >= 0.005:
                raise SaleError(f"The price of {row['name']} changed to {row['price']:,.2f} EGP.")
            lines.append((row["id"], row["name"], row["size"], row["price"], it["quantity"],
                          round(row["price"] * it["quantity"], 2)))

        sale_id = int(conn.execute(
            "INSERT INTO sales (total, item_count, invoice_path) VALUES (?, ?, ?)",
            (round(sum(line[5] for line in lines), 2), sum(line[4] for line in lines), _file_name(invoice_path)),
        ).lastrowid or 0)
        conn.executemany(
            """INSERT INTO sale_items (sale_id, product_id, name, size, unit_price, quantity, line_total)
               VALUES (?, ?, ?, ?, ?, ?, ?)""", [(sale_id, *line) for line in lines])
        conn.executemany("UPDATE products SET quantity = quantity - ? WHERE id = ?",
                         [(line[4], line[0]) for line in lines])
        return sale_id


def update_sale_invoice_path(sale_id: int, invoice_path: str) -> None:
    with get_conn(write=True) as conn:
        conn.execute("UPDATE sales SET invoice_path = ? WHERE id = ?", (_file_name(invoice_path), sale_id))


# Sale times are stored in UTC and shown in the computer's local time.
PERIODS = {
    "Today": "date(created_at, 'localtime') = date('now', 'localtime')",
    "Last 7 days": "date(created_at, 'localtime') > date('now', 'localtime', '-7 days')",
    "This month": "strftime('%Y-%m', created_at, 'localtime') = strftime('%Y-%m', 'now', 'localtime')",
    "All time": "1=1",
}


def list_sales(period: str = "Today", limit: int = 500) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            f"""SELECT id, total, item_count, invoice_path, datetime(created_at, 'localtime') AS local_time
                FROM sales WHERE {PERIODS[period]} ORDER BY id DESC LIMIT ?""", (limit,)).fetchall()


def sales_summary(period: str = "Today") -> sqlite3.Row:
    with get_conn() as conn:
        return conn.execute(
            f"""SELECT COUNT(*) AS sales, COALESCE(SUM(item_count), 0) AS pieces,
                       COALESCE(SUM(total), 0) AS total FROM sales WHERE {PERIODS[period]}""").fetchone()


def get_sale(sale_id: int) -> tuple[Optional[sqlite3.Row], list[sqlite3.Row]]:
    with get_conn() as conn:
        sale = conn.execute(
            "SELECT *, datetime(created_at, 'localtime') AS local_time FROM sales WHERE id = ?", (sale_id,)).fetchone()
        items = conn.execute("SELECT * FROM sale_items WHERE sale_id = ? ORDER BY id", (sale_id,)).fetchall()
        return sale, items


# ---------------------------------------------------------------------------
# Safety: checks, backups and moving data from an older version
# ---------------------------------------------------------------------------

def check_database() -> list[str]:
    """Check the file, the tables, the columns and the rows. Returns the problems found."""
    problems: list[str] = []
    with get_conn() as conn:
        result = conn.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            problems.append(f"The database file is damaged: {result}")
        for table, expected in EXPECTED_COLUMNS.items():
            columns = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
            missing = [c for c in expected if c not in columns]
            if missing:
                problems.append(f"Table {table} is missing: {', '.join(missing) if columns else 'the whole table'}")
        if problems:
            return problems
        if conn.execute("PRAGMA foreign_key_check").fetchall():
            problems.append("Some sale items point to a sale or product that does not exist.")
        for label, sql in {
            "products with an invalid price or quantity":
                "SELECT COUNT(*) FROM products WHERE typeof(price) NOT IN ('real', 'integer') OR price < 0 "
                "OR price > 9e15 OR typeof(quantity) != 'integer' OR quantity < 0",
            "sale lines whose total is not price x quantity":
                "SELECT COUNT(*) FROM sale_items WHERE abs(line_total - unit_price * quantity) > 0.011 OR quantity <= 0",
            "sales whose total does not match their lines":
                "SELECT COUNT(*) FROM sales s WHERE abs(s.total - (SELECT COALESCE(SUM(line_total), 0) "
                "FROM sale_items WHERE sale_id = s.id)) > 0.011 "
                "OR s.item_count != (SELECT COALESCE(SUM(quantity), 0) FROM sale_items WHERE sale_id = s.id)",
        }.items():
            count = conn.execute(sql).fetchone()[0]
            if count:
                problems.append(f"{count} {label}")
    return problems


def _copy_db(source: Path, target: Path) -> None:
    src, dst = sqlite3.connect(source), sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def backup_today() -> Optional[Path]:
    """Keep one copy of the database per day, for the last 14 days of use."""
    target = paths.backups_dir() / f"inventory_{date.today():%Y-%m-%d}.db"
    if target.exists() or not paths.db_path().exists():
        return None
    partial = target.with_suffix(".partial")
    partial.unlink(missing_ok=True)
    _copy_db(paths.db_path(), partial)
    partial.replace(target)
    for old in sorted(paths.backups_dir().glob("inventory_*.db"))[:-BACKUPS_TO_KEEP]:
        old.unlink(missing_ok=True)
    return target


def is_empty() -> bool:
    with get_conn() as conn:
        return not conn.execute(
            "SELECT EXISTS(SELECT 1 FROM products) OR EXISTS(SELECT 1 FROM sales)").fetchone()[0]


def import_old_data(folder: str) -> dict:
    """Copy products, sales, photos and invoices from the folder of an older version.
    The old folder is only read. Works only while this database is still empty."""
    source = Path(folder)
    old_db = source / "inventory.db"
    if not old_db.is_file():
        raise ValueError("This folder has no inventory.db file. Choose the folder that has main.py in it.")
    if old_db.resolve() == paths.db_path().resolve():
        raise ValueError("This is the folder the app is already using.")
    if not is_empty():
        raise ValueError("The app already has data, so nothing was imported.")
    check = sqlite3.connect(old_db)
    try:
        for table, expected in EXPECTED_COLUMNS.items():
            columns = [r[1] for r in check.execute(f"PRAGMA table_info({table})")]
            if any(c not in columns for c in expected):
                raise ValueError("This inventory.db is not from the 4M app.")
    except sqlite3.DatabaseError as exc:
        raise ValueError("This inventory.db cannot be read.") from exc
    finally:
        check.close()

    for name, target in (("product_images", paths.images_dir()), ("invoices", paths.invoices_dir())):
        if (source / name).is_dir():
            shutil.copytree(source / name, target, dirs_exist_ok=True)
    _copy_db(old_db, paths.db_path())
    init_db()
    with get_conn() as conn:
        return {"products": conn.execute("SELECT COUNT(*) FROM products").fetchone()[0],
                "sales": conn.execute("SELECT COUNT(*) FROM sales").fetchone()[0]}
