"""Pixel-only Map and HUD programs for the stock 95039 player quad."""

from pathlib import Path
import json
import re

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
    art = markers
    defs = []
    if is_map:
        defs.extend(["#define INK_W TILE_X", "#define INK_H TILE_Y"])
        if compact:
            import struct
            starts = font[:table_bytes]
            count = max(v & 511 for (v,) in struct.iter_unpack("<I", starts) if v != 0xffffffff) + 1
            bitmap, w, h = compact_ink(font[table_bytes:], count, 22, 24)
            defs = [f"#define INK_W {w}u", f"#define INK_H {h}u"]
            font = starts + bitmap
        art += font
    else:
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
    load = read_ui or (lambda name: read(UI / name))
    files = ["settings", "transport", "markers", "targets", "panel" if panel else "edge"]
    sections = [load(name + ".hlsli") for name in files]
    sections.extend([labels, *defs, load("captions.hlsli"),
                     load("panel_draw.hlsli" if panel else "pins.hlsli"),
                     load("restore.hlsli"), load("overlay.hlsl")])
    program = "\n".join(sections)
    for name, text in (("font", load("map_font.hlsli" if is_map else "hud_font.hlsli")),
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
