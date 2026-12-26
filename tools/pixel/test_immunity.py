"""Check Pixel1024's live actor tags, difficulty masks and packet readers."""
import csv
from io import StringIO
import re
import struct
import sys
import unittest
from unittest.mock import patch

from tools.bin_full import resources
from tools.pixel import profiles


def actor_table(source):
    data = source.split("quickActors[88]={")[1].split("};")[0]
    return [int(v) for v in re.findall(r"(\d+)u", data)]


class ImmunityData(unittest.TestCase):
    def test_actor_table_against_both_excel_banks(self):
        # Resolve the actual light RGB rather than assuming row number == actor tag.
        files = resources.position_data()
        actors = actor_table(profiles.read(profiles.UI / "markers.hlsli"))
        shared = profiles.HERE.parent / "bin_full/compute/monster"
        self.assertEqual(actors, actor_table(profiles.read(shared / "palette.hlsli")))
        for bank in ("", "base/"):
            def table(name):
                raw = files[resources.EXCEL + bank + name + ".txt"]
                return csv.DictReader(StringIO(raw.decode("latin1")), delimiter="\t")

            lamps = {m["Id"]: m for m in table("monstats2")}
            checked = 0
            for row in table("monstats"):
                lamp = lamps.get(row["MonStatsEx"])
                if not lamp or lamp["Light"] != "17" or lamp["light-g"] != "251":
                    continue
                x, r = divmod(int(lamp["light-r"]) - 15, 17)
                y, b = divmod(int(lamp["light-b"]) - 17, 18)
                self.assertEqual((r, b), (0, 0))
                info = actors[(x + 14*y) // 2]
                if info & 31:
                    continue  # Special titles have independent display logic.
                for grade, suffix in enumerate(("", "(N)", "(H)")):
                    res = ("Res" + e + suffix for e in ("Dm", "Ma", "Fi", "Li", "Co", "Po"))
                    expected = sum(1 << i for i, k in enumerate(res) if int(row[k] or 0) >= 100)
                    self.assertEqual((info >> (5 + 6*grade)) & 63, expected, (bank, row["Id"], grade))
                checked += 1
            self.assertEqual(checked, 504)

    def test_live_tag_and_history_contract(self):
        compute = profiles.HERE / "compute"
        monster = profiles.read(compute / "monster/monster.hlsli")
        self.assertIn("M_PACKET_VERSION 0x4d570403u", monster)
        self.assertIn("RESULT(255)=M_PACKET_VERSION", monster)
        self.assertIn("v.x|(v.y<<12)|(tag<<23)|(uint(cow)<<30)", monster)
        self.assertIn("if(tag==80u&&!(vote&eliteBit))tag=87u;", monster)
        self.assertIn("regular(xy,tag,observedCow)", monster)
        self.assertIn("),tag,false);", monster.split("void fallbackDot(")[1].split("}")[0])
        self.assertIn("p3Prior(111u)!=M_PACKET_VERSION", profiles.read(compute / "producer.hlsl"))
        cow = profiles.read(compute / "monster/cow.hlsli")
        self.assertIn("priorWord(111u)==M_PACKET_VERSION", cow)
        self.assertIn("(e>>12u)&2047u", cow)
        history = profiles.read(profiles.HERE.parent / "bin_full/compute/monster/history.hlsli")
        self.assertEqual(history.count("priorWord(111u)==M_PACKET_VERSION"), 2)

    def test_tint_only_scene_dependencies(self):
        from tools.display import navwatch as nw

        if not (nw.ASSETS / "render.zip").is_file():
            self.skipTest("Build the renderer bundle first")
        base = dict(navigation=False, diagnostics=False, cowCache=False)
        for options, expected in (
            ({}, True), (dict(dotTint=True), False), (dict(classColors=False), False),
            (dict(dots=False), False), (dict(dots=False, eliteDots=True), True),
            (dict(dots=False, eliteDots=True, crownTint=True), False),
            (dict(eliteDots=True, markerTint=True), False),
            (dict(immuneMask=0, immunities=False), True),
        ):
            files = nw.planned_files(base | options)
            scene = any(k.startswith(nw.SCENE_PREFIXES) for k in files)
            self.assertEqual(scene, expected, options)
            self.assertTrue(nw.HUD_FILES.isdisjoint(files))


TICK = 0x12345678


def packet(*, grid=False, rules=4, version=0x4D570403, stamp=TICK, nav=0x57460103,
           field=True, corrupt=False, tag=35, elite=0, history=False, area=39,
           legacy_mask=4, second_tag=None):
    """Supply M, N and two headers through the preview worker's four t5 blocks."""
    data = [0] * 1024
    # M lives at symbol 0, N at symbol 9568 (897 words). Use a noisy lower
    # part of N18 so an off-by-one in the packed byte decoder is observable.
    n = 897
    data[n+18] = (7 ^ rules) << 29 | 0x1fff1fff
    data[n+20], data[n+23], data[n+40] = nav, area, stamp
    data[80], data[87], data[111] = (0x50334df0 if grid else 0x50334d60), TICK, version
    data[956], data[957] = int(grid), int(field)
    for sid, tick, desc in ((1, TICK, (896 << 16) | 32767), (2, stamp, (289 << 16) | 31)):
        header = [0xd2440110 + sid, tick, TICK, desc, 0]
        check = 2166136261
        for word in header:
            check = ((check ^ word) * 16777619) & 0xffffffff
        start = 944 + 6 * (sid - 1)
        data[start:start+6] = header + [check]
    if corrupt:
        data[955] ^= 1
    codes = int.from_bytes(struct.pack("<12I", *data[944:956]), "little")
    data[400:528] = [(codes >> (3*j)) & 7 for j in range(128)]
    # Markers at the centre, in cell (14, 8). Both channels are live
    # for the elite case. Its affix row must be independent of N18.
    xy = (448 * 4) | ((256 * 4) << 12)
    data[9:16] = [0xffffffff] * 7
    if elite:
        data[1], data[16], data[48] = 1, xy, (tag << 14) | 8192 | 1 | (elite << 6)
        data[112] = 3 << 30
        data[264:376] = [1] * 112
    else:
        data[0] = 1 + int(second_tag is not None)
        for j in range(8 * 28 + 15, 449):
            data[112 + j//3] |= data[0] << (10 * (j % 3))
        payload = legacy_mask << 24 if version == 0x4D570402 else tag << 23
        data[376] = xy | payload | (int(tag == 87) << 30)
        if second_tag is not None:
            data[377] = xy | (second_tag << 23)
        if history:
            data[n+13], data[82], data[262] = 10 << 16, 0xc04d0001, TICK-5
            data[4:6] = struct.unpack("<II", struct.pack("<ff", 50000, 11480))
            data[376] = 0xf0000000  # Batch 7 at the local world origin.
    return struct.pack("<1028I", 0, 0, 0, 0, *data)


def marker_probe():
    from tools.display import d3dcompile, navwatch as nw, pixel_editor

    program, art = profiles.source("zhCN", "Full")
    s = nw.editor_defaults() | dict(eliteDots=True, contentScale=100)
    src = pixel_editor.specialize(nw, program, s).split("// WayfinderSeedT3")[0]
    # The D3D11 worker has t5, without T44/T48 or b7. Substitute the low
    # level symbol reads and inline artwork. Keep packet validation, N18
    # extraction, actor lookup, dot selection and rasterizers intact.
    rows = ",".join("uint4(%du,%du,%du,%du)" % row for row in struct.iter_unpack("<4I", art))
    src = re.sub(r"cbuffer Artwork:[^\n]+", f"static const uint4 prismRows[{len(art)//16}]={{{rows}}};", src)
    for name, body in (
        ("p3Header", "return word(400u+j);"),
        ("p3Raw", "return symbol(3u*j);"),
        ("p3Piece", "return (word(k/3u)>>(11u*(k%3u)))&2047u;"),
    ):
        src = re.sub(r"(uint " + name + r"\(uint \w\)\{)[^}]+", r"\1" + body, src)
    # The mock buffer already holds whole words. Avoid inlining 12 synthetic
    # reads per unrelated artwork/layout access in the FXC probe.
    src = re.sub(r"(uint p3FastWord\(uint sid,uint i\)\{)[^}]+",
                 r"\1return word(sid==1u?i:897u+i);", src)
    src = re.sub(r"(uint p3Grid\(uint i\)\{)[^}]+", r"\1return word(i);", src)
    src = re.sub(r"(bool gridBit\(uint i,uint bit\)\{).*?\n\}",
                 r"\1return (word(i)>>bit)&1u;}", src, flags=re.S)
    # Decode each protocol header once per fixture pixel. All calls to
    # baseImmunity and confirmedCowRun share that same navigation packet.
    src = src.replace("P3Stream p3Empty()", "static P3Stream navPacket;\nP3Stream p3Empty()")
    src = re.sub(r"P3Stream n=p3Packet\(2u,\w+\);", "P3Stream n=navPacket;", src)
    src = src.replace("volume.GetDimensions(dims.x,dims.y,dims.z);", "dims=uint3(32,8,32);")
    src = src.replace("p3Field.GetDimensions(size.x,size.y);", "size=word(957u)?uint2(288,168):0u;")
    src = src.replace("env[49].z", f"{TICK}u")
    return d3dcompile.compile_resolve("""
struct Block { uint data[256]; };
StructuredBuffer<Block> fixture:register(t5);
uint word(uint i){return fixture[i>>8].data[i&255u];}
uint symbol(uint bit){
    uint offset=bit&31u, v=word(bit>>5)>>offset;
    if(offset>=30u)v|=word((bit>>5)+1u)<<(32u-offset);
    return v&7u;
}
""" + src + """
float4 main(float4 pos:SV_Position):SV_Target{
    uint2 p=uint2(pos.xy);
    if(p.y>=25u||p.x>=256u)return 0.;
    p3UseGrid=word(956u)!=0u;
    navPacket=p3Packet(2u,word(87u));
    P3Stream m;
    if(p3UseGrid)m=p3Volume(word(87u));else m=p3Packet(1u,word(87u));
    if(m.state)return 0.;
    if(!p.y&&p.x<128u){
        uint mask=baseImmunity(actorInfo(p.x));
        return float4(mask/255.,liveTint(mask)/255.,1.,1.);
    }
    mapPixelsPerUnit=1.;
    fixedFarm=gridBit(82u,16u);
    float2 px=p.y?float2(pos.x-128.,pos.y-42.):float2(pos.x-128.5,0);
    float4 ink=drawMap(px,m.regular,m.special);
    return float4(ink.a>0.?ink.rgb:0.,1.);
}
""")


@unittest.skipUnless(sys.platform == "win32", "Requires Windows D3D11 or WARP")
class ImmunityRender(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tools.display import render

        cls.addClassCleanup(render.close)
        cls.shader = marker_probe()

    def draw(self, **options):
        from tools.display import render

        with patch.object(render, "capture", return_value=packet(**options)):
            return render.render_rgb(self.shader, "edge", "boss", 640, 480)

    def test_rules_and_marker_colors(self):
        actors = actor_table(profiles.read(profiles.UI / "markers.hlsli"))
        for grid in (False, True):
            for rules in range(8):
                img = self.draw(grid=grid, rules=rules)
                for tag, info in enumerate(actors + [0] * (128 - len(actors))):
                    normal, nightmare, hell = ((info >> shift) & 63 for shift in (5, 11, 17))
                    mask = {1: normal, 2: nightmare, 3: normal & nightmare}.get(rules, hell)
                    tint = next((n for n in (4, 3, 5, 6, 1, 2) if mask & (1 << (n-1))), 0)
                    self.assertEqual(img.getpixel((tag, 0)), (mask, tint, 255), (grid, rules, tag))
                # Fallen 1 has fire immunity only in Hell.
                fire = rules == 0 or rules & 4
                self.assertEqual(img.getpixel((128, 0)), (255, 24, 4) if fire else (0, 255, 255))

    def test_stale_or_invalid_streams(self):
        for grid in (False, True):
            # Stale or invalid N must not apply an apparently known low difficulty.
            for opts in (dict(stamp=TICK-1), dict(corrupt=True), dict(nav=0x57460101),
                         dict(nav=0), dict(field=False)):
                img = self.draw(grid=grid, rules=1, **opts)
                self.assertEqual(img.getpixel((128, 0)), (255, 24, 4), (grid, opts))
            located = self.draw(grid=grid, rules=1, nav=0x57460102)
            self.assertEqual(located.getpixel((128, 0)), (0, 255, 255))

    def test_legacy_packet_and_unknown_versions(self):
        for grid in (False, True):
            for mask, color in ((4, (255, 24, 4)), (16, (5, 194, 255)), (0, (0, 255, 255))):
                img = self.draw(grid=grid, version=0x4D570402, legacy_mask=mask, rules=1)
                self.assertEqual(img.getpixel((128, 0)), color, (grid, mask))
            for version in (0x4D570401, 0x4D570404):
                self.assertEqual(self.draw(grid=grid, version=version).getpixel((128, 0)), (0, 0, 0))

    def test_equidistant_dots_keep_legacy_priority(self):
        # Fire (tag 35, mask 4) wins over cold (tag 9, mask 16) in either order.
        for grid in (False, True):
            for first, second in ((35, 9), (9, 35)):
                img = self.draw(grid=grid, tag=first, second_tag=second)
                self.assertEqual(img.getpixel((128, 0)), (255, 24, 4), (grid, first))

    def test_cow_and_elite(self):
        for grid in (False, True):
            self.assertEqual(self.draw(grid=grid, tag=87).getpixel((128, 0)), (0, 255, 255))
            self.assertEqual(self.draw(grid=grid, history=True).getpixel((132, 0)), (204, 159, 255))
            self.assertEqual(self.draw(grid=grid, history=True, area=1).getpixel((132, 0)), (0, 0, 0))
            normal = self.draw(grid=grid, rules=1, elite=8)
            hell = self.draw(grid=grid, rules=4, elite=8)
            changed = self.draw(grid=grid, rules=4, elite=16)
            self.assertEqual(normal.getpixel((128, 0)), (0, 255, 255))
            self.assertEqual(hell.getpixel((128, 0)), (255, 24, 4))
            strip = (0, 1, 256, 25)
            self.assertEqual(normal.crop(strip).tobytes(), hell.crop(strip).tobytes())
            self.assertNotEqual(hell.crop(strip).tobytes(), changed.crop(strip).tobytes())
