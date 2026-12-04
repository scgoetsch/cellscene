#!/usr/bin/env python3
"""measure.py -- what a picture of the card shows, measured the same way whoever made it.

Measures, in the photograph (reference/horse-in-motion-ppmsca-06607.jpg, the Library of
Congress's scan of the card) or in a picture of the scene from either builder:

  the panels     the twelve windows in the dark mount, in reading order
  the lines      in each panel the rail under the numerals, the upright lines behind the
                 horse (they fan out a little toward the ground, so each is a straight line
                 of its own and the set is a pencil of four numbers) and the three level
                 lines near the ground
  the figure     what is dark and wider than a line: its box, its area and its centre

Lengths come out in inches as the card's own caption defines them: "The vertical lines were
twenty-seven inches apart". A panel's scale is the spacing of its upright lines at the height
of its lowest level line, which is the datum heights are measured from. The lines are on the
screen behind the mare, so an inch here is an inch on that screen and less than an inch on
her: by how much the card does not say.

Nothing here knows the model: fit.py turns the photograph into poses and report.py sets
photograph, description and builds side by side. Needs Pillow.

    python examples/horse/measure.py [IMAGE] [--save FILE.json]
"""
from __future__ import annotations

import array
import json
import math
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHOTO = HERE / "reference" / "horse-in-motion-ppmsca-06607.jpg"

LINE_SPACING = 27.0     # inches between upright lines: the card's caption (scene.py quotes it)
ROWS, COLS = 3, 4
BAR = 0.85              # a row or column of the mount is a bar when this much of it is dark
THIN = 0.045            # of the line spacing: a dip narrower than about this is a line
LEVEL_GAP = 4.0 / 27.0  # of the line spacing, from the caption: "elevations of four inches each"
FIGURE = 0.5            # how dark, between screen and horse, a pixel of the figure is
BELOW = 3.0             # inches under the datum to which the figure is read (hooves, not shadows)


class NotTheCard(ValueError):
    """The picture does not have what is being looked for."""


