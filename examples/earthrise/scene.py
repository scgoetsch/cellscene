"""scene.py -- Earthrise, described once.

Apollo 8, 24 December 1968: the Earth over the Moon's horizon, NASA photograph AS08-14-2383
(reference/). This file holds the description that BOTH builders read -- earthrise.py writes
an SVG from it, blender_build.py a Blender scene -- and nothing in it draws.

Every number here is one of four kinds, and says which:

  DERIVED    from the date and time, by sky.py: where the Sun, Earth and Moon were and how
             each was turned. Nothing in the photograph was used.
  DOCUMENTED from NASA's caption or the mission record.
  FITTED     six numbers, to six measurements of the photograph (measure.py, limb.py, fit.py):
             where the spacecraft was (2), where the camera pointed (3), its field of view (1).
  INVENTED   the lunar terrain and the weather. The real ones are not in any data used here;
             what is drawn is terrain and cloud of the right general kind, and no more.

What the fit did NOT use is the test of it: report.py compares those with the photograph and
the caption. Kilometres, degrees, the ecliptic frame of sky.py. Standard library only.
"""
from __future__ import annotations

import json
import math
import random
import sys
from collections import namedtuple
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent.parent)) if p not in sys.path]

import sky  # noqa: E402
from cellscene.view3d import (Camera, circle_about, cross, dot, in_view, length,  # noqa: E402
                              rotate, sphere_edge, sphere_outline, unit3, vadd, vmul, vsub)

# ---- DOCUMENTED ---------------------------------------------------------------------------------
# When: 16:39:39.8 UT. NASA's Scientific Visualization Studio rebuilt these minutes from the
# flight's own photographs (svs.gsfc.nasa.gov/4129) and has this photograph at frame 4224 of a
# set whose first frame "corresponds to ... 16:37:19.0 Universal Time, and 75:46:19.0 Mission
# Elapsed Time", thirty frames to the second: 140.8 seconds later. The mission's clock ran from
# 12:51:00 G.m.t. on 21 December (Apollo 8 Mission Report, section 2), which gives the same.
# NASA's caption says only "around 10:40 a.m. Houston time", 16:40 UT, and then calls that
# 15:40 GMT. (reference/README.md has the sources.)
WHEN = (1968, 12, 24, 16 + 39 / 60 + 39.8 / 3600)
ALTITUDE = 110.0            # km above the mean lunar sphere: the 60-nautical-mile circular orbit
# Two things a sphere of the Earth's mean radius leaves out of its edge. Neither is drawn:
# sphere_leaves_out() says what each would do to the circle the fit is made to, and they all
# but cancel.
EARTH_FIGURE = (6378.137, 6356.752)     # km: its radius at the equator and at the poles (WGS 84)
HORIZON_HEIGHT = 18.2       # km: the edge a picture shows is the air's. This flight's own sextant
                            # sightings "were used to establish and verify the altitude of the
                            # visible horizon threshold", and the computer's figure "was changed
                            # from 32.8 to 18.2 kilometers" (Mission Report, pages 6-41 and 6-42)
SUNWARD_ARC = 0.25          # measure.py and limb.py fit their circle to the edge where the cosine
                            # of the angle from the sunward side is more than this
# One thing a pinhole leaves out of the whole picture: a lens bends it. No measurement of the lens
# that flew has been found (reference/README.md). NASA's stellar calibrations of two other lenses
# of the design, made for Apollo 15's command-module cameras, are printed, and these are their
# numbers: the lens, its calibrated focal length in mm, and the coefficients K1, K3, K5, K7 of
# the correction K1 r + K3 r^3 + K5 r^5 + K7 r^7 (mm) that, added to a point's distance r from the
# frame's centre, puts it where a pinhole of the calibrated focal length would have. Not drawn:
# fit.pinhole_leaves_out() says what such a lens would change in the fit.
SISTER_LENSES = (
    ("S/N 1016", 249.414, (0.9472912e-2, -0.9123677e-5, 0.8352030e-9, 0.4794406e-23)),
    ("S/N 1017", 249.650, (0.9193490e-2, -0.8474799e-5, 0.5546985e-9, -0.7674422e-24)),
)
NO_BEND = (0.0, 0.0, 0.0, 0.0)

