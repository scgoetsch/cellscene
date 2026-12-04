"""ground.py -- the terrain of the Tetons scene, and where it is in the scene's space.

Draws nothing. terrain.bin holds three grids of heights cut from the U.S. Geological Survey's
elevation tiles by terrain_build.py (finest first: about the river bend, over the range, across
the valley); terrain.json says what each is.

The scene's space is in metres: x east and y north of ORIGIN on the map, z up.

    x, y = flat(lat, lon)            a point's place on the plane touching the Earth at ORIGIN
    lat, lon = latlon(x, y)          and back
    z = height(x, y) - drop(x, y)    the ground there, with the Earth's curve taken off

The Earth is round, so ground far from ORIGIN stands lower than its height says: by its
distance squared over twice the Earth's radius (16 m at 14 km). Light bends the same way and
gives REFRACTION of that back. Both are in drop(); with it, a straight line in this space is a
line of sight, wherever the camera stands. What is left out is small and is said in
sphere_leaves_out(): heights are raised straight up, not along the plumb line.

Standard library only.
"""
from __future__ import annotations

import json
import math
import zlib
from array import array
from itertools import accumulate
from pathlib import Path

HERE = Path(__file__).resolve().parent

# ---- DOCUMENTED -----------------------------------------------------------------------------
SEMI_MAJOR, FLATTENING = 6378137.0, 1 / 298.257222101     # the GRS 80 ellipsoid, m (EPSG 7019)
# The usual allowance for the bending of light near the ground: a ray curves down with about
# 0.13 of the Earth's own curvature. It is a convention for ordinary daytime air and changes
# with the weather; reference/README.md says where it was read and what the range is.
REFRACTION = 0.13

# ---- a choice -------------------------------------------------------------------------------
ORIGIN = (43.75, -110.65)          # degrees north, east: a round point in the valley

_E2 = FLATTENING * (2 - FLATTENING)
_S0, _C0 = math.sin(math.radians(ORIGIN[0])), math.cos(math.radians(ORIGIN[0]))
_N0 = SEMI_MAJOR / math.sqrt(1 - _E2 * _S0 * _S0)                  # radius east-west at ORIGIN
_M0 = SEMI_MAJOR * (1 - _E2) / (1 - _E2 * _S0 * _S0) ** 1.5        # radius north-south
RADIUS = math.sqrt(_N0 * _M0)                                      # the Earth's radius there, m
BEND = (1 - REFRACTION) / (2 * RADIUS)                             # drop per metre squared


def flat(lat, lon):
    """-> (x, y): where the point of the ellipsoid at (lat, lon) is on the plane that touches
    it at ORIGIN, metres east and north. Exact."""
    s, c = math.sin(math.radians(lat)), math.cos(math.radians(lat))
    n = SEMI_MAJOR / math.sqrt(1 - _E2 * s * s)
    dl = math.radians(lon - ORIGIN[1])
    p = n * c * math.cos(dl) - _N0 * _C0             # toward the meridian plane, from ORIGIN
    q = n * (1 - _E2) * s - _N0 * (1 - _E2) * _S0    # along the axis
    return n * c * math.sin(dl), -_S0 * p + _C0 * q


def latlon(x, y):
    """-> (lat, lon) of the point of the ellipsoid that flat() puts at (x, y)."""
    t = _S0 / _C0
    lat = ORIGIN[0] + math.degrees(y / _M0 - x * x * t / (2 * _M0 * _N0))
    lon = ORIGIN[1] + math.degrees(x / (_N0 * _C0) * (1 + y * t / _M0))
    for _ in range(3):                                # the series is right to a metre; finish it
        fx, fy = flat(lat, lon)
        lat += math.degrees((y - fy) / _M0)
        lon += math.degrees((x - fx) / (_N0 * math.cos(math.radians(lat))))
    return lat, lon


def drop(x, y):
    """How far below its own height the ground at (x, y) stands in the scene's space, m."""
    return BEND * (x * x + y * y)


