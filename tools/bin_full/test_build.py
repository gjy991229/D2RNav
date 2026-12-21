"""Portable data checks for the 95039 Chinese Full build."""

import csv
from hashlib import sha256
import io
import json
import re
import unittest
import zipfile

from tools.bin_full import build, resources
from tools.bin_full.ui.modes import compact_panel


class FullDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Only the data relevant to these tests must remain in memory.
        cls.excel = {}
        cls.paths = set()
        cls.presets = {}
        for path, raw in resources.data(build.BASE):
            cls.paths.add(path)
            if path.startswith("data/global/excel/"):
                cls.excel[path.removeprefix("data/global/excel/")] = raw
            elif path.startswith("data/hd/env/preset/"):
                cls.presets[path] = raw

    @staticmethod
    def parse(raw):
        rows = csv.DictReader(io.StringIO(raw.decode("latin1")), delimiter="\t", quoting=csv.QUOTE_NONE)
        return {row[rows.fieldnames[0]]: row for row in rows}

    def table(self, path):
        return self.parse(self.excel[path])

    def test_full_manifest(self):
        extra = {resources.SHADERS + name for name in build.SHADERS} | {"modinfo.json"}
        manifest = resources.read_json("manifest.json")
        self.assertEqual(len(manifest), 159)
        self.assertEqual(self.paths, manifest.keys() - extra)
        self.assertFalse(any(k.startswith("data/hd/character/player/") for k in self.paths))
        with (zipfile.ZipFile(build.BASE) as base, zipfile.ZipFile(resources.COMMON) as common,
              zipfile.ZipFile(resources.ASSETS / "fixed.zip") as fixed):
            required = self.paths.difference(common.namelist(), fixed.namelist())
            self.assertCountEqual(base.namelist(), [resources.PREFIX + k for k in required])
            self.assertEqual(len(required), 22)
        self.assertEqual(len(self.excel), 12)
        self.assertFalse(any("nwroot" in name for name in self.paths))

    def test_no_stair_overrides(self):
        for prefix, suffixes in (("act1/crypt/crypt", ("warpprev", "warpnext")),
                                 ("act3/travincal/meph", ("warpu", "warpd"))):
            for side in "nesw":
                for suffix in suffixes:
                    self.assertNotIn(f"data/hd/env/preset/{prefix}{side}{suffix}.json", self.paths)
        self.assertFalse(any(b"wayfinder_stair" in raw for raw in self.presets.values()))

    def test_town_dependencies(self):
        # The dependency list alone can contain stale paths. Check references
        # from the active tile assignments independently.
        links = {match.decode() for raw in self.presets.values()
                 for match in re.findall(rb'"presetFilename":"(data/hd/env/special/wayfinder/[\w/.]+)"', raw)}
        self.assertEqual(len(links), 87)
        self.assertEqual(links, {p for p in self.paths if p.startswith("data/hd/env/special/wayfinder/")})

    def test_retired_signals(self):
        # Old detector slots must stay private, unused and in their original order.
        with zipfile.ZipFile(build.BASE) as base:
            raw = base.read(resources.PREFIX + "data/hd/missiles/missiles.json")
        mapping = json.loads(resources.missiles(raw))
        retired = set(resources.RETIRED)
        old_ids = set(map(str, range(429, 442)))
        self.assertTrue(self.paths.isdisjoint(f"data/hd/missiles/{k}.json" for k in retired))
        self.assertEqual({mapping[key] for key in retired}, {"null"})
        for bank in ("", "base/"):
            missiles = self.table(bank + "missiles.txt")
            skills = self.table(bank + "skills.txt")
            old = {k for k, row in skills.items() if row["*Id"] in old_ids}
            self.assertEqual(len(old), 13)
            self.assertEqual([int(missiles[k]["*ID"]) for k in resources.RETIRED], list(range(742, 763)))
            for skill, row in skills.items():
                if skill not in old:
                    self.assertTrue(retired.isdisjoint(row.values()), skill)
            monsters = self.table(bank + "monstats.txt")
            active = {r[f"Skill{i}"] for r in monsters.values() for i in range(1, 9)}
            self.assertTrue(active.isdisjoint(old | old_ids))
            self.assertTrue({"praffix", "primmune", "nwflags", "nwresist"} <= active)

    def test_hud_bounds(self):
        for mode, y in (("Head", -165.24), ("Feet", 104.76)):
            for gap in (0, 4, 40):
                pitch = 30 + gap
                # Check the envelope of every legal row count in panel.hlsli.
                rows = [0, -pitch/2, pitch/2, -1.5*pitch, -2.5*pitch]
                for scale in (45, 100, 101, 200):
                    for dy in (-340, -1, 0, 1, 340):
                        for content in (80, 100):
                            s = dict(mode=mode, rowGap=gap, panelScale=scale, offsetY=dy, contentScale=content)
                            extent = max(abs(y + dy*1.08 + (row+d)*scale*content/10000)
                                         for row in rows for d in (-15, 15))
                            self.assertEqual(compact_panel(s), extent <= 266, s)
        for mode in ("Full", "Map"):
            self.assertFalse(compact_panel(dict(mode=mode)))

    def test_skill_gate_and_stat_slots(self):
        for bank in ("", "base/"):
            skills = self.table(bank + "skills.txt")
            states = self.table(bank + "states.txt")
            costs = self.table(bank + "itemstatcost.txt")
            for name, stat, slot in (("nwflags", "nwfixmask", "368"), ("nwresist", "nwimmask", "369")):
                row = skills[name]
                self.assertEqual(row["cltcalc1"], "2*cond('MonsterTestElite',10)")
                self.assertEqual(row["cltcalc2"], "(stat('alignment'.accr)<2)*(stat('hitpoints'.accr)>0)")
                self.assertEqual(row["passivestat1"], stat)
                self.assertEqual(costs[stat]["*ID"], slot)
                self.assertEqual(states[row["passivestate"]]["cltactivefunc"], "87")
            self.assertNotIn("nwtrace", states)
            self.assertFalse(any(k.startswith("nwroot") for k in skills))

    def test_native_lights(self):
        rules = resources.read_json("affixes.json")
        with (resources.ASSETS / "lights.csv").open(encoding="ascii") as stream:
            rows = [(row["MonStatsEx"], int(row["code"])) for row in csv.DictReader(stream)]
        self.assertEqual(len({code for _, code in rows}), 95)
        self.assertEqual(len({key for key, _ in rows}), len(rows))
        for bank in ("", "base/"):
            main = self.table(bank + "monstats.txt")
            extended = self.table(bank + "monstats2.txt")
            for key, link in rules["monstats"].items():
                self.assertEqual(main[key]["MonStatsEx"], link)
                self.assertIn(link, extended)
            for key, code in rows:
                if bank and key in rules["main_only"]:
                    continue
                row = extended[key]
                self.assertEqual((row["Light"], row["light-g"]), ("17", "251"))
                self.assertEqual(int(row["light-r"]), 15 + 17 * (code % 14))
                self.assertEqual(int(row["light-b"]), 17 + 18 * (code // 14))

    def test_ambient_and_binding_targets(self):
        # CASC 95039 levels.txt cmon union, including Duriel's Lair (73)
        # and both spider caves (84, 85). Real larvae and spiders still count.
        ambient = {"bat", "bug", "bunny", "chicken", "larva", "minispider",
                   "parrot", "rat", "scorpion", "snake"}
        self.assertEqual(resources.CRITTERS, ambient)
        codes = resources.light_codes()
        for bank in ("", "base/"):
            main = self.table(bank + "monstats.txt")
            ext = self.table(bank + "monstats2.txt")
            targets = {key: codes[row["MonStatsEx"]] for key, row in main.items()
                       if row["MonStatsEx"] and ext[row["MonStatsEx"]]["Light"] == "17"}
            self.assertEqual(len(targets), 551 if bank else 554)
            self.assertEqual({key for key, code in targets.items() if code == 174}, {"hellbovine"})
            self.assertEqual(targets["cowking"], 160)
            self.assertEqual(targets["duriel"], 128)
            self.assertEqual(targets["uberduriel"], 128)
            self.assertEqual(targets["maggotegg1"], 0)
            self.assertEqual(targets["maggotbaby1"], 28)
            self.assertEqual(targets["arach1"], 6)
            self.assertEqual((targets["fetish1"], targets["fetish7"]), (71, 70))
            self.assertEqual((targets["minion1"], targets["minion11"]), (18, 79))
            allies = {"wargoatman", "warbighead", "warputriddefiler", "necroskeleton",
                      "valkyrie", "shadowmaster", "tyrael1"}
            self.assertTrue((ambient | allies).isdisjoint(targets))
            for key in ambient | allies:
                self.assertTrue(resources.AFFIX_SKILLS.isdisjoint(main[key].values()), key)
            for key in ambient:
                row = ext[main[key]["MonStatsEx"]]
                self.assertEqual([row[f] for f in ("Light", "light-r", "light-g", "light-b")],
                                 ["", "255", "255", "255"], key)
            # 171 stock monpet.BoundStat1 references, resolved through
            # superuniques.Class and deduplicated by actor, independent of RGB.
            bindable = sorted(key for key, code in targets.items() if code & 1)
            self.assertEqual(len(bindable), 151)
            self.assertEqual(sha256("\n".join(bindable).encode()).hexdigest(),
                             "4439c47b25e5dab7f3045695b43bdc30e45e1c79a5dbe29fc8db71024482b0e3")

    def test_position_data(self):
        result = resources.position_data()
        banks = ("", "base/")
        paths = {resources.EXCEL + bank + table + ".txt"
                 for bank in banks for table in ("monstats", "monstats2")}
        self.assertEqual(set(result), paths | {resources.UNIT_SETTINGS, resources.BOUND_OVERLAY})
        self.assertEqual(json.loads(result[resources.UNIT_SETTINGS])["monsterUnitLightSpecularContribution"],
                         0.984375)
        overlay = json.loads(result[resources.BOUND_OVERLAY])
        lights = [c for e in overlay["entities"] for c in e["components"]
                  if c["type"] == "PointLightDefinitionComponent"]
        self.assertEqual([(c["radius"], c["power"]) for c in lights], [(518.625, 0.002)])
        rules = resources.read_json("affixes.json")
        with zipfile.ZipFile(build.BASE) as archive:
            for bank in banks:
                stock = {}
                for table in ("monstats", "monstats2"):
                    key = resources.EXCEL + bank + table + ".txt"
                    raw = archive.read(resources.PREFIX + key)
                    restored = resources.excel(raw, table, rules, {}, base=bool(bank), mode="stock")
                    stock[table] = self.parse(restored)
                self.assertEqual(result[resources.EXCEL + bank + "monstats2.txt"],
                                 self.excel[bank + "monstats2.txt"])
                full = self.table(bank + "monstats.txt")
                units = self.parse(result[resources.EXCEL + bank + "monstats.txt"])
                models = self.table(bank + "monstats2.txt")
                self.assertEqual(units.keys(), stock["monstats"].keys())
                for key, row in units.items():
                    # Without dynamic skills, only the classification link may
                    # differ. Compare through the link, including shared models.
                    link = row["MonStatsEx"]
                    source = stock["monstats"][key]
                    self.assertEqual(link, full[key]["MonStatsEx"])
                    self.assertEqual(row, dict(source, MonStatsEx=link), key)
                    if not link:
                        continue
                    base_model = stock["monstats2"][source["MonStatsEx"]]
                    allowed = {"Id", "*hcIdx", "Light", "light-r", "light-g", "light-b"}
                    self.assertEqual({k for k, v in models[link].items() if base_model[k] != v} - allowed,
                                     set(), key)
                    if key in resources.CRITTERS:
                        self.assertEqual(models[link], base_model, key)
                        self.assertEqual(full[key], source, key)

    def test_lighting_inputs(self):
        from tools.bin_full.compute import build as compute
        with zipfile.ZipFile(resources.ASSETS / "lighting.zip") as z:
            for name, digest in compute.FILTERS.values():
                self.assertEqual(sha256(z.read(name)).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
