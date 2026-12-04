"""sky.py -- where the Sun, the Earth and the Moon were, and how each was turned.

  the Sun      the Astronomical Almanac's low-precision series (0.01 degree)
  the Moon     the principal terms of the ELP-2000/82 lunar theory, as Meeus tabulates them
               (Astronomical Algorithms, chapter 47): sixty in longitude and distance, sixty in
               latitude. At eight dates from 1910 to 2024 it is within 0.001 degree and 6 km
               of the JPL ephemeris
  the Earth    Greenwich mean sidereal time and the mean obliquity
  the Moon's   Cassini's laws: its equator is tilted 1.5424 degrees to the ecliptic, with its
  rotation     node opposite the orbit's, and its prime meridian faces the mean Earth. The
               Moon's small real wobble about that (the physical libration, under 0.04 degree)
               is left out

Everything is in one frame: the ecliptic and mean equinox of date, centred on the Earth, in
kilometres. Times are UT. The lunar series runs on uniform time, which was 39 seconds ahead of
UT in 1968: delta_t() has NASA's polynomials for the difference, 1900 to 2150.

tests/test_earthrise.py compares these with the JPL Horizons ephemeris at eight dates, and
the lunar series with the worked example its source gives. Standard library only.
"""
from __future__ import annotations

import math

AU = 149597870.7                 # km
EARTH_RADIUS = 6371.0            # km: the mean radius; the Earth is drawn as a sphere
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


def delta_t(jd):
    """Seconds by which uniform (dynamical) time runs ahead of UT. NASA's polynomial expressions
    (Espenak and Meeus, eclipse.gsfc.nasa.gov/SEcat5/deltatpoly.html) from 1900 to 2150; outside
    those years their long-term parabola, which is rough. To 2005 they follow what was measured,
    within a second; after that they are a forecast made in 2007, 5 seconds over by 2024."""
    y = 2000.0 + (jd - 2451544.5) / 365.2425
    if 1900 <= y < 1920:
        t = y - 1900
        return -2.79 + 1.494119 * t - 0.0598939 * t ** 2 + 0.0061966 * t ** 3 - 0.000197 * t ** 4
    if 1920 <= y < 1941:
        t = y - 1920
        return 21.20 + 0.84493 * t - 0.076100 * t ** 2 + 0.0020936 * t ** 3
    if 1941 <= y < 1961:
        t = y - 1950
        return 29.07 + 0.407 * t - t ** 2 / 233 + t ** 3 / 2547
    if 1961 <= y < 1986:
        t = y - 1975
        return 45.45 + 1.067 * t - t ** 2 / 260 - t ** 3 / 718
    if 1986 <= y < 2005:
        t = y - 2000
        return (63.86 + 0.3345 * t - 0.060374 * t ** 2 + 0.0017275 * t ** 3 + 0.000651814 * t ** 4
                + 0.00002373599 * t ** 5)
    if 2005 <= y < 2050:
        t = y - 2000
        return 62.92 + 0.32217 * t + 0.005589 * t ** 2
    if 2050 <= y < 2150:
        return -20 + 32 * ((y - 1820) / 100) ** 2 - 0.5628 * (2150 - y)
    return -20 + 32 * ((y - 1820) / 100) ** 2


