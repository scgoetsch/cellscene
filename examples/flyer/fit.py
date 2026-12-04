"""fit.py -- where the camera stood, from the photograph.

    python fit.py              # the fit, how well it is pinned, and the test of it
    python fit.py --quick      # the fit only

What is fitted, fourteen numbers: the lens's place in the machine's axes (3), which way it
pointed and how it was turned (3), its focal length (1), how far behind the leading edge the
rear uprights stand (1), and where six pairs of uprights stand across the wings (6).

What they are fitted to, thirty-four readings of the photograph (measure.py): the two ends of
each wing's band, each trailing edge's height at nine places, and where six pairs of uprights
cross a line between the wings. The machine's span, chord, gap and droop are the record's.

The test, on what the fit was not given: the same fit with the gap between the wings and the
droop of their tips left free. The record has both; the photograph should return them.

Standard library only.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent.parent)) if p not in sys.path]

if __package__:
    from . import scene
else:
    import scene

# How far each kind of reading is trusted, in widths of the frame. An end depends on how a
# wing's tip is rounded, which is invented; an edge and an upright are read to a pixel or less.
SIGMA = dict(end=0.0020, edge=0.0003, upright=0.0004)
NAMES = ("camera x (ft)", "camera y (ft)", "camera z (ft)", "heading (deg)", "tilt (deg)", "roll (deg)",
         "focal (widths)", "rear spar (ft)") + tuple(f"uprights {k + 1} (ft)" for k in range(6))
STEPS = (0.05, 0.05, 0.05, 0.01, 0.01, 0.01, 0.002, 0.01) + (0.01,) * 6
EXTRA = dict(gap=0.005, droop=0.005)        # the two the test leaves free, and their steps


def photograph():
    """measure.py's reading of the photograph, as kept in reference/measured.json."""
    return json.loads((HERE / "reference" / "measured.json").read_text(encoding="utf-8"))


def pack(s, free=()):
    return list(s.camera) + [s.heading, s.tilt, s.roll, s.focal, s.rear_spar] + list(s.stations) \
        + [getattr(s, name) for name in free]


def unpack(values, free=(), base=None):
    base = base or scene.setup()
    return base.changed(camera=tuple(values[:3]), heading=values[3], tilt=values[4], roll=values[5],
                        focal=values[6], rear_spar=values[7], stations=tuple(values[8:14]),
                        **{name: values[14 + k] for k, name in enumerate(free)})


def target(measured):
    """The readings the fit uses -> {what: (value, sigma)}."""
    return {what: (value, SIGMA[kind]) for what, value, kind in scene.numbers(measured)}


def residuals(s, aim):
    model = {what: value for what, value, _ in scene.numbers(scene.expected(s, thickness=False))}
    return [(model[what] - value) / sigma for what, (value, sigma) in aim.items()]


def solve_linear(a, b):
    n = len(b)
    a = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i]))
        if abs(a[p][i]) < 1e-300:
            raise ZeroDivisionError("the readings do not pin every number")
        a[i], a[p] = a[p], a[i]
        for r in range(n):
            if r != i:
                k = a[r][i] / a[i][i]
                a[r] = [u - k * v for u, v in zip(a[r], a[i])]
    return [a[i][n] / a[i][i] for i in range(n)]


