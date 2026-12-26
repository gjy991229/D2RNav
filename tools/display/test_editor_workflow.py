"""Real Tk interactions in the integrated editor, independent of release packaging."""
import gc
import json
import tkinter as tk
import unittest
from copy import deepcopy
from pathlib import Path
from string import Formatter
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tools.display import desktop, editor_about, editor_messages, target_messages
from tools.display import editor_i18n as ui


class EditorMessages(unittest.TestCase):
    def test_templates_and_preferences(self):
        self.addCleanup(ui.set_language, ui.language())

        def fields(text):
            return sorted(name for _, name, _, _ in Formatter().parse(text) if name)

        for key, pair in (editor_messages.MESSAGES | target_messages.MESSAGES).items():
            self.assertEqual(len(pair), 2)
            for message in pair:
                self.assertTrue(message, key)
                self.assertEqual(fields(message), fields(key), key)
        with TemporaryDirectory() as tmp, patch.object(ui, "preference_file", return_value=Path(tmp)/"lang"):
            ui.load_language()
            self.assertEqual(ui.language(), "zh")
            for key in ("ko", "en"):
                ui.set_language(key)
                self.assertTrue(ui.save_language())
                ui.set_language("zh")
                ui.load_language()
                self.assertEqual(ui.language(), key)
                with self.assertRaises(ValueError) as raised:
                    desktop.nw.settings({"fontSize": 25})
                error = ui.error_text(raised.exception)
                self.assertNotIn("范围", error)
                self.assertIn("12", error)
                self.assertIn("24", error)
                self.assertIn("fontSize", error)
            ui.preference_file().write_bytes(b"\xff")
            ui.load_language()
            self.assertEqual(ui.language(), "zh")


