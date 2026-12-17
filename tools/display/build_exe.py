"""Build and audit the standalone Windows developer tool. Never write to packages/."""
import argparse
from importlib.metadata import distribution
from io import BytesIO
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools"), str(ROOT)]

import compiler
import exporter
import nav
import render
import styles


NAME = "D2RNavBuilder"
WORK = ROOT / "artifacts" / "developer-build"
OUTPUT = ROOT / "developer"


def icon(path):
    """A small compass matching the desktop's midnight and brass theme."""
    image = Image.new("RGBA", (1024, 1024))
    pen = ImageDraw.Draw(image)

    def ring(radius, colour, width):
        pen.ellipse(((128-radius)*4, (128-radius)*4, (128+radius)*4, (128+radius)*4),
                    outline=colour, width=width*4)

    def facet(colour, *points):
        pen.polygon([(4*x, 4*y) for x, y in points], fill=colour)

    pen.rounded_rectangle((16, 16, 1008, 1008), radius=210, fill="#141921",
                          outline="#78512d", width=18)
    pen.rounded_rectangle((38, 38, 986, 986), radius=192, outline="#dba963", width=7)
    ring(81, "#755232", 8)
    ring(80, "#e7b866", 4)
    ring(70, "#805b33", 1)
    for _ in range(4):
        facet("#ffdc91", (116, 53), (128, 22), (140, 53), (128, 67))
        facet("#b47739", (128, 22), (140, 53), (128, 67))
        image = image.transpose(Image.Transpose.ROTATE_90)
        pen = ImageDraw.Draw(image)
    facet("#0b0d12", (48, 208), (94, 94), (208, 48), (162, 162))
    facet("#ffdfa1", (128, 128), (98, 98), (200, 56))
    facet("#e2a157", (128, 128), (158, 158), (200, 56))
    facet("#b0743e", (128, 128), (98, 98), (56, 200))
    facet("#ffd583", (128, 128), (158, 158), (56, 200))
    pen.ellipse((446, 446, 578, 578), fill="#12151c", outline="#ffedbd", width=13)
    image.save(path, sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])


def notices(dest):
    base = Path(sys.base_prefix)
    parts = [("D2RNav", ROOT / "LICENSE"),
             ("Python " + platform.python_version(), base / "LICENSE.txt"),
             ("Tcl/Tk", base / "tcl" / "tk8.6" / "license.terms")]
    for name, file in (("Pillow", "LICENSE"), ("PyInstaller", "COPYING.txt")):
        package = distribution(name)
        matches = [entry.locate() for entry in package.files if entry.name == file and ".dist-info" in str(entry)]
        if len(matches) != 1:
            raise RuntimeError(f"Cannot identify {name} license file")
        parts.append((f"{name} {package.version}", matches[0]))
    sections = []
    for name, file in parts:
        lines = file.read_text(encoding="utf-8-sig").splitlines()
        sections.append(f"==== {name} ====\n\n" + "\n".join(line.rstrip() for line in lines))
    dest.write_text("\n\n".join(sections) + "\n", encoding="utf-8", newline="\n")


