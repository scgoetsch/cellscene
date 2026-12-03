"""Looking: the parts that need no renderer."""
import struct
import sys
import unittest
import zlib

from support import swapped

from cellscene import look

SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100" width="2in" height="1in">'
       '<rect x="10" y="10" width="50" height="50" fill="#336699"/></svg>')


def png(width, height, lines, kind=2):
    """A PNG from scanlines that already carry their filter byte."""
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    head = struct.pack(">IIBBBBB", width, height, 8, kind, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head)
            + chunk(b"IDAT", zlib.compress(b"".join(lines))) + chunk(b"IEND", b""))


class Blank(unittest.TestCase):
    PIXEL = bytes((10, 20, 30))

    def test_one_colour_is_blank_whichever_way_the_rows_are_filtered(self):
        w, h = 7, 5
        plain = b"\x00" + self.PIXEL * w
        sub = b"\x01" + self.PIXEL + bytes(3 * (w - 1))
        for name, later in (("none", plain), ("sub", sub), ("up", b"\x02" + bytes(3 * w)),
                            ("average", b"\x03" + bytes((5, 10, 15)) + bytes(3 * (w - 1))),
                            ("paeth", b"\x04" + bytes(3 * w))):
            with self.subTest(filter=name):
                self.assertTrue(look.png_is_blank(png(w, h, [plain] + [later] * (h - 1))))

    def test_one_pixel_out_is_not_blank(self):
        w, h = 7, 5
        plain = b"\x00" + self.PIXEL * w
        last = b"\x00" + self.PIXEL * (w - 1) + bytes((10, 20, 31))
        self.assertFalse(look.png_is_blank(png(w, h, [plain] * (h - 1) + [last])))
        up = b"\x02" + bytes(3 * (w - 1)) + bytes((0, 0, 1))
        self.assertFalse(look.png_is_blank(png(w, h, [plain] * (h - 1) + [up])))

    def test_a_png_it_cannot_read_is_not_called_blank(self):
        sixteen_bit = bytearray(png(2, 2, [b"\x00" + bytes(6)] * 2))
        sixteen_bit[24] = 16
        self.assertFalse(look.png_is_blank(bytes(sixteen_bit)))


class Seeing(unittest.TestCase):
    def test_the_view_box_is_read_from_the_file(self):
        self.assertEqual(look.view_box(SVG), (0.0, 0.0, 200.0, 100.0))
        with self.assertRaises(look.NotRendered):
            look.view_box("<svg xmlns='http://www.w3.org/2000/svg'></svg>")
        with self.assertRaises(look.NotRendered):
            look.view_box("not an svg")

    def test_a_crop_changes_the_window_and_nothing_else(self):
        text, step = look.through(SVG, (10, 20, 80, 40), bg="none")
        self.assertIsNone(step)
        self.assertIn('viewBox="10 20 80 40"', text)
        self.assertIn('width="80"', text)
        self.assertIn('<rect x="10" y="10" width="50" height="50" fill="#336699"/>', text)
        self.assertNotIn("look-paper", text)

    def test_paper_goes_under_the_drawing_and_the_grid_over_it(self):
        text, step = look.through(SVG, (0, 0, 200, 100), grid=True)
        self.assertEqual(step, 20)
        self.assertLess(text.index("look-paper"), text.index("#336699"))
        self.assertLess(text.index("#336699"), text.index("look-grid"))
        self.assertIn(">100</text>", text)

    def test_tiles_cover_the_region_and_overlap(self):
        tiles = look.tile_boxes((0, 0, 300, 200), 2, 3)
        self.assertEqual([name for name, _ in tiles], ["r1c1", "r1c2", "r1c3", "r2c1", "r2c2", "r2c3"])
        self.assertEqual(min(b[0] for _, b in tiles), 0)
        self.assertEqual(max(b[0] + b[2] for _, b in tiles), 300)
        self.assertEqual(max(b[1] + b[3] for _, b in tiles), 200)
        (_, a), (_, b) = tiles[0], tiles[1]
        self.assertGreater(a[0] + a[2], b[0])

    def test_with_no_renderer_it_says_so_instead_of_writing_nothing(self):
        with swapped(look.shutil, "which", lambda name: None):
            keep = sys.modules.get("cairosvg", "absent")
            sys.modules["cairosvg"] = None            # makes `import cairosvg` fail
            try:
                with self.assertRaises(look.NotRendered) as e:
                    look.find_renderer()
                self.assertIn("rsvg-convert", str(e.exception))
            finally:
                if keep == "absent":
                    del sys.modules["cairosvg"]
                else:
                    sys.modules["cairosvg"] = keep


if __name__ == "__main__":
    unittest.main()
