"""Exercise BIN fixture boundaries and packet assertions without a GPU."""
from collections import Counter
import struct
import unittest

from . import room_replay as rr
from .check_seed_recovery import bin_lobby


def packet(seed=None, area=0):
    n = [0] * 289
    if seed is None:
        n[7], n[20] = rr.BUSY, 0x57460100
    else:
        n[:3] = 0x57465331, seed, seed ^ 0xffffffff
        n[7], n[20], n[23] = 0x53454f4b, 0x57460103 if area else 0x57460101, area
    return n


def sequences(source):
    result = []
    for item in source:
        if item[3]:
            result.append([])
        result[-1].append(item)
    return result


class RoomReplayTests(unittest.TestCase):
    def test_harrogath_collision_requires_periodic_full_check(self):
        trip = [item for item in rr.periodic() if item[0] == "collision-5"]
        self.assertEqual(len(trip), 121)
        self.assertEqual([item[1] for item in trip], [495] * 60 + [1345] * 61)
        old, new = [list(struct.iter_unpack("<3f", item[2][32:])) for item in (trip[0], trip[3])]
        self.assertEqual(len(old), 33)
        self.assertEqual(old[:3] + old[18:21], new[:3] + new[18:21])
        self.assertEqual(sum(a != b for a,b in zip(old, new, strict=True)), 23)
        self.assertEqual(trip[3][2], trip[60][2])
        n = packet(495, 109)
        n[5], n[6], n[8] = 3 << 30, 3 << 30, 2 << 30
        rr.check(trip[59], n)
        with self.assertRaises(AssertionError):
            rr.check(trip[60], n)

    def test_cold_alignment_switches_back_after_failed_fixed_attempt(self):
        first, second, solved = sequences(rr.periodic())[-1]
        self.assertEqual(first[2][20:32], second[2][20:32])
        self.assertNotEqual(first[2][32:], second[2][32:])
        self.assertEqual(second[2], solved[2])
        n = packet()
        n[7], n[8] = 0x53454e4f, 0x427019b0 ^ 6
        rr.check(first, n)
        with self.assertRaises(AssertionError):
            rr.check(second, n)
        n[8] = 0
        rr.check(second, n)
        rr.check(solved, packet(0, 103))

    def test_immediate_lobby_return_rechecks_then_restarts_after_exit(self):
        cases = list(bin_lobby())
        self.assertEqual(len(cases), 124)
        for key in dict.fromkeys(row[0] for row in cases):
            trip = [row for row in cases if row[0] == key]
            initial, dest = trip[0][2], trip[4][2]
            self.assertNotEqual(initial, dest)
            self.assertEqual([trip[i][1] for i in (3, 4, 7, 8, -1)],
                             ["probe", "lobby", "probe", "lobby-exit", "back"])
            self.assertEqual(trip[3][3][4:], trip[0][3][4:])
            self.assertEqual(trip[4][4], key[1])
            self.assertEqual(trip[4][3], trip[7][3])
            self.assertEqual(trip[-1][2], initial)
            if key[1] == 1:
                self.assertEqual(trip[9], trip[3])
                self.assertEqual(trip[-1][3], trip[1][3])
            else:
                self.assertEqual(trip[-1][3], trip[3][3])
        self.assertEqual(Counter(row[4] for row in cases if row[1] == "lobby"),
                         {1: 4, 2: 4, 3000: 4})

    def test_pair_page_allows_only_busy_or_correct_early_finish(self):
        pairs = iter(rr.pairs())
        page = next(item for item in pairs if item[0] == "pair-page")
        final = next(item for item in pairs if item[0] == "pair")
        seed = page[1]
        self.assertEqual(final[1:3], page[1:3])
        rr.check(page, packet())
        rr.check(page, packet(seed, 75))
        rr.check(final, packet(seed, 75))
        stale = packet()
        stale[20] = 0x57460101
        for item, invalid in ((page, packet(seed ^ 1, 75)), (page, stale), (final, packet())):
            with self.assertRaises(AssertionError):
                rr.check(item, invalid)

    def test_location_retry_keeps_the_seed(self):
        retry = next(item for item in rr.periodic() if item[0] == "retry")
        rr.check(retry, packet(retry[1]))
        for invalid in (packet(), packet(retry[1], 1)):
            with self.assertRaises(AssertionError):
                rr.check(retry, invalid)
        self.assertEqual(Counter(item[0] for item in rr.pairs()),
                         {"pair": 3882, "pair-page": 4392})

    def test_sparse_kurast_cold_and_warm(self):
        cold, locked, control = sequences(rr.fragments([0]))
        self.assertEqual([len(cold), len(locked), len(control)], [6, 125, 65])
        self.assertEqual(cold[0][2], locked[60][2])
        self.assertEqual(cold[1][2], control[60][2])
        self.assertEqual(locked[61][2], control[60][2])
        self.assertEqual([struct.unpack_from("<I", row[2], 4)[0] for row in cold[:2]], [12, 16])
        self.assertIsNone(cold[0][1])
        self.assertEqual({row[1] for row in locked[:-1]}, {1444183459})
        self.assertEqual({row[-1][1] for row in (cold, locked, control)}, {31})
        for item in (cold[0], locked[60], locked[124]):
            with self.assertRaises(AssertionError):
                rr.check(item, packet(2640872984, 75))

    def test_disjoint_and_shifted_checks(self):
        cases = sequences(rr.revalidation())
        for act, tiles, seed in ((2, 30, 123456), (4, 17, 0), (5, 27, 0)):
            cold, warm = [seq for seq in cases if len(seq) > 1 and seq[1][0] == f"disjoint-{act}"]
            self.assertEqual(cold[0][2], warm[60][2])
            self.assertEqual(struct.unpack_from("<I", cold[0][2], 4)[0], tiles+1)
            self.assertEqual((cold[0][1], warm[59][1], warm[60][1]), (seed, 1444183459, seed))
        for act in (4, 5):
            absolute, relative = [
                next(seq for seq in cases if len(seq) > 120 and seq[1][0] == f"{kind}-{act}")
                for kind in ("shift", "translated")
            ]
            self.assertEqual([absolute[t][1] for t in (60, 119, 120)], [1444183459, 1444183459, 0])
            self.assertEqual([relative[t][1] for t in (59, 60)], [1444183459, 0])
            self.assertEqual(absolute[59][2], relative[59][2])
            a, b = absolute[60][2], relative[60][2]
            self.assertEqual(a[20:32], b[20:32])  # Same anchor, different camera and tiles.
            for offset in (8, *range(32, len(a), 12)):
                self.assertEqual(struct.unpack_from("<f", b, offset)[0] -
                                 struct.unpack_from("<f", a, offset)[0], 10)

    def test_fixed_origin_pages_and_interruption(self):
        solved, canceled = sequences(rr.fixed_pages())
        self.assertEqual(solved[:126], canceled[:126])
        self.assertNotEqual(solved[126][2], canceled[126][2])
        for trip, end in ((solved, 130), (canceled, 180)):
            self.assertEqual(len(trip), end + 1)
            self.assertEqual({row[1] for row in trip[:-1]}, {1444183459})
            self.assertEqual(trip[end][1], 0)
            with self.assertRaises(AssertionError):
                rr.check(trip[126], packet(0, 109))

    def test_early_recovery_in_all_towns(self):
        trips = sequences(rr.hybrid())
        visits = [trip for trip in trips if trip[-1][0] == "short-visit"]
        self.assertEqual([trip[1][0] for trip in visits], [f"fast-{act}" for act in range(1, 6)])
        for trip in visits:
            self.assertEqual(len(trip), 12)
            self.assertNotEqual(trip[0][1], trip[1][1])
            self.assertEqual({x[1] for x in trip[1:]}, {trip[1][1]})
            with self.assertRaises(AssertionError):
                rr.check(trip[1], packet(trip[0][1], rr.GUIDED_AREAS[trip[1][0]]))
        auxiliary = [trip for trip in trips if trip[-1][0].startswith("aux-")]
        self.assertEqual([trip[-1][0] for trip in auxiliary], ["aux-1", "aux-4", "aux-5"])
        for initial, first in auxiliary:
            self.assertNotEqual(initial[1], first[1])
            radii = [r for x, z, r in struct.iter_unpack("<3f", first[2][20:])]
            self.assertFalse(any(r == 48.625 or 224.625 <= r <= 228.625 for r in radii))

    def test_hybrid_cooldown_and_page_boundaries(self):
        trips = sequences(rr.hybrid())
        pages = [trip for trip in trips if trip[-1][0] == "early-page"]
        self.assertEqual([len(t)-5 for t in pages], [1, 56, 59])
        for trip in pages:
            self.assertEqual({row[1] for row in trip[:-1]}, {1444183459})
            self.assertEqual(trip[-1][1], 31)
        for label, tick in (("cooldown-4", 119), ("cooldown-3", 123), ("shift-4", 61), ("shift-5", 61)):
            trip = next(t for t in trips if t[-1][0] == label)
            self.assertEqual(len(trip), tick + 1)
            self.assertEqual({row[1] for row in trip[:-1]}, {1444183459})
            self.assertEqual(trip[tick][1], 0)
            with self.assertRaises(AssertionError):
                rr.check(trip[tick-1], packet(0, rr.GUIDED_AREAS[label]))

    def test_sparse_hint_does_not_consume_periodic_check(self):
        trips = sequences(rr.hybrid())
        early = next(t for t in trips if t[1][0] == "weak-early")
        due = next(t for t in trips if len(t) > 60 and t[60][0] == "weak-due")
        self.assertEqual((len(early), len(due)), (7, 125))
        self.assertEqual(early[1][2], due[60][2])
        self.assertEqual(early[2:], due[120:])
        self.assertEqual({r[1] for r in due[:-1]}, {1444183459})
        self.assertEqual(early[6][1], 31)
        n = packet(1444183459, 75)
        rr.check(due[60], n)
        with self.assertRaises(AssertionError):
            rr.check(early[1], n)
        n[5], n[6], n[8] = (1 << 30, 3 << 30, 2 << 30)
        rr.check(early[1], n)
        with self.assertRaises(AssertionError):
            rr.check(due[60], n)

    def test_harrogath_gate_rejects_residual_town(self):
        outside = next(t for t in sequences(rr.hybrid()) if t[1][0] == "outside-5")
        self.assertEqual(len(outside), 62)
        self.assertEqual([row[1] for row in outside], [1444183459] * 61 + [0])
        self.assertEqual({row[2][20:] for row in outside[1:]}, {outside[-1][2][20:]})
        self.assertEqual(struct.unpack_from("<2f", outside[60][2], 8), (9999, 10045))
        self.assertEqual(struct.unpack_from("<2f", outside[61][2], 8), (10003, 10045))
        n = packet(1444183459, 110)
        with self.assertRaises(AssertionError):
            rr.check(outside[60], n)  # The reference must survive as well as the lock.
        n[5], n[6], n[8] = (3 << 30, 3 << 30, 2 << 30)
        rr.check(outside[60], n)

    def test_waypoint_alone_cannot_mask_missing_stairs(self):
        item = next(row for row in rr.revalidation() if row[:2] == ("door", 0))
        n = packet(0, 101)
        n[9], n[24], n[36] = 0x700, 17500+(6500 << 16), 102+(100 << 8)+(167 << 16)
        n[28:31] = 11+(90 << 16), 330+(126 << 16), 454+(579 << 16)
        rr.check(item, n)
        n[9] = 0x400
        with self.assertRaises(AssertionError):
            rr.check(item, n)
        n[9] = 0x700
        n[28] += 1
        with self.assertRaises(AssertionError):
            rr.check(item, n)
