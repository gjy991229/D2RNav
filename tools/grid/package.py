import hashlib
import json
import struct
import zipfile

from .build import out, root
from .graphics import L, release


def hide(native, i):
    # Clip the signal quad in the existing VS. No replacement billboard PS needed.
    if struct.pack("<f", -29312.0) not in native:
        return native
    v, d, ops = L.sp.parts(native)
    marker = next(x for x in ops if L.fp(-29312.0) in x)
    pos = next(x for x in ops if x[1:3] == [0x1020F2, 0])
    j = ops.index(pos)
    assert pos[0] == 0x5000036 and marker[3] == 0x10003A
    assert ops[j - 7][0] & 2047 == 31 and ops[j - 1][0] & 2047 == 21
    assert any(L.fp(908.0) in x for x in ops[j - 7 : j])
    ops.remove(marker)
    ops[j - 7 : j + 1] = [
        [
            0xC000037,
            *pos[1:3],
            *marker[3:5],
            0x4002,
            0,
            0,
            L.fp(2.0),
            L.fp(1.0),
            *pos[3:],
        ]
    ]
    return L.sp.replace_code(native, v, d, ops)


def payload(path):
    with zipfile.ZipFile(path) as z:
        return {
            "/".join(n.split("/")[3:]): z.read(n)
            for n in z.namelist()
            if not n.endswith("/")
        }


def assemble():
    m = payload(release / "MonsterWatchMap.zip")
    n = payload(root / "packages/D2RNavEdge.zip")
    sh = "data/hd/shaders/"
    grid = sh + "cs_light_grid_c.bin"
    assert {k for k in n.keys() & m.keys() if m[k] != n[k]} == {
        "modinfo.json",
        grid,
        sh + "cs_light_bin_c.bin",
    }
    n.pop(sh + "ps_transparent_resolve.bin")
    n.update(m)
    n.pop(sh + "ps_popcorn_uber_billboard_p.bin")
    vs = sh + "vs_popcorn_uber_billboard_v.bin"
    n[vs], count = L.repack(n[vs], hide)
    assert count == 32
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
    from .hud import hud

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
        n["modinfo.json"] = json.dumps({"name": name, "savepath": "../"}).encode()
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
