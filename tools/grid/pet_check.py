"""Check packaged per-unit gates and replay their expected output, without a game process."""

import json
import struct
import subprocess

from .build import out
from .graphics import L, release
from .prepare import OBSOLETE
from .source_gate import GATE, SKILLS, dump, name, table


def check_assets():
    base = out / "load/mods/NavWatchFullLoad/NavWatchFullLoad.mpq/data"
    tags = json.loads((out / "source/actors.json").read_bytes())
    actors = json.loads((base / "hd/character/monsters.json").read_bytes())
    missiles = json.loads((base / "hd/missiles/missiles.json").read_bytes())
    assert not (base / "hd/overlays/warlock/warlockdemontorso.json").exists()
    from .package import payload

    original = payload(release / "MonsterWatchMap.zip")
    old = json.loads(original["data/hd/character/monsters.json"])
    from .hud import original as stock

    assert all(not (base.parent / key).exists() for key in OBSOLETE)
    players = list((base / "hd/character/player").glob("*.json"))
    assert len(players) == 8
    for path in players:
        player = json.loads(path.read_bytes())
        (root,) = [e for e in player["entities"] if e["name"] == "entity_root"]
        lamp = root["components"].pop()
        assert lamp["type"] == "PointLightDefinitionComponent"
        assert lamp["name"] == "wayfinder_origin" and lamp["radius"] == 47.625
        assert player == json.loads(stock("hd/character/player/" + path.name))

    stock_actors = json.loads(stock("hd/character/monsters.json"))
    assert actors.keys() == old.keys() == stock_actors.keys()
    shared = {v for k, v in old.items() if k not in tags}
    live = "hd/vfx/particles/env/monsterwatch_live/"
    refs = {
        c["filename"]
        for path in (base / "hd/character/enemy").glob("*.json")
        for e in json.loads(path.read_bytes())["entities"]
        for c in e["components"]
        if c.get("name") == "mw_signal_vfx"
    }
    assert refs == {"data/" + live + p.name for p in (base / live).glob("*.particles")}
    assert len(refs) == 61
    stock_models = {}
    for key, model in old.items():
        if key in tags:
            src = json.loads(original[f"data/hd/character/enemy/{model}.json"])
            (node,) = [e for e in src["entities"] if e["name"] == "mw_signal"]
            (signal,) = [c["filename"] for c in node["components"] if "filename" in c]
            assert signal.endswith(f"/live_{tags[key]:02d}.particles")
            src["entities"].remove(node)
            src["dependencies"]["particles"].remove({"path": signal})
            native = stock_actors[key]
            if native not in stock_models:
                stock_models[native] = stock(f"hd/character/enemy/{native}.json")
            path = base / f"hd/character/enemy/{actors[key]}.json"
            assert actors[key] not in shared
            if native in shared:
                assert path.read_bytes() == stock_models[native]
            else:
                assert actors[key] == native and not path.exists()
            assert dump(src) == stock_models[native]
        else:
            assert actors[key] == model
            path = "hd/character/enemy/" + model + ".json"
            if "data/" + path in original:
                assert original["data/" + path] == (base / path).read_bytes()
    radii = {}
    for bank in ["", "base/"]:

        def rows(key, bank=bank):
            return table((base / "global/excel" / bank / (key + ".txt")).read_bytes())

        skills = {r["skill"]: r for r in rows("skills")}
        states = {r["state"]: r for r in rows("states")}
        defs = {r["Missile"]: r for r in rows("missiles")}
        oldrows = table(original["data/global/excel/" + bank + "monstats.txt"])
        for row, prior in zip(rows("monstats"), oldrows, strict=True):
            key = row["Id"]
            if key not in tags:
                assert row == prior
                continue
            tag = tags[key]
            signals = set()
            for i in range(1, 9):
                oldskill = prior[f"Skill{i}"]
                skill = row[f"Skill{i}"]
                if skill == oldskill:
                    continue
                assert skill == SKILLS.get(oldskill, name(tag))
                assert not oldskill or oldskill in SKILLS
                signals.add(skill)
                r = skills[skill]
                assert r["cltcalc1"] == GATE
                assert states[r["passivestate"]]["cltactivefunc"] == "87"
                for ch in "abc":
                    k = r["cltmissile" + ch]
                    assert defs[k]["pCltDoFunc"] == "1" and not defs[k]["pSrvDoFunc"]
                    assert (base / "hd/missiles" / (missiles[k] + ".json")).is_file()
                    if oldskill:
                        assert skill in defs[k]["Radius"]
                        assert (
                            r["cltcalc2"] == skills[oldskill]["cltcalc2"]
                            and r["cltcalc3"] == skills[oldskill]["cltcalc3"]
                        )
                    else:
                        assert k == name(tag)
                        obj = json.loads(
                            (base / "hd/missiles" / (k + ".json")).read_bytes()
                        )
                        (radius,) = [
                            c["radius"]
                            for e in obj["entities"]
                            for c in e["components"]
                            if c["type"] == "PointLightDefinitionComponent"
                        ]
                        assert radius == 1.751953125 + tag / 256
                        radii[tag] = radius
            assert signals == {*SKILLS.values(), name(tag)}
    return radii


def verify_pets():
    radii = check_assets()
    assert len(radii) == 33
    test = []
    for r in radii.values():
        for elite in (False, True):
            for index in range(10):
                # Enemy signals remain present even when the old torso marker
                # is exactly coincident. No bound actor signal is injected.
                lamps = [(0, 0, 47.625), (6, 0, r)]
                if elite:
                    lamps.extend([(6, 0, 324.625), (6, 0, 389.625)])
                if index:
                    lamps.append((6 + (index - 1) * 0.3, 0, 518.625))
                test.append(
                    struct.pack(
                        "<II3f", int(index == 0), len(lamps), 1001, 1001, 441.94
                    )
                    + b"".join(
                        struct.pack("<3f", x + 1001, z + 1001, a) for x, z, a in lamps
                    )
                )
    for variant in ["Full", "Head"]:
        mod = "NavWatch" + variant + "Load"
        code = L.part(
            (
                out
                / "load/mods"
                / mod
                / (mod + ".mpq")
                / "data/hd/shaders/cs_light_grid_c.bin"
            ).read_bytes(),
            0,
        )
        packet = (
            struct.pack("<5QI", 240, 256, 0, 0, 0x140C, len(code))
            + code
            + struct.pack("<I", len(test))
            + b"".join(test)
        )
        for adapter in (0, 1):
            result = subprocess.check_output(
                [out / "nav_replay.exe", "--replay", str(adapter)],
                input=packet,
                timeout=240,
            )
            rows = list(struct.iter_unpack("<1185Id", result))
            assert len(rows) == len(test)
            for i, row in enumerate(rows):
                assert row[0] + row[1] == 1 and row[111] == 0x4D570402
                ref = rows[i - i % 10]
                assert (
                    row[:3] == ref[:3]
                    and row[16:80] == ref[16:80]
                    and row[112:896] == ref[112:896]
                ), (i, row[:4], ref[:4])
            print(variant, adapter, len(rows), "enemy controls OK")


if __name__ == "__main__":
    verify_pets()
