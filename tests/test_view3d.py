"""The camera, and a sphere seen through it."""
import math
import unittest

from support import ROOT  # noqa: F401  (puts the package on the path)

from cellscene.checks import Region
from cellscene.view3d import (Camera, circle_about, clamp_to_view, in_view, ring_on_sphere,
                              shade_region, sphere_outline, unit3)

BOX = (0.0, 0.0, 1000.0, 1000.0)
ORIGIN = (0.0, 0.0, 0.0)


def camera(distance=10.0, focal=2.0):
    """Looking along +y at the origin from `distance` away, z up."""
    return Camera((0.0, -distance, 0.0), (1, 0, 0), (0, 0, 1), (0, 1, 0), focal, BOX)


def area(loop):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1]))) / 2


def sun_at(phase):
    """A light direction making this angle at the sphere with the camera of camera()."""
    return (math.sin(math.radians(phase)), -math.cos(math.radians(phase)), 0.0)


class TheCamera(unittest.TestCase):
    def test_what_is_ahead_lands_in_the_middle_right_is_right_and_up_is_up(self):
        cam = camera()
        self.assertEqual(cam.project(ORIGIN)[:2], (500.0, 500.0))
        x, y, depth = cam.project((1.0, 0.0, 1.0))
        self.assertAlmostEqual(x, 700.0)      # focal 2 frame widths: 1 across at 10 away is 0.2 widths
        self.assertAlmostEqual(y, 300.0)      # and up the page is a smaller y
        self.assertAlmostEqual(depth, 10.0)
        self.assertIsNone(cam.project((0.0, -11.0, 0.0)))        # behind it

    def test_a_mirrored_or_skewed_camera_is_refused(self):
        with self.assertRaises(ValueError):
            Camera(ORIGIN, (-1, 0, 0), (0, 0, 1), (0, 1, 0), 2.0, BOX)
        with self.assertRaises(ValueError):
            Camera(ORIGIN, (1, 0, 0), (0, 0.6, 0.8), (0, 1, 0), 2.0, BOX)

    def test_a_ray_goes_back_through_the_point_it_came_from(self):
        cam = camera()
        for p in ((0.3, 1.0, -0.2), (-2.0, 5.0, 1.5)):
            x, y, _ = cam.project(p)
            ray = cam.ray(x, y)
            to = unit3(tuple(a - b for a, b in zip(p, cam.position)))
            for a, b in zip(ray, to):
                self.assertAlmostEqual(a, b, places=12)
        hit = cam.hit_sphere(500.0, 500.0, ORIGIN, 1.0)
        self.assertAlmostEqual(hit[1], -1.0)                       # the near side
        self.assertIsNone(cam.hit_sphere(0.0, 0.0, ORIGIN, 1.0))   # the corner misses it

    def test_an_instance_matrix_is_the_slope_of_the_projection(self):
        cam = camera(7.0, 3.1)
        at, ex, ey = (0.4, 0.3, -0.2), (0.6, 0.2, 0.1), (-0.1, 0.5, 0.7)
        a, b, c, d, e, f = cam.affine(at, ex, ey)
        self.assertEqual((e, f), cam.project(at)[:2])
        h = 1e-6
        for (mx, my), axis in (((a, b), ex), ((c, d), ey)):
            q = cam.project(tuple(p + h * v for p, v in zip(at, axis)))
            self.assertAlmostEqual((q[0] - e) / h, mx, places=3)
            self.assertAlmostEqual((q[1] - f) / h, my, places=3)


