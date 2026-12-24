"""PDF invoice generation using fpdf2."""

from __future__ import annotations

import os
from datetime import datetime
from typing import Iterable

from fpdf import FPDF

INVOICE_DIR_NAME = "invoices"
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
FONT = "PlexArabic"  # covers Arabic and Latin, so product names can be in either
STORE_NAME = "4M Store"
STORE_TAGLINE = "Thank you for your purchase!"


def invoices_dir() -> str:
    base = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(base, INVOICE_DIR_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def _money(v: float) -> str:
    return f"{v:,.2f} EGP"


def generate_invoice(
    sale_id: int,
    items: Iterable[dict],
    total: float,
    created_at: str | None = None,
) -> str:
    """Render a PDF invoice and return its absolute file path.

    `items` should be an iterable of dicts with keys:
        name, size, unit_price, quantity
    """
    items = list(items)
    created_at = created_at or datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_font(FONT, "", os.path.join(FONT_DIR, "IBMPlexSansArabic-Regular.ttf"))
    pdf.add_font(FONT, "B", os.path.join(FONT_DIR, "IBMPlexSansArabic-Bold.ttf"))
    pdf.set_text_shaping(True)  # joins Arabic letters and orders them right to left
    pdf.add_page()

    # Header
    pdf.set_font(FONT, "B", 22)
    pdf.cell(0, 12, STORE_NAME, ln=True)
    pdf.set_font(FONT, "", 10)
    pdf.set_text_color(110, 110, 110)
    pdf.cell(0, 6, STORE_TAGLINE, ln=True)
    pdf.set_text_color(0, 0, 0)
    pdf.ln(4)

    # Invoice meta
    pdf.set_font(FONT, "B", 14)
    pdf.cell(0, 8, "INVOICE", ln=True)
    pdf.set_font(FONT, "", 10)
    pdf.cell(0, 6, f"Invoice No: INV-{sale_id:06d}", ln=True)
    pdf.cell(0, 6, f"Date: {created_at}", ln=True)
    pdf.ln(6)

    # Table header
    pdf.set_fill_color(30, 41, 59)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(FONT, "B", 10)
    col_widths = [85, 25, 30, 20, 30]
    headers = ["Item", "Size", "Unit Price", "Qty", "Total"]
    for w, h in zip(col_widths, headers):
        pdf.cell(w, 9, h, border=0, fill=True, align="L" if h == "Item" else "C")
    pdf.ln(9)

    # Rows
    pdf.set_text_color(0, 0, 0)
    pdf.set_font(FONT, "", 10)
    fill = False
    for it in items:
        line_total = it["unit_price"] * it["quantity"]
        if fill:
            pdf.set_fill_color(245, 245, 248)
        pdf.cell(col_widths[0], 8, str(it["name"])[:50], fill=fill)
        pdf.cell(col_widths[1], 8, str(it["size"]), align="C", fill=fill)
        pdf.cell(col_widths[2], 8, _money(it["unit_price"]), align="C", fill=fill)
        pdf.cell(col_widths[3], 8, str(it["quantity"]), align="C", fill=fill)
        pdf.cell(col_widths[4], 8, _money(line_total), align="C", fill=fill)
        pdf.ln(8)
        fill = not fill

    # Total
    pdf.ln(4)
    pdf.set_font(FONT, "B", 12)
    label_w = sum(col_widths[:-1])
    pdf.cell(label_w, 10, "TOTAL", align="R")
    pdf.cell(col_widths[-1], 10, _money(total), align="C")
    pdf.ln(14)

    # Footer
    pdf.set_font(FONT, "", 9)
    pdf.set_text_color(120, 120, 120)
    pdf.cell(0, 6, "This invoice was generated automatically by the offline POS.", ln=True, align="C")

    filename = f"invoice_{sale_id:06d}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    out_path = os.path.join(invoices_dir(), filename)
    pdf.output(out_path)
    return out_path
