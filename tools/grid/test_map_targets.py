"""Check the offline route corpus and the BIN packet scorer without a GPU."""
from collections import Counter
import struct
import unittest

from . import check_map_targets as maps


def packet(seed, area, *points):
    n = [0] * 289
    n[:3] = 0x57465331, seed, seed ^ 0xffffffff
    n[20], n[23] = 0x57460103, area
    n[24] = 4000 + (3000 << 16)
    for i, (target, x, y) in enumerate(points):
        n[36+i//4] |= target << (8*(i % 4))
        n[28+i] = x + (y << 16) - n[24]
        n[9] |= 256 << i
    return n


class MapTargetTests(unittest.TestCase):
    def test_tower_requires_both_ends_to_override_hell(self):
        packets = []
        for _, phase, seed, raw, *_ in maps.bin_tower_transitions():
            x, y = struct.unpack_from("<ff", raw, 8)
            point = (int((x-1)/2), int((y-1)/2))
            if phase == "start":
                area = 0
                pins = []
            elif phase == "first":
                area = 21
                pins = ([(20, 12550, 5131), (22, 12626, 5021)] if seed == 47 else
                        [(20, 12640, 5006), (22, 12721, 5136)])
            elif phase == "down":
                previous = point
            elif phase == "second":
                area = 22
                if previous == (12546, 5061) and point == (12550, 6631):
                    pins = [(21, 12550, 6631), (23, 12506, 6521)]
                else:
                    pins = [(21, 12555, 6641), (23, 12501, 6521)]
            n = packet(seed, area, *pins)
            n[18] = 2 << 29
            packets.append(n)
        self.assertEqual(maps.check_tower_transitions(packets)["second"], 10)
        # The closer Normal exit must fail the Hell regression even if
        # the seed, arrival, area and retained difficulty mask are correct.
        packets[5][29] = 12501 + (5061 << 16) - packets[5][24]
        with self.assertRaises(AssertionError):
            maps.check_tower_transitions(packets)

    def test_nearest_landing_and_equal_distance(self):
        cases = [row for row in maps.bin_nearby_doors() if row[1] == "landing"]
        self.assertEqual([row[0] for row in cases], [0, 1, 1])
        for choice, _, _, raw, *_ in cases:
            x, y = struct.unpack_from("<ff", raw, 8)
            gaps = [max(abs((x-1)/2-u), abs((y-1)/2-v))
                    for (u, v), _ in maps.TOWER_ROUTES]
            self.assertLessEqual(max(gaps), 12)
            self.assertEqual(choice, int(gaps[1] <= gaps[0]))

    def test_layouts_and_routes(self):
        rows = maps.layouts()
        seeds = {r["seed"] for r in rows}
        self.assertEqual(len(seeds), len(rows))
        self.assertTrue({42, 1444183459} <= seeds)
        for target, count in (("74-154", 4), ("94-169", 3)):
            self.assertEqual(len({tuple(r["targets"][target]) for r in rows}), count)
        for gate in ("76-78", "77-78"):
            self.assertEqual({bool(r["gates"][gate]) for r in rows}, {False, True})
        visits = Counter()
        for area, phase, seed, raw, *_ in maps.bin_map_targets():
            reset, size = struct.unpack_from("<II", raw)
            self.assertEqual(reset, phase == "start")
            self.assertEqual(len(raw), 20 + 12*size)
            visits[seed, area] += 1
        for row in rows:
            areas = set(map(int, row["waypoints"]))
            areas.update(int(k.split("-")[0]) for k in row["targets"])
            for k in row["gates"]:
                areas.update(map(int, k.split("-")))
            self.assertTrue(all(visits[row["seed"], area] for area in areas))

    def test_izual_needs_both_stairs_and_exact_spawn(self):
        row = next(r for r in maps.layouts() if r["seed"] == 42)
        stairs = [(104, 5260, 5160), (106, 5220, 5560)]
        spawn = (163, 5298, 5498)
        maps._check(row, 105, "cross", packet(42, 105, *stairs, spawn))
        estimated = packet(42, 105, *stairs, spawn)
        estimated[9] |= 65536 << 2
        for bad in (packet(42, 105, *stairs), packet(42, 105, spawn),
                    packet(42, 105, *stairs, (163, 5298, 5497)), estimated):
            with self.assertRaises(AssertionError):
                maps._check(row, 105, "cross", bad)

    def test_reject_journal_and_blocked_trail(self):
        row = next(r for r in maps.layouts() if r["seed"] == 42)
        maps._check(row, 74, "waypoint", packet(42, 74, (167, 25449, 5449), (154, 25020, 5455)))
        with self.assertRaises(AssertionError):
            maps._check(row, 74, "waypoint", packet(42, 74, (167, 25449, 5449), (154, 25011, 5446)))
        route = [(167, 5579, 4409), (76, 5320, 4580)]
        maps._check(row, 77, "waypoint", packet(42, 77, *route))
        with self.assertRaises(AssertionError):
            maps._check(row, 77, "waypoint", packet(42, 77, *route, (78, 5320, 3880)))
