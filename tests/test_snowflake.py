"""The snowflake example: one half-arm described once, an SVG and a Blender relief, and what
holds them to Bentley's photograph.

What needs nothing but Python runs everywhere. Measuring a picture needs Pillow and NumPy,
rendering the SVG needs a renderer, and building the Blender scene needs bpy; those tests skip
without them, except where CELLSCENE_REQUIRE_RENDERERS is set: there a missing renderer,
Pillow or NumPy is a failure.
"""
import contextlib
import hashlib
import importlib
import io
import json
import math
import os
import re
import sys
import unittest

from support import ROOT, failed, renderers_or_skip, swapped

HERE = ROOT / "examples" / "snowflake"


def load_example(folder, names):
    """An example's modules, imported without leaving them in sys.modules or its folder on
    sys.path. Every example has a scene.py and a measure.py of its own, and one process runs
    every example's tests: left under their bare names, the first one imported would be
    handed to all the others."""
    kept = {name: sys.modules.pop(name) for name in names if name in sys.modules}
    path = list(sys.path)
    sys.path.insert(0, str(folder))
    try:
        return [importlib.import_module(name) for name in names]
    finally:
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(kept)
        sys.path[:] = path


scene, measure, drawn, fit, snowflake, report, blender_build = load_example(
    HERE, ("scene", "measure", "drawn", "fit", "snowflake", "report", "blender_build"))

from cellscene.checks import check_scene  # noqa: E402

KINDS = ("DERIVED", "DOCUMENTED", "FITTED", "INVENTED")
PHOTO_SHA256 = "7387676c85584f3c3153dbf64fbb845c52ab71d264bb3bdaaacf419fda549bef"


