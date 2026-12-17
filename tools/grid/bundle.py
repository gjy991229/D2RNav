"""Create the standalone builder's deduplicated archive from verified loose outputs."""

import json
import shutil
import zipfile
from hashlib import sha256

from .build import hd, out, sdk
from .graphics import L, compile_ui, release
from .hud import hud


def bundle():
    target = out / "load/builder"
    target.mkdir(exist_ok=True)
    variants = {}
    for diag in (False, True):
        for text in (False, True):
            hud(diag, text)
            variants[f"full{int(diag)}{int(text)}"] = (
                release / "full.bin"
            ).read_bytes()
    for follow, side in [(True, 0), (False, 1), (False, 2), (False, 0)]:
        compile_ui("Map", follow=follow, side=side)
        variants[
            "map" + ("follow" if follow else ("center", "left", "right")[side])
        ] = (out / "Map" / L.COMPOSE).read_bytes()
    for mode, default in [("Head", 347), ("Feet", 597)]:
        for dy in (-120, -60, -30, 30, 60, 120, 0):
            compile_ui(mode, panel_y=(default + dy) / 1000)
            variants[mode + str(dy)] = (out / mode / L.COMPOSE).read_bytes()
    manifest = json.loads((out / "load/manifest.json").read_text())
    with zipfile.ZipFile(
        target / "navwatch.zip", "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6
    ) as z:
        seen = set()

        def store(raw):
            h = sha256(raw).hexdigest()
            if h not in seen:
                z.writestr(h, raw)
                seen.add(h)
            return h

        for name, item in manifest["packages"].items():
            base = out / "load/mods" / name / (name + ".mpq")
            files = {}
            digest = sha256()
            for key in sorted(
                p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file()
            ):
                files[key] = store((base / key).read_bytes())
                digest.update(key.encode() + b"\0" + bytes.fromhex(files[key]))
            assert digest.hexdigest() == item["sha256"]
            item["entries"] = files
            mode = name[8:-4]
            k = {
                "Full": "full11",
                "Map": "mapcenter",
                "Head": "Head0",
                "Feet": "Feet0",
            }[mode]
            assert (
                store(variants[k])
                == files[
                    "data/hd/shaders/"
                    + ("ps_ui_p.bin" if mode == "Full" else L.COMPOSE)
                ]
            )
        manifest["variants"] = {k: store(raw) for k, raw in variants.items()}
        z.writestr("catalog.json", json.dumps(manifest))
        z.write(out / "settings.ll", "settings.ll")
    for src in [hd / "shader_tool.exe", sdk / "dxcompiler.dll", sdk / "dxil.dll"]:
        shutil.copy2(src, target / src.name)
    print("Bundle", target, len(seen), len(variants))


if __name__ == "__main__":
    bundle()
