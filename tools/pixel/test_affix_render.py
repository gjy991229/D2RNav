"""Pixel1024 SDF packing and offscreen D3D11 regression tests."""

from math import floor
import struct
import sys
import unittest

from tools.pixel import profiles


@unittest.skipUnless(sys.platform == "win32", "Windows fonts and D3D11 required")
class AffixRender(unittest.TestCase):
    def test_editor_and_package_use_distance_tiles(self):
        from tools.bin_full.ui import build
        from tools.display import grid_link, monster_labels as labels, navwatch as nw, pixel_editor
        from tools.pixel import sdf

        class Assets:
            @staticmethod
            def read(key):
                if not key.startswith("pixel/"):
                    raise AssertionError(key)
                return (profiles.ASSETS / key.removeprefix("pixel/")).read_bytes()

        for lang in profiles.LANGUAGES:
            s = nw.settings(dict(language=lang))
            stock = pixel_editor.inputs(nw, s, Assets())[5]
            # Changing just the frame forces the custom artwork path without
            # changing the raster, which must use the same SDF encoding.
            custom = pixel_editor.inputs(nw, s | {"dangerFrame": False}, Assets())[5]
            count = labels.glyph_count(s)
            offset = (408+count)*16
            self.assertEqual(len(custom), len(stock))
            self.assertEqual(custom[offset:], stock[offset:], lang)
            braid = offset + (count-9)*288
            legacy = grid_link.pack(labels.artwork((build.ASSETS / "glyphs.bin").read_bytes(), s))
            self.assertEqual(stock[braid:braid+288], legacy[braid:braid+288])
            self.assertNotEqual(stock[offset:offset+288], legacy[offset:offset+288])
            self.assertEqual(grid_link.pack(sdf.artwork(stock, s)), stock)
            self.assertEqual(pixel_editor.inputs(nw, s | {"monsters": False}, Assets())[5], b"")
        s = nw.settings(dict(lineScale=80, monsterLabels={"zhCN": {"1": "测试名称"}}))
        labels_src, widths, font, table, _, markers, *_ = pixel_editor.inputs(nw, s, Assets())
        src, _ = profiles.assemble(s["mode"], labels_src, widths, markers, font, table,
                                   labels.glyph_count(s))
        self.assertIn("overrideHue,mapPixelsPerUnit.y*0.8000)", pixel_editor.specialize(nw, src, s))

    def test_lightning_distance_filter(self):
        from tools.display import d3dcompile, grid_preview, render

        # The preview has no b7 binding. Inline just the production 电 tile.
        art = (profiles.ASSETS / "zhCN/markers.bin").read_bytes()
        start, hue = struct.unpack_from("<II", art, (408 + 5) * 16)
        tile = art[start // 2:start // 2 + 288]
        rows = ",".join("uint4(%du,%du,%du,%du)" % row for row in struct.iter_unpack("<4I", tile))
        markers = profiles.read(profiles.UI / "markers.hlsli")
        ink = markers[markers.index("uint glyphCode"):markers.index("float4 prismLine")]
        source = f"""
        #define GLYPH_COUNT 1u
        #define PRISM_COUNT 19u
        static float2 mapPixelsPerUnit;
        static const uint4 prismRows[19] = {{uint4(32u,{hue}u,0,0),{rows}}};
        """ + ink.replace("408u+", "0u+") + """
        float4 main(float4 pos:SV_Position):SV_Target {
            float scale=pos.x<64?.8:pos.x<128?1.:pos.x<192?1.28:2.;
            float2 uv=float2(fmod(pos.x,64.),pos.y)/scale;
            float4 g=lineInk(0,24,uint(uv.x),uint(uv.y),frac(uv),1.,scale);
            return float4(g.r,g.a,0.,1.);
        }
        """
        image = render.render_rgb(d3dcompile.compile_resolve(source), "edge", "boss", 640, 480)
        codes = [(v >> shift) & 15 for v in tile for shift in (0, 4)]

        def sample(x, y):
            return codes[max(0, min(y, 23))*24 + max(0, min(x, 23))]

        for i, scale in enumerate((.8, 1., 1.28, 2.)):
            self.assertEqual(image.getpixel((64*i, 0)), (0, 0, 0))
            preview = grid_preview._ink(struct.unpack("<72I", tile), (255, 255, 255),
                                        round(24*scale), round(24*scale), scale)
            for y in range(int(24*scale)):
                for x in range(int(24*scale)):
                    u, v = (x+.5)/scale-.5, (y+.5)/scale-.5
                    q = sum(sample(a,b)*(1-abs(u-a))*(1-abs(v-b))
                            for a in (floor(u),floor(u)+1) for b in (floor(v),floor(v)+1))
                    dist = (q-7.5)/5
                    fill = min(1, max(0, (dist+.075)*scale+.5))
                    alpha = min(1, max(0, (dist+1)*max(1,scale)+.5))
                    red, coverage, _ = image.getpixel((64*i+x, y))
                    self.assertAlmostEqual(red, fill*255, delta=1)
                    self.assertAlmostEqual(coverage, alpha*255, delta=1)
                    pr, _, _, pa = preview.getpixel((x, y))
                    self.assertAlmostEqual(pr*pa/255, red, delta=2)
                    self.assertAlmostEqual(pa, coverage, delta=1)
