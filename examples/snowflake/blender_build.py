#!/usr/bin/env python3
"""blender_build.py -- Bentley's snow crystal No. 842 as a lit relief in Blender, from scene.py.

    python examples/snowflake/blender_build.py --png snowflake_blender.png [--blend FILE]

Needs Blender's Python module (bpy 4.5), NumPy and Pillow. The same description that
snowflake.py draws flat is built here as a thing and photographed:

  the card       a matt pale sheet
  the field      a matt dark disc lying on it
  the crystal    a thin plate standing on the disc: scene.THICK high wherever any of the
                 twelve half-arms or the middle plate has ice, with a V-shaped groove cut
                 along each piece's ridge
  the light      one sun, straight down the camera's line of sight, and nothing else: a level
                 face reads as its own grey, a tilted face darker by the cosine of its tilt.
                 That is how the grooves come out as the dark lines of the photograph.
  the camera     straight above, with no perspective, framed as the SVG's page is

This is NOT how the photograph was made. Bentley's crystal was lit from behind, through the
ice; no light passes through this plate. What the render shares with the photograph is where
the ice is, and that its ridges are dark.
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import scene  # noqa: E402

OVER = 2                # relief points per pixel of the render, each way
SUN = math.pi           # W/m2: lit square-on by this, a matt face returns its own grey
AGREE = 0.05            # page px the camera may put a point away from where the page has it
THREADS = 6


def relief(size, np):
    """-> (x, y, z): the crystal as heights on a square grid, in arm lengths about the
    crystal's centre (x to the picture's right, y down the picture), z up from the disc."""
    p = scene.page()
    pitch = scene.FRAME / size / OVER / p["arm_px"]
    half = scene.reach() * 1.02
    n = 2 * math.ceil(half / pitch) + 1
    axis = (np.arange(n) - n // 2) * pitch
    x, y = np.meshgrid(axis, axis)
    ice = np.zeros((n, n), bool)

    def window(lo_x, lo_y, hi_x, hi_y):
        i0, i1 = np.searchsorted(axis, lo_y), np.searchsorted(axis, hi_y, "right")
        j0, j1 = np.searchsorted(axis, lo_x), np.searchsorted(axis, hi_x, "right")
        return slice(i0, i1), slice(j0, j1)

    for poly in scene.crystal():
        xs, ys = [q[0] for q in poly], [q[1] for q in poly]
        w = window(min(xs), min(ys), max(xs), max(ys))
        px, py = x[w], y[w]
        odd = np.zeros(px.shape, bool)
        for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
            if y0 != y1:
                odd ^= ((y0 > py) != (y1 > py)) & (px < x0 + (py - y0) * (x1 - x0) / (y1 - y0))
        ice[w] |= odd
    cut = np.zeros((n, n))
    slope = math.tan(math.radians(scene.GROOVE))
    for (ax, ay), (bx, by), wide in scene.ridges():
        w = window(min(ax, bx) - wide, min(ay, by) - wide, max(ax, bx) + wide, max(ay, by) + wide)
        px, py = x[w], y[w]
        dx, dy = bx - ax, by - ay
        t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
        away = np.abs((px - ax) * dy - (py - ay) * dx) / math.hypot(dx, dy)
        cut[w] = np.maximum(cut[w], np.where((t >= 0.0) & (t <= 1.0), (wide - away) * slope, 0.0))   # scene.strip()
    return x, y, np.where(ice, scene.THICK - np.clip(cut, 0.0, None), 0.0), ice


def sheet(bpy, np, name, points, quads, grey):
    """A mesh of flat-shaded faces in one matt grey."""
    mesh = bpy.data.meshes.new(name)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", np.asarray(points, np.float32).ravel())
    counts = np.array([len(q) for q in quads]) if not hasattr(quads, "shape") else np.full(len(quads), quads.shape[1])
    index = np.concatenate([np.asarray(q) for q in quads]) if not hasattr(quads, "shape") else quads.ravel()
    mesh.loops.add(len(index))
    mesh.loops.foreach_set("vertex_index", index)
    mesh.polygons.add(len(counts))
    mesh.polygons.foreach_set("loop_start", np.concatenate(([0], np.cumsum(counts)[:-1])))
    mesh.polygons.foreach_set("loop_total", counts)
    mesh.update(calc_edges=True)
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out, matt = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeBsdfDiffuse")
    matt.inputs["Roughness"].default_value = 0.0
    matt.inputs["Color"].default_value = (*[scene.linear(scene.grey(grey))] * 3, 1.0)
    links.new(matt.outputs["BSDF"], out.inputs["Surface"])
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def build(size, samples, say=print):
    import bpy
    import numpy as np
    from mathutils import Vector

    bpy.ops.wm.read_factory_settings(use_empty=True)
    world = bpy.context.scene
    p = scene.page()
    wide = scene.FRAME / p["arm_px"]                # the picture's side, in arm lengths

    def place(px, py, z=0.0):
        """A point of the page, in page px -> where it is in the Blender scene."""
        return ((px - scene.FRAME / 2) / p["arm_px"], -(py - scene.FRAME / 2) / p["arm_px"], z)

    started = time.time()
    sheet(bpy, np, "Card", [(-wide, -wide, -0.002), (wide, -wide, -0.002), (wide, wide, -0.002),
                            (-wide, wide, -0.002)], [[0, 1, 2, 3]], "card")
    sides = 720
    ring = [place(p["field"][0] + p["field_radius"] * math.cos(2 * math.pi * k / sides),
                  p["field"][1] - p["field_radius"] * math.sin(2 * math.pi * k / sides), -0.001)
            for k in range(sides)]
    sheet(bpy, np, "Field", ring, [list(range(sides))], "field")

    x, y, z, ice = relief(size, np)
    n = len(z)
    cx, cy, _ = place(*p["centre"])
    points = np.stack([cx + x, cy - y, z], -1).reshape(-1, 3)
    index = np.arange(n * n).reshape(n, n)
    # a face wherever any of its four corners is ice: the top, and the wall round it
    any_ice = ice[:-1, :-1] | ice[:-1, 1:] | ice[1:, 1:] | ice[1:, :-1]
    quads = np.stack([index[1:, :-1], index[1:, 1:], index[:-1, 1:], index[:-1, :-1]], -1)[any_ice]
    sheet(bpy, np, "Crystal", points, quads.astype(np.int32), "ice")
    say(f"  the crystal is {len(quads)} faces, {OVER} to the pixel each way  ({time.time() - started:.0f} s)")

    lamp = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    lamp.data.energy = SUN
    lamp.data.angle = 0.0
    lamp.location = (0.0, 0.0, 5.0)                  # a sun shines down its own -Z: straight down
    world.collection.objects.link(lamp)
    eye = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    eye.data.type = "ORTHO"
    eye.data.ortho_scale = wide
    eye.data.clip_start, eye.data.clip_end = 0.1, 20.0
    eye.location = (0.0, 0.0, 5.0)                   # and so does a camera
    world.collection.objects.link(eye)
    world.camera = eye

    dark = bpy.data.worlds.new("Dark")
    dark.use_nodes = True
    dark.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    world.world = dark
    world.render.engine = "CYCLES"
    world.cycles.device = "CPU"
    world.cycles.samples = samples
    world.cycles.use_denoising = False
    world.cycles.max_bounces = 0                     # the sun only: nothing lights anything else
    world.render.threads_mode = "FIXED"
    world.render.threads = THREADS
    world.render.resolution_x = world.render.resolution_y = size
    world.render.resolution_percentage = 100
    world.render.dither_intensity = 0.0
    world.render.image_settings.file_format = "PNG"
    world.render.image_settings.color_mode = "RGB"
    world.view_settings.view_transform = "Standard"
    world.view_settings.look = "None"
    bpy.context.view_layer.update()

    # ---- does the camera put things where the page has them? ----
    from bpy_extras.object_utils import world_to_camera_view
    marks = [p["centre"], p["field"], (p["field"][0] + p["field_radius"], p["field"][1])]
    for degrees, _ in scene.instances():
        a = math.radians(degrees)
        marks.append((p["centre"][0] + p["arm_px"] * scene.TIP * math.cos(a),
                      p["centre"][1] + p["arm_px"] * scene.TIP * math.sin(a)))
    worst = 0.0
    for px, py in marks:
        u, v, _ = world_to_camera_view(world, eye, Vector(place(px, py)))
        worst = max(worst, math.hypot(u * scene.FRAME - px, (1 - v) * scene.FRAME - py))
    say(f"  Blender's camera and the page put {len(marks)} points within {worst:.4f} page px of each other")
    return bpy, worst


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--png", required=True, help="where to write the render")
    ap.add_argument("--blend", help="also save the scene as a .blend file")
    ap.add_argument("--size", type=int, default=int(scene.FRAME))
    ap.add_argument("--samples", type=int, default=32)
    a = ap.parse_args(argv)
    try:
        import bpy  # noqa: F401
        import numpy  # noqa: F401
        from PIL import Image  # noqa: F401
    except ImportError as e:
        print(f"blender_build: NOT BUILT: {e}. It needs bpy, numpy and Pillow.", file=sys.stderr)
        return 2
    png = Path(a.png).resolve()
    png.parent.mkdir(parents=True, exist_ok=True)
    print("blender_build: building")
    bpy, worst = build(a.size, a.samples)
    if worst > AGREE:
        print(f"blender_build: the camera and the page DISAGREE by {worst:.3f} px; not rendered", file=sys.stderr)
        return 1
    if a.blend:
        bpy.context.scene.render.filepath = '//' + png.name
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.blend).resolve()), relative_remap=False)
        print(f"  saved {a.blend}")
    started = time.time()
    bpy.context.scene.render.filepath = str(png)
    bpy.ops.render.render(write_still=True)
    from PIL import Image
    pixels = Image.open(png).convert("RGB")          # Blender writes the date and render times
    pixels.load()                                    # into the file; keep the pixels only
    pixels.save(png, optimize=True)
    print(f"blender_build: rendered {png}  ({time.time() - started:.0f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
