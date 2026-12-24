"""Colours, fonts and small building blocks shared by every screen."""

from __future__ import annotations

import os
import subprocess
import sys
from functools import lru_cache
from tkinter import ttk

import customtkinter as ctk
from PIL import Image

import paths

BG = "#f3f5f9"
CARD = "#ffffff"
BORDER = "#e1e6ee"
TEXT = "#111827"
MUTED = "#5b6678"
NAVY = "#0f1b33"
NAVY_LIGHT = "#1d2c4d"
NAVY_TEXT = "#aab6cd"
BLUE = "#1d4ed8"
BLUE_DARK = "#1e40af"
BLUE_SOFT = "#e8eefc"
GREEN = "#15803d"
GREEN_DARK = "#166534"
AMBER = "#b45309"
RED = "#c02626"
RED_SOFT = "#fdecec"

SCROLL = "#cbd3df"

LOW_STOCK = 5  # fewer than this is shown as low


def font(size: int = 13, bold: bool = False) -> ctk.CTkFont:
    return ctk.CTkFont(family="Segoe UI", size=size, weight="bold" if bold else "normal")


def money(value: float) -> str:
    return f"{value:,.2f} EGP"


@lru_cache(maxsize=None)
def icon(name: str, size: int = 18, color: str = "#ffffff") -> ctk.CTkImage:
    mask = Image.open(paths.resource("assets", "icons", f"{name}.png")).convert("RGBA").getchannel("A")
    img = Image.new("RGBA", mask.size, color)
    img.putalpha(mask)
    return ctk.CTkImage(light_image=img, dark_image=img, size=(size, size))


def clear_icon_cache() -> None:
    """Icons belong to one window. Forget them when that window closes."""
    icon.cache_clear()


def fit(text: str, width: int, f: ctk.CTkFont) -> str:
    """Shorten text with ... so it never spills out of its box."""
    if f.measure(text) <= width:
        return text
    while text and f.measure(text + "...") > width:
        text = text[:-1]
    return text.rstrip() + "..."


def scroll_frame(parent) -> ctk.CTkScrollableFrame:
    return ctk.CTkScrollableFrame(parent, fg_color="transparent", corner_radius=0,
                                  scrollbar_button_color=SCROLL, scrollbar_button_hover_color="#aeb9c9")


def card(parent, **kw) -> ctk.CTkFrame:
    return ctk.CTkFrame(parent, **{"fg_color": CARD, "corner_radius": 12, "border_width": 1,
                                   "border_color": BORDER, **kw})


def label(parent, text: str = "", size: int = 13, bold: bool = False, color: str = TEXT, **kw) -> ctk.CTkLabel:
    return ctk.CTkLabel(parent, text=text, font=font(size, bold), text_color=color, **kw)


def button(parent, text: str, command, kind: str = "primary", icon_name: str | None = None,
           height: int = 38, **kw) -> ctk.CTkButton:
    styles = {
        "primary": dict(fg_color=BLUE, hover_color=BLUE_DARK, text_color="white"),
        "success": dict(fg_color=GREEN, hover_color=GREEN_DARK, text_color="white"),
        "plain": dict(fg_color=CARD, hover_color=BLUE_SOFT, text_color=TEXT, border_width=1, border_color=BORDER),
        "danger": dict(fg_color=CARD, hover_color=RED_SOFT, text_color=RED, border_width=1, border_color=BORDER),
    }
    style = {**styles[kind], **kw}
    img = icon(icon_name, 16, style["text_color"]) if icon_name else None
    return ctk.CTkButton(parent, text=text, command=command, image=img, height=height, corner_radius=8,
                         font=font(13, True), text_color_disabled="#dbe2ea" if kind in ("primary", "success") else "#a3acba",
                         **style)


def entry(parent, **kw) -> ctk.CTkEntry:
    return ctk.CTkEntry(parent, **{"height": 38, "corner_radius": 8, "border_width": 1, "border_color": "#c9d1dd",
                                   "fg_color": CARD, "text_color": TEXT, "font": font(13), **kw})


def dropdown(parent, values, variable, command=None, **kw) -> ctk.CTkOptionMenu:
    return ctk.CTkOptionMenu(parent, values=values, variable=variable, command=command, **{
        "height": 38, "corner_radius": 8, "font": font(13), "dropdown_font": font(13), "fg_color": BLUE_SOFT,
        "button_color": BLUE_SOFT, "button_hover_color": "#d6e0fa", "text_color": BLUE_DARK,
        "dropdown_fg_color": CARD, "dropdown_text_color": TEXT, "dropdown_hover_color": BLUE_SOFT, **kw})


