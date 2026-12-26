"""Replay five-town seed observations through the compiled Grid packet.

The fixture records are independent of the current shader tables. They contain
the anchor in world units and (tile dx, tile dz, one-based code) for each room.
Common inversion cells come first in each primary list. The two collision
records have different seeds but the same original XOR fingerprint.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import struct
import subprocess

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "artifacts/grid"
ROW = struct.Struct("<1185Id")
BUSY = 0x53454259


def frame(x, z, lights, reset=False):
    return struct.pack("<II3f", reset, len(lights), x, z, 441.94) + b"".join(
        struct.pack("<3f", *lamp) for lamp in lights
    )


def town(case, primary=0, guard=0, *, conflict=False, corrupt=False, empty=False):
    x, z, tag = case["anchor"]
    lamps = [(x, z, tag)]
    if not empty:
        codes = case["primary"][primary:] + case["guard"][guard:]
        offset = 287.625 if case["act"] == 1 else 127.625
        for i, (u, v, code) in enumerate(codes):
            xyz = (x-1+10*u, z-1+10*v)
            if i == 0 and (conflict or corrupt):
                lamps.append((*xyz, offset + (1 if code != 1 else 2)))
                if corrupt:
                    continue
            lamps.append((*xyz, offset+code))
    return frame(x+1, z+1, lamps)


def cases():
    records = json.loads((HERE / "seed_cases.json").read_bytes())
    for case in records:
        name, g = case["name"], case["seed"]
        if name.startswith("collision"):
            yield name, g, town(case), 1
            continue
        for label, params, frames in (
            ("complete", {}, 1), ("cached", {}, 1),
            ("guard gap", {"guard": 1}, 1),
            ("primary gap", {"primary": 1}, 1),
            ("two gaps", {"primary": 2}, 8),
            ("conflicting cell", {"conflict": True}, 1),
        ):
            yield name+" "+label, g, town(case, **params), frames
        yield name+" inconsistent room", None, town(case, corrupt=True), 1
        yield name+" corrected", g, town(case), 1
        yield name+" empty town", None, town(case, empty=True), 1

    # Act IV restart. Without a fresh observation there must be no old stairs.
    # The full and partial observations below have independent recorded doors.
    old = next(c for c in records if c["name"] == "normal-4")
    new = next(c for c in records if c["name"] == "town-4-1")
    for missing in (True, False):
        yield "previous game", old["seed"], town(old), 1
        g = None if missing else new["seed"]
        yield "restart", g, town(new, primary=1, empty=missing), 1
        for i in range(6):
            x, z = 17584 + (17880-17584)*i//5, 6529 + (6631-6529)*i//5
            lamps = [(2*x+3, 2*z-2, 25)]
            if not i:
                lamps.append((2*x, 2*z, 307.625))
            yield "door" if i == 5 else "travel", g, frame(2*x+1, 2*z+1, lamps), 1


def bin_departures():
    """Keep the lock through departures and isolated marker changes."""
    records = json.loads((HERE / "seed_cases.json").read_bytes())
    for case in records:
        if not case["name"].startswith("town-"):
            continue
        name, g = case["name"], case["seed"]
        x, z, _ = case["anchor"]
        raw = town(case)
        lights = list(struct.iter_unpack("<3f", raw[20:]))
        yield name+" spawn", g, struct.pack("<I", 1)+raw[4:], 1
        yield name+" first step", g, frame(x+3, z+1, lights[:1]), 1
        yield name+" fading", g, frame(x+37, z+1, lights[:2]), 2
        yield name+" landing", g, frame(35169, 13059, lights[:2]+[(35168, 13058, 307.625)]), 1
        yield name+" field", g, frame(35169, 13059, [(35171, 13056, 25)]), 1
        yield name+" bare spawn", g, town(case, empty=True), 1
        yield name+" return", g, frame(35169, 13059, [(35168, 13058, 307.625)]), 1
    for act in (1, 2):
        a, b = [c for c in records if c["name"].startswith(f"town-{act}-")][:2]
        x, z, _ = b["anchor"]
        yield "old town", a["seed"], struct.pack("<I", 1)+town(a)[4:], 1
        yield "changed anchor", a["seed"], frame(x+25, z+1, [b["anchor"]]), 1
        yield "weak tiles without exit", a["seed"], frame(x+25, z+1, [
            b["anchor"], struct.unpack_from("<3f", town(b), 32)]), 1


def bin_cold_origins():
    """Complete IV/V rooms. Move the anchor first, then let the tiles catch up or revert."""
    cases = json.loads((HERE / "seed_cases.json").read_bytes())
    for c in cases:
        act = c["act"]
        if act not in (4, 5) or c["name"].startswith("collision"):
            continue
        x, z, radius = c["anchor"]
        def view(offset, reset=False):
            tiles = struct.iter_unpack("<3f", town(c)[32:])
            return frame(x+1, z+1, [(x+10, z, radius), *((u+offset, v, r) for u,v,r in tiles)], reset)

        for offset in (0, 10):
            yield "relative miss", None, view(0, True), 1
            yield "fixed miss", None, view(10), 1
            yield f"cold solved {act}", c["seed"], view(offset), 1

        # Neither origin explains the complete third layout. The second
        # failure starts one full cooldown, including its last tick.
        if c["name"].startswith("normal"):
            yield "relative miss", None, view(20, True), 1
            yield "fixed miss", None, view(20), 1
            for _ in range(59):
                yield "cold held", None, view(20), 1
            yield "relative miss", None, view(20), 1


def bin_revalidation():
    """BIN world frames only. No exit signature, even across long tick gaps."""
    cases = {c["name"]: c for c in json.loads((HERE / "seed_cases.json").read_bytes())}

    def start(c):
        return "start", c["seed"], struct.pack("<I", 1)+town(c)[4:], 1

    for c in cases.values():
        if not c["name"].startswith("town-"):
            continue
        yield start(c)
        g = c["seed"]
        x, z, _ = c["anchor"]
        lights = list(struct.iter_unpack("<3f", town(c)[20:]))
        for dx, dz in ((37, -17), (-47, 31)):
            yield "field", g, frame(35169, 13059, [(35171, 13056, 25)]), 1
            # Camera at the portal, not the spawn. Recheck each subset even
            # if the previous frame's packet could not be used continuously.
            for count in (1, 2, len(lights)-1, len(lights)):
                yield "portal", g, frame(x+dx, z+dz, lights[:count]), 205
        if g == 1444183459:
            other = cases["town-4-1" if c["act"] != 4 else "town-1-1"]
            yield "cross-act", g, town(other), 200

    for name in ("town-1-2", "town-2-2", "town-3-1", "normal-4", "normal-5"):
        dest = cases[name]
        old = cases["normal-4" if dest["seed"] == 1444183459 else "town-4-1"]
        yield start(old)
        yield "weak landing", old["seed"], town(dest, empty=True), 512
        yield "missed exit", dest["seed"], town(dest), 200
        yield "restored", dest["seed"], town(dest, empty=True), 101
        yield "stable", dest["seed"], town(dest), 1

    a, b = cases["town-4-1"], cases["normal-4"]
    yield start(a)
    yield "conflict", a["seed"], town(b, corrupt=True), 220
    yield "held", a["seed"], town(b, empty=True), 1
    for _ in range(58):
        yield "before retry", a["seed"], town(b), 1
    yield "corrected", b["seed"], town(b), 1
    yield "retained", b["seed"], town(b, empty=True), 202
    # The zero seed still locates the fortress. With no exit or gap, the
    # first contradictory observation must replace it before leaving town.
    yield "recovered", a["seed"], town(a), 1
    for _ in range(59):
        yield "transition", a["seed"], town(a), 1

    # Fill both route slots, then deliberately omit the restart interlude.
    for kind, phase, g, raw, dt, _, _ in bin_route_cache():
        if kind == "change":
            yield "missed "+phase, g, raw, dt
    yield from bin_cold_origins()


def check_bin_revalidation(packets):
    """Check (tick, decoded N, route words) after transport validation."""
    counts = Counter()
    rejected = None
    for (phase, expected, _, _), (tick, n, routes) in zip(bin_revalidation(), packets, strict=True):
        if phase in ("relative miss", "fixed miss", "cold held"):
            if phase != "cold held":
                rejected = tick
            assert n[7] == 0x53454e4f and n[16] == rejected, (phase, tick, n[:17])
        if phase in ("cold solved 4", "cold solved 5"):
            assert n[23] == (103 if phase.endswith("4") else 109), (phase, tick, n[:26])
        if phase in ("conflict","held","before retry","corrected","transition","recovered"):
            assert n[23] == 103 and n[20] == 0x57460103, (phase, tick, n[:26])
        if expected is None:
            assert not n[0] and n[20] == 0x57460100 and not n[23], (phase, n[:26])
        else:
            assert tuple(n[:3]) == (0x57465331, expected, expected ^ 0xffffffff), (phase, n[:8])
            assert n[7] == 0x53454f4b, (phase, n[:8])
        if phase == "missed town":
            assert (routes[0]&255, routes[4]&255) == (6, 101)
        if phase == "missed restart":
            assert len(routes) == 8 and not any(routes) and n[23] == 1
        counts[phase] += 1
    return dict(counts)


def bin_environment(phase):
    """Return b10 DWORD overrides, indexed as uint4 slots and components.

    Apply after encoding each BIN fixture. A zero-only observation and
    the camera on their own must not count as an exit.
    """
    if phase in ("exit", "lobby-exit"):
        return {(52, 3): 0, (49, 0): 0 if phase == "exit" else 0x3f000000,
                (53, 0): 0x43f9f333, (53, 2): 0x3dcccccd}
    if phase in ("menu", "zero-only"):
        return {(52, 3): 0}
    return {(52, 3): 1}


def bin_field_exit():
    """Single-frame exit signature while the actual game stays in the field.

    Each tuple gives the environment override, expected seed, input, reset
    and tick step. On the signal frame inspect the session rather than an
    old packet. A full signature must never resurrect the lock in the field.
    """
    for seed in (1444183459, 0):
        def sample(phase):
            return next(raw for _, tag, g, raw, *_ in bin_loading() if tag == phase and g == seed)
        home = struct.pack("<I", 0) + sample("start")[4:]
        site = sample("waypoint")
        for mode in ("zero-only", "exit", "lobby-exit"):
            yield "world", seed, home, True, 1
            yield "world", seed, site, False, 1
            expected = seed if mode == "zero-only" else None
            yield mode, expected, frame(0, 0, []), False, 1
            for step in (100, 1, 60, 60):
                yield "world", expected, site, False, step
            yield "world", seed, home, False, 100


def bin_restart(previous, landing, *, menu_ticks=194, views=1):
    """Yield phase, raw, tick increment and optional camera override.

    Use bin_environment(phase) and keep both UAVs. Exit and menu have
    no published packet. A return after a gap solves immediately.
    """
    if views not in (1, 2) or menu_ticks < 1:
        raise ValueError("invalid transition")
    _, _, x, z, _ = struct.unpack_from("<II3f", previous)
    yield "exit", frame(0, 0, []), 1, -.0174524
    for _ in range(views):
        yield "menu", frame(x, z, [(x, z, 25)] * 34), menu_ticks, None
    yield "landing", landing, 253, None


def bin_sessions():
    """Return case, phase, expected seed, raw, tick step and back.y.

    None on exit, menu or probe means no newly published navigation.
    Check the stored lock separately from previously written UAV bytes.
    """
    records = json.loads((HERE / "seed_cases.json").read_bytes())
    previous = next(c for c in records if c["name"] == "town-4-1")
    for dest in records:
        if not (dest["name"].startswith("town-") or dest["name"] == "normal-4"):
            continue
        for views, duration in ((1, 194), (2, 2550)):
            key = dest["name"], views
            old, new = town(previous), town(dest)
            yield key, "start", previous["seed"], struct.pack("<I", 1)+old[4:], 1, None
            for label, raw, step, back in bin_restart(old, new, menu_ticks=duration, views=views):
                expected = dest["seed"] if label == "landing" else None
                yield key, label, expected, raw, step, back
            yield key, "locked", dest["seed"], town(dest, empty=True), 1, None
            # Preserve one frame of valid town evidence when leaving immediately.
            yield key, "exit", None, frame(0, 0, []), 1, None
            yield key, "probe", None, old, 1, None
            yield key, "confirmed", previous["seed"], town(previous, empty=True), 1, None


def bin_lobby():
    """No selector camera. Include interrupted returns and same-position starts."""
    records = {c["name"]: c for c in json.loads((HERE / "seed_cases.json").read_bytes())}
    a = records["town-4-1"]
    for name in ("normal-4", "town-1-2", "town-2-2", "normal-5"):
        b = records[name]
        # gap=1 promotes the staged candidate, so the current town must
        # revalidate it immediately, including seed 0.
        for gap in (1, 2, 3000):
            key = name, gap
            yield key, "start", a["seed"], struct.pack("<I", 1)+town(a)[4:], 1, None
            yield key, "zero-only", a["seed"], town(a, empty=True), 1, None
            yield key, "lobby-exit", None, frame(0, 0, []), 1, None
            yield key, "probe", None, town(a), 1, None
            yield key, "lobby", b["seed"], town(b), gap, None
            yield key, "stable", b["seed"], town(b, empty=True), 1, None
            yield key, "lobby-exit", None, frame(0, 0, []), 1, None
            yield key, "probe", None, town(b), 1, None
            yield key, "lobby-exit", None, frame(0, 0, []), 1, None
            # A second exit revokes B's probe. An immediate return stages
            # A anew. With no more tiles the next frame must promote A.
            if gap == 1:
                yield key, "probe", None, town(a), 1, None
            yield key, "back", a["seed"], town(a, empty=gap == 1), gap, None


def bin_loading():
    """Successive BIN inputs including waypoint, stair and red portal transfers.

    Reset the UAVs only at the start of each sequence. The waypoint and door
    must reproduce the uninterrupted trip for the same seed, including zero.
    """
    records = json.loads((HERE / "seed_cases.json").read_bytes())
    # The waypoint now identifies the layout. Use the actual anchor for
    # every seed rather than borrowing the first seed's point for all five.
    sites = {
        1444183459: (17584, 6529), 123456: (18059, 6824), 2131495636: (18074, 6899),
        2580597730: (17654, 7079), 0: (17954, 7079),
    }
    # Target 102 in the uninterrupted reference trips, in logical subtiles.
    stairs = {
        1444183459: (17880, 6631), 123456: (18046, 6770), 2131495636: (17571, 6650),
        2580597730: (17511, 6530), 0: (17511, 6590),
    }
    for case in records:
        if not (case["name"].startswith("town-") or case["name"] == "normal-4"):
            continue
        g = case["seed"]
        wx, wz = sites[g]
        wp = [(2*wx+3, 2*wz-2, 25), (2*wx, 2*wz, 307.625)]
        x, z, _ = case["anchor"]
        raw = town(case)
        lights = list(struct.iter_unpack("<3f", raw[20:]))
        for label, step, dt in (
            ("continuous", 1, .016), ("short", 30, .146), ("paused", 30, 0.),
            ("long clock", 2, 1.1), ("long ticks", 241, .8), ("long", 750, 4.5),
            ("residual", 750, 4.5), ("dark", 750, 4.5), ("late site", 750, 4.5),
            ("broken main", 750, 4.5), ("broken mirror", 750, 4.5),
            ("loading at spawn", 30, .146), ("partial", 1, .016),
        ):
            key = case["name"], label
            yield key, "start", g, struct.pack("<I", 1)+raw[4:], 1, .016, ()
            damage = ()
            if label.startswith("broken"):
                damage = (2, 5 if label == "broken mirror" else 0, 252, 0)
            if label in ("residual", "dark", "late site", "loading at spawn", "partial"):
                if label == "late site":
                    mid = frame(2*wx+1, 2*wz+1, [])
                elif label in ("loading at spawn", "partial"):
                    mid = town(case, primary=2, guard=2)
                else:
                    mid = frame(x+37, z+1, lights[:2] if label == "residual" else [])
                yield key, "loading", g, mid, step, dt, ()
                step, dt = 1, .016
            yield key, "waypoint", g, frame(2*wx+1, 2*wz+1, wp), step, dt, damage
            u, v = stairs[g]
            door = frame(2*u+1, 2*v+1, [(2*u+3, 2*v-2, 25)])
            yield key, "door", g, door, 1, .016, ()

    # A red portal has no fixed stair to validate on arrival. Keep the
    # source town history, but force the published geometry to be cleared.
    for case in records:
        if not case["name"].startswith("town-1-"):
            continue
        raw, g = town(case), case["seed"]
        herd = frame(50211, 11856, [(50210, 11855, 25)])
        away = frame(50390, 11866, [(50389, 11865, 25)])
        for label, step, dt in (
            ("direct", 1, .016), ("short", 30, .146), ("paused", 30, 0.),
            ("clock", 1, 1.2), ("long", 750, 4.5),
        ):
            key = case["name"], "farm " + label
            yield key, "start", g, struct.pack("<I", 1)+raw[4:], 1, .016, ()
            yield key, "farm", g, herd, step, dt, ()
            yield key, "farm move", g, away, 1, .016, ()
            yield key, "farm reload", g, away, 300, 1.5, ()
            yield key, "camp return", g, raw, 30, .25, ()
            yield key, "farm reentry", g, herd, 300, 1.5, ()


def check_bin_loading(packets):
    """Validate decoded N packets in bin_loading() order after transport checks."""
    normal = {}
    counts = Counter()
    for (key, phase, g, raw, _, _, _), n in zip(bin_loading(), packets, strict=True):
        assert tuple(n[:3]) == (0x57465331, g, g ^ 0xffffffff), (key, phase, n[:3])
        assert n[7] == 0x53454f4b, (key, phase, n[7])
        if key[1].startswith("farm "):
            if phase in ("start", "camp return"):
                assert n[23] == 1 and (n[9] & 7) == 1, (key, phase, n[23])
            else:
                assert n[20] == 0x57460103 and n[23] == 39, (key, phase, n[20], n[23])
                assert tuple(n[24:26]) == (25000 + (5740 << 16), 400 + (400 << 16)), (key, phase)
                ids = struct.pack("<II", *n[36:38])
                assert 145 in ids and n[9] & (256 << ids.index(145)), (key, phase, ids)
                route = (n[9] & 0xffffff, *n[23:26], *n[28:38])
                if key[1] == "farm direct" and phase == "farm":
                    normal[key[0], "farm"] = route
                assert route == normal[key[0], "farm"], (key, phase, route)
        if phase in ("waypoint", "door"):
            assert n[20] == 0x57460103 and n[23] == 101, (key, phase, n[20], n[23])
            # Compare masks, IDs, rectangle and all exits, excluding motion.
            route = (n[9] & 0xffffff, *n[23:26], *n[28:38])
            if key[1] == "continuous":
                normal[key[0], phase] = route
            assert route == normal[key[0], phase], (key, phase, route)
            if phase == "door":
                x, z = struct.unpack_from("<2f", raw, 8)
                slot = struct.pack("<II", *n[36:38]).index(102)
                assert n[9] & (256 << slot), key
                assert n[24]+n[28+slot] == int(x)//2 + (int(z)//2 << 16), key
        if key[1] == "late site" and phase == "loading":
            assert n[20] == 0x57460101 and not n[23] and not any(n[28:38]), key
        counts[phase] += 1
    return dict(counts)


def bin_route_cache():
    """Replay alternating map visits. Damage one word only after both slots fill.

    Insert bin_restart() between "town" and "restart" before checking outputs.
    Same frame tuple as bin_loading(). Reset only the first frame of each
    trip. Cache entries are private and must never supersede a live beacon.
    """
    cases = {c["name"]: c for c in json.loads((HERE / "seed_cases.json").read_bytes())}
    home, other = cases["town-4-1"], cases["town-1-2"]
    g = home["seed"]

    def station(x, z, act):
        return frame(2*x+1, 2*z+1, [(2*x+3, 2*z-2, 25), (2*x, 2*z, 304.625+act)])

    town4 = town(home)
    stairs = station(17584, 6529, 3)
    marsh = station(14819, 5069, 1)
    offsets = (241, 242, 246, 247, 248, 249, 250, 251)
    for kind in ("normal", "mirror", "stamp", "main", "late", "change", *offsets):
        yield kind, "start", g, struct.pack("<I", 1)+town4[4:], 1, .016, ()
        yield kind, "durance", g, stairs, 750, 4.5, ()
        yield kind, "marsh", g, marsh, 750, 4.5, ()
        yield kind, "town", g, town4, 750, 4.5, ()
        if kind == "change":
            yield kind, "restart", other["seed"], town(other), 750, 4.5, ()
            continue
        damage = {"mirror": (2, 5, 252, 0), "stamp": (2, 5, 232, 0),
                  "main": (2, 4, 252, 0)}.get(kind, ())
        if kind == "late":
            yield kind, "waiting", g, frame(35169, 13059, []), 750, 4.5, ()
            yield kind, "shifted", g, station(17585, 6528, 3), 1, .016, ()
        if kind in offsets:
            damage = (2, 4, kind, 0x06400335)
        if kind in offsets[:4]:
            yield kind, "return6", g, marsh, 750, 0., damage
        else:
            yield kind, "return101", g, stairs, 750, 0., damage


def check_bin_route_cache(packets):
    """Check (N, private) pairs after checking transport and both checksums.

    private is N block 4 at words 241, 242, 246..251, in that order.
    """
    counts = Counter()
    visits = {}
    for (kind, phase, seed, *_), (n, words) in zip(bin_route_cache(), packets, strict=True):
        assert len(n) == 289 and len(words) == 8
        assert tuple(n[:3]) == (0x57465331, seed, seed ^ 0xffffffff), (kind, phase)
        targets = (n[9] & 0xffffff, *n[23:26], *n[28:38])
        if phase in ("start", "restart"):
            assert not any(words) and n[23] == (103 if phase == "start" else 1)
        elif phase in ("durance", "marsh"):
            assert (words[0] & 255) == n[23] == (101 if phase == "durance" else 6)
            visits[n[23]] = targets, tuple(words[:4])
        elif phase == "town":
            assert n[23] == 103 and tuple(words) == visits[6][1]+visits[101][1]
        elif phase == "waiting":
            assert n[20] == 0x57460101 and not n[23] and not any(n[28:38])
        elif phase == "shifted":
            slot = struct.pack("<II", *n[36:38]).index(167)
            assert n[23] == 101 and n[24]+n[28+slot] == 17585 + (6528 << 16)
        else:
            level = 6 if phase == "return6" else 101
            assert targets == visits[level][0], (kind, phase)
            if isinstance(kind, int) or kind == "main":
                assert tuple(words[:4]) == visits[level][1], (kind, phase)
            else:
                # A hit on the older slot keeps both intact. A cold fallback
                # would evict an entry, even if all public targets were right.
                assert tuple(words) == visits[6][1]+visits[101][1], (kind, phase)
        counts[phase] += 1
    return dict(counts)


def check(rows, tests):
    stats = Counter()
    for name, expected, _, count in tests:
        done = False
        for _ in range(count):
            row = next(rows)
            state = row[896:936]
            if state[7] == BUSY:
                assert not done and state[0] == 0 and state[20] == 0x57460100, name
                stats["pending"] += 1
                continue
            done = True
            if expected is None:
                assert not state[0] and state[20] == 0x57460100 and not state[23], name
                stats["invalidated"] += 1
                continue
            assert state[:3] == (0x57465331, expected, expected ^ 0xffffffff), (name, state)
            stats["correct"] += 1
            if name == "door":
                assert state[23] == 101
                tags = struct.pack("<II", *state[36:38])
                for label, pos in ((102, (17880, 6631)), (100, (17511, 6890))):
                    slot = tags.index(label)
                    assert state[9] & (256 << slot)
                    assert state[24] + state[28+slot] == pos[0] + (pos[1] << 16)
        assert done, (name, "did not finish within the test sequence")
    assert next(rows, None) is None
    return dict(stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=int, default=0)
    parser.add_argument("--shader", type=Path, default=OUT/"grid.dxil")
    parser.add_argument("--runner", type=Path, default=OUT/"nav_replay.exe")
    args = parser.parse_args()
    tests = list(cases())
    code = args.shader.read_bytes()
    data = struct.pack("<5QI", 240, 256, 0, 0, 0x140C, len(code)) + code
    data += struct.pack("<I", sum(t[3] for t in tests))
    payload = bytearray(b"".join(raw*count for _, _, raw, count in tests))
    struct.pack_into("<I", payload, 0, 1)  # Reset only the very first frame.
    data += payload
    result = subprocess.check_output(
        [args.runner, "--replay", str(args.adapter)], input=data, timeout=300,
        env={k: v for k, v in os.environ.items() if not k.startswith(("NAV_", "GRID_"))},
    )
    print(check(ROW.iter_unpack(result), tests))


if __name__ == "__main__":
    main()
