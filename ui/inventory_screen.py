"""Inventory screen: every product in one table. Add, edit, delete, search and sort."""

from __future__ import annotations

from tkinter import messagebox

import customtkinter as ctk

import database as db
from image_utils import delete_product_image
from ui import theme as t
from ui.add_product_dialog import AddProductDialog

COLUMNS = [("id", "ID", 60, "center"), ("name", "Name", 240, "w"), ("category", "Category", 110, "w"),
           ("fabric", "Fabric", 100, "w"), ("size", "Size", 80, "center"), ("price", "Price", 130, "e"),
           ("quantity", "In stock", 90, "center")]


class InventoryScreen(ctk.CTkFrame):
    def __init__(self, master, on_inventory_changed=None):
        super().__init__(master, fg_color=t.BG, corner_radius=0)
        self.on_inventory_changed = on_inventory_changed or (lambda: None)
        self.sort_by, self.descending = "name", False
        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=24, pady=(20, 14))
        t.label(head, "Inventory", 24, True).pack(side="left")
        t.button(head, "Add Product", self.add, icon_name="plus", width=140).pack(side="right")

        self.tiles = t.Tiles(self, ["Products", "Pieces in stock", "Low stock", "Sold out"])
        self.tiles.grid(row=1, column=0, sticky="ew", padx=24)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=24, pady=14)
        bar.grid_columnconfigure(0, weight=1)
        self.search = t.SearchBox(bar, "Search by name or description", self.refresh)
        self.search.grid(row=0, column=0, sticky="ew")
        self.edit_btn = t.button(bar, "Edit", self._edit_selected, "plain", "pencil", width=90)
        self.edit_btn.grid(row=0, column=1, padx=(10, 0))
        self.delete_btn = t.button(bar, "Delete", self._delete_selected, "danger", "trash-2", width=100)
        self.delete_btn.grid(row=0, column=2, padx=(8, 0))

        wrap = t.card(self)
        wrap.grid(row=3, column=0, sticky="nsew", padx=24, pady=(0, 20))
        self.tree = t.table(wrap, COLUMNS, "name")
        self.tree.tag_configure("low", background="#fef4d8")
        self.tree.tag_configure("zero", background="#fde4e4")
        for key, *_ in COLUMNS:
            self.tree.heading(key, command=lambda k=key: self._sort(k))
        self.tree.bind("<Double-1>", self._double_click)
        self.tree.bind("<Return>", lambda _e: self._edit_selected())
        self.tree.bind("<Delete>", lambda _e: self._delete_selected())
        self.tree.bind("<<TreeviewSelect>>", lambda _e: self._update_buttons())
        self.empty = t.label(wrap, "", 14, color=t.MUTED, fg_color=t.CARD)
        self.refresh()

    def _double_click(self, event) -> None:
        if self.tree.identify_region(event.x, event.y) == "cell":
            self._edit_selected()

    def _sort(self, key: str) -> None:
        self.descending = not self.descending if key == self.sort_by else False
        self.sort_by = key
        self.refresh()

    def refresh(self) -> None:
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        rows = db.list_products(search=self.search.get() or None)
        rows.sort(key=lambda r: r[self.sort_by].casefold() if isinstance(r[self.sort_by], str) else r[self.sort_by] or 0,
                  reverse=self.descending)
        for p in rows:
            tag = "zero" if p["quantity"] == 0 else "low" if p["quantity"] < t.LOW_STOCK else ""
            self.tree.insert("", "end", iid=str(p["id"]), tags=(tag,) if tag else (), values=(
                p["id"], p["name"], p["category"], p["fabric"] or "-", p["size"], t.money(p["price"]), p["quantity"]))
        for key, text, *_ in COLUMNS:
            arrow = (" ▼" if self.descending else " ▲") if key == self.sort_by else ""
            self.tree.heading(key, text=text + arrow)
        if selected and self.tree.exists(selected[0]):
            self.tree.selection_set(selected[0])

        if rows:
            self.empty.place_forget()
        else:
            self.empty.configure(text="No product matches your search." if self.search.get()
                                 else "No products yet. Press Add Product to start.")
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        s = db.stock_summary(t.LOW_STOCK)
        self.tiles.set("Products", f"{s['products']:,}")
        self.tiles.set("Pieces in stock", f"{s['pieces']:,}")
        self.tiles.set("Low stock", f"{s['low']:,}", t.AMBER if s["low"] else t.TEXT)
        self.tiles.set("Sold out", f"{s['out_of_stock']:,}", t.RED if s["out_of_stock"] else t.TEXT)
        self._update_buttons()

    def _update_buttons(self) -> None:
        state = "normal" if self.tree.selection() else "disabled"
        self.edit_btn.configure(state=state)
        self.delete_btn.configure(state=state)

    def _selected(self):
        selection = self.tree.selection()
        return db.get_product(int(selection[0])) if selection else None

    def add(self) -> None:
        AddProductDialog(self.winfo_toplevel(), on_saved=self._after_change)

    def _edit_selected(self) -> None:
        product = self._selected()
        if product is not None:
            AddProductDialog(self.winfo_toplevel(), on_saved=self._after_change, product=dict(product))

    def _delete_selected(self) -> None:
        product = self._selected()
        if product is None or not messagebox.askyesno(
                "Delete product", f"Delete {product['name']}, size {product['size']}?\n\n"
                "Its past sales stay saved. This cannot be undone.", icon="warning", default="no", parent=self):
            return
        db.delete_product(product["id"])
        if product["image_path"] and not db.image_in_use(product["image_path"]):
            delete_product_image(product["image_path"])
        self._after_change()

    def _after_change(self) -> None:
        self.refresh()
        self.on_inventory_changed()
