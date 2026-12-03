#!/usr/bin/env python3
"""blender_build.py -- Earthrise as a lit, ray-traced Blender scene, from scene.py.

The same description that earthrise.py draws flat, built in three dimensions at its true
sizes and distances and left to Blender to light:

  the Earth      a sphere 6371 km in radius, some 375,000 km from the camera, turned as the
                 Earth was; its coastlines and clouds painted on as one picture wrapped round it
  the Moon       the invented terrain as a mesh: every crater a real bowl with a real rim
  the Sun        one lamp, in the direction the Sun was
  the camera     where the fit put the spacecraft, pointed and rolled as fitted

Nothing is placed by eye and nothing is taken from the SVG. After building, the script asks
Blender where its own camera puts a set of points and compares that with cellscene's camera:
the two builders must agree about the geometry before either picture is looked at.

Needs Blender's Python module (bpy 4.x), NumPy and Pillow:

    python examples/earthrise/blender_build.py --png earthrise_blender.png [--blend FILE]
                                               [--size 1500] [--samples 32]

Exit 0 built and rendered; 1 the two cameras disagree; 2 it could not be done.
"""
from __future__ import annotations

import argparse
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent.parent)) if p not in sys.path]

import scene  # noqa: E402
import sky  # noqa: E402

KM = 0.01                   # Blender units per km; the camera sits at the origin
SUN_STRENGTH = math.pi / (0.85 * scene.EXPOSURE_CLIP)    # white cloud clips where scene.tone does
CLOUD_ALBEDO = 0.85
AGREE = 0.05                # page px the two cameras may differ by


