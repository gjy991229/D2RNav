"""Five-town BIN fixtures. Run as python -m tools.grid.room_replay.

Use the same encoder and BIN environment as check_seed_recovery.bin_revalidation.
Each item is (label, expected seed, frame, reset, busy). Advance one tick per
item and split batches only before resets. Pass each decoded packet to check().
Running this module by itself only counts inputs. The A1 regression comes from
seven screenshots, independent of the generated rules.
"""
from collections import Counter
from functools import lru_cache
from itertools import product
from pathlib import Path
import json
import struct

from scripts.wayfinder.core.generate_edges import rooms
from .check_seed_recovery import BUSY, bin_loading, frame, town


@lru_cache(None)
def tables():
    return {key: (tags, sorted(old), extra) for key, tags, old, extra in rooms()}


@lru_cache(None)
def fixtures():
    return json.loads(Path(__file__).with_name("seed_cases.json").read_bytes())


def live():
    seed = 1437060858
    sample = dict(act=1, anchor=(9726,11306,48.625),
                  primary=[[-1, -1, 10], [0, -1, 7], [1, -1, 12], [2, -1, 9], [3, -1, 11], [-1, 0, 2], [0, 0, 9], [1, 0, 9], [2, 0, 4], [3, 0, 8], [-3, 1, 9], [-2, 1, 11], [-1, 1, 4], [0, 1, 10], [2, 1, 5], [3, 1, 12], [-3, 2, 9], [-2, 2, 11], [-1, 2, 10], [3, 4, 11], [-3, 5, 7], [-2, 5, 8], [-1, 5, 5], [0, 5, 7], [2, 5, 4]],
                  guard=[[-3, -5, 12], [-2, -5, 3], [2, -5, 8], [3, -5, 10], [-3, -4, 11], [-2, -4, 9], [2, -4, 9], [3, -4, 11], [0, -3, 10], [1, -3, 12], [2, -3, 3], [3, -3, 11]])
    lights = list(struct.iter_unpack("<3f", town(sample)[20:]))
    for x, y in [(4883,5677), (4885,5678), (4886,5678), (4905,5680),
                 (4887,5678), (4909,5678), (4875,5683)]:
        for label, subset in (("partial", lights[:-4]), ("full", lights)):
            yield label, seed, frame(2*x+1, 2*y+1, subset), label == "partial", False
        yield "canyon", seed, frame(25401,10401,[(25400,10400,306.625)]), False, False
        yield "cold", seed, frame(2*x+1, 2*y+1, lights), True, False


