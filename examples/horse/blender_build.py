"""The card as a Blender relief: twelve tracks and layered, solid capsule figures."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.horse import scene
from examples.photo_tools import Blender, blender_args


def build(b):
    for name, pts, tone, _, z, depth in scene.plate():
        n = len(pts)
        vertices = [b.page(x, y, z) for x, y in pts]
        faces = [tuple(range(n))]
        if depth:
            vertices += [b.page(x, y, z-depth) for x, y in pts]
            faces += [tuple(range(2*n-1, n-1, -1))]
            faces += [(k, n+k, n+(k+1)%n, (k+1)%n) for k in range(n)]
        b.mesh(name, vertices, faces, b.material(scene.TONES[tone]))


def main():
    a = blender_args(__doc__)
    b = Blender(scene.CARD['size'], scene.TONES['card'], unit=0.01, samples=a.samples)
    build(b)
    b.finish(a.png, a.blend)


if __name__ == '__main__':
    main()
