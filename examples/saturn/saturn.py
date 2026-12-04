"""saturn.py -- Saturn and its rings as a layered, editable SVG, from scene.py.

    python -m cellscene build examples/saturn/saturn.py -o saturn.svg
    python -m cellscene check examples/saturn/saturn.py
    python -m cellscene look  examples/saturn/saturn.py --out /tmp/look --bg '#000000'

The same description that blender_build.py turns into a lit, ray-traced scene, drawn flat:

  the rings      each zone a flat shape between two circles of the ring plane, less the part
                 that lies in Saturn's shadow, in the colour it has against the sky; where a
                 zone passes in front of the globe it is drawn again over it, as a shape of
                 the globe's face, as opaque as the zone is
  the globe      Saturn's outline, black; over it the sunlit face, one shape for everything
                 north of each latitude where the colour changes
  the shadows    no gradient can follow a terminator on a flattened globe, or a ring's shadow
                 across it, so each is a region of the face found from a rule (regions.py):
                 the part where the Sun stands lower than some height, the part that lies
                 under some ring zone, and the night

Standard library only.
"""
from __future__ import annotations

import importlib.util
import math
import sys
from functools import lru_cache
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
regions = scene.own("regions")
from cellscene import COLOURS, Stage, Style, View  # noqa: E402

LAYERS = ("Sky", "Rings_behind", "Saturn", "Saturn_shadow", "Rings_in_front")
STEP = 2.0              # page px between the points the globe's regions are found from
PAST = 0.03             # the lit face is drawn this far past the terminator (the Sun's cosine)
LAP = 1.0               # page px a ring zone reaches under its inner neighbour's edge
LAP_KM = 400.0          # the same where a zone is in front of the globe: km of the ring plane
OVER = 0.5              # page px an opaque zone in front of the globe is drawn past its edge
TURN = 0.5              # degrees between the points of a ring's edge


def style():
    return Style(colours={**COLOURS, **scene.colours()}, background="sky", backdrop_id="Space",
                 layers=LAYERS)


# ---- the globe ---------------------------------------------------------------------------------
def looked_at(cam):
    """-> a function of a page point: (how deep the line of sight passes, the Sun's cosine from
    overhead at the place it meets, that place's latitude, how far from the centre the line
    from that place to the Sun crosses the ring plane, how far from the centre the line of
    sight crosses the ring plane on its way to that place (0 if it does not), and how far
    inside Saturn's shadow that crossing is)."""
    def at(x, y):
        deep, p = scene.sight(cam.position, cam.ray(x, y))
        front = scene.ring_in_front(cam, p)
        if front:
            t = cam.position[2] / (cam.position[2] - p[2])
            dark = scene.in_shadow(scene.vadd(cam.position, scene.vmul(scene.vsub(p, cam.position), t)))
        else:
            dark = -1.0
        return deep, scene.sunlight(p), scene.latitude(p), scene.under_ring(p), front, dark
    return at


@lru_cache(maxsize=4)
def _face(position, right, up, forward, focal, box, sun, step):
    from cellscene.view3d import Camera
    cam = Camera(position, right, up, forward, focal, box)
    edge = scene.outline(cam, 90)
    xs, ys = [q[0] for q in edge], [q[1] for q in edge]
    return regions.Grid(looked_at(cam), (min(xs) - 4 * step, min(ys) - 4 * step,
                                         max(xs) + 4 * step, max(ys) + 4 * step), step)


def face(cam):
    """The globe as the camera sees it, on a grid; kept, because finding it is most of the
    work of a build."""
    return _face(tuple(cam.position), tuple(cam.right), tuple(cam.up), tuple(cam.forward),
                 cam.focal, tuple(cam.box), tuple(scene.SUN), STEP)


def north_of(lat):
    """The lit face north of a latitude."""
    return lambda deep, sun, where, under, front, dark: min(deep, sun + PAST, (where - lat) / 90.0)


def sun_below(level):
    """The face where the Sun's cosine from overhead is `level` or less."""
    return lambda deep, sun, where, under, front, dark: min(deep, level - sun)


def under_zone(inner, outer):
    """The face that lies in the shadow of the ring plane between two radii."""
    return lambda deep, sun, where, under, front, dark: min(
        deep, (under - inner) / scene.EQUATOR, (outer - under) / scene.EQUATOR)


def behind_zone(inner, outer, shadowed, grown=0.0):
    """The face that the ring plane between two radii lies in front of: the part of it where
    the ring is sunlit, or the part where the ring is in Saturn's shadow."""
    return lambda deep, sun, where, under, front, dark: min(
        deep + grown, (front - inner) / scene.EQUATOR, (outer - front) / scene.EQUATOR,
        dark if shadowed else -dark)


