"""Pixel checks for the editor sketch. No exports or game process required."""

import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from PIL import ImageChops

from tools.display import grid_preview as preview
from tools.display import navwatch as nw


class ResolutionPreview(unittest.TestCase):
    def test_fit_presets_and_resize(self):
        expected = {(1280, 720), (1280, 768), (1280, 800), (1600, 900), (1920, 1080), (1920, 1200),
                    (2560, 1440), (3440, 1440), (3840, 2160)}
        self.assertTrue(expected.issubset(preview.RESOLUTIONS))
        for resolution in preview.RESOLUTIONS:
            rw, rh = resolution
            for width, height in ((293, 200), (790, 310), (1040, 920), resolution):
                with self.subTest(viewport=(width, height), resolution=resolution):
                    w, h = preview.fit_size(width, height, resolution)
                    self.assertTrue(0 < w <= width and 0 < h <= height)
                    self.assertTrue(w == width or h == height)
                    self.assertLessEqual(abs(w*rh - h*rw), max(rw, rh)/2)

    def test_native_and_fitted_text(self):
        s = nw.editor_defaults("enUS") | dict(arrows=False, plateAlpha=0)
        original = deepcopy(s)
        small = preview.render(s, 640, 400, showmap=False, guides=False, resolution=(1280, 720))
        large = preview.render(s, 640, 400, showmap=False, guides=False, resolution=(3840, 2160))
        self.assertEqual(small.size, (640, 360))
        self.assertEqual(small.size, large.size)
        # Equal aspect ratios retain layout but sample different pixel grids.
        self.assertIsNotNone(ImageChops.difference(small, large).getbbox())
        native = preview.render(s, 1280, 720, resolution=(1280, 720))
        self.assertEqual(native.size, (1280, 720))
        self.assertIsNone(ImageChops.difference(native, preview.render(s, 1280, 720)).getbbox())
        self.assertEqual(s, original)

    def test_optional_cjk_fonts_missing(self):
        exists = Path.is_file

        def without_cjk(path):
            return path.name.lower() not in ("msyh.ttc", "malgun.ttf") and exists(path)

        preview.font.cache_clear()
        self.addCleanup(preview.font.cache_clear)
        with patch.object(Path, "is_file", without_cjk):
            for lang in nw.LANGS:
                self.assertIn(Path(preview.font(17, lang, "auto").path).name,
                              ("arial.ttf", "segoeui.ttf"))

    def test_hidden_focus_keeps_sample(self):
        s = nw.editor_defaults()
        # The standard preset suppresses named bosses at the group level.
        image = preview.render(s, 640, 360, focus=141)
        self.assertIsNone(ImageChops.difference(image, preview.render(s, 640, 360)).getbbox())

    def test_scene_visibility_matches_rendered_navigation(self):
        for mode, extra, context, visible in (
            ("Full", {"hiddenAreas": [75]}, {"area": 75}, False),
            ("Feet", {"town": False}, {"area": 75}, False),
            ("Head", {"act3": False}, {"area": 76}, False),
            ("Map", {"navRight": False}, {"home": "right"}, False),
            ("Map", {}, {"showmap": False}, False),
            ("Full", {"hiddenAreas": [75]}, {"area": 76, "showmap": False}, True),
            ("Head", {"town": False}, {"area": 76}, True),
            ("Full", {"hidden": [81, 167, 166, 92, 94]}, {"guides": False}, False),
            ("Full", {"hidden": [81, 167, 166, 92, 94]}, {"guides": True}, True),
        ):
            with self.subTest(mode=mode, config=extra, context=context):
                s = nw.editor_defaults(mode=mode) | extra
                original = deepcopy(s)
                opts = dict(width=640, height=400, resolution=(1280, 768), **context)
                image, active = preview.render_scene(s, **opts)
                blank = preview.render(s | dict(navigation=False), **opts)
                self.assertEqual(image.size, (640, 384))
                self.assertEqual(active["navigation"], visible)
                self.assertEqual(bool(ImageChops.difference(image, blank).getbbox()), visible)
                self.assertEqual(s, original)

    def test_map_guides_follow_projected_limits(self):
        # Leave only a nearby pin, so outlying arrows don't extend past the guides.
        s = nw.editor_defaults(mode="Map") | dict(hidden=[81, 167, 166, 92])
        for resolution in ((1920, 1200), (1920, 1080), (3440, 1440)):
            for home in nw.SIDES:
                with self.subTest(resolution=resolution, home=home):
                    opts = dict(home=home, resolution=resolution)
                    img = preview.render(s, 1920, 540, **opts)
                    off = preview.render(s | dict(navigation=False), 1920, 540, **opts)
                    l, t, r, b = ImageChops.difference(img, off).getbbox()
                    w, h = img.size
                    self.assertAlmostEqual((l+r)/2, w*dict(center=.5, left=1/6, right=5/6)[home], delta=1)
                    self.assertAlmostEqual((t+b)/2, h*(.5 if home == "center" else 1/6), delta=1)
                    # Pixel1024 uses 1080-high design units and half pitch on the corner maps.
                    if home == "center":
                        span = min(428, .24*2*w-16)
                    else:
                        span = min(285, .16*2*w-16)*.5/.70
                    # PIL draws both endpoints and reports the first excluded pixel as r.
                    self.assertAlmostEqual(r-1-l, span, delta=1)

    def test_map_visibility_and_status_details(self):
        s = nw.editor_defaults(mode="Map")
        opts = dict(width=730, height=410, resolution=(1600, 900), guides=False)
        off = preview.render(s, showmap=False, **opts)
        self.assertIsNone(ImageChops.difference(off, preview.scene(*off.size)).getbbox())
        normal = preview.render(s, **opts)
        empty = preview.render(s, status="noTargetsColor", **opts)
        searching = preview.render(s, status="searchingColor", **opts)
        missing = preview.render(s, status="missingColor", **opts)
        self.assertIsNone(ImageChops.difference(normal, empty).getbbox())
        self.assertIsNone(ImageChops.difference(searching, missing).getbbox())
        details = preview.render(s | dict(statusDetails=True), status="searchingColor", **opts)
        self.assertIsNotNone(ImageChops.difference(details, searching).getbbox())

    def test_panel_anchor_and_marker_palette(self):
        for mode in nw.MODES:
            with self.subTest(mode=mode):
                s = nw.editor_defaults(mode=mode) | dict(arrowTint=True, arrowColor="#F10ACD",
                                                         diamondTint=True, diamondColor="#AAA321")
                image = preview.render(s, 960, 540, resolution=(2560, 1440))
                colors = {rgb for _, rgb in image.getcolors(65536)}
                self.assertIn((241, 10, 205), colors)
                self.assertIn((170, 163, 33), colors)
                if mode in ("Head", "Feet"):
                    s.update(hidden=[81, 167, 166, 92], offsetX=105, offsetY=72, labels=False)
                    image = preview.render(s, 960, 540, showmap=False, guides=False)
                    l, t, r, b = ImageChops.difference(image, preview.scene(960, 540)).getbbox()
                    self.assertAlmostEqual((l+r)/2, 960*.605, delta=1)
                    self.assertAlmostEqual((t+b)/2, 540*nw.modes.panel_y(s), delta=1)

    def test_independent_text_scaling_and_cap(self):
        s = nw.editor_defaults() | dict(navigation=False, bossNames=False)
        opts = dict(resolution=(1920, 1080))
        for field, disable in (("titleScale", dict(names=False)), ("lineScale", dict(lineAlpha=0))):
            with self.subTest(field=field):
                blank = preview.render(s | disable, 960, 540, **opts)
                widths = []
                for size in (50, 100, 125):
                    image = preview.render(s | {field: size}, 960, 540, **opts)
                    l, _, r, _ = ImageChops.difference(image, blank).getbbox()
                    widths.append(r-l)
                self.assertLess(widths[0], widths[1])
                self.assertLess(widths[1], widths[2])
                # With 100% parent scale the two settings must hit the same safe cap.
                profile = s | dict(separateScale=True, monsterScale=100)
                full = preview.render(profile, 960, 540, **opts)
                capped = preview.render(profile | {field: 125}, 960, 540, **opts)
                self.assertIsNone(ImageChops.difference(full, capped).getbbox())
