"""scene.py -- one of Wilson Bentley's snow crystals, described once.

The photograph is his No. 842 (Smithsonian Institution Archives, image SIA2013-09114; see
reference/README.md). This file draws nothing. snowflake.py turns it into an SVG and
blender_build.py into a relief lit in Blender; measure.py reads the photograph and both builds
the same way, and report.py sets them side by side.

A snow crystal of this kind is one shape twelve times over: six arms a sixth of a turn apart,
each the same on both sides of its axis. So the description is ONE HALF-ARM, a few straight-
sided pieces of ice, and the rule that repeats it. The real crystal is not that regular
(measure.py says how far each of its twelve half-arms is from their average), and the
description is of the average, not of any one arm.

Every number below is one of four kinds, and says which:

  DERIVED     follows from what ice is, or from how the description is set up
  DOCUMENTED  taken from the Smithsonian's record of the photograph
  FITTED      chosen by fit.py so that the description lies on the photograph's average
              half-arm as closely as it can
  INVENTED    made up: the photograph does not settle it, or the description leaves it out

Lengths are in ARM LENGTHS: the crystal's centre to an arm's tip is 1. The record has neither
the magnification nor the crystal's size, so the scene has no scale in millimetres.

Standard library only.
"""
from __future__ import annotations

import math

# ---- DERIVED: what ice is ---------------------------------------------------------------
ARMS = 6                # ice is hexagonal: six arms
ARM_STEP = 60.0         # degrees between them, and between an arm and its side branches
SIDES = (1, -1)         # each arm is its own mirror image: both halves are drawn
FACET = 120.0           # degrees: the corner at which two faces of the crystal's edge meet
TIP = 1.0               # where an arm ends: the unit of length

# ---- DOCUMENTED: the record (reference/README.md) ------------------------------------------
PRINT = (3.5, 3.0)      # "Physical description": "3.5 x 3". The print's size; no unit is given
SCALE = None            # neither the magnification nor the crystal's size is in the record

# ---- FITTED: the half-arm (fit.py, from starting values read off the average by eye) -------
# The plate at the middle: a regular hexagon, its corners on the arms' axes this far out.
PLATE = 0.2478
# The rib along the arm's axis: its half-width as far as the tip's spear; where the spear
# begins to widen, where it is widest, and its half-width there. It ends in a point at TIP.
RIB = 0.0447
SPEAR_FROM, SPEAR_WIDEST, SPEAR = 0.8275, 0.8600, 0.0525
# Side branches leave the rib at ARM_STEP to it, toward the tip. Each: where on the axis it
# starts, how long it is, its half-width where it starts and at its far end.
BRANCHES = (
    dict(name="inner", at=0.2250, length=0.1550, wide=(0.0775, 0.0288)),
    dict(name="ring", at=0.3900, length=0.3394, wide=(0.0406, 0.0600)),
    dict(name="outer", at=0.7050, length=0.1409, wide=(0.0700, 0.0400)),
)
# The ring branch carries one twig, parallel to the arm: where along the branch it starts, how
# long it is, its half-width.
TWIG = dict(on="ring", at=0.2400, length=0.1363, wide=0.0450)

# ---- FITTED: how the crystal lies in the photograph, and its greys (measure.py) -----------
ARM_DIRECTION = 27.75   # degrees clockwise from the picture's right to an arm
FIELD_RADIUS = 1.250    # the round dark field, in arm lengths
FIELD_OFFSET = (0.063, 0.008)   # its centre from the crystal's: right and down
GREYS = {"field": "#171717", "ice": "#8a8a8a", "card": "#dbdbdb"}       # as measured, to the nearest of 255

# ---- INVENTED ---------------------------------------------------------------------------
ARM_TURNS = (0.0,) * ARMS       # no arm is turned from its place: the real ones are, a little
FRAME = 1400.0          # page px: the picture is a square of this side
MARGIN = 0.17           # arm lengths of card shown beyond the field, at its nearest
SEAM = 0.004            # arm lengths by which a half-arm crosses its own axis, so that the two
                        # halves meet without a hairline between them
RIDGE = 0.22            # of a piece's half-width: the half-width of the dark line down its middle
RIDGE_ENDS = (0.5, 0.03)        # the rib's line runs from this share of PLATE to this short of TIP
THICK = 0.05            # arm lengths: the plate's thickness in the Blender build
RIDGE_GREY = "#646464"  # the dark lines: kept paler than the level the crystal's edge is read at
COLOURS = {**GREYS, "ridge": RIDGE_GREY}


def grey(name) -> float:
    return int(COLOURS[name][1:3], 16) / 255.0


