"""Windows Tk interaction checks. Run with python -B -m unittest tools.display.test_settings_canvas."""
import gc
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from tools.display import desktop, settings_canvas


class SettingsInteraction(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.attributes("-alpha", 0)
        self.editor = desktop.Editor(self.root)
        self.canvas = self.editor.scroll
        self.addCleanup(self._close_editor)
        self.errors = []
        self.root.report_callback_exception = lambda kind, exc, tb: self.errors.append(exc)
        self.root.update()

    def _close_editor(self):
        self.editor.close()
        del self.canvas, self.editor, self.root
        # Finalize Tk callback cycles here, before the GPU tests start timer threads.
        gc.collect()

    def tearDown(self):
        self.root.update()
        self.assertFalse(self.errors)

    def center(self, key):
        c = self.canvas
        left, top, right, bottom = c.controls[key].box
        c.yview_moveto(max(0, top - 80) / (c.y + 8))
        self.root.update_idletasks()
        x, y = int((left + right) / 2), int((top + bottom) / 2 - c.canvasy(0))
        self.assertTrue(0 <= y < c.winfo_height(), (key, y))
        self.assertEqual(c._hit(SimpleNamespace(x=x, y=y)).key, key)
        return x, y

    def click(self, key, button=1):
        x, y = self.center(key)
        self.canvas.event_generate(f"<ButtonPress-{button}>", x=x, y=y)
        self.canvas.event_generate(f"<ButtonRelease-{button}>", x=x, y=y)
        self.root.update_idletasks()

    def test_scroll_controls(self):
        e, c = self.editor, self.canvas
        e.tab("怪物")
        self.assertIn("manageNames", c.controls)
        self.click("names")
        self.assertFalse(e.s["names"])
        self.assertNotIn("manageNames", c.controls)
        e.history(False)
        self.assertIn("manageNames", c.controls)
        self.click("bit.affixMask.4")
        self.assertEqual(e.s["affixMask"], 47)
        with patch.object(settings_canvas.colorchooser, "askcolor", return_value=(None, "#123456")):
            self.click("affixMask.4")
            self.click("dotColor")
        self.assertEqual(e.s["signalColors"], {"affixMask.4": "#123456"})
        self.assertEqual(e.s["dotColor"], "#123456")
        self.click("affixMask.4", 3)
        self.click("dotColor", 3)
        self.assertEqual(e.s["signalColors"], {})
        self.assertEqual(e.s["dotColor"], desktop.nw.DEFAULT["dotColor"])
        self.click("Off")
        self.assertNotIn("dots", c.controls)
        self.click("Prism")
        self.assertIn("dots", c.controls)
        self.click("怪物文字与底板")
        self.assertIn("lineScale", c.controls)
        self.click("怪物文字与底板")
        self.assertNotIn("lineScale", c.controls)

    def test_slider_drag_reset_history(self):
        c, e = self.canvas, self.editor
        x, y = self.center("rangeX")
        c.event_generate("<Button-1>", x=x, y=y)
        c.event_generate("<B1-Motion>", x=0, y=y)
        self.assertEqual(e.s["rangeX"], 10)
        c.event_generate("<B1-Motion>", x=c.width, y=y)
        c.event_generate("<ButtonRelease-1>", x=c.width, y=y)
        self.assertEqual(e.s["rangeX"], 100)
        e.history(False)
        self.assertEqual(e.s["rangeX"], 80)
        e.history(True)
        self.assertEqual(e.s["rangeX"], 100)
        c._double(SimpleNamespace(x=c.right - 5, y=y))
        self.assertEqual(e.s["rangeX"], 80)
        c.focus_key = "rangeX"
        c._keyboard(SimpleNamespace(keysym="Left"))
        self.assertEqual(e.s["rangeX"], 79)
        e.tab("导航")
        self.click("navigation")
        e.tab("布局")
        self.assertNotIn("rangeX", c.controls)
        self.click("navigation")
        self.assertIn("rangeX", c.controls)

    def test_standard_size_reset_and_empty_import(self):
        c, e = self.canvas, self.editor
        standard = desktop.nw.editor_defaults()
        self.assertEqual(e.s, standard)
        self.assertEqual(standard["contentScale"], 80)
        e.set("contentScale", 95)
        _, y = self.center("contentScale")
        c._double(SimpleNamespace(x=c.right - 5, y=y))
        self.assertEqual(e.s, standard)
        e.set("contentScale", 100)
        self.click("contentScale", 3)
        self.assertEqual(e.s, standard)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "profile.json"
            with patch.object(desktop.filedialog, "askopenfilename", return_value=str(path)):
                # A nonempty old profile retains its original missing fields.
                path.write_text(json.dumps({"mode": "Map"}), encoding="utf-8-sig")
                e.load()
                self.assertEqual(e.s["contentScale"], 100)
                self.assertTrue(e.s["namedBosses"] and e.s["statusDetails"])
                path.write_text("{}", encoding="utf-8-sig")
                e.load()
                self.assertEqual(e.s, standard)
                e.history(False)
                self.assertEqual(e.s["mode"], "Map")

    def test_all_pages_and_dropdowns(self):
        e, c = self.editor, self.canvas
        e.expanded = set(desktop.advanced.GROUPS)
        seen = set()
        for mode in desktop.nw.MODES:
            e.s.update(mode=mode, eliteDots=True)
            for title in ("布局", "导航", "怪物"):
                e.tab(title)
                self.root.update_idletasks()
                seen.update(c.controls)
                seen.update(c.combos)
                for key, control in c.controls.items():
                    left, top, right, bottom = control.box
                    point = SimpleNamespace(
                        x=(left + right) / 2, y=(top + bottom) / 2 - c.canvasy(0)
                    )
                    self.assertIs(c._hit(point), control, key)
        self.assertTrue(desktop.advanced.DEFAULT.keys() <= seen)
        e.tab("导航")
        cb = c.combos["corners"]
        cb.current(1)
        cb.event_generate("<<ComboboxSelected>>")
        self.assertEqual(e.s["corners"], "round")
        count = len(c.winfo_children())
        with patch.object(e, "schedule") as schedule:
            for _ in range(3):
                for title in ("怪物", "布局", "导航"):
                    e.tab(title)
            schedule.assert_not_called()
        self.assertEqual(len(c.winfo_children()), count)
        self.assertEqual(cb.current(), 1)
        e.standard()
        self.assertEqual(cb.current(), 0)
