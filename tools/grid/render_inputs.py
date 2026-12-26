"""Detect stale renderer templates before packaging or a source-tree export."""

from hashlib import sha256
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
# The native blobs and assembler are already hash-pinned by the builders.
# Include generated tables and font banks as well as their runtime consumers.
INPUTS = (
    "config/*.json", "config/locales/sgCN.json",
    "tools/display/locales/enUS.json", "tools/display/locales/koKR.json",
    "scripts/wayfinder/assets/common.zip", "scripts/wayfinder/display.hlsli",
    "scripts/wayfinder/mod_metadata.py", "scripts/wayfinder/core/build.py",
    "scripts/wayfinder/core/*.hlsli", "scripts/wayfinder/core/map/*.hlsli",
    "scripts/wayfinder/core/seed/*.hlsli", "scripts/wayfinder/core/navigation.py",
    "scripts/wayfinder/core/captions.py", "scripts/wayfinder/core/link.py",
    "scripts/wayfinder/core/shad.py", "tools/bin_full/assets/*",
    "tools/bin_full/build.py", "tools/bin_full/resources.py", "tools/bin_full/attenuation.py",
    "tools/bin_full/ui/units.py", "tools/bin_full/ui/build.py",
    "tools/display/d3dcompile.py", "tools/display/grid_link.py",
    "tools/bin_full/compute/**/*.hlsl*", "tools/bin_full/compute/studio.py",
    "tools/bin_full/compute/lighting.py", "tools/bin_full/compute/portable.py",
    "tools/pixel/assets/**/*", "tools/pixel/ui/*.hlsl*", "tools/pixel/attenuation.hlsl",
    "tools/pixel/compute/**/*.hlsl*", "tools/pixel/compute/build.py",
    "tools/pixel/release.py", "tools/pixel/profiles.py", "tools/grid/bundle.py",
)


def fingerprint(root=ROOT):
    files = (p for pattern in INPUTS for p in root.glob(pattern) if p.is_file())
    digest = sha256()
    for path in sorted(files, key=lambda p: p.relative_to(root).as_posix()):
        data = path.read_bytes()
        if path.suffix in (".hlsl", ".hlsli", ".json", ".py"):
            data = data.replace(b"\r\n", b"\n")
        digest.update(path.relative_to(root).as_posix().encode() + b"\0" + sha256(data).digest())
    return digest.digest()


def stamp(archive, inputs):
    # Bind the input revision to the ZIP directory as well. A copied comment
    # cannot accidentally certify a mixture of old and new compiled entries.
    digest = sha256(inputs)
    for entry in sorted(archive.infolist(), key=lambda e: e.filename):
        digest.update(entry.filename.encode() + b"\0" + entry.CRC.to_bytes(4, "little"))
    return b"D2RNav-render-v1:" + digest.hexdigest().encode("ascii")


def verify(archive, root=ROOT):
    if archive.comment != stamp(archive, fingerprint(root)):
        raise ValueError("render.zip 与当前源码或资源不一致，请运行 python -m tools.grid.bundle 重新生成")
