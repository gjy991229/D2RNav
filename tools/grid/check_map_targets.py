"""BIN routes checked against independent d2-map Hell layouts.

map_targets.json uses world subtiles. A gate is [varying axis, fixed value,
inclusive open intervals...]. The intervals intersect the two walkable edge
rows or columns of the generated maps. [] means no direct route. Targets use
NPCs 250/256, objects 193/60 and explicit exit records, not shader predictions.

Replay bin_map_targets like check_destinations.bin_shared_door, resetting on
"start" only. Pass the decoded 289-word N packets to check_map_targets.
"""
from collections import Counter
import json
import struct

from . import room_replay
from .check_seed_recovery import HERE, frame, town


def layouts():
    return json.loads((HERE / "map_targets.json").read_bytes())


def _start(seed):
    # The complete two-room Act IV schedule used by town-4-1.
    data = room_replay.tables()
    return town(dict(act=4, anchor=(10096, 10086, 227.625),
                     primary=room_replay.room_tiles(6, seed, "P", data["6P"][1][2]),
                     guard=room_replay.room_tiles(6, seed, "G", data["6G"][1][1])))


def bin_map_targets():
    """Yield (area, phase, seed, raw frame, tick step, elapsed seconds, damage)."""
    for row in layouts():
        seed = row["seed"]
        points = row["targets"]
        yield 103, "start", seed, struct.pack("<I", 1) + _start(seed)[4:], 1, .016, ()

        def visit(area, phase, point, act=0):
            x, y = point
            lights = [(2*x+3, 2*y-2, 25)]
            if act:
                lights.append((2*x, 2*y, 304.625+act))
            raw = frame(2*x+1, 2*y+1, lights)
            return area, phase, seed, raw, 750 if act else 1, 4.0 if act else .016, ()

        def crossing(src, dst, start):
            # Step across a real opening. Keep the player on the source
            # side until the last frame, even when leaving a town waypoint.
            axis, fixed, (lo, hi), *_ = row["gates"][f"{min(src,dst)}-{max(src,dst)}"]
            normal = int(axis == "x")
            step = 1 if start[normal] < fixed else -1
            point = [(lo+hi)//2] * 2
            point[normal] = fixed - 2*step
            distance = max(abs(a-b) for a, b in zip(start, point))
            stride = 12 if src == 40 else 80
            count = max(1, (distance+stride-1)//stride)
            for i in range(1, count+1):
                xy = [a + (b-a)*i//count for a, b in zip(start, point)]
                yield visit(src, "approach", xy)
            point[normal] += 4*step
            yield visit(dst, "cross", point)
            return point

        def stairs(src, dst):
            yield visit(src, "door", points[f"{src}-{dst}"])
            yield visit(dst, "arrival", points[f"{dst}-{src}"])

        for act, areas in ((2, (40, 74)), (3, range(75, 82)), (4, (106,)), (5, (111, 112, 117, 129))):
            for area in areas:
                site = row["waypoints"][str(area)]
                yield visit(area, "waypoint", site, act)
                if area == 40:
                    yield from crossing(40, 41, site)
                elif area == 80:
                    yield from stairs(80, 94)
                elif area == 106:
                    entry = yield from crossing(106, 105, site)
                    yield from crossing(105, 104, entry)
                elif area == 111:
                    yield from crossing(111, 110, site)
                elif area == 129:
                    yield from stairs(129, 130)
                    yield from stairs(130, 131)


def _check(row, area, phase, n):
    seed = row["seed"]
    where = seed, area, phase
    assert len(n) == 289 and tuple(n[:3]) == (0x57465331, seed, seed ^ 0xffffffff), where
    assert n[23] == area and n[20] == 0x57460103, (where, n[23], hex(n[20]))
    ids = struct.pack("<II", *n[36:38])

    def pins(target):
        return [n[24]+n[28+i] for i, t in enumerate(ids) if t == target and n[9] & (256 << i)]

    def exact(target, point):
        x, y = point
        assert pins(target) == [x + (y << 16)], (where, target, point, pins(target))
        assert not n[9] & (65536 << ids.index(target)), (where, target, "estimated")

    if phase == "waypoint":
        exact(167, row["waypoints"][str(area)])
    for pair, point in row["targets"].items():
        source, target = map(int, pair.split("-"))
        if source == area:
            exact(target, point)
    for pair, gate in row["gates"].items():
        a, b = map(int, pair.split("-"))
        if area not in (a, b):
            continue
        values = pins(b if area == a else a)
        assert len(values) == int(bool(gate)), (where, pair, gate, values)
        if gate:
            axis, fixed, *openings = gate
            x, y = values[0] & 65535, values[0] >> 16
            u, v = (x, y) if axis == "x" else (y, x)
            assert v == fixed and any(lo <= u <= hi for lo, hi in openings), (where, pair, gate, x, y)


def check_map_targets(packets):
    rows = {r["seed"]: r for r in layouts()}
    counts = Counter()
    for (area, phase, seed, *_), n in zip(bin_map_targets(), packets, strict=True):
        _check(rows[seed], area, phase, n)
        counts[phase] += 1
    return dict(counts)


# d2-map seed 4159978806, Tower Cellar 1. Both doors pass the 12-subtile
# admission check. A tie must still prefer Nightmare without discarding Normal.
TOWER_ROUTES = (
    ((12515, 5101), (12501, 5021)),
    ((12510, 5091), (12626, 5021)),
)


def bin_nearby_doors():
    seed = 4159978806
    for landing, choice in (((12515, 5101), 0), ((12510, 5091), 1), ((12512, 5096), 1)):
        yield choice, "start", seed, struct.pack("<I", 1) + _start(seed)[4:], 1, .016, ()
        for phase, (x, y) in (
            ("marsh", (15739, 5349)), ("tower", (15531, 5425)),
            ("entry", (10004, 8003)), ("door", (10002, 8013)),
            ("landing", landing), ("walk", (12530, 5110)),
        ):
            lights = [(2*x+3, 2*y-2, 25)]
            if phase == "marsh":
                lights.append((2*x, 2*y, 305.625))
            raw = frame(2*x+1, 2*y+1, lights)
            jump = phase == "marsh"
            yield choice, phase, seed, raw, 750 if jump else 1, 4.0 if jump else .016, ()


def check_nearby_doors(packets):
    counts = Counter()
    for (choice, phase, seed, *_), n in zip(bin_nearby_doors(), packets, strict=True):
        assert tuple(n[:3]) == (0x57465331, seed, seed ^ 0xffffffff)
        if phase in ("landing", "walk"):
            assert (7 ^ (n[18] >> 29)) == 3, (choice, phase, n[18])
            route = dict(zip(("21-20", "21-22"), TOWER_ROUTES[choice]))
            _check(dict(seed=seed, targets=route, gates={}), 21, phase, n)
        counts[phase] += 1
    return dict(counts)


def bin_tower_transitions():
    """Real d2-map doors. Each sequence keeps the same seed and all prior frames."""
    for seed, wp, tower, first, down, second, choice, gap in (
        # A delayed first sample can even coincide with the Normal stair.
        (47, (15059, 5789), (15051, 5545), (12550, 5131), None, None, 2, 1),
        (47, (15059, 5789), (15051, 5545), (12550, 5137), None, None, 2, 750),
        (47, (15059, 5789), (15051, 5545), (12555, 5141), None, None, 2, 1),
        # Same first entrance, two distinct down stairs. A real departure
        # and an exact arrival can corroborate Normal on the next floor.
        *((3603838186, (15659, 5349), (15531, 5425), (12640, 5006), down,
           second, choice, gap)
          for gap in (1, 750)
          for down, second, choice in (
              ((12546, 5061), (12550, 6631), 0),
              ((12721, 5136), (12555, 6641), 2),
              ((12721, 5136), (12550, 6631), 2),
              ((12547, 5061), (12550, 6631), 2),
              ((12546, 5061), (12550, 6632), 2))),
    ):
        yield choice, "start", seed, struct.pack("<I", 1) + _start(seed)[4:], 1, .016, ()
        steps = [("marsh", wp), ("tower", tower), ("entry", (10004, 8003)),
                 ("door", (10002, 8013)), ("first", first)]
        if down:
            steps.extend([("down", down), ("second", second)])
        steps.append(("hold", second or first))
        for phase, (x, y) in steps:
            lights = [(2*x+3, 2*y-2, 25)]
            if phase == "marsh":
                lights.append((2*x, 2*y, 305.625))
            jump = phase == "marsh" or (phase in ("first", "second") and gap > 1)
            yield choice, phase, seed, frame(2*x+1, 2*y+1, lights), 750 if jump else 1, 4.0 if jump else .016, ()


def check_tower_transitions(packets):
    counts = Counter()
    for (choice, phase, seed, *_), n in zip(bin_tower_transitions(), packets, strict=True):
        assert tuple(n[:3]) == (0x57465331, seed, seed ^ 0xffffffff)
        if phase in ("first", "down", "second", "hold"):
            assert 7 ^ (n[18] >> 29) == 5, (seed, phase, n[18])
            if seed == 47:
                area, up, down = 21, (12550, 5131), (12626, 5021)
            elif phase in ("first", "down"):
                area, up, down = 21, (12640, 5006), (12721, 5136)
            elif choice == 0:
                area, up, down = 22, (12550, 6631), (12506, 6521)
            else:
                area, up, down = 22, (12555, 6641), (12501, 6521)
            targets = {f"{area}-{area-1}": up, f"{area}-{area+1}": down}
            _check(dict(seed=seed, targets=targets, gates={}), area, phase, n)
        counts[phase] += 1
    return dict(counts)
