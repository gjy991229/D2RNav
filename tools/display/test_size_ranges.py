"""Editor-only scale limits, packed placement widths and Windows shader probes."""
import re
import struct
import sys
import unittest
from zipfile import ZipFile

from tools.bin_full.compute import portable
from tools.display import advanced, monster_labels, pixel_editor
from tools.display import navwatch as nw
from tools.pixel import profiles, sdf


def words(data):
    return [int(v) for v in re.findall(r"(\d+)u", data.split("={", 1)[1].split("};", 1)[0])]


class SizeRanges(unittest.TestCase):
    def test_import_boundaries_and_defaults(self):
        for field, bounds in dict(fontSize=(12, 24), monsterLabelSize=(10, 24),
                                  contentScale=(50, 100), monsterScale=(50, 100),
                                  titleScale=(50, 125), lineScale=(50, 125)).items():
            self.assertEqual(nw.RANGES[field], bounds)
            for value in bounds:
                self.assertEqual(nw.settings({field: value})[field], value)
            for value in (bounds[0]-1, bounds[1]+1, True, 80.0):
                with self.assertRaises(ValueError, msg=field):
                    nw.settings({field: value})
        self.assertEqual(nw.editor_defaults()["contentScale"], 80)
        self.assertEqual(nw.settings({"lineScale": 60})["titleScale"], 100)

    def test_coverage_limit(self):
        for parent in range(50, 101):
            for child in range(50, 126):
                s = nw.DEFAULT | dict(separateScale=True, monsterScale=parent,
                                      titleScale=child, lineScale=175-child)
                for key in ("lineScale", "titleScale"):
                    result = advanced.text_scale(s, key)
                    self.assertEqual(result, min(100, parent*s[key]/100))
                    self.assertLessEqual(result, 100)
        s = nw.editor_defaults() | dict(titleScale=125, lineScale=50)
        self.assertEqual(advanced.text_scale(s, "titleScale"), 100)
        self.assertEqual(advanced.text_scale(s, "lineScale"), 40)
        self.assertEqual(advanced.text_scale(s | dict(contentScale=70), "titleScale"), 87.5)

    def test_consumer_scales_about_clamped_origin(self):
        source = profiles.source("zhCN", "Full")[0]
        s = nw.settings(dict(contentScale=70, separateScale=True, monsterScale=90,
                             titleScale=125, lineScale=50))
        result = pixel_editor.specialize(nw, source, s)
        self.assertIn("MONSTER_LOCAL(d.x+(rootX-center))/(1./0.9000)", result)
        self.assertIn("MONSTER_LOCAL(d.y)/(1./0.9000)", result)
        self.assertIn("-1.,mapPixelsPerUnit.y*(1./0.9000)", result)
        self.assertIn("edge*=mapPixelsPerUnit*ratio;", result)
        self.assertEqual(result.count("textPlate((1./0.9000),"), 2)
        self.assertEqual(result.count("textPlate(0.5000,"), 2)
        self.assertIn("MONSTER_LOCAL(d.x+rootX-origin)/0.5000", result)
        self.assertIn("overrideHue,mapPixelsPerUnit.y*0.5000", result)
        self.assertIn("d.y=(d.y+29.)/0.5000-29.", result)


@unittest.skipUnless(sys.platform == "win32" and (nw.ASSETS/"render.zip").is_file(),
                     "Windows renderer templates and fonts required")
class CaptionAssets(unittest.TestCase):
    def setUp(self):
        self.assets = ZipFile(nw.ASSETS/"render.zip")
        self.addCleanup(self.assets.close)

    def test_monster_ink_grows_without_changing_footprint(self):
        for lang in nw.LANGS:
            s = nw.settings(dict(language=lang))
            bank = self.assets.read("pixel/"+lang+"/markers.bin")
            sizes = []
            for size in (10, 22, 24):
                profile = s | dict(monsterLabelSize=size)
                tiles = sdf.title_tiles(bank, profile, 1, monster_labels.widths(s)[0])
                self.assertEqual(len(tiles), monster_labels.widths(s)[0])
                sizes.append(sum((word >> bit & 15) >= 8 for tile in tiles
                                 for word in tile for bit in range(0, 32, 4)))
            self.assertLess(sizes[0], sizes[1], lang)
            self.assertLess(sizes[1], sizes[2], lang)

    def test_placement_and_map_bank(self):
        for lang in nw.LANGS:
            for size in (12, 16, 21, 24):
                with self.subTest(lang=lang, size=size):
                    s = nw.settings(dict(mode="Map", language=lang, fontSize=size))
                    labels, widths, font, table, _, markers, *_ = pixel_editor.inputs(nw, s, self.assets)
                    raw = [run >> 15 for run in words(labels)]
                    raster = nw.caption_raster_size(s)
                    visible = [min(360, (w*size+raster-1)//raster) for w in raw]
                    self.assertIn(f"ADAPTIVE_MAX_WIDTH {max(visible)}.0", labels)
                    self.assertEqual(words(widths), [(15 << 8) | (6+(w+1)//2) if w else 0
                                                     for w in visible])
                    self.assertEqual(portable.caption_table(widths).count(b"i32"), 176)
                    src, art = profiles.assemble("Map", labels, widths, markers, font, table,
                                                 monster_labels.glyph_count(s), compact=True)
                    self.assertLessEqual(len(art), 65536)
                    self.assertIn(f"prismRows[{len(art)//16}]", src)

    def test_offscreen_navigation_sampler(self):
        """Render the actual Map sampler, separate from the game's draw pipeline."""
        from tools.display import render

        self.addCleanup(render.close)
        for lang in nw.LANGS:
            areas = []
            for size in (12, 21, 24):
                s = nw.settings(dict(mode="Map", language=lang, fontSize=size, monsters=False))
                labels, widths, font, table, *_ = pixel_editor.inputs(nw, s, self.assets)
                src, art = profiles.assemble("Map", labels, widths, b"", font, table, 0,
                                             compact=lang == "koKR", draw_monsters=False)
                rows = ",".join("uint4(%du,%du,%du,%du)" % row
                                for row in struct.iter_unpack("<4I", art))
                # The replay worker has no b7 binding. Inline only the navigation bank.
                sampler = src[src.index("#define ADAPTIVE_TEXT"):src.index("static const float paperAlpha")]
                probe = f"static const uint4 prismRows[{len(art)//16}]={{{rows}}};\n"
                probe += nw.caption_sampling(sampler, s) + """
float4 main(float4 p:SV_Position):SV_Target {
    uint id=uint(p.y/40.)+1;
    float2 pos=float2(p.x-320.,fmod(p.y,40.)-20.);
    return float4(textCoverage(id,pos),0.,0.,1.);
}"""
                image = render.render_rgb(nw.d3dcompile.compile_resolve(probe), "edge",
                                          "showcase", 640, 480).getchannel("R")
                areas.append(sum(image.histogram()[1:]))
                for i, packed in enumerate(words(widths)[1:13]):
                    box = image.crop((0, 40*i, 640, 40*i+40)).getbbox()
                    self.assertIsNotNone(box, (lang, size, i))
                    x0, y0, x1, y1 = box
                    self.assertTrue(5 <= y0 < y1 <= 35, box)
                    self.assertLessEqual(max(320-x0, x1-320), packed & 255)
            self.assertLess(areas[0], areas[1], lang)
            self.assertLess(areas[1], areas[2], lang)
