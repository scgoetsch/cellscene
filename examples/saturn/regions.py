"""regions.py -- the outline of a region of the page, from a rule.

    grid = Grid(at, box, step)      # at(x, y) -> a tuple of things known about that page point
    loops = grid.trace(rule)        # rule(*that tuple) -> a number: positive inside the region

A sphere's terminator is a circle and cellscene can carry it to the page as one. A flattened
globe's is not, nor is the edge of a ring's shadow lying across it; but for any page point it
is easy to say whether it is inside such a region. This finds the outline from that: the rule
is asked at the points of a grid, every side of the grid that has one end in and one out is
searched for the place the rule changes sign, and those places are joined up (marching
squares). The outline is exact where it crosses the grid's lines and straight between, so
`step` should be small against the outline's bends.

The rule must be negative round the border of the box; the region is closed inside it. A part
of the region thinner than `step` can be missed.

Standard library only.
"""
from __future__ import annotations

import math

# which sides of a grid square the outline joins, by which corners are inside: bit 8 the corner
# at (i, j), 4 at (i+1, j), 2 at (i+1, j+1), 1 at (i, j+1). Sides: 0 top, 1 right, 2 bottom, 3 left.
JOINS = {1: ((3, 2),), 2: ((2, 1),), 3: ((3, 1),), 4: ((0, 1),), 6: ((0, 2),), 7: ((0, 3),),
         8: ((0, 3),), 9: ((0, 2),), 11: ((0, 1),), 12: ((3, 1),), 13: ((1, 2),), 14: ((3, 2),)}
BOTH = {5: (((0, 3), (1, 2)), ((0, 1), (3, 2))),       # two corners opposite each other inside:
        10: (((0, 1), (3, 2)), ((0, 3), (1, 2)))}      # (joined through the middle, not joined)


def thinned(loop, slack):
    """A closed loop with the points left out that lie within `slack` of the line between the
    points kept (Douglas and Peucker's rule)."""
    if len(loop) < 5:
        return loop
    far = max(range(len(loop)), key=lambda k: math.dist(loop[0], loop[k]))
    out = []
    for run in (loop[:far + 1], loop[far:] + loop[:1]):
        keep, stack = {0, len(run) - 1}, [(0, len(run) - 1)]
        while stack:
            a, b = stack.pop()
            if b - a < 2:
                continue
            (ax, ay), (bx, by) = run[a], run[b]
            ex, ey = bx - ax, by - ay
            span = math.hypot(ex, ey) or 1e-12
            worst, at = max((abs((run[k][0] - ax) * ey - (run[k][1] - ay) * ex) / span, k)
                            for k in range(a + 1, b))
            if worst > slack:
                keep.add(at)
                stack += [(a, at), (at, b)]
        out += [run[k] for k in sorted(keep)][:-1]
    return out


def area(loop):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(loop, loop[1:] + loop[:1]))) / 2


class Grid:
    """What is known about the page at each point of a grid, kept so that many regions can be
    traced from it."""

    def __init__(self, at, box, step):
        self.at, self.step = at, float(step)
        self.x0, self.y0 = box[0], box[1]
        self.nx = int(math.ceil((box[2] - box[0]) / step)) + 1
        self.ny = int(math.ceil((box[3] - box[1]) / step)) + 1
        self.known = [at(self.x0 + i * step, self.y0 + j * step)
                      for j in range(self.ny) for i in range(self.nx)]

    def trace(self, rule, slack=0.02, least=0.25):
        """The region where rule(...) is positive -> closed loops of page points, to be filled
        by the even-odd rule. Loops smaller than `least` square px are left out."""
        nx, ny, step = self.nx, self.ny, self.step
        v = [rule(*known) for known in self.known]
        inside = [value > 0 for value in v]
        if any(inside[:nx]) or any(inside[-nx:]) or any(inside[::nx]) or any(inside[nx - 1::nx]):
            raise ValueError("the region reaches the border of the grid")
        crossing = {}

        def cross(i, j, down):
            """Where the rule changes sign on the side from (i, j) rightward or downward."""
            key = (i, j, down)
            if key not in crossing:
                a, b = (i, j), ((i, j + 1) if down else (i + 1, j))
                fa, fb = v[a[1] * nx + a[0]], v[b[1] * nx + b[0]]
                ta, tb = 0.0, 1.0
                for _ in range(3):                      # false position, keeping the sign change
                    t = ta - fa * (tb - ta) / (fb - fa)
                    t = min(max(t, ta + 0.02 * (tb - ta)), tb - 0.02 * (tb - ta))
                    x = self.x0 + (a[0] + (0.0 if down else t)) * step
                    y = self.y0 + (a[1] + (t if down else 0.0)) * step
                    f = rule(*self.at(x, y))
                    if (f > 0) == (fa > 0):
                        ta, fa = t, f
                    else:
                        tb, fb = t, f
                t = ta - fa * (tb - ta) / (fb - fa) if fb != fa else (ta + tb) / 2
                crossing[key] = (self.x0 + (a[0] + (0.0 if down else t)) * step,
                                 self.y0 + (a[1] + (t if down else 0.0)) * step)
            return key

        joined = {}
        for j in range(ny - 1):
            row = j * nx
            for i in range(nx - 1):
                k = row + i
                case = (8 * inside[k] + 4 * inside[k + 1] + 2 * inside[k + nx + 1] + inside[k + nx])
                if case in (0, 15):
                    continue
                if case in BOTH:
                    x, y = self.x0 + (i + 0.5) * step, self.y0 + (j + 0.5) * step
                    pairs = BOTH[case][0 if rule(*self.at(x, y)) > 0 else 1]
                else:
                    pairs = JOINS[case]
                sides = ((i, j, False), (i + 1, j, True), (i, j + 1, False), (i, j, True))
                for a, b in pairs:
                    ka, kb = cross(*sides[a]), cross(*sides[b])
                    joined.setdefault(ka, []).append(kb)
                    joined.setdefault(kb, []).append(ka)

        loops, seen = [], set()
        for first in joined:
            if first in seen:
                continue
            loop, was, now = [], None, first
            while now not in seen:
                seen.add(now)
                loop.append(crossing[now])
                onward = [k for k in joined[now] if k != was] or joined[now]
                was, now = now, (onward[0] if onward[0] not in seen or len(onward) < 2 else onward[1])
            loop = thinned(loop, slack)
            if len(loop) >= 3 and area(loop) >= least:
                loops.append(loop)
        return loops
