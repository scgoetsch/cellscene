"""scene.py -- the first flight, Kitty Hawk, 17 December 1903, as one description.

Nothing here draws. flyer.py turns this description into an SVG and blender_build.py into a
lit scene; measure.py reads the photograph and both pictures the same way; fit.py finds the
numbers marked FITTED; report.py holds the builds to the description.

The photograph is John T. Daniels's, of the Wright brothers' machine leaving its rail (Library
of Congress, LC-DIG-ppprs-00626; reference/README.md). It is taken from behind the machine and
to its right. Each wing shows as a thin bright band, and the lower edge of each band is that
wing's trailing edge.

Every number is one of four kinds:

  DOCUMENTED  from a source that was read; reference/README.md has each one's words and address
  DERIVED     follows from other numbers here
  FITTED      found by fit.py from the photograph, or read off it by measure.py
  INVENTED    chosen, by eye or by convention; no source was found for it

Lengths are in feet, as the record has them. The machine's own axes: x forward along the
wings' chord, y to its left (port), z up from the lower wing; the origin is on the lower
wing's trailing edge at the middle of the machine.

Standard library only.
"""
from __future__ import annotations

import dataclasses
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent.parent),) if p not in sys.path]

from cellscene.view3d import Camera, cross, dot, rotate, unit3, vadd, vmul, vsub  # noqa: E402

# ---- the plate --------------------------------------------------------------------------------
SCAN = (5000, 3604)         # DOCUMENTED: the Library's scan of the plate, in pixels
SCAN_DPI = 700              # DOCUMENTED: its header
FRAME_MM = SCAN[0] / SCAN_DPI * 25.4        # DERIVED: 181.43 mm of plate and holder across the scan
FRAME = (2500.0, 1802.0)    # DERIVED: the page, at half the scan
ASPECT = SCAN[1] / SCAN[0]  # DERIVED

# ---- the machine ------------------------------------------------------------------------------
SPAN = 40.0 + 4.0 / 12      # DOCUMENTED: "Wingspan: 12.3 m (40 ft 4 in)" (Smithsonian)
RIGHT_LONGER = 4.0 / 12     # DOCUMENTED: "they made the right wing 4 inches (10 cm) longer"
CHORD = 6.5                 # DOCUMENTED: "6.5 ft (198 cm) chord"
GAP = 6.2                   # DOCUMENTED: "6.2 ft (189 cm) separation"
DROOP = 0.83                # DOCUMENTED: "0.83 ft (25 cm) anhedral": the tips hang this far
CAMBER = 1.0 / 20           # DOCUMENTED: "1:20 camber"
LENGTH = 21.0 + 1.0 / 12    # DOCUMENTED: "Length: 6.4 m (21 ft 1 in)" (Smithsonian)
PROPELLER = 8.0             # DOCUMENTED: "Two contra-rotating propellers, 8 ft (244 cm) long"
RUDDER_AREA = 21.0          # DOCUMENTED: "21 sq ft (1.9 sq m) twin movable vertical rear rudders"
ELEVATOR_AREA = 4.6 * 10.7639       # DOCUMENTED: "(4.6 sq m) double front elevator", in sq ft
PORT = (SPAN - RIGHT_LONGER) / 2    # DERIVED: the left half, 20 ft
STARBOARD = PORT + RIGHT_LONGER     # DERIVED: the right half, 20 ft 4 in

CREST = 0.30                # INVENTED: how far back from the leading edge the camber is highest
ROUND_REAR = 0.8            # INVENTED: the wing tips' rear corners are rounded to this radius
ROUND_FRONT = 0.4           # INVENTED: ... and their front corners to this
# INVENTED: the tips hang along a parabola, level at the middle. The record has how far, not
# along what curve; section 3 of the report has how well a parabola follows the photograph.

# ---- what was fitted to the photograph (fit.py; `python fit.py` prints these) ----------------
CAMERA = (-106.9369, -48.5232, 0.6181)  # FITTED: feet in the machine's axes
HEADING = 25.9137            # FITTED: degrees from the machine's own heading
TILT = -1.3334              # FITTED: degrees above the plane of the lower wing
ROLL = 4.0163               # FITTED: degrees about the camera's own axis
FOCAL = 1.4884              # FITTED: focal length over the width of the scan
REAR_SPAR = 3.8700          # FITTED: feet from the leading edge back to the rear uprights
STATIONS = (20.0071, 14.0039, 8.5857, -7.7224, -13.2440, -19.2206)  # FITTED: six pairs, spanwise
HORIZON = (0.3135, -0.0198)         # FITTED: the horizon's height at the middle column, and its slope
INNER_STATIONS = (4.5, 0.0, -4.5)   # INVENTED: the three pairs between them, by eye
CAMERA_HEIGHT = 4.5         # INVENTED: feet from the sand to the lens: a tripod


