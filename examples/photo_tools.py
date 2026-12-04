"""Private helpers for the photo examples; no dependencies when writing SVG.

The SVG writer takes page-space polygons. The Blender builder takes model-space
meshes (or explicitly flat backdrop polygons), and sets its camera from the same
pinhole parameters. Neither uses a rendered image from the other as an input.
"""
from __future__ import annotations

import argparse
import math
import shutil
import subprocess
from pathlib import Path

from cellscene import COLOURS, Stage, Style, View
from cellscene.view3d import vsub


def rectangle(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def clip(points, box):
    """Clip a simple polygon against a rectangular window."""
    poly = list(points)
    for axis, limit, sign in ((0, box[0], 1), (0, box[2], -1), (1, box[1], 1), (1, box[3], -1)):
        res = []
        for a, b in zip(poly[-1:] + poly[:-1], poly):
            va, vb = sign * (a[axis] - limit), sign * (b[axis] - limit)
            if (va < 0) != (vb < 0):
                t = va / (va - vb)
                res.append(tuple(a[i] + t * (b[i] - a[i]) for i in (0, 1)))
            if vb >= 0:
                res.append(b)
        poly = res
    return poly


def rgb(c):
    return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))


def hex_colour(c):
    return "#" + "".join(f"{max(0, min(255, round(x * 255))):02x}" for x in c)


def grey(x):
    return hex_colour((x, x, x))


def stage(size, title, layers, colours, background, instances=True):
    return Stage(View((0, 0, *size), unit=100.0, dpi=300.0), title,
                 Style(colours={**COLOURS, **colours}, background=background, layers=layers), instances)


def project(cam, faces):
    """Project camera-visible polygons, sorted far to near (not a depth buffer)."""
    projected = []
    for name, points, material in faces:
        pts = [cam.project(p) for p in points]
        if None not in pts:
            projected.append((sum(p[2] for p in pts) / len(pts), name, [p[:2] for p in pts], material))
    return [(name, pts, material) for _, name, pts, material in sorted(projected, key=lambda row: -row[0])]


def on_plane(cam, points, depth):
    """Place page points on a plane at a fixed forward distance from a pinhole."""
    return [tuple(cam.position[i] + depth * (cam.forward[i] + (x - cam.cx) / cam.scale * cam.right[i]
                  + (cam.cy - y) / cam.scale * cam.up[i]) for i in range(3)) for x, y in points]


def rod(a, b, width, n=6):
    """The side faces of a straight solid rod; width is its diameter."""
    from cellscene.view3d import perpendiculars
    u, v = perpendiculars(vsub(b, a))
    ends = [[tuple(p[i] + width / 2 * (math.cos(2 * math.pi * j / n) * u[i]
             + math.sin(2 * math.pi * j / n) * v[i]) for i in range(3)) for j in range(n)] for p in (a, b)]
    x, y = ends
    return [(x[j - 1], x[j], y[j], y[j - 1]) for j in range(n)]


def linear(x):
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


