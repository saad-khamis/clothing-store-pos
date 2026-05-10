"""Offline desktop POS for a clothing store.

Run with:
    python main.py
"""

from __future__ import annotations

import os
import sys

import customtkinter as ctk

# Make sibling modules importable when launched from any cwd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import database as db  # noqa: E402
from ui.sales_screen import SalesScreen  # noqa: E402
from ui.inventory_screen import InventoryScreen  # noqa: E402


APP_TITLE = " M4 Store "


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title(APP_TITLE)
        self.geometry("1280x800")
        self.minsize(1100, 680)

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")

        self._build_layout()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        sidebar = ctk.CTkFrame(self, fg_color="#0f172a", width=200, corner_radius=0)
        sidebar.grid(row=0, column=0, sticky="nsw")
        sidebar.grid_propagate(False)

        ctk.CTkLabel(
            sidebar, text="🧥 4M", font=("Segoe UI", 22, "bold"), text_color="white",
        ).pack(pady=(20, 4), padx=20, anchor="w")
        ctk.CTkLabel(
            sidebar, text="4M Store", font=("Segoe UI", 11), text_color="#94a3b8",
        ).pack(padx=20, anchor="w")

        ctk.CTkFrame(sidebar, height=1, fg_color="#1e293b").pack(fill="x", pady=16, padx=12)

        self.nav_buttons: dict[str, ctk.CTkButton] = {}
        for key, label, icon in [("sales", "Sales", "🛒"), ("inventory", "Inventory", "📦")]:
            b = ctk.CTkButton(
                sidebar,
                text=f"  {icon}   {label}",
                anchor="w",
                height=42,
                corner_radius=8,
                fg_color="transparent",
                hover_color="#1e293b",
                text_color="white",
                font=("Segoe UI", 13),
                command=lambda k=key: self._show(k),
            )
            b.pack(fill="x", padx=12, pady=2)
            self.nav_buttons[key] = b

        # Footer info
        footer = ctk.CTkFrame(sidebar, fg_color="transparent")
        footer.pack(side="bottom", fill="x", padx=12, pady=12)
        ctk.CTkLabel(
            footer, text="Offline mode\nAll data saved locally",
            text_color="#64748b", font=("Segoe UI", 10), justify="left",
        ).pack(anchor="w")

        # Content area (the two screens, swapped via grid)
        self.container = ctk.CTkFrame(self, fg_color="#f1f5f9", corner_radius=0)
        self.container.grid(row=0, column=1, sticky="nsew")
        self.container.grid_rowconfigure(0, weight=1)
        self.container.grid_columnconfigure(0, weight=1)

        self.sales_screen = SalesScreen(self.container)
        self.inventory_screen = InventoryScreen(
            self.container, on_inventory_changed=self.sales_screen.refresh_products
        )
        self.sales_screen.grid(row=0, column=0, sticky="nsew")
        self.inventory_screen.grid(row=0, column=0, sticky="nsew")

        self._show("sales")

    def _show(self, key: str) -> None:
        if key == "sales":
            self.sales_screen.refresh_products()
            self.sales_screen.tkraise()
        else:
            self.inventory_screen.refresh()
            self.inventory_screen.tkraise()

        for k, btn in self.nav_buttons.items():
            btn.configure(fg_color="#1e293b" if k == key else "transparent")


def main() -> None:
    db.init_db()
    App().mainloop()


if __name__ == "__main__":
    main()
