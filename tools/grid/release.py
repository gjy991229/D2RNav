"""Build and verify deterministic loose D2RNav ZIPs in a staging directory."""

import hashlib
import json
import shutil
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.display import navwatch as nw

ROOT = Path(__file__).resolve().parents[2]
VERSION = (ROOT / "VERSION").read_text().strip()
OUT = ROOT / "artifacts" / ("release-" + VERSION)


def build(profile):
    lang, mode = profile
    name = f"D2RNav-{VERSION}-{lang}-{mode}.zip"
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        target, digest = nw.export({"mode": mode, "language": lang}, tmp)
        path = OUT / name
        with zipfile.ZipFile(path, "w") as z:
            for p in sorted(target.rglob("*")):
                if p.is_file():
                    z.writestr(
                        zipfile.ZipInfo(p.relative_to(tmp).as_posix()),
                        p.read_bytes(),
                        compress_type=zipfile.ZIP_DEFLATED,
                        compresslevel=9,
                    )
        with zipfile.ZipFile(path) as z:
            z.extractall(Path(tmp) / "verify")
        folder = Path(tmp) / "verify/D2RNav/D2RNav.mpq"
        if (
            nw.digest(folder) != digest
            or json.loads((folder / "modinfo.json").read_bytes())["name"] != "D2RNav"
        ):
            raise RuntimeError(name)
        print(name, digest[:12], flush=True)
        return dict(
            file=name,
            language=lang,
            mode=mode,
            sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            tree=digest,
        )


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        packs = list(
            pool.map(build, [(lang, mode) for lang in nw.LANGS for mode in nw.MODES])
        )
    stage(packs)


def stage(packs):
    """Include the tested standalone editor and checksums beside the 12 archives."""
    exe = ROOT / "developer/D2RNavBuilder.exe"
    expected = (ROOT / "developer/SHA256SUMS").read_text().strip()
    actual = hashlib.sha256(exe.read_bytes()).hexdigest() + "  " + exe.name
    if actual != expected:
        raise ValueError("Editor hash mismatch")
    shutil.copyfile(exe, OUT / exe.name)
    (OUT / "manifest.json").write_text(
        json.dumps(dict(version=VERSION, mod="D2RNav", packages=packs), indent=2)
        + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (OUT / "SHA256SUMS").write_text(
        "".join(f"{p['sha256']}  {p['file']}\n" for p in packs) + actual + "\n",
        encoding="ascii",
        newline="\n",
    )


if __name__ == "__main__":
    main()
