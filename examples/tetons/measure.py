"""measure.py -- read a picture of the Tetons the same way, whatever made it.

    python examples/tetons/measure.py PICTURE [--out measured.json] [--overlay check.png]

Two things are read, on the photograph and on both builds alike:

  the skyline   where the mountains end and the sky begins, one row for every column. The sky
                is soft and the mountains' edge is sharp, so the skyline is taken as the
                highest sharp edge in each column, with its neighbours' say in where that is
                (a path found over all the columns at once, not column by column).
  the river     the bright water below the far edge of the valley floor: its outline, its area
                and where its middle lies.

Nothing here knows where the mountains ought to be: no terrain, no camera. Tested on drawn
pictures with known answers (tests/test_tetons.py) before any number from it was used.

Needs numpy and Pillow.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

WIDTH = 2000            # every picture is read at this width, so that a row means the same in all
MARGIN = 30             # px left out all round: a scan's border is not part of the picture
SHARP = 2               # px: an edge is "sharp" by the change in tone across this distance
SOFT = 9                # px: ... less what a soft edge of that height would show (a cloud's rim)
EDGE = 0.2              # an edge this sharp counts (1 is the picture's own sharpest hundredth)
LOOK, CLEAR = 30, 3     # rows: sharp edges between CLEAR and LOOK rows above a point count against it
ABOVE = 0.15            # ... this much each
STEP = 12               # rows the skyline may climb or fall between neighbouring columns
BEND = 0.01             # ... and what each of those rows costs
LIMIT = 0.45            # the skyline is not looked for below this fraction of the height
BRIGHT = 0.42           # tone (after smoothing) above which the valley floor is water
CALM = 4                # px: the smoothing, and how far a neck of bright ground must be cut to part it
COARSE = 4              # px: the water is first found on a picture this many times smaller


def grey(path, width=WIDTH):
    """-> (array of tone 0..1, rows x columns), read at the standard width."""
    import numpy as np
    from PIL import Image
    im = Image.open(path).convert("L")
    if im.width != width:
        im = im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)
    return np.asarray(im, dtype="float64") / 255.0


def smooth(a, n):
    """A box mean over (2n+1) rows and columns, edges held."""
    import numpy as np
    if n <= 0:
        return a
    for axis in (0, 1):
        pad = [(n, n) if k == axis else (0, 0) for k in (0, 1)]
        c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
        c = np.concatenate([np.zeros_like(np.take(c, [0], axis=axis)), c], axis=axis)
        hi = np.take(c, range(2 * n + 1, c.shape[axis]), axis=axis)
        lo = np.take(c, range(0, c.shape[axis] - 2 * n - 1), axis=axis)
        a = (hi - lo) / (2 * n + 1)
    return a


def sharpness(a):
    """How sharp an edge each pixel sits on, 0..1: the change in tone across SHARP pixels, down
    the column and along the row, less what a soft edge of the same height would show there.
    1 is the picture's own sharpest hundredth."""
    import numpy as np
    b = smooth(a, 1)
    e = np.zeros_like(b)
    for axis in (0, 1):
        c = np.moveaxis(b, axis, 0)
        fine = np.zeros_like(c)
        fine[SHARP:-SHARP] = np.abs(c[2 * SHARP:] - c[:-2 * SHARP])
        wide = np.zeros_like(c)
        wide[SOFT:-SOFT] = np.abs(c[2 * SOFT:] - c[:-2 * SOFT]) * (SHARP / SOFT)
        e = np.maximum(e, np.moveaxis(np.clip(fine - wide, 0.0, None), 0, axis))
    scale = np.percentile(e, 99.0)
    return np.clip(e / scale, 0.0, 1.0) if scale > 0 else e