def fit(measured, start=None, free=(), rounds=60, say=None):
    """Least squares -> (Setup, dict): the description that best gives the readings, and how
    well. `free` names extra numbers of the Setup to let move as well."""
    aim = target(measured)
    steps = list(STEPS) + [EXTRA[name] for name in free]
    p = pack(start or scene.setup(), free)
    r = residuals(unpack(p, free), aim)
    cost, damp = sum(v * v for v in r), 1e-3
    jac = None
    for round_ in range(rounds):
        jac = []
        for k, step in enumerate(steps):
            q = p[:]
            q[k] += step
            jac.append([(b - a) / step for a, b in zip(r, residuals(unpack(q, free), aim))])
        n = len(p)
        jtj = [[sum(u * v for u, v in zip(jac[i], jac[j])) for j in range(n)] for i in range(n)]
        g = [sum(u * v for u, v in zip(jac[i], r)) for i in range(n)]
        better = False
        while damp < 1e9:
            lhs = [[jtj[i][j] + (damp * jtj[i][i] if i == j else 0.0) for j in range(n)] for i in range(n)]
            move = solve_linear(lhs, [-v for v in g])
            q = [a + b for a, b in zip(p, move)]
            try:
                r2 = residuals(unpack(q, free), aim)
            except (TypeError, ValueError, ZeroDivisionError):
                r2 = None
            if r2 is not None and sum(v * v for v in r2) < cost:
                gain = cost - sum(v * v for v in r2)
                p, r, cost, damp, better = q, r2, cost - gain, damp / 3, True
                break
            damp *= 4
        if say:
            say(f"  round {round_ + 1}: chi-square {cost:.2f}")
        if not better or gain < 1e-7 * (1 + cost):
            break
    n, m = len(p), len(r)
    spread = None
    if m > n:
        jtj = [[sum(u * v for u, v in zip(jac[i], jac[j])) for j in range(n)] for i in range(n)]
        try:
            inverse = [solve_linear(jtj, [1.0 if i == j else 0.0 for i in range(n)]) for j in range(n)]
            spread = [(max(0.0, inverse[i][i]) * cost / (m - n)) ** 0.5 for i in range(n)]
        except ZeroDivisionError:
            spread = None
    s = unpack(p, free)
    names = list(NAMES) + list(free)
    worst = max(zip(aim, r), key=lambda q: abs(q[1]))
    kinds = {what: kind for what, _, kind in scene.numbers(measured)}
    rms = {}
    for kind in SIGMA:
        off = [v * SIGMA[kind] for what, v in zip(aim, r) if kinds[what] == kind]
        rms[kind] = (sum(v * v for v in off) / len(off)) ** 0.5
    return s, dict(chi2=cost, readings=m, numbers=n, values=dict(zip(names, p)),
                   spread=dict(zip(names, spread)) if spread else None, rms=rms,
                   worst=(worst[0], worst[1] * aim[worst[0]][1]))


def distance(s):
    """How far the lens was from the middle of the machine (half way up, half way along the chord)."""
    middle = (scene.CHORD / 2, 0.0, s.gap / 2)
    return sum((a - b) ** 2 for a, b in zip(s.camera, middle)) ** 0.5


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    measured = photograph()
    print("fit: the camera, from the photograph")
    s, info = fit(measured, say=print if "--verbose" in argv else None)
    for name, value in info["values"].items():
        about = f"  +/- {info['spread'][name]:.3f}" if info["spread"] else ""
        print(f"  {name:18s}{value:10.4f}{about}")
    print(f"  {info['readings']} readings, {info['numbers']} numbers, chi-square {info['chi2']:.1f}; "
          f"the lens was {distance(s):.1f} ft from the middle of the machine")
    print("  left over, in widths of the frame: " + ", ".join(f"{k}s {v:.5f}" for k, v in info["rms"].items())
          + f"; worst {info['worst'][0]} by {info['worst'][1]:+.5f}")
    if "--quick" in argv:
        return 0
    print("the test: the same, with the gap and the droop left free")
    t, tinfo = fit(measured, start=s, free=("gap", "droop"))
    for name, record in (("gap", scene.GAP), ("droop", scene.DROOP)):
        print(f"  {name:6s} the photograph gives {tinfo['values'][name]:.3f} ft +/- {tinfo['spread'][name]:.3f}; "
              f"the record has {record:.2f} ft")
    print(f"  focal {t.focal:.3f}, the lens {distance(t):.1f} ft away, chi-square {tinfo['chi2']:.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
