# Clothing Store POS — Offline Desktop App

A fully offline point-of-sale application for a clothing store. Built with **Python + CustomTkinter**, **SQLite**, and **fpdf2**. No internet connection required, ever.

## Features

- **Inventory management** — add, edit, and delete products with photo, description, fabric, category, size, stock quantity, and price.
- **Image storage** — uploaded photos are copied into `./product_images/` and the local path is stored in the database, so images survive across restarts.
- **Sales screen** — products shown as cards with photos. Search and filter by category.
- **Shopping cart** — add items, adjust quantities (+/−), or remove. Real-time total and stock checks.
- **Checkout** — completing a sale automatically decrements stock in the database.
- **PDF invoices** — every sale produces a PDF saved to `./invoices/`. Product names can be in Arabic or English, and prices are in EGP.
- **Crash-safe** — SQLite is opened with WAL journaling and `synchronous = FULL`. Every change is committed immediately, so power loss or app close cannot corrupt data.

## Quick start

```bash
# 1. Create a virtual environment (recommended)
python -m venv .venv
# Windows:    .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the app
python main.py
```

The first run automatically creates `inventory.db`, `product_images/`, and `invoices/` next to `main.py`.

## Project layout

```
desktop-pos/
├── main.py                 # Application entry point
├── database.py             # SQLite layer (products, sales, sale_items)
├── image_utils.py          # Copy uploaded images into product_images/
├── invoice.py              # PDF invoice generator (fpdf2)
├── fonts/                  # IBM Plex Sans Arabic (OFL), used in the invoices
├── ui/
│   ├── add_product_dialog.py
│   ├── inventory_screen.py
│   └── sales_screen.py
├── requirements.txt
├── inventory.db            # ← created on first run
├── product_images/         # ← created on first run
└── invoices/               # ← created on first run
```

## Database schema

- **products** — `id, name, description, category, fabric, size, price, quantity, image_path, created_at`
- **sales** — `id, total, item_count, invoice_path, created_at`
- **sale_items** — `id, sale_id, product_id, name, size, unit_price, quantity, line_total`

All writes use a single `commit()` per operation. The connection uses:

```sql
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;
```

## How sales decrement stock

When you click **Complete Sale**, a single transaction:
1. Verifies stock for every cart line.
2. Inserts a `sales` row.
3. Inserts one `sale_items` row per cart line.
4. Decrements `products.quantity` by the cart quantity.
5. Commits — atomic. If anything fails, nothing is written.

Then a PDF invoice is generated to `./invoices/invoice_<id>_<timestamp>.pdf` and the path is saved back onto the sale row.

## Requirements

- Python 3.10+
- See `requirements.txt` for Python packages
- On Linux you may need: `sudo apt install python3-tk`

## Notes

- A product is one **(name, size)** SKU. To stock the same shirt in S, M, and L, add three product rows.
- Quantities below 5 highlight in amber on the inventory table; zero stock highlights in red and disables the "Add to Cart" button on the sales screen.
- Invoices are plain PDFs you can print from any PDF viewer.
