"""Replay consecutive transitions from package DXIL. See docs/project.md for fixtures."""
import argparse
import json
import mmap
import struct
import subprocess
from collections import Counter
from pathlib import Path

from nav import CACHE, CS, PACKAGES, ROOT, common_files, digest, prefix, read_zip
from scripts.wayfinder.core.navigation import WAYPOINT
from verify import check, waypoint_tags

TOWNS = (1, 40, 75, 103, 109)
OUT = ROOT / "artifacts/routes"
STRIDE = 4096


def load(key):
    return json.loads((CACHE / key).read_bytes())


def act(level):
    return sum(t <= level for t in TOWNS)


def camp(line):
    reset, reps, x, y, lights = line.split(maxsplit=4)
    return f"{reset} {reps} {float(x)+.96} {float(y)+.96} 441.97 {lights.strip()}"


def move(x, y, *marks, reset=-1):
    row = [reset, 1, 2*x+1, 2*y+1, 441.94, 2*x+3, 2*y-2, 25]
    for u, v, r in marks:
        row.extend((2*u, 2*v, r))
    return " ".join(map(str, row))


def tour(ids):
    """Euler circuit: visit all directed, non-self edges exactly once without resetting bins."""
    edges = {a: [b for b in ids if a != b] for a in ids}
    stack, order = [ids[0]], []
    while stack:
        options = edges[stack[-1]]
        if options:
            stack.append(options.pop())
        else:
            order.append(stack.pop())
    check(len(order) == 1483 and len(set(zip(order, order[1:]))) == 1482, "waypoint tour")
    return order


def gates(rooms, level):
    entries = rooms[level][4]
    if level < 40:
        return [(int(k), x, y) for k, (x, y) in entries.items() if int(k) < 40]
    return entries


