"""Native, offline D2RNav developer builder. No browser or local server."""
import ctypes
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import sys
import time
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk
from PIL import Image, ImageDraw, ImageTk

import desktop_engine as engine
import navwatch
from desktop_common import (LANGUAGES, base_names, language_keys, profile_bytes,
                            read_profile, switch_language, write_output)
from desktop_preview import Preview
from desktop_targets import open_targets
import exporter
import nav
import render
import styles
import typeface


PAGE, PANEL, TILE, LINE = "#101215", "#181b20", "#24282f", "#323740"
TEXT, MUTED, GOLD, GOOD = "#f1efe9", "#adb5c0", "#e4ba7b", "#77daba"
FONT = "Microsoft YaHei UI"
MODES = {"edge":"边缘", "head":"头顶", "feet":"脚下"}
INKS = {"boss":"首领", "quest":"任务", "waypoint":"小站", "normal":"普通目标", "arrived":"已抵达"}
OPTIONS = {"corners":["切角","圆角","直角"], "arrowShape":["经典","三角","折角"],
           "markerShape":["菱形","圆环","十字"], "estimate":["空心","实心"]}
TENTHS = {"x", "y", "stroke", "offsetX", "offsetY"}


def frame(parent, bg=None, **kw):
    return tk.Frame(parent, bg=bg or parent["bg"], **kw)


def label(parent, text="", fg=TEXT, size=10, bold=False, **kw):
    font = (FONT, size, "bold" if bold else "normal")
    return tk.Label(parent, text=text, fg=fg, bg=parent["bg"], font=font, bd=0, **kw)


def button(parent, text, command, primary=False, flat=False, **kw):
    normal, ink = (GOLD,"#211912") if primary else (parent["bg"] if flat else TILE, MUTED if flat else TEXT)
    widget=tk.Button(parent, text=text, command=command, font=(FONT,10,"bold" if primary else "normal"),
                     bg=normal, fg=ink, activebackground="#f5d59f" if primary else "#383d46",
                     activeforeground=ink if primary else TEXT, disabledforeground="#737780",
                     bd=0, highlightthickness=0, relief="flat", cursor="hand2", padx=11, pady=6, **kw)
    # Commit any edited numeric field before a save or a tab switch.
    widget.bind("<ButtonPress-1>",lambda _:widget.focus_set())
    return widget


def highlight(widget, active):
    widget.configure(bg="#463625" if active else widget.master["bg"],fg="#ffdc9e" if active else MUTED)


def toggle(parent, title, variable, command):
    icons=[]
    for on in (False,True):
        photo=Image.new("RGBA",(136,80))
        draw=ImageDraw.Draw(photo)
        draw.rounded_rectangle((0,0,135,79),radius=36,fill="#c69c61" if on else "#454c56")
        left=67 if on else 11
        draw.ellipse((left,11,left+57,68),fill="#fff9ec" if on else "#c4c9d1")
        icons.append(ImageTk.PhotoImage(photo.resize((34,20),Image.Resampling.LANCZOS)))
    bg=parent["bg"]
    box=tk.Checkbutton(parent,text="  "+title,image=icons[0],selectimage=icons[1],compound="left",
                       variable=variable,command=command,anchor="w",indicatoron=False,bd=0,
                       fg=TEXT,bg=bg,selectcolor=bg,activebackground=bg,activeforeground=GOLD,
                       font=(FONT,10),relief="flat",offrelief="flat",cursor="hand2",highlightthickness=0)
    box.icons=icons
    return box


