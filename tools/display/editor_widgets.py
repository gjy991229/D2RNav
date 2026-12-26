"""Shared controls and compass for the integrated desktop windows."""
import tkinter as tk

from tools.display.editor_i18n import tr
from tools.display.settings_canvas import BG, FG, FONT, GOLD, LINE, TILE


def frame(parent, bg=None, **kw):
    return tk.Frame(parent, bg=bg or parent["bg"], **kw)


def label(parent, text, fg=FG, size=13, bold=False, **kw):
    return tk.Label(
        parent,
        text=tr(text),
        fg=fg,
        bg=parent["bg"],
        font=(FONT, -size, "bold" if bold else "normal"),
        bd=0,
        **kw,
    )


def button(parent, text, cmd, primary=False, **kw):
    return tk.Button(
        parent,
        text=tr(text),
        command=cmd,
        font=(FONT, -13, "bold" if primary else "normal"),
        fg=BG if primary else FG,
        bg=GOLD if primary else TILE,
        activebackground="#f0cd92" if primary else LINE,
        activeforeground=BG if primary else GOLD,
        relief="flat",
        bd=0,
        highlightthickness=0,
        padx=kw.pop("padx", 12),
        pady=kw.pop("pady", 7),
        cursor="hand2",
        **kw,
    )


def line(parent):
    frame(parent, LINE, height=1).pack(fill="x")


def compass(parent, size=36):
    logo = tk.Canvas(parent, width=size, height=size, highlightthickness=0, bg=parent["bg"])
    logo.create_oval(3, 3, 33, 33, outline=GOLD, width=max(1, size//32))
    logo.create_polygon(28, 6, 22, 22, 7, 29, 14, 14, fill=GOLD)
    logo.create_oval(15, 15, 21, 21, fill=parent["bg"], outline="")
    logo.scale("all", 0, 0, size/36, size/36)
    return logo
