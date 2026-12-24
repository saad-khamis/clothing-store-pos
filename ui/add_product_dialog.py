"""Window for adding or editing a product."""

from __future__ import annotations

from tkinter import filedialog, messagebox
from typing import Callable, Optional

import customtkinter as ctk

import database as db
from image_utils import delete_product_image, image_file, load_thumbnail, save_product_image
from ui import theme as t

CATEGORIES = ["T-Shirt", "Pants", "Shirt", "Jacket", "Dress", "Skirt", "Shorts", "Sweater", "Accessory"]
SIZES = ["XS", "S", "M", "L", "XL", "XXL", "Free Size"]
FABRICS = ["Cotton", "Polyester", "Denim", "Wool", "Linen", "Silk", "Blend", "Leather", "Other"]


def _with_current(values: list[str], current: str) -> list[str]:
    """Keep a value that is not in the list, so editing never changes it silently."""
    return values if not current or current in values else [current, *values]


class AddProductDialog(t.Dialog):
    def __init__(self, master, on_saved: Callable[[], None], product: Optional[dict] = None):
        super().__init__(master, "Edit Product" if product else "Add Product", 600, 640)
        self.on_saved = on_saved
        self.product = product or {}
        self.current_image: str = self.product.get("image_path") or ""
        self.new_image: Optional[str] = None  # a file picked in this window
        self._build()
        self._show_photo(image_file(self.current_image))
        self.after(120, self._focus_name)

    def _focus_name(self) -> None:
        if self.winfo_exists():
            self.name_entry.focus_set()

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        p = self.product
        t.label(self, "Edit product" if p else "Add a product", 20, True).pack(anchor="w", padx=24, pady=(18, 10))

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=24, pady=(10, 18))
        self.save_btn = t.button(bar, "Save Changes" if p else "Save Product", self._save, icon_name="check", width=150)
        self.save_btn.pack(side="right")
        t.button(bar, "Cancel", self.destroy, "plain", width=100).pack(side="right", padx=(0, 10))
        self.error = t.label(bar, "", 12, color=t.RED, anchor="w", justify="left", wraplength=270)
        self.error.pack(side="left", fill="x", expand=True)

        body = t.card(self)
        body.pack(fill="both", expand=True, padx=24)
        body.grid_columnconfigure((0, 1), weight=1, uniform="field")

        photo = ctk.CTkFrame(body, fg_color="transparent")
        photo.grid(row=0, column=0, columnspan=2, sticky="ew", padx=18, pady=(18, 6))
        self.preview_box = ctk.CTkFrame(photo, width=130, height=130, fg_color=t.BG, corner_radius=10)
        self.preview_box.pack(side="left")
        self.preview_box.pack_propagate(False)
        self.preview: Optional[ctk.CTkLabel] = None
        side = ctk.CTkFrame(photo, fg_color="transparent")
        side.pack(side="left", padx=18)
        t.label(side, "Product photo", 13, True).pack(anchor="w")
        t.label(side, "The app keeps its own copy.", 12, color=t.MUTED).pack(anchor="w", pady=(0, 8))
        t.button(side, "Choose Photo", self._pick_image, "plain", "image", 34, width=150).pack(anchor="w")
        self.remove_btn = t.button(side, "Remove Photo", self._clear_image, "danger", "x", 34, width=150)
        self.remove_btn.pack(anchor="w", pady=(6, 0))

        category, size = p.get("category") or CATEGORIES[0], p.get("size") or "M"
        fabric = p.get("fabric") or (FABRICS[0] if not p else "Other")
        self.cat_var, self.size_var = ctk.StringVar(value=category), ctk.StringVar(value=size)
        self.fabric_var = ctk.StringVar(value=fabric)

        self.name_entry = self._field(body, "Name *", 1, 0, span=2, value=p.get("name", ""))
        self._menu(body, "Category *", 2, 0, _with_current(CATEGORIES, category), self.cat_var)
        self._menu(body, "Size *", 2, 1, _with_current(SIZES, size), self.size_var)
        self.qty_entry = self._field(body, "Quantity in stock *", 3, 0, value=str(p["quantity"]) if p else "")
        self.price_entry = self._field(body, "Price (EGP) *", 3, 1, value=f"{p['price']:.2f}" if p else "")
        self._menu(body, "Fabric", 4, 0, _with_current(FABRICS, fabric), self.fabric_var)
        self.desc_entry = self._field(body, "Description", 4, 1, value=p.get("description") or "")
        for field in (self.name_entry, self.qty_entry, self.price_entry, self.desc_entry):
            field.bind("<Return>", lambda _e: self._save())

    def _slot(self, parent, text: str, row: int, column: int, span: int = 1) -> ctk.CTkFrame:
        slot = ctk.CTkFrame(parent, fg_color="transparent")
        slot.grid(row=row, column=column, columnspan=span, sticky="ew",
                  padx=(18, 18 if span == 2 else 8) if column == 0 else (8, 18), pady=(6, 6))
        t.label(slot, text, 12, color=t.MUTED, anchor="w").pack(fill="x")
        return slot

    def _field(self, parent, text: str, row: int, column: int, span: int = 1, value: str = "") -> ctk.CTkEntry:
        entry = t.entry(self._slot(parent, text, row, column, span))
        entry.pack(fill="x")
        if value:
            entry.insert(0, value)
        return entry

    def _menu(self, parent, text: str, row: int, column: int, values: list[str], var: ctk.StringVar) -> None:
        t.dropdown(self._slot(parent, text, row, column), values, var).pack(fill="x")

    # --------------------------------------------------------------- photo
    def _show_photo(self, path) -> None:
        # Build a new label each time: CustomTkinter fails when an image is removed from a label.
        if self.preview is not None:
            self.preview.destroy()
        thumb = load_thumbnail(path, (240, 240))
        if thumb is not None:
            scale = 120 / max(thumb.size)
            img = ctk.CTkImage(light_image=thumb, size=(round(thumb.width * scale), round(thumb.height * scale)))
        else:
            img = t.icon("image", 34, "#a3acba")
        self.preview = ctk.CTkLabel(self.preview_box, text="", image=img)
        self.preview.pack(expand=True)
        self.remove_btn.configure(state="normal" if thumb is not None else "disabled")

    def _pick_image(self) -> None:
        path = filedialog.askopenfilename(
            parent=self, title="Choose a product photo",
            filetypes=[("Photos", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"), ("All files", "*.*")])
        if not path:
            return
        if load_thumbnail(path, (240, 240)) is None:
            self._fail("This file is not a photo the app can read.")
            return
        self.error.configure(text="")
        self.new_image = path
        self._show_photo(path)

    def _clear_image(self) -> None:
        self.new_image = None
        self.current_image = ""
        self._show_photo(None)

    # ---------------------------------------------------------------- save
    def _fail(self, message: str, field: Optional[ctk.CTkEntry] = None) -> None:
        self.error.configure(text=message)
        if field is not None:
            field.configure(border_color=t.RED)
            field.focus_set()

    def _save(self) -> None:
        self.error.configure(text="")
        for field in (self.name_entry, self.qty_entry, self.price_entry):
            field.configure(border_color="#c9d1dd")

        name = " ".join(self.name_entry.get().split())
        if not name:
            return self._fail("Write the product name.", self.name_entry)
        try:
            quantity = int(self.qty_entry.get().strip())
            if not 0 <= quantity <= db.MAX_QUANTITY:
                raise ValueError
        except ValueError:
            return self._fail("Quantity must be a whole number, 0 or more.", self.qty_entry)
        try:
            price = float(self.price_entry.get().strip().replace(",", "").replace("٫", "."))
            if not 0 <= price <= db.MAX_PRICE:  # also false for nan and infinity
                raise ValueError
        except ValueError:
            return self._fail("Price must be a number, 0 or more.", self.price_entry)

        category, size = self.cat_var.get(), self.size_var.get()
        product_id = self.product.get("id")
        same = db.find_same_product(name, category, size, product_id)
        if same is not None and not messagebox.askyesno(
                "Product already exists",
                f"{name} in size {size} is already in the inventory, with {same['quantity']} in stock.\n\n"
                "Save this as a separate product anyway?", parent=self):
            return

        stored = ""
        try:
            stored = save_product_image(self.new_image) if self.new_image else ""
            fields = dict(name=name, description=self.desc_entry.get().strip(), category=category,
                          fabric=self.fabric_var.get(), size=size, price=price, quantity=quantity,
                          image_path=stored or self.current_image)
            if product_id:
                db.update_product(int(product_id), **fields)
            else:
                db.add_product(**fields)
        except Exception as exc:
            delete_product_image(stored)
            return self._fail(str(exc))

        old = self.product.get("image_path") or ""
        if old and old != fields["image_path"] and not db.image_in_use(old):
            delete_product_image(old)
        self.destroy()
        self.on_saved()