class Grid:
    """Heights at the centres of cells, rows from the north."""

    def __init__(self, head, blob):
        self.__dict__.update(head)
        self._blob, self._h = blob, None

    @property
    def h(self):
        if self._h is None:
            n = self.cols * self.rows
            raw = zlib.decompress(self._blob[self.offset:self.offset + self.length])
            if len(raw) != 2 * n:
                raise ValueError(f"terrain.bin: grid {self.name!r} is not {self.cols} x {self.rows}")
            steps = [(v >> 1) ^ -(v & 1) for v in (lo | hi << 8 for lo, hi in zip(raw[:n], raw[n:]))]
            out = array("H")
            for r in range(self.rows):
                out.extend(accumulate(steps[r * self.cols:(r + 1) * self.cols]))
            self._h = out
        return self._h

    def bounds(self):
        """(west, south, east, north) of the cells' CENTRES: where heights can be read."""
        return (self.west + 0.5 * self.dlon, self.north + (self.rows - 0.5) * self.dlat,
                self.west + (self.cols - 0.5) * self.dlon, self.north + 0.5 * self.dlat)

    def height(self, lat, lon):
        """The height at a point, between the four cell centres about it; None outside."""
        fj, fi = (lon - self.west) / self.dlon - 0.5, (lat - self.north) / self.dlat - 0.5
        if not (0 <= fj <= self.cols - 1 and 0 <= fi <= self.rows - 1):
            return None
        j, i = min(int(fj), self.cols - 2), min(int(fi), self.rows - 2)
        u, v, h, k = fj - j, fi - i, self.h, i * self.cols + j
        return ((h[k] * (1 - u) + h[k + 1] * u) * (1 - v)
                + (h[k + self.cols] * (1 - u) + h[k + self.cols + 1] * u) * v)


_GRIDS = None


def grids():
    """The grids, finest first. Read once."""
    global _GRIDS
    if _GRIDS is None:
        head = json.loads((HERE / "terrain.json").read_text())
        blob = (HERE / "terrain.bin").read_bytes()
        _GRIDS = [Grid(g, blob) for g in head["grids"]]
    return _GRIDS


def height_at(lat, lon):
    """The ground's height (m) at a place, from the finest grid that holds it; None off all."""
    for g in grids():
        h = g.height(lat, lon)
        if h is not None:
            return h
    return None


def height(x, y):
    return height_at(*latlon(x, y))


def point(lat, lon, above=0.0):
    """A place on the ground (or `above` it, m) -> (x, y, z) in the scene's space."""
    x, y = flat(lat, lon)
    return x, y, height_at(lat, lon) + above - drop(x, y)


# ---- looking along the ground ---------------------------------------------------------------
def _series(cx, cy, sa, ca):
    """lat and lon (degrees) along the line (cx + t sa, cy + t ca), each as a quadratic in t."""
    t0, k = _S0 / _C0, 180 / math.pi
    lat = (ORIGIN[0] + k * (cy / _M0 - cx * cx * t0 / (2 * _M0 * _N0)),
           k * (ca / _M0 - cx * sa * t0 / (_M0 * _N0)),
           k * (-sa * sa * t0 / (2 * _M0 * _N0)))
    lon = (ORIGIN[1] + k * cx / (_N0 * _C0) * (1 + cy * t0 / _M0),
           k * (sa * (1 + cy * t0 / _M0) + cx * ca * t0 / _M0) / (_N0 * _C0),
           k * sa * ca * t0 / (_M0 * _N0 * _C0))
    return lat, lon


def _pieces(lat, lon, t0, t1):
    """The stretch t0..t1 of a line cut into pieces [(from, to, grid)], each read from the
    finest grid that holds it. The line is near enough straight on the map for this."""
    def at(t):
        return lat[0] + t * (lat[1] + t * lat[2]), lon[0] + t * (lon[1] + t * lon[2])

    (la0, lo0), (la1, lo1) = at(t0), at(t1)
    todo, out = [(t0, t1)], []
    for g in grids():
        w, s, e, n = g.bounds()
        lo, hi = t0, t1
        for a, b, low, high in ((la0, la1, s, n), (lo0, lo1, w, e)):
            if abs(b - a) < 1e-15:
                if not low <= a <= high:
                    lo, hi = 1.0, 0.0
                continue
            ta, tb = sorted((t0 + (low - a) / (b - a) * (t1 - t0), t0 + (high - a) / (b - a) * (t1 - t0)))
            lo, hi = max(lo, ta), min(hi, tb)
        lo, hi = lo + 1.0, hi - 1.0            # a metre inside, for the line's slight bend
        rest = []
        for a, b in todo:
            if hi <= a or lo >= b or hi <= lo:
                rest.append((a, b))
                continue
            out.append((max(a, lo), min(b, hi), g))
            if a < lo:
                rest.append((a, lo))
            if hi < b:
                rest.append((hi, b))
        todo = rest
    return sorted(out, key=lambda p: p[0])


