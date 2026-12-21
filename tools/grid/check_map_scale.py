"""Replay the linked zhCN Map shader with independent Units pitch and UI height."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import numpy as np

from tools.bin_full.ui.build import code

ROOT = Path(__file__).resolve().parents[2]
STAMP = 37
# (UI width, UI height, scene height, pixels per central map unit)
# 0.8 and 1.6 reproduce the pitches inferred from the 720p and 2K captures.
CASES = (
    (1280, 720, 720, .8),
    (1600, 900, 900, 900 / 1080 / .9375),
    (1920, 1080, 1080, 1 / .9375),
    (2556, 1413, 1413, 1.6),
    (2560, 1440, 1440, 1.6),
    (3840, 2160, 2160, 2 / .9375),
)
EXTRA = (
    (1600, 900, 600, 900 / 1080 / .9375),
    (1280, 720, 480, .8),
    (2560, 1440, 720, 1.6),
    (1600, 900, 900, .8),
    (1920, 1080, 1080, 1.),
)
ASPECT = (
    (1440, 1080, 1080, 1 / .9375),
    (1728, 1080, 1080, 1 / .9375),
    (2560, 1080, 1080, 1 / .9375),
    (3440, 1440, 1440, 1.6),
    (1537, 873, 873, 873 / 1080 / .9375),
)


def fold(words):
    h = 2166136261
    for word in words:
        h = ((h ^ int(word)) * 16777619) & 0xffffffff
    return h


def carrier(w, h, scene):
    """Encode the T44 N header, masks and two fixed targets per layout."""
    n = np.zeros(289, "<u4")
    fp = n.view("<f4")
    n[20], n[40], n[206], fp[124] = 0x57460103, STAMP, scene, 1080 * w / h
    for view in (1, 2):
        base = 43 + view * 82
        limit = np.array((428, 253) if view == 1 else (285, 143))
        extent = np.array((.24, .255) if view == 1 else (.16, .155))
        limit = np.minimum(limit, extent * (1080*w/h, 1080) - 16)
        z = 1 if view == 1 else .7
        targets = (
            (76, (-limit[0], -45), (-limit[0] + 68, -45), 48),
            (167 | 1024, (160*z, -40*z), (160*z, -40*z + 25), 38),
        )
        for i, (target, mark, lab, hw) in enumerate(targets):
            pos = base + 25 + 7*i
            n[pos] = target
            fp[pos+1:pos+7] = (*mark, *lab, *mark)
            lo = np.minimum(np.subtract(mark, 23), np.subtract(lab, (hw, 15))) - 1
            hi = np.maximum(np.add(mark, 23), np.add(lab, (hw, 15))) + 1
            cells = ((.5 + .5*np.array([lo, hi])/(limit+23)) * (64, 36)).astype(int)
            for axis, count in enumerate((64, 36)):
                start = base*4 + axis*64
                a, b = np.clip(cells[:, axis], 0, count-1)
                n.view("u1")[start+a:start+b+1] |= 1 << i
    head = [0xd2440112, STAMP, STAMP, (289 << 16) | 31, fold(n)]
    head.append(fold(head))
    field = np.full((540, 960), 0x3400, "<u2")
    for words, offset, header in [(head, 64, True), (n, 9568, False)]:
        bits = np.unpackbits(np.array(words, "<u4").view("u1"), bitorder="little")
        symbols = np.pad(bits, (0, -len(bits) % 3)).reshape(-1, 3) @ [1, 2, 4]
        j = offset + np.arange(len(symbols))
        field[126 if header else 128+2*(j//256), 64+2*(j%256)] |= symbols.astype("u2")
    return field


def measure(rgb, x, y, pitch, ink, stretch=1.):
    # The plate on the left has a translucent background. The arrow
    # only has isolated antialiased edges. Exclude the native player.
    rgb[y-30:y+30, x-45:x+45] = [20, 20, 20, 255]
    occupied = (rgb[:, :x-30, 3] != 255).sum(axis=0)
    cols = np.where(occupied >= 5)[0]
    assert cols.size, "missing plate"
    run = max(np.split(cols, np.where(np.diff(cols) > 1)[0] + 1), key=len)
    plate = rgb[:, run[0]:run[-1]+1, :]
    rows, cols = np.where(plate[:, :, 3] != 255)
    width, height = int(np.ptp(cols)) + 1, int(np.ptp(rows)) + 1
    gy, gx = np.where((plate[:, :, 2] > 110) & (plate[:, :, 0] > 52))
    assert gx.size, "missing text"
    glyph = int(np.ptp(gy)) + 1
    # Purple waypoint on the right, excluding its caption below.
    pin = rgb[:round(y - 40*pitch + 12*ink), x+30:, :]
    yy, xx = np.where((pin[:, :, 2] > 128) & (pin[:, :, 0] > 64))
    assert xx.size, "missing pin"
    diamond = int(np.ptp(xx)) + 1
    center = (int(xx.min()) + int(xx.max()) + 1)/2 + x + 30
    error = abs(center - x - 160*pitch*stretch)
    return width, height, glyph, diamond, error


def replay(work, adapter, case, side, low, variants, stretch=1., panel=False, content_scale=.8):
    w, h, scene, pitch = case
    carrier(w, h, scene).tofile(work / "field.bin")
    env = {k: v for k, v in os.environ.items() if not k.startswith("NAV_") and k != "MAP_ICON"}
    env.update(NAV_SINGLE_DRAW="1", NAV_T44="field.bin", NAV_MAP_SIZE=f"{w}x{h}",
               NAV_UNITS=str(side), NAV_HUD="units.lowend.sprite" if low else "units.sprite",
               NAV_MAP_PITCH=str(pitch), NAV_AXIS_X=str(stretch), NAV_SNAP="1")
    scale = h/1080
    ink = content_scale*scale/.9375 / (1.4 if side else 1)
    home_x = w * (.5, 1/6, 5/6)[side]
    home_y = h * (1/6 if side else .5)
    # Harrogath 1920x1080 capture: Units centre moves from 962 to 1522.
    x = round(home_x + (562 if panel else 2)*scale)
    y = round(home_y + (-7, 44, 35)[side]*scale)
    first = {}
    shifts = [(0, 0), (-2, 1), (.67, -.74), (1, 2)] if low else [(0, 0), (-2, 2), (.63, .76), (1, -1)]
    if panel:
        shifts = [(0, 0)]  # A translated map follows the actual player quad.
    for dx, dy in shifts:
        env.update(NAV_OFFSET_X=str(x - home_x + dx), NAV_OFFSET_Y=str(y - home_y + dy))
        subprocess.run([work / "render.exe", str(adapter), "grid.bin", "0", *variants],
                       cwd=work, env=env, check=True, stdout=subprocess.DEVNULL)
        for variant in variants:
            path = work / (variant + ".rgba")
            rgb = np.fromfile(path, "u1").reshape(h, w, 4)
            path.unlink()
            width, height, glyph, diamond, error = measure(rgb, x, y, pitch/(2 if side else 1), ink, stretch)
            delta = np.abs(rgb.astype("i2") - first.setdefault(variant, rgb))
            changed = int((delta.max(axis=2) > 1).sum())
            row = dict(w=w, h=h, side=side, scene=scene, pitch=pitch, stretch=stretch, low=low, shader=variant,
                       panel=panel, dx=dx, dy=dy, plate=[width, height], glyph=glyph, diamond=diamond,
                       pin_error=round(error, 3), changed=changed, max_delta=int(delta.max()))
            assert abs(width - 96*ink) <= 1.1 and abs(height - 30*ink) <= 1.1, row
            assert abs(glyph - 21*ink) <= 2.6 and abs(diamond - 20.76*ink) <= 2.6, row
            assert error <= 1.2 and not changed, row
            yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--adapter", type=int, default=0)
    parser.add_argument("--renderer", type=Path, help="Prebuilt tools/grid/render.cpp")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--content-scale", type=float, default=.8, help="Expected artwork scale (editor default 1)")
    parser.add_argument("--extra", action="store_true", help="Also use low-end atlas and scaled scenes")
    parser.add_argument("--aspect", action="store_true", help="Also vary window aspect and Units X pitch")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT / "artifacts") as tmp:
        work = Path(tmp)
        if args.renderer:
            shutil.copyfile(args.renderer, work / "render.exe")
        else:
            subprocess.run(["cmd", "/d", "/c", ROOT / "artifacts/grid/draw.cmd"], cwd=work, check=True)
        grid = np.zeros(1185, "<u4")
        grid[936] = STAMP
        grid.tofile(work / "grid.bin")
        with zipfile.ZipFile(args.zip) as z:
            (prefix,) = [k.removesuffix("shaders/ps_ui_p.bin") for k in z.namelist()
                         if k.endswith(".mpq/data/hd/shaders/ps_ui_p.bin")]
            ui = z.read(prefix + "shaders/ps_ui_p.bin")
            for i in (1, 2, 4):
                (work / f"ui{i}.cso").write_bytes(code(ui, i))
            for name in ("units.sprite", "units.lowend.sprite"):
                (work / name).write_bytes(z.read(prefix + "global/ui/automap/" + name))
        rows = []
        for case in CASES + (EXTRA if args.extra else ()) + (ASPECT if args.aspect else ()):
            low = case in EXTRA
            variants = ["ui2.cso", "ui4.cso"] if low else ["ui1.cso"]
            if case in CASES + EXTRA:
                rows.extend(replay(work, args.adapter, case, 0, low, variants, panel=True, content_scale=args.content_scale))
            stretches = (1., .8, 1.2) if args.aspect and case == CASES[2] else (1.,)
            for stretch in stretches:
                for side in range(3):
                    rows.extend(replay(work, args.adapter, case, side, low, variants, stretch, content_scale=args.content_scale))
                    print(case, stretch, side, rows[-1]["plate"], flush=True)
        if args.report:
            args.report.write_text(json.dumps(rows, indent=2), encoding="utf8")
        print(len(rows), "frames passed")


if __name__ == "__main__":
    main()
