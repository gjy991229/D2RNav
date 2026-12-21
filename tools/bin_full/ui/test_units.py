"""Check the two uncompressed SpA1 layouts without any game installation."""

from hashlib import sha256
from io import BytesIO
import struct
import unittest
import zipfile

from tools.bin_full import build, resources
from tools.bin_full.ui import units


class UnitsTests(unittest.TestCase):
    def test_artwork_roundtrip(self):
        manifest = resources.read_json("manifest.json")
        with zipfile.ZipFile(build.BASE) as z:
            for key in sorted(units.FILES):
                with self.subTest(key=key):
                    raw = z.read(resources.PREFIX + key)
                    wide = units.widen(raw)
                    width, height = struct.unpack_from("<II", wide, 8)
                    self.assertEqual((width, height), (16368, 1264 if ".lowend." in key else 2524))
                    self.assertEqual(struct.unpack_from("<I", wide, 20)[0], 8)
                    self.assertEqual(struct.unpack_from("<H", wide, 6)[0], width // 8 - 2)
                    self.assertEqual(struct.unpack_from("<I", wide, 32)[0], width * height * 4)
                    self.assertEqual(sha256(wide).hexdigest(), manifest[key])
                    # Includes every native colour, frame padding and header field.
                    self.assertEqual(units.narrow(wide), raw)
                    del wide
                    with BytesIO() as dst:
                        units.write_wide(raw, dst, tall=True)
                        tall = dst.getvalue()
                    width, height = struct.unpack_from("<II", tall, 8)
                    self.assertEqual((width, height), (16368, 2768 if ".lowend." in key else 5536))
                    self.assertEqual(len(tall), 40 + width*height*4)
                    # Max vertical gap between a stored point and a valid camera.
                    unit = .9375 if ".lowend." in key else .46875
                    self.assertGreater((height/2-2)*unit, 804*1.6 + 9)
                    self.assertEqual(units.narrow(tall), raw)
                    del tall, raw

    def test_reject_unknown_artwork(self):
        # Width and height alone do not guarantee that the rest is transparent.
        with self.assertRaises(ValueError):
            units.widen(struct.pack("<8xII", 7968, 668))


if __name__ == "__main__":
    unittest.main()
