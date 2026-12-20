"""Build only the Wayfinder compute kernel and its scene inputs."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import struct
import subprocess
import zipfile

if __package__:
    from .link import extended_product, fuse_native
    from .basis import expected_basis
    from .navigation import targets
    from .shad import replace_permutation
else:
    from link import extended_product, fuse_native
    from basis import expected_basis
    from navigation import targets
    from shad import replace_permutation

SOURCE = Path(__file__).resolve().parent
ARTIFACTS = SOURCE.parents[2] / "artifacts"
HD = ARTIFACTS / "WayfinderHD13"
OUT = ARTIFACTS / "WayfinderCore"
MOD = HD / "mods/WayfinderHD13/WayfinderHD13.mpq"
SDK = Path("C:/Program Files (x86)/Windows Kits/10/bin/10.0.26100.0/x64")
FROZEN = {
    "manifest.json": "23477856eb07787070d7d469b54f7968d117722ea4ed8fbaa695bdce18891841",
    "native.ll": "39d4ac4ae30a70d0e1bf194d6217cc394c6c538beeba9e0ad59e3b363acc7b50",
    "shader_tool.exe": "0f88b563a9f1486e1238ce4bfce3d31771e5cfef90f6cd7b96132f2b60182dcd",
    "combined.dxil": "28e0aeb2cb0d22b0719d1ea3211a5b367b0d4c4c7e7fadc6c2aae55474bebb0c",
}


def digest(data):
    return sha256(data).hexdigest()


def checked(path, expected):
    data = path.read_bytes()
    if digest(data) != expected:
        raise ValueError(f"HD13 baseline changed: {path}")
    return data


def feature_mask(kernel):
    """Inspect the final executable, including the linked native pass."""
    if kernel[:4] != b"DXBC" or struct.unpack_from("<I", kernel, 24)[0] != len(kernel):
        raise ValueError("Invalid DXIL container")
    count, = struct.unpack_from("<I", kernel, 28)
    flags = []
    for offset in struct.unpack_from(f"<{count}I", kernel, 32):
        if kernel[offset:offset+4] == b"SFI0":
            size, value = struct.unpack_from("<IQ", kernel, offset+4)
            if size != 8:
                raise ValueError("Unexpected shader feature block")
            flags.append(value)
    if len(flags) != 1 or flags[0] & 0x8021:
        raise ValueError(f"Missing or incompatible SFI0 (FP64, double extensions, INT64): {flags}")
    return flags[0]


def compile_kernel(out=OUT, source=SOURCE, *, hd=None, defines=(), includes=(), selection=None):
    hd = HD if hd is None else hd
    out.mkdir(parents=True, exist_ok=True)
    for filename, value in FROZEN.items():
        checked(hd / filename, value)
    tables = source / "seed"
    if (tables / "basis.hlsli").read_text(encoding="utf-8") != expected_basis(tables):
        raise ValueError("Stale seed basis, regenerate with core/basis.py")
    compiler = SDK / "dxc.exe"
    nav = out / "navigation.dxil"
    text = out / "combined.ll"
    binary = out / "combined.dxil"
    flags = [f"-D{define}" for define in defines]
    (out / "nav_targets.hlsli").write_text(targets(selection=selection), encoding="ascii", newline="\n")
    for folder in (out, source, source / "map", *includes):
        flags.extend(["-I", folder])
    # Explicit control flow guards conditional RNG calls and table accesses.
    subprocess.run([compiler, "-T", "cs_6_0", "-E", "main", "-HV", "2018", "-O3",
                    "-WX", "-Wno-for-redefinition",
                    *flags, "-Fo", nav, source / "kernel.hlsl"],
                   check=True, cwd=out)
    module = subprocess.check_output([compiler, "-dumpbin", nav]).decode()
    native = (hd / "native.ll").read_text()
    combined = fuse_native(extended_product(module), native)
    text.write_text(combined, encoding="utf-8", newline="\n")
    subprocess.run([hd / "shader_tool.exe", "assemble", text, binary, SDK], check=True, cwd=out)
    final = subprocess.check_output([compiler, "-dumpbin", binary]).decode()
    if "NumThreads=(8,4,4)" not in final:
        raise ValueError("Expected 128 hardware threads per group")
    feature_mask(binary.read_bytes())
    if "binaryWithTwoOuts.i32(i32 42," not in final:
        raise ValueError("Expected a two-word UMul in the assembled shader")
    print(f"8x4x4, {binary.stat().st_size} bytes, {digest(binary.read_bytes())}")
    return binary


def replace_kernel(blob, kernel):
    return replace_permutation(blob, kernel, FROZEN["combined.dxil"])


def player_marker(raw, name, *, original_bytes=None):
    """Retain the player position source, removing the display-specific attachment."""
    doc = json.loads(raw)
    doc["entities"] = [e for e in doc["entities"] if e["name"] != "entity_wayfinder"]
    if original_bytes is None:
        original_bytes = (ARTIFACTS / "Wayfinder/original" / name).read_bytes()
    original = json.loads(original_bytes)
    # Drop the carrier and its five texture dependencies as one unit. Prove
    # that no original component or attachment was changed by the extraction.
    doc["dependencies"] = original["dependencies"]
    markers = [c for e in doc["entities"] for c in e["components"] if c.get("name") == "wayfinder_origin"]
    if (len(markers) != 1 or markers[0]["type"] != "PointLightDefinitionComponent"
            or markers[0]["radius"] != 47.625):
        raise ValueError("Missing logical player marker")
    for e in original["entities"]:
        if e["name"] == "entity_root":
            e["components"].append(markers[0])
    if doc != original:
        raise ValueError(f"Non-core change to player: {name}")
    return json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()


def package(binary, out=OUT):
    manifest = json.loads(checked(HD / "manifest.json", FROZEN["manifest.json"]))
    kernel = binary.read_bytes()
    root = out / "core"
    files = {}
    for name, expected in manifest.items():
        if not name.startswith(("data/global/dataversionbuild.txt", "data/global/tiles/",
                                "data/hd/env/preset/", "data/hd/env/special/wayfinder/",
                                "data/hd/objects/waypoint_portals/", "data/hd/character/player/",
                                "data/hd/shaders/cs_light_")):
            continue
        raw = checked(MOD / name, expected)
        if name.endswith("cs_light_bin_c.bin"):
            raw = replace_kernel(raw, kernel)
        elif name.startswith("data/hd/character/"):
            raw = player_marker(raw, name)
        if b"way_locator" in raw:
            raise ValueError(f"Unexpected graphics reference in {name}")
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        files[name] = digest(raw)
    if len(files) != 137 or {f.relative_to(root).as_posix() for f in root.rglob("*") if f.is_file()} != set(files):
        raise ValueError("Unexpected files in the core staging directory")
    metadata = dict(build=95039, abi="574601", threads=[8,4,4], baseline=FROZEN,
                    shader=digest(kernel), sfi0=hex(feature_mask(kernel)), files=files)
    archive = out / "WayfinderCore-95039.zip"
    with zipfile.ZipFile(archive, "w") as z:
        for name in sorted(files):
            # Use a stable ZIP timestamp instead of each staging file's mtime.
            z.writestr(zipfile.ZipInfo(name), (root / name).read_bytes(), zipfile.ZIP_DEFLATED)
    with zipfile.ZipFile(archive) as z:
        if {k:digest(z.read(k)) for k in z.namelist()} != files:
            raise ValueError("Archive verification failed")
    metadata["archive"] = digest(archive.read_bytes())
    (out / "manifest.json").write_text(json.dumps(metadata,indent=2)+"\n")
    print(f"Core resources: {len(files)} files, {archive}")
    return root


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compute-only",action="store_true")
    args = parser.parse_args()
    dxil = compile_kernel()
    if not args.compute_only:
        package(dxil)