class Blender:
    """Small builder for editable meshes with emission colours, no render on import."""

    def __init__(self, size, background, camera=None, unit=1.0, far=1000.0, samples=16):
        import bpy
        from mathutils import Matrix
        from bpy_extras.object_utils import world_to_camera_view

        self.bpy, self.unit, self.size, self.camera = bpy, unit, size, camera
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = self.scene = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.samples = samples
        sc.cycles.use_denoising = False
        sc.cycles.transparent_max_bounces = 12
        sc.render.threads_mode = "FIXED"
        sc.render.threads = 6
        sc.view_settings.view_transform = "Standard"
        sc.render.resolution_x, sc.render.resolution_y = map(int, size)
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGB"
        world = sc.world = bpy.data.worlds.new("Backdrop")
        world.use_nodes = True
        world.node_tree.nodes.get("Background").inputs[0].default_value = (*map(linear, rgb(background)), 1)
        data = bpy.data.cameras.new("Frame")
        data.clip_start, data.clip_end = 0.01, far
        obj = sc.camera = bpy.data.objects.new("Frame", data)
        sc.collection.objects.link(obj)
        w, h = size
        if camera is None:
            data.type = "ORTHO"
            data.ortho_scale = max(w, h) * unit
            obj.location = w * unit / 2, -h * unit / 2, 12
            points = [(0.0, 0.0), (0.3 * w, 0.4 * h), (w, h)]
            pairs = [(self.page(x, y), (x, y)) for x, y in points]
        else:
            data.sensor_fit = "HORIZONTAL"
            data.lens = data.sensor_width * camera.focal
            obj.location = self.coords(camera.position)
            obj.rotation_euler = Matrix((camera.right, camera.up, tuple(-x for x in camera.forward))).transposed().to_euler()
            points = [(0.0, 0.0), (0.3 * w, 0.4 * h), (w, h)]
            pairs = [(self.coords(p), q) for p, q in zip(on_plane(camera, points, 10.0 / unit), points)]
        bpy.context.view_layer.update()
        errors = []
        for p, (x, y) in pairs:
            from mathutils import Vector
            uv = world_to_camera_view(sc, obj, Vector(p))
            errors.append(math.hypot(uv.x * w - x, (1 - uv.y) * h - y))
        if max(errors) > 0.05:
            raise ValueError(f"Blender camera does not match the page: {max(errors):.3f} px")
        print(f"Blender camera: {max(errors):.4f} px maximum registration error on three points")
        self.materials = {}

    def coords(self, p):
        """Model units to Blender units."""
        return tuple(x * self.unit for x in p)

    def page(self, x, y, layer=0):
        return x * self.unit, -y * self.unit, layer

    def material(self, colour, transmission=0.0):
        """Colour against black, plus independent linear-light transmission."""
        key = colour, transmission
        if key not in self.materials:
            b = self.bpy.data.materials.new(colour + (f" ({transmission:.3f} transmits)" if transmission else ""))
            c = tuple(map(linear, rgb(colour)))
            b.diffuse_color = (*c, 1)
            b.use_nodes = True
            n, link = b.node_tree.nodes, b.node_tree.links
            n.clear()
            out = n.new("ShaderNodeOutputMaterial")
            em = n.new("ShaderNodeEmission")
            if transmission:
                em.inputs[0].default_value = (*[x / (1 - transmission) for x in c], 1)
                tr = n.new("ShaderNodeBsdfTransparent")
                mix = n.new("ShaderNodeMixShader")
                mix.inputs[0].default_value = transmission
                link.new(em.outputs[0], mix.inputs[1])
                link.new(tr.outputs[0], mix.inputs[2])
                link.new(mix.outputs[0], out.inputs[0])
            else:
                em.inputs[0].default_value = (*c, 1)
                link.new(em.outputs[0], out.inputs[0])
            self.materials[key] = b
        return self.materials[key]

    def mesh(self, name, points, faces, colours):
        """`colours` is a Blender material, or a list of one material per face."""
        bpy = self.bpy
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(points, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        self.scene.collection.objects.link(obj)
        if not isinstance(colours, list):
            mesh.materials.append(colours)
        else:
            if len(colours) != len(faces):
                raise ValueError(f"{name}: one material per face required")
            slots = {}
            for face, m in zip(mesh.polygons, colours):
                if m.name not in slots:
                    slots[m.name] = len(mesh.materials)
                    mesh.materials.append(m)
                face.material_index = slots[m.name]
        return obj

    def polygons(self, name, rows, palette):
        """Build one mesh from disconnected model-space polygons, grouped by material."""
        vertices, faces, mats = [], [], []
        for _, points, colour in rows:
            faces.append(tuple(range(len(vertices), len(vertices) + len(points))))
            vertices.extend(self.coords(p) for p in points)
            mats.append(self.material(palette[colour]))
        return self.mesh(name, vertices, faces, mats)

    def finish(self, png, blend=None):
        sc = self.scene
        if blend:
            sc.render.filepath = '//' + Path(png).name
            self.bpy.ops.wm.save_as_mainfile(filepath=str(Path(blend).resolve()), relative_remap=False)
        sc.render.filepath = str(Path(png).resolve())
        self.bpy.ops.render.render(write_still=True)


def blender_args(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--png", required=True)
    parser.add_argument("--blend")
    parser.add_argument("--samples", type=int, default=16)
    return parser.parse_args()


def render_svg(svg, png, size):
    w, h = map(int, size)
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", str(png), str(svg)], check=True)
    else:
        import cairosvg
        cairosvg.svg2png(url=str(svg), write_to=str(png), output_width=w, output_height=h)


def comparison(photo, svg_png, blend_png, output, width=600):
    """Photo, SVG render, Blender render, in that order and at the same width."""
    from PIL import Image
    tiles = []
    for path in (photo, svg_png, blend_png):
        with Image.open(path) as src:
            tiles.append(src.convert("RGB").resize((width, round(width * src.height / src.width)), Image.Resampling.LANCZOS))
    out = Image.new("RGB", (len(tiles) * width + 16, max(t.height for t in tiles)), "#eeeeee")
    for i, tile in enumerate(tiles):
        out.paste(tile, (i * (width + 8), (out.height - tile.height) // 2))
    out.save(output, optimize=True)
