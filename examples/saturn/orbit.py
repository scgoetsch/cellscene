"""orbit.py -- where the Sun stands in Saturn's sky on a date, and Saturn's own axes.

    import orbit
    jd = orbit.julian_day(2004, 10, 6, 12.0)
    orbit.sun_latitude(jd)          # the Sun's height over the ring plane, degrees (south is negative)
    axes = orbit.axes(jd)           # Saturn's frame: x toward the Sun along the ring plane, z the pole
    orbit.seen_from_saturn(axes, v) # a direction given in the sky's frame -> (latitude, longitude from the Sun)

Saturn goes round the Sun on an ellipse whose six elements, and their drift per century, are
JPL's "Approximate Positions of the Planets", table 1 (valid 1800 to 2050; JPL states its error
for Saturn as 600 arc seconds in right ascension). The pole is the IAU's, as NASA's planetary
constants kernel pck00010.tpc gives it. Both are quoted in reference/README.md with where they
were read. Vectors are in the frame of the Earth's equator at J2000 (ICRF to the accuracy
wanted here), the frame JPL Horizons gives its vectors in.

Standard library only.
"""
from __future__ import annotations

import math

# DOCUMENTED. JPL, Approximate Positions of the Planets, table 1: the element at J2000 and its
# change per Julian century. a in au; the angles in degrees.
ELEMENTS = dict(a=(9.53667594, -0.00125060), e=(0.05386179, -0.00050991),
                inclination=(2.48599187, 0.00193609), mean_longitude=(49.95424423, 1222.49362201),
                perihelion=(92.59887831, -0.41897216), node=(113.66242448, -0.28867794))
OBLIQUITY = 23.43928                # degrees: the ecliptic's tilt to the equator at J2000 (the same page)
# DOCUMENTED. NASA NAIF pck00010.tpc, BODY699_POLE_RA and BODY699_POLE_DEC: degrees at J2000
# and per Julian century.
POLE_RA = (40.589, -0.036)
POLE_DEC = (83.537, -0.004)
AU = 149597870.7                    # km (IAU 2012)


def julian_day(year, month, day, hours=0.0):
    """The Julian day of a Gregorian date."""
    a = (14 - month) // 12
    y, m = year + 4800 - a, month + 12 * a - 3
    whole = day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    return whole - 0.5 + hours / 24.0


def centuries(jd):
    return (jd - 2451545.0) / 36525.0


def _kepler(mean, e):
    """The eccentric anomaly, radians, for a mean anomaly in radians."""
    big = mean + e * math.sin(mean)
    for _ in range(12):
        big -= (big - e * math.sin(big) - mean) / (1 - e * math.cos(big))
    return big


def saturn_from_sun(jd):
    """Saturn's place from the Sun, km, in the equator's frame at J2000."""
    t = centuries(jd)
    a, e, inc, lon, peri, node = (ELEMENTS[k][0] + ELEMENTS[k][1] * t for k in
                                  ("a", "e", "inclination", "mean_longitude", "perihelion", "node"))
    w, m = math.radians(peri - node), math.radians((lon - peri + 180.0) % 360.0 - 180.0)
    inc, node = math.radians(inc), math.radians(node)
    big = _kepler(m, e)
    px, py = a * (math.cos(big) - e), a * math.sqrt(1 - e * e) * math.sin(big)
    cw, sw, cn, sn, ci, si = math.cos(w), math.sin(w), math.cos(node), math.sin(node), math.cos(inc), math.sin(inc)
    x = (cw * cn - sw * sn * ci) * px + (-sw * cn - cw * sn * ci) * py
    y = (cw * sn + sw * cn * ci) * px + (-sw * sn + cw * cn * ci) * py
    z = sw * si * px + cw * si * py
    eps = math.radians(OBLIQUITY)
    return (x * AU, (y * math.cos(eps) - z * math.sin(eps)) * AU, (y * math.sin(eps) + z * math.cos(eps)) * AU)


def unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def dot(a, b):
    return sum(p * q for p, q in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def pole(jd):
    """Saturn's north pole, a unit vector."""
    t = centuries(jd)
    ra, dec = math.radians(POLE_RA[0] + POLE_RA[1] * t), math.radians(POLE_DEC[0] + POLE_DEC[1] * t)
    return (math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec))


def toward_sun(jd):
    """The direction of the Sun from Saturn, a unit vector."""
    return unit(tuple(-c for c in saturn_from_sun(jd)))


def axes(jd, sun=None):
    """Saturn's own frame for a date, as three unit vectors in the sky's frame: z is the north
    pole, x lies in the ring plane under the Sun, y = z cross x. In it the Sun stands at
    longitude 0. `sun` overrides the direction of the Sun (to use someone else's)."""
    z, s = pole(jd), (toward_sun(jd) if sun is None else unit(sun))
    x = unit(tuple(a - dot(s, z) * b for a, b in zip(s, z)))
    return (x, cross(z, x), z)


def seen_from_saturn(frame, v):
    """A direction in the sky's frame -> (latitude over the ring plane, longitude from the Sun's
    meridian, counted the way Saturn turns), degrees."""
    x, y, z = (dot(unit(v), a) for a in frame)
    return math.degrees(math.asin(max(-1.0, min(1.0, z)))), math.degrees(math.atan2(y, x))


def sun_latitude(jd):
    """The Sun's latitude over Saturn's ring plane, degrees: negative when it lights the south."""
    return seen_from_saturn(axes(jd), toward_sun(jd))[0]
