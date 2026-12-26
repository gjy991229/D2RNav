"""Proportional text in the existing Resolve shader's immediate constant buffer."""
from functools import lru_cache
from typing import NamedTuple

from PIL import Image, ImageFont

if __package__:
    from . import typeface
else:
    import typeface


MAX_WIDTH = 360
_PALETTE = bytes(round(3 * v / 255) for v in range(256))


class _Glyph(NamedTuple):
    ink: bytes
    width: int
    height: int
    left: int
    top: int
    advance: float


def _raster(font, char, missing, width, height, minimum):
    # Keep every character on the same baseline. Cropping to the actual ink
    # before packing preserves negative bearings, e.g. a leading lowercase j.
    mask = typeface._mask(font, char, missing)
    advance = font.getlength(char)
    if char.isspace():
        return _Glyph(b"", 0, 0, 0, 0, advance)
    image = Image.frombytes("L", mask.size, bytes(mask).translate(_PALETTE))
    bounds = image.getbbox()
    if not bounds:
        raise ValueError(f"字符“{char}”在当前字号下不可见")
    cropped = image.crop(bounds)
    if cropped.width > width or cropped.height > height:
        if font.size > minimum:
            smaller = font.font_variant(size=font.size - 1)
            sentinel = smaller.getmask("\U0010ffff", mode="L")
            return _raster(smaller, char, (sentinel.size, bytes(sentinel)), width, height, minimum)
        raise ValueError(f"字符“{char}”超出 {width}×{height} 字格，请缩小字号或更换字体")
    left, top, _, _ = font.getbbox(char, anchor="ls")
    tile = Image.new("L", (width, height))
    tile.paste(cropped)
    return _Glyph(tile.tobytes(), cropped.width, cropped.height, left + bounds[0],
                  top + bounds[1], advance)


def _line(text, glyphs, height):
    # Retain fractional pen advances. If two glyphs overhang into each other,
    # give both their full ink extents so the shader never splits a stroke.
    pen = 0.
    end = 0
    letters = []
    for c in text:
        g = glyphs[c]
        if g.ink:
            start = max(end, round(pen + g.left)) if letters else 0
            pen += start - round(pen + g.left)
            letters.append((start, c))
            end = start + g.width
        pen += g.advance
    if not letters:
        return 0, ()
    top = min(glyphs[c].top for _, c in letters)
    bottom = max(glyphs[c].top + glyphs[c].height for _, c in letters)
    baseline = (height - top - bottom) // 2
    offsets = tuple((x, max(0, min(height-glyphs[c].height, baseline+glyphs[c].top)), c)
                    for x, c in letters)
    return end, offsets


