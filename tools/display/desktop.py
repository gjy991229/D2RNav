"""D2RNav integrated desktop editor. No legacy standalone export mode."""

import ctypes
import json
import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

from PIL import ImageTk
from scripts.wayfinder.mod_metadata import GAME_BUILD

if __package__:
    from . import grid_preview
    from . import navwatch as nw
else:
    import grid_preview
    import navwatch as nw

import desktop_targets as targets

BG = "#101317"
CARD = "#191d22"
TILE = "#252b32"
LINE = "#343a42"
FG = "#ebe8de"
MUTE = "#9da7b3"
GOLD = "#e7bd79"
GREEN = "#87d6b6"
FONT = "Microsoft YaHei UI"


def frame(parent, bg=None, **kw):
    return tk.Frame(parent, bg=bg or parent["bg"], **kw)


def label(parent, text, fg=FG, size=13, bold=False, **kw):
    return tk.Label(
        parent,
        text=text,
        fg=fg,
        bg=parent["bg"],
        font=(FONT, -size, "bold" if bold else "normal"),
        bd=0,
        **kw,
    )


def button(parent, text, cmd, primary=False, **kw):
    return tk.Button(
        parent,
        text=text,
        command=cmd,
        font=(FONT, -13, "bold" if primary else "normal"),
        fg=BG if primary else FG,
        bg=GOLD if primary else TILE,
        activebackground="#f0cd92" if primary else LINE,
        activeforeground=BG if primary else GOLD,
        relief="flat",
        bd=0,
        highlightthickness=0,
        padx=12,
        pady=7,
        cursor="hand2",
        **kw,
    )


def line(parent):
    frame(parent, LINE, height=1).pack(fill="x")


