"""Prepare the pinned dual-slot build without modifying either release tree."""

import io
import os
import shutil
import sys
import zipfile

from .build import hd, mw, out, root, sdk, sp, write

work = out / "mw"
release = work / "build/MapRelease"
OBSOLETE = (
    "data/hd/shaders/ps_popcorn_uber_billboard_p.bin",
    "data/hd/shaders/vs_popcorn_uber_billboard_v.bin",
    "data/hd/env/way_locator/particles/wayfinder.particles",
    "data/hd/env/way_locator/textures/automap_payload_signature.texture",
)


def prepare():
    blob = sp.check_output(["git", "-C", mw, "archive", "--format=zip", "7514ad1"])
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        z.extractall(work)
    (work / "baseline").mkdir(exist_ok=True)
    shutil.copy2(mw / "baseline/MonsterWatchPrism.zip", work / "baseline")
    tools = work / "tools/radius"
    # The pinned Map builder also compiles 288 billboard permutations for
    # its old player overlay. Only run the map UI part in our staging copy.
    gbuild = tools / "gbuild.py"
    ui, billboard = gbuild.read_text().split("\nvariant = {}")
    assert "build_map(mode, defines)" in ui and "L.BILL" in billboard
    gbuild.write_text(ui)
    for file, old, new in [
        ("particles", "286.625", "321.625"),
        ("grid", "479.625", "519.625"),
        ("cbuild", "4.796250e+02", "5.196250e+02"),
        ("package", "for k in [bill, grid,", "for k in [grid,"),
        # Otherwise MonsterWatch falls back to the billboard from its baseline.
        ("package", "for n in z.namelist()) | set(diff)",
         f"for n in z.namelist()).difference({OBSOLETE!r}) | set(diff)"),
    ]:
        path = tools / (file + ".py")
        s = path.read_text()
        assert old in s
        path.write_text(s.replace(old, new))
    env = dict(os.environ)
    env.setdefault(
        "D2R_CASC_EXPORT",
        str(root.parent / "d2r-audio-mod/target/release/stilllite-casc-export.exe"),
    )
    env.setdefault(
        "D2R_PARTICLE_CLI",
        str(root.parent / "D2RParticleStudio/build/Next/D2RParticleCLI.exe"),
    )
    sp.run([sys.executable, "-B", tools / "build.py", "--map"], env=env, check=True)
    # Extract the filtered lighting before map_link adds the old 32-lane solver.
    sp.run(
        [
            sys.executable,
            "-B",
            "-c",
            """import sys,map_link
sys.argv.append('--map')
from tools_dx import L
from paths import arch
from pathlib import Path
map_link.grid_code=lambda n,v,d,o:L.sp.replace_code(n,v,d,o)
import grid
Path('f.cso').write_bytes(grid.suppress_markers(L.part(arch('data/hd/shaders/cs_light_grid_c.bin'),0),0))
""",
        ],
        cwd=release,
        check=True,
    )
    sp.run(
        [hd / "shader_tool.exe", "convert", release / "f.cso", "f.dxil", sdk],
        cwd=out,
        check=True,
    )
    write(
        "f.ll", sp.check_output([sdk / "dxc.exe", "-dumpbin", out / "f.dxil"]).decode()
    )


if __name__ == "__main__":
    prepare()