# ---------------------------------------------------------------------------------------
# reading a picture with Pillow alone
# ---------------------------------------------------------------------------------------
def load(path):
    """-> the picture as greys in floating point (0 black .. 255 white)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    return Image.open(path).convert("L").convert("F")


def means(grey, box, along):
    """The mean grey of each column (along 'x') or row (along 'y') of a box."""
    from PIL import Image
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    if x1 <= x0 or y1 <= y0:
        raise NotTheCard(f"an empty box {box}")
    size = (x1 - x0, 1) if along == "x" else (1, y1 - y0)
    strip = grey.crop((x0, y0, x1, y1)).resize(size, Image.BOX)
    out = array.array("f")
    out.frombytes(strip.tobytes())
    return list(out)


def darker(grey, level):
    """-> a picture that is 255 where `grey` is below `level` and 0 elsewhere, as floats."""
    return grey.convert("L").point(lambda v: 255 if v < level else 0).convert("F")


def otsu(grey):
    """The grey that best splits a picture into a dark part and a light part."""
    hist = grey.convert("L").histogram()
    total = sum(hist)
    sum_all = sum(i * n for i, n in enumerate(hist))
    best, cut, below, sum_below = -1.0, 128, 0, 0.0
    for i, n in enumerate(hist):
        below += n
        sum_below += i * n
        if below == 0 or below == total:
            continue
        m0, m1 = sum_below / below, (sum_all - sum_below) / (total - below)
        between = below * (total - below) * (m0 - m1) ** 2
        if between > best:
            best, cut = between, i
    return cut + 0.5


def runs(flags, least=1):
    """[(start, end)] of the stretches where flags are true, at least `least` long."""
    out, start = [], None
    for i, on in enumerate(list(flags) + [False]):
        if on and start is None:
            start = i
        elif not on and start is not None:
            if i - start >= least:
                out.append((start, i))
            start = None
    return out


def dips(values, half, least):
    """Narrow dark dips in a profile -> [(position, depth)]. A dip is a stretch that is darker
    than BOTH sides `half` samples away by more than `least`; its position is the centre of
    that depth. A step (dark on one side only) is not a dip, nor is anything much wider than
    `half`: that is how a line is told from a leg or from the edge of the horse."""
    n = len(values)
    depth = [0.0] * n
    for i in range(half, n - half):
        depth[i] = min(values[i - half], values[i + half]) - values[i]
    out = []
    for a, b in runs([d > least for d in depth]):
        if b - a > 2 * half:                        # too wide to be a line
            continue
        weight = sum(depth[i] - least for i in range(a, b))
        centre = sum(i * (depth[i] - least) for i in range(a, b)) / weight if weight > 0 else (a + b - 1) / 2
        out.append((centre + 0.5, max(depth[a:b])))
    return out


def solve(m, v):
    """Gaussian elimination: m x = v."""
    n = len(v)
    a = [row[:] + [v[i]] for i, row in enumerate(m)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise NotTheCard("the lines do not pin a pencil")
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(n):
            if r != col:
                f = a[r][col] / a[col][col]
                a[r] = [x - f * y for x, y in zip(a[r], a[col])]
    return [a[i][n] / a[i][i] for i in range(n)]


# ---------------------------------------------------------------------------------------
# the card: the mount and its twelve panels
# ---------------------------------------------------------------------------------------
def find_panels(grey):
    """-> the twelve panels' boxes (x0, y0, x1, y1), in reading order, and the mount's box.

    The mount is the dark rectangle; its bars are the rows and columns that are dark nearly
    all the way across it. A panel is what lies between four bars, trimmed to where the dark
    has given way on each side."""
    w, h = grey.size
    dark = darker(grey, otsu(grey))
    cols = [v / 255 for v in means(dark, (0, 0, w, h), "x")]
    rows = [v / 255 for v in means(dark, (0, 0, w, h), "y")]
    xs = [i for i, v in enumerate(cols) if v > 0.5]
    ys = [i for i, v in enumerate(rows) if v > 0.5]
    if not xs or not ys:
        raise NotTheCard("no dark mount")
    mount = (xs[0], ys[0], xs[-1] + 1, ys[-1] + 1)
    cols = [v / 255 for v in means(dark, mount, "x")]
    rows = [v / 255 for v in means(dark, mount, "y")]
    least = max(3, round(0.004 * (mount[2] - mount[0])))
    vbars = runs([v > BAR for v in cols], least)
    hbars = runs([v > BAR for v in rows], least)
    if len(vbars) != COLS + 1 or len(hbars) != ROWS + 1:
        raise NotTheCard(f"{len(vbars)} upright bars and {len(hbars)} level bars in the mount, "
                         f"where a card of {COLS} by {ROWS} panels has {COLS + 1} and {ROWS + 1}")
    panels = []
    for r in range(ROWS):
        for c in range(COLS):
            cell = (mount[0] + vbars[c][1], mount[1] + hbars[r][1],
                    mount[0] + vbars[c + 1][0], mount[1] + hbars[r + 1][0])
            cc = [v / 255 for v in means(dark, cell, "x")]
            rr = [v / 255 for v in means(dark, cell, "y")]
            x_in = [i for i, v in enumerate(cc) if v < 0.5]
            y_in = [i for i, v in enumerate(rr) if v < 0.5]
            panels.append((cell[0] + x_in[0], cell[1] + y_in[0], cell[0] + x_in[-1] + 1, cell[1] + y_in[-1] + 1))
    return panels, mount


# ---------------------------------------------------------------------------------------
# one panel: its tones, its rail, its lines
# ---------------------------------------------------------------------------------------
def tones(grey, box):
    """-> (the screen's grey, the horse's grey) in a panel: the commonest light grey, and the
    grey that a fiftieth of the panel is darker than."""
    hist = grey.crop(tuple(int(v) for v in box)).convert("L").histogram()
    cut = otsu(grey.crop(tuple(int(v) for v in box)))
    light = max(range(int(cut) + 1, 256), key=lambda i: hist[i - 1] + hist[i] + hist[min(255, i + 1)])
    total, seen = sum(hist), 0
    for i, n in enumerate(hist):
        seen += n
        if seen >= 0.02 * total:
            return float(light), float(i)
    return float(light), 0.0


def find_rail(grey, box, screen, horse):
    """The dark line under the numerals -> (its top, its bottom) in picture rows."""
    x0, y0, x1, y1 = box
    top = (x0, y0, x1, y0 + round(0.3 * (y1 - y0)))
    dark = [v / 255 for v in means(darker(grey.crop(top), (screen + horse) / 2), (0, 0, x1 - x0, top[3] - y0), "y")]
    found = [r for r in runs([v > 0.7 for v in dark], 2) if r[0] > 0.02 * (y1 - y0)]
    if not found:
        raise NotTheCard("no rail under the numerals")
    a, b = found[-1]
    return y0 + a, y0 + b


def find_levels(grey, box, rail, screen, horse):
    """The three level lines near the ground -> their rows at the panel's middle, top first,
    and their slope (rows per column). Read in sixteen upright strips, so that a leg or a
    shadow in some of them does not move the answer. They are the topmost three evenly
    spaced lines; the photograph has a fourth, lower one, at the edge of the track, which is
    less regular and is not used."""
    x0, y0, x1, y1 = box
    top = int(y0 + 0.6 * (y1 - y0))
    gap = LEVEL_GAP * (x1 - x0) / 7.8                  # about what four inches should be
    half = max(2, round(0.25 * gap))
    n, found = 16, []
    for k in range(n):
        a, b = x0 + (x1 - x0) * k // n, x0 + (x1 - x0) * (k + 1) // n
        for pos, _ in dips(means(grey, (a, top, b, y1), "y"), half, 0.1 * (screen - horse)):
            found.append(((a + b) / 2, top + pos))
    found.sort(key=lambda p: p[1])
    groups = []
    for x, y in found:
        if groups and y - statistics.median(q[1] for q in groups[-1]) < 0.45 * gap:
            groups[-1].append((x, y))
        else:
            groups.append([(x, y)])
    lines = []
    for g in groups:
        if len({x for x, _ in g}) >= n // 4:
            mx = statistics.fmean(x for x, _ in g)
            my = statistics.fmean(y for _, y in g)
            sxx = sum((x - mx) ** 2 for x, _ in g)
            slope = sum((x - mx) * (y - my) for x, y in g) / sxx if sxx else 0.0
            lines.append((my + slope * ((x0 + x1) / 2 - mx), slope, len(g)))
    for i in range(len(lines) - 2):
        a, b, c = lines[i:i + 3]
        gap1, gap2 = b[0] - a[0], c[0] - b[0]
        if abs(gap1 - gap2) < 0.2 * gap and 0.7 * gap < (gap1 + gap2) / 2 < 1.3 * gap:
            return [a[0], b[0], c[0]], statistics.fmean((a[1], b[1], c[1]))
    raise NotTheCard(f"no three evenly spaced level lines near the ground ({len(lines)} lines found)")


def find_pencil(grey, box, rail, levels, screen, horse):
    """The upright lines, as x = (a0 + a1 y) + (b0 + b1 y) j for the j-th line (j = 0 the
    leftmost one in the panel) at row y. -> (a0, a1, b0, b1), the points used, the rms
    misfit in pixels. Read in bands from under the rail to above the level lines; a band the
    horse fills gives nothing, and what it does give has to sit where the lines above it
    point."""
    x0, y0, x1, y1 = box
    top, bottom = rail[1] + 0.012 * (y1 - y0), levels[0] - 0.012 * (y1 - y0)
    n_bands = 14
    band = (bottom - top) / n_bands
    guess = (x1 - x0) / 7.8
    half = max(2, round(THIN * guess))
    least = 0.22 * (screen - horse)
    rows = []
    for k in range(n_bands):
        a, b = top + k * band, top + (k + 1) * band
        values = means(grey, (x0, a, x1, b), "x")
        rows.append(((a + b) / 2, [x0 + p for p, _ in dips(values, half, least)]))
    # the top band is clear of the horse: it gives the count and the spacing
    y_first, first = rows[0]
    if len(first) < 4:
        raise NotTheCard(f"{len(first)} upright lines under the rail")
    gaps = sorted(b - a for a, b in zip(first, first[1:]))
    spacing = statistics.median(gaps)
    first = [x for i, x in enumerate(first)
             if i == 0 or 0.8 * spacing < x - first[i - 1] < 1.2 * spacing or x - first[i - 1] > 1.8 * spacing]
    pts = [(round((x - first[0]) / spacing), y_first, x) for x in first]
    fit = (first[0], 0.0, spacing, 0.0)

    def at(j, y, f):
        return f[0] + f[1] * y + (f[2] + f[3] * y) * j

    def refit(points):
        m = [[0.0] * 4 for _ in range(4)]
        v = [0.0] * 4
        for j, y, x in points:
            basis = (1.0, y, j, j * y)
            for r in range(4):
                v[r] += basis[r] * x
                for c in range(4):
                    m[r][c] += basis[r] * basis[c]
        return tuple(solve(m, v))

    js = sorted({j for j, _, _ in pts})
    for y, found in rows[1:]:
        added = []
        for j in range(js[0], js[-1] + 1):
            want = at(j, y, fit)
            near = [x for x in found if abs(x - want) < 0.1 * spacing]
            if len(near) == 1:
                added.append((j, y, near[0]))
        pts += added
        if len({p[1] for p in pts}) >= 3 and len(pts) >= 8:
            fit = refit(pts)
    if len({p[1] for p in pts}) < 4:
        raise NotTheCard("the upright lines were found at too few heights to say how they fan")
    # a line's reading can be pulled aside where the tail or a leg lies along it: drop what
    # stands off the rest by three times the usual misfit (and at least half an inch), twice
    for _ in range(2):
        fit = refit(pts)
        off = [abs(at(j, y, fit) - x) for j, y, x in pts]
        limit = max(3.0 * statistics.median(off), spacing / 54.0)
        pts = [p for p, d in zip(pts, off) if d <= limit]
    fit = refit(pts)
    rms = math.sqrt(statistics.fmean((at(j, y, fit) - x) ** 2 for j, y, x in pts))
    return fit, pts, rms


def figure_mask(grey, box, rail, levels, pencil, screen, horse):
    """-> (a picture, 255 where the figure is, the size of the panel; its top-left corner).
    The figure is what is at least FIGURE of the way from the screen's grey to the horse's and
    is not a line: anything narrower than THIN of the line spacing is taken off. Read from
    under the rail to BELOW inches under the datum, where the hooves end and the shadows on
    the track begin."""
    from PIL import ImageFilter
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    scale = pencil[2] + pencil[3] * levels[2]                 # pixels to a line spacing at the datum
    top = int(math.ceil(rail[1] + 0.25 * LINE_SPACING / 27.0 * 0.1 * scale))
    low = int(round(levels[2] + BELOW / LINE_SPACING * scale))
    low = min(low, y1)
    part = grey.crop((x0, top, x1, low))
    mask = darker(part, screen - FIGURE * (screen - horse)).convert("L")
    k = 2 * max(1, round(THIN * scale / 2)) + 1
    mask = mask.filter(ImageFilter.MinFilter(k)).filter(ImageFilter.MaxFilter(k))
    return keep_figure(mask, 2 * round(0.12 * scale) + 1), (x0, top)


def keep_figure(mask, core):
    """Of what is dark in a panel, the figure: the piece that holds the horse's body (the
    only thing `core` pixels thick), and every other piece that does not touch the edge of
    what was read. That leaves the rider's head, which a white shirt parts from the rest, and
    takes off the mount's ragged edge and the shadows that run out under the datum."""
    from PIL import ImageDraw, ImageFilter
    w, h = mask.size
    body = mask.filter(ImageFilter.MinFilter(core)).getbbox()
    if body is None:
        raise NotTheCard("nothing in the panel is as thick as a horse")
    px = mask.load()
    row = (body[1] + body[3]) // 2
    seed = next(((x, row) for x in range(body[0], body[2]) if px[x, row]), None)
    if seed is None:
        raise NotTheCard("no body found in the panel")
    work = mask.copy()
    ImageDraw.floodfill(work, seed, 128)
    px = work.load()
    edge = [(x, y) for x in range(w) for y in (0, h - 1)] + [(x, y) for y in range(h) for x in (0, w - 1)]
    for at in edge:
        if px[at] == 255:
            ImageDraw.floodfill(work, at, 0)
    return work.point(lambda v: 255 if v else 0)