# ---- FITTED (fit.py prints these from reference/measured.json and reference/limb.json) ----------
LONGITUDE = 113.922          # degrees east on the Moon, of the point under the spacecraft
LATITUDE = -11.124           # degrees north
AZIMUTH = 268.7293            # the camera's axis: degrees east of lunar north ...
ELEVATION = -16.2274         # ... and above the spacecraft's own horizontal
ROLL = -5.9995               # the camera turned clockwise about its axis, as the photographer sees it
FOCAL = 4.51232             # focal length / frame width

FRAME = 1500.0              # page pixels across the square frame


def local_frame(heavens, lon, lat):
    """-> (east, north, up) at a point on the Moon, unit vectors in the ecliptic frame."""
    up = unit3(sky.on_body(heavens.moon_axes, lon, lat))
    pole = heavens.moon_axes[2]
    north = unit3(vsub(pole, vmul(up, dot(pole, up))))
    return cross(north, up), north, up


def make_camera(heavens, lon, lat, azimuth, elevation, roll, focal, altitude=ALTITUDE,
                box=(0.0, 0.0, FRAME, FRAME)):
    east, north, up = local_frame(heavens, lon, lat)
    position = vadd(heavens.moon, vmul(up, sky.MOON_RADIUS + altitude))
    level = vadd(vmul(east, sky.sind(azimuth)), vmul(north, sky.cosd(azimuth)))
    forward = vadd(vmul(level, sky.cosd(elevation)), vmul(up, sky.sind(elevation)))
    upright = unit3(vsub(up, vmul(forward, dot(up, forward))))
    top = rotate(upright, forward, roll)
    return Camera(position, cross(forward, top), top, forward, focal, box)


def circle_through(pts):
    """Least-squares circle -> (cx, cy, r)."""
    n = len(pts)
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    suu = suv = svv = suuu = svvv = suvv = svuu = 0.0
    for x, y in pts:
        u, v = x - mx, y - my
        suu += u * u; suv += u * v; svv += v * v
        suuu += u * u * u; svvv += v * v * v; suvv += u * v * v; svuu += v * u * u
    det = suu * svv - suv * suv
    a, b = (suuu + suvv) / 2, (svvv + svuu) / 2
    uc, vc = (a * svv - b * suv) / det, (b * suu - a * suv) / det
    return mx + uc, my + vc, math.sqrt(uc * uc + vc * vc + (suu + svv) / n)


def moon_limb(camera, heavens, n=4000):
    """The smooth Moon's edge where it crosses the frame -> page points, left to right."""
    x0, y0, x1, y1 = camera.box
    pts = [p for p in sphere_outline(camera, heavens.moon, sky.MOON_RADIUS, n)
           if p and x0 - 40 <= p[0] <= x1 + 40 and y0 - (y1 - y0) <= p[1] <= y1 + (y1 - y0)]
    return sorted(pts)


def line_through(pts, x_at):
    """Least-squares line through page points -> (y at x_at, slope)."""
    n = len(pts)
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    slope = (sum((p[0] - mx) * (p[1] - my) for p in pts) / sum((p[0] - mx) ** 2 for p in pts))
    return my + slope * (x_at - mx), slope


def sunward_circle(camera, heavens, pts):
    """The circle measure.py and limb.py would fit to these points of the Earth's edge: to the
    arc of them on the sunward side -> (cx, cy, r)."""
    sun, sight = heavens.toward_sun(), unit3(camera.position)
    a = camera.project((0.0, 0.0, 0.0))
    b = camera.project(vmul(unit3(vsub(sun, vmul(sight, dot(sun, sight)))), sky.EARTH_RADIUS))
    sunward = math.atan2(b[1] - a[1], b[0] - a[0])
    cx, cy, r = circle_through(pts)
    for _ in range(4):
        cx, cy, r = circle_through([q for q in pts if math.cos(
            math.atan2(q[1] - cy, q[0] - cx) - sunward) > SUNWARD_ARC])
    return cx, cy, r


