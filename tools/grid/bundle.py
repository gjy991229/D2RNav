"""Build the shared BIN renderer for all packages and the portable editor."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
from tempfile import NamedTemporaryFile, TemporaryDirectory
import zipfile

from scripts.wayfinder.core import build as core
from scripts.wayfinder.core.captions import labels
from scripts.wayfinder.mod_metadata import BUILD_FILE
from tools.bin_full import attenuation, build, resources
from tools.bin_full.ui import build as ui
from tools.bin_full.ui import units
from tools.grid import render_inputs

ROOT = build.ROOT
TARGET = ROOT / "artifacts/grid/studio"
DEFAULT_NATIVE = ROOT / "artifacts/vfx-stock-95039/native"
HUD = {
    "data/global/ui/layouts/hudpanelhd.json": "hud.json",
    "data/global/ui/layouts/controller/hudpanelhd.json": "hud-controller.json",
    "data/global/ui/layouts/d2rnavoverlayhd.json": "hud-overlay.json",
}


def render_assets(z, native, work, sdk):
    from tools.pixel import release as pixel
    stock = (native / "ps_ui_p.bin").read_bytes()
    if sha256(stock).hexdigest() != ui.STOCK_SHA:
        raise ValueError("Expected stock 95039 UI")
    z.writestr("ui.bin", stock)
    for lang in ("zhCN", "enUS", "koKR"):
        locale = ROOT / "tools/display/locales" / (lang + ".json")
        table = labels(None if lang == "zhCN" else locale)
        z.writestr(lang + ".json", json.dumps(table, ensure_ascii=False))

    with zipfile.ZipFile(resources.COMMON) as common:
        keep = {k for k in common.namelist() if not k.startswith(resources.SHADERS) and k != BUILD_FILE}
    for key, raw in resources.data(build.BASE):
        if key == BUILD_FILE:
            continue  # The exporter writes the shared metadata once.
        if key in HUD:
            z.writestr(HUD[key], raw)
        elif "navwatch_full" in key:
            if key.endswith("_full.sprite"):
                z.writestr("sprite.header", raw[:40])
        elif key in units.FILES:
            continue  # The legacy BIN atlases are expanded for monster history.
        else:
            z.writestr("mod/" + key, raw)
    for key, raw in pixel.stock_units().items():
        z.writestr("map/" + key, raw)
    for key, raw in resources.position_data().items():
        if "mod/" + key not in z.NameToInfo:
            raise ValueError(f"Missing full resource for {key}")
        z.writestr("position/" + key, raw)
    keep.update(resources.SHADERS + name for name in build.SHADERS)
    z.writestr("nav_files.json", json.dumps(sorted(keep)))
    ga = native / attenuation.NAME
    for key, raw in pixel.common_files().items():
        if key not in ("modinfo.json", BUILD_FILE) and z.read("mod/"+key) != raw:
            raise ValueError("Pixel1024 input mismatch: " + key)
    pixel.compile_shared(native, work, sdk)
    for name in pixel.SHARED:
        z.write(work / name, "mod/" + resources.SHADERS + name)
    z.writestr("ga_navigation.bin", attenuation.build(ga, navigation_only=True, source=pixel.HERE / "attenuation.hlsl"))
    for file in pixel.UI.glob("*.hlsl*"):
        z.write(file, "pixel/ui/" + file.name)
    for lang in pixel.LANGUAGES:
        for file in (pixel.ASSETS / lang).iterdir():
            if file.is_file():
                z.write(file, "pixel/" + lang + "/" + file.name)


def bundle(native=DEFAULT_NATIVE, assembler=TARGET / "shader_tool.exe", sdk=core.SDK):
    from tools.bin_full.compute import studio

    if not __debug__:
        raise ValueError("Build without -O to keep shader checks enabled")
    native, assembler, sdk = (p.resolve() for p in (native, assembler, sdk))
    if sha256(assembler.read_bytes()).hexdigest() != core.FROZEN["shader_tool.exe"]:
        raise ValueError("Unexpected shader assembler")
    TARGET.mkdir(exist_ok=True, parents=True)
    inputs = render_inputs.fingerprint()
    with TemporaryDirectory(dir=TARGET) as tmp:
        work = Path(tmp)
        archive = work / "render.zip"
        with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as z:
            render_assets(z, native, work, sdk)
            for key, raw in studio.bundle(z, native, assembler, work, sdk).items():
                z.writestr("mod/" + key, raw)
            z.comment = render_inputs.stamp(z, inputs)
        with zipfile.ZipFile(archive) as z:
            render_inputs.verify(z)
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
