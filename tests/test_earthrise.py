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
import math
import os
import re
import sys
import unittest

from support import ROOT, failed, renderers_or_skip, swapped

sys.path.insert(0, str(ROOT / "examples" / "earthrise"))

import earthrise  # noqa: E402
import fit  # noqa: E402
import frame  # noqa: E402
import report  # noqa: E402
import scene  # noqa: E402
import sky  # noqa: E402

from cellscene import view3d  # noqa: E402
from cellscene.checks import check_scene  # noqa: E402

HERE = ROOT / "examples" / "earthrise"
AU = 149597870.7

# JPL Horizons (ssd.jpl.nasa.gov/api/horizons.api), observer tables, retrieved 2026-12-03.
# JPL Horizons (ssd.jpl.nasa.gov, ephemeris DE441), read on 2026-12-03. The Moon (301) and the
# Sun (10) from the Earth's centre (500@399): ecliptic longitude and latitude of date (quantity
# 31), the point on the Moon under the Earth and under the Sun (14, 15), and the seconds by
# which Horizons has uniform time ahead of UT (30). The Earth (399) from the Moon's centre
# (500@301): the point on the Earth under the Moon (14), its latitude measured from the
# flattened Earth's surface.
#
# The Moon's distance is the GEOMETRIC one, in km: the length of the vector from a vector table
# with no corrections. An observer table's range (quantity 20) is the path the light took, and
# the Earth moves 30 km a second while the light is on its way: at the third date here that
# range is 0.00252791939817 au, 378,171.4 km, where the two centres were 378,136.3 km apart.
HORIZONS = (
    # UT; the Moon's longitude, latitude, km; the Sun's longitude;
    #     the Earth on the Moon; the Sun on the Moon; the Moon on the Earth; uniform time - UT
    ((1910, 5, 19, 6.0), (183.1083902, 4.3475078, 403211.61), 57.3752446,
     (4.308376, -5.629010), (58.377238, -0.034432), (218.559942, 2.770095), 11.647171),
    ((1945, 7, 16, 11.5), (194.6472968, 5.2393487, 403542.55), 113.5481059,
     (1.504007, -6.808185), (100.230204, 0.401740), (89.075434, -0.946131), 27.306444),
    ((1968, 12, 24, 16 + 39 / 60 + 39.8 / 3600), (340.0669079, -2.1301872, 378136.32), 272.9578787,
     (7.826721, 2.749371), (120.519676, -1.526963), (359.233376, -9.833205), 39.218817),
    ((1969, 7, 20, 20.3), (187.8825905, -1.3639115, 389467.23), 117.9113931,
     (352.840191, 1.699102), (102.778558, 1.298873), (303.770505, -4.409850), 39.758125),
    ((1987, 3, 3, 6.0), (23.3527571, 1.0541716, 383216.65), 342.1223189,
     (6.043205, -1.356209), (144.751848, -0.775942), (130.731586, 10.117672), 55.185410),
    ((1992, 4, 12, 0.0), (133.1763292, -3.2298542, 368404.86), 22.3404340,
     (358.767779, 4.175197), (67.885314, 1.453634), (294.259599, 13.853388), 58.185635),
    ((2000, 1, 21, 4 + 44 / 60), (120.4730918, -0.2976079, 360766.49), 300.4387114,
     (2.598537, 0.369733), (2.561941, 0.073757), (291.743172, 19.878979), 64.184465),
    ((2024, 4, 8, 18.3), (19.3706568, 0.3465723, 359803.60), 19.3984758,
     (1.973697, -0.460122), (182.005304, 0.113398), (265.749304, 7.952451), 69.185639),
)
FLATTENED = (6356.752 / 6378.137) ** 2      # the Earth Horizons measures that latitude on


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
        for when, moon, sun_lon, earth_on_moon, sun_on_moon, moon_on_earth, _ in HORIZONS:
            with self.subTest(when=when):
                jd = sky.julian_day(*when)
                s, true_equinox = sky.Sky(jd), sky.nutation(jd)     # Horizons counts from the true one
                self.assertLess(apart(s.moon_lon + true_equinox, moon[0]), 0.003)
                self.assertLess(abs(s.moon_lat - moon[1]), 0.002)
                self.assertLess(abs(s.moon_distance - moon[2]), 10.0)             # km
                self.assertLess(apart(s.sun_lon + true_equinox, sun_lon), 0.01)
                # the Moon's own wobble (its physical libration) is not in sky.py: 0.04 degree
                for mine, theirs in ((s.earth_on_moon, earth_on_moon), (s.sun_on_moon, sun_on_moon)):
                    self.assertLess(apart(mine[0], theirs[0]), 0.05)
                    self.assertLess(abs(mine[1] - theirs[1]), 0.05)
                from_the_centre = math.degrees(math.atan(FLATTENED * math.tan(math.radians(moon_on_earth[1]))))
                self.assertLess(apart(s.moon_on_earth[0], moon_on_earth[0]), 0.02)
                self.assertLess(abs(s.moon_on_earth[1] - from_the_centre), 0.02)

    def test_the_moon_is_where_the_photograph_needs_it_to_a_few_kilometres(self):
        """The Earth's size in the frame is the Moon's distance: 0.1 % of it is 380 km."""
        when, moon = HORIZONS[2][0], HORIZONS[2][1]
        self.assertEqual(when, scene.WHEN)
        self.assertLess(abs(scene.HEAVENS.moon_distance - moon[2]), 6.0)
        self.assertLess(abs(scene.HEAVENS.moon_distance / moon[2] - 1), 0.00002)

    def test_the_lunar_series_gives_its_sources_worked_example(self):
        """Meeus, Astronomical Algorithms, example 47.a: 1992 April 12 at 0h of uniform time."""
        jde = 2448724.5
        lon, lat, dist = sky.moon_sums(jde)
        mean = sky.moon_elements((jde - 2451545.0) / 36525.0)[0]
        self.assertAlmostEqual((mean + lon / 1e6) % 360.0, 133.162655, places=6)
        self.assertAlmostEqual(lat / 1e6, -3.229126, places=6)
        self.assertAlmostEqual(385000.56 + dist / 1000.0, 368409.7, places=1)
        self.assertEqual((len(sky.MOON_LONGITUDE_DISTANCE), len(sky.MOON_LATITUDE)), (60, 60))
        for table in (sky.MOON_LONGITUDE_DISTANCE, sky.MOON_LATITUDE):
            self.assertEqual(len({row[:4] for row in table}), 60)          # no term twice

    def test_uniform_time_runs_ahead_of_ut_by_what_jpl_has(self):
        for when, *_, ahead in HORIZONS:
            with self.subTest(when=when):
                # measured to 2005; after that NASA's polynomial is a forecast made in 2007
                self.assertAlmostEqual(sky.delta_t(sky.julian_day(*when)), ahead, delta=1.0 if when[0] < 2005 else 5.0)
        for year in (1920, 1941, 1961, 1986, 2005, 2050, 2150):           # no jump where two pieces meet
            join = 2451544.5 + (year - 2000) * 365.2425
            self.assertLess(abs(sky.delta_t(join + 1e-6) - sky.delta_t(join - 1e-6)), 1.0, year)

    def test_the_axes_of_each_body_are_square_and_right_handed(self):
        s = scene.HEAVENS
        for x, y, z in (s.earth_axes, s.moon_axes):
            for a, b in ((x, y), (y, z), (z, x)):
                self.assertAlmostEqual(sky.dot(a, b), 0.0, places=12)
            for got, want in zip(sky.cross(x, y), z):
                self.assertAlmostEqual(got, want, places=12)

    def test_the_julian_day(self):
        self.assertEqual(sky.julian_day(2000, 1, 1, 12.0), 2451545.0)
        self.assertAlmostEqual(sky.julian_day(*scene.WHEN), 2440215.194211, places=6)     # 16:39:39.8 UT
        self.assertAlmostEqual(sky.julian_day(1968, 12, 24, 16.0) + (39 * 60 + 39.8) / 86400, sky.julian_day(*scene.WHEN), places=9)

    def test_the_photographs_time_is_the_missions_clock_and_nasas_frame(self):
        """NASA's reconstruction (svs.gsfc.nasa.gov/4129): frame 4224 of a set whose first frame,
        number 1, is 75:46:19.0 on the mission's clock, at 30 frames a second. The clock started
        at 12:51:00 G.m.t. on 21 December (Apollo 8 Mission Report)."""
        clock = 75 * 3600 + 46 * 60 + 19.0 + (4224 - 1) / 30.0            # seconds from range zero
        launch = sky.julian_day(1968, 12, 21, 12 + 51 / 60)
        self.assertAlmostEqual(launch + clock / 86400.0, sky.julian_day(*scene.WHEN), delta=0.05 / 86400)
        # ... and the same frame in the set that starts 47 seconds later
        self.assertEqual(4224 - 2814, 47 * 30)
        # the flight journal has it "taken at 075:48:39"
        self.assertEqual(int(clock), 75 * 3600 + 48 * 60 + 39)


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
        self.assertAlmostEqual(scene.phase_angle(scene.camera(), scene.HEAVENS), 66.9, places=1)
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

    def test_the_builds_are_as_close_as_the_readme_says(self):
        renderers_or_skip(self)
        import measure
        model = scene.expected(scene.camera(), scene.HEAVENS)
        svg, _ = report.measure_svg(lambda *a: None)
        blender = measure.measure(HERE / "earthrise_blender.png")
        readme = " ".join((HERE.parent.parent / "README.md").read_text(encoding="utf-8").split())
        for (label, read, _), within, said in zip(report.ROWS, (0.0006, 0.0006, 0.0006, 0.0006, 0.05, 0.2), (
                "within 0.0006 of the frame's width",) * 4 + ("the horizon's tilt within 0.05 degrees",
                                                             "the Sun's direction within 0.2")):
            self.assertIn(said, readme)
            for picture in (svg, blender):
                self.assertLess(abs(read(picture) - read(model)), within, label)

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


