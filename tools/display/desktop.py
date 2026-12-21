"""D2RNav integrated desktop editor. No legacy standalone export mode."""

import ctypes
import json
import sys
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from PIL import ImageTk
from scripts.wayfinder.mod_metadata import GAME_BUILD
from tools.display import advanced, monster_labels
from tools.display.settings_canvas import SettingsCanvas, BG, CARD, TILE, LINE, FG, MUTE, GOLD, FONT

if __package__:
    from . import grid_preview
    from . import navwatch as nw
else:
    import grid_preview
    import navwatch as nw

import desktop_targets as targets

GREEN = "#87d6b6"
VERSION = (Path(__file__).resolve().parent if getattr(sys, "frozen", False)
           else Path(__file__).resolve().parents[2]) / "VERSION"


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


class MonsterNames(tk.Toplevel):
    """Edit one language as a single undoable change, independently of navigation."""

    def __init__(self, editor):
        super().__init__(editor.root, bg=BG)
        self.editor = editor
        self.draft = deepcopy(editor.s)
        self.lang = self.draft["language"]
        self.edits = self.draft["monsterLabels"].setdefault(self.lang, {})
        self.original = monster_labels.ORIGINAL[self.lang]
        self.defaults = monster_labels.DEFAULTS[self.lang]
        self.current = 1
        self.title("特殊怪物名称  /  " + nw.LANGS[self.lang])
        self.geometry(f"832x{min(626, self.winfo_screenheight()-90)}")
        self.minsize(792, 542)
        self.transient(editor.root)
        self.grab_set()
        self.bind("<Escape>", lambda _: self.destroy())

        footer = frame(self, CARD)
        footer.pack(side="bottom", fill="x")
        button(footer, "应用并预览", self.apply, True).pack(side="right", padx=14, pady=12)
        button(footer, "取消", self.destroy).pack(side="right")
        button(footer, "全部用原名", lambda: self.restore(self.original)).pack(side="left", padx=14)
        button(footer, "全部用默认名", lambda: self.restore(self.defaults)).pack(side="left")
        main = frame(self)
        main.pack(fill="both", expand=True, padx=14, pady=14)
        pane = frame(main, CARD, width=372)
        pane.pack(side="right", fill="y", padx=(14, 0))
        pane.pack_propagate(False)
        left = frame(main, CARD)
        left.pack(fill="both", expand=True)
        label(left, "怪物  /  当前名称", GOLD, 14, True).pack(anchor="w", padx=14, pady=12)
        bar = ttk.Scrollbar(left, orient="vertical")
        bar.pack(side="right", fill="y")
        self.items = tk.Listbox(
            left, font=(FONT, -14), bg=CARD, fg=FG, selectbackground="#483928",
            selectforeground=GOLD, selectborderwidth=2, bd=0, highlightthickness=0,
            activestyle="none", exportselection=False, yscrollcommand=bar.set,
        )
        self.items.pack(fill="both", expand=True, padx=(10, 4), pady=(0, 8))
        bar.configure(command=self.items.yview)
        self.items.bind("<<ListboxSelect>>", self.select)
        self.heading = label(pane, "", GOLD, 16, True)
        self.heading.pack(anchor="w", padx=18, pady=(14, 10))
        self.sample = label(pane, "")
        self.sample.configure(bg=BG)
        self.sample.pack(fill="x", padx=18, ipady=8)
        self.name = tk.StringVar(self)
        self.input = tk.Entry(
            pane, textvariable=self.name, font=(FONT, -17), bg=TILE, fg=FG,
            insertbackground=FG, relief="flat", highlightthickness=0,
        )
        self.input.pack(fill="x", padx=18, pady=(12, 6), ipady=6)
        self.status = label(pane, "", MUTE, 12, wraplength=332, anchor="w", justify="left")
        self.status.pack(fill="x", padx=18)
        row = frame(pane)
        row.pack(fill="x", padx=18, pady=10)
        button(row, "恢复默认名", lambda: self.name.set(self.defaults[self.current - 1])).pack(side="left")
        button(row, "恢复原名", lambda: self.name.set(self.original[self.current - 1])).pack(side="left", padx=6)
        self.visibility = button(row, "", self.toggle)
        self.visibility.pack(side="right")
        line(pane)
        row = frame(pane)
        row.pack(fill="x", padx=18, pady=12)
        self.tint = button(row, "", self.choose)
        self.tint.pack(side="left")
        button(row, "恢复默认色", self.clear_color).pack(side="right")
        row = frame(pane)
        row.pack(fill="x", padx=18)
        label(row, "边框样式").pack(side="left")
        self.border = ttk.Combobox(row, state="readonly", font=(FONT, -13), width=16,
                                   values=["跟随全局", "红色缠绕框", "无边框"])
        self.border.pack(side="right")
        self.border.bind("<<ComboboxSelected>>", self.set_border)
        label(pane, "名称按游戏文字语言分别保存。显隐、颜色和边框适用于所有语言。"
                    "上级分类关闭时，该分类的名称全部隐藏。", MUTE, 12,
              justify="left", wraplength=332).pack(anchor="w", padx=18, pady=14)
        self.name.trace_add("write", self.update_name)
        self.fill()

    def fill(self):
        self.items.delete(0, "end")
        for i in monster_labels.IDS:
            self.update_row(i)
        self.items.selection_set(self.current - 1)
        self.items.see(self.current - 1)
        self.select()

    def update_row(self, title):
        shown = title not in self.draft["hiddenMonsterNames"]
        value = monster_labels.name(self.draft, title)
        row = title - 1
        self.items.delete(row)
        self.items.insert(row, f"  {'显示' if shown else '隐藏'}     {self.original[row]}    /    {value}")
        self.items.itemconfig(row, fg=("#ff998b" if title <= 3 else FG) if shown else MUTE)

    def select(self, *_):
        if not self.items.curselection():
            return
        self.current = self.items.curselection()[0] + 1
        self.heading.configure(text=self.original[self.current - 1] + "  /  " + nw.LANGS[self.lang])
        self.name.set(monster_labels.name(self.draft, self.current))

    def update_name(self, *_):
        key = str(self.current)
        value = self.name.get()
        if value == self.defaults[self.current - 1]:
            self.edits.pop(key, None)
        else:
            self.edits[key] = value
        self.update_row(self.current)
        self.items.selection_set(self.current - 1)
        self.visibility.configure(text="隐藏" if self.current not in self.draft["hiddenMonsterNames"] else "显示")
        rgb = monster_labels.color(self.draft, self.current)
        self.tint.configure(text="文字色  " + rgb, fg=rgb)
        border = self.draft["monsterLabelFrames"].get(key)
        self.border.current(0 if border is None else 1 if border else 2)
        try:
            badge = grid_preview.title_sample(self.draft, self.current)
            self.preview = ImageTk.PhotoImage(badge.resize((badge.width * 2, badge.height * 2)))
            self.sample.configure(image=self.preview)
            self.status.configure(text=f"已用 {monster_labels.cells(value)} / 6 格，每格可放一个汉字或两个半角字符", fg=MUTE)
        except (ValueError, OSError) as exc:
            self.sample.configure(image="")
            self.status.configure(text=str(exc), fg="#ff998b")

    def restore(self, names):
        self.edits.clear()
        self.edits.update({str(i): name for i, name in enumerate(names, 1) if name != self.defaults[i - 1]})
        self.fill()

    def toggle(self):
        hidden = set(self.draft["hiddenMonsterNames"])
        self.draft["hiddenMonsterNames"] = sorted(hidden ^ {self.current})
        self.update_name()

    def choose(self):
        initial = monster_labels.color(self.draft, self.current)
        value = colorchooser.askcolor(initial, parent=self)[1]
        if value:
            self.draft["monsterLabelColors"][str(self.current)] = value.upper()
            self.update_name()

    def clear_color(self):
        self.draft["monsterLabelColors"].pop(str(self.current), None)
        self.update_name()

    def set_border(self, _):
        frames = self.draft["monsterLabelFrames"]
        if self.border.current() == 0:
            frames.pop(str(self.current), None)
        else:
            frames[str(self.current)] = self.border.current() == 1
        self.update_name()

    def apply(self):
        try:
            updated = nw.settings(self.draft)
            # Validate actual font coverage even if the user never previewed a row.
            for i in monster_labels.IDS:
                if str(i) in self.edits:
                    grid_preview.title_sample(updated, i)
        except (ValueError, OSError) as exc:
            messagebox.showerror("特殊名称无法应用", str(exc), parent=self)
            return
        if not self.edits:
            updated["monsterLabels"].pop(self.lang, None)
        if updated != self.editor.s:
            self.editor.replace(updated)
        self.destroy()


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
        self.expanded = set()
        self.preview_area = None
        self.preview_status = None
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
        self.plan_job = None
        self.image_id = None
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
        label(title, f"  {VERSION.read_text('ascii').strip()}  ", GOLD, 11).pack(side="left", padx=8)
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
        self.files_button = button(foot, "导出清单", self.show_files)
        self.files_button.pack(side="right", padx=6)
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
        self.scroll = SettingsCanvas(sidebar, self, nw)
        sb = ttk.Scrollbar(sidebar, orient="vertical", command=self.scroll.yview)
        self.scroll.configure(yscrollcommand=sb.set, yscrollincrement=16)
        sb.pack(side="right", fill="y")
        self.scroll.pack(fill="both", expand=True)
        self._fonts = {"auto": "跟随语言"} | {k: v[1] for k, v in nw.typeface._catalog().items()}
        self._wheel_delta = 0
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
        self.schedule()

    def copy(self):
        self.root.clipboard_clear()
        self.root.clipboard_append("-mod D2RNav -txt")
        self.status.configure(text="已复制启动参数", fg=GREEN)

    def close(self):
        if self.job and not self.job.done():
            return
        if self.scheduled is not None:
            self.root.after_cancel(self.scheduled)
        if self.plan_job is not None:
            self.root.after_cancel(self.plan_job)
        self.pool.shutdown()
        self.root.destroy()

    def wheel(self, e):
        if e.x_root >= self.scroll.winfo_rootx() and self.scroll.y > self.scroll.winfo_height():
            self._wheel_delta += e.delta
            steps = int(self._wheel_delta / 120)
            if steps:
                self._wheel_delta -= steps * 120
                self.scroll.yview_scroll(-steps * 3, "units")

    def history(self, redo):
        src, dest = (self.future, self.past) if redo else (self.past, self.future)
        if src:
            dest.append(self.s)
            self.s = src.pop()
            self.last = None
            self.build()
            self.schedule()

    def set(self, k, val, refresh=False):
        if self.s[k] == val:
            return
        if self.last != k or k not in nw.RANGES:
            self.past.append(deepcopy(self.s))
            self.past = self.past[-80:]
        self.last = k
        self.future.clear()
        self.s[k] = val
        if refresh:
            self.build()
        elif k in nw.RANGES:
            self.scroll.sync_slider(k)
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
                boss=s["bossNavColor"] if s["bossNavTint"] else s["goalColor"],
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
            font=("auto" if draft["font"] == "malgun" and self.s["font"] != "malgun"
                  else draft["font"]),
        )
        self.replace(nw.settings(updated))

    def replace(self, new):
        self.past.append(self.s)
        self.future = []
        self.s = new
        self.last = None
        self.focus = None
        self.build()
        self.schedule()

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

    def standard(self):
        profile = nw.package_settings(self.s["language"], self.s["mode"])
        # Use the reversible group switch instead of hiding eight individual IDs.
        profile.update(hidden=[], namedBosses=False)
        self.replace(deepcopy(nw.settings(profile)))

    def show_files(self):
        try:
            files = nw.planned_files(self.s)
        except ValueError as exc:
            messagebox.showwarning("导出清单", str(exc), parent=self.root)
            return
        dialog = tk.Toplevel(self.root, bg=CARD)
        dialog.title(f"导出清单  /  {len(files)} 个文件")
        dialog.transient(self.root)
        dialog.geometry("790x550")
        state = nw.effective(self.s)
        details = []
        if nw.HUD_FILES.isdisjoint(files):
            details.append("不覆盖导航 HUD 和面板图集")
        if not state["monsters"]:
            details.append("不含怪物表和技能资源")
        elif nw.positions_only(state):
            details.append("仅保留怪物定位和分类所需的表与绑定")
        elif state["dots"] or state["crowns"]:
            details.append("普通与精英分类共用技能资源")
        if not state["navigation"] and (state["cowCache"] or state["diagnostics"]):
            details.append("牛场缓存或定位提示仍需场景文件")
        label(dialog, " · ".join(details) or "按当前配置导出", GOLD, 13,
              wraplength=740, justify="left").pack(anchor="w", padx=16, pady=12)
        bar = ttk.Scrollbar(dialog, orient="vertical")
        bar.pack(side="right", fill="y")
        listing = tk.Text(dialog, bg=BG, fg=FG, font=("Consolas", 11), wrap="char",
                          padx=12, pady=8, yscrollcommand=bar.set)
        bar.configure(command=listing.yview)
        listing.pack(fill="both", expand=True)
        listing.insert("1.0", "\n".join(sorted(files)))
        listing.configure(state="disabled")
        dialog.bind("<Escape>", lambda _: dialog.destroy())

    def export(self):
        if self.job:
            return
        try:
            nw.planned_files(self.s)
        except ValueError as exc:
            messagebox.showwarning("无法导出", str(exc), parent=self.root)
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
        if not nw.effective(self.s)["navigation"] or mode == "Map" or not self.asset:
            return
        w, h = self.asset.width(), self.asset.height()
        x = (e.x - self.canvas.winfo_width() / 2) / w
        y = (e.y - self.canvas.winfo_height() / 2) / h

        def adjust(key, v):
            low, high = nw.RANGES[key]
            self.set(key, max(low, min(high, round(v))))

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
            self.scheduled = self.root.after(20, self.preview)
        if self.plan_job is not None:
            self.root.after_cancel(self.plan_job)
        self.plan_job = self.root.after(125, self._refresh_count)

    def _refresh_count(self):
        self.plan_job = None
        try:
            count = len(nw.planned_files(self.s))
            text = f"导出清单 · {count} 个文件"
        except ValueError:
            text = "检查导出配置"
        if self.files_button["text"] != text:
            self.files_button.configure(text=text)

    def preview(self):
        self.scheduled = None
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        if w < 20 or h < 20:
            return
        ratio = min(w / 1920, h / 1080)
        pw, ph = round(1920 * ratio), round(1080 * ratio)
        image = grid_preview.render(
            self.s, pw, ph, self.map_on, self.home, self.guide, self.focus,
            self.preview_area, self.preview_status
        )
        self.asset = ImageTk.PhotoImage(image)
        if self.image_id is None:
            self.image_id = self.canvas.create_image(w // 2, h // 2, image=self.asset)
        else:
            self.canvas.coords(self.image_id, w // 2, h // 2)
            self.canvas.itemconfigure(self.image_id, image=self.asset)
        for k, b in self.home_buttons.items():
            self.light(b, k == (self.home if self.map_on else "off"))
        self.light(self.guides, self.guide)
        if not self.dim["text"]:
            self.dim.configure(text="1920 × 1080")
        s = self.s
        hint = {
            "Full": "拖动左右或顶部调整范围，拖动底部调整预留高度。",
            "Map": "上方可模拟不同地图位置和关图状态。",
            "Head": "拖动画面调整头顶导航面板。",
            "Feet": "拖动画面调整脚下导航面板。",
        }
        active = nw.effective(s)
        guide = hint[s["mode"]] if active["navigation"] else "当前配置未显示导航，保留原有布局设置。"
        if self.guide_text["text"] != guide:
            self.guide_text.configure(text=guide)
        summary = (f"{nw.MODES[s['mode']]}    /    已隐藏 {len(active['hidden'])} 个目标"
                   f"    /    自定义名称 {len(s['renames'])} 个")
        if self.summary["text"] != summary:
            self.summary.configure(text=summary)

    def light(self, b, on):
        if getattr(b, "_lit", None) != on:
            b._lit = on
            b.configure(bg="#483928" if on else TILE, fg=GOLD if on else MUTE)

    def tab(self, title):
        if title == "目标管理":
            return targets.open_targets(
                self.root, self.target_style(), self.accept_targets
            )
        self.active = title
        self.scroll.focus_key = None
        self.focus = None
        self.last = None
        self.build()
        self.scroll.yview_moveto(0)

    def areas(self):
        value = simpledialog.askstring(
            "按区域隐藏导航", "输入 1–136 的区域编号，逗号分隔，可用范围（如 6,40,75-80）。留空恢复。"
            "\n仅隐藏导航，保留定位与怪物显示。",
            initialvalue=",".join(map(str, self.s["hiddenAreas"])), parent=self.root)
        if value is None:
            return
        try:
            ids = advanced.parse_areas(value)
        except ValueError:
            messagebox.showerror("区域编号无效", "请输入 1–136 之间的编号或升序范围。", parent=self.root)
            return
        self.set("hiddenAreas", ids, True)

    def options(self, title):
        def toggle():
            self.expanded.symmetric_difference_update({title})
            self.build()

        opened = title in self.expanded
        self.scroll.action(title, ("－  " if opened else "＋  ") + title, toggle, "w")
        if not opened:
            return
        for row in advanced.GROUPS[title]:
            key, name, default = row[:3]
            if type(default) is bool:
                self.scroll.switch(key, name)
            elif key in advanced.CHOICES:
                self.scroll.pick(key, name, advanced.CHOICES[key])
            elif key.endswith("Color"):
                self.scroll.color(key, name)
            else:
                self.scroll.slide(key, name, row[5] if len(row) > 5 else "%")
        if title in ("导航区域", "定位提示位置"):
            self.preview_choice(title)
        if title == "导航区域":
            count = len(self.s["hiddenAreas"])
            self.scroll.action("areas", f"单独隐藏区域…  已选 {count} 个", self.areas)
            self.scroll.hint("按当前所在区域过滤。整幕关闭时仍保留单独选择。")
        if title == "标记独立着色":
            self.scroll.hint("全局覆盖开启时三个标记统一使用上方自定义颜色。关闭全局覆盖后可分别开启。")
        if title == "免疫圆点配色":
            self.scroll.hint("启用免疫分色且未覆盖该类标记时生效。右键色块恢复默认值。")

    def preview_choice(self, title):
        if title == "导航区域":
            choices = {None: "未指定"} | {i: str(i) for i in range(1, 137)}
            self.scroll.pick("preview_area", "预览区域编号", choices, preview=True)
        else:
            choices = {None: "正常", "searchingColor": "尚未定位", "noTargetsColor": "暂无目标", "missingColor": "无效"}
            self.scroll.pick("preview_status", "预览提示状态", choices, preview=True)

    def build(self):
        if self.lang.get() != nw.LANGS[self.s["language"]]:
            self.lang.set(nw.LANGS[self.s["language"]])
        for k, b in self.tabs.items():
            self.light(b, k == self.active)
        for k, b in self.modes.items():
            self.light(b, k == self.s["mode"])
        self.scroll.begin()
        self._layout(self.active)
        self.scroll.finish()

    def _layout(self, active):
        mode = self.s["mode"]
        for extension in advanced.EXTENSIONS:
            if extension.tab == active:
                for title in extension.groups:
                    self.options(title)
        if active == "布局":
            self.scroll.action("standard", "套用当前语言和模式的标准包配置", self.standard)
            self.scroll.hint("替换全部配置，可撤销。标准包按 80% 绘制并隐藏具名首领导航。")
            self.scroll.switch("navigation", "启用目标导航")
            if not self.s["navigation"]:
                self.scroll.hint("关闭导航后不导出导航 HUD 和面板图集。怪物和定位提示可单独开启。")
            elif mode == "Full":
                self.scroll.group("画外指向范围")
                self.scroll.slide("rangeX", "水平范围", "%")
                self.scroll.slide("rangeY", "垂直范围", "%")
                self.scroll.slide("bottom", "底部预留", " px")
                self.scroll.hint(
                    "以 1080p 等比换算。\n目标进入视口后，落点标记可越界显示实际位置。"
                )
            elif mode == "Map":
                self.scroll.group("地图跟随")
                self.scroll.hint("导航和怪物标记跟随游戏小地图，关图时一起隐藏。")
            else:
                self.scroll.group("面板位置与间距")
                self.scroll.slide("offsetX", "水平偏移", "‰")
                self.scroll.slide("offsetY", "垂直偏移", "‰")
                self.scroll.slide("panelScale", "面板缩放", "%")
                self.scroll.slide("rowGap", "行距", " px")
                self.scroll.slide("colGap", "列距", " px")
                self.options("面板排列")
                self.scroll.hint("偏移单位为屏幕宽高的千分之一，正数向右、向下。")
            self.scroll.group("显示设置")
            self.scroll.slide("contentScale", "导航大小" if self.s["separateScale"] else "导航与怪物大小", "%")
            self.options("显示比例")
            self.scroll.switch("diagnostics", "未定位时在玩家图标下方提示")
            if self.s["diagnostics"]:
                self.scroll.switch("statusDetails", "区分尚未定位与暂无目标（标准包仅报错）")
                self.scroll.slide("diagnosticAlpha", "提示不透明度", "%")
                if self.s["statusDetails"]:
                    self.scroll.color("searchingColor", "尚未定位")
                    self.scroll.color("noTargetsColor", "暂无可画目标")
                self.scroll.color("missingColor", "种子或状态无效")
                self.options("定位提示位置")
            if not self.s["navigation"]:
                return
            self.scroll.group("导航外观")
            self.scroll.slide("navAlpha", "整体不透明度", "%")
            self.scroll.slide("plateAlpha", "底板不透明度", "%")
            self.scroll.slide("markerScale", "标记大小", "%")
            self.scroll.hint("双击滑杆右侧的数值可恢复该项默认值。")
        elif active == "导航":
            self.scroll.switch("navigation", "启用目标导航")
            if not self.s["navigation"]:
                self.scroll.hint("已暂停目标显示，重新启用后沿用原设置。")
                return
            self.scroll.group("目标显示")
            for key, title in [
                ("labels", "目标文字"),
                ("arrows", "方向箭头与落点"),
                ("waypoints", "传送点"),
                ("namedBosses", "具名首领导航（仍遵循单项隐藏）"),
                ("town", "城镇中的导航"),
                ("arrived", "已到达目标"),
                ("approximate", "近似目标"),
            ]:
                self.scroll.switch(key, title)
            if not self.s["labels"] and not self.s["arrows"]:
                self.scroll.hint("文字和标记都已关闭，导出时自动移除导航。")
            self.options("导航分类")
            self.options("导航区域")
            if mode == "Map":
                self.options("地图导航位置")
            if mode in ("Head", "Feet"):
                self.options("面板标记")
            self.scroll.group("文字")
            self.scroll.pick(
                "font",
                "字体",
                self._fonts,
            )
            self.scroll.slide("fontSize", "字号", " px")
            self.scroll.group("颜色")
            for k, t in [
                ("normal", "普通目标"),
                ("goal", "任务与首领"),
                ("waypoint", "传送点"),
                ("arrived", "已到达"),
            ]:
                self.scroll.color(k + "Color", t)
            self.options("标记与文字")
            self.options("导航图形")
            self.options("文字效果")
        elif active == "怪物":
            self.scroll.group("快速方案")
            self.scroll.presets()
            self.scroll.hint("全显按免疫分色，词缀使用固定色点，王冠隐藏词缀行。套用后可以逐项调整。")
            self.scroll.switch("monsters", "启用小地图怪物")
            if not self.s["monsters"]:
                self.scroll.hint("移除怪物计算与技能表。重新启用后会沿用你的设置。")
                return
            self.options("怪物显示位置")
            self.scroll.group("小地图标记")
            for k, t in [
                ("dots", "普通怪物位置点"),
                ("crowns", "精英标记"),
                ("bosses", "首领标记"),
                ("names", "特殊怪物名称"),
                ("classColors", "按免疫类别区分颜色"),
            ]:
                self.scroll.switch(k, t)
                if k == "crowns" and self.s[k]:
                    self.scroll.switch("eliteDots", "精英用圆点代替王冠")
                    if self.s["eliteDots"]:
                        self.options("精英圆点")
                if k == "names" and self.s[k]:
                    self.scroll.switch("dangerNames", "危险怪名称")
                    self.scroll.switch("bossNames", "首领名称")
                    self.scroll.switch("dangerFrame", "危险名称红色缠绕框")
                    self.scroll.slide("monsterLabelSize", "特殊名称字号", " px")
                    self.scroll.action("manageNames", "管理特殊怪物名称…", lambda: MonsterNames(self))
            self.scroll.group("牛场缓存")
            if self.s["dots"]:
                self.scroll.switch("cowCache", "保留远处牛群的最后位置")
                if self.s["cowCache"]:
                    self.scroll.color("cowColor", "空心圈颜色")
                    self.scroll.slide("cowSize", "空心圈大小", "%")
                    self.scroll.slide("cowAlpha", "空心圈不透明度", "%")
                    self.scroll.hint("仅在牛场显示。空心圈只代表最后看见的位置，折返后清除。")
            else:
                self.scroll.hint("开启普通怪物位置点后可使用牛场缓存。")
            self.scroll.group("词缀信息")
            self.scroll.hint("点击项目切换显示，点击下方色块改色，右键恢复默认颜色。")
            for k, t in [
                ("family", "怪物类型"),
                ("auras", "光环"),
                ("affixes", "强化词缀"),
                ("immunities", "免疫属性"),
            ]:
                self.scroll.switch(k, t)
                if k != "family" and self.s[k]:
                    self.scroll.filter_bits({"affixes": "affixMask", "immunities": "immuneMask", "auras": "auraMask"}[k])
            self.options("怪物文字与底板")
            self.scroll.group("尺寸与透明度")
            for k, t in [
                ("dotSize", "位置点大小"),
                ("dotAlpha", "普通怪物不透明度"),
                ("crownSize", "王冠大小"),
                ("crownAlpha", "精英标记不透明度"),
                ("bossSize", "首领标记大小"),
                ("bossAlpha", "首领标记不透明度"),
                ("mapScale", "怪物投影比例"),
                ("monsterAlpha", "整体不透明度"),
                ("monsterPlate", "文字底板"),
            ]:
                self.scroll.slide(k, t, "%")
            self.scroll.hint("投影比例影响怪物与地图的对齐，默认 100%。")
            self.scroll.group("自定义配色")
            self.scroll.switch("markerTint", "覆盖原有标记配色")
            for k, t in [("dot", "普通怪物"), ("crown", "精英王冠"), ("boss", "首领")]:
                self.scroll.color(k + "Color", t)
            self.options("标记独立着色")
            self.options("免疫圆点配色")
            self.options("无免疫圆点配色")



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
