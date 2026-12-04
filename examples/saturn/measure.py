#!/usr/bin/env python3
"""measure.py -- what a picture of Saturn shows, measured the same way whoever made it.

Measures, in the photograph (reference/PIA06193.quarter.jpg) or in a render of the scene from
either builder:

  the rings      the ellipse of the A ring's outer edge: its centre, its two axes and its tilt
  the shadow     where Saturn's shadow lies across the A ring: the middle and the width of the
                 dark stretch, in degrees round that ellipse
  the globe      how far Saturn's sunlit edge is from the ellipse's centre, straight "down" the
                 ellipse's short axis and half way between that and its long axis

Lengths are shares of the picture's width, or of the ellipse's long axis, so they do not depend
on the picture's size. Nothing here knows the model: fit.py turns the photograph's numbers into
the camera, and report.py sets photograph, model and renders side by side. Needs Pillow.

    python examples/saturn/measure.py [IMAGE] [--save FILE.json]

An edge is read where the picture passes half way between the dark outside it and the level
just inside it. The photograph is an 8-bit picture made to be looked at, so half its value is
not half the light; the edges read here are sharp enough (a pixel or two) for that not to
matter to the ring's edge, and it is why the globe's edge, which is hazy, is not fitted to.
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _scene():
    """This scene's description, by its file (scene.own says why not by its name)."""
    key = "cellscene_saturn_scene"
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, HERE / "scene.py")
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


scene = _scene()

PHOTO = HERE / "reference" / "PIA06193.quarter.jpg"
RAYS = 720              # directions the ring's edge is looked for in
ROUGH = 0.12            # of the picture's brightest level: what counts as "something there"
NEAR = (4, 24)          # px inside and outside a rough edge that the two levels are read over
CLOSE = 1.5             # px: a point this near an ellipse belongs to it


