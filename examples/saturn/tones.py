#!/usr/bin/env python3
"""tones.py -- the colours of the scene, read off the photograph.

    python examples/saturn/tones.py            # read them and write reference/tones.json
    python examples/saturn/tones.py --check    # exit 0 only if the file holds what is read now

Two sets of colours, both FITTED: they are read from reference/PIA06193.quarter.jpg at places
the description's geometry picks, and nothing else in the scene depends on them.

  each ring zone   its colour where it lies against the black sky: the middle value of the
                   picture along the zone's middle, wherever that is sunlit, in the frame and
                   clear of the globe
  each band        of the globe: the picture's value at sunlit places along the band's middle
                   that the camera sees with no ring in front and at most a thin ring's shadow
                   on them, divided by what the builders' shading does there (scene.tone() of
                   the Sun's height, and the thin ring's share of the light), so that the
                   builders give the picture's value back at those places. A band with no
                   such place takes its neighbour's colour

Needs Pillow.
"""
from __future__ import annotations

import importlib.util
import json
import statistics
import sys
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
PHOTO = HERE / "reference" / "PIA06193.quarter.jpg"
FILE = HERE / "reference" / "tones.json"
CLEAR = 0.012           # of the equatorial radius: how far outside the globe's edge "clear" is
SUN_UP = 0.15           # the Sun's cosine from overhead: lower places are not read
FACING = 0.15           # the camera's cosine from overhead: places nearer the edge are not read
MARGIN = 600.0          # km: how far from a ring's edge a line of sight or a shadow must pass
THIN = 0.3              # a ring that takes more of the Sun's light than this is not read under


def hexed(rgb):
    return "#" + "".join(f"{max(0, min(255, round(c))):02x}" for c in rgb)


def middle(samples):
    return [statistics.median(s[k] for s in samples) for k in range(3)]


def off_edges(radius):
    """Is this distance from the centre at least MARGIN from every ring zone's edge?"""
    return all(abs(radius - edge) > MARGIN for zone in scene.ZONES for edge in zone[1:3])


def read(source=PHOTO):
    from PIL import Image
    im = Image.open(source).convert("RGB")
    w, h = im.size
    cam = scene.camera((0.0, 0.0, float(w), w * scene.FRAME[1] / scene.FRAME[0]))
    px = im.load()

    def at(x, y):
        return px[min(w - 1, max(0, int(x))), min(h - 1, max(0, int(y)))]

    zones, counts = {}, {}
    for name, inner, outer, _, _ in scene.ZONES:
        samples = []
        for k in range(1440):
            q = scene.ring_point((inner + outer) / 2, k / 4)
            x, y = cam.project(q)[:2]
            if not (2 <= x < w - 2 and 2 <= y < h - 2) or scene.in_shadow(q) > -0.05:
                continue
            if scene.sight(cam.position, cam.ray(x, y))[0] > -CLEAR:
                continue
            samples.append(at(x, y))
        zones[name], counts[name] = hexed(middle(samples)), len(samples)

    bands = []
    for south, north in zip(scene.BAND_EDGES, scene.BAND_EDGES[1:]):
        samples = []
        for k in range(720):
            p = scene.at_latitude((south + north) / 2, k / 2)
            sun = scene.sunlight(p)
            facing = scene.dot(scene.normal(p), scene.unit3(scene.vsub(cam.position, p)))
            if sun < SUN_UP or facing < FACING:
                continue
            front, under = scene.ring_in_front(cam, p), scene.under_ring(p)
            taken = scene.ring_shade(p)
            if scene.zone_at(front) or not off_edges(front) or taken > THIN or not off_edges(under):
                continue
            x, y = cam.project(p)[:2]
            if 2 <= x < w - 2 and 2 <= y < h - 2:
                drawn = scene.tone(sun) * (1 - scene.dims(taken))
                samples.append([c / drawn for c in at(x, y)])
        bands.append((hexed(middle(samples)), len(samples)) if samples else None)
    known = [i for i, b in enumerate(bands) if b]
    filled = [bands[i] if bands[i] else (bands[min(known, key=lambda j: abs(j - i))][0], 0)
              for i in range(len(bands))]
    return dict(photograph=Path(source).name,
                zones=zones, zone_samples=counts,
                bands=[b[0] for b in filled], band_samples=[b[1] for b in filled])


def main(argv):
    got = read()
    if "--check" in argv:
        held = json.loads(FILE.read_text(encoding="utf-8"))
        if held != got:
            print("tones: reference/tones.json does not hold what the photograph reads as now")
            return 1
        print("tones: reference/tones.json holds what the photograph reads as")
        return 0
    FILE.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
    for name, colour in got["zones"].items():
        print(f"  {name:18s} {colour}  from {got['zone_samples'][name]} places")
    for i, (colour, n) in enumerate(zip(got["bands"], got["band_samples"])):
        print(f"  band {scene.BAND_EDGES[i]:+4d}..{scene.BAND_EDGES[i + 1]:+4d}  {colour}  from {n} places")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
