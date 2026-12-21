"""Build the 95039 Chinese Full UI from source and the existing Chinese glyphs."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from tools.display import d3dcompile, grid_link as gl  # noqa: E402

ASSETS = HERE.parent / "assets"
BASE = ASSETS / "baseline.zip"
STOCK = ROOT / "artifacts/vfx-stock-95039/native/ps_ui_p.bin"
STOCK_SHA = "4d851dfe052b22a7d09cee21d8a6b63ef3d376ed6f768d39d704abc710528b36"
GLYPHS_SHA = "70627640acaa1d8a85dc02ac1f68d214aaa7cb0324e9a5a74f84b4079dae8df2"
SPRITES = gl.SPRITE_VARIANTS
TITLE_CELLS = (4, 2, 2, 4, 3, 4, 4, 2, 3, 2, 6, 4, 3, 4, 2, 4, 4, 4, 3, 3, 3)
GLYPH_SIDE = 24
GLYPH_COUNT = 94
DESCRIPTORS = 408
ART_ROWS = DESCRIPTORS + GLYPH_COUNT * (1 + GLYPH_SIDE**2 // 32)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def variant_start(shad, index):
    p = shad.index(b"PRM[PRM[")
    return p + gl.uint(shad, p + 20) + gl.uint(shad, p + 28 + 4 * index)


def code(shad, index):
    start = variant_start(shad, index)
    return shad[start + 92 : start + gl.uint(shad, start + 24)]


def artwork(base=BASE):
    # Retain the old command-line signature. Art is independent of the data
    # archive and no longer requires a released pixel shader as input.
    from tools.display import monster_labels

    raw = (ASSETS / "glyphs.bin").read_bytes()
    return monster_labels.artwork(raw, monster_labels.DEFAULT_PROFILE)


def pack_artwork(raw):
    """Keep the sprites and exactly the 24px samples read at every map zoom."""
    if sha(raw) != GLYPHS_SHA:
        raise ValueError("Unexpected Chinese Full glyph table")
    rows = list(struct.unpack("<14892I", raw))
    # Chinese reuses 75 bitmap locations for 94 glyph IDs. Other languages
    # need independent cells or a later title can overwrite an affix.
    result = rows[:(DESCRIPTORS + GLYPH_COUNT) * 4]
    for glyph in range(GLYPH_COUNT):
        lane = (DESCRIPTORS + glyph) * 4
        first = (rows[lane] + 14**2 + 16**2 + 18**2) // 8
        result[lane] = len(result) * 8
        result.extend(rows[first:first + GLYPH_SIDE**2 // 8])
    assert len(result) == ART_ROWS * 4
    first = 16
    for title, count in enumerate(TITLE_CELLS, 1):
        lane = (DESCRIPTORS + title) * 4 + 2
        result[lane : lane + 2] = first, count
        first += count
    return result


def source():
    # D3DCompile runs without an include handler. Only expand sibling headers.
    return re.sub(
        r'^#include "([a-z_]+\.hlsli)"$',
        lambda m: (HERE / m[1]).read_text(encoding="utf-8"),
        (HERE / "full.hlsl").read_text(encoding="utf-8"),
        flags=re.MULTILINE,
    )


def link(stock, overlay, rows):
    _, declarations, _ = gl.parts(overlay)
    srvs = {op[2]: op for op in declarations if gl.opcode(op) == 88}
    if set(srvs) not in ({10, 44}, {10, 44, 48}):
        raise ValueError("Unexpected BIN UI resources")
    if any(gl.opcode(op) == 89 and op[2] == 7 and op[3] * 4 != len(rows) for op in declarations):
        raise ValueError("Expected the complete monster artwork")
    env = next(op[3] for op in declarations if gl.opcode(op) == 89 and op[2] == 10)

    def declare(raw, index):
        if index not in SPRITES:
            return raw
        version, decl, body = gl.parts(raw)
        for item in decl:
            if gl.opcode(item) == 89 and item[2] == 10:
                item[3] = max(env, item[3])
        decl.insert(next(j for j, op in enumerate(decl) if gl.opcode(op) == 88), srvs[44])
        return gl.rebuild(raw, version, decl, body)

    native = gl.repack(stock, declare)
    # grid_link lowers artwork and patches every sprite variant, including
    # the two colour transforms. A navigation-only shader never requests T48.
    result = bytearray(gl.ui(native, overlay, rows))
    required = sum(1 << slot for slot in srvs)
    for index in SPRITES:
        offset = variant_start(result, index) + 52
        (mask,) = struct.unpack_from("<Q", result, offset)
        struct.pack_into("<Q", result, offset, mask | required)
    return bytes(result)


def build(out: Path, stock: Path = STOCK, base: Path = BASE):
    native = stock.read_bytes()
    if sha(native) != STOCK_SHA:
        raise ValueError("Expected the stock 95039 ps_ui_p.bin")
    text = source()
    overlay = d3dcompile.compile_resolve(text)
    result = link(native, overlay, artwork(base))
    variants = {}
    for i in SPRITES:
        blob = code(result, i)
        _, decl, body = gl.parts(blob)
        inputs = sorted(d[2] for d in decl if gl.opcode(d) == 88)
        if inputs != [10, 44, 48] or any(
            gl.opcode(d) == 89 and d[2] == 7 for d in decl
        ):
            raise ValueError(f"Unexpected binding in UI variant {i}")
        variants[i] = dict(
            bytes=len(blob), sha256=sha(blob), instructions=len(body),
            temps=gl.temps(decl)[1],
        )
    report = dict(
        source=sha(text.encode()), stock=sha(native), shad=sha(result), variants=variants
    )
    out.mkdir(parents=True, exist_ok=True)
    for i in SPRITES:
        (out / f"ui{i}.cso").write_bytes(code(result, i))
    (out / "ps_ui_p.bin").write_bytes(result)
    (out / "build.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock", type=Path, default=STOCK)
    parser.add_argument("--base", type=Path, default=BASE, help=argparse.SUPPRESS)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.out, args.stock, args.base), indent=2))
