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
    if area == 79:
        # Independent world coordinates of PlaceUniqueChest objects.
        # Match whole triples, never random treasure chests or a second
        # copy of the first camp when the two labels repeat.
        boxes = {tuple(p) for p in row["lowerKurastChests"]}
        pairs = [(x, y) for x, y in boxes
                 if (x+15, y-5) in boxes and (x+48, y-45) in boxes]
        assert len(boxes) == 3 * len(pairs) and len(pairs) in (1, 2), where
        for target, dx, dy in ((148, 7, -2), (149, 48, -45)):
            expected = sorted(x+dx + ((y+dy) << 16) for x, y in pairs)
            assert sorted(pins(target)) == expected, (where, target, pins(target), expected)
            assert not any(n[9] & (65536 << i) for i, t in enumerate(ids) if t == target), where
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


# d2-map object 60 in the Frigid Highlands. Both seeds need the sequential
# scan after 90 random barricade door attempts, first tall and then wide.
HIGHLANDS_FALLBACK = {3922885234: (3587, 4945), 832132631: (3585, 4987)}


def bin_highlands():
    """Walk from Harrogath through the Foothills without a waypoint signal."""
    for seed in HIGHLANDS_FALLBACK:
        yield 103, "start", seed, struct.pack("<I", 1) + _start(seed)[4:], 1, .016, ()
        for area, phase, x, y in (
            (109, "town", 5100, 5100), (109, "leave", 5002, 5100),
            (110, "foothills", 4998, 5090), (110, "gate", 3802, 5106),
            (111, "arrival", 3798, 5106), (111, "walk", 3795, 5106),
        ):
            lights = [(2*x+3, 2*y-2, 25)]
            if area == 109:
                lights.append((2*x, 2*y, 304.625))
            yield area, phase, seed, frame(2*x+1, 2*y+1, lights), 1, .016, ()


def check_highlands(packets):
    counts = Counter()
    for (area, phase, seed, *_), n in zip(bin_highlands(), packets, strict=True):
        row = dict(seed=seed, gates={}, targets={"111-125": HIGHLANDS_FALLBACK[seed],
                                               "111-167": (3779, 5109)})
        _check(row, area, phase, n)
        counts[phase] += 1
    return dict(counts)


# World positions from d2-map: Dark Wood waypoint, tree (object 30), cave,
# Outer Cloister waypoint, jail stairs and Smith (NPC 754). All four forges.
ACT1_QUESTS = {
    0: ((16099, 5589), (15982, 5392), (15934, 5351), (15154, 4919), (15029, 4538), (15069, 4459)),
    1: ((15419, 5829), (15382, 5872), (15346, 5704), (15159, 4934), (14774, 5073), (14723, 5027)),
    2: ((14979, 6029), (15102, 5952), (14906, 5984), (15159, 4934), (14819, 4708), (14779, 4947)),
    460262953: ((15619, 5709), (15582, 5672), (15496, 5709), (15129, 4954), (15354, 4858), (15420, 5076)),
}


def bin_act1_quests():
    for seed, (site, _, cave, cloister, jail, _) in ACT1_QUESTS.items():
        yield 103, "start", seed, struct.pack("<I", 1) + _start(seed)[4:], 1, .016, ()
        for area, phase, (x, y) in (
            (5, "waypoint", site), (5, "walk", (site[0]+22, site[1])), (5, "door", cave),
            (10, "passage", (7650, 8150)), (5, "return", cave), (27, "waypoint", cloister),
            (27, "walk", (15120, 4919)), (28, "barracks", jail),
        ):
            lights = [(2*x+3, 2*y-2, 25)]
            if phase == "waypoint":
                lights.append((2*x, 2*y, 305.625))
            yield area, phase, seed, frame(2*x+1, 2*y+1, lights), 1, .016, ()


