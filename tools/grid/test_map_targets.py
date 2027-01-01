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
    def test_highlands_portal_required(self):
        for row in maps.layouts():
            self.assertIn("111-125", row["targets"])
        row = next(r for r in maps.layouts() if r["seed"] == 42)
        points = [(110, 3800, 5106), (112, 3000, 5000), (167, 3779, 5109)]
        portal = (125, 3305, 4947)
        maps._check(row, 111, "waypoint", packet(42, 111, *points, portal))
        for extra in ([], [(125, 3306, 4947)], [portal, portal]):
            with self.assertRaises(AssertionError):
                maps._check(row, 111, "waypoint", packet(42, 111, *points, *extra))

    def test_highlands_fallback_without_waypoint_signal(self):
        packets = []
        for area, phase, seed, raw, *_ in maps.bin_highlands():
            points = []
            if area == 111:
                self.assertEqual(struct.unpack_from("<I", raw, 4)[0], 1)
                points = [(167, 3779, 5109), (125, *maps.HIGHLANDS_FALLBACK[seed])]
            packets.append(packet(seed, area, *points))
        self.assertEqual(maps.check_highlands(packets)["arrival"], 2)
        packets[-1][9] |= 65536 << 1
        with self.assertRaises(AssertionError):
            maps.check_highlands(packets)

    def test_act1_quest_positions_and_exits(self):
        packets = []
        for area, phase, seed, raw, *_ in maps.bin_act1_quests():
            site, tree, cave, cloister, jail, smith = maps.ACT1_QUESTS[seed]
            points = {5: [(10, *cave), (146, *tree), (167, *site)],
                      27: [(167, *cloister)], 28: [(29, *jail), (147, *smith)]}
            if phase == "return":
                self.assertEqual(struct.unpack_from("<I", raw, 4)[0], 1)
            packets.append(packet(seed, area, *points.get(area, [])))
        counts = maps.check_act1_quests(packets)
        self.assertEqual((counts["return"], counts["barracks"]), (4, 4))
        for n in packets:
            if n[23] in (5, 28):
                n[29] += 1
                with self.assertRaises(AssertionError):
                    maps.check_act1_quests(packets)
                n[29] -= 1

    def test_glacial_trail_keeps_exits_without_inventing_a_waypoint(self):
        packets, arrivals = [], {}
        for area, phase, seed, raw, *_ in maps.bin_glacial_trail():
            site, _, targets = maps.GLACIAL_TRAILS[seed]
            self.assertEqual(struct.unpack_from("<I", raw)[0], phase == "start")
            if area == 115:
                self.assertEqual([r for _, _, r in struct.iter_unpack("<3f", raw[20:])], [25])
                points = [(t, *xy) for t, xy in targets.items()]
                if phase == "arrival":
                    source = packets[-1][23]
                    x, y = targets[source]
                    self.assertEqual(struct.unpack_from("<ff", raw, 8), (2*x+1, 2*y+1))
                    arrivals[seed] = len(packets)
            else:
                points = [(167, *site)] if phase == "waypoint" else []
            packets.append(packet(seed, area, *points))
        self.assertEqual(maps.check_glacial_trail(packets)["arrival"], 15)
        for seed, index in arrivals.items():
            original = packets[index]
            targets = maps.GLACIAL_TRAILS[seed][2]
            exits = [(t, *targets[t]) for t in (113, 116, 117)]
            wrong_site = exits if 167 in targets else exits + [(167, 10294, 7419)]
            for wrong in ([], exits[:-1], wrong_site, exits + exits[:1]):
                packets[index] = packet(seed, 115, *wrong)
                with self.assertRaises(AssertionError):
                    maps.check_glacial_trail(packets)
            packets[index] = original

    def test_lower_kurast_keeps_both_camps(self):
        row = next(r for r in maps.layouts() if r["seed"] == 1444183459)
        row = dict(row, gates={})
        wp = (167, *row["waypoints"]["79"])
        first = [(148, 5059, 2855), (149, 5100, 2812)]
        second = [(148, 5219, 2935), (149, 5260, 2892)]

        def check(*houses):
            maps._check(row, 79, "waypoint", packet(row["seed"], 79, wp, *houses))

        check(*first, *second)
        check(*second, *first)
        for wrong in ([], first, [(148, 5218, 2935), second[1]],
                      [(156, 5219, 2935), second[1]]):
            with self.assertRaises(AssertionError):
                check(*first, *wrong)

    def test_harrogath_needs_no_beacon_until_the_waypoint(self):
        packets = []
        event = {}
        for area, phase, seed, raw, step, dt, _ in maps.bin_harrogath_portals():
            if phase in ("temple", "down", "entry", "event"):
                # A waypoint marker would hide the very bug this trip tests.
                self.assertEqual([r for x, y, r in struct.iter_unpack("<3f", raw[20:])], [25])
            if phase == "temple" and step == 2:
                interrupted = len(packets)
                self.assertEqual(dt, .016)
            points = [(int(k.split("-")[1]), x, y) for k, (x, y) in maps.HALLS["targets"].items()
                      if k.startswith(f"{area}-")]
            if area == 123:
                points.append((167, *maps.HALLS["waypoints"]["123"]))
            if 133 <= area <= 135:
                anchor = maps.UBER_ANCHORS[seed][area-133]
                if anchor:
                    points.append((170 + area-133, *anchor))
                if phase == "event":
                    event[seed, area] = len(packets)
            n = packet(seed, area, *points)
            n[7] = 0x53454f4b
            if not area or (area >= 133 and not points):
                n[20] = 0x57460102 if area else 0x57460101
            packets.append(n)
        counts = maps.check_harrogath_portals(packets)
        self.assertEqual((counts["temple"], counts["event"], counts["revisit"]), (5, 60, 15))
        # An old chest ID, a stale arrow on an ambiguous seed or even a
        # one-subtile error must fail independently of scene recognition.
        for key, word, value in (((0, 133), 36, 156), ((0, 135), 28, 1),
                                 ((0x80000000, 134), 36, 171), ((0, 134), 20, 0x57460102)):
            n = packets[event[key]]
            previous, n[word] = n[word], value
            with self.assertRaises(AssertionError):
                maps.check_harrogath_portals(packets)
            n[word] = previous
        # A valid seed without a scene must fail even if the waypoint recovers.
        packets[interrupted] = next(n for n in packets if not n[23])
        with self.assertRaises(AssertionError):
            maps.check_harrogath_portals(packets)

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