def point(rooms, level, to=None):
    x, y, w, h = rooms[level][:4]
    u, v = next(((u, v) for t, u, v in gates(rooms, level) if t == to), (w//2, h//2))
    return x+max(2, min(w-3, u)), y+max(2, min(h-3, v))


def itinerary(rooms, seed):
    """Walk each act's reciprocal doors and continuous outdoor borders in both directions."""
    # Fixtures omit border crossings, scripted portals and a few return arrows.
    extra = [(1, 39), (4, 38), (46, 74), (54, 74), (76, 78), (107, 108),
             (109, 121), (111, 125), (112, 126), (117, 127), (131, 132)]
    extra.extend((109, i) for i in range(133, 137))
    for lo, hi in [(40, 45), (75, 83), (103, 106), (109, 112)]:
        extra.extend((i, i+1) for i in range(lo, hi))
    # Chamber access is through the true tomb. The first two distinct rolls
    # are the boss and staff rooms; the boss uses the first roll here.
    state = seed*0x6ac690c5 + 666
    for _ in range(24):
        state = (state & 0xffffffff)*0x6ac690c5 + (state >> 32)
        boss = 66+(state & 0xffffffff) % 7
        state = (state & 0xffffffff)*0x6ac690c5 + (state >> 32)
        if 66+(state & 0xffffffff) % 7 != boss:
            break
    extra.append((boss, 73))
    graph = {lv: set() for lv in rooms}
    for a in rooms:
        for b, _, _ in gates(rooms, a):
            if b in rooms and act(a) == act(b) and any(t == a for t, *_ in gates(rooms, b)):
                graph[a].add(b)
    for a, b in extra:
        graph[a].add(b)
        graph[b].add(a)
    seen = set()

    def visit(a):
        seen.add(a)
        for b in sorted(graph[a] - seen):
            if b in seen:
                continue
            yield a, b
            yield from visit(b)
            yield b, a

    for town in TOWNS:
        yield 0, town
        yield from visit(town)
    check(len(seen) == 136, f"unvisited areas {rooms.keys()-seen}")


def approach(rooms, a, b):
    x, y, w, h = rooms[a][:4]
    u, v, rw, rh = rooms[b][:4]
    if any(t == b for t, *_ in gates(rooms, a)):
        return point(rooms, a, b)
    # A point just inside the common outdoor border, or an interior sample
    # for portals with no inverse warp coordinate in the fixture.
    if x <= u+rw and u <= x+w and y <= v+rh and v <= y+h:
        px = (max(x, u)+min(x+w, u+rw))//2
        py = (max(y, v)+min(y+h, v+rh))//2
        return min(max(x+2, px), x+w-3), min(max(y+2, py), y+h-3)
    return point(rooms, a, b)


def scenes(tags, full=False):
    bindings = load("WayfinderW3/bindings.json")
    stations = load("WayfinderW3/stations.json")
    refs = load("PMNav4/ref.json")
    camps = {str(r[0]): camp(line) for r, line in zip(refs, load("WayfinderHD13/town.json"), strict=True)}
    first = {str(g): maps for g, d, maps in load("PMPure/gold.json") if d == 2}
    world = load("PMWorld/all.json") | load("WayfinderHD13/holdout.json")
    check(len(stations) == 80 and len(camps) == 128, "expected 80 waypoint and 128 map seeds")
    station_ids = {r[0] for r in next(iter(stations.values()))}
    for index, (g, line) in enumerate(camps.items()):
        rooms = {int(k): v for k, v in (first[g] | world[g]).items()}

        def add(group, lv, sample, origin=0):
            return (group, int(g), origin, lv, sample)

        if index:
            yield add("switch-seed", 1, "-1 "+line.split(" ", 1)[1])
        yield add("camp", 1, line)
        if g in stations:
            wp = {}
            for lv, a, obj, x, y, _ in stations[g]:
                tag = tags[bindings[str(obj)][1]]
                check(tag == 304.625+a and act(lv) == a, f"wrong station {g}/{lv}")
                wp[lv] = (x, y, tag)
            check(wp.keys() == station_ids and len(wp) == 39, "missing waypoints")
            order = tour(list(wp)) if full else list(wp)
            for j, lv in enumerate(order):
                marker = wp[lv]
                yield add("station" if j else "start", lv, move(*marker[:2], marker), order[j-1] if j else 0)
            for lv in wp:
                x, y, _ = wp[lv]
                yield add("offset", lv, move(x-4, y+3, wp[lv]))
                yield add("walk", lv, move(x-7, y+5))
            # First act spawn, actual field waypoint, fly to tower and go down and back.
            yield add("camp", 1, line)
            for lv in (1, 6):
                yield add("approach", lv, move(*wp[lv][:2], wp[lv]))
            x, y = wp[6][:2]
            u, v = point(rooms, 6, 20)
            steps = max(1, (max(abs(x-u), abs(y-v))+19)//20)
            for i in range(1, steps+1):
                yield add("approach", 6, move(x+(u-x)*i//steps, y+(v-y)*i//steps))
            path = [6, *range(20, 26), *range(24, 19, -1), 6]
            for a, b in zip(path, path[1:]):
                yield add("tower", a, move(*point(rooms, a, b)))
                yield add("tower", b, move(*point(rooms, b, a)), a)
            # Stale source, competing lights, delayed destination, and bins unavailable.
            x, y, _ = wp[29]
            ox, oy, _ = wp[40]
            old = (ox, oy, 301.625)
            yield add("town", 40, move(ox, oy, old))
            yield add("wait", 0, move(x, y), 40)
            yield add("wait", 0, move(x+1, y+1), 40)
            yield add("stale", 29, move(x, y, old, wp[29]))
            yield add("conflict", 0, move(x, y, (x, y, 306.625), wp[29]), 29)
            yield add("recover", 29, move(x, y, wp[29]))
            yield add("seed-only", 0, move(x, y, reset=0))
            yield add("restore", 29, move(x, y, wp[29]))
            # An impossible landing must not write the new act to any replica.
            yield add("invalid", 0, move(46000, 46000, (46000, 46000, 309.625)), 29)
            yield add("resume", 29, move(x, y))
            for lv in (42, 43, 44, 76, 77, 78, 79, 80, 81, 83, 106, 107, 111, 112, 117):
                u, v, _ = wp[lv]
                yield add("camp", 1, line)
                yield add("delayed", 0, move(u, v), 1)
                yield add("arrival", lv, move(u+1, v+1, wp[lv]))
                yield add("continue", lv, move(u+3, v+3))
            for src, dst in ((43, 77), (77, 43)):
                for lv in (src, dst):
                    yield add("near", lv, move(*wp[lv][:2], wp[lv]))
            # Return via a same-act town portal to an interior without a station.
            yield add("warp", 6, move(*wp[6][:2], wp[6]))
            yield add("doorway", 6, move(*point(rooms, 6, 20)))
            yield add("doorway", 20, move(*point(rooms, 20, 6)), 6)
            yield add("portal", 1, move(*wp[1][:2], wp[1]))
            yield add("portal", 20, move(*point(rooms, 20, 21)), 1)
        if full:
            for src, dst in itinerary(rooms, int(g)):
                if not src:
                    x, y = point(rooms, dst)
                    mark = 48.625 if dst == 1 else 299.625+act(dst)
                    yield add("town-entry", dst, move(x, y, (x, y, mark)))
                    continue
                x, y = approach(rooms, src, dst)
                markers = []
                if src in TOWNS:
                    markers.append((x, y, 48.625 if src == 1 else 299.625+act(src)))
                yield add("inside", src, move(x, y, *markers))
                yield add("passage", dst, move(*approach(rooms, dst, src)), src)
        # Isolate door selection: confirm the source on its final frame, never tag the destination.
        for src in sorted(station_ids):
            for dst, dx, dy in gates(rooms, src):
                if not any(lv == src for lv, *_ in gates(rooms, dst)):
                    continue
                x, y, w, h = rooms[src][:4]
                u, v = x+min(w-3, max(2, dx)), y+min(h-3, max(2, dy))
                yield add("source", src, move(u, v, (u, v, 304.625+act(src))))
                yield add("door", dst, move(*point(rooms, dst, src)), src)


def replay(exe, folder, rows, adapter, mode, out):
    package = read_zip(folder / ("D2RNav" + mode.title() + ".zip"), prefix(mode))
    check(waypoint_tags(package) == waypoint_tags(common_files()), f"wrong {mode} markers")
    payload = package[CS]
    code = payload[payload.index(b"DXBC"):]
    check(struct.unpack_from("<I", code, 24)[0] == len(code), "invalid shader length")
    shader = out / (mode + ".dxil")
    shader.write_bytes(code)
    capture = out / (mode + ".bin")
    print(mode, digest(code), len(rows), "frames", flush=True)
    subprocess.run([exe, shader, capture, str(adapter)], cwd=out, check=True,
                   input="".join(row[-1]+"\n" for row in rows).encode("ascii"), timeout=900)
    check(capture.stat().st_size == STRIDE*len(rows), "incomplete capture")
    errors, examples, counts = Counter(), [], Counter()
    waypoints = {(int(g), lv): (x, y) for g, sites in load("WayfinderW3/stations.json").items()
                 for lv, _, _, x, y, _ in sites}
    predicted, measured = set(), set()
    signature = bytearray()
    with capture.open("rb") as fp, mmap.mmap(fp.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for i, (group, seed, src, lv, _) in enumerate(rows):
            start = STRIDE*i
            words = struct.unpack_from("<40I", data, start+864)
            signature.extend(data[start+864:start+1024])
            state, area, flags = words[20], words[23], words[9]
            counts[group] += 1
            expected = act(lv or src)
            mask = flags >> 8 & 255
            if not lv:
                ok = state == 0x57460101 and not any(words[28:38]) and not mask
            else:
                guiding = lv not in (73, 108, 132, 133, 134, 135, 136)
                ok = bool(mask) == guiding and state == (0x57460103 if guiding else 0x57460102)
                labels = list(data[start+1008:start+1016])
                ok &= mask == sum(1 << k for k, v in enumerate(labels) if v)
                # The first walk through a door has no station light. Compare
                # that prediction separately from a landing and a cached walk.
                key = seed, lv
                if key in waypoints and group in ("passage", "town-entry", "camp", "station",
                                                   "start", "offset", "walk"):
                    observed = group in ("station", "start", "offset", "walk")
                    (measured if observed else predicted).add(key)
                    ok &= labels.count(WAYPOINT) == 1
                    if WAYPOINT in labels:
                        slot = labels.index(WAYPOINT)
                        pos = words[24] + words[28 + slot]
                        actual = (pos & 65535, pos >> 16)
                        estimated = bool(flags & (1 << (16 + slot)))
                        if not observed and lv == 3:
                            ok &= estimated and all(a//40 == b//40 for a, b in zip(actual, waypoints[key]))
                        else:
                            ok &= not estimated and actual == waypoints[key]
                if lv in range(20, 26):
                    ok &= labels[:2] == ([21, 6] if lv == 20 else [lv-1, 142 if lv == 25 else lv+1])
                if mode == "edge" and guiding:
                    layout = struct.unpack_from("<256I", data, start+1024)
                    ok &= layout[251] == 0x4d553701 and layout[249] == 1920 | (1080 << 16)
                    ok &= sorted(layout[193+7*j] & 255 for j in range(mask.bit_count())) == sorted(filter(None, labels))
            if expected:
                ok &= all(struct.unpack_from("<II", data, start+1024*b+1008) == (seed, expected)
                          for b in (1, 2, 3))
            if not ok or (words[1], words[3], area, flags & 7) != (seed, expected, lv, expected):
                errors[f"{group} {src}->{lv} got {area}"] += 1
                if len(examples) < 24:
                    examples.append([i, seed, src, lv, area, words[3], hex(state), group])
    check(measured == waypoints.keys(), "incomplete measured waypoint coverage")
    if counts["passage"]:
        check(predicted == waypoints.keys(), "incomplete unmarked waypoint coverage")
    result = dict(shader=digest(code), frames=len(rows), groups=counts, errors=errors,
                  predicted_waypoints=len(predicted), measured_waypoints=len(measured),
                  examples=examples, core=digest(signature))
    (out / f"{mode}.json").write_text(json.dumps(result, indent=2)+"\n")
    print(mode, sum(errors.values()), "failures", errors.most_common(10), flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=PACKAGES)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--exe", type=Path, default=OUT/"routes.exe")
    parser.add_argument("--adapter", type=int, default=0)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--mode", choices=("feet", "head", "edge", "both"), default="both")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(exist_ok=True, parents=True)
    rows = list(scenes(waypoint_tags(common_files()), args.full))
    print(Counter(row[0] for row in rows), flush=True)
    modes = ["feet", "edge"] if args.mode == "both" else [args.mode]
    results = [replay(args.exe.resolve(), args.folder, rows, args.adapter, m, out) for m in modes]
    check(all(not r["errors"] for r in results), f"see reports in {out}")
    check(len({r["core"] for r in results}) == 1, "compute outputs differ between modes")