def rgb(name):
    value = scene.COLOURS[name]
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def linear(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def earth_picture(width, np, Image, ImageDraw):
    """Coastlines and clouds as one picture: longitude across, latitude down."""
    height = width // 2
    im = Image.new("RGB", (width, height), rgb("ocean"))
    draw = ImageDraw.Draw(im)

    def at(q):
        return ((q[0] + 180.0) / 360.0 * width, (90.0 - q[1]) / 180.0 * height)

    for rings, ice in scene.land():
        draw.polygon([at(q) for q in rings[0]], fill=rgb("ice" if ice else "land"))
        for hole in rings[1:]:
            draw.polygon([at(q) for q in hole], fill=rgb("ocean"))
    pic = np.asarray(im, dtype=np.float64) / 255.0
    lon = np.radians((np.arange(width) + 0.5) / width * 360.0 - 180.0)
    lat = np.radians(90.0 - (np.arange(height) + 0.5) / height * 180.0)
    white = np.array(rgb("cloud")) / 255.0
    for clon, clat, size, opacity in scene.clouds():        # in the order the SVG lays them
        r0 = max(0, int((90.0 - clat - size) / 180.0 * height))
        r1 = min(height, int((90.0 - clat + size) / 180.0 * height) + 2)
        widest = max(abs(clat - size), abs(clat + size))
        span = 180.0 if widest > 85 else min(180.0, size / sky.cosd(widest) * 1.1)
        c0 = int((clon - span + 180.0) / 360.0 * width)
        cols = np.arange(c0, c0 + int(2 * span / 360.0 * width) + 2) % width
        la, lo = lat[r0:r1, None], lon[None, cols]
        cosine = (np.sin(la) * math.sin(math.radians(clat))
                  + np.cos(la) * math.cos(math.radians(clat)) * np.cos(lo - math.radians(clon)))
        t = np.degrees(np.arccos(np.clip(cosine, -1, 1))) / size
        edge = np.clip((t - 0.4) / 0.6, 0, 1)
        alpha = opacity * np.where(t <= 0.4, 1.0, np.where(t < 1, (1 - edge ** 2) ** 2, 0.0))
        patch = np.ix_(np.arange(r0, r1), cols)
        pic[patch] = pic[patch] * (1 - alpha[..., None]) + white * alpha[..., None]
    return Image.fromarray((pic * 255 + 0.5).astype(np.uint8))


def grid_mesh(bpy, np, name, points, columns, rows, uv=None, colour=None):
    """A rows x columns sheet of quads from a (rows * columns, 3) array."""
    mesh = bpy.data.meshes.new(name)
    index = np.arange(rows * columns).reshape(rows, columns)
    quads = np.stack([index[:-1, :-1], index[:-1, 1:], index[1:, 1:], index[1:, :-1]], -1).reshape(-1, 4)
    mesh.vertices.add(len(points))
    mesh.vertices.foreach_set("co", points.astype(np.float32).ravel())
    mesh.loops.add(quads.size)
    mesh.loops.foreach_set("vertex_index", quads.ravel())
    mesh.polygons.add(len(quads))
    mesh.polygons.foreach_set("loop_start", np.arange(0, quads.size, 4))
    mesh.polygons.foreach_set("loop_total", np.full(len(quads), 4))
    mesh.update(calc_edges=True)
    mesh.polygons.foreach_set("use_smooth", np.ones(len(quads), dtype=bool))
    if uv is not None:
        layer = mesh.uv_layers.new(name="UV")
        layer.data.foreach_set("uv", uv[quads.ravel()].astype(np.float32).ravel())
    if colour is not None:
        attribute = mesh.color_attributes.new(name="Tone", type="FLOAT_COLOR", domain="POINT")
        attribute.data.foreach_set("color", colour.astype(np.float32).ravel())
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def diffuse(bpy, name, colour_node):
    """A matt material whose colour comes from the node that colour_node(nodes) makes."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    matt = nodes.new("ShaderNodeBsdfDiffuse")
    matt.inputs["Roughness"].default_value = 0.0
    links.new(colour_node(nodes, links), matt.inputs["Color"])
    links.new(matt.outputs["BSDF"], out.inputs["Surface"])
    return material


def build(size, samples, picture_path, say=print):
    import bpy
    import numpy as np
    from mathutils import Matrix, Vector
    from PIL import Image, ImageDraw

    bpy.ops.wm.read_factory_settings(use_empty=True)
    world = bpy.context.scene
    cam = scene.camera((0.0, 0.0, float(size), float(size)))
    heavens = scene.HEAVENS

    def place(p):
        return tuple((a - b) * KM for a, b in zip(p, cam.position))

    # ---- the Earth ----
    started = time.time()
    earth_picture(2048, np, Image, ImageDraw).save(picture_path)      # packed below, then removed
    columns, rows = 257, 129
    lon = np.linspace(-180.0, 180.0, columns)
    lat = np.linspace(-90.0, 90.0, rows)
    axes = np.array(heavens.earth_axes)
    la, lo = np.radians(lat)[:, None], np.radians(lon)[None, :]
    own = np.stack([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la) * np.ones_like(lo)], -1)
    points = (own.reshape(-1, 3) @ axes) * sky.EARTH_RADIUS * KM + np.array(place(scene.EARTH))
    uv = np.stack([(lo + math.pi) / (2 * math.pi) * np.ones_like(la),
                   (la + math.pi / 2) / math.pi * np.ones_like(lo)], -1).reshape(-1, 2)
    earth = grid_mesh(bpy, np, "Earth", points, columns, rows, uv=uv)
    image = bpy.data.images.load(str(picture_path))
    image.pack()                                     # the scene carries its own picture
    picture_path.unlink()

    def earth_colour(nodes, links):
        tex = nodes.new("ShaderNodeTexImage")
        tex.image = image
        dim = nodes.new("ShaderNodeHueSaturation")
        dim.inputs["Value"].default_value = CLOUD_ALBEDO
        links.new(tex.outputs["Color"], dim.inputs["Color"])
        return dim.outputs["Color"]

    earth.data.materials.append(diffuse(bpy, "Earth_surface", earth_colour))
    say(f"  the Earth: {len(points)} points, {len(scene.clouds())} clouds painted on its picture"
        f"  ({time.time() - started:.0f} s)")

    # ---- the ground ----
    started = time.time()
    land_ = scene.terrain()
    near, far, _ = scene.GROUND_SPAN
    half = 8.2
    columns, rows = 1100, 900
    xy = np.empty((rows, columns, 2))
    points = np.empty((rows, columns, 3))
    for j in range(rows):
        arc = near + (far - near) * j / (rows - 1)
        for i in range(columns):
            gx, gy = scene.map_point(scene.AZIMUTH - half + 2 * half * i / (columns - 1), arc)
            xy[j, i] = gx, gy
            points[j, i] = place(scene.ground_point(gx, gy, land_.relief(gx, gy)))
    mix = np.zeros((rows, columns))
    for x, y, radius, value in land_.tones:
        t = np.hypot(xy[..., 0] - x, xy[..., 1] - y) / radius
        mix += value * np.where(t < 1, (1 - t * t) ** 2, 0.0)
    mix = np.clip(mix, -1, 1)
    probe = [(j, i) for j in range(7, rows, 97) for i in range(11, columns, 131)]
    drift = max(abs(mix[j, i] - land_.albedo(*xy[j, i])) for j, i in probe)
    if drift > 1e-9:
        raise RuntimeError(f"the ground's tone here and in scene.py differ by {drift:.3g}")
    plain, dark, light = (np.array([linear(c) for c in rgb(k)]) for k in ("ground", "ground_dark", "ground_light"))
    toward = np.where(mix[..., None] < 0, dark, light)
    tone = plain + np.abs(mix)[..., None] * (toward - plain)
    middle = cam.hit_sphere(size / 2, size * 0.9, heavens.moon, sky.MOON_RADIUS)
    high = sky.dot(heavens.toward_sun(middle), scene.unit3(scene.vsub(middle, heavens.moon)))
    tone *= math.pi / (SUN_STRENGTH * high)          # plain ground comes out its own colour
    colour = np.concatenate([tone, np.ones((rows, columns, 1))], -1).reshape(-1, 4)
    ground = grid_mesh(bpy, np, "Ground", points.reshape(-1, 3), columns, rows, colour=colour)

    def ground_colour(nodes, links):
        attribute = nodes.new("ShaderNodeAttribute")
        attribute.attribute_name = "Tone"
        return attribute.outputs["Color"]

    ground.data.materials.append(diffuse(bpy, "Ground_surface", ground_colour))
    say(f"  the ground: {rows * columns} points, {len(land_.craters)} craters, the Sun "
        f"{math.degrees(math.asin(high)):.0f} degrees up  ({time.time() - started:.0f} s)")

    # ---- the Sun and the camera ----
    lamp = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
    lamp.data.energy = SUN_STRENGTH
    lamp.data.angle = math.radians(0.53)
    lamp.rotation_euler = Vector(heavens.toward_sun()).to_track_quat("Z", "Y").to_euler()
    world.collection.objects.link(lamp)
    eye = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
    eye.data.sensor_fit = "HORIZONTAL"
    eye.data.sensor_width = 36.0
    eye.data.lens = scene.FOCAL * 36.0
    eye.data.clip_start, eye.data.clip_end = 0.5, 1.0e5
    back = tuple(-c for c in cam.forward)            # a Blender camera looks down its own -Z
    eye.matrix_world = Matrix([[cam.right[k], cam.up[k], back[k], 0.0] for k in range(3)] + [[0, 0, 0, 1]])
    world.collection.objects.link(eye)
    world.camera = eye

    sky_ = bpy.data.worlds.new("Space")
    sky_.use_nodes = True
    sky_.node_tree.nodes["Background"].inputs["Color"].default_value = (0, 0, 0, 1)
    sky_.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    world.world = sky_
    world.render.engine = "CYCLES"
    world.cycles.device = "CPU"
    world.cycles.samples = samples
    world.cycles.use_denoising = False
    world.cycles.max_bounces = 0                     # sunlight only: nothing lights anything else
    world.render.resolution_x = world.render.resolution_y = size
    world.render.resolution_percentage = 100
    world.render.image_settings.file_format = "PNG"
    world.render.image_settings.color_mode = "RGB"
    world.view_settings.view_transform = "Standard"
    world.view_settings.look = "None"
    bpy.context.view_layer.update()

    # ---- do the two cameras agree? ----
    from bpy_extras.object_utils import world_to_camera_view
    marks = [scene.EARTH] + [tuple(sky.EARTH_RADIUS * c for c in scene.earth_normal(a, b))
                             for a in range(-80, 81, 40) for b in (-60, -20, 20, 60)]
    marks += [scene.ground_point(c.x, c.y, land_.relief(c.x, c.y)) for c in land_.craters[::12]]
    worst = 0.0
    for p in marks:
        mine = cam.project(p)
        u, v, _ = world_to_camera_view(world, eye, Vector(place(p)))
        worst = max(worst, math.hypot(u * size - mine[0], (1 - v) * size - mine[1]))
    say(f"  Blender's camera and cellscene's put {len(marks)} points within {worst:.4f} px of each other")
    return bpy, worst


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--png", required=True, help="where to write the render")
    ap.add_argument("--blend", help="also save the scene as a .blend file")
    ap.add_argument("--size", type=int, default=1500)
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
    bpy, worst = build(a.size, a.samples, png.with_name(png.stem + "_earth_picture.png"))
    if a.blend:
        bpy.ops.wm.save_as_mainfile(filepath=str(Path(a.blend).resolve()))
        print(f"  saved {a.blend}")
    if worst > AGREE:
        print(f"blender_build: the two cameras DISAGREE by {worst:.3f} px; not rendered", file=sys.stderr)
        return 1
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