class Workflow(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ui.set_language, ui.language())
        ui.set_language("zh")
        self.root = tk.Tk()
        self.root.attributes("-alpha", 0)
        self.editor = desktop.Editor(self.root)
        self.addCleanup(self.close)
        self.errors = []
        self.root.report_callback_exception = lambda kind, exc, tb: self.errors.append(exc)
        self.root.geometry("988x625")
        self.root.update()
        self.editor.preview()

    def close(self):
        self.root.update()
        self.editor.close()
        del self.editor, self.root
        gc.collect()
        self.assertFalse(self.errors)

    def test_interface_is_independent_of_game_labels_and_history(self):
        e = self.editor
        e.set("fontSize", 24)
        e.set("renames", {"81": "任务"})
        e.preview_area = 81
        e.expanded = set(desktop.advanced.GROUPS)
        e.tab("导航")
        before = deepcopy((e.s, e.past, e.future))
        with patch.object(ui, "save_language", return_value=True):
            for key in ("en", "ko", "zh"):
                e.interface.current(list(ui.LANGUAGES).index(key))
                e.interface.event_generate("<<ComboboxSelected>>")
                self.root.update()
                self.assertEqual(ui.language(), key)
                self.assertEqual(e.active, "导航")
                self.assertEqual(e.preview_area, 81)
                self.assertEqual(e.lang.get(), "简体中文")
                self.assertEqual(e.tabs["导航"]["text"], ui.tr("导航"))
                self.assertEqual(e.scroll.combos["markerShape"].get(), ui.tr("菱形"))
                self.assertEqual((e.s, e.past, e.future), before)
                e.preview()
                for widget in (*e.tabs.values(), *e.modes.values(), *e.home_buttons.values(),
                               e.dim, e.interface, e.lang, e.guides, e.zoom, e.guide_text):
                    self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth()-2)
                if key != "zh":
                    for tab in ("布局", "怪物", "导航"):
                        e.tab(tab)
                        c = e.scroll
                        for item in c.find_all():
                            if c.type(item) == "text":
                                self.assertNotRegex(c.itemcget(item, "text"), r"[\u4e00-\u9fff]")
                        for combo in c.combos.values():
                            self.assertNotRegex(str(combo["values"]), r"[\u4e00-\u9fff]")
        e.history(False)
        self.assertEqual(e.s["renames"], {})
        self.assertEqual(e.s["fontSize"], 24)

    def test_pan_reset_and_drag(self):
        e = self.editor
        before = deepcopy(e.s)
        e.dim.current(desktop.grid_preview.RESOLUTIONS.index((3440, 1440)))
        e.dim.event_generate("<<ComboboxSelected>>")
        e.preview()
        self.assertEqual(e.resolution, (3440, 1440))
        self.assertAlmostEqual(e.asset.width()/e.asset.height(), 3440/1440, delta=.01)
        e.start_move(SimpleNamespace(x=210, y=1))
        self.assertFalse(e.dragging)
        e.view("right")
        e.guide = False
        e.preview_area, e.preview_status = 75, "missingColor"
        e.monster_focus, e.focus = 4, 20
        e.toggle_zoom()
        e.preview()
        initial = e.pan
        e.start_move(SimpleNamespace(x=200, y=100))
        e.move(SimpleNamespace(x=245, y=110))
        self.assertEqual(e.pan, (initial[0]-45, initial[1]-10))
        e.end_move(None)
        e.reset_preview()
        self.assertEqual(e.resolution, (1920, 1080))
        self.assertEqual(e.home, "center")
        self.assertTrue(e.map_on and e.guide and not e.actual_size)
        self.assertFalse(any((e.monster_focus, e.focus, e.preview_area, e.preview_status)))
        self.assertEqual(e.s, before)
        self.assertFalse(e.past)
        e.set("mode", "Feet", True)
        e.preview()
        e.start_move(SimpleNamespace(x=220, y=110))
        e.move(SimpleNamespace(x=320, y=90))
        e.end_move(None)
        self.assertEqual(len(e.past), 2)
        self.assertNotEqual(e.s["offsetX"], 0)
        self.assertNotEqual(e.s["offsetY"], 0)
        e.history(False)
        self.assertEqual(e.s, before | {"mode": "Feet"})

    def test_canvas_click_and_hidden_scene_preserve_layout(self):
        e = self.editor
        e.dim.current(desktop.grid_preview.RESOLUTIONS.index((1280, 768)))
        e.dim.event_generate("<<ComboboxSelected>>")
        e.tab("怪物")
        self.root.update()
        self.assertEqual(e.resolution, (1280, 768))

        def gesture(dx=0, dy=0):
            canvas = e.canvas
            x, y = canvas.winfo_width() // 2, canvas.winfo_height() // 2
            canvas.event_generate("<ButtonPress-1>", x=x, y=y)
            if dx or dy:
                canvas.event_generate("<B1-Motion>", x=x+dx, y=y+dy)
            canvas.event_generate("<ButtonRelease-1>", x=x+dx, y=y+dy)

        # Preserve even an existing redo entry on click and pointer jitter.
        e.set("rangeY", 65)
        e.history(False)
        e.preview()
        self.assertTrue(e.future)
        before = deepcopy((e.s, e.past, e.future))
        gesture()
        gesture(2, -1)
        self.assertEqual((e.s, e.past, e.future), before)
        gesture(0, -54)
        self.assertNotEqual(e.s["rangeY"], before[0]["rangeY"])
        self.assertEqual(len(e.past), 1)
        e.history(False)
        self.assertEqual(e.s, before[0])

        for mode, extra in (
            ("Full", dict(hiddenAreas=[75])),
            ("Head", dict(town=False)),
            ("Feet", dict(act3=False)),
            ("Head", dict(hidden=[81, 167, 166, 92, 94])),
        ):
            with self.subTest(mode=mode, config=extra):
                e.preview_area = 75
                e.replace(desktop.nw.editor_defaults(mode=mode) | extra)
                e.preview()
                self.assertEqual(e.guide_text["text"], ui.tr("当前配置未显示导航，保留原有布局设置。"))
                before = deepcopy((e.s, e.past, e.future))
                gesture()
                gesture(45, -50)
                self.assertEqual((e.s, e.past, e.future), before)
        e.toggle_zoom()
        e.preview()
        self.assertEqual(e.detail_image.size, (1280, 768))
        pan = e.pan
        gesture(24, 10)
        self.assertEqual(e.pan, (pan[0]-24, pan[1]-10))
        self.assertEqual((e.s, e.past, e.future), before)

    def test_precision_input_and_group_reset(self):
        e = self.editor
        c = e.scroll
        e.tab("怪物")
        e.jump.current(list(c.sections).index("怪物文字与底板"))
        e.jump.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertIn("titleScale", c.controls)
        c.focus_key = "titleScale"
        c.focus_force()
        c._keyboard(SimpleNamespace(keysym="F2"))
        self.root.update()
        field = c.entry
        for value in (126, 123):
            field.delete(0, "end")
            field.insert(0, str(value))
            field.event_generate("<Return>")
            self.root.update()
            if value == 126:
                self.assertIsNotNone(c.entry)
                self.assertEqual(e.s["titleScale"], 100)
        self.assertIsNone(c.entry)
        self.assertEqual(e.s["titleScale"], 123)
        self.assertIn("98.4%", e.scale_hint())
        e.set("monsterLabelSize", 24)
        e.set("lineAlpha", 58)
        c.controls["restore.怪物文字与底板"].activate()
        self.assertEqual((e.s["titleScale"], e.s["lineAlpha"], e.s["monsterLabelSize"]), (100, 100, 24))
        e.history(False)
        self.assertEqual((e.s["titleScale"], e.s["lineAlpha"]), (123, 58))
        e.expand_sections()
        self.assertTrue(c.advanced_sections <= e.expanded)
        e.expand_sections()
        self.assertFalse(c.advanced_sections & e.expanded)

    def test_masks_and_apply_monster(self):
        e = self.editor
        e.tab("怪物")
        e.set("affixMask", 17, True)
        e.set("signalColors", {"affixMask.1": "#ABABAB"}, True)
        for action, expected in ((2, 46), (1, 0), (0, 63)):
            e.scroll.controls[f"affixMask.mask{action}"].activate()
            self.assertEqual(e.s["affixMask"], expected)
            self.assertEqual(e.s["signalColors"], {"affixMask.1": "#ABABAB"})
        before = deepcopy(e.s)
        win = desktop.MonsterNames(e)
        win.attributes("-alpha", 0)
        win.current = 4
        win.fill()
        win.name.set("安姐")
        win.apply()
        self.assertEqual(e.monster_focus, 4)
        self.assertEqual(e.s["monsterLabels"]["zhCN"]["4"], "安姐")
        e.preview()
        e.history(False)
        self.assertEqual(e.s, before)

    def test_about_and_local_subpages(self):
        e = self.editor
        initial = deepcopy(e.s)
        for key in ui.LANGUAGES:
            with patch.object(ui, "save_language", return_value=True):
                e.interface.current(list(ui.LANGUAGES).index(key))
                e.interface.event_generate("<<ComboboxSelected>>")
                self.root.update()
            win = e.about()
            win.attributes("-alpha", 0)
            self.root.update()
            self.assertIn(ui.tr("关于"), win.title())
            self.assertTrue(win.names)
            self.assertEqual(len(set(win.names)), len(win.names))
            with patch.object(win, "clipboard_clear"), patch.object(win, "clipboard_append") as copy:
                win.copy_button.invoke()
                copy.assert_called_once_with(editor_about.QQ_GROUP)
                self.assertEqual(win.copy_button["text"], ui.tr("已复制"))
            with patch.object(editor_about.os, "startfile", create=True) as open_url:
                for url in editor_about.LINKS.values():
                    win.visit(url)
                    open_url.assert_called_with(url)
                    self.assertIn("/D2RNav", url)
            for action in (win.thanks_button, win.support_button, win.license_button):
                action.invoke()
                self.root.update()
                self.assertTrue(win.panel.winfo_ismapped())
                self.assertLessEqual(win.winfo_height(), self.root.winfo_height())
                if action is win.support_button:
                    self.assertEqual(len(win.pictures), 2)
                    self.assertTrue(all(p.width() > 180 for p in win.pictures))
                win.back()
                self.root.update()
                self.assertTrue(win.home.winfo_ismapped())
            win.back()
        self.assertEqual(e.s, initial)
        self.assertEqual(e.past, [])

    def test_pending_numeric_input_and_wheel(self):
        e = self.editor
        c = e.scroll
        e.tab("导航")
        for combo in (e.interface, e.dim, e.lang, e.jump, c.combos["font"]):
            old = combo.get()
            combo.event_generate("<MouseWheel>", delta=-120)
            self.root.update()
            self.assertEqual(combo.get(), old)
        c.edit_value(c.controls["fontSize"])
        c.entry.delete(0, "end")
        c.entry.insert(0, "25")
        with TemporaryDirectory() as tmp, patch.object(desktop.filedialog, "asksaveasfilename") as save:
            save.return_value = str(Path(tmp)/"config.json")
            e.save()
            save.assert_not_called()
            c.entry.delete(0, "end")
            c.entry.insert(0, "24")
            e.save()
            self.assertEqual(json.loads(Path(save.return_value).read_text("utf-8"))["fontSize"], 24)
            self.assertIsNone(c.entry)

    def switch_game_language(self, locale):
        e = self.editor
        with patch.object(desktop.targets.typeface, "korean_available", return_value=True):
            e.lang.current(list(desktop.nw.LANGS).index(locale))
            e.change_lang(None)
        self.assertEqual(e.s["language"], locale)

    def test_game_font_round_trip(self):
        e = self.editor
        for original in ("auto", "yahei-bold"):
            e.set("font", original)
            self.switch_game_language("koKR")
            self.switch_game_language("zhCN")
            self.assertEqual(e.s["font"], original)

    def test_korean_return_font_follows_undo_and_redo(self):
        e = self.editor
        e.set("font", "yahei-bold")
        self.switch_game_language("koKR")
        self.switch_game_language("enUS")
        e.set("font", "segoe-ui")
        self.switch_game_language("koKR")
        for redo, expected in ((False, "yahei-bold"), (True, "segoe-ui"), (False, "yahei-bold")):
            for _ in range(3):
                e.history(redo)
            self.assertEqual(e.s["language"], "koKR")
            self.assertEqual(e.target_style()["previousFont"], expected)
        self.switch_game_language("zhCN")
        self.assertEqual(e.s["font"], "yahei-bold")

    def test_reset_and_import_clear_korean_return_font(self):
        e = self.editor
        e.set("font", "segoe-ui")
        self.switch_game_language("koKR")
        profile = deepcopy(e.s)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "ko.json"
            path.write_text(json.dumps(profile), encoding="utf-8")
            with (
                patch.object(desktop.filedialog, "askopenfilename", return_value=str(path)),
                patch.object(desktop.messagebox, "askyesno", return_value=True),
            ):
                for action in (e.standard, e.load, e.reset):
                    action()
                    self.assertEqual(e.previous_font, "auto")
                    e.history(False)
                    self.assertEqual(e.s, profile)
                    self.assertEqual(e.previous_font, "segoe-ui")
        e.standard()
        self.switch_game_language("zhCN")
        self.assertEqual(e.s["font"], "auto")
