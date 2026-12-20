"""Exercise the shipped DS1 projection and every cached view on real D3D12."""

import argparse
import os
import struct
import subprocess
from pathlib import Path

from .replay import gpu, out


def floating(word):
    return struct.unpack("<f", struct.pack("<I", word))[0]


def exercise(code, adapter):
    camp = next(gpu._cases())[3]
    frames = []
    expected = []
    # The fixture eye is specified by its ground-plane intercept plus height.
    # Each group starts in a real camp. Vary elevation without changing DS1.
    for area, x, z, radius in (
        (103, 5044, 5019, 308.625),
        (109, 5114, 5069, 309.625),
        (52, 10104, 6698, 306.625),
        (74, 25449, 5449, 306.625),
    ):
        for dx, dz in ((2, -2), (-4, 1), (0, 0), (3, 6)):
            frames.append(camp)
            for height in (0., 34.96088, -12., 8., 0.):
                frames.append(struct.pack(
                    "<II6f", 0, 1, 2*(x+dx)+1, 2*(z+dz)+1, 441.94+height,
                    2*x, 2*z, radius,
                ))
                expected.append((len(frames)-1, area, x+dx, z+dz, dx, dz))
    packet = struct.pack("<5QI", 240, 256, 0, 0, 0x140C, len(code)) + code
    packet += struct.pack("<I", len(frames)) + b"".join(frames)
    data = subprocess.check_output(
        [out / "nav_replay.exe", "--replay", str(adapter)], input=packet,
        env={k: v for k, v in os.environ.items() if not k.startswith(("NAV_", "GRID_"))},
        timeout=300,
    )
    rows = list(struct.iter_unpack("<1185Id", data))
    assert len(rows) == len(frames)
    for i, area, x, z, dx, dz in expected:
        row = rows[i]
        assert row[919] == area and row[907] == x+(z<<16), (i, area, row[919], row[907])
        assert row[680+422] == 1080
        n = ((row[905] >> 8) & 255).bit_count()
        for view, scale in enumerate((28.8, 3.2, 3.2*.70)):
            pos = 939 + view*82 + 25
            slot, = [p for p in range(pos, pos+7*n, 7) if row[p] & 255 == 167]
            assert row[slot] & 1024
            actual = tuple(map(floating, row[slot+1:slot+3]))
            want = ((dz-dx)*scale, -(dx+dz)*scale*.5)
            assert max(abs(a-b) for a,b in zip(actual, want)) < .01, (i, area, view, actual, want)
    print(adapter, len(expected), "positions x 3 views OK", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("grid", type=Path, nargs="?", default=out / "cached.dxil")
    parser.add_argument("--adapter", type=int, action="append")
    args = parser.parse_args()
    code = gpu._shader(args.grid).code if args.grid.suffix == ".bin" else args.grid.read_bytes()
    for card in args.adapter or (0, 1):
        exercise(code, card)
