"""scene.py -- Saturn and its rings as Cassini saw them on 6 October 2004: the description.

One description, two builders: saturn.py draws it flat with cellscene, blender_build.py builds
it at true sizes and lets a ray tracer light it. This file draws nothing.

The photograph is NASA Photojournal PIA06193 (reference/README.md): a mosaic of 126 frames
taken over two hours from about 6.3 million km. Four kinds of number are in here, and each is
marked with which it is:

  DERIVED     worked out from the date: how far south of the ring plane the Sun stood
              (orbit.py: Saturn's orbit and Saturn's pole).
  DOCUMENTED  taken from the record: the day, the distance, Saturn's two radii, the radii of
              the ring edges.
  FITTED      chosen so that six things measured in the picture come out right (fit.py): where
              the camera stood round Saturn, which way up it held the picture, how long its
              lens was, and where it pointed. Also the colours, read off the picture
              (tones.py -> reference/tones.json).
  INVENTED    where the bands on the globe change colour, how the rings are split inside
              their documented edges, each zone's optical depth inside its ring's documented
              range, and how a surface's brightness falls as the Sun gets lower over it.

Everything is in Saturn's own frame, in km from its centre: z is the north pole, the ring
plane is z = 0, and x lies in the ring plane under the Sun.

Standard library only.
"""
from __future__ import annotations

import importlib.util
import json
import math
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE.parent.parent) not in sys.path:
    sys.path.insert(0, str(HERE.parent.parent))


def own(name):
    """A module of this scene, loaded from its own file under a name no other scene uses. Every
    scene here has a scene.py, a fit.py and a measure.py, and one Python holds only one module
    called `scene`: loaded by their bare names, the second scene would be handed the first's."""
    key = "cellscene_saturn_" + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, HERE / (name + ".py"))
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        try:
            spec.loader.exec_module(module)
        except BaseException:
            del sys.modules[key]
            raise
    return sys.modules[key]


orbit = own("orbit")
from cellscene.view3d import Camera, cross, dot, unit3, vadd, vmul, vsub  # noqa: E402

# ---- DOCUMENTED ------------------------------------------------------------------------------
WHEN = (2004, 10, 6, 12.0)      # the caption's day. Which two hours of it is not said: noon UT
RANGE = 6.3e6                   # km: "approximately 6.3 million kilometers (3.9 million miles)"
EQUATOR, POLAR = 60268.0, 54364.0       # km, Saturn's radii where the pressure is one bar
# Ring edges, km from Saturn's centre (NASA's Saturnian Rings Fact Sheet)
C_RING = (74658.0, 91975.0)
B_RING = (91975.0, 117507.0)
A_RING = (122340.0, 136780.0)   # the Cassini division lies between B and A
ENCKE_GAP = 133410.0            # its inner edge; the sheet gives no width
F_RING = 139826.0

# ---- DERIVED ---------------------------------------------------------------------------------
SUN_LATITUDE = orbit.sun_latitude(orbit.julian_day(*WHEN))      # degrees; -23.77: the south is lit
SUN = (math.cos(math.radians(SUN_LATITUDE)), 0.0, math.sin(math.radians(SUN_LATITUDE)))

# ---- FITTED (fit.py) -------------------------------------------------------------------------
LATITUDE = -14.9231        # degrees: the camera's latitude over the ring plane, seen from Saturn
LONGITUDE = -77.2438       # degrees round from the Sun's meridian, the way Saturn turns
ROLL = 0.1379              # degrees: how far the picture is turned from "north up"
FOCAL = 18.6977            # the lens, in frame widths
AIM_RIGHT = 0.0180         # degrees: how far right of Saturn's centre the camera points
AIM_UP = -0.0071            # and how far above it

FRAME = (2222.0, 1136.0)        # page px: a quarter of NASA's 8888 x 4544

