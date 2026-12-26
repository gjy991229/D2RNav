"""Build a bounded SM5 caption atlas from a local, developer-selected font."""
from functools import lru_cache
import hashlib
import os
import sys
from pathlib import Path
import unicodedata

from PIL import Image, ImageFont


SYSTEM = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
LOCAL = (Path(sys.executable) if getattr(sys, "frozen", False) else Path(__file__)).resolve().parent / "fonts"
KOREAN_FONT = "malgun"
KOREAN_NAME = "Malgun Gothic"
KOREAN_FILE = "malgun.ttf"
BUILTINS = {
    "yahei": ("msyh.ttc", "微软雅黑"),
    "yahei-bold": ("msyhbd.ttc", "微软雅黑 粗体"),
    "deng": ("Deng.ttf", "等线"),
    "deng-bold": ("Dengb.ttf", "等线 粗体"),
    "hei": ("simhei.ttf", "黑体"),
    "song": ("simsun.ttc", "宋体"),
    "kai": ("simkai.ttf", "楷体"),
    "fang": ("simfang.ttf", "仿宋"),
}
LATIN_FONTS = {
    "arial": ("arial.ttf", "Arial"),
    "segoe-ui": ("segoeui.ttf", "Segoe UI"),
}
SIZES = {"edge": (13, 21), "head": (16, 21), "feet": (16, 21)}
LABEL_COUNT = 173
# SM5 allows 4,096 uint4s. Edge uses 173 * 18 rows. At 228 glyphs the
# panel uses 228 * 15 rows, plus at most 346 rows for indices and widths.
LEGACY_GLYPHS = 228
MAX_GLYPHS = 320
MAX_CHARS = 40


def adaptive_text(names, style):
    """Keep native short-caption bitmaps unless the profile calls for reflow."""
    return (style.get("fontSize", 0) > (16 if style.get("mode") == "edge" else 19)
            or style.get("autoWidth", False) or any(len(name) > 4 for name in names)
            or len(set("".join(names))) > LEGACY_GLYPHS)


def _catalog():
    result = {key: (SYSTEM / file, name) for key, (file, name) in (BUILTINS | LATIN_FONTS).items()
              if (SYSTEM / file).is_file()}
    if (SYSTEM / KOREAN_FILE).is_file():
        result[KOREAN_FONT] = (SYSTEM / KOREAN_FILE, KOREAN_NAME)
    # Only list immediate children. Do not follow developer folder junctions
    # or interpret an imported profile's ID as a path.
    if LOCAL.is_dir() and LOCAL.resolve() == LOCAL:
        for file in sorted(LOCAL.iterdir()):
            if (file.suffix.lower() in (".ttf", ".ttc", ".otf")
                    and file.is_file() and file.resolve() == file):
                key = hashlib.sha256(file.name.encode("utf-8")).hexdigest()[:16]
                result["local-" + key] = (file, file.name)
    return result


def caption_font(lang, face, catalog=None):
    """Resolve Automatic without changing the saved profile or an explicit font."""
    if face != "auto":
        return face
    if lang == "koKR":
        return KOREAN_FONT
    if lang == "enUS":
        # Prefer the original face so existing custom layouts keep their metrics.
        available = _catalog() if catalog is None else catalog
        return next((key for key in ("yahei", *LATIN_FONTS) if key in available), "yahei")
    return "yahei"


def fonts():
    """Selectable fonts. Malgun Gothic is reserved for Korean profiles."""
    return {key: title for key, (_, title) in _catalog().items() if key != KOREAN_FONT}


def korean_available():
    return (SYSTEM / KOREAN_FILE).is_file()


def validate_names(names):
    if not isinstance(names, (list, tuple)) or len(names) != LABEL_COUNT:
        raise ValueError(f"目标名称表须有 {LABEL_COUNT} 个槽位")
    for i, name in enumerate(names):
        if (not isinstance(name, str) or len(name) > MAX_CHARS or not name.isprintable()
                or name != name.strip() or (i in (0, 146, 147, 148, 149) and name)
                or any(unicodedata.category(c).startswith("M") for c in name)):
            raise ValueError(f"目标 {i} 的名称无效。每项最多 {MAX_CHARS} 个独立字符，保留槽须留空")
    count = len(set("".join(names)))
    if not 1 <= count <= MAX_GLYPHS:
        raise ValueError(f"字库包含 {count} 种字符，安全范围为 1 至 {MAX_GLYPHS} 种")


def _mask(font, char, missing):
    mask = font.getmask(char, mode="L")
    # Compare the raster and dimensions with FreeType's notdef glyph
    # for an unassigned Unicode noncharacter in the same face and size.
    if (mask.size, bytes(mask)) == missing or (not mask.getbbox() and not char.isspace()):
        raise ValueError(f"所选字体缺少字符“{char}” (U+{ord(char):04X})")
    return mask