class Picture:
    """A picture's brightness, 0..255, anywhere in it (between pixels too)."""

    def __init__(self, source):
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        im = source if isinstance(source, Image.Image) else Image.open(source)
        im = im.convert("L")
        self.w, self.h = im.size
        self.data = im.tobytes()
        coarse = sorted(self.data[::max(1, len(self.data) // 200000)])
        self.top = coarse[int(0.99 * (len(coarse) - 1))]

    def at(self, x, y):
        """The brightness at a point of the page: pixel (i, j) covers i..i+1 by j..j+1, so its
        value belongs to the point (i + 0.5, j + 0.5)."""
        x, y = x - 0.5, y - 0.5
        if not (0 <= x < self.w - 1 and 0 <= y < self.h - 1):
            return 0.0
        i, j = int(x), int(y)
        fx, fy = x - i, y - j
        k = j * self.w + i
        d = self.data
        return ((d[k] * (1 - fx) + d[k + 1] * fx) * (1 - fy)
                + (d[k + self.w] * (1 - fx) + d[k + self.w + 1] * fx) * fy)

    def centre_of_light(self):
        step = max(1, self.w // 400)
        sx = sy = n = 0
        for y in range(0, self.h, step):
            row = y * self.w
            for x in range(0, self.w, step):
                if self.data[row + x] > ROUGH * self.top:
                    sx, sy, n = sx + x, sy + y, n + 1
        if not n:
            raise ValueError("the picture is dark")
        return sx / n, sy / n


def edge_inward(pic, x0, y0, dx, dy, length):
    """March from (x0, y0) along the unit direction (dx, dy) for `length` px, from the dark
    toward something lit. -> (how far along the edge is, the level inside it, the level
    outside it), or None. The edge is where the picture passes half way between the two."""
    v = [pic.at(x0 + dx * s, y0 + dy * s) for s in range(int(length))]
    rough, j, n = ROUGH * pic.top, 0, len(v)
    while True:
        while j < n and v[j] < rough:
            j += 1
        if j >= n - NEAR[1] or j < NEAR[0] + 2:
            return None
        inside = statistics.median(v[j + NEAR[0]:j + NEAR[1]])
        if inside >= rough:
            break
        while j < n and v[j] >= rough:          # a thin thing (the F ring): step over it
            j += 1
    outside = statistics.median(v[max(0, j - NEAR[1]):j - NEAR[0]])
    half = (inside + outside) / 2
    k = max(1, j - NEAR[0] - 2)
    while k < n and v[k] < half:
        k += 1
    if k >= n or v[k] == v[k - 1]:
        return None
    return k - 1 + (half - v[k - 1]) / (v[k] - v[k - 1]), inside, outside


def off_ellipse(ellipse, p):
    """About how far (px) a point is from an ellipse, along the line from its centre."""
    cx, cy, major, minor, tilt = ellipse
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    u, v = (p[0] - cx) * c + (p[1] - cy) * s, -(p[0] - cx) * s + (p[1] - cy) * c
    k = math.hypot(u / major, v / minor)
    return abs(1 - 1 / k) * math.hypot(u, v) if k else major


def ring_edge(pic):
    """The ellipse of the outermost broad ring's outer edge -> (ellipse, points used, scatter px).
    Edges are looked for from outside along RAYS directions; five at a time are tried as an
    ellipse, and the ellipse most of them agree on is kept, so that the globe's edge, and the
    stretch of ring in shadow, do not pull it."""
    ox, oy = pic.centre_of_light()
    found = []
    for i in range(RAYS):
        q = 2 * math.pi * i / RAYS
        dx, dy = math.cos(q), math.sin(q)
        far = min(((pic.w - 2 - ox) / dx if dx > 0 else (1 - ox) / dx) if dx else 1e9,
                  ((pic.h - 2 - oy) / dy if dy > 0 else (1 - oy) / dy) if dy else 1e9)
        got = edge_inward(pic, ox + dx * far, oy + dy * far, -dx, -dy, far)
        if got and got[2] < 0.3 * got[1]:
            found.append((ox + dx * (far - got[0]), oy + dy * (far - got[0])))
    if len(found) < 40:
        raise ValueError("no ring edge found")
    def agreed(points, seed):
        """The ellipse most of these points agree on, and the points that do."""
        rng, best = random.Random(seed), (0, None)
        for _ in range(400):
            try:
                trial = scene.fit_conic(rng.sample(points, 5))
            except (ValueError, ZeroDivisionError):
                continue
            if not (0.05 < trial[3] / trial[2] <= 1.0 and trial[2] < pic.w):
                continue
            agree = sum(1 for p in points if off_ellipse(trial, p) < CLOSE)
            if agree > best[0]:
                best = (agree, trial)
        ellipse = best[1]
        for _ in range(4):
            keep = [p for p in points if off_ellipse(ellipse, p) < CLOSE]
            ellipse = scene.fit_conic(keep)
        for _ in range(3):      # then only the points that sit as close as most of them do
            typical = statistics.median(off_ellipse(ellipse, p) for p in keep)
            keep = [p for p in points if off_ellipse(ellipse, p) < max(0.5, 3 * typical)]
            ellipse = scene.fit_conic(keep)
        return ellipse, keep

    # Two ellipses are in the picture, the ring's edge and the globe's. The first found is
    # whichever more rays reach; the ring's is the wider of the two.
    ellipse, keep = agreed(found, 1)
    rest = [p for p in found if off_ellipse(ellipse, p) >= 2 * CLOSE]
    if len(rest) >= 40:
        other, kept = agreed(rest, 2)
        if other[2] > ellipse[2] and len(kept) >= 30:
            ellipse, keep = other, kept
    scatter = math.sqrt(sum(off_ellipse(ellipse, p) ** 2 for p in keep) / len(keep))
    return ellipse, keep, scatter


def shadow_on_ring(pic, ellipse, step=0.05):
    """The dark stretch of the A ring nearest the left end of the ellipse -> (start, end) in
    degrees round it, read along the ellipse shrunk to scene.SAMPLE. Dark is under half the
    ring's own level at the right end, where nothing is in front of it or behind it."""
    n = round(360 / step)
    v = [pic.at(*scene.on_ellipse(ellipse, i * step, scene.SAMPLE)) for i in range(n)]
    lit = statistics.median(v[:round(40 / step)] + v[-round(40 / step):])
    half = lit / 2

    def test(t):
        return v[round(t / step) % n] < half

    run = scene.nearest_run(scene.runs_round(test, coarse=step, tol=step))
    if not run:
        return None, lit

    def exact(t):               # the crossing between the two samples either side of t
        i = math.floor(t / step)
        a, b = v[i % n], v[(i + 1) % n]
        return (i + (half - a) / (b - a)) * step if a != b else t

    return (exact(run[0]), exact(run[1])), lit


def limb(pic, ellipse, turn):
    """How far Saturn's lit edge is from the ellipse's centre in the direction `turn` degrees
    round from its long axis, as a share of the long semi-axis."""
    cx, cy, major, _, tilt = ellipse
    q = math.radians(tilt + turn)
    dx, dy = math.cos(q), math.sin(q)
    start = 0.62 * major
    got = edge_inward(pic, cx + dx * start, cy + dy * start, -dx, -dy, 0.4 * major)
    return (start - got[0]) / major if got else None


def measure(source):
    """Everything above for one picture, as a dictionary."""
    pic = Picture(source)
    ellipse, used, scatter = ring_edge(pic)
    cx, cy, major, minor, tilt = ellipse
    run, lit = shadow_on_ring(pic, ellipse)
    return dict(ring_centre=[cx / pic.w, cy / pic.w], ring_major=major / pic.w,
                ring_ratio=minor / major, ring_tilt_deg=tilt,
                shadow_mid_deg=((run[0] + run[1]) / 2) % 360.0 if run else None,
                shadow_width_deg=run[1] - run[0] if run else None,
                limb_south=limb(pic, ellipse, 90.0), limb_slant=limb(pic, ellipse, 45.0),
                edge_points=len(used), edge_scatter_px=scatter, ring_level=lit,
                measured_at_width=pic.w)


def main(argv):
    save = argv[argv.index("--save") + 1] if "--save" in argv else None
    args = [a for a in argv if not a.startswith("--") and a != save]
    got = measure(args[0] if args else PHOTO)
    for key, value in got.items():
        print(f"{key:18s} {value}")
    if save:
        Path(save).write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
