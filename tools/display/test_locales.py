"""Offline checks for built-in navigation languages, edits and Resolve exports."""
from io import BytesIO
import json
import unittest
from unittest.mock import patch
from zipfile import Path as ZipPath, ZipFile

import compiler
import exporter
import nav
import render
import studio
import styles
import typeface
from scripts.wayfinder.compat.pso.check import Package
from scripts.wayfinder.core.captions import labels as release_labels
from test_hidden import visible_copy


# Independent spot checks on the game strings for IDs 20, 94, 167.
EXPECTED = {
    "zhCN": ("被遗忘的高塔", "毁灭的神庙", "传送点"),
    "sgCN": ("遗忘之塔", "残破神殿", "传送点"),
    "zhTW": ("遺忘之塔", "荒廢的神殿", "傳送平台"),
    "enUS": ("Forgotten Tower", "Ruined Temple", "Waypoint"),
    "koKR": ("잊힌 탑", "허물어진 사원", "순간이동진"),
}


class LocaleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(render.close)

    def test_catalog(self):
        meta = studio.setup()
        self.assertEqual(set(meta["locales"]), set(EXPECTED))
        self.assertEqual(meta["locales"], styles.LOCALIZED)
        targets = {str(i) for i, name in enumerate(styles.NAMES) if name}
        self.assertEqual(len(targets), 162)
        for lang, expected in EXPECTED.items():
            with self.subTest(lang=lang):
                table = styles.strict_json(styles.LOCALE_FILES[lang].read_bytes())
                names = meta["locales"][lang]
                self.assertEqual(set(table), targets)
                self.assertEqual(names, [table.get(str(i), "") for i in range(len(styles.NAMES))])
                self.assertEqual(sum(bool(s) for s in names), len(targets))
                self.assertEqual(tuple(names[i] for i in (20, 94, 167)), expected)
                self.assertEqual(names[47], names[92])
                self.assertEqual(len(set(names[66:73])), 7)
                typeface.validate_names(names)

    def test_default_matches_release(self):
        self.assertEqual(styles.LOCALE_FILES["sgCN"], styles.ROOT / "config/locales/sgCN.json")
        for mode in styles.MODES:
            profile = styles.defaults(mode)
            self.assertEqual(profile["locale"], "sgCN")
            names = styles.validate(profile)
            self.assertEqual(names, release_labels())
            self.assertEqual([names[i] for i in (1, 6, 94, 167)], ["萝格营地", "黑色荒地", "残破神殿", "传送点"])
            self.assertTrue(typeface.adaptive_text(names, profile))
            self.assertEqual(styles.imported(profile), profile)
            self.assertEqual(styles.validate(dict(profile, locale="compact")), styles.NAMES)

    def test_legacy_short_names(self):
        for mode in styles.MODES:
            original = dict(styles.defaults(mode), locale=styles.COMPACT)
            self.assertEqual(styles.imported(original), original)
            old = dict(original, locale="zhCN", labels={"20": "塔"})
            del old["labelsByLocale"]
            migrated = styles.imported(old)
            self.assertEqual(migrated, dict(original, labels={"20": "塔"}))
            self.assertEqual(styles.validate(migrated)[94], "毁灭神庙")
            official = dict(original, locale="zhCN")
            self.assertEqual(styles.validate(styles.imported(official))[94], "毁灭的神庙")
            # Imported translations used to be partial overlays on compact names.
            for lang in ("zhTW", "enUS"):
                partial = dict(old, locale=lang, labels={"20": EXPECTED[lang][0]})
                expected = styles.NAMES.copy()
                expected[20] = EXPECTED[lang][0]
                migrated = styles.imported(partial)
                self.assertEqual(styles.validate(migrated), expected)
                self.assertEqual(styles.imported(migrated), migrated)

    def test_separate_edits_and_shared_keys(self):
        # The two Sewers destinations share a game Key but remain independent IDs.
        labels = {"enUS": {"47": "Sewers A", "94": "Temple"}, "zhTW": {"47": "水道甲"}}
        for active, other in (("enUS", "zhTW"), ("zhTW", "enUS")):
            profile = dict(styles.defaults("head"), locale=active, labels=labels[active],
                           labelsByLocale={other: labels[other]}, hidden=[47])
            restored = styles.imported(styles.strict_json(json.dumps(profile)))
            self.assertEqual(restored, profile)
            names = styles.validate(restored)
            self.assertEqual(names[47], labels[active]["47"])
            self.assertEqual(names[92], styles.LOCALIZED[active][92])
            self.assertEqual(names[94], labels[active].get("94", EXPECTED[active][1]))
            self.assertEqual(styles.validate(dict(profile, labels={})), styles.LOCALIZED[active])
            self.assertEqual(styles.LOCALIZED[active][47], names[92])

    def test_invalid_inactive_edits(self):
        profile = dict(styles.defaults("edge"), locale="enUS")
        for edits in (None, [], {"enUS": {"20": "Tower"}}, {"fake": {"94": "Temple"}},
                      {"zhTW": []}, {"zhCN": {"146": "塔"}}, {"koKR": {"20": "x"*41}}):
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                styles.validate(dict(profile, labelsByLocale=edits))

    def test_localized_hidden_target(self):
        profile = dict(styles.defaults("head"), locale="enUS", labels={"94": "Temple"})
        frame = render.capture("head", "showcase")
        ids = {i for i, _, _ in render.SHOWCASE}
        code = compiler.compile_style(profile, active=ids)
        # Inactive edits should never reach this profile's shader or glyph atlas.
        alternate = dict(profile, labelsByLocale={"zhTW": {"94": "神殿"}})
        self.assertTrue(code == compiler.compile_style(alternate, active=ids))
        hidden = compiler.compile_style(dict(alternate, hidden=[20]), active=ids)
        args = ("head", "showcase", 1280, 720)
        actual = render.render_frame(hidden, *args)
        self.assertTrue(actual != render.render_frame(code, *args))
        with patch.object(render, "capture", return_value=visible_copy(frame, [20])):
            self.assertTrue(actual == render.render_frame(code, *args))

    def test_builtin_languages_three_modes(self):
        for mode in styles.MODES:
            seen = set()
            for lang in EXPECTED:
                with self.subTest(mode=mode, lang=lang):
                    if lang == "koKR" and not typeface.korean_available():
                        self.skipTest("Windows Malgun Gothic is not installed")
                    profile = styles.imported(dict(styles.defaults(mode), locale=lang))
                    self.assertEqual(styles.validate(profile), styles.LOCALIZED[lang])
                    view = dict(style=profile, scene="showcase", size=[1920,1080], background="scene")
                    quick, _, _ = studio.preview(dict(view, tier="quick"))
                    full, digest, _ = studio.preview(dict(view, tier="full"))
                    package = exporter.package(mode, compiler.compile_style(profile))
                    report = exporter.verify(mode, package)
                    # Even sgCN includes Izual and Lam Esen's Tome now. The pinned
                    # 2.2.1 archive has neither caption. Only Resolve should differ.
                    self.assertEqual(report["changedFiles"], [nav.PS])
                    self.assertEqual(report["csSha256"], exporter.info(mode)["csSha256"])
                    self.assertEqual(report["psSha256"], digest)
                    with ZipFile(BytesIO(package)) as archive:
                        code = Package(ZipPath(archive, nav.prefix(mode) + nav.PS))[0].code
                    actual = render.render_frame(code, mode, "showcase", *view["size"])
                    self.assertTrue(quick == full == actual)
                    self.assertNotIn(nav.digest(actual), seen)
                    seen.add(nav.digest(actual))


if __name__ == "__main__":
    unittest.main()
