"""D2RNav integrated renderer. The same compiler serves local builds and the portable EXE."""

from __future__ import annotations

import hashlib
import json
import re
import struct
import sys
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from tools.bin_full.compute.portable import compile_bin
from tools.bin_full.ui import modes
from tools.bin_full.ui.build import link
from scripts.wayfinder.mod_metadata import BUILD_BYTES, BUILD_FILE

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from . import adaptive, d3dcompile, grid_link, typeface
else:
    import adaptive
    import d3dcompile
    import grid_link
    import typeface

ASSETS = (
    Path(sys._MEIPASS) / "renderer"
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parents[2] / "artifacts/grid/studio"
)
MODES = {"Full": "全屏", "Map": "小地图", "Head": "头顶", "Feet": "脚下"}
LANGS = {"zhCN": "简体中文", "enUS": "English", "koKR": "한국어"}
SIDES = {"center": "中央", "left": "左上", "right": "右上"}
DEFAULT = dict(
    mode="Full",
    language="zhCN",
    rangeX=80,
    rangeY=80,
    bottom=240,
    diagnostics=True,
    labels=True,
    arrows=True,
    offsetX=0,
    offsetY=0,
    panelScale=100,
    rowGap=4,
    colGap=4,
    markerScale=100,
    navAlpha=100,
    plateAlpha=72,
    town=True,
    arrived=True,
    approximate=True,
    waypoints=True,
    fontSize=21,
    font="auto",
    monsters=True,
    dots=True,
    crowns=True,
    bosses=True,
    affixes=True,
    immunities=True,
    auras=True,
    family=True,
    names=True,
    bossNames=True,
    dangerNames=True,
    eliteDots=False,
    affixMask=63,
    immuneMask=63,
    auraMask=7,
    classColors=True,
    dotSize=100,
    crownSize=100,
    monsterAlpha=100,
    monsterPlate=76,
    mapScale=100,
    markerTint=False,
    normalColor="#85DEFF",
    goalColor="#FFC440",
    waypointColor="#A694FF",
    arrivedColor="#17D475",
    dotColor="#00FFFF",
    crownColor="#FFD34D",
    bossColor="#FF7340",
    hidden=[],
    renames={},
    navLocale="",
    labelsByLocale={},
    targetColors={},
)
RANGES = {
    "rangeX": (10, 100),
    "rangeY": (10, 100),
    "bottom": (0, 440),
    "offsetX": (-460, 460),
    "offsetY": (-340, 340),
    "panelScale": (45, 200),
    "rowGap": (0, 40),
    "colGap": (0, 80),
    "markerScale": (45, 145),
    "navAlpha": (5, 100),
    "plateAlpha": (0, 100),
    "fontSize": (16, 21),
    "dotSize": (50, 125),
    "crownSize": (50, 120),
    "monsterAlpha": (5, 100),
    "monsterPlate": (0, 100),
    "mapScale": (50, 150),
}
BIN = "data/hd/shaders/cs_light_bin_c.bin"
GRID = "data/hd/shaders/cs_light_grid_c.bin"
GA = "data/hd/shaders/ps_global_attenuation_p.bin"
UI = "data/hd/shaders/ps_ui_p.bin"
UNITS = {"data/hd/global/ui/automap/units" + suffix + ".sprite" for suffix in ("", ".lowend")}
FILTERS = {
    "affixMask": ("诅咒", "多重", "石肤", "火", "电", "冰"),
    "immuneMask": ("物理", "魔法", "火", "电", "冰", "毒"),
    "auraMask": ("狂热", "审判", "专注"),
}


def monster_profile(s, name):
    """Presets leave sizes, colours and all navigation edits untouched."""
    if name == "Off":
        return dict(s, monsters=False)
    if name not in ("Prism", "Pulse", "Crown"):
        raise ValueError(name)
    fields = ("monsters", "dots", "crowns", "eliteDots", "bosses", "names",
              "bossNames", "dangerNames", "markerTint", *FILTERS)
    result = s | {k: DEFAULT[k] for k in fields}
    result["classColors"] = name == "Prism"
    for k in ("family", "auras", "affixes", "immunities"):
        result[k] = name != "Crown"
    return result


