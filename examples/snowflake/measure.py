#!/usr/bin/env python3
"""measure.py -- what a picture of a six-armed snow crystal shows, read the same way whoever
made it: Bentley's photograph, the SVG's render or Blender's.

    python examples/snowflake/measure.py [IMAGE] [--save FILE.json]

The picture is a pale crystal on a round dark field on a pale card. Read from it:

  the crystal    its outline, in two steps. WHAT is crystal: every piece of the picture
                 inside the dark field that is paler than a quarter of the way from the
                 field's level to the crystal's, with the specks of dark a piece encloses
                 filled in. A quarter, because ice seen by light passing through it is dark
                 along its ridges: at half way five of this crystal's six arms come apart at
                 the thin part of the rib. WHERE its edge is: within EDGE px of that rough
                 outline, half way between the two levels, where a blurred edge is read
                 without pushing it outward.
  its centre     the point about which the outline, turned a sixth of a turn, best lies on
                 itself
  its arms       the direction about which the outline is its own mirror image; then for each
                 arm how far it reaches, how far it is turned from where six equal arms would
                 put it, and how much each half of it differs from the average half-arm
  the average    the twelve half-arms (six arms, two sides each) laid on one another: for each
  half-arm       place, the share of the twelve that have ice there. A grid in the arm's own
                 terms: along it in hundredths of its length, round it in degrees from its
                 axis. This is what the description is fitted to.
  the field      the dark disc's centre and radius: its edge is looked for in 360 directions,
                 at half way between field and card, and a circle put through the directions
                 that agree on one; and how far from that circle nine tenths of the edge lie

Lengths are in units of the arm's length or of the picture's width, so the picture's size does
not matter. Nothing here knows the description. Needs Pillow and NumPy.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHOTO = HERE / "reference" / "SIA-SIA2013-09114.jpg"
WORK = 1400             # every picture is read at this width
BLUR = 1.2              # px at that width: the grain of a print is not the crystal's outline
LEVEL = 0.25            # what is crystal: paler than this far from the field's level to its own
EDGE = 3                # px: nearer than this to the rough outline, the half-way level decides
PIECE = 0.003           # of the largest pale piece: anything smaller in the field is dust
SPECK = 0.002           # of the crystal's area: an enclosed dark patch smaller than this is ice
STEP_U, U_MAX = 0.01, 1.06      # the grid along the arm, in arm lengths
N_U, N_PHI = round(U_MAX / STEP_U), 30          # and round it: one cell a degree, 0 to 30
ARM_SPAN = 24.0         # degrees either side of an arm that say which way it points
TIP_SPAN = 3.0          # degrees either side of that direction in which its farthest ice is its tip


def components(mask, np):
    """Label the 4-connected pieces of a mask -> (labels, sizes); label 0 is not the mask."""
    h, w = mask.shape
    lab = np.zeros((h, w), np.int32)
    parent = [0]

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    prev = []
    for y in range(h):
        edge = np.diff(np.concatenate(([0], mask[y].astype(np.int8), [0])))
        cur, j = [], 0
        for s, e in zip(np.flatnonzero(edge == 1).tolist(), np.flatnonzero(edge == -1).tolist()):
            while j < len(prev) and prev[j][1] <= s:
                j += 1
            k, mine = j, 0
            while k < len(prev) and prev[k][0] < e:
                root = find(prev[k][2])
                if not mine:
                    mine = root
                elif root != mine:
                    parent[root] = mine
                k += 1
            if not mine:
                parent.append(len(parent))
                mine = len(parent) - 1
            cur.append((s, e, mine))
            lab[y, s:e] = mine
        prev = cur
    lab = np.array([find(i) for i in range(len(parent))], np.int32)[lab]
    return lab, np.bincount(lab.ravel())


def on_border(lab, np):
    return np.unique(np.concatenate((lab[0], lab[-1], lab[:, 0], lab[:, -1])))


def outline(gray, np):
    """-> (the crystal as a mask, the level of the field, the level of the crystal, the level
    its edge is read at). The field is the largest dark thing in the picture; the crystal is
    every pale piece lying in it, down to PIECE of the largest, with the specks of dark that
    a piece encloses filled in, and its edge put at half way between the two levels."""
    field, ice = float(np.percentile(gray, 2)), float(np.percentile(gray, 98))
    for _ in range(3):
        level = field + LEVEL * (ice - field)
        dark, sizes = components(gray < level, np)
        sizes[0] = 0
        disc = dark == int(sizes.argmax())
        ys, xs = np.nonzero(disc)
        pale, sizes = components(gray >= level, np)
        sizes[0] = 0
        sizes[on_border(pale, np)] = 0                  # the card, and whatever lies round it
        if not sizes.any():
            raise ValueError("no pale crystal inside a dark field")
        crystal = np.zeros_like(disc)
        for piece in np.flatnonzero(sizes >= PIECE * sizes.max()).tolist():
            py, px = np.nonzero(pale == piece)
            if xs.min() < px.mean() < xs.max() and ys.min() < py.mean() < ys.max():
                crystal |= pale == piece
        field, ice = float(np.median(gray[disc])), float(np.median(gray[crystal]))
    holes, sizes = components(~crystal, np)
    small = np.flatnonzero(sizes < SPECK * crystal.sum())
    small = small[~np.isin(small, on_border(holes, np))]
    crystal = crystal | np.isin(holes, small[small > 0])
    from PIL import Image, ImageFilter
    core = np.asarray(Image.fromarray(crystal.astype(np.uint8) * 255).filter(ImageFilter.MinFilter(2 * EDGE + 1))) > 0
    half = (field + ice) / 2
    return core | (crystal & (gray >= half)), field, ice, half


def sample(img, x, y, np):
    """Bilinear: the picture's value at points given as arrays of x and y."""
    h, w = img.shape
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
            + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def polar(img, centre, radii, degrees, np):
    """-> the picture's values on circles: one row a radius, one column an angle."""
    a = np.radians(np.asarray(degrees, float))[None, :]
    r = np.asarray(radii, float)[:, None]
    return sample(img, centre[0] + r * np.cos(a), centre[1] + r * np.sin(a), np)


