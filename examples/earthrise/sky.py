"""sky.py -- where the Sun, the Earth and the Moon were, and how each was turned.

Low-precision formulae, good to a few tenths of a degree between 1900 and 2100, which is a
fraction of a pixel of the Earth's disc in this scene:

  the Sun      the Astronomical Almanac's low-precision series (0.01 degree)
  the Moon     the Almanac's low-precision series (0.3 degree in longitude, 0.2 in latitude)
  the Earth    Greenwich mean sidereal time and the mean obliquity
  the Moon's   Cassini's laws: its equator is tilted 1.5424 degrees to the ecliptic, with its
  rotation     node opposite the orbit's, and its prime meridian faces the mean Earth

Everything is in one frame: the ecliptic and equinox of date, centred on the Earth, in
kilometres. Times are UT; the minute between UT and the uniform time the series want is
neglected (0.006 degree of the Moon's motion in 1968).

tests/test_earthrise.py compares these with the JPL Horizons ephemeris at four dates.
Standard library only.
"""
from __future__ import annotations

import math

AU = 149597870.7                 # km
EARTH_RADIUS = 6371.0            # km: the mean radius; the Earth is drawn as a sphere
EARTH_EQUATOR = 6378.14          # km: what the Moon's parallax is quoted against
MOON_RADIUS = 1737.4             # km
MOON_TILT = 1.54242              # degrees: the lunar equator to the ecliptic


def sind(a):
    return math.sin(math.radians(a))


def cosd(a):
    return math.cos(math.radians(a))


def julian_day(year, month, day, hours=0.0):
    """Gregorian calendar date and UT hours -> Julian day."""
    a = (14 - month) // 12
    y, m = year + 4800 - a, month + 12 * a - 3
    return (day + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
            - 0.5 + hours / 24.0)


def direction(lon, lat):
    """Longitude and latitude in degrees -> a unit vector."""
    return (cosd(lat) * cosd(lon), cosd(lat) * sind(lon), sind(lat))


def angles(v):
    """A vector -> (longitude 0..360, latitude) in degrees."""
    n = math.sqrt(sum(c * c for c in v))
    return math.degrees(math.atan2(v[1], v[0])) % 360.0, math.degrees(math.asin(v[2] / n))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def combine(*terms):
    """Sum of (scale, vector) pairs."""
    return tuple(sum(k * v[i] for k, v in terms) for i in range(3))


# ---- the Sun and the Moon ----------------------------------------------------------------------
def sun(jd):
    """-> (ecliptic longitude, latitude, distance km) of the Sun from the Earth."""
    n = jd - 2451545.0
    g = 357.528 + 0.9856003 * n
    lon = 280.460 + 0.9856474 * n + 1.915 * sind(g) + 0.020 * sind(2 * g)
    return lon % 360.0, 0.0, AU * (1.00014 - 0.01671 * cosd(g) - 0.00014 * cosd(2 * g))


def moon(jd):
    """-> (ecliptic longitude, latitude, distance km) of the Moon from the Earth's centre."""
    t = (jd - 2451545.0) / 36525.0
    lon = (218.32 + 481267.881 * t
           + 6.29 * sind(135.0 + 477198.87 * t) - 1.27 * sind(259.3 - 413335.36 * t)
           + 0.66 * sind(235.7 + 890534.22 * t) + 0.21 * sind(269.9 + 954397.74 * t)
           - 0.19 * sind(357.5 + 35999.05 * t) - 0.11 * sind(186.5 + 966404.03 * t))
    lat = (5.13 * sind(93.3 + 483202.02 * t) + 0.28 * sind(228.2 + 960400.89 * t)
           - 0.28 * sind(318.3 + 6003.15 * t) - 0.17 * sind(217.6 - 407332.21 * t))
    parallax = (0.9508 + 0.0518 * cosd(135.0 + 477198.87 * t) + 0.0095 * cosd(259.3 - 413335.36 * t)
                + 0.0078 * cosd(235.7 + 890534.22 * t) + 0.0028 * cosd(269.9 + 954397.74 * t))
    return lon % 360.0, lat, EARTH_EQUATOR / sind(parallax)


