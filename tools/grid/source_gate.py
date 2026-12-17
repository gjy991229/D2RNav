"""Move bindable monsters' custom lights behind a per-unit client skill check."""

import csv
import io
import json
import re

from .build import out
from .hud import original

# Client callback 87 tests this expression on every update before spawning.
# The live interpretation of STAT_ALIGNMENT after Bind Demon needs a game check.
GATE = "2*(stat('alignment'.accr)<2)*(stat('hitpoints'.accr)>0)"
SKILLS = {"praffix": "nwflags", "primmune": "nwresist"}
MODS = {
    "praflo": "nwfal",
    "prafhi": "nwfah",
    "primlo": "nwiml",
    "primhi": "nwimh",
    "primaura": "nwima",
}


def table(blob):
    return list(
        csv.DictReader(
            io.StringIO(blob.decode("latin1")), delimiter="\t", quoting=csv.QUOTE_NONE
        )
    )


def encode(rows):
    return (
        "\r\n".join(["\t".join(rows[0])] + ["\t".join(r.values()) for r in rows])
        + "\r\n"
    ).encode("latin1")


def dump(v):
    return json.dumps(v, separators=(",", ":")).encode()


def name(tag):
    return "nwroot" + chr(97 + tag // 26) + chr(97 + tag % 26)


def add(rows, row, field="*ID"):
    row[field] = str(int(rows[-1][field]) + 1)
    assert list(row) == list(rows[0])
    rows.append(row)


def gated_assets(files):
    pet = table(original("global/excel/monpet.txt"))
    supers = {
        r["Superunique"]: r["Class"]
        for r in table(original("global/excel/superuniques.txt"))
    }
    bindings = [r["monster"] for r in pet if r["BoundStat1"]]
    selection = {supers.get(k, k) for k in bindings}
    assert len(bindings) == 171 and len(selection) == 151
    files.pop("data/hd/overlays/warlock/warlockdemontorso.json")
    index = "data/hd/character/monsters.json"
    aliases = json.loads(files[index])
    shared = {v for k, v in aliases.items() if k not in selection}
    tag_by_model = {}
    for model in sorted({aliases[i] for i in selection}):
        key = f"data/hd/character/enemy/{model}.json"
        obj = json.loads(files[key])
        (node,) = [n for n in obj["entities"] if n["name"] == "mw_signal"]
        (path,) = [
            c["filename"] for c in node["components"] if c["name"] == "mw_signal_vfx"
        ]
        tag_by_model[model] = int(re.search(r"live_(\d+)\.particles$", path)[1])
        obj["entities"].remove(node)
        deps = obj["dependencies"]["particles"]
        deps[:] = [d for d in deps if d["path"] != path]
        if model in shared:
            key = f"data/hd/character/enemy/nw_{model}.json"
            assert key not in files
        files[key] = dump(obj)
    tags = {i: tag_by_model[aliases[i]] for i in selection}
    assert len(set(tags.values())) == 33
    for i in tags:
        if aliases[i] in shared:
            aliases[i] = "nw_" + aliases[i]
    files[index] = dump(aliases)
    # No original actor light on the selected aliases. Only the gated client
    # missile can emit their live code. Other consumers keep their original mesh.
    for actor, tag in tags.items():
        assert (
            b"mw_signal"
            not in files["data/hd/character/enemy/" + aliases[actor] + ".json"]
        )
    for actor in ["warbighead", "warputriddefiler", "wargoatman"]:
        assert b"mw_signal" not in files.get(
            "data/hd/character/enemy/" + aliases[actor] + ".json", b""
        )
    mp = "data/hd/missiles/"
    ids = json.loads(files[mp + "missiles.json"])
    for old, new in MODS.items():
        ids[new] = ids[old]
    for tag in sorted(set(tags.values())):
        k = name(tag)
        missile = json.loads(files[mp + "xmowner.json"])
        missile["name"] = k
        (light,) = [
            c
            for e in missile["entities"]
            for c in e["components"]
            if c["type"] == "PointLightDefinitionComponent"
        ]
        light.update(radius=1.751953125 + tag / 256, power=0.002)
        assert k not in ids
        ids[k] = k
        files[mp + k + ".json"] = dump(missile)
    files[mp + "missiles.json"] = dump(ids)
    for bank in ("", "base/"):
        prefix = "data/global/excel/" + bank
        keys = ["skills", "states", "missiles", "monstats"]
        arrays = [table(files[prefix + k + ".txt"]) for k in keys]
        for k, rows in zip(keys, arrays, strict=True):
            assert files[prefix + k + ".txt"] == encode(rows)
        skills, states, missiles, mon = arrays
        skill = {r["skill"]: r for r in skills}
        mis = {r["Missile"]: r for r in missiles}
        passive = next(r for r in states if r["state"] == "praffix")
        for key in ["nwtrace", *SKILLS.values()]:
            add(states, dict(passive, state=key))
        assert int(states[-1]["*ID"]) < 256
        for old, new in MODS.items():
            row = dict(mis[old], Missile=new)
            for src, dest in SKILLS.items():
                row["Radius"] = row["Radius"].replace(src, dest)
            add(missiles, row)
        for old, new in SKILLS.items():
            row = dict(
                skill[old], skill=new, passivestate=new, aurastate=new, cltcalc1=GATE
            )
            for c in "abc":
                row["cltmissile" + c] = MODS[row["cltmissile" + c]]
            add(skills, row, "*Id")
        # One mutually exclusive trace skill per visual tag. The shared state
        # is local to each unit and each selected unit receives exactly one.
        for tag in sorted(set(tags.values())):
            key = name(tag)
            add(missiles, dict(mis["xmowner"], Missile=key))
            add(
                skills,
                dict(
                    skill["praffix"],
                    skill=key,
                    passivestate="nwtrace",
                    aurastate="nwtrace",
                    passivecalc1="1",
                    cltcalc1=GATE,
                    cltcalc2="1",
                    cltcalc3="1",
                    calc1="",
                    cltmissilea=key,
                    cltmissileb=key,
                    cltmissilec=key,
                ),
                "*Id",
            )
        found = set()
        for row in mon:
            actor = row["Id"]
            if actor not in tags:
                continue
            found.add(actor)
            slots = [n for n in range(1, 9) if row["Skill" + str(n)] in SKILLS]
            assert len(slots) == 2
            for slot in slots:
                k = f"Skill{slot}"
                row[k] = SKILLS[row[k]]
            n = next(j for j in range(1, 9) if not row[f"Skill{j}"])
            assert not row[f"Sk{n}mode"] and row[f"Sk{n}lvl"] in ("", "0")
            row[f"Skill{n}"] = name(tags[actor])
            row[f"Sk{n}mode"] = "NU"
            row[f"Sk{n}lvl"] = "1"
        assert found == selection
        for k, a in zip(keys, arrays, strict=True):
            files[prefix + k + ".txt"] = encode(a)
    (out / "source").mkdir(exist_ok=True)
    (out / "source/actors.json").write_text(json.dumps(tags, indent=2, sort_keys=True))
    print(
        "Client gate",
        len(bindings),
        len(tags),
        len(tag_by_model),
        "models",
        len(set(tags.values())),
        "tags",
    )
