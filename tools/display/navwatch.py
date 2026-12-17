"""Portable NavWatch loose-file exporter shared by the GUI and CLI."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from scripts.wayfinder.core.shad import replace_permutation, u32

ASSETS = (
    Path(sys._MEIPASS) / "navwatch"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[2] / "artifacts/grid/load/builder"
)
MODES = {"Full": "全屏", "Map": "小地图", "Head": "头顶", "Feet": "脚下"}
POSITIONS = {"center": "中央", "left": "左上", "right": "右上"}
DEFAULT = {
    "mode": "Full",
    "rangeX": 80,
    "rangeY": 80,
    "bottom": 240,
    "diagnostics": True,
    "labels": True,
    "followMap": False,
    "hiddenPosition": "center",
    "offset": 0,
}
RANGES = {"rangeX": (10, 100), "rangeY": (10, 100), "bottom": (0, 440)}
OFFSETS = (-120, -60, -30, 0, 30, 60, 120)
GRID = "data/hd/shaders/cs_light_grid_c.bin"
UI = "data/hd/shaders/ps_ui_p.bin"
COMPOSE = "data/hd/shaders/ps_compose_p.bin"


def settings(values):
    if not isinstance(values, dict) or values.keys() - DEFAULT.keys():
        raise ValueError("配置项不正确")
    s = DEFAULT | values
    for k, v in DEFAULT.items():
        if type(s[k]) is not type(v):
            raise ValueError(f"{k} 类型错误")
    if (
        s["mode"] not in MODES
        or s["hiddenPosition"] not in POSITIONS
        or s["offset"] not in OFFSETS
    ):
        raise ValueError("不支持的模式、地图位置或面板偏移")
    for k, (low, high) in RANGES.items():
        if not low <= s[k] <= high:
            raise ValueError(f"{k} 超出 {low}–{high}")
    return s


def grid_shader(blob, template, s, work):
    packed = s["rangeX"] | (s["rangeY"] << 8) | (s["bottom"] << 16)
    key = b"__NAVWATCH_OPTIONS__"
    if template.count(key) != 1:
        raise ValueError("布局模板版本错误")
    (work / "grid.ll").write_bytes(template.replace(key, str(packed).encode()))
    run = subprocess.run(
        [
            str(ASSETS / "shader_tool.exe"),
            "assemble",
            "grid.ll",
            "grid.dxil",
            str(ASSETS),
        ],
        cwd=work,
        check=False,
        capture_output=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=90,
    )
    if run.returncode:
        raise RuntimeError("布局编译失败 " + run.stderr.decode(errors="replace")[-400:])
    raw = (work / "grid.dxil").read_bytes()
    table = blob.index(b"PRM[PRM[")
    offset = table + u32(blob, table + 20) + u32(blob, table + 28) + 92
    return replace_permutation(blob, raw, hashlib.sha256(blob[offset:]).hexdigest())


def export(values, destination):
    s = settings(values)
    mode = s["mode"]
    name = "NavWatch" + mode + "Load"
    directory = Path(destination).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / name
    if target.exists():
        raise FileExistsError(f"{name} 已存在，请选择另一个输出目录。")
    with (
        zipfile.ZipFile(ASSETS / "navwatch.zip") as archive,
        tempfile.TemporaryDirectory(dir=directory) as temp,
    ):
        catalog = json.loads(archive.read("catalog.json"))
        entry = catalog["packages"][name]
        entries = entry["entries"].copy()
        if mode == "Full":
            variant = f"full{int(s['diagnostics'])}{int(s['labels'])}"
            entries[UI] = catalog["variants"][variant]
        else:
            variant = (
                "map" + ("follow" if s["followMap"] else s["hiddenPosition"])
                if mode == "Map"
                else mode + str(s["offset"])
            )
            entries[COMPOSE] = catalog["variants"][variant]
        work = Path(temp)
        root = work / name / (name + ".mpq")
        total = hashlib.sha256()
        for key, expected in sorted(entries.items()):
            data = archive.read(expected)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("资源校验失败 " + key)
            if key == GRID and mode == "Full":
                data = grid_shader(data, archive.read("settings.ll"), s, work)
            dest = root / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            if dest.read_bytes() != data:
                raise OSError("回读失败 " + key)
            total.update(key.encode() + b"\0" + hashlib.sha256(data).digest())
        digest = total.hexdigest()
        if s == DEFAULT | {"mode": mode} and digest != entry["sha256"]:
            raise ValueError("默认配置生成结果与构建基准不一致")
        (work / name).rename(target)
    return target, digest


def window(parent, ui):
    import tkinter as tk
    from concurrent.futures import ThreadPoolExecutor
    from tkinter import filedialog, messagebox, ttk

    top = tk.Toplevel(parent)
    top.title("NavWatch  ·  导航与怪物地图")
    top.configure(bg=ui.PAGE)
    top.transient(parent)
    top.grab_set()
    top.resizable(False, False)
    panel = ui.frame(top, ui.PANEL)
    panel.pack(padx=14, pady=14, fill="both", expand=True)
    ui.label(panel, "NavWatch", ui.GOLD, 16, True).pack(
        anchor="w", padx=20, pady=(14, 1)
    )
    ui.label(panel, "独立配置  ·  松散文件  ·  含怪物标记与词缀", ui.MUTED, 10).pack(
        anchor="w", padx=20
    )
    items = {
        k: (tk.BooleanVar if isinstance(v, bool) else tk.StringVar)(top, value=v)
        for k, v in DEFAULT.items()
    }
    modes = ui.frame(panel)
    modes.pack(fill="x", padx=18, pady=(16, 6))
    body = ui.frame(panel)
    body.pack(fill="x", padx=18)
    output = tk.StringVar(top)

    def preview(*_):
        canvas.delete("all")
        canvas.create_rectangle(0, 0, 432, 243, fill="#121619", outline="")
        try:
            s = profile()
        except (ValueError, tk.TclError):
            return
        x, y = 216, 121.5
        mode = s["mode"]
        if mode == "Full":
            rx = x * s["rangeX"] / 100
            ry = y * s["rangeY"] / 100
            floor = 243 - s["bottom"] * 0.225
            canvas.create_rectangle(0, floor, 432, 243, fill="#322b22", outline="")
            canvas.create_rectangle(
                x - rx, y - ry, x + rx, min(y + ry, floor), outline=ui.GOLD, dash=(5, 3)
            )
            canvas.create_text(x, 233, text="底部预留", fill=ui.MUTED)
            for xx, yy, txt in [(x + rx, y, "出口"), (x, min(y + ry, floor), "小站")]:
                canvas.create_text(xx, yy, text="▶" if xx > x else "▼", fill=ui.GOLD)
                if s["labels"]:
                    canvas.create_text(xx - 24, yy - 12, text=txt, fill=ui.TEXT)
        elif mode == "Map":
            pos = s["hiddenPosition"]
            if s["followMap"]:
                canvas.create_text(x, 68, text="关图后隐藏导航", fill=ui.MUTED)
            else:
                if pos != "center":
                    x, y = (72 if pos == "left" else 360), 41
                w, h = (96, 56) if pos == "center" else (64, 32)
                canvas.create_rectangle(
                    x - w, y - h, x + w, y + h, outline=ui.GOLD, dash=(4, 2)
                )
        else:
            yy = 243 * ((0.347 if mode == "Head" else 0.597) + s["offset"] / 1000)
            canvas.create_text(x, yy, text="◀  出口      小站  ▶", fill=ui.GOLD)
        canvas.create_text(x, y, text="✦", fill="#81d8e1", font=(ui.FONT, 13))
        output.set("-mod NavWatch" + mode + "Load -txt")

    canvas = tk.Canvas(panel, width=432, height=243, highlightthickness=0)
    canvas.pack(pady=10, padx=20)
    ui.label(panel, "范围示意  ·  底部预留按 1080p 等比换算", ui.MUTED, 9).pack(
        anchor="w", padx=20
    )
    tk.Label(
        panel, textvariable=output, bg=ui.PANEL, fg=ui.GOOD, font=("Consolas", 11)
    ).pack(anchor="w", padx=20, pady=8)

    def profile():
        return settings({k: type(v)(items[k].get()) for k, v in DEFAULT.items()})

    def tick(row, key, title):
        tk.Checkbutton(
            row,
            text=title,
            variable=items[key],
            command=preview,
            bg=ui.PANEL,
            fg=ui.TEXT,
            activebackground=ui.PANEL,
            activeforeground=ui.TEXT,
            selectcolor=ui.TILE,
            font=(ui.FONT, 10),
        ).pack(side="left")

    def row():
        r = ui.frame(body)
        r.pack(fill="x", pady=3)
        return r

    def select(mode):
        items["mode"].set(mode)
        for w in body.winfo_children():
            w.destroy()
        for k, b in choices.items():
            b.configure(fg=ui.GOLD if k == mode else ui.MUTED)
        if mode == "Full":
            for key, title in [
                ("rangeX", "水平范围 %"),
                ("rangeY", "垂直范围 %"),
                ("bottom", "底部预留 px"),
            ]:
                r = row()
                ui.label(r, title).pack(side="left")
                lo, hi = RANGES[key]
                tk.Spinbox(
                    r,
                    from_=lo,
                    to=hi,
                    width=5,
                    textvariable=items[key],
                    font=(ui.FONT, 10),
                    bg=ui.TILE,
                    fg=ui.TEXT,
                    buttonbackground=ui.LINE,
                ).pack(side="right")
                tk.Scale(
                    r,
                    from_=lo,
                    to=hi,
                    variable=items[key],
                    orient="horizontal",
                    length=242,
                    showvalue=False,
                    bg=ui.PANEL,
                    highlightthickness=0,
                    troughcolor=ui.TILE,
                    activebackground=ui.GOLD,
                ).pack(side="right", padx=6)
            r = row()
            tick(r, "labels", "目标文字")
            tick(r, "diagnostics", "玩家图标下方状态提示")
        elif mode == "Map":
            tick(row(), "followMap", "随小地图开关显示")
            r = row()
            ui.label(r, "关图后的回退位置").pack(side="left")
            for k, v in POSITIONS.items():
                ui.button(
                    r, v, lambda k=k: items["hiddenPosition"].set(k), flat=True
                ).pack(side="left", padx=5)
            tk.Label(
                row(), textvariable=items["hiddenPosition"], bg=ui.PANEL, fg=ui.GOLD
            ).pack(side="left")
        else:
            r = row()
            ui.label(r, "垂直偏移  ·  千分之屏高").pack(side="left")
            ttk.Combobox(
                r,
                textvariable=items["offset"],
                values=OFFSETS,
                state="readonly",
                width=9,
            ).pack(side="right")
        preview()

    choices = {}
    for key, title in MODES.items():
        choices[key] = ui.button(modes, "  " + title + "  ", lambda k=key: select(k))
        choices[key].pack(side="left", padx=2, expand=True, fill="x")
    for v in items.values():
        v.trace_add("write", preview)

    def load():
        path = filedialog.askopenfilename(
            parent=top, filetypes=[("NavWatch", "*.json")]
        )
        if path:
            try:
                s = settings(json.loads(Path(path).read_text(encoding="utf-8-sig")))
            except (ValueError, OSError, TypeError) as exc:
                return messagebox.showerror("配置无效", str(exc), parent=top)
            for key, value in s.items():
                items[key].set(value)
            select(s["mode"])

    def save():
        path = filedialog.asksaveasfilename(
            parent=top, defaultextension=".json", initialfile="NavWatch.json"
        )
        if path:
            Path(path).write_text(json.dumps(profile(), indent=2), encoding="utf8")

    def generate():
        s = profile()
        dest = filedialog.askdirectory(
            parent=top, title="选择输出父目录，例如游戏的 mods 目录"
        )
        if not dest:
            return
        for button in actions.winfo_children():
            button.configure(state="disabled")
        pool = ThreadPoolExecutor(1)
        task = pool.submit(export, s, dest)
        top.protocol("WM_DELETE_WINDOW", lambda: None)

        def done():
            if not task.done():
                top.after(70, done)
                return
            pool.shutdown()
            top.protocol("WM_DELETE_WINDOW", top.destroy)
            for button in actions.winfo_children():
                button.configure(state="normal")
            try:
                path, digest = task.result()
            except (
                OSError,
                ValueError,
                RuntimeError,
                subprocess.SubprocessError,
                zipfile.BadZipFile,
            ) as exc:
                return messagebox.showerror("导出失败", str(exc), parent=top)
            messagebox.showinfo(
                "已校验全部文件",
                f"{path}\n\n-mod {path.name} -txt\n\nSHA-256\n{digest}",
                parent=top,
            )

        done()

    actions = ui.frame(panel)
    actions.pack(fill="x", padx=18, pady=(0, 16))
    ui.button(actions, "导入配置", load, flat=True).pack(side="left")
    ui.button(actions, "保存配置", save, flat=True).pack(side="left")
    ui.button(actions, " 导出松散目录 ", generate, primary=True).pack(side="right")
    select("Full")