def _bitmap(font, text, missing, width, height, min_size):
    mask = _mask(font, text, missing) if len(text) == 1 else font.getmask(text, mode="L")
    bounds = mask.getbbox()
    image = Image.new("L", (width, height))
    if bounds:
        left, top, right, bottom = bounds
        if right - left > width or bottom - top > height:
            # Wide letters such as YaHei Bold's W can overhang the 13px
            # compact cell. Re-rasterize at most two steps below the selected
            # size, never below the safe minimum for this tier.
            if font.size > min_size:
                smaller = font.font_variant(size=font.size - 1)
                fallback = smaller.getmask("\U0010ffff", mode="L")
                return _bitmap(smaller, text, (fallback.size, bytes(fallback)), width, height, min_size)
            raise ValueError(f"文字“{text}”超出 {width}×{height} 字格，请缩小字号或更换字体")
        # Match the shipped centred raster. Some fonts have extra blank
        # bearings, which can overhang the cell. Never cut actual ink.
        x = min(width - right, max(-left, (width - mask.size[0]) // 2))
        y = min(height - bottom, max(-top, (height - mask.size[1]) // 2))
        image.paste(Image.frombytes("L", mask.size, bytes(mask)), (x, y))
    return image.tobytes()


def _pack(samples, bits):
    return sum(v << (bits * i) for i, v in enumerate(samples))


@lru_cache(maxsize=24)
def _table(path, stamp, entries, key, size, width, height, bits):
    # stamp invalidates cached bitmaps if a local font changes during a session.
    font = ImageFont.truetype(str(path), size, index=0)
    sentinel = font.getmask("\U0010ffff", mode="L")
    missing = sentinel.size, bytes(sentinel)
    palette = bytes(round(((1 << bits) - 1) * v / 255) for v in range(256))
    if key == "fontRows":
        # Edge uses D2RNavM's centred 64x18 whole captions, so check the
        # selected font's individual characters before shaping each string.
        for char in sorted(set("".join(entries))):
            _mask(font, char, missing)
    min_size = max({64: 13, 20: 16, 13: 11}[width], size - 2)
    rows = []
    for entry in entries:
        pixels = _bitmap(font, entry, missing, width, height, min_size).translate(palette)
        if entry.strip() and not any(pixels):
            raise ValueError(f"文字“{entry}”在 {size} 像素下不可见，请调整字体或字号")
        stride = 16 if key == "fontRows" else 13 if bits == 2 else 10
        words = [_pack(pixels[i:i + stride], bits) for i in range(0, len(pixels), stride)]
        for k in range(0, len(words), 4):
            rows.append("uint4(" + ",".join(f"{v}u" for v in words[k:k + 4]) + ")")
    return f"static const uint4 {key}[{len(rows)}]={{\n" + ",\n".join(rows) + "};\n"


def atlas(names, style, mode, *, active=None):
    """Return the atlas declarations and their caption sampler for FXC."""
    validate_names(names)
    font_id = style["font"]
    if not isinstance(font_id, str) or font_id not in (catalog := _catalog()):
        raise ValueError("所选字体在本机不可用")
    if mode not in SIZES:
        raise ValueError("未知显示模式")
    low, high = SIZES[mode]
    size = style["fontSize"]
    if type(size) is not int or not low <= size <= high:
        raise ValueError(f"当前模式字号须为 {low} 至 {high} 的整数")
    if any(type(style[key]) is not bool for key in ("outline", "shadow")):
        raise ValueError("描边和阴影须为布尔值")
    effects = f"#define TEXT_OUTLINE {int(style['outline'])}\n#define TEXT_SHADOW {int(style['shadow'])}\n"
    effects += '#include "text.hlsli"\n'
    if active and any(type(i) is not int or not 0 <= i < LABEL_COUNT for i in active):
        raise ValueError("预览目标编号超出范围")
    # Decide before the preview subset is applied. A long caption elsewhere
    # must not change the layout when switching to the full export atlas.
    if adaptive_text(names, style):
        import adaptive
        return adaptive.atlas(names, style, mode, active=active) + "\n" + effects
    path = catalog[font_id][0]
    subset = None
    if active:
        subset = sorted(set(active))
        names = [name if i in subset else "" for i, name in enumerate(names)]
    if mode == "edge":
        if subset is None:
            entries = tuple(names)
            text = ""
        else:
            entries = tuple(names[i] for i in subset)
            text = "#define TEXT_SUBSET 1\nuint captionIndex(uint label){\n"
            text += "".join(f" if(label=={i})return {slot}u;\n" for slot, i in enumerate(subset))
            text += " return 0u;\n}\n"
        metrics = [("fontRows", size, 64, 18, 2)]
    else:
        entries = "".join(sorted(set("".join(names)))) or " "
        ids = {c: i for i, c in enumerate(entries)}
        words = [int.from_bytes(bytes(ids[c] for c in name), "little") for name in names]
        text = f"static const uint wordsById[{len(names)}]={{" + ",".join(f"{v}u" for v in words) + "};\n"
        metrics = [("regular", size, 20, 22, 3), ("compact", round(size * 2 / 3), 13, 16, 2)]
    text += f"static const uint widths[{len(names)}]={{" + ",".join(f"{len(v)}u" for v in names) + "};\n"
    try:
        stat = path.stat()
        for spec in metrics:
            text += _table(path, (stat.st_mtime_ns, stat.st_size), entries, *spec)
    except OSError as exc:
        raise ValueError("无法读取所选字体，请确认它是有效的可缩放字体") from exc
    return text + effects
