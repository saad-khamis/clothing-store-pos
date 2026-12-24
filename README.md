# 4M Store

An offline desktop app for a clothing store: selling, inventory and PDF invoices. It is in daily use at more than one branch.

Built with Python, CustomTkinter and SQLite.

![Selling screen](docs/sales.png)

## Install on Windows

1. Download `4M-Store-Setup.exe` from [Releases](https://github.com/saad-khamis/clothing-store-pos/releases/latest).
2. Open it and press Install. It needs no Python and no administrator password, and it puts an icon on the desktop.

The app is not code-signed, so Windows may show "Windows protected your PC". Press **More info**, then **Run anyway**.

If you used the older version, the app asks for its folder on the first start and copies the products, photos, sales and invoices.

## What it does

- **Selling:** product cards with photos, search, categories, and a cart that cannot go above the stock.
- **Inventory:** add, edit and delete products. Low stock is yellow and sold out is red.
- **Sales history:** totals for a period, the items of every sale, and its invoice.
- **Invoices:** a PDF for every sale, with Arabic or English product names.

| Inventory | Sales history |
|---|---|
| ![Inventory](docs/inventory.png) | ![Sales history](docs/history.png) |

## How the data is kept safe

- A sale is one database transaction. It checks the stock and the price, saves the sale and its lines, and takes the items out of stock. If any step fails, nothing is saved.
- Every sale line keeps its own copy of the name and price, so changing or deleting a product does not change old sales.
- SQLite runs with WAL and `synchronous = FULL`, so a finished sale survives a power cut.
- The app checks the database when it starts and keeps one copy per day for the last 14 days of use.
- Data is in `%LOCALAPPDATA%\4M Store`. Updating or removing the app does not touch it.

## Database

| Table | Columns |
|---|---|
| `products` | id, name, description, category, fabric, size, price, quantity, image_path, created_at |
| `sales` | id, total, item_count, invoice_path, created_at |
| `sale_items` | id, sale_id, product_id, name, size, unit_price, quantity, line_total |

One product is one name in one size. The same shirt in M and L is two products.

## Run from source

```bash
pip install -r requirements-dev.txt
python main.py
python -m pytest
```

Python 3.10 or newer. On Linux, install `python3-tk` too. From source, the data is kept in the project folder.

## Tests and build

The tests cover the tables and columns, saved rows, failed and interrupted sales, two windows selling the last piece, moving data from the old version, photos, invoices, and the real windows.

On every change, [GitHub Actions](.github/workflows/windows.yml) runs them on Windows, builds the installer, installs it, runs the installed app, removes it, and checks that the data is still there.

## Files

```
main.py            window and navigation
database.py        tables, products, sales, checks and backups
invoice.py         PDF invoices
image_utils.py     product photos
paths.py           where data is kept
ui/                screens and theme
tests/             test suite
installer/         PyInstaller and Inno Setup
```

The font is IBM Plex Sans Arabic (OFL). The icons are from Lucide (ISC).
