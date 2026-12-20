"""Check the committed package matrix and EXE report with only the standard library."""

from hashlib import sha256
import json
import struct
import unittest
import zipfile

from scripts.wayfinder.mod_metadata import BUILD_BYTES, BUILD_FILE
from tools.bin_full import build, resources
from tools.bin_full.ui import build as ui
from tools.display import grid_link as gl

ROOT = build.ROOT
PACKS = ROOT / "packages"
EDITOR = ROOT / "developer"
VERSION = (ROOT / "VERSION").read_text("ascii").strip()
UI = resources.SHADERS + "ps_ui_p.bin"
BIN = resources.SHADERS + "cs_light_bin_c.bin"


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKS / "manifest.json").read_bytes())
        cls.entries = cls.manifest["packages"]
        cls.reference = resources.read_json("manifest.json")

    def test_matrix(self):
        self.assertEqual(self.manifest["version"], VERSION)
        self.assertEqual(self.manifest["mod"], "D2RNav")
        wanted = {f"D2RNav-{VERSION}-{lang}-{mode}.zip"
                  for lang in ("zhCN", "enUS", "koKR")
                  for mode in ("Full", "Map", "Head", "Feet")}
        self.assertCountEqual([item["file"] for item in self.entries], wanted)
        self.assertEqual({p.name for p in PACKS.glob(f"D2RNav-{VERSION}-*.zip")}, wanted)
        sums = (PACKS / "SHA256SUMS").read_text("ascii").splitlines()
        self.assertCountEqual(sums, [item["sha256"] + "  " + item["file"] for item in self.entries])
        for item in self.entries:
            with self.subTest(package=item["file"]):
                self.check_archive(item)

    def check_archive(self, item):
        mode, lang = item["mode"], item["language"]
        self.assertEqual(item["file"], f"D2RNav-{VERSION}-{lang}-{mode}.zip")
        path = PACKS / item["file"]
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), item["sha256"])
        expected = {k for k in self.reference if mode != "Map" or
                    not (k.startswith("data/global/ui/layouts/") or "navwatch_full" in k)}
        self.assertEqual(len(expected), 175 if mode == "Map" else 180)
        self.assertFalse(any(k.lower().startswith("data/hd/character/player/") for k in expected))
        tree = sha256()
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(archive.namelist(), [resources.PREFIX + k for k in sorted(expected)])
            for k in sorted(expected):
                raw = archive.read(resources.PREFIX + k)
                digest = sha256(raw)
                tree.update(k.encode() + b"\0" + digest.digest())
                if k == "modinfo.json":
                    self.assertEqual(json.loads(raw), {"name": "D2RNav"})
                elif k == BUILD_FILE:
                    self.assertEqual(raw, BUILD_BYTES)
                elif k == UI:
                    self.check_ui(raw)
                elif k == BIN and lang != "zhCN" and mode in ("Full", "Map"):
                    # Localized edge layouts carry different caption widths.
                    self.assertNotEqual(digest.hexdigest(), self.reference[k])
                elif k.endswith(".sprite") and ("navwatch_full" in k or mode == "Map"):
                    w, h = struct.unpack_from("<II", raw, 8)
                    self.assertEqual(len(raw), 40 + 4*w*h)
                else:
                    self.assertEqual(digest.hexdigest(), self.reference[k], k)
        self.assertEqual(tree.hexdigest(), item["tree"])

    def check_ui(self, raw):
        for index in (1, 2, 4):
            _, declarations, ops = gl.parts(ui.code(raw, index))
            slots = {op[2] for op in declarations if gl.opcode(op) == 88}
            self.assertEqual(slots, {10, 44, 48})
            mask, = struct.unpack_from("<Q", raw, ui.variant_start(raw, index) + 52)
            self.assertTrue(all(mask & (1 << slot) for slot in slots))
            self.assertFalse(any(gl.opcode(op) == 89 and op[2] == 7 for op in declarations))
            icb, = (op for op in declarations if gl.opcode(op) == 53)
            rows = icb[-3723 * 4:]
            first = 16
            for title, count in enumerate(ui.TITLE_CELLS, 1):
                lane = (408 + title) * 4 + 2
                self.assertEqual(rows[lane:lane+2], [first, count])
                first += count
            self.assertFalse(any(3678752 in op and 479442 in op for op in ops))

    def test_editor_report(self):
        exe = EDITOR / "D2RNavBuilder.exe"
        digest = sha256(exe.read_bytes()).hexdigest()
        report = json.loads((EDITOR / f"validation-{VERSION}.json").read_bytes())
        self.assertEqual(report["exe"], digest)
        self.assertEqual((EDITOR / "SHA256SUMS").read_text("ascii").strip(), digest + "  " + exe.name)
        checks = report["checks"]
        expected = {item["file"] for item in self.entries}
        expected.update(("Full", "custom-navigation", "filtered", "Pulse", "Crown", "legacy-map"))
        for mode in ("Full", "Map", "Head", "Feet"):
            expected.update(("no-monsters-" + mode, "custom-" + mode))
        self.assertEqual(checks.keys(), expected)
        for item in self.entries:
            row = checks[item["file"]]
            self.assertEqual(row["exe"], item["tree"])
            self.assertEqual(row["files"], 175 if item["mode"] == "Map" else 180)
        for key, row in checks.items():
            self.assertEqual(row["playerFiles"], 0, key)
            self.assertEqual(row["exe"], row["local"], key)


if __name__ == "__main__":
    unittest.main()
