"""Offline invariants. No installed game, editor or GPU required."""

import json
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from tools.pixel import link, profiles, release


def unpack(bitmap):
    return bytes((byte >> shift) & 3 for byte in bitmap for shift in (0, 2, 4, 6))


class PixelRelease(unittest.TestCase):
    def test_t44_fixed_layout(self):
        # DLSS may leave a smaller viewport inside an output-sized texture.
        for vw, vh, tw, th in ((287, 168, 960, 540), (288, 167, 960, 540),
                               (288, 168, 288, 168), (320, 180, 640, 360),
                               (480, 270, 480, 270), (480, 270, 960, 540),
                               (557, 313, 960, 540), (960, 540, 960, 540)):
            fits = 287.5 / vw <= 1 and 167.5 / vh <= 1
            self.assertEqual(fits, vw >= 288 and vh >= 168)
            if not fits:
                continue
            points = set()
            for j in range(-128, 19712):
                col, row = (j + 128, 0) if j < 0 else (j & 255, 1 + (j >> 8))
                x, y = 32 + col, 12 + 2 * row + (col & 1)
                self.assertLess(x, min(vw, tw))
                self.assertLess(y, min(vh, th))
                dx, dy = x - 32, y - 12
                self.assertFalse((dx ^ dy) & 1)
                self.assertEqual(dx - 128 if dy < 2 else ((dy >> 1) - 1) * 256 + dx, j)
                points.add((x, y))
            self.assertEqual(len(points), 19840)

    def test_promote(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            source, target = root / "build.zip", root / "packages" / "mod.zip"
            source.write_bytes(b"previous")
            release.promote(source, target)
            source.write_bytes(b"new")
            with patch.object(release.shutil, "copyfile", side_effect=OSError):
                with self.assertRaises(OSError):
                    release.promote(source, target)
            self.assertEqual(target.read_bytes(), b"previous")
            self.assertEqual(list(target.parent.iterdir()), [target])
            release.promote(source, target)
            self.assertEqual(target.read_bytes(), b"new")

    def test_profiles(self):
        programs = set()
        for lang in profiles.LANGUAGES:
            for mode in profiles.MODES:
                with self.subTest(lang=lang, mode=mode):
                    src, art = profiles.source(lang, mode)
                    self.assertIn(f"#define MAP_MODE {int(mode == 'Map')}", src)
                    self.assertIn(f"#define PANEL_MODE {int(mode in ('Head','Feet'))}", src)
                    self.assertIn(f"prismRows[{len(art)//16}]", src)
                    self.assertIn("#define COW_CACHE 1", src)
                    words = src.split("static const uint omitted[6]={", 1)[1].split("};", 1)[0]
                    mask = [int(word.removesuffix("u")) for word in words.split(",")]
                    hidden = [i for i in range(173) if mask[i // 32] & (1 << (i % 32))]
                    self.assertEqual(hidden, [141, 142, 143, 145, 166])
                    self.assertIn("1.00f*scale-abs(length(d)-4.4f*scale)", src)
                    self.assertIn("coverageCell(px,fixedFarm)", src)
                    self.assertNotIn("unitsFont(", src)
                    self.assertNotIn("#include", src)
                    self.assertLess(len(art), 65536)
                    programs.add(src)
        self.assertEqual(len(programs), 12)
        head = profiles.source("zhCN", "Head")[0]
        feet = profiles.source("zhCN", "Feet")[0]
        self.assertEqual(head.replace("PANEL_Y 0.347000", "PANEL_Y 0.597000"), feet)

    def test_geometry_inputs(self):
        vertex = profiles.read(profiles.UI / "geometry.hlsl")
        self.assertEqual(vertex.count("register("), 1)
        self.assertIn("register(b0)", vertex)
        self.assertNotIn("Texture", vertex)
        self.assertNotIn("SV_ClipDistance", vertex)

    def test_bin_seed_compatibility(self):
        # The 595.xx-safe bound depends on rejecting a third missing tile
        # before multiplication. Other consumers still need the wide check.
        nav = release.compute.navigation("zhCN")
        scan = nav.split("void searchCamp(", 1)[1].split("uint batch=", 1)[0]
        self.assertLess(scan.index("if(++missing>2u)"), scan.index("limit*=radix"))
        self.assertIn("uint radix=f>=4?((item>>10)&31):12;", scan)
        bounded, fallback = scan.split("uint radix=", 1)[1].split("#else", 1)
        self.assertIn("#ifdef WF_BIN_PACKET", bounded)
        self.assertIn("if(radix==0u)", bounded)
        self.assertNotIn("/radix", bounded)
        self.assertIn("limit>0xffffffffu/radix", fallback)
        # Avoid the large indexed table and the early-return chain that
        # previously broke AMD long jumps between table banks.
        loader = nav.split("void loadTownQR(", 1)[1].split("#define WF_BIN_PACKET", 1)[0]
        self.assertIn("[branch]if(f<4u)", loader)
        self.assertNotIn("return", loader)
        self.assertNotIn("qrRows[", nav)
        self.assertEqual(loader.count("]=uint4("), 3507)

    def test_bin_qr_batches(self):
        nav = release.compute.navigation("zhCN")
        self.assertNotIn('#include "search_view.hlsli"', nav)
        # Check the expanded BIN path. Identify each phase by its work,
        # independent of whitespace or additional conditions on the branch.
        code = re.sub(r"\s+", "", re.sub(r"//[^\n]*", "", nav))
        batches = code[code.index("if(!reuse&&aligned){"):code.index("LOOPfor(uintviews=aligned;")]
        call = "searchCamp(job,face,share,task);"
        fence = "GroupMemoryBarrierWithGroupSync();"
        phases = batches.split(call)
        self.assertEqual(len(phases), 4, "expected primary, guard and supplemental searches")
        for i, (mask, table, guard) in enumerate((("aligned&~useGuard", "Town", "false"),
                                                  ("aligned&useGuard", "Guard", "true"))):
            with self.subTest(table=table):
                phase = phases[i]
                load = phase.index(f"load{table}QR(face,lane);")
                loop = phase.index(f"LOOPfor(uintviews={mask};")
                self.assertIn(mask, phase[:load])
                self.assertIn(fence, phase[load:loop])
                self.assertIn(f"fromGuard={guard};", phase[loop:])
        self.assertIn("!(kurast&&resumeAt)", phases[0].partition("loadTownQR(")[0])
        extra = phases[2]
        guard = extra.index("loadGuardQR(face,lane);")
        kurast = extra.index("loadKurastRetry(lane);")
        bank = extra.index("LOOPfor(uintbank=")
        camp = extra.index("loadCampRetry(lane);")
        self.assertLess(guard, kurast)
        self.assertIn(fence, extra[kurast:bank])
        self.assertLess(bank, camp)
        self.assertIn(fence, extra[camp:extra.index("#defineEDGE_RETRY")])
        self.assertIn("job+=4u*(resumeAt-1u)", extra)
        for tail in phases[1:]:
            stop = tail.index("found&&!partial&&countbits(aligned)==1")
            self.assertIn(fence, tail[:stop])
            self.assertIn(fence, tail[stop:tail.index("if(stop)break;")])

    def test_native_ui_variants(self):
        stock = release.ROOT / "artifacts/vfx-stock-95039/native/ps_ui_p.bin"
        if not stock.exists():
            self.skipTest("Needs the local stock 95039 UI shader")
        native = release.checked(stock, release.STOCK_SHA)
        restore = profiles.read(profiles.UI / "restore.hlsli")
        patch_native = link._native_patch(restore)
        for index in set(range(7)) - set(link.SPRITES):
            with self.subTest(index=index):
                raw = link.code(native, index)
                _, old, original = link.parts(raw)
                _, decl, ops = link.parts(patch_native(raw, index))
                # No new CBV, sampler or texture, including the solid fill.
                resources = [x for x in old if link.opcode(x) in (88, 89, 90)]
                self.assertEqual([x for x in decl if link.opcode(x) in (88, 89, 90)], resources)
                self.assertEqual([x[2] for x in decl if link.opcode(x) == 98], [1, 2, 3])
                prefix, body = ops[:-len(original)], ops[-len(original):]
                # Early native-UV branches may write o0.x and o0.y
                # independently. None may bypass the redirected UV scratch.
                self.assertFalse(any(len(op) >= 3 and (op[1] & 0xfffff000) == 0x102000
                                     for op in prefix))
                opcodes = list(map(link.opcode, prefix))
                self.assertIn(13, opcodes)  # discard
                # The 720p last-column case needs derivatives after the fast
                # path check but before the sign split at the unmoved edge.
                outer = opcodes.index(31)
                inner = opcodes.index(31, outer + 1)
                slopes = [i for i, op in enumerate(opcodes) if op in (122, 124)]
                self.assertTrue(slopes and all(outer < i < inner for i in slopes))
                # Only replace source v1 reads. All swizzles, texture lookups,
                # colour math and native output writes must survive unchanged.
                scratch = link.gl.temps(decl)[1] - 1
                for op in body:
                    for j in range(1, len(op)-1):
                        if op[j] & 0xfffff000 == 0x100000 and op[j+1] == scratch:
                            op[j] += 0x1000
                            op[j+1] = 1
                self.assertEqual(body, original)

    def test_ko_map_lossless(self):
        folder = profiles.ASSETS / "koKR"
        table = json.loads(profiles.read(folder / "layout.json"))["tableBytes"]
        blob = (folder / "labels.bin").read_bytes()
        starts = blob[:table]
        letters = [a & 511 for a, in struct.iter_unpack("<I", starts) if a != 0xffffffff]
        count = max(letters) + 1
        packed, width, height = profiles.compact_ink(blob[table:], count, 22, 24)
        self.assertEqual((count, width, height), (214, 19, 20))
        new = unpack(packed)
        restored = bytearray(len(blob[table:]) * 4)
        for tile in range(count):
            for y in range(height):
                src = (tile * height + y) * width
                dst = (tile * 24 + y) * 22
                restored[dst:dst+width] = new[src:src+width]
        self.assertEqual(unpack(blob[table:]), restored)
        self.assertTrue(profiles.source("koKR", "Map")[1].endswith(starts + packed))

    def test_shared_inputs(self):
        common = release.common_files()
        self.assertEqual(len(common), 148)
        self.assertEqual(common["data/global/dataversionbuild.txt"], b"95039")
        self.assertFalse(any("automap" in key or "shaders/" in key for key in common))
        with ZipFile(release.FIXED / "lighting.zip") as archive:
            for path, digest in release.compute.FILTERS.values():
                self.assertEqual(release.sha256(archive.read(path)).hexdigest(), digest)
        for lang in profiles.LANGUAGES:
            self.assertIn(profiles.read(profiles.ASSETS / lang / "widths.hlsli").strip(),
                          release.compute.navigation(lang))

    def test_map_only_stock_icons(self):
        prefix = "data/hd/global/ui/automap/"
        icons = {"units.sprite": (560, 36), "units.lowend.sprite": (288, 18)}
        with TemporaryDirectory() as temp:
            work = Path(temp)
            # Only the package layout matters here. Supply stub compiled shaders.
            for name in release.SHARED:
                (work / name).touch()
            lang = work / "zhCN"
            (lang / "compute").mkdir(parents=True)
            for name in release.COMPUTE:
                (lang / "compute" / name).touch()
            for mode in profiles.MODES:
                with self.subTest(mode=mode):
                    (lang / mode).mkdir()
                    (lang / mode / release.UI_NAME).touch()
                    files = release.files_for(work, lang.name, mode)
                    expected = {prefix + name for name in icons} if mode == "Map" else set()
                    self.assertEqual({p for p in files if "/automap/" in p}, expected)
                    for path in expected:
                        name = Path(path).name
                        self.assertEqual(files[path], (profiles.ASSETS / "automap" / name).read_bytes())
                        self.assertEqual(struct.unpack_from("<II", files[path], 8), icons[name])

    def test_hud(self):
        self.assertEqual(release.hud("zhCN", "Map"), {})
        for mode in ("Full", "Head", "Feet"):
            hud = release.hud("zhCN", mode)
            height = 2160 if mode == "Full" else 1080
            self.assertEqual(len(hud), 5)
            self.assertEqual(json.loads(hud[release.OVERLAY])["children"][0]["fields"]["rect"]["y"],
                             -height // 2)
            for div, suffix in ((1, ""), (2, ".lowend")):
                data = hud[release.HUD + suffix + ".sprite"]
                self.assertEqual(struct.unpack_from("<II", data, 8), (6144 // div, height // div))
                self.assertEqual(len(data), 40 + (6144 // div) * (height // div) * 4)


if __name__ == "__main__":
    unittest.main()
