#!/usr/bin/env python3
"""limb.py -- where the Earth's edge is, on the film itself.

measure.py reads NASA's 3000 x 3000 copy of the photograph, an 8-bit picture made to be looked
at. In such a picture a dark grey is a hundredth or two of the brightest value on the film, and
round the sunlit Earth the film has a faint glow of about that strength: so the level at which
measure.py calls the Earth lit lies out in the glow, not on the edge. A render has no glow, and
the same level read on a render is the edge. This reads the edge on the 16-bit scan of the
film, where the scan is half as bright as the disc behind it, and says how far out the copy
puts it.

    python examples/earthrise/limb.py ROWS [--save examples/earthrise/reference/limb.json]

ROWS is rows 6100 to 8449 of that scan (reference/README.md). The scan is an uncompressed TIFF
with one row to a strip, so a block of rows is a range of bytes, 200 MB of the 1.36 GB:

    curl -r 518421113-718091212 -o ROWS https://tothemoon.im-ldi.com/data_a70/AS08/raw/AS08-14-2383.tif

The same rows cross the Moon's horizon, which has no air; it is read here beside the Earth's
edge. Nothing here knows the model: fit.py takes the Earth's radius from what this writes.
Needs numpy, and Pillow to read NASA's copy.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCAN_URL = "https://tothemoon.im-ldi.com/data_a70/AS08/raw/AS08-14-2383.tif"
WIDTH = 14161                  # px across the film in the scan
FIRST_ROW, ROWS = 6100, 2350   # the block of rows read here, of the scan's 16021
ROW_ZERO = 128513              # the byte at which the scan's first row starts
CEILING = 65520                # the scan's highest value: bare light through a perforation
ARC = 0.25                     # the edge is read where cos(angle from the sunward side) exceeds
                               # this: the arc measure.py fits its circle to
ARCS = (0.0, 0.5, 0.7)         # other arcs, to see how much the circle depends on the one chosen
SHARES = (0.9, 0.75, 0.5, 0.25, 0.1, 0.05, 0.02, 0.01)
COPY_LEVELS = (12, 40, 90)     # of 255: the levels report.py reads NASA's copy at


def byte_range(first=FIRST_ROW, rows=ROWS):
    return ROW_ZERO + first * WIDTH * 6, ROW_ZERO + (first + rows) * WIDTH * 6 - 1


def open_rows(path):
    """The block of rows as an array: rows x 14161 x 3 colours, 16 bits each."""
    import numpy as np
    size = Path(path).stat().st_size
    if size != ROWS * WIDTH * 6:
        raise ValueError(f"{path} is {size:,} bytes; rows {FIRST_ROW} to {FIRST_ROW + ROWS - 1} "
                         f"of the scan are {ROWS * WIDTH * 6:,}")
    return np.memmap(path, dtype="<u2", mode="r", shape=(ROWS, WIDTH, 3))


def along(a, xs, ys):
    """Values of a 2-D array at fractional places, between the four pixels round each."""
    import numpy as np
    x0, y0 = np.floor(xs).astype(int), np.floor(ys).astype(int)
    fx, fy = xs - x0, ys - y0
    return ((a[y0, x0] * (1 - fx) + a[y0, x0 + 1] * fx) * (1 - fy)
            + (a[y0 + 1, x0] * (1 - fx) + a[y0 + 1, x0 + 1] * fx) * fy)


def circle(pts):
    """Least-squares circle through an n x 2 array -> (cx, cy, r)."""
    import numpy as np
    x, y = pts[:, 0], pts[:, 1]
    a, b, c = np.linalg.lstsq(np.c_[x, y, np.ones(len(x))], -(x * x + y * y), rcond=None)[0]
    return -a / 2, -b / 2, math.sqrt(a * a / 4 + b * b / 4 - c)


def crossing(values, t, level):
    """Where a ray's values fall through a level going outward -> t, the crossing nearest
    t = 0, or None."""
    import numpy as np
    k = np.nonzero((values[:-1] > level) & (values[1:] <= level))[0]
    if len(k) == 0:
        return None
    k = k[np.argmin(np.abs(t[k]))]
    return t[k] + (values[k] - level) / (values[k] - values[k + 1]) * (t[k + 1] - t[k])


def first_guess(a, columns=(0.30, 0.65), step=8):
    """The bright thing in the sky between the perforations and the Moon -> its rough centre and
    radius, and the direction of its sunlit side (radians, y down)."""
    import numpy as np
    x0, x1 = (int(share * a.shape[1]) for share in columns)
    small = np.asarray(a[::step, x0:x1:step], dtype=np.float32).sum(axis=2)
    lit = small > 0.25 * np.percentile(small, 99.5)
    ys, xs = np.nonzero(lit)
    pts = []
    for y in range(ys.min(), ys.max() + 1):                 # the lit region's own edge, by rows
        row = np.nonzero(lit[y])[0]
        if len(row):
            pts += [(row[0], y + 0.5), (row[-1] + 1.0, y + 0.5)]
    for x in range(xs.min(), xs.max() + 1):                 # and by columns
        col = np.nonzero(lit[:, x])[0]
        if len(col):
            pts += [(x + 0.5, col[0]), (x + 0.5, col[-1] + 1.0)]
    pts = np.array(pts, dtype=float)
    cx, cy, r = circle(pts)
    sunward = math.atan2(ys.mean() + 0.5 - cy, xs.mean() + 0.5 - cx)
    for _ in range(4):                                      # the limb is the edge on the Sun's side
        keep = np.cos(np.arctan2(pts[:, 1] - cy, pts[:, 0] - cx) - sunward) > ARC
        cx, cy, r = circle(pts[keep])
        sunward = math.atan2(ys.mean() + 0.5 - cy, xs.mean() + 0.5 - cx)
    return x0 + cx * step, cy * step, r * step, sunward


def rays(a, cx, cy, r, sunward, arc=ARC, every=0.5):
    """The scan along rays across the sunlit edge -> (angles, t, values): t is px outward from
    the circle, values is colours x rays x places."""
    import numpy as np
    half = math.degrees(math.acos(arc))
    angles = sunward + np.radians(np.arange(-half + every / 2, half, every))
    t = np.arange(-0.143 * r, 0.143 * r, 0.25)
    xs = cx + np.outer(np.cos(angles), r + t)
    ys = cy + np.outer(np.sin(angles), r + t)
    x0, y0 = int(xs.min()) - 2, int(ys.min()) - 2
    block = np.asarray(a[y0:int(ys.max()) + 3, x0:int(xs.max()) + 3], dtype=np.float32)
    return angles, t, np.stack([along(block[:, :, c], xs - x0, ys - y0) for c in range(3)])


def levels(values, t, r):
    """A ray, or rays: the sky beyond the edge and the disc behind it -> (sky, disc)."""
    import numpy as np
    sky = np.median(values[..., t > 0.119 * r], axis=-1)
    disc = np.median(values[..., (t > -0.071 * r) & (t < -0.036 * r)], axis=-1)
    return sky, disc


def share_at(values, t, r, share):
    """Where a ray passes a share of the way from sky to disc -> px outward of the circle."""
    sky, disc = levels(values, t, r)
    return crossing(values, t, sky + share * (disc - sky))


def fitted(a, cx, cy, r, sunward, arc=ARC, share=0.5):
    """The circle through the points where each ray passes a share of the way from sky to
    disc, the three colours added -> (cx, cy, r, the points)."""
    import numpy as np
    for _ in range(5):
        angles, t, values = rays(a, cx, cy, r, sunward, arc)
        white = values.sum(axis=0)
        pts = []
        for i, angle in enumerate(angles):
            out = share_at(white[i], t, r, share)
            if out is not None:
                pts.append((cx + (r + out) * math.cos(angle), cy + (r + out) * math.sin(angle)))
        pts = np.array(pts)
        cx, cy, r = circle(pts)
    return cx, cy, r, pts


def earth(a, say=print):
    """The Earth's edge at half the scan's value -> a dict, lengths in the scan's px."""
    import numpy as np
    guess = first_guess(a)
    sunward = guess[3]
    cx, cy, r, pts = fitted(a, *guess)
    scatter = float(np.std(np.hypot(pts[:, 0] - cx, pts[:, 1] - cy) - r))
    by_arc = {f"{math.degrees(math.acos(arc)):.0f}": float(fitted(a, *guess, arc=arc)[2]) for arc in ARCS}
    angles, t, values = rays(a, cx, cy, r, sunward)
    white = values.sum(axis=0)
    middle = np.median(white, axis=0)                       # the usual ray, the colours added
    by_share = {f"{share:g}": float(share_at(middle, t, r, share)) for share in SHARES}
    names = ("red", "green", "blue")
    by_colour = {name: float(share_at(np.median(values[c], axis=0), t, r, 0.5))
                 for c, name in enumerate(names)}
    fall = {name: float(share_at(np.median(values[c], axis=0), t, r, 0.1)
                        - share_at(np.median(values[c], axis=0), t, r, 0.9))
            for c, name in enumerate(names)}
    inside = {name: float(np.median(levels(values[c], t, r)[1])) for c, name in enumerate(names)}
    blue = levels(values[2], t, r)[1]
    by_direction = []
    parts = np.array_split(np.arange(len(angles)), 6)
    for part in parts:
        at = math.degrees(float(np.mean(angles[part])) - sunward)
        by_direction.append([round(at, 1), float(share_at(np.median(white[part], axis=0), t, r, 0.5))])
    say(f"the Earth's edge at half the scan's value: a circle of radius {r:.2f} px about "
        f"({cx:.1f}, {cy + FIRST_ROW:.1f}), from {len(pts)} rays {scatter:.1f} px apart")
    say("   the usual ray passes " + ", ".join(f"{100 * float(k):g} % at {v:+.1f}" for k, v in by_share.items())
        + " px")
    say("   by colour: " + ", ".join(f"{name} {v:+.2f}" for name, v in by_colour.items())
        + " px; by direction: " + ", ".join(f"{v:+.1f}" for _, v in by_direction) + " px")
    say("   fitted to an arc of " + ", ".join(f"+-{k} degrees {v:.2f}" for k, v in by_arc.items())
        + f" px; +-{math.degrees(math.acos(ARC)):.0f} is the arc used")
    sky, disc = levels(middle, t, r)
    return dict(
        centre=[float(cx), float(cy + FIRST_ROW)], radius_px=float(r), rays=len(pts),
        scatter_px=scatter, sunward_deg=math.degrees(sunward) % 360,
        radius_px_by_half_arc_deg=by_arc,
        px_outward_by_share_of_the_way_from_sky_to_disc=by_share,
        fall_from_90_to_10_percent_px=dict(fall, all=by_share["0.1"] - by_share["0.9"]),
        half_by_colour_px=by_colour, half_by_direction_px=by_direction,
        disc_value=inside, blue_rays_within_2_percent_of_the_ceiling=float(np.mean(blue > 0.98 * CEILING)),
        ), (t, (middle - sky) / (disc - sky))


