"""Renderer revision guards without a shader compiler or production bundle."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.display import navwatch
from tools.grid import render_inputs


class RenderInputs(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_template_sources(self):
        paths = ("config/targets.json", "tools/display/locales/koKR.json",
                 "scripts/wayfinder/core/map/izual.hlsli", "tools/pixel/ui/geometry.hlsl",
                 "tools/pixel/assets/zhCN/labels.bin", "tools/bin_full/compute/session.hlsli",
                 "tools/pixel/compute/monster/monster.hlsli", "tools/pixel/profiles.py",
                 "tools/display/d3dcompile.py", "tools/display/grid_link.py",
                 "scripts/wayfinder/core/build.py", "tools/bin_full/build.py",
                 "tools/bin_full/ui/build.py", "tools/bin_full/ui/units.py",
                 "scripts/wayfinder/mod_metadata.py")
        for name in paths:
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"original")
        with ZipFile(BytesIO(), "w") as archive:
            archive.writestr("bin_full.ll", b"original")
            archive.comment = render_inputs.stamp(archive, render_inputs.fingerprint(self.root))
            render_inputs.verify(archive, self.root)
            for name in paths:
                with self.subTest(name=name):
                    p = self.root / name
                    p.write_bytes(b"modified")
                    with self.assertRaisesRegex(ValueError, "tools.grid.bundle"):
                        render_inputs.verify(archive, self.root)
                    p.write_bytes(b"original")

    def test_replaced_member_and_missing_stamp(self):
        stamp = b""
        inputs = render_inputs.fingerprint(self.root)
        for content in (b"current", b"old"):
            with ZipFile(BytesIO(), "w") as archive:
                archive.writestr("bin_full.ll", content)
                archive.comment = stamp
                with self.assertRaisesRegex(ValueError, "tools.grid.bundle"):
                    render_inputs.verify(archive, self.root)
                stamp = render_inputs.stamp(archive, inputs)

    def test_source_export_refuses_old_bundle_before_writing_mod(self):
        with ZipFile(self.root / "render.zip", "w") as archive:
            archive.writestr("bin_full.ll", b"old")
        with patch.object(navwatch, "ASSETS", self.root):
            with self.assertRaisesRegex(ValueError, "tools.grid.bundle"):
                navwatch.export({}, self.root)
        self.assertFalse((self.root / "D2RNav").exists())
