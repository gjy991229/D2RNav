"""Stable mod identities and the shared archive format for all D2RNav tools."""

import json
import os
import re
import sys
from uuid import uuid4
from hashlib import sha256
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
CACHE = Path(os.getenv("WF_CACHE", ROOT.parent / "D2rHub/artifacts")).resolve()
ASSETS = ROOT / "scripts/wayfinder/assets"
PACKAGES = ROOT / "packages"
BUILD = ROOT / "artifacts/build"
MODES = {"edge": "D2RNavEdge", "head": "D2RNavHead", "feet": "D2RNavFeet"}
CS = "data/hd/shaders/cs_light_bin_c.bin"
PS = "data/hd/shaders/ps_transparent_resolve.bin"
from scripts.wayfinder.mod_metadata import BUILD_BYTES, BUILD_FILE, GAME_BUILD


def version():
    value = (ROOT / "VERSION").read_text(encoding="ascii").strip()
    if not re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", value):
        raise ValueError("VERSION must contain a single X.Y.Z release number")
    return value


def selected(target):
    return tuple(MODES) if target == "all" else (target,)


def digest(data):
    return sha256(data).hexdigest()


def prefix(mode):
    name = MODES[mode]
    return f"mods/{name}/{name}.mpq/"


def read_zip(path, root=""):
    files = {}
    seen = set()
    with ZipFile(path) as z:
        for item in z.infolist():
            key = item.filename.removeprefix(root)
            if (not item.filename.startswith(root) or ":" in key or "\\" in key
                    or any(p in ("", ".", "..") for p in key.split("/"))
                    or key.casefold() in seen):
                raise ValueError(f"{path.name}: invalid or duplicate entry {item.filename!r}")
            seen.add(key.casefold())
            files[key] = z.read(item)
    return files


def write_zip(path, files, root=""):
    # Fixed order, DOS timestamp, host and attributes keep rebuilds reproducible.
    with ZipFile(path, "w") as z:
        for key in sorted(files):
            info = ZipInfo(root + key)
            info.create_system = 0
            info.external_attr = 0o644 << 16
            z.writestr(info, files[key], ZIP_DEFLATED, compresslevel=6)


def common_files():
    files = read_zip(ASSETS / "common.zip")
    if (files.get("data/global/dataversionbuild.txt") != GAME_BUILD.encode()
            or not all(p.startswith("data/") for p in files)
            or CS in files or PS in files):
        raise ValueError("Invalid common resources or game build")
    return files


def write_mod(folder, mode, common, compute, pixel):
    name = MODES[mode]
    info = json.dumps({"name": name}).encode()
    files = {**common, CS: compute, PS: pixel, "modinfo.json": info}
    files[BUILD_FILE] = BUILD_BYTES
    write_zip(folder / (name + ".zip"), files, prefix(mode))

def replace_file(source, dest):
    # Create the new file next to its destination. On Windows a rename from
    # TemporaryDirectory would retain its private access control list.
    incoming = dest.with_name(f".{dest.name}.{uuid4().hex}.tmp")
    try:
        incoming.write_bytes(source.read_bytes())
        incoming.replace(dest)
    finally:
        incoming.unlink(missing_ok=True)
