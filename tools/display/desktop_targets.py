"""Native developer-only target list. Edits are isolated until the user applies them."""
import re
import tkinter as tk
import unicodedata
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from tkinter import colorchooser, filedialog, messagebox, ttk

import styles
import translations
import typeface
from desktop_common import LANGUAGES, base_names, language_keys, switch_language

from tools.display import advanced
from tools.display.editor_i18n import error_text, tr

SAMPLES = (81, 167, 166, 92, 94)
ARRIVED = {94}
IDS = tuple(dict.fromkeys((*SAMPLES, *(i for i, v in enumerate(styles.NAMES) if v))))
KINDS = {"quest": "任务", "boss": "首领", "normal": "普通目标", "waypoint": "小站"}
VIEWS = ("全部目标", "预览示例", "已隐藏", "已修改", "翻译匹配", "需手动核对")
MODES = {"Full": "全屏", "Map": "小地图", "Head": "头顶", "Feet": "脚下", "head": "头顶", "feet": "脚下", "edge": "边缘"}


def _language(key):
    # Ordinary language names are endonyms, just like the game language selector.
    return tr(LANGUAGES[key]) if key in ("compact", "sgCN") else LANGUAGES[key]


def _valid(text):
    return (0 < len(text) <= typeface.MAX_CHARS and text == text.strip()
            and text.isprintable() and "ÿc" not in text
            and not any(unicodedata.category(c).startswith("M") for c in text))


@dataclass
class Reference:
    values: list = field(default_factory=list)
    shared: bool = False
    conflict: bool = False

    @property
    def text(self):
        return self.values[0] if self.values else ""

    @property
    def warning(self):
        if self.conflict or len(self.values) > 1:
            return "译名冲突"
        if not self.text:
            return "缺少译文"
        if not _valid(self.text):
            return "超过长度限制" if len(self.text) > typeface.MAX_CHARS else "需改写"
        return "共用键" if self.shared else ""

    @property
    def can_use(self):
        return self.warning in ("", "共用键")


