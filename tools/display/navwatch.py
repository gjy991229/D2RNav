"""D2RNav integrated renderer. The same compiler serves local builds and the portable EXE."""

from __future__ import annotations

from copy import deepcopy
import hashlib
import json
import re
import shutil
import struct
import sys
import tempfile
import zipfile
from functools import lru_cache
from pathlib import Path

from tools.bin_full.compute.portable import compile_bin, compile_grid
from tools.display import advanced, monster_labels
from tools.bin_full.ui import modes, units
from tools.bin_full.ui.build import link
from scripts.wayfinder.core.captions import NAMED_BOSSES, omitted_words
from scripts.wayfinder.mod_metadata import BUILD_BYTES, BUILD_FILE, MODINFO_BYTES

if __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from . import adaptive, d3dcompile, grid_link
    from . import typeface as typeface
else:
    import adaptive
    import d3dcompile
    import grid_link
    import typeface as typeface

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
    navigation=True,
    namedBosses=True,
    diagnostics=True,
    statusDetails=True,
    searchingColor="#FFA600",
    noTargetsColor="#338CFF",
    missingColor="#FF1F0D",
    diagnosticAlpha=100,
    labels=True,
    arrows=True,
    offsetX=0,
    offsetY=0,
    contentScale=100,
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
    dangerFrame=True,
    monsterLabels={},
    hiddenMonsterNames=[monster_labels.COW_TITLE],
    monsterLabelColors={},
    monsterLabelFrames={},
    monsterLabelSize=22,
    cowCache=True,
    cowColor="#CC9FFF",
    cowAlpha=85,
    cowSize=100,
    signalColors={},
    eliteDots=False,
    affixMask=63,
    immuneMask=63,
    auraMask=7,
    classColors=True,
    dotSize=100,
    crownSize=100,
    bossSize=100,
    dotAlpha=100,
    crownAlpha=100,
    bossAlpha=100,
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
    hiddenAreas=[],
    **advanced.DEFAULT,
    renames={},
    navLocale="",
    labelsByLocale={},
    targetColors={},
)
RANGES = {
    **advanced.RANGES,
    "diagnosticAlpha": (5, 100),
    "rangeX": (10, 100),
    "rangeY": (10, 100),
    "bottom": (0, 440),
    "offsetX": (-460, 460),
    "offsetY": (-340, 340),
    "contentScale": (50, 100),
    "panelScale": (45, 200),
    "rowGap": (0, 40),
    "colGap": (0, 80),
    "markerScale": (45, 145),
    "navAlpha": (5, 100),
    "plateAlpha": (0, 100),
    "fontSize": (12, 24),
    "dotSize": (50, 125),
    "crownSize": (50, 120),
    "bossSize": (50, 115),
    "dotAlpha": (5, 100),
    "crownAlpha": (5, 100),
    "bossAlpha": (5, 100),
    "cowSize": (50, 150),
    "cowAlpha": (5, 100),
    "monsterLabelSize": (10, 24),
    "monsterAlpha": (5, 100),
    "monsterPlate": (0, 100),
    "mapScale": (50, 150),
}
BIN = "data/hd/shaders/cs_light_bin_c.bin"
GRID = "data/hd/shaders/cs_light_grid_c.bin"
GA = "data/hd/shaders/ps_global_attenuation_p.bin"
UI = "data/hd/shaders/ps_ui_p.bin"
VS = "data/hd/shaders/vs_ui_v.bin"
UNITS = units.FILES
FILTERS = {
    "affixMask": ("诅咒", "多重", "石肤", "火", "电", "冰"),
    "immuneMask": ("物理", "魔法", "火", "电", "冰", "毒"),
    "auraMask": ("狂热", "审判", "专注"),
}


def package_settings(lang, mode):
    return {"mode": mode, "language": lang, "hidden": list(NAMED_BOSSES), "contentScale": 80, "statusDetails": False}


def editor_defaults(lang="zhCN", mode="Full"):
    # Keep the group switch reversible without adding per-target overrides.
    return settings(package_settings(lang, mode) | dict(hidden=[], namedBosses=False))


def editor_settings(values):
    """An empty JSON object selects the standard preset. Keep legacy partial profiles intact."""
    return editor_defaults() if values == {} else settings(values)