def obliquity(jd):
    return 23.439 - 0.0000004 * (jd - 2451545.0)


def sidereal_time(jd):
    """Greenwich mean sidereal time, degrees."""
    return (280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360.0


# ---- how the two bodies are turned ---------------------------------------------------------------
def earth_axes(jd):
    """-> (x, y, z): the Earth's own axes as unit vectors in the ecliptic frame. z is the north
    pole, x is where the Greenwich meridian meets the equator, y is 90 degrees east on it."""
    e, q = obliquity(jd), sidereal_time(jd)
    z = (0.0, sind(e), cosd(e))
    x = combine((cosd(q), (1.0, 0.0, 0.0)), (sind(q), (0.0, cosd(e), -sind(e))))
    return x, cross(z, x), z


def moon_axes(jd):
    """-> (x, y, z): the Moon's own axes in the ecliptic frame. z is its north pole, x is the
    middle of the near side (longitude 0), y is 90 degrees east (Mare Crisium's side)."""
    t = (jd - 2451545.0) / 36525.0
    node = 125.0445479 - 1934.1362891 * t          # the orbit's ascending node
    f = 93.2720950 + 483202.0175233 * t            # the Moon's mean distance from that node
    z = (-sind(MOON_TILT) * sind(node), sind(MOON_TILT) * cosd(node), cosd(MOON_TILT))
    rising = (-cosd(node), -sind(node), 0.0)       # where the lunar equator rises through the ecliptic
    x = combine((cosd(f), rising), (sind(f), cross(z, rising)))
    return x, cross(z, x), z


def on_body(axes, lon, lat, radius=1.0):
    """A point at east longitude and latitude on a body with these axes -> ecliptic vector
    from the body's centre."""
    d = direction(lon, lat)
    return combine((radius * d[0], axes[0]), (radius * d[1], axes[1]), (radius * d[2], axes[2]))


def seen_from_body(axes, v):
    """An ecliptic vector -> (east longitude -180..180, latitude) in a body's own axes."""
    lon, lat = angles((dot(v, axes[0]), dot(v, axes[1]), dot(v, axes[2])))
    return (lon + 180.0) % 360.0 - 180.0, lat


class Sky:
    """Everything at one moment."""

    def __init__(self, jd):
        self.jd = jd
        lon, lat, dist = moon(jd)
        self.moon_lon, self.moon_lat, self.moon_distance = lon, lat, dist
        self.moon = tuple(dist * c for c in direction(lon, lat))          # km, from the Earth
        lon, lat, dist = sun(jd)
        self.sun_lon, self.sun_distance = lon, dist
        self.sun = tuple(dist * c for c in direction(lon, lat))
        self.earth_axes, self.moon_axes = earth_axes(jd), moon_axes(jd)

    def toward_sun(self, at=(0.0, 0.0, 0.0)):
        v = tuple(s - p for s, p in zip(self.sun, at))
        n = math.sqrt(dot(v, v))
        return tuple(c / n for c in v)

    @property
    def elongation(self):
        """Degrees between the Sun and the Moon as seen from the Earth's centre: also the
        phase angle of the Earth as seen from the Moon."""
        m = math.sqrt(dot(self.moon, self.moon))
        return math.degrees(math.acos(dot(self.moon, self.toward_sun()) / m))

    @property
    def earth_on_moon(self):
        """(east longitude, latitude) on the Moon that has the Earth overhead: the libration."""
        return seen_from_body(self.moon_axes, tuple(-c for c in self.moon))

    @property
    def sun_on_moon(self):
        return seen_from_body(self.moon_axes, self.toward_sun(self.moon))

    @property
    def moon_on_earth(self):
        """(east longitude, latitude) on the Earth that has the Moon overhead."""
        return seen_from_body(self.earth_axes, self.moon)

    @property
    def sun_on_earth(self):
        return seen_from_body(self.earth_axes, self.sun)
