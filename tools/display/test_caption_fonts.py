"""Automatic navigation font selection in the preview and portable export."""
from pathlib import Path
import re
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.display import grid_preview as preview, navwatch as nw, pixel_editor


class CaptionFonts(unittest.TestCase):
    def test_auto_follows_game_text_and_keeps_explicit_fonts(self):
        choose = nw.typeface.caption_font
        catalog = {"yahei", "arial", "segoe-ui", "malgun"}
        self.assertEqual(choose("enUS", "auto", catalog), "yahei")
        catalog.remove("yahei")
        self.assertEqual(choose("enUS", "auto", catalog), "arial")
        self.assertEqual(choose("koKR", "auto", catalog), "malgun")
        self.assertEqual(choose("zhCN", "auto", catalog), "yahei")
        self.assertEqual(choose("enUS", "yahei", catalog), "yahei")
        self.assertEqual(choose("enUS", "local-user", catalog), "local-user")
        self.assertEqual(choose("enUS", "auto", {"segoe-ui", "malgun"}), "segoe-ui")


@unittest.skipUnless((nw.ASSETS / "render.zip").is_file(), "Renderer templates required")
class CaptionExports(unittest.TestCase):
    def setUp(self):
        self.archive = ZipFile(nw.ASSETS / "render.zip")
        self.addCleanup(self.archive.close)
        self.addCleanup(self.clear_preview)

    @staticmethod
    def clear_preview():
        preview.font.cache_clear()
        preview._widths.cache_clear()

    def test_unchanged_presets_use_embedded_glyphs(self):
        with patch.object(nw.typeface, "_catalog", side_effect=AssertionError("font lookup")):
            for lang in nw.LANGS:
                s = nw.editor_defaults(lang, "Map")
                data = pixel_editor.inputs(nw, s, self.archive)
                self.assertEqual(data[2], self.archive.read(f"pixel/{lang}/labels.bin"))

    def test_absent_explicit_font_is_not_replaced(self):
        s = nw.editor_defaults("enUS") | dict(font="yahei")
        with patch.object(nw.typeface, "_catalog", return_value={}):
            with self.assertRaisesRegex(ValueError, "所选字体在本机不可用"):
                pixel_editor.inputs(nw, s, self.archive)

    def test_custom_english_layout_and_export_without_yahei(self):
        system = nw.typeface.SYSTEM
        is_file = Path.is_file
        for filename in ("arial.ttf", "segoeui.ttf"):
            if not (system / filename).is_file():
                self.skipTest(f"{filename} required")
            self.clear_preview()
            with patch.object(Path, "is_file", lambda p: is_file(p) and
                              (p.parent != system or p.name.lower() == filename)):
                self.assertEqual(Path(preview.font(17, "enUS", "auto").path), system / filename)
                for mode in nw.MODES:
                    for edit in (dict(fontSize=12), dict(fontSize=24), dict(renames={"81": "Hero"})):
                        with self.subTest(font=filename, mode=mode, edit=edit):
                            s = nw.editor_defaults("enUS", mode) | edit
                            preview.render(s, 640, 360, resolution=(1280, 720))
                            labels, _, font, table, hd, *_ = pixel_editor.inputs(nw, s, self.archive)
                            self.assertTrue(len(font) > table > 0 and hd)
                            runs = labels.split("labelRuns[")[1].split("={")[1].split("};")[0]
                            widths = [int(v) >> 15 for v in re.findall(r"(\d+)u", runs)]
                            size, raster = s["fontSize"], nw.caption_raster_size(s)
                            expected = [min(360, (w * size + raster - 1) // raster)
                                        for w in widths[:nw.typeface.LABEL_COUNT]]
                            layout = "edge" if mode in ("Full", "Map") else "head"
                            actual = preview._widths(tuple(nw.label_table(s)), "enUS", "auto", size, layout)
                            self.assertEqual(actual, expected)
                            self.assertEqual(s["font"], "auto")

                # Profiles can override the navigation locale independently of the monsters.
                s = nw.editor_defaults("zhCN") | dict(navLocale="enUS", fontSize=24)
                preview.render(s, 640, 360)
                nw.font_data(s)
                with self.assertRaisesRegex(ValueError, "缺少字符"):
                    nw.font_data(s | dict(renames={"81": "暗影"}))
