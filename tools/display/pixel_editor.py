"""Specialize the Pixel1024 stock-icon renderer from the portable archive."""
import json
from pathlib import Path
import re
import struct

from tools.pixel import profiles, sdf
from tools.pixel.link import compile_package
from tools.display import advanced, monster_labels, grid_link
from tools.bin_full.ui import modes


def marker_data(nw, s, z, layout):
    if not s["monsters"]:
        return b""
    raw = z.read("pixel/" + s["language"] + "/markers.bin")
    defaults = ("monsterLabelSize", "dangerFrame", "monsterLabelColors", "monsterLabelFrames")
    if (list(monster_labels.widths(s)) == layout["titles"] and not s["monsterLabels"].get(s["language"])
            and all(s[k] == nw.DEFAULT[k] for k in defaults)):
        if all(s[k+"Color"] == advanced.DEFAULT[k+"Color"] for k in advanced.PALETTE):
            return raw
        rows = list(struct.unpack(f"<{len(raw)//4}I", raw))
    else:
        rows = sdf.artwork(raw, s)
    return grid_link.pack(advanced.palette(rows, s))


def inputs(nw, s, z):
    """Keep the reference rasters for unedited fonts, independent of Pillow versions."""
    prefix = "pixel/" + s["language"] + "/"
    layout = json.loads(z.read(prefix + "layout.json"))
    # A Map can show arrows or plates without ink. Keep the selected run
    # widths for placement but do not allocate an unused caption bank.
    text = s["mode"] != "Map" or (s["navigation"] and s["labels"] and s["labelAlpha"])
    font, table = b"", 0
    if not s["navigation"] or not s["labels"] or (
        s["font"] == "auto" and s["fontSize"] == 21 and not s["renames"] and not s["navLocale"]
    ):
        labels = z.read(prefix + "labels.hlsli").decode()
        widths = z.read(prefix + "widths.hlsli").decode()
        if text:
            font = z.read(prefix + "labels.bin")
            table = layout["tableBytes"]
        hd = z.read(prefix + "double.bin") if s["mode"] != "Map" else b""
    else:
        atlas, widths, hd = nw.font_data(s)
        labels = atlas.split("static const uint4 glyphStarts")[0]

        def packed(key):
            values = atlas.split("uint4 " + key + "[")[1].split("={")[1].split("};")[0]
            return grid_link.pack([int(x) for x in re.findall(r"(\d+)u", values)])
        if text:
            starts = packed("glyphStarts")
            table = len(starts)
            font = starts + packed("glyphPixels")
    cells = monster_labels.widths(s)
    markers = marker_data(nw, s, z, layout)
    return labels, widths, font, table, hd, markers, cells, layout


def diagnostics(t, s, color):
    a = t.index("    // This indicator")
    b = t.index("    [branch]if(box.z>0.)", a)
    c = t.index("            // Leave healthy", b)
    d = t.index("            pitch=lerp", c)
    if not s["diagnostics"]:
        return t[:a] + t[b:c] + t[d:]
    def ink(key):
        return f"float4({color(s,key)},{s['diagnosticAlpha']/100:.4f})"
    missing = ink("missingColor")
    indicator = t[a:b].replace("float4(1.,.12,.05,1.)", missing)
    status = f"""
            [branch]if(abs(screenDelta.x)<max(1.5,{s['statusWidth']/2}*scale*tileScale)&&
                       abs(screenDelta.y-({s['statusY']+s['statusHeight']/2})*scale*tileScale)<max(1.5,{s['statusHeight']/2}*scale*tileScale)){{
                if(!haveField)return {missing};
                P3Stream status=p3Packet(2u,now);
                if(status.state)return {missing};
    """
    if s["statusDetails"]:
        status += f"""
                if(status.mode==0x57460101u)return {ink('searchingColor')};
                if(status.mode==0x57460102u)return {ink('noTargetsColor')};
    """
    status += f"if((status.mode & ~1u)!=0x57460102u)return {missing};}}\n"
    return t[:a] + indicator + t[b:c] + status + t[d:]


