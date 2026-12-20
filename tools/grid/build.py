"""Build a single Grid dispatch from the two pinned solvers."""

import io
import re
import subprocess as sp
import zipfile
from pathlib import Path

from scripts.wayfinder.core import build as nav

root = nav.SOURCE.parents[2]
mw = root.parent / "MonsterWatchPrism"
hd = root.parent / "D2rHub/artifacts/WayfinderHD13"
out = root / "artifacts/grid"
sdk = nav.SDK
out.mkdir(parents=True, exist_ok=True)
here = Path(__file__).parent


def write(name, data):
    (out / name).write_text(data, encoding="utf8")


def sources():
    inputs = ("src/radius/map_grid.hlsl", "src/radius/find.hlsl",
              "src/radius/pulse.hlsli", "src/palette.hlsli")
    blob = sp.check_output(["git", "-C", mw, "archive", "--format=zip", "7514ad1", *inputs])
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for name in inputs:
            (out / Path(name).name).write_bytes(z.read(name))
    write("nav_targets.hlsli", nav.targets())
    core = nav.SOURCE

    def read(name):
        return (core / name).read_text(encoding="utf8")

    kernel = read("kernel.hlsl").replace(
        '#include "bindings.hlsli"',
        read("bindings.hlsli").split("#ifdef NAV_DIRECT")[1].split("#endif")[0],
    )
    kernel = kernel.replace(
        '#include "map/choose.hlsli"',
        read("map/choose.hlsli").replace("sites.hlsli", "map/sites.hlsli"),
    )
    for name in [
        "seed/invert.hlsli",
        "map/sites.hlsli",
        "frame.hlsli",
        "locate.hlsli",
        "seed/dispatch.hlsli",
    ]:
        code = read(name).replace("cells[961]", "cells[1024]")
        if name == "locate.hlsli":
            code = re.sub(
                r" if\(!fresh\)\{.*?\n \}\n", "", code, count=1, flags=re.DOTALL
            )
            code = re.sub(
                r" LOOP for\(uint j=1;j<4;j\+\+\).*?\n \}\n", "", code, flags=re.DOTALL
            )
        if name == "seed/dispatch.hlsli":
            code = (
                "void navigate(uint lane){\n uint entries; lights.GetDimensions(entries);\n uint total="
                + code.split("uint total=", 1)[1]
            )
            code = re.sub(
                r"       // Old shadow.*?bins\[s\].words\[255\]=0;",
                "",
                code,
                flags=re.DOTALL,
            )
        code = re.sub(r"bins\[0\].words\[([^\]]+)\]", r"stateWords[\1-216]", code)
        kernel = kernel.replace('#include "' + name + '"', code)
    kernel = kernel.replace('#include "seed/scan.hlsli"', read("seed/scan.hlsli"))
    kernel = (
        kernel.replace("lights[k+1].w", "lamp(k).w")
        .replace("lights[a+1].w", "lamp(a).w")
        .replace(
            "lights[lightOffset(landmarkIndex&65535)+1].w",
            "lamp(lightOffset(landmarkIndex&65535)).w",
        )
    )
    kernel = kernel.replace(
        "uint total=layout[2].y+layout[3].x;",
        """uint total=layout[2].y+layout[3].x;
 if(tail.y<=2047&&tail.z<=1024&&tail.x+3*tail.y+4*tail.z==entries&&lightOffsetFrontEnd()<=tail.x)
   total+=tail.y+tail.z;""",
    )
    write("nav.hlsli", kernel)
    mg = (out / "map_grid.hlsl").read_text().split('#include "find.hlsl"')[0]
    write("common.hlsli", mg.replace("cam[13]", "cam[38]"))
    code = (out / "find.hlsl").read_text()
    code = code.replace(
        "groupshared uint voted[2048], link[2048], hashHeads[1024], lamps[1024];",
        "groupshared uint arena[5120];",
    )
    for a, k in [("voted", 0), ("link", 2048), ("hashHeads", 4096)]:
        code = code.replace(a + "[", f"arena[{k}+")
    code = code.replace("lamps[", "cells[")
    code = code.replace("+=32u", "+=128u").replace("+=32)", "+=128)")
    code = code.replace("ai<8", "ai<2").replace("ai*32+lane", "ai*128+lane")
    code = code.replace(" picks[lane]=NIL;", " if(lane<32){picks[lane]=NIL;").replace(
        "uncertain[32u+lane]=0;", "uncertain[32u+lane]=0;}"
    )
    code = code.replace(
        "if(picks[lane]!=NIL)", "if(lane<32 && picks[lane&31]!=NIL)"
    ).replace("arena[2048+480+lane]=total;", "if(lane<30)arena[2048+480+lane]=total;")
    code = code.replace(
        "pulseRadius(c.w)?64u+uint(c.w-128.625):sig",
        "(c.w>=323.625 && c.w<=514.625 && frac(c.w)==.625)?224u+uint(c.w-323.625):((c.w>=515.625 && c.w<=517.625 && frac(c.w)==.625)?84u+uint(c.w-515.625):sig)",
    )
    # Prism's standalone path keeps a second copy of exact matches while
    # reconciling two tables. The merged path can reuse that scratch for ages.
    patches = (
        ("|(exact?((mark&16383u)<<14):0x40000000u)", ""),
        ("void solve(uint lane){", '#include "affix_history.hlsli"\nvoid solve(uint lane){'),
        (
            "#ifdef MAP_OVERLAY\n [loop]for(uint k=lane;k<896;",
            """#ifdef MAP_OVERLAY
 if(totalN<=1024u&&n<=2048u)restoreAffixes(lane,n,player);
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint k=lane;k<896;""",
        ),
        (
            "RESULT(192+lane)=profiles[lane];",
            """RESULT(192+lane)=profiles[lane];
  saveAffix(lane,uv,profiles[lane],spans[lane],player);""",
        ),
        (
            "RESULT(231)=env[49].z;",
            """RESULT(231)=env[49].z;
 uint2 historyPlayer=asuint(worldXZ(player));
 RESULT(147)=historyMarker;
 RESULT(148)=historyPlayer.x;RESULT(149)=historyPlayer.y;""",
        ),
    )
    for old, new in patches:
        if code.count(old) != 1:
            raise ValueError("Unexpected Prism snapshot hook " + old)
        code = code.replace(old, new)
    write("monster.hlsli", code.replace("center", "heroIndex"))


