"""SM5 linking for D2RNav. Preserve original resource headers and native draw instructions."""

import ctypes
import struct
from copy import deepcopy


def uint(raw, offset):
    return struct.unpack_from("<I", raw, offset)[0]


def pack(words):
    return struct.pack(f"<{len(words)}I", *words)


def checksum(blob):
    payload = bytes(blob[20:])
    n = len(payload)
    tail = n % 64
    end = n - tail
    low = pack([n * 8])
    high = pack([n * 2 + 1])
    data = (
        payload + b"\x80" + bytes(63 - tail) + low + bytes(56) + high
        if tail >= 56
        else payload[:end] + low + payload[end:] + b"\x80" + bytes(55 - tail) + high
    )
    ctx = ctypes.create_string_buffer(128)
    api = ctypes.windll.ntdll
    api.MD5Init(ctx)
    api.MD5Update(ctx, data, len(data))
    return ctx.raw[8:24]


def chunks(raw):
    for pos in struct.unpack_from(f"<{uint(raw, 28)}I", raw, 32):
        yield raw[pos : pos + 4], raw[pos + 8 : pos + 8 + uint(raw, pos + 4)]


def opcode(op):
    return op[0] & 2047


def parts(blob):
    code = dict(chunks(blob))[b"SHEX"]
    w = struct.unpack(f"<{len(code) // 4}I", code)
    assert len(w) == w[1]
    i = 2
    decl, ops = [], []
    while i < len(w):
        op = w[i] & 2047
        n = w[i + 1] if op == 53 else (w[i] >> 24) & 127
        assert n and i + n <= len(w)
        target = (
            decl
            if not ops and (op == 53 or 88 <= op <= 106 or 143 <= op <= 162)
            else ops
        )
        target.append(list(w[i : i + n]))
        i += n
    return w[0], decl, ops


def rebuild(blob, ver, d, ops):
    tokens = [v for op in d + ops for v in op]
    out = bytearray(blob[:32] + bytes(4 * uint(blob, 28)))
    for j, (kind, data) in enumerate(chunks(blob)):
        if kind == b"SHEX":
            data = pack([ver, len(tokens) + 2] + tokens)
        struct.pack_into("<I", out, 32 + j * 4, len(out))
        out.extend(kind + pack([len(data)]) + data)
    struct.pack_into("<I", out, 24, len(out))
    out[4:20] = checksum(out)
    return bytes(out)


def repack(blob, transform):
    p = blob.index(b"PRM[PRM[")
    start = p + uint(blob, p + 20)
    out = bytearray(blob[:start])
    for i in range(uint(blob, p + 8)):
        offset = p + 28 + 4 * i
        at = start + uint(blob, offset)
        header = bytearray(blob[at : at + 92])
        raw = blob[at + 92 : at + uint(header, 24)]
        code = transform(raw, i)
        for k in (12, 24, 84):
            struct.pack_into("<I", header, k, uint(header, k) + len(code) - len(raw))
        struct.pack_into("<I", out, offset, len(out) - start)
        out.extend(header + code)
    for k in (0, p - 28, p):
        struct.pack_into("<I", out, k + 24, len(out) - k)
    return bytes(out)


def temps(d):
    return next(op for op in d if opcode(op) == 104)


def merge(native, overlay):
    ver, d, ops = parts(native)
    assert ver == overlay[0]
    for item in overlay[1]:
        op = opcode(item)
        if op == 53:
            assert not any(opcode(v) == 53 for v in d)
            d.insert(1, item)
        elif op == 105:
            d.append(item)
        elif op == 104:
            temps(d)[1] = max(temps(d)[1], item[1])
        elif op == 88 and item[2] == 48:
            d.insert(next(j for j, x in enumerate(d) if opcode(x) == 98), item)
        elif op != 106:
            assert any(
                opcode(v) == op
                and v[2] == item[2]
                and (v[1] & item[1] & 240) == (item[1] & 240)
                and (op != 89 or v[3] >= item[3])
                for v in d
            ), item
    return ver, d, ops


def redirect(ops, reg):
    result = deepcopy(ops)
    for op in result:
        if len(op) > 2 and op[1] & 0xFFFFFF0F == 0x102002:
            assert op[2] == 0
            op[1] -= 0x2000
            op[2] = reg
    return result


def compose(original, code):
    overlay = parts(code)
    ops = overlay[2]
    assert sum(opcode(op) == 62 for op in ops) == 1

    def patch(raw, i):
        v, d, body = merge(raw, overlay)
        assert body[-3][1:3] == [0x102072, 0] and body[-2][1:3] == [0x102082, 0]
        ink = temps(d)[1]
        scene = ink + 1
        temps(d)[1] += 2
        instructions = (
            redirect(ops[:-1], ink)
            + redirect(body[:-2], scene)
            + [
                [
                    0x08000000,
                    0x100082,
                    scene,
                    0x4001,
                    0x3F800000,
                    0x8010003A,
                    0x41,
                    ink,
                ],
                [
                    0x09000032,
                    0x102072,
                    0,
                    0x100246,
                    scene,
                    0x100FF6,
                    scene,
                    0x100246,
                    ink,
                ],
            ]
            + body[-2:]
        )
        return rebuild(raw, v, d, instructions)

    return repack(original, patch)


def ui(original, code, art):
    v, decl, ops = parts(code)
    has_art = any(opcode(x) == 89 and x[2] == 7 for x in decl)
    if has_art:
        decl = [x for x in decl if not (opcode(x) == 89 and x[2] == 7)]
        old = next((x for x in decl if opcode(x) == 53), None)
        if old is None:
            old = [6197, 2]
            decl.insert(1, old)
        offset = (len(old) - 2) // 4
        if offset + len(art) // 4 > 4096:
            raise ValueError("图标与名称超出着色器容量，请缩短名称。")
        old.extend(art)
        old[1] = len(old)
        for op in ops:
            for i in range(len(op) - 2, 0, -1):
                k = op[i]
                if (
                    k & 0xFFFFF000 not in (0x4208000, 0x6208000, 0x208000)
                    or op[i + 1] != 7
                ):
                    continue
                if k & 0xFFFFF000 == 0x208000:
                    op[i] = (k & 4095) | 0x109000
                    op[i + 1] = offset + op.pop(i + 2)
                    op[0] -= 1 << 24
                else:
                    op[i] = (k & 4095) | 0xD09000
                    op[i + 1] = offset
                    if k & 0xFFFFF000 == 0x6208000:
                        op[i + 1] += op.pop(i + 2)
                        op[0] -= 1 << 24
    sentinel = struct.unpack("<I", struct.pack("<f", 12345.625))[0]
    end = next(j for j, op in enumerate(ops) if sentinel in op)
    assert all(sentinel in op for op in ops[end:-1])

    def patch(raw, i):
        if i != 1:
            return raw
        version, d, body = merge(raw, (v, decl, ops))
        return rebuild(raw, version, d, ops[:end] + body)

    return repack(original, patch)