class TargetDraft:
    def __init__(self, style):
        self.style = deepcopy(style)
        self.keys = {int(k): " / ".join(v) for k, v in translations.keys().items()}
        self.search_text = {
            i: " ".join((f"{i:03}", KINDS[self.category(i)], tr(KINDS[self.category(i)]), self.keys.get(i, ""),
                         styles.NAMES[i], *(table[i] for table in styles.LOCALIZED.values()))).casefold()
            for i in IDS
        }
        self.clear_files()

    @property
    def locale(self):
        return self.style["locale"]

    def name(self, i):
        return self.style["labels"].get(str(i), base_names(self.style)[i])

    def category(self, i):
        if self.style["mode"] not in ("Full", "Map", "Head", "Feet"):
            return styles.category(i)
        return {"namedBosses": "boss", "waypoints": "waypoint", "questTargets": "quest",
                "ordinaryTargets": "normal"}[advanced.category(i)]

    def color(self, i):
        return self.style["colors"].get(str(i), self.style[self.category(i)])

    def changed(self, i):
        return (str(i) in self.style["labels"] or str(i) in self.style["colors"]
                or i in self.style["hidden"])

    def set_name(self, i, value):
        if not value or value == base_names(self.style)[i]:
            self.style["labels"].pop(str(i), None)
        else:
            self.style["labels"][str(i)] = value

    def hide(self, ids, state):
        hidden = set(self.style["hidden"])
        if state:
            hidden.update(ids)
        else:
            hidden.difference_update(ids)
        self.style["hidden"] = sorted(hidden)

    def reset(self, i):
        self.set_name(i, "")
        self.style["colors"].pop(str(i), None)
        self.hide([i], False)

    def glyph_count(self):
        return len(set("".join(self.name(i) for i in IDS)))

    def problem(self):
        for i in IDS:
            if not _valid(self.name(i)):
                return tr("编号 {id} 的名称无效，请填写 1–{limit} 个独立字符", id=i, limit=typeface.MAX_CHARS)
        if self.glyph_count() > typeface.MAX_GLYPHS:
            return tr("已超出字库容量，请减少不同字符")
        return ""

    def validate(self):
        if error := self.problem():
            raise ValueError(error)
        if self.style["mode"] in ("Full", "Map", "Head", "Feet"):
            typeface.validate_names([self.name(i) for i in range(len(styles.NAMES))])
            return
        names = styles.validate(self.style)
        typeface.atlas(names, self.style, self.style["mode"])

    def filter(self, query, view, kind=None):
        query = query.strip().casefold()
        visible = []
        for i in IDS:
            if kind and self.category(i) != kind:
                continue
            info = self.matches.get(i)
            if not (view == 0 or (view == 1 and i in SAMPLES)
                    or (view == 2 and i in self.style["hidden"]) or (view == 3 and self.changed(i))
                    or (view == 4 and info) or (view == 5 and info and info.warning)):
                continue
            if (not query or query in self.search_text[i] or query in self.name(i).casefold()
                    or (info and any(query in item.casefold() for item in info.values))):
                visible.append(i)
        return visible

    def clear_files(self):
        self.files, self.languages, self.source, self.matches = [], [], "", {}

    def load(self, paths):
        # Parse the entire batch before replacing a previous reference.
        batch = []
        for path in map(Path, paths):
            try:
                if path.stat().st_size > translations.MAX_BYTES:
                    raise ValueError("翻译文件超过 16 MiB")
                batch.append(translations.read(path.read_text(encoding="utf-8-sig")))
            except UnicodeDecodeError as exc:
                raise ValueError(f"{path.name} · {tr('请提供 UTF-8 游戏翻译 JSON')}") from exc
            except (ValueError, OSError) as exc:
                raise ValueError(f"{path.name} · {error_text(exc)}") from exc
        if not any(doc["rows"] for doc in batch):
            raise ValueError("没有匹配的游戏 Key，请检查所选翻译表")
        self.files = batch
        self.languages = list(dict.fromkeys(lang for doc in batch for lang in doc["locales"]))
        self.match(next((l for l in (self.locale, "zhCN") if l in self.languages), self.languages[0]))

    def match(self, lang):
        self.source = lang
        self.matches = {}
        for doc in self.files:
            for row in doc["rows"]:
                value = unicodedata.normalize("NFC", row["values"].get(lang, ""))
                value = value.replace("\u00a0", " ").replace("\u202f", " ")
                for i in row["ids"]:
                    info = self.matches.setdefault(i, Reference())
                    if value and value not in info.values:
                        info.values.append(value)
                    info.conflict |= row["conflict"]
                    info.shared |= len(row["ids"]) > 1

    def switch(self, lang):
        if lang == styles.KOREAN and not typeface.korean_available():
            raise ValueError("缺少 Windows Malgun Gothic，无法切换到韩文")
        if self.locale != lang:
            if error := self.problem():
                raise ValueError(error)
            switch_language(self.style, lang)
        if lang in self.languages:
            self.match(lang)

    def candidates(self, ids, replace):
        other = self.source != self.locale
        overrides = (self.style["labelsByLocale"].get(self.source, {}) if other
                     else self.style["labels"])
        return [i for i in ids if i in self.matches and not self.matches[i].warning
                and (replace or str(i) not in overrides)
                and (other or self.name(i) != self.matches[i].text)]

    def adopt(self, ids):
        if not ids:
            return 0
        if not all(i in self.matches and self.matches[i].can_use for i in ids):
            raise ValueError("请先核对翻译内容")
        self.switch(self.source)
        before = self.style["labels"].copy()
        for i in ids:
            self.set_name(i, self.matches[i].text)
        if self.glyph_count() <= typeface.MAX_GLYPHS:
            return len(ids)

        # As in the browser editor, free glyphs first and keep the original
        # name whenever accepting another candidate would overflow the atlas.
        self.style["labels"] = before.copy()

        def cost(i):
            self.set_name(i, self.matches[i].text)
            size = self.glyph_count()
            self.set_name(i, before.get(str(i), ""))
            return size

        accepted = 0
        for i in sorted(ids, key=cost):
            self.set_name(i, self.matches[i].text)
            if self.glyph_count() > typeface.MAX_GLYPHS:
                self.set_name(i, before.get(str(i), ""))
            else:
                accepted += 1
        return accepted


