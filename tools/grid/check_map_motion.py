"""Replay Map's native Units draw at real viewport sizes with fixed T48 targets."""

import argparse
import os
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from scripts.wayfinder.compat.pso import check
from tools.display import navwatch

from .build import out
from .check_hud import OUT

SIZES = (
    (1600, 900),
    (1366, 768),
    (1537, 873),
    (1920, 1080),
    (2560, 1440),
    (3840, 2160),
    (1680, 1050),
    (3440, 1440),
)
UNITS = "data/hd/global/ui/automap/units"


def replay(work, base, adapter, sizes, low, hd, snap, scaled):
    ui = work / "ui.cso"
    ui.write_bytes(check.Package(base / navwatch.UI)[1].code)
    units = base / (UNITS + (".lowend" if low else "") + ".sprite")
    rows = struct.iter_unpack(
        "<1185Id", (out / f"cached-{adapter}-200.bin").read_bytes()
    )
    best = max(rows, key=lambda r: ((r[905] >> 8) & 255).bit_count())
    words = np.array(best[:-1], dtype="<u4")
    # Only the icon may move. Exclude monster marks and leave navigation intact.
    words[:2] = 0
    words[9:37] = 0
    sample = work / "sample.bin"
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("NAV_") and k != "MAP_ICON"
    }
    env.update(NAV_SINGLE_DRAW="1", NAV_HUD=str(units))
    if hd:
        env["NAV_HD_PITCH"] = "1"
    if snap:
        env["NAV_SNAP"] = "1"
    failures = []
    for w, h in sizes:
        # Reuse the same cached pins and captions. Only the effective viewport
        # aspect changes here. This test measures motion, not label placement.
        words[680 + 340] = np.float32(1080 * w / h).view(np.uint32)
        words[680 + 422] = h * 2 // 3 if scaled else h
        words.tofile(sample)
        env["NAV_MAP_SIZE"] = f"{w}x{h}"
        scale = h / 1080
        for side in range(3):
            env["NAV_UNITS"] = str(side)
            x0, y0 = ((w / 2, h / 2), (w / 6, h / 6), (5 * w / 6, h / 6))[side]
            ox = 2 * scale if hd else 0
            oy = (-7, 44, 35)[side] * scale if hd else 0
            x, y = round(x0 + ox), round(y0 + oy)
            radius = round(25 * scale) + 5

            # A fractional displacement lets opposite quad edges round separately.
            frames = []
            for dx, dy in ((-1, -1), (0.63, 0.76) if snap else (1, 1)):
                env.update(NAV_OFFSET_X=str(ox + dx), NAV_OFFSET_Y=str(oy + dy))
                subprocess.run(
                    [work / "render.exe", str(adapter), sample, "0", ui],
                    cwd=work,
                    env=env,
                    check=True,
                    stdout=subprocess.DEVNULL,
                )
                rgb = np.fromfile(str(ui) + ".rgba", np.uint8).reshape(h, w, 4)[
                    :, :, :3
                ]
                rgb[y - radius : y + radius, x - radius : x + radius] = 20
                frames.append(rgb)

            first, second = frames
            drawn = int((first != 20).any(axis=2).sum())
            diff = np.abs(first.astype(np.int16) - second)
            changed = int((diff > 1).any(axis=2).sum())
            print(
                adapter,
                w,
                h,
                side,
                "drawn",
                drawn,
                "changed",
                changed,
                "max RGB delta",
                int(diff.max()),
                flush=True,
            )
            if changed or drawn < 1800 * scale**2:
                failures.append((adapter, w, h, side, drawn, changed))
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, default=OUT / "D2RNav-3.1.0-zhCN-Map.zip",
                        help="Use an archived Grid-only Map package")
    parser.add_argument("--adapter", type=int, default=0)
    parser.add_argument("--low", action="store_true")
    parser.add_argument("--native-pitch", action="store_true")
    parser.add_argument(
        "--snap", action="store_true", help="Round quad edges independently"
    )
    parser.add_argument(
        "--scaled", action="store_true", help="Scene height differs from UI"
    )
    parser.add_argument("--size", type=str, action="append")
    args = parser.parse_args()
    sizes = [tuple(map(int, s.split("x"))) for s in args.size] if args.size else SIZES
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        subprocess.run(["cmd", "/d", "/c", out / "draw.cmd"], cwd=work, check=True)
        base = work / "D2RNav/D2RNav.mpq"
        with zipfile.ZipFile(args.zip) as z:
            for key in (navwatch.UI, UNITS + ".sprite", UNITS + ".lowend.sprite"):
                z.extract("D2RNav/D2RNav.mpq/" + key, work)
        failures = replay(
            work,
            base,
            args.adapter,
            sizes,
            args.low,
            not args.native_pitch,
            args.snap,
            args.scaled,
        )
        assert not failures, failures


if __name__ == "__main__":
    main()