def lowest(values, step):
    """-> where a sampled curve is lowest, by a parabola through its lowest point and the two
    beside it (the curve is taken to go round: its last sample is beside its first)."""
    n = len(values)
    i = min(range(n), key=lambda k: values[k])
    a, b, c = values[(i - 1) % n], values[i], values[(i + 1) % n]
    bend = a - 2 * b + c
    return (i + (0.5 * (a - c) / bend if bend > 0 else 0.0)) * step


def find_centre(mask, np):
    """-> the point about which the outline is most nearly its own image a sixth of a turn on,
    and how far the outline reaches from it."""
    ys, xs = np.nonzero(mask)
    c = [float(xs.mean()), float(ys.mean())]
    soft = mask.astype(float)
    reach = float(np.hypot(xs - c[0], ys - c[1]).max()) * 1.03
    radii = np.linspace(reach / 160, reach, 160)
    turn = np.arange(0.0, 360.0, 1.0)

    def apart(p):
        ring = polar(soft, p, radii, turn, np)
        return float((np.abs(ring - np.roll(ring, 60, axis=1)).mean(axis=1) * radii).sum() / radii.sum())

    best, step = apart(c), 8.0
    while step >= 0.05:
        moved = False
        for dx, dy in ((step, 0), (-step, 0), (0, step), (0, -step)):
            trial = [c[0] + dx, c[1] + dy]
            score = apart(trial)
            if score < best:
                best, c, moved = score, trial, True
        if not moved:
            step /= 2
    return c, reach, best


def mirror_axis(ring, step, span, np):
    """ring: values on circles, columns `step` degrees apart over a whole number of degrees
    that the pattern repeats in. -> the angle (degrees from column 0) about which the pattern
    is most nearly its own mirror image, comparing out to `span` degrees either side."""
    n, reach = ring.shape[1], round(span / step)
    apart = []
    for i in range(n):
        left = [(i - k) % n for k in range(1, reach + 1)]
        right = [(i + k) % n for k in range(1, reach + 1)]
        apart.append(float(np.abs(ring[:, left] - ring[:, right]).mean()))
    return apart


