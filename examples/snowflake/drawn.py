"""drawn.py -- the description drawn with Pillow, plainly: flat field, flat card, flat ice.

Not one of the two builds. It is the picture whose answers are known: measure.py is tested
on it before any number it reads off the photograph is quoted, with the crystal put where the
test says, turned as the test says, and blurred. Needs Pillow.
"""
from __future__ import annotations

import math

import scene


def picture(size=(1400, 1200), centre=(650.3, 580.7), arm_px=380.0, turned=0.0, blur=0.0,
            field=None, levels=(0.09, 0.54, 0.86), over=3, sc=scene):
    """-> a PIL image of the crystal as `sc` describes it. `centre` and `arm_px` are in the
    picture's pixels; `turned` is added to the description's own direction; `field` is
    (centre x, centre y, radius) of the dark disc, by default the description's; `levels` are
    the greys of field, ice and card, 0 to 1; `over` is the oversampling the edges are
    smoothed by."""
    from PIL import Image, ImageDraw, ImageFilter
    w, h = size[0] * over, size[1] * over
    grey = [round(255 * v) for v in levels]
    im = Image.new("L", (w, h), grey[2])
    d = ImageDraw.Draw(im)
    if field is None:
        field = (centre[0] + sc.FIELD_OFFSET[0] * arm_px, centre[1] + sc.FIELD_OFFSET[1] * arm_px,
                 sc.FIELD_RADIUS * arm_px)
    fx, fy, fr = (v * over for v in field)
    d.ellipse((fx - fr, fy - fr, fx + fr, fy + fr), fill=grey[0])
    c, s = math.cos(math.radians(turned)), math.sin(math.radians(turned))
    for poly in sc.crystal():
        d.polygon([((centre[0] + arm_px * (c * x - s * y)) * over,
                    (centre[1] + arm_px * (s * x + c * y)) * over) for x, y in poly], fill=grey[1])
    im = im.resize(size, Image.LANCZOS)
    return im.filter(ImageFilter.GaussianBlur(blur)) if blur else im