# ---- INVENTED --------------------------------------------------------------------------------
# The rings, inner to outer: (name, inner edge, outer edge, optical depth). The edges of C, B
# and A are documented; the splits inside them and the widths given to the Encke gap (left
# empty) and to the F ring are invented. The optical depth says how much of a ray going
# straight through the ring is lost: it keeps exp(-depth). The fact sheet gives it as a range
# for each ring (C 0.05-0.35, B 0.4-2.5, Cassini division 0-0.1, A 0.4-1.0, F 0.1); the value
# for each zone is picked inside its ring's range.
ENCKE_WIDTH = 325.0
RINGS = (
    ("C_inner", C_RING[0], 84000.0, 0.08),
    ("C_outer", 84000.0, C_RING[1], 0.15),
    ("B_inner", B_RING[0], 99000.0, 0.8),
    ("B_middle", 99000.0, 110000.0, 1.8),
    ("B_outer", 110000.0, B_RING[1], 2.2),
    ("Cassini_division", B_RING[1], A_RING[0], 0.08),
    ("A_inner", A_RING[0], 127500.0, 0.6),
    ("A_middle", 127500.0, ENCKE_GAP, 0.5),
    ("A_outer", ENCKE_GAP + ENCKE_WIDTH, A_RING[1], 0.5),
    ("F_ring", F_RING - 150.0, F_RING + 150.0, 0.1),
)
NARROW = 1000.0         # km: a zone narrower than this (the F ring) is drawn flat against the
                        # sky only: not where it crosses the globe, and without its shadow


def taken(depth, slant):
    """The share of a ray's light that a ring of this optical depth takes, when the ray meets
    the ring plane at `slant` degrees: a ray that skims the plane goes through more ring."""
    return 1 - math.exp(-depth / abs(math.sin(math.radians(slant))))


# DERIVED from those: (name, inner edge, outer edge, how much of what is behind it the zone
# hides from the camera, how much of the Sun's light it takes from what lies in its shadow)
ZONES = tuple((name, inner, outer, taken(depth, LATITUDE), taken(depth, SUN_LATITUDE))
              for name, inner, outer, depth in RINGS)
# Where the bands on the globe change colour: latitudes, degrees, south pole to north pole.
BAND_EDGES = (-90, -78, -68, -59, -51, -44, -37, -30, -24, -18, -12, -6, 0, 6, 13, 21, 30, 40,
              52, 66, 90)
# How bright a lit surface is drawn, shared by both builders: a matt surface, its brightness as
# the cosine of the Sun's distance from overhead, shown through the usual curve of a screen.
TONE_GAMMA = 1 / 2.2
# The flat drawing steps the falling light: a new, darker step each time the tone has fallen by
# one part in STEPS. These are the cosines at which the steps come.
STEPS = 36
SHADE_LEVELS = tuple((1 - k / STEPS) ** (1 / TONE_GAMMA) for k in range(1, STEPS))
SAMPLE = 0.94           # where on the A ring the shadow is read: this share of its outer edge


def tone(cosine):
    """How bright a white surface is drawn when the Sun's cosine from overhead is this: 0..1."""
    return 0.0 if cosine <= 0 else min(1.0, cosine) ** TONE_GAMMA


def dims(share):
    """A thing that takes this share of the light dims what is drawn by this much: the share of
    the picture's value that goes."""
    return 1 - (1 - share) ** TONE_GAMMA


# ---- the colours, read off the photograph by tones.py ----------------------------------------
@lru_cache(maxsize=None)
def tones():
    """reference/tones.json: {"bands": [hex per band], "zones": {name: hex}, ...}."""
    return json.loads((HERE / "reference" / "tones.json").read_text(encoding="utf-8"))


def light(value):
    """A picture's value (0..1) -> the light it stands for (0..1): the sRGB curve."""
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def shown(amount):
    """Light (0..1) -> the picture's value that shows it: the sRGB curve, the other way."""
    amount = min(1.0, max(0.0, amount))
    return amount * 12.92 if amount <= 0.0031308 else 1.055 * amount ** (1 / 2.4) - 0.055


def over(colour, hides):
    """A ring zone where it lies in front of the globe, for a flat drawing: (colour, opacity).

    The zone sends its own light, the colour it has against the black sky, and lets through
    1 - hides of the light behind it. A flat drawing has one colour and one opacity for that,
    and mixes the picture's values, not light. These two are chosen so that the drawing comes
    out as the mixed light would against black and against white; between the two it is a
    little too bright."""
    rgb = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    white = [shown(light(c) + (1 - hides)) for c in rgb]
    opacity = min(1.0, max(0.02, 1 - sum(w - c for w, c in zip(white, rgb)) / 3))
    return "#" + "".join(f"{round(255 * min(1.0, c / opacity)):02x}" for c in rgb), opacity


