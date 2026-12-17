"""Compile navigation over native Compose. Keep native alpha and premultiplied ink."""

import re
import sys
from pathlib import Path

from tools.nav_graphics import DISPLAY, RENDER, WAYPOINT, WF, adaptive, labels

from .build import hd, out, sdk, sp
from .prepare import release

sys.path.insert(0, str(release))
from tools_dx import L


def layout():
    s = (RENDER / "edge/placement.hlsli").read_text()
    s = s.replace(
        "out uint4 fallbackScratch", "float2 units, out uint4 fallbackScratch"
    )
    s = s.replace(
        "float2 limit=min(float2(.24,.255)*size-16.,float2(428.,253.));",
        "float2 limit=size;",
    )
    s = s.replace("isometric(v)*3.2", "float2(v.x-v.y,v.x+v.y)*units")
    s = s.replace(
        "float2 limit=size;",
        """float2 limit=size;
    float2 viewport=MINI_MAP?limit:limit/RANGE_FACTOR;
    float bottom=MINI_MAP?limit.y:min(limit.y,540.-BOTTOM_RESERVE);""",
    )
    s = s.replace("abs(d.y)/limit.y", "abs(d.y)/(d.y>0?bottom:limit.y)")
    s = s.replace(
        "bool pin=ratio<=1.;", "bool pin=MINI_MAP?ratio<=1.:all(abs(d)<viewport);"
    )
    s = s.replace("float2 m=d/max", "float2 m=pin?d:d/max")
    s = s.replace("float2 safe=limit-", "float2 safe=(pin?viewport:limit)-")
    s = s.replace(
        "float2 centre;",
        """float lower=min(safe.y,bottom-halfH-2.);
        float2 edgeBounds=float2(limit.x,m.y>0?bottom:limit.y);
        float2 centre;""",
    )
    s = (
        s.replace("abs(m.x)*limit.y", "abs(m.x)*edgeBounds.y")
        .replace("abs(m.y)/limit.y", "abs(m.y)/edgeBounds.y")
        .replace("(limit-abs(edge))", "(edgeBounds-abs(edge))")
    )
    s = s.replace(
        "clamp(centre,-safe,safe)", "clamp(centre,-safe,float2(safe.x,lower))"
    )
    s = s.replace("ends.y > safe.y", "ends.y > lower").replace(
        "ends.y<=safe.y", "ends.y<=lower"
    )
    tail = (RENDER / "edge/resolve_cache.hlsli").read_text()
    a = tail.index("    Target label=")
    b = tail.index("        [branch]if(cached)", a)
    c = tail.index("            mark=origin+", b)
    d = tail.index("        }", c)
    e = tail.index("        Target t=", d)
    f = tail.index("\n}", e)
    s += (
        """
float4 renderPins(float2 px,float2 origin,float2 limit,float2 units,float scale){
    Guide g;
    if(!loadGuide(g))return 0;
    float4 layer=0,scene=0;
    uint4 fallbackScratch[16];
    uint mask=(1u<<placeTargets(g,limit,units,fallbackScratch))-1u;
"""
        + tail[a:b]
        + tail[c:d]
        + tail[e:f]
        + "\n return layer;\n}\n"
    )
    return s


def cached_layout():
    src = layout()
    tail = src[src.index("    Target label=") :]
    start = tail.index("            mark=origin+")
    end = tail.index("        Target t=", start)
    return (
        """
static const uint PIN_BIT=1024;
float4 renderPins(float2 px,float2 origin,float2 limit,float2 units,float scale,uint viewID,float2 size){
    float4 layer=0,scene=0;
    uint base=259+viewID*82;
    float2 bounds=viewID?limit+23.:size*.5;

    uint2 cell=min(uint2(saturate(.5+.5*(px-origin)/bounds)*uint2(64,36)),uint2(63,35));
    uint mask=(wordAt(base+cell.x/4)>>((cell.x%4)*8))&(wordAt(base+16+cell.y/4)>>((cell.y%4)*8))&255;


"""
        + tail[:start]
        + """
        uint pos=base+25+7*idx;
        mark=origin+asfloat(uint2(wordAt(pos+1),wordAt(pos+2)));
        lab=origin+asfloat(uint2(wordAt(pos+3),wordAt(pos+4)));
        if(any(abs(px-mark)>reach)&&any(abs(px-lab)>float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.)))continue;
        bits=wordAt(pos);
        d=asfloat(uint2(wordAt(pos+5),wordAt(pos+6)));
"""
        + tail[end:]
    )


