"""Measure the linked Compose on the same seven-target D3D12 replay output."""

import json
import os
import struct

import numpy as np

from .build import hd, here, out, sp
from .graphics import L


def check_edge(frames, ratio, bottom=240):
    """Validate every active full-screen layout entry on the 1920x1080 path."""
    total = outside = between = 0
    for row in frames:
        mask = 0
        for word in row[939:955]:
            for shift in range(0, 32, 8):
                mask |= (word >> shift) & 255
        for i in range(8):
            if not (mask >> i) & 1:
                continue
            pos = 964 + 7 * i
            x, y, _, label_y, dx, dy = struct.unpack(
                "<6f", struct.pack("<6I", *row[pos + 1 : pos + 7])
            )
            distance = max(abs(dx) / 960, abs(dy) / 540)
            pin = bool(row[pos] & 1024)
            total += 1
            between += ratio < distance < 1
            outside += distance >= 1
            assert pin == (distance < 1)
            assert label_y + 15 <= 540 - bottom + 0.01
            if pin:
                assert (dx, dy) == (x, y)
            else:
                assert y <= 540 - bottom + 0.01
                assert abs(x) <= 960 * ratio + 0.01 and abs(y) <= 540 * ratio + 0.01
    assert outside and total > outside
    return {"total": total, "outside": outside, "beyondInset": between}


def benchmark(follow_map=False, ratio=0.8, bottom=240):
    script = (out / "build.cmd").read_text(encoding="mbcs")
    script = (
        script.replace('"%NAV_SOURCE%"', '"' + str(here / "render.cpp") + '"')
        .replace("nav_replay.exe", "render.exe")
        .replace("d3d12.lib", "d3d11.lib d3dcompiler.lib")
    )
    (out / "draw.cmd").write_text(script, encoding="mbcs")
    sp.run(["cmd", "/d", "/c", "draw.cmd"], cwd=out, check=True)
    (out / "native.cso").write_bytes(L.part((hd / L.COMPOSE).read_bytes(), 1))
    results = {}
    modes = ["Full", "Map", "Head", "Feet"]
    for card in range(2):
        frames = list(
            struct.iter_unpack("<1185Id", (out / f"cached-{card}-200.bin").read_bytes())
        )
        sample = max(
            (f for f in frames if f[919] not in [1, 40, 75, 103, 109]),
            key=lambda f: ((f[905] >> 8) & 255).bit_count(),
        )
        assert ((sample[905] >> 8) & 255).bit_count() == 7
        (out / "sample.bin").write_bytes(struct.pack("<1185I", *sample[:-1]))

        def draw(names, age=0, icon=None, card=card):
            env = os.environ.copy()
            if icon is not None:
                env["MAP_ICON"] = str(icon)
            rows = sp.check_output(
                [out / "render.exe", str(card), "sample.bin", str(age), *names],
                cwd=out,
                env=env,
            ).decode()
            print(rows, flush=True)
            return {
                n: float(ms)
                for _, n, c, ms in (line.split() for line in rows.splitlines())
            }

        def pixels(name):
            return np.fromfile(out / (name + ".rgba"), np.uint8).reshape(1080, 1920, 4)

        shaders = [m + "/linked.cso" for m in modes]
        draw(shaders, 2)
        for s in shaders:
            assert np.all(pixels(s)[:, :, :3] == 20)
        for icon in range(3):
            draw(["native.cso", "Map/base.cso", "Map/linked.cso"], 0, icon)
            delta = abs(pixels("Map/base.cso").astype(int) - pixels("Map/linked.cso"))
            print("icon", icon, "pixel difference", delta.any(2).sum(), flush=True)
            assert (delta > 1).any(2).sum() < 100
            y, x = np.where((pixels("native.cso") != pixels("Map/linked.cso")).any(2))
            assert len(x) > 1000 and abs(x.mean() - [960, 320, 1600][icon]) < 260, (
                icon,
                len(x),
                x.mean(),
            )
            assert abs(y.mean() - [540, 180, 180][icon]) < 240
        times = draw(["native.cso", "Full/base.cso", "Map/base.cso", *shaders])
        result = {"ms": times, "edge": check_edge(frames, ratio, bottom)}
        for m in modes:
            image = pixels(m + "/linked.cso")
            count = np.count_nonzero((image != pixels("native.cso")).any(2))
            if m == "Map" and follow_map:
                assert count == 0
            else:
                assert count > 1000
            if m in ["Full", "Map"]:
                delta = abs(image.astype(int) - pixels(m + "/base.cso"))
                result[m] = {
                    "pixels": int(delta.any(2).sum()),
                    "overOne": int((delta > 1).any(2).sum()),
                    "maximum": int(delta.max()),
                }
        results[card] = result
    (out / "measure.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    benchmark()
