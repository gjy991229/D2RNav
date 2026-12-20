"""Build the Full 95039 BIN and Grid producers from local, checked lighting inputs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from scripts.wayfinder.core import build as core
from scripts.wayfinder.core.shad import replace_permutation
from tools.bin_full.compute import lighting

NATIVE = {
    "bin": "af43467c729c6e0bb7910c9fe5c8c3df204b75c999da63f1e9c69b270a64d23c",
    "grid": "d7b96173f730a6ff947e552c434fd7bfe4316f2972d2132a97b11624cc241847",
}
FILTERS = {
    "bin": ("filter.ll", "027cea2f3f92e68eb6feb7b441393f2c023dd0a2d26b8bfa1b1d7544bb44fea5"),
    "grid": ("f.ll", "465adf108ba1db659c06821de6d8da4333f099d7168110282c1573c4094b150c"),
}
BINDINGS = {"bin": (3, 0x120, 0, 0, 0x1008), "grid": (0xF0, 0x100, 0, 0, 0x40C)}
LIGHT_BUFFERS = (1 << 10) | (1 << 12)


def navigation():
    """Use the tracked Wayfinder tables, map code and configured target IDs."""
    nav = HERE / "nav"
    roots = (nav, core.SOURCE, core.SOURCE / "seed", core.SOURCE / "map", core.SOURCE.parent)

    def expand(text):
        def include(match):
            name = match[1]
            if name == "nav_targets.hlsli":
                return core.targets()
            for directory in roots:
                path = directory / name
                if path.is_file():
                    return expand(path.read_text(encoding="utf-8"))
            raise FileNotFoundError(name)

        return re.sub(r'^#include "([^"]+)"', include, text, flags=re.M)

    body = expand((nav / "nav.hlsli").read_text(encoding="utf-8"))
    # DXC 26100 retains the noinline helper only in global scope. The DXIL
    # pass below replaces it with the high half of UMul before inlining.
    (helper,) = re.findall(r"\[noinline\] uint hiProduct\(.*?\n\}", body, re.S)
    body = body.replace(helper, "").replace("uint hiProduct(uint a,uint b);", "")
    return helper + "\n" + body


def link_bin(raw, native, *, nav_only=False):
    ir = core.extended_product(raw)
    # The M and N branches run in separate groups. Share storage so the
    # linked program fits in 32 KiB even though the individual arrays do not.
    lookup = re.search(r'^(@"[^"]*\?lookup[^"]*") = .*global \[4608 x i32\].*$', ir, re.M)
    arena = re.search(r'^(@"[^"]*\?arena[^"]*") = .*global \[5120 x i32\]', ir, re.M)
    if nav_only:
        lighting.require(lookup and "@monster@@" not in ir, "Unexpected monster code in navigation")
        return lighting.link_bin(ir, native, nav_only=True)
    lighting.require(lookup and arena, "Unexpected navigation or monster scratch layout")
    ir = ir.replace(lookup[0], "").replace(lookup[1], arena[1])
    ir = ir.replace("[4608 x i32]", "[5120 x i32]")
    return lighting.link_bin(ir, native)


def shared_bytes(ir):
    total = 0
    for decl in re.findall(r"^@.*?addrspace\(3\) global (.*?), align", ir, re.M):
        match = re.fullmatch(r"(?:\[(\d+) x )?(?:i32|float)\]?", decl.removesuffix(" undef"))
        lighting.require(match, f"Unknown groupshared type {decl}")
        total += 4 * int(match[1] or 1)
    return total


def envelope(stage, stock, code, *, extra_buffers=LIGHT_BUFFERS):
    table = stock.index(b"PRM[PRM[")
    pos = table + sum(struct.unpack_from("<I4xI", stock, table + 20))
    blob = bytearray(replace_permutation(stock, code, sha256(stock[pos + 92 :]).hexdigest()))
    initial = BINDINGS[stage]
    lighting.require(struct.unpack_from("<5Q", blob, pos + 44) == initial, "Unexpected SHAD")
    struct.pack_into("<Q", blob, pos + 76, initial[4] | extra_buffers)
    return blob


def stage_ir(stage, native, sdk, work, *, nav_only=False, template=False):
    dxc = sdk / "dxc.exe"
    args = [dxc, "-T", "cs_6_0", "-E", "main", "-HV", "2021", "-O3", "-WX"]
    source = HERE / "monster/grid.hlsl"
    if stage == "bin":
        source = work / "producer.hlsl"
        program = (HERE / "producer.hlsl").read_text(encoding="utf-8")
        source.write_text(
            program.replace('#include "nav/nav.hlsli"', navigation()), encoding="utf-8"
        )
        # Only the unlinked BIN exceeds the shared-memory budget.
        args.extend(["-Vd", "-I", HERE])
        if nav_only:
            args.append("-DNAV_ONLY")
        if template:
            args.append("-DNAV_LAYOUT_TEMPLATE")
    raw = work / "raw.dxil"
    subprocess.run([*args, "-Fo", raw, source], cwd=work, check=True)

    original = dump(dxc, raw)
    linked = (link_bin(original, native, nav_only=nav_only) if stage == "bin"
              else lighting.link_grid(original, native))
    optimized = lighting.inline(linked, sdk)
    lighting.validate(optimized)
    return original, optimized


def dump(dxc, path):
    return subprocess.check_output([dxc, "-dumpbin", path]).decode().replace("\r", "")


def compile_stage(stage, stock, native, sdk, assembler, work, *, nav_only=False):
    output = work / f"cs_light_{stage}_c.cso"
    original, optimized = stage_ir(stage, native, sdk, work, nav_only=nav_only)
    linked = work / "linked.ll"
    linked.write_text(optimized, encoding="utf-8")
    subprocess.run([assembler, "assemble", linked, output, sdk], cwd=work, check=True)
    final = dump(sdk / "dxc.exe", output)
    lighting.validate(final)
    lighting.require(lighting.resources(final) == lighting.resources(original), "Resource mismatch")
    lighting.require("NumThreads=(8,4,4)" in final, "Unexpected group size")
    if stage == "grid":
        lighting.require(final.count("call void @dx.op.textureStore.f32(") == 8, "Grid store count")
    else:
        lighting.require(not re.search(r"cbufferLoadLegacy.*i32 %", final), "Dynamic CB address")
    shared = shared_bytes(final)
    lighting.require(0 < shared <= 32768, f"Bad shared-memory footprint: {shared}")
    code = output.read_bytes()
    blob = envelope(stage, stock, code)
    report = dict(
        sha256=sha256(blob).hexdigest(),
        dxil_sha256=sha256(code).hexdigest(),
        tgsm_bytes=shared,
        sfi0=hex(core.feature_mask(code)),
        group=[8, 4, 4],
        binding=[hex(x) for x in BINDINGS[stage][:4]] + [hex(BINDINGS[stage][4] | LIGHT_BUFFERS)],
    )
    return blob, code, report


def build(native, filters, assembler, out, sdk=core.SDK):
    """Write both production SHADs only after validation of both DXIL programs."""
    assembler, sdk = Path(assembler).resolve(), Path(sdk).resolve()
    lighting.checked(assembler, core.FROZEN["shader_tool.exe"])
    out = Path(out).resolve()
    for dependency in (native, filters):
        lighting.require(out != Path(dependency).resolve(), "Use a separate build directory")
    out.mkdir(parents=True, exist_ok=True)
    products = {}
    with TemporaryDirectory(dir=out) as tmp:
        for stage, digest in NATIVE.items():
            name = f"cs_light_{stage}_c.bin"
            stock = lighting.checked(Path(native) / name, digest)
            filename, target = FILTERS[stage]
            ir = lighting.checked(Path(filters) / filename, target).decode().replace("\r", "")
            products[name] = compile_stage(stage, stock, ir, sdk, assembler, Path(tmp))
    report = {}
    for name, (shad, code, metadata) in products.items():
        (out / name).write_bytes(shad)
        (out / name).with_suffix(".cso").write_bytes(code)
        report[name] = metadata
    (out / "compute.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", required=True, type=Path)
    parser.add_argument("--filters", required=True, type=Path)
    parser.add_argument("--assembler", required=True, type=Path)
    parser.add_argument("--sdk", type=Path, default=core.SDK)
    parser.add_argument("--out", required=True, type=Path)
    print(json.dumps(build(**vars(parser.parse_args())), indent=2))