def measure(picture=PHOTO, halves=False) -> dict:
    """Everything above, for one picture (a path, or a PIL image). With `halves`, the twelve
    half-arms' own grids come back too, in the order of the arms, side +1 then -1."""
    import numpy as np
    from PIL import Image, ImageFilter
    im = picture if isinstance(picture, Image.Image) else Image.open(Path(picture))
    im = im.convert("L")
    im = im.resize((WORK, round(im.height * WORK / im.width)), Image.LANCZOS)
    gray = np.asarray(im.filter(ImageFilter.GaussianBlur(BLUR)), float) / 255.0
    h, w = gray.shape
    mask, field, ice, half = outline(gray, np)
    soft = mask.astype(float)
    centre, reach, sixfold = find_centre(mask, np)

    # ---- which way the arms point: the six arms laid on one another, then its mirror axis ----
    fine = 0.25
    radii = np.linspace(reach / 200, reach, 200)
    ring = polar(soft, centre, radii, np.arange(0.0, 360.0, fine), np)
    per = round(60 / fine)
    six = sum(np.roll(ring, -k * per, axis=1)[:, :per] for k in range(6)) / 6
    apart = mirror_axis(six, fine, 30.0 - fine, np)
    first = lowest(apart, fine)
    # the arms' axes and the lines half way between them are both mirror lines: the arms are
    # the ones that reach the rim
    tips = [float(six[150:, round(a / fine) % per].mean()) for a in (first, first + 30.0)]
    arm0 = (first if tips[0] >= tips[1] else first + 30.0) % 60.0

    # ---- each arm: where it points, how far it reaches ----
    arms = []
    span = np.arange(-30.0, 30.0, fine)
    far = np.arange(0.3 * reach, 1.05 * reach, 0.25)
    for k in range(6):
        sector = polar(soft, centre, radii, arm0 + 60.0 * k + span, np)
        n = len(span)
        scores = []
        for i in range(round((30.0 - 6.0) / fine), round((30.0 + 6.0) / fine) + 1):
            reach_k = min(round(ARM_SPAN / fine), i, n - 1 - i)
            left = [i - m for m in range(1, reach_k + 1)]
            right = [i + m for m in range(1, reach_k + 1)]
            scores.append(float(np.abs(sector[:, left] - sector[:, right]).mean()))
        i = min(range(len(scores)), key=lambda q: scores[q])
        a, b, c = scores[max(i - 1, 0)], scores[i], scores[min(i + 1, len(scores) - 1)]
        bend = a - 2 * b + c
        turned = -6.0 + (i + (0.5 * (a - c) / bend if bend > 0 and 0 < i < len(scores) - 1 else 0.0)) * fine
        fan = polar(soft, centre, far, arm0 + 60.0 * k + turned + np.arange(-TIP_SPAN, TIP_SPAN + 0.01, 0.125), np)
        inside = np.flatnonzero(fan.max(axis=1) >= 0.5)
        arms.append(dict(turned=turned, tip=float(far[inside[-1]]) if len(inside) else 0.0))
    length = sum(a["tip"] for a in arms) / 6

    # ---- the twelve half-arms on the arm's own grid, and their average ----
    sub = (1 / 6, 1 / 2, 5 / 6)
    u = np.array([(i + s) * STEP_U for i in range(N_U) for s in sub]) * length
    phi = np.array([j + s for j in range(N_PHI) for s in sub])

    def half_arm(k, side):
        cells = polar(soft, centre, u, arm0 + 60.0 * k + side * phi, np)
        return cells.reshape(N_U, 3, N_PHI, 3).mean(axis=(1, 3))

    halves_ = {(k, side): half_arm(k, side) for k in range(6) for side in (1, -1)}
    mean = sum(halves_.values()) / 12
    weight = ((np.arange(N_U) + 0.5) * STEP_U)[:, None] * np.ones((1, N_PHI))
    ice_area = float((mean * weight).sum())
    for k, arm in enumerate(arms):
        arm["tip"] = arm["tip"] / length
        arm["differs"] = [float((np.abs(halves_[(k, side)] - mean) * weight).sum() / ice_area)
                          for side in (1, -1)]

    # ---- the dark field: walk out from the crystal to half way between field and card ----
    edge = []
    walk = np.arange(1.08 * length, 0.75 * w, 0.5)
    rays = polar(gray, centre, walk, np.arange(0.0, 360.0, 1.0), np)
    card = float(np.percentile(gray[mask == 0], 90))
    for j in range(rays.shape[1]):
        out = np.flatnonzero(rays[:, j] >= (field + card) / 2)
        if len(out) and out[0] > 0:
            r = walk[out[0]]
            a = math.radians(j)
            if 2 < centre[0] + r * math.cos(a) < w - 3 and 2 < centre[1] + r * math.sin(a) < h - 3:
                edge.append((centre[0] + r * math.cos(a), centre[1] + r * math.sin(a)))
    disc, found = None, list(edge)
    for _ in range(4):                      # a circle through the edge, the strays dropped
        if len(edge) < 30:
            break
        disc = fit_circle(edge)
        off = [abs(math.hypot(x - disc[0], y - disc[1]) - disc[2]) for x, y in edge]
        keep = sorted(off)[int(0.8 * len(off))]
        edge = [p for p, o in zip(edge, off) if o <= max(keep, 1.0)]
    if disc is not None:                    # how round the field is: where nine tenths of its edge lie
        off = sorted(abs(math.hypot(x - disc[0], y - disc[1]) - disc[2]) for x, y in found)
        ragged = off[int(0.9 * (len(off) - 1))] / length

    return dict(
        width=w, height=h,
        centre=[(centre[0] + 0.5) / w, (centre[1] + 0.5) / w],     # a pixel's middle is half a pixel in
        arm_length=float(length / w),
        arm_direction_deg=float(arm0),
        sixfold_mismatch=sixfold,
        arms=[dict(turned_deg=float(a["turned"]), tip=float(a["tip"]), differs=a["differs"]) for a in arms],
        average=[[round(float(v), 4) for v in row] for row in mean],
        along=[round(float(v), 4) for v in mean.mean(axis=1)],
        ice_share=ice_area * STEP_U * math.radians(1.0) * 12 / math.pi,
        field=None if disc is None else dict(offset=[float((disc[0] - centre[0]) / length),
                                                     float((disc[1] - centre[1]) / length)],
                                             radius=float(disc[2] / length), rays=len(edge),
                                             found=len(found), ragged=float(ragged)),
        levels=dict(field=field, crystal=ice, card=card, edge_at=half),
        **({"halves": [[[round(float(v), 4) for v in row] for row in halves_[(k, side)]]
                       for k in range(6) for side in (1, -1)]} if halves else {}),
    )


