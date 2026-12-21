"""One versioned profile for one mode. The same checks guard preview, import and export."""
from math import ceil
from pathlib import Path
import json
import re
import sys

HERE = (Path(sys._MEIPASS) / "tools/display" if getattr(sys, "frozen", False)
        else Path(__file__).resolve().parent)
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
from scripts.wayfinder.core.captions import DEFAULT_LOCALE, NAMED_BOSSES, WAYPOINT, compact_labels, labels, read_table
import edge_bounds
import typeface

# Legacy profiles and custom languages with missing entries use the old short names.
NAMES = compact_labels()
# Only the developer's synthetic input emits this ID. No new game route.
DEMO_BOSS = 168
NAMES[DEMO_BOSS] = "迪亚波罗"
COMPACT = "compact"
KOREAN = "koKR"


LOCALE_FILES = {key: (ROOT / "config" if key == DEFAULT_LOCALE else HERE) / "locales" / f"{key}.json"
                for key in (DEFAULT_LOCALE, "zhCN", "zhTW", "enUS", KOREAN)}


def _localized_names(locale):
    if locale == DEFAULT_LOCALE:
        # Use the same resolved labels as the native MOD build.
        result = labels()
        table = {i: v for i, v in enumerate(result) if v}
    else:
        table = read_table(LOCALE_FILES[locale])
        result = [table.get(i, "") for i in range(len(NAMES))]
    if set(table) != {i for i, name in enumerate(NAMES) if name}:
        raise ValueError(f"{locale} 名称表与导航目标编号不一致")
    if not all(isinstance(result[i], str) and result[i] for i in table):
        raise ValueError(f"{locale} 包含空名称")
    typeface.validate_names(result)
    return result


LOCALIZED = {key: _localized_names(key) for key in LOCALE_FILES}
KO_NAMES = LOCALIZED[KOREAN]
MODES = ("edge", "head", "feet")
SCHEMA = "D2RNav.Display/1"
# All dimensions use a 1920 x 1080 reference. Four pixels between cells
# preserve at least 2.2 pixels with a 720p viewport at the smallest scale.
GUTTER = 24
TINTS = dict(normal="#85DEFF", boss="#FF7468", quest="#FFC440",
             waypoint="#A694FF", arrived="#17D475", background="#000000")
# Only named boss destinations, never their containing floors.
BOSSES = (*NAMED_BOSSES, DEMO_BOSS)
QUEST_AREAS = (20, 25, 37, 94, 100, 102, 108, 131, 132)
EDGE_DEFAULTS = dict(rangeX=100, rangeY=100, offsetX=0, offsetY=0)


def category(target):
    """Shared by the editor and the generated shader, before arrival/ID overrides."""
    if target == WAYPOINT:
        return "waypoint"
    if target in BOSSES:
        return "boss"
    if target in QUEST_AREAS or target >= 140:
        return "quest"
    return "normal"


def imported(doc):
    # Version 1 profiles may predate the language, hidden list and bounds.
    if isinstance(doc, dict) and doc.get("schema") == SCHEMA:
        if "locale" not in doc:
            # Only legacy profiles lack an explicit locale. A multilingual
            # game file is handled separately, when a translation is applied.
            values = doc.get("labels")
            hangul = isinstance(values, dict) and any(
                isinstance(v, str) and re.search("[가-힣ㄱ-ㅎㅏ-ㅣ]", v) for v in values.values())
            doc = doc | {"locale": KOREAN if hangul or doc.get("font") == typeface.KOREAN_FONT else COMPACT}
        if "labelsByLocale" not in doc:
            # Earlier non-Korean profiles always used the compact Chinese
            # table underneath their overrides, even after an English import.
            doc = doc | {"labelsByLocale": {}}
            if doc["locale"] == "zhCN":
                doc["locale"] = COMPACT
            elif doc["locale"] in ("enUS", "zhTW") and isinstance(doc.get("labels"), dict):
                old = {str(i): name for i, name in enumerate(NAMES)
                       if name and name != LOCALIZED[doc["locale"]][i]}
                doc["labels"] = old | doc["labels"]
        if "previousFont" not in doc:
            doc = doc | {"previousFont": ""}
        if not isinstance(doc["previousFont"], str):
            raise ValueError("previousFont 必须是字体标识")
        if doc["locale"] == KOREAN:
            previous = doc["previousFont"] or doc.get("font")
            if not isinstance(previous, str) or previous not in typeface.fonts():
                previous = "yahei"
            doc = doc | {"font": typeface.KOREAN_FONT, "previousFont": previous}
        if "autoWidth" not in doc:
            doc = doc | {"autoWidth": False}
        if "hidden" not in doc:
            doc = doc | {"hidden": []}
        if doc.get("mode") == "edge" and EDGE_DEFAULTS.keys().isdisjoint(doc):
            doc = doc | EDGE_DEFAULTS
    return doc


