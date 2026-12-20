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