def mask_numbers(mask, origin):
    """Box, area and centre of a mask, in picture pixels."""
    box = mask.getbbox()
    if box is None:
        raise NotTheCard("no figure in the panel")
    w, h = mask.size
    cols = means(mask.convert("F"), (0, 0, w, h), "x")
    rows = means(mask.convert("F"), (0, 0, w, h), "y")
    total = sum(cols)
    cx = sum((i + 0.5) * v for i, v in enumerate(cols)) / total
    cy = sum((i + 0.5) * v for i, v in enumerate(rows)) / sum(rows)
    return dict(box=(origin[0] + box[0], origin[1] + box[1], origin[0] + box[2], origin[1] + box[3]),
                area=total * h / 255.0, centre=(origin[0] + cx, origin[1] + cy))


# ---------------------------------------------------------------------------------------
# a panel's own coordinates: inches along the track and above the datum
# ---------------------------------------------------------------------------------------
class Frame:
    """One panel, measured: where it is, its lines, and the change from picture pixels to
    inches. `u` runs along the track, with the j-th upright line at 27 j inches where it
    meets the datum; `v` is the height above the datum, the lowest of the three level lines.
    One scale serves both, the spacing of the upright lines at the datum."""

    def __init__(self, box, rail, levels, slope, pencil, rms, points, screen, horse):
        self.box, self.rail, self.levels, self.slope = tuple(box), tuple(rail), list(levels), slope
        self.pencil, self.rms, self.points = tuple(pencil), rms, points
        self.screen, self.horse = screen, horse
        self.datum = levels[2]
        self.scale = (pencil[2] + pencil[3] * self.datum) / LINE_SPACING      # pixels to an inch
        self.x_first = pencil[0] + pencil[1] * self.datum

    def inches(self, x, y):
        return ((x - self.x_first) / self.scale, (self.datum - y) / self.scale)

    def pixels(self, u, v):
        return (self.x_first + u * self.scale, self.datum - v * self.scale)

    def line_x(self, j, y):
        a0, a1, b0, b1 = self.pencil
        return a0 + a1 * y + (b0 + b1 * y) * j

    def line_behind(self, x, y):
        """Which line would pass through a point of the picture: j, with fractions between."""
        a0, a1, b0, b1 = self.pencil
        return (x - a0 - a1 * y) / (b0 + b1 * y)

    def fan(self):
        """How much wider the lines stand at the datum than under the rail, as a fraction."""
        a0, a1, b0, b1 = self.pencil
        return (b0 + b1 * self.datum) / (b0 + b1 * self.rail[1]) - 1

    def as_dict(self):
        return dict(box=list(self.box), rail=list(self.rail), levels=self.levels, slope=self.slope,
                    pencil=list(self.pencil), rms=self.rms, n_points=len(self.points),
                    screen=self.screen, horse=self.horse, scale=self.scale, fan=self.fan(),
                    level_gap_inches=[(b - a) / self.scale for a, b in zip(self.levels, self.levels[1:])],
                    box_inches=[*self.inches(self.box[0], self.box[3]), *self.inches(self.box[2], self.box[1])])