def moon(a, cx, cy, r, say=print):
    """The Moon's horizon in the same rows, 2.7 to 4.3 Earth radii right of the Earth: how fast
    the scan falls across an edge that has no air, and how far apart the colours put it."""
    import numpy as np
    x0, x1 = int(cx + 2.7 * r), min(int(cx + 4.3 * r), a.shape[1] - 1)
    block = np.asarray(a[:, x0:x1], dtype=np.float32)
    white = block.sum(axis=2)
    near, far, back = int(0.036 * r), int(0.071 * r), int(0.107 * r)
    names = ("red", "green", "blue")
    edges, falls = {n: [] for n in names}, {n: [] for n in names}
    for y in range(0, block.shape[0], 2):
        row = white[y]
        sky = np.median(row[:back])
        ground = np.nonzero(row > sky + 0.25 * (np.percentile(row, 90) - sky))[0]
        if len(ground) == 0 or not back < ground[0] < len(row) - far - 1:
            continue
        at = ground[0]
        if np.median(row[at + near:at + far]) < 20 * sky:
            continue
        here = {}
        for c, name in enumerate(names):
            v = block[y, :, c]
            dark, lit = np.median(v[at - back:at - near]), np.median(v[at + near:at + far])
            part = (v[at - near - 5:at + near + 5] - dark) / (lit - dark)

            def first(share):
                k = int(np.nonzero(part > share)[0][0])
                return k - 1 + (share - part[k - 1]) / (part[k] - part[k - 1])
            try:
                here[name] = (first(0.5), first(0.9) - first(0.1))
            except (IndexError, ZeroDivisionError):
                break
        else:
            for name in names:
                edges[name].append(here[name][0])
                falls[name].append(here[name][1])
    rows = len(edges["green"])
    if rows < 20:
        raise ValueError(f"the Moon's horizon was found in {rows} rows only")
    out = dict(rows=rows, columns=[x0, x1],
               fall_from_10_to_90_percent_px={n: float(np.median(falls[n])) for n in names},
               red_minus_green_px=float(np.median(np.subtract(edges["red"], edges["green"]))),
               blue_minus_green_px=float(np.median(np.subtract(edges["blue"], edges["green"]))))
    say(f"the Moon's horizon in {rows} of the same rows: it rises from 10 to 90 % over "
        + ", ".join(f"{v:.1f} px in {n}" for n, v in out["fall_from_10_to_90_percent_px"].items())
        + f"; red's edge is {out['red_minus_green_px']:+.2f} px from green's, blue's "
          f"{out['blue_minus_green_px']:+.2f}")
    return out


