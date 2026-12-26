"""Korean imports use one Windows font for all display modes and all targets."""
from io import BytesIO
import json
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import Path as ZipPath, ZipFile

from PIL import Image

import compiler
import exporter
import nav
import render
import studio
import styles
import typeface
from scripts.wayfinder.compat.pso.check import Package


MALGUN = typeface.SYSTEM / "malgun.ttf"
needs_font = unittest.skipUnless(MALGUN.is_file(), "Windows Malgun Gothic is not installed")


def korean(mode):
    return dict(styles.defaults(mode), locale="koKR", font="malgun", previousFont="yahei")


class KoreanTests(unittest.TestCase):
    def test_editor_metadata(self):
        meta = studio.setup()
        self.assertNotIn("malgun", meta["fonts"])
        self.assertEqual(meta["korean"]["font"], "malgun")
        self.assertEqual(meta["korean"]["title"], "Malgun Gothic")
        self.assertEqual(meta["korean"]["locale"], "koKR")
        self.assertEqual(meta["korean"]["available"], MALGUN.is_file())
        self.assertEqual(meta["korean"]["names"], styles.KO_NAMES)
        with self.assertRaises(ValueError):
            styles.validate(dict(styles.defaults("edge"), font="malgun"))

    def test_legacy_profiles(self):
        for mode in styles.MODES:
            base = dict(styles.defaults(mode), locale=styles.COMPACT)
            old = {k: v for k, v in base.items() if k not in ("locale", "previousFont")}
            self.assertEqual(styles.imported(old), base)
            self.assertEqual(styles.imported(dict(old, labels={"20": "Tower"})),
                             dict(base, labels={"20": "Tower"}))
            # A single translation in a saved pre-locale profile must suffice.
            restored = styles.imported(dict(old, labels={"20": "탑"}))
            self.assertEqual(restored, dict(korean(mode), labels={"20": "탑"}))
            for bad in (None, False, 0, []):
                with self.subTest(mode=mode, previous=bad), self.assertRaises(ValueError):
                    styles.imported(dict(restored, previousFont=bad))

    def test_missing_system_font(self):
        original = Path.is_file
        with patch.object(Path, "is_file", lambda path: path != MALGUN and original(path)):
            self.assertFalse(studio.setup()["korean"]["available"])
            with self.assertRaisesRegex(ValueError, "Malgun Gothic|malgun.ttf"):
                compiler.compile_style(korean("edge"))

    @needs_font
    def test_lock_and_roundtrip(self):
        for mode in styles.MODES:
            source = dict(styles.defaults(mode), locale="koKR", font="song")
            locked = styles.imported(source)
            self.assertEqual(locked, dict(korean(mode), previousFont="song"))
            self.assertEqual(styles.imported(json.loads(json.dumps(locked))), locked)
            self.assertEqual(typeface._catalog()[locked["font"]][0], MALGUN)
            # Preview and export must enforce the lock even without the UI.
            for other in ("yahei", "song", "malgunbd"):
                with self.subTest(mode=mode, font=other), self.assertRaises(ValueError):
                    compiler.compile_style(dict(locked, font=other))
            for previous in (None, False, 0, [], "malgun", "../malgun.ttf"):
                with self.subTest(previous=previous), self.assertRaises(ValueError):
                    styles.validate(dict(locked, previousFont=previous))

    @needs_font
    def test_default_names_and_overrides(self):
        table = styles.strict_json((styles.HERE / "locales/koKR.json").read_bytes())
        self.assertEqual(len(table), 162)
        self.assertEqual(set(table), {str(i) for i, s in enumerate(styles.NAMES) if s})
        self.assertEqual([table[str(i)] for i in range(66, 73)],
                         [f"탈 라샤의 무덤 {n}" for n in range(1, 8)])
        self.assertEqual((table["140"], table["162"]), ("돌기둥", "진짜 무덤"))
        for mode in styles.MODES:
            profile = korean(mode)
            names = styles.validate(profile)
            self.assertEqual(names, [table.get(str(i), "") for i in range(len(styles.NAMES))])
            self.assertNotRegex("".join(names), "[一-鿿]")
            custom = styles.validate(dict(profile, labels={"20": "탑"}))
            self.assertEqual(custom[20], "탑")
            self.assertEqual(custom[94], "허물어진 사원")
            self.assertEqual(styles.validate(profile)[20], "잊힌 탑")
            self.assertEqual(styles.validate(styles.defaults(mode)), styles.LOCALIZED["sgCN"])

    @needs_font
    def test_preview_and_export(self):
        self.addCleanup(render.close)
        for mode in styles.MODES:
            profile = korean(mode)
            code = compiler.compile_style(profile)
            payload = exporter.package(mode, code)
            report = exporter.verify(mode, payload)
            self.assertEqual(report["changedFiles"], [nav.PS])
            self.assertEqual(report["csSha256"], exporter.info(mode)["csSha256"])
            with ZipFile(BytesIO(payload)) as archive:
                exported = Package(ZipPath(archive, nav.prefix(mode) + nav.PS))[0].code
            self.assertTrue(exported == code)
            for w, h in ((1280, 720), (1920, 1080)):
                with self.subTest(mode=mode, width=w):
                    view = dict(style=profile, scene="showcase", size=[w, h], background="scene")
                    quick, _, _ = studio.preview(dict(view, tier="quick"))
                    full, digest, _ = studio.preview(dict(view, tier="full"))
                    actual = render.render_frame(exported, mode, "showcase", w, h)
                    self.assertEqual(report["psSha256"], digest)
                    self.assertTrue(quick == full == actual)
                    with Image.open(BytesIO(actual)) as frame:
                        self.assertGreater(frame.getchannel("R").getextrema()[1], 200)


if __name__ == "__main__":
    unittest.main()
