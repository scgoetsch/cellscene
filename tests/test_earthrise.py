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
import limb  # noqa: E402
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
        model = scene.expected(scene.camera(), scene.HEAVENS)
        for want, got in zip(fit.target(fit.photograph()), fit.target(model)):
            self.assertAlmostEqual(want, got, delta=5e-4)

    def test_the_earths_radius_is_the_films_and_the_rest_are_the_copys(self):
        """measure.py's radius of NASA's copy lies in the glow round the Earth (TheLimb): the fit
        is made to the film's, and keeps the copy's beside it."""
        measured = json.loads((HERE / "reference" / "measured.json").read_text())
        film = json.loads((HERE / "reference" / "limb.json").read_text())
        photo = fit.photograph()
        self.assertEqual(photo["earth_radius"], film["earth_radius_of_the_copys_width"])
        self.assertEqual(photo["earth_radius_in_the_copy"], measured["earth_radius"])
        self.assertGreater(measured["earth_radius"] / photo["earth_radius"], 1.01)
        self.assertEqual(fit.target(photo)[:2] + fit.target(photo)[3:],
                         fit.target(measured)[:2] + fit.target(measured)[3:])

    def test_it_lands_where_nasa_says_the_spacecraft_was(self):
        """The test of the fit: a position it was never given."""
        published = report.PUBLISHED
        self.assertLess(abs(scene.LONGITUDE - published["longitude"]), 0.25)
        self.assertLess(abs(scene.LATITUDE - published["latitude"]), 0.25)
        self.assertEqual(scene.ALTITUDE, published["altitude"])

    def test_a_different_photograph_would_give_a_different_fit(self):
        measured = fit.photograph()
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
        self.assertEqual(sorted(again), sorted(self.got))


def a_strip(np, radius=211.3, centre=(1824.6, 351.2), sunward=196.0, blur=1.0, glow=0.02, reach=7.0,
            colours=((36000, -0.5), (49000, 0.0), (60000, 0.25)), moon=(2550.0, 0.11, 1.5, (-0.4, 0.0, -0.2))):
    """Rows of a strip scan, drawn at a quarter of the real one's size: a part-lit Earth of known
    centre and radius, red's a little smaller and blue's a little larger; round it a glow, `glow`
    of the disc's value at the edge and falling by e every `reach` px; to the right a Moon's
    edge, each colour's a little apart; sky and noise."""
    h, w = 700, 3540
    y, x = np.mgrid[0:h, 0:w].astype(np.float64)
    phi = np.vectorize(lambda v: 0.5 * (1 + math.erf(v / math.sqrt(2))))
    dx, dy = x - centre[0], y - centre[1]
    rho = np.hypot(dx, dy)
    u = dx * sky.cosd(sunward) + dy * sky.sind(sunward)
    v = -dx * sky.sind(sunward) + dy * sky.cosd(sunward)
    near, noise = rho < radius + 60, np.random.default_rng(1968)
    edge = moon[0] + moon[1] * (y - h / 2)
    out = np.empty((h, w, 3))
    for c, (value, bigger) in enumerate(colours):
        r = radius + bigger
        disc, day = np.zeros((h, w)), np.zeros((h, w))
        disc[near] = phi((r - rho[near]) / blur)
        day[near] = phi((u[near] + 0.4 * np.sqrt(np.clip(r * r - v[near] ** 2, 0, None))) / 8.0)
        haze = (glow * np.exp(-np.clip(rho - r, 0, None) / reach) * (1 - disc)
                * np.clip(u / np.maximum(rho, 1), 0, 1) ** 0.25)
        band = np.abs(x - edge) < 40
        ground = (x > edge + 40).astype(float)
        ground[band] = phi((x[band] - edge[band] - moon[3][c]) / moon[2])
        out[:, :, c] = 300 + value * (disc * day + haze) + 30000 * ground + noise.normal(0, 40.0, (h, w))
    return np.clip(out, 0, limb.CEILING).astype(np.uint16)


