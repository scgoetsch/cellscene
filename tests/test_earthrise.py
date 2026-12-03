"""The Earthrise example: one description, an SVG and a Blender scene, and what holds them to
the photograph and to the record.

What needs nothing but Python runs everywhere. Measuring a picture needs Pillow and a
renderer, and building the Blender scene needs bpy; those tests skip without them, except
where CELLSCENE_REQUIRE_RENDERERS is set: there a missing renderer is a failure.
"""
import contextlib
import dataclasses
import io
import json
import os
import re
import sys
import unittest

from support import ROOT, failed, renderers_or_skip, swapped

sys.path.insert(0, str(ROOT / "examples" / "earthrise"))

import earthrise  # noqa: E402
import fit  # noqa: E402
import report  # noqa: E402
import scene  # noqa: E402
import sky  # noqa: E402

from cellscene import view3d  # noqa: E402
from cellscene.checks import check_scene  # noqa: E402

HERE = ROOT / "examples" / "earthrise"
AU = 149597870.7

# JPL Horizons (ssd.jpl.nasa.gov/api/horizons.api), observer tables, retrieved 2026-12-03.
# The Moon (301) and the Sun (10) from the Earth's centre (500@399): ecliptic longitude and
# latitude of date (quantity 31), distance in au (20), the point on the Moon under the Earth
# and under the Sun (14, 15). The Earth (399) from the Moon's centre (500@301): the point on
# the Earth under the Moon (14).
HORIZONS = (
    # UT                        Moon lon, lat, au;                  Sun lon;     Earth on the Moon;      Sun on the Moon;        Moon on the Earth
    ((1968, 12, 24, 16 + 40 / 60), (340.0700593, -2.1299363, 0.00252792930262), 272.9581165,
     (7.826792, 2.749043), (120.516836, -1.526966), (359.151999, -9.831769)),
    ((1987, 3, 3, 6.0), (23.3527571, 1.0541716, 0.00256181644198), 342.1223189,
     (6.043205, -1.356209), (144.751848, -0.775942), (130.731586, 10.117672)),
    ((2000, 1, 21, 4 + 44 / 60), (120.4730885, -0.2976082, 0.00241157366024), 300.4387112,
     (2.598537, 0.369733), (2.561944, 0.073757), (291.743248, 19.878980)),
    ((2024, 4, 8, 18.3), (19.3706568, 0.3465723, 0.00240514141087), 19.3984758,
     (1.973697, -0.460122), (182.005304, 0.113398), (265.749304, 7.952451)),
)


def apart(a, b):
    """Degrees between two longitudes."""
    return abs((a - b + 180.0) % 360.0 - 180.0)


