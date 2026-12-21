"""Keep all eight Units icons at native scale when extending the cow map."""

from hashlib import sha256
from io import BytesIO
import struct


FILES = frozenset("data/hd/global/ui/automap/units" + suffix + ".sprite"
                  for suffix in ("", ".lowend"))
# Each SpA1 frame has two pixels of padding. Only the listed rectangles
# contain artwork. Check the source before dropping any blank rows.
NATIVE = {
    (15920, 1332): "0621cc9faa98133f26c4724f4e23a50bb84bcb5e7104db5a1e679afa57e54ec9",
    (7968, 668): "532c827b4b9cc188572d41bd51abd595ba486b46f84b6bf0a7cb81f7a30af98a",
}
WIDE = {(15920, 1332): (16368, 2524), (7968, 668): (16368, 1264)}

# 804 world units on each axis * 0.8 plus space for the largest ring.
TALL = {(15920, 1332): (16368, 5536), (7968, 668): (16368, 2768)}


def _copy_icons(raw, src, dst, out):
    sw, sh = src
    dw, dh = dst
    low = sh in (668, 1264, 2768)
    width, height = (34, 17) if low else (68, 34)

    def start(w, h):
        x = w // 16 - 1 - width // 2
        y = h // 2 - (2 if low else 1) - height // 2
        return 40 + 4 * (y * w + x)

    header = bytearray(raw[:40])
    struct.pack_into("<HII", header, 6, dw // 8 - 2, dw, dh)
    struct.pack_into("<I", header, 32, dw * dh * 4)
    out.write(header)
    a, b = start(sw, sh), start(dw, dh)
    for row in range(height):
        for frame in range(8):
            i = (row * 8 + frame) * 4
            pos = a + i * (sw // 8)
            out.seek(b + i * (dw // 8))
            out.write(raw[pos:pos + width * 4])
    # Seek over the transparent area instead of allocating a second full
    # RGBA atlas in the portable builder. The final byte fixes the length.
    out.seek(40 + 4 * dw * dh - 1)
    out.write(b"\0")


def write_wide(raw, out, *, tall=False):
    size = struct.unpack_from("<II", raw, 8)
    if NATIVE.get(size) != sha256(raw).hexdigest():
        raise ValueError("Unexpected 95039 Units artwork")
    _copy_icons(raw, size, (TALL if tall else WIDE)[size], out)


def widen(raw):
    with BytesIO() as out:
        write_wide(raw, out)
        return out.getvalue()


def narrow(raw):
    size = struct.unpack_from("<II", raw, 8)
    native = next(k for k, v in (*WIDE.items(), *TALL.items()) if v == size)
    with BytesIO() as out:
        _copy_icons(raw, size, native, out)
        result = out.getvalue()
    if sha256(result).hexdigest() != NATIVE[native]:
        raise ValueError("Units icon mismatch after repacking")
    return result
