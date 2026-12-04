#!/usr/bin/env python3
"""frame.py -- how much of the film frame NASA's copy shows, and what the record makes of it.

fit.py gives the camera a field of view from the photograph alone. The record gives one too:
NASA's frame index says which lens was on the camera, and a lens and a width of film make an
angle. This measures the width of film, on a scan of the whole strip:

  the scan's pixel   checked against the film's own perforations, which are a ruler
  the frame          its two edges along the film, where the lunar surface runs up to them
  NASA's copy        laid on the scan, Earth on Earth, at the scale and turn that put its lunar
                     horizon on the scan's: so how many millimetres of film the copy is wide
  the Earth's edge   its radius in NASA's copy read four ways, and the field of view fit.py
                     would have found from each: how closely the photograph can pin the lens

    python examples/earthrise/frame.py STRIP.png [--save FILE.json]

STRIP.png is the quarter-size copy of the raw scan of this frame made for NASA's Johnson Space
Center and Arizona State University, with the perforations and the neighbouring frames in it:
https://tothemoon.im-ldi.com/data_a70/AS08/extra/AS08-14-2383.med.png (11.8 MB, not kept in
this repository). Needs numpy and Pillow. Nothing here is fitted to the scene.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PHOTO = HERE / "reference" / "AS08-14-2383.jpg"
MEASURED = HERE / "reference" / "measured.json"
STRIP_URL = "https://tothemoon.im-ldi.com/data_a70/AS08/extra/AS08-14-2383.med.png"

# From the header of the raw scan itself (.../data_a70/AS08/raw/AS08-14-2383.tif, 1.36 GB; its
# first 128 KB hold the tags), read on 2026-12-03: its size, and its pixels per centimetre
# across the film and along it.
RAW_PIXELS = (14161, 16021)
RAW_PER_CM = (2117742866 / 1048575, 2117832681 / 1048575)

LENS = 250.0                   # mm: NASA SP-201, table A-IV, frame AS8-14-2383
PITCH = 0.1870 * 25.4          # mm between perforations of 70 mm film (SMPTE ST 119)
HOLES = ((0.030, 0.055), (0.935, 0.955))     # the two rows of perforations, as shares of the width


def grey(path):
    import numpy as np
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    return np.asarray(Image.open(path).convert("L"), dtype=np.float32)


def crossings(line, level):
    """Where a profile rises and falls through a level, between samples: -> [(up, down)]."""
    import numpy as np
    lit = line > level
    out, start = [], None
    for i in np.nonzero(np.diff(lit.astype(int)))[0]:
        at = i + (level - line[i]) / (line[i + 1] - line[i])
        if lit[i + 1]:
            start = at
        elif start is not None:
            out.append((start, at))
            start = None
    return out


def perforations(strip):
    """-> the spacing of the perforations in each row, in scan pixels, and how even it is."""
    import numpy as np
    h, w = strip.shape
    out = []
    for lo, hi in HOLES:
        line = strip[:, int(lo * w):int(hi * w)].mean(axis=1)
        holes = crossings(line, 0.5 * np.percentile(line, 95))
        centres = np.array([(a + b) / 2 for a, b in holes])
        n = np.arange(len(centres))
        pitch, first = np.polyfit(n, centres, 1)
        out.append(dict(holes=len(centres), pitch_px=float(pitch),
                        scatter_px=float(np.std(centres - (pitch * n + first)))))
    return out


def frame_edges(turned):
    """The frame in the scan turned Moon-down: -> (left, right, bottom), in its pixels."""
    import numpy as np
    h, w = turned.shape
    rows = turned[:, w // 3:2 * w // 3].mean(axis=1)
    top, bottom = max(crossings(rows, 0.5 * np.percentile(rows, 95)), key=lambda r: r[1] - r[0])
    band = turned[int(top + 0.5 * (bottom - top)):int(bottom - 0.04 * (bottom - top))]
    left, right = [], []
    for part in np.array_split(band, 5):                 # the edges are straight: five readings
        cols = part.mean(axis=0)
        a, b = max(crossings(cols, 0.5 * np.percentile(cols, 95)), key=lambda r: r[1] - r[0])
        left.append(a)
        right.append(b)
    return float(np.mean(left)), float(np.mean(right)), float(bottom), float(np.std(np.subtract(right, left)))


def circle(pts):
    import numpy as np
    x, y = pts[:, 0], pts[:, 1]
    a, b, c = np.linalg.lstsq(np.c_[x, y, np.ones(len(x))], -(x * x + y * y), rcond=None)[0]
    return -a / 2, -b / 2, math.sqrt(a * a / 4 + b * b / 4 - c)


def along(a, x, y):
    """The picture at points between pixels."""
    import numpy as np
    x0 = np.clip(np.floor(x).astype(int), 0, a.shape[1] - 2)
    y0 = np.clip(np.floor(y).astype(int), 0, a.shape[0] - 2)
    fx, fy = x - x0, y - y0
    return ((a[y0, x0] * (1 - fx) + a[y0, x0 + 1] * fx) * (1 - fy)
            + (a[y0 + 1, x0] * (1 - fx) + a[y0 + 1, x0 + 1] * fx) * fy)


def limb_rays(a, cx, cy, r):
    """Brightness along rays across the sunlit limb: -> distances, [(angle, brightness)]."""
    import numpy as np
    t = np.arange(0.88 * r, 1.12 * r, r / 2000)
    rays = []
    for ang in np.radians(np.arange(0, 360, 0.25)):
        v = along(a, cx + t * math.cos(ang), cy + t * math.sin(ang))
        inside, outside = v[(t > 0.90 * r) & (t < 0.97 * r)].mean(), v[t > 1.08 * r].mean()
        if inside > 6 * max(outside, 1.0) and inside > 40:
            rays.append((ang, v, 0.5 * (inside + outside)))
    return t, rays


def edge(a, cx, cy, r, how="half"):
    """The Earth's disc from its sunlit limb. The edge of each ray is read one of three ways:
    'half', half way from the brightness of the disc inside it (0.90 to 0.97 of the radius) to
    the sky's; 'steepest', where the brightness falls fastest; or a level of 255 it passes."""
    import numpy as np
    for _ in range(4):
        t, rays = limb_rays(a, cx, cy, r)
        dt, pts = t[1] - t[0], []
        for ang, v, half in rays:
            k = max(3, int(0.002 * r / dt))
            smooth = np.convolve(v, np.ones(k) / k, mode="same")
            if how == "steepest":
                lo, hi = int(np.searchsorted(t, 0.95 * r)), int(np.searchsorted(t, 1.07 * r))
                at = t[lo + int(np.argmin(np.gradient(smooth)[lo:hi]))]
            else:
                level = half if how == "half" else float(how)
                falls = np.nonzero((smooth[:-1] >= level) & (smooth[1:] < level))[0]
                if not len(falls):
                    continue
                i = falls[-1]                                # the outermost
                at = t[i] + dt * (smooth[i] - level) / (smooth[i] - smooth[i + 1])
            pts.append((cx + at * math.cos(ang), cy + at * math.sin(ang)))
        pts = np.array(pts)
        for _ in range(3):                # a ray that met the terminator first is not the limb
            new = circle(pts)
            off = np.abs(np.hypot(pts[:, 0] - new[0], pts[:, 1] - new[1]) - new[2])
            pts = pts[off <= 4 * np.median(off) + 0.002 * new[2]]
        if how != "half":                 # the rays stay where the half-brightness disc put them
            return new
        cx, cy, r = new
    return cx, cy, r


