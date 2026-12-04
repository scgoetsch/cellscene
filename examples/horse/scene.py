"""One layered model of Muybridge's 12-panel plate. Neither builder reads the photo.

The panels and poses are FITTED (fit.py -> fitted.json). The outline is the same
capsule model the fitter sees. The screen units are apparent inches, not the mare's
true dimensions. The track markings' documented spacing is from the card.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from . import capsule, figure
from examples.photo_tools import clip, rectangle

HERE = Path(__file__).resolve().parent
# DOCUMENTED: card caption and printed numerals; see reference/README.md.
LINE_SPACING, LEVEL_GAP = 27.0, 4.0  # inches
FRAMES = 12
FIRST_NUMERAL = (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 5)

# FITTED: pose contours, panel registration, and colours.
FITTED = json.loads((HERE / 'fitted.json').read_text(encoding='utf-8'))
FIGURE, POSES, PANELS, CARD, TONES = (FITTED[k] for k in ('figure', 'poses', 'panels', 'card', 'tones'))
if len(POSES) != FRAMES or len(PANELS) != FRAMES or [f['panel'] for f in FITTED['fit']] != list(range(1, FRAMES + 1)):
    raise ValueError('expected the fit of all 12 panels in card order')

# INVENTED: line width in scan pixels and front/back layering of the relief. The
# capsule contours themselves are not changed to give the solids thickness.
UPRIGHT_WIDTH, LEVEL_WIDTH = 3.5, 3.0


class Panel:
    def __init__(self, k, rec):
        self.box = tuple(rec['box'])
        self.scale = rec['scale']
        self.x_first, self.datum = rec['x_first'], rec['datum']
        self.lean, self.fan = rec['lean'], rec['fan']
        self.rail = tuple(rec['rail'])
        self.level_slope = rec['level_slope']
        self.first_numeral = FIRST_NUMERAL[k - 1]

    def pixels(self, u, v):
        return self.x_first + u * self.scale, self.datum - v * self.scale

    def inches(self, x, y):
        return (x - self.x_first) / self.scale, (self.datum - y) / self.scale

    def line_u(self, j, v):
        return self.lean * v + (LINE_SPACING - self.fan * v) * j

    def line_behind(self, u, v):
        return (u - self.lean * v) / (LINE_SPACING - self.fan * v)


def panel(k):
    return Panel(k, PANELS[k - 1])


def advance():
    """Trunk relative to the numbered screen; not an absolute position in space."""
    return [p.first_numeral + p.line_behind(pose['trunk_u'], pose['trunk_v']) + 0.5
            for p, pose in zip((panel(k) for k in range(1, FRAMES)), POSES)]


def plate():
    """(name, polygon in scan pixels, tone, layer, depth, thickness) in painter order."""
    w, h = CARD['size']
    yield 'Paper', rectangle(0, 0, w, h), 'card', 0, 0, 0
    yield 'Print_mount', rectangle(*CARD['mount']), 'mount', 1, 0.1, 0
    for k in range(1, FRAMES + 1):
        p = panel(k)
        x0, y0, x1, y1 = p.box
        yield f'Panel_{k:02d}', rectangle(*p.box), 'screen', 2, 0.2, 0
        stem = f'Panel_{k:02d}_'
        rail0, rail1 = p.rail
        yield stem + 'rail', rectangle(x0, rail0, x1, rail1), 'rail', 3, 0.3, 0
        v_top, v_bottom = p.inches(x0, rail1)[1], p.inches(x0, y1)[1]
        indices = [p.line_behind(*p.inches(x, y)) for x in (x0, x1) for y in (rail1, y1)]
        for j in range(math.floor(min(indices)), math.ceil(max(indices)) + 1):
            a, b = [p.pixels(p.line_u(j, v), v)[0] for v in (v_top, v_bottom)]
            r = UPRIGHT_WIDTH / 2
            loop = clip([(a-r, rail1), (a+r, rail1), (b+r, y1), (b-r, y1)], p.box)
            if len(loop) >= 3:
                yield stem + f'line_{j:+d}'.replace('+', 'p').replace('-', 'm'), loop, 'line', 3, 0.31, 0
        for i, level in enumerate((2 * LEVEL_GAP, LEVEL_GAP, 0)):
            a, b = [p.datum - level * p.scale + (x-p.x_first) * p.level_slope for x in (x0, x1)]
            r = LEVEL_WIDTH / 2
            yield stem + f'level_{i}', [(x0, a-r), (x1, b-r), (x1, b+r), (x0, a+r)], 'line', 3, 0.32, 0
        for i, part in enumerate(figure.capsules(POSES[k - 1], FIGURE)):
            loop = clip([p.pixels(*q) for q in capsule.outline(part['a'], part['ra'], part['b'], part['rb'], n=18)], p.box)
            if len(loop) >= 3:
                depth = 1.0 + i * 0.06
                thick = figure.THICKNESS * max(part['ra'], part['rb']) / 70
                yield stem + f'{part["name"]}_{i}', loop, part['tone'], 4, depth, thick
