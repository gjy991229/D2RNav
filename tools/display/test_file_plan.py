"""Fast checks against the local editor bundle. No EXE or loose Mod is built."""
import json
import unittest
from itertools import product
from zipfile import ZipFile

from tools.bin_full import resources
from tools.display import navwatch as nw


@unittest.skipUnless((nw.ASSETS / "render.zip").exists(), "Build the renderer bundle first")
class FilePlan(unittest.TestCase):
    def test_standard_profiles(self):
        reference = (set(resources.read_json("manifest.json")) - nw.UNITS) | {nw.VS}
        for mode in nw.MODES:
            for lang in nw.LANGS:
                package = nw.package_settings(lang, mode)
                editor = dict(mode=mode, language=lang, namedBosses=False, contentScale=80)
                self.assertEqual(nw.effective(nw.settings(editor))["hidden"], package["hidden"])
                expected = (reference - nw.HUD_FILES) | nw.UNITS if mode == "Map" else reference
                self.assertEqual(nw.planned_files(editor), expected)

    def test_navigation_only(self):
        with ZipFile(nw.ASSETS / "render.zip") as archive:
            core = set(json.loads(archive.read("nav_files.json"))) | {nw.BUILD_FILE, "modinfo.json"}
        for mode in nw.MODES:
            for status in (True, False):
                files = nw.planned_files(dict(mode=mode, monsters=False, diagnostics=status))
                expected = core.copy()
                expected.add(nw.VS)
                expected.update(nw.UNITS if mode == "Map" else nw.HUD_FILES)
                self.assertEqual(files, expected)

    def test_map_uses_stock_icons(self):
        from tools.pixel.release import stock_units

        with ZipFile(nw.ASSETS / "render.zip") as archive:
            icons = stock_units()
            self.assertEqual(icons.keys(), nw.UNITS)
            for cache in (True, False):
                s = nw.effective(nw.settings(dict(mode="Map", cowCache=cache)))
                sources, _ = nw.file_plan(s, archive)
                for key, raw in icons.items():
                    self.assertEqual(archive.read(sources[key]), raw)
            archive.NameToInfo.pop("map/data/hd/global/ui/automap/units.lowend.sprite")
            with self.assertRaisesRegex(ValueError, "缺少渲染资源"):
                nw.file_plan(s, archive)

    def test_scene_consumers(self):
        bare = dict(navigation=False, diagnostics=False, cowCache=False, classColors=False)
        files = nw.planned_files(bare)
        self.assertTrue(nw.HUD_FILES.isdisjoint(files))
        self.assertTrue(nw.UNITS.isdisjoint(files))
        self.assertIn(nw.VS,files)
        self.assertFalse(any("waypoint_portals" in k or "/env/" in k or "/tiles/" in k for k in files))
        for option in ("diagnostics", "cowCache", "classColors"):
            self.assertEqual(nw.planned_files(bare | {option: True}), nw.planned_files({}) - nw.HUD_FILES)

    def test_signal_dependencies(self):
        profile = dict(navigation=False, diagnostics=False, dots=False, crowns=False, names=False,
                       family=False, auraMask=0, immuneMask=0, affixMask=0)
        with ZipFile(nw.ASSETS / "render.zip") as archive:
            sources, files = nw.file_plan(nw.effective(nw.settings(profile)), archive)
            for key in resources.position_data():
                self.assertEqual(sources[key], "position/" + key)
            self.assertFalse(any(k.endswith("skills.txt") for k in files))
        dots = nw.planned_files(profile | {"dots": True})
        self.assertIn("data/global/excel/skills.txt", dots)
        self.assertTrue(nw.AURA_FILES.isdisjoint(dots))
        self.assertEqual(nw.planned_files(profile | {"dots": True, "auraMask": 1}), dots | nw.AURA_FILES)
        with self.assertRaises(ValueError):
            nw.planned_files(profile | {"bosses": False})

    def test_hidden_ids_are_reversible(self):
        s = nw.settings(dict(hidden=[81], namedBosses=False))
        self.assertEqual(set(nw.effective(s)["hidden"]), {81, *nw.NAMED_BOSSES})
        self.assertEqual(nw.effective(s | {"namedBosses": True})["hidden"], [81])

    def test_switch_matrix_against_reference(self):
        # Independently partition the native manifest. Do not infer expected
        # paths from the editor plan or its own resource classification.
        reference = (set(resources.read_json("manifest.json")) - nw.UNITS) | {nw.VS}
        scene = {p for p in reference if p.endswith(".dt1") or p.startswith(("data/hd/env/", "data/hd/objects/"))}
        hud = {p for p in reference if "navwatch_full" in p or p.startswith("data/global/ui/")}
        fixed = {p for p in reference if p.endswith(".bin")} | {nw.BUILD_FILE, "modinfo.json"}
        position = resources.position_data()
        auras = {p for p in reference if "/paladin/" in p}
        signals = reference - fixed - scene - hud - position.keys() - auras
        toggles = ("dots", "crowns", "bosses", "names", "family", "affixes", "immunities", "auras")
        with ZipFile(nw.ASSETS / "render.zip") as z:
            for bits in product((False, True), repeat=8):
                options = dict(zip(toggles, bits))
                dots, crowns, bosses, names, family, affix, immune, aura = bits
                full = dots or crowns or family or affix or immune or aura
                for mode, nav, diag, master, cache in product(nw.MODES, *([(False, True)]*4)):
                    mobs = master and any(bits)
                    s = nw.effective(nw.DEFAULT | options | dict(mode=mode, navigation=nav,
                                        monsters=master, diagnostics=diag, cowCache=cache))
                    if not (nav or diag or mobs):
                        with self.assertRaises(ValueError):
                            nw.file_plan(s, z)
                        continue
                    expected = fixed.copy()
                    if nav or diag or (mobs and dots):
                        expected.update(scene)
                    if nav and mode!="Map":
                        expected.update(hud)
                    if mode == "Map":
                        expected.update(nw.UNITS)
                    if mobs:
                        expected.update(position)
                        if full:
                            expected.update(signals)
                            if names or aura:
                                expected.update(auras)
                    sources, actual = nw.file_plan(s, z)
                    self.assertEqual(actual, expected, (bits,mode,nav,diag,master,cache))
                    self.assertEqual(sources[nw.GA], "mod/"+nw.GA if mobs else "ga_navigation.bin")
                    if mobs:
                        for key in position:
                            self.assertEqual(sources[key], ("mod/" if full else "position/")+key)

    def test_inactive_consumers(self):
        base = nw.planned_files(dict(navigation=False))
        ids = [i for i, name in enumerate(nw.names("zhCN")) if name]
        for config in (dict(hidden=ids), dict(labels=False,arrows=False),
                       dict(town=False, hiddenAreas=[i for i in range(1,137) if i not in (1,40,75,103,109)])):
            self.assertEqual(nw.planned_files(config), base)

    def test_configuration_isolation(self):
        raw = {"labelsByLocale":{"sgCN":{"81":"本地名","82":"旧名"}}, "renames":{"82":"新名"}}
        profile = nw.settings(raw)
        self.assertEqual(nw.label_table(profile)[81:83], ["本地名","新名"])
        self.assertFalse(profile["labelsByLocale"])
        self.assertIn("sgCN",raw["labelsByLocale"])
        profile["hidden"].append(81)
        self.assertNotIn(81,nw.settings({})["hidden"])