CHOICES = dict(corners=["cut", "round", "square"], arrowShape=["classic", "triangle", "chevron"],
               markerShape=["diamond", "circle", "cross"], estimate=["hollow", "solid"])
SWITCHES = ("showText", "showMarker", "hideTown", "hideArrived", "outline", "shadow", "autoWidth")
RESOLUTIONS = [(1280, 720), (1920, 1080), (2560, 1440), (3840, 2160),
               (2560, 1080), (3440, 1440), (1024, 768), (640, 480)]
CELL = (116, 30)
CAPACITY = 8


def strict_json(data):
    def pairs(items):
        doc = {}
        for k, v in items:
            if k in doc:
                raise ValueError(f"重复字段 {k[:48]}")
            doc[k] = v
        return doc
    return json.loads(data, object_pairs_hook=pairs)


def defaults(mode):
    if mode not in MODES:
        raise ValueError("未知显示模式")
    edge = mode == "edge"
    common = dict(schema=SCHEMA, mode=mode, **TINTS, colors={}, labels={}, hidden=[], showText=True, autoWidth=False,
                  showMarker=True, hideTown=not edge, hideArrived=False,
                  backgroundAlpha=72, textAlpha=100, markerAlpha=100,
                  locale=DEFAULT_LOCALE, labelsByLocale={}, previousFont="", font="yahei",
                  fontSize=21, outline=False, shadow=False,
                  corners="cut", arrowShape="classic", markerShape="diamond", estimate="hollow",
                  markerSize=100, arrowSize=100, stroke=33)
    if edge:
        common.update(**EDGE_DEFAULTS)
    else:
        common.update(x=500, y=347 if mode == "head" else 597, columns=2, gapX=4, gapY=4, scale=100)
    return common


def limits(mode):
    edge = mode == "edge"
    result = dict(backgroundAlpha=(0, 100), textAlpha=(0, 100), markerAlpha=(0, 100),
                  fontSize=typeface.SIZES[mode], stroke=(20, 38 if edge else 33),
                  # M tips use 11 units plus an antialias fringe. At s=.8
                  # the outer 14-unit guard still has a full pixel at 103%.
                  arrowSize=(80, 103 if edge else 115), markerSize=(80, 110))
    if edge:
        result.update(rangeX=edge_bounds.RANGE, rangeY=edge_bounds.RANGE)
    else:
        result.update(columns=(1, 4), gapX=(4, 32), gapY=(4, 32), scale=(85, 140))
    return result


def position_limits(style):
    """Top and bottom limits include even the eighth entry. Round inwards."""
    if style["mode"] == "edge":
        return edge_bounds.offset_limits(style)
    cols = style["columns"]
    rows = ceil(CAPACITY / cols)
    radius = (cols * CELL[0] + (cols - 1) * style["gapX"]) / 2
    pitch = CELL[1] + style["gapY"]
    scale = style["scale"] / 100
    def margin(extent, size):
        return ceil((scale * extent + GUTTER) * 1000 / size)
    x = margin(radius, 1920)
    return {"x": (x, 1000-x),
            "y": (margin((rows-1.5)*pitch + 15, 1080), 1000-margin(pitch/2 + 15, 1080))}


