"""Cashier sales screen: product cards on the left, shopping cart on the right."""

from __future__ import annotations

import os
import platform
import subprocess
from tkinter import messagebox
from typing import Optional

import customtkinter as ctk

import database as db
from image_utils import load_thumbnail
from invoice import generate_invoice
from ui.add_product_dialog import CATEGORIES


CARD_W = 200
CARD_H = 290
CARD_IMG_SIZE = (180, 160)


class SalesScreen(ctk.CTkFrame):
    def __init__(self, master):
        super().__init__(master, fg_color="#f1f5f9")
        self.cart: dict[int, dict] = {}  # product_id -> {product_id, name, size, unit_price, quantity, max}

        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=0)
        self.grid_rowconfigure(0, weight=1)

        self._build_left()
        self._build_right()
        self.refresh_products()

    # ----------------------------------------------------------------- left
    def _build_left(self) -> None:
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(16, 8), pady=16)
        left.grid_rowconfigure(2, weight=1)
        left.grid_columnconfigure(0, weight=1)

        # Toolbar
        bar = ctk.CTkFrame(left, fg_color="white", corner_radius=10)
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        bar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(bar, text="Sales", font=("Segoe UI", 22, "bold")).grid(
            row=0, column=0, padx=14, pady=10, sticky="w"
        )

        self.search_var = ctk.StringVar()
        self.search_var.trace_add("write", lambda *_: self.refresh_products())
        search = ctk.CTkEntry(bar, placeholder_text="Search products…", textvariable=self.search_var)
        search.grid(row=0, column=1, padx=8, pady=10, sticky="ew")

        self.cat_var = ctk.StringVar(value="All")
        cats = ["All"] + CATEGORIES
        self.cat_menu = ctk.CTkOptionMenu(
            bar, values=cats, variable=self.cat_var, command=lambda *_: self.refresh_products(), width=140
        )
        self.cat_menu.grid(row=0, column=2, padx=8, pady=10)

        ctk.CTkButton(
            bar, text="↻ Refresh", width=90, command=self.refresh_products,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
        ).grid(row=0, column=3, padx=(0, 12), pady=10)

        # Empty / placeholder hint
        self.hint_label = ctk.CTkLabel(
            left, text="", text_color="#64748b", font=("Segoe UI", 12)
        )
        self.hint_label.grid(row=1, column=0, sticky="w", padx=4, pady=(0, 6))

        # Scrollable product grid
        self.grid_frame = ctk.CTkScrollableFrame(left, fg_color="transparent")
        self.grid_frame.grid(row=2, column=0, sticky="nsew")

    # ---------------------------------------------------------------- right
    def _build_right(self) -> None:
        right = ctk.CTkFrame(self, fg_color="white", corner_radius=10, width=360)
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 16), pady=16)
        right.grid_propagate(False)
        right.configure(width=360)
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(right, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=14, pady=(14, 8))
        ctk.CTkLabel(header, text="🛒  Shopping Cart", font=("Segoe UI", 18, "bold")).pack(side="left")
        self.cart_count_label = ctk.CTkLabel(header, text="0 items", text_color="#64748b")
        self.cart_count_label.pack(side="right")

        self.cart_frame = ctk.CTkScrollableFrame(right, fg_color="transparent")
        self.cart_frame.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)

        footer = ctk.CTkFrame(right, fg_color="transparent")
        footer.grid(row=2, column=0, sticky="ew", padx=14, pady=14)
        footer.grid_columnconfigure(0, weight=1)

        self.total_label = ctk.CTkLabel(
            footer, text="Total: 0.00 EGP", font=("Segoe UI", 20, "bold"), anchor="e"
        )
        self.total_label.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self.checkout_btn = ctk.CTkButton(
            footer, text="Complete Sale", height=44, font=("Segoe UI", 14, "bold"),
            fg_color="#16a34a", hover_color="#15803d", command=self._checkout, state="disabled",
        )
        self.checkout_btn.grid(row=1, column=0, sticky="ew")

        ctk.CTkButton(
            footer, text="Clear Cart", height=32, command=self._clear_cart,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
        ).grid(row=2, column=0, sticky="ew", pady=(8, 0))

    # ---------------------------------------------------------- product grid
    def refresh_products(self) -> None:
        for w in self.grid_frame.winfo_children():
            w.destroy()

        products = db.list_products(
            category=self.cat_var.get(),
            search=self.search_var.get().strip() or None,
        )

        if not products:
            self.hint_label.configure(
                text="No products found. Add some via the Inventory tab → '+ Add Product'."
            )
            return
        self.hint_label.configure(text=f"{len(products)} product(s)")

        # Layout cards in a responsive grid
        cols = max(1, (self.grid_frame.winfo_width() or 900) // (CARD_W + 12))
        for i, p in enumerate(products):
            r, c = divmod(i, cols)
            self._build_card(self.grid_frame, p).grid(row=r, column=c, padx=6, pady=6, sticky="nw")

    def _build_card(self, parent, p) -> ctk.CTkFrame:
        out_of_stock = p["quantity"] <= 0
        card = ctk.CTkFrame(parent, fg_color="white", corner_radius=10, width=CARD_W, height=CARD_H)
        card.grid_propagate(False)

        # Image
        img_holder = ctk.CTkFrame(card, fg_color="#e2e8f0", corner_radius=6, height=CARD_IMG_SIZE[1])
        img_holder.pack(fill="x", padx=10, pady=(10, 6))
        img_holder.pack_propagate(False)
        thumb = load_thumbnail(p["image_path"], CARD_IMG_SIZE) if p["image_path"] else None
        if thumb is not None:
            ctk_img = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=thumb.size)
            lbl = ctk.CTkLabel(img_holder, image=ctk_img, text="")
            lbl.image = ctk_img
            lbl.pack(expand=True)
        else:
            ctk.CTkLabel(img_holder, text="🧥", font=("Segoe UI", 36), text_color="#94a3b8").pack(expand=True)

        # Name
        ctk.CTkLabel(
            card, text=p["name"], font=("Segoe UI", 13, "bold"), anchor="w",
        ).pack(fill="x", padx=10)

        # Meta
        meta = f"{p['category']} · Size {p['size']}"
        ctk.CTkLabel(card, text=meta, text_color="#64748b", font=("Segoe UI", 10), anchor="w").pack(
            fill="x", padx=10
        )

        # Price + stock
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=10, pady=(2, 6))
        ctk.CTkLabel(row, text=f"{p['price']:.2f} EGP", font=("Segoe UI", 14, "bold"), text_color="#0f172a").pack(side="left")
        stock_color = "#dc2626" if out_of_stock else ("#f59e0b" if p["quantity"] < 5 else "#16a34a")
        stock_text = "Out of stock" if out_of_stock else f"{p['quantity']} in stock"
        ctk.CTkLabel(row, text=stock_text, text_color=stock_color, font=("Segoe UI", 10)).pack(side="right")

        # Add button
        btn = ctk.CTkButton(
            card, text="+ Add to Cart",
            command=lambda pid=int(p["id"]): self._add_to_cart(pid),
            height=30, state=("disabled" if out_of_stock else "normal"),
        )
        btn.pack(fill="x", padx=10, pady=(0, 10))
        return card

    # --------------------------------------------------------------- cart
    def _add_to_cart(self, product_id: int) -> None:
        prod = db.get_product(product_id)
        if prod is None:
            messagebox.showerror("Error", "Product no longer exists.", parent=self)
            self.refresh_products()
            return
        if prod["quantity"] <= 0:
            messagebox.showwarning("Out of stock", f"{prod['name']} is out of stock.", parent=self)
            return

        existing = self.cart.get(product_id)
        if existing:
            if existing["quantity"] + 1 > prod["quantity"]:
                messagebox.showwarning(
                    "Stock limit",
                    f"Only {prod['quantity']} of {prod['name']} available.",
                    parent=self,
                )
                return
            existing["quantity"] += 1
            existing["max"] = int(prod["quantity"])
        else:
            self.cart[product_id] = dict(
                product_id=product_id,
                name=prod["name"],
                size=prod["size"],
                unit_price=float(prod["price"]),
                quantity=1,
                max=int(prod["quantity"]),
            )
        self._render_cart()

    def _change_qty(self, pid: int, delta: int) -> None:
        item = self.cart.get(pid)
        if not item:
            return
        new_qty = item["quantity"] + delta
        if new_qty <= 0:
            del self.cart[pid]
        elif new_qty > item["max"]:
            messagebox.showwarning(
                "Stock limit", f"Only {item['max']} of {item['name']} available.", parent=self
            )
            return
        else:
            item["quantity"] = new_qty
        self._render_cart()

    def _remove(self, pid: int) -> None:
        self.cart.pop(pid, None)
        self._render_cart()

    def _clear_cart(self) -> None:
        if not self.cart:
            return
        if messagebox.askyesno("Clear cart", "Remove all items from the cart?", parent=self):
            self.cart.clear()
            self._render_cart()

    def _render_cart(self) -> None:
        for w in self.cart_frame.winfo_children():
            w.destroy()

        if not self.cart:
            ctk.CTkLabel(
                self.cart_frame, text="Cart is empty.\nClick a product to add it.",
                text_color="#94a3b8", font=("Segoe UI", 12), justify="center",
            ).pack(pady=40)
            self.cart_count_label.configure(text="0 items")
            self.total_label.configure(text="Total: 0.00 EGP")
            self.checkout_btn.configure(state="disabled")
            return

        total = 0.0
        count = 0
        for pid, it in list(self.cart.items()):
            line = it["unit_price"] * it["quantity"]
            total += line
            count += it["quantity"]

            row = ctk.CTkFrame(self.cart_frame, fg_color="#f8fafc", corner_radius=8)
            row.pack(fill="x", padx=4, pady=4)

            top = ctk.CTkFrame(row, fg_color="transparent")
            top.pack(fill="x", padx=8, pady=(8, 0))
            ctk.CTkLabel(top, text=it["name"], font=("Segoe UI", 12, "bold"), anchor="w").pack(side="left")
            ctk.CTkButton(
                top, text="✕", width=24, height=24, fg_color="transparent",
                text_color="#ef4444", hover_color="#fee2e2",
                command=lambda p=pid: self._remove(p),
            ).pack(side="right")

            ctk.CTkLabel(
                row, text=f"Size {it['size']} · {it['unit_price']:.2f} EGP each",
                text_color="#64748b", font=("Segoe UI", 10), anchor="w",
            ).pack(fill="x", padx=8)

            ctrl = ctk.CTkFrame(row, fg_color="transparent")
            ctrl.pack(fill="x", padx=8, pady=(4, 8))
            ctk.CTkButton(ctrl, text="−", width=28, command=lambda p=pid: self._change_qty(p, -1)).pack(side="left")
            ctk.CTkLabel(ctrl, text=str(it["quantity"]), width=32, font=("Segoe UI", 12, "bold")).pack(side="left")
            ctk.CTkButton(ctrl, text="+", width=28, command=lambda p=pid: self._change_qty(p, +1)).pack(side="left")
            ctk.CTkLabel(ctrl, text=f"{line:.2f} EGP", anchor="e", font=("Segoe UI", 12, "bold")).pack(side="right")

        self.cart_count_label.configure(text=f"{count} item{'s' if count != 1 else ''}")
        self.total_label.configure(text=f"Total: {total:.2f} EGP")
        self.checkout_btn.configure(state="normal")

    # ----------------------------------------------------------- checkout
    def _checkout(self) -> None:
        if not self.cart:
            return
        items = list(self.cart.values())
        total = sum(i["unit_price"] * i["quantity"] for i in items)

        if not messagebox.askyesno(
            "Confirm sale",
            f"Complete this sale?\n\nItems: {sum(i['quantity'] for i in items)}\nTotal: {total:.2f} EGP",
            parent=self,
        ):
            return

        try:
            sale_id = db.record_sale(items)
        except Exception as e:
            messagebox.showerror("Checkout failed", str(e), parent=self)
            self.refresh_products()
            return

        # Generate invoice (best effort; the sale itself is already committed)
        invoice_path = ""
        try:
            invoice_path = generate_invoice(sale_id, items, total)
            db.update_sale_invoice_path(sale_id, invoice_path)
        except Exception as e:
            messagebox.showwarning(
                "Invoice", f"Sale recorded, but invoice failed:\n{e}", parent=self
            )

        self.cart.clear()
        self._render_cart()
        self.refresh_products()

        self._show_success(sale_id, total, invoice_path)

    def _show_success(self, sale_id: int, total: float, invoice_path: str) -> None:
        win = ctk.CTkToplevel(self)
        win.title("Sale completed")
        win.geometry("420x260")
        win.grab_set()
        win.transient(self.winfo_toplevel())

        ctk.CTkLabel(win, text="✓", font=("Segoe UI", 48, "bold"), text_color="#16a34a").pack(pady=(18, 0))
        ctk.CTkLabel(win, text="Sale Completed!", font=("Segoe UI", 18, "bold")).pack()
        ctk.CTkLabel(win, text=f"Invoice INV-{sale_id:06d}", text_color="#64748b").pack(pady=(4, 0))
        ctk.CTkLabel(win, text=f"Total: {total:.2f} EGP", font=("Segoe UI", 14, "bold")).pack(pady=(4, 8))

        if invoice_path:
            ctk.CTkLabel(
                win, text=f"Saved to:\n{os.path.relpath(invoice_path)}",
                text_color="#64748b", font=("Segoe UI", 10), justify="center",
            ).pack(pady=(0, 8))
            ctk.CTkButton(
                win, text="Open Invoice", width=180,
                command=lambda: _open_file(invoice_path),
            ).pack(pady=(0, 6))

        ctk.CTkButton(
            win, text="Close", width=180, command=win.destroy,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
        ).pack()


def _open_file(path: str) -> None:
    try:
        system = platform.system()
        if system == "Windows":
            os.startfile(path)  # type: ignore[attr-defined]
        elif system == "Darwin":
            subprocess.Popen(["open", path])
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass
