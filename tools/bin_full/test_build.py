"""Portable data checks for the 95039 Chinese Full build."""

import csv
from hashlib import sha256
import io
import unittest
import zipfile

from tools.bin_full import build, resources


class FullDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Only the data relevant to these tests must remain in memory.
        cls.excel = {}
        cls.paths = set()
        for path, raw in resources.data(build.BASE):
            cls.paths.add(path)
            if path.startswith("data/global/excel/"):
                cls.excel[path.removeprefix("data/global/excel/")] = raw

    def table(self, path):
        rows = csv.DictReader(io.StringIO(self.excel[path].decode("latin1")), delimiter="\t")
        return {row[rows.fieldnames[0]]: row for row in rows}

    def test_full_manifest(self):
        extra = {resources.SHADERS + name for name in build.SHADERS} | {"modinfo.json"}
        manifest = resources.read_json("manifest.json")
        self.assertEqual(len(manifest), 180)
        self.assertEqual(self.paths, manifest.keys() - extra)
        self.assertFalse(any(k.startswith("data/hd/character/player/") for k in self.paths))
        with zipfile.ZipFile(build.BASE) as base:
            self.assertFalse(any("/character/player/" in k for k in base.namelist()))
        self.assertEqual(len(self.excel), 12)
        self.assertFalse(any("nwroot" in name for name in self.paths))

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
        self.assertEqual(len({code for _, code in rows}), 94)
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

    def test_lighting_inputs(self):
        from tools.bin_full.compute import build as compute
        with zipfile.ZipFile(resources.ASSETS / "lighting.zip") as z:
            for name, digest in compute.FILTERS.values():
                self.assertEqual(sha256(z.read(name)).hexdigest(), digest)


if __name__ == "__main__":
    unittest.main()
