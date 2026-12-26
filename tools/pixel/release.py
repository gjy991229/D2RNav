"""Build four stock-icon modes locally, with no dependency on the editor or its output."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import struct
import subprocess
from tempfile import NamedTemporaryFile, TemporaryDirectory
import zipfile

from scripts.wayfinder.core import build as core
from tools.bin_full import attenuation
from tools.bin_full.ui.build import STOCK_SHA
from tools.display import d3dcompile, grid_link
from tools.pixel.compute import build as compute
from tools.bin_full.compute.lighting import checked
from tools.pixel.link import compile_package
from tools.pixel.profiles import ASSETS, HERE, LANGUAGES, MODES, UI, read, source

ROOT = HERE.parents[1]
VERSION = read(ROOT / "VERSION").strip()
DEFAULT_OUT = ROOT / "artifacts" / f"v{VERSION}" / "pixel"
COMMON = ROOT / "scripts/wayfinder/assets/common.zip"
FIXED = ROOT / "tools/bin_full/assets"
PREFIX = "D2RNav/D2RNav.mpq/"
SHADERS = "data/hd/shaders/"
HUD = "data/hd/global/ui/panel/hud_02/navwatch_full"
OVERLAY = "data/global/ui/layouts/d2rnavoverlayhd.json"
MODINFO = b'{"name":"D2RNav",\r\n"savepath": "../"}'
VS_SHA = "a80b36ccf51c5ca6ba0bcc9c3aafe8d8e1fe70fdcdd715f990c0ee74a772af4d"
COMPUTE = ("cs_light_bin_c.bin", "cs_light_grid_c.bin")
SHARED = ("vs_ui_v.bin", "ps_global_attenuation_p.bin")
UI_NAME = "ps_ui_p.bin"
STOCK_UNITS = {
    "units.sprite": "ffd3c7fca44c8324ff7f6988fb015954a60cd1ad2b1bd81f69d2a3aed64866ad",
    "units.lowend.sprite": "8c81a16e24aab05799c3a037953e3162c545b86f57d291493c8f8aedf826726c",
}


def stock_units():
    """Use the original 95039 icons for Map, including when merging over another Mod."""
    return {"data/hd/global/ui/automap/" + name: checked(ASSETS / "automap" / name, digest)
            for name, digest in STOCK_UNITS.items()}


def common_files():
    """Read only explicitly pinned inputs, excluding automap and HUD assets."""
    files = {"modinfo.json": MODINFO}
    with (zipfile.ZipFile(COMMON) as common, zipfile.ZipFile(FIXED / "fixed.zip") as fixed,
          zipfile.ZipFile(ASSETS / "signals.zip") as signals):
        for key, digest in json.loads(read(ASSETS / "common.json")).items():
            archive = next(z for z in (signals, fixed, common) if key in z.namelist())
            payload = archive.read(key)
            if sha256(payload).hexdigest() != digest:
                raise ValueError(f"Input checksum mismatch: {key}")
            files[key] = payload
    return files


def hud(language, mode):
    if mode == "Map":
        return {}
    compact = mode in ("Head", "Feet")
    with zipfile.ZipFile(FIXED / "fixed.zip") as z:
        files = {k: z.read(k) for k in z.namelist() if k.startswith("data/global/ui/layouts/")}
    if compact:
        panel = json.loads(files[OVERLAY])
        panel["children"][0]["fields"]["rect"]["y"] = -540
        files[OVERLAY] = json.dumps(panel).encode()
    folder = ASSETS / language
    offset = json.loads(read(folder / "layout.json"))["tableBytes"]
    labels = (folder / "labels.bin").read_bytes()
    normal = bytes(((b >> i) & 3) * 85 for b in labels[offset:] for i in (0, 2, 4, 6))
    data = labels[:offset] + normal + (folder / "double.bin").read_bytes()
    raw = bytes(v for b in data for v in (b,) * 4)
    for div, suffix in ((1, ""), (2, ".lowend")):
        width, height = 6144 // div, (1080 if compact else 2160) // div
        if len(raw) > 4096 * height:
            raise ValueError("HUD font overflow")
        sprite = bytearray((ASSETS / "hud.header").read_bytes())
        struct.pack_into("<HII", sprite, 6, width, width, height)
        struct.pack_into("<I", sprite, 32, width * height * 4)
        sprite.extend(bytes(4 * width * height))
        for pos in range(0, len(raw), 4096):
            start = 40 + pos // 4096 * 4 * width
            row = raw[pos:pos+4096]
            sprite[start:start+len(row)] = row
        files[HUD + suffix + ".sprite"] = bytes(sprite)
    return files


def compile_shared(native, work, sdk=core.SDK):
    stock = checked(native / SHARED[0], VS_SHA)
    output = work / "vs.cso"
    subprocess.run([sdk / "dxc.exe", "-T", "vs_6_0", "-E", "main", "-O3",
                    "-Qstrip_debug", "-Qstrip_reflect", "-Fo", output, UI / "geometry.hlsl"],
                   check=True)
    vertex = output.read_bytes()
    (work / SHARED[0]).write_bytes(grid_link.repack(stock, lambda data, index: vertex))
    # Use a private module instance so the older Full builder keeps its source path.
    from importlib.util import module_from_spec, spec_from_file_location
    spec = spec_from_file_location("pixel_attenuation", attenuation.__file__)
    ga = module_from_spec(spec)
    spec.loader.exec_module(ga)
    ga.SOURCE = HERE / "attenuation.hlsl"
    (work / SHARED[1]).write_bytes(ga.build(native / SHARED[1]))


def compile_ui(language, mode, native, assembler, work):
    folder = work / language / mode
    folder.mkdir(parents=True, exist_ok=True)
    program, artwork = source(language, mode)
    (folder / "ui.hlsl").write_text(program, encoding="utf-8", newline="\n")
    overlay = d3dcompile.compile_resolve(program)
    with TemporaryDirectory(dir=folder) as tmp:
        result = compile_package(checked(native / UI_NAME, STOCK_SHA), overlay, artwork,
                                 assembler, Path(tmp))
    (folder / UI_NAME).write_bytes(result)


def compile_all(native, assembler, work, jobs):
    checked(assembler, core.FROZEN["shader_tool.exe"])
    work.mkdir(parents=True, exist_ok=True)
    compile_shared(native, work)
    with TemporaryDirectory(dir=work) as tmp, zipfile.ZipFile(FIXED / "lighting.zip") as z:
        for name, digest in compute.FILTERS.values():
            path = Path(tmp) / name
            path.write_bytes(z.read(name))
            checked(path, digest)
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            tasks = []
            for lang in LANGUAGES:
                tasks.append(pool.submit(compute.build, native, Path(tmp), assembler,
                                         work / lang / "compute", language=lang))
                for mode in MODES:
                    tasks.append(pool.submit(compile_ui, lang, mode, native, assembler, work))
            for task in tasks:
                task.result()


def files_for(work, lang, mode):
    if lang not in LANGUAGES or mode not in MODES:
        raise ValueError((lang, mode))
    data = common_files() | hud(lang, mode)
    data.update({SHADERS + n: (work / n).read_bytes() for n in SHARED})
    data.update({SHADERS + n: (work / lang / "compute" / n).read_bytes() for n in COMPUTE})
    data[SHADERS + UI_NAME] = (work / lang / mode / UI_NAME).read_bytes()
    if any("/automap/" in key.lower() or "compose" in key.lower() for key in data):
        raise ValueError("Unexpected automap or compose override")
    if mode == "Map":
        data.update(stock_units())
    if len(data) != (155 if mode == "Map" else 158):
        raise ValueError(f"Unexpected file count in {lang}/{mode}")
    if data["data/global/dataversionbuild.txt"] != b"95039":
        raise ValueError("Unexpected game build")
    return data


def tree_hash(files):
    tree = sha256()
    for name, raw in sorted(files.items()):
        tree.update(name.encode() + b"\0" + sha256(raw).digest())
    return tree.hexdigest()


def package(work, out, lang, mode):
    files = files_for(work, lang, mode)
    name = f"D2RNav-{VERSION}-{lang}-{mode}.zip"
    with TemporaryDirectory(dir=out) as tmp:
        path = Path(tmp) / name
        with zipfile.ZipFile(path, "w") as z:
            for key, data in sorted(files.items()):
                z.writestr(zipfile.ZipInfo(PREFIX + key), data,
                           compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(path) as z:
            if z.namelist() != [PREFIX + k for k in sorted(files)] or any(
                    z.read(PREFIX + k) != v for k, v in files.items()):
                raise ValueError(f"ZIP readback failed: {name}")
        path = path.replace(out / name)
    return dict(file=name, language=lang, mode=mode, sha256=sha256(path.read_bytes()).hexdigest(),
                tree=tree_hash(files))


def package_all(work, out):
    out.mkdir(parents=True, exist_ok=True)
    packs = [package(work, out, lang, mode) for lang in LANGUAGES for mode in MODES]
    manifest = dict(version=VERSION, mod="D2RNav", packages=packs)
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8", newline="\n")
    (out / "SHA256SUMS").write_text("".join(f"{p['sha256']}  {p['file']}\n" for p in packs),
                                    encoding="ascii", newline="\n")
    return manifest


def promote(file, destination):
    """Give outputs the destination directory's ACL, not a private build ACL."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
        staged = Path(stream.name)
    try:
        shutil.copyfile(file, staged)
        staged.replace(destination)
    finally:
        staged.unlink(missing_ok=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--native", type=Path, default=ROOT / "artifacts/vfx-stock-95039/native")
    cli.add_argument("--assembler", type=Path, default=ROOT / "artifacts/grid/studio/shader_tool.exe")
    cli.add_argument("--out", type=Path, default=DEFAULT_OUT)
    cli.add_argument("--jobs", type=int, default=3)
    args = cli.parse_args()
    if not __debug__ or args.jobs < 1:
        cli.error("Keep assertions enabled and use at least one worker")
    out = args.out.resolve()
    if out == ROOT or out.is_relative_to(ROOT / "developer") or out.is_relative_to(ROOT / "packages"):
        cli.error("Use a separate staging directory")
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp) / "shaders"
        compile_all(args.native.resolve(), args.assembler.resolve(), work, args.jobs)
        package_all(work, Path(tmp) / "packages")
        out.mkdir(parents=True, exist_ok=True)
        for part in ("shaders", "packages"):
            for file in (Path(tmp) / part).rglob("*"):
                if file.is_file():
                    destination = out / file.relative_to(tmp)
                    promote(file, destination)


if __name__ == "__main__":
    main()
