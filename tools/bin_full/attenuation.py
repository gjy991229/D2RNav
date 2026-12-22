"""Attach the M/N transport to the native 95039 global attenuation pixel shader."""

from hashlib import sha256
from pathlib import Path

from tools.display import d3dcompile, grid_link as link

SOURCE = Path(__file__).with_suffix(".hlsl")
NAME = "ps_global_attenuation_p.bin"
STOCK_SHA = "a0cf2b3c63e45b569d4335fabe41c065908e56b5d298091c37221aba3aec4fb7"


def build(stock: Path, *, navigation_only=False, source=None) -> bytes:
    original = stock.read_bytes()
    if sha256(original).hexdigest() != STOCK_SHA:
        raise ValueError(f"Unexpected 95039 stock shader: {stock}")
    code = (source or SOURCE).read_text(encoding="utf-8")
    if navigation_only:
        code = "#define NAV_ONLY 1\n" + code
    helper = d3dcompile.compile_resolve(code)
    version, decl, body = link.parts(helper)
    op = link.opcode

    def patch(raw, index):
        v, _, native = link.parts(raw)
        # Keep the native calculation intact. Only redirect the final multiply
        # to a spare register, which supplies the helper's scalar input v1.x.
        assert index == 0 and v == version
        assert native[-2] == [0x07000038, 0x102012, 0, 0x10000A, 0, 0x10001A, 0]
        assert op(native[-1]) == 62 and all(op(t) not in (62, 63) for t in native[:-1])
        assert all(op(t) in (106, 89, 162, 98, 100, 101, 104) for t in decl)
        assert [t for t in decl if op(t) == 98] == [[0x03001062, 0x1010D2, 1]]
        overlay = (version, [t for t in decl if op(t) != 98], body)
        v, declarations, native = link.merge(raw, overlay)
        temps = link.temps(declarations)
        spare = temps[1]
        temps[1] += 1
        native[-2][1:3] = [0x100012, spare]
        references = 0
        for token in body:
            for j in range(1, len(token) - 1):
                if token[j] & 0x000FF000 != 0x1000 or token[j + 1] != 1:
                    continue
                # FXC can select v1.z/w directly or replicate as .zzzz/.wwww.
                if token[j] in (0x10102A, 0x10103A, 0x101AA6, 0x101FF6):
                    continue
                assert token[j] in (0x10100A, 0x101006)
                token[j] -= 0x1000
                token[j + 1] = spare
                references += 1
        assert references
        return link.rebuild(raw, v, declarations, native[:-1] + body)

    return link.repack(original, patch)
