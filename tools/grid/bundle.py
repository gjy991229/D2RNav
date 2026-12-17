"""Prepare the unified portable editor from the last validated integrated build."""

import json
import re
import shutil
import zipfile

from .build import hd, here, out, sdk
from .graphics import DISPLAY, RENDER, WF, L, labels, release


def expand(source, folders):
    def include(match):
        name = match[1]
        if name in ("widths.hlsli", "atlas.hlsli"):
            return "@@" + name.split(".")[0] + "@@"
        for directory in folders:
            path = directory / name
            if path.exists():
                return expand(path.read_text(encoding="utf8"), folders)
        raise FileNotFoundError(name)

    return re.sub(r'^[ \t]*#include "([^"]+)"', include, source, flags=re.MULTILINE)


def bundle():
    target = out / "studio"
    target.mkdir(exist_ok=True)
    base = out / "load/mods/NavWatchFullLoad/NavWatchFullLoad.mpq"
    stub = release / "stub"
    with zipfile.ZipFile(
        target / "render.zip", "w", compression=zipfile.ZIP_DEFLATED
    ) as z:
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            key = path.relative_to(base).as_posix()
            if "navwatch_full" in key:
                if key.endswith("full.sprite"):
                    z.writestr("sprite.header", path.read_bytes()[:40])
            elif key.endswith("hudpanelhd.json"):
                z.write(path, "hud.json")
            elif not key.endswith(("ps_ui_p.bin", "modinfo.json")):
                z.write(path, "mod/" + key)
        z.write(release / "ui_original.bin", "ui.bin")
        z.write(hd / L.COMPOSE, "compose.bin")
        z.write(out / "settings.ll", "settings.ll")
        z.write(DISPLAY / "adaptive.hlsli", "sampler.hlsli")
        z.write(release / "prism_rows.hlsli", "rows.txt")
        for lang in ("zhCN", "enUS", "koKR"):
            names = labels(
                None if lang == "zhCN" else DISPLAY / "locales" / (lang + ".json")
            )
            z.writestr(lang + ".json", json.dumps(names, ensure_ascii=False))
        full = (stub / "full_ui.hlsl").read_text()
        assert "if(abs(px.x)<3" in full and "if(layer.a==0." in full
        full = re.sub(
            r"#define ADAPTIVE_TEXT.*?#define FONT_OFFSET \d+u",
            "@@runs@@",
            full,
            flags=re.DOTALL,
        )
        full = re.sub(
            r"static const uint4 captionSizes.*?float reserveHeight[^\n]+",
            "@@widths@@",
            full,
            flags=re.DOTALL,
        )
        z.writestr("full.hlsl", expand(full, [stub]))
        z.writestr("monsters.hlsl", expand((stub / "map_ui.hlsl").read_text(), [stub]))
        for mode in ("Head", "Map"):
            z.writestr(
                mode + ".hlsl",
                expand(
                    (here / "compose.hlsl").read_text(),
                    [
                        out / mode,
                        WF,
                        WF / "core",
                        RENDER,
                        RENDER / "edge",
                        DISPLAY,
                        WF / "hd",
                    ],
                ),
            )
    for src in [hd / "shader_tool.exe", sdk / "dxcompiler.dll", sdk / "dxil.dll"]:
        shutil.copy2(src, target / src.name)
    print(target)


if __name__ == "__main__":
    bundle()
