"""Reproduce the verified Chinese Full 95039 mod without installing or publishing."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.bin_full import resources
from scripts.wayfinder.mod_metadata import MODINFO_BYTES

BASE = resources.ASSETS / "baseline.zip"
FINAL = "D2RNavFinal"
STANDARD = "D2RNav"
SHADERS = ("cs_light_bin_c.bin", "cs_light_grid_c.bin",
           "ps_global_attenuation_p.bin", "ps_ui_p.bin")


def compile_shaders(native, assembler, base, out):
    from tools.bin_full import attenuation
    from tools.bin_full.compute import build as compute
    from tools.bin_full.ui import build as ui

    with TemporaryDirectory(dir=out) as folder:
        filters = Path(folder)
        with zipfile.ZipFile(resources.ASSETS / "lighting.zip") as source:
            for name, _ in compute.FILTERS.values():
                (filters / name).write_bytes(source.read(name))
        compute.build(native, filters, assembler, out)
    (out / attenuation.NAME).write_bytes(attenuation.build(native / attenuation.NAME))
    ui.build(out, native / "ps_ui_p.bin", base)


def payload(base, shaders):
    data = dict(resources.data(base))
    for name in SHADERS:
        data[resources.SHADERS + name] = (shaders / name).read_bytes()
    data["modinfo.json"] = json.dumps({"name": FINAL, "savepath": "../"}).encode()
    expected = resources.read_json("manifest.json")
    if data.keys() != expected.keys():
        raise ValueError("Unexpected Full package contents")
    for key, raw in data.items():
        if sha256(raw).hexdigest() != expected[key]:
            raise ValueError(f"Unexpected 95039 build: {key}")
    return data


def archive(data, out, name):
    files = data if name == FINAL else {**data, "modinfo.json": MODINFO_BYTES}
    target = out / f"{name}-95039-zhCN-Full.zip"
    prefix = f"{name}/{name}.mpq/"
    with TemporaryDirectory(dir=out) as temp:
        path = Path(temp) / target.name
        with zipfile.ZipFile(path, "w") as z:
            for key in sorted(files):
                z.writestr(zipfile.ZipInfo(prefix + key), files[key],
                           compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(path) as z:
            if z.namelist() != [prefix + k for k in sorted(files)]:
                raise ValueError("Incorrect archive structure")
            for key, raw in files.items():
                if z.read(prefix + key) != raw:
                    raise ValueError(f"Readback failed: {key}")
        path.replace(target)
    print(sha256(target.read_bytes()).hexdigest(), target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts/bin_full")
    parser.add_argument("--native", type=Path, default=ROOT / "artifacts/vfx-stock-95039/native")
    parser.add_argument("--assembler", type=Path, default=ROOT / "artifacts/grid/studio/shader_tool.exe")
    parser.add_argument("--shaders", type=Path, help="Reuse all four verified SHAD files")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Run without -O to keep the shader checks enabled")
    args.out.mkdir(parents=True, exist_ok=True)
    shaders = args.shaders
    if shaders is None:
        shaders = args.out / "shaders"
        shaders.mkdir(exist_ok=True)
        compile_shaders(args.native, args.assembler, args.base, shaders)
    data = payload(args.base, shaders)
    for name in (FINAL, STANDARD):
        archive(data, args.out, name)


if __name__ == "__main__":
    main()
