"""Special monster captions. Title IDs are the low five bits of actorInfo."""

from functools import lru_cache
import re
import struct
import unicodedata


ORIGINAL = {
    "zhCN": ("冥河娃娃 电鬼 月王 安达莉尔 督瑞尔 墨菲斯托 迪亚波罗 巴尔 衣卒尔 血鸦 格瑞斯华尔德 "
             "罗达门特 召唤师 尼拉塞克 铁匠 海法斯托 母牛之王 巴尔分身 塔力克 马道克 科里克").split(),
    "enUS": ("Doll Soul Moon Andariel Duriel Mephisto Diablo Baal Izual Raven Griswold "
             "Radament Summoner Nihlathak Smith Hephasto CowKing Clone Talic Madawc Korlic").split(),
    "koKR": ("뼈우상 영혼 달군주 안다리엘 두리엘 메피스토 디아블로 바알 이주알 핏빛큰까마귀 그리스월드 "
             "라다먼트 소환사 니흘라탁 대장장이 헤파스토 젖소왕 바알분신 탈릭 마도크 콜릭").split(),
}
DEFAULTS = ORIGINAL | {"zhCN": list("冥鬼月安督墨波巴衣鸦格罗召尼铁海牛分塔马科")}
IDS = range(1, 22)
KEYS = {str(i) for i in IDS}
MAX_CELLS = 6
SIDE = 24
# The cow-king light is also observed on groups of bovines. Keep the
# marker, but omit its ambiguous title and its collision box by default.
COW_TITLE = 17
DEFAULT_PROFILE = dict(
    language="zhCN", names=True, bossNames=True, dangerNames=True, dangerFrame=True,
    monsterLabels={}, hiddenMonsterNames=[COW_TITLE], monsterLabelColors={}, monsterLabelFrames={},
    monsterLabelSize=22,
)


def cells(text):
    """A full-width character occupies a cell, two Latin characters share one."""
    units = sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)
    return (units + 1) // 2


def validate(s):
    for lang, labels in s["monsterLabels"].items():
        if lang not in ORIGINAL or not isinstance(labels, dict) or labels.keys() - KEYS:
            raise ValueError("特殊名称的语言或编号无效")
        for key, value in labels.items():
            if (not isinstance(value, str) or not value or value.strip() != value
                    or not value.isprintable() or len(value) > 2 * MAX_CELLS
                    or cells(value) > MAX_CELLS
                    or any(unicodedata.category(c).startswith("M") for c in value)):
                raise ValueError(f"{ORIGINAL[lang][int(key)-1]} 的名称无效。请输入 1–6 个汉字或最多 12 个半角字符")
    hidden = s["hiddenMonsterNames"]
    if any(type(i) is not int or i not in IDS for i in hidden) or len(set(hidden)) != len(hidden):
        raise ValueError("隐藏的特殊名称编号无效或重复")
    if any(k not in KEYS or type(v) is not bool for k, v in s["monsterLabelFrames"].items()):
        raise ValueError("特殊名称边框无效")
    if any(k not in KEYS or not isinstance(v, str) or not re.fullmatch("#[0-9a-fA-F]{6}", v)
           for k, v in s["monsterLabelColors"].items()):
        raise ValueError("特殊名称颜色无效")


def name(s, title):
    lang = s["language"]
    return s["monsterLabels"].get(lang, {}).get(str(title), DEFAULTS[lang][title - 1])


def framed(s, title):
    return s["monsterLabelFrames"].get(str(title), title <= 3 and s["dangerFrame"])


def color(s, title):
    return s["monsterLabelColors"].get(str(title), "#FFE5CE" if framed(s, title) else "#E97C26")


def widths(s):
    """Shared by BIN, Grid and the UI. Hidden titles occupy no layout space."""
    return tuple(
        cells(name(s, i)) if s["names"] and s["dangerNames" if i <= 3 else "bossNames"]
        and i not in s["hiddenMonsterNames"] else 0 for i in IDS
    )


def glyph_count(s):
    # 16 symbols, visible names, a mirrored braid tile, 8 trailing symbols.
    return 25 + sum(widths(s))


# The nearest corner is reflected into this quadrant. After the first six
# pixels the two over/under strands repeat every 12 pixels, half a glyph.
_BRAID = (
    "f7...." "............",
    "7fa21." "..9bd9..4554",
    ".ae943" ".ac54ba43..3",
    ".29dc8" "db4135ec4137",
    ".14cea" "643..45ac49c",
    "..38a8" ".4554..9bd9.",
)