class Slider(tk.Canvas):
    """Integer ticks shared with the checked numeric entry and drag handles."""
    def __init__(self,parent,change):
        super().__init__(parent, width=76,height=22,bg=parent["bg"],bd=0,
                         highlightthickness=0,cursor="hand2",takefocus=1)
        self.lo,self.hi,self.value=0,1,0
        self.change=change
        self.bind("<Configure>",self.paint)
        self.bind("<FocusIn>",self.paint)
        self.bind("<FocusOut>",self.paint)
        self.bind("<ButtonPress-1>",self.pick)
        self.bind("<B1-Motion>",self.pick)
        self.bind("<Left>",lambda e:change(self.value-1))
        self.bind("<Right>",lambda e:change(self.value+1))

    def pick(self,event):
        self.focus_set()
        frac=(event.x-9)/max(1,self.winfo_width()-18)
        self.change(round(self.lo+(self.hi-self.lo)*max(0,min(1,frac))))

    def paint(self,_event=None):
        self.delete("all")
        end=max(10,self.winfo_width()-9)
        x=9+(end-9)*(self.value-self.lo)/max(1,self.hi-self.lo)
        self.create_line(9,11,end,11,fill="#444a54",width=4,capstyle="round")
        self.create_line(9,11,x,11,fill="#b39364",width=4,capstyle="round")
        self.create_oval(x-7,4,x+7,18,fill=GOLD,outline="#ffedd2" if self.tk.call("focus")==str(self) else GOLD)


def combo(parent, choices, current, callback, width=12):
    keys = list(choices)
    menu = ttk.Combobox(parent, state="readonly", width=width, values=list(choices.values()), font=(FONT,10))
    if current in keys:
        menu.current(keys.index(current))
    def select(_):
        index = menu.current()
        menu.selection_clear()
        if index>=0:
            callback(keys[index])
    menu.bind("<<ComboboxSelected>>",select)
    return menu


def theme(root):
    root.configure(bg=PAGE)
    root.option_add("*Font", (FONT,10))
    root.option_add("*TCombobox*Listbox.background", TILE)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", "#56402b")
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffdc9e")
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=PANEL, foreground=TEXT, fieldbackground=TILE, bordercolor=LINE,
                    darkcolor=LINE, lightcolor=LINE, font=(FONT,10), focuscolor=GOLD)
    style.configure("TCombobox", padding=5, arrowsize=13, arrowcolor=MUTED)
    style.map("TCombobox",fieldbackground=[("readonly",TILE)],background=[("readonly",TILE)],
              foreground=[("disabled",MUTED),("readonly",TEXT)],selectbackground=[("readonly",TILE)],
              selectforeground=[("readonly",TEXT)],bordercolor=[("focus",GOLD)])
    style.configure("Vertical.TScrollbar",background="#414652",troughcolor=PANEL,arrowsize=10,
                    arrowcolor=MUTED,bordercolor=PANEL)
    style.configure("TCheckbutton",background=PANEL,indicatorbackground=TILE,indicatorforeground=GOLD)
    style.map("TCheckbutton",background=[("active",PANEL)],foreground=[("disabled",MUTED)],
              indicatorbackground=[("selected",GOLD)],indicatorforeground=[("selected",PAGE)])
    icon = styles.HERE/"app.ico"
    if icon.is_file():
        root.iconbitmap(default=str(icon))


