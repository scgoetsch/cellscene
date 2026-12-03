"""The font reader and the Style: what is measured, and what is refused."""
import tempfile
import unittest
from pathlib import Path

from support import Stage, Style, View

from cellscene import Font
from cellscene.font import BUNDLED_FONT


class Fonts(unittest.TestCase):
    def setUp(self):
        self.font = Font(BUNDLED_FONT)

    def test_the_bundled_font_is_liberation_sans_bold_with_its_licence_beside_it(self):
        self.assertEqual(Path(BUNDLED_FONT).name, "LiberationSans-Bold.ttf")
        licence = (Path(BUNDLED_FONT).parent / "LICENSE-OFL.txt").read_text(encoding="utf-8")
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", licence)
        self.assertEqual(self.font.upm, 2048)

    def test_a_line_measures_as_the_sum_of_its_advances(self):
        cmap, adv = self.font.cmap, self.font.adv
        width = self.font.measure("WASP")[0]
        self.assertAlmostEqual(width, sum(adv[cmap[ord(c)]] for c in "WASP") / 2048, places=9)
        self.assertGreater(self.font.measure("WW")[0], self.font.measure("ii")[0])

    def test_kerning_is_read_from_the_font_and_left_out_of_the_measure(self):
        self.assertAlmostEqual(self.font.kerning("WA"), -113 / 2048, places=9)
        self.assertEqual(self.font.kerning("HH"), 0.0)
        self.assertLess(self.font.kerning("WASP"), 0.0)

    def test_a_file_that_is_not_a_truetype_font_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d) / "not_a_font.ttf"
            bad.write_bytes(b"this is not a font file at all" * 20)
            with self.assertRaises(Exception):
                Font(bad)


class Styles(unittest.TestCase):
    def test_a_body_colour_can_be_a_name_a_hex_or_three_colours(self):
        s = Style()
        self.assertEqual(s.tint("orange")[0], "orange")
        name, base, pale, ink = s.tint("#102030")
        self.assertEqual((name, base, ink), ("c102030", "#102030", "white"))
        self.assertEqual(s.tint("#f0f0a0")[3], "ink")
        self.assertEqual(s.tint(("#30343f", "#8d93a5", "white")), ("c30343f", "#30343f", "#8d93a5", "white"))

    def test_a_misspelt_colour_is_refused_and_the_message_lists_the_names(self):
        s = Style()
        with self.assertRaises(KeyError) as e:
            s.tint("orang")
        self.assertIn("orange", str(e.exception))
        with self.assertRaises(KeyError):
            s.colour("bleu")
        self.assertEqual(s.colour("#3f86cf"), "#3f86cf")

    def test_a_misspelt_colour_never_reaches_the_file(self):
        st = Stage(View((0, 0, 400, 300), 50.0), "T")
        with self.assertRaises(KeyError):
            st.arrow("a", [(20, 20), (200, 20)], "bleu")
        with self.assertRaises(KeyError):
            st.protein("P", "orang", "P", (200, 150), 120, 60)

    def test_an_arrow_shorter_than_its_head_is_refused(self):
        st = Stage(View((0, 0, 400, 300), 50.0), "T")
        with self.assertRaises(ValueError):
            st.arrow("stub", [(20, 20), (24, 20)], "blue")

    def test_write_refuses_to_replace_a_file(self):
        st = Stage(View((0, 0, 400, 300), 50.0), "T")
        st.protein("P", "orange", "P", (200, 150), 120, 60)
        with tempfile.TemporaryDirectory() as d:
            target = st.write(Path(d) / "t.svg")
            first = target.read_text(encoding="utf-8")
            with self.assertRaises(FileExistsError):
                st.write(target)
            st.write(target, overwrite=True)
            self.assertEqual(target.read_text(encoding="utf-8"), first)

    def test_type_sized_in_ems_is_the_size_asked_for(self):
        st = Stage(View((0, 0, 400, 300), 50.0), "T")
        st.text("Caption", "Caption", (200, 150), 0.5)       # half a unit of 50 px
        self.assertIn('font-size="25"', st.svg())


if __name__ == "__main__":
    unittest.main()