def check_act1_quests(packets):
    counts = Counter()
    for (area, phase, seed, *_), n in zip(bin_act1_quests(), packets, strict=True):
        site, tree, cave, cloister, jail, smith = ACT1_QUESTS[seed]
        row = dict(seed=seed, gates={}, waypoints={"5": site, "27": cloister},
                   targets={"5-146": tree, "5-10": cave, "28-147": smith, "28-29": jail})
        _check(row, area, phase, n)
        counts[phase] += 1
    return dict(counts)


# Reported Hell seed. Stairs and waypoint come from d2-map, not the shader.
HALLS = dict(seed=0x73A47C5B, targets={
    "121-122": (10057, 13210),
    "122-121": (10193, 13995), "122-123": (10068, 14148),
    "123-122": (10193, 14895), "123-124": (10258, 15083),
}, waypoints={"123": (10344, 14834)}, gates={})


# World subtiles. The two chest positions are independent d2-map records.
# Duriel has a known room origin only for the third and fourth objects.
UBER_ANCHORS = {
    0x73A47C5B: ((20171, 7800), None,          (20174, 14594)),
    0x00000000: ((20091, 7600), (20160, 8660), (20140, 14879)),
    0x56147DA3: ((20261, 7551), (20160, 8660), (20140, 14879)),
    0xFFFFFFFF: ((20221, 7551), (20160, 8660), (20185, 14640)),
    0x80000000: ((20091, 7520), None,          (20415, 14589)),
}


def _harrogath(seed):
    data = room_replay.tables()
    raw = town(dict(act=5, anchor=(10196, 10046, 228.625),
                    primary=room_replay.room_tiles(7, seed, "P", data["7P"][1][0]),
                    guard=room_replay.room_tiles(7, seed, "G", data["7G"][1][0])))
    return 109, "start", seed, struct.pack("<I", 1) + raw[4:], 1, .016, ()


# d2-map world coordinates. The three exits exist even when the last
# waypoint room cannot be placed. The final seed has a real waypoint.
# Each row holds the Act V waypoint in 113, doors into 115 (from 113,
# 116, 117), and the complete expected set of targets inside 115.
GLACIAL_TRAILS = {
    417601353: ((10024, 5139), ((10435, 5305), (10025, 8841), (10152, 10222)),
                {113: (10375, 7406), 116: (10021, 7343), 117: (10200, 7535)}),
    706445396: ((10214, 5099), ((10059, 5105), (10130, 8821), (10737, 9632)),
                {113: (10455, 7406), 116: (10181, 7343), 117: (10200, 7535)}),
    3788196644: ((10024, 5139), ((10435, 5065), (10005, 8955), (10737, 9632)),
                 {113: (10455, 7406), 116: (10021, 7503), 117: (10360, 7535)}),
    3895159962: ((10104, 5534), ((10219, 5000), (10025, 8841), (10152, 10222)),
                 {113: (10090, 7355), 116: (10211, 7678), 117: (10195, 7465)}),
    173535982: ((10339, 5094), ((10280, 5295), (10045, 8965), (10737, 9632)),
                {113: (10295, 7486), 116: (10101, 7423), 117: (10120, 7775), 167: (10294, 7419)}),
}


def bin_glacial_trail():
    """Enter via 113, then return via 116 and 117 without a beacon in 115."""
    for seed, (site, doors, targets) in GLACIAL_TRAILS.items():
        yield _harrogath(seed)

        def visit(area, phase, point):
            x, y = point
            lights = [(2*x+3, 2*y-2, 25)]
            if phase == "waypoint":
                lights.append((2*x, 2*y, 309.625))
            return area, phase, seed, frame(2*x+1, 2*y+1, lights), 1, .016, ()

        yield visit(113, "waypoint", site)
        for area, door in zip((113, 116, 117), doors, strict=True):
            if area != 113:
                yield visit(115, "leave", targets[area])
            yield visit(area, "door", door)
            yield visit(115, "arrival", targets[area])


def check_glacial_trail(packets):
    counts = Counter()
    for (area, phase, seed, *_), n in zip(bin_glacial_trail(), packets, strict=True):
        site, _, targets = GLACIAL_TRAILS[seed]
        row = dict(seed=seed, gates={}, waypoints={"113": site},
                   targets={f"115-{t}": xy for t, xy in targets.items()})
        _check(row, area, phase, n)
        if area == 115:
            # No spurious waypoint, duplicate exit or stale slot.
            assert ((n[9] >> 8) & 255).bit_count() == len(targets), (seed, phase, n[9])
        counts[phase] += 1
    return dict(counts)