def skyline(a):
    """-> [row or None for every column]: the mountains' edge against the sky, as one path
    across the picture. In each column the path wants a sharp edge with no sharp edges close
    above it: a mountain is rough below its skyline and the sky above it is not. Between
    columns it may climb or fall STEP rows, at a small cost, so one speck of dust or a short
    faint stretch does not carry it off. Where the path found no sharp edge the column is
    None: dropped, not guessed. Rows count from the top and carry a fraction."""
    import numpy as np
    rows, cols = a.shape
    r0, r1 = MARGIN, int(LIMIT * rows)
    e = sharpness(a)
    hard = (e >= EDGE).astype("float64")
    c = np.cumsum(np.vstack([np.zeros((1, cols)), hard]), axis=0)        # c[y] = edges in rows < y
    above = np.zeros_like(hard)
    for y in range(rows):
        above[y] = c[max(0, y - CLEAR)] - c[max(0, y - LOOK)]            # rows y-LOOK .. y-CLEAR-1
    cost = (-np.clip(e / (2 * EDGE), 0.0, 1.0) + ABOVE * above)[r0:r1, MARGIN:cols - MARGIN]
    n, m = cost.shape
    best = cost[:, 0].copy()
    back = np.zeros((m, n), dtype="int16")
    shifts = np.arange(-STEP, STEP + 1)
    for x in range(1, m):
        options = np.full((len(shifts), n), np.inf)
        for k, s in enumerate(shifts):
            if s < 0:
                options[k, :n + s] = best[-s:] - BEND * s
            elif s > 0:
                options[k, s:] = best[:n - s] + BEND * s
            else:
                options[k] = best
        pick = options.argmin(axis=0)
        best = options[pick, np.arange(n)] + cost[:, x]
        back[x] = shifts[pick]
    path = np.empty(m, dtype="int64")
    path[-1] = int(best.argmin())
    for x in range(m - 1, 0, -1):
        path[x - 1] = path[x] - back[x, path[x]]
    found = np.zeros(cols, dtype=bool)
    rows_at = np.zeros(cols)
    for k in range(m):
        x, y = MARGIN + k, r0 + int(path[k])
        lo, hi = max(0, y - 2), min(rows, y + 3)
        if e[lo:hi, x].max() >= EDGE:
            found[x], rows_at[x] = True, lo + int(e[lo:hi, x].argmax())
    line = across(a, np.nonzero(found)[0], rows_at[found])
    return [float(line[x]) + 0.5 if found[x] and not np.isnan(line[x]) else None for x in range(cols)]


def across(a, xs, ys, reach=6.0):
    """Points near an edge -> the edge's row at each of their columns. The DP's path lies
    somewhere in the band of rows an edge fills, and on a steep flank that band is many rows
    deep; so each point is moved ACROSS the edge (along the way the tone changes fastest) to
    where the change is greatest, and the rows are read off the line through the moved points."""
    import numpy as np
    b = smooth(a, 1)
    gy, gx = np.gradient(b)
    size = np.hypot(gx, gy)
    rows, cols = a.shape
    out = np.full(cols, np.nan)
    if len(xs) == 0:
        return out
    xi, yi = xs.astype(int), np.clip(ys.astype(int), 1, rows - 2)
    nx, ny = gx[yi, xi], gy[yi, xi]
    norm = np.hypot(nx, ny)
    nx, ny = np.where(norm > 0, nx / np.maximum(norm, 1e-12), 0.0), np.where(norm > 0, ny / np.maximum(norm, 1e-12), 1.0)
    steps = np.arange(-reach, reach + 0.25, 0.5)
    px = np.clip(xi[:, None] + nx[:, None] * steps[None, :], 0, cols - 1.001)
    py = np.clip(yi[:, None] + ny[:, None] * steps[None, :], 0, rows - 1.001)
    j, i = px.astype(int), py.astype(int)
    u, v = px - j, py - i
    along = ((size[i, j] * (1 - u) + size[i, j + 1] * u) * (1 - v)
             + (size[i + 1, j] * (1 - u) + size[i + 1, j + 1] * u) * v)
    mid = len(steps) // 2
    peak = np.zeros(along.shape, dtype=bool)
    peak[:, 1:-1] = ((along[:, 1:-1] >= along[:, :-2]) & (along[:, 1:-1] > along[:, 2:])
                     & (along[:, 1:-1] >= 0.5 * along.max(axis=1, keepdims=True)))
    far = np.where(peak, np.abs(steps)[None, :], np.inf)          # the nearest crest of the change
    k = far.argmin(axis=1)
    k = np.where(np.isfinite(far[np.arange(len(xi)), k]), k, mid)
    k = np.clip(k, 1, len(steps) - 2)
    n = np.arange(len(xi))
    y0, y1, y2 = along[n, k - 1], along[n, k], along[n, k + 1]
    bend = y0 - 2 * y1 + y2
    t = steps[k] + 0.5 * np.where(bend < 0, 0.5 * (y0 - y2) / np.minimum(bend, -1e-12), 0.0)
    qx, qy = xi + nx * t, yi + ny * t
    order = np.argsort(qx, kind="stable")
    qx, qy = qx[order], qy[order]
    out[xi] = np.interp(xi, qx, qy)
    lone = np.abs(out[xi] - ys) > 2 * reach              # the line through the others left this one
    out[xi[lone]] = np.nan
    return out


