"""The Tetons as a registered 3D ridge curtain and a graphic foreground relief."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if not __package__:
    sys.path.insert(0, str(HERE.parents[1]))
from examples.tetons import scene
from examples.photo_tools import Blender, blender_args, on_plane


def build(b):
    ridge = scene.crest(b.camera)
    vertices = []
    for (x, _, z), point in ridge:
        foot, = on_plane(b.camera, [(x, scene.RIDGE_FOOT)], z)
        vertices += [b.coords(point), b.coords(foot)]
    b.mesh('DEM peak samples and range curtain', vertices,
           [(i, i+2, i+3, i+1) for i in range(0, len(vertices)-2, 2)], b.material(scene.PALETTE['ridge']))
    for i, (name, points, tone) in enumerate(scene.foreground()):
        plane = on_plane(b.camera, points, 4800 - i * 80)
        b.mesh(name, [b.coords(p) for p in plane], [tuple(range(len(plane)))], b.material(scene.PALETTE[tone]))


def main():
    a = blender_args(__doc__)
    b = Blender(scene.FRAME, scene.PALETTE['sky'], scene.camera(), unit=0.01, far=500, samples=a.samples)
    build(b)
    b.finish(a.png, a.blend)


if __name__ == '__main__':
    main()