class Editor:
    def __init__(self, root):
        self.root = root
        root.title("D2RNav  /  MOD 编辑器")
        root.configure(bg=BG)
        root.geometry(
            f"{min(1450, root.winfo_screenwidth() - 40)}x{min(906, root.winfo_screenheight() - 88)}"
        )
        root.minsize(988, 625)
        icon = nw.ASSETS / "app.ico"
        if icon.exists():
            root.iconbitmap(str(icon))
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(
            "Vertical.TScrollbar",
            troughcolor=CARD,
            background=LINE,
            arrowcolor=MUTE,
            borderwidth=0,
            arrowsize=12,
        )
        style.configure(
            "TCombobox",
            fieldbackground=TILE,
            background=TILE,
            arrowcolor=GOLD,
            foreground=FG,
            bordercolor=LINE,
            padding=5,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", TILE)],
            foreground=[("readonly", FG)],
            selectbackground=[("readonly", TILE)],
            selectforeground=[("readonly", FG)],
        )
        root.option_add("*TCombobox*Listbox.font", (FONT, -13))
        self.s = deepcopy(nw.DEFAULT)
        self.past = []
        self.future = []
        self.active = "布局"
        self.focus = None
        self.job = None
        self.last = None
        self.pool = ThreadPoolExecutor(1)
        self.map_on = True
        self.guide = True
        self.home = "center"
        self.asset = None
        self.scheduled = None
        top = frame(root, CARD)
        top.pack(fill="x")
        title = frame(top)
        title.pack(side="left", padx=19, pady=14)
        logo = tk.Canvas(title, width=36, height=36, highlightthickness=0, bg=CARD)
        logo.pack(side="left", padx=(0, 10))
        logo.create_oval(3, 3, 33, 33, outline=GOLD)
        logo.create_polygon(28, 6, 22, 22, 7, 29, 14, 14, fill=GOLD)
        logo.create_oval(15, 15, 21, 21, fill=CARD, outline="")
        label(title, "D2RNav", FG, 21, True).pack(side="left")
        label(title, "  /  整合版编辑器", MUTE, 13).pack(side="left")
        label(title, "  3.1.0  ", GOLD, 11).pack(side="left", padx=8)
        self.export_button = button(top, "  导出 D2RNav  ", self.export, True)
        self.export_button.pack(side="right", padx=(10, 20))
        for title, cmd in [
            ("保存配置", self.save),
            ("导入配置", self.load),
            ("重置", self.reset),
        ]:
            button(top, title, cmd).pack(side="right", padx=3)
        line(root)
        foot = frame(root, CARD)
        foot.pack(side="bottom", fill="x")
        self.status = label(foot, f"游戏版本 {GAME_BUILD}  ·  仅输出松散目录", GREEN, 12)
        self.status.pack(side="left", padx=18, pady=9)
        label(foot, "-mod D2RNav -txt", GOLD, 13, True).pack(side="right", padx=20)
        button(foot, "复制启动参数", self.copy).pack(side="right")
        main = frame(root)
        main.pack(expand=True, fill="both", padx=15, pady=14)
        sidebar = frame(main, CARD, width=388)
        sidebar.pack(side="right", fill="y")
        sidebar.pack_propagate(False)
        tabs = frame(sidebar)
        tabs.pack(fill="x", padx=9, pady=(10, 8))
        self.tabs = {}
        for title in ["布局", "导航", "怪物", "目标管理"]:
            b = button(tabs, title, lambda t=title: self.tab(t))
            b.pack(side="left", padx=2, fill="x", expand=True)
            self.tabs[title] = b
        self.scroll = tk.Canvas(sidebar, bg=CARD, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(sidebar, orient="vertical", command=self.scroll.yview)
        self.scroll.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.scroll.pack(fill="both", expand=True)
        self.form = frame(self.scroll, CARD)
        self.form_id = self.scroll.create_window((0, 0), anchor="nw", window=self.form)
        self.form.bind(
            "<Configure>",
            lambda _: self.scroll.configure(scrollregion=self.scroll.bbox("all")),
        )
        self.scroll.bind(
            "<Configure>",
            lambda e: self.scroll.itemconfigure(self.form_id, width=e.width),
        )
        root.bind("<MouseWheel>", self.wheel)
        left = frame(main)
        left.pack(side="left", fill="both", expand=True, padx=(0, 14))
        bar = frame(left)
        bar.pack(fill="x", pady=(0, 10))
        self.modes = {}
        for key, name in nw.MODES.items():
            b = button(bar, name, lambda k=key: self.set("mode", k, True))
            b.pack(side="left", padx=(0, 4))
            self.modes[key] = b
        self.lang = ttk.Combobox(
            bar,
            values=list(nw.LANGS.values()),
            state="readonly",
            font=(FONT, -13),
            width=10,
        )
        self.lang.pack(side="right")
        self.lang.bind("<<ComboboxSelected>>", self.change_lang)
        label(bar, "游戏文字", MUTE, 12).pack(side="right", padx=9)
        board = frame(left, CARD)
        board.pack(fill="both", expand=True)
        row = frame(board)
        row.pack(fill="x", pady=13, padx=14)
        label(row, "布局预览", FG, 14, True).pack(side="left")
        self.dim = label(row, "", MUTE, 12)
        self.dim.pack(side="left", padx=8)
        self.guides = button(row, "辅助线", self.toggle_guides)
        self.guides.pack(side="right")
        self.home_buttons = {}
        for k, n in reversed(list(nw.SIDES.items()) + [("off", "关图")]):
            b = button(row, n, lambda key=k: self.view(key))
            b.pack(side="right", padx=(0, 3))
            self.home_buttons[k] = b
        self.canvas = tk.Canvas(board, bg="#090d11", bd=0, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=12)
        self.canvas.bind("<Configure>", lambda _: self.schedule())
        self.canvas.bind("<Button-1>", self.move)
        self.canvas.bind("<B1-Motion>", self.move)
        self.guide_text = label(board, "", MUTE, 12, anchor="w")
        self.guide_text.pack(fill="x", padx=16, pady=(12, 5))
        label(
            board, "示意画面  ·  辅助线和底部占位不会写入游戏", MUTE, 11, anchor="w"
        ).pack(fill="x", padx=16, pady=(0, 14))
        lower = frame(left)
        lower.pack(fill="x", pady=(12, 0))
        button(lower, "撤销", lambda: self.history(False)).pack(side="left")
        button(lower, "重做", lambda: self.history(True)).pack(side="left", padx=6)
        self.summary = label(lower, "", MUTE, 12)
        self.summary.pack(side="right")
        root.bind("<Control-z>", lambda e: self.history(False))
        root.bind("<Control-y>", lambda e: self.history(True))
        root.bind("<Control-s>", lambda e: self.save())
        root.bind("<Control-o>", lambda e: self.load())
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.report_callback_exception = lambda typ, e, tb: messagebox.showerror(
            "编辑失败", str(e), parent=root
        )
        self.tab("布局")

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append("-mod D2RNav -txt")
        self.status.configure(text="已复制启动参数", fg=GREEN)

    def close(self):
        if self.job and not self.job.done():
            return
        self.pool.shutdown()
        self.root.destroy()

    def wheel(self, e):
        if (
            e.x_root >= self.scroll.winfo_rootx()
            and self.form.winfo_height() > self.scroll.winfo_height()
        ):
            self.scroll.yview_scroll(-int(e.delta / 120) * 3, "units")

    def history(self, redo):
        src, dest = (self.future, self.past) if redo else (self.past, self.future)
        if src:
            dest.append(self.s)
            self.s = src.pop()
            self.last = None
            self.build()

    def set(self, k, val, refresh=False):
        if self.s[k] == val:
            return
        if (
            k in ("labels", "arrows")
            and not val
            and not self.s["arrows" if k == "labels" else "labels"]
        ):
            self.status.configure(text="导航标记和文字至少开启一项", fg=GOLD)
            return
        if self.last != k or k not in nw.RANGES:
            self.past.append(deepcopy(self.s))
            self.past = self.past[-80:]
        self.last = k
        self.future.clear()
        self.s[k] = val
        if refresh:
            self.build()
        self.schedule()

    def change_lang(self, _):
        lang = list(nw.LANGS)[self.lang.current()]
        locale = "sgCN" if lang == "zhCN" else lang
        if self.s["language"] == lang and not self.s["navLocale"]:
            return
        draft = self.target_style()
        try:
            targets.switch_language(draft, locale)
        except ValueError as exc:
            self.lang.set(nw.LANGS[self.s["language"]])
            messagebox.showerror("切换语言", str(exc), parent=self.root)
            return
        self.accept_targets(draft)

    def target_style(self):
        s = self.s
        return deepcopy(
            dict(
                mode=s["mode"],
                locale=s["navLocale"]
                or ("sgCN" if s["language"] == "zhCN" else s["language"]),
                labels=s["renames"],
                labelsByLocale=s["labelsByLocale"],
                colors=s["targetColors"],
                hidden=s["hidden"],
                normal=s["normalColor"],
                boss=s["goalColor"],
                quest=s["goalColor"],
                waypoint=s["waypointColor"],
                font=s["font"],
                previousFont="",
            )
        )

    def accept_targets(self, draft):
        locale = draft["locale"]
        lang = {"sgCN": "zhCN", "enUS": "enUS", "koKR": "koKR"}.get(locale, "zhCN")
        updated = self.s | dict(
            language=lang,
            navLocale="" if locale in ("sgCN", "enUS", "koKR") else locale,
            labelsByLocale=draft["labelsByLocale"],
            renames=draft["labels"],
            hidden=draft["hidden"],
            targetColors=draft["colors"],
            font="auto" if draft["font"] == "malgun" else draft["font"],
        )
        self.replace(nw.settings(updated))

    def replace(self, new):
        self.past.append(self.s)
        self.future = []
        self.s = new
        self.last = None
        self.focus = None
        self.build()

    def reset(self):
        if messagebox.askyesno(
            "重置配置", "恢复所有设置和目标名称？可撤销。", parent=self.root
        ):
            self.replace(deepcopy(nw.DEFAULT))

    def load(self):
        path = filedialog.askopenfilename(
            parent=self.root, filetypes=[("D2RNav 配置", "*.json")]
        )
        if path:
            self.replace(
                nw.settings(json.loads(Path(path).read_text(encoding="utf-8-sig")))
            )

    def save(self):
        path = filedialog.asksaveasfilename(
            parent=self.root,
            defaultextension=".json",
            initialfile="D2RNav-" + self.s["mode"] + ".json",
        )
        if path:
            Path(path).write_text(
                json.dumps(self.s, ensure_ascii=False, indent=2), encoding="utf8"
            )

    def export(self):
        if self.job:
            return
        path = filedialog.askdirectory(
            parent=self.root, title="选择父目录，将在其中新建 D2RNav 文件夹"
        )
        if not path:
            return
        from queue import SimpleQueue

        q = SimpleQueue()
        self.export_button.configure(state="disabled", text="正在生成…")
        self.status.configure(fg=GOLD, text="开始导出")
        self.job = self.pool.submit(nw.export, deepcopy(self.s), path, q.put)

        def poll():
            while not q.empty():
                self.status.configure(text=q.get() + "…")
            if not self.job.done():
                self.root.after(100, poll)
                return
            task = self.job
            self.job = None
            self.export_button.configure(state="normal", text="  导出 D2RNav  ")
            exc = task.exception()
            if exc:
                self.status.configure(fg=GOLD, text="未导出，配置已保留")
                messagebox.showerror("导出失败", str(exc), parent=self.root)
                return
            target, digest = task.result()
            self.status.configure(fg=GREEN, text="已导出并校验  ·  " + digest[:16])
            messagebox.showinfo(
                "D2RNav",
                f"已生成松散目录\n{target}\n\n-mod D2RNav -txt\n\nSHA-256\n{digest}",
                parent=self.root,
            )

        poll()

    def move(self, e):
        mode = self.s["mode"]
        if mode == "Map" or not self.asset:
            return
        w, h = self.asset.width(), self.asset.height()
        x = (e.x - self.canvas.winfo_width() / 2) / w
        y = (e.y - self.canvas.winfo_height() / 2) / h

        def adjust(key, v):
            low, high = nw.RANGES[key]
            self.vars[key].set(max(low, min(high, round(v))))

        if self.active != "布局":
            self.tab("布局")
        if mode == "Full":
            if y > 0 and y >= abs(x):
                adjust("bottom", 1080 * (0.5 - y))
            elif abs(x) > abs(y):
                adjust("rangeX", abs(x) * 200)
            else:
                adjust("rangeY", abs(y) * 200)
        else:
            adjust("offsetX", 1000 * x)
            adjust("offsetY", 1000 * (y + (0.153 if mode == "Head" else -0.097)))

    def view(self, key):
        self.map_on = key != "off"
        if self.map_on:
            self.home = key
        self.schedule()

    def toggle_guides(self):
        self.guide = not self.guide
        self.schedule()

    def schedule(self):
        if self.scheduled is None:
            self.scheduled = self.root.after(38, self.preview)

    def preview(self):
        self.scheduled = None
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 20 or h < 20:
            return
        ratio = min(w / 1920, h / 1080)
        pw, ph = round(1920 * ratio), round(1080 * ratio)
        image = grid_preview.render(
            self.s, pw, ph, self.map_on, self.home, self.guide, self.focus
        )
        self.asset = ImageTk.PhotoImage(image)
        self.canvas.delete("all")
        self.canvas.create_image(w // 2, h // 2, image=self.asset)
        for k, b in self.home_buttons.items():
            self.light(b, k == (self.home if self.map_on else "off"))
        self.light(self.guides, self.guide)
        self.dim.configure(text="1920 × 1080")
        s = self.s
        hint = {
            "Full": "拖动左右或顶部调整范围，拖动底部调整预留高度。",
            "Map": "上方可模拟不同地图位置和关图状态。",
            "Head": "拖动画面调整头顶导航面板。",
            "Feet": "拖动画面调整脚下导航面板。",
        }
        self.guide_text.configure(text=hint[s["mode"]])
        self.summary.configure(
            text=f"{nw.MODES[s['mode']]}    /    已隐藏 {len(s['hidden'])} 个目标    /    自定义名称 {len(s['renames'])} 个"
        )

    def light(self, b, on):
        b.configure(bg="#483928" if on else TILE, fg=GOLD if on else MUTE)

    def tab(self, title):
        if title == "目标管理":
            return targets.open_targets(
                self.root, self.target_style(), self.accept_targets
            )
        self.active = title
        self.focus = None
        self.last = None
        self.scroll.yview_moveto(0)
        self.build()

    def row(self):
        r = frame(self.form)
        r.pack(fill="x", padx=16, pady=4)
        return r

    def group(self, title):
        r = self.row()
        label(r, title, GOLD, 13, True).pack(side="left", pady=(8, 4))
        frame(r, LINE, height=1).pack(
            side="left", expand=True, fill="x", padx=(12, 0), pady=(6, 0)
        )

    def hint(self, text):
        label(
            self.row(), text, MUTE, 12, anchor="w", wraplength=330, justify="left"
        ).pack(fill="x")

    def slide(self, k, title, suffix=""):
        lo, hi = nw.RANGES[k]
        r = self.row()
        v = tk.IntVar(self.root, self.s[k])
        self.vars[k] = v
        label(r, title).pack(side="left")
        t = label(r, str(v.get()) + suffix, GOLD, 12, width=7, anchor="e")
        t.pack(side="right")
        slider = tk.Scale(
            r,
            from_=lo,
            to=hi,
            orient="horizontal",
            variable=v,
            length=175,
            showvalue=False,
            bd=0,
            highlightthickness=0,
            width=6,
            sliderlength=14,
            bg=GOLD,
            troughcolor=LINE,
            activebackground=FG,
            relief="flat",
            cursor="hand2",
        )
        slider.pack(side="right", pady=6)

        def change(*_):
            n = v.get()
            t.configure(text=str(n) + suffix)
            self.set(k, n)

        v.trace_add("write", change)
        slider.bind("<ButtonRelease-1>", lambda _: setattr(self, "last", None))
        t.bind("<Double-Button-1>", lambda _: v.set(nw.DEFAULT[k]))

    def switch(self, k, title):
        r = self.row()
        l = label(r, title)
        l.pack(side="left", pady=2)
        c = tk.Canvas(
            r, width=34, height=20, highlightthickness=0, bg=CARD, cursor="hand2"
        )
        c.pack(side="right")

        def draw():
            c.delete("all")
            active = self.s[k]
            col = GOLD if active else "#3d464f"
            c.create_line(10, 10, 24, 10, fill=col, width=18, capstyle="round")
            x = 24 if active else 10
            c.create_oval(x - 6, 4, x + 6, 16, fill=BG if active else MUTE, outline="")

        def click(_):
            refresh = k in ("monsters", "names", "affixes", "immunities", "auras", "crowns")
            self.set(k, not self.s[k], refresh)
            if not refresh:
                draw()

        for w in (c, l):
            w.bind("<Button-1>", click)
        draw()

    def filter_bits(self, key):
        r = self.row()
        for i, text in enumerate(nw.FILTERS[key]):
            bit = 1 << i
            b = button(r, text, lambda: None)
            b.configure(padx=3, pady=4)
            b.pack(side="left", expand=True, fill="x", padx=1)
            self.light(b, self.s[key] & bit)

            def toggle(mask=bit, control=b):
                self.set(key, self.s[key] ^ mask)
                self.light(control, self.s[key] & mask)

            b.configure(command=toggle)

    def pick(self, k, title, choices):
        r = self.row()
        label(r, title).pack(side="left")
        cb = ttk.Combobox(
            r,
            state="readonly",
            values=list(choices.values()),
            font=(FONT, -13),
            width=16,
        )
        cb.pack(side="right")
        cb.current(list(choices).index(self.s[k]) if self.s[k] in choices else 0)
        cb.bind(
            "<<ComboboxSelected>>", lambda _: self.set(k, list(choices)[cb.current()])
        )

    def color(self, k, title):
        r = self.row()
        label(r, title).pack(side="left")
        b = button(r, self.s[k], lambda: None)
        b.pack(side="right")
        patch = tk.Frame(r, width=25, height=20, bg=self.s[k], cursor="hand2")
        patch.pack(side="right", padx=6)

        def choose(*_):
            value = colorchooser.askcolor(self.s[k], parent=self.root)[1]
            if value:
                self.set(k, value.upper())
                b.configure(text=value.upper())
                patch.configure(bg=value)

        b.configure(command=choose)
        patch.bind("<Button-1>", choose)

    def build(self):
        self.lang.set(nw.LANGS[self.s["language"]])
        for k, b in self.tabs.items():
            self.light(b, k == self.active)
        for k, b in self.modes.items():
            self.light(b, k == self.s["mode"])
        for w in self.form.winfo_children():
            w.destroy()
        self.vars = {}
        mode = self.s["mode"]
        if self.active == "布局":
            if mode == "Full":
                self.group("画外指向范围")
                self.slide("rangeX", "水平范围", "%")
                self.slide("rangeY", "垂直范围", "%")
                self.slide("bottom", "底部预留", " px")
                self.hint(
                    "以 1080p 等比换算。目标进入视口后，菱形可突破边界锁定实际位置。"
                )
            elif mode == "Map":
                self.group("地图跟随")
                self.hint("导航和怪物标记跟随游戏小地图，关图时一起隐藏。")
            else:
                self.group("面板位置与间距")
                self.slide("offsetX", "水平偏移", "‰")
                self.slide("offsetY", "垂直偏移", "‰")
                self.slide("panelScale", "面板缩放", "%")
                self.slide("rowGap", "行距", " px")
                self.slide("colGap", "列距", " px")
                self.hint("偏移单位为屏幕宽高的千分之一，正数向右、向下。")
            self.group("地图状态")
            self.switch("diagnostics", "未定位时在玩家图标下方提示")
            self.group("导航外观")
            self.slide("navAlpha", "整体不透明度", "%")
            self.slide("plateAlpha", "底板不透明度", "%")
            self.slide("markerScale", "标记大小", "%")
            self.hint("双击滑杆右侧的数值可恢复该项默认值。")
        elif self.active == "导航":
            self.group("目标显示")
            for key, title in [
                ("labels", "目标文字"),
                ("arrows", "方向箭头与菱形"),
                ("waypoints", "传送点"),
                ("town", "城镇中的导航"),
                ("arrived", "已到达目标"),
                ("approximate", "近似目标"),
            ]:
                self.switch(key, title)
            self.group("文字")
            self.pick(
                "font",
                "字体",
                {"auto": "跟随语言"}
                | {k: v[1] for k, v in nw.typeface._catalog().items()},
            )
            self.slide("fontSize", "字号", " px")
            self.group("颜色")
            for k, t in [
                ("normal", "普通目标"),
                ("goal", "任务与首领"),
                ("waypoint", "传送点"),
                ("arrived", "已到达"),
            ]:
                self.color(k + "Color", t)
        elif self.active == "怪物":
            self.group("快速方案")
            choices = self.row()
            for name, title in (("Prism", "全显"), ("Pulse", "词缀"), ("Crown", "王冠"), ("Off", "关闭")):
                b = button(choices, title, lambda n=name: self.replace(nw.monster_profile(self.s, n)))
                b.pack(side="left", expand=True, fill="x", padx=2)
            self.hint("全显按免疫分色，词缀使用固定色点，王冠隐藏词缀行。套用后可以逐项调整。")
            self.switch("monsters", "启用小地图怪物")
            if not self.s["monsters"]:
                self.hint("导出纯导航。保留玩家定位和灯光过滤，移除怪物计算与技能表。重新启用后会沿用你的设置。")
                self.schedule()
                return
            self.group("小地图标记")
            for k, t in [
                ("dots", "普通怪物位置点"),
                ("crowns", "精英标记"),
                ("bosses", "首领标记"),
                ("names", "特殊怪物名称"),
                ("classColors", "按免疫类别区分颜色"),
            ]:
                self.switch(k, t)
                if k == "crowns" and self.s[k]:
                    self.switch("eliteDots", "精英用圆点代替王冠")
                if k == "names" and self.s[k]:
                    self.switch("dangerNames", "危险怪名称")
                    self.switch("bossNames", "首领名称")
            self.group("词缀信息")
            for k, t in [
                ("family", "怪物类型"),
                ("auras", "光环"),
                ("affixes", "强化词缀"),
                ("immunities", "免疫属性"),
            ]:
                self.switch(k, t)
                if k != "family" and self.s[k]:
                    self.filter_bits({"affixes": "affixMask", "immunities": "immuneMask", "auras": "auraMask"}[k])
            self.group("尺寸与透明度")
            for k, t in [
                ("dotSize", "位置点大小"),
                ("crownSize", "王冠大小"),
                ("mapScale", "怪物投影比例"),
                ("monsterAlpha", "整体不透明度"),
                ("monsterPlate", "文字底板"),
            ]:
                self.slide(k, t, "%")
            self.hint("投影比例影响怪物与地图的对齐，默认 100%。")
            self.group("自定义配色")
            self.switch("markerTint", "覆盖原有标记配色")
            for k, t in [("dot", "普通怪物"), ("crown", "精英王冠"), ("boss", "首领")]:
                self.color(k + "Color", t)

        self.schedule()


def main():
    args = sys.argv[1:]
    if args:
        if len(args) == 3 and args[0] == "--export":
            nw.export(
                json.loads(Path(args[1]).read_text(encoding="utf-8-sig")), args[2]
            )
            return
        raise ValueError("用法：D2RNavBuilder.exe --export 配置.json 输出父目录")
    ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    Editor(root)
    root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        if len(sys.argv) > 1:
            if sys.stderr:
                print(str(exc), file=sys.stderr)
            sys.exit(1)
        messagebox.showerror("D2RNavBuilder", str(exc))