def bin_harrogath_portals():
    """Use bin_map_targets framing, with no waypoint signal until the last hall."""
    seed = HALLS["seed"]
    start = _harrogath(seed)

    def visit(area, phase, point, step=1, dt=.016, sites=()):
        x, y = point
        lights = [(2*x+3, 2*y-2, 25)] + [(2*x, 2*y, 304.625+a) for a in sites]
        return area, phase, seed, frame(2*x+1, 2*y+1, lights), step, dt, ()

    stairs = HALLS["targets"]
    waypoint = visit(123, "waypoint", HALLS["waypoints"]["123"], 30, .15, (5,))
    for step, dt in ((1, .016), (2, .016), (30, 0.), (1, 1.1), (750, 4.5)):
        yield start
        yield visit(121, "temple", (10058, 13276), step, dt)
        yield visit(121, "down", stairs["121-122"])
        yield visit(122, "entry", stairs["122-121"], 30, .15)
        yield visit(122, "down", stairs["122-123"])
        yield visit(123, "entry", stairs["123-122"], 30, .15)
        yield waypoint
        yield visit(123, "up", stairs["123-122"])
        yield visit(122, "return", stairs["122-123"], 30, .15)
        yield visit(122, "up", stairs["122-121"])
        yield visit(121, "return", stairs["121-122"], 30, .15)

    # No direct links to deeper halls. Conflicting acts must still block a
    # landing at the coordinates shared by Tristram and Uber Tristram.
    yield start
    yield visit(0, "conflict", (25131, 5191), 2, sites=(2, 5))
    yield visit(0, "outside", (10111, 13276), 2)
    yield visit(0, "skip", stairs["122-121"], 2)
    yield visit(0, "skip", stairs["123-122"], 2)
    yield waypoint
    yield visit(0, "wrong source", (10058, 13276), 2)
    # Area 134 reuses a desert waypoint.
    yield visit(134, "desert beacon", (20178, 8678), 2, sites=(2,))

    # Start in town, enter without any actor or waypoint and keep the same
    # session across all four portals. Revisit the maze to exercise its cache.
    for seed in UBER_ANCHORS:
        start = _harrogath(seed)
        home = 109, "home", seed, bytes(4) + start[3][4:], 30, .15, ()
        for step in (1, 2, 750):
            yield start
            for area, point in ((133, (20136, 7680)), (134, (20193, 8693)),
                                (135, (20100, 14550)), (136, (25131, 5191))):
                yield visit(area, "event", point, step)
                yield visit(area, "hold", (point[0]+2, point[1]+1))
                yield home
            yield visit(133, "revisit", (20136, 7680), step)


def check_harrogath_portals(packets):
    counts = Counter()
    for (area, phase, seed, _, step, dt, _), n in zip(bin_harrogath_portals(), packets, strict=True):
        where = area, phase, step, dt
        assert tuple(n[:3]) == (0x57465331, seed, seed ^ 0xffffffff), where
        assert n[7] == 0x53454f4b and n[23] == area, (where, n[23])
        point = UBER_ANCHORS[seed][area-133] if 133 <= area <= 135 else None
        if point:
            target = {133: 170, 134: 171, 135: 172}[area]
            assert n[20] == 0x57460103 and (n[9] & 0xffff00) == 256, where
            assert tuple(n[36:38]) == (target, 0) and not any(n[29:36]), where
            assert n[24]+n[28] == point[0] + (point[1] << 16), where
        elif not area or area >= 133:
            assert n[20] == (0x57460102 if area else 0x57460101), where
            assert not (n[9] & 0xff00) and not any(n[28:38]), where
        elif area == 109:
            assert n[20] == 0x57460103, where
        else:
            _check(HALLS, area, phase, n)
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
