"""measure.py -- what can be read off a picture of the first flight.

    python measure.py PICTURE            # the photograph, or either build
    python measure.py --save             # reference/measured.json, from reference/first_flight.jpg

The same reading is made of the photograph and of both builds, so a number means the same
thing on each. Two things are read:

  the wings     each shows from behind as a thin bright band. Its LOWER edge is the wing's
                trailing edge, the one line of the wing that is a line and not a surface. The
                edge is read column by column, half way between the band's brightness and
                what lies under it, and the band's two ends are where it stops.
  the horizon   where the sky's brightness gives way to the sand's, read in three windows clear
                of the machine and of the man, and a line put through them.

Where to look is given as rough guides in fractions of the picture's width, so they hold on a
picture of any size. They say where to look, never what is there: tests/test_flyer.py draws
pictures whose answers are known, some of them well away from the guides, and holds the
readings to them.

Needs Pillow.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PHOTO = HERE / "reference" / "first_flight.jpg"

# INVENTED guides, in units of the picture's width (x, y from the top left): roughly where each
# wing's band ends, and the windows the horizon is read in. Read off the photograph by eye.
WINGS = {"upper": ((0.331, 0.273), (0.800, 0.238)),
         "lower": ((0.333, 0.347), (0.803, 0.319))}
HORIZON_WINDOWS = ((0.245, 0.305), (0.815, 0.850), (0.910, 0.965))
HORIZON_ROWS = (0.270, 0.350)
STANDARD = 2500             # every picture is read at this width, so a pixel means one thing
REACH = 0.035               # first pass: a band is looked for this far above and below the guide
NEAR = 0.012                # second pass: ... and this far from where the first pass put it
BEYOND = 0.040              # ... and this far past each end of the guide
MIN_CONTRAST = 10.0         # grey levels of 255 a band must stand above what surrounds it
GAP = 0.020                 # a band has ended when nothing of it is found for this far
THIN = 0.0016               # a band's end is where it is last this thick (4 px at STANDARD)
STATIONS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
STRUT_LINE = 0.35           # the uprights are read this far down from the upper wing to the lower
STRUT_DEPTH = 12.0          # grey levels an upright must be darker than what is behind it
STRUT_NEAR = 0.004          # an upright is looked for this far either side of its guide
# INVENTED guides: roughly where each pair of uprights crosses that line, rear one first.
STRUTS = ((0.3353, 0.3594), (0.3962, 0.4184), (0.4526, 0.4738),
          (0.6374, 0.6542), (0.7055, 0.7204), (0.7826, 0.7953))


class NotRead(Exception):
    """The picture does not show what was looked for."""


class Picture:
    def __init__(self, source):
        from PIL import Image
        im = source if isinstance(source, Image.Image) else Image.open(source)
        im = im.convert("L")
        self.size = im.size
        if im.width != STANDARD:
            im = im.resize((STANDARD, round(im.height * STANDARD / im.width)), Image.LANCZOS)
        self.w, self.h = im.size
        self.px = im.load()

    def column(self, x, y0, y1, wide=1):
        """Brightness down a column, rows y0..y1, averaged over 2*wide+1 columns."""
        xs = [min(self.w - 1, max(0, x + d)) for d in range(-wide, wide + 1)]
        return [sum(self.px[c, min(self.h - 1, max(0, y))] for c in xs) / len(xs)
                for y in range(y0, y1 + 1)]


def median(values):
    s = sorted(values)
    n = len(s)
    if not n:
        raise NotRead("nothing to take a median of")
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def smooth(values, reach=1):
    n = len(values)
    return [sum(values[max(0, i - reach):min(n, i + reach + 1)])
            / (min(n, i + reach + 1) - max(0, i - reach)) for i in range(n)]


def polyfit(points, degree):
    """Least squares y = c0 + c1 x + ... -> coefficients. Solved by elimination."""
    n = degree + 1
    a = [[sum(x ** (i + j) for x, _ in points) for j in range(n)] for i in range(n)]
    b = [sum(y * x ** i for x, y in points) for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i]))
        if abs(a[p][i]) < 1e-12:
            raise NotRead("too few points for a fit")
        a[i], a[p], b[i], b[p] = a[p], a[i], b[p], b[i]
        for r in range(i + 1, n):
            k = a[r][i] / a[i][i]
            a[r] = [u - k * v for u, v in zip(a[r], a[i])]
            b[r] -= k * b[i]
    c = [0.0] * n
    for i in reversed(range(n)):
        c[i] = (b[i] - sum(a[i][j] * c[j] for j in range(i + 1, n))) / a[i][i]
    return c


def polyval(c, x):
    return sum(k * x ** i for i, k in enumerate(c))


def agreed(points, degree, within):
    """The curve most of the points agree on -> (coefficients, the points within `within` of
    it). Curves through a few well-spread points are tried and the one the most points lie
    near is kept, so a run of points on something else does not pull it."""
    picks = points[::max(1, len(points) // 14)]
    reach = max(x for x, _ in points) - min(x for x, _ in points)
    best = (0, None)

    def trios(start, chosen):
        if len(chosen) == degree + 1:
            yield chosen
            return
        for i in range(start, len(picks)):
            yield from trios(i + 1, chosen + [picks[i]])

    for chosen in trios(0, []):
        if chosen[-1][0] - chosen[0][0] < 0.5 * reach:
            continue
        c = polyfit(chosen, degree)
        count = sum(1 for x, y in points if abs(y - polyval(c, x)) <= within)
        if count > best[0]:
            best = (count, c)
    if best[1] is None:
        raise NotRead("no curve through the points")
    c = best[1]
    for _ in range(2):
        near = [(x, y) for x, y in points if abs(y - polyval(c, x)) <= within]
        c = polyfit(near, degree)
    return c, near


def crossing(values, start, step, level):
    """From index `start` walk by `step` to the first value below `level` -> where between the
    two samples the level is crossed, as a fractional index; None if it never is."""
    i = start
    while 0 <= i + step < len(values):
        a, b = values[i], values[i + step]
        if b < level <= a:
            return i + step * (a - level) / (a - b)
        i += step
    return None


def band_at(pic, x, y_guess, reach):
    """The bright band in one column near y_guess -> (top, bottom, standing) in rows, the edges
    read half way between the band's brightness and what lies beyond each; or None."""
    y0 = int(round(y_guess - reach))
    prof = smooth(pic.column(x, y0, int(round(y_guess + reach))))
    ranked = sorted(prof)
    low, peak = ranked[len(ranked) // 5], ranked[-3]
    if peak - low < MIN_CONTRAST:
        return None
    cut = peak - max(4.0, 0.3 * (peak - low))       # the band's own brightness, less a margin
    best, run = None, None
    for i, v in enumerate(prof + [float("-inf")]):
        if v >= cut and run is None:
            run = i
        elif v < cut and run is not None:
            if best is None or i - run > best[1] - best[0]:
                best = (run, i)
            run = None
    if best is None or best[1] - best[0] < 2 or best[1] - best[0] > 0.6 * len(prof):
        return None
    level = median(prof[best[0]:best[1]])
    far = max(3, int(reach * 0.5))
    under = prof[best[1] + 2:best[1] + 2 + far]
    over = prof[max(0, best[0] - 2 - far):max(0, best[0] - 2)]
    if len(under) < 3 or len(over) < 3 or level - median(under) < MIN_CONTRAST:
        return None
    mid = (best[0] + best[1]) // 2
    bottom = crossing(prof, mid, +1, (level + median(under)) / 2)
    top = crossing(prof, mid, -1, (level + median(over)) / 2)
    if bottom is None or top is None:
        return None
    # a pixel's middle is half a pixel past its index
    return y0 + top + 0.5, y0 + bottom + 0.5, level - median(under), level


def wing(pic, name):
    """One wing's band -> its two ends, and its lower (trailing) edge at STATIONS of the way
    from the left end to the right, all in units of the picture's width."""
    (ax, ay), (bx, by) = [(u * pic.w, v * pic.w) for u, v in WINGS[name]]
    columns = range(max(1, int(ax - BEYOND * pic.w)), min(pic.w - 1, int(bx + BEYOND * pic.w) + 1))

    def along(x):
        return (x - ax) / (bx - ax)

    # first pass, every fourth column and a wide look: roughly where the band's lower edge runs
    rough = []
    for x in columns[::4]:
        got = band_at(pic, x, ay + (by - ay) * along(x), REACH * pic.w)
        if got:
            rough.append((along(x), got[1], got[1] - got[0]))
    if len(rough) < 0.5 * len(columns[::4]):
        raise NotRead(f"the {name} wing's band was found in {len(rough)} columns of {len(columns[::4])}")
    line, near = agreed([(u, y) for u, y, _ in rough], 2, 0.0015 * pic.w)
    kept = {u for u, _ in near}
    usual = median([t for u, _, t in rough if u in kept])
    # second pass, every column and a close look round that line
    found = {}
    for x in columns:
        at = polyval(line, along(x))
        got = band_at(pic, x, at - usual / 2, NEAR * pic.w)
        if got and abs(got[1] - at) <= 0.004 * pic.w:
            found[x] = got
    if len(found) < 0.5 * (bx - ax):
        raise NotRead(f"the {name} wing's band was found in {len(found)} columns of {int(bx - ax)}")
    # a streak of pale sand is a band too: keep what is as bright as the wing and stands as clear
    clear, bright = median([g[2] for g in found.values()]), median([g[3] for g in found.values()])
    found = {x: g for x, g in found.items() if g[2] >= 0.5 * clear and abs(g[3] - bright) <= 0.5 * clear}
    # the band's ends: outward from the middle, to where it is last THIN thick
    thin, ends = THIN * pic.w, []
    for step in (-1, +1):
        x, last = int((ax + bx) / 2), None
        while 0 < x < pic.w and abs(x - (last if last is not None else int((ax + bx) / 2))) <= GAP * pic.w:
            if x in found and found[x][1] - found[x][0] >= thin:
                last = x
            x += step
        if last is None:
            raise NotRead(f"no band at the middle of the {name} wing")
        end, nxt = float(last), found.get(last + step)
        if nxt:                                     # between this column and the next, thinner, one
            t0, t1 = found[last][1] - found[last][0], nxt[1] - nxt[0]
            if t1 < thin < t0:
                end += step * (t0 - thin) / (t0 - t1)
        ends.append(end)
    left, right = ends[0] + 0.5, ends[1] + 0.5
    # the lower edge between the ends: a curve through the columns, the stray ones dropped
    scale = right - left
    inside = [((x + 0.5 - left) / scale, found[x][1]) for x in sorted(found)
              if left + 0.03 * scale <= x + 0.5 <= right - 0.08 * scale]
    kept = inside
    for _ in range(5):
        c = polyfit(kept, 3)
        off = [abs(y - polyval(c, u)) for u, y in inside]
        spread = 1.4826 * median(off)
        kept = [q for q, o in zip(inside, off) if o <= max(3.0 * spread, 0.0006 * pic.w)]
    scatter = (sum((y - polyval(c, u)) ** 2 for u, y in kept) / len(kept)) ** 0.5
    thick = [median([found[x][1] - found[x][0] for x in found if abs((x + 0.5 - left) / scale - f) <= 0.04])
             for f in (0.2, 0.5, 0.8)]
    return dict(left=left / pic.w, right=right / pic.w, curve=[k / pic.w for k in c],
                edge=[[(left + f * scale) / pic.w, polyval(c, f) / pic.w] for f in STATIONS],
                thickness=[t / pic.w for t in thick], scatter=scatter / pic.w,
                columns=[len(kept), len(inside)],
                standing=median([found[x][2] for x in found if left <= x <= right]))


def trailing_edge(wing_, x):
    """Where a measured wing's trailing edge is at x (both in units of the width)."""
    return polyval(wing_["curve"], (x - wing_["left"]) / (wing_["right"] - wing_["left"]))


def strut_line(upper, lower, x):
    """The line the uprights are read on: STRUT_LINE of the way down from the upper wing's
    trailing edge to the lower wing's, where the sky is behind them."""
    a = trailing_edge(upper, x)
    return a + STRUT_LINE * (trailing_edge(lower, x) - a)


def dips(pic, upper, lower):
    """Every thin dark upright crossing the strut line -> [(x in widths, depth in grey levels)]."""
    x0 = int((min(upper["left"], lower["left"]) + 0.002) * pic.w)
    x1 = int((max(upper["right"], lower["right"]) - 0.001) * pic.w)
    prof = []
    for x in range(x0, x1 + 1):
        y = strut_line(upper, lower, (x + 0.5) / pic.w) * pic.w - 0.5
        prof.append(median(pic.column(x, int(round(y)) - 3, int(round(y)) + 3, wide=0)))
    reach = int(0.010 * pic.w)
    back = [median(prof[max(0, i - reach):i + reach + 1]) for i in range(len(prof))]
    dark = smooth([b - v for b, v in zip(back, prof)])
    out, i = [], 0
    while i < len(dark):
        if dark[i] < STRUT_DEPTH / 2:
            i += 1
            continue
        j = i
        while j < len(dark) and dark[j] >= STRUT_DEPTH / 2:
            j += 1
        peak = max(dark[i:j])
        run = [k for k in range(i, j) if dark[k] >= peak / 2]
        if peak >= STRUT_DEPTH and 2 <= len(run) <= 0.005 * pic.w and run[-1] - run[0] + 1 == len(run):
            out.append(((x0 + sum(k * dark[k] for k in run) / sum(dark[k] for k in run) + 0.5) / pic.w, peak))
        i = j
    return out


def struts(pic, upper, lower):
    """The uprights named in STRUTS, each pair's rear and front one -> [[rear x, front x]] in
    widths; a pair of which either is not found is None."""
    seen = dips(pic, upper, lower)
    out = []
    for pair in STRUTS:
        got = []
        for guide in pair:
            near = [x for x, _ in seen if abs(x - guide) <= STRUT_NEAR]
            got.append(min(near, key=lambda x: abs(x - guide)) if near else None)
        out.append(None if None in got or got[0] == got[1] else got)
    if sum(1 for q in out if q) < len(STRUTS) - 1:
        raise NotRead(f"only {sum(1 for q in out if q)} of the {len(STRUTS)} pairs of uprights were found")
    return out


def horizon(pic):
    """-> the horizon as (height at the picture's middle column, slope), in units of the
    picture's width, with the points it was put through."""
    r0, r1 = [int(v * pic.w) for v in HORIZON_ROWS]
    points = []
    for u0, u1 in HORIZON_WINDOWS:
        cols = range(int(u0 * pic.w), int(u1 * pic.w), 2)
        rows = [0.0] * (r1 - r0 + 1)
        for x in cols:
            for i, v in enumerate(pic.column(x, r0, r1, wide=0)):
                rows[i] += v / len(cols)
        rows = smooth(rows, 2)
        far = max(4, int(0.008 * pic.w))
        best = max(range(far, len(rows) - far), key=lambda i: rows[i - far // 2] - rows[i + far // 2])
        sky = median(rows[max(0, best - 3 * far):best - far])
        sand = median(rows[best + far:best + 3 * far])
        if sky - sand < 0.5 * MIN_CONTRAST:
            raise NotRead(f"no horizon between columns {u0} and {u1} of the width")
        at = crossing(rows, max(0, best - far), +1, (sky + sand) / 2)
        if at is None:
            raise NotRead(f"no horizon between columns {u0} and {u1} of the width")
        points.append(((u0 + u1) / 2, (r0 + at + 0.5) / pic.w))
    c = polyfit([(x - 0.5, y) for x, y in points], 1)
    scatter = (sum((y - polyval(c, x - 0.5)) ** 2 for x, y in points) / len(points)) ** 0.5
    return dict(at_middle=c[0], slope=c[1], points=[list(p) for p in points], scatter=scatter)


def measure(source):
    pic = Picture(source)
    upper, lower = wing(pic, "upper"), wing(pic, "lower")
    return dict(size=list(pic.size), measured_at_width=pic.w, upper=upper, lower=lower,
                struts=struts(pic, upper, lower), horizon=horizon(pic))


def main(argv):
    if argv[1:] == ["--save"]:
        got = measure(PHOTO)
        got["picture"] = "reference/first_flight.jpg"
        (HERE / "reference" / "measured.json").write_text(json.dumps(got, indent=1) + "\n")
        print("measure: wrote reference/measured.json")
        return 0
    got = measure(argv[1] if len(argv) > 1 else PHOTO)
    px = got["measured_at_width"]
    for name in ("upper", "lower"):
        w = got[name]
        print(f"{name} wing: ends at {w['left']:.4f} and {w['right']:.4f} of the width; trailing edge at "
              f"the middle {w['edge'][4][1]:.4f}; band {w['thickness'][1] * px:.1f} px thick there; scatter "
              f"{w['scatter'] * px:.2f} px over {w['columns'][0]} of {w['columns'][1]} columns")
    for k, pair in enumerate(got["struts"]):
        print(f"uprights {k + 1}: " + ("not found" if not pair else f"rear at {pair[0]:.4f}, front at {pair[1]:.4f}"))
    h = got["horizon"]
    print(f"horizon: {h['at_middle']:.4f} of the width down at the middle column, slope {h['slope']:+.4f}, "
          f"scatter {h['scatter'] * px:.2f} px over {len(h['points'])} windows")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
