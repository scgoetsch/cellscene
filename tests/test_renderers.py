"""What needs a renderer: looking, and the comparison of cairosvg with librsvg.

Skipped when cairosvg, Pillow or rsvg-convert is missing, unless CELLSCENE_REQUIRE_RENDERERS is
set: then a missing renderer fails, because a comparison that did not run is not one that passed.
"""
import re
import tempfile
import unittest
from pathlib import Path

from support import EXAMPLES, example, faint, failed, renderers_or_skip

from cellscene import look, renderers

QUIET = lambda *a: None  # noqa: E731


def once(pattern, change, pick=0):
    """-> a function that rewrites one match of `pattern`; it is an error to change nothing."""
    def spoil(svg):
        found = list(re.finditer(pattern, svg))
        m = found[pick if pick >= 0 else len(found) // 2]
        out = svg[:m.start()] + change(m) + svg[m.end():]
        assert out != svg
        return out
    return spoil


def lighter(m):          # every stop of one gradient, 12 of 255 levels up
    return re.sub(r'stop-color="#([0-9a-f]{6})"', lambda c: 'stop-color="#' + "".join(
        f"{min(255, int(c.group(1)[i:i + 2], 16) + 12):02x}" for i in (0, 2, 4)) + '"', m.group(0))


def every_size(svg):
    out = re.sub(r'font-size="([\d.]+)"', lambda m: f'font-size="{float(m.group(1)) * 1.03:.3f}"', svg)
    assert out != svg
    return out


LIPID = r'<g transform="translate\(([-\d.]+) ([-\d.]+)\)">(?=<use)'
FAULTS = [
    ("one lipid 1 px to the right, for librsvg only", "shapes",
     once(LIPID, lambda m: f'<g transform="translate({float(m.group(1)) + 1:.2f} {m.group(2)})">', -1)),
    ("the front lipid heads 12 levels lighter, for librsvg only", "shapes",
     once(r'<radialGradient id="Lipid_head_light_r0".*?</radialGradient>', lighter)),
    ("one protein half a pixel wider, for librsvg only", "shapes",
     once(r'(id="Kinase_shape" rx=")([\d.]+)', lambda m: m.group(1) + f"{float(m.group(2)) + 0.5:g}")),
    ("one lipid missing from the written-out build", "instances",
     once(r'<g transform="translate\([-\d. ]+\)"><path[^>]*/><circle[^>]*/></g>', lambda m: "", -1)),
    ("one label 1 px to the right in the file", "type",
     once(r'(<text id="Label_Kinase" transform="translate\()([-\d.]+)',
          lambda m: m.group(1) + f"{float(m.group(2)) + 1:g}")),
    ("all type 3 % larger in the file", "type", every_size),
]


class Looking(unittest.TestCase):
    def test_each_renderer_draws_each_example(self):
        r = renderers_or_skip(self)
        for name in EXAMPLES:
            svg = example(name).stage().svg()
            for renderer in r.names:
                with self.subTest(example=name, renderer=renderer), tempfile.TemporaryDirectory() as d:
                    said = []
                    code = look.look(svg, name, d, width=700, tiles=(1, 2), renderer=renderer,
                                     say=said.append)
                    self.assertEqual(code, 0)
                    made = sorted(p.name for p in Path(d).iterdir())
                    self.assertEqual(made, [f"{name}.full.png", f"{name}.r1c1.png", f"{name}.r1c2.png"])
                    self.assertEqual(look.png_size((Path(d) / f"{name}.full.png").read_bytes())[0], 700)
                    self.assertFalse(any("BLANK" in line for line in said))

    def test_an_empty_drawing_is_reported_blank(self):
        r = renderers_or_skip(self)
        empty = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100"></svg>'
        for renderer in r.names:
            with self.subTest(renderer=renderer), tempfile.TemporaryDirectory() as d:
                said = []
                self.assertEqual(look.look(empty, "empty", d, width=200, renderer=renderer,
                                           say=said.append), 1)
                self.assertTrue(any("BLANK" in line for line in said))


class TwoRenderers(unittest.TestCase):
    def test_the_two_renderers_agree_on_every_example(self):
        r = renderers_or_skip(self)
        for name in EXAMPLES:
            with self.subTest(example=name):
                verdict = renderers.report(renderers.compare(name, example(name).stage, r), say=QUIET)
                self.assertEqual(verdict, {"shapes": True, "instances": True, "type": True})

    def test_every_deliberate_fault_is_caught(self):
        r = renderers_or_skip(self)
        make = example("protrusion").stage
        for title, kind, spoil in FAULTS:
            with self.subTest(fault=title):
                got = renderers.report(renderers.compare("protrusion", make, r, only=(kind,),
                                                         damage={kind: spoil}), say=QUIET)
                self.assertIs(got.get(kind), False, f"MISSED: {title}")

    def test_faint_instances_are_as_faint_in_both_renderers(self):
        r = renderers_or_skip(self)
        got = renderers.report(renderers.compare("faint", faint, r, only=("shapes", "instances")),
                               say=QUIET)
        self.assertEqual(got, {"shapes": True, "instances": True})

    def test_opacity_written_on_the_instance_is_lost_in_cairosvg_and_caught(self):
        r = renderers_or_skip(self)
        broken = lambda instances=True: faint(instances, on_the_instance=True)   # noqa: E731
        got = renderers.report(renderers.compare("faint", broken, r, only=("shapes", "instances")),
                               say=QUIET)
        self.assertIs(got["instances"], False, "MISSED: cairosvg is expected to ignore it")


class FaintInstances(unittest.TestCase):
    def test_the_check_refuses_opacity_written_on_an_instance(self):
        self.assertEqual(failed(faint), [])
        broken = lambda instances=True: faint(instances, on_the_instance=True)   # noqa: E731
        self.assertEqual(failed(broken), ["every placed instance is in the file, of its symbol, "
                                          "where the scene put it"])


if __name__ == "__main__":
    unittest.main()
