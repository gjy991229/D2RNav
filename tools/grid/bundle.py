"""Build the shared BIN renderer for all packages and the portable editor."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile, TemporaryDirectory
import zipfile

from scripts.wayfinder.core import build as core
from scripts.wayfinder.core.captions import labels
from tools.bin_full import attenuation, build, resources
from tools.bin_full.ui import build as ui

ROOT = build.ROOT
WF = ROOT / "scripts/wayfinder"
TARGET = ROOT / "artifacts/grid/studio"
DEFAULT_NATIVE = ROOT / "artifacts/vfx-stock-95039/native"
HUD = {
    "data/global/ui/layouts/hudpanelhd.json": "hud.json",
    "data/global/ui/layouts/controller/hudpanelhd.json": "hud-controller.json",
    "data/global/ui/layouts/d2rnavoverlayhd.json": "hud-overlay.json",
}


def panel_template():
    """Use the same panel layout as Wayfinder, sourcing the words from N."""
    render = WF / "render"
    compose = Path(__file__).with_name("compose.hlsl").read_text("utf8")
    start = compose.index('#include "contract.hlsli"')
    source = compose[start:compose.index('#else\n#include "edge.hlsli"')]

    def include(m):
        name = m[1]
        if name == "atlas.hlsli":
            return "@@atlas@@"
        path = (WF / "core" if name == "contract.hlsli" else render) / name
        return expand(path.read_text("utf8"))

    def expand(text):
        return re.sub(r'^[ \t]*#include "([^"]+)"', include, text, flags=re.M)

    source = expand(source)
    source = re.sub(r"bins\[0\].words\[([^\]]+)\]", r"wordAt(\1)", source)
    return source[source.index("static const uint WF_CAPACITY"):]


def render_assets(z, native):
    stock = (native / "ps_ui_p.bin").read_bytes()
    if sha256(stock).hexdigest() != ui.STOCK_SHA:
        raise ValueError("Expected stock 95039 UI")
    z.writestr("ui.bin", stock)
    z.writestr("Head.hlsl", panel_template())
    ui.artwork()  # Check glyphs before embedding the unmodified descriptors.
    z.write(resources.ASSETS / "glyphs.bin", "glyphs.bin")
    for filename in ("full.hlsl", "navigation.hlsli", "markers.hlsli", "transport.hlsli"):
        z.write(ui.HERE / filename, "ui/" + filename)
    for lang in ("zhCN", "enUS", "koKR"):
        locale = ROOT / "tools/display/locales" / (lang + ".json")
        table = labels(None if lang == "zhCN" else locale)
        z.writestr(lang + ".json", json.dumps(table, ensure_ascii=False))

    with zipfile.ZipFile(WF / "assets/common.zip") as common:
        keep = {k for k in common.namelist() if not k.startswith(resources.SHADERS)}
    for key, raw in resources.data(build.BASE):
        if key in HUD:
            z.writestr(HUD[key], raw)
        elif "navwatch_full" in key:
            if key.endswith("_full.sprite"):
                z.writestr("sprite.header", raw[:40])
        else:
            z.writestr("mod/" + key, raw)
    keep.update(resources.SHADERS + name for name in build.SHADERS)
    z.writestr("nav_files.json", json.dumps(sorted(keep)))
    ga = native / attenuation.NAME
    z.writestr("mod/" + resources.SHADERS + ga.name, attenuation.build(ga))
    z.writestr("ga_navigation.bin", attenuation.build(ga, navigation_only=True))


def bundle(native=DEFAULT_NATIVE, assembler=TARGET / "shader_tool.exe", sdk=core.SDK):
    from tools.bin_full.compute import studio

    if not __debug__:
        raise ValueError("Build without -O to keep shader checks enabled")
    native, assembler, sdk = (p.resolve() for p in (native, assembler, sdk))
    if sha256(assembler.read_bytes()).hexdigest() != core.FROZEN["shader_tool.exe"]:
        raise ValueError("Unexpected shader assembler")
    TARGET.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=TARGET) as tmp:
        work = Path(tmp)
        archive = work / "render.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
            render_assets(z, native)
            for key, raw in studio.bundle(z, native, assembler, work, sdk).items():
                z.writestr("mod/" + key, raw)
        with zipfile.ZipFile(archive) as z:
            if z.testzip() or len(z.namelist()) != len(set(z.namelist())):
                raise ValueError("Invalid renderer archive")
        for src in (assembler, sdk / "dxcompiler.dll", sdk / "dxil.dll"):
            if src != TARGET / src.name:
                shutil.copy2(src, TARGET / src.name)
        # A temporary directory may have an owner-only ACL on Windows.
        # Create the file beside the destination to inherit the studio ACL.
        with NamedTemporaryFile(dir=TARGET, suffix=".zip", delete=False) as stream:
            staged = Path(stream.name)
        try:
            shutil.copyfile(archive, staged)
            staged.replace(TARGET / archive.name)
        finally:
            staged.unlink(missing_ok=True)
    print(TARGET)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, default=DEFAULT_NATIVE)
    parser.add_argument("--assembler", type=Path, default=TARGET / "shader_tool.exe")
    parser.add_argument("--sdk", type=Path, default=core.SDK)
    bundle(**vars(parser.parse_args()))
