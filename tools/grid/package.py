import hashlib
import io
import json
import subprocess
import zipfile

from scripts.wayfinder.mod_metadata import BUILD_BYTES, BUILD_FILE

from .build import nav, out, root
from .graphics import L, release
from .hud import hud, original
from .prepare import OBSOLETE


def player_lights(files):
    # Restore stock dependencies, including any native effects that use the
    # same textures as the carrier. Monster detection still needs the light.
    players = [k for k in files if k.startswith("data/hd/character/player/")]
    if len(players) != 8:
        raise ValueError(f"Expected 8 player definitions, got {len(players)}")
    for key in players:
        files[key] = nav.player_marker(
            files[key], key, original_bytes=original(key.removeprefix("data/"))
        )


def payload(path):
    with zipfile.ZipFile(path) as z:
        return {
            "/".join(n.split("/")[3:]): z.read(n)
            for n in z.namelist()
            if not n.endswith("/") and n.split("/", 3)[-1] not in OBSOLETE
        }


def navigation_assets():
    # The v2 package is no longer in the current release directory.
    raw = subprocess.check_output(
        ["git", "show", "eb88d12:packages/D2RNavEdge.zip"], cwd=root
    )
    n = payload(io.BytesIO(raw))
    n.pop("data/hd/shaders/ps_transparent_resolve.bin")
    return n


def assemble():
    m = payload(release / "MonsterWatchMap.zip")
    n = navigation_assets()
    sh = "data/hd/shaders/"
    grid = sh + "cs_light_grid_c.bin"
    assert {k for k in n.keys() & m.keys() if m[k] != n[k]} == {
        "modinfo.json",
        grid,
        sh + "cs_light_bin_c.bin",
    }
    n.update(m)
    n[BUILD_FILE] = BUILD_BYTES
    player_lights(n)
    for i in (0, 1, 2, 4):
        src = f'"radius":{148 + i}.625'.encode()
        hits = [k for k, v in m.items() if k.endswith(".json") and src in v]
        assert len(hits) == 1
        k = hits[0]
        n[k] = n[k].replace(src, f'"radius":{515 + i}.625'.encode())
    from .source_gate import gated_assets

    gated_assets(n)
    source = n[grid]
    stats = {}
    common = n

    hud()
    for mode in ("Full", "Map", "Head", "Feet"):
        n = common.copy()
        name = "NavWatch" + mode + "Load"
        code = (
            out / ("direct.dxil" if mode in ("Head", "Feet") else "cached.dxil")
        ).read_bytes()
        n[grid], total = L.repack(source, lambda old, i, code=code: code)
        assert total == 1 and L.part(n[grid], 0) == code
        if mode == "Full":
            n[sh + "ps_ui_p.bin"] = (release / "full.bin").read_bytes()
            n["data/global/ui/layouts/hudpanelhd.json"] = (
                out / "hud/hudpanelhd.json"
            ).read_bytes()
            for suffix in ("", ".lowend"):
                sprite = f"navwatch_full{suffix}.sprite"
                n["data/hd/global/ui/panel/hud_02/" + sprite] = (
                    out / "hud" / sprite
                ).read_bytes()
        else:
            n[sh + L.COMPOSE] = (out / mode / L.COMPOSE).read_bytes()
        n["modinfo.json"] = json.dumps({"name": name}).encode()
        # D2R expects the .mpq suffix even for an unpacked mod directory.
        folder = out / "load/mods" / name / (name + ".mpq")
        if folder.exists():
            extra = {
                f.relative_to(folder).as_posix()
                for f in folder.rglob("*")
                if f.is_file()
            } - n.keys()
            if extra:
                raise ValueError(f"Unexpected files in {folder}: {extra}")
        digest = hashlib.sha256()
        for key, value in sorted(n.items()):
            dest = folder / key
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(value)
            assert dest.read_bytes() == value
            digest.update(key.encode() + b"\0" + hashlib.sha256(value).digest())
        stats[name] = {
            "files": len(n),
            "bytes": sum(map(len, n.values())),
            "sha256": digest.hexdigest(),
        }
        print(name, stats[name])
    (out / "load/manifest.json").write_text(json.dumps({"packages": stats}, indent=2))


if __name__ == "__main__":
    assemble()
