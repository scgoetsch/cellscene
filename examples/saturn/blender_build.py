"""Render Saturn's spheroid and concentric rings from scene.py, without using the SVG."""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.photo_tools import Blender, blender_args, hex_colour, rgb
from examples.saturn import scene


# Mesh sampling, not fitted. Keep band and ring boundaries on mesh edges.
LON_STEPS = 720
LAT_STEP = 0.5


def build(builder):
    tones = scene.tones()
    lat = [lo + (hi - lo) * j / math.ceil((hi - lo) / LAT_STEP)
           for lo, hi in zip(scene.BAND_EDGES, scene.BAND_EDGES[1:])
           for j in range(math.ceil((hi - lo) / LAT_STEP))] + [90.0]
    vertices = [builder.coords(scene.at_latitude(a, j * 360 / LON_STEPS))
                for a in lat for j in range(LON_STEPS)]
    faces, mats, band = [], [], 0
    for i, (a, b) in enumerate(zip(lat, lat[1:])):
        while a >= scene.BAND_EDGES[band + 1]:
            band += 1
        base = rgb(tones['bands'][band])
        for j in range(LON_STEPS):
            k = (j + 1) % LON_STEPS
            faces.append((i * LON_STEPS + j, i * LON_STEPS + k, (i + 1) * LON_STEPS + k, (i + 1) * LON_STEPS + j))
            p = scene.at_latitude((a + b) / 2, (j + 0.5) * 360 / LON_STEPS)
            light = scene.tone(scene.sunlight(p)) * (1 - scene.dims(scene.ring_shade(p)))
            # Bin brightness, so the mesh has a bounded number of material slots.
            light = round(light * 140) / 140
            mats.append(builder.material(hex_colour(tuple(c * light for c in base))))
    builder.mesh('Saturn – bands, terminator and ring shadow', vertices, faces, mats)

    angles = scene.ring_angles(0.5)
    n = len(angles)
    for name, inner, outer, opacity, _ in scene.ZONES:
        # Split each ring strip exactly where the analytic planet shadow meets it.
        radii = [min(outer, max(inner, scene.shadow_reach(a))) for a in angles]
        points = [builder.coords(scene.ring_point(r, a)) for row in ([inner] * n, radii, [outer] * n)
                  for r, a in zip(row, angles)]
        dark = builder.material('#000000', 1 - opacity)
        bright = builder.material(tones['zones'][name], 1 - opacity)
        faces, mats = [], []
        for j in range(n):
            k = (j + 1) % n
            if radii[j] > inner or radii[k] > inner:
                faces.append((j, k, k + n, j + n))
                mats.append(dark)
            if radii[j] < outer or radii[k] < outer:
                faces.append((j + n, k + n, k + 2*n, j + 2*n))
                mats.append(bright)
        builder.mesh(f'Ring {name}', points, faces, mats)


def main():
    a = blender_args(__doc__)
    b = Blender(scene.FRAME, '#000000', scene.camera(), unit=1 / 60000, far=160, samples=a.samples)
    build(b)
    b.finish(a.png, a.blend)


if __name__ == '__main__':
    main()