def expected(camera, heavens, sunward=False):
    """What measure.py should find in a picture taken by this camera: the same six numbers, as
    fractions of the frame's width, worked out from the geometry alone. A pinhole draws a
    sphere's edge so nearly a circle that the circle is fitted to all of it (fitted to the
    sunward arc, as the measuring fits it, the focal length comes out 0.01 % shorter);
    `sunward` fits it to that arc, which matters once a lens has bent the edge."""
    x0, y0, x1, y1 = camera.box
    w = x1 - x0
    if sunward:
        cx, cy, r = sunward_circle(camera, heavens,
                                   sphere_outline(camera, (0.0, 0.0, 0.0), sky.EARTH_RADIUS, 720))
    else:
        cx, cy, r = circle_through(sphere_outline(camera, (0.0, 0.0, 0.0), sky.EARTH_RADIUS, 180))
    # the smooth Moon's edge, read at the columns measure.py reads the photograph's horizon at
    # (read at its own sample points instead, the line would jump as points entered the frame)
    limb = moon_limb(camera, heavens)
    columns, at = [], 0
    for k in range(10, 1490, 6):
        x = x0 + (k + 0.5) * w / 1500
        while limb[at + 1][0] < x:
            at += 1
        (xa, ya), (xb, yb) = limb[at], limb[at + 1]
        columns.append((x, ya + (yb - ya) * (x - xa) / (xb - xa)))
    hy, slope = line_through(columns, (x0 + x1) / 2)
    # the bow, as measure.py reads it: how far the middle third of the horizon stands above the
    # line through all of it, against the outer thirds
    off = [y - (hy + slope * (x - (x0 + x1) / 2)) for x, y in columns]
    third = len(off) // 3
    bow = (sum(off[:third] + off[-third:]) / (2 * third)
           - sum(off[third:-third]) / (len(off) - 2 * third))
    # which way the Sun lies on the picture: from the Earth's centre toward the part of the
    # Sun's direction that is square to the line of sight
    sun = heavens.toward_sun()
    sight = unit3(camera.position)
    across = unit3(vsub(sun, vmul(sight, dot(sun, sight))))
    a = camera.project((0.0, 0.0, 0.0))
    b = camera.project(vmul(across, sky.EARTH_RADIUS))
    toward = math.atan2(b[1] - a[1], b[0] - a[0])
    # how far across the disc the terminator sits, as measure.py reads it: 0 a half Earth,
    # 1 a full one
    ratios = []
    for normal in circle_about(sun, 0.0, 720):
        if in_view(camera, (0.0, 0.0, 0.0), sky.EARTH_RADIUS, normal):
            q = camera.project(vmul(normal, sky.EARTH_RADIUS))
            u = -((q[0] - cx) * math.cos(toward) + (q[1] - cy) * math.sin(toward))
            v = -(q[0] - cx) * math.sin(toward) + (q[1] - cy) * math.cos(toward)
            if u > 0.08 * r and abs(v) < 0.75 * r:
                ratios.append(u / math.sqrt(r * r - v * v))
    ratio = sorted(ratios)[len(ratios) // 2]
    return dict(earth_centre=[(cx - x0) / w, (cy - y0) / w], earth_radius=r / w,
                horizon_at_centre=[0.5, (hy - y0) / w],
                horizon_tilt_deg=math.degrees(math.atan(slope)), horizon_bow=bow / w,
                sun_direction_deg=math.degrees(math.atan2(-(b[1] - a[1]), b[0] - a[0])),
                terminator_ratio=ratio, lit_fraction=(1 + ratio) / 2)


def sphere_leaves_out(camera, heavens, n=3600):
    """What drawing the Earth as a sphere of its mean radius leaves out of its edge, each as a
    share of the radius of the circle that measure.py and limb.py fit to that edge.

    flattening   The Earth is wider at the equator: seen from here its edge is an ellipse, and
                 the circle is fitted to the sunward arc of it, not to the whole.
    air          The edge a picture shows is the air's, HORIZON_HEIGHT above the ground.
    """
    axes = heavens.earth_axes

    def edge(equator, pole):
        # scale the Earth to a unit sphere, find that sphere's edge from the scaled camera
        # (a circle), and scale the circle back
        seen = (dot(camera.position, axes[0]) / equator, dot(camera.position, axes[1]) / equator,
                dot(camera.position, axes[2]) / pole)
        out = []
        for u in circle_about(unit3(seen), 1 / length(seen), n):
            q = camera.project(vadd(vadd(vmul(axes[0], u[0] * equator), vmul(axes[1], u[1] * equator)),
                                    vmul(axes[2], u[2] * pole)))
            out.append((q[0], q[1]))
        return out

    def fitted(pts):
        return sunward_circle(camera, heavens, pts)[2]

    sphere = fitted(edge(sky.EARTH_RADIUS, sky.EARTH_RADIUS))
    flattening = fitted(edge(*EARTH_FIGURE)) / sphere - 1
    air = fitted(edge(sky.EARTH_RADIUS + HORIZON_HEIGHT, sky.EARTH_RADIUS + HORIZON_HEIGHT)) / sphere - 1
    both = fitted(edge(EARTH_FIGURE[0] + HORIZON_HEIGHT, EARTH_FIGURE[1] + HORIZON_HEIGHT)) / sphere - 1
    return dict(flattening=flattening, air=air, together=both)


def bend(k, r):
    """The share by which a lens with these coefficients (SISTER_LENSES) corrects a point r mm
    from the frame's centre, over and above its first term: K3 r^2 + K5 r^4 + K7 r^6, as a
    share of what the centre of the frame gets."""
    return sum(c * r ** (2 * i) for i, c in enumerate(k[1:], 1)) / (1 + k[0])


def centre_focal(calibrated, k):
    """The focal length such a lens has at the centre of the frame, mm. A calibrated focal
    length is balanced against the lens's distortion across the whole frame, so that the
    corrections are as small as they can be made everywhere at once; the first term of the
    correction, K1 r, is what that balancing put in."""
    return calibrated / (1 + k[0])


def pincushion(k, r):
    """How much farther from the frame's centre, as a share, such a lens puts a point r mm out
    than a pinhole of its centre focal length would. Positive: the picture is stretched toward
    its corners."""
    return 1 / (1 + bend(k, r)) - 1


class Bent(Camera):
    """A camera whose lens bends the picture as a calibrated lens does. Its focal length is the
    lens's at the centre of the frame, `width` is the frame's width on the film in mm, and
    `axis` is where the lens's axis meets the film: mm across and down from the frame's centre,
    which is where it is taken to be. Only where a point lands is bent (project,
    project_direction): enough for expected(), and nothing is drawn with it."""

    def __init__(self, camera, k, width, axis=(0.0, 0.0)):
        Camera.__init__(self, camera.position, camera.right, camera.up, camera.forward,
                        camera.focal, camera.box)
        self.k, self.mm = tuple(k), width / (camera.box[2] - camera.box[0])
        self.ax, self.ay = self.cx + axis[0] / self.mm, self.cy + axis[1] / self.mm

    def project_direction(self, d):
        p = Camera.project_direction(self, d)
        if p is None:
            return None
        pinhole = out = math.hypot(p[0] - self.ax, p[1] - self.ay) * self.mm
        for _ in range(8):                  # the lens puts it where out * (1 + bend) = pinhole
            out = pinhole / (1 + bend(self.k, out))
        s = out / pinhole if pinhole else 1.0
        return (self.ax + (p[0] - self.ax) * s, self.ay + (p[1] - self.ay) * s, p[2])


def phase_angle(camera, heavens):
    """Degrees at the Earth's centre between the Sun and the camera: 0 is a full Earth."""
    return math.degrees(math.acos(dot(heavens.toward_sun(), unit3(camera.position))))


HEAVENS = sky.Sky(sky.julian_day(*WHEN))


def camera(box=(0.0, 0.0, FRAME, FRAME)):
    return make_camera(HEAVENS, LONGITUDE, LATITUDE, AZIMUTH, ELEVATION, ROLL, FOCAL, box=box)


# ==================================================================================================
# the Earth
# ==================================================================================================
EARTH = (0.0, 0.0, 0.0)

# How bright a sunlit surface comes out, shared by both builders. The film was exposed for the
# Moon, so cloud is full white wherever the Sun stands higher than EXPOSURE_CLIP (the cosine of
# its distance from overhead), and fades toward the terminator below that.
EXPOSURE_CLIP = 0.6
TONE_GAMMA = 1 / 2.2
SHADE_LEVELS = (0.56, 0.52, 0.48, 0.44, 0.40, 0.36, 0.32, 0.28, 0.245, 0.21, 0.18, 0.15, 0.125,
                0.10, 0.08, 0.06, 0.045, 0.03, 0.018, 0.008)

COLOURS = dict(sky="#000000", ocean="#1d4f9e", ocean_deep="#17428a", haze="#6f9bd8",
               land="#8d7c55", ice="#f1f3f5", cloud="#ffffff",
               ground="#96928b", ground_far="#a8a49d", ground_dark="#5d5a55",
               ground_light="#dedbd4", wall_lit="#e4e1da", wall_dim="#6b6862")


def tone(cosine):
    """How bright a white surface is drawn when the Sun's cosine from overhead is this: 0..1."""
    return 0.0 if cosine <= 0 else min(1.0, (cosine / EXPOSURE_CLIP) ** TONE_GAMMA)


def puff_profile(t):
    """A soft blob: how opaque it is at fraction t of its radius."""
    return (1 - t * t) ** 2 if t < 1 else 0.0


def cloud_profile(t):
    """A cloud: solid out to 0.4 of its radius, then a soft edge."""
    return 1.0 if t <= 0.4 else puff_profile((t - 0.4) / 0.6)


def earth_normal(lon, lat):
    """Unit vector from the Earth's centre through a place on it."""
    return sky.on_body(HEAVENS.earth_axes, lon, lat)


@lru_cache(maxsize=None)
def land():
    """Coastlines: Natural Earth (public domain; see land.json) -> [(rings, is_ice)], a ring
    being [(east longitude, latitude)]. Ice is told by latitude alone: Antarctica, and
    everything whose middle lies north of 66 degrees."""
    data = json.loads((HERE / "land.json").read_text(encoding="utf-8"))
    out = []
    for rings in data["polygons"]:
        middle = sum(q[1] for q in rings[0]) / len(rings[0])
        out.append(([[(q[0], q[1]) for q in ring] for ring in rings], middle < -60 or middle > 66))
    return out


WEATHER_SEED = 24


@lru_cache(maxsize=None)
def clouds():
    """The weather: INVENTED. -> [(east longitude, latitude, radius in degrees, opacity)], to
    be laid down in this order. Cloud of the kinds the Earth has, where it has them -- commas
    about the lows of both storm tracks with a front trailing from each, a broken band along
    the tropical convergence, overcast round Antarctica, decks off the west coasts, fair-
    weather scatter -- but not the weather of 24 December 1968."""
    rng = random.Random(WEATHER_SEED)
    out = []

    def puff(lon, lat, radius, opacity):
        out.append(((lon + 180.0) % 360.0 - 180.0, max(-88.0, min(88.0, lat)), radius, opacity))

    for hemi in (1, -1):
        for k in range(7):
            lon0, lat0 = k * 360 / 7 + rng.uniform(-18, 18), hemi * rng.uniform(40, 58)
            size, turns = rng.uniform(10, 17), rng.uniform(0.9, 1.4)
            n = int(80 * size / 12)
            for arm in (0.0, math.pi):               # the comma: two arms winding out of the low
                for i in range(n if arm == 0 else n // 2):
                    t = i / (n - 1)
                    angle, reach = arm + t * turns * 2 * math.pi, size * (0.08 + 0.92 * t)
                    puff(lon0 + reach * math.cos(angle) / sky.cosd(lat0),
                         lat0 + hemi * reach * math.sin(angle),
                         size * (0.30 - 0.17 * t) * rng.uniform(0.75, 1.25), rng.uniform(0.6, 0.95))
            for i in range(70):                      # the front, trailing toward the tropics
                t = i / 69
                puff(lon0 + 5 + 34 * t + rng.uniform(-1.0, 1.0), lat0 - hemi * (7 + 30 * t),
                     size * 0.19 * (1 - 0.45 * t) * rng.uniform(0.8, 1.3), rng.uniform(0.5, 0.85))
    for _ in range(46):                              # streamers between the storms
        hemi = rng.choice((1, -1))
        lon0, lat0 = rng.uniform(-180, 180), hemi * rng.uniform(12, 48)
        run, climb, bend = rng.uniform(25, 60), rng.uniform(4, 22), rng.uniform(-8, 8)
        width = rng.uniform(2.0, 4.0)
        for i in range(64):
            t = i / 63
            puff(lon0 + run * t, lat0 + hemi * (climb * t + bend * math.sin(math.pi * t)),
                 width * rng.uniform(0.7, 1.3), rng.uniform(0.45, 0.85))
    for lon in range(-180, 180, 3):                  # the tropical convergence
        if rng.random() < 0.8:
            for _ in range(rng.randint(2, 4)):
                puff(lon + rng.uniform(-3, 3), 4 + rng.uniform(-5, 5), rng.uniform(1.8, 4.6),
                     rng.uniform(0.5, 0.9))
    for _ in range(300):                             # overcast round Antarctica
        puff(rng.uniform(-180, 180), -rng.uniform(50, 70), rng.uniform(4, 9), rng.uniform(0.55, 0.9))
    for _ in range(110):
        puff(rng.uniform(-180, 180), rng.uniform(56, 80), rng.uniform(3.5, 8), rng.uniform(0.45, 0.85))
    for lon0, lat0 in ((6, -17), (-82, -18), (-124, 28), (-22, 22), (105, -25)):   # coastal decks
        for _ in range(40):
            puff(lon0 + rng.gauss(0, 8), lat0 + rng.gauss(0, 7), rng.uniform(2, 4.5),
                 rng.uniform(0.4, 0.75))
    for _ in range(700):                             # fair-weather scatter
        puff(rng.uniform(-180, 180), math.degrees(math.asin(rng.uniform(-0.9, 0.9))),
             rng.uniform(0.8, 2.4), rng.uniform(0.3, 0.65))
    return tuple(out)


# ==================================================================================================
# the ground: INVENTED
# ==================================================================================================
# Laid out on a flat map centred under the spacecraft: kilometres east and north along the
# surface. (The map stretches east-west distances by 2 % at its far edge; for invented ground
# that does not matter.) Heights are kilometres above the mean lunar sphere.
GROUND_SEED = 8
GROUND_SPAN = (8.5, 21.4, 9.5)      # degrees of arc: nearest, farthest, half-width about AZIMUTH
CRATER_DENSITY = 0.04               # craters wider than D km, per square km: this / D^2
CRATER_SIZES = (2.0, 30.0)          # km across
MOTTLES = 150
# Lowers the whole ground so that its skyline, on average across the frame, sits where the
# smooth Moon's edge does: the camera was fitted to the smooth edge (fit.py --datum).
DATUM = -0.19

EAST, NORTH, UP = local_frame(HEAVENS, LONGITUDE, LATITUDE)
HORIZON_ARC = math.degrees(math.acos(sky.MOON_RADIUS / (sky.MOON_RADIUS + ALTITUDE)))
Crater = namedtuple("Crater", "x y radius depth rim fresh")


def map_point(bearing, arc):
    """Degrees east of north, and degrees of arc from under the spacecraft -> map km."""
    far = sky.MOON_RADIUS * math.radians(arc)
    return far * sky.sind(bearing), far * sky.cosd(bearing)


def ground_normal(gx, gy):
    far = math.hypot(gx, gy)
    if far == 0:
        return UP
    arc = far / sky.MOON_RADIUS
    level = vadd(vmul(EAST, gx / far), vmul(NORTH, gy / far))
    return vadd(vmul(UP, math.cos(arc)), vmul(level, math.sin(arc)))


def ground_point(gx, gy, height=0.0):
    """A map position and a height -> where that is, in the ecliptic frame."""
    return vadd(HEAVENS.moon, vmul(ground_normal(gx, gy), sky.MOON_RADIUS + height))


def ground_axes(gx, gy):
    """-> (toward the Sun along the ground, 90 degrees left of that, the Sun's cosine from
    overhead) at a map position: unit vectors lying in the ground."""
    n = ground_normal(gx, gy)
    sun = HEAVENS.toward_sun(ground_point(gx, gy))
    high = dot(sun, n)
    along = unit3(vsub(sun, vmul(n, high)))
    return along, cross(n, along), high


class Terrain:
    def __init__(self):
        rng = random.Random(GROUND_SEED)
        near, far, half = GROUND_SPAN
        lo, hi = CRATER_SIZES
        area = (sky.MOON_RADIUS ** 2 * math.radians(2 * half) * (sky.cosd(near) - sky.cosd(far)))

        def anywhere():
            arc = math.degrees(math.acos(sky.cosd(near) - rng.random() * (sky.cosd(near) - sky.cosd(far))))
            return map_point(AZIMUTH + rng.uniform(-half, half), arc)

        self.craters = []
        for _ in range(round(CRATER_DENSITY * area * (lo ** -2 - hi ** -2))):
            width = (lo ** -2 - rng.random() * (lo ** -2 - hi ** -2)) ** -0.5
            fresh = rng.random() ** 3                        # most are worn down, a few are new
            worn = 0.35 + 0.65 * fresh
            depth = (0.2 * width if width < 15 else 1.04 * width ** 0.3) * worn
            rim = (0.036 * width if width < 15 else 0.236 * width ** 0.4) * worn
            self.craters.append(Crater(*anywhere(), width / 2, depth, rim, fresh))
        self.craters.sort(key=lambda c: -c.radius)           # the big old ones lie underneath
        self.swells = [(rng.uniform(0.15, 0.42), 2 * math.pi / rng.uniform(25, 140),
                        rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi)) for _ in range(7)]
        # patches of lighter and darker ground, and a bright apron about each new crater:
        # (x, y, radius km, tone), tone -1 dark .. +1 light
        self.tones = []
        for _ in range(MOTTLES):
            self.tones.append((*anywhere(), rng.uniform(4, 18),
                               rng.choice((-1, 1)) * rng.uniform(0.10, 0.28)))
        self.tones += [(c.x, c.y, 2.2 * c.radius, 0.75 * c.fresh) for c in self.craters if c.fresh > 0.45]
        self.cell = 20.0
        self.grid = {}
        for c in self.craters:
            reach = 3 * c.radius
            for i in range(int((c.x - reach) // self.cell), int((c.x + reach) // self.cell) + 1):
                for j in range(int((c.y - reach) // self.cell), int((c.y + reach) // self.cell) + 1):
                    self.grid.setdefault((i, j), []).append(c)

    def relief(self, gx, gy):
        """Height of the ground at a map position, km."""
        h = DATUM
        for amp, k, heading, phase in self.swells:
            h += amp * math.cos(k * (gx * math.cos(heading) + gy * math.sin(heading)) + phase)
        for c in self.grid.get((int(gx // self.cell), int(gy // self.cell)), ()):
            t = math.hypot(gx - c.x, gy - c.y) / c.radius
            if t < 1:
                h += -c.depth + (c.depth + c.rim) * t * t          # the bowl, up to the rim
            elif t < 3:
                h += c.rim * t ** -3 * (1 - ((t - 1) / 2) ** 2)    # the apron, dying away
        return h

    def albedo(self, gx, gy):
        """How light the ground is at a map position, as a signed mix: -1 all the way to the
        dark ground colour, +1 all the way to the light one, 0 the plain ground."""
        mix = 0.0
        for x, y, radius, value in self.tones:
            t = math.hypot(gx - x, gy - y) / radius
            if t < 1:
                mix += value * puff_profile(t)
        return max(-1.0, min(1.0, mix))


@lru_cache(maxsize=None)
def terrain():
    return Terrain()


@lru_cache(maxsize=None)
def skyline(box=(0.0, 0.0, FRAME, FRAME), bearings=900, arcs=96):
    """The ground's edge against the sky -> page points, left to right. Along each bearing
    from the spacecraft, the point of ground that stands highest above its horizontal."""
    cam, land_ = camera(box), terrain()
    near, far, half = GROUND_SPAN
    out = []
    for i in range(bearings + 1):
        bearing = AZIMUTH - half + 2 * half * i / bearings
        best = None
        for j in range(arcs + 1):
            gx, gy = map_point(bearing, HORIZON_ARC - 3.2 + (far - HORIZON_ARC + 3.2) * j / arcs)
            p = ground_point(gx, gy, land_.relief(gx, gy))
            d = vsub(p, cam.position)
            lift = dot(d, UP) / length(d)
            if best is None or lift > best[0]:
                best = (lift, p)
        q = cam.project(best[1])
        out.append((q[0], q[1]))
    return tuple(sorted(out))


def skyline_at(x, box=(0.0, 0.0, FRAME, FRAME)):
    """The skyline's page y at page x."""
    line = skyline(box)
    lo, hi = 0, len(line) - 1
    if x <= line[0][0]:
        return line[0][1]
    if x >= line[-1][0]:
        return line[-1][1]
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if line[mid][0] <= x else (lo, mid)
    (xa, ya), (xb, yb) = line[lo], line[hi]
    return ya + (yb - ya) * (x - xa) / (xb - xa) if xb > xa else min(ya, yb)


# ==================================================================================================
# what the description implies, for report.py to hold against the record
# ==================================================================================================
AMERICAS = (("Brasilia", -47.9, -15.8), ("Buenos Aires", -58.4, -34.6), ("New York", -74.0, 40.7),
            ("Mexico City", -99.1, 19.4))
AFRICA = (("Dakar", -17.5, 14.7), ("Kinshasa", 15.3, -4.3), ("Nairobi", 36.8, -1.3),
          ("Cairo", 31.2, 30.0))


def on_land(lon, lat):
    """Is this place on land, by the coastlines in land.json?"""
    inside = False
    for rings, _ in land():
        for ring in rings:
            for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
                if (y0 > lat) != (y1 > lat) and lon < x0 + (lat - y0) * (x1 - x0) / (y1 - y0):
                    inside = not inside
    return inside


def implied():
    """Numbers and facts that follow from the description and that the fit did not use."""
    cam, sun = camera(), HEAVENS.toward_sun()
    east, north, up = local_frame(HEAVENS, LONGITUDE, LATITUDE)
    to_earth = unit3(vmul(cam.position, -1.0))
    limb_from_nadir = math.degrees(math.asin(sky.MOON_RADIUS / (sky.MOON_RADIUS + ALTITUDE)))
    earth_from_nadir = math.degrees(math.acos(-dot(to_earth, up)))
    straight = math.sqrt(2 * sky.MOON_RADIUS * ALTITUDE + ALTITUDE ** 2)
    # where the terminator meets the Earth's edge, on the page
    edge = sphere_edge(cam, EARTH, sky.EARTH_RADIUS, 3600)
    ends = []
    for a, b in zip(edge, edge[1:] + edge[:1]):
        if (dot(a, sun) > 0) != (dot(b, sun) > 0):
            q = cam.project(vmul(a, sky.EARTH_RADIUS))
            ends.append((q[0], q[1]))
    ends.sort()
    south = vmul(HEAVENS.earth_axes[2], -1.0)
    pole = cam.project(vmul(south, sky.EARTH_RADIUS))
    radius_px = expected(cam, HEAVENS)["earth_radius"] * (cam.box[2] - cam.box[0])
    # the evening terminator, latitude by latitude: is it over Africa?
    night_line = []
    for normal in circle_about(sun, 0.0, 1440):
        lon, lat = sky.seen_from_body(HEAVENS.earth_axes, normal)
        if in_view(cam, EARTH, sky.EARTH_RADIUS, normal) and -30 <= lat <= 30:
            night_line.append((lon, lat))
    return dict(
        phase_angle=phase_angle(cam, HEAVENS), earth_distance=length(cam.position),
        earth_above_horizon=earth_from_nadir - limb_from_nadir,
        earth_angular_radius=math.degrees(math.asin(sky.EARTH_RADIUS / length(cam.position))),
        horizon_distance=straight, horizon_along_ground=sky.MOON_RADIUS * math.radians(HORIZON_ARC),
        width_at_horizon=straight / FOCAL, field_of_view=2 * math.degrees(math.atan(0.5 / FOCAL)),
        sphere_leaves_out=sphere_leaves_out(cam, HEAVENS),
        under_camera=HEAVENS and sky.seen_from_body(HEAVENS.earth_axes, cam.position),
        sun_on_moon=HEAVENS.sun_on_moon, sun_height_under_camera=math.degrees(math.asin(
            dot(HEAVENS.toward_sun(cam.position), up))),
        south_pole_in_view=in_view(cam, EARTH, sky.EARTH_RADIUS, south),
        south_pole_from_left_end=math.dist((pole[0], pole[1]), ends[0]) / radius_px,
        south_pole_from_right_end=math.dist((pole[0], pole[1]), ends[-1]) / radius_px,
        terminator_30S_to_30N=(min(q[0] for q in night_line), max(q[0] for q in night_line)),
        terminator_on_land=sum(on_land(*q) for q in night_line) / len(night_line),
        places={name: (in_view(cam, EARTH, sky.EARTH_RADIUS, earth_normal(lon, lat)),
                       dot(earth_normal(lon, lat), sun) > 0) for name, lon, lat in AMERICAS + AFRICA})