class Builder:
    def __init__(self, root):
        self.root = root
        root.title(f"D2RNav  ·  MOD 样式生成器    {exporter.VERSION}")
        sw, sh = root.winfo_screenwidth(),root.winfo_screenheight()
        root.geometry(f"{min(1450,sw-56)}x{min(900,sh-96)}")
        root.minsize(min(sw-32,1000),min(sh-80,580))
        root.tk.call("tk","scaling",max(1.18,min(float(root.tk.call("tk","scaling")),sw/930,sh/550,1.75)))
        theme(root)
        self.mode, self.tab = "edge","layout"
        self.profiles = {m:styles.defaults(m) for m in MODES}
        self.size = (1920,1080)
        self.guide = tk.BooleanVar(value=True)
        self.controls = {}
        self.palette = {}
        self.past,self.future=[],[]
        self.last_change = None
        self.history_time = 0.
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.pending = self.task = None
        self.revision = 0
        self.exporting = self.closed = self.large = False
        self._header()
        self._workspace()
        self._sidebar()
        self._rebuild()
        self.schedule(0)
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.bind("<Control-z>",lambda e:self.history(False))
        root.bind("<Control-y>",lambda e:self.history(True))
        root.bind("<Escape>",lambda e:self.toggle_large() if self.large else None)
        root.bind("<F11>",lambda e:self.toggle_large())
        root.bind("<MouseWheel>",self.wheel)
        root.after(60,self.poll)

    @property
    def current(self):
        return self.profiles[self.mode]

    def _header(self):
        self.header = bar = frame(self.root,PANEL)
        bar.pack(fill="x")
        brand = frame(bar)
        brand.grid(row=0,column=0,sticky="w",padx=16,pady=12)
        logo = tk.Canvas(brand,bg=PANEL,width=34,height=34,highlightthickness=0)
        logo.pack(side="left",padx=(0,9))
        logo.create_oval(4,4,30,30,outline=GOLD)
        logo.create_polygon(26,7,20,20,7,26,13,13,fill=GOLD)
        logo.create_oval(15,15,19,19,fill=PANEL,outline="")
        label(brand,"D2RNav",size=14,bold=True).pack(side="left")
        label(brand,"   /    样式生成器",MUTED).pack(side="left")
        button(brand,"NavWatch",lambda:navwatch.window(self.root,sys.modules[__name__])).pack(side="left",padx=(10,0))
        bar.columnconfigure(0,weight=1)
        bar.columnconfigure(2,weight=1)
        tabs = frame(bar,TILE)
        tabs.grid(row=0,column=1,padx=8)
        self.modes = {}
        for k,name in MODES.items():
            b=button(tabs,"  "+name+"  ",lambda k=k:self.change_mode(k))
            b.pack(side="left",padx=2,pady=2)
            self.modes[k]=b
        actions=frame(bar)
        actions.grid(row=0,column=2,sticky="e",padx=16)
        button(actions,"导入配置",self.load,flat=True).pack(side="left")
        button(actions,"保存配置",self.save,flat=True).pack(side="left",padx=(3,12))
        self.export_button=button(actions,"  导出 MOD  ",self.export,primary=True)
        self.export_button.pack(side="left")

    def _workspace(self):
        self.body=frame(self.root)
        self.body.pack(fill="both",expand=True,pady=(1,0))
        self.work=left=frame(self.body)
        left.pack(side="left",fill="both",expand=True,padx=16,pady=(0,14))
        bar=frame(left)
        bar.pack(fill="x",pady=12)
        resolution=combo(bar,{s:f"{s[0]} × {s[1]}" for s in styles.RESOLUTIONS},
                         self.size,self.set_size,11)
        resolution.pack(side="left")
        label(bar,"导航语言",MUTED,9).pack(side="left",padx=(14,6))
        self.language_holder=frame(bar)
        self.language_holder.pack(side="left")
        self.guide_button=toggle(bar,"范围框",self.guide,self.toggle_guide)
        self.full_button=button(bar,"全屏",self.toggle_large,flat=True)
        self.full_button.pack(side="right")
        self.photo_button=button(bar,"保存原图",self.snapshot,flat=True)
        self.photo_button.pack(side="right")
        self.status=label(bar,"",GOOD,9)
        self.status.pack(side="right",padx=6)
        self.canvas=Preview(left,self)
        self.canvas.pack(fill="both",expand=True)
        tips=frame(left)
        tips.pack(fill="x",pady=(5,6))
        self.hint=label(tips,"",MUTED,9,anchor="w")
        self.hint.pack(side="left")
        self.restore_button=button(tips,"还原位置和范围",self.restore,flat=True)
        self.restore_button.pack(side="right")
        colors=frame(left,PANEL,highlightthickness=1,highlightbackground=LINE)
        colors.pack(fill="x")
        for i,(k,name) in enumerate(INKS.items()):
            colors.columnconfigure(i,weight=1,uniform="color")
            cell=frame(colors)
            cell.grid(row=0,column=i,pady=10)
            swatch=tk.Canvas(cell,width=22,height=22,bg=PANEL,highlightthickness=0,cursor="hand2")
            swatch.pack(side="left")
            title=label(cell," "+name,size=9,cursor="hand2")
            title.pack(side="left")
            for w in (title,swatch):
                w.bind("<Button-1>",lambda e,k=k:self.pick_color(k))
            self.palette[k]=swatch

    def _sidebar(self):
        self.side=right=frame(self.body,PANEL,width=max(336,int(247*float(self.root.tk.call("tk","scaling")))))
        right.pack(side="right",fill="y")
        right.pack_propagate(False)
        bar=frame(right)
        bar.pack(fill="x",padx=(18,8),pady=(8,4))
        label(bar,"显示设置",size=11,bold=True).pack(side="left")
        button(bar,"恢复默认",self.reset,flat=True).pack(side="right")
        self.redo=button(bar,"重做",lambda:self.history(True),flat=True)
        self.redo.pack(side="right")
        self.undo=button(bar,"撤销",lambda:self.history(False),flat=True)
        self.undo.pack(side="right")
        tabs=frame(right)
        tabs.pack(fill="x",padx=14,pady=(4,10))
        self.tabs={}
        for k,name in (("layout","布局"),("look","外观"),("targets","目标管理")):
            b=button(tabs,name,lambda k=k:self.choose_tab(k),flat=True)
            b.pack(side="left",expand=True,fill="x",padx=1)
            self.tabs[k]=b
        bottom=frame(right)
        bottom.pack(side="bottom",fill="x",padx=13,pady=6)
        label(bottom,f"开发者工具   ·   {exporter.VERSION}",MUTED,9).pack(side="left")
        button(bottom,"关于",self.about,flat=True).pack(side="right")
        self.error=label(right,"","#ffae9d",9,wraplength=305,justify="left",anchor="w")
        self.error.pack(side="bottom",fill="x",padx=17)
        self.scroll=tk.Canvas(right,highlightthickness=0,bd=0,bg=PANEL)
        self.scroller=ttk.Scrollbar(right,command=self.scroll.yview)
        self.scroll.configure(yscrollcommand=self.scroller.set)
        self.scroll.pack(fill="both",expand=True)
        self.form=frame(self.scroll,PANEL)
        self.window=self.scroll.create_window(0,0,window=self.form,anchor="nw")
        self.scroll.bind("<Configure>",self.resize_form)
        self.form.bind("<Configure>",self.form_size)

    def resize_form(self,event):
        self.scroll.itemconfigure(self.window,width=event.width)
        self.form_size()

    def form_size(self, _event=None):
        self.scroll.configure(scrollregion=self.scroll.bbox("all"))
        if self.form.winfo_reqheight()>self.scroll.winfo_height():
            if not self.scroller.winfo_manager():
                self.scroller.pack(side="right",fill="y",before=self.scroll)
        else:
            self.scroller.pack_forget()
            self.scroll.yview_moveto(0)

    def wheel(self,e):
        if not self.large and e.x_root>=self.side.winfo_rootx() and self.form.winfo_reqheight()>self.scroll.winfo_height():
            self.scroll.yview_scroll(-int(e.delta/120),"units")
            return "break"

    def _section(self,title):
        frame(self.form,LINE,height=1).pack(fill="x")
        box=frame(self.form)
        box.pack(fill="x",padx=18,pady=(13,10))
        row=frame(box)
        row.pack(fill="x",pady=(0,5))
        label(row,title,GOLD,10,True).pack(side="left")
        return box,row

    def _range(self,box,key,title,unit="%"):
        row=frame(box)
        row.pack(fill="x",pady=5)
        label(row,title,fg=TEXT,size=10,width=9,anchor="w").pack(side="left")
        label(row,unit,MUTED,9,width=2).pack(side="right",padx=(3,0))
        field=tk.Entry(row,width=6,bg=PAGE,fg=TEXT,font=("Consolas",11),insertbackground=TEXT,
                       bd=0,highlightthickness=1,highlightbackground=LINE,highlightcolor=GOLD,justify="center")
        field.pack(side="right",ipady=4)
        scale=Slider(row,lambda v:self.adjust({key:v},key))
        scale.pack(side="left",fill="x",expand=True,padx=(0,10))
        self.controls[key]=(scale,field)
        field.bind("<Return>",lambda e:self.root.focus_set())
        field.bind("<Escape>",lambda e:self.sync())
        field.bind("<FocusOut>",lambda e:self.commit_number(key,field))

    def commit_number(self,key,field):
        if not field.winfo_exists() or self.controls.get(key,(None,None))[1] is not field:
            return
        factor=10 if key in TENTHS else 1
        try:
            value=float(field.get())*factor
            if abs(value-round(value))>1e-6:
                raise ValueError
            self.adjust({key:round(value)},key)
        except (ValueError,OverflowError):
            self.root.bell()
        self.sync()

    def _choice(self,box,key,title):
        row=frame(box)
        row.pack(fill="x",pady=4)
        label(row,title).pack(side="left")
        if key=="font":
            items=typeface.fonts() if self.current["locale"]!=styles.KOREAN else {typeface.KOREAN_FONT:typeface.KOREAN_NAME}
        else:
            items=dict(zip(styles.CHOICES[key],OPTIONS[key]))
        menu=combo(row,items,self.current[key],lambda v:self.apply(key,v),16)
        menu.pack(side="right")
        if key=="font" and self.current["locale"]==styles.KOREAN:
            menu.configure(state="disabled")
            row.winfo_children()[0].configure(text="字体（韩文锁定）")
        self.controls[key]=menu

    def _checks(self,box,pairs):
        row=frame(box)
        row.pack(fill="x",pady=5)
        for index,(key,title) in enumerate(pairs):
            row.columnconfigure(index,weight=1,uniform="toggle")
            v=tk.BooleanVar(value=self.current[key])
            check=toggle(row,title,v,lambda k=key,v=v:self.apply(k,v.get()))
            check.grid(row=0,column=index,sticky="w")
            self.controls[key]=v
            if key=="autoWidth":
                names=styles.validate(self.current) if self.valid() else base_names(self.current)
                if typeface.adaptive_text(names,dict(self.current,autoWidth=False)):
                    v.set(True)
                    check.configure(state="disabled",text="标签宽度自适应（自动开启）")

    def valid(self):
        try:
            styles.validate(self.current)
            return True
        except ValueError:
            return False

    def _rebuild(self,top=True):
        for key,b in self.modes.items():
            highlight(b,self.mode==key)
        for key,b in self.tabs.items():
            highlight(b,self.tab==key)
        self.tabs["targets"].configure(fg=GOLD)
        self.guide_button.pack_forget()
        if self.mode=="edge":
            self.guide_button.pack(side="left",padx=10)
        self.restore_button.configure(text="还原位置和范围" if self.mode=="edge" else "还原面板布局")
        for w in self.language_holder.winfo_children():
            w.destroy()
        self.language=combo(self.language_holder,{k:LANGUAGES[k] for k in language_keys(self.current)},
                            self.current["locale"],self.change_language,11)
        self.language.pack()
        self.controls.clear()
        self.dimension=None
        for w in self.form.winfo_children():
            w.destroy()
        if self.tab=="layout":
            if self.mode=="edge":
                area,row=self._section("箭头范围")
                self.dimension=label(row,"",MUTED,9)
                self.dimension.pack(side="right")
                self._range(area,"rangeX","宽度")
                self._range(area,"rangeY","高度")
                place,_=self._section("位置偏移")
                self._range(place,"offsetX","左右")
                self._range(place,"offsetY","上下")
            else:
                area,_=self._section("面板位置")
                for k,t in [("x","水平"),("y","垂直"),("scale","缩放")]:
                    self._range(area,k,t)
                grid,_=self._section("面板排布")
                for k,t,u in [("columns","列数","列"),("gapX","列间距","px"),("gapY","行间距","px")]:
                    self._range(grid,k,t,u)
            area,_=self._section("标记大小")
            self._range(area,"arrowSize","远处箭头")
            self._range(area,"markerSize","近处标记")
            area,_=self._section("显示")
            self._checks(area,[("showMarker","显示标记"),("showText","显示文字")])
            self._checks(area,[("hideArrived","抵达后隐藏"),("hideTown","主城隐藏")])
        else:
            area,_=self._section("标记")
            for key,name in (("arrowShape","箭头形状"),("markerShape","近处形状"),("estimate","估算目标")):
                self._choice(area,key,name)
            self._range(area,"stroke","线条粗细","px")
            self._range(area,"markerAlpha","不透明度")
            area,_=self._section("文字")
            self._choice(area,"font","字体")
            self._range(area,"fontSize","字号","px")
            self._checks(area,[("autoWidth","标签宽度自适应")])
            self._range(area,"textAlpha","不透明度")
            self._checks(area,[("outline","描边"),("shadow","阴影")])
            area,_=self._section("底板")
            self.paper=button(area,"",lambda:self.pick_color("background"))
            self.paper.pack(fill="x",pady=4)
            self._choice(area,"corners","边角")
            self._range(area,"backgroundAlpha","不透明度")
        if top:
            self.scroll.yview_moveto(0)
        self.root.after_idle(self.form_size)
        self.sync()


    def sync(self):
        s=self.current
        limits=styles.limits(self.mode)|styles.position_limits(s)
        for key,control in self.controls.items():
            if not isinstance(control,tuple):
                continue
            scale,field=control
            lo,hi=limits[key]
            scale.lo,scale.hi,scale.value=lo,hi,s[key]
            scale.paint()
            field.delete(0,tk.END)
            field.insert(0,f"{s[key]/10:g}" if key in TENTHS else str(s[key]))
        for key,swatch in self.palette.items():
            swatch.delete("all")
            swatch.create_oval(2,2,20,20,fill=s[key],outline="#777c84")
        if self.tab=="look":
            r,g,b=bytes.fromhex(s["background"][1:])
            self.paper.configure(text="底板颜色     "+s["background"].upper(),bg=s["background"],
                                 fg=PAGE if r*.299+g*.587+b*.114>146 else TEXT)
        if self.dimension:
            _,_,rx,ry,_=engine.bounds(s,*self.size)
            self.dimension.configure(text=f"{round(2*rx)} × {round(2*ry)} px")
        self.undo.configure(state="normal" if self.past else "disabled")
        self.redo.configure(state="normal" if self.future else "disabled")
        self.toggle_guide()

    def toggle_guide(self):
        if self.mode!="edge":
            text="拖动面板调整位置"
        else:
            text="拖动框内移动位置，拖动手柄调整范围" if self.guide.get() else "开启范围框即可拖动"
        if all(i in self.current["hidden"] or (self.current["hideArrived"] and x*x+y*y<=16)
               for i,x,y in render.SHOWCASE):
            text="预览中的目标均已隐藏"
        self.hint.configure(text=text)
        self.canvas.guides()

    def toggle_large(self):
        self.large=not self.large
        self.root.attributes("-fullscreen",self.large)
        if self.large:
            self.side.pack_forget()
            self.header.pack_forget()
        else:
            self.header.pack(fill="x",before=self.body)
            self.side.pack(side="right",fill="y")
        self.full_button.configure(text="退出全屏" if self.large else "全屏")

    def choose_tab(self,tab):
        if tab=="targets":
            if not self.exporting:
                return open_targets(self.root,self.current,self.accept)
        elif self.tab!=tab:
            self.tab=tab
            self._rebuild()

    def remember(self, key=None):
        now=time.monotonic()
        if not key or self.last_change!=key or (key!="drag" and now-self.history_time>.6):
            self.past.append(deepcopy(self.current))
            self.past=self.past[-50:]
        self.last_change=key
        self.history_time=now
        self.future.clear()

    def history(self,redo):
        src,dst=(self.future,self.past) if redo else (self.past,self.future)
        if self.exporting or not src:
            return
        dst.append(deepcopy(self.current))
        self.profiles[self.mode]=src.pop()
        self.last_change=None
        self._rebuild(False)
        self.schedule(0)

    def accept(self,style):
        if style==self.current:
            return
        self.remember()
        self.profiles[self.mode]=style
        self._rebuild(False)
        self.schedule(0)

    def change_mode(self,mode):
        if self.exporting or self.mode==mode:
            return
        self.mode=mode
        self.past.clear()
        self.future.clear()
        self.last_change=None
        self._rebuild()
        self.schedule(0)

    def set_size(self,size):
        self.size=size
        self.sync()
        self.schedule(0)

    def change_language(self,key):
        profile=deepcopy(self.current)
        try:
            switch_language(profile,key)
        except ValueError as exc:
            self._rebuild(False)
            messagebox.showerror("无法切换语言",str(exc),parent=self.root)
            return
        self.accept(profile)

    def adjust(self,changes,key,defer=False):
        if self.exporting:
            return
        s=self.current.copy()
        limits=styles.limits(self.mode)
        for k,v in changes.items():
            if k in limits:
                lo,hi=limits[k]
                v=max(lo,min(hi,v))
            s[k]=v
        for k,(lo,hi) in styles.position_limits(s).items():
            s[k]=max(lo,min(hi,s[k]))
        if s==self.current:
            return
        self.remember(key)
        self.profiles[self.mode]=s
        self.sync()
        self.schedule(None if defer else 190)

    def apply(self,key,value):
        if self.exporting or self.current[key]==value:
            return
        if key=="font" and self.current["locale"]==styles.KOREAN:
            return
        self.remember()
        self.current[key]=value
        self.sync()
        self.schedule()

    def reset(self):
        if not self.exporting:
            self.accept(styles.defaults(self.mode))

    def restore(self):
        if self.exporting:
            return
        keys=styles.EDGE_DEFAULTS if self.mode=="edge" else ("x","y","scale","columns","gapX","gapY")
        base=styles.defaults(self.mode)
        self.accept(self.current|{k:base[k] for k in keys})

    def pick_color(self,key):
        if not self.exporting:
            color=colorchooser.askcolor(color=self.current[key],parent=self.root,title=INKS.get(key,"底板")+"颜色")[1]
            if color:
                self.apply(key,color.upper())

    def _state(self,text,fg=MUTED,error=""):
        self.status.configure(text=text,fg=fg)
        self.error.configure(text=error[:300])
        active="normal" if fg==GOOD else "disabled"
        self.export_button.configure(state=active)
        self.photo_button.configure(state=active)

    def schedule(self,ms=150):
        self.revision+=1
        if self.pending:
            self.root.after_cancel(self.pending)
            self.pending=None
        self._state("正在预览…")
        if ms is not None:
            self.pending=self.root.after(ms,self.start_preview)

    def start_preview(self):
        self.pending=None
        if self.task:
            self.pending=self.root.after(75,self.start_preview)
            return
        self.task=(self.revision,None,self.pool.submit(engine.preview,deepcopy(self.current),self.size))

    def poll(self):
        if self.closed:
            return
        if self.task and self.task[2].done():
            rev,path,future=self.task
            self.task=None
            if path:
                self.exporting=False
                self.root.attributes("-disabled",False)
                self.root.lift()
            if rev==self.revision:
                try:
                    result=future.result()
                    if path:
                        image,data,report=result
                        write_output(path,data)
                        self.canvas.show(image)
                        self._state("已校验并导出",GOOD)
                        messagebox.showinfo("导出完成",f"{report['name']}   ·   {report['fileCount']} 个文件\n\n{path}",parent=self.root)
                    else:
                        self.canvas.show(result)
                        self._state("已更新",GOOD)
                except Exception as exc:
                    if path:
                        self._state("未导出",GOOD)
                        messagebox.showerror("导出失败",str(exc),parent=self.root)
                    else:
                        self._state("预览未更新","#ff9e90",str(exc))
        self.root.after(55,self.poll)

    def filename(self,kind,suffix,name):
        path=filedialog.asksaveasfilename(parent=self.root,title=kind,initialfile=name+suffix,
            defaultextension=suffix,filetypes=[(kind,"*"+suffix)])
        if path and not path.lower().endswith(suffix):
            path+=suffix
            if Path(path).exists() and not messagebox.askyesno("文件已存在","替换 "+path+" ？",parent=self.root):
                return ""
        return path

    def export(self):
        if self.exporting or self.task or self.pending or self.export_button["state"]=="disabled":
            return
        path=self.filename("导出 MOD",".zip",nav.MODES[self.mode])
        if path:
            self.exporting=True
            self._state("正在编译和校验…")
            self.root.attributes("-disabled",True)
            self.task=(self.revision,path,self.pool.submit(engine.generate,deepcopy(self.current),self.size))

    def save(self):
        try:
            data=profile_bytes(self.current)
            path=self.filename("保存配置",".json",nav.MODES[self.mode]+".display")
            if path:
                write_output(path,data)
        except Exception as exc:
            messagebox.showerror("保存失败",str(exc),parent=self.root)

    def load(self):
        path=filedialog.askopenfilename(parent=self.root,title="导入显示配置",filetypes=[("显示配置","*.json")])
        if not path:
            return
        try:
            profile=read_profile(path)
            self.change_mode(profile["mode"])
            self.accept(profile)
        except Exception as exc:
            messagebox.showerror("导入失败",str(exc),parent=self.root)

    def snapshot(self):
        if self.canvas.frame is None:
            return
        name=f"{nav.MODES[self.mode]}-{self.current['locale']}-{self.size[0]}x{self.size[1]}"
        path=self.filename("保存原图",".png",name)
        if path:
            try:
                write_output(path,engine.png_bytes(self.canvas.frame))
            except (OSError,ValueError) as exc:
                messagebox.showerror("保存失败",str(exc),parent=self.root)

    def about(self):
        window=tk.Toplevel(self.root)
        window.title("关于 D2RNavBuilder")
        window.geometry("690x480")
        window.transient(self.root)
        box=tk.Text(window,bg=PANEL,fg=TEXT,padx=16,pady=16,wrap="word",font=(FONT,10))
        box.pack(fill="both",expand=True)
        info=styles.HERE/"NOTICE.txt"
        box.insert("1.0",f"D2RNavBuilder    {exporter.VERSION}   ·   游戏构建 {nav.GAME_BUILD}\n\n"
                   "离线开发者工具。仅将生成的 MOD ZIP 提供给玩家。\n\n")
        if info.is_file():
            box.insert("end",info.read_text(encoding="utf-8"))
        box.configure(state="disabled")

    def close(self):
        if self.exporting:
            return
        self.closed=True
        self.pool.shutdown(wait=True,cancel_futures=True)
        render.close()
        self.root.destroy()


def main():
    args=sys.argv[1:]
    if args:
        if len(args)==3 and args[0]=="--navwatch":
            import json
            navwatch.export(json.loads(Path(args[1]).read_text(encoding="utf-8-sig")),args[2])
        elif len(args)==2 and args[0]=="--self-test" and args[1].lower().endswith(".json"):
            engine.verify_all(Path(args[1]))
        elif len(args)==3 and args[0]=="--export" and args[2].lower().endswith(".zip"):
            profile=read_profile(args[1])
            _,data,_=engine.generate(profile,(1920,1080))
            write_output(args[2],data)
        else:
            raise ValueError("用法：D2RNavBuilder.exe --export 配置.json 输出.zip 或 --self-test 报告.json")
        return
    ctypes.windll.user32.SetProcessDPIAware()
    root=tk.Tk()
    root.report_callback_exception=lambda kind,err,tb:messagebox.showerror("操作失败",str(err),parent=root)
    Builder(root)
    root.mainloop()


if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        if len(sys.argv)>1:
            if sys.stderr:
                print(str(exc),file=sys.stderr)
            sys.exit(1)
        messagebox.showerror("D2RNavBuilder",str(exc))
        sys.exit(1)
    finally:
        render.close()