def monster_profile(s, name):
    """Presets leave sizes, colours and all navigation edits untouched."""
    if name == "Off":
        return dict(s, monsters=False)
    if name not in ("Prism", "Pulse", "Crown"):
        raise ValueError(name)
    fields = ("monsters", "dots", "crowns", "eliteDots", "bosses", "names",
              "bossNames", "dangerNames", "markerTint", "dotTint", "bossTint", "crownTint",
              "mobCenter", "mobLeft", "mobRight", *FILTERS)
    result = s | {k: DEFAULT[k] for k in fields}
    result["classColors"] = name == "Prism"
    for k in ("family", "auras", "affixes", "immunities"):
        result[k] = name != "Crown"
    return result


def effective(s):
    s = s.copy()
    for extension in advanced.EXTENSIONS:
        extension.resolve(s)
    if not all(s[k] for k in ("namedBosses", "questTargets", "ordinaryTargets", "waypoints")):
        s["hidden"] = sorted(set(s["hidden"]).union(i for i in range(1, 173) if not s[advanced.category(i)]))
    s["navigation"] &= (s["mode"] != "Map" or any(s["nav"+k] for k in advanced.SIDES))
    areas = advanced.hidden_areas(s)
    if not s["town"]:
        areas.update((1, 40, 75, 103, 109))
    s["navigation"] &= len(areas) < 136
    hidden = set(s["hidden"])
    if s["navigation"] and hidden:
        # Reserved/blank slots do not create a consumer for the HUD.
        s["navigation"] &= any(text and i not in hidden for i, text in enumerate(label_table(s)))
    s["navigation"] &= ((s["labels"] and bool(s["labelAlpha"] or s["plateAlpha"]))
                        or (s["arrows"] and bool(s["arrowAlpha"] or s["diamondAlpha"])))
    s["monsters"] &= any(s["mob"+k] for k in advanced.SIDES)
    for key, mask in zip(("affixes", "immunities", "auras"), FILTERS):
        s[key] = s[key] and bool(s[mask])
    s["names"] &= any(monster_labels.widths(s))
    s["monsters"] &= any(s[k] for k in (
        "dots", "crowns", "bosses", "names", "family", "auras", "affixes", "immunities"
    ))
    s["cowCache"] &= s["monsters"] and s["dots"]
    return s


def positions_only(s):
    # Ordinary dots also consume elite classification. Without both signal
    # channels a normal-radius elite would leak through a disabled crown.
    return s["monsters"] and not any(s[k] for k in (
        "dots", "crowns", "family", "affixes", "immunities", "auras"
    ))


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
    s = deepcopy(DEFAULT | values)
    for k, v in DEFAULT.items():
        if type(s[k]) != type(v):
            raise ValueError("配置类型错误 " + k)
        if k.endswith("Color") and not re.fullmatch("#[0-9a-fA-F]{6}", s[k]):
            raise ValueError("颜色无效")
    if s["mode"] not in MODES or s["language"] not in LANGS:
        raise ValueError("模式或语言无效")
    for key, choices in advanced.CHOICES.items():
        if s[key] not in choices:
            raise ValueError("无效的外观设置 " + key)
    for key, labels in FILTERS.items():
        if not 0 <= s[key] < 1 << len(labels):
            raise ValueError("无效的怪物筛选项 " + key)
    monster_labels.validate(s)
    allowed = {f"{key}.{i}" for key, labels in FILTERS.items() for i in range(len(labels))}
    for key, value in s["signalColors"].items():
        if key not in allowed or type(value) is not str or not re.fullmatch("#[0-9a-fA-F]{6}", value):
            raise ValueError("词缀、免疫或光环颜色无效")
    for k, (lo, hi) in RANGES.items():
        if not lo <= s[k] <= hi:
            raise ValueError(f"{k} 范围为 {lo}–{hi}")
    if any(type(i) != int or not 1 <= i <= 136 for i in s["hiddenAreas"]):
        raise ValueError("区域编号需在 1–136 之间")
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
        # The translation bank stores inactive locales. Move the active one
        # into the editable table once so deleting an override stays deleted.
        active = s["navLocale"] or ("sgCN" if s["language"] == "zhCN" else s["language"])
        if active in s["labelsByLocale"]:
            s["renames"] = s["labelsByLocale"].pop(active) | s["renames"]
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
        entry = hashlib.sha256()
        with (folder / key).open("rb") as src:
            for chunk in iter(lambda: src.read(1 << 20), b""):
                entry.update(chunk)
        h.update(key.encode() + b"\0" + entry.digest())
    return h.hexdigest()