def colours():
    """Every colour the scene uses, by name, for cellscene's style."""
    t = tones()
    out = dict(sky="#000000")
    out.update({f"band_{i:02d}": c for i, c in enumerate(t["bands"])})
    for name, _, _, hides, _ in ZONES:
        out["ring_" + name.lower()] = t["zones"][name]
        out["ring_" + name.lower() + "_over"] = over(t["zones"][name], hides)[0]
    return out


# ---- Saturn's shape --------------------------------------------------------------------------
# Stretched along its pole by SQUASH, Saturn is a sphere of its equatorial radius. Straight
# lines stay straight under that stretch and the ring plane does not move, so what a ray hits,
# and what touches what, can be asked of the sphere.
SQUASH = EQUATOR / POLAR


def _stretch(v):
    return (v[0], v[1], v[2] * SQUASH)


def reach(origin, direction):
    """How far inside Saturn a line passes: positive when it cuts the globe, 0 when it grazes,
    negative when it misses (km squared, in the stretched space)."""
    o, d = _stretch(origin), _stretch(direction)
    dd, b = dot(d, d), dot(o, d)
    return EQUATOR * EQUATOR - (dot(o, o) - b * b / dd)


def hit(origin, direction):
    """Where a ray first meets Saturn, or None."""
    o, d = _stretch(origin), _stretch(direction)
    dd, b = dot(d, d), dot(o, d)
    disc = b * b - dd * (dot(o, o) - EQUATOR * EQUATOR)
    if disc < 0:
        return None
    t = (-b - math.sqrt(disc)) / dd
    return vadd(origin, vmul(direction, t)) if t > 0 else None


def sight(origin, direction):
    """What a line of sight finds: (how deep it passes, the point of Saturn it meets). The
    first is reach() over the equatorial radius squared: 1 through the centre, 0 grazing,
    negative past the edge. A line that misses is given the point of Saturn nearest it, so that
    whatever is asked of the surface still has an answer just outside the edge."""
    o, d = _stretch(origin), _stretch(direction)
    dd, b = dot(d, d), dot(o, d)
    gap = dot(o, o) - b * b / dd
    deep = EQUATOR * EQUATOR - gap
    if deep >= 0:
        p = vadd(o, vmul(d, -b / dd - math.sqrt(deep / dd)))
    else:
        p = vmul(vadd(o, vmul(d, -b / dd)), EQUATOR / math.sqrt(gap))
    return deep / (EQUATOR * EQUATOR), (p[0], p[1], p[2] / SQUASH)


def normal(p):
    """The outward unit normal of Saturn's surface at a point on it."""
    return unit3((p[0] / EQUATOR ** 2, p[1] / EQUATOR ** 2, p[2] / POLAR ** 2))


def sunlight(p, sun=None):
    """The cosine of the Sun's distance from overhead at a point on Saturn (negative: night)."""
    return dot(normal(p), SUN if sun is None else sun)


def latitude(p):
    """The latitude of a point on Saturn as seen from its centre, degrees."""
    return math.degrees(math.atan2(p[2], math.hypot(p[0], p[1])))


def at_latitude(lat, lon):
    """The point of Saturn's surface at a latitude (from its centre) and a longitude from the
    Sun's meridian."""
    c, s = math.cos(math.radians(lat)), math.sin(math.radians(lat))
    r = 1 / math.sqrt((c / EQUATOR) ** 2 + (s / POLAR) ** 2)
    return (r * c * math.cos(math.radians(lon)), r * c * math.sin(math.radians(lon)), r * s)


def ring_point(radius, angle):
    """A point of the ring plane: `angle` degrees round from the Sun's meridian."""
    return (radius * math.cos(math.radians(angle)), radius * math.sin(math.radians(angle)), 0.0)


