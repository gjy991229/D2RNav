"""Convert the existing 3.1.0 Chinese Full data into the 95039 BIN payload."""

import csv
import json
import struct
import zipfile
from hashlib import sha256
from pathlib import Path

from tools.bin_full.ui import units

ASSETS = Path(__file__).resolve().parent / "assets"
COMMON = Path(__file__).resolve().parents[2] / "scripts/wayfinder/assets/common.zip"
PREFIX = "D2RNav/D2RNav.mpq/"
SHADERS = "data/hd/shaders/"
PARTICLES = "data/hd/vfx/particles/missiles/prismradius/"
EXCEL = "data/global/excel/"
UNIT_SETTINGS = "data/hd/global/excel/translation_settings.json"
BOUND_OVERLAY = "data/hd/overlays/warlock/warlockdemontorso.json"
# Union of cmon1..cmon4 in both 95039 levels.txt banks. Killable and Idle
# alone would misclassify ambient critters and real targets respectively.
CRITTERS = frozenset(("bat", "bug", "bunny", "chicken", "larva", "minispider",
                      "parrot", "rat", "scorpion", "snake"))
AFFIX_SKILLS = frozenset(("praffix", "primmune", "nwflags", "nwresist"))
# Preserve numeric slots 742..762. Only the retired sr* detector used these
# lights. Do not match a prefix here: other mods may use unrelated xm names.
RETIRED = (
    "xmcurseyes xmstoneyes xmmultiyes xmcurseno xmstoneno xmmultino xmpurple xmsilver "
    "xmred xmcheck xmrow xmrowmid xmrowlast xmcol xmcolmid xmcollast xmdualice "
    "xmdualpoison xmcrown xmvenom xmowner"
).split()


def read_json(name):
    return json.loads((ASSETS / name).read_bytes())


def light_codes():
    with (ASSETS / "lights.csv").open(encoding="ascii", newline="") as stream:
        lights = {r["MonStatsEx"]: int(r["code"]) for r in csv.DictReader(stream)}
    if not CRITTERS.isdisjoint(lights):
        raise ValueError("Ambient critter in monster light list")
    return lights


def excel(raw, table, rules, lights, *, base, mode="full"):
    if mode != "full" and (mode not in ("stock", "position") or table not in ("monstats", "monstats2")):
        raise ValueError(f"Unexpected {table} mode: {mode}")
    # Latin-1 is a reversible byte mapping. Preserve non-ASCII cells verbatim.
    header, *lines = raw.decode("latin1").splitlines()
    columns = {name: i for i, name in enumerate(header.split("\t"))}
    rows = {line.partition("\t")[0]: line.split("\t") for line in lines}
    if len(rows) != len(lines) or any(len(r) != len(columns) for r in rows.values()):
        raise ValueError(f"Unexpected {table} layout")

    def encode():
        return ("\r\n".join([header, *("\t".join(r) for r in rows.values())]) + "\r\n").encode("latin1")

    def patch(key, changes):
        for field, value in changes.items():
            rows[key][columns[field]] = value

    # The archived 3.1 input already contains locator skills, redirected
    # models and legacy light colours. Reconstruct both stock banks in memory
    # and verify their exact CASC bytes before applying either set of changes.
    def stock_bytes():
        data = encode()
        name = ("base/" if base else "") + table
        if sha256(data).hexdigest() != rules["stock"]["sha256"][name]:
            raise ValueError(f"95039 stock table mismatch: {name}")
        return data

    if table == "monstats":
        stock = rules["stock"]
        old_links = stock["clones"] | stock["redirects"]
        links, affixes = {}, []
        link = columns["MonStatsEx"]
        slots = [columns[f"Skill{i}"] for i in range(1, 9)]
        for key, row in rows.items():
            if row[link] in old_links:
                links[key] = row[link]
                row[link] = old_links[row[link]]
            for i in slots:
                if row[i] in AFFIX_SKILLS:
                    if mode == "full" and key not in CRITTERS:
                        affixes.append((row, i, row[i:i+3]))
                elif not row[i].startswith("nwroot"):
                    continue
                row[i:i+3] = ["", "", ""]
        native = stock_bytes()
        if mode == "stock":
            return native
        for key, target in (links | rules[table]).items():
            rows[key][link] = target
        for row, i, skill in affixes:
            row[i:i+3] = skill
    elif table == "monstats2":
        stock = rules["stock"]
        clones = {}
        for key in list(rows):
            if key in stock["clones"]:
                clones[key] = stock["clones"][key], rows.pop(key)[columns["*hcIdx"]]
        colors = {key: rgb.split(",") for rgb, keys in stock["rgb"].items() for key in keys}
        # Legacy overrides used red=253. The only modified intensities were
        # four native 7→6 changes. Unmodified rows keep all original fields.
        red = columns["light-r"]
        for key, row in rows.items():
            if row[red] == "253":
                row[red:red+3] = colors.get(key, ["255"] * 3)
        for key in stock["light7"]:
            patch(key, {"Light": "7"})
        native = stock_bytes()
        if mode == "stock":
            return native
        for key, (source, index) in (clones | rules["clones"]).items():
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
    return encode()


def position_data():
    """Build only the native position, species, quality and binding inputs."""
    rules, lights, manifest = read_json("affixes.json"), light_codes(), read_json("manifest.json")
    result = {}
    with zipfile.ZipFile(ASSETS / "baseline.zip") as source, zipfile.ZipFile(ASSETS / "fixed.zip") as fixed:
        for bank in ("", "base/"):
            for table in ("monstats", "monstats2"):
                name = bank + table + ".txt"
                key = EXCEL + name
                result[key] = excel(source.read(PREFIX + key), table, rules, lights,
                                    base=bool(bank), mode="position")
        for key in (UNIT_SETTINGS, BOUND_OVERLAY):
            result[key] = fixed.read(key)
    for key, raw in result.items():
        expected = rules["positions"].get(key.removeprefix(EXCEL), manifest[key])
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f"95039 position data mismatch: {key}")
    return result


def missiles(raw):
    item = json.loads(raw)
    item = {k: v for k, v in item.items() if not k.startswith("nwroot")}
    for key in RETIRED:
        if item[key] == key:
            item[key] = "null"  # Stock 95039 UnitDefinition, with no signal light.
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
    lights = light_codes()
    with (
        zipfile.ZipFile(ASSETS / "fixed.zip") as fixed,
        zipfile.ZipFile(COMMON) as common,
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
                if key.startswith(EXCEL) and not key.endswith("/itemstatcost.txt"):
                    raw = excel(raw, Path(key).stem, rules, lights, base="/base/" in key)
                elif key == "data/hd/missiles/missiles.json":
                    raw = missiles(raw)
                elif key in (PARTICLES + "pr0.particles", PARTICLES + "pr2.particles"):
                    raw = particle(raw, 65 if key.endswith("pr0.particles") else 129)
                elif key in units.FILES:
                    raw = units.widen(raw)
                if sha256(raw).hexdigest() != digest:
                    raise ValueError(f"95039 data mismatch: {key}")
            yield key, raw