def fit_circle(pts):
    """Algebraic least squares: x^2 + y^2 + a x + b y + c = 0 -> (cx, cy, r)."""
    n = len(pts)
    sx = sum(p[0] for p in pts); sy = sum(p[1] for p in pts)
    sxx = sum(p[0] ** 2 for p in pts); syy = sum(p[1] ** 2 for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    z = [p[0] ** 2 + p[1] ** 2 for p in pts]
    sxz = sum(p[0] * q for p, q in zip(pts, z)); syz = sum(p[1] * q for p, q in zip(pts, z))
    m = [[sxx, sxy, sx, -sxz], [sxy, syy, sy, -syz], [sx, sy, n, -sum(z)]]
    for i in range(3):
        piv = max(range(i, 3), key=lambda r: abs(m[r][i]))
        m[i], m[piv] = m[piv], m[i]
        for r in range(3):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [a - f * b for a, b in zip(m[r], m[i])]
    a, b, c = (m[i][3] / m[i][i] for i in range(3))
    return -a / 2, -b / 2, math.sqrt(a * a / 4 + b * b / 4 - c)


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    save = None
    if "--save" in args:
        save = Path(args.pop(args.index("--save") + 1))
        args.remove("--save")
    try:
        got = measure(args[0] if args else PHOTO)
    except ImportError as e:
        print(f"measure: NOT MEASURED: {e}. It needs Pillow and NumPy.", file=sys.stderr)
        return 2
    print(f"centre            {got['centre'][0]:.4f}, {got['centre'][1]:.4f} of the width")
    print(f"arm length        {got['arm_length']:.4f} of the width")
    print(f"an arm points     {got['arm_direction_deg']:.2f} degrees clockwise from the picture's right")
    for k, arm in enumerate(got["arms"]):
        print(f"  arm {k + 1}: reaches {arm['tip']:.3f} of the average, turned {arm['turned_deg']:+.2f} degrees, "
              f"its halves differ from the average half-arm on {100 * arm['differs'][0]:.1f} and "
              f"{100 * arm['differs'][1]:.1f} % of the ice")
    if got["field"]:
        f = got["field"]
        print(f"dark field        radius {f['radius']:.3f} arm lengths, centre {f['offset'][0]:+.3f}, "
              f"{f['offset'][1]:+.3f} from the crystal's")
    print("levels            field {field:.3f}  crystal {crystal:.3f}  card {card:.3f}".format(**got["levels"]))
    if save:
        save.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
        print(f"saved {save}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
