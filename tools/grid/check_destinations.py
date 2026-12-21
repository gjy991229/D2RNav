"""BIN regression frames for live waypoints and returns without a beacon.

Use the same frame/transport contract as check_seed_recovery.bin_route_cache.
Coordinates are independent offline fixture values for seed 1444183459.
"""
import json
import struct
from collections import Counter

from .check_seed_recovery import HERE, frame, town

# Act, area, adjacent area, waypoint, two sides of the boundary.
TRIPS = (
    (1, 5, 6, (14779, 5709), (14741, 5412), (14741, 5407)),
    (2, 42, 43, (4739, 4499), (4602, 4440), (4597, 4440)),
    (2, 43, 42, (4539, 4419), (4597, 4440), (4602, 4440)),
    (2, 44, 45, (4099, 3979), (4040, 3722), (4040, 3717)),
    (3, 79, 80, (5014, 2814), (5160, 2762), (5160, 2757)),
    (3, 80, 81, (5054, 2534), (5160, 2442), (5160, 2437)),
    (3, 81, 82, (5214, 2374), (5160, 2122), (5160, 2117)),
    (5, 112, 111, (2859, 4739), (2997, 5000), (3002, 5000)),
    (5, 117, 118, (10219, 9699), (10052, 9626), (10535, 10546)),
)


