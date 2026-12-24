"""4M Store: offline point of sale and inventory for a clothing store.

Run from source with:  python main.py
"""

from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from tkinter import filedialog, messagebox

import customtkinter as ctk

import database as db
import paths
from ui import theme as t
from ui.history_screen import HistoryScreen
from ui.inventory_screen import InventoryScreen
from ui.sales_screen import SalesScreen
from version import VERSION


class App(ctk.CTk):
    def __init__(self):
        super().__init__(fg_color=t.BG)
        t.clear_icon_cache()
        self.title("4M Store")
        width = min(1360, int(self.winfo_screenwidth() / self._get_window_scaling()) - 40)
        height = min(820, int(self.winfo_screenheight() / self._get_window_scaling()) - 90)
        self.geometry(f"{width}x{height}+20+10")
        self.minsize(1060, 620)
        if sys.platform == "win32":
            self.iconbitmap(paths.resource("assets", "icon.ico"))
        self.current = ""
        self._build_layout()
        self.bind_all("<Control-f>", lambda _e: self._focus_search())

    def _build_layout(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        side = ctk.CTkFrame(self, fg_color=t.NAVY, width=200, corner_radius=0)
        side.grid(row=0, column=0, sticky="nsw")
        side.pack_propagate(False)
        brand = ctk.CTkFrame(side, fg_color="transparent")
        brand.pack(fill="x", padx=18, pady=(22, 26))
        logo = ctk.CTkFrame(brand, width=40, height=40, corner_radius=10, fg_color=t.BLUE)
        logo.pack(side="left")
        logo.pack_propagate(False)
        t.label(logo, "4M", 15, True, "white").pack(expand=True)
        t.label(brand, "4M Store", 17, True, "white").pack(side="left", padx=12)

        self.nav: dict[str, ctk.CTkButton] = {}
        for key, text, icon in (("sales", "New Sale", "shopping-cart"), ("inventory", "Inventory", "package"),
                                ("history", "Sales", "receipt-text")):
            self.nav[key] = ctk.CTkButton(
                side, text=f"  {text}", image=t.icon(icon, 19, "#ffffff"), anchor="w", height=44, corner_radius=9,
                fg_color="transparent", hover_color=t.NAVY_LIGHT, text_color="white", font=t.font(14),
                command=lambda k=key: self.show(k))
            self.nav[key].pack(fill="x", padx=12, pady=2)

        t.label(side, f"Version {VERSION}", 11, color=t.NAVY_TEXT).pack(side="bottom", anchor="w", padx=20, pady=(0, 16))
        t.label(side, "Works offline.\nData stays on this PC.", 12, color=t.NAVY_TEXT, justify="left").pack(
            side="bottom", anchor="w", padx=20, pady=(0, 4))
        ctk.CTkButton(side, text="  Data Folder", image=t.icon("folder-open", 16, t.NAVY_TEXT), anchor="w", height=36,
                      corner_radius=9, fg_color="transparent", hover_color=t.NAVY_LIGHT, text_color=t.NAVY_TEXT,
                      font=t.font(12), command=lambda: t.open_file(paths.data_dir())).pack(
            side="bottom", fill="x", padx=12, pady=(0, 10))

        holder = ctk.CTkFrame(self, fg_color=t.BG, corner_radius=0)
        holder.grid(row=0, column=1, sticky="nsew")
        holder.grid_rowconfigure(0, weight=1)
        holder.grid_columnconfigure(0, weight=1)
        self.history_screen = HistoryScreen(holder)
        self.sales_screen = SalesScreen(holder, on_add_product=self._add_first_product)
        self.inventory_screen = InventoryScreen(holder)
        self.screens = {"sales": self.sales_screen, "inventory": self.inventory_screen, "history": self.history_screen}
        for screen in self.screens.values():
            screen.grid(row=0, column=0, sticky="nsew")
        self.show("sales")

    def show(self, key: str) -> None:
        self.current = key
        for k, b in self.nav.items():
            b.configure(fg_color=t.BLUE if k == key else "transparent",
                        hover_color=t.BLUE if k == key else t.NAVY_LIGHT)
        self.screens[key].tkraise()
        self.update_idletasks()
        self.screens[key].refresh()

    def _add_first_product(self) -> None:
        self.show("inventory")
        self.inventory_screen.add()

    def _focus_search(self) -> None:
        search = getattr(self.screens[self.current], "search", None)
        if search is not None and self.grab_current() is None:
            search.entry.focus_set()

    def report_callback_exception(self, exc, value, tb) -> None:
        """An installed app has no console, so write errors to the log and tell the user."""
        logging.error("Unexpected error", exc_info=(exc, value, tb))
        messagebox.showerror("Something went wrong",
                             f"{value}\n\nYour saved data is safe. Details are in:\n{paths.log_path()}")

    def offer_import(self) -> None:
        """First start of the installed app: bring in the data of the older version."""
        if not messagebox.askyesno(
                "Welcome to 4M Store",
                "Did you use the older version on this computer?\n\n"
                "Choose Yes to bring in its products, photos, sales and invoices.", parent=self):
            return
        folder = filedialog.askdirectory(parent=self, title="Choose the old app folder (the one with main.py)")
        if not folder:
            return
        try:
            result = db.import_old_data(folder)
        except (ValueError, OSError) as exc:
            messagebox.showerror("Nothing was imported", str(exc), parent=self)
            return
        self.show("sales")
        messagebox.showinfo("Done", f"Imported {result['products']} products and {result['sales']} sales.\n\n"
                            "The old folder was not changed.", parent=self)


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[RotatingFileHandler(paths.log_path(), maxBytes=500_000, backupCount=1, encoding="utf-8")])


def main() -> int:
    if "--self-test" in sys.argv:
        from self_test import run
        return run()

    setup_logging()
    ctk.set_appearance_mode("light")
    try:
        db.init_db()
        problems = db.check_database()
        if not problems:
            db.backup_today()
    except Exception as exc:
        logging.exception("The database could not be opened")
        problems = [str(exc)]
        app = ctk.CTk()
        app.withdraw()
        messagebox.showerror("4M Store cannot open its data",
                             f"{exc}\n\nDaily copies of your data are in:\n{paths.backups_dir()}")
        return 1
    for problem in problems:
        logging.warning("Database check: %s", problem)

    app = App()
    if problems:
        app.after(400, lambda: messagebox.showwarning(
            "Check your data", "The app found a problem in its data:\n\n" + "\n".join(problems) +
            f"\n\nDaily copies are in:\n{paths.backups_dir()}", parent=app))
    elif paths.FROZEN and db.is_empty():
        app.after(500, app.offer_import)
    app.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