def braid(x, y):
    x, y = max(x, y), min(x, y)
    if y >= 6:
        return 0
    code = _BRAID[y][x if x < 6 else 6 + (x - 6) % 12]
    return 0 if code == "." else int(code, 16)


@lru_cache(maxsize=6)
def frame_image(count):
    """Use the same tile and palette for the desktop sample and the shader."""
    from PIL import Image

    w, h = count * SIDE + 12, SIDE + 12
    image = Image.new("RGBA", (w, h))
    for y in range(h):
        for x in range(w):
            q = braid(min(x, w - 1 - x), min(y, h - 1 - y))
            if q:
                image.putpixel((x, y), (min(255, 24*q), max(0, 27*q-240), max(4, 15*q-150), 255))
    return image


def _packed(pixels):
    raw = bytes(lo | (hi << 4) for lo, hi in zip(pixels[::2], pixels[1::2]))
    return struct.unpack("<72I", raw)


# glyphs.bin spells Duriel 都瑞尔. This 24px 督 is the missing default glyph,
# baked with _bitmaps("督", 1, YaHei 22) so the stock build stays font-free.
_DU = _packed([int(v, 16) for v in (
    "000000000000000000000000"
    "000001220000000000000000"
    "000002c80000000000000000"
    "000002ba5554445555543100"
    "000002beddd89eddddde9100"
    "000000b801102b82327d5000"
    "017999ec899966d302c91000"
    "018a9999a9aa72aa3bb20000"
    "001165383641103bdb200000"
    "0006e64e59d702ab8ca40000"
    "017e915d51998db314bec610"
    "0179104d501288100015c600"
    "001112333333333333211100"
    "00002becddddddddcde40000"
    "00002bb7777777777ad40000"
    "00002bdccccccccccdd40000"
    "00002c800000000005d40000"
    "00002bc8999999998bd40000"
    "00002bc9a999999a9bd40000"
    "00002c923333333327d40000"
    "00002bedddddddddddd40000"
    "00002ca34444444438e40000"
    "000012200000000001210000"
    "000000000000000000000000"
)])


# The legacy table uses 伊 for Izual. Match the other default glyph override.
_YI = _packed([int(v, 16) for v in (
    "000000000000000000000000"
    "000000000012100000000000"
    "00000000003b600000000000"
    "00000000002ce40000000000"
    "000000000003c70000000000"
    "003777777777c97777777510"
    "004eeeeeeeeeeeeeeeeee810"
    "0014344443aec34444444200"
    "0000000004ded20000000000"
    "000000002ce6e70000394000"
    "00000002ae61cc1005ce6100"
    "0000002ae7107e617ed51000"
    "000003bea2002dc8eb300000"
    "00015dedb20016ee92000000"
    "0149ec5bb20002bd50000000"
    "018e931bb200003cd4000000"
    "0036101bb2000014dc500000"
    "0000001bb10377005cd82000"
    "0000001bc7aceb0004beb610"
    "0000005deeea63000027d500"
    "0000002ab531000000013100"
    "000000021000000000000000"
    "000000000000000000000000"
    "000000000000000000000000"
)])

_ZH_OVERRIDES = {"督": _DU, "衣": _YI}


SYMBOLS = {
    "zhCN": list("诅多石物魔电火冰毒强免枪翅兽母|恶狂审专()-无"),
    "enUS": "Cu MS St Ph Mg Lt Fi Co Po S I Sp W B M | D Fa Cv Cn ( ) - –".split(),
    "koKR": list("저다돌물마번화냉독강면창날야모|악광선집()-무"),
}


def _font(lang, size):
    from PIL import ImageFont
    from tools.display import typeface

    filename = {"zhCN": "msyhbd.ttc", "enUS": "arialbd.ttf", "koKR": "malgun.ttf"}[lang]
    return ImageFont.truetype(str(typeface.SYSTEM / filename), size)