@dataclasses.dataclass(frozen=True)
class Setup:
    """The numbers the fit moves, with the two it is tested on (gap and droop)."""
    camera: tuple = CAMERA
    heading: float = HEADING
    tilt: float = TILT
    roll: float = ROLL
    focal: float = FOCAL
    rear_spar: float = REAR_SPAR
    stations: tuple = STATIONS
    gap: float = GAP
    droop: float = DROOP

    def changed(self, **changes):
        return dataclasses.replace(self, **changes)


def setup(**changes) -> Setup:
    """The description's own numbers (read when called, so a test can change one)."""
    return Setup(CAMERA, HEADING, TILT, ROLL, FOCAL, REAR_SPAR, STATIONS, GAP, DROOP).changed(**changes)


# ---- the wings --------------------------------------------------------------------------------
def camber(t):
    """How high the wing's surface stands above its chord, in chords; t runs from 0 at the
    leading edge to 1 at the trailing edge."""
    k = (t - CREST) / (CREST if t < CREST else 1.0 - CREST)
    return CAMBER * (1.0 - k * k)


def half(y):
    return PORT if y >= 0 else STARBOARD


def wing_point(s, upper, y, t):
    """A point of a wing's surface: y across the machine, t along the chord from the front."""
    hang = s.droop * (y / half(y)) ** 2
    return (CHORD * (1.0 - t), y, (s.gap if upper else 0.0) + CHORD * camber(t) - hang)


def chord_span(y):
    """-> (t0, t1): how much of the chord there is at y, the tips' corners being rounded."""
    d = half(y) - abs(y)

    def cut(r):
        return 0.0 if d >= r else (r - math.sqrt(max(0.0, r * r - (r - d) ** 2))) / CHORD

    return cut(ROUND_FRONT), 1.0 - cut(ROUND_REAR)


def across(n, y0=None, y1=None):
    """n + 1 places across the wings from y0 to y1 (port tip to starboard by default), closer
    together toward a tip, where the corners turn."""
    y0, y1 = PORT if y0 is None else y0, -STARBOARD if y1 is None else y1
    out = []
    for i in range(n + 1):
        k = 0.5 - 0.5 * math.cos(math.pi * i / n) if (y0, y1) == (PORT, -STARBOARD) else i / n
        out.append(y0 + (y1 - y0) * k)
    return out


def camera(s=None, box=None) -> Camera:
    """The camera, in the machine's axes. The page is `box`; by default one unit wide, so that
    what it projects is in fractions of the picture's width, as measure.py reports."""
    s = s or setup()
    h, e = math.radians(s.heading), math.radians(s.tilt)
    forward = (math.cos(h) * math.cos(e), math.sin(h) * math.cos(e), math.sin(e))
    right = unit3(cross(forward, (0.0, 0.0, 1.0)))
    up = cross(right, forward)
    right, up = rotate(right, forward, s.roll), rotate(up, forward, s.roll)
    return Camera(s.camera, right, up, forward, s.focal, box or (0.0, 0.0, 1.0, ASPECT))


# ---- what a picture of it shows ---------------------------------------------------------------
THIN = 0.0016               # as measure.py: a band's end is where it is last this thick
STATION_FRACTIONS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
STRUT_LINE = 0.35           # as measure.py: where between the wings the uprights are read


def quads(cam, s, upper, ys, nt=18):
    """The wing between the places `ys`, as small four-sided pieces on the page ->
    [(xs, ys, depth, lit)]; `lit` when the piece shows the camera its upper side."""
    rows = []
    for y in ys:
        t0, t1 = chord_span(y)
        points = [wing_point(s, upper, y, t0 + (t1 - t0) * j / nt) for j in range(nt + 1)]
        rows.append((points, [cam.project(p) for p in points]))
    out = []
    for (a, pa), (b, pb) in zip(rows, rows[1:]):
        for j in range(nt):
            page = (pa[j], pa[j + 1], pb[j + 1], pb[j])
            if None in page:
                continue
            normal = cross(vsub(b[j + 1], a[j]), vsub(b[j], a[j + 1]))
            if normal[2] < 0:
                normal = vmul(normal, -1.0)
            out.append(([q[0] for q in page], [q[1] for q in page], sum(q[2] for q in page) / 4,
                        dot(normal, vsub(cam.position, a[j])) > 0))
    return out


