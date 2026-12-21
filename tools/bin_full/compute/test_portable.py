"""Check the editor specializations without requiring Windows SDK or a GPU."""

from io import BytesIO
import re
import unittest
from zipfile import ZipFile

from . import build, lighting, portable, studio


class PortableTests(unittest.TestCase):
    def test_packed_town_rules(self):
        source = (build.core.SOURCE / "seed/tables.hlsli").read_text(encoding="utf8")
        packed = build.bin_tables(source)
        self.assertNotIn("ruleInfo", packed)
        self.assertIn("return lookup[171+(i>>2)][i&3]", packed)
        faces = re.compile(r"if\(townFace==\d+\)\{(.*?)return;", re.S)
        self.assertEqual(len(faces.findall(packed)), 8)
        for before, after in zip(faces.findall(source), faces.findall(packed), strict=True):
            expected = re.sub(r"ruleInfo\[(\d+)\]", lambda m: f"lookup[{171+int(m[1])}]", before)
            self.assertEqual(after, expected)
        for changed in ("lookup[171]", "ruleInfo[21]"):
            with self.assertRaises(ValueError):
                build.bin_tables(source.replace("lookup[0]=", changed + "=", 1))

    def test_unused_dot_checksum(self):
        # Each dot occupies one word. Word 744 starts the microtile mask
        # in sparse frames. Dense frames can use all 512 dot slots.
        producer = (build.HERE / "producer.hlsl").read_text()
        section = producer.split("uint skip=(368u-", 1)[1].split("freshH4=h;", 1)[0]
        factors = [int(v, 16) for v in re.findall(r"0x([0-9a-f]+)u", section)]
        self.assertEqual(factors, [pow(16777619, 8 << i, 1 << 32) for i in range(6)])
        for count in range(513):
            skip = (368-min(count, 368)) // 8
            if skip:
                self.assertGreaterEqual(744-8*skip, 376+count)
            factor = 1
            for i, value in enumerate(factors):
                if skip & (1 << i):
                    factor = factor * value & 0xffffffff
            self.assertEqual(factor, pow(16777619, 8*skip, 1 << 32))

    def test_layout_checksum_zero_tails(self):
        producer = (build.HERE / "producer.hlsl").read_text()
        part = producer.split("uint skip=8u-n;")[1].split("h=p3Hash(h,packet[start+81u])")[0]
        factors = [int(x, 16) for x in re.findall(r"0x([0-9a-f]+)u", part)]
        self.assertEqual(factors, [pow(16777619, n, 1 << 32) for n in (7, 14, 28, 81)])
        for count in range(9):
            skip = 8-count
            expected = 7*skip if count else 81
            factor = 1 if count else factors[3]
            for i in range(3):
                if skip & (1 << i):
                    factor *= factors[i]
            self.assertEqual(factor & 0xffffffff, pow(16777619, expected, 1 << 32))

    def test_layout_bin_ranges(self):
        # Compare a whole-word write to the previous byte-at-a-time loop.
        for size in (64, 36):
            for lo in range(size):
                for hi in range(lo, size):
                    for pin in range(8):
                        bits = 0x01010101 << pin
                        left = (bits << (8*(lo % 4))) & 0xffffffff
                        right = bits >> (8*(3-hi % 4))
                        first, last = lo//4, hi//4
                        got = [0]*(size//4)
                        if first == last:
                            got[first] = left & right
                        else:
                            got[first], got[last] = left, right
                            got[first+1:last] = [bits]*(last-first-1)
                        expected = [0]*len(got)
                        for j in range(lo, hi+1):
                            expected[j//4] |= 1 << (pin+8*(j % 4))
                        self.assertEqual(got, expected)

    def test_empty_packet_checksum(self):
        # The sparse path is valid only for emptyPacket, which clears
        # every word before writing header() and leaves word 111 at zero.
        shader = (build.HERE / "monster/monster.hlsli").read_text()
        header = shader.split("void header(uint flags){")[1].split("}")[0]
        fields = [int(i) for i in re.findall(r"RESULT\(144\+(\d+)\)", header)]
        self.assertIn("RESULT(255)=0x4d570400u+GRADE", shader)
        producer = (build.HERE / "producer.hlsl").read_text()
        sparse = producer.split("else if(!monster::arena[2560u+111u]){")[1].split("}")[0]
        reads = [int(i) for i in re.findall(r"arena\[2560u\+(\d+)u\]", sparse)]
        self.assertEqual(fields, reads)
        runs = [b-a-1 for a, b in zip([-1] + fields, fields + [896]) if b-a > 1]
        factors = [int(i, 16) for i in re.findall(r"0x([0-9a-f]+)u", sparse)]
        self.assertEqual(factors, [pow(16777619, n, 1 << 32) for n in runs])

    def test_batched_town_rows(self):
        # Include every odd width, where the final packed word straddles
        # a row boundary. The carried value must precede all zero padding.
        for width in range(2, 19):
            obs = [.5] + [0.] * 19
            for i in reversed(range(width - 1)):
                obs = [i + 1.] + obs[:-1]
            self.assertEqual(obs[width - 1], .5)
            for row in range(width):
                base = row * width
                expected = sum((base + j) * obs[j] for j in range(width))
                batched = sum((base + k + j) * obs[k + j]
                              for k in range(0, width, 4) for j in range(4))
                self.assertEqual(batched, expected)

    def test_cow_batches_and_projection(self):
        # Both consumers must address the same eight spare words. Each
        # batch owns its observation time, even when two circles overlap.
        cow = (build.HERE / "monster/cow.hlsli").read_text()
        ui = (build.HERE.parent / "ui/markers.hlsli").read_text()
        slots = "k==0u?83u:k==1u?86u:k<6u?103u+k:k==6u?110u:262u"
        self.assertIn(slots, cow.replace("batch", "k"))
        self.assertIn(slots, ui)
        # Only the conservative visibility bits fold. The sort key for
        # saved points depends on their 28 world-coordinate bits alone.
        self.assertIn("cowCoverage(e,player)", cow)
        self.assertIn("if(e>>31u)p=cowMapOffset(cowPosition(e));", cow)
        self.assertIn("gridBit(82u,16u)", ui)
        self.assertNotIn("cowVisible(", cow)
        self.assertIn("e&16383u,(e>>14u)&16383u", ui)

        def fold(delta, width, margin):
            pos = delta + width // 2
            pos -= (1 if delta > 0 else -1) * min(margin, max(0, abs(delta) - width // 2))
            return min(width - 1, abs(pos - 2 * width * round(pos / (2 * width))))

        for width, margin in ((3584, 32), (2048, 336)):
            for delta in range(-12000, 12000):
                center = fold(delta, width, margin)
                self.assertLessEqual(abs(fold(delta+34, width, margin) - center), 34)
        for x in (0, 1, 2047, 8191, 12799):
            for y in (0, 1, 4095, 8191, 12799):
                for batch in range(8):
                    word = 0x80000000 | (batch << 28) | (y << 14) | x
                    self.assertEqual((word & 16383, (word >> 14) & 16383), (x, y))
                    self.assertEqual((word >> 28) & 7, batch)
                    # The fixed directory spans 128 projected units per tile.
                    # Query from a pixel at either edge of the largest marker,
                    # including points crossing a tile or visibility-mask seam.
                    key = ((x-y+17920)//1280, (x+y+7680)//2560)
                    for hx, hy in ((0, 0), (6400, 6400), (12799, 0), (0, 12799)):
                        dx = round((x - hx - y + hy) * .4)
                        dy = round((x - hx + y - hy) * .2)
                        for d, origin, bucket, count in (
                            (dx, 448+(hx-hy)/40, key[0], 28),
                            (dy, 256+(hx+hy-12800)/80, key[1], 16),
                        ):
                            self.assertIn(bucket, range(count))
                            for rim in (-34, 34):
                                query = origin + (d+rim)/16
                                self.assertLessEqual((query-2.25)//32, bucket)
                                self.assertGreaterEqual((query+2.25)//32, bucket)

    def test_cow_visit_uses_navigation(self):
        nav = (build.HERE / "nav/nav.hlsli").read_text()
        ui = (build.HERE.parent / "ui/transport.hlsli").read_text()
        self.assertIn("packet[WF_AREA-216]==39u", nav)
        self.assertIn("p3FastWord(2u,23u)!=39u", ui)
        self.assertIn("stamp-(n.stamp-run)", ui)
        # N and Grid can straddle a presentation. A valid scene start
        # (including uint wraparound) must still exclude earlier visits.
        for entry in (100, 0xfffffffe):
            for n_age, m_age, seen, expected in (
                (5, 6, 3, True), (6, 5, 3, True), (6, 5, -1, False),
                (0, -1, -2, False), (0, 0, -1, False), (0, 1, 0, True)
            ):
                n = (entry + n_age) & 0xffffffff
                m = (entry + m_age) & 0xffffffff
                run = (m - (n - n_age)) & 0xffffffff
                age = (m - (entry + seen)) & 0xffffffff
                self.assertEqual(0 < age <= run <= 0x800000, expected)

    def test_cow_king_requires_quality(self):
        src = (build.HERE / "monster/monster.hlsli").read_text()
        # Native quality or the confirmed pair must be resolved before
        # classification. A follower takes the regular marker path.
        classify = src.index("if(tag==80u&&!(vote&eliteBit))tag=87u;")
        self.assertLess(src.index("qualifyPair(j,k,xy,player);"), classify)
        self.assertLess(classify, src.index("bool observedCow=farm&&tag==87u;"))
        self.assertLess(classify, src.index("uint key=sortKey("))

    def test_cow_flight_record(self):
        cow = (build.HERE / "monster/cow.hlsli").read_text()
        # Word 895 is the last one in both 896-word packets, following
        # the 512 live slots and the seven combined coverage masks.
        self.assertEqual(376 + 512 + 7, 895)
        self.assertIn("priorWord(895u)", cow)
        self.assertIn("RESULT(144+895)=COW_DEPART", cow)
        self.assertIn("priorWord(84u)^depart", cow)
        self.assertIn("count,h^COW_DEPART", cow)
        self.assertNotIn("all(abs(player-oldHero)<=80.f)", cow)
        self.assertNotIn("COW_VOTE", cow)
        # Countdown must leave even the most distant flight origin intact.
        for x in (0, 1, 12799, 12800):
            for y in (0, 1, 12799, 12800):
                word = 0x70000000 | x | (y << 14)
                for age in range(7):
                    self.assertEqual((word & 16383, (word >> 14) & 16383, word >> 28),
                                     (x, y, 7 - age))
                    word -= 0x10000000

    def test_bin_qr_stores(self):
        # Check all original offsets, including padding words needed by rowDot.
        source = (build.core.SOURCE / "seed/tables.hlsli").read_text(encoding="utf8")
        table = source.split("qrRows[3507]={")[1].split("};")[0]
        expected = re.findall(r"uint4\([^)]+\)", table)
        loader = build.bin_tables(source).split("void loadTownQR")[1]
        faces = re.split(r" if\(f==\d+\)\{", loader)[1:]
        self.assertEqual(len(faces), 8)
        pos = 0
        for face, part in enumerate(faces):
            entries = re.findall(r"lookup\[(\d+)\]=(uint4\([^)]+\));", part)
            self.assertIn(f"if(f=={face}){{at={pos};n={len(entries)};}}", source)
            for j, (index, row) in enumerate(entries):
                self.assertEqual((int(index), row), (256 + j, expected[pos + j]))
            pos += len(entries)
        self.assertEqual(pos, 3507)
        with self.assertRaises(ValueError):
            build.bin_tables(source.replace("at=234;", "at=235;"))

    @classmethod
    def setUpClass(cls):
        cls.widths = (build.HERE / "nav/widths.hlsli").read_text(encoding="utf-8")
        cls.sizes = portable.caption_table(cls.widths)

    def test_static_paths_need_no_compiler(self):
        with ZipFile(BytesIO(), "w") as z:
            z.writestr("mod/" + portable.BIN, b"full")
            z.writestr("bin_navigation.bin", b"nav")
            z.writestr("bin_sizes", self.sizes)
            for mode in ("Head", "Feet", "Full", "Map"):
                for monsters in (True, False):
                    settings = dict(mode=mode, monsters=monsters, rangeX=80, rangeY=80, bottom=240)
                    result = portable.compile_bin(z, settings, self.widths, None, None)
                    self.assertEqual(result, b"full" if monsters else b"nav")

    def test_layout_fields_and_caption_table(self):
        sample = "call i32 @dx.op.binary.i32(i32 40, i32 %54, i32 877733906)\n"
        ir = sample + self.sizes.decode()
        template = studio.layout_template(ir, self.sizes)
        updated = portable.caption_table(self.widths.replace("3888u", "4110u"))
        result = portable.specialize(template, (10, 100, 440), updated)
        self.assertNotEqual(updated, self.sizes)
        self.assertEqual(result, b"add i32 0, 28861450\n" + updated)
        with self.assertRaises(ValueError):
            studio.layout_template(sample + ir, self.sizes)
        with self.assertRaises(ValueError):
            portable.specialize(template, (101, 15, 20), updated)
        with self.assertRaises(ValueError):
            portable.caption_table("uint4(0u, 1u, 2u, 3u)")

    def test_monster_layout_templates(self):
        data = (build.HERE / "monster/monster.hlsli").read_text(encoding="utf-8")
        template, default = re.findall(r"monsterTitleCells\[21\]=\{([^}]+)\}", data)
        self.assertEqual(tuple(map(int, default.split(","))), portable.DEFAULT_TITLES)
        raw = ", ".join("i32 " + v for v in template.split(",")).encode()
        sample = b"call i32 @dx.op.binary.i32(i32 40, i32 %54, i32 877733907)\n"
        widths = (0, 6, 1) * 7
        for uses in (1, 2):
            t = studio.monster_template(sample * uses + raw)
            for on in (False, True):
                result = portable.monster_layout(t, widths, on)
                self.assertTrue(result.startswith(f"add i32 0, {int(on)}\n".encode() * uses))
                self.assertTrue(result.endswith(b", ".join(f"i32 {v}".encode() for v in widths)))
                self.assertNotIn(b"__", result)
            for cells in (widths[1:], (7,) * 21, (False,) * 21):
                with self.assertRaises(ValueError):
                    portable.monster_layout(t, cells, False)
        with self.assertRaises(ValueError):
            studio.monster_template(sample * 3 + raw)
        with self.assertRaises(ValueError):
            studio.monster_template(sample * 2 + raw * 2)

    def test_live_palette_matches_both_tables(self):
        from tools.bin_full import resources

        folder = build.HERE / "monster"
        read = lambda name: (folder / name).read_text(encoding="utf-8")
        words = re.search(r"legalCodes\[6\]=\{([^}]+)\}", read("monster.hlsli"))[1]
        mask = [int(word.removesuffix("u"), 16) for word in words.split(",")]
        codes = {i for i in range(192) if mask[i >> 5] & (1 << (i & 31))}
        self.assertEqual(codes, set(resources.light_codes().values()))
        self.assertEqual({i//2 for i in codes}, set(range(88)))
        palette = read("palette.hlsli").splitlines()[:2]
        ui = (build.HERE.parent / "ui/markers.hlsli").read_text(encoding="utf8")
        self.assertEqual(ui.splitlines()[:2], palette)
        actors = re.findall(r"(\d+)u", palette[0])
        self.assertEqual(len(actors), 88)
        self.assertEqual(actors[87], actors[0])
        self.assertNotEqual(actors[87], actors[80])
        with ZipFile(build.HERE.parent / "assets/lighting.zip") as filters:
            native = filters.read("filter.ll").decode().replace("\r", "")
        self.assertIn("float %lamp.rgb.index, 174.0", lighting.native_body(native, "@cells"))
        self.assertNotIn("lamp.rgb.index", lighting.native_body(native, "@cells", nav_only=True))

    def test_navigation_only_filters(self):
        with ZipFile(build.HERE.parent / "assets/lighting.zip") as filters:
            native = filters.read("filter.ll").decode().replace("\r", "")
            tail = filters.read("f.ll").decode().replace("\r", "")
            front = lighting.native_body(native, "@cells", nav_only=True)
            grid = lighting.navigation_grid(tail)
        for variant in (front, lighting.native_body(native, "@cells")):
            self.assertEqual(variant.count("addrspace(3)* @cells"), 2)
            for loop, cursor, offset in ((3, 1, 0), (5, 3, 32)):
                q = f"%quick{loop}"
                self.assertIn(f"{q}.active = icmp ult i32 %dx.v32.r19.{cursor}, 1024", variant)
                self.assertIn(f"{q}.addr = add i32 {q}.ix, {offset}", variant)
                self.assertIn(f"%nav{loop}.delta = select i1 {q}.omit, i32 {q}.span, i32 1", variant)
        self.assertNotIn("quick3.filter:", front)
        # The former player marker is now a valid native light in both modes.
        for ir in (lighting.native_body(native, "@cells"), tail, front, grid):
            self.assertNotIn("4.762500e+01", ir)
            self.assertEqual(ir.count("4.862500e+01"), 2)
            self.assertEqual(ir.count("1.286250e+02"), 2)
        for ir in (front, grid):
            self.assertEqual(ir.count("3.226250e+02"), 2)
            self.assertNotIn("5.196250e+02", ir)
            self.assertNotIn("0x3FB3333340000000", ir)
        self.assertNotIn("lamp.skip", front)
        self.assertIn("float %r437, 4.862500e+01", grid)
        self.assertNotIn("float %r454, 4.862500e+01", grid)
        self.assertIn("!{i32 8, i32 1, i32 8}", grid)
        self.assertNotIn(("2", "12"), lighting.resources(grid))

    def test_shared_signal_ranges(self):
        # Only skip endpoints already rejected by both native filter loops.
        with ZipFile(build.HERE.parent / "assets/lighting.zip") as filters:
            source = filters.read("f.ll").decode().replace("\r", "")
        ir = lighting.patch_native(source, lighting.resources(source))
        self.assertEqual(ir.count("call void @dx.op.textureStore.f32("), 4)
        self.assertIn("i32 126, i32 %c)", ir)  # Independent three-row start.
        grid = (build.HERE / "monster/common.hlsli").read_text()
        skip = grid.split("bool signalLight(", 1)[1].split("}", 1)[0].replace(" ", "")
        self.assertIn("lights[row+1u].w", skip)
        self.assertIn("lights[row+uint(four)].w", skip)
        self.assertIn("constfloatlast=322.625f;", skip)
        skip = skip.replace("r<=last", "r<=519.625f")
        self.assertIn("constfloatlast=519.625f;", skip)
        self.assertIn("frac(r)==.625f&&(r==48.625f||", skip)
        ranges = re.findall(r"r>=(\d+\.625)f&&r<=(\d+\.625)f", skip)
        self.assertEqual(len(ranges), 4)
        for radius in ("%109", "%437"):
            self.assertIn(f"fcmp fast oeq float {radius}, 4.862500e+01", ir)
            for lo, hi in ranges:
                self.assertIn(f"fcmp fast oge float {radius}, {float(lo):.6e}", ir)
                self.assertIn(f"fcmp fast oge float {float(hi):.6e}, {radius}", ir)
        self.assertIn("if(four&&", skip)
        self.assertIn("asuint(lights[row+3u].y)==0xfbffffffu", skip)
        self.assertIn("icmp eq i32 %133, -67108865", ir)
        for value in re.findall(r"r==(\d+)\.f", skip):
            self.assertIn(f"fadd fast float %109, -{float(value):.6e}", ir)