def _bitmaps(text, count, font, scale=1, half=False):
    from PIL import Image, ImageDraw
    from tools.display import typeface

    sentinel = font.getmask("\U0010ffff", mode="L")
    for char in set(text):
        typeface._mask(font, char, (sentinel.size, bytes(sentinel)))
    a, b, r, d = font.getbbox(text, stroke_width=scale)
    ink = Image.new("L", (r - a, d - b))
    ImageDraw.Draw(ink).text((-a, -b), text, font=font, fill=255, stroke_width=scale, stroke_fill=28)
    side = SIDE * scale
    width = side // 2 if half else side * count
    ink.thumbnail((width - 2*scale, side - 2*scale), Image.Resampling.LANCZOS)
    image = Image.new("L", (side * count, side))
    image.paste(ink, ((width - ink.width) // 2, (side - ink.height) // 2))
    coverage = bytes(round(v * 14 / 255) for v in range(256))
    for x in range(0, image.width, side):
        pixels = image.crop((x, 0, x + side, side)).tobytes().translate(coverage)
        if scale == 1:
            yield _packed(pixels)
        else:
            yield bytes(a | b << 4 for a, b in zip(pixels[::2], pixels[1::2]))


def double_pixels(s):
    """Parallel 48px coverage bank. Colours and title ranges stay in Artwork."""
    lang = s["language"]
    symbols = _font(lang, 44)
    titles = _font(lang, s["monsterLabelSize"] * 2)
    tiles = [next(_bitmaps(text, 1, symbols, 2, i in (15, 20, 21)))
             for i, text in enumerate(SYMBOLS[lang])]
    data = bytearray(b"".join(tiles[:16]))
    for i, count in enumerate(widths(s), 1):
        if count:
            data.extend(b"".join(_bitmaps(name(s, i), count, titles, 2)))
    data.extend(bytes(48*48//2))  # Braid uses the existing pattern.
    data.extend(b"".join(tiles[16:]))
    assert len(data) == glyph_count(s) * 48*48//2
    return bytes(data)


def artwork(raw, s):
    """Legacy BIN artwork. Pixel1024 supplies SDF tiles to assemble_artwork instead."""
    from tools.bin_full.ui.build import DESCRIPTORS, pack_artwork

    src = pack_artwork(raw)
    lang = s["language"]

    @lru_cache(maxsize=2)
    def face(size):
        return _font(lang, size)

    def bitmap(g):
        base = src[(DESCRIPTORS + g) * 4] // 8
        return src[base:base + SIDE * SIDE // 8]

    def symbol(index):
        source = index if index < 16 else 86 + index - 16
        data = bitmap(source) if lang == "zhCN" else next(_bitmaps(SYMBOLS[lang][index], 1, face(22)))
        return src[(DESCRIPTORS + source) * 4 + 1], data

    def title(i, width):
        text = name(s, i)
        if lang == "zhCN" and s["monsterLabelSize"] == 22 and text in (DEFAULTS[lang][i-1], ORIGINAL[lang][i-1]):
            start = src[(DESCRIPTORS + i) * 4 + 2] + ORIGINAL[lang][i-1].index(text)
            return (_ZH_OVERRIDES[char] if char in _ZH_OVERRIDES else bitmap(start + j)
                    for j, char in enumerate(text))
        return _bitmaps(text, width, face(s["monsterLabelSize"]))

    return assemble_artwork(s, src[:DESCRIPTORS * 4], symbol, title)


def assemble_artwork(s, sprites, symbol, title):
    """Share the sprite, title range and woven frame layout across both encodings."""
    from tools.bin_full.ui.build import DESCRIPTORS

    count = glyph_count(s)
    rows = sprites + [0] * (count * 4)

    def append(g, hue, data):
        lane = (DESCRIPTORS + g) * 4
        # The first 21 descriptors also carry title ranges and frame flags.
        rows[lane] = len(rows) * 8
        rows[lane + 1] |= hue
        rows.extend(data)

    for g in range(16):
        append(g, *symbol(g))
    pos = 16
    for i, width in enumerate(widths(s), 1):
        lane = (DESCRIPTORS + i) * 4
        rows[lane + 2:lane + 4] = pos, width
        if not width:
            continue
        if framed(s, i):
            rows[lane + 1] |= 1 << 24
        hue = int.from_bytes(bytes.fromhex(color(s, i)[1:]), "little")
        for data in title(i, width):
            append(pos, hue, data)
            pos += 1
    append(pos, 0, _packed([braid(x, y) for y in range(SIDE) for x in range(SIDE)]))
    for j in range(8):
        append(pos + 1 + j, *symbol(16 + j))
    if len(rows) != (DESCRIPTORS + count * (1 + SIDE * SIDE // 32)) * 4:
        raise ValueError("特殊名称字形表长度错误")
    return rows
