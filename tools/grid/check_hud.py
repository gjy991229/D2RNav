"""Exercise the archived Grid-only HUD bytecode. Never supply T48 during final composition."""

import json
import os
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from scripts.wayfinder.compat.pso import check
from tools.display import grid_link, navwatch
from .build import out

# This replay binds a Grid-only capture. BIN packages use T44 for navigation.
OUT = out.parent / "release-3.1.0"

PREFIX = "D2RNav/D2RNav.mpq/"
HUD = "data/hd/global/ui/panel/hud_02/navwatch_full"
UNITS = "data/hd/global/ui/automap/units"


def draw(work, adapter, shader, age=0, **kw):
    env = {
        k: v
        for k, v in os.environ.items()
        if k
        not in (
            "NAV_HUD",
            "NAV_UNITS",
            "MAP_ICON",
            "NAV_OFFSET_X",
            "NAV_OFFSET_Y",
            "NAV_HD_PITCH",
        )
    }
    env["NAV_SINGLE_DRAW"] = "1"
    env.update({k: str(v) for k, v in kw.items()})
    subprocess.run(
        [out / "render_hud.exe", str(adapter), work / "sample.bin", str(age), shader],
        cwd=work,
        env=env,
        check=True,
        stdout=subprocess.DEVNULL,
    )
    return np.fromfile(str(shader) + ".rgba", np.uint8).reshape(1080, 1920, 4)


def changed(image):
    return (image[:, :, :3] != 20).any(2)


def check_titles(code):
    # Check the linked shader, including any immediate constants before the atlas.
    _, declarations, ops = grid_link.parts(code)
    data = next(op[2:] for op in declarations if grid_link.opcode(op) == 53)
    rows = data[-3723 * 4 :]
    starts = (16, 20, 22, 24, 28, 31, 35, 39, 41, 44, 46, 52, 56, 59, 63, 65,
              69, 73, 77, 80, 83, 86)
    for title, (first, end) in enumerate(zip(starts, starts[1:]), 1):
        lane = (408 + title) * 4 + 2
        assert rows[lane : lane + 2] == [first, end - first], title
    # The old prefix calculation could use a packed actor as a bitfield width.
    assert not any(3678752 in op and 479442 in op for op in ops)


def check_motion(work, adapter, ui, units, side):
    # Hold target positions fixed. Reproduce the recorded two-pixel change
    # in the native player quad, then verify intentional panning still works.
    x, y = ((962, 533), (322, 224), (1602, 215))[side]
    sx, sy = ((960, 540), (320, 180), (1600, 180))[side]
    sample = work / "sample.bin"
    saved = sample.read_bytes()
    words = np.frombuffer(saved, dtype="<u4").copy()
    words[0:2] = 0
    words[9:37] = 0

    def render(dx, dy):
        layer = draw(
            work,
            adapter,
            ui,
            NAV_HUD=units,
            NAV_UNITS=side,
            NAV_HD_PITCH=1,
            NAV_OFFSET_X=x - sx + dx,
            NAV_OFFSET_Y=y - sy + dy,
        )
        # Exclude only the stock player glyph. Its native draw is expected to move.
        layer[y + dy - 20 : y + dy + 20, x + dx - 26 : x + dx + 26] = 20
        return layer[:, :, :3]

    try:
        sample.write_bytes(words.tobytes())
        first = render(-1, -1)
        second = render(1, 1)
        for frame in (first, second):
            frame[y - 22 : y + 22, x - 28 : x + 28] = 20
        assert changed(first).sum() > 4500
        diff = np.max(np.abs(first.astype(int) - second.astype(int)), axis=2)
        assert diff.max() <= 1, (adapter, side, diff.max(), (diff > 1).sum())
        pan = render(0, 24)
        assert np.sum(changed(pan) != changed(first)) > 1000
        print(
            "motion",
            adapter,
            side,
            units.name,
            "pixels",
            changed(first).sum(),
            "max RGB delta",
            diff.max(),
            flush=True,
        )
    finally:
        sample.write_bytes(saved)