def lit_band(pieces, x):
    """Down the page at x: the longest stretch showing a wing's lit upper side -> (top, bottom),
    or None. Nearer pieces hide farther ones, whichever side they show."""
    spans = []
    for xs, ys, depth, lit in pieces:
        if min(xs) > x or max(xs) < x:
            continue
        hits = []
        for k in range(4):
            x0, y0, x1, y1 = xs[k], ys[k], xs[(k + 1) % 4], ys[(k + 1) % 4]
            if (x0 - x) * (x1 - x) <= 0 and x0 != x1:
                hits.append(y0 + (x - x0) * (y1 - y0) / (x1 - x0))
        if len(hits) >= 2:
            spans.append((depth, min(hits), max(hits), lit))
    spans.sort()
    covered, bright = [], []
    for _, lo, hi, lit in spans:
        seen = [(lo, hi)]
        for a, b in covered:
            seen = [piece for u, v in seen for piece in ((u, min(v, a)), (max(u, b), v)) if piece[1] > piece[0]]
        if lit:
            bright += seen
        covered.append((lo, hi))
    if not bright:
        return None
    bright.sort()
    runs = [list(bright[0])]
    for lo, hi in bright[1:]:
        if lo <= runs[-1][1] + 1e-6:
            runs[-1][1] = max(runs[-1][1], hi)
        else:
            runs.append([lo, hi])
    return tuple(max(runs, key=lambda r: r[1] - r[0]))


def band_end(cam, s, upper, left):
    """Where a wing's bright band ends on the page, as measure.py has it: the outermost
    column in which the band is THIN thick, counted in columns of a picture 2500 wide."""
    tip = PORT if left else -STARBOARD
    inward = -1.0 if left else 1.0
    ys = [tip + inward * 5.0 * (i / 30.0) ** 2 for i in range(31)]
    pieces = quads(cam, s, upper, ys)
    step = 1.0 / 2500
    start = (min if left else max)(x for xs, _, _, _ in pieces for x in xs)
    start = (math.floor(start / step) + 0.5) * step            # a column's middle
    before = 0.0
    for k in range(-1, 120):
        x = start + (k if left else -k) * step
        band = lit_band(pieces, x)
        thick = band[1] - band[0] if band else 0.0
        if thick >= THIN:
            return x - (step if left else -step) * (thick - THIN) / (thick - before) if before < THIN else x
        before = thick
    return start                # never that thick: the wing is edge on, and ends where it ends


def trailing_edge(cam, s, upper, n=96):
    """The wing's trailing edge on the page, left to right -> [(x, y)]."""
    return [cam.project(wing_point(s, upper, y, chord_span(y)[1]))[:2] for y in across(n)]


def at(curve, x):
    """A curve's height at x (straight between its points, and carried on past its ends)."""
    for a, b in zip(curve, curve[1:]):
        if x <= b[0] or b is curve[-1]:
            return a[1] + (x - a[0]) * (b[1] - a[1]) / (b[0] - a[0])


def upright(s, y, rear):
    """The two ends of an upright at y: on the lower wing and on the upper."""
    t = s.rear_spar / CHORD if rear else 0.0
    return wing_point(s, False, y, t), wing_point(s, True, y, t)


def upright_crossing(cam, s, y, rear, edges):
    """Where the upright crosses the line the uprights are read on -> x on the page."""
    a, b = [cam.project(p) for p in upright(s, y, rear)]

    def off(k):
        x, yy = a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k
        top = at(edges[0], x)
        return yy - (top + STRUT_LINE * (at(edges[1], x) - top)), x

    lo, hi = 0.0, 1.0           # from the lower wing, below the line, to the upper, above it
    for _ in range(40):
        mid = (lo + hi) / 2
        if off(mid)[0] > 0:
            lo = mid
        else:
            hi = mid
    return off((lo + hi) / 2)[1]


def horizon_of(cam, up):
    """The horizon of ground whose upward direction is `up` -> (height at the middle column,
    slope), both in units of the frame's width."""
    x0, y0, x1, y1 = cam.box
    r, u, f = dot(up, cam.right), dot(up, cam.up), dot(up, cam.forward)
    # a point (a, b, 1) along right, up, forward is on the horizon when r a + u b + f = 0
    return (cam.cy + cam.scale * f / u - y0) / (x1 - x0), r / u


def ground_up(s=None):
    """DERIVED: which way is up from the sand, in the machine's axes: the direction whose
    horizon is the line HORIZON, read off the photograph."""
    cam = camera(s)
    middle, slope = HORIZON
    b = (cam.cy - middle) / cam.scale       # the horizon's height above the lens's axis, at the middle
    return unit3(vadd(vadd(vmul(cam.right, slope), cam.up), vmul(cam.forward, -b)))


