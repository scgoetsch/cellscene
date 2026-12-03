"""One light for the whole picture.

Every gradient in a drawing is computed from the same two lamps, so a sphere, an ellipsoid at
any angle and a rod at any angle agree about where the light is. Nothing is shaded by hand.

Axes are the page's: x right, y down, z toward the eye. Colours are worked in linear light and
written as sRGB hex.
"""
from __future__ import annotations

import math
from dataclasses import dataclass


def _unit3(v):
    d = math.sqrt(sum(c * c for c in v))
    return tuple(c / d for c in v)


def _dot3(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def to_lin(hexstr: str):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def to_hex(lin) -> str:
    out = []
    for v in lin:
        v = min(1.0, max(0.0, v))
        s = v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055
        out.append(round(255 * s))
    return "#%02x%02x%02x" % tuple(out)


def shade(lin, light: float, white: float = 0.0) -> str:
    """A linear colour under `light`, plus `white` of gloss, as an sRGB hex."""
    return to_hex(tuple(c * light + white for c in lin))


def luminance(lin) -> float:
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


@dataclass(frozen=True)
class Light:
    """A key lamp, a fill lamp and some ambient light.

    `key` and `fill` are directions TOWARD each lamp. The lamps are large, so their light wraps
    a little way past the edge of a form (`wrap`). The default weights are set so that a surface
    facing the eye has light 1: it shows the body colour itself, and everything else is lighter
    or darker than that. `shine` is the gloss exponent; `centre_at` is how far toward the light,
    in radii, a body's gradient is centred.
    """
    key: tuple = (-10.0, -13.0, 16.0)      # left, above, in front
    fill: tuple = (11.0, 5.0, 15.0)
    ambient: float = 0.36
    k_key: float = 0.66
    k_fill: float = 0.16
    wrap: float = 0.30
    shine: float = 120.0
    centre_at: float = 0.5

    def __post_init__(self):
        key, fill = _unit3(self.key), _unit3(self.fill)
        flat = math.hypot(key[0], key[1])
        if flat == 0.0:
            raise ValueError("the key lamp must not sit exactly behind the eye")
        put = object.__setattr__
        put(self, "KEY", key)
        put(self, "FILL", fill)
        put(self, "HALF", _unit3((key[0], key[1], key[2] + 1.0)))   # between lamp and eye: gloss
        put(self, "TOWARD", (key[0] / flat, key[1] / flat))         # the lamp's side, on the page
        put(self, "GLOSS_CONE", math.acos(0.02 ** (1.0 / self.shine)))   # highlight faded to 2 %

    def lit(self, n) -> float:
        """Diffuse light on a surface with unit normal n."""
        def wrapped(lamp):
            return max(0.0, (_dot3(n, lamp) + self.wrap) / (1.0 + self.wrap))
        return self.ambient + self.k_key * wrapped(self.KEY) + self.k_fill * wrapped(self.FILL)

    def gleam(self, n) -> float:
        return max(0.0, _dot3(n, self.HALF)) ** self.shine

    def sphere_normal(self, s: float):
        """Normal of a unit sphere at signed distance `s` from its centre toward the key lamp."""
        s = max(-1.0, min(1.0, s))
        return (s * self.TOWARD[0], s * self.TOWARD[1], math.sqrt(1.0 - s * s))

    def ball_stops(self, lin, centre: float, level: float = 1.0, gloss: float = 0.0,
                   ts=(0.0, 0.03, 0.06, 0.09, 0.13, 0.22, 0.34, 0.48, 0.62, 0.76, 0.89, 1.0)):
        """Stops of a radial gradient standing for a lit sphere: t = 0 at `centre` radii toward
        the light, t = 1 on the far rim, each stop the shaded colour of the sphere there."""
        reach = 1.0 + centre
        return [(t, shade(lin, level * self.lit(self.sphere_normal(centre - t * reach)),
                          gloss * self.gleam(self.sphere_normal(centre - t * reach)))) for t in ts]
