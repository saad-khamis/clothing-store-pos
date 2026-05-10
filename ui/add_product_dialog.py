"""Modal dialog for adding (or editing) a product."""

from __future__ import annotations

import os
from tkinter import filedialog, messagebox
from typing import Callable, Optional

import customtkinter as ctk
from PIL import Image

import database as db
from image_utils import save_product_image, load_thumbnail

CATEGORIES = ["T-Shirt", "Pants", "Shirt", "Jacket", "Dress", "Skirt", "Shorts", "Sweater", "Accessory"]
SIZES = ["XS", "S", "M", "L", "XL", "XXL", "Free Size"]
FABRICS = ["Cotton", "Polyester", "Denim", "Wool", "Linen", "Silk", "Blend", "Leather", "Other"]


class AddProductDialog(ctk.CTkToplevel):
    def __init__(
        self,
        master,
        on_saved: Callable[[], None],
        product: Optional[dict] = None,
    ):
        super().__init__(master)
        self.on_saved = on_saved
        self.product = product
        self.selected_image_path: Optional[str] = (product or {}).get("image_path") or None

        self.title("Edit Product" if product else "Add Product")
        self.geometry("560x680")
        self.resizable(False, False)
        self.grab_set()
        self.transient(master)

        self._build()
        if product:
            self._populate(product)

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        title = "Edit Product" if self.product else "Add New Product"
        ctk.CTkLabel(self, text=title, font=("Segoe UI", 20, "bold")).pack(pady=(18, 8))

        body = ctk.CTkScrollableFrame(self, width=520, height=560)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        # Image picker
        img_frame = ctk.CTkFrame(body, fg_color="transparent")
        img_frame.pack(fill="x", pady=(4, 12))
        self.image_preview = ctk.CTkLabel(
            img_frame, text="No image", width=140, height=140,
            fg_color="#e2e8f0", text_color="#64748b", corner_radius=8,
        )
        self.image_preview.pack(side="left", padx=(0, 12))

        btn_col = ctk.CTkFrame(img_frame, fg_color="transparent")
        btn_col.pack(side="left", fill="y")
        ctk.CTkLabel(btn_col, text="Product Photo", font=("Segoe UI", 12, "bold")).pack(anchor="w")
        ctk.CTkLabel(
            btn_col,
            text="A copy is saved into\n./product_images/",
            font=("Segoe UI", 10), text_color="#64748b", justify="left",
        ).pack(anchor="w", pady=(0, 8))
        ctk.CTkButton(btn_col, text="Choose Image…", command=self._pick_image, width=160).pack(anchor="w")
        ctk.CTkButton(
            btn_col, text="Clear", command=self._clear_image, width=160,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
        ).pack(anchor="w", pady=(6, 0))

        # Form fields
        self.name_var = ctk.StringVar()
        self.desc_var = ctk.StringVar()
        self.cat_var = ctk.StringVar(value=CATEGORIES[0])
        self.fabric_var = ctk.StringVar(value=FABRICS[0])
        self.size_var = ctk.StringVar(value=SIZES[2])
        self.qty_var = ctk.StringVar(value="0")
        self.price_var = ctk.StringVar(value="0.00")

        self._field(body, "Name *",         self.name_var)
        self._field(body, "Description",    self.desc_var)
        self._dropdown(body, "Category *",  self.cat_var, CATEGORIES)
        self._dropdown(body, "Fabric Type", self.fabric_var, FABRICS)
        self._dropdown(body, "Size *",      self.size_var, SIZES)

        row = ctk.CTkFrame(body, fg_color="transparent")
        row.pack(fill="x", pady=(8, 0))
        col_l = ctk.CTkFrame(row, fg_color="transparent"); col_l.pack(side="left", expand=True, fill="x", padx=(0, 8))
        col_r = ctk.CTkFrame(row, fg_color="transparent"); col_r.pack(side="left", expand=True, fill="x", padx=(8, 0))
        ctk.CTkLabel(col_l, text="Stock Quantity *", anchor="w").pack(fill="x")
        ctk.CTkEntry(col_l, textvariable=self.qty_var).pack(fill="x")
        ctk.CTkLabel(col_r, text="Price *", anchor="w").pack(fill="x")
        ctk.CTkEntry(col_r, textvariable=self.price_var).pack(fill="x")

        # Action bar
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(0, 14))
        ctk.CTkButton(
            bar, text="Cancel", command=self.destroy, width=120,
            fg_color="transparent", border_width=1, text_color=("gray10", "gray90"),
        ).pack(side="right", padx=(8, 0))
        ctk.CTkButton(bar, text="Save Product", command=self._save, width=160).pack(side="right")

    def _field(self, parent, label: str, var: ctk.StringVar) -> None:
        ctk.CTkLabel(parent, text=label, anchor="w").pack(fill="x", pady=(8, 0))
        ctk.CTkEntry(parent, textvariable=var).pack(fill="x")

    def _dropdown(self, parent, label: str, var: ctk.StringVar, values: list[str]) -> None:
        ctk.CTkLabel(parent, text=label, anchor="w").pack(fill="x", pady=(8, 0))
        ctk.CTkOptionMenu(parent, variable=var, values=values).pack(fill="x")

    # -------------------------------------------------------------- Logic
    def _populate(self, p: dict) -> None:
        self.name_var.set(p.get("name", ""))
        self.desc_var.set(p.get("description", ""))
        if p.get("category") in CATEGORIES:
            self.cat_var.set(p["category"])
        if p.get("fabric") in FABRICS:
            self.fabric_var.set(p["fabric"])
        if p.get("size") in SIZES:
            self.size_var.set(p["size"])
        self.qty_var.set(str(p.get("quantity", 0)))
        self.price_var.set(f"{float(p.get('price', 0)):.2f}")
        if p.get("image_path"):
            self._show_preview(p["image_path"])

    def _pick_image(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose product image",
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.webp *.bmp *.gif"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        self.selected_image_path = path
        self._show_preview(path)

    def _clear_image(self) -> None:
        self.selected_image_path = None
        self.image_preview.configure(image="", text="No image")

    def _show_preview(self, path: str) -> None:
        thumb = load_thumbnail(path, (140, 140))
        if thumb is None:
            self.image_preview.configure(image="", text="Image\nnot found")
            return
        ctk_img = ctk.CTkImage(light_image=thumb, dark_image=thumb, size=thumb.size)
        self.image_preview.configure(image=ctk_img, text="")
        self.image_preview.image = ctk_img  # keep reference

    def _save(self) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showerror("Validation", "Name is required.", parent=self)
            return
        try:
            qty = int(self.qty_var.get().strip())
            if qty < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation", "Quantity must be a non-negative integer.", parent=self)
            return
        try:
            price = float(self.price_var.get().strip())
            if price < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Validation", "Price must be a non-negative number.", parent=self)
            return

        # Persist image
        stored_image_path = ""
        if self.selected_image_path:
            existing = (self.product or {}).get("image_path") or ""
            if self.selected_image_path == existing and os.path.isfile(existing):
                stored_image_path = existing  # unchanged
            else:
                try:
                    stored_image_path = save_product_image(self.selected_image_path)
                except Exception as e:
                    messagebox.showerror("Image error", str(e), parent=self)
                    return

        payload = dict(
            name=name,
            description=self.desc_var.get().strip(),
            category=self.cat_var.get(),
            fabric=self.fabric_var.get(),
            size=self.size_var.get(),
            price=price,
            quantity=qty,
            image_path=stored_image_path,
        )

        try:
            if self.product:
                db.update_product(int(self.product["id"]), **payload)
            else:
                db.add_product(**payload)
        except Exception as e:
            messagebox.showerror("Database error", str(e), parent=self)
            return

        self.on_saved()
        self.destroy()
