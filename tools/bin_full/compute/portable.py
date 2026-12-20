"""Portable editor path. Only customized edge layouts need DXIL assembly."""

from hashlib import sha256
import re
import subprocess

from scripts.wayfinder.core.shad import replace_permutation, u32

BIN = "data/hd/shaders/cs_light_bin_c.bin"
GRID = "data/hd/shaders/cs_light_grid_c.bin"
OPTIONS = b"__BIN_LAYOUT__"
SIZES = b"__BIN_SIZES__"


def caption_table(widths):
    cells = re.findall(r"(\d+)u", widths.split("};")[0])
    if len(cells) != 176:
        raise ValueError("导航标签尺寸表应有 176 项")
    return ", ".join("i32 " + v for v in cells).encode()


def specialize(template, options, sizes):
    x, y, bottom = options
    if not (10 <= x <= 100 and 10 <= y <= 100 and 0 <= bottom <= 440):
        raise ValueError("导航布局超出范围")
    if template.count(OPTIONS) != 1 or template.count(SIZES) != 1:
        raise ValueError("BIN 导航模板与编辑器版本不匹配")
    packed = str(x | (y << 8) | (bottom << 16)).encode()
    return template.replace(OPTIONS, packed).replace(SIZES, sizes)


def compile_bin(archive, s, widths, work, assets):
    """Use matching prebuilt BIN or specialize only its N layout constants."""
    full = s["monsters"]
    blob = archive.read("mod/" + BIN if full else "bin_navigation.bin")
    if s["mode"] in ("Head", "Feet"):
        return blob
    options = s["rangeX"], s["rangeY"], s["bottom"]
    sizes = caption_table(widths)
    if options == (80, 80, 240) and sizes == archive.read("bin_sizes"):
        return blob
    template = archive.read("bin_full.ll" if full else "bin_only.ll")
    (work / "bin.ll").write_bytes(specialize(template, options, sizes))
    assets = assets.resolve()
    proc = subprocess.run(
        [assets / "shader_tool.exe", "assemble", "bin.ll", "bin.dxil", assets],
        cwd=work, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=90,
    )
    if proc.returncode:
        raise RuntimeError("BIN 布局编译失败 " + proc.stderr.decode(errors="replace")[-400:])
    table = blob.index(b"PRM[PRM[")
    start = table + u32(blob, table + 20) + u32(blob, table + 28) + 92
    code = (work / "bin.dxil").read_bytes()
    return replace_permutation(blob, code, sha256(blob[start:]).hexdigest())