@lru_cache(maxsize=24)
def _layout(names, path, stamp, size, edge):
    # The file stamp is part of the cache key for local developer fonts.
    font = ImageFont.truetype(str(path), size, index=0)
    sentinel = font.getmask("\U0010ffff", mode="L")
    missing = sentinel.size, bytes(sentinel)
    width, height = (22, 24) if size > (16 if edge else 19) else ((18, 18) if edge else (20, 22))
    # Preserve the 320-character budget even for 160 forty-letter labels.
    # Derive the tile size from the entire table, including in quick previews.
    quads = sum((len(t)+3)//4 for t in names)
    if quads + len(set("".join(names))) * width * height / 64 > 3798:
        width, height = 21, 20
    minimum = max(13 if edge else 16, size - 2)
    glyphs = {c: _raster(font, c, missing, width, height, minimum)
              for c in sorted(set("".join(names)))}
    lines = [_line(t, glyphs, height) for t in names]
    return width, height, glyphs, lines


def _measure(names, style, mode):
    typeface.validate_names(names)
    if mode not in typeface.SIZES:
        raise ValueError("未知显示模式")
    lo, hi = typeface.SIZES[mode]
    if type(style["fontSize"]) is not int or not lo <= style["fontSize"] <= hi:
        raise ValueError(f"当前模式字号须为 {lo} 至 {hi} 的整数")
    font = style["font"]
    if not isinstance(font, str) or font not in (catalog := typeface._catalog()):
        raise ValueError("所选字体在本机不可用")
    path = catalog[font][0]
    try:
        stat = path.stat()
        return _layout(tuple(names), path, (stat.st_mtime_ns, stat.st_size),
                       style["fontSize"], mode == "edge")
    except OSError as exc:
        raise ValueError("无法读取所选字体，请确认它是有效的可缩放字体") from exc


def _display_width(width, style):
    raster = style["fontSize"]
    size = style.get("displaySize", raster)
    return min((width * size + raster - 1) // raster, MAX_WIDTH)


def widths(names, style):
    """Visible design widths before the caller adds paper or layout padding."""
    return [_display_width(w, style) for w, _ in _measure(names, style, style["mode"])[3]]


def double_pixels(names, style, mode):
    """Rasterize outlines again at 2x, retaining the original pen positions and bearings."""
    width, height, glyphs, lines = _measure(names, style, mode)
    font = ImageFont.truetype(str(typeface._catalog()[style["font"]][0]), style["fontSize"] * 2)
    out = bytearray()
    # Match atlas()'s first-use order. Four consecutive samples fit one alpha byte.
    for char in dict.fromkeys(c for _, letters in lines for _, _, c in letters):
        g = glyphs[char]
        mask = font.getmask(char, mode="L")
        ink = Image.frombytes("L", mask.size, bytes(mask))
        ink = ink.crop(ink.getbbox()).resize((2*g.width, 2*g.height), Image.Resampling.LANCZOS)
        tile = Image.new("L", (width*2, height*2))
        tile.paste(ink)
        pixels = tile.tobytes().translate(_PALETTE)
        out.extend(a | b << 2 | c << 4 | d << 6
                   for a, b, c, d in zip(*(pixels[i::4] for i in range(4))))
    return bytes(out)


def _array(key, words):
    padded = (words or [0]) + [0] * (-max(1, len(words)) % 4)
    rows = ["uint4(" + ",".join(f"{v}u" for v in padded[i:i+4]) + ")"
            for i in range(0, len(padded), 4)]
    return f"static const uint4 {key}[{len(rows)}]={{\n" + ",\n".join(rows) + "};\n"


def atlas(names, style, mode, *, active=None):
    """Emit one 2-bit glyph bitmap per distinct visible character."""
    width, height, glyphs, lines = _measure(names, style, mode)
    if active and any(type(i) is not int or not 0 <= i < len(lines) for i in active):
        raise ValueError("预览目标编号超出范围")
    chars = {}
    meta, starts = [], []
    for i, (length, letters) in enumerate(lines):
        if not letters or (active and i not in active):
            meta.append(0)
            continue
        # Per label: 11-bit start quad, 4-bit quad count, natural width.
        # Per letter: 9-bit tile index, 5-bit y bearing, x coordinate.
        count = (len(letters) + 3) // 4
        meta.append((len(starts) // 4) | count << 11 | length << 15)
        for x, y, c in letters:
            starts.append(chars.setdefault(c, len(chars)) | y << 9 | x << 14)
        starts.extend([0xffffffff] * (-len(starts) % 4))
    samples = b"".join(glyphs[c].ink for c in chars)
    bits = [typeface._pack(samples[i:i+16], 2) for i in range(0, len(samples), 16)]
    # Leave space for the 44 colour vectors, 8 visibility words and guard.
    if sum(max(1, (len(a)+3)//4) for a in (meta, starts, bits)) > 4096 - 160:
        raise ValueError("字库和文字索引超出着色器容量")
    widest = _display_width(max(w for w, _ in lines), style)
    return ("#define ADAPTIVE_TEXT 1\n"
            f"#define ADAPTIVE_MAX_WIDTH {widest}.0\n"
            f"#define ADAPTIVE_LIMIT {MAX_WIDTH}.0\n"
            f"#define TILE_X {width}u\n#define TILE_Y {height}u\n"
            + _array("labelRuns", meta) + _array("glyphStarts", starts)
            + _array("glyphPixels", bits) + '#include "adaptive.hlsli"\n')


def edge_sizes(names, style):
    """Use the same single-line metrics in the layout pass and Resolve."""
    sizes = [(15 << 8) | (6 + (w + 1) // 2) if w else 0
             for w in widths(names, dict(style, mode="edge"))]
    return _array("captionSizes", sizes) + """
float reserveWidth(uint id){return float(captionSizes[id>>2][id&3]&255);}
float reserveHeight(uint id){return float(captionSizes[id>>2][id&3]>>8);}
"""
