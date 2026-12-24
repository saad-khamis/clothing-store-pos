"""Selling screen: product cards on the left, the cart on the right."""

from __future__ import annotations

import logging
from tkinter import messagebox

import customtkinter as ctk

import database as db
from image_utils import image_file, load_thumbnail
from invoice import generate_invoice
from ui import theme as t
from ui.add_product_dialog import CATEGORIES

CARD_W = 196
GAP = 12
PAGE = 48  # cards drawn at once; "Show more" adds the next page


class SalesScreen(ctk.CTkFrame):
    def __init__(self, master, on_sale=None, on_add_product=None):
        super().__init__(master, fg_color=t.BG, corner_radius=0)
        self.on_sale = on_sale or (lambda: None)
        self.on_add_product = on_add_product
        self.cart: dict[int, dict] = {}  # product id -> name, size, unit_price, quantity, max
        self.products: list = []
        self.cards: list[ctk.CTkFrame] = []
        self.built: dict[tuple, ctk.CTkFrame] = {}  # product row -> its card, reused while the row is the same
        self.extra: list = []  # "Show more" button or the empty message
        self.shown = PAGE
        self.columns = 0

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_products()
        self._build_cart()  # the lists are filled by refresh(), when the screen is shown

    # ------------------------------------------------------------ products
    def _build_products(self) -> None:
        left = ctk.CTkFrame(self, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(24, 8), pady=20)
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(2, weight=1)

        head = ctk.CTkFrame(left, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew")
        t.label(head, "New sale", 24, True).pack(side="left")
        self.count_label = t.label(head, "", 13, color=t.MUTED)
        self.count_label.pack(side="right", padx=(0, 14))

        bar = ctk.CTkFrame(left, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", pady=(12, 10), padx=(0, 14))
        bar.grid_columnconfigure(0, weight=1)
        self.search = t.SearchBox(bar, "Search by name or description", self._new_search)
        self.search.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.cat_var = ctk.StringVar(value="All")
        self.cat_menu = t.dropdown(bar, ["All", *CATEGORIES], self.cat_var, lambda _v: self._new_search(), width=150)
        self.cat_menu.grid(row=0, column=1)

        self.grid_frame = t.scroll_frame(left)
        self.grid_frame.grid(row=2, column=0, sticky="nsew")
        self.grid_frame.bind("<Configure>", lambda _e: self._arrange(), add="+")

    def _new_search(self) -> None:
        self.shown = PAGE
        self.refresh_products()
        self.grid_frame._parent_canvas.yview_moveto(0)

    def refresh_products(self) -> None:
        categories = ["All", *CATEGORIES, *[c for c in db.list_categories() if c not in CATEGORIES]]
        self.cat_menu.configure(values=categories)
        self.products = db.list_products(category=self.cat_var.get(), search=self.search.get() or None)
        n = len(self.products)
        self.count_label.configure(text=f"{n} product{'' if n == 1 else 's'}")

        for w in self.extra:
            w.destroy()
        for c in self.cards:
            c.grid_forget()
        self.extra, self.columns, self.more_btn = [], 0, None
        rows = [tuple(p) for p in self.products[: self.shown]]
        for row, p in zip(rows, self.products):
            if row not in self.built:
                self.built[row] = self._card(p)
        self.cards = [self.built[row] for row in rows]
        self._forget_old_cards(set(rows))
        if not rows:
            self._show_empty()
            return
        if n > self.shown:
            self.more_btn = t.button(self.grid_frame, f"Show more ({n - self.shown} left)", self._show_more, "plain")
            self.extra.append(self.more_btn)
        self._arrange()

    def _forget_old_cards(self, visible: set) -> None:
        """Drop cards of products that changed or were deleted, and keep the rest for the next search."""
        current = {tuple(p) for p in self.products}
        if self.search.get() or self.cat_var.get() != "All":
            changed = {r[0] for r in current}
            old = [r for r in self.built if r not in current and r[0] in changed]
        else:
            old = [r for r in self.built if r not in current]
        if len(self.built) - len(old) > 4 * PAGE:
            old += [r for r in self.built if r not in visible and r not in old]
        for row in old:
            self.built.pop(row).destroy()

    def _show_more(self) -> None:
        self.shown += PAGE
        self.refresh_products()

    def _show_empty(self) -> None:
        filtered = bool(self.search.get()) or self.cat_var.get() != "All"
        box = ctk.CTkFrame(self.grid_frame, fg_color="transparent")
        self.extra.append(box)
        box.grid(row=0, column=0, padx=40, pady=70)
        self.grid_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(box, text="", image=t.icon("package", 44, "#a3acba")).pack()
        t.label(box, "No product matches your search" if filtered else "No products yet", 16, True).pack(pady=(12, 2))
        t.label(box, "Try another name or category." if filtered else "Add your first product to start selling.",
                13, color=t.MUTED).pack()
        if filtered:
            t.button(box, "Clear Search", self._clear_search, "plain").pack(pady=16)
        elif self.on_add_product:
            t.button(box, "Add Product", self.on_add_product, icon_name="plus").pack(pady=16)

    def _clear_search(self) -> None:
        self.cat_var.set("All")
        self.search.set("")
        self._new_search()

    def _arrange(self) -> None:
        """Fit as many cards per row as the window allows, so no card is cut off."""
        if not self.cards:
            return
        scale = ctk.ScalingTracker.get_window_scaling(self)
        width = self.grid_frame._parent_canvas.winfo_width() / scale
        columns = max(1, int((width + GAP) // (CARD_W + GAP)))
        if columns == self.columns:
            return
        for c in range(max(columns, self.columns, 1)):
            self.grid_frame.grid_columnconfigure(c, weight=0)
        self.columns = columns
        for i, c in enumerate(self.cards):
            c.grid(row=i // columns, column=i % columns, padx=(0, GAP), pady=(0, GAP), sticky="nw")
        if self.more_btn is not None:
            self.more_btn.grid(row=len(self.cards) // columns + 1, column=0, columnspan=columns, pady=8)

    def _card(self, p) -> ctk.CTkFrame:
        gone = p["quantity"] <= 0
        box = t.card(self.grid_frame, width=CARD_W, height=280)
        box.pack_propagate(False)

        photo = ctk.CTkFrame(box, fg_color="#eef1f6", corner_radius=9, height=150)
        photo.pack(fill="x", padx=8, pady=(8, 6))
        photo.pack_propagate(False)
        thumb = load_thumbnail(image_file(p["image_path"]), (340, 284))
        if thumb is not None:
            scale = min(170 / thumb.width, 142 / thumb.height)
            img = ctk.CTkImage(light_image=thumb, size=(round(thumb.width * scale), round(thumb.height * scale)))
        else:
            img = t.icon("image", 34, "#a3acba")
        ctk.CTkLabel(photo, text="", image=img).pack(expand=True)

        t.label(box, t.fit(p["name"], CARD_W - 28, t.font(14, True)), 14, True, anchor="w", height=22).pack(fill="x", padx=12)
        t.label(box, f"{p['category']}, size {p['size']}", 12, color=t.MUTED, anchor="w", height=18).pack(fill="x", padx=12)

        row = ctk.CTkFrame(box, fg_color="transparent")
        row.pack(fill="x", padx=12, pady=(4, 6))
        t.label(row, t.money(p["price"]), 14, True, height=20).pack(side="left")
        text, color = ("Sold out", t.RED) if gone else (f"{p['quantity']} left", t.AMBER if p["quantity"] < t.LOW_STOCK else t.MUTED)
        t.label(row, text, 12, color=color, height=20).pack(side="right")

        t.button(box, "Sold Out" if gone else "Add to Cart", lambda pid=p["id"]: self._add_to_cart(pid),
                 "plain" if gone else "primary", None if gone else "plus", 34,
                 state="disabled" if gone else "normal").pack(side="bottom", fill="x", padx=8, pady=(0, 8))
        return box

    # ---------------------------------------------------------------- cart
    def _build_cart(self) -> None:
        right = t.card(self, width=340)
        right.grid(row=0, column=1, sticky="nsew", padx=(0, 24), pady=20)
        right.grid_propagate(False)
        right.grid_rowconfigure(1, weight=1)
        right.grid_columnconfigure(0, weight=1)

        head = ctk.CTkFrame(right, fg_color="transparent")
        head.grid(row=0, column=0, sticky="ew", padx=18, pady=(16, 8))
        t.label(head, "Cart", 18, True).pack(side="left")
        self.cart_count_label = t.label(head, "", 13, color=t.MUTED)
        self.cart_count_label.pack(side="right")

        self.cart_frame = t.scroll_frame(right)
        self.cart_frame.grid(row=1, column=0, sticky="nsew", padx=(8, 4))

        foot = ctk.CTkFrame(right, fg_color="transparent")
        foot.grid(row=2, column=0, sticky="ew", padx=18, pady=(8, 18))
        ctk.CTkFrame(foot, fg_color=t.BORDER, height=1).pack(fill="x", pady=(0, 12))
        line = ctk.CTkFrame(foot, fg_color="transparent")
        line.pack(fill="x", pady=(0, 12))
        t.label(line, "Total", 14, color=t.MUTED).pack(side="left")
        self.total_label = t.label(line, "", 24, True)
        self.total_label.pack(side="right")
        self.checkout_btn = t.button(foot, "Complete Sale", self._checkout, "success", "check", 48)
        self.checkout_btn.pack(fill="x")
        self.clear_btn = t.button(foot, "Clear Cart", self._clear_cart, "plain", height=36)
        self.clear_btn.pack(fill="x", pady=(8, 0))

    def _add_to_cart(self, product_id: int) -> None:
        self._sync_cart()
        product = db.get_product(product_id)
        if product is None or product["quantity"] <= 0:
            self.refresh_products()
            return
        item = self.cart.get(product_id)
        if item is None:
            self.cart[product_id] = dict(product_id=product_id, name=product["name"], size=product["size"],
                                         unit_price=float(product["price"]), quantity=1, max=product["quantity"])
        elif item["quantity"] < item["max"]:
            item["quantity"] += 1
        else:
            messagebox.showinfo("No more in stock", f"Only {item['max']} of {item['name']} in stock.", parent=self)
            return
        self._render_cart()

    def _change_qty(self, product_id: int, delta: int) -> None:
        item = self.cart.get(product_id)
        if item is None or item["quantity"] + delta > item["max"]:
            return
        item["quantity"] += delta
        if item["quantity"] <= 0:
            del self.cart[product_id]
        self._render_cart()

    def _remove(self, product_id: int) -> None:
        self.cart.pop(product_id, None)
        self._render_cart()

    def _clear_cart(self) -> None:
        if self.cart and messagebox.askyesno("Clear cart", "Remove everything from the cart?", parent=self):
            self.cart.clear()
            self._render_cart()

    def _sync_cart(self) -> list[str]:
        """Match the cart to the inventory, after a product was edited, deleted or sold."""
        notes = []
        for pid, item in list(self.cart.items()):
            p = db.get_product(pid)
            if p is None or p["quantity"] <= 0:
                del self.cart[pid]
                notes.append(f"{item['name']} was removed: it is no longer available.")
                continue
            if abs(p["price"] - item["unit_price"]) >= 0.005:
                notes.append(f"{p['name']} now costs {t.money(p['price'])}.")
            if item["quantity"] > p["quantity"]:
                notes.append(f"{p['name']}: only {p['quantity']} left.")
            item.update(name=p["name"], size=p["size"], unit_price=float(p["price"]), max=p["quantity"],
                        quantity=min(item["quantity"], p["quantity"]))
        return notes

    def refresh(self) -> None:
        notes = self._sync_cart()
        self.refresh_products()
        self._render_cart()
        if notes:
            messagebox.showinfo("Cart updated", "\n".join(notes), parent=self)

    def _render_cart(self) -> None:
        for w in self.cart_frame.winfo_children():
            w.destroy()
        items = list(self.cart.values())
        count = sum(i["quantity"] for i in items)
        self.cart_count_label.configure(text=f"{count} item{'' if count == 1 else 's'}")
        self.total_label.configure(text=t.money(self._total()))
        state = "normal" if items else "disabled"
        self.checkout_btn.configure(state=state, fg_color=t.GREEN if items else "#9aa5b5")
        self.clear_btn.configure(state=state)

        if not items:
            ctk.CTkLabel(self.cart_frame, text="", image=t.icon("shopping-cart", 40, "#a3acba")).pack(pady=(60, 8))
            t.label(self.cart_frame, "The cart is empty", 14, True).pack()
            t.label(self.cart_frame, "Add products from the list.", 12, color=t.MUTED).pack()
            return
        for item in items:
            self._cart_row(item)

    def _cart_row(self, item: dict) -> None:
        pid = item["product_id"]
        row = ctk.CTkFrame(self.cart_frame, fg_color=t.BG, corner_radius=10)
        row.pack(fill="x", padx=(4, 6), pady=(0, 8))
        top = ctk.CTkFrame(row, fg_color="transparent")
        top.pack(fill="x", padx=(12, 6), pady=(8, 0))
        ctk.CTkButton(top, text="", image=t.icon("trash-2", 15, t.RED), width=28, height=28, fg_color="transparent",
                      hover_color=t.RED_SOFT, command=lambda: self._remove(pid)).pack(side="right")
        t.label(top, t.fit(item["name"], 230, t.font(13, True)), 13, True, anchor="w").pack(side="left", fill="x", expand=True)
        t.label(row, f"Size {item['size']}, {t.money(item['unit_price'])} each", 12, color=t.MUTED, anchor="w",
                height=18).pack(fill="x", padx=12)

        line = ctk.CTkFrame(row, fg_color="transparent")
        line.pack(fill="x", padx=12, pady=(6, 10))
        for name, delta in (("minus", -1), (None, 0), ("plus", 1)):
            if name is None:
                t.label(line, str(item["quantity"]), 14, True, width=38).pack(side="left")
                continue
            full = delta > 0 and item["quantity"] >= item["max"]
            ctk.CTkButton(line, text="", image=t.icon(name, 14, "#a3acba" if full else t.BLUE), width=32, height=30,
                          corner_radius=8, fg_color=t.CARD, hover_color=t.BLUE_SOFT, border_width=1,
                          border_color=t.BORDER, state="disabled" if full else "normal",
                          command=lambda d=delta: self._change_qty(pid, d)).pack(side="left")
        t.label(line, t.money(item["unit_price"] * item["quantity"]), 14, True).pack(side="right")

    def _total(self) -> float:
        return round(sum(round(i["unit_price"] * i["quantity"], 2) for i in self.cart.values()), 2)

    # ------------------------------------------------------------ checkout
    def _checkout(self) -> None:
        if not self.cart:
            return
        items = [dict(i) for i in self.cart.values()]
        total, count = self._total(), sum(i["quantity"] for i in items)
        if not messagebox.askyesno("Complete sale", f"Sell {count} item{'' if count == 1 else 's'} for {t.money(total)}?",
                                   parent=self):
            return
        try:
            sale_id = db.record_sale(items)
        except db.SaleError as exc:
            messagebox.showwarning("Sale not completed", f"{exc}\n\nNothing was saved. The cart was updated.", parent=self)
            self._sync_cart()
            self.refresh_products()
            self._render_cart()
            return

        # The sale is saved. A problem with the PDF must not lose it.
        invoice_path = ""
        try:
            sale, lines = db.get_sale(sale_id)
            invoice_path = generate_invoice(sale_id, [dict(x) for x in lines], sale["total"], sale["local_time"])
            db.update_sale_invoice_path(sale_id, invoice_path)
        except Exception:
            logging.exception("Invoice for sale %s failed", sale_id)

        self.cart.clear()
        self._render_cart()
        self.refresh_products()
        self.on_sale()
        SaleDone(self.winfo_toplevel(), sale_id, total, invoice_path)


class SaleDone(t.Dialog):
    def __init__(self, master, sale_id: int, total: float, invoice_path: str):
        super().__init__(master, "Sale completed", 400, 330)
        badge = ctk.CTkFrame(self, width=64, height=64, corner_radius=32, fg_color=t.GREEN)
        badge.pack(pady=(26, 12))
        badge.pack_propagate(False)
        ctk.CTkLabel(badge, text="", image=t.icon("check", 32)).pack(expand=True)
        t.label(self, "Sale completed", 20, True).pack()
        t.label(self, f"Invoice INV-{sale_id:06d}", 13, color=t.MUTED).pack()
        t.label(self, t.money(total), 24, True).pack(pady=(6, 14))
        if invoice_path:
            t.button(self, "Open Invoice", lambda: t.open_file(invoice_path), "plain", "file-text", width=240).pack()
        else:
            t.label(self, "The sale is saved, but the PDF could not be made.\nMake it again from the Sales page.",
                    12, color=t.RED).pack()
        done = t.button(self, "New Sale", self.destroy, width=240)
        done.pack(pady=(8, 0))
        self.bind("<Return>", lambda _e: self.destroy())