def quiet(run, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = run(*args)
    return code, out.getvalue()


def pictures_or_skip(case):
    """Pillow and NumPy, which measuring any picture needs; where renderers are required, so
    are they."""
    try:
        import numpy
        import PIL  # noqa: F401
    except ImportError as e:
        if os.environ.get("CELLSCENE_REQUIRE_RENDERERS"):
            raise
        case.skipTest(f"needs numpy and Pillow ({e})")
    return numpy


def on_file():
    return json.loads((HERE / "reference" / "measured.json").read_text(encoding="utf-8"))


def one_mirror_image_missing():
    """scene.instances with the eighth half-arm left out: arm 4 has lost one side."""
    whole = scene.instances()
    return swapped(scene, "instances", lambda: whole[:7] + whole[8:])


FAULTS = (  # what is wrong, how to make it so
    ("five arms", lambda: swapped(scene, "ARMS", 5)),
    ("no mirror images", lambda: swapped(scene, "SIDES", (1,))),
    ("one mirror image missing", one_mirror_image_missing),
    ("an arm turned three degrees", lambda: swapped(scene, "ARM_TURNS", (0.0, 0.0, 3.0, 0.0, 0.0, 0.0))),
)


class TheDescription(unittest.TestCase):
    def test_every_number_says_what_kind_it_is(self):
        kind, kinds = None, {}
        for line in (HERE / "scene.py").read_text(encoding="utf-8").splitlines():
            head = re.match(r"# (?:---- )?(%s)\b" % "|".join(KINDS), line)
            if head:
                kind = head.group(1)
            for name in re.findall(r"^([A-Z][A-Z_, ]*?) = ", line):
                for one in name.split(", "):
                    kinds[one] = kind
        self.assertNotIn(None, kinds.values(), kinds)
        self.assertEqual({kinds[n] for n in kinds}, set(KINDS))
        for name, kind in (("ARMS", "DERIVED"), ("FACET", "DERIVED"), ("GROOVE", "DERIVED"),
                           ("PRINT", "DOCUMENTED"), ("SCALE", "DOCUMENTED"),
                           ("PLATE", "FITTED"), ("BRANCHES", "FITTED"), ("ARM_DIRECTION", "FITTED"),
                           ("FIELD_RADIUS", "FITTED"), ("GREYS", "FITTED"), ("ARM_TURNS", "INVENTED"),
                           ("FRAME", "INVENTED"), ("RIDGE", "INVENTED"), ("RIDGE_GREY", "INVENTED"),
                           ("THICK", "INVENTED")):
            self.assertEqual(kinds[name], kind, name)

    def test_it_has_no_scale(self):
        self.assertIsNone(scene.SCALE)
        got = on_file()                     # the scan is the shape the record gives the print
        self.assertAlmostEqual(got["width"] / got["height"], scene.PRINT[0] / scene.PRINT[1], delta=0.01)

    def test_one_half_arm_twelve_times(self):
        where = scene.instances()
        self.assertEqual(len(where), 12)
        for k in range(6):
            (a, side_a), (b, side_b) = where[2 * k], where[2 * k + 1]
            self.assertAlmostEqual(a, scene.ARM_DIRECTION + 60.0 * k)
            self.assertEqual((a, side_a, side_b), (b, 1, -1))
        self.assertEqual(len(scene.crystal()), 1 + 12 * len(scene.half_arm()))
        for place in scene.symmetry():
            self.assertLess(place, 1e-9)

    def test_the_half_arm_is_made_as_ice_is(self):
        pieces = {name: (poly, ridge) for name, poly, ridge in scene.half_arm()}
        self.assertEqual(set(pieces), {"rib", "inner", "ring", "outer", "twig"})
        self.assertAlmostEqual(scene.reach(), scene.TIP)            # nothing reaches past the tip
        self.assertIn((scene.TIP, 0.0), pieces["rib"][0])
        for name in ("inner", "ring", "outer"):
            (ax, ay), (bx, by), _ = pieces[name][1]
            self.assertEqual(ay, 0.0)                               # it starts on the arm's axis,
            self.assertTrue(0.0 < ax < scene.TIP)
            self.assertAlmostEqual(math.degrees(math.atan2(by - ay, bx - ax)), scene.ARM_STEP)      # at 60 degrees
            before, tip, after = pieces[name][0][1:4]               # and ends in a 120-degree corner
            turn = math.degrees(math.atan2(before[1] - tip[1], before[0] - tip[0])
                                - math.atan2(after[1] - tip[1], after[0] - tip[0])) % 360.0
            self.assertAlmostEqual(min(turn, 360.0 - turn), scene.FACET, places=6)
        (ax, ay), (bx, by), _ = pieces["twig"][1]
        self.assertAlmostEqual(ay, by)                              # the twig runs parallel to the arm
        self.assertTrue(scene.inside(pieces["ring"][0], ax, ay))    # from inside the ring branch
        self.assertTrue(scene.RIB < scene.SPEAR and scene.SPEAR_FROM < scene.SPEAR_WIDEST < scene.TIP)

    def test_every_ridge_lies_on_its_own_ice_and_its_groove_inside_the_plate(self):
        for name, poly, (a, b, wide) in scene.half_arm():
            corners = scene.strip(a, b, wide)
            mx, my = sum(x for x, _ in corners) / 4, sum(y for _, y in corners) / 4
            for x, y in corners:
                x, y = x + 0.01 * (mx - x), y + 0.01 * (my - y)     # a hair inside the strip
                if name == "rib":
                    y = abs(y)                      # the rib's other half is the mirror image's
                self.assertTrue(scene.inside(poly, x, y), (name, x, y))
            self.assertLess(wide * math.tan(math.radians(scene.GROOVE)), scene.THICK, name)
        # lit from straight above, the groove's side reads as the ridge's grey
        self.assertAlmostEqual(scene.linear(scene.grey("ice")) * math.cos(math.radians(scene.GROOVE)),
                               scene.linear(scene.grey("ridge")))
        edge = (scene.grey("field") + scene.grey("ice")) / 2
        self.assertGreater(scene.grey("ridge"), edge + 0.05)       # and is not taken for the field

    def test_it_gives_back_the_photographs_profile_along_and_across_an_arm(self):
        photo, described = on_file()["average"], scene.average()
        apart = scene.apart(photo, described)
        self.assertLess(apart, 0.18)
        self.assertLess(apart - report.floor(photo), 0.015)     # and no one shape could do much better
        along = [abs(p - q) for p, q in zip(scene.along(photo), scene.along(described))]
        self.assertLess(sum(along) / len(along), 0.045)
        for u in report.ACROSS:
            self.assertAlmostEqual(scene.half_width(photo, u), scene.half_width(described, u), delta=0.03, msg=u)

    def test_the_numbers_it_takes_from_the_photograph_are_the_ones_on_file(self):
        got = on_file()
        self.assertEqual(scene.ARM_DIRECTION, round(got["arm_direction_deg"], 2))
        self.assertEqual(scene.FIELD_RADIUS, round(got["field"]["radius"], 3))
        self.assertEqual(scene.FIELD_OFFSET, tuple(round(v, 3) for v in got["field"]["offset"]))
        for name, key in (("field", "field"), ("ice", "crystal"), ("card", "card")):
            self.assertAlmostEqual(scene.grey(name), got["levels"][key], delta=0.004, msg=name)

    def test_a_crystal_that_is_not_one_half_arm_twelve_times_is_caught(self):
        for what, fault in FAULTS:
            with fault():
                places = scene.symmetry()
            self.assertGreater(max(places), 0.25, what)
        with FAULTS[2][1]():
            places = scene.symmetry()                   # the place left empty stands out
        self.assertEqual(max(range(12), key=lambda i: places[i]), 7)
        with FAULTS[3][1]():
            places = scene.symmetry()                   # and so do the turned arm's two halves
        self.assertEqual(set(sorted(range(12), key=lambda i: places[i])[-2:]), {4, 5})
        with swapped(scene, "ARM_TURNS", (0.0, 0.0, 0.5, 0.0, 0.0, 0.0)):
            self.assertGreater(max(scene.symmetry()), 0.03)         # half a degree shows

    def test_a_measurement_that_is_off_is_reported(self):
        want = scene.expected()
        good = dict(want, arms=[dict(tip=1.0, turned_deg=0.0, differs=[0.0, 0.0]) for _ in range(6)],
                    levels=dict(field=scene.grey("field"), crystal=scene.grey("ice"), card=scene.grey("card")))
        self.assertEqual([what for what, _, _, ok in report.disagreements(good) if not ok], [])
        self.assertEqual(len(report.disagreements(good)), 12)

        def off(**change):
            return [what for what, _, _, ok in report.disagreements(dict(good, **change)) if not ok]

        arms = [dict(a) for a in good["arms"]]
        arms[2] = dict(arms[2], turned_deg=3.0)
        self.assertEqual(off(arms=arms), ["an arm's turn from its place, most, degrees"])
        arms[2] = dict(tip=1.0, turned_deg=0.0, differs=[0.0, 0.6])
        self.assertEqual(off(arms=arms), ["a half-arm from the picture's average, most"])
        self.assertEqual(off(arm_direction_deg=want["arm_direction_deg"] + 30.0), ["arm direction, degrees off"])
        self.assertEqual(off(arm_direction_deg=want["arm_direction_deg"] + 60.0), [])       # the same crystal
        self.assertEqual(off(centre=[want["centre"][0] + 0.001, want["centre"][1]]), ["centre, page px off"])
        self.assertEqual(off(field=None), ["the dark field"])
        with swapped(scene, "SIDES", (-1,)):
            other_side = scene.average()
        self.assertEqual(off(average=other_side), ["average half-arm from the described one"])


class TheSvg(unittest.TestCase):
    def test_it_passes_every_check_and_is_the_file_in_the_repository(self):
        self.assertEqual(failed(snowflake.stage), [])
        self.assertEqual(len(check_scene(snowflake.stage)), 9)
        text = snowflake.stage().svg()
        self.assertEqual(text, (HERE / "snowflake.svg").read_text(encoding="utf-8"))
        for banned in ("<image", "<filter", "<clipPath", "<mask"):
            self.assertNotIn(banned, text)
        self.assertEqual(text.count('<use xlink:href="#Half_arm" '), 12)
        self.assertEqual(text.count('<use xlink:href="#Half_arm_ridges" '), 12)
        self.assertEqual(text.count("<polygon"), 2 * len(scene.half_arm()))      # drawn once, used twelve times

    def test_each_half_arm_is_where_the_description_puts_it(self):
        st, p = snowflake.stage(), scene.page()
        for name in ("Crystal", "Crystal_ridges"):
            where = st.placed[name]["where"]
            self.assertEqual(len(where), 12)
            for ((a, b, c, d, e, f), opacity), (degrees, side) in zip(where, scene.instances()):
                self.assertEqual(opacity, 1.0)
                self.assertAlmostEqual((a * d - b * c) / p["arm_px"] ** 2, side)        # -1: a mirror image
                self.assertAlmostEqual(math.degrees(math.atan2(b, a)) % 360.0, degrees % 360.0)
                self.assertAlmostEqual(math.hypot(a, b), p["arm_px"])
                self.assertEqual((e, f), p["centre"])
        self.assertEqual(sorted(side for _, side in scene.instances()), [-1] * 6 + [1] * 6)

    def test_the_field_holds_the_crystal_and_the_frame_holds_the_field(self):
        p = scene.page()
        self.assertLess(math.hypot(*scene.FIELD_OFFSET) + scene.reach(), scene.FIELD_RADIUS)
        self.assertLess(p["field_radius"], scene.FRAME / 2)
        self.assertEqual(snowflake.stage().placed["Crystal"]["within"], "Field_disc")

    def test_a_fault_in_the_description_reaches_the_svg(self):
        with swapped(scene, "ARMS", 5):
            self.assertEqual(len(snowflake.stage().placed["Crystal"]["where"]), 10)
        with one_mirror_image_missing():
            self.assertEqual(len(snowflake.stage().placed["Crystal"]["where"]), 11)


class TheReference(unittest.TestCase):
    def test_the_photograph_is_the_file_its_source_is_given_for(self):
        photo = (HERE / "reference" / "SIA-SIA2013-09114.jpg").read_bytes()
        self.assertEqual(hashlib.sha256(photo).hexdigest(), PHOTO_SHA256)
        readme = (HERE / "reference" / "README.md").read_text(encoding="utf-8")
        for said in (PHOTO_SHA256, "https://ids.si.edu/ids/deliveryService?id=SIA-SIA2013-09114",
                     "No Copyright – United States", "No access restrictions",
                     "Smithsonian Institution Archives, Record Unit 31, Image No. SIA2013-09114", "2026-12-04"):
            self.assertIn(said, readme)

    def test_the_report_on_file_is_one_that_passed(self):
        text = (ROOT / "docs" / "snowflake-measured.txt").read_text(encoding="utf-8")
        self.assertTrue(text.rstrip().endswith("report: both builds match the description"))
        self.assertNotIn("NOT MEASURED", text)
        self.assertNotIn("STALE", text)

    def test_the_real_crystal_is_as_irregular_as_the_readme_says(self):
        arms = on_file()["arms"]
        differs = [v for arm in arms for v in arm["differs"]]
        readme = " ".join((HERE / "README.md").read_text(encoding="utf-8").split())
        self.assertIn("between 16 and 27 %", readme)
        self.assertEqual((round(100 * min(differs)), round(100 * max(differs))), (16, 27))
        self.assertIn("0.98 to 1.03", readme)
        self.assertEqual((round(min(a["tip"] for a in arms), 2), round(max(a["tip"] for a in arms), 2)), (0.98, 1.03))
        self.assertIn("-0.44 to +0.32 degrees", readme)
        self.assertEqual((round(min(a["turned_deg"] for a in arms), 2), round(max(a["turned_deg"] for a in arms), 2)),
                         (-0.44, 0.32))


class TheMeasuring(unittest.TestCase):
    def read(self, **how):
        pictures_or_skip(self)
        return measure.measure(drawn.picture(**how))

    def test_it_reads_a_drawn_crystal_where_it_was_drawn(self):
        for size, centre, arm_px, turned, blur in (((1400, 1200), (650.3, 580.7), 380.0, 7.3, 1.0),
                                                   ((900, 1000), (430.6, 520.2), 250.0, -21.0, 0.0)):
            got = self.read(size=size, centre=centre, arm_px=arm_px, turned=turned, blur=blur)
            self.assertAlmostEqual(got["centre"][0] * size[0], centre[0], delta=0.3)
            self.assertAlmostEqual(got["centre"][1] * size[0], centre[1], delta=0.3)
            short = 1 - got["arm_length"] * size[0] / arm_px
            self.assertTrue(0.0 < short < 0.01, short)              # blur rounds the point: it reads short
            off = (got["arm_direction_deg"] - scene.ARM_DIRECTION - turned + 30.0) % 60.0 - 30.0
            self.assertLess(abs(off), 0.1)
            for arm in got["arms"]:
                self.assertAlmostEqual(arm["tip"], 1.0, delta=0.004)
                self.assertLess(abs(arm["turned_deg"]), 0.1)
                self.assertLess(max(arm["differs"]), 0.015)
            self.assertLess(scene.apart(scene.average(), got["average"]), 0.05)
            self.assertAlmostEqual(got["field"]["radius"] * (1 - short), scene.FIELD_RADIUS, delta=0.004)
            for a, b in zip(got["field"]["offset"], scene.FIELD_OFFSET):
                self.assertAlmostEqual(a, b, delta=0.004)
            self.assertEqual(got["field"]["rays"], 360)
            for name, key in (("field", "field"), ("ice", "crystal"), ("card", "card")):
                self.assertAlmostEqual(got["levels"][key], scene.grey(name), delta=0.01)

    def test_a_picture_of_the_scene_as_described_is_passed(self):
        p = scene.page()
        got = self.read(size=(int(scene.FRAME),) * 2, centre=p["centre"], arm_px=p["arm_px"])
        self.assertEqual([row for row in report.disagreements(got) if not row[3]], [])

    def test_a_picture_with_a_fault_is_not(self):
        pictures_or_skip(self)
        p = scene.page()
        found = {}
        for what, fault in FAULTS:
            with fault():
                picture = drawn.picture(size=(int(scene.FRAME),) * 2, centre=p["centre"], arm_px=p["arm_px"])
            found[what] = {row[0]: row[1] for row in report.disagreements(measure.measure(picture)) if not row[3]}
            self.assertTrue(found[what], f"MISSED: {what}")
        self.assertGreater(len(found["five arms"]), 5)
        self.assertIn("arm length, off by (share)", found["no mirror images"])
        self.assertGreater(found["one mirror image missing"]["a half-arm from the picture's average, most"], 0.5)
        turned = found["an arm turned three degrees"]
        self.assertAlmostEqual(turned["an arm's turn from its place, most, degrees"], 3.0, delta=0.4)
        self.assertGreater(turned["a half-arm from the picture's average, most"], 0.2)

    def test_measuring_the_photograph_again_gives_the_numbers_on_file(self):
        pictures_or_skip(self)
        got, want = measure.measure(), on_file()
        for key in ("arm_length", "arm_direction_deg"):
            self.assertAlmostEqual(got[key], want[key], delta=3e-4)     # a different JPEG decoder moves it a little
        for a, b in zip(got["centre"] + got["field"]["offset"], want["centre"] + want["field"]["offset"]):
            self.assertAlmostEqual(a, b, delta=3e-4)
        self.assertLess(scene.apart(want["average"], got["average"]), 0.002)
        for a, b in zip(got["arms"], want["arms"]):
            self.assertAlmostEqual(a["turned_deg"], b["turned_deg"], delta=0.05)
            self.assertAlmostEqual(a["tip"], b["tip"], delta=0.002)

    def test_the_half_arm_is_at_rest_on_the_photographs_average(self):
        pictures_or_skip(self)
        self.assertEqual(fit.settled(), [])
        np = pictures_or_skip(self)
        quick = fit.grid(scene, np)                 # the fit's own grid is the description's
        self.assertLess(float(abs(quick - np.array(scene.average())).mean()), 1e-3)
        with swapped(scene, "RIB", scene.RIB + 0.02):
            self.assertNotEqual(fit.settled(), [])

    def test_the_relief_is_the_described_ice(self):
        np = pictures_or_skip(self)
        x, y, z, ice = blender_build.relief(700, np)
        pitch = float(x[0, 1] - x[0, 0])
        grid = scene.average()
        area = 12 * sum((i + 0.5) * 0.01 * 0.01 * math.radians(1.0) * sum(row) for i, row in enumerate(grid))
        self.assertAlmostEqual(float(ice.sum()) * pitch * pitch, area, delta=0.01 * area)
        self.assertEqual(float(z.max()), scene.THICK)
        self.assertGreater(float(z[ice].min()), 0.5 * scene.THICK)       # no groove goes through
        self.assertEqual(float(z[~ice].max()), 0.0)


class TheBuilds(unittest.TestCase):
    def test_both_builds_show_what_the_description_says(self):
        renderers_or_skip(self)
        pictures_or_skip(self)
        code, said = quiet(report.main, [])
        self.assertEqual(code, 0, said)
        self.assertIn("report: both builds match the description", said)
        self.assertNotIn("STALE", said)
        for name in ("SVG", "Blender"):
            match = re.search(rf"{name}: average half-arm differs from the photograph on (\d+\.\d) %", said)
            self.assertIsNotNone(match, said)
            self.assertTrue(16 <= float(match[1]) <= 22, said)

    def test_a_build_that_is_off_is_reported(self):
        renderers_or_skip(self)
        pictures_or_skip(self)
        # the description changed, the pictures left as they are
        with swapped(scene, "ARM_DIRECTION", scene.ARM_DIRECTION + 1.0):
            code, said = quiet(report.main, [])
        self.assertEqual(code, 1, said)
        self.assertIn("does NOT match", said)

    def test_the_blender_render_on_file_is_the_scene(self):
        pictures_or_skip(self)
        got = measure.measure(HERE / "snowflake_blender.png")
        self.assertEqual([row for row in report.disagreements(got) if not row[3]], [])

    def test_blender_puts_points_where_the_page_does_and_renders_the_crystal(self):
        try:
            import bpy  # noqa: F401
            import numpy  # noqa: F401
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("needs bpy, numpy and Pillow")
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d:
            png = Path(d) / "small.png"
            code, said = quiet(blender_build.main, ["--png", str(png), "--size", "700", "--samples", "8"])
            self.assertEqual(code, 0, said)
            got = measure.measure(png)
        self.assertRegex(said, r"within 0\.000\d page px")
        rows = {row[0]: row for row in report.disagreements(got)}
        for what in ("arm direction, degrees off", "an arm's turn from its place, most, degrees",
                     "a half-arm from the picture's average, most", "field centre, arm lengths off",
                     "grey of the ice, off", "grey of the field, off", "grey of the card, off"):
            self.assertTrue(rows[what][3], rows[what])
        self.assertLess(rows["centre, page px off"][1], 1.0)
        self.assertLess(rows["average half-arm from the described one"][1], 0.08)       # at half the size


if __name__ == "__main__":
    unittest.main()