def numpy_or_skip(case):
    """numpy and Pillow, for the tests of frame.py; where renderers are required, so are they."""
    try:
        import numpy
        import PIL  # noqa: F401
    except ImportError as e:
        if os.environ.get("CELLSCENE_REQUIRE_RENDERERS"):
            raise
        case.skipTest(f"needs numpy and Pillow ({e})")
    return numpy


def a_view(np, size, radius, scale=1.0, turn=0.0, blur=2.0):
    """A sky, a part-lit Earth and a rough lunar horizon, laid out as the photograph is and drawn
    at any scale and turn about the Earth's centre: -> the picture, and where the Earth is in it."""
    earth = (0.566 * size, 0.537 * size)
    v, u = np.mgrid[0:size, 0:size].astype(float)
    c, d = math.cos(turn), math.sin(turn)
    du, dv = u - earth[0], v - earth[1]
    x, y = scale * (c * du - d * dv), scale * (d * du + c * dv)
    soft = 0.4 * blur * scale                             # the same blur on the film, at any scale
    step = lambda t: 1 / (1 + np.exp(-np.clip(t / soft, -50, 50)))      # noqa: E731
    lit = step(radius - np.hypot(x, y)) * step(0.3 * radius - 0.5 * x - y)      # limb, terminator
    skyline = (3.33 * radius + 0.1076 * x + 0.16 * radius * np.sin(x / (1.7 * radius))
               + 0.065 * radius * np.sin(x / (0.37 * radius)))
    return 2 + 200 * lit + 110 * step(y - skyline), earth