def compile_grid(cache=True, radius=0.8, nav_only=False):
    sources()
    dxc = sdk / "dxc.exe"
    args = [
        dxc,
        "-T",
        "cs_6_0",
        "-E",
        "main",
        "-HV",
        "2018",
        "-O3",
        "-Vd",
        "-Wno-for-redefinition",
        "-DNAV_DIRECT=1",
    ]
    args.append("-DCACHE_CELLS=" + str(738 if cache else 0))
    if nav_only:
        args.append("-DNAV_ONLY=1")
    if cache:
        from .graphics import RENDER, adaptive, labels, layout

        args += ["-DCACHE_LAYOUT=1", f"-DRANGE_FACTOR={radius}"]
        ps = layout().split("float4 renderPins")[0]
        ps = ps.replace(
            "float2 size) {",
            "float2 size,float2 units,uint viewID,float2 fullView,float reserve) {",
        )
        ps = (
            ps.replace("MINI_MAP", "(viewID!=0)")
            .replace("limit/RANGE_FACTOR", "fullView")
            .replace("BOTTOM_RESERVE", "reserve")
        )
        ps = ps.replace("WORKSPACE[", "WORKSPACE[16*viewID+")

        def remap(t):
            return re.sub(r"bins\[0\].words\[([^\]]+)\]", r"stateWords[\1-216]", t)

        write("offset_grid.hlsli", remap((RENDER / "offset.hlsli").read_text()))
        write("placement_grid.hlsli", "#define MU_PUBLISH\n" + remap(ps))
        write(
            "widths.hlsli",
            adaptive.edge_sizes(labels(), {"font": "yahei", "fontSize": 21}),
        )
    for folder in [
        out,
        nav.SOURCE,
        nav.SOURCE / "map",
        nav.SOURCE / "seed",
        nav.SOURCE.parent,
    ]:
        args += ["-I", folder]
    sp.run(args + ["-Fo", "raw.dxil", here / "grid.hlsl"], cwd=out, check=True)
    write("raw.ll", sp.check_output([dxc, "-dumpbin", out / "raw.dxil"]).decode())


