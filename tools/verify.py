"""Verify the fixed release names, shared data, shaders and distribution manifest."""
import json
import struct

from nav import (ASSETS, CS, GAME_BUILD, MODES, PACKAGES, PS, ROOT, common_files,
                 digest, prefix, read_zip, version)
from scripts.wayfinder.dual import wire


def waypoint_tags(common):
    """All 39 destinations, including the two town lights merged into presets."""
    names = {
        1: ("waypoint_outside_act_1", "waypoint_inside_act_1"),
        2: ("waypoint_act_2", "sewer_waypoint", "waypoint_cellar", "waypoint_desert_valley"),
        3: ("waypoint_act_3", "travincal_waypoint"),
        4: ("waypoint_outside_act_4", "waypoint_act_4_town"),
        5: ("waypoint_wilderness", "waypoint_ice_cave", "waypoint_baal", "waypoint_exp"),
    }
    presets = {"waypoint_act_4_town": "env/preset/act4/fort/fortress",
               "waypoint_exp": "env/preset/expansion/town/townwest"}
    tags = {}
    for act, group in names.items():
        for name in group:
            path = presets.get(name, "objects/waypoint_portals/" + name)
            doc = json.loads(common[f"data/hd/{path}.json"])
            lamps = [c for e in doc["entities"] for c in e["components"] if c.get("name") == "wayfinder_act"]
            check(len(lamps) == 1 and lamps[0]["type"] == "PointLightDefinitionComponent"
                  and lamps[0]["radius"] == 304.625 + act, f"Invalid waypoint marker: {name}")
            tags[name] = lamps[0]["radius"]
    return tags


def check(ok, message):
    if not ok:
        raise ValueError(message)


def inspect(folder, modes=tuple(MODES)):
    expected = {MODES[m] + ".zip" for m in modes}
    actual = {p.name for p in folder.iterdir() if p.suffix.lower() == ".zip"}
    check(actual == expected, f"Unexpected package set: {sorted(actual ^ expected)}")
    assets = common_files()
    waypoint_tags(assets)
    common = {k: digest(v) for k, v in assets.items()}
    baseline = json.loads((ASSETS / "baseline.json").read_bytes())
    locked = version() == baseline["version"]
    if locked:
        check(digest(json.dumps(common, sort_keys=True).encode()) == baseline["common_sha256"],
              "Common resources differ from the migration baseline")
    products = {}
    kernels = {}
    pixels = set()
    for mode in modes:
        name = MODES[mode]
        path = folder / (name + ".zip")
        files = read_zip(path, prefix(mode))
        check(set(files) == set(common) | {CS, PS, "modinfo.json"}, f"{name}: file list")
        check(json.loads(files["modinfo.json"]) == dict(name=name), f"{name}: modinfo")
        for key, expected_hash in common.items():
            check(digest(files[key]) == expected_hash, f"{name}: {key}")
        unique = {key: digest(files[key]) for key in (CS, PS, "modinfo.json")}
        if locked:
            ref = baseline["modes"][mode]
            check((unique[CS], unique[PS]) == (ref["compute"], ref["pixel"]),
                  f"{name}: shader pair differs from {ref['source']}")
        kind = "edge" if mode == "edge" else "panel"
        check(kernels.setdefault(kind, unique[CS]) == unique[CS], "Head and Feet must share CS")
        check(unique[PS] not in pixels, f"{name}: duplicate layout")
        pixels.add(unique[PS])
        products[name] = dict(sha256=digest(path.read_bytes()), files=unique)
        print(f"{name}: {len(files)} files OK")
    check(len(set(kernels.values())) == len(kernels), "Edge must use its own CS")
    return dict(version=version(), game_build=GAME_BUILD, common=common, modes=products)


def metadata(folder, modes=tuple(MODES), *, write=False):
    report = inspect(folder, modes)
    sums = "".join(f"{item['sha256']}  {name}.zip\n" for name, item in report["modes"].items())
    for file, content in (("manifest.json", json.dumps(report, indent=2) + "\n"), ("SHA256SUMS", sums)):
        path = folder / file
        if write:
            path.write_bytes(content.encode())
        else:
            check(path.read_bytes() == content.encode(), f"Invalid {file}")


def verify_archives():
    metadata(PACKAGES)


def replay():
    data = (ROOT / "docs/frames.bin").read_bytes()
    check(len(data) == 136 * 4096, "capture size")
    active = targets = 0
    for level, row in enumerate(struct.iter_unpack("<1024I", data), 1):
        check(row[239] == level, "frame order")
        bits = wire.encode(row)
        result = wire.decode(bits)
        mask = row[225] >> 8 & 255
        if not mask:
            check(result is None and row[236] == wire.GUIDING - 1, level)
            continue
        active += 1
        check(result and result["area"] == level and result["valid"] == mask, level)
        check(result["approx"] == (row[225] >> 16 & 255), level)
        for i, point in enumerate(result["targets"]):
            if mask & (1 << i):
                targets += 1
                label = (row[252 + i // 4] >> (8 * (i % 4))) & 255
                xy = tuple(sum(sign * ((row[index] >> shift) & 65535)
                               for index, sign in ((244+i, 1), (240, 1), (228, -1)))
                           for shift in (0, 16))
                check(point == (label, *xy), (level, i))
        bad = bytearray(bits)
        bad[4] ^= 1
        check(wire.decode(bad) is None, "checksum")
    print("136 areas,", active, "guiding frames,", targets, "targets verified")


if __name__ == "__main__":
    verify_archives()
    replay()