def sight(eye, bearing, near=30.0, far=32000.0, step=20.0, grow=0.0, breaks=(), where=False):
    """Looking from `eye` (x, y, z) along a compass bearing (degrees): the steepest slope up to
    the ground, as rise over run, in each stretch of distance.

    -> [slope or None, ...]: one for each stretch between `near`, the `breaks` in turn, and
    `far` (so one number, the skyline, when there are no breaks). The ground is read every
    `step` metres, or every `grow` of the distance where that is more. With `where`, each is
    (slope, distance) instead: how far out that steepest ground is."""
    sa, ca = math.sin(math.radians(bearing)), math.cos(math.radians(bearing))
    cx, cy, cz = eye
    lat, lon = _series(cx, cy, sa, ca)
    edges = [near, *breaks, far]
    best, at = [None] * (len(edges) - 1), [None] * (len(edges) - 1)
    band, limit = 0, edges[1]
    for t0, t1, g in _pieces(lat, lon, near, far):
        h, cols, rows = g.h, g.cols, g.rows
        fj0, fj1, fj2 = (lon[0] - g.west) / g.dlon - 0.5, lon[1] / g.dlon, lon[2] / g.dlon
        fi0, fi1, fi2 = (lat[0] - g.north) / g.dlat - 0.5, lat[1] / g.dlat, lat[2] / g.dlat
        t = t0
        while t < t1:
            fj, fi = fj0 + t * (fj1 + t * fj2), fi0 + t * (fi1 + t * fi2)
            j, i = int(fj), int(fi)
            if 0 <= j < cols - 1 and 0 <= i < rows - 1:
                u, v, k = fj - j, fi - i, i * cols + j
                top = h[k] + (h[k + 1] - h[k]) * u
                low = h[k + cols] + (h[k + cols + 1] - h[k + cols]) * u
                x, y = cx + t * sa, cy + t * ca
                slope = (top + (low - top) * v - BEND * (x * x + y * y) - cz) / t
                while t >= limit and band < len(best) - 1:
                    band += 1
                    limit = edges[band + 1]
                if best[band] is None or slope > best[band]:
                    best[band], at[band] = slope, t
            t += step if grow * t < step else grow * t
    return [None if s is None else (s, d) for s, d in zip(best, at)] if where else best


def first_ground(eye, direction, far=32000.0, step=10.0):
    """Where a ray from `eye` along `direction` (x, y, z; any length) first meets the ground:
    -> (x, y, z), or None if it does not within `far` metres."""
    dx, dy, dz = direction
    run = math.hypot(dx, dy)
    if run <= 0:
        return None
    sa, ca, rise = dx / run, dy / run, dz / run
    cx, cy, cz = eye

    def gap(t):                     # how far the ray is above the ground, t metres out
        x, y = cx + t * sa, cy + t * ca
        h = height(x, y)
        return None if h is None else cz + t * rise - (h - drop(x, y))

    t, before = step, None
    while t <= far:
        g = gap(t)
        if g is None:
            if before is not None:
                return None
        elif g <= 0:
            if before is None:
                return None         # already under the ground at the first look
            a, b = t - (step if before[0] == t - step else t - before[0]), t
            a = before[0]
            for _ in range(30):
                m = (a + b) / 2
                if gap(m) > 0:
                    a = m
                else:
                    b = m
            x, y = cx + b * sa, cy + b * ca
            return x, y, cz + b * rise
        else:
            before = (t, g)
        t += step if t < 400 else max(step, 0.01 * t)
    return None


def sphere_leaves_out(lat, lon, h, eye):
    """What the scene's space leaves out for the point (lat, lon, h) seen from `eye` (x, y, z):
    the angle (degrees) between where it stands here and where an exact reckoning on the
    ellipsoid puts it (heights along the plumb line, no small-angle steps), with the same
    bending of light. -> dict(up=, across=): positive up means the exact point is higher."""
    x, y = flat(lat, lon)
    here = (x, y, h - drop(x, y))
    s, c = math.sin(math.radians(lat)), math.cos(math.radians(lat))
    dl = math.radians(lon - ORIGIN[1])
    n = SEMI_MAJOR / math.sqrt(1 - _E2 * s * s)
    p = (n + h) * c * math.cos(dl) - _N0 * _C0
    q = (n * (1 - _E2) + h) * s - _N0 * (1 - _E2) * _S0
    ex, ey, ez = (n + h) * c * math.sin(dl), -_S0 * p + _C0 * q, _C0 * p + _S0 * q
    exact = (ex, ey, ez + REFRACTION * (ex * ex + ey * ey) / (2 * RADIUS))

    def angles(pt):
        d = [a - b for a, b in zip(pt, eye)]
        return math.degrees(math.atan2(d[0], d[1])), math.degrees(math.atan2(d[2], math.hypot(d[0], d[1])))

    (a0, e0), (a1, e1) = angles(here), angles(exact)
    return dict(up=e1 - e0, across=(a1 - a0) * math.cos(math.radians(e0)))
