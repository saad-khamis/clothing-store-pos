"""Sales history: totals for a period, every sale in it, and its invoice."""

from __future__ import annotations

import logging
from tkinter import messagebox

import customtkinter as ctk

import database as db
import paths
from invoice import generate_invoice
from ui import theme as t

COLUMNS = [("id", "Invoice", 120, "w"), ("time", "Date and time", 170, "w"),
           ("items", "Items", 80, "center"), ("total", "Total", 150, "e")]


class HistoryScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color=t.BG, corner_radius=0)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, columnspan=2, sticky="ew", padx=24, pady=(20, 14))
        t.label(head, "Sales", 24, True).pack(side="left")
        self.period = ctk.StringVar(value="Today")
        t.dropdown(head, list(db.PERIODS), self.period, lambda _v: self.refresh(), width=150).pack(side="right")

        self.tiles = t.Tiles(self, ["Total sales", "Number of sales", "Pieces sold"])
        self.tiles.grid(row=1, column=0, columnspan=2, sticky="ew", padx=24, pady=(0, 14))

        wrap = t.card(self)
        wrap.grid(row=2, column=0, sticky="nsew", padx=(24, 12), pady=(0, 20))
        self.tree = t.table(wrap, COLUMNS, "time")
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._show_sale())
        self.tree.bind("<Double-1>", self._double_click)
        self.empty = t.label(wrap, "No sales in this period.", 14, color=t.MUTED, fg_color=t.CARD)

        self.panel = t.card(self, width=330)
        self.panel.grid(row=2, column=1, sticky="nsew", padx=(0, 24), pady=(0, 20))
        self.panel.pack_propagate(False)
        self.refresh()

    def _double_click(self, event) -> None:
        if self.tree.identify_region(event.x, event.y) == "cell":
            self._open_invoice()

    def refresh(self) -> None:
        period = self.period.get()
        self.tree.delete(*self.tree.get_children())
        sales = db.list_sales(period)
        for s in sales:
            self.tree.insert("", "end", iid=str(s["id"]), values=(
                f"INV-{s['id']:06d}", s["local_time"][:16], s["item_count"], t.money(s["total"])))
        summary = db.sales_summary(period)
        self.tiles.set("Total sales", t.money(summary["total"]))
        self.tiles.set("Number of sales", f"{summary['sales']:,}")
        self.tiles.set("Pieces sold", f"{summary['pieces']:,}")
        if sales:
            self.empty.place_forget()
            self.tree.selection_set(str(sales[0]["id"]))
        else:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        self._show_sale()

    def _show_sale(self) -> None:
        for w in self.panel.winfo_children():
            w.destroy()
        selection = self.tree.selection()
        if not selection:
            t.label(self.panel, "Choose a sale to see its items.", 13, color=t.MUTED).pack(expand=True)
            return
        sale, items = db.get_sale(int(selection[0]))
        t.label(self.panel, f"INV-{sale['id']:06d}", 18, True, anchor="w").pack(fill="x", padx=18, pady=(16, 0))
        t.label(self.panel, sale["local_time"][:16], 12, color=t.MUTED, anchor="w").pack(fill="x", padx=18)

        t.button(self.panel, "Open Invoice", self._open_invoice, icon_name="file-text").pack(
            side="bottom", fill="x", padx=18, pady=(10, 18))
        total = ctk.CTkFrame(self.panel, fg_color="transparent")
        total.pack(side="bottom", fill="x", padx=18, pady=(8, 0))
        t.label(total, "Total", 13, color=t.MUTED).pack(side="left")
        t.label(total, t.money(sale["total"]), 18, True).pack(side="right")

        body = t.scroll_frame(self.panel)
        body.pack(fill="both", expand=True, padx=(10, 4), pady=(8, 0))
        for it in items:
            row = ctk.CTkFrame(body, fg_color=t.BG, corner_radius=8)
            row.pack(fill="x", padx=(4, 6), pady=(0, 6))
            t.label(row, t.fit(it["name"], 250, t.font(13, True)), 13, True, anchor="w").pack(fill="x", padx=12, pady=(6, 0))
            line = ctk.CTkFrame(row, fg_color="transparent")
            line.pack(fill="x", padx=12, pady=(0, 6))
            t.label(line, f"Size {it['size']}, {it['quantity']} x {it['unit_price']:,.2f}", 12, color=t.MUTED).pack(side="left")
            t.label(line, f"{it['line_total']:,.2f}", 13, True).pack(side="right")

    def _open_invoice(self) -> None:
        selection = self.tree.selection()
        if not selection:
            return
        sale, items = db.get_sale(int(selection[0]))
        path = paths.invoices_dir() / sale["invoice_path"] if sale["invoice_path"] else None
        try:
            if path is None or not path.is_file():  # never made, or deleted: make it again
                path = generate_invoice(sale["id"], [dict(i) for i in items], sale["total"], sale["local_time"])
                db.update_sale_invoice_path(sale["id"], path)
            t.open_file(path)
        except Exception as exc:
            logging.exception("Opening invoice %s failed", sale["id"])
            messagebox.showerror("Invoice", f"The invoice could not be opened.\n\n{exc}", parent=self)
