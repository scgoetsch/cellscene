#!/usr/bin/env python3
"""fit.py -- the half-arm that lies closest on the photograph's average half-arm.

    python examples/snowflake/fit.py            fit, and print the numbers for scene.py
    python examples/snowflake/fit.py --check    are scene.py's numbers the fitted ones?

The photograph's twelve half-arms, laid on one another, give for every place the share of the
twelve that have ice there (reference/measured.json, written by measure.py). The description
is a few straight-sided pieces; this starts from twenty numbers read off that average by eye
(START) and moves them, one at a time and by smaller and smaller steps, until no move brings
the described ice closer to it. "Closer" is
scene.apart(): the area on which the two differ, as a share of the photograph's ice.

That the fit ends close says the pieces can be laid on this crystal's average. It does not
say the average is the crystal: report.py sets the description beside each of the twelve
real half-arms, which the fit was not given one by one. Needs NumPy.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import scene  # noqa: E402

MEASURED = HERE / "reference" / "measured.json"
PLACES = 4
# (what it is in scene.py, the least it may be)
NAMES = (("PLATE", 0.05), ("RIB", 0.005), ("SPEAR_FROM", 0.5), ("SPEAR_WIDEST", 0.6), ("SPEAR", 0.005),
         ("inner.at", 0.05), ("inner.length", 0.02), ("inner.wide.0", 0.005), ("inner.wide.1", 0.005),
         ("ring.at", 0.2), ("ring.length", 0.1), ("ring.wide.0", 0.005), ("ring.wide.1", 0.005),
         ("outer.at", 0.5), ("outer.length", 0.02), ("outer.wide.0", 0.005), ("outer.wide.1", 0.005),
         ("twig.at", 0.02), ("twig.length", 0.02), ("twig.wide", 0.005))


# Where the fit starts: read off a drawing of the average half-arm by eye.
START = (0.31, 0.025, 0.79, 0.85, 0.035,
         0.20, 0.17, 0.04, 0.035,
         0.40, 0.41, 0.06, 0.07,
         0.67, 0.13, 0.05, 0.045,
         0.28, 0.13, 0.04)
CLOSE = 0.002           # arm lengths: scene.py's numbers are the fit's if they are this close


def read(sc=scene):
    out = []
    for name, _ in NAMES:
        part = name.split(".")
        if len(part) == 1:
            out.append(getattr(sc, name))
        elif part[0] == "twig":
            out.append(sc.TWIG[part[1]])
        else:
            b = next(b for b in sc.BRANCHES if b["name"] == part[0])
            out.append(b[part[1]] if len(part) == 2 else b[part[1]][int(part[2])])
    return out


class Described:
    """scene.py with other numbers for the half-arm: what the fit tries."""

    def __init__(self, x):
        for key in dir(scene):
            if key.isupper():
                setattr(self, key, getattr(scene, key))
        self.BRANCHES = tuple(dict(b, wide=tuple(b["wide"])) for b in scene.BRANCHES)
        self.TWIG = dict(scene.TWIG)
        for (name, _), v in zip(NAMES, x):
            part = name.split(".")
            if len(part) == 1:
                setattr(self, name, v)
            elif part[0] == "twig":
                self.TWIG[part[1]] = v
            else:
                b = next(b for b in self.BRANCHES if b["name"] == part[0])
                if len(part) == 2:
                    b[part[1]] = v
                else:
                    wide = list(b["wide"])
                    wide[int(part[2])] = v
                    b["wide"] = tuple(wide)

    def crystal(self):
        return _with(self, scene.crystal)


def _with(sc, fn):
    """Run one of scene.py's functions with `sc`'s numbers in place of scene.py's own."""
    kept = {k: getattr(scene, k) for k in dir(scene) if k.isupper()}
    try:
        for k in kept:
            setattr(scene, k, getattr(sc, k))
        return fn()
    finally:
        for k, v in kept.items():
            setattr(scene, k, v)


