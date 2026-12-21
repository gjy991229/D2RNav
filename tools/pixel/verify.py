"""Audit all twelve staged ZIPs against the release inputs and the verified Map build."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
from zipfile import ZipFile

from tools.bin_full.ui.build import code, variant_start
from tools.display.grid_link import chunks
from tools.pixel.profiles import LANGUAGES, MODES, read, source
from tools.pixel.release import (
    COMPUTE, DEFAULT_OUT, PREFIX, SHADERS, SHARED, UI_NAME, VERSION, files_for, tree_hash,
)

# Bright-ring Map with ordinary cow history and live-only elite markers.
REFERENCE = {
    "vs_ui_v.bin": "00212d8adcc1f8a30fa4fe3228c6906109686bd52a3fbb5f2fe98a947fcc3325",
    "ps_global_attenuation_p.bin": "b0e5c9776a28c7d5916d977fe19cf03958f2bc8fc26517a0aaf6fc8448f1586e",
    "cs_light_bin_c.bin": "d05499c53bedb196090b77fe06fcb149343004b3e38be400dfc2b2ea38d4866c",
    "cs_light_grid_c.bin": "02a620a0f398768cab9b39661f124d6c1355a78bff3d9c78b708acdb3999cc02",
    "ps_ui_p.bin": "2d12908b9750800f88dc74ca2efc85887af1e8900e39bd61b8b21a097c117774",
}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def verify(out):
    work = out / "shaders"
    folder = out / "packages"
    manifest = json.loads(read(folder / "manifest.json"))
    require(manifest["version"] == VERSION and manifest["mod"] == "D2RNav", "Wrong release")
    items = manifest["packages"]
    require(len(items) == len(LANGUAGES) * len(MODES), "Incomplete release")
    names = {f"D2RNav-{VERSION}-{lang}-{mode}.zip" for lang in LANGUAGES for mode in MODES}
    require(names == {p.name for p in folder.glob("*.zip")}, "Stale or missing archive")
    expected_checksums = "".join(f"{p['sha256']}  {p['file']}\n" for p in items)
    require(read(folder / "SHA256SUMS") == expected_checksums, "Checksum list mismatch")
    binaries = set()
    for item in items:
        lang, mode = item["language"], item["mode"]
        name = f"D2RNav-{VERSION}-{lang}-{mode}.zip"
        require(item["file"] == name and name in names, "Unexpected or duplicate profile")
        names.remove(name)
        path = folder / name
        require(sha256(path.read_bytes()).hexdigest() == item["sha256"], name)
        require(read(work / lang / mode / "ui.hlsl") == source(lang, mode)[0], "Stale UI source")
        expected = files_for(work, lang, mode)
        require(tree_hash(expected) == item["tree"], "Tree mismatch " + name)
        with ZipFile(path) as z:
            require(z.namelist() == [PREFIX + k for k in sorted(expected)], "ZIP entries " + name)
            for key, data in expected.items():
                require(z.read(PREFIX + key) == data, name + "/" + key)
        for shader in (*COMPUTE, *SHARED, UI_NAME):
            data = expected[SHADERS + shader]
            if lang == "zhCN" and mode == "Map":
                require(sha256(data).hexdigest() == REFERENCE[shader], "Map drift " + shader)
            if shader == "vs_ui_v.bin":
                masks = struct.unpack_from("<5Q", data, variant_start(data, 0) + 44)
                require(masks == (0, 0, 0, 0, 1), "Unexpected vertex resources")
            if shader == UI_NAME:
                require(struct.unpack_from("<I", data, data.index(b"PRM[PRM[") + 8)[0] == 7, name)
                for index in range(7):
                    require(b"DXIL" in dict(chunks(code(data, index))), name)
                binaries.add(sha256(data).digest())
        print(name, len(expected), item["tree"][:12])
        del expected
    require(len(binaries) == len(items), "Duplicated UI permutations")
    return manifest


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, default=DEFAULT_OUT)
    verify(cli.parse_args().out)
