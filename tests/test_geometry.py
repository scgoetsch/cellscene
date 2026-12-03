"""The geometry the placement rules stand on."""
import math
import unittest

from support import ROOT  # noqa: F401  (puts the package on the path)

from cellscene import geometry as g


def length(pts):
    return g.cumulative(pts)[-1]


class Walks(unittest.TestCase):
    def test_a_line_and_a_quarter_turn_end_where_they_should(self):
        path = g.Path("p", g.turtle(0.0, [("L", 100), ("A", 50, 90), ("L", 30)], 0, (0.0, 0.0)))
        pts = path.sample(24)
        self.assertAlmostEqual(pts[0][0], 0.0, places=6)
        # heading 0 points right and 90 down the page; a positive arc turns clockwise as seen
        self.assertAlmostEqual(pts[-1][0], 150.0, delta=0.05)
        self.assertAlmostEqual(pts[-1][1], 80.0, delta=0.05)
        self.assertAlmostEqual(length(pts), 100 + 50 * math.pi / 2 + 30, delta=0.05)

    def test_a_circle_closes_on_its_first_knot_and_has_the_right_length(self):
        path = g.Path("c", g.circle_knots((200.0, 100.0), 80.0), closed=True)
        pts = path.sample(24)
        self.assertLess(math.dist(pts[0], pts[-1]), 1e-6)
        self.assertAlmostEqual(length(pts), 2 * math.pi * 80, delta=0.05)
        for p in pts:
            self.assertAlmostEqual(math.dist(p, (200.0, 100.0)), 80.0, delta=0.03)

    def test_a_path_called_closed_that_does_not_close_is_refused(self):
        with self.assertRaises(ValueError):
            g.Path("open", g.turtle(0.0, [("L", 100)], 0, (0.0, 0.0)), closed=True)

    def test_an_offset_walk_stays_the_same_distance_away(self):
        walk = [("L", 150), ("A", 200, 90), ("L", 300), ("A", 110, -180), ("L", 200)]
        apart = 60.0
        a = g.Path("a", g.turtle(90.0, walk, 0, (500.0, 0.0))).sample(24)
        b = g.Path("b", g.turtle(90.0, g.offset_steps(walk, apart), 0, (500.0 - apart, 0.0))).sample(24)
        for p in g.resample(b, 20.0):
            nearest = min(math.dist(p, q) for q in a)
            self.assertAlmostEqual(nearest, apart, delta=0.6)


class Spreading(unittest.TestCase):
    def test_along_an_open_path_the_steps_are_even(self):
        pts = g.Path("p", g.turtle(0.0, [("L", 100), ("A", 50, 90), ("L", 30)], 0, (0.0, 0.0))).sample(24)
        seats = g.spread_along(pts, 7.0)
        self.assertEqual(len(seats), int(length(pts) / 7.0) + 1)
        self.assertLess(math.dist(seats[0][0], pts[0]), 1e-6)       # both ends are seated,
        self.assertLess(math.dist(seats[-1][0], pts[-1]), 1e-6)     # so the step is stretched
        even = length(pts) / (len(seats) - 1)
        self.assertGreaterEqual(even, 7.0)
        for (p, t), (q, _) in zip(seats, seats[1:]):
            self.assertAlmostEqual(math.dist(p, q), even, delta=0.05)
            self.assertAlmostEqual(math.hypot(*t), 1.0, places=6)

    def test_around_a_closed_path_there_is_no_seam(self):
        pts = g.Path("c", g.circle_knots((0.0, 0.0), 100.0), closed=True).sample(24)
        seats = g.spread_around(pts, 9.0)
        self.assertEqual(len(seats), int(length(pts) / 9.0))
        gaps = [math.dist(p, q) for (p, _), (q, _) in zip(seats, seats[1:] + seats[:1])]
        self.assertLess(max(gaps) - min(gaps), 0.05)          # the last-to-first gap included
        self.assertGreaterEqual(min(gaps), 9.0 - 0.05)
        for p, t in seats:                                    # each tangent lies along the circle
            self.assertAlmostEqual(p[0] * t[0] + p[1] * t[1], 0.0, delta=1.5)

    def test_half_a_step_of_phase_puts_seats_between_seats(self):
        pts = g.Path("c", g.circle_knots((0.0, 0.0), 100.0), closed=True).sample(24)
        even, odd = g.spread_around(pts, 9.0), g.spread_around(pts, 9.0, 0.5)
        step = length(pts) / len(even)
        nearest = min(math.dist(odd[0][0], p) for p, _ in even)
        self.assertAlmostEqual(nearest, step / 2, delta=0.1)


class Shapes(unittest.TestCase):
    def test_point_in_polygon(self):
        square = [(0, 0), (10, 0), (10, 10), (0, 10)]
        self.assertTrue(g.point_in_polygon((5, 5), square))
        self.assertFalse(g.point_in_polygon((15, 5), square))
        self.assertFalse(g.point_in_polygon((5, -1), square))

    def test_trim_keeps_the_part_between_two_distances_along(self):
        pts = [(0.0, 0.0), (50.0, 0.0), (100.0, 0.0)]
        cut = g.trim(pts, 10.0, 75.0)
        self.assertEqual([round(p[0], 6) for p in cut], [10.0, 50.0, 75.0])

    def test_the_same_index_and_seed_give_the_same_number(self):
        self.assertEqual(g.hash_random(7, 3), g.hash_random(7, 3))
        self.assertNotEqual(g.hash_random(7, 3), g.hash_random(8, 3))
        self.assertTrue(all(0.0 <= g.hash_random(i) < 1.0 for i in range(200)))


if __name__ == "__main__":
    unittest.main()