def _check_int(d, key, interval):
    lo, hi = interval
    if type(d[key]) is not int or not lo <= d[key] <= hi:
        raise ValueError(f"{key} 需为 {lo} 至 {hi} 之间的整数")


def _entries(values, key):
    if type(values) is not dict:
        raise ValueError(f"{key} 需要按目标编号填写")
    for k, val in values.items():
        if (not isinstance(k, str) or not re.fullmatch("[1-9][0-9]{0,2}", k)
                or int(k) >= len(NAMES) or not NAMES[int(k)]):
            raise ValueError(f"未知目标编号 {str(k)[:16]}")
        yield int(k), val


def _resolve_names(locale, overrides):
    names = LOCALIZED.get(locale, NAMES).copy()
    for target, value in _entries(overrides, "labels"):
        if not isinstance(value, str) or not value:
            raise ValueError(f"目标 {target} 的译名不能为空")
        names[target] = value
    typeface.validate_names(names)
    return names


def validate(style):
    from translations import LOCALES
    if type(style) is not dict or style.get("schema") != SCHEMA:
        raise ValueError("请使用 D2RNav.Display/1 格式的配置")
    mode = style.get("mode")
    required = defaults(mode)
    if required.keys() != style.keys():
        missing = sorted(required.keys() - style.keys())
        extra = sorted(style.keys() - required.keys())
        raise ValueError("配置字段不匹配，" + ("缺少 " + ", ".join(missing) if missing
                                     else "不支持 " + ", ".join(extra)[:120]))
    for key, interval in limits(mode).items():
        _check_int(style, key, interval)
    for key, interval in position_limits(style).items():
        _check_int(style, key, interval)
    for key in SWITCHES:
        if type(style[key]) is not bool:
            raise ValueError(f"{key} 应为开关")
    for key, options in CHOICES.items():
        if style[key] not in options:
            raise ValueError(f"未知参数 {key}")
    if not (style["showText"] and style["textAlpha"] or style["showMarker"] and style["markerAlpha"]):
        raise ValueError("文字和标记至少保留一项可见，请检查开关及透明度")
    languages = (COMPACT, *LOCALES)
    if style["locale"] not in languages:
        raise ValueError("不支持的翻译语言")
    korean = style["locale"] == KOREAN
    if korean:
        if style["font"] != typeface.KOREAN_FONT:
            raise ValueError("韩文配置只能使用 Windows Malgun Gothic")
        if not typeface.korean_available():
            raise ValueError("找不到 Windows Malgun Gothic（malgun.ttf），请安装 Windows 韩语补充字体")
        if not isinstance(style["previousFont"], str) or (
                style["previousFont"] and style["previousFont"] not in typeface.fonts()):
            raise ValueError("切换韩文之前的字体不可用")
    elif style["previousFont"] != "" or not isinstance(style["font"], str) or style["font"] not in typeface.fonts():
        raise ValueError("字体未安装或不可用")
    hidden = style["hidden"]
    if type(hidden) is not list or any(type(i) is not int or not 0 < i < len(NAMES)
                                       or not NAMES[i] for i in hidden):
        raise ValueError("隐藏列表须为有效目标编号的整数数组")
    if len(set(hidden)) != len(hidden):
        raise ValueError("隐藏列表中存在重复的目标编号")
    bank = style["labelsByLocale"]
    if type(bank) is not dict:
        raise ValueError("labelsByLocale 需要按语言保存")
    for locale, overrides in bank.items():
        if locale not in languages or locale == style["locale"]:
            raise ValueError("名称表的语言未知或与当前语言重复")
        _resolve_names(locale, overrides)
    for color in [*(style[k] for k in TINTS), *(v for _, v in _entries(style["colors"], "colors"))]:
        if not isinstance(color, str) or not re.fullmatch("#[0-9a-fA-F]{6}", color):
            raise ValueError("请使用 #RRGGBB 格式的颜色")
    return _resolve_names(style["locale"], style["labels"])
