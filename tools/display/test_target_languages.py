"""Target UI language, filtered edits and translation import at the minimum window size."""
import gc
import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from tkinter import ttk
from types import SimpleNamespace
from unittest.mock import Mock, patch

from tools.display import desktop
from tools.display import editor_i18n as ui

targets = desktop.targets


class HiddenTargets(targets.TargetWindow):
    def deiconify(self):
        self.attributes("-alpha", 0)
        super().deiconify()


class TargetLanguages(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ui.set_language, ui.language())
        self.root = tk.Tk()
        self.root.attributes("-alpha", 0)
        self.addCleanup(self.close)
        self.errors = []
        self.root.report_callback_exception = lambda kind, exc, tb: self.errors.append(exc)
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TCombobox", padding=5)
        self.root.update()
        profile = desktop.nw.settings({"language": "enUS"})
        self.style = desktop.Editor.target_style(SimpleNamespace(s=profile))

    def close(self):
        self.root.destroy()
        gc.collect()
        self.assertFalse(self.errors)

    def window(self, lang, on_focus=None):
        ui.set_language(lang)
        window = HiddenTargets(self.root, self.style, Mock(), on_focus)
        window.geometry("980x570")
        self.root.update()
        return window

    def test_categories_and_independent_resets(self):
        for lang in ("zh", "en", "ko"):
            with self.subTest(lang=lang):
                w = self.window(lang)
                self.assertEqual(w.tree.heading("#0", "text"), ui.tr("隐藏"))
                self.assertEqual(w.language.get(), "English")
                self.assertEqual(w.model.style, self.style)
                w.query.set("020")
                self.assertEqual(w.shown, [20])
                w.name.set("任务")
                w.hex.set("#0123AB")
                w._toggle_one()
                w.reset_color.invoke()
                self.assertEqual(w.model.name(20), "任务")  # User text equal to a UI key.
                self.assertEqual(w.model.style["hidden"], [20])
                self.assertEqual(w.model.style["colors"], {})
                w.hex.set("#123456")
                w.reset_name.invoke()
                self.assertEqual(w.model.name(20), "Forgotten Tower")
                self.assertEqual(w.model.style["colors"], {"20": "#123456"})
                self.assertEqual(w.model.style["hidden"], [20])
                w._reset()
                self.assertEqual(w.model.style, self.style)
                w.query.set("")
                w.kind.current(w.kinds.index("boss"))
                w.kind.event_generate("<<ComboboxSelected>>")
                self.root.update()
                bosses = sorted(desktop.nw.NAMED_BOSSES)
                self.assertEqual(sorted(w.shown), bosses)
                w._toggle_shown()
                self.assertEqual(self.style["hidden"], [])
                w.commit()
                w.on_apply.assert_called_once_with(self.style | {"hidden": bosses})

    def test_preview_selection_is_transient_and_skips_hidden_or_duplicate_samples(self):
        for target, hidden, expected in ((20, False, 20), (20, True, None), (94, False, None)):
            with self.subTest(target=target, hidden=hidden):
                focus = Mock()
                w = self.window("en", on_focus=focus)
                w.query.set(f"{target:03}")
                if hidden:
                    w._toggle_one()
                w.commit()
                focus.assert_called_once_with(expected)
                w.on_apply.assert_called_once_with(self.style | {"hidden": [target] if hidden else []})

    def test_import_controls_and_source_language(self):
        for lang in ("zh", "en", "ko"):
            with self.subTest(lang=lang):
                w = self.window(lang)
                example = targets.styles.HERE / "examples/game-translation.json"
                with patch.object(targets.filedialog, "askopenfilenames", return_value=[example]):
                    w._import()
                w.reference.current(w.model.languages.index("koKR"))
                w._change_source()
                self.root.update()
                self.assertEqual(w.view.get(), ui.tr("翻译匹配"))
                self.assertEqual(w.model.source, "koKR")
                self.assertEqual(w.model.style, self.style)
                self.assertEqual(w.file_value.get("1.0", "end-1c"), w.model.matches[w.selection].text)
                for widget in (w.apply_button, w.reset_name, w.reset_color, w.single,
                               w.bulk, w.matches, w.view, w.kind, w.counts):
                    self.assertTrue(widget.winfo_ismapped(), widget)
                    self.assertGreaterEqual(widget.winfo_width(), widget.winfo_reqwidth(), widget)
                    self.assertGreaterEqual(widget.winfo_height(), widget.winfo_reqheight(), widget)
                w.destroy()

    def test_translation_errors_keep_filename_and_row(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "任务.json"
            path.write_text('[{"Key":"Waypoint", "enUS":"WP"}, {}]', encoding="utf-8")
            bad = Path(folder) / "encoding.json"
            bad.write_bytes(b"\xff")
            for lang, message in (("zh", "第 2 条"), ("en", "Entry 2"), ("ko", "2번째")):
                ui.set_language(lang)
                draft = targets.TargetDraft(self.style)
                with self.assertRaisesRegex(ValueError, f"任务[.]json · {message}"):
                    draft.load([path])
                with self.assertRaisesRegex(ValueError, ui.tr("请提供 UTF-8 游戏翻译 JSON")):
                    draft.load([bad])
                self.assertFalse(draft.files)
                self.assertEqual(draft.style, self.style)