def quiet(run, *args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = run(*args)
    return code, out.getvalue()


class TheSky(unittest.TestCase):
    def test_the_sun_the_moon_and_how_each_is_turned_against_the_jpl_ephemeris(self):
        for when, moon, sun_lon, earth_on_moon, sun_on_moon, moon_on_earth in HORIZONS:
            with self.subTest(when=when):
                s = sky.Sky(sky.julian_day(*when))
                self.assertLess(apart(s.moon_lon, moon[0]), 0.3)
                self.assertLess(abs(s.moon_lat - moon[1]), 0.2)
                self.assertLess(abs(s.moon_distance - moon[2] * AU), 1000.0)      # km
                self.assertLess(apart(s.sun_lon, sun_lon), 0.02)
                for mine, theirs in ((s.earth_on_moon, earth_on_moon), (s.sun_on_moon, sun_on_moon),
                                     (s.moon_on_earth, moon_on_earth)):
                    self.assertLess(apart(mine[0], theirs[0]), 0.3)
                    self.assertLess(abs(mine[1] - theirs[1]), 0.3)

    def test_the_axes_of_each_body_are_square_and_right_handed(self):
        s = scene.HEAVENS
        for x, y, z in (s.earth_axes, s.moon_axes):
            for a, b in ((x, y), (y, z), (z, x)):
                self.assertAlmostEqual(sky.dot(a, b), 0.0, places=12)
            for got, want in zip(sky.cross(x, y), z):
                self.assertAlmostEqual(got, want, places=12)

    def test_the_julian_day(self):
        self.assertEqual(sky.julian_day(2000, 1, 1, 12.0), 2451545.0)
        self.assertAlmostEqual(sky.julian_day(*scene.WHEN), 2440215.194444, places=6)


class TheFit(unittest.TestCase):
    def test_the_scene_holds_what_the_photograph_gives(self):
        code, said = quiet(fit.main, ["--check"])
        self.assertEqual(code, 0, said)
        code, said = quiet(fit.main, ["--datum"])
        self.assertEqual(code, 0, said)

    def test_the_fit_is_exact_and_says_nothing_by_itself(self):
        measured = json.loads((HERE / "reference" / "measured.json").read_text())
        model = scene.expected(scene.camera(), scene.HEAVENS)
        for want, got in zip(fit.target(measured), fit.target(model)):
            self.assertAlmostEqual(want, got, delta=5e-4)

    def test_it_lands_where_nasa_says_the_spacecraft_was(self):
        """The test of the fit: a position it was never given."""
        published = report.PUBLISHED
        self.assertLess(abs(scene.LONGITUDE - published["longitude"]), 0.25)
        self.assertLess(abs(scene.LATITUDE - published["latitude"]), 0.25)
        self.assertEqual(scene.ALTITUDE, published["altitude"])

    def test_a_different_photograph_would_give_a_different_fit(self):
        measured = json.loads((HERE / "reference" / "measured.json").read_text())
        measured["sun_direction_deg"] += 5.0
        self.assertGreater(abs(fit.fit(measured)[1] - scene.LATITUDE), 2.0)


class TheDescription(unittest.TestCase):
    def test_it_implies_what_the_caption_says_and_the_fit_did_not_use(self):
        got = scene.implied()
        self.assertGreater(got["terminator_on_land"], 0.9)                 # "crosses Africa"
        self.assertGreater(got["terminator_30S_to_30N"][0], -10)
        self.assertLess(got["terminator_30S_to_30N"][1], 45)
        self.assertTrue(got["south_pole_in_view"])                         # "near the left end"
        self.assertLess(got["south_pole_from_left_end"], 0.5)
        self.assertGreater(got["south_pole_from_right_end"], 1.5)
        self.assertEqual(got["places"]["Brasilia"], (True, True))          # the Americas, sunlit
        self.assertEqual(got["places"]["New York"], (True, True))
        self.assertEqual(got["places"]["Nairobi"], (True, False))          # east Africa, in the night
        self.assertGreater(got["earth_above_horizon"], 2.5)
        self.assertLess(got["earth_above_horizon"], 5.0)

    def test_the_phase_comes_from_the_date_not_the_photograph(self):
        photo = json.loads((HERE / "reference" / "measured.json").read_text())
        model = scene.expected(scene.camera(), scene.HEAVENS)
        self.assertAlmostEqual(scene.phase_angle(scene.camera(), scene.HEAVENS), 66.8, places=1)
        # a picture always reads a little less sunlit than the geometry; see report.py
        self.assertGreater(model["lit_fraction"], photo["lit_fraction"])
        self.assertLess(model["lit_fraction"] - photo["lit_fraction"], 0.04)

    def test_the_invented_parts_are_the_same_every_time(self):
        first = (scene.clouds(), [tuple(c) for c in scene.terrain().craters])
        scene.clouds.cache_clear()
        scene.terrain.cache_clear()
        scene.skyline.cache_clear()
        self.assertEqual(first, (scene.clouds(), [tuple(c) for c in scene.terrain().craters]))
        self.assertGreater(len(scene.clouds()), 5000)
        self.assertGreater(len(scene.terrain().craters), 500)

    def test_the_tone_falls_to_nothing_at_the_terminator(self):
        self.assertEqual(scene.tone(0.0), 0.0)
        self.assertEqual(scene.tone(scene.EXPOSURE_CLIP), 1.0)
        self.assertEqual(scene.tone(1.0), 1.0)
        levels = scene.SHADE_LEVELS
        self.assertEqual(sorted(levels, reverse=True), list(levels))
        self.assertLess(levels[0], scene.EXPOSURE_CLIP)


def loose_clouds(region, make, tries=5, slack=0.4):
    """A broken `fitted`: every instance at full size, wherever it reaches."""
    return make(1.0)


def big_coasts(camera, centre, radius, normals, step=2.0):
    """A broken coastline: drawn on a sphere 6 % too large."""
    return view3d.ring_on_sphere(camera, centre, radius * 1.06, normals, step)


def one_less():
    """A broken file: one cloud is dropped on the way to it."""
    keep = earthrise.Stage.place

    def place(st, name, key, where, **how):
        keep(st, name, key, where, **how)
        if name == "Earth_clouds" and st.instances:
            depth, seq, xml = st.items[how["layer"]][-1]
            less = re.sub(r'<g opacity="[\d.]+"><use [^>]*/></g>|<use [^>]*/>', "", xml, count=1)
            assert less != xml
            st.items[how["layer"]][-1] = (depth, seq, less)
    return place


def clashing():
    return dataclasses.replace(earthrise.STYLE,
                               layers=("Sky", "Earth", "Earth_shadow", "Moon", "Crater_field"))


FAULTS = (
    ("a cloud left reaching past the Earth's edge", "nothing placed on a shape reaches outside it",
     lambda: swapped(earthrise, "fitted", loose_clouds)),
    ("the coastlines drawn on a sphere 6 % too large", "a shape drawn on another stays inside it",
     lambda: swapped(earthrise, "ring_on_sphere", big_coasts)),
    ("the shading bands laid down in the wrong order", "a shape drawn on another stays inside it",
     lambda: swapped(scene, "SHADE_LEVELS", tuple(reversed(scene.SHADE_LEVELS)))),
    ("a layer and a group of instances given the same name", "every id is used once",
     lambda: swapped(earthrise, "STYLE", clashing())),
    ("one cloud missing from the file", "every placed instance is in the file, of its symbol, "
     "where the scene put it", lambda: swapped(earthrise.Stage, "place", one_less())),
)


class TheSvg(unittest.TestCase):
    def test_the_committed_file_is_what_the_scene_builds(self):
        self.assertEqual(earthrise.stage().svg(), (HERE / "earthrise.svg").read_text(encoding="utf-8"))

    def test_it_passes_the_checks(self):
        results = check_scene(earthrise.stage)
        self.assertEqual([name for name, ok, _ in results if not ok], [])
        self.assertEqual(len(results), 9)

    def test_every_deliberate_fault_is_caught(self):
        for title, check, fault in FAULTS:
            with self.subTest(fault=title):
                with fault():
                    self.assertIn(check, failed(earthrise.stage), f"MISSED: {title}")
        self.assertEqual(failed(earthrise.stage), [])

    def test_what_it_is_made_of(self):
        st = earthrise.stage()
        self.assertEqual(st.counts, json.loads((HERE / "counts.json").read_text()))
        text = st.svg()
        for banned in ("<image", "<filter", "<clipPath", "<mask"):
            self.assertNotIn(banned, text)
        self.assertEqual(text.count("<use "), sum(st.counts.values()))


class ThePictures(unittest.TestCase):
    def test_measuring_the_photograph_again_gives_the_numbers_on_file(self):
        try:
            import measure
            got = measure.measure()
        except ImportError:
            if not os.environ.get("CELLSCENE_REQUIRE_RENDERERS"):
                self.skipTest("needs Pillow")
            raise
        want = json.loads((HERE / "reference" / "measured.json").read_text())
        for a, b in zip(fit.target(got), fit.target(want)):
            self.assertAlmostEqual(a, b, delta=3e-4)     # a different JPEG decoder moves it a little
        self.assertAlmostEqual(got["terminator_ratio"], want["terminator_ratio"], delta=0.01)

    def test_both_builds_show_what_the_description_says(self):
        renderers_or_skip(self)
        code, said = quiet(report.main, [])
        self.assertEqual(code, 0, said)
        self.assertIn("both builds match the description in all six measurements", said)

    def test_a_build_that_is_off_is_reported(self):
        renderers_or_skip(self)
        # the description moved, the pictures left as they are: 4 km of spacecraft is 0.14 degrees
        with swapped(scene, "ROLL", scene.ROLL + 0.5):
            code, said = quiet(report.main, [])
        self.assertEqual(code, 1, said)
        self.assertIn("DIFFERENT", said)

    def test_blender_puts_points_where_cellscene_does(self):
        try:
            import bpy  # noqa: F401
            import numpy  # noqa: F401
            import PIL  # noqa: F401
        except ImportError:
            self.skipTest("needs bpy, numpy and Pillow")
        import tempfile
        from pathlib import Path

        import blender_build
        with tempfile.TemporaryDirectory() as d:
            _, worst = blender_build.build(300, 4, Path(d) / "picture.png", say=lambda *a: None)
        self.assertLess(worst, blender_build.AGREE)


if __name__ == "__main__":
    unittest.main()
