"""Admin inventory screen: list products, add, edit, delete."""

from __future__ import annotations

from tkinter import messagebox, ttk

import customtkinter as ctk

import database as db
from ui.add_product_dialog import AddProductDialog


class InventoryScreen(ctk.CTkFrame):
    def __init__(self, master, on_inventory_changed=None):
        super().__init__(master, fg_color="#f1f5f9")
        self.on_inventory_changed = on_inventory_changed or (lambda: None)

        self.grid_rowconfigure(1, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self._build_toolbar()
        self._build_table()
        self.refresh()

    def _build_toolbar(self) -> None:
        bar = ctk.CTkFrame(self, fg_color="white", corner_radius=10)
        bar.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(bar, text="Inventory", font=("Segoe UI", 22, "bold")).grid(
            row=0, column=0, padx=14, pady=10, sticky="w"
        )

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh())
        ctk.CTkEntry(bar, placeholder_text="Search…", textvariable=self.search_var).grid(
            row=0, column=1, padx=8, pady=10, sticky="ew"
        )

        ctk.CTkButton(
            bar, text="✎ Edit Selected", width=140, command=self._edit_selected,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
        ).grid(row=0, column=2, padx=4, pady=10)

        ctk.CTkButton(
            bar, text="🗑 Delete", width=110, command=self._delete_selected,
            fg_color="#ef4444", hover_color="#dc2626",
        ).grid(row=0, column=3, padx=4, pady=10)

        ctk.CTkButton(
            bar, text="+  Add Product", width=140, command=self._add,
            font=("Segoe UI", 13, "bold"),
        ).grid(row=0, column=4, padx=(4, 14), pady=10)

    def _build_table(self) -> None:
        wrap = ctk.CTkFrame(self, fg_color="white", corner_radius=10)
        wrap.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))
        wrap.grid_rowconfigure(0, weight=1)
        wrap.grid_columnconfigure(0, weight=1)

        style = ttk.Style()
        style.configure(
            "POS.Treeview", rowheight=30, font=("Segoe UI", 11),
            background="white", fieldbackground="white", foreground="#0f172a",
        )
        style.configure("POS.Treeview.Heading", font=("Segoe UI", 11, "bold"))

        cols = ("id", "name", "category", "fabric", "size", "price", "qty")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", style="POS.Treeview")
        for c, label, w, anchor in [
            ("id", "ID", 60, "center"),
            ("name", "Name", 240, "w"),
            ("category", "Category", 120, "w"),
            ("fabric", "Fabric", 110, "w"),
            ("size", "Size", 70, "center"),
            ("price", "Price", 120, "e"),
            ("qty", "Qty", 70, "center"),
        ]:
            self.tree.heading(c, text=label)
            self.tree.column(c, width=w, anchor=anchor)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)

        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        sb.grid(row=0, column=1, sticky="ns", pady=8)

        self.tree.tag_configure("low",  background="#fef3c7")
        self.tree.tag_configure("zero", background="#fee2e2")

        self.tree.bind("<Double-1>", lambda _e: self._edit_selected())

    # ----------------------------------------------------------------- ops
    def refresh(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for p in db.list_products(search=self.search_var.get().strip() or None):
            tag = "zero" if p["quantity"] == 0 else ("low" if p["quantity"] < 5 else "")
            self.tree.insert(
                "", "end", iid=str(p["id"]),
                values=(
                    p["id"], p["name"], p["category"], p["fabric"] or "—",
                    p["size"], f"{p['price']:.2f} EGP", p["quantity"],
                ),
                tags=(tag,) if tag else (),
            )

    def _selected_id(self) -> int | None:
        sel = self.tree.selection()
        if not sel:
            return None
        try:
            return int(sel[0])
        except ValueError:
            return None

    def _add(self) -> None:
        AddProductDialog(self.winfo_toplevel(), on_saved=self._after_change)

    def _edit_selected(self) -> None:
        pid = self._selected_id()
        if pid is None:
            messagebox.showinfo("Edit", "Select a product to edit.", parent=self)
            return
        row = db.get_product(pid)
        if row is None:
            return
        AddProductDialog(self.winfo_toplevel(), on_saved=self._after_change, product=dict(row))

    def _delete_selected(self) -> None:
        pid = self._selected_id()
        if pid is None:
            messagebox.showinfo("Delete", "Select a product to delete.", parent=self)
            return
        row = db.get_product(pid)
        if row is None:
            return
        if not messagebox.askyesno(
            "Delete product", f"Delete '{row['name']}'? This cannot be undone.", parent=self
        ):
            return
        db.delete_product(pid)
        self._after_change()

    def _after_change(self) -> None:
        self.refresh()
        self.on_inventory_changed()