def copy(radius_px, pixel_mm, profile, say=print):
    """NASA's copy, read as measure.py reads it at several levels -> where each reading falls on
    the scan, and how bright the scan is there."""
    import numpy as np

    import measure
    film = json.loads((HERE / "reference" / "frame.json").read_text())["copy"]["width_mm"]
    t, share = profile
    out = {}
    for level in COPY_LEVELS:
        radius = measure.measure(lit_level=level)["earth_radius"]
        px = radius * film / pixel_mm
        there = float(np.interp(px - radius_px, t, share))
        out[str(level)] = dict(earth_radius=radius, scan_px=px, beyond_the_edge_px=px - radius_px,
                               share_of_the_discs_value_there=there)
        say(f"   NASA's copy read at level {level} of 255 has the edge at {px:.1f} px, {px - radius_px:+.1f} "
            f"({100 * (px / radius_px - 1):+.1f} %): the scan there is at {100 * there:.1f} % of the disc")
    return out


def read(path, say=print) -> dict:
    import frame
    a = open_rows(path)
    pixel_mm = 10 * 2 / sum(frame.RAW_PER_CM)
    got, profile = earth(a, say)
    r = got["radius_px"]
    film = json.loads((HERE / "reference" / "frame.json").read_text())["copy"]["width_mm"]
    say(f"   that is {r * pixel_mm:.4f} mm of film, {r * pixel_mm / film:.6f} of the width of NASA's copy")
    first, last = byte_range()
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 24), b""):
            digest.update(chunk)
    return dict(
        scan=dict(source=SCAN_URL, rows=[FIRST_ROW, FIRST_ROW + ROWS - 1], bytes=[first, last],
                  sha256=digest.hexdigest(), pixel_mm=pixel_mm),
        earth=dict(got, radius_mm=r * pixel_mm),
        earth_radius_of_the_copys_width=r * pixel_mm / film,
        nasas_copy=copy(r, pixel_mm, profile, say),
        moon=moon(a, got["centre"][0], got["centre"][1] - FIRST_ROW, r, say))


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("rows", help="rows 6100 to 8449 of the raw scan (see the top of this file)")
    ap.add_argument("--save", help="write the numbers to this JSON file")
    a = ap.parse_args(argv)
    if not Path(a.rows).is_file():
        print(f"limb: no such file: {a.rows}", file=sys.stderr)
        return 2
    try:
        got = read(a.rows)
    except ImportError as e:
        print(f"limb: NOT MEASURED: needs numpy and Pillow ({e})", file=sys.stderr)
        return 2
    except ValueError as e:
        print(f"limb: NOT MEASURED: {e}", file=sys.stderr)
        return 2
    if a.save:
        Path(a.save).write_text(json.dumps(got, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