def effective(s):
    s = s.copy()
    for key, mask in zip(("affixes", "immunities", "auras"), FILTERS):
        s[key] = s[key] and bool(s[mask])
    s["names"] &= s["bossNames"] or s["dangerNames"]
    s["monsters"] &= any(s[k] for k in (
        "dots", "crowns", "bosses", "names", "family", "auras", "affixes", "immunities"
    ))
    return s


@lru_cache(maxsize=3)
def names(lang):
    with zipfile.ZipFile(ASSETS / "render.zip") as z:
        return tuple(json.loads(z.read(lang + ".json")))


def settings(values):
    if isinstance(values, dict):
        # Retired fallback fields from 3.0 and early 3.1 profiles.
        values = {
            k: v for k, v in values.items() if k not in ("followMap", "hiddenPosition")
        }
    if not isinstance(values, dict) or values.keys() - DEFAULT.keys():
        raise ValueError("请使用整合版 D2RNav 配置")
    s = DEFAULT | values
    for k, v in DEFAULT.items():
        if type(s[k]) != type(v):
            raise ValueError("配置类型错误 " + k)
        if k.endswith("Color") and not re.fullmatch("#[0-9a-fA-F]{6}", s[k]):
            raise ValueError("颜色无效")
    if s["mode"] not in MODES or s["language"] not in LANGS:
        raise ValueError("模式或语言无效")
    for key, labels in FILTERS.items():
        if not 0 <= s[key] < 1 << len(labels):
            raise ValueError("无效的怪物筛选项 " + key)
    for k, (lo, hi) in RANGES.items():
        if not lo <= s[k] <= hi:
            raise ValueError(f"{k} 范围为 {lo}–{hi}")
    if any(type(i) != int or not 0 < i < 173 for i in s["hidden"]):
        raise ValueError("目标编号错误")
    if any(
        k not in {str(i) for i in range(1, 173)} or not isinstance(v, str) or not v
        for k, v in s["renames"].items()
    ):
        raise ValueError("目标名称无效")
    ids = {str(i) for i in range(1, 173)}
    if any(
        k not in ids or not isinstance(v, str) or not re.fullmatch("#[0-9a-fA-F]{6}", v)
        for k, v in s["targetColors"].items()
    ):
        raise ValueError("目标颜色无效")
    if s["navLocale"] or s["labelsByLocale"]:
        from desktop_common import LANGUAGES

        if s["navLocale"] and s["navLocale"] not in LANGUAGES:
            raise ValueError("导航语言无效")
        for locale, edits in s["labelsByLocale"].items():
            if (
                locale not in LANGUAGES
                or not isinstance(edits, dict)
                or any(
                    k not in ids or not isinstance(v, str) or not v
                    for k, v in edits.items()
                )
            ):
                raise ValueError("翻译配置无效")
    if not (s["labels"] or s["arrows"]):
        raise ValueError("导航文字和标记至少开启一项")
    return s


def label_table(s):
    table = names(s["language"])
    if s["navLocale"]:
        from desktop_common import base_names

        table = base_names({"locale": s["navLocale"]})
    return [s["renames"].get(str(i), v) for i, v in enumerate(table)]


def color(s, key):
    return (
        "float3("
        + ",".join(f"{int(s[key][i : i + 2], 16) / 255:.7f}" for i in (1, 3, 5))
        + ")"
    )


def digest(folder):
    h = hashlib.sha256()
    for key in sorted(
        p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
    ):
        h.update(
            key.encode() + b"\0" + hashlib.sha256((folder / key).read_bytes()).digest()
        )
    return h.hexdigest()


def font_data(s):
    names_ = label_table(s)
    font = s["font"]
    if font == "auto":
        font = "malgun" if s["language"] == "koKR" else "yahei"
    style = {"font": font, "fontSize": s["fontSize"]}
    atlas = adaptive.atlas(
        names_, style, "edge" if s["mode"] in ("Full", "Map") else "head"
    )
    widths = adaptive.edge_sizes(names_, style)
    return atlas, widths


