"""Preserve native sprite tint and UVs while linking the four-input geometry ABI."""

import struct
import subprocess
from pathlib import Path

from tools.bin_full.ui.build import code, variant_start
from tools.display import d3dcompile, grid_link as gl
from tools.display.grid_link import opcode, parts

SPRITES = (1, 2, 4)


def _native_patch(restore):
    """Only the two-texture shaders need horizontal texel-boundary recovery."""
    plain = _compile_native_patch(restore)
    dual = _compile_native_patch("#define DUAL_TEXTURE_UI 1\n" + restore)

    def patch(raw, index):
        return (dual if index in (5, 6) else plain)(raw, index)
    return patch


def _compile_native_patch(restore):
    """Compile a resource-free UV prologue for the stock shaders."""
    shader = d3dcompile.compile_resolve(restore + """
float2 main(float4 position:SV_Position, float4 plane:TEXCOORD0,
            nointerpolation float4 box:TEXCOORD1, float4 frame:TEXCOORD2):SV_Target{
    return nativeUV(plane,box,frame);
}
""")
    signature = dict(gl.chunks(shader))[b"ISGN"]
    version, decl, ops = parts(shader)
    inputs = [x for x in decl if opcode(x) == 98]
    # The compiler may write the two coordinates in separate branches.
    # Redirect every o0 write and retain its original component mask.
    writes = [i for i, op in enumerate(ops)
              if len(op) >= 3 and op[1] & 0xfffff000 == 0x102000]
    if ([x[2] for x in inputs] != [1, 2, 3] or
            not writes or gl.uint(signature, 0) != 4 or
            any(ops[i][1] not in (0x102012, 0x102022, 0x102032) or ops[i][2] != 0
                for i in writes) or
            any(opcode(x) not in (106, 98, 101, 104) for x in decl) or
            opcode(ops[-1]) != 62 or any(opcode(x) in (62, 63) for x in ops[:-1])):
        raise ValueError("Unexpected native UV prologue")

    def patch(raw, index):
        ver, d, body = parts(raw)
        if ver != version:
            raise ValueError("Incompatible UI shader model")
        # Preserve all native declarations other than the old UV input.
        d = [x for x in d if opcode(x) != 98]
        slot = next(j for j, x in enumerate(d) if opcode(x) == 101)
        d[slot:slot] = inputs
        scratch = max(gl.temps(d)[1], gl.temps(decl)[1])
        gl.temps(d)[1] = scratch + 1
        prefix = [op.copy() for op in ops[:-1]]
        for i in writes:  # OUTPUT -> TEMP
            prefix[i][1] -= 0x2000
            prefix[i][2] = scratch
        # Stock 95039 uses v1.xy before coordinate transforms in PS 5 and 6.
        # Redirect those reads, never the derived sample coordinates.
        reads = 0
        for op in body:
            for j in range(1, len(op)-1):
                if op[j] & 0xfffff000 == 0x101000 and op[j+1] == 1:
                    op[j] -= 0x1000  # INPUT -> TEMP, retaining the swizzle
                    op[j+1] = scratch
                    reads += 1
        if reads != {0: 0, 3: 1, 5: 3, 6: 2}[index]:
            raise ValueError(f"Unexpected UV reads in PS {index}")
        return gl.rebuild(_signature(raw, signature), ver, d, prefix + body)
    return patch


def _signature(raw, signature):
    # Stock v0 is SV_Position. The remaining three registers must agree
    # with geometry.hlsl, including the flat box and the original UV.
    chunks = list(gl.chunks(raw))
    out = bytearray(raw[:32 + 4 * len(chunks)])
    for index, (kind, blob) in enumerate(chunks):
        if kind == b"ISGN":
            blob = signature
        struct.pack_into("<I", out, 32 + index * 4, len(out))
        out.extend(kind + gl.pack([len(blob)]) + blob)
    struct.pack_into("<I", out, 24, len(out))
    return out


def _merge(original, code, art, native_patch):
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
    if ops[end][1] != 0x1020C2 or not all(sentinel in op for op in ops[end:-1]):
        raise ValueError("Missing native UV continuation")
    signature = dict(gl.chunks(code))[b"ISGN"]
    inputs = [x for x in decl if opcode(x) == 98 and x[2] >= 1]
    if gl.uint(signature, 0) != 4 or [x[2] for x in inputs] != [1, 2, 3]:
        raise ValueError("Expected SV_Position and TEXCOORD0..2")

    def patch(raw, index):
        if index not in SPRITES:
            return native_patch(raw, index)
        version, d, body = gl.merge(raw, (v, [x for x in decl if x not in inputs], ops))
        slot = next(j for j, x in enumerate(d) if opcode(x) == 98 and x[2] == 1)
        d[slot:slot+1] = inputs
        # The overlay returns corrected UV in xy and a sentinel in zw.
        # Feed the original sample via a scratch register, never the output.
        move = ops[end - 1].copy()
        if move[0] not in (0x5080036, 0x5000036) or move[1:3] != [0x102032, 0]:
            raise ValueError("Unexpected native UV move")
        scratch = gl.temps(d)[1]
        gl.temps(d)[1] += 1
        move[1:3] = [0x100032, scratch]
        sample, = [op for op in body if opcode(op) == 69
                   and op[5:9] == [0x101046, 1, 0x107E46, 10]]
        sample[5:7] = [0x100046, scratch]
        return gl.rebuild(_signature(raw, signature), version, d, ops[:end-1] + [move] + body)

    return gl.repack(original, patch)


def link(stock, overlay, rows, restore):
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
    result = bytearray(_merge(native, overlay, rows, _native_patch(restore)))
    required = sum(1 << slot for slot in srvs)
    for index in SPRITES:
        offset = variant_start(result, index) + 52
        (mask,) = struct.unpack_from("<Q", result, offset)
        struct.pack_into("<Q", result, offset, mask | required)
    return bytes(result)


def compile_package(native, overlay, artwork, assembler, work, *, restore=None):
    """Restore native geometry in all seven PS; only RGBA sprites get navigation."""
    if restore is None:
        restore = (Path(__file__).parent / "ui/restore.hlsli").read_text(encoding="utf8")
    rows = list(struct.unpack(f"<{len(artwork) // 4}I", artwork))
    shad = link(native, overlay, rows, restore)

    def convert(raw, index):
        source = work / f"original{index}.cso"
        dest = work / f"ui{index}.cso"
        source.write_bytes(raw)
        subprocess.run([assembler, "convert", source, dest, work], cwd=work, check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=90)
        binary = dest.read_bytes()
        if b"DXIL" not in dict(gl.chunks(binary)):
            raise ValueError(f"Invalid UI program {index}")
        return binary

    result = gl.repack(shad, convert)
    for i in range(7):
        if code(result, i) != (work / f"ui{i}.cso").read_bytes():
            raise ValueError(f"UI permutation mismatch {i}")
    return result
