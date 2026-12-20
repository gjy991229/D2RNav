"""Prepare the editor's prelinked BIN templates and static compute programs."""

from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from . import build, lighting, portable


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
    sizes = portable.caption_table((build.HERE / "nav/widths.hlsli").read_text())
    z.writestr("bin_sizes", sizes)
    result = {}
    with (
        TemporaryDirectory(dir=work) as folder,
        ZipFile(build.HERE.parent / "assets/lighting.zip") as filters,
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
            if stage == "grid":
                z.writestr("grid_navigation.bin", navigation_grid(stock, ir, sdk, assembler, tmp))
                continue
            z.writestr("bin_navigation.bin", build.compile_stage(*args, nav_only=True)[0])
            for only, filename in [(False, "bin_full.ll"), (True, "bin_only.ll")]:
                _, linked = build.stage_ir(stage, ir, sdk, tmp, nav_only=only, template=True)
                z.writestr(filename, layout_template(linked, sizes))
    return result
