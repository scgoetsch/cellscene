"""scene.py -- "The Tetons and the Snake River" (Ansel Adams, 1942) as one description.

Draws nothing. tetons.py makes an SVG of it and blender_build.py a Blender scene; both read
this file and neither reads the other. Every number here is one of four kinds, and says which:

    DERIVED      worked out from other numbers here or from the terrain (ground.py)
    DOCUMENTED   read from a source named in reference/README.md
    FITTED       found by fit.py from the photograph's skyline; `python fit.py --check`
    INVENTED     made up, because nothing was found to measure it by

Standard library only.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent.parent)) if p not in sys.path]

if __package__:
    from . import ground
else:
    import ground
from cellscene.view3d import Camera  # noqa: E402

# ---- the frame ------------------------------------------------------------------------------
FRAME = (2000, 1620)        # DOCUMENTED px: the size of the National Archives' scan, border and all
EDGE = 30                   # DOCUMENTED px: the scan's own border lies inside this; nothing is measured in it

# ---- the camera -----------------------------------------------------------------------------
# FITTED to the skyline read off the photograph (reference/measured.json), by fit.py: where the
# camera stood on the map, which way it looked, how far it was tipped up and rolled, and its
# focal length as a share of the frame's width. The local fit starts near the modern overlook.
PLACE = (43.75369, -110.62701)  # FITTED degrees north, east, conditional on overlook starts
HEADING = 260.450              # FITTED degrees clockwise from north
TILT = -1.012                  # FITTED degrees above level
ROLL = 1.566                   # FITTED degrees, clockwise as the camera sees it
FOCAL = 1.2967                 # FITTED focal length / frame width
RANGE_MIN = 7500.0              # INVENTED minimum range, m, to leave foreground out of skyline fit
# INVENTED: the lens's height above the ground. Nothing in the skyline can tell it from the
# tilt: ten metres more is 0.04 degrees at the mountains, the same everywhere along them.
EYE = 2.0                   # m


def axes(heading, tilt, roll):
    """-> (right, up, forward) of a camera looking along a compass heading, tipped up and
    rolled clockwise (degrees)."""
    a, t, r = (math.radians(v) for v in (heading, tilt, roll))
    forward = (math.sin(a) * math.cos(t), math.cos(a) * math.cos(t), math.sin(t))
    level = (math.cos(a), -math.sin(a), 0.0)
    crown = (-math.sin(a) * math.sin(t), -math.cos(a) * math.sin(t), math.cos(t))
    right = tuple(math.cos(r) * u - math.sin(r) * v for u, v in zip(level, crown))
    up = tuple(math.sin(r) * u + math.cos(r) * v for u, v in zip(level, crown))
    return right, up, forward


def camera_at(x, y, heading, tilt, roll, focal, eye=EYE, box=None):
    """A camera standing `eye` metres over the ground at (x, y) of the scene's space."""
    position = (x, y, ground.height(x, y) + eye - ground.drop(x, y))
    return Camera(position, *axes(heading, tilt, roll), focal, box or (0, 0, *FRAME))


def camera(box=None):
    return camera_at(*ground.flat(*PLACE), HEADING, TILT, ROLL, FOCAL, box=box)


PALETTE = dict(sky='#959595', cloud='#989898', ridge='#595959', facet='#606060',
               flats='#555555', bank='#3e3e3e', water='#b4b4b4', bluff='#2c2c2c', near='#242424')
CREST_STEP = 0.05       # INVENTED angular sampling for the crest, degrees
RIDGE_FOOT = 796.0      # INVENTED bottom of the range curtain, scan px


def crest(cam=None):
    """Actual DEM high points in the direction of each bearing: (page point, world point)."""
    cam = cam or camera()
    reach = math.degrees(math.atan(0.5 / FOCAL)) + abs(ROLL) + 3.0
    n = round(2 * reach / CREST_STEP)
    out = []
    for k in range(n+1):
        bearing = HEADING - reach + k * CREST_STEP
        peak, = ground.sight(cam.position, bearing, near=RANGE_MIN, grow=0.002, where=True)
        if peak is None:
            continue
        slope, d = peak
        a = math.radians(bearing)
        p = tuple(x + d * v for x, v in zip(cam.position, (math.sin(a), math.cos(a), slope)))
        out.append((cam.project(p), p))
    return out


def foreground():
    """Graphic planes (not a DEM reconstruction of the foreground).

    The river uses the silhouette measured from the scan. Bluffs, tree-block
    profiles and lighting bands are invented drawing shapes, in page fractions.
    """
    import json
    w, h = FRAME

    def page(pts):
        return [(x*w, y*h) for x, y in pts]

    yield 'Valley_flats', page([(0,.474),(.21,.462),(.34,.466),(.63,.492),(1,.506),(1,1),(0,1)]), 'flats'
    yield 'Far_bank', page([(0,.548),(.41,.543),(.54,.527),(.64,.521),(.72,.49),(1,.506),(1,1),(0,1)]), 'bank'
    r = json.loads((HERE / 'reference' / 'measured.json').read_text(encoding='utf-8'))['river']
    yield 'Snake_River', r['loop'], 'water'
    yield 'Left_bluff', page([(0,.480),(.15,.478),(.224,.471),(.247,.503),(.264,.499),(.278,.538),(.308,.600),
                             (.330,.642),(.316,.679),(.307,.701),(.287,.735),(.281,.780),(.263,.824),
                             (.325,.865),(.376,.905),(.40,.952),(.48,1),(0,1)]), 'bluff'
    yield 'Foreground_trees', page([(0,.65),(.063,.675),(.083,.643),(.106,.714),(.133,.685),(.16,.752),
                                    (.182,.728),(.24,.827),(.272,.787),(.317,.87),(.337,.836),(.362,.883),
                                    (.380,.866),(.43,.938),(.58,.984),(.81,.982),(1,.968),(1,1),(0,1)]), 'near'