def specialize(nw, t, s):
    if s["monsters"]:
        for key, hue in (("lineScale", "overrideHue"), ("titleScale", "-1.")):
            if s[key] != 100:
                t = advanced.patch(t, f"{hue},mapPixelsPerUnit.y)",
                                   f"{hue},mapPixelsPerUnit.y*{advanced.text_ratio(s, key)})")
    # Restore the editor substitution points in the already specialized
    # reference source. Keep the new vertex ABI, packet reader and UV tail.
    panel = s["mode"] in ("Head","Feet")
    header = f"""#define PANEL_Y {modes.panel_y(s):.6f}
#define CUSTOM_UI 1
#define MAP_MODE {int(s['mode']=='Map')}
#define PANEL_MODE {int(panel)}
#define COMPACT_PANEL {int(modes.compact_panel(s))}
#define DRAW_MONSTERS {int(s['monsters'])}
#define CONTENT_SCALE {s['contentScale']/100:.4f}
"""
    if s["mapScale"] != 100:
        header += f"#define MAP_SCALE {s['mapScale']/100:.4f}\n"
    t = header + t[t.index("#ifndef CONTENT_SCALE"):]
    t = diagnostics(t, s, nw.color)
    for old, new in (
        ("paperAlpha = 0.7200","paperAlpha = .72"),
        ("q /= magnify*1.00000;", "q /= magnify;"),
        ("ink.a*1.0);","ink.a);"),
        ("if(false)continue;bool pin=", "bool pin="),
        ("float2 p=(px-size*float2(0.5,PANEL_Y))/0.80000;", "float2 p=px-size*float2(.5,PANEL_Y);"),
        ("p.y< -260","p.y< -125"),
        ("ADAPTIVE_MAX_WIDTH + 44.0","ADAPTIVE_MAX_WIDTH + 42."),
        ("17.0 - 34.", "17. - 34."), ("y0 + 17.0)", "y0 + 17)"),
        ("halfWidth + 2.0 : -other - 2.0", "halfWidth + 2. : -other - 2."),
        ("markerDistance((q + float2(halfWidth - 15., 0))/1.00000,", "markerDistance(q + float2(halfWidth - 15., 0),"),
        ("float under=0.7600*", "float under=.76*"),
        ("circle(float2 d,uint m){d/=1.0000;", "circle(float2 d,uint m){"),
        ("result=crown(d/1.0000);", "result=crown(d);"),
    ):
        t = t.replace(old,new)
    if panel:
        a = t.rindex("    uint todo=g.valid;")
        b = t.index("uint n = countbits(g.valid);", a)
        t = t[:a] + t[b:]
        if not s["town"]:
            t = t.replace("uint lv = g.area;", "uint lv = g.area;if(lv==1||lv==40||lv==75||lv==103||lv==109)return 0;")
    if not s["navigation"]:
        t = t.replace("#if !MAP_MODE\n #if COMPACT_PANEL", "#if 0\n #if COMPACT_PANEL")
        t = t.replace("if(localMap&&haveField){", "if(false){")
    elif s["mode"]=="Map" and not all(s["nav"+k] for k in advanced.SIDES):
        t = advanced.patch(t, "if(localMap&&haveField){",
                           f"if(localMap&&haveField&&{advanced.layout_condition(s,'nav')}){{")
    # The stock icon layout resolves mini/right in a different scope.
    opts = s | dict(diagnostics=False, navCenter=True, navLeft=True, navRight=True,
                    mobCenter=True, mobLeft=True, mobRight=True)
    t = nw.navigation(t, opts, pixel=True)
    if not s["monsters"]:
        # Map still reads its caption bank even without marker artwork.
        if s["mode"] == "Map" and s["navigation"] and s["labels"] and s["labelAlpha"]:
            bank = re.search(r"cbuffer Artwork:[^\n]+",t).group()
            t = bank + "\n" + t
        # Strip only the monster range guard, retaining the no-expansion
        # indicator that follows it when diagnostics are enabled.
        a = t.index("    [branch]if(box.z>0 &&")
        b = t.index("\n    }",a) + len("\n    }")
        t = t[:a]+t[b:]
        a = t.index("        [branch]if(!localMap)")
        b = t.index("            #if MAP_MODE",a)
        t = t[:a]+t[b:]
        a = t.index("            uint count=0u,special=0u;")
        b = t.index("        rel=(plane.xy",a)
        return t[:a]+"        }\n"+t[b:]
    if not all(s["mob"+k] for k in advanced.SIDES):
        t = advanced.patch(t,"if(count|special){",f"if((count|special)&&{advanced.layout_condition(s,'mob')}){{")
    if s["mapScale"] != 100:
        t = advanced.patch(t,"uint count=0u,special=0u;", "mapPx/=MAP_SCALE;uint count=0u,special=0u;")
    return nw.monster(t,opts)


