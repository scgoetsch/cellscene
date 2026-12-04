#!/usr/bin/env python3
"""fit.py -- the six FITTED numbers of scene.py, from the skyline of the photograph.

    measured                                             fitted
    -------------------------------------------------    -----------------------------------
    the row of the skyline in each column of the         where the camera stood (2: on the map),
    photograph (reference/measured.json, by measure.py)  its heading, tilt and roll, and its
                                                         focal length over the frame's width

For a camera standing at a place, ground.py gives the skyline as the steepest slope up to the
terrain along every bearing; the camera turns those directions into a line across the frame;
what is fitted is the distance ACROSS that line to the measured one (on a steep flank a
column's row says little), with large misses counted less (a cloud on a summit, a scratch).
The full grid search does not know the overlook. The recorded illustration uses the optional
local starts near the reported modern viewpoint, not this unconstrained search.

    python examples/tetons/fit.py              search the whole valley floor, refine from the
                                               best five places found, print each
    python examples/tetons/fit.py --check      exit 1 unless scene.py holds the fit
    python examples/tetons/fit.py --spread     how far the fit moves when a ninth of the
                                               skyline is left out, a ninth at a time

Standard library only. Slow (minutes): the terrain is read in pure Python.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

if __package__:
    from . import ground, scene
else:
    import ground
    import scene

HERE = Path(__file__).resolve().parent
NAMES = ("east", "north", "HEADING", "TILT", "ROLL", "FOCAL")
PLACES = (5, 5, 3, 3, 3, 4)          # decimals kept in scene.py: latitude, longitude, then these
EVERY = 4                            # one column in this many is fitted to
BEARINGS = 0.05                      # degrees between the bearings the skyline is worked out on
RANGE_MIN = scene.RANGE_MIN          # m: fit the range, not nearby valley/foreground terrain
SOFT = 3.0                           # px: a miss this large counts half
STEPS = (25.0, 25.0, 0.02, 0.02, 0.02, 0.002)       # for the slopes of the misfit


def photograph():
    """The skyline read off the photograph -> [(x, y)] at the columns' centres."""
    measured = json.loads((HERE / "reference" / "measured.json").read_text(encoding="utf-8"))
    return [(x + 0.5, y) for x, y in enumerate(measured["skyline"]) if y is not None]


_SEEN = {}


def skyline(x, y, eye=scene.EYE, low=180.0, high=360.0):
    """The skyline from a place: [(bearing, slope)] over the western half of the compass."""
    key = (round(x, 3), round(y, 3), eye, low, high)
    if key not in _SEEN:
        if len(_SEEN) > 400:
            _SEEN.clear()
        position = (x, y, ground.height(x, y) + eye - ground.drop(x, y))
        n = round((high - low) / BEARINGS)
        _SEEN[key] = [(low + k * BEARINGS, ground.sight(position, low + k * BEARINGS, near=RANGE_MIN, grow=0.002)[0])
                      for k in range(n + 1)]
    return _SEEN[key]


def line(p, profile=None):
    """The skyline as a camera with settings p = (east, north, heading, tilt, roll, focal)
    draws it -> [(x, y)] across the frame, left to right."""
    cam = scene.camera_at(*p)
    reach = math.degrees(math.atan(0.5 / p[5])) + abs(p[4]) + 3.0
    out = []
    for bearing, slope in profile or skyline(p[0], p[1], low=p[2] - reach, high=p[2] + reach):
        if slope is None or abs((bearing - p[2] + 180) % 360 - 180) > reach:
            continue
        a = math.radians(bearing)
        at = cam.project_direction((math.sin(a), math.cos(a), slope))
        if at:
            out.append(at[:2])
    return out