def sprite(archive, atlas, root, map_font=False):
    def words(key):
        return [
            int(x)
            for x in re.findall(
                r"(\d+)u",
                atlas.split("uint4 " + key + "[")[1].split("={")[1].split("};")[0],
            )
        ]

    table = grid_link.pack(words("glyphStarts"))
    glyphs = bytes(
        ((word >> i) & 3) * 85 for word in words("glyphPixels") for i in range(0, 32, 2)
    )
    raw = bytes(v for b in table + glyphs for v in [b] * 4)
    if map_font:
        if len(raw) > 896 * 280 * 4:
            raise ValueError("地图字体超出图集容量")
        for suffix in ("", ".lowend"):
            units = root / f"data/hd/global/ui/automap/units{suffix}.sprite"
            with units.open("r+b") as f:
                f.seek(8)
                width = struct.unpack("<I", f.read(4))[0]
                if width not in (15920, 7968):
                    raise ValueError("地图图集尺寸异常")
                for j in range(0, len(raw), 896 * 4):
                    row = raw[j : j + 896 * 4]
                    offset = 40 + (j // (896 * 4)) * width * 4
                    f.seek(offset)
                    if any(f.read(len(row))[3::4]):
                        raise ValueError("地图字体区域非空")
                    f.seek(offset)
                    f.write(row)
    else:
        header = bytearray(archive.read("sprite.header"))
        for div, suffix in ((1, ""), (2, ".lowend")):
            w, h = 6144 // div, 2160 // div
            struct.pack_into("<HII", header, 6, w, w, h)
            struct.pack_into("<I", header, 32, w * h * 4)
            path = root / (
                "data/hd/global/ui/panel/hud_02/navwatch_full" + suffix + ".sprite"
            )
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("wb") as f:
                f.write(header)
                for j in range(0, len(raw), 4096):
                    f.write(raw[j : j + 4096].ljust(4 * w, b"\0"))
                f.truncate(40 + w * h * 4)
    return (
        atlas.split("static const uint4 glyphStarts")[0]
        + f"#define FONT_OFFSET {len(table)}u"
    )


def navigation(t, s):
    if s["targetColors"]:
        signature = "float3 accentFor(Target t, bool arrived) {"
        if signature not in t:
            raise ValueError("当前模板缺少目标颜色入口")
        overrides = "".join(
            f"if(t.id=={key}u)return {color(s['targetColors'], key)};"
            for key in sorted(s["targetColors"])
        )
        t = t.replace(signature, signature + overrides)
    hidden = set(s["hidden"])
    if not s["waypoints"]:
        hidden.add(167)
    mask = [sum(1 << (i % 32) for i in hidden if i // 32 == j) for j in range(6)]
    t = (
        "static const uint omitted[6]={"
        + ",".join(str(v) + "u" for v in mask)
        + "};\nbool skipID(uint id){return (omitted[min(id/32,5)]&(1u<<(id%32)))!=0;}\n"
        + t
    )
    for src, key in [
        ("float3(.09, .83, .46)", "arrivedColor"),
        ("float3(.65, .58, 1.)", "waypointColor"),
        ("float3(1, .77, .25)", "goalColor"),
        ("float3(.52, .87, 1)", "normalColor"),
    ]:
        if s[key] != DEFAULT[key]:
            t = t.replace(src, color(s, key))
    t = t.replace("paperAlpha = .72", f"paperAlpha = {s['plateAlpha'] / 100:.4f}")
    t = t.replace(
        "if(t.id==0 || t.id>=173)", "if(t.id==0 || t.id>=173 || skipID(t.id))"
    )
    filters = []
    if not s["arrived"]:
        filters.append("t.arrived")
    if not s["approximate"]:
        filters.append("t.approximate")
    blocked = "||".join(filters or ["false"])
    t = t.replace(
        "bool pin=(bits&PIN_BIT)!=0;",
        f"if({blocked})continue;bool pin=(bits&PIN_BIT)!=0;",
    )
    if not s["town"]:
        t = t.replace(
            "uint base=259+viewID*82;",
            "uint town=wordAt(239);if(town==1||town==40||town==75||town==103||town==109)return 0;uint base=259+viewID*82;",
        )
    else:
        t = t.replace(
            "if (lv == 1 || lv == 40 || lv == 75 || lv == 103 || lv == 109) return 0;",
            "",
        )
    t = t.replace(
        "uint n = countbits(g.valid);",
        f"""uint todo=g.valid;
    [loop]while(todo){{
        uint slot=firstbitlow(todo);todo&=todo-1;
        Target t;if(!readTarget(g,slot,t)||skipID(t.id)||{blocked})g.valid&=~(1u<<slot);
    }}
    if(!g.valid)return 0;uint n = countbits(g.valid);""",
    )
    t = t.replace("q /= magnify;", f"q /= magnify*{s['markerScale'] / 100:.5f};")
    t = t.replace(
        "markerDistance(q + float2(halfWidth - 15., 0),",
        f"markerDistance((q + float2(halfWidth - 15., 0))/{s['markerScale'] / 100:.5f},",
    )
    if not s["labels"]:
        t = t.replace("if(layer.a==0. && label.id!=0)", "if(false)").replace(
            "glyph = textCoverage(t.id, q - float2(14, 0));", "return 0;"
        )
        t = (
            t.replace(".5 * labelWidth(min(guideLabel(slot), 172u)) + 20.", "22.")
            .replace(".5 * labelWidth(min(guideLabel(second), 172u)) + 20.", "22.")
            .replace("halfWidth - 15.", "halfWidth - 22.")
            .replace("q.x + halfWidth < 28.", "true")
        )
    if not s["arrows"]:
        t = (
            t.replace("if(all(abs(q)<=reach))", "if(false)")
            .replace("if (q.x + halfWidth < 28.)", "if (false)")
            .replace("q - float2(14, 0)", "q")
        )
    pitch = 30 + s["rowGap"]
    t = (
        t.replace("17. - 34. * (rows - 2)", f"{pitch / 2} - {pitch}. * (rows - 2)")
        .replace("y0 + 17) / 34", f"y0 + {pitch / 2}) / {pitch}")
        .replace("y0 + 34 * row", f"y0 + {pitch} * row")
    )
    t = t.replace(
        "halfWidth + 2. : -other - 2.",
        f"halfWidth + {s['colGap'] / 2} : -other - {s['colGap'] / 2}",
    )
    t = t.replace(
        "ADAPTIVE_MAX_WIDTH + 42.", f"ADAPTIVE_MAX_WIDTH + {42 + s['colGap'] / 2}"
    )
    t = t.replace("p.y< -125", "p.y< -260")
    t = t.replace(
        "float2 p=px-size*float2(.5,PANEL_Y);",
        f"float2 p=(px-size*float2({0.5 + s['offsetX'] / 1000},PANEL_Y))/{s['panelScale'] / 100:.5f};",
    )
    t = t.replace("return ink;\n}", f"return ink*{s['navAlpha'] / 100:.5f};\n}}")
    t = re.sub(r"\[branch\]\s*(?=if\s*\((?:true|false)\))", "", t)
    return t.replace(
        "ink.rgb/max(ink.a,.0001),ink.a",
        "ink.rgb/max(ink.a,.0001),ink.a*" + str(s["navAlpha"] / 100),
    )


# In title ID order, shared by the native artwork and translated labels.
TITLE_CELLS = (4, 2, 2, 4, 3, 4, 4, 2, 3, 2, 6, 4, 3, 4, 2, 4, 4, 4, 3, 3, 3)


def monster(t, s):
    # A filtered-out modifier must not display the "none" glyph.
    if not (s["affixes"] and s["immunities"] and s["affixMask"] == s["immuneMask"] == 63):
        for field, bits, enabled, mask in (
            ("mw", "mid", "affixes", "affixMask"),
            ("iw", "top", "immunities", "immuneMask"),
        ):
            if not s[enabled] or s[mask] != 63:
                width = f"countbits({bits})*n" if s[enabled] else "0u"
                t = t.replace(f"uint {field}=max(1u,countbits({bits}))*n;", f"uint {field}={width};")
        t = (t.replace("uint middle=first+(first!=0u?sep:0u);",
                       "uint middle=first+(first!=0u&&(mw+iw)>0u?sep:0u);uint divider=(mw&&iw)?sep:0u;")
             .replace("middle+mw+sep", "middle+mw+divider")
             .replace("uint width=middle+mw+divider+iw;",
                      "uint width=middle+mw+divider+iw;if(width==0u)return 0;"))

    t = t.replace(
        "return markerColor(ink);",
        f"return markerColor(ink)*float4(1,1,1,{s['monsterAlpha'] / 100:.4f});",
    )
    t = t.replace("float under=.76*", f"float under={s['monsterPlate'] / 100:.4f}*")
    t = t.replace(
        "float4 circle(float2 d,uint m){",
        f"float4 circle(float2 d,uint m){{d/={s['dotSize'] / 100:.4f};",
    )
    t = t.replace("result=crown(d);", f"result=crown(d/{s['crownSize'] / 100:.4f});")
    t = t.replace("if(hot&&total)", "if(hot&&total)" if s["dots"] else "if(false)")
    if s["eliteDots"]:
        t = t.replace("float4 c=body(d,type,(info>>17)&63u,activeGold);",
                      "float4 c=(type<4u&&activeGold)?circle(d,(info>>17)&63u):body(d,type,(info>>17)&63u,activeGold);")
    t = t.replace(
        "uint value=flags&4095u;",
        f"uint value=flags&{(s['affixMask'] if s['affixes'] else 0) | (s['immuneMask'] << 6 if s['immunities'] else 0)}u;",
    )
    if not s["family"]:
        t = t.replace("uint title=demon?n:0u;", "uint title=0u;")
    if not s["auras"] or s["auraMask"] != 7:
        mask = s["auraMask"] if s["auras"] else 0
        t = t.replace("bool hasAura=aura!=0u;", f"aura&={mask}u;bool hasAura=aura!=0u;")
    if s["markerTint"]:
        t = t.replace(
            "return circle(delta,mask);",
            f"return float4({color(s, 'dotColor')},circle(delta,mask).a);",
        )
        t = t.replace(
            "if(c.w)return c;",
            f"if(c.w)return float4(type>=4u?{color(s, 'bossColor')}:(activeGold?{color(s, 'crownColor')}:{color(s, 'dotColor')}),c.w);",
        )
    defs = dict(
        CROWN_ONLY=not any(s[k] for k in ("affixes", "immunities", "auras", "family")),
        FIXED_MARKER=not s["classColors"],
        SHOW_BOSS=s["bosses"],
        SHOW_CROWN=s["crowns"],
        SHOW_DOT=s["dots"],
        SHOW_NAMES=s["names"],
        BOSS_NAMES=s["bossNames"],
        DANGER_NAMES=s["dangerNames"],
        SHOW_LINE=s["affixes"] or s["immunities"] or s["auras"] or s["family"],
    )
    t = re.sub(r"\[branch\]\s*(?=if\s*\((?:true|false)\))", "", t)
    return "".join(f"#define {k} {int(v)}\n" for k, v in defs.items()) + t


def text_rows(archive, lang):
    a = list(struct.unpack("<14892I", archive.read("glyphs.bin")))
    first = 16
    for title, count in enumerate(TITLE_CELLS, 1):
        lane = (408 + title) * 4 + 2
        if a[lane : lane + 2] != [0, 0]:
            raise ValueError("Unexpected monster glyph descriptor")
        a[lane : lane + 2] = [first, count]
        first += count
    assert first == 86
    if lang == "zhCN":
        return a
    # Preserve the original fixed-cell bounds for names, aura and affix abbreviations.
    en = lang == "enUS"
    symbols = (
        [
            "Cu",
            "MS",
            "St",
            "Ph",
            "Mg",
            "Lt",
            "Fi",
            "Co",
            "Po",
            "S",
            "I",
            "Sp",
            "W",
            "B",
            "M",
            "|",
        ]
        if en
        else list("저다돌물마번화냉독강면창날야모|")
    )
    titles = (
        "Doll Soul Moon Andariel Duriel Mephisto Diablo Baal Izual Raven Griswold Radament Summoner Nihlathak Smith Hephasto CowKing Clone Talic Madawc Korlic"
        if en
        else "뼈우상 영혼 달군주 안다리엘 두리엘 메피스토 디아블로 바알 이주알 핏빛큰까마귀 그리스월드 라다먼트 소환사 니흘라탁 대장장이 헤파스토 젖소왕 바알분신 탈릭 마도크 콜릭"
    ).split()
    cells = [1] * 16 + list(TITLE_CELLS) + [1] * 8
    words = (
        symbols
        + titles
        + (["D", "Fa", "Cv", "Cn", "(", ")", "-", "–"] if en else list("악광선집()-무"))
    )
    fontpath = typeface.SYSTEM / ("arialbd.ttf" if en else "malgun.ttf")
    for n, delta in ((14, 0), (16, 196), (18, 452), (24, 776)):
        start = 0
        for label, count in zip(words, cells, strict=True):
            font = ImageFont.truetype(str(fontpath), n - 2)
            box = font.getbbox(label, stroke_width=1)
            ink = Image.new("L", (box[2] - box[0], box[3] - box[1]))
            ImageDraw.Draw(ink).text(
                (-box[0], -box[1]),
                label,
                font=font,
                fill=255,
                stroke_width=1,
                stroke_fill=28,
            )
            ink.thumbnail((n * count - 2, n - 2), Image.Resampling.LANCZOS)
            img = Image.new("L", (n * count, n))
            img.paste(ink, ((n * count - ink.width) // 2, (n - ink.height) // 2))
            for cell in range(count):
                first = a[(408 + start + cell) * 4] + delta
                for j, v in enumerate(
                    img.crop((cell * n, 0, (cell + 1) * n, n)).tobytes()
                ):
                    pos = first + j
                    shift = 4 * (pos % 8)
                    q = round(v * 14 / 255)
                    a[pos // 8] = (a[pos // 8] & ~(15 << shift)) | (q << shift)
            start += count
        assert start == 94
    return a


def compile_files(s, archive, folder, work, progress):
    read = lambda k: archive.read(k).decode("utf8")
    mode = s["mode"]
    atlas, widths = font_data(s)
    progress("编译 BIN 导航布局")
    (folder / BIN).write_bytes(compile_bin(archive, s, widths, work, ASSETS))
    if mode != "Map":
        layouts = folder / "data/global/ui/layouts"
        (layouts / "controller").mkdir(parents=True, exist_ok=True)
        (layouts / "hudpanelhd.json").write_bytes(archive.read("hud.json"))
        (layouts / "controller/hudpanelhd.json").write_bytes(archive.read("hud-controller.json"))
        (layouts / "d2rnavoverlayhd.json").write_bytes(archive.read("hud-overlay.json"))
    runs = sprite(archive, atlas, folder, mode == "Map")
    head = read("Head.hlsl") if mode in ("Head", "Feet") else ""
    progress("编译 HUD 导航、小地图标记和文字")
    code = modes.source(s, head, runs, widths, navigation, monster, read)
    compiled = d3dcompile.compile_resolve(code)
    rows = text_rows(archive, s["language"]) if s["monsters"] else []
    (folder / UI).write_bytes(link(archive.read("ui.bin"), compiled, rows))


def export(values, destination, progress=lambda _: None):
    s = effective(settings(values))
    base = Path(destination).resolve()
    base.mkdir(parents=True, exist_ok=True)
    target = base / "D2RNav"
    if target.exists():
        raise FileExistsError("此处已有 D2RNav。请选择其他父目录，原有文件不会被覆盖。")
    with (
        zipfile.ZipFile(ASSETS / "render.zip") as archive,
        tempfile.TemporaryDirectory(dir=base) as tmp,
    ):
        root = Path(tmp) / "D2RNav/D2RNav.mpq"
        progress("准备 D2RNav 资源")
        keep = None
        if not s["monsters"]:
            keep = set(json.loads(archive.read("nav_files.json")))
            if s["mode"] == "Map" or s["diagnostics"]:
                keep.update(UNITS)
        variants = {GRID: "grid_navigation.bin", GA: "ga_navigation.bin"}
        for key in archive.namelist():
            if not key.startswith("mod/"):
                continue
            name = key[4:]
            if name in (BUILD_FILE, BIN) or (keep is not None and name not in keep):
                continue
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            source = variants.get(name, key) if keep is not None else key
            path.write_bytes(archive.read(source))
        (root / BUILD_FILE).parent.mkdir(parents=True, exist_ok=True)
        (root / BUILD_FILE).write_bytes(BUILD_BYTES)
        (root / "modinfo.json").write_bytes(b'{"name":"D2RNav"}')
        compile_files(s, archive, root, Path(tmp), progress)
        progress("校验文件")
        h = digest(root)
        root.parent.rename(target)
    return target, h