def bin_landings():
    home = next(c for c in json.loads((HERE / "seed_cases.json").read_bytes())
                if c["name"] == "town-4-1")
    for act, area, other, wp, edge, across in TRIPS:
        # Deliberately shift the measurement. A stale cache will then fail
        # even if the true beacon and the predicted room normally agree.
        def visit(phase, xy, live=False):
            x, y = xy
            lights = [(2*x+3, 2*y-2, 25)]
            if live:
                lights.append((2*x, 2*y, 304.625+act))
            raw = frame(2*x+1, 2*y+1, lights)
            return area, phase, home["seed"], raw, 1, .016, ()

        yield area, "start", home["seed"], struct.pack("<I", 1)+town(home)[4:], 1, .016, ()
        x, y = wp
        yield visit("live", (x+1, y), True)
        yield visit("shift", (x-1, y), True)
        yield visit("lost", wp)
        count = max(1, (max(abs(edge[0]-x), abs(edge[1]-y))+79)//80)
        for step in range(1, count+1):
            yield visit("walk", (x+(edge[0]-x)*step//count, y+(edge[1]-y)*step//count))
        yield visit("outside", across)
        yield visit("return", edge)
        yield visit("repeat", across)
        yield visit("revisit", edge)


def check_bin_landings(packets):
    """Check decoded (289-word N, eight private cache words) pairs."""
    expected = {area: (other, wp) for _, area, other, wp, *_ in TRIPS}
    counts = Counter()
    for (area, phase, seed, *_), (n, memo) in zip(bin_landings(), packets, strict=True):
        assert len(n) == 289 and len(memo) == 8
        assert tuple(n[:3]) == (0x57465331, seed, seed ^ 0xffffffff)
        other, (x, y) = expected[area]
        outside = phase in ("outside", "repeat")
        level = 103 if phase == "start" else other if outside else area
        assert n[23] == level, (area, phase, n[23])
        if level == area:
            slot = struct.pack("<II", *n[36:38]).index(167)
            assert n[9] & (256 << slot) and not n[9] & (65536 << slot)
            shift = 1 if phase == "live" else 0 if phase in ("return", "revisit") else -1
            assert n[24]+n[28+slot] == x+shift+(y << 16), (area, phase)
            if area in (5, 42, 43, 44):
                header = next(h for h in memo[::4] if h & 255 == area)
                assert bool(header >> 8) == (shift == 0), (area, phase, header)
        counts[phase] += 1
    return dict(counts)


def bin_shared_door():
    """Seed 42. One entrance is shared, but the next stair differs by 120."""
    tiles = ((6, -3, 14), (6, -2, 11), (11, -5, 4), (10, -4, 4), (11, -4, 13),
             (10, -3, 11), (11, -3, 7), (10, -2, 14), (11, -2, 3), (7, -1, 6),
             (8, -1, 10), (9, -1, 8), (6, 6, 7), (8, 1, 9), (9, 1, 11),
             (8, 2, 9), (9, 2, 14), (10, 3, 11), (11, 3, 15), (10, 4, 5),
             (11, 4, 12), (10, 5, 12), (11, 5, 10), (8, 6, 5), (9, 6, 0),
             (10, 6, 13), (11, 6, 3))
    lamps = [(10096, 10086, 227.625), (10095, 10085, 175.625)]
    lamps.extend((10095+10*x, 10085+10*y, 128.625+code) for x, y, code in tiles)
    home = frame(10096.96, 10086.96, lamps, reset=True)

    def visit(x, y, *lights):
        return frame(2*x+1, 2*y+1, [(2*x+3, 2*y-2, 25), *lights])

    for y in (5016, 5136):
        # Both paths share the landing. Moving towards either exit is
        # not evidence that the inferred difficulty was correct.
        yield y, "start", 42, home, 1, .016, ()
        yield y, "site", 42, visit(14859, 5149, (29718, 10298, 305.625)), 750, 4., ()
        yield y, "tower", 42, visit(14691, 5345), 1, .016, ()
        yield y, "door", 42, visit(10004, 8003), 1, .016, ()
        yield y, "shared", 42, visit(12520, 5006), 1, .016, ()
        yield y, "moving", 42, visit(12574, 5056), 1, .016, ()
        yield y, "moving", 42, visit(12615, 5117), 1, .016, ()
        yield y, "late", 42, visit(12645, (5117+y)//2), 1, .016, ()
        yield y, "retained", 42, visit(12681, y), 1, .016, ()


def check_shared_door(packets):
    counts = Counter()
    for (y, phase, *_), n in zip(bin_shared_door(), packets, strict=True):
        assert n[1] == 42
        if phase in ("shared", "moving", "late", "retained"):
            assert n[23] == 21
            ids = struct.pack("<2I", *n[36:38])
            pins = {v: n[24]+n[28+i] for i, v in enumerate(ids) if n[9] & (256 << i)}
            # Normal and Nightmare are both possible. Display Nightmare
            # immediately, without excluding Normal on the next floor.
            assert (7 ^ (n[18] >> 29)) == 3, (phase, n[18])
            expected = {20: 12520 + (5006 << 16), 22: 12681 + (5136 << 16)}
            assert pins == expected, (y, phase, pins)
        counts[phase] += 1
    return dict(counts)


def bin_cache_conflict():
    """Return from Durance 2 with Normal confirmed, with and without a warm route."""
    tiles = ((6, -3, 10), (6, -2, 14), (11, -5, 0), (10, -4, 7), (11, -4, 10),
             (10, -3, 6), (11, -3, 1), (10, -2, 12), (11, -2, 1), (8, -1, 3),
             (9, -1, 9), (6, 6, 1), (8, 0, 9), (9, 0, 15), (10, 0, 2),
             (8, 1, 8), (9, 1, 5), (8, 2, 8), (9, 2, 0), (10, 3, 14),
             (11, 3, 4), (10, 4, 5), (11, 4, 7), (10, 5, 13), (11, 5, 5),
             (8, 6, 10), (9, 6, 0), (10, 6, 6), (11, 6, 4))
    lamps = [(10096, 10086, 227.625), (10095, 10085, 175.625)]
    lamps.extend((10095+10*x, 10085+10*y, 128.625+code) for x, y, code in tiles)
    home = frame(10096.96, 10086.96, lamps, reset=True)
    for normal in (True, False):
        for warm in (False, True):
            key = normal, warm

            def visit(phase, xy, jump=False):
                x, y = xy
                lights = [(2*x+3, 2*y-2, 25)]
                if phase == "site":
                    lights.append((2*x, 2*y, 307.625))
                raw = frame(2*x+1, 2*y+1, lights)
                return key, phase, 3112660415, raw, 750 if jump else 1, 4.25 if jump else .016, ()

            site, door = (17764, 6529), (17691, 6590)
            stairs = (17590, 5011)
            landing = stairs if normal else (17770, 5071)
            yield key, "start", 3112660415, home, 1, .016, ()
            yield visit("site", site, True)
            yield visit("stay", site)
            yield visit("door", door)
            yield visit("prime", stairs if warm else door, True)
            yield visit("wait", stairs if warm else door)
            yield visit("return", door, True)
            yield visit("before", door)
            yield visit("arrival", landing, True)
            yield visit("after", landing)


def check_cache_conflict(packets):
    """The landing and subsequent frame must agree regardless of private cache state."""
    counts = Counter()
    for (key, phase, seed, *_), (n, memo) in zip(bin_cache_conflict(), packets, strict=True):
        normal, warm = key
        assert tuple(n[:3]) == (0x57465331, seed, seed ^ 0xffffffff)
        rules = 7 ^ (n[18] >> 29)
        if phase == "before":
            assert n[23] == 101 and rules == 1
            assert (100 in [v & 255 for v in memo[::4]]) == warm
        if phase in ("arrival", "after"):
            assert n[23] == 100 and rules == (1 if normal else 7), (key, phase, rules)
            ids = struct.pack("<2I", *n[36:38])
            pins = {v: n[24]+n[28+i] for i, v in enumerate(ids) if n[9] & (256 << i)}
            expected = {83: 17511 + (5270 << 16), 101: 17590 + (5011 << 16)} if normal else {}
            assert pins == expected, (key, phase, pins)
        counts[phase] += 1
    return dict(counts)
