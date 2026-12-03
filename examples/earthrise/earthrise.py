"""earthrise.py -- Earthrise as a layered, editable SVG, from scene.py.

    python -m cellscene build examples/earthrise/earthrise.py -o earthrise.svg
    python -m cellscene check examples/earthrise/earthrise.py
    python -m cellscene look  examples/earthrise/earthrise.py --out /tmp/look --crop 620,560,460,460

The same description that blender_build.py turns into a lit, ray-traced scene, drawn flat:

  the Earth      a disc; coastlines carried round the sphere, taking its edge where they pass
                 behind it; each cloud an instance of one soft-edged symbol, laid on the
                 sphere at its own slant
  its night      no gradient can follow a terminator, so the falling light is a stack of
                 black shapes, each the part of the face where the Sun stands lower than some
                 height, and the last one the night itself
  the Moon       one shape up to the skyline of the invented terrain; patches of lighter and
                 darker ground and every crater an instance, foreshortened by where it lies

Standard library only.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent.parent)) if p not in sys.path]

import scene  # noqa: E402
import sky  # noqa: E402
from cellscene import COLOURS, Stage, Style, View  # noqa: E402
from cellscene.checks import Region  # noqa: E402
from cellscene.view3d import (cross, dot, in_view, ring_on_sphere, shade_region,  # noqa: E402
                              sphere_outline, unit3, vmul)

LAYERS = ("Sky", "Earth", "Earth_shadow", "Moon", "Craters")
STYLE = Style(colours={**COLOURS, **scene.COLOURS}, background="sky", backdrop_id="Space",
              layers=LAYERS)
BLEED = 150.0           # page px of ground kept outside the frame, for what the edge cuts
CLOUD_FADE = [(t, scene.cloud_profile(t)) for t in (0.0, 0.4, 0.55, 0.7, 0.85, 1.0)]
PATCH_FADE = [(t, scene.puff_profile(t)) for t in (0.0, 0.3, 0.5, 0.7, 0.85, 1.0)]


def dense(ring, step=2.0):
    """A ring of (longitude, latitude) with no side longer than `step` degrees."""
    out = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        n = max(1, math.ceil(max(abs(b[0] - a[0]), abs(b[1] - a[1])) / step))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    return out


def strays(region, m, reach=1.0):
    """How far (page px) an instance with this matrix reaches outside a region."""
    a, b, c, d, e, f = m
    return max(region.outside_by((a * reach * math.cos(k * math.pi / 8) + c * reach * math.sin(k * math.pi / 8) + e,
                                  b * reach * math.cos(k * math.pi / 8) + d * reach * math.sin(k * math.pi / 8) + f))
               for k in range(16))


def fitted(region, make, tries=5, slack=0.4):
    """make(scale) -> a matrix. The matrix at the largest of 1, 0.7, 0.49, ... that keeps the
    instance inside the region, or None when even the smallest does not."""
    scale = 1.0
    for _ in range(tries):
        m = make(scale)
        if strays(region, m) <= slack:
            return m
        scale *= 0.7
    return None


def earth(st, cam):
    radius, sun = sky.EARTH_RADIUS, scene.HEAVENS.toward_sun()
    pole = scene.HEAVENS.earth_axes[2]
    outline = sphere_outline(cam, scene.EARTH, radius, 360)
    cx, cy, r = scene.circle_through(outline)
    # The whole Earth, black: its night side, and what everything else on it is held inside.
    # The sea is drawn only where the Sun reaches (and a little past, under the night shape),
    # so that no blue edge is left showing round the dark limb.
    st.shape("Earth_disc", [outline], "sky", layer=st.L_RODS)
    sea = st.gradient("Ocean", [(0.0, "ocean_deep", 1), (0.82, "ocean", 1), (1.0, "haze", 1)],
                      circle=(cx, cy, r))
    st.shape("Earth_ocean", shade_region(cam, scene.EARTH, radius, vmul(sun, -1.0), 0.06, 360), sea,
             layer=st.L_RODS, within="Earth_disc")
    disc = Region([outline])

    loops = {False: [], True: []}
    for rings, ice in scene.land():
        for ring in rings:
            loop = ring_on_sphere(cam, scene.EARTH, radius,
                                  [scene.earth_normal(lon, lat) for lon, lat in dense(ring)])
            if loop:            # where a coast passes behind the Earth, the loop takes the edge
                loops[ice].append(loop)
    st.shape("Earth_land", loops[False], "land", layer=st.L_RODS, within="Earth_disc")
    st.shape("Earth_ice", loops[True], "ice", layer=st.L_RODS, within="Earth_disc")

    fade = st.gradient("Cloud_fade", [(t, "cloud", a) for t, a in CLOUD_FADE], circle=(0, 0, 1))
    st.symbol("Cloud", f'<circle r="1" fill="{fade}"/>')
    where = []
    for lon, lat, size, opacity in scene.clouds():
        n = scene.earth_normal(lon, lat)
        if dot(n, sun) < -math.sin(math.radians(size)) or not in_view(cam, scene.EARTH, radius, n):
            continue            # wholly in the night, or behind the Earth
        east = unit3(cross(pole, n))
        north = cross(n, east)
        m = fitted(disc, lambda k: cam.affine(vmul(n, radius), vmul(east, k * radius * math.radians(size)),
                                              vmul(north, k * radius * math.radians(size))))
        if m:
            where.append((m, opacity))
    st.place("Earth_clouds", "Cloud", where, layer=st.L_RODS, within="Earth_disc")

    # the falling light: each shape is the part of the face where the Sun's cosine from
    # overhead is `level` or less, and darkens what is under it to the tone of its own band
    levels, before, host = scene.SHADE_LEVELS, 1.0, "Earth_disc"
    for k, level in enumerate(levels):
        lower = levels[k + 1] if k + 1 < len(levels) else 0.0
        now = scene.tone((level + lower) / 2)
        name = f"Earth_shade_{k + 1:02d}"
        st.shape(name, shade_region(cam, scene.EARTH, radius, sun, level, 360), "sky",
                 opacity=1 - now / before, layer=st.L_MEMBRANES, within=host)
        before, host = now, name
    # the night, drawn a little larger than the Earth: where land or cloud meets the dark
    # limb, a renderer would otherwise leave a hairline of it showing against the sky
    st.shape("Earth_night", shade_region(cam, scene.EARTH, radius * 1.02, sun, 0.0, 360), "sky",
             layer=st.L_MEMBRANES)
    return len(where)


def ground(st, cam):
    land_ = scene.terrain()
    x0, y0, x1, y1 = cam.box
    left, right = x0 - BLEED, x1 + BLEED
    line = [(left, scene.skyline_at(left))] + [q for q in scene.skyline() if left < q[0] < right] \
        + [(right, scene.skyline_at(right))]
    top = sum(q[1] for q in line) / len(line)
    fill = st.gradient("Ground_tone", [(0.0, "ground_far", 1), (1.0, "ground", 1)],
                       line=(0, top, 0, y1))
    st.shape("Ground", [line + [(right, y1 + BLEED), (left, y1 + BLEED)]], fill, layer=st.L_BODIES)
    host = Region([st.shapes["Ground"]["loops"][0]])

    def lying(gx, gy, size, height):
        """An instance lying on the ground there, its x axis toward the Sun."""
        along, across, _ = scene.ground_axes(gx, gy)
        at = scene.ground_point(gx, gy, height)
        if dot([a - b for a, b in zip(at, cam.position)], cam.forward) <= 0:
            return lambda k: None
        return lambda k: cam.affine(at, vmul(along, k * size), vmul(across, k * size))

    for key, colour in (("Patch_dark", "ground_dark"), ("Patch_light", "ground_light")):
        fade = st.gradient(key + "_fade", [(t, colour, a) for t, a in PATCH_FADE], circle=(0, 0, 1))
        st.symbol(key, f'<circle r="1" fill="{fade}"/>')
    patches = {"Patch_dark": [], "Patch_light": []}
    for gx, gy, size, value in land_.tones:
        make = lying(gx, gy, size, land_.relief(gx, gy))
        m = fitted(host, make) if make(1.0) else None
        if m:
            patches["Patch_dark" if value < 0 else "Patch_light"].append((m, abs(value)))
    for key, where in patches.items():
        st.place("Ground_" + key.lower(), key, where, layer=st.L_BODIES, within="Ground")

    # A crater, lying with its x axis toward the Sun: the far wall faces the Sun and is lit,
    # the wall on the Sun's side is turned from it and dim. Both are soft blobs with no edge,
    # because a hollow has none: a hard rim line makes it read as a plate lying on the ground.
    walls = ""
    for key, colour, shift, size in (("Wall_lit", "wall_lit", -0.42, (0.52, 0.85)),
                                     ("Wall_dim", "wall_dim", 0.40, (0.52, 0.85))):
        fade = st.gradient(key + "_fade", [(t, colour, a) for t, a in PATCH_FADE], circle=(0, 0, 1))
        walls += (f'<g transform="translate({shift} 0) scale({size[0]} {size[1]})">'
                  f'<circle r="1" fill="{fade}"/></g>')
    st.symbol("Crater", walls)
    where = []
    for c in land_.craters:
        make = lying(c.x, c.y, c.radius, land_.relief(c.x, c.y) + c.depth)
        m = make(1.0)
        if m and strays(host, m) <= 0.4:
            where.append((m, 0.3 + 0.7 * c.fresh))
    st.place("Crater_field", "Crater", where, layer=st.L_NOTES, within="Ground")
    return len(where), sum(len(v) for v in patches.values())


def stage(instances=True):
    cam = scene.camera()
    st = Stage(View(cam.box, unit=100.0, dpi=300.0), "Earthrise", STYLE, instances)
    st.counts = dict(zip(("clouds", "craters", "patches"), (earth(st, cam), *ground(st, cam))))
    return st