# The Moon's periodic terms. Each row: the multiples of D (its mean elongation from the Sun),
# M (the Sun's mean anomaly), M' (the Moon's) and F (its mean distance from its node); then the
# coefficient of the sine in longitude, in millionths of a degree, and of the cosine in distance,
# in metres.
MOON_LONGITUDE_DISTANCE = (
    (0, 0, 1, 0, 6288774, -20905355), (2, 0, -1, 0, 1274027, -3699111), (2, 0, 0, 0, 658314, -2955968),
    (0, 0, 2, 0, 213618, -569925), (0, 1, 0, 0, -185116, 48888), (0, 0, 0, 2, -114332, -3149),
    (2, 0, -2, 0, 58793, 246158), (2, -1, -1, 0, 57066, -152138), (2, 0, 1, 0, 53322, -170733),
    (2, -1, 0, 0, 45758, -204586), (0, 1, -1, 0, -40923, -129620), (1, 0, 0, 0, -34720, 108743),
    (0, 1, 1, 0, -30383, 104755), (2, 0, 0, -2, 15327, 10321), (0, 0, 1, 2, -12528, 0),
    (0, 0, 1, -2, 10980, 79661), (4, 0, -1, 0, 10675, -34782), (0, 0, 3, 0, 10034, -23210),
    (4, 0, -2, 0, 8548, -21636), (2, 1, -1, 0, -7888, 24208), (2, 1, 0, 0, -6766, 30824),
    (1, 0, -1, 0, -5163, -8379), (1, 1, 0, 0, 4987, -16675), (2, -1, 1, 0, 4036, -12831),
    (2, 0, 2, 0, 3994, -10445), (4, 0, 0, 0, 3861, -11650), (2, 0, -3, 0, 3665, 14403),
    (0, 1, -2, 0, -2689, -7003), (2, 0, -1, 2, -2602, 0), (2, -1, -2, 0, 2390, 10056),
    (1, 0, 1, 0, -2348, 6322), (2, -2, 0, 0, 2236, -9884), (0, 1, 2, 0, -2120, 5751),
    (0, 2, 0, 0, -2069, 0), (2, -2, -1, 0, 2048, -4950), (2, 0, 1, -2, -1773, 4130),
    (2, 0, 0, 2, -1595, 0), (4, -1, -1, 0, 1215, -3958), (0, 0, 2, 2, -1110, 0),
    (3, 0, -1, 0, -892, 3258), (2, 1, 1, 0, -810, 2616), (4, -1, -2, 0, 759, -1897),
    (0, 2, -1, 0, -713, -2117), (2, 2, -1, 0, -700, 2354), (2, 1, -2, 0, 691, 0),
    (2, -1, 0, -2, 596, 0), (4, 0, 1, 0, 549, -1423), (0, 0, 4, 0, 537, -1117),
    (4, -1, 0, 0, 520, -1571), (1, 0, -2, 0, -487, -1739), (2, 1, 0, -2, -399, 0),
    (0, 0, 2, -2, -381, -4421), (1, 1, 1, 0, 351, 0), (3, 0, -2, 0, -340, 0),
    (4, 0, -3, 0, 330, 0), (2, -1, 2, 0, 327, 0), (0, 2, 1, 0, -323, 1165),
    (1, 1, -1, 0, 299, 0), (2, 0, 3, 0, 294, 0), (2, 0, -1, -2, 0, 8752),
)
# ... and the coefficient of the sine in latitude, in millionths of a degree.
MOON_LATITUDE = (
    (0, 0, 0, 1, 5128122), (0, 0, 1, 1, 280602), (0, 0, 1, -1, 277693), (2, 0, 0, -1, 173237),
    (2, 0, -1, 1, 55413), (2, 0, -1, -1, 46271), (2, 0, 0, 1, 32573), (0, 0, 2, 1, 17198),
    (2, 0, 1, -1, 9266), (0, 0, 2, -1, 8822), (2, -1, 0, -1, 8216), (2, 0, -2, -1, 4324),
    (2, 0, 1, 1, 4200), (2, 1, 0, -1, -3359), (2, -1, -1, 1, 2463), (2, -1, 0, 1, 2211),
    (2, -1, -1, -1, 2065), (0, 1, -1, -1, -1870), (4, 0, -1, -1, 1828), (0, 1, 0, 1, -1794),
    (0, 0, 0, 3, -1749), (0, 1, -1, 1, -1565), (1, 0, 0, 1, -1491), (0, 1, 1, 1, -1475),
    (0, 1, 1, -1, -1410), (0, 1, 0, -1, -1344), (1, 0, 0, -1, -1335), (0, 0, 3, 1, 1107),
    (4, 0, 0, -1, 1021), (4, 0, -1, 1, 833), (0, 0, 1, -3, 777), (4, 0, -2, 1, 671),
    (2, 0, 0, -3, 607), (2, 0, 2, -1, 596), (2, -1, 1, -1, 491), (2, 0, -2, 1, -451),
    (0, 0, 3, -1, 439), (2, 0, 2, 1, 422), (2, 0, -3, -1, 421), (2, 1, -1, 1, -366),
    (2, 1, 0, 1, -351), (4, 0, 0, 1, 331), (2, -1, 1, 1, 315), (2, -2, 0, -1, 302),
    (0, 0, 1, 3, -283), (2, 1, 1, -1, -229), (1, 1, 0, -1, 223), (1, 1, 0, 1, 223),
    (0, 1, -2, -1, -220), (2, 1, -1, -1, -220), (1, 0, 1, 1, -185), (2, -1, -2, -1, 181),
    (0, 1, 2, 1, -177), (4, 0, -2, -1, 176), (4, -1, -1, -1, 166), (1, 0, 1, -1, -164),
    (4, 0, 1, -1, 132), (1, 0, -1, -1, -119), (4, -1, 0, -1, 115), (2, -2, 0, 1, 107),
)