def find_earth(a):
    """The bright thing in the sky: -> centre and radius, the edge at half its brightness."""
    import numpy as np
    sky = a[:int(0.62 * a.shape[0])]
    ys, xs = np.nonzero(sky > 0.25 * np.percentile(sky[sky > 0.2 * sky.max()], 50))
    r = 0.5 * max(np.percentile(xs, 99.5) - np.percentile(xs, 0.5),
                  np.percentile(ys, 99.5) - np.percentile(ys, 0.5))
    return edge(a, float(np.median(xs)), float(np.median(ys)), r)


def horizon(a, x0, x1, step, top, bottom):
    """The first ground in each column: half way from the sky's level to the ground's."""
    import numpy as np
    out, top, bottom = [], int(top), int(bottom)
    for x in np.arange(x0, x1, step):
        col = a[top:bottom, int(x):int(x) + max(1, int(step // 2))].mean(axis=1)
        k = max(3, len(col) // 600)
        col = np.convolve(col, np.ones(k) / k, mode="same")
        sky, ground = np.percentile(col[:len(col) // 8], 50), np.percentile(col[len(col) * 3 // 4:], 50)
        half = sky + 0.5 * (ground - sky)
        i = int(np.argmax(col > half))
        if i > 0:
            middle = int(x) + (max(1, int(step // 2)) - 1) / 2             # of the columns read
            out.append((middle, top + i - 1 + (half - col[i - 1]) / (col[i] - col[i - 1])))
    return np.array(out)


def lay(copy, scan):
    """Lay the copy on the scan, Earth on Earth: -> scan pixels per copy pixel, the turn, the miss."""
    import numpy as np
    ec, es = find_earth(copy), find_earth(scan)
    hc = horizon(copy, 20, copy.shape[1] - 20, 8, ec[1] + 1.6 * ec[2], copy.shape[0] - 4)
    hs = horizon(scan, 20, scan.shape[1] - 20, 2, es[1] + 1.6 * es[2], scan.shape[0] - 4)
    sx, sy = hs[np.argsort(hs[:, 0])].T

    def miss(s, turn):
        c, d = math.cos(turn), math.sin(turn)
        dx, dy = hc[:, 0] - ec[0], hc[:, 1] - ec[1]
        x, y = es[0] + s * (c * dx - d * dy), es[1] + s * (d * dx + c * dy)
        ok = (x > sx[0]) & (x < sx[-1])
        e = y[ok] - np.interp(x[ok], sx, sy)
        e = e[np.abs(e - np.median(e)) < 6 * (np.median(np.abs(e - np.median(e))) + 1e-6)]
        return math.sqrt(np.mean(e * e))

    by_radius = es[2] / ec[2]
    best = (1e9, by_radius, 0.0)
    for width, n in ((0.03, 60), (0.002, 50), (0.0002, 40)):       # coarse, then finer round the best
        _, s0, t0 = best
        for s in np.linspace(s0 * (1 - width), s0 * (1 + width), 2 * n + 1):
            for turn in np.linspace(t0 - 30 * width * 0.02, t0 + 30 * width * 0.02, 41):
                m = miss(s, turn)
                if m < best[0]:
                    best = (m, s, turn)
    m, s, turn = best
    nearby = [min(miss(s * (1 + d), turn + dt) for dt in np.linspace(-0.002, 0.002, 21)) for d in (-0.002, 0.002)]
    return dict(scale=float(s), scale_from_the_earths_radius=float(by_radius), turn_deg=math.degrees(turn),
                horizon_miss_px=float(m), horizon_miss_at_scale_0p2_percent_off_px=float(max(nearby)),
                columns=int(len(hc)))


def view(focal):
    return math.degrees(2 * math.atan(0.5 / focal))


def measure(strip_path, say=print) -> dict:
    import numpy as np

    import fit
    import scene
    strip, copy = grey(strip_path), grey(PHOTO)
    h, w = strip.shape
    reduced = (RAW_PIXELS[0] / w, RAW_PIXELS[1] / h)
    per_mm = RAW_PER_CM[1] / 10 / reduced[1]                 # along the film, in this copy of the scan
    say(f"the strip scan is {w} x {h} px, 1/{reduced[1]:.4f} of the raw scan: {per_mm:.4f} px per mm along the film")

    holes = perforations(strip)
    for row in holes:
        row["pitch_mm"] = row["pitch_px"] / per_mm
    say("the scan's pixel, against the perforations: "
        + " and ".join(f"{row['pitch_mm']:.4f} mm apart ({row['holes']} holes)" for row in holes)
        + f"; 70 mm film is perforated every {PITCH:.4f} mm")

    turned = np.rot90(strip, k=-1)                           # a quarter turn: the Moon to the bottom
    left, right, bottom, wobble = frame_edges(turned)
    frame_px = right - left
    say(f"the frame is {frame_px:.1f} px along the film ({wobble:.1f} px between five readings): "
        f"{frame_px / per_mm:.2f} mm")
    inside = turned[int(bottom - frame_px):int(bottom - 0.01 * frame_px),
                    int(left + 0.004 * frame_px):int(right - 0.004 * frame_px)]
    got = lay(copy, inside)
    copy_px = copy.shape[1] * got["scale"]
    say(f"NASA's copy lies on it at {got['scale']:.5f} scan px to one of its own (by the Earth's radius alone "
        f"{got['scale_from_the_earths_radius']:.5f}), turned {got['turn_deg']:+.2f} degrees; its horizon then misses the "
        f"scan's by {got['horizon_miss_px']:.2f} px rms, and by {got['horizon_miss_at_scale_0p2_percent_off_px']:.2f} "
        f"at a scale 0.2 % off")
    say(f"so the copy is {copy_px / per_mm:.2f} mm of film wide, {100 * copy_px / frame_px:.1f} % of the frame")

    # the Earth's edge in NASA's copy, read several ways, and the lens each reading would find
    measured = json.loads(MEASURED.read_text())
    cx, cy, r = find_earth(copy)
    readings = {"where measure.py reads it": measured["earth_radius"]}
    for name, how in (("where the picture passes level 12 of 255", 12), ("where it passes level 40", 40),
                      ("where it passes level 90", 90), ("where it falls fastest", "steepest"),
                      ("at half the brightness of the disc", "half")):
        readings[name] = edge(copy, cx, cy, r, how)[2] / copy.shape[1]
    t, rays = limb_rays(copy, cx, cy, r)
    mean = np.mean([v for _, v, _ in rays], axis=0)
    top, foot = mean[(t > 0.90 * r) & (t < 0.97 * r)].mean(), mean[t > 1.08 * r].mean()
    at = [t[np.nonzero(mean >= foot + share * (top - foot))[0][-1]] for share in (0.9, 0.1)]
    blur = (at[1] - at[0]) / r
    edges = {}
    for name, radius in readings.items():
        focal = fit.fit(dict(measured, earth_radius=radius))[5]
        edges[name] = dict(earth_radius=radius, focal=focal, field_of_view=view(focal))
        say(f"   the Earth's edge {name:42s} radius {radius:.5f}   fitted field of view {view(focal):.2f} degrees")
    say(f"   the edge falls from 90 % to 10 % of its brightness over {100 * blur:.1f} % of the radius")

    width_mm = copy_px / per_mm
    record = math.degrees(2 * math.atan(width_mm / 2 / LENS))
    fitted = view(scene.FOCAL)
    say(f"the record: a {LENS:.0f} mm lens and {width_mm:.2f} mm of film make {record:.2f} degrees; "
        f"the fit has {fitted:.2f}, {100 * (fitted / record - 1):+.1f} %")
    return dict(
        strip_scan=dict(source=STRIP_URL, sha256=hashlib.sha256(Path(strip_path).read_bytes()).hexdigest(),
                        pixels=[w, h], raw_pixels=list(RAW_PIXELS), raw_per_cm=list(RAW_PER_CM),
                        px_per_mm_along_the_film=per_mm),
        perforations=holes, perforation_pitch_mm=PITCH,
        frame=dict(left=left, right=right, bottom=bottom, along_the_film_px=frame_px,
                   along_the_film_mm=frame_px / per_mm, between_readings_px=wobble),
        copy=dict(got, width_px=copy_px, width_mm=width_mm, share_of_the_frame=copy_px / frame_px),
        lens_mm=LENS, field_of_view=dict(record=record, fitted=fitted),
        earth_edge=dict(falls_over_share_of_radius=float(blur), readings=edges))


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("strip", help="the quarter-size raw scan of the film strip (see the top of this file)")
    ap.add_argument("--save", help="write the numbers to this JSON file")
    a = ap.parse_args(argv)
    if not Path(a.strip).is_file():
        print(f"frame: no such picture: {a.strip}", file=sys.stderr)
        return 2
    try:
        got = measure(a.strip)
    except ImportError as e:
        print(f"frame: NOT MEASURED: needs numpy and Pillow ({e})", file=sys.stderr)
        return 2
    if a.save:
        Path(a.save).write_text(json.dumps(got, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