def expected(s=None, thickness=True):
    """What measure.py should read off a picture of this description, in its own terms."""
    s = s or setup()
    cam = camera(s)
    out, edges = {}, []
    for name, upper in (("upper", True), ("lower", False)):
        edge = trailing_edge(cam, s, upper)
        edges.append(edge)
        left, right = band_end(cam, s, upper, True), band_end(cam, s, upper, False)
        out[name] = dict(left=left, right=right,
                         edge=[[left + f * (right - left), at(edge, left + f * (right - left))]
                               for f in STATION_FRACTIONS])
        if thickness:
            out[name]["thickness"] = []
            for f in (0.2, 0.5, 0.8):
                x = left + f * (right - left)
                y = min(across(96), key=lambda q: abs(cam.project(wing_point(s, upper, q, 1.0))[0] - x))
                band = lit_band(quads(cam, s, upper, [y + 0.25 * k for k in range(-6, 7)], nt=40), x)
                out[name]["thickness"].append(band[1] - band[0])
    out["struts"] = [[upright_crossing(cam, s, y, True, edges), upright_crossing(cam, s, y, False, edges)]
                     for y in s.stations]
    middle, slope = horizon_of(cam, ground_up(s))
    out["horizon"] = dict(at_middle=middle, slope=slope)
    return out


# Plate tones and the ancillary silhouettes are drawing choices, not fitted constraints.
PALETTE = dict(sky='#b7b7b7', sand='#9b9b9b', rail='#6d6d6d', shadow='#969696',
               linen='#d8d8d8', fabric_body='#b4b4b4', rib='#737373', wire='#a9a9a9',
               frame='#6b6b6b', pilot='#434343', runner='#3e3e3e')


def page_camera():
    return camera(box=(0, 0, *FRAME))


def background():
    """Sky is the world colour. Sand is a distant backdrop registered to the horizon."""
    w, h = FRAME
    mid, slope = HORIZON
    a, b = w*(mid-slope/2), w*(mid+slope/2)
    return [('Sand_plane', [(0, a), (w, b), (w, h), (0, h)], 'sand')]


WING_STEPS = (48, 12)      # grid tessellation, not a fitted quantity


def wings(s):
    """The wing surface meshes as connected rows."""
    n, m = WING_STEPS
    for upper in (False, True):
        rows = []
        for y in across(n):
            a, b = chord_span(y)
            rows.append([wing_point(s, upper, y, a + (b-a)*j/m) for j in range(m+1)])
        yield ('upper' if upper else 'lower'), rows


