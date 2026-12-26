"""Build and audit the standalone Windows developer tool. Never write to packages/."""

import argparse
import hashlib
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from importlib.metadata import distribution
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT / "tools"), str(ROOT)]

NAME = "D2RNavBuilder"
WORK = ROOT / "artifacts" / "studio-build"
OUTPUT = ROOT / "developer"


def icon(path):
    """A small compass matching the desktop's midnight and brass theme."""
    image = Image.new("RGBA", (1024, 1024))
    pen = ImageDraw.Draw(image)

    def ring(radius, colour, width):
        pen.ellipse(
            (
                (128 - radius) * 4,
                (128 - radius) * 4,
                (128 + radius) * 4,
                (128 + radius) * 4,
            ),
            outline=colour,
            width=width * 4,
        )

    def facet(colour, *points):
        pen.polygon([(4 * x, 4 * y) for x, y in points], fill=colour)

    pen.rounded_rectangle(
        (16, 16, 1008, 1008), radius=210, fill="#141921", outline="#78512d", width=18
    )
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
    parts = [
        ("D2RNav", ROOT / "LICENSE"),
        ("Python " + platform.python_version(), base / "LICENSE.txt"),
        ("Tcl/Tk", base / "tcl" / "tk8.6" / "license.terms"),
    ]
    for name, file in (("Pillow", "LICENSE"), ("PyInstaller", "COPYING.txt")):
        package = distribution(name)
        matches = [
            entry.locate()
            for entry in package.files
            if entry.name == file and ".dist-info" in str(entry)
        ]
        if len(matches) != 1:
            raise RuntimeError(f"Cannot identify {name} license file")
        parts.append((f"{name} {package.version}", matches[0]))
    sections = []
    for name, file in parts:
        lines = file.read_text(encoding="utf-8-sig").splitlines()
        sections.append(
            f"==== {name} ====\n\n" + "\n".join(line.rstrip() for line in lines)
        )
    dest.write_text("\n\n".join(sections) + "\n", encoding="utf-8", newline="\n")


def resources(folder):
    from tools.bin_full.ui import units
    from tools.grid import render_inputs

    folder.mkdir(parents=True, exist_ok=True)
    icon(folder / "app.ico")
    notices(folder / "NOTICE.txt")
    source = ROOT / "artifacts/grid/studio"
    files = {
        "renderer/" + name: source / name
        for name in ("render.zip", "shader_tool.exe", "dxcompiler.dll", "dxil.dll")
    }
    files.update(
        {"renderer/" + name: folder / name for name in ("app.ico", "NOTICE.txt")}
    )
    for key in (
        "VERSION",
        "config/locales/zhCN.json",
        "config/locales/sgCN.json",
        "tools/display/translation_keys.json",
        "tools/display/about/sponsors.json",
        "tools/display/about/vx.jpg",
        "tools/display/about/zfb.jpg",
        *(
            "tools/display/locales/" + locale + ".json"
            for locale in ("enUS", "koKR", "zhCN", "zhTW")
        ),
    ):
        files[key] = ROOT / key
    for path in files.values():
        if not path.is_file():
            raise FileNotFoundError(f"先运行 python -m tools.grid.bundle，缺少 {path}")
    with zipfile.ZipFile(source / "render.zip") as archive:
        render_inputs.verify(archive)
        required = {
            "pixel/ui/settings.hlsli", "mod/data/hd/shaders/vs_ui_v.bin",
            *("map/" + key for key in units.FILES),
            "bin_sizes", "bin_full.ll", "bin_only.ll", "grid_full.ll",
            "position/data/global/excel/monstats.txt", "position/data/global/excel/base/monstats.txt",
            "bin_navigation.bin", "grid_navigation.bin", "ga_navigation.bin",
        }
        if required.difference(archive.namelist()) or "glyphs.bin" in archive.namelist():
            raise ValueError("请运行 python -m tools.grid.bundle 更新 BIN 导出资源")
    return files


