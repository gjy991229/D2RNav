"""Logic tests for the native target manager. No Tk root or running game needed."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import desktop_common as common
import desktop_targets as ui
from desktop import Editor
import styles
import typeface


class TargetEditorTests(unittest.TestCase):
    def test_editor_defaults_reset_and_standard(self):
        from desktop import nw
        initial = nw.editor_defaults()
        self.assertEqual((initial["language"], initial["mode"]), ("zhCN", "Full"))
        editor = Mock(s=nw.settings(dict(language="koKR", mode="Feet", contentScale=95)))
        with patch("desktop.messagebox.askyesno", return_value=True):
            Editor.reset(editor)
        editor.replace.assert_called_once_with(initial)
        for lang in nw.LANGS:
            for mode in nw.MODES:
                editor.s.update(language=lang, mode=mode)
                Editor.standard(editor)
                actual = editor.replace.call_args.args[0]
                self.assertEqual(actual, initial | dict(language=lang, mode=mode))
                self.assertFalse(actual["namedBosses"])
                self.assertEqual(actual["hidden"], [])
                standard = nw.settings(nw.package_settings(lang, mode))
                self.assertEqual(nw.effective(actual), nw.effective(standard | dict(namedBosses=False)))
        self.assertEqual(nw.settings({"mode": "Map"})["contentScale"], 100)

    def setUp(self):
        self.original = styles.defaults("edge")
        self.draft = ui.TargetDraft(self.original)
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)

    def file(self, name, entries):
        path = self.folder/name
        path.write_text(json.dumps(entries, ensure_ascii=False), encoding="utf-8-sig")
        return path

    def test_integrated_categories_and_manual_font(self):
        from navwatch import settings
        editor = Mock(s=settings(dict(font="malgun", bossNavTint=True)))
        draft = ui.TargetDraft(Editor.target_style(editor))
        self.assertEqual(draft.category(94), "normal")
        self.assertEqual(draft.category(168), "quest")
        self.assertEqual(draft.category(163), "quest")
        self.assertEqual(draft.category(169), "quest")
        self.assertEqual(draft.color(166), editor.s["bossNavColor"])
        Editor.accept_targets(editor, draft.style)
        self.assertEqual(editor.replace.call_args.args[0]["font"], "malgun")

    def test_standard_button_restores_quest_directions(self):
        from navwatch import LANGS, MODES, effective, settings
        for language in LANGS:
            for mode in MODES:
                with self.subTest(language=language, mode=mode):
                    editor = Mock(s=settings(dict(language=language, mode=mode, hidden=[154, 155, 157])))
                    Editor.standard(editor)
                    preset = editor.replace.call_args.args[0]
                    self.assertEqual(effective(preset)["hidden"], [141, 142, 143, 145, 166])
                    self.assertEqual(effective(preset | {"namedBosses": True})["hidden"], [])

    def test_reset_presets_and_language_cycle(self):
        from navwatch import DEFAULT, MODES
        for mode in MODES:
            editor = Mock(s=DEFAULT | {"mode":mode})
            profile = Editor.target_style(editor)
            original = profile.copy()
            self.assertEqual(profile["locale"], "sgCN")
            self.assertEqual(common.base_names(profile), styles.LOCALIZED["sgCN"])
            self.assertEqual(common.language_keys(profile), ["sgCN", "compact", "zhCN", "zhTW", "enUS", "koKR"])
            with patch.object(typeface, "korean_available", return_value=True):
                for lang in (*common.language_keys(profile), "sgCN"):
                    common.switch_language(profile, lang)
                    self.assertEqual(common.base_names(profile), styles.LOCALIZED.get(lang, styles.NAMES))
            self.assertEqual(profile, original)

    def test_filter_hide_reset_and_cancel(self):
        d = self.draft
        self.assertEqual(d.filter("", 0)[:len(ui.SAMPLES)], list(ui.SAMPLES))
        self.assertEqual(d.filter("", 1), list(ui.SAMPLES))
        self.assertEqual(len(d.filter("", 0)), 162)
        self.assertEqual(d.filter("荒廢的神殿", 0), [94])
        self.assertEqual(d.filter("forgotten tower", 0), [20])
        self.assertEqual(d.filter("020", 0), [20])
        d.hide(d.filter("Sewers Level 1", 0), True)
        self.assertEqual(sorted(d.filter("", 2)), [47, 92])
        d.set_name(92, "西水道")
        d.style["colors"]["92"] = "#EE0022"
        d.hide([47], False)
        self.assertEqual(d.filter("", 3), [92])
        self.assertEqual(d.color(92), "#EE0022")
        self.assertEqual(self.original, styles.defaults("edge"))
        d.reset(92)
        self.assertEqual(d.style, self.original)

    def test_songgang_custom_import_and_profile_roundtrip(self):
        d = self.draft
        self.assertEqual(d.locale, "sgCN")
        self.assertEqual(common.language_keys(d.style)[:2], ["sgCN", "compact"])
        d.switch("compact")
        d.set_name(20, "古塔")
        d.load([self.file("松岗.json", {"Forgotten Tower": {"sgCN": "高塔入口"}})])
        self.assertEqual(d.adopt([20]), 1)
        self.assertEqual(d.locale, "sgCN")
        self.assertEqual(d.name(94), "残破神殿")
        d.hide([94], True)
        path = self.folder/"边缘.display.json"
        common.write_output(path, common.profile_bytes(d.style))
        loaded = ui.TargetDraft(common.read_profile(path))
        self.assertEqual(loaded.name(20), "高塔入口")
        loaded.switch("compact")
        self.assertEqual(loaded.name(20), "古塔")
        self.assertEqual(loaded.style["hidden"], [94])

    def test_portable_export_protects_packages(self):
        exe = self.folder/"developer"/"D2RNavBuilder.exe"
        target = self.folder/"packages"/"D2RNavEdge.zip"
        target.parent.mkdir()
        target.write_bytes(b"baseline")
        with patch.object(sys, "frozen", True, create=True), patch.object(sys, "executable", str(exe)):
            with self.assertRaisesRegex(ValueError, "packages"):
                common.write_output(target, b"custom")
            self.assertEqual(target.read_bytes(), b"baseline")
            custom = self.folder/target.name
            common.write_output(custom, b"custom")
            self.assertEqual(custom.read_bytes(), b"custom")

    def test_language_overrides_and_validation(self):
        d = self.draft
        d.switch("compact")
        d.set_name(20, "古塔")
        d.switch("sgCN")
        self.assertEqual(d.name(20), styles.LOCALIZED["sgCN"][20])
        d.set_name(20, "塔")
        d.switch("enUS")
        d.set_name(20, "W"*41)
        self.assertTrue(d.problem())
        with self.assertRaises(ValueError):
            d.switch("sgCN")
        for bad in ("A\nB", " A", "a\u0301", "ÿc1", " "):
            d.set_name(20, bad)
            self.assertTrue(d.problem())
        d.set_name(20, "W"*40)
        d.validate()
        d.set_name(20, "")
        self.assertEqual(d.name(20), "Forgotten Tower")
        d.switch("sgCN")
        self.assertEqual(d.name(20), "塔")
        d.switch("compact")
        self.assertEqual(d.name(20), "古塔")
        self.assertEqual(self.original["labels"], {})

    def test_language_lock(self):
        d = self.draft
        d.load([styles.HERE/"examples/game-translation.json"])
        d.match("koKR")
        self.assertEqual(d.locale, styles.DEFAULT_LOCALE)
        with patch.object(typeface, "korean_available", return_value=False):
            with self.assertRaisesRegex(ValueError, "Malgun"):
                d.adopt([20])
            self.assertEqual(d.style, self.original)
        with patch.object(typeface, "korean_available", return_value=True):
            self.assertEqual(d.adopt([20]), 1)
            self.assertEqual(d.style["font"], "malgun")
            self.assertEqual(d.name(20), "잊힌 탑")
            self.assertEqual(d.name(94), "허물어진 사원")
            d.match("zhTW")
            self.assertEqual(d.adopt([20]), 1)
            self.assertEqual(d.name(20), "遺忘之塔")
            self.assertEqual(d.style["font"], "yahei")

    def test_references_merge_and_protect_edits(self):
        d = self.draft
        left = self.file("left.json", [
            {"Key":"Forgotten Tower", "id":94, "enUS":"Tower"},
            {"Key":"Tal Rasha's Tomb", "enUS":"Tomb"},
            {"Key":"Waypoint", "enUS":"WP"},
            {"Key":"Black Marsh", "enUS":"W"*41},
            {"Key":"Ruined Temple", "enUS":"Temple"}])
        right = self.file("right.json", [
            {"Key":"Ruined Temple", "enUS":"Dungeon"}, {"Key":"Diablo", "enUS":"Boss"}])
        d.load([left, right])
        self.assertEqual(d.source, "enUS")
        self.assertEqual(d.matches[20].text, "Tower")
        self.assertEqual(len(d.filter("", 4)), 12)
        self.assertEqual(len(d.filter("", 5)), 9)
        self.assertEqual(d.matches[66].warning, "共用键")
        self.assertEqual(d.matches[94].warning, "译名冲突")
        self.assertEqual(d.matches[6].warning, "超过长度限制")
        self.assertEqual(d.candidates(ui.IDS, False), [167, 20, 168])
        d.adopt([66])
        self.assertEqual(d.name(66), "Tomb")
        self.assertNotEqual(d.name(67), "Tomb")
        d.set_name(20, "My tower")
        d.switch("compact")
        self.assertEqual(d.candidates(ui.IDS, False), [167, 168])
        self.assertEqual(d.candidates(ui.IDS, True), [167, 20, 168])
        self.assertEqual(d.adopt(d.candidates([167], False)), 1)
        self.assertEqual(d.name(20), "My tower")
        self.assertEqual(d.name(167), "WP")
        with self.assertRaises(ValueError):
            d.adopt([94])
        with self.assertRaises(ValueError):
            d.load([left, self.file("bad.json", {"x":1})])
        self.assertEqual(d.matches[94].warning, "译名冲突")
        d.clear_files()
        self.assertFalse(d.matches)
        self.assertEqual(d.name(167), "WP")

    def test_atlas_capacity_keeps_previous_overrides(self):
        d = self.draft
        d.switch("enUS")
        d.set_name(20, "Old tower")
        d.load([self.file("long.json", [
            {"Key": "Forgotten Tower", "enUS": "塔" * 40},
            {"Key": "Waypoint", "enUS": "WP"}])])
        with patch.object(typeface, "MAX_GLYPHS", d.glyph_count()):
            self.assertEqual(d.adopt(d.candidates(ui.IDS, True)), 1)
            self.assertEqual(d.name(20), "Old tower")
            self.assertEqual(d.name(167), "WP")
            self.assertFalse(d.problem())


if __name__ == "__main__":
    unittest.main()