def link(radius=0.8, bottom=240, vertical=None, nav_only=False):
    mod = nav.extended_product((out / "raw.ll").read_text().replace("\n\n", "\n"))
    # Exclusive group branches, so the navigation table and monster hash never coexist.
    lookup = re.search(
        r'^(@"[^"]*\?lookup[^"]*") = .*global \[4608 x i32\].*$', mod, re.MULTILINE
    )
    arena = re.search(
        r'^(@"[^"]*\?arena[^"]*") = .*global \[5120 x i32\]', mod, re.MULTILINE
    )
    if nav_only:
        assert arena is None and lookup is not None
    else:
        mod = (
            mod.replace(lookup[0], "")
            .replace(lookup[1], arena[1])
            .replace("[4608 x i32]", "[5120 x i32]")
        )
    native = (out / "f.ll").read_text()
    body = native.split("define void @main() {")[1].split("\n}")[0]

    def handle(m):
        start, kind, slot = m.groups()
        return (
            start
            + str(
                {1: {4: 1, 5: 2, 6: 3, 7: 0}, 2: {10: 2, 3: 0, 2: 3}, 0: {8: 0}}[
                    int(kind)
                ][int(slot)]
            )
            + ", i32 "
            + slot
        )

    body = re.sub(r"(createHandle\(i32 57, i8 (\d), i32 )\d, i32 (\d+)", handle, body)
    body = re.sub(
        r"call i32 @dx.op.threadId.i32\(i32 93, i32 (\d)\)",
        lambda m: "add i32 0, %" + "xyz"[int(m[1])],
        body,
    )
    pat = r"  call void @dx.op.textureStore.f32\(i32 67, %dx.types.Handle %4, .*?, float (\S+), i8 15\)"
    store = re.search(pat, body)
    body = body.replace(
        store[0],
        "  %keep = fcmp oeq float %w, 1.2345625e+04\n  %alpha = select i1 %keep, float "
        + store[1]
        + ", float %w\n"
        + store[0].replace(store[1], "%alpha"),
    )
    stub = re.search(
        r"define internal fastcc void [^\n]+lighting[^\n]+\{(.*?)\n\}", mod, re.DOTALL
    )
    mod = mod[: stub.start(1)] + body + mod[stub.end(1) :]
    decl = []
    for line in native.splitlines():
        if (
            line.startswith("declare ")
            and line.split("(")[0] not in mod
            and "tempReg" not in line
            and "threadId" not in line
        ):
            decl.append(line.split(" #")[0])
    mod = mod.replace(
        "define void @main() {", "\n".join(decl) + "\ndefine void @main() {"
    )
    if "navOptions" in mod:
        x = round(radius * 100)
        y = x if vertical is None else vertical
        assert 10 <= x <= 100 and 10 <= y <= 100 and 0 <= bottom <= 440
        key = "  %1 = xor i32 %nonce, 877733906\n  ret i32 %1"
        assert mod.count(key) == 1
        mod = mod.replace(key, "  ret i32 __NAVWATCH_OPTIONS__")
        write("nav_only.ll" if nav_only else "settings.ll", mod)
        mod = mod.replace("__NAVWATCH_OPTIONS__", str(x | (y << 8) | (bottom << 16)))
    write("grid.ll", mod)
    sp.run(
        [hd / "shader_tool.exe", "assemble", "grid.ll", "grid.dxil", sdk],
        cwd=out,
        check=True,
    )
    print("Grid", (out / "grid.dxil").stat().st_size, "bytes")


def build_grid(cache=True, radius=0.8, bottom=240, vertical=None, nav_only=False):
    compile_grid(cache, radius, nav_only)
    link(radius, bottom, vertical, nav_only)
    dest = out / ("nav_only.dxil" if nav_only else "cached.dxil" if cache else "direct.dxil")
    dest.write_bytes((out / "grid.dxil").read_bytes())


if __name__ == "__main__":
    build_grid(False)
    build_grid()