def model():
    """(name, vertices in feet, tone) for the visible structure of the Flyer.

    Wings and fitted uprights use the geometry seen by fit.py. The elevator,
    rudders, rails, wires and figures are stylized additions, not measurements.
    """
    from examples.photo_tools import on_plane, rod

    s, cam = setup(), page_camera()
    for name, rows in wings(s):
        for i, (row, next_) in enumerate(zip(rows, rows[1:])):
            for j in range(len(row)-1):
                q = [row[j], row[j+1], next_[j+1], next_[j]]
                yield f'{name}_wing_{i}_{j}', q, 'fabric_body'

    def poles(name, a, b, d, tone):
        for j, face in enumerate(rod(a, b, d)):
            yield f'{name}_{j}', face, tone

    span_stations = sorted(s.stations + INNER_STATIONS)
    for k, y in enumerate(span_stations):
        for is_rear in (False, True):
            a, b = upright(s, y, is_rear)
            yield from poles(f'strut_{k}_{int(is_rear)}', a, b, 0.074, 'rib')
    for k, (y, z) in enumerate(zip(span_stations, span_stations[1:])):
        for is_rear in (False, True):
            a, b = upright(s, y, is_rear)
            c, d = upright(s, z, is_rear)
            yield from poles(f'wire_{k}_{int(is_rear)}_a', a, d, 0.018, 'wire')
            yield from poles(f'wire_{k}_{int(is_rear)}_b', b, c, 0.018, 'wire')
    for k, y in enumerate((-2.2, 2.2)):
        # Airframe braces and the twin rudder at the rear (toward the camera).
        yield from poles(f'skid_{k}', (-4, y, -1.65), (12, y, -1.65), 0.18, 'frame')
        yield from poles(f'skid_post_{k}', (-3.0, y, -1.65), (4, y, 0.13), 0.13, 'frame')
        yield f'rudder_{k}', [(-5.4, y, -1.1), (-3.2, y, -1.1), (-3.2, y, 5.7), (-5.4, y, 5.7)], 'linen'
    for k, z in enumerate((1.8, 3.3)):
        yield f'elevator_{k}', [(10.3, -7,z), (13.7,-7,z+0.5), (13.7,7,z+0.5), (10.3,7,z)], 'linen'
    for k, y in enumerate((-5.1,5.1)):
        yield from poles(f'prop_drive_{k}', (0, -0.7, 0.4), (-1.4, y, 2.8), 0.16, 'frame')
        dy = math.sqrt(PROPELLER**2 - 2.6**2) / 2
        yield from poles(f'prop_{k}', (-1.5, y-dy, 1.5), (-1.5, y+dy, 4.1), 0.09, 'frame')
    yield from poles('pilot_body', (0.8,1.1,0.35), (4.9,1.0,0.65), 0.88, 'pilot')
    yield from poles('pilot_head', (4.9,1.0,0.72), (5.5,1.0,0.82), 0.73, 'pilot')

    # Ancillary positions traced by eye in page fractions, at arbitrary model depths.
    # They do not inform the camera fit or its validation.
    def anchored(points, depth):
        return on_plane(cam, [(x*FRAME[0], y*FRAME[0]) for x,y in points], depth)

    yield 'Launch_rail', anchored([(0.035,0.432),(0.600,0.369),(0.611,0.372),(0.036,0.440)], 122), 'rail'
    yield 'Soft_ground_shadow', anchored([(0.268,0.377),(0.430,0.372),(0.696,0.369),
                                           (0.770,0.374),(0.608,0.383),(0.389,0.385)], 137), 'shadow'
    yield 'Wilbur', anchored([(0.872,0.299),(0.879,0.299),(0.881,0.303),(0.879,0.309),
                             (0.889,0.315),(0.894,0.328),(0.891,0.333),(0.886,0.332),
                             (0.888,0.342),(0.882,0.342),(0.889,0.361),(0.897,0.377),
                             (0.893,0.378),(0.883,0.364),(0.876,0.347),(0.874,0.360),
                             (0.875,0.377),(0.871,0.378),(0.868,0.359),(0.869,0.344),
                             (0.861,0.343),(0.862,0.333),(0.866,0.318),(0.871,0.311),
                             (0.872,0.306),(0.869,0.304)], 122), 'runner'


# FITTED APPEARANCE: measured full-band thickness at .2, .5, and .8 span,
# in widths of the frame. Breathing room near the ends is an invented taper.
BAND_WIDTHS = {'upper': (0.005976, 0.007187, 0.006520), 'lower': (0.007672, 0.008707, 0.008388)}


def cloth_bands():
    """Graphic highlights by the fitted trailing edge, not a new airfoil shape.

    The brighter fabric in the old plate is more visible than the top surface
    alone in the model. Retain the modeled wing, and approximate this band
    explicitly instead of claiming the fabric lighting is solved.
    """
    s, cam = setup(), camera()
    for name, upper in (('upper',True), ('lower',False)):
        x0, x1 = band_end(cam,s,upper,True), band_end(cam,s,upper,False)
        edge = trailing_edge(cam,s,upper)
        taper = [(0.0,0.0), (0.025,BAND_WIDTHS[name][0]),
                 *zip((0.2,0.5,0.8), BAND_WIDTHS[name]), (0.976,BAND_WIDTHS[name][-1]), (1.0,0.0)]
        tops, bottoms = [], []
        for f in sorted({i/200 for i in range(201)} | {p[0] for p in taper}):
            x = x0 + (x1-x0)*f
            y = at(edge,x)
            bottoms.append((x*FRAME[0],y*FRAME[0]))
            tops.append((x*FRAME[0],(y-at(taper,f))*FRAME[0]))
        yield name, tops + bottoms[-2:0:-1]


def numbers(m):
    """A measurement or expected() as one flat list -> [(what, value, kind)], in the order the
    fit and the report use; kind is "end", "edge" or "upright"."""
    out = []
    for name in ("upper", "lower"):
        w = m[name]
        out += [(f"{name} wing, left end", w["left"], "end"), (f"{name} wing, right end", w["right"], "end")]
        out += [(f"{name} wing, trailing edge at {f:.1f}", y, "edge")
                for f, (_, y) in zip(STATION_FRACTIONS, w["edge"])]
    for k, pair in enumerate(m["struts"]):
        if pair:
            out += [(f"uprights {k + 1}, rear", pair[0], "upright"), (f"uprights {k + 1}, front", pair[1], "upright")]
    return out
