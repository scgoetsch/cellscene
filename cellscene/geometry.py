"""Plane geometry on the page: page pixels, y running down.

Points are (x, y) tuples. A curve is a list of Bezier knots [(point, handle_in, handle_out)];
`turtle()` writes one as a walk of lines and arcs, `knots_from_segments()` takes cubic segments
copied from a drawing program.

The sampling rules here are the ones Blender's curve nodes use, so that a scene drawn by this
package and the same scene built in Blender put every object in the same place:
`resample()` and `spread_along()` give int(length / step) + 1 points with both ends included,
and `auto_handles()` is Blender's AUTO handle rule.
"""
from __future__ import annotations

import bisect
import math


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def num(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def pt(p) -> str:
    return f"{num(p[0])} {num(p[1])}"


def add(a, b):
    return (a[0] + b[0], a[1] + b[1])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def mul(a, s):
    return (a[0] * s, a[1] * s)


def unit(a):
    d = math.hypot(a[0], a[1])
    return (a[0] / d, a[1] / d) if d else (0.0, 0.0)


def left(t):
    """Left-hand normal of a direction, as the eye sees it (the page's y runs down)."""
    return (t[1], -t[0])


def bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    a, b, c, d = u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
            a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


def cut(seg, t0, t1):
    """The part of a cubic segment between parameters t0 and t1 (de Casteljau, twice)."""
    def split(s, t):
        p0, p1, p2, p3 = s
        a, b, c = mix(p0, p1, t), mix(p1, p2, t), mix(p2, p3, t)
        d, e = mix(a, b, t), mix(b, c, t)
        f = mix(d, e, t)
        return (p0, a, d, f), (f, e, c, p3)
    right = split(seg, t0)[1] if t0 > 0.0 else seg
    return split(right, (t1 - t0) / (1.0 - t0))[0] if t1 < 1.0 else right


def cumulative(pts):
    out = [0.0]
    for a, b in zip(pts, pts[1:]):
        out.append(out[-1] + math.dist(a, b))
    return out


def along(pts, cum, s):
    """Point at arclength s on a polyline."""
    s = max(0.0, min(cum[-1], s))
    lo, hi = 0, len(cum) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cum[mid] <= s:
            lo = mid
        else:
            hi = mid
    span = cum[hi] - cum[lo]
    return mix(pts[lo], pts[hi], (s - cum[lo]) / span if span else 0.0)


def resample(pts, step):
    """Evenly spaced points along a polyline, both ends included: int(length / step) + 1 of
    them, which is what Blender's Resample Curve and Curve to Points do in Length mode."""
    cum = cumulative(pts)
    count = int(cum[-1] / step) + 1
    if count < 2:
        return [pts[0]]
    return [along(pts, cum, cum[-1] * i / (count - 1)) for i in range(count)]


def trim(pts, s0, s1=None):
    """The part of a polyline between two arclengths (Blender's Trim Curve)."""
    cum = cumulative(pts)
    s1 = cum[-1] if s1 is None else s1
    return ([along(pts, cum, s0)] + [p for p, c in zip(pts, cum) if s0 < c < s1]
            + [along(pts, cum, s1)])


def spread_along(pts, step):
    """Like resample(), and with each point the polyline's own tangent there: the tangents at
    its corners blended along the segment, which is the Tangent that Blender's Curve to Points
    hands on. On a bend this is not the bisector of the coarse points."""
    cum, own = cumulative(pts), tangents(pts)
    count = int(cum[-1] / step) + 1
    out = []
    for i in range(count):
        s = cum[-1] * i / (count - 1) if count > 1 else 0.0
        hi = min(len(cum) - 1, max(1, bisect.bisect_right(cum, s)))
        lo, span = hi - 1, cum[hi] - cum[hi - 1]
        f = min(1.0, max(0.0, (s - cum[lo]) / span)) if span else 0.0
        out.append((mix(pts[lo], pts[hi], f), unit(mix(own[lo], own[hi], f))))
    return out


def spread_around(pts, step, phase=0.0):
    """Points and tangents spaced evenly round a CLOSED polyline (its last point is its first):
    int(length / step) of them, so that none is closer than `step` and the seam shows no gap
    and no doubled point. `phase` (0..1) starts the row that fraction of one spacing along."""
    cum, own = cumulative(pts), loop_tangents(pts)
    count = max(1, int(cum[-1] / step))
    out = []
    for i in range(count):
        s = cum[-1] * ((i + phase) % count) / count
        hi = min(len(cum) - 1, max(1, bisect.bisect_right(cum, s)))
        lo, span = hi - 1, cum[hi] - cum[hi - 1]
        f = min(1.0, max(0.0, (s - cum[lo]) / span)) if span else 0.0
        out.append((mix(pts[lo], pts[hi], f), unit(mix(own[lo], own[hi], f))))
    return out


def hash_random(index: int, seed: int = 0) -> float:
    """A repeatable number in 0..1 for item `index`: Jenkins' lookup3 final mix of (seed, index).
    It is what Blender's Random Value node gives a point, so scattered things land where a
    Blender build of the same scene puts them."""
    m = 0xFFFFFFFF

    def rot(x, k):
        return ((x << k) | (x >> (32 - k))) & m
    a = b = c = (0xDEADBEEF + (2 << 2) + 13) & m
    a, b = (a + seed) & m, (b + index) & m
    c ^= b; c = (c - rot(b, 14)) & m   # noqa: E702
    a ^= c; a = (a - rot(c, 11)) & m   # noqa: E702
    b ^= a; b = (b - rot(a, 25)) & m   # noqa: E702
    c ^= b; c = (c - rot(b, 16)) & m   # noqa: E702
    a ^= c; a = (a - rot(c, 4)) & m    # noqa: E702
    b ^= a; b = (b - rot(a, 14)) & m   # noqa: E702
    c ^= b; c = (c - rot(b, 24)) & m   # noqa: E702
    return c / m


def tangents(pts):
    """Unit tangents of a polyline: the bisector at inner points, the end segments at the ends."""
    if len(pts) < 2:
        return [(1.0, 0.0)] * len(pts)
    out = [unit(sub(pts[1], pts[0]))]
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        out.append(unit(add(unit(sub(b, a)), unit(sub(c, b)))))
    out.append(unit(sub(pts[-1], pts[-2])))
    return out


def loop_tangents(pts):
    """Unit tangents of a CLOSED polyline (its last point is its first): as tangents(), with
    the seam given the bisector of the segments that meet there."""
    out = tangents(pts)
    out[0] = out[-1] = unit(add(unit(sub(pts[1], pts[0])), unit(sub(pts[-1], pts[-2]))))
    return out


def point_in_polygon(p, poly):
    x, y = p
    inside = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            inside = not inside
    return inside


# ---- curves on the page ---------------------------------------------------------------------
def knots_from_segments(segs):
    """Cubic segments [(P0, H0, H1, P1), ...] in page px -> knots [(co, handle_in, handle_out)]."""
    out = []
    for i in range(len(segs) + 1):
        co = segs[i][0] if i < len(segs) else segs[-1][3]
        h_out = segs[i][1] if i < len(segs) else None
        h_in = segs[i - 1][2] if i > 0 else None
        out.append([co, h_in if h_in is not None else sub(co, sub(h_out, co)),
                    h_out if h_out is not None else sub(co, sub(h_in, co))])
    return out


def turtle(heading_deg, steps, anchor_step, anchor_at):
    """Lines and circular arcs, joined tangent to tangent, as Bezier knots in page px.
    heading_deg: the direction the walk sets off in; 0 points right, 90 down the page.
    steps: ("L", length) or ("A", radius, turn_deg), a positive turn being clockwise on the page.
    The knot that starts step `anchor_step` is placed at `anchor_at`."""
    th = math.radians(heading_deg)
    p = (0.0, 0.0)
    knots = [[p, None, None]]
    starts = []

    def d(t):
        return (math.cos(t), math.sin(t))

    def right(t):
        return (-math.sin(t), math.cos(t))

    for step in steps:
        starts.append(len(knots) - 1)
        if step[0] == "L":
            q = add(p, mul(d(th), step[1]))
            knots[-1][2] = add(p, mul(d(th), step[1] / 3))
            knots.append([q, sub(q, mul(d(th), step[1] / 3)), None])
            p = q
        else:
            _, r, turn = step
            n = max(1, math.ceil(abs(turn) / 45.0))
            phi = math.radians(turn) / n
            s = 1.0 if turn > 0 else -1.0
            k = 4.0 / 3.0 * math.tan(abs(phi) / 4.0) * r
            for _ in range(n):
                c = add(p, mul(right(th), s * r))
                knots[-1][2] = add(p, mul(d(th), k))
                th += phi
                p = sub(c, mul(right(th), s * r))
                knots.append([p, sub(p, mul(d(th), k)), None])
    shift = sub(anchor_at, knots[starts[anchor_step]][0])
    knots = [[add(k[0], shift), add(k[1], shift) if k[1] else None,
              add(k[2], shift) if k[2] else None] for k in knots]
    knots[0][1] = sub(knots[0][0], sub(knots[0][2], knots[0][0]))
    knots[-1][2] = sub(knots[-1][0], sub(knots[-1][1], knots[-1][0]))
    return knots


def circle_knots(centre, radius, start_deg=0.0):
    """A full circle as Bezier knots, running clockwise as seen (the page's y runs down) from the
    point at `start_deg` (anticlockwise from the +x axis, as seen). Its last knot is its first."""
    q = math.radians(start_deg)
    start = (centre[0] + radius * math.cos(q), centre[1] - radius * math.sin(q))
    return turtle(-start_deg + 90.0, [("A", radius, 360.0)], 0, start)


def offset_steps(steps, d):
    """The same walk for a curve running `d` px to the right-hand side of this one."""
    return [s if s[0] == "L" else ("A", s[1] - d if s[2] > 0 else s[1] + d, s[2]) for s in steps]


def extend_knots(knots, px):
    """Run both ends straight on by `px`, so a path that stops at the frame leaves it."""
    knots = [list(k) for k in knots]
    first, last = knots[0], knots[-1]
    d0 = unit(sub(first[2], first[0]))
    d1 = unit(sub(last[1], last[0]))
    new0 = sub(first[0], mul(d0, px))
    new1 = sub(last[0], mul(d1, px))
    first[1] = sub(first[0], mul(d0, px / 3))
    last[2] = sub(last[0], mul(d1, px / 3))
    return ([[new0, sub(new0, mul(d0, px / 3)), add(new0, mul(d0, px / 3))]] + knots
            + [[new1, add(new1, mul(d1, px / 3)), sub(new1, mul(d1, px / 3))]])


def gap_side(a_pts, b_pts, reach):
    """+1 if path B lies on the left-hand side of path A (as the eye sees it), else -1."""
    votes = 0
    for i in range(1, len(a_pts) - 1, 3):
        t = sub(a_pts[i + 1], a_pts[i - 1])
        q = min(b_pts, key=lambda b: (b[0] - a_pts[i][0]) ** 2 + (b[1] - a_pts[i][1]) ** 2)
        off = sub(q, a_pts[i])
        if math.hypot(*off) < reach:
            votes += 1 if left(t)[0] * off[0] + left(t)[1] * off[1] > 0 else -1
    if votes == 0:
        raise RuntimeError("cannot tell which side of a membrane its partner is on")
    return 1.0 if votes > 0 else -1.0


def auto_handles(pts):
    """Cubic segments through points the way Blender's AUTO handles set them: each handle lies
    along the bisector of its neighbours and is 1/2.5614 of the segment long."""
    dirs = tangents(pts)
    segs = []
    for (a, da), (b, db) in zip(zip(pts, dirs), list(zip(pts, dirs))[1:]):
        h = math.dist(a, b) / 2.5614
        segs.append((a, add(a, mul(da, h)), sub(b, mul(db, h)), b))
    return segs


class Path:
    """An editable Bezier path: knots [(point, handle_in, handle_out)] in page px. A closed
    path ends on the knot it starts on."""

    def __init__(self, name, knots, closed=False):
        self.name, self.closed = name, closed
        self.knots = [[tuple(map(float, k[0])), tuple(map(float, k[1])), tuple(map(float, k[2]))]
                      for k in knots]
        if closed and math.dist(self.knots[0][0], self.knots[-1][0]) > 1e-6:
            raise ValueError(f"{name}: a closed path must end on the knot it starts on")

    def segments(self):
        return [(a[0], a[2], b[1], b[0]) for a, b in zip(self.knots, self.knots[1:])]

    def sample(self, per_seg=24):
        """Points at even parameter steps, as Blender evaluates a curve of that resolution."""
        out = []
        for seg in self.segments():
            out += [bezier(*seg, i / per_seg) for i in range(per_seg)]
        out.append(self.knots[-1][0])
        return out

    def d(self):
        segs = self.segments()
        return f"M{pt(segs[0][0])}" + "".join(f"C{pt(s[1])} {pt(s[2])} {pt(s[3])}" for s in segs)


class Chain:
    """Cubic segments with an arclength table, for trimming a curve and aiming a head on it."""

    def __init__(self, segs, per=24):
        self.segs, self.per = segs, per
        self.pts = [bezier(*s, i / per) for s in segs for i in range(per)] + [segs[-1][3]]
        self.cum = cumulative(self.pts)
        self.length = self.cum[-1]
        self.straight = len(segs) == 1

    def at(self, s):
        return along(self.pts, self.cum, s)

    def _param(self, s):
        s = max(0.0, min(self.length, s))
        i = max(j for j, c in enumerate(self.cum) if c <= s)
        i = min(i, len(self.cum) - 2)
        span = self.cum[i + 1] - self.cum[i]
        g = i + ((s - self.cum[i]) / span if span else 0.0)
        k = min(int(g // self.per), len(self.segs) - 1)
        return k, g / self.per - k

    def d(self, s0, s1):
        """SVG path data for the part between two arclengths."""
        if self.straight:
            return f"M{pt(self.at(s0))}L{pt(self.at(s1))}"
        (k0, t0), (k1, t1) = self._param(s0), self._param(s1)
        parts = []
        for k in range(k0, k1 + 1):
            parts.append(cut(self.segs[k], t0 if k == k0 else 0.0, t1 if k == k1 else 1.0))
        return f"M{pt(parts[0][0])}" + "".join(f"C{pt(p[1])} {pt(p[2])} {pt(p[3])}" for p in parts)


def superellipse(a, b, square, n=40):
    """A rounded box as a smooth closed path: |x/a|^(2/square) + |y/b|^(2/square) = 1, with its
    anchors spaced evenly along the outline and joined by Catmull-Rom cubics."""
    fine = []
    for i in range(2400):
        q = 2 * math.pi * i / 2400
        cq, sq = math.cos(q), math.sin(q)
        fine.append((a * math.copysign(abs(cq) ** square, cq), b * math.copysign(abs(sq) ** square, sq)))
    ring = fine + [fine[0]]
    cum = cumulative(ring)
    p = [along(ring, cum, cum[-1] * i / n) for i in range(n)]
    d = f"M{pt(p[0])}"
    for i in range(n):
        p0, p1, p2, p3 = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
        d += (f"C{pt(add(p1, mul(sub(p2, p0), 1 / 6)))} {pt(sub(p2, mul(sub(p3, p1), 1 / 6)))} "
              f"{pt(p2)}")
    return d + "Z"
