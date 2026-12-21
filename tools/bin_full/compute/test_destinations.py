"""Verify the data assumptions behind the destination shortcuts without a GPU."""

from itertools import combinations
import json
import random
import re
import unittest

from . import build


def words(file, loader):
    path = build.core.SOURCE / "map" / (file + ".hlsli")
    block = path.read_text(encoding="utf-8").split("void " + loader + "(){")[1].split("}")[0]
    return {4*int(row)+j: int(word.rstrip("u"), 0)
            for row, values in re.findall(r"lookup\[(\d+)\]=uint4\((.*?)\);", block)
            for j, word in enumerate(values.split(","))}


class DestinationTests(unittest.TestCase):
    def test_skipped_permutations(self):
        table = words("field", "initFields")
        base, multiplier = 1 << 32, 0x6ac690c5
        modulus = multiplier*base-1
        for count in range(1, 26):
            i = (987+count)*4
            for offset, draws in ((0, 1), (2, 2)):
                pair = table[i+offset] + base*table[i+offset+1]
                self.assertEqual(pair, pow(multiplier, 8*count-draws, modulus))

        def draw(state):
            return multiplier*(state % base)+state//base

        rng = random.Random(95039)
        for start in [1, base-1, base, 666*base, modulus-1] + [
                rng.randrange(1, modulus) for _ in range(256)]:
            expected = start
            y, x = divmod(start, base)
            for swaps in range(1, 101):
                expected = draw(draw(expected))
                got = start
                if swaps >= 4:
                    i = (987+swaps//4)*4
                    carry, low = divmod(x*table[i]+y*table[i+2], base)
                    high = x*table[i+1]+y*table[i+3]+carry
                    self.assertLess(high, 2*modulus)
                    got = ((high % modulus)+low*multiplier) % modulus
                for _ in range(2*(swaps % 4)):
                    got = draw(got)
                self.assertEqual(expected, got)

    def test_highest_matching_stop(self):
        # Normal, Nightmare and Hell stop counts are nondecreasing. A group
        # of equal counts has one layout, even if one rule is already excluded.
        for stops in ((12, 24, 36), (6, 12, 24), (6, 12, 20), (6, 12, 16),
                      (6, 12, 12), (10, 16, 16), (12, 48, 48)):
            for allowed in range(1, 8):
                for compatible in range(8):
                    match = allowed & compatible
                    selected = None
                    for n in sorted(set(stops)):
                        if any(n == count and match & (1 << i) for i, count in enumerate(stops)):
                            selected = n
                    self.assertEqual(selected, stops[match.bit_length()-1] if match else None)

    def test_border_search_anchors(self):
        # Use the actual check table. Out-of-range anchors remain correct
        # through the full-search fallback but lose the indexing shortcut.
        table = words("field", "initFields")
        for stage, base in ((0, 18), (2, 8), (3, 4)):
            first = table[937] >> (6*stage) & 63
            count = table[938] >> (5*stage) & 31
            for group in range(first, first+count):
                desc = table[3*group]
                offset = 0
                if stage == 0 and group % 5 in (0, 4):
                    offset = (desc & 15)-1
                elif stage == 2:
                    offset = (2, 4, 2, 0)[group % 4]
                self.assertLess(offset, desc >> 16)
                index = table[3*group+1]+offset
                tile = ((table[156+index//2] >> (15*(index % 2))) & 255)-2
                self.assertIn(tile, range(base, base+5), (stage, group))

    def test_substitution_footprints_and_early_exits(self):
        # Direct reads and writes are safe only inside the tested footprint.
        # A stamped cave has bit 0x200 set, so no free rectangle can cover
        # it. Outside the rectangle only an exact non-cave tile may change.
        t = words("field", "initFields")
        caves = {24, 25, 51, 52}
        groups = set()
        for stage in range(4):
            first = t[937] >> (6*stage) & 63
            count = t[938] >> (5*stage) & 31
            groups.update(range(first, first+count))
        self.assertEqual(groups, set(range(52)))
        for group in sorted(groups):
            desc, start, variants = (t[3*group+k] for k in range(3))
            width, height = desc & 15, desc >> 4 & 15
            rect = t[939+group//2] >> (15*(group % 2)) & 32767
            y, x = divmod(rect & 255, 10)
            w, h = rect >> 8 & 15, rect >> 12
            self.assertLessEqual(x+w, width)
            self.assertLessEqual(y+h, height)
            protected = {(x+i, y+j) for i in range(w) for j in range(h)}
            for index in range(start, start+(desc >> 16)):
                check = t[156+index//2] >> (15*(index % 2)) & 32767
                i, j = check >> 8 & 15, check >> 12
                self.assertLess(i, width)
                self.assertLess(j, height)
                if (check & 255) != 68 and (check & 255)-2 not in caves:
                    protected.add((i, j))
            for k in range(width*height*max(1, desc >> 8 & 255)):
                index = variants+k
                bank = t[586+index//12] >> (9*(index//4 % 3)) & 511
                code = t[279+bank] >> (8*(index % 4)) & 255
                if code == 68:
                    continue
                self.assertIn((k % width, k//width % height), protected, (group, k))
                if code >= 2:
                    tile = code-2
                    self.assertIn(tile, range(4, 24))
                    info = t[984+tile//6] >> (5*(tile % 6)) & 31
                    self.assertEqual(t[965+info] & 255, 0x11, (group, tile))

    def test_desert_interiors_are_disjoint(self):
        # One measured waypoint can add at most one history bonus per row.
        atlas = words("atlas", "loadAtlas2")
        for row in range(360):
            packed = atlas[23*4+row]
            origins = []
            for i, shift in enumerate((0, 8, 18), 1):
                width = i+3
                origins.append(tuple(115-10*i+2*((packed >> (shift+axis*width)) & ((1 << width)-1))
                                     for axis in (0, 1)))
            for left, right in combinations(origins, 2):
                self.assertGreaterEqual(max(abs(a-b) for a, b in zip(left, right)), 10, row)

    def test_decorations_have_no_targets(self):
        # The post-growth shuffle uses mask values 0..14, adding 15 to
        # these room family bases. It may consume RNG, never add a pin.
        warps = words("first", "loadWarps")
        stations = json.loads((build.HERE.parents[2] / "config/maze_waypoints.json").read_bytes())
        for base in (52, 108, 167, 205, 257):
            for preset in range(base+15, base+30):
                self.assertNotIn(str(preset), stations)
                i = 4*preset
                index = (warps[710+i//5] >> (6*(i % 5))) & 63
                self.assertEqual(warps[672+index], 0, preset)

    def test_variable_warps(self):
        # All targets with multiple files outside Act I. 336 is fixed
        # to file 0 by the sewer rule. Recheck buildMaze if this grows.
        data = words("banks", "loadRoomRows")
        variable = set()
        for i in range(272*4):
            piece = (data[988*4+i//4] >> (8*(i % 4))) & 255
            desc = data[1056*4+piece]
            if desc >> 24 and (desc & 7) > 1:
                variable.add(i)
        self.assertEqual(variable, {336, *range(444, 452), *range(695, 703), 852, *range(1074, 1082)})