def globe(st, cam):
    grid = face(cam)
    st.shape("Saturn_disc", [scene.outline(cam)], "sky", layer=st.L_MEMBRANES)
    host, bands = "Saturn_disc", 0
    for k, lat in enumerate(scene.BAND_EDGES[:-1]):
        loops = grid.trace(north_of(lat if k else -91.0))
        if not loops:
            continue
        name = f"Saturn_band_{k:02d}"
        st.shape(name, loops, f"band_{k:02d}", layer=st.L_MEMBRANES, within=host)
        host, bands = name, bands + 1

    shadows = 0
    for name, inner, outer, _, takes in scene.ZONES:
        if outer - inner < scene.NARROW:
            continue
        loops = grid.trace(under_zone(inner, outer))
        if loops:
            st.shape(f"Shadow_of_{name}", loops, "sky", opacity=scene.dims(takes),
                     layer=st.L_BODIES, within="Saturn_disc")
            shadows += 1

    # the falling light: each shape is the part of the face where the Sun's cosine from
    # overhead is `level` or less, and darkens what is under it to the tone of its own step
    levels, before, host = scene.SHADE_LEVELS, 1.0, "Saturn_disc"
    for k, level in enumerate(levels):
        lower = levels[k + 1] if k + 1 < len(levels) else 0.0
        now = scene.tone((level + lower) / 2)
        name = f"Saturn_shade_{k + 1:02d}"
        st.shape(name, grid.trace(sun_below(level)), "sky", opacity=1 - now / before,
                 layer=st.L_BODIES, within=host)
        before, host = now, name
    # the night: the lit face is drawn a little past the terminator, and this lies over that
    st.shape("Saturn_night", grid.trace(sun_below(0.0)), "sky", layer=st.L_BODIES, within=host)

    # The rings where they pass in front of the globe. Three shapes meet at the globe's edge
    # there (the ring against the sky, the globe, the ring over the globe), and a renderer
    # leaves a dark hairline where three edges coincide: so a zone is drawn a little past the
    # edge, and a little over its inner neighbour, the further the more opaque it is.
    radius = scene.EQUATOR * scene.FOCAL * (cam.box[2] - cam.box[0]) / scene.RANGE      # page px
    fronts, before = 0, None
    for name, inner, outer, hides, _ in scene.ZONES:
        if outer - inner < scene.NARROW:
            continue
        colour, opacity = "ring_" + name.lower() + "_over", scene.over(scene.tones()["zones"][name], hides)[1]
        joined = before is not None and abs(before - inner) < 1.0
        start = inner - LAP_KM * opacity ** 2 if joined else inner
        loops = grid.trace(behind_zone(start, outer, False, 2 * OVER * opacity / radius))
        if loops:
            st.shape(f"Ring_{name}_front", loops, colour, opacity=opacity, layer=st.L_NOTES)
            fronts += 1
        loops = grid.trace(behind_zone(inner, outer, True))
        if loops:
            st.shape(f"Ring_{name}_front_shadow", loops, "sky", opacity=hides, layer=st.L_NOTES,
                     within="Saturn_disc")
        before = outer
    return bands, shadows, fronts


# ---- the rings ---------------------------------------------------------------------------------
def rings(st, cam):
    angles = scene.ring_angles(TURN)

    def at(radius, angle):
        return cam.project(scene.ring_point(radius, angle))[:2]

    def lap(radius, angle):
        """`radius`, less what LAP page px comes to there."""
        a, b = at(radius, angle), at(radius - 100.0, angle)
        return radius - LAP * 100.0 / max(1e-9, math.hypot(a[0] - b[0], a[1] - b[1]))

    zones, before = 0, None
    for name, inner, outer, _, _ in scene.ZONES:
        lit = {a: max(inner, min(outer, scene.shadow_reach(a))) for a in angles}
        joined = before is not None and abs(before - inner) < 1.0
        st.shape(f"Ring_{name}",
                 [[at(outer, a) for a in angles],
                  [at(lap(inner, a) if joined and lit[a] <= inner else lit[a], a) for a in angles]],
                 "ring_" + name.lower(), layer=st.L_RODS)
        zones, before = zones + 1, outer
    return zones


def stage(instances=True):
    cam = scene.camera()
    st = Stage(View(cam.box, unit=100.0, dpi=300.0), "Saturn", style(), instances)
    zones = rings(st, cam)
    bands, shadows, fronts = globe(st, cam)
    st.counts = dict(zones=zones, bands=bands, ring_shadows=shadows, zones_in_front=fronts,
                     shades=len(scene.SHADE_LEVELS))
    return st