def caption_raster_size(s):
    # Retain the original tile budgets, including the shared Map constant
    # bank. Only the sampling pitch and the space reserved for the run vary
    # outside the native size range.
    return max(16, min(21, s["fontSize"]))


def font_data(s):
    names_ = label_table(s)
    font = typeface.caption_font(s["navLocale"] or s["language"], s["font"])
    style = {"font": font, "fontSize": caption_raster_size(s), "displaySize": s["fontSize"]}
    mode = "edge" if s["mode"] in ("Full", "Map") else "head"
    atlas = adaptive.atlas(names_, style, mode)
    widths = adaptive.edge_sizes(names_, style)
    return atlas, widths, adaptive.double_pixels(names_, style, mode)


def units_font(root, navigation, monsters):
    # Split storage around frame zero's low-end player glyph. The same
    # shader reads either HD or low-end data using the selected layout.
    stride, capacity = 896, 896 * 600
    if len(navigation) + len(monsters) > capacity:
        raise ValueError("地图字体超出图集容量")
    for key in UNITS:
        with (root / key).open("r+b") as f:
            f.seek(8)
            width, height = struct.unpack("<II", f.read(8))
            if (width, height) in (*units.WIDE.values(), *units.TALL.values()):
                gap = 352
            elif (width, height) in units.NATIVE:
                gap = 52
            else:
                raise ValueError("地图图集尺寸异常")
            for start, data in ((0, navigation), (capacity - len(monsters), monsters)):
                j = 0
                while j < len(data):
                    y, x = divmod(start + j, stride)
                    row = data[j:j + stride - x]
                    offset = 40 + ((y + (gap if y >= 300 else 0)) * width + x) * 4
                    f.seek(offset)
                    if any(f.read(len(row)*4)[3::4]):
                        raise ValueError("地图字体区域非空")
                    f.seek(offset)
                    f.write(bytes(v for b in row for v in (b,)*4))
                    j += len(row)


def write_hud(archive, root, data, compact):
    raw = bytes(v for b in data for v in (b,)*4)
    header = bytearray(archive.read("sprite.header"))
    for div, suffix in ((1, ""), (2, ".lowend")):
        w, h = 6144 // div, (1080 if compact else 2160) // div
        if len(raw) > 4096 * h:
            raise ValueError("面板字体超出图集容量")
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


def sprite(archive, atlas, root, hd, monsters, map_font=False, compact=False, navigation=True):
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
    data = table + glyphs + hd
    if map_font or monsters:
        units_font(root, data if map_font else b"", monsters)
    if navigation and not map_font:
        write_hud(archive, root, data, compact)
    return (
        atlas.split("static const uint4 glyphStarts")[0]
        + f"#define FONT_OFFSET {len(table)}u\n#define HD_FONT_OFFSET {len(table)+len(glyphs)}u"
    )


def caption_sampling(t, s):
    size, raster = s["fontSize"], caption_raster_size(s)
    if not (s["navigation"] and s["labels"]) or size == raster:
        return t
    # Keep the natural width in the run for glyph lookup. Use the same
    # rounded-up width as adaptive._display_width for placement and clipping.
    t = advanced.patch(t, "float(runInfo(id) >> 15)",
                       f"float(((runInfo(id) >> 15)*{size}u+{raster-1}u)/{raster}u)")
    # A 24-high tile plus its half-pixel filter must stay inside a 30-high
    # row. Leave one more pixel on each side when sampling outline/shadow.
    ratio = size / raster
    y = min(ratio, 14 / 12.5) if s["outline"] or s["shadow"] else ratio
    t = advanced.patch(t, "min(ADAPTIVE_LIMIT, w) * .5 + .5",
                       "labelWidth(id) * .5 + .6")
    t = advanced.patch(t, "float w = float(info >> 15);",
                       f"float w = float(info >> 15);pos.y/={y:.8f};")
    return advanced.patch(t, "max(w / ADAPTIVE_LIMIT, 1.)",
                          f"max(w / ADAPTIVE_LIMIT, {raster}./{size}.)")


