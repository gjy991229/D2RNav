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
from tools.bin_full import resources
from tools.pixel.release import stock_units
from .release import OUT, ROOT, package_settings

EXE = ROOT / "developer/D2RNavBuilder.exe"
REPORT = renderer.ASSETS / "validation.json"
SIGNAL_INPUTS = (resources.EXCEL, "data/hd/missiles/", resources.PARTICLES, "data/hd/overlays/paladin/")


def hashes(root):
    result = {}
    for path in root.rglob("*"):
        if path.is_file():
            with path.open("rb") as stream:
                h = hashlib.sha256()
                for block in iter(lambda: stream.read(1 << 20), b""):
                    h.update(block)
                result[path.relative_to(root).as_posix()] = h.digest()
    return result


def check_files(folder, settings, reference):
    s = renderer.effective(renderer.settings(settings))
    files = {p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()}
    planned = renderer.planned_files(settings)
    assert files == planned, files ^ planned
    players = [p for p in files if p.lower().startswith("data/hd/character/player/")]
    assert not players, players
    # The reference comes from Full, which does not include Map's stock icons.
    icons = stock_units() if s["mode"] == "Map" else {}
    assert files & renderer.UNITS == icons.keys() and renderer.VS in files
    for key, raw in icons.items():
        assert (folder / key).read_bytes() == raw, key
    available = reference.keys() | icons.keys()
    assert files <= available, files - available
    assert (folder / renderer.BUILD_FILE).read_bytes() == renderer.BUILD_BYTES
    assert (folder / "modinfo.json").read_bytes() == renderer.MODINFO_BYTES
    assert {renderer.BIN, renderer.GRID, renderer.GA, renderer.UI} <= files
    assert not any(k.startswith(("data/hd/env/preset/act1/crypt/crypt",
                                 "data/hd/env/preset/act3/travincal/meph")) and "warp" in k for k in files)
    if s["monsters"]:
        expected = available
        if not s["names"] and not s["auras"]:
            expected = {p for p in expected if not p.startswith("data/hd/overlays/paladin/")}
        # An ordinary-only export must still be able to exclude promoted elites.
        # Check the actual detector inputs independently of the pruning decision.
        if s["dots"] or s["crowns"]:
            for key, digest in reference.items():
                if key.startswith(SIGNAL_INPUTS) and key in expected:
                    assert key in files, key
                    assert hashlib.sha256((folder / key).read_bytes()).hexdigest() == digest, key
        if not any(s[k] for k in ("dots", "crowns", "family", "affixes", "immunities", "auras")):
            minimal = resources.position_data()
            for key, value in minimal.items():
                assert (folder / key).read_bytes() == value, key
            expected = {p for p in expected if p in minimal or not p.startswith(SIGNAL_INPUTS)}
        needs_difficulty = s["classColors"] and not s["markerTint"] and (
            (s["dots"] and not s["dotTint"]) or
            (s["crowns"] and s["eliteDots"] and not s["crownTint"])
        )
        if not (s["navigation"] or s["cowCache"] or s["diagnostics"] or needs_difficulty):
            expected = {p for p in expected if not p.startswith((
                "data/global/tiles/", "data/hd/env/", "data/hd/objects/waypoint_portals/"
            ))}
        if s["mode"] == "Map" or not s["navigation"]:
            expected = {p for p in expected if "navwatch_full" not in p
                        and not p.startswith("data/global/ui/layouts/")}
        assert files == expected, files ^ expected
    else:
        expected = {k for k in available if not k.startswith(SIGNAL_INPUTS)
                    and k not in (resources.UNIT_SETTINGS, resources.BOUND_OVERLAY)}
        if not s["navigation"] or s["mode"] == "Map":
            expected = {p for p in expected if "navwatch_full" not in p
                        and not p.startswith("data/global/ui/layouts/")}
        assert files == expected, files ^ expected
        assert not any((folder / key).exists() for key in (
            "data/hd/missiles", "data/global/excel",
            "data/hd/vfx/particles/missiles/prismradius",
            resources.UNIT_SETTINGS, resources.BOUND_OVERLAY,
        ))
        for key in (renderer.BIN, renderer.GRID, renderer.GA):
            assert hashlib.sha256((folder / key).read_bytes()).hexdigest() != reference[key], key
    if s["mode"] == "Map" or not s["navigation"]:
        assert not (folder / "data/global/ui/layouts").exists()
    if not settings:
        # Compare against the independent BIN Full build, including both HUD
        # launchers. The editor generates its own UI shader and font atlases.
        for key, expected in reference.items():
            if key not in ("modinfo.json", renderer.UI) and not key.endswith(".sprite"):
                assert hashlib.sha256((folder / key).read_bytes()).hexdigest() == expected, key
    return {"files": len(files), "playerFiles": len(players)}