def components(mask):
    """-> [set of (row, column)] of a small mask: its pieces, joined by their sides, largest
    first."""
    rows, cols = len(mask), len(mask[0])
    seen, out = set(), []
    for r in range(rows):
        for c in range(cols):
            if mask[r][c] and (r, c) not in seen:
                piece, todo = set(), [(r, c)]
                seen.add((r, c))
                while todo:
                    y, x = todo.pop()
                    piece.add((y, x))
                    for q in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                        if 0 <= q[0] < rows and 0 <= q[1] < cols and mask[q[0]][q[1]] and q not in seen:
                            seen.add(q)
                            todo.append(q)
                out.append(piece)
    return sorted(out, key=len, reverse=True)


def shrink(mask, n):
    import numpy as np
    out = mask.copy()
    for _ in range(n):
        m = out.copy()
        m[1:] &= out[:-1]
        m[:-1] &= out[1:]
        m[:, 1:] &= out[:, :-1]
        m[:, :-1] &= out[:, 1:]
        out = m
    return out


def grow(mask, n, inside=None):
    out = mask.copy()
    for _ in range(n):
        m = out.copy()
        m[1:] |= out[:-1]
        m[:-1] |= out[1:]
        m[:, 1:] |= out[:, :-1]
        m[:, :-1] |= out[:, 1:]
        out = m if inside is None else m & inside
    return out


def water(a):
    """-> a mask of the river: the largest piece of bright ground below the mountains. The
    picture is smoothed (ripples and tree tops are not the river's edge), thresholded, and
    narrow necks are cut, so that a pale bank touching the water is not taken with it."""
    import numpy as np
    rows, cols = a.shape
    bright = smooth(a, CALM) >= BRIGHT
    bright[:int(LIMIT * rows)] = False
    bright[rows - MARGIN:] = False
    bright[:, :MARGIN] = False
    bright[:, cols - MARGIN:] = False
    core = shrink(bright, CALM)
    r, c = (rows // COARSE) * COARSE, (cols // COARSE) * COARSE
    small = core[:r, :c].reshape(r // COARSE, COARSE, c // COARSE, COARSE).any(axis=(1, 3))
    pieces = components(small.tolist())
    if not pieces:
        return np.zeros(a.shape, dtype=bool)
    seed = np.zeros(small.shape, dtype=bool)
    ys, xs = zip(*pieces[0])
    seed[list(ys), list(xs)] = True
    full = np.zeros(a.shape, dtype=bool)
    full[:r, :c] = np.repeat(np.repeat(seed, COARSE, axis=0), COARSE, axis=1)
    return grow(full & core, CALM, inside=bright)


def outline(mask):
    """-> the mask's outer edge as a closed loop of (x, y) corners between pixels, the mask on
    the left hand going round; the longest loop when there are several."""
    import numpy as np
    m = np.pad(mask, 1)
    nxt = {}
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[:-2, 1:-1])          # top side: walk east to west
    for y, x in zip(ys.tolist(), xs.tolist()):
        nxt.setdefault((x + 1, y), []).append((x, y))
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[2:, 1:-1])           # bottom side: west to east
    for y, x in zip(ys.tolist(), xs.tolist()):
        nxt.setdefault((x, y + 1), []).append((x + 1, y + 1))
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[1:-1, :-2])          # left side: top to bottom
    for y, x in zip(ys.tolist(), xs.tolist()):
        nxt.setdefault((x, y), []).append((x, y + 1))
    ys, xs = np.nonzero(m[1:-1, 1:-1] & ~m[1:-1, 2:])           # right side: bottom to top
    for y, x in zip(ys.tolist(), xs.tolist()):
        nxt.setdefault((x + 1, y + 1), []).append((x + 1, y))
    best = []
    while nxt:
        start = next(iter(nxt))
        loop, at = [start], start
        while True:
            ways = nxt[at]
            to = ways.pop()
            if not ways:
                del nxt[at]
            if to == start:
                break
            loop.append(to)
            at = to
        if len(loop) > len(best):
            best = loop
    return [(float(x), float(y)) for x, y in best]