def ring_angles(step):
    """Sample the ring plane and include the crossings of its zones with the shadow."""
    out = {round(k * step, 6) for k in range(round(360 / step))}
    slant = abs(unit3(_stretch(SUN))[0])
    for _, inner, outer, _, _ in ZONES:
        for radius in (inner, outer):
            c = math.sqrt(max(0.0, 1 - (EQUATOR / radius) ** 2)) / slant
            if c < 1:
                delta = math.degrees(math.acos(c))
                out.update((round(180.0 - delta, 6), round(180.0 + delta, 6)))
    return sorted(out)


def shadowed_by_saturn(q, sun=None):
    """Is this point (outside the globe) in Saturn's shadow?"""
    sun = SUN if sun is None else sun
    return dot(_stretch(q), _stretch(sun)) < 0 and reach(q, sun) > 0


def in_shadow(q, sun=None):
    """How far inside Saturn's shadow a point is, as a share of the equatorial radius: positive
    inside, negative outside, 0 on the shadow's edge."""
    s = unit3(_stretch(SUN if sun is None else sun))
    o = _stretch(q)
    along = dot(o, s)
    return min(-along, EQUATOR - math.sqrt(max(0.0, dot(o, o) - along * along))) / EQUATOR


def shadow_reach(angle, sun=None):
    """How far out along the ring plane Saturn's shadow reaches, in the direction `angle`
    degrees round from the Sun's meridian: km, or 0 on the sunward side."""
    sun = SUN if sun is None else sun
    s = unit3(_stretch(sun))
    along = math.cos(math.radians(angle)) * s[0] + math.sin(math.radians(angle)) * s[1]
    return EQUATOR / math.sqrt(1 - along * along) if along < 0 else 0.0


def under_ring(p, sun=None):
    """For a point on Saturn: how far from the centre the line from it to the Sun crosses the
    ring plane, km. A point on the Sun's side of the rings gets its own distance from the axis,
    which is inside every ring: nothing shades it."""
    sun = SUN if sun is None else sun
    if p[2] * sun[2] >= 0:
        return math.hypot(p[0], p[1])
    t = -p[2] / sun[2]
    return math.hypot(p[0] + t * sun[0], p[1] + t * sun[1])


def ring_shade(p):
    """How much of the Sun the rings take from a point on Saturn: 0 none, 1 all."""
    zone = zone_at(under_ring(p))
    return zone[4] if zone else 0.0


# ---- the camera ------------------------------------------------------------------------------
def make_camera(lat, lon, roll, focal, aim_right, aim_up, distance=RANGE, box=(0.0, 0.0) + FRAME):
    """A camera `distance` km from Saturn's centre, over the place on Saturn at (lat, lon from
    the Sun's meridian). With no roll and no aim it looks at Saturn's centre with the north
    pole up the page."""
    cl, sl = math.cos(math.radians(lat)), math.sin(math.radians(lat))
    out = (cl * math.cos(math.radians(lon)), cl * math.sin(math.radians(lon)), sl)
    forward = vmul(out, -1.0)
    up = unit3(vsub((0.0, 0.0, 1.0), vmul(forward, forward[2])))
    right = cross(forward, up)
    c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll))
    up, right = vadd(vmul(up, c), vmul(right, s)), vsub(vmul(right, c), vmul(up, s))
    c, s = math.cos(math.radians(aim_right)), math.sin(math.radians(aim_right))
    forward, right = vadd(vmul(forward, c), vmul(right, s)), vsub(vmul(right, c), vmul(forward, s))
    c, s = math.cos(math.radians(aim_up)), math.sin(math.radians(aim_up))
    forward, up = vadd(vmul(forward, c), vmul(up, s)), vsub(vmul(up, c), vmul(forward, s))
    return Camera(vmul(out, distance), right, up, forward, focal, box)


def camera(box=(0.0, 0.0) + FRAME):
    return make_camera(LATITUDE, LONGITUDE, ROLL, FOCAL, AIM_RIGHT, AIM_UP, box=box)


def toward_camera(lat=None, lon=None):
    """The unit vector from Saturn's centre to the camera."""
    lat, lon = LATITUDE if lat is None else lat, LONGITUDE if lon is None else lon
    cl = math.cos(math.radians(lat))
    return (cl * math.cos(math.radians(lon)), cl * math.sin(math.radians(lon)), math.sin(math.radians(lat)))