def compile_ui(
    mode, radius=0.8, follow=False, side=0, cache=True, bottom=240, panel_y=None
):
    folder = out / mode
    folder.mkdir(exist_ok=True)
    panel = mode in ("Head", "Feet")
    style = {"font": "yahei", "fontSize": 21}
    for filename in ["target.hlsli", "offset.hlsli", "layout_ps.hlsli"]:
        src = (
            (cached_layout() if cache else layout())
            if filename == "layout_ps.hlsli"
            else (RENDER / filename).read_text()
        )
        (folder / filename).write_text(
            re.sub(r"bins\[0\].words\[([^\]]+)\]", r"wordAt(\1)", src)
        )
    (folder / "widths.hlsli").write_text(adaptive.edge_sizes(labels(), style))
    (folder / "atlas.hlsli").write_text(
        f"static const uint WAYPOINT_ID={WAYPOINT};\n"
        + adaptive.atlas(labels(), style, "head" if panel else "edge")
    )
    args = [
        sdk / "fxc.exe",
        "/nologo",
        "/O3",
        "/T",
        "ps_5_0",
        "/E",
        "main",
        f"/DNAV_STYLE={1 if panel else 2}",
        f"/DPANEL_Y={panel_y if panel_y is not None else (0.597 if mode == 'Feet' else 0.347)}",
        f"/DMINI_MAP={int(mode == 'Map')}",
        f"/DRANGE_FACTOR={radius}",
        f"/DBOTTOM_RESERVE={bottom}",
        f"/DFOLLOW_MAP={int(follow)}",
        f"/DMAP_SIDE={side}",
    ]
    if cache:
        args.append("/DCACHED=1")
    for path in [folder, WF, WF / "core", RENDER, RENDER / "edge", DISPLAY, WF / "hd"]:
        args.extend(["/I", path])
    sp.run(
        args
        + [
            "/Fo",
            "overlay.cso",
            "/Fc",
            "overlay.asm",
            Path(__file__).with_name("compose.hlsl"),
        ],
        cwd=folder,
        check=True,
    )
    v, decl, ops = L.sp.parts((folder / "overlay.cso").read_bytes())
    assert sum((x[0] & 2047) == 62 for x in ops) == 1

    def patch(native, i):
        _, d, body = L.sp.parts(native)
        assert body[-3][1:3] == [0x102072, 0] and body[-2][1:3] == [0x102082, 0]
        t48 = next(x for x in decl if x[0] & 2047 == 88 and x[2] == 48)
        d.insert(next(j for j, x in enumerate(d) if x[0] & 2047 == 98), t48)
        stub = L.attach(L.sp.replace_code(native, v, d, body), (v, decl, []))
        _, d, _ = L.sp.parts(stub)
        ink = next(x[1] for x in d if x[0] & 2047 == 104)
        scene = ink + 1
        L.sp.set_temps(d, ink + 2)
        code = (
            L.redirect(ops[:-1], ink)
            + L.redirect(body[:-2], scene)
            + [
                [0x08000000, 0x100082, scene, 0x4001, L.fp(1.0), 0x8010003A, 0x41, ink],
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
        return L.sp.replace_code(native, v, d, code)

    data, n = L.repack((hd / L.COMPOSE).read_bytes(), patch)
    assert n == 6
    (folder / ("base.bin" if not cache else L.COMPOSE)).write_bytes(data)
    (folder / ("linked.cso" if cache else "base.cso")).write_bytes(L.part(data, 1))
    print(mode, len(data))


if __name__ == "__main__":
    for mode in ["Head", "Feet", "Full", "Map"]:
        compile_ui(mode)
