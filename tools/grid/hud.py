"""Draw Full using the same UI variant as the verified MonsterWatch map."""

import os
import re
import struct
import subprocess
import sys

from .build import out, root
from .graphics import DISPLAY, RENDER, L, release

folder = out / "hud"


def original(path):
    exporter = os.environ.get(
        "D2R_CASC_EXPORT",
        root.parent / "d2r-audio-mod/target/release/stilllite-casc-export.exe",
    )
    subprocess.run(
        [
            exporter,
            os.environ.get("D2R_GAME", r"C:\Diablo II Resurrected"),
            folder,
            "data:data/" + path,
        ],
        check=True,
    )
    return (folder / "requested.bin").read_bytes()


def hud(diagnostics=True, labels=True):
    folder.mkdir(exist_ok=True)
    src = out / "Full"
    layout = original("global/ui/layouts/hudpanelhd.json").decode("utf-8-sig")
    assert layout.count('"name": "HUDPanel"') == 1
    pos = layout.rindex("]")
    layout = (
        layout[:pos].rstrip().rstrip(",")
        + """,
        {
            "type": "ImageWidget", "name": "NavWatchFullLayer",
            "fields": {
                "filename": "PANEL/HUD_02/navwatch_full",
                "rect": { "x": -1618, "y": -1748 }
            }
        }
    """
        + layout[pos:]
    )
    (folder / "hudpanelhd.json").write_text(layout, encoding="utf8")
    # Only static glyph coverage and font starts live in the sprite.
    # Dynamic positions and labels are fetched from T48.
    atlas = (src / "atlas.hlsli").read_text()

    def words(name):
        data = atlas.split("uint4 " + name + "[")[1].split("={")[1].split("};")[0]
        return [int(x) for x in re.findall(r"(\d+)u", data)]

    starts = words("glyphStarts")
    pixels = bytes(
        ((x >> i) & 3) * 85 for x in words("glyphPixels") for i in range(0, 32, 2)
    )
    table = struct.pack(f"<{len(starts)}I", *starts)
    raw = bytes(v for byte in table + pixels for v in [byte] * 4)
    head = bytearray(original("hd/global/ui/panel/hud_02/front_panel.sprite")[:40])
    assert head[:4] == b"SpA1" and struct.unpack_from("<I", head, 20)[0] == 1
    for scale, suffix in [(1, ""), (2, ".lowend")]:
        w, h = 6144 // scale, 2160 // scale
        struct.pack_into("<HII", head, 6, w, w, h)
        struct.pack_into("<I", head, 32, w * h * 4)
        with (folder / ("navwatch_full" + suffix + ".sprite")).open("wb") as f:
            f.write(head)
            for j in range(0, len(raw), 4096):
                f.write(raw[j : j + 4096].ljust(4 * w, b"\0"))
            f.truncate(40 + 4 * w * h)
    (release / "ui_original.bin").write_bytes(original("hd/shaders/ps_ui_p.bin"))
    shader = (release / "map_ui.hlsl").read_text()
    # Use a separate copy because both the game and build fixtures use the stock map shader.
    ad = (DISPLAY / "adaptive.hlsli").read_text()
    ad = (
        ad[: ad.index("float glyphTexel")]
        + """
float readFont(uint n){return atlas.Load(int3(n%1024,n/1024,0)).a;}
uint readStart(uint i){
 uint k=4*i;
 return uint(round(readFont(k)*255))|(uint(round(readFont(k+1)*255))<<8)
       |(uint(round(readFont(k+2)*255))<<16)|(uint(round(readFont(k+3)*255))<<24);
}
uint4 readGroup(uint i){return uint4(readStart(i*4),readStart(i*4+1),readStart(i*4+2),readStart(i*4+3));}
float glyphTexel(uint offset){return readFont(offset+FONT_OFFSET);}
"""
        + ad[ad.index("float glyphColumn") :]
    )
    ad = re.sub(r"glyphStarts\[([^\]]+)\]", r"readGroup(\1)", ad)
    navcode = (
        (RENDER.parent / "display.hlsli").read_text()
        + """
#define NAV_STYLE 2
#define NAV_EDGE 2
#define NAV_PANEL 1
struct Target{uint id;float2 offset;bool approximate,arrived;};
uint wordAt(uint n){return gridWord(896+n-216);}
"""
        + atlas.split("static const uint4 glyphStarts")[0]
        + f"#define FONT_OFFSET {len(table)}u\n"
        + ad
    )
    navcode += "\n" + (RENDER / "drawing.hlsli").read_text().replace(
        '#include "font.hlsli"', ""
    )
    navcode += "\n" + (src / "widths.hlsli").read_text()
    navcode += "\n" + (RENDER / "edge/edge.hlsli").read_text().replace(
        '#include "widths.hlsli"', ""
    ).replace('#include "geometry.hlsli"', "static const float magnify=1.2,reach=22.8;")
    navcode += "\n" + (src / "layout_ps.hlsli").read_text()
    shader = shader.replace("// Units frame zero", navcode + "\n// Units frame zero")
    shader = shader.replace(
        " bool low=",
        """
 [branch]if((w==6144&&h==2160)||(w==3072&&h==1080)){
  float scale=rcp(max(.0001,abs(ddy(uv.y))*1080.));
  uint3 dims;volume.GetDimensions(dims.x,dims.y,dims.z);
  [branch]if(all(dims==uint3(32,8,32))&&env[49].z-wordAt(256)<=1u&&wordAt(236)==0x57460103u){
   float2 size=float2(asfloat(wordAt(340)),1080);
   float2 origin=.5*size;
   float2 px=(uv-.5)*float2(3072,1080)+origin;
   float4 ink=renderPins(px,origin,0,0,scale,0,size);
   if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a);
  }
  discard;
 }
 bool low=""",
    )
    shader = shader.replace(
        "    float4 ink=drawMap(px);",
        """    // A short status mark below the player isolates missing navigation data.
    if(abs(px.x)<3 && px.y>11 && px.y<14){
     uint status=wordAt(236);
     if(status!=0x57460103u)return float4(status==0x57460101u?float3(1,.65,0):status==0x57460102u?float3(.2,.55,1):float3(1,.12,.05),1);
    }
    float4 ink=drawMap(px);""",
    )
    if not diagnostics:
        shader = shader.replace("if(abs(px.x)<3 && px.y>11 && px.y<14)", "if(false)")
    if not labels:
        shader = shader.replace("if(layer.a==0. && label.id!=0)", "if(false)")
    (release / "full_ui.hlsl").write_text(shader)
    subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            """
from embed import prepare,link_art
from paths import *
from tools_dx import L
prepare()
v,decl,ops=link_art('full_ui.hlsl','hudFull',['CROWN_ONLY=0','FIXED_MARKER=0'])
def patch(native,i):
 if i!=1:return native
 ver,d,body=L.sp.parts(native)
 t=next(a for a in decl if a[0]&2047==88 and a[2]==48)
 d.insert(next(j for j,x in enumerate(d) if x[0]&2047==98),t)
 return L.attach(L.sp.replace_code(native,v,d,body),(v,decl,ops))
raw,n=L.repack(Path('ui_original.bin').read_bytes(),patch)
assert n==1
Path('full.bin').write_bytes(raw)
""",
        ],
        cwd=release,
        check=True,
    )
    (folder / "full_ui.cso").write_bytes(L.part((release / "full.bin").read_bytes(), 1))


if __name__ == "__main__":
    hud()