BG, PANEL, HEADER, LINE = "#101215", "#171a1e", "#20242a", "#31363d"
INK, SUB, GOLD, RED, MINT = "#f1efe9", "#a0a6af", "#e4ba7b", "#ffa59a", "#70cfb0"
FONT = "Microsoft YaHei UI"


def _label(parent, text="", fg=INK, size=13, bold=False, **kwargs):
    return tk.Label(parent, text=tr(text), fg=fg, bg=parent["bg"], anchor="w", bd=0,
                    font=(FONT, -size, "bold" if bold else "normal"), **kwargs)


def _button(parent, text, command, primary=False, compact=False):
    return tk.Button(parent, text=tr(text), command=command, font=(FONT, -13),
                     bg=GOLD if primary else "#272c33", fg="#1c1811" if primary else INK,
                     activebackground="#f6d19a" if primary else "#353b43",
                     activeforeground="#1c1811" if primary else INK, disabledforeground="#767d85",
                     relief="flat", borderwidth=0, highlightthickness=0, cursor="hand2",
                     padx=8 if compact else 13, pady=3 if compact else 6)


def _entry(parent, var, **kwargs):
    return tk.Entry(parent, textvariable=var, bg=BG, fg=INK, insertbackground=INK, relief="flat",
                    bd=5, highlightthickness=1, highlightbackground=LINE, highlightcolor=GOLD,
                    font=(FONT, -14), **kwargs)


def _choice(parent, items, command, width=12):
    box = ttk.Combobox(parent, values=items, state="readonly", width=width, font=(FONT, -13))
    if items:
        box.current(0)
    box.bind("<<ComboboxSelected>>", lambda e: command())
    box.bind("<MouseWheel>", lambda _: "break")
    return box


def _check(parent, text, value, command):
    return tk.Checkbutton(parent, text=tr(text), variable=value, command=command, bg=parent["bg"],
                          selectcolor=BG, activebackground=parent["bg"], activeforeground=GOLD,
                          highlightthickness=0, cursor="hand2", font=(FONT, -13), fg=INK, bd=0)