def room_tiles(face, seed, role, schedule):
    def stream(low):
        high = 666
        while True:
            high, low = divmod(low * 0x6ac690c5 + high, 1 << 32)
            yield low

    zone = (1, 1, 1, 1, 40, 75, 103, 109)[face]
    start = {"P": (4,11,25,16,41,37,8,9), "G": (11,12,18,9,42,29,4,10)}[role][face]
    level = stream((next(stream(seed)) + zone) & 0xffffffff)
    for _ in range(start):
        root = next(level)
    room = stream(next(stream(root)))
    draws = [next(room) for _ in range(max(schedule))]
    result = []
    for tag, tick in zip(tables()[str(face)+role][0], schedule, strict=True):
        pos, radix = tag & 1023, tag >> 18
        value = draws[tick-1]
        code = value % 12 + 1 if face < 4 else radix - value % radix
        result.append((pos % 31 - 15, pos // 31 - 15, code))
    return result


def _harrogath_collision():
    # DRLG 109, order=0, edge=0. Keep the two complete observations
    # independent of the shader tables. Each row has x,y,code495,code1345.
    tiles = [
        (0,7,2,2), (-1,8,5,5), (1,8,6,6), (2,8,1,7), (3,8,5,7), (4,8,4,7),
        (-1,9,6,1), (2,9,5,8), (-1,10,2,2), (0,10,1,5), (1,10,7,8), (2,10,8,5),
        (-1,11,7,3), (0,11,7,7), (1,11,2,2), (2,11,7,10), (3,11,2,5), (4,11,3,3),
        (12,6,1,1), (11,7,2,2), (12,7,4,4), (11,8,7,9), (12,8,9,4), (11,9,6,10),
        (12,9,4,7), (9,10,3,8), (10,10,3,1), (11,10,8,5), (12,10,4,1),
        (9,11,9,1), (10,11,6,9), (11,11,8,9), (12,11,2,10),
    ]
    for index in (2, 3):
        cells = [(row[0], row[1], row[index]) for row in tiles]
        yield town(dict(act=5, anchor=(10196, 10046, 228.625), primary=cells[:18], guard=cells[18:]))


def periodic():
    """One tick per frame, no exit signal, including interrupted replacement pages."""
    old = fixtures()[6]
    def kurast(g):
        return town(dict(old, primary=room_tiles(5,g,"P",tables()["5P"][2][2]),
                         guard=room_tiles(5,g,"G",tables()["5G"][2][0])))

    for stop in range(1,6):
        # A conflict coinciding with the fallback must start only one search.
        yield from _kurast_lock()
        for step in range(60,60+stop):
            yield "kurast", 31 if step == 64 else old["seed"], kurast(31), False, False
        if stop < 5:
            # A different fingerprint cancels the in-flight solve. It must
            # neither publish the provisional seed nor restart before tick 120.
            for step in range(60+stop,125):
                yield "kurast", 141 if step == 124 else old["seed"], kurast(141), False, False

    # The lightweight probe cannot see the changed tile. The first
    # periodic check must reject it even while the location is healthy.
    a = fixtures()[0]
    x, z, _ = a["anchor"]
    lights = list(struct.iter_unpack("<3f", town(a)[20:]))
    u, v, tag = lights[-1]
    lights[-1] = u, v, 288.625 if tag != 288.625 else 289.625
    yield "home", a["seed"], town(a), True, False
    for step in range(1,181):
        ambiguous = [(x,z,306.625)] if 61 <= step <= 120 else []
        label = {59:"light", 60:"rejected", 119:"lost", 120:"retry",
                 179:"holding", 180:"verified"}.get(step,"walk")
        raw = frame(x+1,z+1,lights+ambiguous) if step <= 120 else town(a)
        yield label, a["seed"], raw, False, False

    # All six references agree, but 23 of the 33 observed codes differ.
    old, new = _harrogath_collision()
    for step in range(121):
        yield "collision-5", 495 if step < 60 else 1345, old if step < 3 else new, step == 0, False

    # Relative fails when only the anchor moves. Fixed fails when all
    # tiles catch up. The next relative observation must solve immediately.
    source = fixtures()[9]
    x, z, radius = source["anchor"]
    translated = town(dict(source, anchor=(x+10, z, radius)))
    yield "cold-relative-failed", None, _shifted_anchor(source), True, False
    yield "cold-fixed-failed", None, translated, False, False
    yield "translated-4", source["seed"], translated, False, False


def _kurast_lock():
    # Reset at tick zero and stay in the original town until the first probe.
    old = fixtures()[6]
    raw = town(old)
    for tick in range(60):
        yield "kurast", old["seed"], raw, tick == 0, False


def _kurast_model(i):
    seed = 31+i
    primaries, guards = tables()["5P"][2], tables()["5G"][2]
    primary = room_tiles(5, seed, "P", primaries[i])
    guard = room_tiles(5, seed, "G", guards[i % len(guards)])
    return dict(fixtures()[6], seed=seed, primary=primary, guard=guard)


def fragments(indices=range(60)):
    """Nine true primary tiles and two true guards may fit a different regular seed.

    Test identical sparse inputs both on a cold start and with an existing lock.
    A full view is supplied on the very next tick. The locked path waits until
    the next scheduled check before solving. Each index is a separate batch.
    """
    old = fixtures()[6]
    for i in indices:
        case = _kurast_model(i)
        seed, guard = case["seed"], case["guard"]
        full = town(case)
        sparse = town(dict(case, guard=[guard[0], guard[3]]))

        yield "fragment-cold", None, sparse, True, False
        for _ in range(4):
            yield "page", None, full, False, True
        yield "kurast", seed, full, False, False

        for fragmented in (True, False):
            yield from _kurast_lock()
            if fragmented:
                yield "fragment-locked", old["seed"], sparse, False, False
                for _ in range(59):
                    yield "kurast", old["seed"], full, False, False
            # Four continuation pages. The control completes at tick 64,
            # and the series with the sparse probe completes at tick 124.
            for _ in range(4):
                yield "kurast", old["seed"], full, False, False
            yield "kurast", seed, full, False, False


def _durance(seed):
    # Check the destinations as well as the lock. A wrong seed may still
    # locate the waypoint but lose both stairs on this same route.
    for key, phase, g, raw, *_ in bin_loading():
        if g == seed and key[1] == "continuous" and phase in ("waypoint", "door"):
            yield phase, seed, raw, False, False
            if phase == "door":
                return
    raise ValueError(f"No Durance route for seed {seed}")


def _shifted_anchor(case):
    x, z, radius = case["anchor"]
    tiles = list(struct.iter_unpack("<3f", town(case)[20:]))[1:]
    return frame(x+1, z+1, [(x+10, z, radius), *tiles])


def hybrid():
    """Early conflicts, periodic fallback and failed-search throttling, one tick per item."""
    data = fixtures()
    kurast = dict(data[6], seed=0,
                  primary=room_tiles(5, 0, "P", tables()["5P"][1][0]),
                  guard=room_tiles(5, 0, "G", tables()["5G"][1][0]))

    def hold(source, ticks=1):
        raw = town(source)
        for tick in range(ticks):
            yield "home", source["seed"], raw, tick == 0, False

    # No exit pulse. Leave the town before the fallback would see the new map.
    for source, dest in ((data[0], data[1]), (data[4], data[5]), (data[6], kurast),
                         (data[7], data[9]), (data[8], data[13])):
        act, seed = dest["act"], dest["seed"]
        yield from hold(source)
        for _ in range(10):
            yield f"fast-{act}", seed, town(dest), False, False
        _, _, waypoint, _, _ = next(_durance(seed))
        yield "short-visit", seed, waypoint, False, False

        if act in (1, 4, 5):
            # Act I can score the camp from tiles alone. Acts IV and V can
            # align to a local waypoint before the spawn anchor is visible.
            x, z, _ = dest["anchor"]
            lamps = list(struct.iter_unpack("<3f", town(dest)[20:]))[1:]
            if act != 1:
                lamps.insert(0, (x+20, z, 304.625+act))
            yield from hold(source)
            yield f"aux-{act}", seed, frame(x+1, z+1, lamps), False, False

        if act in (4, 5):
            # Early relative failure at tick 1 must arm a fixed-origin retry
            # at 61. It must not turn the old tick-60 deadline into a retry.
            yield from hold(source)
            shifted = _shifted_anchor(dest)
            for tick in range(1, 62):
                yield f"shift-{act}", source["seed"] if tick < 61 else seed, shifted, False, False

    old = data[6]
    expanded = _kurast_model(0)
    # The same four pages should finish before, across and exactly on the
    # original tick-60 boundary, with no premature or duplicate replacement.
    for start in (1, 56, 59):
        yield from hold(old, start)
        for page in range(5):
            seed = old["seed"] if page < 4 else expanded["seed"]
            yield "early-page", seed, town(expanded), False, False

    # A sparse early hint cannot qualify in Kurast. It must not discard
    # the six reference tiles or prevent the very next full observation
    # from starting a search. At the scheduled deadline check the same
    # sparse view through the ordinary fallback and throttle the rejection.
    guard = expanded["guard"]
    sparse = town(dict(expanded, guard=[guard[0], guard[3]]))
    for start, ready in ((1, 6), (60, 124)):
        yield from hold(old, start)
        label = "weak-early" if start == 1 else "weak-due"
        yield label, old["seed"], sparse, False, False
        for tick in range(start+1, ready+1):
            seed = old["seed"] if tick < ready else expanded["seed"]
            yield "kurast", seed, town(expanded), False, False

    # Even one tick before a periodic check, a failed A4 solve must get a
    # full cooldown. A3 takes four additional pages before failure is final.
    for source, dest, bad_case, retry in ((data[7], data[9], data[9], 119), (old, kurast, old, 123)):
        yield from hold(source, 59)
        bad = town(bad_case, corrupt=True)
        for tick in range(59, retry+1):
            raw = bad if tick < 70 else town(dest)
            seed = source["seed"] if tick < retry else dest["seed"]
            yield f"cooldown-{source['act']}", seed, raw, False, False

    # Conflicting values on one reference tile do not count as a single
    # contradictory observation. The following good frame can still relock.
    yield from hold(old)
    yield "kurast", old["seed"], town(old, conflict=True), False, False
    yield "kurast", kurast["seed"], town(kurast), False, False

    # The old town references and the Durance route must survive both
    # ordinary field frames and a full but distant stale town light list.
    source = data[7]
    yield from hold(source)
    waypoint, door = _durance(source["seed"])
    yield waypoint
    x, z = struct.unpack_from("<2f", waypoint[2], 8)
    lamps = list(struct.iter_unpack("<3f", waypoint[2][20:]))
    stale = list(struct.iter_unpack("<3f", town(data[9])[20:]))
    for tick in range(2, 122):
        raw = frame(x, z, lamps[:1]) if tick <= 60 else frame(x, z, lamps+stale)
        yield "field" if tick <= 60 else "residual", source["seed"], raw, False, False
    yield door

    # Just outside Harrogath the entire town can still be in range. Start
    # two steps inside the gate, cross it and keep the new lights unchanged
    # until we return. Neither the fast path nor tick 60 should switch early.
    source, dest = data[8], data[13]
    old_lights = list(struct.iter_unpack("<3f", town(source)[20:]))
    new_lights = list(struct.iter_unpack("<3f", town(dest)[20:]))
    yield "fast-5", source["seed"], frame(10003, 10045, old_lights), True, False
    outside = frame(9999, 10045, new_lights)
    for _ in range(60):
        yield "outside-5", source["seed"], outside, False, False
    yield "fast-5", dest["seed"], frame(10003, 10045, new_lights), False, False


def revalidation():
    """Exercise inaccurate observations, disjoint samples and displaced anchors."""
    old = fixtures()[6]
    noisy = town(dict(old, guard=[[2, -3, 4], old["guard"][3]]))
    for leave_now in (True, False):
        yield from _kurast_lock()
        yield "fragment-locked", old["seed"], noisy, False, False
        if not leave_now:
            for _ in range(60):
                yield "kurast", old["seed"], town(old), False, False
        yield from _durance(old["seed"])

    # Both surviving guards are correct. The check at tick 60 should keep
    # its samples, so a new conflict at tick 61 can immediately start work.
    yield from _kurast_lock()
    weak = town(dict(old, guard=[old["guard"][0], old["guard"][3]]))
    yield "fragment-locked", old["seed"], weak, False, False
    replacement = _kurast_model(0)
    full = town(replacement)
    for tick in range(61, 125):
        yield "kurast", old["seed"] if tick < 65 else replacement["seed"], full, False, False

    # The first three references from each room disappear together, while
    # enough independent tiles remain to determine a new seed without a lock.
    for face, start, end in ((4, 4, 5), (6, 7, 9), (7, 8, 13)):
        source, dest = fixtures()[start], fixtures()[end]
        seed, new_seed = source["seed"], dest["seed"]
        missing = {((t & 1023) % 31 - 15, (t & 1023) // 31 - 15)
                   for role in "PG" for t in tables()[str(face)+role][0][:3]}
        sparse = town(dict(dest, **{
            room: [v for v in dest[room] if tuple(v[:2]) not in missing]
            for room in ("primary", "guard")
        }))
        for locked in (False, True):
            if locked:
                yield "home", seed, town(source), True, False
            for tick in range(1, 181):
                expected = seed if locked and tick < 60 else new_seed
                yield f"disjoint-{dest['act']}", expected, sparse, not locked and tick == 1, False
            if face == 6:
                yield from _durance(new_seed)

        if face >= 6:
            x, z, radius = dest["anchor"]
            anchor = x+10, z, radius
            # When only the anchor drifts, the next attempt uses the fixed
            # origin. Translating the whole town must still solve immediately.
            for mode, raw, due in (("shift", _shifted_anchor(dest), 120),
                                   ("translated", town(dict(dest, anchor=anchor)), 60)):
                label = f"{mode}-{dest['act']}"
                if mode == "shift":
                    yield "shift-cold", None, raw, True, False
                yield label, new_seed, raw, mode == "translated", False
                yield "home", seed, town(source), True, False
                for tick in range(1, 181):
                    current = town(source) if tick < 60 else raw
                    yield label, seed if tick < due else new_seed, current, False, False


def fixed_pages():
    """A displaced Harrogath anchor plus one missing inversion cell in each room."""
    source, dest, alternate = (fixtures()[i] for i in (8, 13, 9))
    sparse = dict(dest, primary=dest["primary"][1:], guard=dest["guard"][:5]+dest["guard"][6:])
    shifted = _shifted_anchor(sparse)
    for cancel in (False, True):
        yield "home", source["seed"], town(source), True, False
        # Relative check at 60, fixed-origin check at 120. The ten guesses
        # run at ticks 121..130. A provisional zero must not replace the lock.
        for tick in range(1, 126 if cancel else 131):
            seed = dest["seed"] if tick == 130 else source["seed"]
            yield "shift-5", seed, town(source) if tick < 60 else shifted, False, False
        if cancel:
            # A new town during a page cancels it, even though its actual
            # seed happens to equal the zero found on the previous page.
            for tick in range(126, 181):
                seed = alternate["seed"] if tick == 180 else source["seed"]
                yield "shift-4", seed, town(alternate), False, False


def pairs():
    """All primary/guard combinations, including overlaps in the observed values."""
    for f in range(8):
        _, main, extended = tables()[str(f)+"P"]
        _, guard, additional = tables()[str(f)+"G"]
        for (i, p), (j, g) in product(enumerate(main+extended), enumerate(guard+additional)):
            seed = ((f+1)*195874807+i*2166136261+j*16777619) & 0xffffffff
            case = dict(fixtures()[(1,2,3,0,4,6,7,8)[f]])
            case["primary"] = room_tiles(f, seed, "P", p)
            case["guard"] = room_tiles(f, seed, "G", g)
            raw = town(case)
            paged = f == 5 and (i >= len(main) or j >= len(guard))
            if paged:
                # Distinct schedules may happen to give identical tile values.
                # Early completion is valid only with the correct seed.
                for page in range(4):
                    yield "pair-page", seed, raw, page == 0, True
            yield "pair", seed, raw, not paged, False


def variants(base=0, mixed=False):
    for key, (_, _, extra) in tables().items():
        f = int(key[0])
        for i, row in enumerate(extra):
            seed = (base + 13337*i + f) & 0xffffffff
            case = dict(fixtures()[(1,2,3,0,4,6,7,8)[f]])
            for role, name in (("P", "primary"), ("G", "guard")):
                _, old, other = tables()[str(f)+role]
                pool = other or old
                schedule = row if role == key[1] else pool[i % len(pool)]
                g = seed ^ int(mixed and role == "G")
                case[name] = room_tiles(f, g, role, schedule)
            if f == 5:
                for page in range(4):
                    yield "page", None, town(case), page == 0, True
            yield key, None if mixed else seed, town(case), f != 5, False
            if not mixed:
                yield "warm", seed, town(case, guard=1), False, False


def anchors():
    for case in fixtures()[:9]:
        x, z, _ = case["anchor"]
        act, seed = case["act"], case["seed"]
        tiles = list(struct.iter_unpack("<3f", town(case)[20:]))[1:]
        marks = {"tiles": [], "spawn": [case["anchor"]]}
        if act > 1:
            marks["beacon"] = [(x,z,299.625+act)]
        if act >= 4:
            marks["station"] = [(x+20,z,304.625+act)]
            marks["fixed"] = [(x-1,z-1+10*(act == 5),171.625+act)]
        for label, signals in marks.items():
            expected = seed if signals or act == 1 else None
            yield label+str(act), expected, frame(x+1,z+1,signals+tiles), True, False


def check(case, packet):
    label, seed, _, _, busy = case
    assert len(packet) == 289, (label, len(packet))
    if label == "pair-page":
        # Only a pair can finish early. A normal retry is a failed location
        # with the previous seed still locked and must never be BUSY.
        if packet[7] == BUSY:
            seed = None
        else:
            busy = False
    assert (packet[7] == BUSY) == busy, (label, packet[:8])
    if seed is None:
        assert not packet[0] and not packet[23] and packet[20] == 0x57460100, (label, packet[:24])
    else:
        assert tuple(packet[:3]) == (0x57465331, seed, seed ^ 0xffffffff), (label, seed, packet[:8])
        assert packet[7] == 0x53454f4b
    area = GUIDED_AREAS.get(label)
    if area:
        assert packet[23] == area and packet[20] == 0x57460103, (label, packet[:24])
    if label in REFERENCE_KEYS:
        key = (packet[5] >> 30) | ((packet[6] >> 30) << 2) | ((packet[8] >> 30) << 4)
        assert key == REFERENCE_KEYS[label], (label, key, packet[:9])
    if label == "weak-due":
        assert not (packet[5] | packet[6] | packet[8]), (label, packet[:9])
    if label in ("waypoint", "door", "field", "residual"):
        ids = struct.pack("<2I", *packet[36:38])
        pins = {v: packet[24]+packet[28+i] for i, v in enumerate(ids) if packet[9] & (256 << i)}
        expected = {v: x+(z << 16) for v, (x, z) in DURANCE[seed].items()}
        assert pins == expected, (label, seed, pins)
    if label in ("light","rejected","lost","retry","holding","verified"):
        assert bool(packet[8]) == (label in ("light","verified")), (label, packet[:9])
        assert packet[20] == (0x57460101 if label in ("lost","retry") else 0x57460103)
    if label in ("cold-relative-failed", "cold-fixed-failed"):
        assert packet[7] == 0x53454e4f, (label, packet[:9])
        assert packet[8] == (0x427019b0 ^ 6 if label == "cold-relative-failed" else 0), (label, packet[:9])


GUIDED_AREAS = {"partial": 1, "full": 1, "cold": 1, "canyon": 46, "kurast": 75,
                "fragment-locked": 75, "disjoint-2": 40, "disjoint-4": 103, "disjoint-5": 109,
                "shift-4": 103, "shift-5": 109, "translated-4": 103, "translated-5": 109,
                "waypoint": 101, "door": 101, "field": 101, "residual": 101, "short-visit": 101,
                "fast-1": 1, "fast-2": 40, "fast-3": 75, "fast-4": 103, "fast-5": 109,
                "aux-1": 1, "aux-4": 103, "aux-5": 109, "early-page": 75,
                "cooldown-3": 75, "cooldown-4": 103, "outside-5": 110,
                "weak-early": 75, "weak-due": 75, "collision-5": 109}
REFERENCE_KEYS = {"weak-early": 45, "field": 46, "residual": 46, "outside-5": 47, "collision-5": 47}
DURANCE = {
    1444183459: {102: (17880, 6631), 100: (17511, 6890), 167: (17584, 6529)},
    0: {102: (17511, 6590), 100: (17830, 6626), 167: (17954, 7079)},
}


if __name__ == "__main__":
    for source in (live(), anchors(), variants(), variants(mixed=True), periodic(), pairs(),
                   revalidation(), fragments(), fixed_pages(), hybrid()):
        print(Counter(case[0] for case in source))