def phase_angle(lat=None, lon=None):
    """Sun, Saturn, camera: the angle at Saturn, degrees."""
    return math.degrees(math.acos(dot(toward_camera(lat, lon), SUN)))


def outline(cam, n=720):
    """Saturn's edge on the page, as the camera sees it: n points, closed."""
    eye = _stretch(cam.position)
    far = math.sqrt(dot(eye, eye))
    axis = vmul(eye, 1 / far)
    a = unit3(cross((0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0), axis))
    b = cross(axis, a)
    along, across = EQUATOR ** 2 / far, EQUATOR * math.sqrt(1 - (EQUATOR / far) ** 2)
    pts = []
    for i in range(n):
        q = 2 * math.pi * i / n
        p = vadd(vmul(axis, along), vadd(vmul(a, across * math.cos(q)), vmul(b, across * math.sin(q))))
        pts.append(cam.project((p[0], p[1], p[2] / SQUASH))[:2])
    return pts


def on_ring_plane(cam, x, y):
    """The point of the ring plane behind page point (x, y), or None."""
    d = cam.ray(x, y)
    if abs(d[2]) < 1e-12:
        return None
    t = -cam.position[2] / d[2]
    return vadd(cam.position, vmul(d, t)) if t > 0 else None


def on_saturn(cam, x, y):
    """The point of Saturn's surface behind page point (x, y), or None."""
    return hit(cam.position, cam.ray(x, y))


def ring_in_front(cam, p):
    """For a point of Saturn that the camera sees: how far from the centre its line of sight
    crosses the ring plane on the way, km; 0 when the plane is not crossed before the point."""
    z0, z1 = cam.position[2], p[2]
    if z0 * z1 >= 0:
        return 0.0
    t = z0 / (z0 - z1)
    return math.hypot(cam.position[0] + t * (p[0] - cam.position[0]),
                      cam.position[1] + t * (p[1] - cam.position[1]))


def zone_at(radius):
    """The ring zone at this distance from the centre, or None in a gap."""
    for zone in ZONES:
        if zone[1] <= radius < zone[2]:
            return zone
    return None


# ---- what a picture of this should measure -----------------------------------------------------
def fit_conic(pts):
    """Least squares: the ellipse through page points -> (cx, cy, semi-major, semi-minor,
    tilt of the major axis in degrees, -90..90, y down)."""
    n = len(pts)
    mx, my = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n
    scale = math.sqrt(sum((p[0] - mx) ** 2 + (p[1] - my) ** 2 for p in pts) / n) or 1.0
    rows = [((p[0] - mx) / scale, (p[1] - my) / scale) for p in pts]
    # a x^2 + b x y + c y^2 + d x + e y = 1
    m = [[0.0] * 6 for _ in range(5)]
    for x, y in rows:
        t = (x * x, x * y, y * y, x, y)
        for i in range(5):
            for j in range(5):
                m[i][j] += t[i] * t[j]
            m[i][5] += t[i]
    for i in range(5):
        piv = max(range(i, 5), key=lambda r: abs(m[r][i]))
        m[i], m[piv] = m[piv], m[i]
        for r in range(5):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [u - f * v for u, v in zip(m[r], m[i])]
    a, b, c, d, e = (m[i][5] / m[i][i] for i in range(5))
    det = 4 * a * c - b * b
    if det <= 0:
        raise ValueError("the points do not lie on an ellipse")
    x0, y0 = (b * e - 2 * c * d) / det, (b * d - 2 * a * e) / det
    f = 1 - (a * x0 * x0 + b * x0 * y0 + c * y0 * y0 + d * x0 + e * y0)
    mean, half = (a + c) / 2, math.hypot((a - c) / 2, b / 2)
    major, minor = math.sqrt(f / (mean - half)), math.sqrt(f / (mean + half))
    tilt = math.degrees(0.5 * math.atan2(-b, c - a))
    tilt = (tilt + 90.0) % 180.0 - 90.0
    return mx + x0 * scale, my + y0 * scale, major * scale, minor * scale, tilt


