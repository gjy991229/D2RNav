"""Build the 95039 Chinese Full UI from source and the existing Chinese glyphs."""

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from tools.display import d3dcompile, grid_link as gl  # noqa: E402

BASE = ROOT / "packages/D2RNav-3.1.0-zhCN-Full.zip"
STOCK = ROOT / "artifacts/vfx-stock-95039/native/ps_ui_p.bin"
STOCK_SHA = "4d851dfe052b22a7d09cee21d8a6b63ef3d376ed6f768d39d704abc710528b36"
GLYPHS_SHA = "70627640acaa1d8a85dc02ac1f68d214aaa7cb0324e9a5a74f84b4079dae8df2"
SPRITES = (1, 2, 4)
TITLE_CELLS = (4, 2, 2, 4, 3, 4, 4, 2, 3, 2, 6, 4, 3, 4, 2, 4, 4, 4, 3, 3, 3)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def variant_start(shad, index):
    p = shad.index(b"PRM[PRM[")
    return p + gl.uint(shad, p + 20) + gl.uint(shad, p + 28 + 4 * index)


def code(shad, index):
    start = variant_start(shad, index)
    return shad[start + 92 : start + gl.uint(shad, start + 24)]


def artwork(base):
    # The 3.1.0 Chinese Full shader stores 3723 uint4 rows after its constants.
    # Only reuse that artwork, not the old instructions or the old bindings.
    with zipfile.ZipFile(base) as z:
        old = z.read("D2RNav/D2RNav.mpq/data/hd/shaders/ps_ui_p.bin")
    _, decl, _ = gl.parts(code(old, 1))
    (icb,) = (op for op in decl if gl.opcode(op) == 53)
    rows = icb[-3723 * 4 :]
    if sha(gl.pack(rows)) != GLYPHS_SHA:
        raise ValueError("Unexpected Chinese Full glyph table")
    first = 16
    for title, count in enumerate(TITLE_CELLS, 1):
        lane = (408 + title) * 4 + 2
        rows[lane : lane + 2] = first, count
        first += count
    return rows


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
    (t44,) = (op for op in declarations if gl.opcode(op) == 88 and op[2] == 44)

    def declare(raw, index):
        if index not in SPRITES:
            return raw
        version, decl, body = gl.parts(raw)
        for item in decl:
            if gl.opcode(item) == 89 and item[2] == 10:
                item[3] = max(87, item[3])
        decl.insert(next(j for j, op in enumerate(decl) if gl.opcode(op) == 88), t44)
        return gl.rebuild(raw, version, decl, body)

    native = gl.repack(stock, declare)
    # Older grid_link only patches sprite 1. Reuse the linked prefix and the
    # lowered artwork declarations, keeping each sprite's own native tail.
    v, decl, ops = gl.parts(code(gl.ui(native, overlay, rows), 1))
    _, _, tail = gl.parts(code(native, 1))
    if not tail or ops[-len(tail) :] != tail:
        raise ValueError("Unexpected native UI tail")
    prefix = ops[: -len(tail)]
    # Packed artwork, SV_Position, temporary count and the Grid SRV (t48).
    extra = [
        d for d in decl
        if gl.opcode(d) in (53, 100, 104) or (gl.opcode(d) == 88 and d[2] == 48)
    ]

    def patch(raw, index):
        if index not in SPRITES:
            return raw
        version, merged, body = gl.merge(raw, (v, extra, prefix))
        return gl.rebuild(raw, version, merged, prefix + body)

    result = bytearray(gl.repack(native, patch))
    for index in SPRITES:
        offset = variant_start(result, index) + 52
        (mask,) = struct.unpack_from("<Q", result, offset)
        struct.pack_into("<Q", result, offset, mask | (1 << 44) | (1 << 48))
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
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.out, args.stock, args.base), indent=2))