def grid(sc, np, step_u=0.01, n_u=106, n_phi=30):
    """scene.average() for `sc`, with NumPy: the same points, the same answer, quickly."""
    c, s = math.cos(math.radians(-sc.ARM_DIRECTION)), math.sin(math.radians(-sc.ARM_DIRECTION))
    sub = np.array([1 / 6, 1 / 2, 5 / 6])
    r = ((np.arange(n_u)[:, None] + sub[None, :]) * step_u).reshape(-1)
    a = np.radians((np.arange(n_phi)[:, None] + sub[None, :]).reshape(-1))
    x, y = r[:, None] * np.cos(a)[None, :], r[:, None] * np.sin(a)[None, :]
    ice = np.zeros(x.shape, bool)
    reach = step_u * n_u
    for poly in sc.crystal():
        poly = [(c * px - s * py, s * px + c * py) for px, py in poly]
        xs, ys = [p[0] for p in poly], [p[1] for p in poly]
        if max(xs) <= 0 or max(ys) <= 0 or min(xs) >= reach or min(ys) >= reach:
            continue
        odd = np.zeros(x.shape, bool)
        for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
            if y0 == y1:
                continue
            crosses = (y0 > y) != (y1 > y)
            odd ^= crosses & (x < x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        ice |= odd
    return ice.reshape(n_u, 3, n_phi, 3).mean(axis=(1, 3))


def target():
    return json.loads(MEASURED.read_text(encoding="utf-8"))


def apart(photo, described, np, step_u=0.01):
    w = ((np.arange(photo.shape[0]) + 0.5) * step_u)[:, None]
    return float((w * np.abs(photo - described)).sum() / (w * photo).sum())


def fit(photo=None, start=START, say=None):
    """-> (the twenty numbers, how far the description then is from the photograph's
    average)."""
    import numpy as np
    photo = np.array(target()["average"] if photo is None else photo)
    x = list(start)
    least = [low for _, low in NAMES]

    def score(v):
        return apart(photo, grid(Described(v), np), np)

    best, step = score(x), 0.02
    while step >= 0.0002:
        moved = False
        for i in range(len(x)):
            for d in (step, -step):
                trial = list(x)
                trial[i] = max(least[i], trial[i] + d)
                if trial[1] > trial[4] or trial[2] > trial[3] - 0.01 or trial[3] > scene.TIP - 0.02:
                    continue                    # the spear is wider than the rib, and in order
                got = score(trial)
                if got < best - 1e-7:
                    best, x, moved = got, trial, True
                    break
        if say:
            say(f"  step {step:.4f}: differs on {100 * best:.2f} % of the photograph's ice")
        if not moved:
            step /= 2
    return [round(v, PLACES) for v in x], best


def settled(move=0.004, gain=0.001):
    """Is scene.py's half-arm at rest on the photograph's average: does no one of its twenty
    numbers, moved by `move` either way, bring it closer by `gain` of the ice? -> the moves
    that do. (--check does the whole fit again; this is the quick form of the same question.)"""
    import numpy as np
    photo = np.array(target()["average"])
    held = read()
    best = apart(photo, grid(Described(held), np), np)
    better = []
    for i, (name, low) in enumerate(NAMES):
        for d in (move, -move):
            trial = list(held)
            trial[i] = max(low, trial[i] + d)
            got = apart(photo, grid(Described(trial), np), np)
            if got < best - gain:
                better.append((name, d, best - got))
    return better


def main(argv=None) -> int:
    args = sys.argv[1:] if argv is None else argv
    try:
        import numpy  # noqa: F401
    except ImportError as e:
        print(f"fit: NOT FITTED: {e}. It needs NumPy.", file=sys.stderr)
        return 2
    photo = target()
    held = read()
    if "--check" in args:
        x, best = fit()
        off = [(name, h, v) for (name, _), h, v in zip(NAMES, held, x) if abs(h - v) > CLOSE]
        placed = [("ARM_DIRECTION", scene.ARM_DIRECTION, round(photo["arm_direction_deg"], 2)),
                  ("FIELD_RADIUS", scene.FIELD_RADIUS, round(photo["field"]["radius"], 3)),
                  ("FIELD_OFFSET[0]", scene.FIELD_OFFSET[0], round(photo["field"]["offset"][0], 3)),
                  ("FIELD_OFFSET[1]", scene.FIELD_OFFSET[1], round(photo["field"]["offset"][1], 3))]
        off += [(name, h, v) for name, h, v in placed if abs(h - v) > 1e-9]
        for name, h, v in off:
            print(f"fit: scene.py has {name} = {h}, the photograph gives {v}")
        if not off:
            print(f"fit: scene.py holds the fitted numbers (it differs from the photograph's average "
                  f"half-arm on {100 * best:.1f} % of the ice)")
        return 1 if off else 0
    x, best = fit(say=print)
    for (name, _), v in zip(NAMES, x):
        print(f"  {name:14s} {v:.{PLACES}f}")
    print(f"fit: differs from the photograph's average half-arm on {100 * best:.2f} % of its ice")
    return 0


if __name__ == "__main__":
    sys.exit(main())
