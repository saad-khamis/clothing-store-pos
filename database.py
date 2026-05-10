"""SQLite database layer for the offline POS.

All write operations commit immediately so no data is lost on crash or
power failure. Connections use WAL journaling and synchronous=FULL for
durability.
"""

from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Iterable, Iterator, Optional

DB_FILENAME = "inventory.db"


def _db_path() -> str:
    base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, DB_FILENAME)


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")
    return conn


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = _connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create tables if they don't exist."""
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
            """
        )


# ---------------------------------------------------------------------------
# Product CRUD
# ---------------------------------------------------------------------------

def add_product(
    *,
    name: str,
    description: str,
    category: str,
    fabric: str,
    size: str,
    price: float,
    quantity: int,
    image_path: str,
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO products (name, description, category, fabric, size, price, quantity, image_path)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (name, description, category, fabric, size, price, quantity, image_path),
        )
        return int(cur.lastrowid or 0)


def update_product(product_id: int, **fields) -> None:
    if not fields:
        return
    cols = ", ".join(f"{k} = ?" for k in fields)
    values = list(fields.values()) + [product_id]
    with get_conn() as conn:
        conn.execute(f"UPDATE products SET {cols} WHERE id = ?", values)


def delete_product(product_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM products WHERE id = ?", (product_id,))


def list_products(
    *,
    category: Optional[str] = None,
    search: Optional[str] = None,
    in_stock_only: bool = False,
) -> list[sqlite3.Row]:
    sql = "SELECT * FROM products WHERE 1=1"
    params: list = []
    if category and category != "All":
        sql += " AND category = ?"
        params.append(category)
    if search:
        sql += " AND (name LIKE ? OR description LIKE ?)"
        like = f"%{search}%"
        params.extend([like, like])
    if in_stock_only:
        sql += " AND quantity > 0"
    sql += " ORDER BY name COLLATE NOCASE ASC"
    with get_conn() as conn:
        return conn.execute(sql, params).fetchall()


def get_product(product_id: int) -> Optional[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()


def list_categories() -> list[str]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT category FROM products ORDER BY category COLLATE NOCASE"
        ).fetchall()
    return [r["category"] for r in rows if r["category"]]


# ---------------------------------------------------------------------------
# Sales
# ---------------------------------------------------------------------------

def record_sale(cart_items: Iterable[dict], invoice_path: str = "") -> int:
    """Atomically record a sale: insert sale + items and decrement stock.

    `cart_items` is an iterable of dicts with keys:
        product_id, name, size, unit_price, quantity
    """
    items = list(cart_items)
    if not items:
        raise ValueError("Cannot record an empty sale.")

    total = sum(i["unit_price"] * i["quantity"] for i in items)
    item_count = sum(i["quantity"] for i in items)

    with get_conn() as conn:
        # Verify stock first
        for it in items:
            row = conn.execute(
                "SELECT quantity FROM products WHERE id = ?", (it["product_id"],)
            ).fetchone()
            if row is None:
                raise ValueError(f"Product {it['name']} no longer exists.")
            if row["quantity"] < it["quantity"]:
                raise ValueError(
                    f"Not enough stock for {it['name']} (have {row['quantity']}, need {it['quantity']})."
                )

        cur = conn.execute(
            "INSERT INTO sales (total, item_count, invoice_path) VALUES (?, ?, ?)",
            (total, item_count, invoice_path),
        )
        sale_id = int(cur.lastrowid or 0)

        for it in items:
            line_total = it["unit_price"] * it["quantity"]
            conn.execute(
                """
                INSERT INTO sale_items
                    (sale_id, product_id, name, size, unit_price, quantity, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sale_id,
                    it["product_id"],
                    it["name"],
                    it["size"],
                    it["unit_price"],
                    it["quantity"],
                    line_total,
                ),
            )
            conn.execute(
                "UPDATE products SET quantity = quantity - ? WHERE id = ?",
                (it["quantity"], it["product_id"]),
            )

        return sale_id


def update_sale_invoice_path(sale_id: int, invoice_path: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE sales SET invoice_path = ? WHERE id = ?",
            (invoice_path, sale_id),
        )


def list_sales(limit: int = 100) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM sales ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


def list_sale_items(sale_id: int) -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT * FROM sale_items WHERE sale_id = ? ORDER BY id", (sale_id,)
        ).fetchall()


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")
