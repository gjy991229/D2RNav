"""Local project, acknowledgements and support pages. Links open on explicit clicks."""
import json
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from PIL import Image, ImageTk

from tools.display.editor_i18n import tr
from tools.display.editor_widgets import button, compass, frame, label, line
from tools.display.settings_canvas import BG, CARD, FG, FONT, GOLD, LINE, MUTE, TILE

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "about"
NOTICES = (Path(sys._MEIPASS) / "renderer" if getattr(sys, "frozen", False)
           else HERE.parents[1] / "developer") / "NOTICE.txt"
QQ_GROUP = "1070676143"
REPOSITORY = "https://github.com/gjy991229/D2RNav"
LINKS = {
    "GitHub": REPOSITORY,
    "Gitee": "https://gitee.com/garyi7e/D2RNav/releases",
    "查看新版": REPOSITORY + "/releases/latest",
}


def sponsor_names():
    entries = json.loads((ASSETS / "sponsors.json").read_text("utf-8-sig"))
    if not isinstance(entries, list):
        raise ValueError("sponsors.json")
    return tuple(dict.fromkeys(s.strip() for s in entries if isinstance(s, str) and s.strip()))


class AboutDialog(tk.Toplevel):
    def __init__(self, parent, version, build):
        super().__init__(parent, bg=BG)
        self.withdraw()
        self.title(tr("关于") + "  /  D2RNav")
        self.transient(parent)
        self.resizable(False, False)
        self.bind("<Escape>", self.back)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self.panel = self.return_to = None
        self.pictures = []
        self.home = frame(self, CARD)
        self.home.pack(fill="both", expand=True)
        header = frame(self.home)
        header.pack(fill="x", padx=24, pady=(22, 16))
        compass(header, 56).pack(side="left", padx=(0, 14))
        identity = frame(header)
        identity.pack(side="left")
        brand = frame(identity)
        brand.pack(anchor="w")
        label(brand, "D2RNav", FG, 23, True).pack(side="left")
        label(brand, f"v{version}", GOLD, 13, True).pack(side="left", padx=10)
        label(identity, "导航与怪物标记编辑器", MUTE, 13).pack(anchor="w")
        label(header, f"HD  ·  {build}", MUTE, 12).pack(side="right", padx=4)
        line(self.home)
        body = frame(self.home)
        body.pack(fill="x", padx=24, pady=(17, 14))
        links = frame(body)
        links.pack(fill="x")
        for i, (title, url) in enumerate(LINKS.items()):
            links.columnconfigure(i, weight=1, uniform="link")
            button(links, tr(title) + "  ↗", lambda address=url: self.visit(address),
                   padx=6).grid(row=0, column=i, sticky="ew", padx=(0 if not i else 6, 0))

        group = frame(body, BG)
        group.pack(fill="x", pady=(14, 10))
        label(group, "交流反馈 QQ 群", MUTE, 13).pack(side="left", padx=(14, 10), pady=16)
        label(group, QQ_GROUP, FG, 16, True).pack(side="left")
        self.copy_button = button(group, "复制", self.copy, pady=4)
        self.copy_button.pack(side="right", padx=10)
        self.names = sponsor_names()
        actions = frame(body)
        actions.pack(fill="x")
        self.thanks_button = button(actions, tr("感谢赞助名单") + f"  ·  {len(self.names)}",
                                    self.thanks, padx=8)
        self.thanks_button.pack(side="left", fill="x", expand=True)
        self.support_button = button(actions, "♡  " + tr("赞助支持作者"), self.support, padx=8)
        self.support_button.configure(fg=GOLD, bg="#423526")
        self.support_button.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.feedback = label(body, "感谢支持 D2RNav", MUTE, 12)
        self.feedback.pack(pady=(14, 0))
        line(self.home)
        footer = frame(self.home)
        footer.pack(fill="x", padx=24, pady=10)
        label(footer, "© 2026 D2RHub contributors", MUTE, 12).pack(side="left")
        self.license_button = button(footer, "许可声明", self.licenses, pady=4)
        self.license_button.pack(side="right")
        self._center()
        self.deiconify()
        self.grab_set()
        self.copy_button.focus_set()

    def _center(self):
        self.update_idletasks()
        w, h = max(472, self.winfo_reqwidth()), self.winfo_reqheight()
        parent = self.master
        x = parent.winfo_rootx() + (parent.winfo_width() - w)//2
        y = parent.winfo_rooty() + (parent.winfo_height() - h)//2
        self.geometry(f"{w}x{h}+{x}+{y}")

    def copy(self):
        self.clipboard_clear()
        self.clipboard_append(QQ_GROUP)
        self.copy_button.configure(text=tr("已复制"), fg="#87d6b6")

    def visit(self, url):
        try:
            os.startfile(url)
        except OSError:
            messagebox.showerror(tr("关于"), tr("无法打开浏览器") + "\n" + url, parent=self)

    def _page(self, title, origin):
        self.return_to = origin
        self.home.pack_forget()
        self.panel = frame(self)
        self.panel.pack(fill="both", expand=True)
        header = frame(self.panel, CARD)
        header.pack(fill="x")
        label(header, title, GOLD, 16, True).pack(side="left", padx=18)
        back = button(header, "返回", self.back, pady=4)
        back.pack(side="right", padx=14, pady=10)
        back.focus_set()
        return self.panel

    def back(self, _=None):
        if self.panel is None:
            self.destroy()
            return
        self.panel.destroy()
        self.panel = None
        self.pictures.clear()
        self.home.pack(fill="both", expand=True)
        self._center()
        self.return_to.focus_set()
        if self.return_to is self.support_button:
            self.feedback.configure(text=tr("感谢你的支持！"), fg=GOLD)

    def thanks(self):
        panel = self._page("感谢赞助名单", self.thanks_button)
        label(panel, "感谢以下朋友对 D2RHub 的支持", MUTE).pack(pady=(16, 4))
        grid = frame(panel)
        grid.pack(padx=16, pady=12, fill="x")
        for col in range(3):
            grid.columnconfigure(col, weight=1, uniform="name")
        for i, name in enumerate(self.names):
            # Sponsor names are user content, never translation keys.
            tk.Label(grid, text=name, bg=TILE, fg=FG, font=(FONT, -13), wraplength=140,
                     bd=0, pady=4).grid(row=i//3, column=i%3, padx=3, pady=3, sticky="nsew")
        if not self.names:
            label(grid, "暂无赞助名单").grid(columnspan=3)
        self._center()

    def support(self):
        panel = self._page("赞助支持作者", self.support_button)
        height = min(480, self.winfo_screenheight() - 240)
        for filename, caption in (("vx.jpg", "微信支付"), ("zfb.jpg", "支付宝")):
            column = frame(panel)
            column.pack(side="left", padx=12, pady=14)
            with Image.open(ASSETS / filename) as original:
                original.thumbnail((380, height), Image.Resampling.LANCZOS)
                photo = ImageTk.PhotoImage(original, master=self)
            self.pictures.append(photo)
            label(column, caption, FG, 14, True).pack(pady=(0, 8))
            tk.Label(column, image=photo, bg=BG, bd=0).pack()
        self._center()

    def licenses(self):
        panel = self._page("许可声明", self.license_button)
        bar = ttk.Scrollbar(panel, orient="vertical")
        bar.pack(side="right", fill="y")
        text = tk.Text(panel, width=75, height=22, wrap="word", font=(FONT, -13), relief="flat",
                       bg=BG, fg=FG, selectbackground=LINE, padx=18, pady=12, yscrollcommand=bar.set)
        bar.configure(command=text.yview)
        text.pack(fill="both", expand=True)
        text.insert("1.0", tr("MIT 许可适用于原创代码与文档。游戏资源、商标、字体及第三方内容的权利归各自权利人。D2RNav 与游戏官方无关联。") + "\n\n" + NOTICES.read_text("utf-8-sig"))
        text.configure(state="disabled")
        self._center()
