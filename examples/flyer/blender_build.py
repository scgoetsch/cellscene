"""Build the Flyer geometry in Blender at the photograph-fit camera."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.flyer import scene
from examples.photo_tools import Blender, blender_args, on_plane


def build(b):
    b.polygons('Sand and horizon', ((name, on_plane(b.camera, points, 750), tone)
                                   for name, points, tone in scene.background()), scene.PALETTE)
    # Keep each broad part independently editable, rather than joining everything.
    groups = {}
    for name, points, tone in scene.model():
        groups.setdefault(name.split('_')[0], []).append((name, points, tone))
    for name, faces in groups.items():
        b.polygons(name, faces, scene.PALETTE)
    for name, points in scene.cloth_bands():
        # The cloth highlight is a graphic proxy registered to the wing's
        # projection. Keep the actual cambered mesh editable behind it.
        z = min(b.camera.project(p)[2] for _, pts, _ in groups[name] for p in pts) - 0.4
        b.polygons(f'{name} fabric highlight', [(name, on_plane(b.camera, points, z), 'linen')], scene.PALETTE)


def main():
    a = blender_args(__doc__)
    b = Blender(scene.FRAME, scene.PALETTE['sky'], scene.page_camera(), samples=a.samples)
    build(b)
    b.finish(a.png, a.blend)


if __name__ == '__main__':
    main()
