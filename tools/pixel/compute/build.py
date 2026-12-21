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

SHARED = Path(lighting.__file__).resolve().parent

NATIVE = {
    "bin": "af43467c729c6e0bb7910c9fe5c8c3df204b75c999da63f1e9c69b270a64d23c",
    "grid": "d7b96173f730a6ff947e552c434fd7bfe4316f2972d2132a97b11624cc241847",
}
FILTERS = {
    "bin": ("filter.ll", "e81ca585d55f5c68e2aa15dfa17c4ad10040f396ce5276097cda14cfb2c69047"),
    "grid": ("f.ll", "b291c777483aa8194f9aa804052c071516e5e7c749c940abe6d45a7265f7b67d"),
}
BINDINGS = {"bin": (3, 0x120, 0, 0, 0x1008), "grid": (0xF0, 0x100, 0, 0, 0x40C)}
LIGHT_BUFFERS = (1 << 10) | (1 << 12)


def bin_tables(source):
    """Reuse the canonical coefficients without a 56 KiB indexed constant in BIN."""
    prefix, table = source.split("static const uint4 qrRows[3507]={")
    # After the occupancy phase, primary rows end before 171 and guard
    # rows begin at 192. Store the 21 rule rows in that gap in BIN only.
    declaration = "lookup[1152],ruleInfo[21]"
    rule_read = "ruleInfo[i>>2]"
    occupied = {int(i) for i in re.findall(r"lookup\[(\d+)\]\s*=", prefix)}
    lighting.require(declaration in prefix and rule_read in prefix
                     and occupied.isdisjoint(range(171, 192)), "Town table layout changed")
    prefix = prefix.replace(declaration, "lookup[1152]").replace(rule_read, "lookup[171+(i>>2)]")

    def rule_index(match):
        index = int(match[1])
        lighting.require(index < 21, "Town rule overlaps guard observations")
        return f"lookup[{171 + index}]"

    prefix = re.sub(r"ruleInfo\[(\d+)\]", rule_index, prefix)
    lighting.require("ruleInfo" not in prefix, "Unexpected town rule access")
    values, loader = table.split("};", 1)
    rows = re.findall(r"uint4\((?:\d+u,){3}\d+u\)", values)
    spans = re.findall(r"if\(f==(\d+)\)\{at=(\d+);n=(\d+);\}", loader)
    lighting.require(len(spans) == 8 and len(rows) == 3507, "Unexpected town tables")
    # Keep the two halves in separate branches. One chain of early returns
    # produced long jumps with live register clobbers on gfx1010. All lanes
    # reach the existing group barrier after the stores, even in a short bank.
    body = [prefix, "void loadTownQR(uint f,uint lane){", " [branch]if(f<4u){"]
    offset = 0
    for face, span in enumerate(spans):
        f, start, count = map(int, span)
        lighting.require(f == face and start == offset and 0 < count <= 896, "Invalid QR span")
        if face == 4:
            body.append(" }else{")
        body.append(f" if(f=={face}){{")
        for i in range(0, count, 32):
            body.append(f"  if(lane=={i//32}){{")
            for j in range(i, min(i + 32, count)):
                body.append(f"   lookup[{256+j}]={rows[start+j]};")
            body.append("  }")
        body.append(" }")
        offset += count
    lighting.require(offset == len(rows), "Missing QR coefficients")
    return "\n".join(body + [" }", "}", ""])


def navigation(language="zhCN"):
    """Use the tracked Wayfinder tables, map code and configured target IDs."""
    nav = SHARED / "nav"
    roots = (HERE / "nav", nav, core.SOURCE,
             core.SOURCE / "seed", core.SOURCE / "map", core.SOURCE.parent)

    def expand(text):
        def include(match):
            name = match[1]
            if name == "widths.hlsli":
                return (HERE.parent / "assets" / language / name).read_text(encoding="utf-8")
            if name == "nav_targets.hlsli":
                return core.targets()
            if name == "seed/tables.hlsli":
                return bin_tables((core.SOURCE / name).read_text(encoding="utf-8"))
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


def stage_ir(stage, native, sdk, work, *, nav_only=False, template=False, language="zhCN"):
    dxc = sdk / "dxc.exe"
    args = [dxc, "-T", "cs_6_0", "-E", "main", "-HV", "2021", "-O3", "-WX"]
    if language not in ("zhCN", "enUS", "koKR"):
        raise ValueError(language)
    titles = json.loads((HERE.parent / "assets" / language / "layout.json").read_text())["titles"]
    if len(titles) != 21 or any(not isinstance(n, int) or n < 0 or n > 16 for n in titles):
        raise ValueError("Invalid monster label widths")
    args.append("-DPIXEL_TITLES=" + ",".join(str(n) for n in titles))
    source = HERE / "monster/grid.hlsl"
    if template and not nav_only:
        args.append("-DMONSTER_LABEL_TEMPLATE")
    if stage == "bin":
        source = work / "producer.hlsl"
        program = (HERE / "producer.hlsl").read_text(encoding="utf-8")
        source.write_text(
            program.replace('#include "nav/nav.hlsli"', navigation(language)), encoding="utf-8"
        )
        # Only the unlinked BIN exceeds the shared-memory budget.
        args.extend(["-Vd", "-I", HERE])
        if nav_only:
            args.append("-DNAV_ONLY")
        if template:
            args.append("-DNAV_LAYOUT_TEMPLATE")
    # Local camera and cow logic take precedence over shared monster helpers.
    args.extend(["-I", SHARED, "-I", SHARED / "monster"])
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


def compile_stage(stage, stock, native, sdk, assembler, work, *, nav_only=False, language="zhCN"):
    output = work / f"cs_light_{stage}_c.cso"
    original, optimized = stage_ir(stage, native, sdk, work, nav_only=nav_only, language=language)
    linked = work / "linked.ll"
    linked.write_text(optimized, encoding="utf-8")
    subprocess.run([assembler, "assemble", linked, output, sdk], cwd=work, check=True)
    final = dump(sdk / "dxc.exe", output)
    lighting.validate(final)
    lighting.require(lighting.resources(final) == lighting.resources(original), "Resource mismatch")
    planes = 16 if stage == "bin" else 4
    lighting.require(f"NumThreads=(8,4,{planes})" in final, "Unexpected group size")
    if stage == "grid":
        lighting.require(final.count("call void @dx.op.textureStore.f32(") == 4, "Grid store count")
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
        group=[8, 4, planes],
        binding=[hex(x) for x in BINDINGS[stage][:4]] + [hex(BINDINGS[stage][4] | LIGHT_BUFFERS)],
    )
    if stage == "bin":
        report["difficulty"] = "auto"
    return blob, code, report


def build(native, filters, assembler, out, sdk=core.SDK, language="zhCN"):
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
            products[name] = compile_stage(stage, stock, ir, sdk, assembler, Path(tmp), language=language)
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