class SearchBox(ctk.CTkFrame):
    """Search field with a real placeholder. Waits until typing pauses before searching."""

    def __init__(self, parent, placeholder: str, on_search, delay: int = 180):
        super().__init__(parent, fg_color=CARD, corner_radius=8, border_width=1, border_color="#c9d1dd", height=38)
        self._on_search, self._delay, self._job = on_search, delay, None
        ctk.CTkLabel(self, text="", image=icon("search", 16, MUTED), width=16).pack(side="left", padx=(12, 4), pady=4)
        # No textvariable here: with one, CustomTkinter never shows the placeholder.
        self.entry = ctk.CTkEntry(self, placeholder_text=placeholder, border_width=0, fg_color=CARD,
                                  text_color=TEXT, placeholder_text_color=MUTED, font=font(13), height=30)
        self.entry.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=3)
        self.entry.bind("<KeyRelease>", self._typed)
        self.entry.bind("<Escape>", lambda _e: self.set(""))
        self._last = ""

    def get(self) -> str:
        return self.entry.get().strip()

    def set(self, text: str) -> None:
        self.entry.delete(0, "end")
        if text:
            self.entry.insert(0, text)
        self._typed()

    def _typed(self, _event=None) -> None:
        if self.get() == self._last:
            return
        self._last = self.get()
        if self._job:
            self.after_cancel(self._job)
        self._job = self.after(self._delay, self._fire)

    def _fire(self) -> None:
        self._job = None
        self._on_search()


class Tiles(ctk.CTkFrame):
    """A row of figures, for example: Products 24, Low stock 3."""

    def __init__(self, parent, names: list[str]):
        super().__init__(parent, fg_color="transparent")
        self.values: dict[str, ctk.CTkLabel] = {}
        for i, name in enumerate(names):
            self.grid_columnconfigure(i, weight=1, uniform="tile")
            box = card(self)
            box.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 6, 0 if i == len(names) - 1 else 6))
            label(box, name, 12, color=MUTED, anchor="w").pack(fill="x", padx=16, pady=(12, 0))
            self.values[name] = label(box, "0", 22, True, anchor="w")
            self.values[name].pack(fill="x", padx=16, pady=(0, 12))

    def set(self, name: str, value: str, color: str = TEXT) -> None:
        self.values[name].configure(text=value, text_color=color)


def table(parent, columns: list[tuple[str, str, int, str]], stretch: str) -> ttk.Treeview:
    """A sortable-looking table. columns: (key, heading, width, anchor)."""
    scale = ctk.ScalingTracker.get_window_scaling(parent.winfo_toplevel())
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("POS.Treeview", rowheight=int(36 * scale), font=("Segoe UI", 11), background=CARD,
                    fieldbackground=CARD, foreground=TEXT, borderwidth=0, relief="flat")
    style.configure("POS.Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#eef1f6",
                    foreground=MUTED, relief="flat", padding=(int(4 * scale), int(8 * scale)))
    style.map("POS.Treeview.Heading", background=[("active", "#e3e8f0")])
    style.map("POS.Treeview", background=[("selected", "#d6e2fd")], foreground=[("selected", TEXT)])
    style.layout("POS.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    tree = ttk.Treeview(parent, columns=[c[0] for c in columns], show="headings", style="POS.Treeview",
                        selectmode="browse")
    for key, text, width, anchor in columns:
        tree.heading(key, text=text, anchor=anchor)
        tree.column(key, width=int(width * scale), minwidth=int(50 * scale), anchor=anchor, stretch=key == stretch)
    bar = ctk.CTkScrollbar(parent, command=tree.yview, button_color=SCROLL, button_hover_color="#aeb9c9")
    tree.configure(yscrollcommand=bar.set)
    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)
    tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
    bar.grid(row=0, column=1, sticky="ns", padx=(2, 6), pady=8)
    return tree


class Dialog(ctk.CTkToplevel):
    """A window that belongs to the app, centred over it. Escape closes it."""

    def __init__(self, master, title: str, width: int, height: int):
        super().__init__(master, fg_color=BG)
        self.withdraw()
        self.title(title)
        self.resizable(False, False)
        self.transient(master)
        self.update_idletasks()
        scale = ctk.ScalingTracker.get_window_scaling(self)
        height = min(height, int(self.winfo_screenheight() / scale) - 90)
        x = master.winfo_rootx() + max(0, (master.winfo_width() - int(width * scale)) // 2)
        y = max(10, master.winfo_rooty() + (master.winfo_height() - int(height * scale)) // 2 - 20)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.bind("<Escape>", lambda _e: self.destroy())
        self.deiconify()
        self.after(60, self._take_focus)
        if sys.platform == "win32":  # CustomTkinter puts its own icon on new windows after 200 ms
            self.after(260, self._set_icon)

    def _take_focus(self) -> None:
        if self.winfo_exists():
            self.lift()
            self.grab_set()
            self.focus_force()

    def _set_icon(self) -> None:
        if self.winfo_exists():
            self.iconbitmap(paths.resource("assets", "icon.ico"))


def open_file(path) -> None:
    """Open a file or folder with the program the computer uses for it."""
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    else:
        subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
