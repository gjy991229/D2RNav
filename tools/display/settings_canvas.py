"""A single scrolling settings surface. Keep native dropdowns and color dialogs."""

import tkinter as tk
from dataclasses import dataclass
from typing import Callable, Optional
from tkinter import colorchooser, ttk

BG, CARD, TILE, LINE = "#101317", "#191d22", "#252b32", "#343a42"
FG, MUTE, GOLD = "#ebe8de", "#9da7b3", "#e7bd79"
FONT = "Microsoft YaHei UI"


@dataclass
class Control:
    key: str
    box: tuple
    activate: Callable
    reset: Optional[Callable] = None
    track: tuple = ()


class SettingsCanvas(tk.Canvas):
    def __init__(self, parent, editor, nw):
        super().__init__(parent, bg=CARD, highlightthickness=0, bd=0, takefocus=True)
        self.editor = editor
        self.nw = nw
        self.controls = {}
        self.combos = {}
        self.focus_key = self.drag = None
        self.width = 372
        self.bind("<Configure>", self._resize)
        self.bind("<Button-1>", self._press)
        self.bind("<Double-Button-1>", self._double)
        self.bind("<Button-3>", self._reset)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Motion>", self._cursor)
        self.bind("<FocusOut>", lambda _: self.delete("focus-ring"))
        self.bind("<FocusIn>", lambda _: self._focus_ring())
        for key in ("Tab", "Shift-Tab", "space", "Return", "Left", "Right", "Home", "End"):
            self.bind("<" + key + ">", self._keyboard)

    def _resize(self, event):
        if event.width > 1 and event.width != self.width:
            self.width = event.width
            self.editor.build()

    def begin(self):
        self.drag = None
        self.delete("all")
        self.controls.clear()
        self.y = 5
        self.left, self.right = 16, self.width - 16
        self.sliders = {}

    def finish(self):
        self.configure(scrollregion=(0, 0, self.width, self.y + 8))
        self._focus_ring()

    def _hit(self, event):
        y = self.canvasy(event.y)
        for item in self.controls.values():
            l, t, r, b = item.box
            if t <= y < b and l <= event.x < r:
                return item

    def _cursor(self, event):
        item = self._hit(event)
        cursor = "hand2" if item and not item.track else ""
        if cursor != self["cursor"]:
            self.configure(cursor=cursor)

    def _press(self, event):
        item = self._hit(event)
        if not item:
            return
        self.focus_set()
        self.focus_key = item.key
        self.delete("focus-ring")
        if item.track:
            if event.x <= item.track[1] + 7:
                self.drag = item
                self._motion(event)
        else:
            item.activate()

    def _double(self, event):
        item = self._hit(event)
        if item and item.track and event.x > item.track[1] + 7:
            item.reset()
        else:
            self._press(event)

    def _reset(self, event):
        item = self._hit(event)
        if item and item.reset:
            item.reset()

    def _motion(self, event):
        item = self.drag
        if item:
            x0, x1 = item.track
            lo, hi = self.nw.RANGES[item.key]
            fraction = min(1, max(0, (event.x - x0) / (x1 - x0)))
            item.activate(round(lo + fraction * (hi - lo)))

    def _release(self, event):
        if self.drag:
            self.drag = None
            self.editor.last = None

    def _focus_ring(self):
        self.delete("focus-ring")
        if self.focus_key in self.controls and self.tk.call("focus") == str(self):
            self.create_rectangle(
                *self.controls[self.focus_key].box, outline=GOLD, tags="focus-ring"
            )

    def _keyboard(self, event):
        keys = list(self.controls)
        item = self.controls.get(self.focus_key)
        if event.keysym == "Tab":
            step = -1 if event.state & 1 else 1
            pos = keys.index(self.focus_key) + step if item else (0 if step > 0 else len(keys) - 1)
            if not 0 <= pos < len(keys):
                self.focus_key = None
                return
            self.focus_key = keys[pos]
            _, t, _, b = self.controls[self.focus_key].box
            if t < self.canvasy(0) or b > self.canvasy(self.winfo_height()):
                self.yview_moveto(max(0, t - 8) / (self.y + 8))
        elif item and item.track:
            lo, hi = self.nw.RANGES[item.key]
            value = self.editor.s[item.key]
            value = {"Left": value - 1, "Right": value + 1, "Home": lo, "End": hi}.get(
                event.keysym, value
            )
            item.activate(min(hi, max(lo, value)))
        elif item and event.keysym in ("space", "Return"):
            item.activate()
        self._focus_ring()
        return "break"

    def _text(self, x, y, text, color=FG, size=13, bold=False, anchor="w", **opts):
        return self.create_text(
            x,
            y,
            text=text,
            fill=color,
            anchor=anchor,
            font=(FONT, -size, "bold" if bold else "normal"),
            **opts,
        )

    def _button(self, key, box, text, command, active=False, reset=None, left=False, tint=None):
        x, y, r, b = box
        self.create_rectangle(*box, fill="#483928" if active else TILE, outline="")
        self._text(
            x + 12 if left else (x + r) / 2,
            (y + b) / 2,
            text,
            tint or (GOLD if active else FG),
            13,
            True,
            "w" if left else "center",
        )
        self.controls[key] = Control(key, box, command, reset)

    def group(self, title):
        y = self.y + 20
        txt = self._text(self.left, y, title, GOLD, 13, True)
        self.create_line(self.bbox(txt)[2] + 12, y, self.right, y, fill=LINE)
        self.y += 36

    def hint(self, text):
        txt = self._text(
            self.left, self.y + 4, text, MUTE, 12, anchor="nw", width=self.right - self.left
        )
        self.y = self.bbox(txt)[3] + 6

    def action(self, key, text, command, anchor="center"):
        self._button(
            key, (self.left, self.y, self.right, self.y + 32), text, command, left=anchor == "w"
        )
        self.y += 40

    def presets(self):
        items = (("Prism", "全显"), ("Pulse", "词缀"), ("Crown", "王冠"), ("Off", "关闭"))
        width = (self.right - self.left) / len(items)
        for i, (key, title) in enumerate(items):
            x = self.left + i * width
            self._button(
                key,
                (x + 2, self.y, x + width - 2, self.y + 32),
                title,
                lambda k=key: self.editor.replace(self.nw.monster_profile(self.editor.s, k)),
            )
        self.y += 40

    def switch(self, k, title):
        y, x = self.y + 14, self.right - 34
        self._text(self.left, y, title)
        on = self.editor.s[k]
        self.create_line(
            x + 10, y, x + 24, y, fill=GOLD if on else "#3d464f", width=18, capstyle="round"
        )
        knob = x + (24 if on else 10)
        self.create_oval(knob - 6, y - 6, knob + 6, y + 6, fill=BG if on else MUTE, outline="")
        self.controls[k] = Control(
            k,
            (self.left, self.y, self.right, self.y + 28),
            lambda: self.editor.set(k, not self.editor.s[k], True),
        )
        self.y += 28

    def slide(self, k, title, suffix=""):
        y = self.y + 15
        x0, x1 = self.right - 224, self.right - 66
        self._text(self.left, y, title)
        self.create_line(x0, y, x1, y, width=6, fill=LINE)
        knob = self.create_rectangle(0, 0, 0, 0, fill=GOLD, outline="")
        text = self._text(self.right, y, "", GOLD, 12, anchor="e")
        self.sliders[k] = (knob, text, y, x0, x1, suffix)
        self.sync_slider(k)
        self.controls[k] = Control(
            k,
            (x0 - 8, self.y, self.right, self.y + 30),
            lambda value: self.editor.set(k, value),
            lambda: self.editor.set(k, self.nw.DEFAULT[k]),
            (x0, x1),
        )
        self.y += 30

    def sync_slider(self, k):
        if k not in self.sliders:
            return
        knob, text, y, x0, x1, suffix = self.sliders[k]
        lo, hi = self.nw.RANGES[k]
        value = self.editor.s[k]
        x = round(x0 + (x1 - x0) * (value - lo) / (hi - lo))
        self.coords(knob, x - 7, y - 4, x + 7, y + 4)
        self.itemconfigure(text, text=str(value) + suffix)

    def color(self, k, title):
        value = self.editor.s[k]
        self._text(self.left, self.y + 16, title)
        self.create_rectangle(
            self.right - 125, self.y + 6, self.right - 100, self.y + 26, fill=value, outline=""
        )

        def choose():
            new = colorchooser.askcolor(self.editor.s[k], parent=self.editor.root)[1]
            if new:
                self.editor.set(k, new.upper(), True)

        self._button(
            k,
            (self.right - 94, self.y, self.right, self.y + 32),
            value,
            choose,
            reset=lambda: self.editor.set(k, self.nw.DEFAULT[k], True),
        )
        self.controls[k].box = (self.right - 125, self.y, self.right, self.y + 32)
        self.y += 40

    def filter_bits(self, key):
        labels = self.nw.FILTERS[key]
        width = (self.right - self.left) / len(labels)
        for i, text in enumerate(labels):
            bit = 1 << i
            name = f"{key}.{i}"
            x = self.left + i * width
            self._button(
                "bit." + name,
                (x + 1, self.y, x + width - 1, self.y + 26),
                text,
                lambda m=bit: self.editor.set(key, self.editor.s[key] ^ m, True),
                active=self.editor.s[key] & bit,
            )
            value = self.editor.s["signalColors"].get(name)
            self._button(
                name,
                (x + 1, self.y + 32, x + width - 1, self.y + 58),
                "━━" if value else "默认",
                lambda n=name: self._signal(n),
                reset=lambda n=name: self._signal(n, True),
                tint=value or MUTE,
            )
        self.y += 66

    def _signal(self, name, reset=False):
        colors = self.editor.s["signalColors"].copy()
        if reset:
            colors.pop(name, None)
        else:
            value = colorchooser.askcolor(colors.get(name, GOLD), parent=self.editor.root)[1]
            if not value:
                return
            colors[name] = value.upper()
        self.editor.set("signalColors", colors, True)

    def pick(self, key, title, choices, preview=False):
        self._text(self.left, self.y + 14, title)
        if key not in self.combos:
            cb = ttk.Combobox(
                self, state="readonly", values=list(choices.values()), font=(FONT, -13)
            )

            def select(_):
                value = list(choices)[cb.current()]
                if preview:
                    setattr(self.editor, key, value)
                    self.editor.schedule()
                else:
                    self.editor.set(key, value)

            cb.bind("<<ComboboxSelected>>", select)
            self.combos[key] = cb
        cb = self.combos[key]
        current = getattr(self.editor, key) if preview else self.editor.s[key]
        cb.current(list(choices).index(current) if current in choices else 0)
        self.create_window(self.right, self.y + 14, window=cb, anchor="e", width=151)
        self.y += 34
