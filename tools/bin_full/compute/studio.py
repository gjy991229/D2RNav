"""Prepare the editor's prelinked BIN templates and static compute programs."""

from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.pixel.compute import build
from . import lighting, portable


def layout_template(ir, sizes):
    # Match the single UMin with the distinctive bound in nav/layout.hlsli.
    # The shipping program never reads a dynamic option from game memory.
    ir, n = re.subn(
        rb"call i32 @dx\.op\.binary\.i32\(i32 40, i32 %\d+, i32 877733906\)",
        b"add i32 0, " + portable.OPTIONS,
        ir.encode(),
    )
    lighting.require(n == 1 and ir.count(sizes) == 1, "BIN layout constants changed")
    return ir.replace(sizes, portable.SIZES)


def monster_template(ir):
    sizes = b", ".join(f"i32 {n}".encode() for n in ([6, 5, 4, 3, 2, 1]*3 + [4, 5, 6]))
    ir, n = re.subn(
        rb"call i32 @dx\.op\.binary\.i32\(i32 40, i32 %\d+, i32 877733907\)",
        b"add i32 0, " + portable.COW, ir,
    )
    # One switch per solver. BIN also checks its empty front list.
    lighting.require(n in (1, 2) and ir.count(sizes) == 1 and b"877733907" not in ir,
                     "Monster template constants changed")
    return ir.replace(sizes, portable.TITLES)


def navigation_grid(stock, native, sdk, assembler, work):
    src, dst = work / "nav_grid.ll", work / "nav_grid.dxil"
    src.write_text(lighting.navigation_grid(native), encoding="utf-8")
    subprocess.run([assembler, "assemble", src, dst, sdk], cwd=work, check=True)
    final = build.dump(sdk / "dxc.exe", dst)
    lighting.validate(final)
    lighting.require(
        lighting.resources(final) == lighting.resources(native)
        and "!{i32 8, i32 1, i32 8}" in final
        and final.count("call void @dx.op.textureStore.f32(") == 4,
        "Navigation Grid contract changed",
    )
    code = dst.read_bytes()
    build.core.feature_mask(code)
    return build.envelope("grid", stock, code, extra_buffers=0)


def bundle(z, native, assembler, work, sdk=build.core.SDK):
    """Write navigation variants and templates. Caller owns the mod/ entries."""
    sdk, assembler, native, work = (Path(p).resolve() for p in (sdk, assembler, native, work))
    lighting.checked(assembler, build.core.FROZEN["shader_tool.exe"])
    work.mkdir(parents=True, exist_ok=True)
    sizes = portable.caption_table((build.HERE.parent / "assets/zhCN/widths.hlsli").read_text())
    z.writestr("bin_sizes", sizes)
    result = {}
    with (
        TemporaryDirectory(dir=work) as folder,
        ZipFile(Path(__file__).resolve().parent.parent / "assets/lighting.zip") as filters,
    ):
        tmp = Path(folder)
        for stage, key in (("bin", portable.BIN), ("grid", portable.GRID)):
            stock = lighting.checked(native / Path(key).name, build.NATIVE[stage])
            name, digest = build.FILTERS[stage]
            path = tmp / name
            path.write_bytes(filters.read(name))
            ir = lighting.checked(path, digest).decode().replace("\r", "")
            args = stage, stock, ir, sdk, assembler, tmp
            result[key] = bytes(build.compile_stage(*args)[0])
            for language in ("enUS", "koKR"):
                code = build.compile_stage(*args, language=language)[0]
                z.writestr(f"pixel/{language}/{Path(key).name}", code)
            if stage == "grid":
                z.writestr("grid_navigation.bin", navigation_grid(stock, ir, sdk, assembler, tmp))
                _, linked = build.stage_ir(stage, ir, sdk, tmp, template=True)
                z.writestr("grid_full.ll", monster_template(linked.encode()))
                continue
            z.writestr("bin_navigation.bin", build.compile_stage(*args, nav_only=True)[0])
            for only, filename in [(False, "bin_full.ll"), (True, "bin_only.ll")]:
                _, linked = build.stage_ir(stage, ir, sdk, tmp, nav_only=only, template=True)
                template = layout_template(linked, sizes)
                z.writestr(filename, template if only else monster_template(template))
    return result
