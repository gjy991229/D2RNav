"""Check the editor specializations without requiring Windows SDK or a GPU."""

from io import BytesIO
import unittest
from zipfile import ZipFile

from . import build, lighting, portable, studio


class PortableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.widths = (build.HERE / "nav/widths.hlsli").read_text(encoding="utf-8")
        cls.sizes = portable.caption_table(cls.widths)

    def test_static_paths_need_no_compiler(self):
        with ZipFile(BytesIO(), "w") as z:
            z.writestr("mod/" + portable.BIN, b"full")
            z.writestr("bin_navigation.bin", b"nav")
            z.writestr("bin_sizes", self.sizes)
            for mode in ("Head", "Feet", "Full", "Map"):
                for monsters in (True, False):
                    settings = dict(mode=mode, monsters=monsters, rangeX=80, rangeY=80, bottom=240)
                    result = portable.compile_bin(z, settings, self.widths, None, None)
                    self.assertEqual(result, b"full" if monsters else b"nav")

    def test_layout_fields_and_caption_table(self):
        sample = "call i32 @dx.op.binary.i32(i32 40, i32 %54, i32 877733906)\n"
        ir = sample + self.sizes.decode()
        template = studio.layout_template(ir, self.sizes)
        updated = portable.caption_table(self.widths.replace("3888u", "4110u"))
        result = portable.specialize(template, (10, 100, 440), updated)
        self.assertNotEqual(updated, self.sizes)
        self.assertEqual(result, b"add i32 0, 28861450\n" + updated)
        with self.assertRaises(ValueError):
            studio.layout_template(sample + ir, self.sizes)
        with self.assertRaises(ValueError):
            portable.specialize(template, (101, 15, 20), updated)
        with self.assertRaises(ValueError):
            portable.caption_table("uint4(0u, 1u, 2u, 3u)")

    def test_navigation_only_filters(self):
        with ZipFile(build.HERE.parent / "assets/lighting.zip") as filters:
            native = filters.read("filter.ll").decode().replace("\r", "")
            tail = filters.read("f.ll").decode().replace("\r", "")
            front = lighting.native_body(native, nav_only=True)
            grid = lighting.navigation_grid(tail)
        # The former player marker is now a valid native light in both modes.
        for ir in (lighting.native_body(native), tail, front, grid):
            self.assertNotIn("4.762500e+01", ir)
            self.assertEqual(ir.count("4.862500e+01"), 2)
            self.assertEqual(ir.count("1.286250e+02"), 2)
        for ir in (front, grid):
            self.assertEqual(ir.count("3.226250e+02"), 2)
            self.assertNotIn("5.196250e+02", ir)
            self.assertNotIn("0x3FB3333340000000", ir)
        self.assertNotIn("lamp.skip", front)
        self.assertIn("float %r437, 4.862500e+01", grid)
        self.assertNotIn("float %r454, 4.862500e+01", grid)
        self.assertIn("!{i32 8, i32 1, i32 8}", grid)
        self.assertNotIn(("2", "12"), lighting.resources(grid))