class TargetWindow(tk.Toplevel):
    def __init__(self, parent, style, on_apply, on_focus=None):
        self.model = TargetDraft(style)
        super().__init__(parent)
        self.withdraw()
        self.on_apply = on_apply
        self.on_focus = on_focus
        self.title(tr("目标管理") + " · D2RNav")
        self.transient(parent)
        self.configure(bg=BG, padx=16, pady=13)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.selection = None
        self.shown = []
        self.filling = False
        self.query = tk.StringVar(self)
        self.name = tk.StringVar(self)
        self.hex = tk.StringVar(self)
        self.hidden = tk.BooleanVar(self)
        self.replace = tk.BooleanVar(self)
        self._header()
        self._references()
        self._table()
        self._detail()
        self._footer()
        self.query.trace_add("write", lambda *_: self.refresh(top=True))
        self.name.trace_add("write", lambda *_: self._edit())
        self.hex.trace_add("write", lambda *_: self._edit())
        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<Control-f>", self._find)
        # The name entry and tree handle plain Return before toplevel bindings.
        for widget in (self, self.editor, self.tree, self.file_value):
            widget.bind("<Control-Return>", self._commit_key)
        self.refresh(top=True)
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        width = min(sw-32, max(1180, parent.winfo_width()))
        height = min(sh-88, 800)
        self.minsize(min(width, 980), min(height, 570))
        x = (sw-width)//2
        y = max(0, (sh-height-56)//2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.deiconify()
        self.grab_set()
        self.search.focus_set()

    def _header(self):
        bar = tk.Frame(self, bg=BG)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        _label(bar, "目标管理", size=19, bold=True).pack(side="left")
        _label(bar, MODES[self.model.style["mode"]], GOLD).pack(side="left", padx=12)
        _label(bar, "导航语言", SUB).pack(side="left", padx=(12, 7))
        self.language = _choice(bar, (), self._switch, width=17)
        self.language.pack(side="left")
        self.lock = _label(bar, fg=SUB)
        self.lock.pack(side="left", padx=12)
        _button(bar, "导入自定义翻译", self._import).pack(side="right")

    def _references(self):
        box = self.references = tk.Frame(self, bg="#25221c", padx=10, pady=7)
        box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 12))
        _label(box, "文件语言", GOLD).pack(side="left", padx=(0, 7))
        self.reference = _choice(box, (), self._change_source, width=20)
        self.reference.pack(side="left")
        self.matches = _label(box)
        self.matches.pack(side="left", padx=14)
        _button(box, "移除参考", self._unload).pack(side="right")
        self.bulk = _button(box, "采用译名", self._adopt_many)
        self.bulk.pack(side="right", padx=9)
        _check(box, "覆盖已改名项", self.replace, self._status).pack(side="right", padx=7)
        box.grid_remove()

    def _table(self):
        frame = tk.Frame(self, bg=BG)
        frame.grid(row=2, column=0, sticky="nsew", padx=(0, 13))
        bar = tk.Frame(frame, bg=BG)
        bar.pack(fill="x", pady=(0, 10))
        _label(bar, "搜索", SUB).pack(side="left", padx=(0, 8))
        self.search = _entry(bar, self.query, width=9)
        self.search.pack(side="left", fill="x", expand=True)
        self.kinds = (None, *KINDS)
        self.kind = _choice(bar, [tr("全部分类"), *map(tr, KINDS.values())],
                            lambda: self.refresh(top=True), width=11)
        self.kind.pack(side="left", padx=(8, 0))
        self.views = tuple(map(tr, VIEWS))
        self.view = _choice(bar, self.views[:4], lambda: self.refresh(top=True), width=13)
        self.view.pack(side="left", padx=8)
        self.counts = _label(bar, fg=SUB)
        self.counts.pack(side="right")
        style = ttk.Style(self)
        style.configure("Targets.Treeview", background=PANEL, fieldbackground=PANEL,
                        foreground=INK, rowheight=34, font=(FONT, -13), borderwidth=0,
                        bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
        style.map("Targets.Treeview", background=[("selected", "#413426")],
                  foreground=[("selected", "#ffe4b8")])
        style.configure("Targets.Treeview.Heading", background=HEADER, foreground=SUB,
                        borderwidth=0, padding=(3, 8), font=(FONT, -13),
                        bordercolor=LINE, lightcolor=HEADER, darkcolor=HEADER)
        style.configure("Targets.Vertical.TScrollbar", background="#444b54",
                        troughcolor=BG, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE,
                        arrowcolor=SUB)
        style.map("Targets.Treeview.Heading", background=[("active", LINE)])
        self.ticks = [self._box(i) for i in range(3)]
        self.columns = ("id", "default", "kind", "key", "file", "label")
        tree = self.tree = ttk.Treeview(frame, selectmode="browse", columns=self.columns,
                                         style="Targets.Treeview", height=8)
        for key, caption, width, fixed in (
                ("#0", "隐藏", 75, True), ("id", "编号", 52, True),
                ("default", "默认名称", 174, False), ("kind", "分类", 86, True),
                ("key", "游戏 Key", 134, False), ("file", "文件译名", 162, False),
                ("label", "显示名称", 178, False)):
            tree.heading(key, text=tr(caption), anchor="center" if fixed else "w")
            tree.column(key, anchor="center" if fixed else "w", width=width,
                        minwidth=width if fixed else 85, stretch=not fixed)
        tree.heading("#0", command=self._toggle_shown)
        tree.tag_configure("hidden", foreground="#818991")
        tree.tag_configure("changed", foreground=GOLD)
        tree.bind("<Button-1>", self._click)
        tree.bind("<<TreeviewSelect>>", self._select)
        tree.bind("<Double-Button-1>", self._focus_name)
        tree.bind("<Return>", self._focus_name)
        tree.bind("<space>", self._toggle_one)
        tree.bind("<Configure>", self._fit_columns)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview,
                               style="Targets.Vertical.TScrollbar")
        scroll.pack(side="right", fill="y")
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(fill="both", expand=True)

    def _fit_columns(self, event=None):
        # The selected item's key is always available in the right pane.
        # Prioritize the display name over duplicate keys on narrow screens.
        width = self.tree.winfo_width() if event is None else event.width
        columns = ["id", "default", "kind"]
        if width >= (970 if self.model.files else 675):
            columns.append("key")
        if self.model.files:
            columns.append("file")
        columns.append("label")
        self.tree.configure(displaycolumns=columns)
        fixed = sum(self.tree.column(key, "width") for key in ("#0", "id", "kind"))
        cell = max(85, (width - fixed - 6) // (len(columns) - 2))
        for col in columns:
            if col not in ("kind", "id"):
                self.tree.column(col, width=cell)

    def _box(self, state):
        icon = tk.PhotoImage(master=self, width=15, height=15)
        icon.put(GOLD if state else "#69717d", to=(0, 0, 15, 15))
        if not state:
            icon.put(BG, to=(1, 1, 14, 14))
        elif state == 2:
            icon.put(BG, to=(3, 6, 12, 9))
        else:
            for i, y in enumerate([7, 8, 9, 10, 9, 8, 7, 6, 5, 4]):
                icon.put(BG, to=(2+i, y-1, 4+i, y+1))
        return icon

    def _detail(self):
        panel = tk.Frame(self, bg=PANEL, width=328)
        panel.grid(row=2, column=1, sticky="ns")
        panel.pack_propagate(False)
        detail = self.detail = tk.Frame(panel, bg=PANEL, padx=15, pady=10)
        detail.pack(fill="both", expand=True)
        meta = tk.Frame(detail, bg=PANEL)
        meta.pack(fill="x")
        self.category = _label(meta, fg=GOLD)
        self.category.pack(side="left")
        _button(meta, "恢复此项", self._reset, compact=True).pack(side="right")
        self.heading = _label(detail, size=16, bold=True, wraplength=296, justify="left")
        self.heading.pack(fill="x", pady=(3, 0))
        self.key = _label(detail, fg=SUB, wraplength=296, justify="left")
        self.key.pack(fill="x")
        row = tk.Frame(detail, bg=PANEL)
        row.pack(fill="x", pady=(12, 4))
        _label(row, tr("显示名称 · 最多 {limit} 字符", limit=typeface.MAX_CHARS), SUB).pack(side="left")
        self.reset_name = _button(row, "默认名", self._reset_name, compact=True)
        self.reset_name.pack(side="right")
        self.editor = _entry(detail, self.name)
        self.editor.pack(fill="x")
        self.editor.bind("<Return>", self._next)
        color = tk.Frame(detail, bg=PANEL)
        color.pack(fill="x", pady=11)
        _label(color, "单独颜色", SUB).pack(side="left")
        self.swatch = tk.Button(color, width=3, font=(FONT, -13), cursor="hand2", bd=0, command=self._pick_color)
        self.swatch.pack(side="left", padx=(10, 5))
        self.swatch.bind("<Button-3>", lambda _: self._reset_color())
        self.hexbox = _entry(color, self.hex, width=9)
        self.hexbox.pack(side="left")
        self.reset_color = _button(color, "默认色", self._reset_color, compact=True)
        self.reset_color.pack(side="right")
        _check(detail, "隐藏该目标的文字和标记", self.hidden, self._toggle_one).pack(anchor="w")
        self.hint = _label(detail, fg=SUB, wraplength=296, justify="left")
        f = self.source_box = tk.Frame(detail, bg=HEADER, padx=10, pady=7)
        reference = tk.Frame(f, bg=HEADER)
        reference.pack(fill="x", pady=(0, 4))
        self.file_title = _label(reference, fg=GOLD)
        self.file_title.pack(side="left")
        self.single = _button(reference, "采用此项", self._adopt_one, compact=True)
        self.single.pack(side="right")
        self.file_value = tk.Text(f, height=2, width=1, wrap="char", bg=HEADER, fg=INK, font=(FONT, -13),
                                  highlightthickness=0, bd=0, state="disabled")
        scroll = ttk.Scrollbar(f, orient="vertical", command=self.file_value.yview,
                               style="Targets.Vertical.TScrollbar")
        self.file_value.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.file_value.pack(fill="both", expand=True)
        self.empty = _label(panel, "当前筛选条件没有匹配项", SUB)

    def _footer(self):
        foot = tk.Frame(self, bg=BG)
        foot.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        self.apply_button = _button(foot, "应用并预览", self.commit, True)
        self.apply_button.pack(side="right")
        _button(foot, "取消", self.destroy).pack(side="right", padx=12)
        self.budget = _label(foot, fg=SUB)
        self.budget.pack(side="right", padx=14)
        self.notice = _label(foot, fg=SUB, wraplength=540, justify="left")
        self.notice.pack(fill="x", expand=True)

    def _error(self, error):
        messagebox.showerror(tr("目标管理"), error_text(error), parent=self)

    def _status(self, message=""):
        m = self.model
        hidden = m.style["hidden"]
        self.counts.configure(text=tr("{shown} / {total}  ·  已隐藏 {hidden}",
                                      shown=len(self.shown), total=len(IDS), hidden=len(hidden)))
        n = sum(i in hidden for i in self.shown)
        self.tree.heading("#0", image=self.ticks[0 if not n else 1 if n == len(self.shown) else 2])
        error = m.problem()
        if self.selection:
            key = str(self.selection)
            invalid_color = not re.fullmatch("#[a-fA-F0-9]{6}", self.hex.get())
            if invalid_color:
                error = tr("单独颜色需要六位十六进制数，例如 #FF7468")
            self.reset_name.configure(state="normal" if key in m.style["labels"] else "disabled")
            self.reset_color.configure(state="normal" if invalid_color or key in m.style["colors"] else "disabled")
        self.budget.configure(text=tr("字库 {count} / {limit}", count=m.glyph_count(), limit=typeface.MAX_GLYPHS),
                              fg=RED if error else SUB)
        self.apply_button.configure(state="disabled" if error else "normal")
        self.language.configure(state="disabled" if error else "readonly")
        if m.files:
            count = len(m.candidates(self.shown, self.replace.get()))
            missing = m.source == styles.KOREAN and not typeface.korean_available()
            self.bulk.configure(text=tr("采用 {count} 项译名", count=count),
                                state="disabled" if not count or error or missing else "normal")
            info = m.matches.get(self.selection)
            enabled = (info and info.can_use and not missing and not error
                       and (m.source != m.locale or info.text != m.name(self.selection)))
            self.single.configure(state="normal" if enabled else "disabled")
            if missing:
                message = tr("系统缺少 Malgun Gothic，暂时无法采用韩文")
            if not message:
                message = (tr("采用后切换为 {lang}，各语言的修改独立保留。", lang=_language(m.source))
                           if m.source != m.locale else tr("批量采用仅限当前列表，跳过共用键和冲突。"))
        self.notice.configure(text=error or message or tr("点击首列勾选隐藏，点击表头批量切换。双击目标编辑名称。"),
                              fg=RED if error else MINT if message else SUB)

    def _values(self, i):
        m = self.model
        info = m.matches.get(i)
        translation = "—" if not info else tr(info.warning) or info.text
        hidden = i in m.style["hidden"]
        return {
            "image": self.ticks[int(hidden)],
            "tags": ("hidden" if hidden else "changed" if m.changed(i) else "",),
            "values": (f"{i:03}", base_names(m.style)[i], tr(KINDS[m.category(i)]),
                       m.keys.get(i, tr("手动设置")), translation[:60], m.name(i)),
        }

    def refresh(self, top=False, message=""):
        m, tree = self.model, self.tree
        self.lang_ids = language_keys(m.style)
        self.language.configure(values=[_language(k) for k in self.lang_ids])
        self.language.current(self.lang_ids.index(m.locale))
        self.lock.configure(text=tr("韩文 · Malgun Gothic 已锁定") if m.locale == styles.KOREAN else "")
        if m.files:
            self.references.grid()
            self.reference.configure(values=[f"{_language(k)} · {k}" for k in m.languages])
            self.reference.current(m.languages.index(m.source))
            review = sum(bool(info.warning) for info in m.matches.values())
            self.matches.configure(text=tr("{files} 个文件 · 匹配 {matches} 项 · 需核对 {review} 项",
                                           files=len(m.files), matches=len(m.matches), review=review))
        else:
            self.references.grid_remove()
        self.view.configure(values=self.views if m.files else self.views[:4])
        if self.view.current() < 0:
            self.view.current(0)
        self.shown = m.filter(self.query.get(), self.view.current(), self.kinds[self.kind.current()])
        self._fit_columns()
        position = 0 if top else tree.yview()[0]
        tree.delete(*tree.get_children())
        for i in self.shown:
            tree.insert("", "end", iid=str(i), **self._values(i))
        if self.shown:
            new = self.selection if not top and self.selection in self.shown else self.shown[0]
            tree.selection_set(str(new))
            tree.focus(str(new))
            tree.yview_moveto(position)
            self._show(new)
        else:
            self.selection = None
            self.detail.pack_forget()
            self.empty.pack(padx=16, pady=20)
        self._status(message)

    def _show(self, i):
        self.empty.pack_forget()
        self.detail.pack(fill="both", expand=True)
        m = self.model
        self.selection = i
        self.filling = True
        try:
            self.category.configure(text=f"{i:03}  /  {tr(KINDS[m.category(i)])}")
            title = base_names(m.style)[i]
            self.heading.configure(text=title)
            self.key.configure(text=m.keys.get(i, tr("手动设置")))
            self.name.set(m.name(i))
            self._color(m.color(i))
            self.hidden.set(i in m.style["hidden"])
            hint = ("仅用于展示首领样式。" if i == styles.DEMO_BOSS else
                    "预览中已抵达，可单独指定颜色。" if i in ARRIVED else
                    "名称留空后使用默认名称。")
            info = m.matches.get(i)
            if info:
                self.hint.pack_forget()
                self.file_title.configure(text=tr(info.warning or "文件译名"))
                label = " / ".join(info.values).replace("\r", " ").replace("\n", " ")
                self.file_value.configure(state="normal")
                self.file_value.delete("1.0", "end")
                self.file_value.insert("1.0", (label if len(label) <= 80 else label[:79]+"…") or "—")
                self.file_value.yview_moveto(0)
                self.file_value.configure(state="disabled")
                self.source_box.pack(fill="x", pady=(8, 0))
            else:
                self.source_box.pack_forget()
                self.hint.configure(text=tr(hint))
                self.hint.pack(fill="x", pady=7)
        finally:
            self.filling = False

    def _edit(self):
        if self.filling or self.selection is None:
            return
        i, m = self.selection, self.model
        self.model.set_name(i, self.name.get())
        color = self.hex.get().upper()
        if re.fullmatch("#[0-9A-F]{6}", color):
            # Editing the text must not create a new color override.
            if m.color(i).upper() != color:
                m.style["colors"][str(i)] = color
            self.swatch.configure(bg=color, activebackground=color)
        self.tree.item(str(i), **self._values(i))
        self._status()

    def _color(self, color):
        self.hex.set(color.upper())
        self.swatch.configure(bg=color, activebackground=color)

    def _pick_color(self):
        value = colorchooser.askcolor(self.model.color(self.selection), parent=self, title=tr("单独颜色"))[1]
        if value:
            self._color(value)

    def _select(self, _event):
        selected = self.tree.selection()
        if selected and int(selected[0]) != self.selection:
            self._show(int(selected[0]))
            self._status()

    def _click(self, event):
        i = self.tree.identify_row(event.y)
        if i and self.tree.identify_column(event.x) == "#0":
            self.selection = int(i)
            self._toggle_one()
            return "break"

    def _find(self, _event):
        self.search.focus_set()
        self.search.select_range(0, "end")
        return "break"

    def _commit_key(self, _event):
        self.commit()
        return "break"

    def _focus_name(self, event):
        if (self.selection is not None and
                (event.keysym == "Return" or self.tree.identify_region(event.x, event.y) == "cell")):
            self.editor.focus_set()
            self.editor.select_range(0, "end")
            return "break"

    def _next(self, _event):
        if self.selection in self.shown:
            pos = self.shown.index(self.selection)
            if pos + 1 < len(self.shown):
                target = str(self.shown[pos+1])
                self.tree.selection_set(target)
                self.tree.focus(target)
                self.tree.see(target)
                self._select(None)
                self.editor.select_range(0, "end")
        return "break"

    def _toggle_one(self, _event=None):
        if self.selection is not None:
            self.model.hide([self.selection], self.selection not in self.model.style["hidden"])
            self.refresh()
        return "break"

    def _toggle_shown(self):
        if self.shown:
            self.model.hide(self.shown, not set(self.shown).issubset(self.model.style["hidden"]))
            self.refresh()

    def _reset(self):
        self.model.reset(self.selection)
        self.refresh()

    def _reset_name(self):
        self.name.set(base_names(self.model.style)[self.selection])

    def _reset_color(self):
        self.model.style["colors"].pop(str(self.selection), None)
        self._color(self.model.color(self.selection))

    def _switch(self):
        try:
            self.model.switch(self.lang_ids[self.language.current()])
        except ValueError as error:
            self._error(error)
        self.replace.set(False)
        self.refresh()

    def _import(self):
        paths = filedialog.askopenfilenames(parent=self, title=tr("导入游戏翻译 JSON"),
                                             filetypes=[(tr("游戏翻译 JSON"), "*.json")])
        if not paths:
            return
        try:
            self.model.load(paths)
        except ValueError as error:
            self._error(error)
            return
        self.replace.set(False)
        self.kind.current(0)
        self.view.configure(values=self.views)
        self.view.current(4)
        if self.query.get():
            self.query.set("")
        else:
            self.refresh(top=True)

    def _unload(self):
        self.model.clear_files()
        self.view.current(0)
        self.refresh(top=True)

    def _change_source(self):
        self.model.match(self.model.languages[self.reference.current()])
        self.refresh()

    def _adopt_one(self):
        self._adopt([self.selection])

    def _adopt_many(self):
        self._adopt(self.model.candidates(self.shown, self.replace.get()))

    def _adopt(self, ids):
        try:
            count = self.model.adopt(ids)
        except ValueError as error:
            self._error(error)
            return
        note = tr("已采用 {count} 项译名", count=count)
        if count < len(ids):
            note += " " + tr("另有 {count} 项超出字库容量，保留原名。", count=len(ids)-count)
        self.refresh(message=note)

    def commit(self):
        if self.apply_button["state"] == "disabled":
            return
        try:
            self.model.validate()
        except (ValueError, OSError) as error:
            self._error(error)
            return
        self.destroy()
        self.on_apply(self.model.style)
        if self.on_focus is not None:
            # The preview already includes every sample. It can replace one
            # sample with a different visible selection without changing the mod.
            target = self.selection
            if target in SAMPLES or target in self.model.style["hidden"]:
                target = None
            self.on_focus(target)


def open_targets(parent, style, on_apply, on_focus=None):
    """Open a modal target editor, returning immediately to the Tk event loop."""
    return TargetWindow(parent, style, on_apply, on_focus)
