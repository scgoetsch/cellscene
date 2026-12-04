#!/usr/bin/env python3
"""fit.py -- the camera that took the photograph, from six things measured in it.

    python examples/saturn/fit.py            # fit, and print the six numbers for scene.py
    python examples/saturn/fit.py --check    # exit 0 only if scene.py holds the fitted numbers

Six unknowns: the camera's latitude over the ring plane and its longitude from the Sun's
meridian, how the picture is turned, the lens, and where the camera points (two angles). Six
measurements (reference/measured.json, from measure.py): the ellipse of the A ring's outer
edge (centre, long axis, ratio of the axes, tilt: five numbers) and where the middle of
Saturn's shadow lies on the A ring. Six equations in six unknowns have an exact answer, so that
the answer reproduces the six measurements proves nothing. What the fit was not given is in
report.py: the width of the shadow, Saturn's edge, and where JPL has the spacecraft.

Which side of the rings the camera is on is not something the ellipse can say (an ellipse
looks the same from above and below). The start is south of them, where the picture shows the
camera to be: the rings cross in front of the northern hemisphere.

Standard library only.
"""
from __future__ import annotations

import importlib.util
import json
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

NAMES = ("LATITUDE", "LONGITUDE", "ROLL", "FOCAL", "AIM_RIGHT", "AIM_UP")
KEYS = ("ring_centre", "ring_major", "ring_ratio", "ring_tilt_deg", "shadow_mid_deg")
START = (-20.0, -90.0, 0.0, 15.0, 0.0, 0.0)


def photograph():
    return json.loads((HERE / "reference" / "measured.json").read_text(encoding="utf-8"))


def target(measured):
    """The six numbers the fit is held to."""
    return [*measured["ring_centre"], measured["ring_major"], measured["ring_ratio"],
            measured["ring_tilt_deg"], measured["shadow_mid_deg"]]


def predicted(x):
    return target(scene.expected(scene.make_camera(*x)))


def solve(a, b):
    """Gaussian elimination with pivoting: a x = b."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for i in range(n):
        piv = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[piv] = m[piv], m[i]
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [u - f * v for u, v in zip(m[r], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit(measured, start=None, say=None):
    want = target(measured)
    x = list(start or START)
    steps = (0.01, 0.01, 0.01, 0.001, 0.001, 0.001)
    for round_ in range(40):
        got = predicted(x)
        miss = [w - g for w, g in zip(want, got)]
        worst = max(abs(m) for m in miss)
        if say:
            say(f"  round {round_}: worst miss {worst:.2e}")
        if worst < 1e-7:        # of a frame width, or of a degree: far under a pixel
            break
        columns = []
        for i in range(6):
            y = x[:]
            y[i] += steps[i]
            columns.append([(p - g) / steps[i] for p, g in zip(predicted(y), got)])
        dx = solve([[columns[j][i] for j in range(6)] for i in range(6)], miss)
        scale = min(1.0, 5.0 / max(abs(d) for d in dx))         # no step over 5 degrees
        x = [v + scale * d for v, d in zip(x, dx)]
    else:
        raise RuntimeError("the fit did not settle")
    return x


def main(argv):
    x = fit(photograph(), say=None if "--check" in argv else print)
    held = [getattr(scene, n) for n in NAMES]
    if "--check" in argv:
        off = max(abs(a - b) for a, b in zip(x, held))
        if off > 5e-5:
            print(f"fit: scene.py does not hold the fitted numbers (off by {off:.2e})")
            return 1
        print("fit: scene.py holds the fitted numbers")
        return 0
    for name, value in zip(NAMES, x):
        print(f"{name:10s} = {value:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
