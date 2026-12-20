"""Drive the real D3D12 light grid through transient and permanent signal changes."""

import argparse
import os
import struct
import subprocess
from pathlib import Path

from .build import out


def actor(x, mods=None, resist=None, tag=0, aura=None):
    radii = [1.751953125 + tag / 256]
    if mods is not None:
        radii.append(323.625 + mods)
    if resist is not None:
        radii.append(387.625 + resist)
    if aura is not None:
        radii.append(515.625 + aura)
    return [(x, r) for r in radii]


def dispatch(code, adapter, frames, **flags):
    packet = bytearray(struct.pack("<5QI", 240, 256, 0, 0, 0x140C, len(code)))
    packet.extend(code)
    packet.extend(struct.pack("<I", len(frames)))
    for i, (hero, lights) in enumerate(frames):
        batch = [(hero, 47.625), *lights]
        packet.extend(struct.pack("<II3f", i == 0, len(batch), 1001 + hero, 1001, 441.94))
        for x, radius in batch:
            packet.extend(struct.pack("<3f", 1001 + x, 1001, radius))
    env = os.environ.copy()
    for name in ("GRID_TAIL", "NAV_ALL_TAIL", "NAV_GAP", "NAV_DAMAGE"):
        env.pop(name, None)
    raw = subprocess.check_output(
        [out / "nav_replay.exe", "--replay", str(adapter)],
        input=packet, env=env | flags, timeout=240,
    )
    rows = list(struct.iter_unpack("<1185Id", raw))
    assert len(rows) == len(frames)
    return rows


def visible(row):
    assert row[111] == 0x4D570402
    return sorted(
        (row[48 + k] & 63, (row[48 + k] >> 6) & 127, (row[16 + k] >> 24) & 7)
        for k in range(row[1]) if row[112 + k] >> 30 == 3
    )


def exercise(code, adapter, **flags):
    frames, expected = [], []

    def add(lights, result=(), hero=0):
        frames.append((hero, lights))
        expected.append(sorted(result))

    # Keep the same root in world space while both the character and the
    # camera move. Reorder the entire buffer each frame and vary live resists.
    for i in range(160):
        x = 20 + i * .25
        r = i // 4 % 64
        lights = actor(x, None if i % 4 == 1 else 6, None if i % 4 == 2 else r)
        add(lights[::-1] if i % 2 else lights, [(6, r, 0)], i * .125)
    # A zero bitset is a valid observation. The 9th missing sample expires.
    add(actor(8, 0, 0), [(0, 0, 0)])
    for age in range(1, 11):
        add(actor(8, 0), [(0, 0, 0)] if age <= 8 else [])
    add(actor(8, 3, 68, aura=2), [(3, 68, 4)])
    for age in range(1, 11):
        add(actor(8, 3, 68), [(3, 68, 4 if age <= 8 else 0)])
    add(actor(8, 3, 68, aura=1), [(3, 68, 2)])
    add(actor(8, 3, 4), [(3, 4, 0)])
    # Neither a leftover skill pulse nor an ordinary root can keep a line alive.
    add([(8, 326.625), (8, 391.625)])
    add(actor(8, 3))
    add(actor(8, 3, 4), [(3, 4, 0)])
    add(actor(8))
    add(actor(8, 3))
    add(actor(8, 3, 4), [(3, 4, 0)])
    add([])
    add(actor(8, 3))
    # Wrong class, changed immutable modifier, teleports, player discontinuity.
    for reject, hero in [(actor(8, 3, tag=1), 0), (actor(8, 4), 0),
                         (actor(20, 3), 0), (actor(8, 3), 24)]:
        add(actor(8, 3, 4), [(3, 4, 0)])
        add(reject, hero=hero)
    # Both directions of non-unique association must fail closed.
    add(actor(8, 3, 4), [(3, 4, 0)])
    add(actor(8, 3) + actor(9))
    add(actor(7, 3, 4) + actor(9, 3, 5), [(3, 4, 0), (3, 5, 0)])
    add(actor(8, 3))
    # All 32 slots exercise independent age and light ownership, including
    # both halves of each packed history word. Adjacent roots use the same tag.
    for i in range(10):
        group = range(32) if i % 2 == 0 else reversed(range(32))
        lights = [light for j in group for light in actor(8 + j * 4, j, None if i % 2 else j)]
        add(lights, [(j, j, 0) for j in range(32)])
    rows = dispatch(code, adapter, frames, **flags)
    for i, (row, want) in enumerate(zip(rows, expected, strict=True)):
        assert visible(row) == want, (adapter, flags, i, visible(row), want)
        assert row[0] + row[1] == sum(r < 3 for x, r in frames[i][1])
    print(adapter, flags or "front", len(rows), "frames passed", flush=True)


def run(path):
    for adapter in (0, 1):
        code = path.read_bytes()
        exercise(code, adapter)
        exercise(code, adapter, GRID_TAIL="1", NAV_ALL_TAIL="1")
        frames = [(0, actor(8, 3, 4)), (0, actor(8, 3))]
        rows = dispatch(code, adapter, frames, NAV_GAP="1")
        assert visible(rows[0]) and not visible(rows[1])
        print(adapter, "frame gap passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path, nargs="?", default=out / "cached.dxil")
    run(parser.parse_args().grid)