def verify(seed=None, *, exe=EXE, packages=OUT, out=REPORT):
    if not __debug__:
        raise ValueError("Run without -O to keep the export checks enabled")
    results = {"exe": hashlib.sha256(exe.read_bytes()).hexdigest(), "checks": {}}
    seed = secrets.randbits(32) if seed is None else seed
    results["seed"] = seed
    rng = random.Random(seed)
    import zipfile
    from .release import verify_archive
    reference = {}
    with zipfile.ZipFile(packages / f"D2RNav-{(ROOT / 'VERSION').read_text().strip()}-zhCN-Full.zip") as z:
        for key in z.namelist():
            reference[key.split("/",2)[2]] = hashlib.sha256(z.read(key)).hexdigest()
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
        verify_archive(packages / name, item["tree"])
        trees[name] = item["tree"]
        profiles[name] = package_settings(item["language"], item["mode"])
    profiles["Full"] = {}
    for mode in renderer.MODES:
        profiles["advanced-" + mode] = dict(
            mode=mode, act2=False, hiddenAreas=[10, 75, 113], mobLeft=False, navRight=False,
            arrowShape="chevron", markerShape="circle", estimate="solid", corners="round",
            columns=3, autoWidth=False, stroke=29, outline=True, shadow=True, plateColor="#183145",
            arrowAlpha=62, diamondAlpha=80, labelAlpha=90, separateArrow=True, arrowSize=85,
            separateScale=True, monsterScale=85, eliteDots=True, separateElite=True, eliteDotSize=112,
            familyTint=True, frameTint=True, lineAlpha=85, titleAlpha=70, lineScale=87,
            bossTint=True, fireColor="#CC8032", coreColor="#BAFC55", emptySymbol=False,
        )
        profiles["monsters-only-" + mode] = dict(
            mode=mode, navigation=False, diagnostics=False, cowCache=False
        )
        profiles["editor-standard-" + mode] = renderer.editor_defaults("zhCN", mode)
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
    quiet = dict(affixes=False, immunities=False, family=False, auras=False)
    ordinary = dict(quiet, crowns=False, bosses=False, names=False)
    profiles.update({
        "history-only-map": dict(mode="Map", navigation=False, diagnostics=False),
        "diagnostics-only": dict(navigation=False, monsters=False, diagnosticAlpha=40,
                                 searchingColor="#123ABC", missingColor="#445566", noTargetsColor="#D4A044"),
        "boss-only-minimal": dict(quiet, navigation=False, diagnostics=False, dots=False,
                                  crowns=False, names=False),
        "all-hidden": dict(ordinary, dots=False),
        "only-positions": ordinary,
        "positions-lightning": dict(ordinary, affixes=True, affixMask=16),
        "only-bosses-map": dict(quiet, mode="Map", dots=False, crowns=False, names=False),
        "only-elite": dict(quiet, mode="Map", dots=False, bosses=False, names=False),
        "only-names": dict(quiet, mode="Feet", dots=False, crowns=False, bosses=False),
        "positions-head": dict(quiet, mode="Head", crowns=False, cowCache=False),
        "positions-map": dict(quiet, mode="Map", crowns=False, language="koKR"),
        "no-cache": dict(cowCache=False),
        "signal-tints": dict(signalColors={"affixMask.4": "#88E8FF", "immuneMask.3": "#FF8800",
                                           "auraMask.1": "#D788FF"}, markerTint=True,
                             cowSize=150, cowAlpha=48, dotAlpha=60, crownAlpha=35, bossAlpha=80),
        "custom-names": dict(monsterLabels={"zhCN": {"1": "冥河娃娃", "2": "闪电幽魂", "5": "督瑞尔"}},
                             monsterLabelFrames={"12": True}, hiddenMonsterNames=[3, 20],
                             monsterLabelColors={"1": "#FFFFFF"}, monsterLabelSize=18),
        "long-names": dict(monsterLabels={"zhCN": {str(i): "六个中文字符" for i in range(1,22)}}),
    })
    for lang, title, scale in (("zhCN", "幽魂", 80), ("enUS", "Wisp", 100), ("koKR", "유령", 60)):
        profiles["scaled-affix-" + lang] = dict(
            language=lang, monsterLabels={lang: {"1": title}}, lineScale=scale,
            monsterLabelFrames={"1": True}, monsterLabelColors={"1": "#88E8FF"},
        )
    print("seed", seed, flush=True)
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(prefix="D2RNav-验证-", dir=out.parent) as tmp:
        base = Path(tmp)
        portable = shutil.copyfile(exe, base / exe.name)

        def verify_one(name):
            # A loose HUD export exceeds 200 MB. Retain only concurrent jobs.
            with tempfile.TemporaryDirectory(dir=base) as folder:
                try:
                    compare(name, Path(folder))
                except Exception as error:
                    print("FAILED", name, repr(error), flush=True)
                    raise

        def compare(name, dest):
            settings = profiles[name]
            profile = dest / (name + ".json")
            profile.write_text(json.dumps(settings), encoding="utf-8")
            subprocess.run(
                [portable, "--export", profile, dest], cwd=base, check=True, timeout=1200
            )
            folder = dest / "D2RNav/D2RNav.mpq"
            actual = renderer.digest(folder)
            # Standard profiles have an independently built, byte-verified Pixel ZIP.
            # Custom profiles use a fresh source export with the identical JSON.
            if name.startswith("editor-standard-"):
                expected = next(item["tree"] for item in entries if item["language"] == "zhCN"
                                and item["mode"] == settings["mode"])
            elif name in trees:
                expected = trees[name]
            else:
                _, expected = renderer.export(settings, dest / "local")
            if name == "legacy-map":
                mode = settings["mode"]
                baseline = {"mode": mode}
                _, canonical = renderer.export(baseline, dest / "baseline")
                if expected != canonical:
                    raise RuntimeError(f"{name}: profile differs from canonical export")
            if name.startswith("editor-standard-") and actual != expected:
                raise RuntimeError(f"{name}: editor preset differs from Pixel ZIP")
            if name in trees and actual != expected:
                with zipfile.ZipFile(packages / name) as z:
                    mismatched = [k for k in z.namelist() if z.read(k) != (folder/k.split("/",2)[2]).read_bytes()]
                raise RuntimeError(f"{name}: EXE differs from Pixel package: {mismatched}")
            if actual != expected:
                local = dest / "local/D2RNav/D2RNav.mpq"
                left, right = hashes(folder), hashes(local)
                changed = sorted(k for k in left.keys() & right.keys() if left[k] != right[k])
                raise RuntimeError(f"{name}: EXE only {sorted(left.keys()-right.keys())}, "
                                   f"local only {sorted(right.keys()-left.keys())}, changed {changed}")
            results["checks"][name] = {
                **check_files(folder, settings, reference),
                "profile": settings,
                "exe": actual,
                "local": expected,
            }
            print(name, actual, flush=True)

        with ThreadPoolExecutor(max_workers=6) as pool:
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
