"""Configuration and generated table checks, independent of the SDK and GPU."""
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import nav
from scripts.wayfinder.core import navigation as cfg
from scripts.wayfinder.core.captions import NAMED_BOSSES
from scripts.wayfinder.dual import wire


class NavigationTests(unittest.TestCase):
    def test_release_number(self):
        with TemporaryDirectory() as tmp, patch.object(nav, "ROOT", Path(tmp)):
            path = Path(tmp) / "VERSION"
            for version in ("4.3.1", "4.4.0pre"):
                path.write_text(version + "\n", encoding="ascii")
                self.assertEqual(nav.version(), version)
            for version in ("04.4.0pre", "4.4pre", "4.4.0preview", "4.4.0pre/"):
                path.write_text(version, encoding="ascii")
                with self.assertRaises(ValueError):
                    nav.version()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / "settings.json"

    def override(self, obj):
        self.file.write_text(json.dumps(obj), encoding="utf-8")
        return self.file

    def test_default_catalog(self):
        self.assertEqual(cfg.CONFIG, nav.ROOT / "config")
        source = cfg.targets()
        # Identical adjacent leaves can share a literal. Evaluate the emitted
        # branch ranges so every ID is checked even after compression.
        expression = source.split("uint routeIds(uint id){", 1)[1].split("return ", 1)[1].split(";", 1)[0]
        tokens = iter(re.findall(r"id<\d+u|0x[0-9a-f]+u|[()?:]", expression))

        def expand(lo, hi):
            word = next(tokens)
            if word != "(":
                return [int(word[:-1], 16)] * (hi - lo)
            split = int(next(tokens)[3:-1])
            self.assertTrue(lo < split < hi)
            self.assertEqual(next(tokens), "?")
            left = expand(lo, split)
            self.assertEqual(next(tokens), ":")
            right = expand(split, hi)
            self.assertEqual(next(tokens), ")")
            return left + right

        first = expand(0, 137)
        self.assertIsNone(next(tokens, None))
        tail = {int(k): int(w, 16) for k, w in re.findall(r"if\(id==(\d+)\)return 0x([0-9a-f]+)u", source)}
        self.assertEqual(len(first), 137)
        for area, low in enumerate(first):
            self.assertEqual((low | tail.get(area, 0) << 32).to_bytes(8, "little"), wire.LABELS[area])
        self.assertEqual(sum(cfg.WAYPOINT in row for row in wire.LABELS), 39)
        self.assertEqual(wire.LABELS[80], bytes([94, 95, 81, 92, 92, 79, cfg.WAYPOINT, 0]))
        self.assertEqual(wire.LABELS[59][:2], bytes([0, 55]))
        self.assertEqual(wire.LABELS[105][:3], bytes([104, 106, 163]))
        self.assertEqual(wire.LABELS[94][:2], bytes([80, 169]))
        self.assertEqual(wire.LABELS[111], bytes([110, 112, cfg.WAYPOINT, 125]) + bytes(4))
        for area, target in ((133, 170), (134, 171), (135, 172)):
            self.assertEqual(wire.LABELS[area], bytes([target]) + bytes(7))
        self.assertEqual(wire.LABELS[136], bytes(8))
        self.assertTrue({163, 169, 170, 171, 172}.isdisjoint(NAMED_BOSSES))

    def test_filter_preserves_physical_doors(self):
        row = cfg.read_table(cfg.CONFIG / "targets.json")[40]
        ordered, hidden = cfg.display_order(row, [167, 47], 40)
        self.assertEqual(ordered, [row[4], row[1], row[0], row[2], row[3]])
        self.assertEqual(hidden, 0b11100)
        self.assertEqual(cfg.display_order(row, [], 40), (row, 31))
        self.assertIn("if(level==40)return 28u;", cfg.targets(selection=self.override({40: [167, 47]})))

    def test_locale_is_partial(self):
        base = cfg.labels()
        self.assertEqual((base[1], base[6], base[94], base[167]), ("萝格营地", "黑色荒地", "残破神殿", "传送点"))
        self.assertEqual(sum(bool(t) for t in base), 169)
        self.assertEqual(base[146:150], ["艾尼弗斯之树", "铁匠", "超级箱×2", "超级箱×1"])
        edited = cfg.labels(self.override({146: "树", 147: "铁匠位置"}))
        self.assertEqual(edited[146:150], ["树", "铁匠位置", *base[148:150]])
        self.assertEqual((base[163], base[169]), ("衣卒尔", "蓝·依森之书"))
        self.assertEqual(base[170:173], ["莉莉丝", "超级督瑞尔", "超级衣卒尔"])
        self.assertGreater(len(set("".join(base))), 256)
        self.assertEqual(cfg.labels(self.override({20: "Forgotten Tower"}))[20], "Forgotten Tower")
        translated = cfg.labels(self.override({167: "WP"}))
        self.assertEqual(translated[167], "WP")
        self.assertEqual([i for i, pair in enumerate(zip(base, translated)) if pair[0] != pair[1]], [167])

    def test_invalid_inputs(self):
        for obj in ({0: "X"}, {173: "X"}, {167: "A"*41}, {1: True}, {1: ""}):
            with self.assertRaises(ValueError):
                cfg.labels(self.override(obj))
        for obj in ({0: []}, {40: [47, 47, 47]}, {40: [True]}, {40: [21]}):
            with self.assertRaises(ValueError):
                cfg.targets(selection=self.override(obj))
        self.file.write_text('{"1": "A", "1": "B"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            cfg.labels(self.file)


if __name__ == "__main__":
    unittest.main()