def navigation(t, s, *, pixel=False):
    t = caption_sampling(t, s)
    t = advanced.navigation(t, s, color)
    if not pixel and not s["navigation"]:
        # Keep the Map projection and the history hook. Only suppress pin drawing.
        anchor = "if(localMap&&haveField&&" if s["mode"] == "Map" else "#if !MAP_MODE"
        replacement = "if(false&&localMap&&haveField&&" if s["mode"] == "Map" else "#if 0"
        # Other includes may also contain MAP_MODE tests.
        before, main = t.split("float4 main(", 1)
        if anchor not in main:
            raise ValueError("当前模板缺少导航总开关入口")
        t = before + "float4 main(" + main.replace(anchor, replacement, 1)
    if s["diagnostics"]:
        for key, rgb in (("searchingColor", "1,.65,0"), ("noTargetsColor", ".2,.55,1"),
                         ("missingColor", "1,.12,.05")):
            if s[key] != DEFAULT[key]:
                anchor = f"float3({rgb})"
                if t.count(anchor) != 1:
                    raise ValueError("当前模板缺少定位提示颜色入口")
                t = t.replace(anchor, color(s, key))
        if s["diagnosticAlpha"] != 100:
            t, count = re.subn(r"(return float4\(status\.mode==[^;]+),1\);",
                               rf"\g<1>,{s['diagnosticAlpha']/100:.4f});", t)
            if count != 1:
                raise ValueError("当前模板缺少定位提示透明度入口")
    if s["navigation"] and s["targetColors"]:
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
    t = (
        "static const uint omitted[6]={"
        + omitted_words(hidden)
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
    if pitch > 34:
        t = t.replace("p.y>32)discard;", f"p.y>{pitch/2+15})discard;")
    t = t.replace(
        "float2 p=px-size*float2(.5,PANEL_Y);",
        f"float2 p=(px-size*float2({0.5 + s['offsetX'] / 1000},PANEL_Y))/{modes.panel_scale(s):.5f};",
    )
    t = advanced.text_effect(t, s, color)
    t = t.replace("return ink;\n}", f"return ink*{s['navAlpha'] / 100:.5f};\n}}")
    t = re.sub(r"\[branch\]\s*(?=if\s*\((?:true|false)\))", "", t)
    return t.replace(
        "ink.rgb/max(ink.a,.0001),ink.a",
        "ink.rgb/max(ink.a,.0001),ink.a*" + str(s["navAlpha"] / 100),
    )


def line_colors(source, colors):
    """Keep shared glyphs independent in the modifier and immunity columns."""
    if not colors:
        return source
    choices = []
    for key, value in sorted(colors.items()):
        section, bit = key.split(".")
        i = int(bit)
        if section == "auraMask":
            test = f"glyph==EXTRA_GLYPH+{1 + i}u"
        else:
            affix = section == "affixMask"
            glyph = ((0, 1, 2, 6, 5, 7) if affix else (3, 4, 6, 5, 7, 8))[i]
            test = f"glyph=={glyph}u && u{'<' if affix else '>='}float(middle+mw)"
        choices.append(f"if({test})overrideHue={color(colors, key)};")
    anchor = "float3 overrideHue=-1.;"
    if source.count(anchor) != 1:
        raise ValueError("词缀着色模板已更改")
    return source.replace(anchor, anchor + "".join(choices))


def monster(t, s):
    t = line_colors(t, s["signalColors"])
    # A filtered-out modifier must not display the "none" glyph.
    if not (s["emptySymbol"] and s["affixes"] and s["immunities"] and s["affixMask"] == s["immuneMask"] == 63):
        for field, bits, enabled, mask in (
            ("mw", "mid", "affixes", "affixMask"),
            ("iw", "top", "immunities", "immuneMask"),
        ):
            if not s["emptySymbol"] or not s[enabled] or s[mask] != 63:
                width = f"countbits({bits})*n" if s[enabled] else "0u"
                t = t.replace(f"uint {field}=max(1u,countbits({bits}))*n;", f"uint {field}={width};")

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
    if s["eliteDots"]:
        base = "baseMask" if "uint baseMask=" in t else "(info>>17)&63u"
        t = t.replace("float4 c=body(ART_LOCAL(d),type,",
                      f"float4 c=(type<4u&&activeGold)?circle(ART_LOCAL(d),{base}):body(ART_LOCAL(d),type,")
    t = t.replace(
        "uint value=flags&4095u;",
        f"uint value=flags&{(s['affixMask'] if s['affixes'] else 0) | (s['immuneMask'] << 6 if s['immunities'] else 0)}u;",
    )
    if not s["family"]:
        t = t.replace("uint title=demon?n:0u;", "uint title=0u;")
    if not s["auras"] or s["auraMask"] != 7:
        mask = s["auraMask"] if s["auras"] else 0
        t = t.replace("bool hasAura=aura!=0u;", f"aura&={mask}u;bool hasAura=aura!=0u;")
    if any(advanced.tinted(s, k) for k in ("dot", "crown", "boss")) or any(
        s[k] != 100 for k in ("dotAlpha", "crownAlpha", "bossAlpha")
    ):
        regular = color(s, "dotColor") if advanced.tinted(s,"dot") else "dotInk.rgb"
        dot, crown, boss = (color(s, k+"Color") if advanced.tinted(s,k) else "c.rgb"
                            for k in ("dot", "crown", "boss"))
        tint = f"type>=4u?{boss}:(activeGold?{crown}:{dot})"
        alpha = (f"(type>=4u?{s['bossAlpha']/100:.4f}:"
                 f"(activeGold?{s['crownAlpha']/100:.4f}:{s['dotAlpha']/100:.4f}))")
        t = t.replace("return circle(delta,mask);",
                      f"{{float4 dotInk=circle(delta,mask);return float4({regular},dotInk.a*{s['dotAlpha']/100:.4f});}}")
        t = t.replace("if(c.w)return c;", f"if(c.w)return float4({tint},c.w*{alpha});")
    t = advanced.monster(t, s, color)
    defs = dict(
        GLYPH_COUNT=monster_labels.glyph_count(s),
        COW_CACHE=s["cowCache"],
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
    constants = (f"#define COW_TINT float4({color(s,'cowColor')},{s['cowAlpha']/100:.4f})\n"
                 f"#define COW_SCALE {s['cowSize']/100:.4f}\n"
                 f"#define BOSS_SCALE {s['bossSize']/100:.4f}\n")
    return constants + "".join(f"#define {k} {int(v)}\n" for k, v in defs.items()) + t


def text_rows(archive, s):
    return advanced.palette(list(monster_labels.artwork(archive.read("glyphs.bin"), s)), s)


def compile_files(s, archive, folder, work, progress):
    if "pixel/ui/settings.hlsli" in archive.NameToInfo:
        from tools.display import pixel_editor
        return pixel_editor.compile_files(sys.modules[__name__], s, archive, folder, work, progress)

    def read(key):
        return archive.read(key).decode("utf8")

    mode = s["mode"]
    # Marker-only layouts still need a valid run table but have no user text.
    atlas, widths, hd = font_data(s if s["navigation"] and s["labels"] else DEFAULT)
    progress("编译导航与怪物布局")
    cells = monster_labels.widths(s)
    def specialize(stage, data):
        for extension in advanced.EXTENSIONS:
            data = extension.specialize(s, stage, data, archive, work, ASSETS)
        return data

    (folder / BIN).write_bytes(specialize("bin", compile_bin(archive, s, widths, work, ASSETS, cells)))
    (folder / GRID).write_bytes(specialize("grid", compile_grid(archive, s, cells, work, ASSETS)))
    compact = modes.compact_panel(s)
    if s["navigation"] and mode != "Map":
        layouts = folder / "data/global/ui/layouts"
        (layouts / "controller").mkdir(parents=True, exist_ok=True)
        (layouts / "hudpanelhd.json").write_bytes(archive.read("hud.json"))
        (layouts / "controller/hudpanelhd.json").write_bytes(archive.read("hud-controller.json"))
        overlay = archive.read("hud-overlay.json")
        if compact:
            panel = json.loads(overlay)
            panel["children"][0]["fields"]["rect"]["y"] = -540
            overlay = json.dumps(panel).encode()
        (layouts / "d2rnavoverlayhd.json").write_bytes(overlay)
    monsters = monster_labels.double_pixels(s) if s["monsters"] else b""
    runs = sprite(archive, atlas, folder, hd, monsters, s["navigation"] and mode == "Map", compact, s["navigation"])
    head = read("Head.hlsl") if mode in ("Head", "Feet") else ""
    progress("编译 HUD 导航、小地图标记和文字")
    code = modes.source(s, head, runs, widths, navigation, monster, read)
    compiled = d3dcompile.compile_resolve(specialize("ui", code))
    rows = text_rows(archive, s) if s["monsters"] else []
    (folder / UI).write_bytes(link(archive.read("ui.bin"), compiled, rows))


HUD_LAYOUTS = {
    "data/global/ui/layouts/hudpanelhd.json": "hud.json",
    "data/global/ui/layouts/controller/hudpanelhd.json": "hud-controller.json",
    "data/global/ui/layouts/d2rnavoverlayhd.json": "hud-overlay.json",
}
HUD_FILES = {
    "data/global/ui/layouts/hudpanelhd.json",
    "data/global/ui/layouts/controller/hudpanelhd.json",
    "data/global/ui/layouts/d2rnavoverlayhd.json",
    "data/hd/global/ui/panel/hud_02/navwatch_full.sprite",
    "data/hd/global/ui/panel/hud_02/navwatch_full.lowend.sprite",
}
AURA_FILES = {
    "data/hd/overlays/paladin/" + name + ".json"
    for name in ("fanaticismfront", "convictionfront", "concentrationback")
}


POSITION_FILES = {
    "data/global/excel/" + bank + table + ".txt"
    for bank in ("", "base/") for table in ("monstats", "monstats2")
} | {
    "data/hd/global/excel/translation_settings.json",
    "data/hd/overlays/warlock/warlockdemontorso.json",
}
SIGNAL_FILES = {
    "data/global/excel/" + bank + table + ".txt"
    for bank in ("", "base/") for table in ("skills", "states", "missiles", "itemstatcost")
} | {
    "data/hd/missiles/missiles.json", "data/hd/missiles/praflo.json", "data/hd/missiles/primlo.json",
    "data/hd/vfx/particles/missiles/prismradius/pr0.particles",
    "data/hd/vfx/particles/missiles/prismradius/pr2.particles",
}
SCENE_PREFIXES = ("data/global/tiles/", "data/hd/env/", "data/hd/objects/waypoint_portals/")


def required_inputs(s, archive):
    # Every selected stage needs a template, even when no loose file is copied.
    yield from ("ui.bin", "bin_sizes")
    if "pixel/ui/settings.hlsli" in archive.NameToInfo:
        yield "mod/" + VS
        yield "pixel/ui/overlay.hlsl"
        yield "pixel/ui/restore.hlsli"
        yield "pixel/ui/transport.hlsli"
        yield "pixel/ui/markers.hlsli"
        yield "pixel/ui/geometry.hlsl"
    else:
        yield from ("ui/full.hlsl", "ui/transport.hlsli", "ui/navigation.hlsli")
        if s["mode"] in ("Head", "Feet"):
            yield "Head.hlsl"
    if s["monsters"]:
        yield from ("mod/" + BIN, "mod/" + GRID)
        if "pixel/ui/settings.hlsli" in archive.NameToInfo:
            yield "pixel/" + s["language"] + "/markers.bin"
        else:
            yield from ("glyphs.bin", "ui/markers.hlsli")
    else:
        yield from ("bin_navigation.bin", "grid_navigation.bin")
    if s["navigation"] and s["mode"] != "Map":
        yield from ("hud.json", "hud-controller.json", "hud-overlay.json", "sprite.header")


def file_plan(s, archive):
    """Map loose paths to archive entries, then include generated files exactly once."""
    if not (s["navigation"] or s["monsters"] or s["diagnostics"]):
        raise ValueError("请至少启用导航、怪物显示或定位提示中的一项")
    pixel = "pixel/ui/settings.hlsli" in archive.NameToInfo
    nav = set(json.loads(archive.read("nav_files.json"))) - {BIN, GRID, GA, UI, BUILD_FILE, "modinfo.json"}
    # Unknown inputs indicate a newer bundle. Never silently omit new resources.
    known = nav | UNITS | POSITION_FILES | SIGNAL_FILES | AURA_FILES | {
        BIN, GRID, UI, GA, VS, BUILD_FILE, "modinfo.json"
    }
    unclassified = [key for key in archive.NameToInfo if key.startswith("mod/") and key[4:] not in known]
    if unclassified and not advanced.EXTENSIONS:
        raise ValueError("存在未分类的渲染资源 " + ", ".join(unclassified))
    # Select by consumer. A missing archive member must not silently shrink
    # both the manifest shown in the editor and the actual output.
    sources = {GA: "mod/" + GA if s["monsters"] else "ga_navigation.bin"}
    if pixel:
        sources[VS] = "mod/" + VS
        if s["mode"] == "Map":
            sources.update((name, "map/" + name) for name in UNITS)
    elif s["monsters"] or s["diagnostics"] or (s["navigation"] and s["mode"] == "Map"):
        sources.update((name, "mod/" + name) for name in UNITS)
    # Pixel's live tint reads difficulty from N, even with map arrows disabled.
    difficulty = pixel and s["monsters"] and s["classColors"] and (
        (s["dots"] and not advanced.tinted(s, "dot")) or
        (s["crowns"] and s["eliteDots"] and not advanced.tinted(s, "crown"))
    )
    scene = s["navigation"] or s["diagnostics"] or s["cowCache"] or difficulty
    for name in nav:
        if scene or not name.startswith(SCENE_PREFIXES):
            sources[name] = "mod/" + name
    if s["monsters"]:
        minimal = positions_only(s)
        bank = "position/" if minimal else "mod/"
        sources.update((name, bank + name) for name in POSITION_FILES)
        if not minimal:
            sources.update((name, "mod/" + name) for name in SIGNAL_FILES)
            # All three names affect the placement of special titles.
            if s["auras"] or s["names"]:
                sources.update((name, "mod/" + name) for name in AURA_FILES)
    generated = {BUILD_FILE, "modinfo.json", BIN, GRID, UI}
    if s["navigation"] and s["mode"] != "Map":
        generated.update(HUD_FILES)
    for extension in advanced.EXTENSIONS:
        extension.resources(s, archive, sources)
    if not {BIN, GRID, GA, UI} <= generated.union(sources):
        raise ValueError("缺少核心着色器")
    if generated.intersection(sources):
        raise ValueError("扩展文件与编译输出重名")
    required = set(required_inputs(s, archive)).union(sources.values())
    missing = sorted(key for key in required if key not in archive.NameToInfo)
    if missing:
        raise ValueError("缺少渲染资源 " + ", ".join(missing))
    return sources, generated.union(sources)


def planned_files(values):
    with zipfile.ZipFile(ASSETS / "render.zip") as archive:
        return file_plan(effective(editor_settings(values)), archive)[1]


def export(values, destination, progress=lambda _: None):
    s = editor_settings(values)
    base = Path(destination).resolve()
    base.mkdir(parents=True, exist_ok=True)
    target = base / "D2RNav"
    if target.exists():
        raise FileExistsError("此处已有 D2RNav。请选择其他父目录，原有文件不会被覆盖。")
    with (
        zipfile.ZipFile(ASSETS / "render.zip") as archive,
        tempfile.TemporaryDirectory(dir=base) as tmp,
    ):
        # Frozen builds were checked against their own sources before embedding.
        if not getattr(sys, "frozen", False):
            from tools.grid import render_inputs

            render_inputs.verify(archive)
            names.cache_clear()
        s = effective(s)
        root = Path(tmp) / "D2RNav/D2RNav.mpq"
        progress("准备 D2RNav 资源")
        sources, expected = file_plan(s, archive)
        for name, source in sources.items():
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            with archive.open(source) as src, path.open("wb") as dst:
                # Only legacy BIN stores cow history in an expanded atlas.
                if name in UNITS and source.startswith("mod/") and s["cowCache"]:
                    units.write_wide(src.read(), dst)
                else:
                    shutil.copyfileobj(src, dst, 1 << 20)
        (root / BUILD_FILE).parent.mkdir(parents=True, exist_ok=True)
        (root / BUILD_FILE).write_bytes(BUILD_BYTES)
        (root / "modinfo.json").write_bytes(MODINFO_BYTES)
        compile_files(s, archive, root, Path(tmp), progress)
        progress("校验文件")
        actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        if expected != actual:
            raise ValueError("导出文件与计划不一致 " + ", ".join(sorted(expected ^ actual)))
        h = digest(root)
        root.parent.rename(target)
    return target, h
