#!/usr/bin/env python3
"""measure.py -- what a picture of this scene shows, measured the same way whoever made it.

Measures, in the photograph (reference/AS08-14-2383.jpg, NASA's 3000 x 3000 scan of the film
frame) or in a render of the scene from either builder:

  the Earth      centre and radius of its disc, from the sunlit limb
  its phase      which way the Sun lies and how far round the terminator sits
  the horizon    a straight line through the lunar limb, and how far it bows from that line

The numbers are fractions of the frame's width, so they do not depend on the picture's size.
Nothing here knows the model: fit.py turns the photograph's numbers into the camera, and
report.py sets photograph, model and renders side by side. Needs Pillow.

    python examples/earthrise/measure.py [IMAGE] [--lit LEVEL] [--save FILE.json]

The sunlit edge of the Earth is where the picture passes LEVEL (of 255). In a render the limb
is sharp and the disc does not depend on the level. In the photograph it does: NASA's copy is
an 8-bit picture made to be looked at, level 40 in it is about a hundredth of the brightness
of the disc, and the film has a faint glow of that strength round the Earth. The radius read
here is 1.2 % too large for that reason; limb.py reads the edge on the film's own scan, and
fit.py takes the radius from there. The terminator is a gradual fade in any picture, so the
phase depends on the level too: a higher level calls more of the twilight dark. --lit shows
by how much.
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHOTO = HERE / "reference" / "AS08-14-2383.jpg"
WORK = 1500            # the photo is measured at this width
LIT = 40               # of 255: a pixel of the Earth counts as sunlit above this
GROUND = 28            # of 255: a pixel counts as lunar surface above this


def fit_circle(pts):
    """Algebraic least squares: x^2 + y^2 + a x + b y + c = 0."""
    n = len(pts)
    sx = sum(p[0] for p in pts); sy = sum(p[1] for p in pts)
    sxx = sum(p[0] ** 2 for p in pts); syy = sum(p[1] ** 2 for p in pts)
    sxy = sum(p[0] * p[1] for p in pts)
    z = [p[0] ** 2 + p[1] ** 2 for p in pts]
    sxz = sum(p[0] * w for p, w in zip(pts, z)); syz = sum(p[1] * w for p, w in zip(pts, z))
    sz = sum(z)
    m = [[sxx, sxy, sx, -sxz], [sxy, syy, sy, -syz], [sx, sy, n, -sz]]
    for i in range(3):                               # Gauss-Jordan on the 3 x 4 system
        piv = max(range(i, 3), key=lambda r: abs(m[r][i]))
        m[i], m[piv] = m[piv], m[i]
        for r in range(3):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [a - f * b for a, b in zip(m[r], m[i])]
    a, b, c = (m[i][3] / m[i][i] for i in range(3))
    return -a / 2, -b / 2, math.sqrt(a * a / 4 + b * b / 4 - c)


def measure(photo=PHOTO, lit_level=LIT) -> dict:
    from PIL import Image
    photo = Path(photo)
    im = Image.open(photo).convert("L")
    scale = im.width / WORK
    im = im.resize((WORK, round(im.height / scale)), Image.LANCZOS)
    w, h = im.size

    # ---- the horizon: the first row of ground in each column, below the Earth ----
    lit = im.point(lambda v: 255 if v > lit_level else 0)
    horizon = []
    for x in range(10, w - 10, 6):                   # up from the bottom edge until the sky:
        column = im.crop((x, 0, x + 1, h)).tobytes()         # one byte to a pixel
        y, dark = h - 1, 0
        while y > 0 and dark < 8:                    # eight dark pixels in a row is sky,
            dark = dark + 1 if column[y] <= GROUND else 0    # fewer is a shadow in a crater
            y -= 1
        horizon.append((x + 0.5, y + dark + 1.0))
    top_of_ground = min(p[1] for p in horizon)
    earth_box = lit.crop((0, 0, w, int(top_of_ground) - 20)).getbbox()
    n = len(horizon)
    mx = sum(p[0] for p in horizon) / n; my = sum(p[1] for p in horizon) / n
    slope = (sum((p[0] - mx) * (p[1] - my) for p in horizon)
             / sum((p[0] - mx) ** 2 for p in horizon))
    off = [p[1] - (my + slope * (p[0] - mx)) for p in horizon]
    # how far the middle third rises above the line through the outer thirds: the bow
    third = n // 3
    bow = (statistics.mean(off[:third] + off[-third:]) - statistics.mean(off[third:-third]))

    # ---- the Earth: the edge of the sunlit region, row by row and column by column ----
    x0, y0, x1, y1 = earth_box
    edge = []
    for y in range(y0, y1):
        box = lit.crop((x0, y, x1, y + 1)).getbbox()
        if box:
            edge += [(x0 + box[0] + 0.0, y + 0.5), (x0 + box[2] - 0.0, y + 0.5)]
    for x in range(x0, x1):
        box = lit.crop((x, y0, x + 1, y1)).getbbox()
        if box:
            edge += [(x + 0.5, y0 + box[1] + 0.0), (x + 0.5, y0 + box[3] - 0.0)]
    cx, cy, r = fit_circle(edge)
    gx = sum(p[0] for p in edge) / len(edge); gy = sum(p[1] for p in edge) / len(edge)
    psi = math.atan2(gy - cy, gx - cx)               # toward the Sun, first guess
    best = None
    for _ in range(3):                               # the limb is the edge on the Sun's side
        limb = [p for p in edge if math.cos(math.atan2(p[1] - cy, p[0] - cx) - psi) > 0.25]
        cx, cy, r = fit_circle(limb)
        best = None
        for k in range(-160, 161):                   # the Sun's direction, to a quarter degree
            q_psi = psi + math.radians(k / 4)
            qs = []
            for px, py in edge:
                u = -((px - cx) * math.cos(q_psi) + (py - cy) * math.sin(q_psi))
                v = -(px - cx) * math.sin(q_psi) + (py - cy) * math.cos(q_psi)
                if u > 0.08 * r and abs(v) < 0.75 * r:
                    qs.append(u / math.sqrt(r * r - v * v))
            if len(qs) < 20:
                continue
            spread = statistics.pstdev(qs)
            if best is None or spread < best[0]:
                best = (spread, q_psi, statistics.median(qs), len(qs))
        psi = best[1]
    spread, psi, q, n_term = best
    limb_error = statistics.pstdev([math.hypot(p[0] - cx, p[1] - cy) - r for p in limb])

    hx = cx
    hy = my + slope * (hx - mx)
    gap = (hy - cy) * math.cos(math.atan(slope))     # Earth's centre above the horizon line
    return dict(
        photo=photo.name, measured_at_width=w, lit_level=lit_level,
        earth_centre=[cx / w, cy / w], earth_radius=r / w,
        limb_scatter=limb_error / w, limb_points=len(limb),
        sun_direction_deg=math.degrees(math.atan2(-math.sin(psi), math.cos(psi))),
        terminator_ratio=q, terminator_scatter=spread, terminator_points=n_term,
        lit_fraction=(1 + q) / 2, phase_angle_deg=math.degrees(math.acos(max(-1, min(1, q)))),
        horizon_at_centre=[0.5, (my + slope * (w / 2 - mx)) / w],
        horizon_tilt_deg=math.degrees(math.atan(slope)),
        horizon_roughness=statistics.pstdev(off) / w, horizon_bow=bow / w,
        earth_above_horizon=gap / w, earth_above_horizon_in_radii=gap / r)


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("image", nargs="?", default=str(PHOTO))
    ap.add_argument("--lit", type=int, default=LIT)
    ap.add_argument("--save", help="write the numbers to this JSON file")
    a = ap.parse_args(argv)
    if not Path(a.image).is_file():
        print(f"measure: no such picture: {a.image}", file=sys.stderr)
        return 2
    try:
        got = measure(a.image, a.lit)
    except ImportError:
        print("measure: NOT MEASURED: needs Pillow (pip install pillow)", file=sys.stderr)
        return 2
    text = json.dumps(got, indent=2) + "\n"
    if a.save:
        Path(a.save).write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
