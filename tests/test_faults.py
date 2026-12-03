"""Break the kit on purpose and see whether the checks notice.

A check that has never failed has not been shown to work. Each case damages the kit in one way
and requires the check that is meant to catch that damage to fail. A crash does not count.
"""
import math
import random
import unittest

from support import Stage, example, failed, overlap, squeezed, swapped, with_style

from cellscene import stage as stage_module

REAL = {n: getattr(Stage, n) for n in ("label", "text", "arrow", "_def", "_lipid_defs", "_put",
                                       "_type")}


def label_off(self, body_name, text, at, angle):
    return REAL["label"](self, body_name, text, (at[0] + 70, at[1]), angle)


def caption_off(self, name, body, at, size, *a, **k):
    return REAL["text"](self, name, body, (at[0] + 500, at[1]) if name == "Text_cell_b" else at,
                        size, *a, **k)


def undashed(self, name, pts, colour, dotted=False, both=False, scale=1.0, **k):
    rec = REAL["arrow"](self, name, pts, colour, False, both, scale, **k)
    rec["dotted"] = dotted
    return rec


def one_head(self, name, pts, colour, dotted=False, both=False, scale=1.0, **k):
    rec = REAL["arrow"](self, name, pts, colour, dotted, False, scale, **k)
    rec["both"] = both
    return rec


def off_tip(self, name, pts, colour, dotted=False, both=False, scale=1.0, **k):
    rec = REAL["arrow"](self, name, pts, colour, dotted, both, scale, **k)
    rec["pts"] = rec["pts"][:-1] + [(rec["pts"][-1][0] + 1.5, rec["pts"][-1][1])]
    return rec


def twice(self, name, body, at, size, *a, **k):
    REAL["text"](self, name, body, at, size, *a, **k)
    return REAL["text"](self, name, body, at, size, *a, **k)


def no_rod_gradients(self, key, xml):
    return key if key.startswith("Rod_") else REAL["_def"](self, key, xml)


def stretched(self, k):
    return REAL["_lipid_defs"](self, k).replace(
        '<use xlink:href="#Lipid_head', '<use transform="scale(1.3 1)" xlink:href="#Lipid_head')


def with_filter(self, layer, depth, xml):
    return REAL["_put"](self, layer, depth, xml.replace('<rect id="Backdrop',
                                                        '<filter id="f"/><rect id="Backdrop'))


def reworded(self, name, body, *a, **k):
    xml, info = REAL["_type"](self, name, body, *a, **k)
    return (xml.replace(">Kinase<", ">K1nase<") if body == "Kinase" else xml), info


def every_other(real):
    def thinned(*a, **k):
        return real(*a, **k)[::2]
    return thinned


def a_gap_in_the_ring(pts, step, phase=0.0):
    return REAL_AROUND(pts, step, phase)[:-6]


REAL_ALONG, REAL_AROUND = stage_module.spread_along, stage_module.spread_around


class Unseeded:
    """Stands in for the random module: every generator it hands out ignores its seed."""

    @staticmethod
    def Random(seed=None):
        return random.Random()


# what is done, the scene it is done to, the check that has to fail, how it is done
CASES = [
    ("lipids spaced 0.40 apart instead of 0.52", with_style("protrusion", spacing=0.40),
     "no two heads of a row overlap", None),
    ("leaflets pushed a whole unit from the midplane", with_style("protrusion", leaflet=1.0),
     "facing membranes never touch", None),
    ("two membranes whose front rows clear and whose fifth rows meet", squeezed,
     "facing membranes never touch", None),
    ("labels never lifted above a nearer body", overlap, "no label is covered",
     (Stage, "hidden_by", lambda self, label: [])),
    ("labels placed 70 px to the right", "protrusion", "every label lies inside its own body",
     (Stage, "label", label_off)),
    ("a caption pushed 500 px to the right", "protrusion", "all text is inside the frame",
     (Stage, "text", caption_off)),
    ("dotted arrows drawn solid", "protrusion", "arrows are strokes", (Stage, "arrow", undashed)),
    ("double arrows given one head", "swatches", "arrows are strokes", (Stage, "arrow", one_head)),
    ("a head 1.5 px off its curve's end", "protrusion", "arrows are strokes",
     (Stage, "arrow", off_tip)),
    ("a caption written twice under one id", "protrusion", "every id is used once",
     (Stage, "text", twice)),
    ("rod gradients never defined", "protrusion", "every instance and gradient reference resolves",
     (Stage, "_def", no_rod_gradients)),
    ("lipid heads stretched 1.3x sideways", "protrusion", "a lipid is one reused head",
     (Stage, "_lipid_defs", stretched)),
    ("a filter slipped into the file", "protrusion", "nothing but shapes",
     (Stage, "_put", with_filter)),
    ("one label's word changed in the file", "protrusion", "live <text> with its words intact",
     (Stage, "_type", reworded)),
    ("every other lipid of an open membrane left out", "vesicles", "as many as its length",
     (stage_module, "spread_along", every_other(REAL_ALONG))),
    ("six lipids missing from each ring of a vesicle", "vesicles", "as many as its length",
     (stage_module, "spread_around", a_gap_in_the_ring)),
    ("filaments and mottling thrown by dice that ignore their seed", "protrusion",
     "the same input writes the same bytes twice", (stage_module, "random", Unseeded)),
]


class Faults(unittest.TestCase):
    def test_the_scenes_are_clean_before_and_after(self):
        for scene in ("protrusion", "vesicles", "swatches"):
            self.assertEqual(failed(example(scene).stage), [])
        self.assertEqual(failed(overlap), [])

    def test_every_deliberate_fault_is_caught_by_its_check(self):
        for title, scene, expect, patch in CASES:
            with self.subTest(fault=title):
                make = example(scene).stage if isinstance(scene, str) else scene
                if patch is None:
                    got = failed(make)
                else:
                    with swapped(*patch):
                        got = failed(make)
                self.assertTrue(any(expect in name for name in got),
                                f"MISSED: {title!r} should fail {expect!r}; failed: {got or 'nothing'}")
                self.assertEqual(failed(make) if patch else [], [], "the fault must be undone")

    def test_the_squeezed_pair_is_a_fault_the_front_rows_do_not_show(self):
        """The fifth rows meet while the front rows are far apart, so a check that read only
        the front row would pass this scene."""
        st = squeezed()
        a, b = (mem["rows"] for mem in st.pairs[0]["lipids"])
        unit, need = st.v.U, 2 * st.s.head_r + 0.05

        def closest(row_a, row_b):
            return min(math.dist(p, q) for p, _ in row_a for q, _ in row_b) / unit

        self.assertGreater(closest(a[("row", 0)], b[("row", 0)]), 2 * need)
        self.assertLess(closest(a[("row", 4)], b[("row", 4)]), need)


if __name__ == "__main__":
    unittest.main()