class ASphere(unittest.TestCase):
    def test_its_edge_is_where_sight_lines_graze_it_not_its_widest_circle(self):
        cam = camera()
        outline = sphere_outline(cam, ORIGIN, 1.0, 360)
        grazing = 2000.0 * math.tan(math.asin(1 / 10))            # 201.0 px
        widest = 2000.0 * 1 / 10                                  # 200.0 px
        for x, y in outline:
            self.assertAlmostEqual(math.hypot(x - 500, y - 500), grazing, places=6)
        self.assertGreater(grazing - widest, 1.0)

    def test_the_night_takes_the_share_of_the_disc_the_phase_gives_it(self):
        far = camera(1.0e6, 2.0e5)                                # as good as parallel sight lines
        disc = area(sphere_outline(far, ORIGIN, 1.0, 720))
        for phase in (20, 45, 67, 90, 120, 160):
            loops = shade_region(far, ORIGIN, 1.0, sun_at(phase), 0.0, 720)
            self.assertEqual(len(loops), 1)
            self.assertAlmostEqual(area(loops[0]) / disc, (1 - math.cos(math.radians(phase))) / 2,
                                   places=3, msg=f"phase {phase}")

    def test_the_night_is_on_the_side_away_from_the_light(self):
        cam = camera()
        loop = shade_region(cam, ORIGIN, 1.0, sun_at(60), 0.0, 720)[0]
        middle = sum(p[0] for p in loop) / len(loop)
        self.assertLess(middle, 500.0)       # the light is to the right; the dark is to the left
        lit = shade_region(cam, ORIGIN, 1.0, tuple(-c for c in sun_at(60)), 0.0, 720)[0]
        self.assertGreater(sum(p[0] for p in lit) / len(lit), 500.0)
        self.assertAlmostEqual(area(loop) + area(lit), area(sphere_outline(cam, ORIGIN, 1.0, 720)),
                               delta=1.0)

    def test_darker_bands_lie_inside_lighter_ones_and_all_inside_the_disc(self):
        cam = camera()
        disc = Region([sphere_outline(cam, ORIGIN, 1.0, 720)])
        outer = disc
        for level in (0.9, 0.6, 0.3, 0.1, 0.0, -0.3):
            loops = shade_region(cam, ORIGIN, 1.0, sun_at(60), level, 360)
            for q in (q for loop in loops for q in loop):
                self.assertLess(disc.outside_by(q), 0.02)
            if len(loops) == 1:              # (a band that rings the lit cap is a face with a hole)
                for q in loops[0]:
                    self.assertLess(outer.outside_by(q), 0.02, f"level {level}")
                outer = Region(loops)

    def test_a_cap_under_the_light_wholly_in_view_is_cut_out_as_a_hole(self):
        loops = shade_region(camera(), ORIGIN, 1.0, sun_at(20), 0.95)
        self.assertEqual(len(loops), 2)
        self.assertAlmostEqual(area(loops[1]) / area(loops[0]), 0.108, places=2)   # the cap, as a share of the disc
        self.assertEqual(shade_region(camera(), ORIGIN, 1.0, sun_at(20), -1.0), [])

    def test_a_ring_behind_the_sphere_is_carried_along_its_edge(self):
        cam = camera()
        disc = Region([sphere_outline(cam, ORIGIN, 1.0, 720)])
        toward, side, behind = (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)
        in_front = ring_on_sphere(cam, ORIGIN, 1.0, circle_about(toward, math.cos(0.4), 90))
        self.assertEqual(len(in_front), 90)                       # wholly in view: nothing added
        self.assertIsNone(ring_on_sphere(cam, ORIGIN, 1.0, circle_about(behind, math.cos(0.4), 90)))
        straddling = ring_on_sphere(cam, ORIGIN, 1.0, circle_about(side, math.cos(0.4), 180))
        on_edge = [q for q in straddling if abs(math.hypot(q[0] - 500, q[1] - 500) - 201.0075) < 0.01]
        self.assertGreater(len(on_edge), 5)                       # part of it runs along the edge
        for q in straddling:
            self.assertLess(disc.outside_by(q), 0.02)
        # about half of that ring's inside is in view: its loop is about half an ellipse
        whole = math.pi * (200 * math.sin(0.4)) * (200 * math.sin(0.4) * math.sin(math.radians(5.7)))
        self.assertGreater(area(straddling), 0)
        self.assertLess(area(straddling), 4 * whole + 3000)

    def test_a_hidden_point_slides_to_the_nearest_point_of_the_edge(self):
        cam = camera()
        hidden = unit3((0.6, 0.8, 0.0))
        self.assertFalse(in_view(cam, ORIGIN, 1.0, hidden))
        slid = clamp_to_view(cam, ORIGIN, 1.0, hidden)
        x, y, _ = cam.project(slid)
        self.assertAlmostEqual(math.hypot(x - 500, y - 500), 2000.0 * math.tan(math.asin(0.1)), places=6)
        self.assertGreater(x, 500.0)
        self.assertAlmostEqual(y, 500.0)
        seen = unit3((0.6, -0.8, 0.0))
        self.assertEqual(clamp_to_view(cam, ORIGIN, 1.0, seen), seen)


if __name__ == "__main__":
    unittest.main()