def read_frame(grey, box):
    screen, horse = tones(grey, box)
    rail = find_rail(grey, box, screen, horse)
    levels, slope = find_levels(grey, box, rail, screen, horse)
    pencil, points, rms = find_pencil(grey, box, rail, levels, screen, horse)
    return Frame(box, rail, levels, slope, pencil, rms, points, screen, horse)


def read_figure(grey, frame):
    """The figure in a panel -> its box (left, bottom, right, top), area and centre in the
    panel's inches."""
    mask, origin = figure_mask(grey, frame.box, frame.rail, frame.levels, frame.pencil, frame.screen, frame.horse)
    got = mask_numbers(mask, origin)
    x0, y0, x1, y1 = got["box"]
    left, top = frame.inches(x0, y0)
    right, bottom = frame.inches(x1, y1)
    return dict(box=[left, bottom, right, top], area=got["area"] / frame.scale ** 2,
                centre=list(frame.inches(*got["centre"])))


def measure(path):
    """Everything, for one picture -> {"size", "mount", "frames": [...]}: for each panel its
    frame (as_dict) and its figure."""
    grey = load(path)
    panels, mount = find_panels(grey)
    out = dict(size=list(grey.size), mount=list(mount), frames=[])
    for box in panels:
        frame = read_frame(grey, box)
        out["frames"].append(dict(frame=frame.as_dict(), figure=read_figure(grey, frame)))
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    path = Path(args[0]) if args else PHOTO
    got = measure(path)
    w = got["size"][0]
    print(f"{path.name}: {got['size'][0]} x {got['size'][1]}, mount {got['mount']}")
    print("panel   width  px/inch   fan   lines rms  level gaps (in)    figure: left  right  top  low   area   centre")
    for i, f in enumerate(got["frames"], 1):
        fr, fig = f["frame"], f["figure"]
        gaps = " ".join(f"{g:5.2f}" for g in fr["level_gap_inches"])
        print(f"{i:4d}   {(fr['box'][2] - fr['box'][0]) / w:6.4f}  {fr['scale']:6.3f}  {100 * fr['fan']:5.2f}%  "
              f"{fr['n_points']:3d} {fr['rms']:5.2f}   {gaps}         {fig['box'][0]:7.1f} {fig['box'][2]:6.1f} "
              f"{fig['box'][3]:5.1f} {fig['box'][1]:5.1f} {fig['area']:7.0f}  {fig['centre'][0]:6.1f} {fig['centre'][1]:5.1f}")
    if "--save" in argv:
        target = Path(argv[argv.index("--save") + 1])
        target.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
        print(f"saved {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
