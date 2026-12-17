"""Compare loose EXE exports with local renderer output in an isolated directory."""

from concurrent.futures import ThreadPoolExecutor

import hashlib
import json
import secrets
import random
import shutil
import subprocess
import tempfile
from pathlib import Path

from tools.display import navwatch as renderer


def verify(seed=None):
    work = renderer.ASSETS
    exe = work.parents[2] / "developer/D2RNavBuilder.exe"
    results = {"exe": hashlib.sha256(exe.read_bytes()).hexdigest(), "checks": {}}
    from .release import OUT

    seed = secrets.randbits(32) if seed is None else seed
    results["seed"] = seed
    rng = random.Random(seed)
    packages = json.loads((OUT / "manifest.json").read_text())["packages"]
    sampled = [
        rng.choice([p for p in packages if p["language"] == lang])
        for lang in renderer.LANGS
    ]
    profiles = {
        item["file"]: {"mode": item["mode"], "language": item["language"]}
        for item in sampled
    }
    # Compare every Map locale against its own shipping tree.
    for lang in renderer.LANGS:
        item = next(p for p in packages if p["mode"] == "Map" and p["language"] == lang)
        profiles[item["file"]] = {"mode": "Map", "language": lang}
    # Always cover each shipping mode, even when random picks repeat.
    for mode in ("Map", "Head", "Feet"):
        if not any(v["mode"] == mode for v in profiles.values()):
            item = rng.choice([p for p in packages if p["mode"] == mode])
            profiles[item["file"]] = {"mode": mode, "language": item["language"]}
    profiles["Full"] = {}
    for mode in renderer.MODES:
        custom = {k: rng.randint(*limits) for k, limits in renderer.RANGES.items()}
        custom.update(
            mode=mode,
            language=rng.choice(list(renderer.LANGS)),
            hidden=rng.sample(range(1, 80), 3),
            targetColors={"81": f"#{rng.randrange(1 << 24):06x}"},
            renames={"81": "Upper City"},
            labelsByLocale={"compact": {"81": "Upper"}},
            **{
                key: rng.choice([True, False])
                for key in (
                    "affixes",
                    "immunities",
                    "crowns",
                    "dots",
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
    with tempfile.TemporaryDirectory(prefix="D2RNav-验证-") as tmp:
        base = Path(tmp)
        portable = shutil.copyfile(exe, base / exe.name)

        def verify_one(name):
            settings = profiles[name]
            dest = base / name
            profile = base / (name + ".json")
            profile.write_text(json.dumps(settings), encoding="utf-8")
            subprocess.run(
                [portable, "--export", profile, dest], cwd=base, check=True, timeout=180
            )
            folder = dest / "D2RNav/D2RNav.mpq"
            actual = renderer.digest(folder)
            if name == "legacy-map":
                expected = next(
                    p["tree"]
                    for p in packages
                    if p["mode"] == "Map" and p["language"] == "zhCN"
                )
            elif name.endswith(".zip"):
                expected = next(p["tree"] for p in packages if p["file"] == name)
            else:
                _, expected = renderer.export(settings, dest / "local")
            if actual != expected:
                raise RuntimeError(f"{name}: {actual} != {expected}")
            if name == "Full":
                baseline = (
                    work.parent / "load/mods/NavWatchFullLoad/NavWatchFullLoad.mpq"
                )

                def files(root):
                    return {
                        p.relative_to(root): hashlib.sha256(p.read_bytes()).digest()
                        for p in root.rglob("*")
                        if p.is_file() and p.name != "modinfo.json"
                    }

                if files(folder) != files(baseline):
                    raise RuntimeError("Full baseline mismatch")
            results["checks"][name] = {
                "profile": settings,
                "exe": actual,
                "local": expected,
            }
            print(name, actual, flush=True)

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(verify_one, profiles))
    (work / "validation.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    verify()
