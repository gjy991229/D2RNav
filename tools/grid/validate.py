"""Validate all linked navigation pixel permutations and the modified billboard pairs."""

import re
import struct

from scripts.wayfinder.compat.pso import check

from .build import hd, out
from .package import L, hide
from .prepare import release


def pipelines():
    check.EXE = out / "nav_replay.exe"
    jobs = []
    for mode in ("Full", "Map", "Head", "Feet"):
        package = check.Package(out / mode / L.COMPOSE)
        vs = check.Package(hd / "vs_compose_v.bin")[0]
        for i in range(package.count):
            s = package[i]
            ranges = list(struct.unpack("<5Q", s.binding))
            # T48 is supplied by the engine global table, outside the local material masks.
            ranges[1] |= 1 << 48
            jobs.append((vs, check.Shader(struct.pack("<5Q", *ranges), s.code)))
    from .package import payload

    key = "vs_popcorn_uber_billboard_v.bin"
    raw = payload(release / "MonsterWatchMap.zip")["data/hd/shaders/" + key]
    modified, n = L.repack(raw, hide)
    assert n == 32
    (out / key).write_bytes(modified)
    vs = check.Package(out / key)
    ps = check.Package(hd / L.BILL)
    pairs = [
        tuple(map(int, line.split()[:2]))
        for line in (hd / "pipeline/graphics.txt").read_text().splitlines()
        if re.match(r"^\d+ \d+ ", line)
    ]
    selected = set()
    for p, v in pairs:
        if v not in selected and L.part(raw, v) != vs[v].code:
            jobs.append((vs[v], ps[p]))
            selected.add(v)
    print("compose", 24, "billboard", len(selected), flush=True)
    for adapter in (0, 1):
        result = check.run(adapter, jobs, 1)
        errors = [(i, r) for i, r in enumerate(result) if r["hr"] != "0x00000000"]
        print(adapter, len(result), errors[:4], flush=True)
        assert not errors


def hud_check():
    import os

    import numpy as np

    from .build import sp
    from .hud import original

    check.EXE = out / "nav_replay.exe"
    base = out / "load/mods/NavWatchFullLoad/NavWatchFullLoad.mpq/data"
    vs = out / "hud/vs_ui_v.bin"
    vs.write_bytes(original("hd/shaders/vs_ui_v.bin"))
    pixel = check.Package(base / "hd/shaders/ps_ui_p.bin")[1]
    masks = list(struct.unpack("<5Q", pixel.binding))
    masks[1] |= 1 << 48
    pair = check.Package(vs)[0], check.Shader(struct.pack("<5Q", *masks), pixel.code)
    assert pixel.code == (out / "hud/full_ui.cso").read_bytes()
    for adapter in (0, 1):
        assert check.run(adapter, [pair], 1)[0]["hr"] == "0x00000000"
        rows = struct.iter_unpack(
            "<1185Id", (out / f"cached-{adapter}-200.bin").read_bytes()
        )
        best = max(
            (r for r in rows if r[919] not in [1, 40, 75, 103, 109]),
            key=lambda r: ((r[905] >> 8) & 255).bit_count(),
        )
        (out / "sample.bin").write_bytes(struct.pack("<1185I", *best[:-1]))
        for tail in ("", ".lowend"):
            sprite = base / f"hd/global/ui/panel/hud_02/navwatch_full{tail}.sprite"
            env = dict(os.environ, NAV_HUD=str(sprite))
            for age in (2, 0):
                sp.run(
                    [
                        out / "render.exe",
                        str(adapter),
                        "sample.bin",
                        str(age),
                        "hud/full_ui.cso",
                    ],
                    env=env,
                    cwd=out,
                    check=True,
                )
                image = np.fromfile(out / "hud/full_ui.cso.rgba", np.uint8).reshape(
                    1080, 1920, 4
                )
                count = (image[:, :, :3] != 20).any(2).sum()
                assert count == 0 if age == 2 else count > 24000
                if age == 0:
                    if not tail:
                        ref = image
                    else:
                        assert np.array_equal(image, ref)
    print("HUD PSO and normal/lowend sprite replay OK")


if __name__ == "__main__":
    pipelines()
    hud_check()