def check_map(work, adapter, ui, base, tail):
    units = base / (UNITS + tail + ".sprite")
    halfs = (452, 226, 226)
    for side, (x, y) in enumerate(((960, 540), (320, 180), (1600, 180))):
        layer = draw(work, adapter, ui, NAV_HUD=units, NAV_UNITS=side)
        check_motion(work, adapter, ui, units, side)
        half = halfs[side]
        mask = changed(layer)
        assert mask.sum() > 5000 and not mask[:16].any()
        rows, cols = np.where(mask)
        assert min(cols) > x - half and max(cols) < x + half - 1
        if side:
            assert max(rows) < 360 and not mask[380:850, 500:1420].any()
    # Even with an old HUD sprite present, no navigation or packet is emitted.
    unused = (
        out
        / "load/mods/NavWatchFullLoad/NavWatchFullLoad.mpq"
        / (HUD + tail + ".sprite")
    )
    # An unrelated texture must pass through exactly as in the stock shader.
    native = work / "native.cso"
    if not native.exists():
        with zipfile.ZipFile(navwatch.ASSETS / "render.zip") as z:
            original = work / "ui.bin"
            original.write_bytes(z.read("ui.bin"))
            native.write_bytes(check.Package(original)[1].code)
    expected = draw(work, adapter, native, NAV_HUD=unused)
    assert np.array_equal(draw(work, adapter, ui, NAV_HUD=unused), expected)


def main():
    check.EXE = out / "nav_replay.exe"
    script = (out / "draw.cmd").read_text(encoding="mbcs")
    (out / "draw_hud.cmd").write_text(
        script.replace("render.exe", "render_hud.exe"), encoding="mbcs"
    )
    subprocess.run(["cmd", "/d", "/c", "draw_hud.cmd"], cwd=out, check=True)
    packs = json.loads((OUT / "manifest.json").read_text())["packages"]
    assert len(packs) == 12
    for adapter in (0, 1):
        rows = struct.iter_unpack(
            "<1185Id", (out / f"cached-{adapter}-200.bin").read_bytes()
        )
        best = max(
            (r for r in rows if r[919] not in (1, 40, 75, 103, 109)),
            key=lambda r: ((r[905] >> 8) & 255).bit_count(),
        )
        jobs = []
        for entry in packs:
            mode = entry["mode"]
            with (
                tempfile.TemporaryDirectory(dir=out) as tmp,
                zipfile.ZipFile(OUT / entry["file"]) as z,
            ):
                work = Path(tmp)
                (work / "sample.bin").write_bytes(struct.pack("<1185I", *best[:-1]))
                base = work / PREFIX
                assert not any(
                    name.endswith("ps_compose_p.bin") for name in z.namelist()
                )
                if mode == "Map":
                    assert not any(
                        "navwatch_full" in name or name.endswith("hudpanelhd.json")
                        for name in z.namelist()
                    )
                for name in z.namelist():
                    if name.startswith(
                        tuple(PREFIX + k for k in (HUD, UNITS, navwatch.UI))
                    ):
                        z.extract(name, work)
                ui = work / "ui.cso"
                ps = check.Package(base / navwatch.UI)[1]
                masks = list(struct.unpack("<5Q", ps.binding))
                masks[1] |= 1 << 48
                jobs.append(
                    (
                        check.Package(out / "hud/vs_ui_v.bin")[0],
                        check.Shader(struct.pack("<5Q", *masks), ps.code),
                    )
                )
                check_titles(ps.code)
                ui.write_bytes(ps.code)
                if mode == "Map":
                    assert not any(
                        0x5AC639E5 in op for op in grid_link.parts(ps.code)[2]
                    )
                    for tail in ("", ".lowend"):
                        check_map(work, adapter, ui, base, tail)
                    print(adapter, entry["file"], "OK", flush=True)
                    continue
                for tail in ("", ".lowend"):
                    sprite = base / (HUD + tail + ".sprite")
                    current = draw(work, adapter, ui, NAV_HUD=sprite)
                    assert not changed(draw(work, adapter, ui, 2, NAV_HUD=sprite)).any()
                    y, x = np.where(changed(current))
                    assert len(y) > 12000
                    if mode == "Head":
                        assert max(y) < 540
                    if mode == "Feet":
                        assert min(y) > 500
                    if not tail:
                        ref = current
                    else:
                        assert np.array_equal(ref, current)
                print(adapter, entry["file"], "OK", flush=True)
        assert all(r["hr"] == "0x00000000" for r in check.run(adapter, jobs, 1))
        print(adapter, len(jobs), "pipelines OK", flush=True)


if __name__ == "__main__":
    main()
