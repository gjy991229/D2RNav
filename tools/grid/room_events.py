"""Import independent DRLG room traces, paired with optional edge draws off/on.

Run from the project root with python -m tools.grid.room_events events.txt.
A record is: face role edge mask seed layout followed by x,y,tick,radix,count
for each ground tile. Count is the cumulative number of optional east-edge
draws *before* that tile. Coordinates are preset-local. The simulator records
room interiors only and preserves neighbouring room ownership.
"""
from collections import defaultdict
import argparse
import json
from pathlib import Path
from scripts.wayfinder.core.generate_edges import ROOM, rooms

ANCHORS = [(26,7), (30,13), (26,24), (12,18), (30,40), (23,33), (9,8), (19,4)]


def extract(lines):
    tags = {key: coords for key, coords, _, _ in rooms()}
    pairs = defaultdict(dict)
    for line in lines:
        fields = line.split()
        f, role, edge, mask, seed, layout = map(int, fields[:6])
        assert edge in (0, 1) and role in (0, 1) and 0 <= mask < 256
        key = str(f) + "PG"[role]
        x, y = ANCHORS[f]
        cells = {}
        for field in fields[6:]:
            u, v, tick, radix, count = map(int, field.split(","))
            cells[u, v] = tick, radix, count
        ticks, counts = [], []
        for word in tags[key]:
            pos = word & 1023
            tick, radix, count = cells[x+pos%31-15, y+pos//31-15]
            assert tick > 0 and radix == (12 if f < 4 else word >> 18)
            ticks.append(tick)
            counts.append(count)
        pair = pairs[key,layout,seed,mask]
        assert edge not in pair
        pair[edge] = tuple(ticks), tuple(counts)

    seen = defaultdict(set)
    masks = defaultdict(set)
    for (key,layout,seed,mask), pair in pairs.items():
        ordinary, count = pair[0]
        actual, check = pair[1]
        assert count == check and tuple(t+c for t,c in zip(ordinary,count)) == actual
        masks[key,layout,seed].add(mask)
        seen[key].add((ordinary,count))
    assert set(seen) == set(tags)
    assert all(len(v) == 256 for v in masks.values())
    result = {k: sorted(v) for k,v in sorted(seen.items())}
    return '{\n'+',\n'.join('  "'+k+'": [\n'+',\n'.join('    '+json.dumps(v)
            for v in rows)+'\n  ]' for k,rows in result.items())+'\n}\n'


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    with args.events.open() as stream:
        data = extract(stream)
    if args.out:
        args.out.write_text(data, encoding="utf8", newline="\n")
    elif data != (ROOM / "room_events.json").read_text():
        raise SystemExit("Trace differs from the checked-in events")
    else:
        print("Room events match")