def on_ellipse(ellipse, t, share=1.0):
    """The page point at parameter t (degrees) of an ellipse from fit_conic, shrunk about its
    centre to `share`. t = 0 is the end of the major axis on the right; 90 is a quarter turn
    on, clockwise on the page."""
    cx, cy, major, minor, tilt = ellipse
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    u, v = share * major * math.cos(math.radians(t)), share * minor * math.sin(math.radians(t))
    return cx + u * c - v * s, cy + u * s + v * c


def runs_round(test, coarse=0.5, tol=1e-7):
    """The stretches of t (degrees, once round) on which test(t) holds -> [(start, end)]. They
    are looked for every `coarse` degrees and their ends are then found by halving."""
    n = round(360 / coarse)
    flags = [bool(test(i * coarse)) for i in range(n)]
    if all(flags) or not any(flags):
        return []

    def edge(t0, t1):
        first = bool(test(t0))
        while t1 - t0 > tol:
            mid = (t0 + t1) / 2
            if bool(test(mid)) == first:
                t0 = mid
            else:
                t1 = mid
        return (t0 + t1) / 2

    i = 0
    while flags[i]:
        i += 1
    out, start = [], None
    for k in range(i, i + n + 1):
        f = flags[k % n]
        if f and start is None:
            start = edge((k - 1) * coarse, k * coarse)
        elif not f and start is not None:
            out.append((start, edge((k - 1) * coarse, k * coarse)))
            start = None
    return out


def nearest_run(runs, where=180.0):
    """Of some (start, end) runs round a circle, the one whose middle is nearest `where`."""
    def off(run):
        return abs(((run[0] + run[1]) / 2 - where + 180.0) % 360.0 - 180.0)
    return min(runs, key=off) if runs else None


def limb_along(cam, ellipse, turn, pts=None):
    """How far from the ring ellipse's centre Saturn's edge is, in the direction `turn` degrees
    round from the ellipse's major axis (clockwise on the page), as a share of the semi-major
    axis."""
    cx, cy, major, _, tilt = ellipse
    q = math.radians(tilt + turn)
    dx, dy = math.cos(q), math.sin(q)
    pts = pts or outline(cam)
    best = None
    for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]):
        ex, ey = x1 - x0, y1 - y0
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        along = ((x0 - cx) * ey - (y0 - cy) * ex) / den
        across = ((x0 - cx) * dy - (y0 - cy) * dx) / den
        if along > 0 and 0 <= across <= 1 and (best is None or along > best):
            best = along
    return best / major


def expected(cam):
    """What measure.py should read in a picture taken with this camera, worked out from the
    geometry alone: the ellipse of the A ring's outer edge, the part of the A ring that lies in
    Saturn's shadow, and how far Saturn's edge is from the ring's centre in two directions."""
    w = cam.box[2] - cam.box[0]
    edge = [cam.project(ring_point(A_RING[1], 360.0 * i / 720))[:2] for i in range(720)]
    ellipse = fit_conic(edge)

    def dark(t):
        q = on_ring_plane(cam, *on_ellipse(ellipse, t, SAMPLE))
        return q is not None and shadowed_by_saturn(q)

    run = nearest_run(runs_round(dark))
    pts = outline(cam)
    cx, cy, major, minor, tilt = ellipse
    return dict(ring_centre=[(cx - cam.box[0]) / w, (cy - cam.box[1]) / w], ring_major=major / w,
                ring_ratio=minor / major, ring_tilt_deg=tilt,
                shadow_mid_deg=((run[0] + run[1]) / 2) % 360.0 if run else None,
                shadow_width_deg=run[1] - run[0] if run else None,
                limb_south=limb_along(cam, ellipse, 90.0, pts),
                limb_slant=limb_along(cam, ellipse, 45.0, pts))


def implied():
    """Things the description says that were not put into it: for the report and the tests."""
    cam = camera()
    c = vsub(cam.position, (0.0, 0.0, 0.0))
    return dict(phase_angle=phase_angle(), sun_latitude=SUN_LATITUDE,
                shadow_reach=shadow_reach(180.0), shadow_short_of_ring=A_RING[1] - shadow_reach(180.0),
                field_of_view=math.degrees(2 * math.atan(0.5 / FOCAL)),
                km_per_px=RANGE / (FOCAL * FRAME[0]), distance=math.sqrt(dot(c, c)))
