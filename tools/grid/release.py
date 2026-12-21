"""Build and verify deterministic loose D2RNav ZIPs in a staging directory."""

import argparse
import hashlib
import json
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.display import navwatch as nw

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT / "VERSION").read_text().strip()
OUT = ROOT / "artifacts/bin-all-95039/packages"


package_settings = nw.package_settings


def verify_archive(path, expected):
    """Recompute the exported tree hash without creating a second loose mod."""
    prefix = "D2RNav/D2RNav.mpq/"
    tree = hashlib.sha256()
    with zipfile.ZipFile(path) as z:
        files = z.namelist()
        if len(files) != len(set(files)):
            raise RuntimeError(f"Duplicate archive path in {path.name}")
        for name in sorted(files):
            if not name.startswith(prefix):
                raise RuntimeError(f"Unexpected archive path: {name}")
            entry = hashlib.sha256()
            with z.open(name) as src:
                for chunk in iter(lambda: src.read(1 << 20), b""):
                    entry.update(chunk)
            tree.update(name[len(prefix):].encode() + b"\0" + entry.digest())
        if (tree.hexdigest() != expected
                or z.read(prefix + "modinfo.json") != nw.MODINFO_BYTES
                or z.read(prefix + nw.BUILD_FILE) != nw.BUILD_BYTES):
            raise RuntimeError(path.name)


def build(profile, out=OUT):
    out = out.resolve()
    lang, mode = profile
    name = f"D2RNav-{VERSION}-{lang}-{mode}.zip"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        target, digest = nw.export(package_settings(lang, mode), tmp)
        path = Path(tmp) / name
        with zipfile.ZipFile(path, "w") as z:
            for p in sorted(target.rglob("*")):
                if p.is_file():
                    z.writestr(
                        zipfile.ZipInfo(p.relative_to(tmp).as_posix()),
                        p.read_bytes(),
                        compress_type=zipfile.ZIP_DEFLATED,
                        compresslevel=9,
                    )
        verify_archive(path, digest)
        path = path.replace(out / name)
        print(name, digest[:12], flush=True)
        return dict(
            file=name,
            language=lang,
            mode=mode,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            tree=digest,
        )


def main(out=OUT):
    """Produce only the local package matrix. The EXE has its own checksum."""
    out.mkdir(parents=True, exist_ok=True)
    profiles = [(lang, mode) for lang in nw.LANGS for mode in nw.MODES]
    with ThreadPoolExecutor(max_workers=3) as pool:
        packs = list(pool.map(lambda profile: build(profile, out), profiles))
    (out / "manifest.json").write_text(
        json.dumps(dict(version=VERSION, mod="D2RNav", packages=packs), indent=2)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (out / "SHA256SUMS").write_text(
        "".join(f"{p['sha256']}  {p['file']}\n" for p in packs),
        encoding="ascii",
        newline="\n",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    main(parser.parse_args().out)
