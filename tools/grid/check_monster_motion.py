"""Replay a real unsolved Grid packet through the native Units draw in each mode.

Use the default monster settings. The sampling regions assume 100% mapScale,
default marker sizes and visible ordinary dots, crowns and affix text.
"""

import argparse
import os
import subprocess
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from scripts.wayfinder.compat.pso import check
from tools.display import navwatch

from .build import out
from .check_affixes import actor, dispatch, visible
from .check_map_motion import OUT, UNITS


def sample(base, adapter, w, h):
    # Separate the ordinary point and the elite with six affixes/immunities so
    # we can check both in one draw, without relying on player pixels.
    code = check.Package(base / navwatch.GRID)[0].code
    (row,) = dispatch(code, adapter, [(0, actor(-84) + actor(84, 7, 7))])
    assert row[:2] == (1, 1) and visible(row) == [(7, 7, 0)]
    assert row[680 + 236] != 0x57460103, "fixture unexpectedly solved navigation"
    words = np.array(row[:-1], dtype="<u4")
    if (w, h) != (1920, 1080):
        # Change only the simulated viewport. Older grids repeat the aspect
        # word in all three views, so don't give those shaders a height hint.
        width = np.float32(1080 * w / h).view(np.uint32)
        words[680 + 340] = words[680 + 504] = width
        words[680 + 422] = width if row[680 + 422] == row[680 + 340] else h
    return words


def replay(work, base, mode, args):
    w, h = map(int, args.size.split("x"))
    words = sample(base, args.adapter, w, h)
    words.tofile(work / "sample.bin")
    ui = work / "ui.cso"
    ui.write_bytes(check.Package(base / navwatch.UI)[1].code)
    units = base / (UNITS + (".lowend" if args.low else "") + ".sprite")
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith("NAV_") and k != "MAP_ICON"
    }
    env.update(
        NAV_SINGLE_DRAW="1", NAV_HUD=str(units), NAV_HD_PITCH="1", NAV_MAP_SIZE=args.size
    )
    if args.snap:
        env["NAV_SNAP"] = "1"
    scale = h / 1080
    for side in args.side or range(3):
        env["NAV_UNITS"] = str(side)
        ox, oy = 2 * scale, (-7, 44, 35)[side] * scale
        x = round((w / 2, w / 6, w * 5 / 6)[side] + ox)
        y = round((h / 2 if side == 0 else h / 6) + oy)
        pitch = scale / (0.9375 * (2 if side else 1))
        case = (mode, args.adapter, args.size, side, units.name)

        def render(dx, dy):
            env.update(NAV_OFFSET_X=str(ox + dx), NAV_OFFSET_Y=str(oy + dy))
            subprocess.run(
                [work / "render.exe", str(args.adapter), "sample.bin", "0", ui],
                cwd=work,
                env=env,
                check=True,
                stdout=subprocess.DEVNULL,
            )
            rgb = np.fromfile(str(ui) + ".rgba", np.uint8).reshape(h, w, 4)[:, :, :3]
            # All three test elements lie well outside the player's column.
            margin = round(26 * pitch) + 4
            rgb[:, x - margin : x + margin] = 20
            return rgb

        first = render(-1, -1)
        second = render(0.63, 0.76) if args.snap else render(1, 1)
        diff = np.abs(first.astype(np.int16) - second)
        changed = int((diff > 1).any(axis=2).sum())
        assert not changed, (case, "unstable pixels", changed, diff.max())

        # A pan must move each element with the map. Compare centroids to
        # allow subpixel differences between locked and unsnapped origins.
        pan = round(24 * scale)
        moved = render(0, pan)
        for frame, dy in ((first, 0), (moved, pan)):
            rows, cols = np.where((frame != 20).any(axis=2))
            yy = rows - y - dy
            xx = cols - x
            # +/-84 world units project to +/-134.4 x and +/-67.2 y.
            # The line occupies the strip 15..48 local units above the crown.
            masks = {
                "dot": xx < 0,
                "crown": (xx > 0) & (yy >= 52 * pitch),
                "affixes": (xx > 0) & (yy < 52 * pitch),
            }
            centers = {}
            for name, mask in masks.items():
                # A blank dark plate must not count as visible lettering.
                pixels = frame[rows[mask], cols[mask]]
                bright = (pixels.max(axis=1) > 100).sum()
                minimum = (200 if name == "affixes" else 20) * pitch**2
                assert bright > minimum, (case, name, "missing pixels", dy, bright)
                centers[name] = yy[mask].mean()
            if dy == 0:
                initial = centers
            else:
                for name in centers:
                    assert abs(centers[name] - initial[name]) < 2, (
                        case, name, initial, centers
                    )
        print(*case, "stable", changed, "changed pixels, pan OK", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=int, default=0)
    parser.add_argument("--mode", choices=navwatch.MODES, action="append")
    parser.add_argument(
        "--base", type=Path, help="Existing MPQ directory or its parent (default marker settings only)"
    )
    parser.add_argument("--side", type=int, choices=range(3), action="append")
    parser.add_argument("--size", default="1920x1080")
    parser.add_argument("--low", action="store_true")
    parser.add_argument(
        "--snap", action="store_true", help="Round quad edges independently"
    )
    args = parser.parse_args()
    scratch = out / "monster-motion-check"
    scratch.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=scratch) as tmp:
        work = Path(tmp)
        subprocess.run(["cmd", "/d", "/c", out / "draw.cmd"], cwd=work, check=True)
        if args.base:
            base = args.base.resolve()
            if not (base / navwatch.UI).is_file():
                (base,) = base.glob("*.mpq")
            replay(work, base, base.name, args)
        else:
            for mode in args.mode or navwatch.MODES:
                with tempfile.TemporaryDirectory(dir=work) as folder:
                    target = Path(folder) / "D2RNav"
                    with zipfile.ZipFile(OUT / f"D2RNav-3.1.0-zhCN-{mode}.zip") as z:
                        for key in (navwatch.UI, navwatch.GRID, *navwatch.UNITS):
                            z.extract("D2RNav/D2RNav.mpq/" + key, folder)
                    replay(work, target / "D2RNav.mpq", mode, args)


if __name__ == "__main__":
    main()