def audit(binary, resources):
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(binary))
    paths = {name.replace("\\", "/"): name for name in archive.toc}
    for target, source in resources.items():
        if target not in paths or archive.extract(paths[target]) != source.read_bytes():
            raise RuntimeError(f"Missing or altered embedded resource {target}")
    (pyz,) = [k for k in archive.toc if k.lower().endswith(".pyz")]
    modules = set(archive.open_embedded_archive(pyz).toc)
    required = {
        "navwatch",
        "grid_link",
        "grid_preview",
        "desktop_targets",
        "translations",
        "desktop_common",
        "styles",
        "d3dcompile",
        "adaptive",
        "typeface",
        "tkinter",
        "PIL.ImageTk",
        "PIL.JpegImagePlugin",
        "scripts.wayfinder.mod_metadata",
        "scripts.wayfinder.core.captions",
        "tools.bin_full.compute.portable",
        "tools.bin_full.ui.build",
        "tools.bin_full.ui.modes",
        "tools.bin_full.ui.units",
        "tools.display.monster_labels",
        "tools.display.advanced",
        "tools.display.settings_canvas",
        "tools.display.editor_i18n",
        "tools.display.editor_about",
        "tools.display.editor_widgets",
        "tools.display.editor_messages",
        "tools.display.target_messages",
        "tools.display.pixel_editor",
        "tools.pixel.profiles",
        "tools.pixel.sdf",
        "tools.pixel.link",
        "concurrent.futures.thread",
    }
    if required - modules:
        raise RuntimeError(sorted(required - modules))
    banned = modules & {
        "hud_modes",
        "desktop_engine",
        "desktop_preview",
        "exporter",
        "compiler",
        "nav",
        "render",
    }
    if banned:
        raise RuntimeError(sorted(banned))
    print(f"Checked {len(resources)} resources and {len(modules)} modules.", flush=True)


def freeze(entry, files, work):
    args = [
        sys.executable,
        "-B",
        "-X",
        "utf8",
        "-m",
        "PyInstaller",
        "--clean",
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--noupx",
        "--name",
        NAME,
        "--icon",
        str(files["renderer/app.ico"]),
        "--specpath",
        str(work),
        "--distpath",
        str(work / "dist"),
        "--workpath",
        str(work / "pyi"),
        "--log-level",
        "WARN",
    ]
    for folder in (HERE, ROOT / "tools", ROOT):
        args += ["--paths", str(folder)]
    # The preview and the local About page only need PNG and JPEG.
    plugins = work / "hooks"
    plugins.mkdir(exist_ok=True)
    (plugins / "hook-PIL.Image.py").write_text(
        'hiddenimports = ["PIL.PngImagePlugin", "PIL.JpegImagePlugin"]\n', encoding="ascii"
    )
    args += ["--additional-hooks-dir", str(plugins)]
    for component in (
        "numpy",
        "scipy",
        "matplotlib",
        "IPython",
        "pandas",
        "pytest",
        "setuptools",
        "pkg_resources",
        "unittest",
        "pydoc",
        "PIL.ImageQt",
        "PIL.PyAccess",
        "cffi",
        "ssl",
        "_ssl",
        "_hashlib",
    ):
        args += ["--exclude-module", component]
    for name, source in sorted(files.items()):
        args += ["--add-data", str(source) + os.pathsep + str(Path(name).parent)]
    env = dict(
        os.environ, PYTHONHASHSEED="0", PYINSTALLER_CONFIG_DIR=str(work / "cache")
    )
    env.setdefault("SOURCE_DATE_EPOCH", "1797292800")
    subprocess.run([*args, str(entry)], env=env, cwd=ROOT, check=True)
    binary = work / "dist" / (NAME + ".exe")
    audit(binary, files)
    return binary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, default=WORK, help="Build directory under artifacts/")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="developer/ or an isolated directory under artifacts/")
    parser.add_argument(
        "--test",
        action="store_true",
        help="Check build inputs without publishing an EXE",
    )
    args = parser.parse_args()
    if (
        os.name != "nt"
        or sys.maxsize <= 2**32
        or platform.machine().upper() not in ("AMD64", "X86_64")
    ):
        parser.error("Use 64-bit Python on Windows x64")
    work = args.work.absolute()
    output = args.output.absolute()
    artifacts = ROOT / "artifacts"
    if (work.resolve() != work or artifacts not in work.parents
            or output.resolve() != output or (output != OUTPUT and artifacts not in output.parents)):
        parser.error("Unexpected output path")
    files = resources(work / "bundle")
    if args.test:
        return
    binary = freeze(HERE / "desktop.py", files, work)
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(binary, output / binary.name)
    shutil.copyfile(files["renderer/NOTICE.txt"], output / "NOTICE.txt")
    (output / "SHA256SUMS").write_text(
        f"{hashlib.sha256(binary.read_bytes()).hexdigest()}  {binary.name}\n",
        encoding="ascii",
        newline="\n",
    )
    print(output / binary.name)


if __name__ == "__main__":
    main()
