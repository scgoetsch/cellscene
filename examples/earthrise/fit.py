#!/usr/bin/env python3
"""fit.py -- the six FITTED numbers of scene.py, from six measurements of the photograph.

    measured                                                      fitted
    -------------------------------------------------------      --------------------------
    the Earth's centre in the frame, x and y                      where the camera pointed (2)
    the tilt of the lunar horizon                                 the camera's roll
    the Earth's radius in the frame                               the field of view
    the horizon's height in the frame, under the middle           the spacecraft's longitude
    which way the Sun lies across the Earth's disc                the spacecraft's latitude

Five of the six are measure.py's, read off NASA's copy (reference/measured.json). The Earth's
radius is not: in that copy the level measure.py reads lies in a faint glow outside the edge,
so the radius comes from the film's own 16-bit scan (limb.py, reference/limb.json), as a
share of the copy's width.

Six unknowns and six measurements, so the fit is exact and proves nothing by itself. What it
did not use -- the Earth's phase, the caption's "near 110 degrees east", the lens -- is in
report.py. Newton's method with a numerical Jacobian; standard library only.

    python examples/earthrise/fit.py            print the six numbers
    python examples/earthrise/fit.py --check    exit 1 unless scene.py holds them
    python examples/earthrise/fit.py --datum    the height that levels the invented ground
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import scene

HERE = Path(__file__).resolve().parent
NAMES = ("LONGITUDE", "LATITUDE", "AZIMUTH", "ELEVATION", "ROLL", "FOCAL")
PLACES = (3, 3, 4, 4, 4, 5)          # decimals kept in scene.py


def on_the_film(measured):
    """A measurement of NASA's copy, with the Earth's radius the film's own scan has."""
    limb = json.loads((HERE / "reference" / "limb.json").read_text(encoding="utf-8"))
    return dict(measured, earth_radius=limb["earth_radius_of_the_copys_width"],
                earth_radius_in_the_copy=measured["earth_radius"])


def photograph():
    """The six measurements the fit is made to: five of NASA's copy, and the film's radius."""
    return on_the_film(json.loads((HERE / "reference" / "measured.json").read_text(encoding="utf-8")))


def target(measured):
    return [measured["earth_centre"][0], measured["earth_centre"][1], measured["earth_radius"],
            measured["horizon_at_centre"][1], measured["horizon_tilt_deg"],
            measured["sun_direction_deg"]]


def predicted(x, lens=None):
    """The six numbers a camera with these settings would give. `lens` is (coefficients, the
    frame's width on the film in mm) and, if wanted, where its axis meets the film: the camera
    then bends the picture as that lens does (scene.Bent), and the Earth's circle is fitted to
    the sunward arc as the measuring fits it."""
    camera = scene.make_camera(scene.HEAVENS, *x)
    if lens is None:
        return target(scene.expected(camera, scene.HEAVENS))
    return target(scene.expected(scene.Bent(camera, *lens), scene.HEAVENS, sunward=True))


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


def fit(measured, start=None, say=None, lens=None):
    want = target(measured)
    x = list(start or (110.0, -9.0, 270.0, -17.0, 0.0, 4.5))
    steps = (0.01, 0.01, 0.01, 0.01, 0.01, 0.001)
    for round_ in range(30):
        got = predicted(x, lens)
        miss = [w - g for w, g in zip(want, got)]
        worst = max(abs(m) for m in miss)
        if say:
            say(f"  round {round_}: worst miss {worst:.2e}")
        if worst < 1e-9:
            break
        columns = []
        for i in range(6):
            y = x[:]
            y[i] += steps[i]
            columns.append([(p - g) / steps[i] for p, g in zip(predicted(y, lens), got)])
        jac = [[columns[j][i] for j in range(6)] for i in range(6)]
        dx = solve(jac, miss)
        scale = min(1.0, 5.0 / max(abs(d) for d in dx[:5]))       # no step over 5 degrees
        x = [v + scale * d for v, d in zip(x, dx)]
    else:
        raise RuntimeError("the fit did not settle")
    return x


def pinhole_leaves_out(k, width, measured=None, axis=(0.0, 0.0)):
    """What the fit would have found had the camera's lens bent the picture as a lens with these
    coefficients does (scene.SISTER_LENSES), on a frame `width` mm wide on the film, the lens's
    axis meeting the film `axis` mm across and down from the frame's centre.

    The six numbers are fitted twice, each time with the Earth's circle fitted to the sunward
    arc: through a lens that does not bend, and through this one. -> the focal length at the
    centre of the frame that the bent camera has (in frame widths), how much longer the
    pinhole's is (a share), where the spacecraft is put, and how far that is from where the
    pinhole puts it (km on the Moon)."""
    import math

    import sky
    measured = measured or photograph()
    start = [getattr(scene, n) for n in NAMES]
    plain = fit(measured, start, lens=(scene.NO_BEND, width))
    bent = fit(measured, start, lens=(k, width, axis))
    east = (bent[0] - plain[0]) * sky.cosd(plain[1])
    return dict(focal=bent[5], pinhole_is_long_by=plain[5] / bent[5] - 1,
                longitude=bent[0], latitude=bent[1],
                moved_km=math.radians(math.hypot(east, bent[1] - plain[1])) * sky.MOON_RADIUS,
                plain=plain, bent=bent)


def datum():
    """How far the invented ground has to be lowered (km, negative) for its skyline to sit, on
    average across the frame, where the smooth Moon's edge does."""
    import bisect
    import math

    import sky
    keep = scene.DATUM
    try:
        scene.DATUM = 0.0
        scene.skyline.cache_clear()
        limb = scene.moon_limb(scene.camera(), scene.HEAVENS)
        xs = [q[0] for q in limb]
        gaps = []
        for x in range(10, int(scene.FRAME) - 9, 6):
            i = max(1, min(len(xs) - 1, bisect.bisect(xs, x)))
            (xa, ya), (xb, yb) = limb[i - 1], limb[i]
            gaps.append(scene.skyline_at(x) - (ya + (yb - ya) * (x - xa) / (xb - xa)))
    finally:
        scene.DATUM = keep
        scene.skyline.cache_clear()
    far = math.sqrt(2 * sky.MOON_RADIUS * scene.ALTITUDE + scene.ALTITUDE ** 2)
    return sum(gaps) / len(gaps) * far / (scene.FOCAL * scene.FRAME)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--datum" in argv:
        value = datum()
        same = abs(value - scene.DATUM) < 0.0051
        print(f"DATUM      = {value:.2f}" + ("" if same else f"    scene.py has {scene.DATUM}"))
        return 0 if same else 1
    x = fit(photograph(), say=None if "--check" in argv else print)
    held = [getattr(scene, n) for n in NAMES]
    wrong = 0
    for name, value, places, has in zip(NAMES, x, PLACES, held):
        same = abs(value - has) <= 0.51 * 10 ** -places
        wrong += not same
        print(f"{name:10s} = {value:.{places}f}" + ("" if same else f"    scene.py has {has}"))
    if "--check" in argv:
        print("fit: scene.py holds the fitted numbers" if not wrong
              else f"fit: {wrong} of 6 numbers in scene.py are not what the photograph gives")
        return 1 if wrong else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