class TheLimb(unittest.TestCase):
    """reference/limb.json is what limb.py measured on 200 MB of a scan that is not kept here.
    These hold its arithmetic, what the fit and the report make of it, and the measuring itself:
    on strips drawn here, whose answers are known."""

    def setUp(self):
        self.got = json.loads((HERE / "reference" / "limb.json").read_text())
        self.film = json.loads((HERE / "reference" / "frame.json").read_text())

    def test_the_rows_are_the_bytes_it_says(self):
        scan = self.got["scan"]
        self.assertEqual(limb.byte_range(), (518421113, 718091212))
        self.assertEqual((scan["bytes"], scan["rows"]), ([518421113, 718091212], [6100, 8449]))
        self.assertEqual(scan["bytes"][1] - scan["bytes"][0] + 1, 2350 * 14161 * 6)
        self.assertEqual((limb.WIDTH, limb.FIRST_ROW + limb.ROWS <= frame.RAW_PIXELS[1]), (frame.RAW_PIXELS[0], True))
        self.assertEqual(scan["source"], frame.STRIP_URL.replace("extra", "raw").replace(".med.png", ".tif"))

    def test_the_millimetres_follow_from_the_pixels(self):
        earth, scan = self.got["earth"], self.got["scan"]
        self.assertAlmostEqual(scan["pixel_mm"], 20 / sum(frame.RAW_PER_CM), places=12)
        self.assertAlmostEqual(earth["radius_mm"], earth["radius_px"] * scan["pixel_mm"], places=9)
        self.assertAlmostEqual(self.got["earth_radius_of_the_copys_width"],
                               earth["radius_mm"] / self.film["copy"]["width_mm"], places=9)

    def test_nasas_copy_has_the_edge_out_in_the_glow(self):
        measured = json.loads((HERE / "reference" / "measured.json").read_text())
        earth, copy = self.got["earth"], self.got["nasas_copy"]
        self.assertEqual(copy["40"]["earth_radius"], measured["earth_radius"])
        self.assertAlmostEqual(copy["40"]["scan_px"], measured["earth_radius"] * self.film["copy"]["width_mm"]
                               / self.got["scan"]["pixel_mm"], places=6)
        beyond = [copy[level]["beyond_the_edge_px"] for level in ("90", "40", "12")]
        self.assertEqual(beyond, sorted(beyond))                     # the lower the level, the further out
        # even at level 90 it is past where the scan has fallen to a tenth of the disc
        self.assertGreater(beyond[0], earth["px_outward_by_share_of_the_way_from_sky_to_disc"]["0.1"])
        self.assertGreater(copy["40"]["beyond_the_edge_px"] / earth["radius_px"], 0.01)
        self.assertLess(copy["40"]["share_of_the_discs_value_there"], 0.02)

    def test_the_edge_is_known_to_a_quarter_of_a_percent(self):
        earth = self.got["earth"]
        r, shares = earth["radius_px"], earth["px_outward_by_share_of_the_way_from_sky_to_disc"]
        self.assertLess(earth["scatter_px"], 1.0)
        self.assertLess(abs(shares["0.5"]), 0.5)                     # the usual ray is on the circle
        self.assertLess((shares["0.25"] - shares["0.75"]) / r, 0.005)
        for other in earth["radius_px_by_half_arc_deg"].values():
            self.assertLess(abs(other / r - 1), 0.0015)
        for _, off in earth["half_by_direction_px"]:
            self.assertLess(abs(off), 1.0)
        # the sunlit side is where measure.py has it in NASA's copy, which is the scan a quarter turn on
        model = scene.expected(scene.camera(), scene.HEAVENS)
        self.assertLess(apart(earth["sunward_deg"] + 90, -model["sun_direction_deg"]), 1.0)

    def test_the_film_does_not_show_the_air(self):
        """Blue reads larger than red, as air would have it; but the Moon's edge, which has none,
        puts the colours as far apart, and half the blue is at the scan's ceiling."""
        earth, moon = self.got["earth"], self.got["moon"]
        colours = earth["half_by_colour_px"]
        self.assertGreater(colours["blue"], colours["green"])
        self.assertGreater(colours["green"], colours["red"])
        self.assertGreater(abs(moon["red_minus_green_px"]), 0.8 * (colours["green"] - colours["red"]))
        self.assertGreater(abs(moon["blue_minus_green_px"]), 0.8 * (colours["blue"] - colours["green"]))
        self.assertGreater(earth["blue_rays_within_2_percent_of_the_ceiling"], 0.3)
        self.assertGreater(min(moon["fall_from_10_to_90_percent_px"].values()),
                           0.95 * earth["fall_from_90_to_10_percent_px"]["all"])
        self.assertGreater(moon["rows"], 1000)

    def test_what_a_sphere_leaves_out_cancels(self):
        cam = scene.camera()
        left = scene.sphere_leaves_out(cam, scene.HEAVENS)
        self.assertAlmostEqual(left["air"], scene.HORIZON_HEIGHT / sky.EARTH_RADIUS, delta=1e-5)
        self.assertLess(left["flattening"], -0.002)
        self.assertLess(abs(left["together"]), 0.0005)
        self.assertAlmostEqual(left["together"], left["flattening"] + left["air"], delta=1e-4)
        equator, pole = scene.EARTH_FIGURE
        self.assertAlmostEqual(equator / (equator - pole), 298.257, delta=0.01)
        self.assertLess(abs((2 * equator + pole) / 3 - sky.EARTH_RADIUS), 0.01)
        self.assertEqual(scene.SUNWARD_ARC, limb.ARC)
        # a known answer: fitted to the whole edge, the circle has the mean of the ellipse's two
        # half-widths, and the shorter is what an ellipsoid shows from this far south of its equator
        south = math.radians(sky.seen_from_body(scene.HEAVENS.earth_axes, cam.position)[1])
        short = math.hypot(equator * math.sin(south), pole * math.cos(south))
        with swapped(scene, "SUNWARD_ARC", -1.1):
            whole = scene.sphere_leaves_out(cam, scene.HEAVENS)
        self.assertAlmostEqual(whole["flattening"], (equator + short) / 2 / sky.EARTH_RADIUS - 1, delta=2e-5)
        with swapped(scene, "EARTH_FIGURE", (sky.EARTH_RADIUS, sky.EARTH_RADIUS)):
            self.assertAlmostEqual(scene.sphere_leaves_out(cam, scene.HEAVENS)["flattening"], 0.0, places=9)

    def test_the_report_sets_the_fit_beside_the_lens(self):
        said = []
        out = report.lens(said.append, scene.implied())
        text = "\n".join(said)
        self.assertAlmostEqual(out["fitted_mm"], scene.FOCAL * self.film["copy"]["width_mm"], places=9)
        self.assertAlmostEqual(out["fitted"], report.view(scene.FOCAL), places=9)
        self.assertLess(abs(out["fitted"] / out["data_sheet"] - 1), 0.005)
        self.assertLess(abs(out["fitted"] / out["named"] - 1), 0.01)
        self.assertGreater(out["named"], 0)
        low, high = out["range_mm"]
        self.assertTrue(low <= out["fitted_mm"] <= high)
        self.assertTrue(low <= report.LENS_DATA_SHEET <= high)
        self.assertFalse(low <= report.LENS_NAMED <= high)
        self.assertIn("is inside", text)
        self.assertIn("the name's 250 is outside", text)
        self.assertNotIn("OUTSIDE", text)
        self.assertAlmostEqual(out["as_the_copy_reads"], 12.50, delta=0.006)     # what was published before
        self.assertIn(f"{100 * out['flattening']:+.2f} %", text)
        self.assertIn(f"{100 * out['air']:+.2f} %", text)

    def test_a_drawn_earth_is_read_to_a_twentieth_of_a_pixel(self):
        np = numpy_or_skip(self)
        got, _ = limb.earth(a_strip(np), say=lambda *a: None)
        self.assertAlmostEqual(got["radius_px"], 211.3, delta=0.05)
        self.assertAlmostEqual(got["centre"][0], 1824.6, delta=0.05)
        self.assertAlmostEqual(got["centre"][1] - limb.FIRST_ROW, 351.2, delta=0.05)
        self.assertAlmostEqual(got["sunward_deg"], 196.0, delta=1.0)
        colours = got["half_by_colour_px"]
        self.assertAlmostEqual(colours["red"] - colours["green"], -0.5, delta=0.08)
        self.assertAlmostEqual(colours["blue"] - colours["green"], 0.25, delta=0.08)
        for other in got["radius_px_by_half_arc_deg"].values():
            self.assertAlmostEqual(other, 211.3, delta=0.08)
        # a hundredth of the disc's value is out in the glow: 2 % at the edge, falling by e every 7 px
        self.assertAlmostEqual(got["px_outward_by_share_of_the_way_from_sky_to_disc"]["0.01"], 4.2, delta=0.5)

    def test_a_glow_moves_a_low_level_and_leaves_the_half(self):
        np = numpy_or_skip(self)
        got, _ = limb.earth(a_strip(np, glow=0.04, reach=14.0), say=lambda *a: None)
        self.assertAlmostEqual(got["radius_px"], 211.3, delta=0.1)
        self.assertGreater(got["px_outward_by_share_of_the_way_from_sky_to_disc"]["0.01"], 9.0)

    def test_a_drawn_moons_edge_and_how_far_apart_its_colours_are(self):
        np = numpy_or_skip(self)
        got = limb.moon(a_strip(np), 1824.6, 351.2, 211.3, say=lambda *a: None)
        self.assertGreater(got["rows"], 300)
        self.assertAlmostEqual(got["red_minus_green_px"], -0.4, delta=0.05)
        self.assertAlmostEqual(got["blue_minus_green_px"], -0.2, delta=0.05)
        for fall in got["fall_from_10_to_90_percent_px"].values():
            self.assertAlmostEqual(fall, 2.563 * 1.5, delta=0.4)         # a blur of 1.5 px

    def test_rows_of_the_wrong_size_are_refused(self):
        import tempfile
        numpy_or_skip(self)
        with tempfile.TemporaryDirectory() as tmp:
            short = os.path.join(tmp, "rows")
            with open(short, "wb") as f:
                f.write(bytes(1000))
            with self.assertRaises(ValueError):
                limb.open_rows(short)
            code, said = quiet(limb.main, [short])
            self.assertEqual(code, 2, said)
            code, said = quiet(limb.main, [os.path.join(tmp, "absent")])
            self.assertEqual(code, 2, said)

    def test_the_rows_measure_what_is_on_file(self):
        """Only where the rows are: CELLSCENE_EARTH_ROWS names the file limb.py's docstring gives."""
        path = os.environ.get("CELLSCENE_EARTH_ROWS")
        if not path:
            self.skipTest("set CELLSCENE_EARTH_ROWS to the rows of the raw scan to measure them again")
        numpy_or_skip(self)
        again = limb.read(path, say=lambda *a: None)
        self.assertEqual(again["scan"]["sha256"], self.got["scan"]["sha256"])
        self.assertAlmostEqual(again["earth"]["radius_px"], self.got["earth"]["radius_px"], delta=0.01)
        self.assertAlmostEqual(again["earth_radius_of_the_copys_width"], self.got["earth_radius_of_the_copys_width"],
                               delta=1e-6)
        self.assertAlmostEqual(again["moon"]["red_minus_green_px"], self.got["moon"]["red_minus_green_px"], delta=0.01)
        for level, reading in again["nasas_copy"].items():
            self.assertAlmostEqual(reading["beyond_the_edge_px"], self.got["nasas_copy"][level]["beyond_the_edge_px"],
                                   delta=0.3)                # NASA's copy is a JPEG: decoders differ a little


