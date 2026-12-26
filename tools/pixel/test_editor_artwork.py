"""Map-only artwork budgets and navigation-only diagnostics."""
import struct
import sys
import unittest

from tools.display import monster_labels, navwatch as nw, pixel_editor
from tools.pixel import profiles


class Assets:
    @staticmethod
    def read(key):
        assert key.startswith("pixel/")
        return (profiles.ASSETS / key.removeprefix("pixel/")).read_bytes()


def editor_program(s):
    labels, widths, font, table, _, markers, *_ = pixel_editor.inputs(nw, s, Assets())
    program, art = profiles.assemble(s["mode"], labels, widths, markers, font, table,
                                     monster_labels.glyph_count(s), compact=True,
                                     draw_monsters=s["monsters"])
    return pixel_editor.specialize(nw, program, s), art


class EditorArtwork(unittest.TestCase):
    def test_geometry_indicator(self):
        for mode in nw.MODES:
            for diagnostics in (False, True):
                s = nw.settings(dict(mode=mode, monsters=False, diagnostics=diagnostics,
                                     missingColor="#44DD33", diagnosticAlpha=67))
                source, _ = editor_program(s)
                self.assertEqual("if(box.z<=0. && units" in source, diagnostics)
                self.assertEqual("P3Stream status=" in source, diagnostics)
                self.assertNotIn("if(box.z>0 && any(", source)
                if diagnostics:
                    start = source.index("if(box.z<=0. && units")
                    self.assertIn(f"return float4({nw.color(s,'missingColor')},0.6700);",
                                  source[start:source.index("if(box.z>0.)", start)])

    def test_unused_caption_bank(self):
        for lang in nw.LANGS:
            for monsters in (False, True):
                for options in (dict(navigation=False), dict(labels=False), dict(labelAlpha=0)):
                    s = nw.settings(dict(mode="Map", language=lang, monsters=monsters, **options))
                    source, art = editor_program(s)
                    expected = Assets.read(f"pixel/{lang}/markers.bin") if monsters else b""
                    self.assertEqual(art, expected)
                    self.assertIn("float glyphTexel(uint i){return 0.;}", source)

    def test_compact_palette(self):
        shader = profiles.read(profiles.UI / "markers.hlsli")
        for lang in nw.LANGS:
            for overrides in ({}, {"fireColor": "#98761F", "lightningColor": "#123456"}):
                s = nw.settings({"language": lang, **overrides})
                count = monster_labels.glyph_count(s)
                original = pixel_editor.inputs(nw, s, Assets())[5]
                packed, _ = profiles._compact_sprites(original, count, shader)
                self.assertEqual(len(original) - len(packed), 329*16)
                rows = list(struct.iter_unpack("<4I", original))
                new = list(struct.iter_unpack("<4I", packed))
                for tint in range(7):
                    self.assertEqual(new[tint], rows[24*tint])
                    for i in range(24):
                        self.assertEqual((*new[7+i][:3], new[tint][3]), rows[168+24*tint+i])
                self.assertEqual(new[31:55], rows[336:360])
                self.assertEqual(new[55:79], rows[384:408])
                for i in range(count):
                    old_start, *old_fields = rows[408+i]
                    start, *fields = new[79+i]
                    self.assertEqual(fields, old_fields)
                    self.assertEqual(packed[start//2:start//2+288],
                                     original[old_start//2:old_start//2+288])

    @unittest.skipUnless(sys.platform == "win32", "Windows fonts required")
    def test_full_names(self):
        names = {str(i): text for i, text in enumerate(monster_labels.ORIGINAL["zhCN"], 1)}
        s = nw.settings(dict(mode="Map", monsterLabels={"zhCN": names}, fontSize=24,
                             monsterLabelSize=24, fireColor="#FFAD98", hiddenMonsterNames=[]))
        src, art = editor_program(s)
        self.assertIn(f"prismRows[{len(art)//16}]", src)
        self.assertLessEqual(len(art), 4096*16)
        for option in (dict(navigation=False), dict(labels=False), dict(labelAlpha=0)):
            _, reduced = editor_program(s | option)
            self.assertEqual(reduced, pixel_editor.inputs(nw, s, Assets())[5])
        transparent = pixel_editor.inputs(nw, s | dict(labelAlpha=0), Assets())
        self.assertEqual(transparent[:2], pixel_editor.inputs(nw, s, Assets())[:2])
        self.assertEqual(transparent[2:4], (b"", 0))
        names.update({str(i): "甲乙丙丁戊己" for i in range(1, 22)})
        with self.assertRaisesRegex(ValueError, "请缩短名称"):
            editor_program(s | dict(monsterLabels={"zhCN": names}))

    @unittest.skipUnless(sys.platform == "win32", "Windows D3D11 required")
    def test_compact_marker_pixels(self):
        from tools.display import d3dcompile, render

        self.addCleanup(render.close)
        names = {str(i): text for i, text in enumerate(monster_labels.ORIGINAL["zhCN"], 1)}
        s = nw.settings(dict(mode="Map", fireColor="#FFAD98", monsterLabelColors={"1": "#A11AFF"},
                             monsterLabelFrames={"4": True}, monsterLabelSize=24, hiddenMonsterNames=[],
                             monsterLabels={"zhCN": names}))
        shader = profiles.read(profiles.UI / "markers.hlsli")
        raw = pixel_editor.inputs(nw, s, Assets())[5]
        count = monster_labels.glyph_count(s)

        def draw(data, source):
            # Cover the seven tints, diamonds, crown, boss, and all titles
            # with their frame braid. Use the real samplers in both layouts.
            rows = ",".join("uint4(%du,%du,%du,%du)" % row for row in struct.iter_unpack("<4I", data))
            program = f"""
#define CUSTOM_UI 1
#define FIXED_MARKER 0
#define BOSS_SCALE 1.
#define ART_LOCAL(p) p
#define GLYPH_COUNT {count}u
static float2 mapPixelsPerUnit;
static const uint4 prismRows[{len(data)//16}]={{{rows}}};
"""
            # considerDot reads actorInfo even when the probe only draws glyphs.
            source = source[source.index("static const uint quickActors"):source.index("float4 caption(")]
            program += source.replace("cbuffer Artwork:register(b7){uint4 prismRows[@ROWS@];}", "")
            program += """
float4 main(float4 pos:SV_Position):SV_Target{
    mapPixelsPerUnit=pos.x<320?1.:1.5;
    uint slot=(uint(pos.x)%320u)/40u;
    uint mask=slot==0u?0u:1u<<(slot-1u);
    float2 xy=fmod(pos.xy,40.)-20.;
    if(pos.y<40.)return circle(xy,mask);
    if(pos.y<80.)return body(xy,1u,mask,false);
    if(pos.y<120.)return crown(xy);
    if(pos.y<160.)return body(xy,4u,mask,false);
    uint id=(uint(pos.y)/40u-4u)*4u+uint(pos.x)/160u+1u;
    return prismTitle(float2(fmod(pos.x,160.)-80.,xy.y),0.,id);
}
"""
            return render.render_rgb(d3dcompile.compile_resolve(program), "edge", "boss", 640, 480,
                                     background="flat")

        image = draw(raw, shader)
        self.assertGreater(len(image.getcolors(640*480)), 40)
        self.assertEqual(image.tobytes(), draw(*profiles._compact_sprites(raw, count, shader)).tobytes())

        # The large Map uses packed actor rows and derives caption sizes
        # from the adjusted run widths. Compare all 128 actor codes and
        # 173 navigation slots with the uncompressed data on the GPU.
        s.update(fontSize=24)
        compact, _ = editor_program(s)
        reference, _ = editor_program(s | dict(monsterLabels={}, hiddenMonsterNames=[17]))
        self.assertIn("quickActors[22]", compact)
        self.assertIn("quickActors[88]", reference)

        def table(src):
            def part(first, end):
                start = src.index(first)
                return src[start:src.index(end, start)]
            program = (part("static const uint quickActors", "// All map zooms")
                       + part("#define ADAPTIVE_TEXT", "uint4 readGroup(")
                       + part("static const uint4 captionSizes" if "captionSizes[" in src
                              else "float reserveWidth(", "static const float magnify"))
            program += """
float4 main(float4 pos:SV_Position):SV_Target{
    uint x=uint(pos.x),id=min(uint(pos.y),172u);
    uint octet=(actorInfo(x&127u)>>((x>>7u&3u)*8u))&255u;
    return float4(octet,reserveWidth(id),reserveHeight(id),255.)/255.;
}
"""
            return render.render_rgb(d3dcompile.compile_resolve(program), "edge", "boss", 640, 480,
                                     background="flat")

        self.assertEqual(table(reference).tobytes(), table(compact).tobytes())