def compile_files(nw, s, z, folder, work, progress):
    labels, widths, font, table, hd, markers, cells, layout = inputs(nw,s,z)
    lang, mode = s["language"], s["mode"]
    prefix = "pixel/"+lang+"/"
    def read(name):
        return z.read("pixel/ui/"+name).decode().replace("\r","")
    def extend(stage, data):
        for extension in advanced.EXTENSIONS:
            data = extension.specialize(s, stage, data, z, work, nw.ASSETS)
        return data
    progress("编译 Pixel1024 计算程序")
    stock = s["monsters"] and s["cowCache"] and list(cells)==layout["titles"]
    stock_layout = (s["rangeX"],s["rangeY"],s["bottom"])==(80,80,240) and widths.strip()==z.read(prefix+"widths.hlsli").decode().strip()
    for stage, key in (("bin",nw.BIN),("grid",nw.GRID)):
        if stock and (stage=="grid" or stock_layout):
            data = z.read("mod/"+key if lang=="zhCN" else prefix+Path(key).name)
        elif stage=="bin":
            data = nw.compile_bin(z,s,widths,work,nw.ASSETS,cells)
        else:
            data = nw.compile_grid(z,s,cells,work,nw.ASSETS)
        (folder/key).write_bytes(extend(stage,data))
    if s["navigation"] and mode!="Map":
        compact = modes.compact_panel(s)
        for filename, entry in nw.HUD_LAYOUTS.items():
            path = folder / filename
            path.parent.mkdir(parents=True,exist_ok=True)
            data = z.read(entry)
            if compact and entry=="hud-overlay.json":
                obj = json.loads(data)
                obj["children"][0]["fields"]["rect"]["y"] = -540
                data = json.dumps(obj).encode()
            path.write_bytes(data)
        pixels = bytes(((b>>i)&3)*85 for b in font[table:] for i in (0,2,4,6))
        nw.write_hud(z,folder,font[:table]+pixels+hd,compact)
    progress("编译原版图标和导航")
    compact = lang=="koKR" or len(font)+len(markers)>62000
    program, art = profiles.assemble(mode,labels,widths,markers,font,table,monster_labels.glyph_count(s),
                                     compact=compact,read_ui=read,draw_monsters=s["monsters"])
    reference = nw.effective(nw.settings(nw.package_settings(lang,mode)))
    if (s | {"namedBosses": True}) != reference:
        program = specialize(nw,program,s)
    overlay = nw.d3dcompile.compile_resolve(extend("ui",program))
    if mode == "Map" and markers:
        # FXC can strip the unused caption tail when only monster markers
        # remain. Accept only the exact marker bank or the full bank checked
        # by the linker, never an arbitrary truncated constant buffer.
        banks = [op[3] for op in grid_link.parts(overlay)[1]
                 if grid_link.opcode(op) == 89 and op[2] == 7]
        if banks == [len(markers) // 16]:
            art = markers
    binary = compile_package(z.read("ui.bin"),overlay,art,nw.ASSETS/"shader_tool.exe",work,
                             restore=read("restore.hlsli"))
    (folder/nw.UI).write_bytes(binary)