def resources(folder):
    """Carry one copy of 126 common files and only the distinct mode payloads."""
    folder.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((nav.PACKAGES / "manifest.json").read_bytes())
    common = nav.common_files()
    payloads = {}
    for mode, name in nav.MODES.items():
        raw = exporter._source(mode)
        record = manifest["modes"][name]["files"]
        if set(record) != {nav.CS, nav.PS, "modinfo.json"}:
            raise ValueError(f"Unexpected mode payload list for {name}")
        files = common.copy()
        with ZipFile(BytesIO(raw)) as archive:
            for key, expected in record.items():
                data = archive.read(nav.prefix(mode) + key)
                if nav.digest(data) != expected:
                    raise ValueError(f"Modified {name} resource {key}")
                files[key] = data
                payloads[expected] = data
        # Frozen mode reassembles the trusted original bytes before any edit.
        check = BytesIO()
        nav.write_zip(check, files, nav.prefix(mode))
        if check.getvalue() != raw:
            raise ValueError(f"Cannot recreate {name}.zip with this Python/zlib runtime")
    sources = [ROOT / "VERSION", ROOT / "config/locales/zhCN.json",
               nav.PACKAGES / "manifest.json", nav.ASSETS / "common.zip",
               HERE / "translation_keys.json", HERE / "scenes/captures.json",
               HERE / "scenes/backdrop.hlsl", *compiler.SHADER_FILES.values(),
               *styles.LOCALE_FILES.values()]
    files = {path.relative_to(ROOT).as_posix(): path for path in sources}
    # Git checkouts and older Windows working copies can have different EOLs.
    # Store the same LF text the compiler reads, leaving source files untouched.
    for key, source in files.items():
        if source.suffix in (".hlsl", ".hlsli"):
            copy = folder / key
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_text(source.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
            files[key] = copy
    for key, content in payloads.items():
        target = folder / key
        target.write_bytes(content)
        files["packages/payloads/" + key] = target

    icon(folder / "app.ico")
    notices(folder / "NOTICE.txt")
    old_link = os.environ.get("LINK")
    try:
        os.environ["LINK"] = "/Brepro"
        render._compile(folder)
    finally:
        if old_link is None:
            os.environ.pop("LINK")
        else:
            os.environ["LINK"] = old_link
    for name in ("app.ico", "NOTICE.txt", "offscreen.exe"):
        files[f"tools/display/{name}"] = folder / name
    watch=ROOT / "artifacts/grid/load/builder"
    for name in ("navwatch.zip","shader_tool.exe","dxcompiler.dll","dxil.dll"):
        files["navwatch/"+name]=watch/name
    for src in files.values():
        if not src.is_file():
            raise FileNotFoundError(src)
    print(f"{len(common)} shared files, {len(payloads)} unique mode payloads. All three ZIPs verified.", flush=True)
    return files


def audit(binary, resources):
    from PyInstaller.archive.readers import CArchiveReader
    archive = CArchiveReader(str(binary))
    paths = {name.replace("\\", "/"): name for name in archive.toc}
    for target, source in resources.items():
        if target not in paths or archive.extract(paths[target]) != source.read_bytes():
            raise RuntimeError(f"Missing or altered embedded resource {target}")
    pyz, = [k for k in archive.toc if k.lower().endswith(".pyz")]
    modules = set(archive.open_embedded_archive(pyz).toc)
    required = {"navwatch", "compiler", "d3dcompile", "styles", "exporter", "render", "translations", "nav",
                "typeface", "adaptive", "edge_bounds", "ctypes", "concurrent.futures.thread",
                "desktop_common", "desktop_engine", "desktop_targets", "desktop_preview",
                "PIL.ImageTk", "PIL.PngImagePlugin", "PIL.ImageFont", "tkinter", "tkinter.ttk",
                "tkinter.colorchooser", "tkinter.filedialog", "tkinter.messagebox",
                "scripts.wayfinder.core.shad", "scripts.wayfinder.core.captions"}
    if required - modules:
        raise RuntimeError(f"Missing modules {sorted(required-modules)}")
    banned = {k for k in modules if k.startswith("scripts.") and k not in
              {"scripts.wayfinder", "scripts.wayfinder.core", "scripts.wayfinder.core.shad",
               "scripts.wayfinder.core.captions"}}
    banned.update(k for k in modules if k.startswith(("test_", "studio.", "PyInstaller.")) or k == "studio")
    for key in paths:
        if key.startswith(("scripts/", "tools/", "packages/", "config/")) and key not in resources:
            banned.add(key)
        if key.lower().endswith(("fxc.exe", "cl.exe", "d3dcompiler_47.dll", ".pdb", ".cpp")):
            banned.add(key)
    if banned:
        raise RuntimeError(f"Unexpected components {sorted(banned)}")
    print(f"Checked {len(resources)} embedded resources, {len(modules)} modules. "
          f"{binary.stat().st_size / (1024**2):.2f} MiB.", flush=True)


def freeze(entry, files, work):
    args = [sys.executable, "-B", "-X", "utf8", "-m", "PyInstaller",
            "--clean", "--noconfirm", "--onefile", "--windowed", "--noupx",
            "--name", NAME, "--icon", str(files["tools/display/app.ico"]),
            "--specpath", str(work), "--distpath", str(work / "dist"),
            "--workpath", str(work / "pyi"), "--log-level", "WARN"]
    for folder in (HERE, ROOT / "tools", ROOT):
        args += ["--paths", str(folder)]
    # The only image codec used by the UI is PNG. Pillow's stock hook also
    # loads the full set of document and network image plugins.
    plugins = work / "hooks"
    plugins.mkdir(exist_ok=True)
    (plugins / "hook-PIL.Image.py").write_text('hiddenimports = ["PIL.PngImagePlugin"]\n', encoding="ascii")
    args += ["--additional-hooks-dir", str(plugins)]
    for component in ("numpy", "scipy", "matplotlib", "IPython", "pandas", "pytest",
                      "setuptools", "pkg_resources", "unittest", "pydoc", "PIL.ImageQt",
                      "PIL.PyAccess", "cffi", "ssl", "_ssl", "_hashlib"):
        args += ["--exclude-module", component]
    for name, source in sorted(files.items()):
        args += ["--add-data", str(source) + os.pathsep + str(Path(name).parent)]
    env = dict(os.environ, PYTHONHASHSEED="0", PYINSTALLER_CONFIG_DIR=str(work / "cache"))
    env.setdefault("SOURCE_DATE_EPOCH", "1797292800")
    subprocess.run([*args, str(entry)], env=env, cwd=ROOT, check=True)
    binary = work / "dist" / (NAME + ".exe")
    audit(binary, files)
    return binary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test", action="store_true", help="Check build inputs without publishing an EXE")
    args = parser.parse_args()
    if os.name != "nt" or sys.maxsize <= 2**32 or platform.machine().upper() not in ("AMD64", "X86_64"):
        parser.error("Use 64-bit Python on Windows x64")
    if WORK.resolve() != WORK or OUTPUT.resolve() != OUTPUT:
        parser.error("Unexpected output path")
    files = resources(WORK / "bundle")
    if args.test:
        return
    binary = freeze(HERE / "desktop.py", files, WORK)
    OUTPUT.mkdir(exist_ok=True)
    nav.replace_file(files["tools/display/NOTICE.txt"], OUTPUT / "NOTICE.txt")
    nav.replace_file(binary, OUTPUT / binary.name)
    checksum = WORK / "SHA256SUMS"
    checksum.write_text(f"{nav.digest(binary.read_bytes())}  {binary.name}\n", encoding="ascii", newline="\n")
    nav.replace_file(checksum, OUTPUT / checksum.name)
    print(OUTPUT / binary.name)


if __name__ == "__main__":
    main()