def simpler(loop, slack=1.5):
    """The loop with the corners that lie within `slack` px of a straight run left out."""
    def keep(pts):
        if len(pts) < 3:
            return pts[:1]
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        length = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 or 1.0
        far, k = max((abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / length, i)
                     for i, (x, y) in enumerate(pts[1:-1], 1))
        if far <= slack:
            return pts[:1]
        return keep(pts[:k + 1]) + keep(pts[k:])
    if len(loop) < 8:
        return loop
    half = len(loop) // 2
    return keep(loop[:half + 1]) + keep(loop[half:] + loop[:1])


def river(a):
    """-> dict(area=, middle=, loop=) of the river, or None when no water was found: its area
    as a share of the picture, where its middle lies (x, y in px), and its outline."""
    mask = water(a)
    n = int(mask.sum())
    if n == 0:
        return None
    import numpy as np
    ys, xs = np.nonzero(mask)
    return dict(area=n / mask.size, middle=(float(xs.mean()) + 0.5, float(ys.mean()) + 0.5),
                loop=simpler(outline(mask)), mask=mask)


def overlap(one, other):
    """How much of two masks is shared: the part in both over the part in either."""
    both, either = int((one & other).sum()), int((one | other).sum())
    return both / either if either else 0.0


def read(path):
    """-> everything measured on one picture."""
    a = grey(path)
    line = skyline(a)
    found = river(a)
    return dict(size=[a.shape[1], a.shape[0]], skyline=[None if y is None else round(y, 2) for y in line],
                river=None if found is None else dict(area=round(found["area"], 5),
                                                      middle=[round(v, 1) for v in found["middle"]],
                                                      loop=[[round(x, 1), round(y, 1)] for x, y in found["loop"]]))


def main(argv):
    out = read(argv[0])
    if "--overlay" in argv:
        from PIL import Image, ImageDraw
        a = grey(argv[0])
        im = Image.fromarray((a * 255).astype("uint8")).convert("RGB")
        draw = ImageDraw.Draw(im)
        for x, y in enumerate(out["skyline"]):
            if y is not None:
                draw.point((x, y - 3), fill=(255, 0, 0))
        if out["river"]:
            draw.line([tuple(p) for p in out["river"]["loop"]] + [tuple(out["river"]["loop"][0])], fill=(0, 160, 255))
        im.save(argv[argv.index("--overlay") + 1])
    text = json.dumps(out, separators=(",", ":"))
    if "--out" in argv:
        Path(argv[argv.index("--out") + 1]).write_text(text + "\n")
    read_ = sum(y is not None for y in out["skyline"])
    print(f"skyline read in {read_} of {len(out['skyline'])} columns; river "
          + ("not found" if out["river"] is None else f"{100 * out['river']['area']:.2f} % of the picture, "
             f"middle at {out['river']['middle']}, {len(out['river']['loop'])} corners"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
