"""Audit all twelve staged ZIPs against the release inputs and the verified Map build."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from tools.bin_full.ui.build import code, variant_start
from tools.display.grid_link import chunks
from tools.pixel.profiles import LANGUAGES, MODES, read, source
from tools.pixel.release import (
    COMPUTE, DEFAULT_OUT, PREFIX, ROOT, SHADERS, SHARED, UI_NAME, VERSION, files_for, tree_hash,
)

# Candidate zhCN Map. The archive test pins the published shaders separately.
REFERENCE = {
    "vs_ui_v.bin": "52c46f29d600246738d86ed073f056fbca1750657a83ad27a69361655c331612",
    "ps_global_attenuation_p.bin": "2ac864b8d197d83955dced772bd32528385d55fedc9c53561da21ce034e24a67",
    "cs_light_bin_c.bin": "950be5c7f3552099a688048619a889969ccb9aa7c3f3df42c0f665c2a277c8e1",
    "cs_light_grid_c.bin": "c7953cc2072f7be19ae78ce50b8a6e58c1c4b2fb75d4ce0ad57d195540f03659",
    "ps_ui_p.bin": "1530c1ca168623b0529d7dba7dd6f60b8e03d30a7f2b807d7268f5e22291e40c",
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def verify(out):
    work = out / "shaders"
    folder = out / "packages"
    manifest = json.loads(read(folder / "manifest.json"))
    require(manifest["version"] == VERSION and manifest["mod"] == "D2RNav", "Wrong release")
    items = manifest["packages"]
    require(len(items) == len(LANGUAGES) * len(MODES), "Incomplete release")
    names = {f"D2RNav-{VERSION}-{lang}-{mode}.zip" for lang in LANGUAGES for mode in MODES}
    require(names == {p.name for p in folder.glob("*.zip")}, "Stale or missing archive")
    expected_checksums = "".join(f"{p['sha256']}  {p['file']}\n" for p in items)
    require(read(folder / "SHA256SUMS") == expected_checksums, "Checksum list mismatch")
    binaries = set()
    for item in items:
        lang, mode = item["language"], item["mode"]
        name = f"D2RNav-{VERSION}-{lang}-{mode}.zip"
        require(item["file"] == name and name in names, "Unexpected or duplicate profile")
        names.remove(name)
        path = folder / name
        require(sha256(path.read_bytes()).hexdigest() == item["sha256"], name)
        require(read(work / lang / mode / "ui.hlsl") == source(lang, mode)[0], "Stale UI source")
        expected = files_for(work, lang, mode)
        require(tree_hash(expected) == item["tree"], "Tree mismatch " + name)
        with ZipFile(path) as z:
            require(z.namelist() == [PREFIX + k for k in sorted(expected)], "ZIP entries " + name)
            for key, data in expected.items():
                require(z.read(PREFIX + key) == data, name + "/" + key)
        for shader in (*COMPUTE, *SHARED, UI_NAME):
            data = expected[SHADERS + shader]
            if lang == "zhCN" and mode == "Map":
                require(sha256(data).hexdigest() == REFERENCE[shader], "Map drift " + shader)
            if shader == "vs_ui_v.bin":
                require(sha256(data).hexdigest() == REFERENCE[shader], "Unexpected UI vertex binary")
                masks = struct.unpack_from("<5Q", data, variant_start(data, 0) + 44)
                require(masks == (0, 0, 0, 0, 1), "Unexpected vertex resources")
            if shader == UI_NAME:
                require(struct.unpack_from("<I", data, data.index(b"PRM[PRM[") + 8)[0] == 7, name)
                # Only the navigation variants consume the field and volume.
                atlas = 1 << 10
                nav = atlas | (1 << 44) | (1 << 48)
                dual = atlas | (1 << 49)
                for index, srv in enumerate((0, nav, nav, atlas, nav, dual, dual)):
                    parts = dict(chunks(code(data, index)))
                    require(b"DXIL" in parts, name)
                    require(struct.unpack_from("<I", parts[b"ISGN"])[0] == 4,
                            f"{name} PS {index} missing geometry inputs")
                    masks = struct.unpack_from("<2Q", data, variant_start(data, index) + 52)
                    require(masks == (srv, 0), f"{name} PS {index} unexpected textures")
                binaries.add(sha256(data).digest())
        print(name, len(expected), item["tree"][:12])
        del expected
    require(len(binaries) == len(items), "Duplicated UI permutations")
    return manifest


def verify_pipelines(out, native):
    """Create each shipped pipeline on one adapter per hardware/driver pair."""
    import subprocess
    from scripts.wayfinder.compat.pso import check

    check.OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", str(check.SRC / "build.cmd")], cwd=check.OUT, check=True)
    work = out / "shaders"
    vertex = check.Package(work / "vs_ui_v.bin")[0]
    fullscreen = check.Package(native / "vs_fullscreen_v.bin")[0]
    jobs = {"attenuation": (fullscreen, check.Package(work / "ps_global_attenuation_p.bin")[0])}
    for lang in LANGUAGES:
        for name in COMPUTE:
            jobs[f"{lang}/{name}"] = (check.Package(work / lang / "compute" / name)[0],)
        for mode in MODES:
            pixels = check.Package(work / lang / mode / UI_NAME)
            for i in range(pixels.count):
                jobs[f"{lang}/{mode}/{i}"] = (vertex, pixels[i])

    adapters = {}
    for device in check.inventory():
        key = device["vendor"], device["device"], device["driver"]
        adapters.setdefault(key, device)
    require(adapters, "No hardware adapter found")
    for device in adapters.values():
        results = check.run(device["index"], list(jobs.values()), 1)
        failures = {k: r["hr"] for k, r in zip(jobs, results, strict=True) if int(r["hr"], 16)}
        require(not failures, f"{device['name']}: {failures}")
        print(device["name"], len(results), "pipelines passed", flush=True)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=DEFAULT_OUT)
    cli.add_argument("--gpu", action="store_true", help="Also create D3D12 pipelines")
    cli.add_argument("--native", type=Path, default=ROOT / "artifacts/vfx-stock-95039/native")
    args = cli.parse_args()
    verify(args.out)
    if args.gpu:
        verify_pipelines(args.out, args.native)
