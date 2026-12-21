"""Offline invariants. No installed game, editor or GPU required."""

import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.pixel import profiles, release


def unpack(bitmap):
    return bytes((byte >> shift) & 3 for byte in bitmap for shift in (0, 2, 4, 6))


class PixelRelease(unittest.TestCase):
    def test_promote(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source, target = root / "build.zip", root / "packages" / "mod.zip"
            source.write_bytes(b"previous")
            release.promote(source, target)
            source.write_bytes(b"new")
            with patch.object(release.shutil, "copyfile", side_effect=OSError):
                with self.assertRaises(OSError):
                    release.promote(source, target)
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertEqual(list(target.parent.iterdir()), [target])
            release.promote(source, target)
            self.assertEqual(target.read_bytes(), b"new")

    def test_profiles(self):
        programs = set()
        for lang in profiles.LANGUAGES:
            for mode in profiles.MODES:
                with self.subTest(lang=lang, mode=mode):
                    src, art = profiles.source(lang, mode)
                    self.assertIn(f"#define MAP_MODE {int(mode == 'Map')}", src)
                    self.assertIn(f"#define PANEL_MODE {int(mode in ('Head','Feet'))}", src)
                    self.assertIn(f"prismRows[{len(art)//16}]", src)
                    self.assertIn("#define COW_CACHE 1", src)
                    words = src.split("static const uint omitted[6]={", 1)[1].split("};", 1)[0]
                    mask = [int(word.removesuffix("u")) for word in words.split(",")]
                    hidden = [i for i in range(173) if mask[i // 32] & (1 << (i % 32))]
                    self.assertEqual(hidden, [141, 142, 143, 145, 166])
                    self.assertIn("1.00f*scale-abs(length(d)-4.4f*scale)", src)
                    self.assertIn("coverageCell(px,fixedFarm)", src)
                    self.assertNotIn("unitsFont(", src)
                    self.assertNotIn("#include", src)
                    self.assertLess(len(art), 65536)
                    programs.add(src)
        self.assertEqual(len(programs), 12)
        head = profiles.source("zhCN", "Head")[0]
        feet = profiles.source("zhCN", "Feet")[0]
        self.assertEqual(head.replace("PANEL_Y 0.347000", "PANEL_Y 0.597000"), feet)

    def test_geometry_inputs(self):
        vertex = profiles.read(profiles.UI / "geometry.hlsl")
        self.assertEqual(vertex.count("register("), 1)
        self.assertIn("register(b0)", vertex)
        self.assertNotIn("Texture", vertex)
        self.assertNotIn("SV_ClipDistance", vertex)

    def test_ko_map_lossless(self):
        folder = profiles.ASSETS / "koKR"
        table = json.loads(profiles.read(folder / "layout.json"))["tableBytes"]
        blob = (folder / "labels.bin").read_bytes()
        starts = blob[:table]
        letters = [a & 511 for a, in struct.iter_unpack("<I", starts) if a != 0xffffffff]
        count = max(letters) + 1
        packed, width, height = profiles.compact_ink(blob[table:], count, 22, 24)
        self.assertEqual((count, width, height), (209, 19, 20))
        new = unpack(packed)
        restored = bytearray(len(blob[table:]) * 4)
        for tile in range(count):
            for y in range(height):
                src = (tile * height + y) * width
                dst = (tile * 24 + y) * 22
                restored[dst:dst+width] = new[src:src+width]
        self.assertEqual(unpack(blob[table:]), restored)
        self.assertTrue(profiles.source("koKR", "Map")[1].endswith(starts + packed))

    def test_shared_inputs(self):
        common = release.common_files()
        self.assertEqual(len(common), 148)
        self.assertEqual(common["data/global/dataversionbuild.txt"], b"95039")
        self.assertFalse(any("automap" in key or "shaders/" in key for key in common))
        with ZipFile(release.FIXED / "lighting.zip") as archive:
            for path, digest in release.compute.FILTERS.values():
                self.assertEqual(release.sha256(archive.read(path)).hexdigest(), digest)
        for lang in profiles.LANGUAGES:
            self.assertIn(profiles.read(profiles.ASSETS / lang / "widths.hlsli").strip(),
                          release.compute.navigation(lang))

    def test_hud(self):
        self.assertEqual(release.hud("zhCN", "Map"), {})
        for mode in ("Full", "Head", "Feet"):
            hud = release.hud("zhCN", mode)
            height = 2160 if mode == "Full" else 1080
            self.assertEqual(len(hud), 5)
            self.assertEqual(json.loads(hud[release.OVERLAY])["children"][0]["fields"]["rect"]["y"],
                             -height // 2)
            for div, suffix in ((1, ""), (2, ".lowend")):
                data = hud[release.HUD + suffix + ".sprite"]
                self.assertEqual(struct.unpack_from("<II", data, 8), (6144 // div, height // div))
                self.assertEqual(len(data), 40 + (6144 // div) * (height // div) * 4)


if __name__ == "__main__":
    unittest.main()
