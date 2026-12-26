"""Bake 24px monster text for Pixel1024. Sprites and braid keep their palettes."""

from functools import lru_cache
from math import sqrt
import re
import struct

from tools.display import monster_labels as labels
from tools.display.monster_labels import SIDE, _packed
from tools.bin_full.ui.build import DESCRIPTORS


@lru_cache(maxsize=8)
def _font(language, size):
    from PIL import ImageFont
    from tools.display import typeface

    face = {"zhCN": "msyh.ttc", "koKR": "malgun.ttf", "enUS": "arial.ttf"}[language]
    return ImageFont.truetype(str(typeface.SYSTEM / face), size * 8)


def _distances(mask):
    """Nearest contour midpoint in 1/16-pixel units, saturated at 1.5 pixels."""
    from PIL import ImageChops

    w = mask.width
    width = w // 8
    dist = [24**2] * (width * SIDE)
    # The mask has a blank margin, so wrapping the last row/column is safe.
    for dx, dy in ((1, 0), (0, 1)):
        edges = ImageChops.difference(mask, ImageChops.offset(mask, -dx, -dy))
        for match in re.finditer(b"\xff", edges.tobytes()):
            y, x = divmod(match.start(), w)
            ex, ey = 2*x + 1 + dx, 2*y + 1 + dy
            for j in range(max(0, ey//16-1), min(SIDE, ey//16+2)):
                yy = (16*j+8-ey)**2
                for i in range(max(0, ex//16-1), min(width, ex//16+2)):
                    k = j*width + i
                    dist[k] = min(dist[k], yy + (16*i+8-ex)**2)
    pixels = mask.load()
    for k, squared in enumerate(dist):
        j, i = divmod(k, width)
        sign = 1 if pixels[8*i+4, 8*j+4] else -1
        dist[k] = round(7.5 + sign * (5/16) * sqrt(squared))
    return dist


@lru_cache(maxsize=256)
def tiles(language, text, size, count=1, half=False):
    """Rasterize the whole title before splitting cells, including Latin pairs."""
    from PIL import Image, ImageDraw
    from tools.display import typeface

    font = _font(language, size)
    missing = font.getmask("\U0010ffff", mode="L")
    for char in set(text):
        typeface._mask(font, char, (missing.size, bytes(missing)))
    # The original face includes 1 design pixel of extra bearing before
    # fitting. Give the two larger title sizes that room progressively.
    # The separate 1px blank margin used by the distance field stays intact.
    bearing = max(0, min(8, (SIDE - size) * 4))
    a, b, r, d = font.getbbox(text, stroke_width=bearing)
    ink = Image.new("L", (r-a, d-b))
    ImageDraw.Draw(ink).text((-a, -b), text, font=font, fill=255)
    side = SIDE*8
    width = side//2 if half else side*count
    ink.thumbnail((width-16, side-16), Image.Resampling.LANCZOS)
    image = Image.new("L", (side*count, side))
    image.paste(ink, ((width-ink.width)//2, (side-ink.height)//2))
    codes = _distances(image.point([0]*128 + [255]*128))
    stride = SIDE*count
    return tuple(_packed([v for y in range(x, len(codes), stride) for v in codes[y:y+SIDE]])
                 for x in range(0, stride, SIDE))


def cell(bank, row):
    start, hue = struct.unpack_from("<II", bank, (DESCRIPTORS + row)*16)
    return hue & 0xffffff, struct.unpack_from("<72I", bank, start//2)


def symbol_tile(bank, index):
    """Read one packed SDF cell, ignoring any title frame flag in its hue."""
    count = (len(bank) - DESCRIPTORS*16) // (16 + SIDE*SIDE//2)
    return cell(bank, index if index < 16 else count - 8 + index - 16)


def title_tiles(bank, s, i, width):
    lang = s["language"]
    text = labels.name(s, i)
    if s["monsterLabelSize"] == 22 and text == labels.DEFAULTS[lang][i-1]:
        start, count = struct.unpack_from("<II", bank, (DESCRIPTORS + i)*16 + 8)
        if count == width:
            return tuple(cell(bank, k)[1] for k in range(start, start + count))
    return tiles(lang, text, s["monsterLabelSize"], width)


def artwork(bank, s):
    """Reuse the locale's prebuilt symbols and sprites. Only titles are editable."""
    def title(i, width):
        return title_tiles(bank, s, i, width)

    sprites = list(struct.unpack_from(f"<{DESCRIPTORS*4}I", bank))
    return labels.assemble_artwork(s, sprites, lambda index: symbol_tile(bank, index), title)


def bake(raw, lang):
    """Use only the native sprite block and symbol colors, never its text bitmaps."""
    from tools.bin_full.ui import build

    if build.sha(raw) != build.GLYPHS_SHA:
        raise ValueError("Unexpected Chinese Full glyph table")
    s = labels.DEFAULT_PROFILE | {"language": lang}

    def symbol(index):
        source = index if index < 16 else 86 + index - 16
        hue, = struct.unpack_from("<I", raw, (DESCRIPTORS + source)*16 + 4)
        data, = tiles(lang, labels.SYMBOLS[lang][index], 22, half=index in (15, 20, 21))
        return hue, data

    sprites = list(struct.unpack_from(f"<{DESCRIPTORS*4}I", raw))
    return labels.assemble_artwork(s, sprites, symbol,
        lambda i, width: tiles(lang, labels.name(s, i), s["monsterLabelSize"], width))


if __name__ == "__main__":
    # Run with python -m tools.pixel.sdf to refresh the three reference banks.
    from tools.bin_full.ui import build
    from tools.display import grid_link
    from tools.pixel import profiles

    raw = (build.ASSETS / "glyphs.bin").read_bytes()
    for lang in profiles.LANGUAGES:
        (profiles.ASSETS / lang / "markers.bin").write_bytes(grid_link.pack(bake(raw, lang)))
