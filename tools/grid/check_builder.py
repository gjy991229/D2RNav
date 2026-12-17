"""CLI acceptance test. Compare all generated files to the local loose build."""

import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

from .build import link, out, root
from .graphics import L


def digest(folder):
    h = hashlib.sha256()
    for key in sorted(
        p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
    ):
        h.update(
            key.encode() + b"\0" + hashlib.sha256((folder / key).read_bytes()).digest()
        )
    return h.hexdigest()


def verify():
    load = out / "load"
    results = {}
    exe = root / "developer/D2RNavBuilder.exe"
    for mode in ["Full", "Map", "Head", "Feet", "Custom"]:
        custom = mode == "Custom"
        s = (
            {"mode": mode}
            if not custom
            else {
                "mode": "Full",
                "rangeX": 91,
                "rangeY": 73,
                "bottom": 285,
                "diagnostics": False,
                "labels": False,
            }
        )
        with tempfile.TemporaryDirectory(dir=load, prefix="验证-") as tmp:
            directory = Path(tmp)
            profile = directory / "profile.json"
            profile.write_text(json.dumps(s))
            subprocess.run(
                [exe, "--navwatch", profile, directory], check=True, timeout=120
            )
            name = "NavWatch" + s["mode"] + "Load"
            dest = directory / name / (name + ".mpq")
            actual = digest(dest)
            if custom:
                link(0.91, 285, 73)
                try:
                    assert (
                        L.part(
                            (dest / "data/hd/shaders/cs_light_grid_c.bin").read_bytes(),
                            0,
                        )
                        == (out / "grid.dxil").read_bytes()
                    )
                    from .graphics import release
                    from .hud import hud

                    hud(False, False)
                    assert (dest / "data/hd/shaders/ps_ui_p.bin").read_bytes() == (
                        release / "full.bin"
                    ).read_bytes()
                    base = load / "mods" / name / (name + ".mpq")
                    delta = [
                        f.relative_to(base).as_posix()
                        for f in base.rglob("*")
                        if f.is_file()
                        and f.read_bytes() != (dest / f.relative_to(base)).read_bytes()
                    ]
                    assert sorted(delta) == [
                        "data/hd/shaders/cs_light_grid_c.bin",
                        "data/hd/shaders/ps_ui_p.bin",
                    ]
                finally:
                    link()
                    hud()
            else:
                assert actual == digest(load / "mods" / name / (name + ".mpq"))
            results[mode] = {"profile": s, "sha256": actual, "matches": True}
            print(mode, actual, flush=True)
    (load / "builder-validation.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    verify()