def linear(v) -> float:
    """A grey as it is written in a picture -> the light it stands for."""
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


# DERIVED from the two greys: lit from straight above, a face tilted this many degrees reads
# as the ridge's grey beside ice that reads as ice's. The Blender build cuts each ridge as a
# groove with sides at this tilt; the SVG paints the same strip.
GROOVE = math.degrees(math.acos(linear(grey("ridge")) / linear(grey("ice"))))


# ---- the half-arm, in the arm's own coordinates: u along the axis, v across it -----------
def bar(length, wide_from, wide_to):
    """A straight piece of ice lying along +x from the origin, closed by two faces that meet
    at FACET -> its corners."""
    cap = wide_to / math.tan(math.radians(FACET / 2))
    return [(0.0, -wide_from), (length, -wide_to), (length + cap, 0.0), (length, wide_to),
            (0.0, wide_from)]


def laid(poly, at, degrees):
    """The piece turned by `degrees` and moved so that its origin is at `at`."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    return [(at[0] + c * x - s * y, at[1] + s * x + c * y) for x, y in poly]


def half_arm():
    """-> [(name, corners, (one end of its ridge, the other, the ridge's half-width))]: the
    pieces of one half-arm. Only the rib is cut along the axis; a branch is whole."""
    rib = [(0.0, -SEAM), (SPEAR_WIDEST, -SEAM), (TIP, 0.0), (SPEAR_WIDEST, SPEAR),
           (SPEAR_FROM, RIB), (0.0, RIB)]
    out = [("rib", rib, ((PLATE * RIDGE_ENDS[0], 0.0), (TIP - RIDGE_ENDS[1], 0.0), RIDGE * RIB))]
    along = (math.cos(math.radians(ARM_STEP)), math.sin(math.radians(ARM_STEP)))
    for b in BRANCHES:
        start = (b["at"], 0.0)
        end = (start[0] + along[0] * b["length"], start[1] + along[1] * b["length"])
        out.append((b["name"], laid(bar(b["length"], *b["wide"]), start, ARM_STEP),
                    (start, end, RIDGE * min(b["wide"]))))
        if TWIG and TWIG["on"] == b["name"]:
            root = (start[0] + along[0] * TWIG["at"], start[1] + along[1] * TWIG["at"])
            out.append(("twig", laid(bar(TWIG["length"], TWIG["wide"], TWIG["wide"]), root, 0.0),
                        (root, (root[0] + TWIG["length"], root[1]), RIDGE * TWIG["wide"])))
    return out


def strip(start, end, wide):
    """-> the corners of a ridge: the line from `start` to `end`, `wide` either side."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    n = math.hypot(dx, dy)
    ox, oy = -dy / n * wide, dx / n * wide
    return [(start[0] - ox, start[1] - oy), (end[0] - ox, end[1] - oy),
            (end[0] + ox, end[1] + oy), (start[0] + ox, start[1] + oy)]


def reach():
    """How far from the crystal's centre a half-arm extends."""
    return max(math.hypot(x, y) for _, poly, _ in half_arm() for x, y in poly)


def plate():
    """-> the corners of the plate at the middle, in arm lengths about the crystal's centre,
    before the crystal is turned to lie as the photograph has it."""
    return [(PLATE * math.cos(math.radians(ARM_STEP * k)), PLATE * math.sin(math.radians(ARM_STEP * k)))
            for k in range(6)]


def instances():
    """-> [(degrees clockwise from the picture's right, side)]: where each half-arm goes.
    `side` -1 is the mirror image."""
    return [(ARM_DIRECTION + 360.0 / ARMS * k + ARM_TURNS[k], side)
            for k in range(ARMS) for side in SIDES]


def placed(poly, degrees, side):
    """A half-arm's piece where instance (degrees, side) puts it, in arm lengths about the
    crystal's centre: x to the picture's right, y down."""
    return laid([(x, side * y) for x, y in poly], (0.0, 0.0), degrees)


def crystal():
    """-> every piece of ice so placed: the plate, then each half-arm's pieces."""
    out = [laid(plate(), (0.0, 0.0), ARM_DIRECTION)]
    for degrees, side in instances():
        out += [placed(poly, degrees, side) for _, poly, _ in half_arm()]
    return out


def ridges():
    """-> every ridge so placed: [(one end, the other, half-width)]."""
    out = []
    for degrees, side in instances():
        for _, _, (start, end, wide) in half_arm():
            a, b = placed([start, end], degrees, side)
            out.append((a, b, wide))
    return out


# ---- where there is ice, read as measure.py reads a picture ------------------------------
def inside(poly, x, y) -> bool:
    odd = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            odd = not odd
    return odd


def occupancy(arm=0, side=1, step_u=0.01, n_u=106, n_phi=30, step_phi=1.0, sub=3):
    """The described ice on measure.py's grid, at the PLACE of one half-arm: the place six
    equal arms would give arm number `arm`, on side `side` of its axis. For each cell (along
    the arm in steps of `step_u` arm lengths, round from its axis in steps of `step_phi`
    degrees) the share of the cell that is ice."""
    axis = ARM_DIRECTION + ARM_STEP * arm
    offs = [(k + 0.5) / sub for k in range(sub)]
    pts = [[[((i + su) * step_u * math.cos(a), (i + su) * step_u * math.sin(a))
             for su in offs for a in [math.radians(axis + side * (j + sp) * step_phi) for sp in offs]]
            for j in range(n_phi)] for i in range(n_u)]
    xs = [x for row in pts for cell in row for x, _ in cell]
    ys = [y for row in pts for cell in row for _, y in cell]
    box = (min(xs), min(ys), max(xs), max(ys))
    near = []
    for poly in crystal():
        b = (min(x for x, _ in poly), min(y for _, y in poly), max(x for x, _ in poly), max(y for _, y in poly))
        if b[2] >= box[0] and b[0] <= box[2] and b[3] >= box[1] and b[1] <= box[3]:
            near.append((poly, b))
    return [[sum(any(b[0] <= x <= b[2] and b[1] <= y <= b[3] and inside(poly, x, y) for poly, b in near)
                 for x, y in cell) / len(cell) for cell in row] for row in pts]


def average():
    """The grid of the half-arm as described: what fit.py lays on the photograph's average."""
    return occupancy(0, 1)


def apart(a, b, step_u=0.01):
    """How far two such grids are from each other: the area on which they differ, as a share
    of the first one's ice. 0 is the same shape."""
    differ = ice = 0.0
    for i, (row_a, row_b) in enumerate(zip(a, b)):
        w = (i + 0.5) * step_u
        differ += w * sum(abs(p - q) for p, q in zip(row_a, row_b))
        ice += w * sum(row_a)
    return differ / ice


def symmetry(step_u=0.02, n_u=53, n_phi=15, step_phi=2.0, sub=2):
    """How far each of the twelve places is from their average, read coarsely: twelve numbers,
    all 0 for a crystal that is one half-arm twelve times over. Five arms, a missing mirror
    image, an arm turned from its place: each makes some of them large."""
    grids = [occupancy(k, side, step_u, n_u, n_phi, step_phi, sub) for k in range(6) for side in (1, -1)]
    mean = [[sum(g[i][j] for g in grids) / 12 for j in range(n_phi)] for i in range(n_u)]
    return [apart(mean, g, step_u) for g in grids]


def along(grid):
    """A grid's profile ALONG the arm: at each step out from the centre, the share of the
    half-arm's twelfth of the circle that is ice."""
    return [sum(row) / len(row) for row in grid]


def half_width(grid, u, span=12, step_u=0.01, step_phi=1.0):
    """A grid's profile ACROSS the arm at distance `u`: the ice within `span` degrees of the
    axis, as a width in arm lengths. Where the arm is one strip of ice narrower than that, it
    is the strip's half-width; a dark line inside the strip, where a photograph has a ridge,
    takes its own width off and no more."""
    row = grid[int(u / step_u)]
    return u * math.radians(step_phi) * sum(row[:round(span / step_phi)])


# ---- the page ----------------------------------------------------------------------------
def page():
    """-> where things are on the FRAME px square: the pixels in an arm length, the crystal's
    centre, the field's centre and radius. The field is in the middle of the picture."""
    arm_px = FRAME / 2 / (FIELD_RADIUS + MARGIN)
    field = (FRAME / 2, FRAME / 2)
    centre = (field[0] - FIELD_OFFSET[0] * arm_px, field[1] - FIELD_OFFSET[1] * arm_px)
    return dict(arm_px=arm_px, centre=centre, field=field, field_radius=FIELD_RADIUS * arm_px)


def expected():
    """What measure.py should read in a picture of this scene."""
    p = page()
    return dict(centre=[p["centre"][0] / FRAME, p["centre"][1] / FRAME],
                arm_length=p["arm_px"] * TIP / FRAME,
                arm_direction_deg=ARM_DIRECTION % ARM_STEP,
                field=dict(offset=list(FIELD_OFFSET), radius=FIELD_RADIUS),
                average=average())
