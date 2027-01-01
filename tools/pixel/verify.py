"""Audit all staged ZIPs against the release inputs and the verified Map presets."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from tools.bin_full.ui.build import code, variant_start
from tools.display.grid_link import chunks
from tools.pixel.profiles import LANGUAGES, read
from tools.pixel.release import (
    COMPUTE, DEFAULT_OUT, PREFIX, PRESETS, ROOT, SHADERS, SHARED, UI_NAME, VERSION, WALK,
    files_for, tree_hash, ui_source,
)

# Candidate zhCN Map. The archive test pins the published shaders separately.
REFERENCE = {
    "vs_ui_v.bin": "52c46f29d600246738d86ed073f056fbca1750657a83ad27a69361655c331612",
    "ps_global_attenuation_p.bin": "2ac864b8d197d83955dced772bd32528385d55fedc9c53561da21ce034e24a67",
    "cs_light_bin_c.bin": "b8940793444dc26f7ff6e8e9a3239ac4b3128fb470d40497c35bc3fe75a3b372",
    "cs_light_grid_c.bin": "b03457d85a488131d8e87fd297aa6abd4a2916321577ac4fcf8a8f35f0fa4457",
    "ps_ui_p.bin": "205a5481270f17c15846b3c91537502b8c5dc1a255f55281131306c62db746ba",
}

# Independently exported standard Map + walking, with monsters enabled.
# The first digest is the light BIN and the second is the UI program.
WALK_REFERENCE = {
    "zhCN": ("a8f12d3f510a0513de846dd1aecf00459418a54a4e799535f2d6d235367cd368",
             "f766b010ab8348db1c055c33becffe57d04342569ed23be392196c7c6abaa90d"),
    "enUS": ("fbadbc1098d5993c7f3876e39fd117ca7486042780d3505e489e255491ee2300",
             "ba731b94fe4a689825bef5e1dbede65aeba834d7d50012b81bf6ebdea6413a4e"),
    "koKR": ("fe164492690c99ce97aa4a1f300edd517c9affb5272428ddb3dabdc6d5599312",
             "c9a6c6722d41850715c7f30954aeffcf73388dca6b7f2cd098c94aa9b0271078"),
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
    require(len(items) == len(LANGUAGES) * len(PRESETS), "Incomplete release")
    names = {f"D2RNav-{VERSION}-{lang}-{mode}.zip" for lang in LANGUAGES for mode in PRESETS}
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
        require(read(work / lang / mode / "ui.hlsl") == ui_source(lang, mode)[0], "Stale UI source")
        expected = files_for(work, lang, mode)
        if mode == WALK:
            original = files_for(work, lang, "Map")
            changed = {key for key in original if original[key] != expected.get(key)}
            require(expected.keys() == original.keys() and changed == {SHADERS + COMPUTE[0], SHADERS + UI_NAME},
                    "Unexpected MapWalk resource difference " + name)
            for shader, digest in zip((COMPUTE[0], UI_NAME), WALK_REFERENCE[lang], strict=True):
                require(sha256(expected[SHADERS + shader]).hexdigest() == digest,
                        "MapWalk drift " + name + "/" + shader)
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
        jobs[f"{lang}/{WALK}/{COMPUTE[0]}"] = (check.Package(work / lang / WALK / COMPUTE[0])[0],)
        for mode in PRESETS:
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