def moon_elements(t):
    """Julian centuries of uniform time from 2000 -> the Moon's mean longitude, its mean
    elongation D, the Sun's mean anomaly M, the Moon's M', its distance F from its node, and the
    longitude of that node, all in degrees."""
    return (218.3164477 + 481267.88123421 * t - 0.0015786 * t ** 2 + t ** 3 / 538841 - t ** 4 / 65194000,
            297.8501921 + 445267.1114034 * t - 0.0018819 * t ** 2 + t ** 3 / 545868 - t ** 4 / 113065000,
            357.5291092 + 35999.0502909 * t - 0.0001536 * t ** 2 + t ** 3 / 24490000,
            134.9633964 + 477198.8675055 * t + 0.0087414 * t ** 2 + t ** 3 / 69699 - t ** 4 / 14712000,
            93.2720950 + 483202.0175233 * t - 0.0036539 * t ** 2 - t ** 3 / 3526000 + t ** 4 / 863310000,
            125.0445479 - 1934.1362891 * t + 0.0020754 * t ** 2 + t ** 3 / 467441 - t ** 4 / 60616000)


def moon_sums(jde):
    """A Julian day of uniform time -> the three sums of the series: longitude and latitude in
    millionths of a degree, distance in metres. (Kept apart so that they can be tested.)"""
    t = (jde - 2451545.0) / 36525.0
    mean, d, m, mp, f, _ = moon_elements(t)
    e = 1 - 0.002516 * t - 0.0000074 * t ** 2          # the Sun's terms shrink with the Earth's orbit
    a1, a2, a3 = 119.75 + 131.849 * t, 53.09 + 479264.290 * t, 313.45 + 481266.484 * t
    lon = dist = lat = 0.0
    for kd, km, kmp, kf, in_lon, in_dist in MOON_LONGITUDE_DISTANCE:
        angle, shrink = kd * d + km * m + kmp * mp + kf * f, e ** abs(km)
        lon += in_lon * shrink * sind(angle)
        dist += in_dist * shrink * cosd(angle)
    for kd, km, kmp, kf, in_lat in MOON_LATITUDE:
        lat += in_lat * e ** abs(km) * sind(kd * d + km * m + kmp * mp + kf * f)
    lon += 3958 * sind(a1) + 1962 * sind(mean - f) + 318 * sind(a2)        # Venus, Jupiter, flattening
    lat += (-2235 * sind(mean) + 382 * sind(a3) + 175 * sind(a1 - f) + 175 * sind(a1 + f)
            + 127 * sind(mean - mp) - 115 * sind(mean + mp))
    return lon, lat, dist


def moon(jd):
    """-> (ecliptic longitude, latitude, distance km) of the Moon from the Earth's centre."""
    jde = jd + delta_t(jd) / 86400.0
    lon, lat, dist = moon_sums(jde)
    mean = moon_elements((jde - 2451545.0) / 36525.0)[0]
    return (mean + lon / 1e6) % 360.0, lat / 1e6, 385000.56 + dist / 1000.0


def nutation(jd):
    """Degrees by which the true equinox is ahead of the mean one (the two largest terms, good
    to 0.0002). Nothing here uses the true equinox; ephemerides do, so a comparison needs it."""
    t = (jd - 2451545.0) / 36525.0
    node = 125.04452 - 1934.136261 * t
    return (-17.20 * sind(node) - 1.32 * sind(2 * (280.4665 + 36000.7698 * t))) / 3600.0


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
    t = (jd + delta_t(jd) / 86400.0 - 2451545.0) / 36525.0
    _, _, _, _, f, node = moon_elements(t)         # the Moon's mean distance from its orbit's node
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
