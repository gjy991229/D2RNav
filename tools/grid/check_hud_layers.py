"""Check generated HD launchers, native stacking and all linked UI permutations.

Pass archived Grid-only D2RNav.mpq directories of a Full and a Map export. The test
uses the original local CASC layouts, cached grid frames and the HUD replay exe.
It does not simulate the engine's panel lifetime or input handling.
"""

import json
import re
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

import numpy as np

from scripts.wayfinder.compat.pso import check
from tools.display import grid_link, navwatch
from .build import out
from .check_hud import HUD, UNITS, changed, draw
from .hud import original


def document(data):
    text = re.sub(r"//[^\r\n]*", "", data.decode("utf-8-sig"))
    return json.loads(re.sub(r",\s*([}\]])", r"\1", text))


def stock(name):
    return document(original(f"global/ui/layouts/{name}hd.json"))


def check_layouts(root):
    ui = root / "data/global/ui/layouts"
    if not (root / (HUD + ".sprite")).exists():
        assert not ui.exists(), "Map must share the native Units draw"
        return
    overlay = document((ui / "d2rnavoverlayhd.json").read_bytes())
    priority = overlay["fields"]["priority"]
    assert stock("automap")["fields"]["priority"] < priority
    for name in ("hudwarnings", "controller/controlleroverlay", "pauselayout",
                 "waypointspaneloriginal", "playerinventoryoriginallayout"):
        assert priority < stock(name)["fields"].get("priority", 0), name
    for name in ("hudpanel", "controller/hudpanel"):
        panel = document((ui / (name + "hd.json")).read_bytes())
        action = panel["children"].pop()
        assert panel == stock(name), name
        assert action["type"] == "TimerWidget"
        assert action["fields"] == {
            "message": "PanelManager:OpenPanel:" + overlay["name"],
            "time": -1,
        }
    assert overlay["name"].lower() == "d2rnavoverlay"
    assert overlay["fields"]["anchor"] == {"x": 0.5, "y": 0.5}
    image, = overlay["children"]
    assert image["type"] == "ImageWidget" and not image.get("children")
    assert "data/hd/global/ui/" + image["fields"]["filename"].lower() == HUD
    for div, tail in ((1, ""), (2, ".lowend")):
        with (root / (HUD + tail + ".sprite")).open("rb") as f:
            width, height = struct.unpack_from("<II", f.read(16), 8)
        rect = image["fields"]["rect"]
        assert (width * div, height * div) == (-2 * rect["x"], -2 * rect["y"])


def check_shaders(root, work):
    modified = check.Package(root / navwatch.UI)
    source = check.Package(work / "ui.bin")
    assert modified.count == source.count
    jobs = []
    for index in range(source.count):
        shader = modified[index]
        if index not in grid_link.SPRITE_VARIANTS:
            assert source[index] == shader
            continue
        native = grid_link.parts(source[index].code)[2]
        assert grid_link.parts(shader.code)[2][-len(native):] == native
        (work / f"{index}.cso").write_bytes(shader.code)
        masks = list(struct.unpack("<5Q", shader.binding))
        masks[1] |= 1 << 48  # Engine global grid, outside the UI material.
        jobs.append((check.Package(out / "hud/vs_ui_v.bin")[0],
                     check.Shader(struct.pack("<5Q", *masks), shader.code)))
    for adapter in (0, 1):
        result = check.run(adapter, jobs, 1)
        assert all(r["hr"] == "0x00000000" for r in result), result
        samples = struct.iter_unpack("<1185Id", (out / f"cached-{adapter}-200.bin").read_bytes())
        row = max((r for r in samples if r[919] not in (1, 40, 75, 103, 109)),
                  key=lambda r: ((r[905] >> 8) & 255).bit_count())
        (work / "sample.bin").write_bytes(struct.pack("<1185I", *row[:-1]))
        for atlas, option in ((HUD, {}), (UNITS, {"NAV_UNITS": 0})):
            sprite = root / (atlas + ".sprite")
            if not sprite.exists():
                continue
            baseline = None
            for index in grid_link.SPRITE_VARIANTS:
                pixels = draw(work, adapter, work / f"{index}.cso", NAV_HUD=sprite, **option)
                # Native recolouring of the central player glyph is intentional.
                if atlas == UNITS:
                    pixels[526:554, 939:981, :] = 20
                if baseline is None:
                    baseline = pixels
                    assert changed(pixels).sum() > 100
                else:
                    assert np.array_equal(pixels, baseline), (adapter, atlas, index)
            print(root.parent.parent.name, adapter, atlas, int(changed(baseline).sum()), flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit("Pass one or more exported D2RNav.mpq directories")
    check.EXE = out / "nav_replay.exe"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        work = Path(tmp)
        with zipfile.ZipFile(navwatch.ASSETS / "render.zip") as archive:
            archive.extract("ui.bin", work)
        for path in sys.argv[1:]:
            root = Path(path).resolve()
            check_layouts(root)
            if not (root / "data/hd/shaders/ps_global_attenuation_p.bin").exists():
                check_shaders(root, work)
            else:
                print("BIN layout only. The Grid fixture has no T44 input.")
    print("HUD checks passed")
