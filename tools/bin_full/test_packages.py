"""Check the committed package matrix and EXE report with only the standard library."""

from hashlib import sha256
import json
import struct
import unittest
import zipfile

from scripts.wayfinder.core.captions import NAMED_BOSSES
from scripts.wayfinder.mod_metadata import BUILD_BYTES, BUILD_FILE
from tools.bin_full import build, resources
from tools.bin_full.ui import build as ui
from tools.display import grid_link as gl, monster_labels
from tools.pixel import profiles
from tools.pixel.verify import REFERENCE

ROOT = build.ROOT
PACKS = ROOT / "packages"
EDITOR = ROOT / "developer"
VERSION = (ROOT / "VERSION").read_text("ascii").strip()
UI = resources.SHADERS + "ps_ui_p.bin"
BIN = resources.SHADERS + "cs_light_bin_c.bin"
GRID = resources.SHADERS + "cs_light_grid_c.bin"


class PackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads((PACKS / "manifest.json").read_bytes())
        cls.entries = cls.manifest["packages"]
        cls.reference = {k:v for k,v in resources.read_json("manifest.json").items() if "/automap/" not in k}
        cls.reference.update({resources.SHADERS+name:digest for name,digest in REFERENCE.items()})

    def test_matrix(self):
        self.assertEqual(self.manifest["version"], VERSION)
        self.assertEqual(self.manifest["mod"], "D2RNav")
        wanted = {f"D2RNav-{VERSION}-{lang}-{mode}.zip"
                  for lang in ("zhCN", "enUS", "koKR")
                  for mode in ("Full", "Map", "Head", "Feet")}
        self.assertCountEqual([item["file"] for item in self.entries], wanted)
        self.assertEqual({p.name for p in PACKS.glob("*.zip")}, wanted)
        sums = (PACKS / "SHA256SUMS").read_text("ascii").splitlines()
        self.assertCountEqual(sums, [item["sha256"] + "  " + item["file"] for item in self.entries])
        for item in self.entries:
            with self.subTest(package=item["file"]):
                self.check_archive(item)

    def check_archive(self, item):
        mode, lang = item["mode"], item["language"]
        compact = mode in ("Head", "Feet")
        self.assertEqual(item["file"], f"D2RNav-{VERSION}-{lang}-{mode}.zip")
        path = PACKS / item["file"]
        self.assertEqual(sha256(path.read_bytes()).hexdigest(), item["sha256"])
        expected = {k for k in self.reference if mode != "Map" or
                    not (k.startswith("data/global/ui/layouts/") or "navwatch_full" in k)}
        self.assertEqual(len(expected), 153 if mode == "Map" else 158)
        self.assertFalse(any(k.lower().startswith("data/hd/character/player/") for k in expected))
        tree = sha256()
        with zipfile.ZipFile(path) as archive:
            self.assertEqual(archive.namelist(), [resources.PREFIX + k for k in sorted(expected)])
            for k in sorted(expected):
                raw = archive.read(resources.PREFIX + k)
                digest = sha256(raw)
                tree.update(k.encode() + b"\0" + digest.digest())
                if k == "modinfo.json":
                    self.assertEqual(json.loads(raw), {"name": "D2RNav", "savepath": "../"})
                elif k == BUILD_FILE:
                    self.assertEqual(raw, BUILD_BYTES)
                elif k == UI:
                    self.check_ui(raw, lang, mode)
                    if lang=="zhCN" and mode=="Map":
                        self.assertEqual(digest.hexdigest(), self.reference[k])
                elif k in (BIN, GRID) and lang != "zhCN":
                    # The same localized name widths drive both solver paths.
                    self.assertNotEqual(digest.hexdigest(), self.reference[k])
                elif k.endswith("/d2rnavoverlayhd.json") and compact:
                    # Only the centered sprite origin changes in the compact panel.
                    panel = json.loads(raw)
                    rect = panel["children"][0]["fields"]["rect"]
                    self.assertEqual(rect, {"x": -3072, "y": -540})
                    rect["y"] = -1080
                    self.assertEqual(sha256(json.dumps(panel).encode()).hexdigest(), self.reference[k])
                elif k.endswith(".sprite") and "navwatch_full" in k:
                    w, h = struct.unpack_from("<II", raw, 8)
                    self.assertEqual(len(raw), 40 + 4*w*h)
                    div = 2 if ".lowend." in k else 1
                    self.assertEqual((w, h), (6144 // div, (1080 if compact else 2160) // div))
                else:
                    self.assertEqual(digest.hexdigest(), self.reference[k], k)
        self.assertEqual(tree.hexdigest(), item["tree"])

    def check_ui(self, raw, lang, mode):
        for index in range(7):
            chunks = dict(gl.chunks(ui.code(raw,index)))
            self.assertIn(b"DXIL",chunks)
            if index not in (1,2,4):
                continue
            # Read the converted program's PSV resource records, not SM5 tokens.
            psv = chunks[b"PSV0"]
            pos = 4 + gl.uint(psv,0)
            n, stride = struct.unpack_from("<II",psv,pos)
            bindings = [struct.unpack_from("<4I",psv,pos+8+i*stride) for i in range(n)]
            slots = {lo for kind,space,lo,hi in bindings if kind==3 and space==0}
            self.assertEqual(slots,{10,44,48})
            self.assertNotIn((2,0,7,7),bindings)
            mask, = struct.unpack_from("<Q", raw, ui.variant_start(raw, index) + 52)
            self.assertTrue(all(mask & (1 << slot) for slot in slots))
        # Check the source artwork whose converted output was verified by tree hash.
        _, art = profiles.source(lang,mode)
        if art:
            profile = dict(monster_labels.DEFAULT_PROFILE, language=lang)
            count = monster_labels.glyph_count(profile)
            data = ui.DESCRIPTORS + count
            num_rows = data + count * ui.GLYPH_SIDE**2 // 32
            self.assertGreaterEqual(len(art), num_rows*16)
            rows = list(struct.unpack_from(f"<{num_rows*4}I",art))
            starts = rows[ui.DESCRIPTORS * 4:data * 4:4]
            self.assertEqual(starts, list(range(data * 32, num_rows * 32, ui.GLYPH_SIDE**2)))
            # Pixel uses SDF tiles, while the legacy Full renderer uses bitmaps.
            banks = {
                "zhCN": "a00646982273ab142cc593c8763a2e1ecc359499ee20f8d66014130cb59530fc",
                "enUS": "f6b3cba3913169b8b85a9b66ddc339aa008cdb91b9024a3ac8317eb08ba33a3e",
                "koKR": "5ce713200e79011c94561e73d498c2644d542d083be08b9d9726803fe80ef708",
            }
            self.assertEqual(sha256(art[:num_rows*16]).hexdigest(), banks[lang])
            # A title must never overwrite the lightning modifier.
            def pixels(glyph):
                first = starts[glyph] // 8
                return rows[first:first + ui.GLYPH_SIDE**2 // 8]
            self.assertNotEqual(pixels(5), pixels(16 + monster_labels.widths(profile)[0]))
            first = 16
            for title, count in enumerate(monster_labels.widths(profile), 1):
                lane = (ui.DESCRIPTORS + title) * 4 + 2
                self.assertEqual(rows[lane:lane+2], [first, count])
                self.assertEqual(rows[lane-1] >> 24, int(title <= 3))
                first += count


    def test_editor_report(self):
        exe = EDITOR / "D2RNavBuilder.exe"
        digest = sha256(exe.read_bytes()).hexdigest()
        report = json.loads((EDITOR / f"validation-{VERSION}.json").read_bytes())
        self.assertEqual(report["exe"], digest)
        self.assertEqual((EDITOR / "SHA256SUMS").read_text("ascii").strip(), digest + "  " + exe.name)
        checks = report["checks"]
        expected = {item["file"] for item in self.entries}
        expected.update(("Full", "custom-navigation", "filtered", "Pulse", "Crown", "legacy-map"))
        expected.update(("all-hidden", "only-positions", "positions-lightning", "only-bosses-map",
                         "only-elite", "only-names", "positions-head",
                         "positions-map", "no-cache", "signal-tints", "custom-names", "long-names"))
        expected.update(("history-only-map","diagnostics-only","boss-only-minimal"))
        for lang, scale in (("zhCN", 80), ("enUS", 100), ("koKR", 60)):
            key = "scaled-affix-" + lang
            expected.add(key)
            profile = checks[key]["profile"]
            self.assertEqual(profile["language"], lang)
            self.assertEqual(profile["lineScale"], scale)
            self.assertTrue(profile["monsterLabels"][lang]["1"])
        for mode in ("Full", "Map", "Head", "Feet"):
            expected.update(prefix+mode for prefix in ("advanced-","editor-standard-","monsters-only-"))
            expected.update(("no-monsters-" + mode, "custom-" + mode))
        self.assertEqual(checks.keys(), expected)
        self.assertEqual(checks["Full"]["exe"], checks[f"D2RNav-{VERSION}-zhCN-Full.zip"]["exe"])
        self.assertEqual(checks["all-hidden"]["exe"], checks["no-monsters-Full"]["exe"])
        for key in ("only-positions", "positions-lightning"):
            self.assertEqual(checks[key]["files"], 155, key)
        self.assertEqual(checks["positions-head"]["files"], 158)
        self.assertEqual(checks["only-names"]["files"], 142)
        self.assertEqual(checks["only-bosses-map"]["files"], 137)
        self.assertEqual(checks["positions-map"]["files"], 153)
        self.assertEqual(checks["only-elite"]["files"], 150)
        for item in self.entries:
            row = checks[item["file"]]
            self.assertEqual(row["profile"]["hidden"], list(NAMED_BOSSES))
            self.assertEqual(row["profile"]["contentScale"], 80)
            self.assertEqual(row["profile"].get("mapScale", 100), 100)
            self.assertEqual(row["exe"], item["tree"])
            self.assertEqual(row["files"], 153 if item["mode"] == "Map" else 158)
        for key, row in checks.items():
            self.assertEqual(row["playerFiles"], 0, key)
            self.assertEqual(row["exe"], row["local"], key)


if __name__ == "__main__":
    unittest.main()