def misses(p, measured, profile=None):
    """How far each measured point is from the camera's line, across it (px; None where the
    line does not reach)."""
    pts = line(p, profile)
    out, k = [], 0
    for x, y in measured:
        while k + 1 < len(pts) - 1 and pts[k + 1][0] < x:
            k += 1
        while k > 0 and pts[k][0] > x:
            k -= 1
        if len(pts) < 2 or not pts[k][0] <= x <= pts[k + 1][0]:
            out.append(None)
            continue
        (x0, y0), (x1, y1) = pts[k], pts[k + 1]
        steep = (y1 - y0) / (x1 - x0) if x1 > x0 else 0.0
        out.append((y - (y0 + steep * (x - x0))) / math.sqrt(1 + steep * steep))
    return out


def weight(r, soft):
    return 1.0 / (1.0 + (r / soft) ** 2)


def score(res, soft):
    """What the fit makes small: each miss squared, large ones flattened off (Cauchy)."""
    got = [r for r in res if r is not None]
    if len(got) < 0.5 * len(res):
        return float("inf")
    return sum(soft * soft * math.log1p((r / soft) ** 2) for r in got) / len(got)


def solve_linear(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[piv] = m[piv], m[c]
        if abs(m[c][c]) < 1e-300:
            raise ZeroDivisionError("singular")
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [u - f * v for u, v in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]


def turned(measured, focal, tilt=0.0):
    """Measured points as a level camera of this focal length would have them: [(degrees right
    of the heading, slope up)]. The roll is taken as nothing here."""
    w, h = scene.FRAME
    s, c = math.sin(math.radians(tilt)), math.cos(math.radians(tilt))
    out = []
    for x, y in measured:
        across, up = (x - w / 2) / (focal * w), (h / 2 - y) / (focal * w)
        rise, ahead = up * c + s, c - up * s
        out.append((math.degrees(math.atan2(across, ahead)), rise / math.hypot(across, ahead)))
    return out


def slide(profile, some, focal, tilt, headings):
    """The skyline from one place slid along the measured one -> (spread, heading, tilt) at
    the best heading: the spread is the middle distance (as slope) of the measured points
    from the place's skyline, once the middle one is taken off as more tilt."""
    low, step, slopes = profile[0][0], profile[1][0] - profile[0][0], [s for _, s in profile]
    n, best = len(slopes), None
    for heading in headings:
        diff = []
        for right, slope in some:
            f = (heading + right - low) / step
            k = int(f)
            if 0 <= k < n - 1 and slopes[k] is not None and slopes[k + 1] is not None:
                diff.append(slope - (slopes[k] + (slopes[k + 1] - slopes[k]) * (f - k)))
        if len(diff) < 0.9 * len(some):
            continue
        diff.sort()
        mid = diff[len(diff) // 2]
        spread = sorted(abs(d - mid) for d in diff)[len(diff) // 2]
        if best is None or spread < best[0]:
            best = (spread, heading, tilt + math.degrees(math.atan(mid)))
    return best


FOCALS = (0.8, 0.95, 1.1, 1.25, 1.4, 1.6, 1.85)


def rough(x, y, measured):
    """A first heading, tilt and focal length for a camera at (x, y) -> (spread in px, the six
    numbers): the best of a coarse sweep over headings and focal lengths, or None where the
    terrain does not reach."""
    if ground.height(x, y) is None:
        return None
    position = (x, y, ground.height(x, y) + scene.EYE - ground.drop(x, y))
    profile = [(190.0 + 0.2 * k, ground.sight(position, 190.0 + 0.2 * k, near=RANGE_MIN, step=40.0)[0])
               for k in range(801)]
    some, best = measured[::max(1, len(measured) // 80)], None
    for focal in FOCALS:
        first = slide(profile, turned(some, focal), focal, 0.0, [200.0 + 0.25 * k for k in range(561)])
        if first is None:
            continue
        again = slide(profile, turned(some, focal, first[2]), focal, first[2],
                      [first[1] - 2.0 + 0.1 * k for k in range(41)])
        for spread, heading, tilt in (first, again or first):
            if best is None or spread * focal < best[0]:
                best = (spread * focal * scene.FRAME[0], [x, y, heading, tilt, 0.0, focal])
    return best


def search(measured, say=None, spacing=1000.0, fine=250.0, keep=3):
    """Every place on a grid over the valley, tried with rough(); then a finer grid about the
    best few -> [(spread, six numbers)], best first. No place is preferred beforehand."""
    west, south, east, north = [g for g in ground.grids() if g.name == "valley"][0].bounds()
    (x0, y0), (x1, y1) = ground.flat(south, west), ground.flat(north, east)
    found = []
    nx, ny = int((x1 - x0) // spacing), int((y1 - y0) // spacing)
    for j in range(1, ny):
        for i in range(1, nx):
            got = rough(x0 + i * spacing, y0 + j * spacing, measured)
            if got:
                found.append(got)
        if say:
            say(f"  searched {j} of {ny - 1} rows of the valley; best so far "
                f"{min(found)[0]:.1f} px at {min(found)[1][0]:+.0f} east, {min(found)[1][1]:+.0f} north")
    found.sort(key=lambda f: f[0])
    closer = []
    for _, p in found[:keep]:
        n = int(spacing / fine)
        for j in range(-n, n + 1):
            for i in range(-n, n + 1):
                if i or j:
                    got = rough(p[0] + i * fine, p[1] + j * fine, measured)
                    if got:
                        closer.append(got)
    return sorted(found + closer, key=lambda f: f[0])


def refine(p, measured, soft=SOFT, rounds=40, say=None):
    """Levenberg and Marquardt's method on the six numbers, from p."""
    p = list(p)
    res = misses(p, measured)
    now, damp = score(res, soft), 1e-2
    for it in range(rounds):
        jac = []
        for k, h in enumerate(STEPS):
            q = p[:]
            q[k] += h
            jac.append([None if (a is None or b is None) else (b - a) / h for a, b in zip(res, misses(q, measured))])
        rows = [i for i, r in enumerate(res) if r is not None and all(col[i] is not None for col in jac)]
        w = [weight(res[i], soft) for i in rows]
        ata = [[sum(wi * jac[a][i] * jac[b][i] for wi, i in zip(w, rows)) for b in range(6)] for a in range(6)]
        atb = [-sum(wi * jac[a][i] * res[i] for wi, i in zip(w, rows)) for a in range(6)]
        moved = False
        for _ in range(8):
            try:
                step = solve_linear([[ata[a][b] + (damp * ata[a][a] if a == b else 0.0) for b in range(6)]
                                     for a in range(6)], atb)
            except ZeroDivisionError:
                damp *= 10
                continue
            q = [u + v for u, v in zip(p, step)]
            try:
                trial = misses(q, measured)
            except (TypeError, ValueError):          # off the terrain
                damp *= 10
                continue
            then = score(trial, soft)
            if then < now:
                small = all(abs(s) < 0.02 * h for s, h in zip(step, STEPS))
                p, res, now, damp, moved = q, trial, then, max(damp / 5, 1e-6), True
                break
            damp *= 5
        if say:
            say(f"    round {it + 1}: misfit {now:.3f}, east {p[0]:.0f} north {p[1]:.0f} heading {p[2]:.3f} "
                f"tilt {p[3]:.3f} roll {p[4]:.3f} focal {p[5]:.4f}")
        if not moved or small:
            break
    return p, now


def fit(measured, say=None, tries=5, apart=600.0):
    """Search the valley, then refine from the best few places that are `apart` metres from
    one another -> [(the six numbers, the misfit, the place it started from)], best first.
    Large misses are flattened off at 30, 10 and then SOFT px."""
    starts = []
    for _, p in search(measured, say):
        if all(math.hypot(p[0] - q[0], p[1] - q[1]) >= apart for q in starts):
            starts.append(p)
        if len(starts) == tries:
            break
    out = []
    for start in starts:
        p = start
        for soft in (30.0, 10.0, SOFT):
            p, now = refine(p, measured, soft)
        out.append((p, now, start))
        if say:
            say(f"  from {start[0]:+.0f} east, {start[1]:+.0f} north: misfit {now:.3f} at "
                f"{p[0]:+.0f} east, {p[1]:+.0f} north")
    return sorted(out, key=lambda f: f[1])


def summary(p, measured):
    res = [r for r in misses(p, measured) if r is not None]
    near = [r for r in res if abs(r) <= 3 * SOFT]
    mid = sorted(abs(r) for r in res)[len(res) // 2]
    return dict(columns=len(res), within=len(near), median=mid,
                rms=math.sqrt(sum(r * r for r in near) / len(near)))


def held():
    """What scene.py holds, as the fit's six numbers."""
    x, y = ground.flat(*scene.PLACE)
    return [x, y, scene.HEADING, scene.TILT, scene.ROLL, scene.FOCAL]


# Starting coordinate only: OpenStreetMap node 5057414622, modern Snake River Overlook.
OVERLOOK = (43.7538993, -110.624091)
SEEDS = [(0,0,f) for f in (1.16,1.24,1.32,1.40,1.50)] + [(-250,0,1.24),(250,0,1.24),(0,-250,1.24),(0,250,1.24)]


def local_fit(measured, say=print):
    """Nine local starts: conditional fit, not an unconstrained valley search."""
    x, y = ground.flat(*OVERLOOK)
    rows = []
    for dx, dy, focal in SEEDS:
        p = [x+dx, y+dy, 261.0, -1.5, 0.0, focal]
        for soft in (20.0, 8.0, SOFT):
            p, cost = refine(p, measured, soft, rounds=20)
        say(f'start {dx:+d},{dy:+d} m and focal {focal:.2f}: cost {cost:.3f}, {ground.latlon(*p[:2])}, {p[2:]}')
        rows.append((cost, p))
    return min(rows)[1]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    measured = photograph()[::EVERY]
    if "--near-overlook" in argv:
        p = local_fit(measured)
        print('best:', ground.latlon(*p[:2]), p[2:], summary(p, measured))
        return 0
    if "--check" in argv:
        p, _ = refine(held(), measured)
        lat, lon = ground.latlon(p[0], p[1])
        got = [round(lat, PLACES[0]), round(lon, PLACES[1])] + [round(v, n) for v, n in zip(p[2:], PLACES[2:])]
        want = [*scene.PLACE, scene.HEADING, scene.TILT, scene.ROLL, scene.FOCAL]
        slack = (2e-5, 2e-5, 2e-3, 2e-3, 2e-3, 2e-4)
        bad = [f"{name}: scene.py has {w}, the fit gives {g}"
               for name, g, w, s in zip(("latitude", "longitude") + NAMES[2:], got, want, slack) if abs(g - w) > s]
        print("\n".join(bad) or "scene.py holds the fit")
        return 1 if bad else 0
    if "--spread" in argv:
        base = held()
        xs = sorted(x for x, _ in measured)
        cuts = [xs[0] + (xs[-1] - xs[0]) * k / 9 for k in range(10)]
        for k in range(9):
            some = [m for m in measured if not cuts[k] <= m[0] < cuts[k + 1]]
            p, _ = refine(base, some)
            print(f"without columns {cuts[k]:6.0f} to {cuts[k + 1]:6.0f}: {p[0] - base[0]:+7.1f} m east, "
                  f"{p[1] - base[1]:+7.1f} m north, focal {p[5]:.4f}")
        return 0
    print("searching the valley floor, a place every kilometre, then every 250 m about the best:")
    for p, now, start in fit(measured, say=print):
        lat, lon = ground.latlon(p[0], p[1])
        s = summary(p, measured)
        print(f"from {start[0]:+.0f} m east, {start[1]:+.0f} m north of the origin:\n"
              f"  PLACE = ({lat:.5f}, {lon:.5f})  HEADING = {p[2]:.3f}  TILT = {p[3]:.3f}  ROLL = {p[4]:.3f}  "
              f"FOCAL = {p[5]:.4f}\n  misfit {now:.3f}; {s['within']} of {s['columns']} columns within "
              f"{3 * SOFT:.0f} px, rms {s['rms']:.2f} px across the skyline, median {s['median']:.2f} px")
    return 0


if __name__ == "__main__":
    sys.exit(main())
