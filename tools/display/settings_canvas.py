"""A single scrolling settings surface. Keep native dropdowns and color dialogs."""

import tkinter as tk
from dataclasses import dataclass
from tkinter import colorchooser, ttk
from typing import Callable, Optional

from tools.display.editor_i18n import tr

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
        self.entry = self.pending_edit = self.input_item = None
        self.width = 372
        self.bind("<Configure>", self._resize)
        self.bind("<Button-1>", self._press)
        self.bind("<Double-Button-1>", self._double)
        self.bind("<Button-3>", self._reset)
        self.bind("<B1-Motion>", self._motion)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Motion>", self._cursor)
        self.bind("<Leave>", lambda _: self._show_help(None))
        self.bind("<KeyPress>", self._start_typing)
        self.bind("<FocusOut>", lambda _: self.delete("focus-ring"))
        self.bind("<FocusIn>", lambda _: self._focus_ring())
        for key in ("Tab", "Shift-Tab", "space", "Return", "F2", "Left", "Right", "Home", "End"):
            self.bind("<" + key + ">", self._keyboard)

    def _resize(self, event):
        if event.width > 1 and event.width != self.width:
            self.width = event.width
            self.editor.build()

    def begin(self):
        self._cancel_input()
        self._show_help(None)
        self.drag = None
        self.delete("all")
        self.controls.clear()
        self.y = 5
        self.left, self.right = 16, self.width - 16
        self.sliders = {}
        self.sections = {}
        self.advanced_sections = set()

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
        self._show_help(item)
        cursor = ("hand2" if not item.track else "xterm" if event.x > item.track[1]+7
                  else "sb_h_double_arrow") if item else ""
        if cursor != self["cursor"]:
            self.configure(cursor=cursor)

    def _show_help(self, item):
        key = item.key if item and item.track else None
        if key == getattr(self, "help_key", None):
            return
        self.help_key = key
        if key:
            lo, hi = self.nw.RANGES[key]
            message = tr("范围 {lo}–{hi} · 默认 {value} · 双击数值还原",
                         lo=lo, hi=hi, value=self._default(key))
        else:
            message = tr("点击数值输入，回车确认。右键还原单项。")
        self.editor.help.configure(text=message)

    def _start_typing(self, event):
        item = self.controls.get(self.focus_key)
        if item and item.track and event.char and event.char in "-0123456789":
            self.edit_value(item)
            self.entry.delete(0, "end")
            self.entry.insert(0, event.char)
            return "break"

    def _press(self, event):
        if not self.commit_input():
            return
        self._cancel_input()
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
                # Let the existing double-click reset take precedence.
                self.pending_edit = self.after(320, lambda: self.edit_value(item))
        else:
            item.activate()

    def _double(self, event):
        self._cancel_input()
        item = self._hit(event)
        if item and item.track and event.x > item.track[1] + 7:
            self._restore(item)
        else:
            self._press(event)

    def _reset(self, event):
        self._cancel_input()
        item = self._hit(event)
        if item and item.reset:
            self._restore(item)

    def _restore(self, item):
        self.editor.last = None
        item.reset()
        self.editor.last = None

    def _cancel_input(self):
        if self.pending_edit is not None:
            self.after_cancel(self.pending_edit)
            self.pending_edit = None
        if self.entry is not None:
            entry, self.entry = self.entry, None
            self.input_item = None
            self.delete("number-input")
            entry.destroy()

    def edit_value(self, item):
        self._cancel_input()
        self.input_item = item
        lo, hi = self.nw.RANGES[item.key]
        _, top, right, bottom = item.box
        self.entry = field = tk.Entry(self, font=(FONT, -13), justify="center",
                                      fg=FG, bg=BG, insertbackground=FG, bd=0,
                                      highlightthickness=1, highlightcolor=GOLD)
        field.insert(0, str(self.editor.s[item.key]))
        field.select_range(0, "end")
        y = (top + bottom) / 2
        self.create_rectangle(item.track[0]-7, top, right, bottom, fill=CARD,
                              outline="", tags="number-input")
        self._text(right-76, y, f"{lo} – {hi}", MUTE, 12, anchor="e", tags="number-input")
        self.create_window(right, y, window=field, width=66, height=24,
                           anchor="e", tags="number-input")

        field.bind("<Return>", self._confirm)
        field.bind("<KP_Enter>", self._confirm)
        field.bind("<Escape>", self._escape)
        field.bind("<Button-3>", lambda _: self._reset_input(item))
        field.bind("<FocusOut>", self._leave_input)
        field.focus_set()

    def commit_input(self):
        if self.entry is None:
            return True
        item = self.input_item
        lo, hi = self.nw.RANGES[item.key]
        try:
            value = int(self.entry.get())
            if not lo <= value <= hi:
                raise ValueError
        except ValueError:
            self.entry.configure(highlightcolor="#ff998b")
            self.entry.select_range(0, "end")
            self.bell()
            return False
        self._cancel_input()
        self.editor.last = None
        item.activate(value)
        self.editor.last = None
        return True

    def _leave_input(self, event):
        if event.widget is self.entry and not self.commit_input():
            self._cancel_input()

    def _escape(self, _):
        self._cancel_input()
        self.focus_set()
        return "break"

    def _confirm(self, _):
        if self.commit_input():
            self.focus_set()
        return "break"

    def _reset_input(self, item):
        self._cancel_input()
        self._restore(item)
        self.focus_set()
        return "break"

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
            if event.keysym in ("Return", "F2"):
                self.edit_value(item)
                return "break"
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
            text=tr(text),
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
            11 if r-x < 100 and len(tr(text)) > 10 else 13,
            True,
            "w" if left else "center",
        )
        self.controls[key] = Control(key, box, command, reset)

    def group(self, title):
        self.sections[title] = self.y
        y = self.y + 20
        txt = self._text(self.left, y, title, GOLD, 13, True)
        self.create_line(self.bbox(txt)[2] + 12, y, self.right, y, fill=LINE)
        self.y += 36

    def hint(self, text, **opts):
        txt = self._text(
            self.left, self.y + 4, text, MUTE, 12, anchor="nw", width=self.right - self.left, **opts
        )
        self.y = self.bbox(txt)[3] + 6

    def action(self, key, text, command, anchor="center"):
        self._button(
            key, (self.left, self.y, self.right, self.y + 32), text, command, left=anchor == "w"
        )
        self.y += 40

    def disclosure(self, key, opened, toggle, restore):
        self.sections[key] = self.y
        self.advanced_sections.add(key)
        end = self.right - 78 if opened else self.right
        self._button(key, (self.left, self.y, end, self.y + 32),
                     ("−   " if opened else "+   ") + tr(key), toggle, opened, left=True)
        if opened:
            self._button("restore." + key, (end+4, self.y, self.right, self.y+32),
                         "还原", restore)
        self.y += 38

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
            lambda: self.editor.set(k, self._default(k), True),
        )
        self.y += 28

    def _default(self, key):
        s = self.editor.s
        return self.nw.editor_defaults(s["language"], s["mode"])[key]

    def slide(self, k, title, suffix=""):
        y = self.y + 17
        x0, x1 = self.left + 158, self.right - 78
        caption = self._text(self.left, y, title)
        x0 = max(x0, self.bbox(caption)[2]+14)
        self.create_line(x0, y, x1, y, width=4, fill=LINE)
        filled = self.create_line(x0, y, x0, y, width=4, fill="#967748")
        knob = self.create_rectangle(0, 0, 0, 0, fill=GOLD, outline="")
        self.create_rectangle(x1+13, y-12, self.right, y+12, fill=TILE, outline="")
        text = self._text(self.right-32, y, "", GOLD, 12, anchor="center")
        self.sliders[k] = (knob, text, y, x0, x1, tr(suffix), filled)
        self.sync_slider(k)
        self.controls[k] = Control(
            k,
            (x0 - 8, self.y, self.right, self.y + 34),
            lambda value: self.editor.set(k, value),
            lambda: self.editor.set(k, self._default(k)),
            (x0, x1),
        )
        self.y += 34

    def sync_slider(self, k):
        if k not in self.sliders:
            return
        knob, text, y, x0, x1, suffix, filled = self.sliders[k]
        lo, hi = self.nw.RANGES[k]
        value = self.editor.s[k]
        x = round(x0 + (x1 - x0) * (value - lo) / (hi - lo))
        self.coords(filled, x0, y, x, y)
        self.coords(knob, x - 5, y - 6, x + 5, y + 6)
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
            reset=lambda: self.editor.set(k, self._default(k), True),
        )
        self.controls[k].box = (self.right - 125, self.y, self.right, self.y + 32)
        self.y += 40

    def filter_bits(self, key):
        labels = self.nw.FILTERS[key]
        mask = (1 << len(labels)) - 1
        width = (self.right - self.left) / 3
        for i, (text, value) in enumerate((("全选", mask), ("清空", 0), ("反选", mask ^ self.editor.s[key]))):
            x = self.left + i * width
            self._button(f"{key}.mask{i}", (x+1, self.y, x+width-1, self.y+24), text,
                         lambda v=value: self.editor.set(key, v, True), tint=MUTE)
        self.y += 28
        for i, text in enumerate(labels):
            bit = 1 << i
            name = f"{key}.{i}"
            x = self.left + (i % 3) * width
            y = self.y + (i // 3) * 32
            self._button(
                "bit." + name,
                (x + 1, y, x + width - 31, y + 28),
                text,
                lambda m=bit: self.editor.set(key, self.editor.s[key] ^ m, True),
                active=self.editor.s[key] & bit,
                reset=lambda m=bit: self.editor.set(key, self.editor.s[key] | m, True),
            )
            value = self.editor.s["signalColors"].get(name)
            self._button(
                name,
                (x + width - 30, y, x + width - 1, y + 28),
                "■" if value else "◇",
                lambda n=name: self._signal(n),
                reset=lambda n=name: self._signal(n, True),
                tint=value or MUTE,
            )
        self.y += ((len(labels)+2)//3)*32 + 6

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
                self, state="readonly", values=[tr(v) for v in choices.values()], font=(FONT, -13)
            )

            def select(_):
                value = list(choices)[cb.current()]
                if preview:
                    setattr(self.editor, key, value)
                    self.editor.schedule()
                else:
                    self.editor.set(key, value)

            cb.bind("<<ComboboxSelected>>", select)
            cb.bind("<MouseWheel>", self.editor.wheel)

            def reset(_):
                if preview:
                    setattr(self.editor, key, None)
                    cb.current(0)
                    self.editor.schedule()
                else:
                    self.editor.set(key, self._default(key), True)
                return "break"
            cb.bind("<Button-3>", reset)
            self.combos[key] = cb
        cb = self.combos[key]
        current = getattr(self.editor, key) if preview else self.editor.s[key]
        if current in choices:
            cb.current(list(choices).index(current))
        else:
            cb.set(tr("字体不可用"))
        self.create_window(self.right, self.y + 14, window=cb, anchor="e", width=151)
        self.y += 34
