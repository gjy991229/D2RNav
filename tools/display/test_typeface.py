"""Caption safety checks. Run directly with Python and Pillow on Windows."""
import hashlib
from math import hypot
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import shutil
import unittest
from unittest.mock import patch

import styles
import typeface
from scripts.wayfinder.catalog import font_hlsl
from scripts.wayfinder.particle.typeface import atlas as shipped_atlas


class TypefaceTests(unittest.TestCase):
    def test_original_bits(self):
        for mode in ("head", "feet"):
            style = dict(styles.defaults(mode), fontSize=19)
            expected = shipped_atlas(names=styles.NAMES)
            self.assertTrue(typeface.atlas(styles.NAMES, style, mode).startswith(expected))

    def test_reference_edge_rows(self):
        def packed(source):
            table = source.split("fontRows[3114]={")[1].split("};")[0]
            words = [int(v) for v in re.findall(r"(\d+)u", table)]
            return struct.pack("<12456I", *words)

        style = dict(styles.defaults("edge"), fontSize=16)
        names = styles.NAMES.copy()
        result = packed(typeface.atlas(names, style, "edge"))
        self.assertTrue(result == packed(font_hlsl(names)))
        # The original D2RNavM Compose permutations all have this identical
        # 49,824-byte table. Remove only captions added since that baseline.
        self.assertEqual(names[167:169], ["小站", "迪亚波罗"])
        added = [163, 167, 168, 169]
        for i in added:
            names[i] = ""
        original = packed(typeface.atlas(names, style, "edge"))
        self.assertEqual(hashlib.sha256(original).hexdigest(),
                         "4fc001553451373b0e8e96a184cf64bfee39ee95f021d1ec4a078bb4f9ad3230")
        self.assertEqual([i for i in range(173)
                          if original[288*i:288*(i+1)] != result[288*i:288*(i+1)]], added)

    def test_every_available_builtin_and_integer_size(self):
        count = len(set("".join(styles.NAMES)))
        for font in typeface.fonts().keys() & typeface.BUILTINS.keys():
            for mode, (lo, hi) in typeface.SIZES.items():
                self.assertEqual(styles.limits(mode)["fontSize"], (lo, hi))
                for size in range(lo, hi + 1):
                    with self.subTest(font=font, mode=mode, size=size):
                        style = dict(styles.defaults(mode), font=font, fontSize=size,
                                     outline=True, shadow=True)
                        result = typeface.atlas(styles.NAMES, style, mode)
                        if size > (16 if mode == "edge" else 19):
                            self.assertIn("#define ADAPTIVE_TEXT 1", result)
                            self.assertIn("#define TILE_X 22u", result)
                            self.assertLess(result.count("uint4("), 4096 - 160)
                        else:
                            self.assertEqual(result.count("uint4("), 173 * 18 if mode == "edge" else count * 15)
                        self.assertIn("#define TEXT_OUTLINE 1", result)
                        self.assertIn("#define TEXT_SHADOW 1", result)
                        self.assertTrue(result.isascii())

    def test_full_cell_plus_effects_has_clearance_at_the_cut_and_round_corners(self):
        # Dimensions after the 1-texel shadow/outline. Even a glyph filling
        # its cell must fit the four-character caption, including its corners.
        # Edge has an extra texel per side for its reconstruction filter.
        for x, y, half_w, half_h, cut in [(34, 11, 38, 12, 3), (41, 12, 44, 15, 4),
                                         (40.5, 13.5, 44, 15, 4)]:
            spare_x, spare_y = half_w - x, half_h - y
            self.assertGreaterEqual(min(spare_x, spare_y), 1.)
            self.assertGreaterEqual(spare_x + spare_y - cut, 1.)
            self.assertLess(hypot(max(0., 5 - spare_x), max(0., 5 - spare_y)), 4.2)

    def test_reject_invalid_text_and_font_metrics(self):
        for mode, (lo, hi) in typeface.SIZES.items():
            for size in (lo - 1, hi + 1, float(hi), True):
                with self.assertRaises(ValueError):
                    typeface.atlas(styles.NAMES, dict(styles.defaults(mode), fontSize=size), mode)
        for text in ("A"*(typeface.MAX_CHARS+1), "\U00013000", "x\u0301", "x\n", " WP", "WP ", "\u200b", True):
            names = styles.NAMES.copy()
            names[167] = text
            with self.assertRaises(ValueError):
                typeface.atlas(names, styles.defaults("edge"), "edge")

    def test_legacy_glyph_budget_boundary(self):
        names = styles.NAMES.copy()
        # Use enough distinct extra letters to reach the exact cap even
        # when new names consume part of the previously free glyph budget.
        remaining = typeface.LEGACY_GLYPHS - len(set("".join(names)))
        self.assertIn(remaining, range(5))
        names[137] = "ABCD"[:remaining]
        self.assertEqual(len(set("".join(names))), typeface.LEGACY_GLYPHS)
        overflow = names.copy()
        overflow[138] = "Q"
        typeface.validate_names(overflow)
        self.assertEqual(len(set("".join(overflow))), typeface.LEGACY_GLYPHS + 1)
        for m, size in (("edge", 16), ("head", 19)):
            # Current defaults use 21px, which would always select the adaptive atlas.
            style = dict(styles.defaults(m), fontSize=size)
            source = typeface.atlas(names, style, m)
            self.assertNotIn("#define ADAPTIVE_TEXT 1", source)
            self.assertLessEqual(source.count("uint4(") + 2 * len(names), 4096 - 100)
            self.assertIn("#define ADAPTIVE_TEXT 1", typeface.atlas(overflow, style, m))

    def test_wide_latin_letters_fit_compact_and_bold(self):
        names = styles.NAMES.copy()
        names[167] = "WP"
        for font in {"yahei", "yahei-bold"} & typeface.fonts().keys():
            for mode in ("edge", "head"):
                style = dict(styles.defaults(mode), font=font)
                for size in typeface.SIZES[mode]:
                    with self.subTest(font=font, mode=mode, size=size):
                        typeface.atlas(names, dict(style, fontSize=size), mode)

    def test_preview_table_maps_to_full_rows(self):
        def vectors(source, key):
            table = source.split(f"uint4 {key}[")[1].split("};")[0]
            return re.findall(r"uint4\([^)]+\)", table)

        live = {20, 79, 81, 92, 94, 95, 163, 167, 168, 169}
        names = styles.NAMES.copy()
        # Only 站 is unique to 小站. A second new letter would exceed
        # the legacy budget and switch to a different table format.
        names[167] = "W"
        self.assertLessEqual(len(set("".join(names))), typeface.LEGACY_GLYPHS)
        for mode in ("edge", "head", "feet"):
            opts = dict(styles.defaults(mode), fontSize=16 if mode=="edge" else 19, outline=True, shadow=True)
            full = typeface.atlas(names, opts, mode)
            small = typeface.atlas(names, opts, mode, active=live)
            self.assertLess(len(small), len(full))
            with self.assertRaises(ValueError):
                typeface.atlas(names, opts, mode, active={173})
            if mode == "edge":
                rows = vectors(full, "fontRows")
                expected = [r for i in sorted(live) for r in rows[i*18:(i+1)*18]]
                self.assertEqual(vectors(small, "fontRows"), expected)
                continue
            chars = sorted(set("".join(names)))
            preview = sorted(set("".join(names[i] for i in live)))
            for key, height in (("regular", 11), ("compact", 4)):
                rows = vectors(full, key)
                expected = [r for c in preview for i in [chars.index(c)] for r in rows[i*height:(i+1)*height]]
                self.assertEqual(vectors(small, key), expected)

    def test_font_id_cannot_be_a_path(self):
        style = styles.defaults("edge")
        with TemporaryDirectory() as folder, patch.object(typeface, "LOCAL", Path(folder).resolve()):
            path = Path(folder) / "local.ttc"
            shutil.copyfile(typeface.SYSTEM / "msyh.ttc", path)
            key, = [key for key in typeface.fonts() if key.startswith("local-")]
            self.assertEqual(typeface.atlas(styles.NAMES, dict(style, font=key), "edge"),
                             typeface.atlas(styles.NAMES, style, "edge"))
            for name in ("../local.ttc", str(path), "local.ttc", key + ".."):
                with self.assertRaises(ValueError):
                    typeface.atlas(styles.NAMES, dict(style, font=name), "edge")


if __name__ == "__main__":
    unittest.main()
