"""capsule.py -- a tapered capsule: everything within a changing distance of a line segment.

A capsule is given by its two ends `a` and `b` and the half-width at each, `ra` and `rb`: it
is the smallest convex shape that holds the disc of radius ra about a and the disc of radius
rb about b. A limb drawn this way has one length and two widths and joins the next limb
without a gap, because both share a disc at the joint.

Standard library only; nothing here knows about horses.
"""
from __future__ import annotations

import math


def distance(p, a, ra, b, rb):
    """How far a point is outside a capsule; negative inside, zero on its edge."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    h = math.hypot(dx, dy)
    if h <= abs(ra - rb) + 1e-9:                       # one disc holds the other
        return (math.dist(p, a) - ra) if ra >= rb else (math.dist(p, b) - rb)
    ux, uy = dx / h, dy / h
    px, py = p[0] - a[0], p[1] - a[1]
    along, across = px * ux + py * uy, abs(-px * uy + py * ux)
    slope = (ra - rb) / h
    flank = math.sqrt(1.0 - slope * slope)
    k = along * flank - across * slope
    if k < 0.0:
        return math.hypot(across, along) - ra
    if k > flank * h:
        return math.hypot(across, along - h) - rb
    return across * flank + along * slope - ra


def outline(a, ra, b, rb, n=10):
    """A capsule's edge as a closed loop of points, anticlockwise, `n` to each quarter turn."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    h = math.hypot(dx, dy)
    if h <= abs(ra - rb) + 1e-9:
        c, r = (a, ra) if ra >= rb else (b, rb)
        return [(c[0] + r * math.cos(2 * math.pi * i / (4 * n)), c[1] + r * math.sin(2 * math.pi * i / (4 * n)))
                for i in range(4 * n)]
    base = math.atan2(dy, dx)
    lean = math.asin((ra - rb) / h)                    # how far the flanks tilt from the axis
    pts = []
    for centre, r, start, end in ((a, ra, base + math.pi / 2 - lean, base + 3 * math.pi / 2 + lean),
                                  (b, rb, base - math.pi / 2 + lean, base + math.pi / 2 - lean)):
        steps = max(2, round(2 * n * (end - start) / math.pi))
        for i in range(steps + 1):
            t = start + (end - start) * i / steps
            pts.append((centre[0] + r * math.cos(t), centre[1] + r * math.sin(t)))
    return pts


def bounds(a, ra, b, rb):
    """(left, bottom, right, top) of a capsule."""
    return (min(a[0] - ra, b[0] - rb), min(a[1] - ra, b[1] - rb),
            max(a[0] + ra, b[0] + rb), max(a[1] + ra, b[1] + rb))


def area(a, ra, b, rb):
    """A capsule's area, exactly: two sectors and the two trapezia between the flanks."""
    h = math.dist(a, b)
    if h <= abs(ra - rb) + 1e-9:
        return math.pi * max(ra, rb) ** 2
    lean = math.asin((ra - rb) / h)
    flank = math.sqrt(h * h - (ra - rb) ** 2)
    return ra * ra * (math.pi / 2 + lean) + rb * rb * (math.pi / 2 - lean) + (ra + rb) * flank


def polygon_area(pts):
    """The area inside a closed loop of points (positive when anticlockwise)."""
    return 0.5 * sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(pts, pts[1:] + pts[:1]))