class TheFrame(unittest.TestCase):
    """reference/frame.json is what frame.py measured on a scan that is not kept here. These hold
    its arithmetic, what the report and the README say of it, and the measuring itself: on
    pictures made here, whose answers are known."""

    def setUp(self):
        self.got = json.loads((HERE / "reference" / "frame.json").read_text())

    def test_the_millimetres_follow_from_the_pixels(self):
        got, scan = self.got, self.got["strip_scan"]
        self.assertEqual((scan["raw_pixels"], scan["raw_per_cm"]), (list(frame.RAW_PIXELS), list(frame.RAW_PER_CM)))
        per_mm = scan["raw_per_cm"][1] / 10 / (scan["raw_pixels"][1] / scan["pixels"][1])
        self.assertAlmostEqual(scan["px_per_mm_along_the_film"], per_mm, places=9)
        self.assertAlmostEqual(got["frame"]["along_the_film_mm"], got["frame"]["along_the_film_px"] / per_mm, places=9)
        copy = got["copy"]
        self.assertAlmostEqual(copy["width_px"], 3000 * copy["scale"], places=6)
        self.assertAlmostEqual(copy["width_mm"], copy["width_px"] / per_mm, places=9)
        self.assertAlmostEqual(copy["share_of_the_frame"], copy["width_px"] / got["frame"]["along_the_film_px"], places=9)
        self.assertAlmostEqual(got["field_of_view"]["record"],
                               math.degrees(2 * math.atan(copy["width_mm"] / 2 / got["lens_mm"])), places=9)

    def test_the_scans_pixel_is_what_the_perforations_say(self):
        self.assertAlmostEqual(self.got["perforation_pitch_mm"], 0.1870 * 25.4, places=9)
        for row in self.got["perforations"]:
            self.assertEqual(row["holes"], 16)
            self.assertLess(abs(row["pitch_mm"] / self.got["perforation_pitch_mm"] - 1), 0.0005)

    def test_the_copy_is_all_but_a_sliver_of_the_frame(self):
        copy = self.got["copy"]
        self.assertGreater(copy["share_of_the_frame"], 0.99)
        self.assertLess(copy["share_of_the_frame"], 1.0)
        self.assertLess(abs(self.got["frame"]["along_the_film_mm"] - 55.0), 0.6)      # NASA: "55 by 55 mm"
        # the horizon pins the scale: a fifth of a percent off, it misses twice as badly
        self.assertGreater(copy["horizon_miss_at_scale_0p2_percent_off_px"], 2 * copy["horizon_miss_px"])
        self.assertLess(abs(copy["scale_from_the_earths_radius"] / copy["scale"] - 1), 0.005)

    def test_the_fit_is_within_a_percent_of_the_record_and_no_better_than_the_edge_allows(self):
        view, edge = self.got["field_of_view"], self.got["earth_edge"]["readings"]
        self.assertAlmostEqual(view["fitted"], frame.view(scene.FOCAL), places=6)
        self.assertLess(abs(view["fitted"] / view["record"] - 1), 0.01)
        measured = json.loads((HERE / "reference" / "measured.json").read_text())
        first = edge["where measure.py reads it"]
        self.assertEqual(first["earth_radius"], measured["earth_radius"])
        self.assertAlmostEqual(first["field_of_view"], view["fitted"], places=3)
        views = [reading["field_of_view"] for reading in edge.values()]
        self.assertLess(min(views), view["record"])
        self.assertGreater(max(views), view["record"])
        self.assertGreater(max(views) / min(views) - 1, 0.01)        # the edge is that soft

    def test_the_report_sets_the_fit_beside_the_record(self):
        said = []
        record = report.lens(said.append, frame.view(scene.FOCAL))
        self.assertAlmostEqual(record, self.got["field_of_view"]["record"], places=9)
        text = "\n".join(said)
        self.assertIn(f"{record:.2f} degrees", text)
        self.assertIn("is inside that range", text)
        self.assertNotIn("OUTSIDE", text)

    def test_a_disc_of_known_size_is_read_to_a_thousandth(self):
        np = numpy_or_skip(self)
        picture, (ex, ey) = a_view(np, 1200, 92.0)
        cx, cy, r = frame.find_earth(picture)
        self.assertLess(abs(r / 92.0 - 1), 0.001)
        self.assertLess(math.hypot(cx - ex, cy - ey), 0.2)
        self.assertLess(abs(frame.edge(picture, cx, cy, r, "steepest")[2] / 92.0 - 1), 0.003)
        # a level low on a blurred edge reads the disc too large, as measure.py's level does
        self.assertGreater(frame.edge(picture, cx, cy, r, 40)[2] / 92.0 - 1, 0.01)
        self.assertGreater(frame.edge(picture, cx, cy, r, 12)[2] / 92.0 - 1, 0.02)

    def test_perforations_of_known_spacing(self):
        np = numpy_or_skip(self)
        strip = np.full((2000, 1000), 2.0, dtype=np.float32)
        for k in range(15):
            top = 37.3 + 123.4 * k
            rows = np.arange(2000)
            hole = np.clip(np.minimum(rows - top, top + 52.0 - rows) + 0.5, 0, 1)      # soft-edged
            for lo, hi in frame.HOLES:
                strip[:, int(lo * 1000) - 5:int(hi * 1000) + 5] += (200 * hole)[:, None]
        for row in frame.perforations(strip):
            self.assertEqual(row["holes"], 15)
            self.assertAlmostEqual(row["pitch_px"], 123.4, delta=0.02)

    def test_a_copy_of_known_scale_and_turn_is_laid_where_it_belongs(self):
        np = numpy_or_skip(self)
        scan, _ = a_view(np, 1300, 100.0)
        for scale, turn in ((0.9267, 0.48), (1.08, -0.7)):
            with self.subTest(scale=scale, turn=turn):
                copy, _ = a_view(np, int(0.97 * 1300 / scale), 100.0, scale, math.radians(turn))
                got = frame.lay(copy, scan)
                self.assertLess(abs(got["scale"] / scale - 1), 0.001)
                self.assertAlmostEqual(got["turn_deg"], turn, delta=0.03)
                self.assertGreater(got["horizon_miss_at_scale_0p2_percent_off_px"], 2 * got["horizon_miss_px"])

    def test_the_strip_scan_measures_what_is_on_file(self):
        """Only where the scan is: CELLSCENE_STRIP_SCAN names the file frame.py's docstring gives."""
        path = os.environ.get("CELLSCENE_STRIP_SCAN")
        if not path:
            self.skipTest("set CELLSCENE_STRIP_SCAN to the strip scan to measure it again")
        numpy_or_skip(self)
        again = frame.measure(path, say=lambda *a: None)
        self.assertEqual(again["strip_scan"]["sha256"], self.got["strip_scan"]["sha256"])
        for key in ("along_the_film_mm",):
            self.assertAlmostEqual(again["frame"][key], self.got["frame"][key], delta=0.01)
        self.assertAlmostEqual(again["copy"]["width_mm"], self.got["copy"]["width_mm"], delta=0.02)
        self.assertAlmostEqual(again["field_of_view"]["record"], self.got["field_of_view"]["record"], delta=0.005)
        for name, reading in again["earth_edge"]["readings"].items():
            self.assertAlmostEqual(reading["field_of_view"], self.got["earth_edge"]["readings"][name]["field_of_view"],
                                   delta=0.01)


if __name__ == "__main__":
    unittest.main()