class TheLens(unittest.TestCase):
    """No measurement of the lens that flew was found. scene.SISTER_LENSES are NASA's stellar
    calibrations of two other lenses of the design; these hold what such a calibration
    means, the camera that bends as it says, and what the fit makes of that."""

    ZEISS = ((10, 0.0006), (20, 0.0025), (30, 0.0065), (38, 0.0107))     # read off the sheet's curve
    CORNER = 38.9                                                        # mm: half across a 55 mm frame

    def setUp(self):
        self.width = json.loads((HERE / "reference" / "frame.json").read_text())["copy"]["width_mm"]

    @staticmethod
    def correction(k, r):
        return sum(c * r ** (2 * i + 1) for i, c in enumerate(k))

    def test_a_calibrated_focal_length_is_balanced_and_the_centre_is_shorter(self):
        self.assertEqual(len(scene.SISTER_LENSES), 2)
        for _, calibrated, k in scene.SISTER_LENSES:
            # balanced: the correction is as far one way as the other across the frame, and a
            # eighth of a millimetre at most, where unbalanced it would reach nearly half a millimetre
            sizes = [self.correction(k, r / 10) for r in range(0, int(self.CORNER * 10) + 1)]
            self.assertAlmostEqual(max(sizes), -min(sizes), delta=0.04)
            self.assertLess(max(sizes), 0.13)
            self.assertGreater(abs(self.correction(k[:1] + (0.0,) * 3, self.CORNER)
                                   - self.correction(k, self.CORNER)), 0.4)
            centre = scene.centre_focal(calibrated, k)
            self.assertAlmostEqual(centre, calibrated / (1 + k[0]), places=12)
            self.assertTrue(247.0 < centre < 247.5, centre)
            self.assertTrue(249.4 < calibrated < 249.7, calibrated)
            self.assertAlmostEqual(calibrated / centre - 1, 0.0093, delta=0.0003)
            # the two ways of saying where a point lands are one: by the calibrated focal length
            # and the correction, or by the centre's focal length and the pincushion
            for r in (4.0, 10.0, 20.0, 30.0, 38.0):
                tangent = (r + self.correction(k, r)) / calibrated
                self.assertAlmostEqual(r / (centre * (1 + scene.pincushion(k, r))), tangent, places=14)

    def test_they_bend_the_way_and_as_much_as_the_makers_sheet_says(self):
        self.assertEqual(report.LENS_DATA_SHEET_PINCUSHION, self.ZEISS[-1])
        for _, _, k in scene.SISTER_LENSES:
            last = 0.0
            for r, sheet in self.ZEISS:
                bent = scene.pincushion(k, r)
                self.assertGreater(bent, last)                     # outward, and more so farther out
                self.assertAlmostEqual(bent, sheet, delta=0.0012)
                last = bent
            # read the other way round the same numbers are a barrel, and no lens of this design
            flipped = tuple(-c for c in k)
            self.assertLess(scene.pincushion(flipped, 38.0), -0.01)
            self.assertGreater(scene.centre_focal(249.5, flipped), 251.5)
        # what reference/README.md prints of them
        page = " ".join((HERE / "reference" / "README.md").read_text(encoding="utf-8").split())
        for (name, calibrated, k), word in zip(scene.SISTER_LENSES, ("0.09, 0.35, 0.75 and 1.15 % (lens 1016)",
                                                                     "0.08, 0.33, 0.72 and 1.11 % (lens 1017)")):
            shares = [f"{100 * scene.pincushion(k, r):.2f}" for r, _ in self.ZEISS]
            self.assertEqual(f"{', '.join(shares[:3])} and {shares[3]} % (lens {name[-4:]})", word)
            self.assertIn(word, page)
            self.assertIn(f"{calibrated:.3f} ± 0.014 mm", page)
            for c in k:
                digits = f"{c:+.7e}"                       # +9.4729120e-03 -> +0.9472912 x 10^-2
                mantissa, exponent = digits.split("e")
                shown = f"{float(mantissa) / 10:+.7f} x 10^{int(exponent) + 1}"
                self.assertIn(shown, page, shown)
        self.assertIn("+0.06, +0.25, +0.65 and +1.07 %", page)
        self.assertIn(" and ".join(f"{c * (1 + k[0]):.1f}" for _, c, k in scene.SISTER_LENSES) + " mm at the centre",
                      page)
        self.assertIn(" and ".join(f"{scene.centre_focal(c, k):.2f}" for _, c, k in scene.SISTER_LENSES)
                      + " mm for the two lenses above", " ".join(page.split()))

    def test_a_bent_camera_puts_a_point_where_the_calibration_says(self):
        for _, calibrated, k in scene.SISTER_LENSES:
            plain = scene.make_camera(scene.HEAVENS, 113.9, -11.1, 268.7, -16.2, -6.0,
                                      scene.centre_focal(calibrated, k) / self.width)
            cam = scene.Bent(plain, k, self.width)
            mm = self.width / scene.FRAME
            for across, up in ((0.0, 0.0), (0.01, 0.0), (0.04, 0.03), (-0.07, 0.05), (0.08, -0.09)):
                d = view3d.vadd(plain.forward, view3d.vadd(view3d.vmul(plain.right, across),
                                                           view3d.vmul(plain.up, up)))
                x, y, _ = cam.project_direction(d)
                r = math.hypot(x - cam.cx, y - cam.cy) * mm
                self.assertAlmostEqual(r + self.correction(k, r), calibrated * math.hypot(across, up), places=9)
                straight = plain.project_direction(d)
                self.assertGreaterEqual(r, math.hypot(straight[0] - cam.cx, straight[1] - cam.cy) * mm - 1e-12)
                if across or up:                                   # along the same line from the centre
                    self.assertAlmostEqual(math.atan2(y - cam.cy, x - cam.cx),
                                           math.atan2(straight[1] - cam.cy, straight[0] - cam.cx), places=12)
            self.assertIsNone(cam.project_direction(view3d.vmul(plain.forward, -1.0)))

    def test_a_lens_that_does_not_bend_is_the_pinhole(self):
        plain = scene.camera()
        for k in (scene.NO_BEND, (0.0095, 0.0, 0.0, 0.0)):         # the first term alone only renames the lens
            cam = scene.Bent(plain, k, self.width)
            for point in ((0.0, 0.0, 0.0), scene.HEAVENS.moon, (4000.0, -3000.0, 2000.0)):
                for a, b in zip(cam.project(point), plain.project(point)):
                    self.assertAlmostEqual(a, b, places=9)
            left = fit.pinhole_leaves_out(k, self.width)
            self.assertAlmostEqual(left["pinhole_is_long_by"], 0.0, places=9)
            self.assertAlmostEqual(left["moved_km"], 0.0, places=6)
        # and the circle fitted to the sunward arc, as the measuring fits it, in place of the
        # whole edge moves the pinhole's own fit by a hundredth of a percent and 20 metres
        held = [getattr(scene, name) for name in fit.NAMES]
        self.assertAlmostEqual(left["plain"][5] / held[5], 1.0, delta=2e-4)
        self.assertNotAlmostEqual(left["plain"][5] / held[5], 1.0, delta=2e-5)
        for a, b in zip(left["plain"][:5], held[:5]):
            self.assertAlmostEqual(a, b, delta=0.001)

    def test_bent_as_the_sisters_bend_the_fit_is_a_shade_shorter_and_stays_put(self):
        photo = fit.photograph()
        for _, calibrated, k in scene.SISTER_LENSES:
            left = fit.pinhole_leaves_out(k, self.width, photo)
            for want, got in zip(fit.target(photo), fit.predicted(left["bent"], (k, self.width))):
                self.assertAlmostEqual(want, got, places=8)        # it is a fit: exact
            self.assertTrue(0.0003 < left["pinhole_is_long_by"] < 0.0012, left["pinhole_is_long_by"])
            self.assertLess(left["moved_km"], 1.0)
            self.assertGreater(left["moved_km"], 0.3)
            centre = left["focal"] * self.width
            over = centre / scene.centre_focal(calibrated, k) - 1
            self.assertTrue(0.004 < over < 0.007, over)            # this lens was not quite its sisters
            self.assertLess(abs(centre / report.LENS_DATA_SHEET - 1), 0.002)
        # a lens that bent twice as much would move the fit about twice as far
        _, _, k = scene.SISTER_LENSES[0]
        twice = fit.pinhole_leaves_out(k[:1] + tuple(2 * c for c in k[1:]), self.width, photo)
        once = fit.pinhole_leaves_out(k, self.width, photo)
        self.assertAlmostEqual(twice["pinhole_is_long_by"] / once["pinhole_is_long_by"], 2.0, delta=0.15)
        # where the lens's axis meets the film is taken, not known: 0.7 mm any way from the middle
        # of the copy moves the answers by what reference/README.md says, and no more
        focal, moved = [], []
        for axis in ((0.7, 0.0), (-0.7, 0.0), (0.0, 0.7), (0.0, -0.7), (0.5, 0.5), (-0.5, -0.5)):
            off = fit.pinhole_leaves_out(k, self.width, photo, axis)
            focal.append(abs(off["focal"] / once["focal"] - 1))
            moved.append(abs(off["moved_km"] - once["moved_km"]))
        self.assertTrue(0.00015 < max(focal) < 0.00025, max(focal))
        self.assertTrue(0.15 < max(moved) < 0.25, max(moved))
        page = " ".join((HERE / "reference" / "README.md").read_text(encoding="utf-8").split())
        self.assertIn("the answers move by 0.02 % and 0.2 km", page)

    def test_the_horizon_cannot_show_the_bend(self):
        photo = fit.photograph()
        plain = scene.expected(scene.camera(), scene.HEAVENS)["horizon_bow"]
        page = " ".join((HERE / "reference" / "README.md").read_text(encoding="utf-8").split())
        bows = []
        for _, _, k in scene.SISTER_LENSES:
            left = fit.pinhole_leaves_out(k, self.width, photo)
            cam = scene.Bent(scene.make_camera(scene.HEAVENS, *left["bent"]), k, self.width)
            bows.append(scene.expected(cam, scene.HEAVENS, sunward=True)["horizon_bow"])
        self.assertGreater(min(bows), plain)                       # a pincushion bows it more
        self.assertIn(f"bow it by {plain:.4f} of the frame's width and a lens like the two above by {min(bows):.4f}",
                      page)
        self.assertIn(f"bows by {photo['horizon_bow']:.4f}", page)
        # and the photograph's skyline is real ground: its bow is off the smooth Moon's by several
        # times what the lens adds, so it tests neither
        self.assertGreater(abs(photo["horizon_bow"] - plain), 3 * (max(bows) - plain))
        implied = scene.implied()
        km = math.radians(report.view(scene.FOCAL) / scene.FRAME) * implied["horizon_distance"]
        self.assertIn(f"a pixel there is {km:.2f} km of height", page)

    def test_the_report_says_what_was_found_and_what_was_not(self):
        said = []
        out = report.lens(said.append, scene.implied())
        text = " ".join(" ".join(said).split())
        self.assertEqual([row["lens"] for row in out["sisters"]], [name for name, _, _ in scene.SISTER_LENSES])
        for row, (_, calibrated, k) in zip(out["sisters"], scene.SISTER_LENSES):
            self.assertIn(f"calibrated {calibrated:.3f} mm at the frame's centre {row['centre']:.2f} mm "
                          f"pincushion {100 * row['pincushion']:.2f} % at 38 mm", text)
            self.assertAlmostEqual(row["fit_over"], row["fit_centre_mm"] / scene.centre_focal(calibrated, k) - 1,
                                   places=12)
        self.assertTrue(3.5 < out["earth_from_centre_mm"] < 4.8)
        self.assertLess(out["earth_from_centre_mm"], 0.2 * self.CORNER)      # so the fit reads the centre
        self.assertEqual(out["sisters_below"], 2)
        self.assertIn("both below it", text)
        self.assertIn("does not give the result. None was found", text)
        self.assertIn("one 250-mm lens was carried", text)
        self.assertNotIn("may differ very greatly", text)          # a guess in the source, not a finding
        self.assertAlmostEqual(out["longer_at_250_m"], 0.001, delta=0.0001)
        self.assertLess(out["fit_centre_mm"], out["fitted_mm"])


if __name__ == "__main__":
    unittest.main()
