"""Pixel-only Map and HUD programs for the stock 95039 player quad."""

from pathlib import Path
import json
import re
import struct

from scripts.wayfinder.core.captions import NAMED_BOSSES, omitted_words

HERE = Path(__file__).resolve().parent
ASSETS = HERE / "assets"
UI = HERE / "ui"
LANGUAGES = ("zhCN", "enUS", "koKR")
MODES = ("Map", "Full", "Head", "Feet")


def read(path):
    return path.read_text(encoding="utf-8")


def compact_ink(packed, count, width, height):
    """Trim only empty columns/rows shared by all 2-bit glyphs.

    The original TILE_Y still controls the baseline, so this changes neither
    bearings nor advances. The padded tail must contain only zero pixels.
    """
    pixels = bytes((b >> shift) & 3 for b in packed for shift in (0, 2, 4, 6))
    stride = width * height
    if not count or len(pixels) < count * stride or any(pixels[count * stride:]):
        raise ValueError("Invalid packed navigation glyph table")
    active = {i % stride for i, value in enumerate(pixels) if value}
    w = max(i % width for i in active) + 1
    h = max(i // width for i in active) + 1
    ink = bytearray()
    for tile in range(count):
        for row in range(h):
            start = tile * stride + row * width
            ink.extend(pixels[start:start + w])
    ink.extend(bytes(-len(ink) % 64))
    return bytes(a | b << 2 | c << 4 | d << 6 for a, b, c, d in zip(*[iter(ink)] * 4)), w, h


def _compact_sprites(bank, glyphs, shader):
    """Repack only oversized Map profiles. Preserve every sampled byte."""
    # circle() only reads the first row of each tint. The seven diamonds
    # share their shape and use those same hues. The player uses T10.
    sprites = list(struct.iter_unpack("<4I", bank[:408*16]))
    colors = sprites[:168:24]
    diamonds = sprites[168:192]
    for i, color in enumerate(colors):
        for y, pattern in enumerate(diamonds):
            if sprites[168 + i*24 + y] != (*pattern[:3], color[3]):
                raise ValueError("Unexpected diamond palette or shape")
    rows = colors + diamonds + sprites[336:360] + sprites[384:408]
    packed = bytearray().join(struct.pack("<4I", *row) for row in rows)
    packed.extend(bank[408*16:])
    # SDF addresses are in four-bit texels, including the sprite prefix.
    for i in range(glyphs):
        pos = (len(rows) + i)*16
        offset, = struct.unpack_from("<I", packed, pos)
        struct.pack_into("<I", packed, pos, offset - (408 - len(rows))*32)

    def change(old, new, count=1):
        nonlocal shader
        if shader.count(old) != count:
            raise ValueError("Unexpected sprite sampler")
        shader = shader.replace(old, new)

    change("408u+", f"{len(rows)}u+", 4)
    # FXC stores scalar arrays at one vector per element. The linker shares
    # that immediate bank with the artwork, so use all four lanes.
    change("uint quickActors[88]", "uint quickActorsCount=88u;\nstatic const uint4 quickActors[22]")
    change("k<88u?quickActors[min(k,87u)]", "k<quickActorsCount?quickActors[min(k,87u)>>2][k&3u]")
    change("prismRows[id*24u]", "prismRows[id]", 2)
    change("prismPixel(uint row,uint x)", "prismPixel(uint row,uint x,uint id,uint y)")
    change("uint4 v=prismRows[min(row,PRISM_COUNT-1u)];", """
 uint4 v=prismRows[(id<14u?7u:id==14u?31u:55u)+y];
 if(id<14u)v.w=prismRows[id-7u].w;""")
    change("uint(max(p.x,-1-p.x)));", "uint(max(p.x,-1-p.x)),id,uint(p.y+12));")
    return bytes(packed), shader


def assemble(mode, labels, widths, markers, font, table_bytes, glyphs, *, compact=False, read_ui=None, draw_monsters=True):
    """Return shader source and b7 data. HUD modes take their font from T10."""
    if mode not in MODES:
        raise ValueError(mode)
    panel = mode in ("Head", "Feet")
    is_map = mode == "Map"
    if (draw_monsters and len(markers) != 16 * (408 + 19 * glyphs)) or table_bytes % 16 or len(font) % 16:
        raise ValueError("Artwork and descriptors do not match")
    if not draw_monsters:
        markers = b""
    load = read_ui or (lambda name: read(UI / name))
    marker_shader = load("markers.hlsli")
    defs = []
    if is_map:
        defs.extend(["#define INK_W TILE_X", "#define INK_H TILE_Y"])
        if compact and font:
            starts = font[:table_bytes]
            count = max(v & 511 for (v,) in struct.iter_unpack("<I", starts) if v != 0xffffffff) + 1
            # The desktop editor also emits 18x18 and 21x20 atlases. The
            # original stride must match before cropping their common tail.
            dims = dict(re.findall(r"#define TILE_([XY]) (\d+)u", labels))
            if dims.keys() != {"X", "Y"}:
                raise ValueError("Missing navigation glyph dimensions")
            bitmap, w, h = compact_ink(font[table_bytes:], count, int(dims["X"]), int(dims["Y"]))
            defs = [f"#define INK_W {w}u", f"#define INK_H {h}u"]
            font = starts + bitmap
        if markers and len(markers) + len(font) > 62000:
            markers, marker_shader = _compact_sprites(markers, glyphs, marker_shader)
            # Recover adaptive.edge_sizes from the same adjusted widths.
            # The BIN layout still uses its original precomputed table.
            widths = """
float reserveWidth(uint id){return runInfo(id)?6.+ceil(labelWidth(id)*.5):0.;}
float reserveHeight(uint id){return runInfo(id)?15.:0.;}
"""
        art = markers + font
        if len(art) > 4096 * 16:
            raise ValueError("图标与名称超出着色器容量，请缩短名称。")
        sampler = (load("map_font.hlsli") if font else
                   "uint4 readGroup(uint i){return 0u;} float glyphTexel(uint i){return 0.;}")
    else:
        art = markers
        sampler = load("hud_font.hlsli")
        hd_offset = table_bytes + (len(font) - table_bytes) * 4
        defs.extend([f"#define FONT_OFFSET {table_bytes}u", f"#define HD_FONT_OFFSET {hd_offset}u",
                     "#define INK_W TILE_X", "#define INK_H TILE_Y"])
    params = {
        "OMITTED": omitted_words(NAMED_BOSSES),
        "MAP": int(is_map), "PANEL": int(panel), "COMPACT": int(panel),
        "PANEL_Y": "0.347000" if mode == "Head" else "0.597000",
        "GLYPHS": glyphs, "ROWS": len(art) // 16,
        "TABLE": len(markers) // 16, "INK": (len(markers) + table_bytes) // 16,
    }
    files = ["settings", "transport", "markers", "targets", "panel" if panel else "edge"]
    sections = [marker_shader if name == "markers" else load(name + ".hlsli") for name in files]
    sections.extend([labels, *defs, load("captions.hlsli"),
                     load("panel_draw.hlsli" if panel else "pins.hlsli"),
                     load("restore.hlsli"), load("overlay.hlsl")])
    program = "\n".join(sections)
    for name, text in (("font", sampler),
                       ("hud", load("hud.hlsli")), ("widths", widths)):
        program = program.replace(f'#include "{name}.hlsli"', text)
    for name, value in params.items():
        program = program.replace(f"@{name}@", str(value))
    if "#include" in program or re.search(r"@[A-Z_]+@", program):
        raise ValueError("Unresolved shader input")
    return program, art


def source(language, mode):
    if language not in LANGUAGES:
        raise ValueError(language)
    folder = ASSETS / language
    layout = json.loads(read(folder / "layout.json"))
    return assemble(mode, read(folder / "labels.hlsli"), read(folder / "widths.hlsli"),
                    (folder / "markers.bin").read_bytes(), (folder / "labels.bin").read_bytes(),
                    layout["tableBytes"], layout["glyphs"], compact=language == "koKR")
