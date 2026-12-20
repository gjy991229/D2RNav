"""Convert the existing 3.1.0 Chinese Full data into the 95039 BIN payload."""

import csv
import json
import struct
import zipfile
from hashlib import sha256
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / "assets"
PREFIX = "D2RNav/D2RNav.mpq/"
SHADERS = "data/hd/shaders/"
PARTICLES = "data/hd/vfx/particles/missiles/prismradius/"


def read_json(name):
    return json.loads((ASSETS / name).read_bytes())


def excel(raw, table, rules, lights, *, base):
    # Latin-1 is a reversible byte mapping. Preserve non-ASCII cells verbatim.
    header, *lines = raw.decode("latin1").splitlines()
    columns = header.split("\t")
    rows = {line.partition("\t")[0]: line.split("\t") for line in lines}
    if len(rows) != len(lines) or any(len(r) != len(columns) for r in rows.values()):
        raise ValueError(f"Unexpected {table} layout")

    def patch(key, changes):
        for field, value in changes.items():
            rows[key][columns.index(field)] = value

    if table == "monstats":
        for key, row in rows.items():
            for i in range(1, 9):
                if row[columns.index(f"Skill{i}")].startswith("nwroot"):
                    patch(key, {f"Skill{i}": "", f"Sk{i}mode": "", f"Sk{i}lvl": ""})
        for key, target in rules[table].items():
            patch(key, {"MonStatsEx": target})
    elif table == "monstats2":
        for key, (source, index) in rules["clones"].items():
            rows[key] = rows[source].copy()
            patch(key, {"Id": key, "*hcIdx": index})
        for key, code in lights.items():
            if base and key in rules["main_only"]:
                continue
            # Clean encodes actor type and binding eligibility as one colour.
            y, x = divmod(code, 14)
            patch(key, {"Light": "17", "light-r": str(15 + 17*x),
                        "light-g": "251", "light-b": str(17 + 18*y)})
    else:
        for key in list(rows):
            if key.startswith("nwroot") or (table == "states" and key == "nwtrace"):
                del rows[key]
        for key, changes in rules[table].items():
            patch(key, changes)
    return ("\r\n".join([header, *("\t".join(r) for r in rows.values())]) + "\r\n").encode("latin1")


def entity(raw, *, player):
    item = json.loads(raw)
    if player:
        # Remove only the appended locator. Warlock uses Black.texture itself.
        deps = item["dependencies"]
        if (item["entities"][-1]["name"] != "entity_wayfinder"
                or not deps["particles"][-1]["path"].endswith("/wayfinder.particles")
                or not deps["textures"][-4]["path"].endswith("/automap_payload_signature.texture")):
            raise ValueError("Unexpected player locator")
        item["entities"].pop()
        deps["particles"].pop()
        del deps["textures"][-5:]
    else:
        item = {k: v for k, v in item.items() if not k.startswith("nwroot")}
        for key in ("prafhi", "nwfah"):
            item[key] = "praflo"
        for key in ("primhi", "primaura", "nwimh", "nwima"):
            item[key] = "primlo"
    return json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode()


def particle(raw, high):
    radius = struct.Struct("<8f")
    offset = 330446
    if radius.unpack_from(raw, offset) != (33.0,) * 8:
        raise ValueError("Unexpected 3.1.0 particle radius range")
    result = bytearray(raw)
    radius.pack_into(result, offset, *([high] * 8))
    return bytes(result)


def data(archive):
    """Use pinned inputs, never a previously generated distribution as a build dependency."""
    rules = read_json("affixes.json")
    with (ASSETS / "lights.csv").open(encoding="ascii", newline="") as stream:
        lights = {r["MonStatsEx"]: int(r["code"]) for r in csv.DictReader(stream)}
    common_path = ASSETS.parents[2] / "scripts/wayfinder/assets/common.zip"
    with (
        zipfile.ZipFile(ASSETS / "fixed.zip") as fixed,
        zipfile.ZipFile(common_path) as common,
        zipfile.ZipFile(archive) as source,
    ):
        fixed_keys = set(fixed.namelist())
        for key, digest in read_json("manifest.json").items():
            if not key.startswith("data/") or key.startswith(SHADERS):
                continue
            if key in fixed_keys:
                raw = fixed.read(key)
            elif key in common.NameToInfo:
                raw = common.read(key)
            else:
                raw = source.read(PREFIX + key)
            if sha256(raw).hexdigest() != digest:
                if key.startswith("data/global/excel/") and not key.endswith("/itemstatcost.txt"):
                    raw = excel(raw, Path(key).stem, rules, lights, base="/base/" in key)
                elif key.startswith("data/hd/character/player/"):
                    raw = entity(raw, player=True)
                elif key == "data/hd/missiles/missiles.json":
                    raw = entity(raw, player=False)
                elif key in (PARTICLES + "pr0.particles", PARTICLES + "pr2.particles"):
                    raw = particle(raw, 65 if key.endswith("pr0.particles") else 129)
                if sha256(raw).hexdigest() != digest:
                    raise ValueError(f"95039 data mismatch: {key}")
            yield key, raw
