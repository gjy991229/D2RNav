"""Special titles share one placement table between the UI, BIN and Grid."""

from copy import deepcopy
import json
import unittest

from tools.bin_full.ui import build as ui
from tools.display import monster_labels as labels, navwatch as nw, typeface
from tools.grid.release import package_settings


def descriptor(rows, glyph):
    lane = (ui.DESCRIPTORS + glyph) * 4
    return rows[lane:lane + 4]


def bitmap(rows, glyph):
    start = descriptor(rows, glyph)[0] // 8
    return rows[start:start + ui.GLYPH_SIDE**2 // 8]


class MonsterLabels(unittest.TestCase):
    def test_package_display_defaults(self):
        for lang in nw.LANGS:
            for mode in nw.MODES:
                default = nw.settings(dict(language=lang, mode=mode))
                package = nw.settings(package_settings(lang, mode))
                self.assertEqual(default["hidden"], [])
                self.assertEqual(default["contentScale"], 100)
                self.assertEqual(package["mapScale"], 100)
                self.assertEqual(package, default | {"hidden": [141, 142, 143, 145, 166],
                                                     "contentScale": 80, "statusDetails": False})
                self.assertEqual(labels.widths(package), labels.widths(default))

    def test_hd_tiles(self):
        for lang in nw.LANGS:
            s = nw.settings(dict(language=lang))
            data = labels.double_pixels(s)
            stride = 48 * 48 // 2
            count = labels.glyph_count(s)
            self.assertEqual(len(data), count * stride)
            for i in range(count):
                self.assertEqual(any(data[i*stride:(i+1)*stride]), i != count - 9, (lang, i))
            # Only the first half of a separator cell is drawn.
            for i in (15, count-4, count-3):
                tile = data[i*stride:(i+1)*stride]
                self.assertFalse(any(v for j, v in enumerate(tile) if j % 24 >= 12))

    def test_export_dependencies(self):
        quiet = dict(family=False, affixMask=0, immuneMask=0, auraMask=0,
                     crowns=False, bosses=False, names=False)
        modes = [
            ({}, True, False, True),
            (dict(dots=False), False, False, False),
            (dict(monsters=False), False, False, False),
            (dict(cowCache=False), True, False, False),
            (dict(affixMask=16), True, False, True),
            (dict(crowns=True), True, False, True),
            (dict(dots=False, crowns=True), True, False, False),
            (dict(dots=False, names=True), True, True, False),
            (dict(dots=False, bosses=True), True, True, False),
            (dict(dots=False, bosses=True, names=True), True, True, False),
            (dict(dots=False, names=True, family=True), True, False, False),
            (dict(dots=False, names=True, hiddenMonsterNames=list(labels.IDS)), False, False, False),
        ]
        for option in ("affixMask", "auraMask", "immuneMask"):
            modes.append(({option: 1, "dots": False, "names": True}, True, False, False))
        for config, monsters, minimal, cache in modes:
            raw = nw.settings(quiet | config)
            original = deepcopy(raw)
            effective = nw.effective(raw)
            self.assertEqual(raw, original)
            self.assertEqual((effective["monsters"], nw.positions_only(effective), effective["cowCache"]),
                             (monsters, minimal, cache), config)
        settings = nw.settings(dict(monsterLabels={"zhCN": {"1": "冥河"}}, cowSize=75))
        self.assertEqual(nw.monster_profile(settings, "Off"), settings | {"monsters": False})

    def test_empty_modifier_columns(self):
        for options in ({}, dict(affixMask=16), dict(affixes=False), dict(immunities=False),
                        dict(family=False, auras=False), dict(signalColors={"affixMask.4": "#FF0000"})):
            text = nw.monster(ui.source(), nw.settings(options))
            # The common layout handles filtered profiles too. Only a
            # nonempty family or aura can keep the plate with no columns.
            self.assertIn("if(!(mid|top)){mw=0u;iw=0u;}", text)
            self.assertEqual(text.count("uint divider=(mw&&iw)?sep:0u;"), 1)
            self.assertIn("if(!width)return 0;", text)
            self.assertIn("else if(type==17u)result=cowKingIcon(d);", text)
            self.assertNotIn("middle+mw+sep", text)

    def test_independent_symbol_tints(self):
        profile = nw.settings(dict(signalColors={"affixMask.4": "#FF0000",
                                                  "immuneMask.3": "#00FF00",
                                                  "auraMask.1": "#0000FF"}))
        text = nw.monster(ui.source(), profile)
        # Both lightning columns use glyph 5. Keep their colours independent.
        self.assertIn("glyph==5u && u<float(middle+mw)", text)
        self.assertIn("glyph==5u && u>=float(middle+mw)", text)
        self.assertIn("glyph==EXTRA_GLYPH+2u", text)
        for invalid in ({"immuneMask.6": "#FF0000"}, {"auraMask.1": "#12"}, {"x": 1}):
            with self.assertRaises(ValueError):
                nw.settings(dict(signalColors=invalid))

    @classmethod
    def setUpClass(cls):
        cls.raw = (ui.ASSETS / "glyphs.bin").read_bytes()
        cls.original = ui.pack_artwork(cls.raw)

    def check_layout(self, settings):
        widths = labels.widths(settings)
        count = labels.glyph_count(settings)
        rows = labels.artwork(self.raw, settings)
        self.assertEqual(len(rows), (ui.DESCRIPTORS + 19 * count) * 4)
        self.assertLess(len(rows), 4096 * 4)
        first = 16
        for i in labels.IDS:
            _, color, index, cells = descriptor(rows, i)
            self.assertEqual((first, widths[i - 1]), (index, cells))
            self.assertEqual(color >> 24, int(bool(cells) and labels.framed(settings, i)))
            first += cells
        self.assertEqual(first + 9, count)
        for glyph in range(count):
            address = (ui.DESCRIPTORS + count) * 32 + glyph * 24**2
            self.assertEqual(descriptor(rows, glyph)[0], address)
        for j in range(24):
            g = j if j < 16 else j + count - 24
            old = j if j < 16 else j + 70
            self.assertEqual(descriptor(self.original, old)[1], descriptor(rows, g)[1] & 0xffffff)
            if settings["language"] == "zhCN":
                self.assertEqual(bitmap(self.original, old), bitmap(rows, g))
        return rows

    def test_default(self):
        profile = nw.settings({})
        self.assertEqual({k: profile[k] for k in labels.DEFAULT_PROFILE}, labels.DEFAULT_PROFILE)
        names = "".join(labels.name(profile, i) for i in labels.IDS)
        self.assertEqual(names, "冥鬼月安督墨波巴衣鸦格罗召尼铁海牛分塔马科")
        self.assertEqual([i for i in labels.IDS if labels.framed(profile, i)], [1, 2, 3])
        self.assertEqual(profile["hiddenMonsterNames"], [17])
        self.assertEqual(labels.widths(profile), (1,) * 16 + (0,) + (1,) * 4)
        for lang in labels.ORIGINAL:
            self.assertEqual(labels.widths(nw.settings(dict(language=lang)))[16], 0)
        self.assertEqual(labels.glyph_count(profile), 45)
        rows = self.check_layout(profile)
        self.assertEqual(rows, ui.artwork())
        self.assertEqual(bitmap(rows, 17), bitmap(self.original, 21))  # 鬼, not 电
        self.assertEqual(bitmap(rows, 22), bitmap(self.original, 37))  # 波
        self.assertNotEqual(bitmap(rows, 20), bitmap(self.original, 28))  # 督, not 都

    def test_hidden(self):
        s = nw.settings(dict(hiddenMonsterNames=[1, 4, 21], bossNames=False))
        self.assertEqual(labels.widths(s), (0, 1, 1) + (0,) * 18)
        self.check_layout(s)
        s = nw.settings(dict(hiddenMonsterNames=list(labels.IDS)))
        self.assertFalse(nw.effective(s)["names"])
        self.check_layout(s)

    def test_original(self):
        original = dict(enumerate(labels.ORIGINAL["zhCN"], 1))
        s = nw.settings(dict(hiddenMonsterNames=[], monsterLabels={"zhCN": {str(i): name for i, name in original.items()}}))
        self.assertEqual(labels.widths(s), ui.TITLE_CELLS)
        self.check_layout(s)

    def test_localized_overrides_and_style(self):
        values = dict(monsterLabels={"zhCN": {"2": "电鬼"}, "enUS": {"2": "Soul"}}, dangerFrame=False,
                      monsterLabelFrames={"2": True}, monsterLabelColors={"2": "#1144aa"})
        s = nw.settings(json.loads(json.dumps(values)))
        self.assertEqual(labels.name(s, 2), "电鬼")
        self.assertEqual(labels.name(s | dict(language="enUS"), 2), "Soul")
        self.assertEqual(labels.name(s | dict(language="koKR"), 2), "영혼")
        self.assertEqual([i for i in labels.IDS if labels.framed(s, i)], [2])
        rows = self.check_layout(s)
        first = descriptor(rows, 2)[2]
        self.assertEqual(descriptor(rows, first)[1] & 0xffffff, 0xaa4411)
        self.assertEqual(descriptor(rows, first + 1)[1] & 0xffffff, 0xaa4411)
        self.assertEqual(s["renames"], {})
        self.assertEqual(s["labelsByLocale"], {})
        before = deepcopy(s)
        for preset in ("Off", "Crown", "Prism", "Pulse"):
            active = nw.monster_profile(s, preset)
            self.assertEqual(active["monsterLabels"], s["monsterLabels"])
        self.assertEqual(before, s)

    def test_reject_invalid_import(self):
        for change in (
            dict(monsterLabels={"zhCN": {"0": "任"}}), dict(monsterLabels={"zhCN": {"22": "任"}}),
            dict(monsterLabels={"unknown": {"1": "任"}}), dict(monsterLabelSize=25),
            dict(monsterLabelFrames={"1": 1}), dict(monsterLabelColors={"1": "fff"}),
            dict(hiddenMonsterNames=[True]), dict(hiddenMonsterNames=[1, 1]),
            *(dict(monsterLabels={"zhCN": {"2": value}}) for value in
              ("", "  ", "前 ", "超长文字七个字", "a" * 13, "a\nb", "e\u0301", 2)),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                nw.settings(change)

    @unittest.skipUnless((typeface.SYSTEM / "msyhbd.ttc").is_file(), "Windows Chinese font required")
    def test_maximum(self):
        for size in nw.RANGES["monsterLabelSize"]:
            s = nw.settings(dict(monsterLabelSize=size, hiddenMonsterNames=[], monsterLabels={
                "zhCN": {str(i): "恰好六个汉字" for i in labels.IDS}
            }))
            self.assertEqual(labels.widths(s), (6,) * 21)
            self.assertEqual(len(self.check_layout(s)) // 4, 3277)

    def test_translated_symbols(self):
        for lang, file in (("enUS", "arialbd.ttf"), ("koKR", "malgun.ttf")):
            if not (typeface.SYSTEM / file).is_file():
                continue
            s = nw.settings(dict(language=lang))
            base = self.check_layout(s)
            other = s | dict(monsterLabels={lang: {"2": "S"}})
            renamed = self.check_layout(other)
            self.assertNotEqual(len(base), len(renamed))
            for i in list(range(16)) + list(range(-8, 0)):
                self.assertEqual(bitmap(base, i % labels.glyph_count(s)),
                                 bitmap(renamed, i % labels.glyph_count(other)))


if __name__ == "__main__":
    unittest.main()
