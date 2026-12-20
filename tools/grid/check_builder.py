"""Check every packaged mode and custom profiles against the portable editor."""

import argparse
import hashlib
import json
import random
import secrets
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.display import navwatch as renderer
from .release import OUT, ROOT

EXE = ROOT / "developer/D2RNavBuilder.exe"
REPORT = renderer.ASSETS / "validation.json"


def check_files(folder, settings, reference):
    s = renderer.effective(renderer.settings(settings))
    files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    assert files <= reference.keys(), files - reference.keys()
    assert (folder / renderer.BUILD_FILE).read_bytes() == renderer.BUILD_BYTES
    assert json.loads((folder / "modinfo.json").read_bytes()) == {"name": "D2RNav"}
    assert {renderer.BIN, renderer.GRID, renderer.GA, renderer.UI} <= files
    players = list((folder / "data/hd/character/player").glob("*.json"))
    assert len(players) == 8
    for player in players:
        raw = player.read_bytes()
        assert b"way_locator" not in raw and b"entity_wayfinder" not in raw
        assert raw.count(b"wayfinder_origin") == 1
    if s["monsters"]:
        expected = reference.keys()
        if s["mode"] == "Map":
            expected = {p for p in expected if "navwatch_full" not in p
                        and not p.startswith("data/global/ui/layouts/")}
        assert files == expected, files ^ expected
    else:
        assert not any((folder / key).exists() for key in (
            "data/hd/missiles", "data/global/excel",
            "data/hd/vfx/particles/missiles/prismradius",
        ))
        for key in (renderer.BIN, renderer.GRID, renderer.GA):
            assert hashlib.sha256((folder / key).read_bytes()).hexdigest() != reference[key], key
    if s["mode"] == "Map":
        assert renderer.UNITS <= files
        assert not (folder / "data/global/ui/layouts").exists()
    if not settings:
        # Compare against the independent BIN Full build, including both HUD
        # launchers. The editor generates its own UI shader and font atlases.
        for key, expected in reference.items():
            if key not in ("modinfo.json", renderer.UI) and not key.endswith(".sprite"):
                assert hashlib.sha256((folder / key).read_bytes()).hexdigest() == expected, key


def verify(seed=None, *, exe=EXE, packages=OUT, out=REPORT):
    if not __debug__:
        raise ValueError("Run without -O to keep the export checks enabled")
    results = {"exe": hashlib.sha256(exe.read_bytes()).hexdigest(), "checks": {}}
    seed = secrets.randbits(32) if seed is None else seed
    results["seed"] = seed
    rng = random.Random(seed)
    reference = json.loads((ROOT / "tools/bin_full/assets/manifest.json").read_bytes())
    entries = json.loads((packages / "manifest.json").read_bytes())["packages"]
    expected_modes = {(m, lang) for m in renderer.MODES for lang in renderer.LANGS}
    if (len(entries) != len(expected_modes)
            or {(p["mode"], p["language"]) for p in entries} != expected_modes):
        raise ValueError("Manifest must contain every mode and language exactly once")
    profiles = {}
    trees = {}
    for item in entries:
        name = item["file"]
        if name != Path(name).name or not name.endswith(".zip") or name in trees:
            raise ValueError(name)
        if hashlib.sha256((packages / name).read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError("Archive hash mismatch: " + name)
        trees[name] = item["tree"]
        profiles[name] = {"mode": item["mode"], "language": item["language"]}
    profiles["Full"] = {}
    for mode in renderer.MODES:
        profiles["no-monsters-" + mode] = {"mode": mode, "monsters": False}
    profiles["custom-navigation"] = dict(
        monsters=False, diagnostics=False, bottom=168, rangeX=72, rangeY=95
    )
    profiles["filtered"] = dict(affixMask=17, immuneMask=21, auraMask=2,
                                eliteDots=True, dangerNames=False)
    for name in ("Pulse", "Crown"):
        profiles[name] = renderer.monster_profile({"mode": "Map"}, name)
    for mode in renderer.MODES:
        custom = {k: rng.randint(*limits) for k, limits in renderer.RANGES.items()}
        custom.update(
            mode=mode,
            language=rng.choice(list(renderer.LANGS)),
            hidden=rng.sample(range(1, 80), 3),
            targetColors={"81": f"#{rng.randrange(1 << 24):06x}"},
            renames={"81": "Upper City"},
            labelsByLocale={"compact": {"81": "Upper"}},
            **{key: rng.randrange(1 << len(bits)) for key, bits in renderer.FILTERS.items()},
            **{
                key: rng.choice([True, False])
                for key in (
                    "affixes",
                    "immunities",
                    "auras",
                    "crowns",
                    "dots",
                    "eliteDots",
                    "diagnostics",
                    "markerTint",
                )
            },
        )
        profiles["custom-" + mode] = custom
    # Old configurations must not restore the removed map overlay.
    profiles["legacy-map"] = {
        "mode": "Map",
        "followMap": False,
        "hiddenPosition": "left",
    }
    print("seed", seed, flush=True)
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="D2RNav-验证-", dir=out.parent) as tmp:
        base = Path(tmp)
        portable = shutil.copyfile(exe, base / exe.name)

        def verify_one(name):
            # A loose HUD export exceeds 200 MB. Retain only concurrent jobs.
            with tempfile.TemporaryDirectory(dir=base) as folder:
                compare(name, Path(folder))

        def compare(name, dest):
            settings = profiles[name]
            profile = dest / (name + ".json")
            profile.write_text(json.dumps(settings), encoding="utf-8")
            subprocess.run(
                [portable, "--export", profile, dest], cwd=base, check=True, timeout=180
            )
            folder = dest / "D2RNav/D2RNav.mpq"
            actual = renderer.digest(folder)
            if name == "legacy-map":
                expected = next(
                    p["tree"]
                    for p in entries
                    if p["mode"] == "Map" and p["language"] == "zhCN"
                )
            elif name in trees:
                expected = trees[name]
            else:
                _, expected = renderer.export(settings, dest / "local")
            if actual != expected:
                raise RuntimeError(f"{name}: {actual} != {expected}")
            check_files(folder, settings, reference)
            results["checks"][name] = {
                "profile": settings,
                "exe": actual,
                "local": expected,
            }
            print(name, actual, flush=True)

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(verify_one, profiles))
    out.write_text(json.dumps(results, indent=2, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--exe", type=Path, default=EXE)
    parser.add_argument("--packages", type=Path, default=OUT)
    parser.add_argument("--out", type=Path, default=REPORT)
    args = parser.parse_args()
    verify(args.seed, exe=args.exe, packages=args.packages, out=args.out.resolve())
