"""Variable-length caption packing and GPU sampling, independent of HUD layout."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from PIL import Image, ImageChops

import adaptive
import compiler
import render
import styles
import typeface


EXAMPLES = ("Underground Passage Level 2", "赫拉迪姆法杖的杖身",
            "jW  冰冻高地  Waypoint", "i" * 40, "W", "iiiii", "WWWWW", "jQÉ.g")


def probe(mode, names, style):
    # Place text on exact texel centres in separate strips. At half-texel
    # offsets, the second channel must blend the two adjoining letters.
    header = "#define NAV_EDGE 2\n#define NAV_STYLE " + ("2" if mode == "edge" else "1") + "\n"
    source = header + adaptive.atlas(names, style, mode, active=range(1, len(EXAMPLES)+1))
    source += """
float4 main(float4 pixel:SV_Position) : SV_Target {
    uint id = uint(pixel.y) / 26 + 1;
    float2 p = float2(pixel.x - 4. - .5 * labelWidth(id), uint(pixel.y) % 26 + .5 - 13.);
    return float4(textCoverage(id, p), textCoverage(id, p+float2(.5,0.)), 0., 1.);
}
"""
    with TemporaryDirectory(prefix="nav-text-") as d:
        path = Path(d) / "probe.hlsl"
        path.write_text(source, encoding="ascii")
        binary = path.with_suffix(".cso")
        args = [compiler.FXC, "/nologo", "/T", "ps_5_0", "/E", "main", "/O3",
                "/I", styles.HERE, "/Fo", binary, path]
        subprocess.run(args, check=True, timeout=120, creationflags=subprocess.CREATE_NO_WINDOW)
        return render.render_rgb(binary.read_bytes(), mode, "showcase", 640, 480, background="flat")


class AdaptiveAtlasTests(unittest.TestCase):
    def test_double_density_tiles(self):
        names = [""] * typeface.LABEL_COUNT
        names[1:4] = ["传送点", "jW i", "传送点"]
        for mode in ("edge", "head"):
            style = dict(font="yahei", fontSize=21)
            w, h, glyphs, lines = adaptive._measure(names, style, mode)
            data = adaptive.double_pixels(names, style, mode)
            chars = list(dict.fromkeys(c for _, letters in lines for _, _, c in letters))
            self.assertEqual(len(data), w*h*len(chars))
            for i, char in enumerate(chars):
                tile = data[i*w*h:(i+1)*w*h]
                samples = bytes((v >> n) & 3 for v in tile for n in (0, 2, 4, 6))
                image = Image.frombytes("L", (2*w, 2*h), samples)
                original = Image.frombytes("L", (w, h), glyphs[char].ink)
                self.assertNotEqual(image.tobytes(), original.resize(image.size, Image.Resampling.NEAREST).tobytes())
                self.assertTrue(all(abs(a-2*b) <= 2 for a,b in zip(image.getbbox(), original.getbbox())))

    def test_proportional_metrics(self):
        names = styles.NAMES.copy()
        names[1:1+len(EXAMPLES)] = EXAMPLES
        for mode in ("edge", "head", "feet"):
            s = styles.defaults(mode)
            widths = adaptive.widths(names, s)
            self.assertGreater(widths[7], widths[6] * 2)
            self.assertTrue(all(0 < widths[i] < 360 for i in range(1, 9)))
            self.assertEqual(widths[0], 0)
            partial = adaptive.atlas(names, s, mode, active={1, 2})
            self.assertIn(f"#define ADAPTIVE_MAX_WIDTH {max(widths)}.0", partial)
            self.assertLess(len(partial), len(adaptive.atlas(names, s, mode)))

    def test_gpu_sampler(self):
        names = styles.NAMES.copy()
        names[1:1+len(EXAMPLES)] = EXAMPLES
        self.addCleanup(render.close)
        for mode in ("head", "edge"):
            s = styles.defaults(mode)
            w, h, glyphs, lines = adaptive._measure(names, s, mode)
            actual = probe(mode, names, s)
            # Composite the source glyphs directly. The shader instead decodes
            # all bitfields, looks up groups of four and samples across seams.
            expected = Image.new("L", actual.size)
            for i in range(len(EXAMPLES)):
                _, letters = lines[i+1]
                for x, y, c in letters:
                    tile = Image.frombytes("L", (w,h), glyphs[c].ink)
                    expected.paste(tile, (4+x, 26*i + (26-h)//2 + y))
            expected = expected.point([round(255*(i/3))
                                       for i in range(4)] + [0]*252)
            difference = ImageChops.difference(expected, actual.getchannel("R"))
            self.assertIsNone(difference.getbbox(), mode)
            blend = Image.blend(expected, ImageChops.offset(expected,-1,0), .5)
            error = ImageChops.difference(blend, actual.getchannel("G"))
            self.assertLessEqual(error.getextrema()[1], 1, mode)

    def test_full_budget(self):
        ids = [i for i, v in enumerate(styles.NAMES) if v]
        names = styles.NAMES.copy()
        for j, i in enumerate(ids):
            names[i] = "".join(chr(0x4e00 + (40*j+t) % 320) for t in range(40))
        self.assertEqual(len(set("".join(names))), 320)
        for mode in ("head", "edge"):
            style = styles.defaults(mode)
            self.assertEqual(max(adaptive.widths(names, style)), 360)
            text = adaptive.atlas(names, style, mode)
            self.assertLessEqual(text.count("uint4(") + 44 + 8, 4096 - 200)
        names[ids[0]] += "x"
        with self.assertRaises(ValueError):
            adaptive.atlas(names, style, mode)


if __name__ == "__main__":
    unittest.main()
