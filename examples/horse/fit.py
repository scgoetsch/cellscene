#!/usr/bin/env python3
"""fit.py -- the figure and its twelve poses, fitted to the photograph. Writes fitted.json.

What is fitted, and to what:

  the panels   where each window is and how its lines stand, from measure.py
  the tones    the colours of card, mount, screen, lines, horse and shirt, sampled
  the figure   one set of proportions for all twelve panels
  the poses    29 numbers a panel

The figure is fitted to the darkness of the photograph, panel by panel: every pixel between
the rail and three inches under the datum says how dark it is, from 0 (the screen's grey) to
1 (the horse's, reached at GAIN of the way, so that a leg blurred by its own speed still
counts), and the fit looks for the pose whose silhouette differs least from that, as a
weighted sum of squares in square inches. Pixels on the upright and level lines carry no
weight: the lines are known and are not the horse.

A pose is found in two steps. A search (`Search`) places the trunk, then the neck and head,
the tail, the rider, and the legs one after another, each as the best chain of bones through
what the parts before it have left unexplained: exact for the score it uses, coarse (one inch,
six degrees) and blind to anything but the silhouette. Then every number is refined in turn
until no single change helps. The proportions are refined the same way against all twelve
panels at once, and the two take turns.

The fit is never shown the numerals over the lines, the caption, or which panel follows
which: scene.py and report.py test it on those.

A bone the silhouette says nothing about (a leg behind its pair, a thigh inside the body)
stays where the search left it, at rest or beside its pair. `pinned` says, for every number of
every pose, how much worse the fit gets when it is moved: that is what tells a measurement
from a guess.

    python examples/horse/fit.py                 fit everything and write fitted.json
    python examples/horse/fit.py --check         confirm fitted.json against the photograph
    python examples/horse/fit.py --overlay OUT   the fitted figure drawn over the photograph

Needs numpy and Pillow.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if __package__:
    from . import capsule, figure, measure
else:
    sys.path.insert(0, str(HERE.parents[1]))
    from examples.horse import capsule, figure, measure

FITTED = HERE / "fitted.json"
GAIN = 0.7                 # darkness at which a pixel counts as wholly figure
FINE, COARSE = 2.0, 1.0    # pixels to the inch: refining, searching
LINE_STRIP = 1.0           # inches each side of an upright line that carry no weight
LEVEL_STRIP = 0.7          # the same for a level line
STEP_DEG = 6               # the search's step in angle
TIE = 0.02                 # square inches a degree: what holds an unseen bone at rest
PRIOR = 0.0004             # the same idea while refining, square inches a degree squared
MOVE = 10.0                # degrees (or 2 inches) a number is moved to see how well it is pinned

# Where the fit starts: the figure's proportions read by eye on the standing panel with an
# inch grid over it. Only a starting point; every number below is refined.
START = dict(
    trunk=dict(rear=[-30.0, 1.0, 14.5], mid=14.0, front=[26.0, 0.0, 14.5]),
    attach=dict(neck=[22.0, 8.0], tail=[-42.0, 8.0], fore=[26.0, -4.0], hind=[-30.0, 2.0], seat=[6.0, 13.0]),
    bones=dict(
        neck=[40.0, 13.0, 6.5], head=[24.0, 6.5, 3.5], ear=[6.0, 2.0, 1.0],
        tail1=[18.0, 3.5, 3.5], tail2=[20.0, 3.5, 2.5],
        humerus=[12.0, 8.0, 4.5], forearm=[19.0, 4.2, 2.1], fore_cannon=[12.5, 1.9, 1.7], fore_pastern=[8.0, 1.9, 2.3],
        thigh=[16.0, 10.0, 6.0], gaskin=[18.0, 5.0, 2.4], hind_cannon=[17.0, 2.1, 1.8], hind_pastern=[8.0, 2.0, 2.3],
        rider_hips=[11.0, 5.5, 5.0], rider_torso=[16.0, 5.0, 4.5], rider_arm=[18.0, 2.2, 2.0],
        rider_thigh=[15.0, 4.5, 3.5], rider_shin=[14.0, 3.0, 2.5]),
    head_off=8.0, head_r=4.8, arm_at=0.3)
# The first bone of each chain may point anywhere in these ranges (degrees, from the trunk's
# line), and each later bone may turn from the one before by these.
CHAINS = dict(
    neck=dict(bones=("neck", "head"), first=(5.0, 90.0), turns=((-125.0, -30.0),)),
    tail=dict(bones=("tail1", "tail2"), first=(110.0, 280.0), turns=((-50.0, 50.0),)),
    fore=dict(bones=figure.BONES["fore"], first=(-175.0, -15.0), turns=figure.JOINT_LIMITS["fore"]),
    hind=dict(bones=figure.BONES["hind"], first=(-150.0, 5.0), turns=figure.JOINT_LIMITS["hind"]),
)
UNSEEN = 6.0               # square inches: a second leg that explains less than this is put beside the first


def np():
    import numpy
    return numpy


# ---------------------------------------------------------------------------------------
# the photograph in one panel, as the fit sees it
# ---------------------------------------------------------------------------------------
class Target:
    """A panel resampled to `res` pixels an inch: D, how dark each pixel is (0 screen .. 1
    figure); w, its weight; U and V, the inches of its columns and rows (row 0 is lowest)."""

    def __init__(self, grey, fr, res):
        n = np()
        from PIL import Image, ImageDraw
        self.res, self.fr = res, fr
        left = fr.inches(fr.box[0], fr.datum)[0]
        right = fr.inches(fr.box[2], fr.datum)[0]
        top = fr.inches(0, fr.rail[1])[1]
        self.u0, self.u1 = math.ceil(left + 0.5), math.floor(right - 0.5)
        self.v0, self.v1 = -measure.BELOW, math.floor(top - 1.0)
        self.W, self.H = int((self.u1 - self.u0) * res), int((self.v1 - self.v0) * res)
        x0, y1 = fr.pixels(self.u0, self.v0)
        x1, y0 = fr.pixels(self.u1, self.v1)
        cx0, cy0, cx1, cy1 = math.floor(x0), math.floor(y0), math.ceil(x1), math.ceil(y1)
        g = n.asarray(grey.crop((cx0, cy0, cx1, cy1)), dtype=n.float32)
        d = n.clip((fr.screen - g) / (fr.screen - fr.horse) / GAIN, 0.0, 1.0)
        keep = Image.new("L", (cx1 - cx0, cy1 - cy0), 255)
        draw = ImageDraw.Draw(keep)
        for j in range(-3, 14):
            draw.line([(fr.line_x(j, cy0) - cx0, 0), (fr.line_x(j, cy1) - cx0, cy1 - cy0)], fill=0,
                      width=max(1, round(2 * LINE_STRIP * fr.scale)))
        xm = (fr.box[0] + fr.box[2]) / 2
        for level in fr.levels:
            draw.line([(0, level + fr.slope * (cx0 - xm) - cy0), (cx1 - cx0, level + fr.slope * (cx1 - xm) - cy0)],
                      fill=0, width=max(1, round(2 * LEVEL_STRIP * fr.scale)))
        w = n.asarray(keep, dtype=n.float32) / 255.0
        box = (x0 - cx0, y0 - cy0, x1 - cx0, y1 - cy0)

        def down(a):
            im = Image.fromarray(n.ascontiguousarray(a, dtype=n.float32), "F")
            return n.asarray(im.resize((self.W, self.H), Image.BOX, box=box), dtype=n.float32)[::-1].copy()

        self.w = down(w)
        self.D = n.where(self.w > 1e-3, down(d * w) / n.maximum(self.w, 1e-3), 0.0).astype(n.float32)
        self.U = (self.u0 + (n.arange(self.W) + 0.5) / res).astype(n.float32)
        self.V = (self.v0 + (n.arange(self.H) + 0.5) / res).astype(n.float32)


def sdf(U, V, a, ra, b, rb):
    """capsule.distance on arrays."""
    n = np()
    dx, dy = b[0] - a[0], b[1] - a[1]
    h = math.hypot(dx, dy)
    if h <= abs(ra - rb) + 1e-9:
        c, r = (a, ra) if ra >= rb else (b, rb)
        return n.hypot(U - c[0], V - c[1]) - r
    ux, uy = dx / h, dy / h
    px, py = U - a[0], V - a[1]
    along, across = px * ux + py * uy, n.abs(py * ux - px * uy)
    slope = (ra - rb) / h
    flank = math.sqrt(1.0 - slope * slope)
    k = along * flank - across * slope
    d = across * flank + along * slope - ra
    d = n.where(k < 0.0, n.hypot(across, along) - ra, d)
    return n.where(k > flank * h, n.hypot(across, along - h) - rb, d)


def paint(parts, t, everything=False):
    """The silhouette of some parts on a target's grid: 1 where the last part painted is dark.
    With `everything`, 1 where any part is at all."""
    n = np()
    m = n.zeros((t.H, t.W), n.float32)
    for c in parts:
        x0, y0, x1, y1 = capsule.bounds(c["a"], c["ra"], c["b"], c["rb"])
        i0, i1 = max(0, int((x0 - t.u0) * t.res) - 1), min(t.W, int((x1 - t.u0) * t.res) + 2)
        j0, j1 = max(0, int((y0 - t.v0) * t.res) - 1), min(t.H, int((y1 - t.v0) * t.res) + 2)
        if i0 >= i1 or j0 >= j1:
            continue
        cov = n.clip(0.5 - sdf(t.U[None, i0:i1], t.V[j0:j1, None], c["a"], c["ra"], c["b"], c["rb"]) * t.res, 0.0, 1.0)
        sub = m[j0:j1, i0:i1]
        if everything or c["tone"] in figure.DARK:
            sub += cov * (1.0 - sub)
        else:
            sub *= 1.0 - cov
    return m


def mismatch(pose, fig, t):
    """How far a pose's silhouette is from the photograph, in square inches."""
    m = paint(figure.capsules(pose, fig), t)
    return float((t.w * (m - t.D) ** 2).sum()) / t.res ** 2


def penalty(pose, fig, t):
    """What keeps a pose possible: joints inside their limits, the figure inside the panel,
    and a bone nothing is seen of near rest."""
    cost = 0.0
    for excess in figure.beyond_limits(pose).values():
        cost += sum(5.0 * e + 0.5 * e * e for e in excess)
    for c in figure.capsules(pose, fig):
        x0, y0, x1, y1 = capsule.bounds(c["a"], c["ra"], c["b"], c["rb"])
        out = max(t.u0 + 0.5 - x0, 0.0) + max(x1 - (t.u1 - 0.5), 0.0) + max(y1 - (t.v1 - 0.5), 0.0)
        cost += 50.0 * out
    for limb in ("fore", "hind"):
        for side in "ab":
            for bone, name in zip(figure.LEGS[limb], figure.BONES[limb]):
                cost += PRIOR * figure.wrap(pose[f"{limb}_{side}_{bone}"] - figure.NEUTRAL[name]) ** 2
    cost += 0.02 * (pose["seat_du"] ** 2 + pose["seat_dv"] ** 2)
    return cost


def cost(pose, fig, t):
    return mismatch(pose, fig, t) + penalty(pose, fig, t)


# ---------------------------------------------------------------------------------------
# refining: one number at a time until nothing helps
# ---------------------------------------------------------------------------------------
GROUPS = {f"{limb}_{side}": tuple(f"{limb}_{side}_{b}" for b in figure.LEGS[limb])
          for limb in ("fore", "hind") for side in "ab"}
GROUPS.update(tail=("tail1", "tail2"), neckhead=("neck", "head"), rider=("rider_hips", "rider_torso"))
NUMBERS = tuple(figure.POSE_KEYS)


def refine(pose, fig, t, keys=None, scales=(1.0, 0.5, 0.25, 0.125, 0.0625), sweeps=4):
    """Coordinate descent on a pose: each number, and each limb as a whole, a step up and a
    step down; keep what helps; halve the step when nothing does."""
    keys = list(NUMBERS if keys is None else keys)
    moves = [(k,) for k in keys] + [g for g in GROUPS.values() if all(k in keys for k in g)]
    best = cost(pose, fig, t)
    for scale in scales:
        for _ in range(sweeps):
            helped = False
            for move in moves:
                size = (2.0 if move[0] in figure.PLACES else 8.0) * scale
                for sign in (1.0, -1.0):
                    trial = dict(pose)
                    for k in move:
                        trial[k] = pose[k] + sign * size
                    c = cost(trial, fig, t)
                    if c < best - 1e-6:
                        pose, best, helped = trial, c, True
                        break
            if not helped:
                break
    return pose, best


def figure_numbers(fig):
    """The proportions that are refined -> [(path, step, least, most)]."""
    out = []
    for name, (length, ra, rb) in START["bones"].items():
        if name in ("ear", "rider_shin"):
            continue
        out.append((("bones", name, 0), 1.0, 0.6 * length, 1.6 * length))
        out.append((("bones", name, 1), 0.5, 0.5 * ra, 1.8 * ra))
        out.append((("bones", name, 2), 0.5, 0.5 * rb, 1.8 * rb))
    for end in ("rear", "front"):
        x, y, r = START["trunk"][end]
        out += [(("trunk", end, 0), 1.0, x - 10, x + 10), (("trunk", end, 1), 1.0, y - 6, y + 6),
                (("trunk", end, 2), 0.5, 0.6 * r, 1.4 * r)]
    out.append((("trunk", "mid"), 0.5, 0.6 * START["trunk"]["mid"], 1.4 * START["trunk"]["mid"]))
    for name, (x, y) in START["attach"].items():
        out += [(("attach", name, 0), 1.0, x - 10, x + 10), (("attach", name, 1), 1.0, y - 8, y + 8)]
    out += [(("head_off",), 0.5, 4.0, 12.0), (("head_r",), 0.25, 3.0, 7.0)]
    return out


def get(fig, path):
    for key in path:
        fig = fig[key]
    return fig


def put(fig, path, value):
    for key in path[:-1]:
        fig = fig[key]
    fig[path[-1]] = value


def refine_figure(fig, poses, targets, scales=(1.0, 0.5, 0.25), sweeps=2, say=None):
    """Coordinate descent on the proportions against every panel at once."""
    def total(f):
        return sum(cost(p, f, t) for p, t in zip(poses, targets))

    best = total(fig)
    for scale in scales:
        for _ in range(sweeps):
            helped = False
            for path, size, least, most in figure_numbers(fig):
                now = get(fig, path)
                for sign in (1.0, -1.0):
                    value = min(most, max(least, now + sign * size * scale))
                    if value == now:
                        continue
                    trial = copy.deepcopy(fig)
                    put(trial, path, value)
                    c = total(trial)
                    if c < best - 1e-6:
                        fig, best, helped = trial, c, True
                        break
            if say:
                say(f"    proportions at step {scale:g}: {best:.1f}")
            if not helped:
                break
    return fig, best


# ---------------------------------------------------------------------------------------
# searching: the best chain of bones through what is left unexplained
# ---------------------------------------------------------------------------------------
class Search:
    """Finds chains of bones on a coarse grid. A bone at an angle is a small picture of
    itself; laid over every place of the panel at once (a correlation, done with a Fourier
    transform) it gives, for every place it could start, how much unexplained darkness it
    would cover less how much screen. The best chain from a given root, with every joint
    inside its limits, is then found exactly, last bone first."""

    HP, WP, PM = 256, 384, 64

    def __init__(self, fig):
        n = np()
        self.fig = fig
        self.angles = n.arange(-180, 180, STEP_DEG).astype(float)
        self._k = {}

    def _kernel(self, key, caps):
        """The Fourier transform of a picture of some capsules, for laying over a panel."""
        if key not in self._k:
            n = np()
            reach = int(max(max(abs(v) for v in capsule.bounds(c[0], c[1], c[2], c[3])) for c in caps) * COARSE) + 2
            off = n.arange(-reach, reach + 1) / COARSE
            cov = n.zeros((len(off), len(off)), n.float32)
            for a, ra, b, rb in caps:
                cov = n.maximum(cov, n.clip(0.5 - sdf(off[None, :], off[:, None], a, ra, b, rb) * COARSE, 0.0, 1.0))
            full = n.zeros((self.HP, self.WP), n.float32)
            idx = n.arange(-reach, reach + 1)
            full[n.ix_(idx % self.HP, idx % self.WP)] = cov
            self._k[key] = n.conj(n.fft.rfft2(full))
        return self._k[key]

    def bone(self, name, ia):
        length, ra, rb = self.fig["bones"][name]
        end = figure.step((0.0, 0.0), length, self.angles[ia])
        return self._kernel((name, ia), [((0.0, 0.0), ra, end, rb)])

    def trunk(self, pitch):
        f = self.fig["trunk"]
        return self._kernel(("trunk", pitch), [(figure.turn(f["rear"][:2], pitch), f["rear"][2], (0.0, 0.0), f["mid"]),
                                               ((0.0, 0.0), f["mid"], figure.turn(f["front"][:2], pitch), f["front"][2])])

    def lay(self, g):
        """A panel's unexplained darkness, ready to lay bones over: its Fourier transform.
        Off the panel's sides and top costs; under it, where the track is, costs nothing."""
        n = np()
        pm = self.PM
        full = n.full((self.HP, self.WP), -0.5, n.float32)
        full[pm - 7:pm, pm:pm + g.shape[1]] = 0.0
        full[pm:pm + g.shape[0], pm:pm + g.shape[1]] = g
        return n.fft.rfft2(full)

    def scores(self, laid, kernel):
        return np().fft.irfft2(laid * kernel, s=(self.HP, self.WP))

    def index(self, t, p):
        return (int(round((p[0] - t.u0) * COARSE - 0.5)) + self.PM, int(round((p[1] - t.v0) * COARSE - 0.5)) + self.PM)

    def chain(self, laid, t, root, bones, first, turns, pitch=0.0):
        """The best chain from `root` -> (angles, score)."""
        n = np()
        A = self.angles
        nA = len(A)
        lengths = [self.fig["bones"][b][0] * COARSE for b in bones]
        q = int(sum(lengths)) + 3
        rx, ry = self.index(t, root)
        rx, ry = min(max(rx, q), self.WP - q - 1), min(max(ry, q), self.HP - q - 1)
        win = (slice(ry - q, ry + q + 1), slice(rx - q, rx + q + 1))
        S = []
        for b in bones:
            arr = n.empty((nA, 2 * q + 1, 2 * q + 1), n.float32)
            for ia in range(nA):
                arr[ia] = self.scores(laid, self.bone(b, ia))[win] - TIE * abs(figure.wrap(A[ia] - figure.NEUTRAL.get(b, A[ia])))
            S.append(arr)

        def allowed(ia, b):
            lo, hi = turns[b]
            return [ja for ja in range(nA) if lo <= figure.wrap(A[ja] - A[ia]) <= hi]

        def shift(m, dx, dy):
            out = n.full_like(m, -1e6)
            h, w = m.shape
            ys, xs = slice(max(0, -dy), min(h, h - dy)), slice(max(0, -dx), min(w, w - dx))
            out[ys, xs] = m[ys.start + dy:ys.stop + dy, xs.start + dx:xs.stop + dx]
            return out

        def reach(b, ia):
            return (int(round(lengths[b] * math.cos(math.radians(A[ia])))), int(round(lengths[b] * math.sin(math.radians(A[ia])))))

        V = [None] * len(bones)
        V[-1] = S[-1]
        for b in range(len(bones) - 2, -1, -1):
            V[b] = n.empty_like(S[b])
            for ia in range(nA):
                V[b][ia] = S[b][ia] + shift(V[b + 1][allowed(ia, b)].max(axis=0), *reach(b, ia))
        mid, half = pitch + (first[0] + first[1]) / 2, (first[1] - first[0]) / 2
        starts = [ia for ia in range(nA) if abs(figure.wrap(A[ia] - mid)) <= half]
        ia = max(starts, key=lambda i: V[0][i][q, q])
        score, angles, at = float(V[0][ia][q, q]), [float(A[ia])], (q, q)
        for b in range(len(bones) - 1):
            dx, dy = reach(b, ia)
            at = (at[0] + dx, at[1] + dy)
            ia = max(allowed(ia, b), key=lambda j: V[b + 1][j][at[1], at[0]])
            angles.append(float(A[ia]))
        return angles, score


def rider_head(t, pose, fig):
    """The rider's head: the highest dark thing over the mare's back -> its centre."""
    n = np()
    dark = (t.D > 0.6) & (t.w > 0.5)
    cols = n.where((t.U > pose["trunk_u"] - 32) & (t.U < pose["trunk_u"] + fig["attach"]["neck"][0] + 4))[0]
    rows = n.where(dark[:, cols].sum(axis=1) >= 3 * t.res)[0]
    if not len(rows):
        return None
    top = int(rows.max())
    r = fig["head_r"]
    at = t.U[cols][dark[top, cols]]
    seed = float(at[at < at[0] + 2.0 * r].mean())               # the rearmost thing at that height
    band = dark[max(0, top - int(2 * r * t.res)):top + 1][:, cols]
    us = t.U[cols][band.any(axis=0)]
    us = us[n.abs(us - seed) < 1.6 * r]
    return (float(us.mean()) if len(us) else seed, float(t.V[top]) + 0.5 / t.res - r)


def first_pose(t, search, fig, trunk):
    """A whole pose from nothing but a place for the trunk: every chain searched in turn."""
    n = np()
    pose = dict.fromkeys(figure.POSE_KEYS, 0.0)
    pose.update(trunk_u=trunk[0], trunk_v=trunk[1], trunk_pitch=trunk[2], rider_hips=95.0, rider_torso=75.0,
                rider_arm=-20.0, rider_thigh=trunk[2] - 40.0, neck=45.0, head=-40.0, tail1=200.0, tail2=210.0)
    for limb in ("fore", "hind"):
        for side in "ab":
            for bone, name in zip(figure.LEGS[limb], figure.BONES[limb]):
                pose[f"{limb}_{side}_{bone}"] = figure.NEUTRAL[name]
    g0 = t.w * (2.0 * t.D - 1.0)
    placed = {"trunk"}

    def left():
        parts = [c for c in figure.capsules(pose, fig) if c["group"] in placed]
        return g0 * (1.0 - paint(parts, t, everything=True))

    def place(p):
        q = figure.turn(p, pose["trunk_pitch"])
        return (pose["trunk_u"] + q[0], pose["trunk_v"] + q[1])

    def run(kind, root, keys):
        spec = CHAINS[kind]
        angles, score = search.chain(search.lay(left()), t, root, spec["bones"], spec["first"], spec["turns"], pose["trunk_pitch"])
        pose.update(zip(keys, angles))
        return score

    run("neck", place(fig["attach"]["neck"]), ("neck", "head"))
    run("tail", place(fig["attach"]["tail"]), ("tail1", "tail2"))
    placed.update(("neck", "head", "tail"))
    # the rider, from his head down
    head = rider_head(t, pose, fig)
    if head is not None:
        local = figure.turn((head[0] - pose["trunk_u"], head[1] - pose["trunk_v"]), -pose["trunk_pitch"])
        pose["seat_du"] = min(10.0, max(-22.0, local[0] - 6.0 - fig["attach"]["seat"][0]))
        seat = place((fig["attach"]["seat"][0] + pose["seat_du"], fig["attach"]["seat"][1]))
        l1, l2 = fig["bones"]["rider_hips"][0], fig["bones"]["rider_torso"][0] + fig["head_off"]
        dist = math.dist(seat, head)
        aim = math.degrees(math.atan2(head[1] - seat[1], head[0] - seat[0]))
        if dist >= l1 + l2 - 0.5:
            pose["rider_hips"] = pose["rider_torso"] = aim
        else:
            lean = math.degrees(math.acos(max(-1.0, min(1.0, (l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist)))))
            pose["rider_hips"] = aim + lean
            waist = figure.step(seat, l1, pose["rider_hips"])
            pose["rider_torso"] = math.degrees(math.atan2(head[1] - waist[1], head[0] - waist[0]))
    g = left()
    for key, sweep in (("rider_arm", range(-70, 45, 5)), ("rider_thigh", range(-85, 25, 5))):
        def gain(angle):
            trial = dict(pose)
            trial[key] = (pose["trunk_pitch"] if key == "rider_thigh" else 0.0) + angle
            group = "rider_arm" if key == "rider_arm" else "rider_leg"
            return float((g * paint([c for c in figure.capsules(trial, fig) if c["group"] == group], t, True)).sum())
        best = max(sweep, key=gain)
        pose[key] = (pose["trunk_pitch"] if key == "rider_thigh" else 0.0) + best
    placed.update(("rider", "rider_arm", "rider_leg"))
    unseen = []
    for side in "ab":
        for limb in ("fore", "hind"):
            keys = [f"{limb}_{side}_{b}" for b in figure.LEGS[limb]]
            score = run(limb, place(fig["attach"][limb]), keys)
            if side == "b" and score < UNSEEN:
                pose.update((k, pose[k.replace(f"{limb}_b_", f"{limb}_a_")]) for k in keys)
                unseen.append(f"{limb}_b")
            placed.add(f"{limb}_{side}")
    return pose, unseen


def trunk_places(t, search):
    """Where the trunk could be: the best place and pitch, and the best to either side of it
    along its length -> [(u, v, pitch)]."""
    n = np()
    laid = search.lay(t.w * (2.0 * t.D - 1.0))
    pm = search.PM
    maps = {p: search.scores(laid, search.trunk(p))[pm:pm + t.H, pm:pm + t.W] for p in range(-16, 17, 2)}
    pitch = max(maps, key=lambda p: maps[p].max())
    j, i = n.unravel_index(int(maps[pitch].argmax()), maps[pitch].shape)
    out = []
    for along in (0, -4, 4, -8, 8):
        ii = int(round(i + along * COARSE * math.cos(math.radians(pitch))))
        jj = int(round(j + along * COARSE * math.sin(math.radians(pitch))))
        if not (0 <= ii < t.W and 3 <= jj < t.H - 3):
            continue
        best = max(((maps[p][jj + dj, ii], p, dj) for p in maps if abs(p - pitch) <= 4 for dj in range(-3, 4)))
        out.append((float(t.U[ii]), float(t.V[jj + best[2]]), float(best[1])))
    return out


def search_legs(pose, fig, t, search):
    """The legs searched again with everything else where it is -> a pose."""
    trial = dict(pose)
    g0 = t.w * (2.0 * t.D - 1.0)
    placed = {"trunk", "neck", "head", "tail", "rider", "rider_arm", "rider_leg"}
    q = lambda p: (pose["trunk_u"] + figure.turn(p, pose["trunk_pitch"])[0], pose["trunk_v"] + figure.turn(p, pose["trunk_pitch"])[1])
    for side in "ab":
        for limb in ("fore", "hind"):
            spec = CHAINS[limb]
            parts = [c for c in figure.capsules(trial, fig) if c["group"] in placed]
            laid = search.lay(g0 * (1.0 - paint(parts, t, everything=True)))
            angles, score = search.chain(laid, t, q(fig["attach"][limb]), spec["bones"], spec["first"], spec["turns"], pose["trunk_pitch"])
            keys = [f"{limb}_{side}_{b}" for b in figure.LEGS[limb]]
            trial.update(zip(keys, angles))
            if side == "b" and score < UNSEEN:
                trial.update((k, trial[k.replace(f"{limb}_b_", f"{limb}_a_")]) for k in keys)
            placed.add(f"{limb}_{side}")
    return trial


# ---------------------------------------------------------------------------------------
# what a fit amounts to
# ---------------------------------------------------------------------------------------
def pinned(pose, fig, t):
    """For each number of a pose, how many square inches worse the silhouette fits when it is
    moved by MOVE degrees (2 inches for a place), the lesser of the two ways."""
    base = mismatch(pose, fig, t)
    out = {}
    for key in NUMBERS:
        size = 2.0 if key in figure.PLACES else MOVE
        rise = []
        for sign in (1.0, -1.0):
            trial = dict(pose)
            trial[key] = pose[key] + sign * size
            rise.append(mismatch(trial, fig, t) - base)
        out[key] = round(min(rise), 1)
    return out


def overlap(pose, fig, t):
    """The share of what is figure in either that is figure in both: photograph and pose."""
    m = paint(figure.capsules(pose, fig), t) > 0.5
    d = (t.D > 0.5 / GAIN * 0.999) if GAIN < 0.5 else (t.D * GAIN > 0.5)
    w = t.w > 0.5
    both, either = float((m & d & w).sum()), float(((m | d) & w).sum())
    return both / either if either else 0.0


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_panels(grey):
    """The twelve frames from measure.py, each with its first line made the leftmost one
    that crosses the window under the rail."""
    panels, mount = measure.find_panels(grey)
    frames = []
    for box in panels:
        fr = measure.read_frame(grey, box)
        j0 = min(j for j in range(-4, 6) if fr.line_x(j, fr.rail[1]) >= fr.box[0] + 1)
        a0, a1, b0, b1 = fr.pencil
        fr.pencil = (a0 + b0 * j0, a1 + b1 * j0, b0, b1)
        fr.x_first = fr.pencil[0] + fr.pencil[1] * fr.datum
        frames.append(fr)
    return frames, mount


def tone(rgb, pixels):
    """The middle colour of some pixels, as #rrggbb."""
    n = np()
    if not len(pixels):
        return None
    med = n.median(n.asarray(pixels, dtype=float), axis=0)
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in med)


def sample_tones(photo, frames, mount, fig, poses):
    """The colours the builders use, each the middle colour of the pixels it stands for."""
    n = np()
    from PIL import Image
    rgb = n.asarray(Image.open(photo).convert("RGB"))
    h, w = rgb.shape[:2]
    out = {}
    out["card"] = tone(rgb, rgb[mount[3] + 20:h - 60, 200:w - 200].reshape(-1, 3))
    bars = rgb[mount[1] + 8:mount[1] + 40, mount[0] + 100:mount[2] - 100].reshape(-1, 3)
    out["mount"] = tone(rgb, bars)
    screen, horse, line, shirt, rail = [], [], [], [], []
    for k, (fr, pose) in enumerate(zip(frames, poses), 1):
        x0, y0, x1, y1 = fr.box
        ys = n.arange(int(fr.rail[1]) + 6, int(fr.levels[0]) - 6, 3)
        xs = n.arange(x0 + 6, x1 - 6, 3)
        parts = figure.capsules(pose, fig)
        for y in ys[::4]:
            for x in xs[::4]:
                u, v = fr.inches(float(x), float(y))
                near = min(abs(fr.line_behind(float(x), float(y)) - j) for j in range(-1, 10))
                grey = float(rgb[y, x].mean())
                if figure.inside((u, v), parts):
                    if grey < (fr.screen + fr.horse) / 2:
                        horse.append(rgb[y, x])
                elif near > 0.1 and min(capsule.distance((u, v), c["a"], c["ra"], c["b"], c["rb"]) for c in parts) > 3.0:
                    screen.append(rgb[y, x])
        for j in range(0, 7):
            for y in ys[::6]:
                x = int(round(fr.line_x(j, float(y))))
                u, v = fr.inches(float(x), float(y))
                if x0 + 4 < x < x1 - 4 and min(capsule.distance((u, v), c["a"], c["ra"], c["b"], c["rb"]) for c in parts) > 3.0:
                    line.append(rgb[y, x])
        ry = int(round((fr.rail[0] + fr.rail[1]) / 2))
        rail += [rgb[ry, x] for x in range(x0 + 20, x0 + (x1 - x0) // 2, 5)]
        if not pose.get("shirt_dark"):
            torso = next(c for c in parts if c["name"] == "rider_torso")
            others = [c for c in parts if c["tone"] in figure.DARK]
            bx0, by0, bx1, by1 = capsule.bounds(torso["a"], torso["ra"], torso["b"], torso["rb"])
            for vv in n.arange(by0, by1, 0.5):
                for uu in n.arange(bx0, bx1, 0.5):
                    p = (float(uu), float(vv))
                    if capsule.distance(p, torso["a"], torso["ra"] - 1.0, torso["b"], torso["rb"] - 1.0) < 0 and \
                            all(capsule.distance(p, c["a"], c["ra"], c["b"], c["rb"]) > 1.0 for c in others):
                        x, y = fr.pixels(*p)
                        shirt.append(rgb[int(round(y)), int(round(x))])
    out.update(screen=tone(rgb, screen), horse=tone(rgb, horse), line=tone(rgb, line), rail=tone(rgb, rail),
               shirt=tone(rgb, shirt))
    out["rider"] = out["horse"]
    return out


def panel_record(fr):
    a0, a1, b0, b1 = fr.pencil
    return dict(box=[int(v) for v in fr.box], scale=round(fr.scale, 4), x_first=round(fr.x_first, 2),
                datum=round(fr.datum, 2), lean=round(-a1, 5), fan=round(b1, 5),
                rail=[int(fr.rail[0]), int(fr.rail[1])], level_slope=round(fr.slope, 5),
                line_rms=round(fr.rms, 2))


def rounded(pose):
    out = {k: round(float(pose[k]), 2) for k in figure.POSE_KEYS}
    out["shirt_dark"] = bool(pose.get("shirt_dark", False))
    return out


def round_figure(fig):
    return json.loads(json.dumps(fig), parse_float=lambda s: round(float(s), 2))


def fit(photo=measure.PHOTO, only=None, say=print):
    grey = measure.load(photo)
    frames, mount = read_panels(grey)
    ks = list(range(1, 13)) if only is None else only
    fine = {k: Target(grey, frames[k - 1], FINE) for k in ks}
    coarse = {k: Target(grey, frames[k - 1], COARSE) for k in ks}
    fig = copy.deepcopy(START)
    search = Search(fig)
    poses, unseen = {}, {}
    for k in ks:
        best = None
        for place in trunk_places(coarse[k], search):
            pose, hidden = first_pose(coarse[k], search, fig, place)
            options = []
            for dark in (False, True):
                trial = dict(pose, shirt_dark=dark)
                options.append(refine(trial, fig, fine[k], scales=(1.0, 0.5), sweeps=2))
            pose, c = min(options, key=lambda o: o[1])
            if best is None or c < best[1]:
                best = (pose, c, hidden)
        poses[k], unseen[k] = best[0], best[2]
        say(f"  panel {k:2d}: first pose {best[1]:7.1f} sq in; unseen {', '.join(best[2]) or 'none'}")
    for turn in range(3):
        fig, total = refine_figure(fig, [poses[k] for k in ks], [fine[k] for k in ks], say=say)
        search = Search(fig)
        for k in ks:
            pose, c = refine(poses[k], fig, fine[k])
            again, c2 = refine(search_legs(pose, fig, coarse[k], search), fig, fine[k])
            if c2 < c - 0.5:
                pose, c = again, c2
                say(f"  panel {k:2d}: legs found again, {c:.1f}")
            poses[k] = pose
        say(f"  round {turn + 1}: {sum(cost(poses[k], fig, fine[k]) for k in ks):.1f} sq in over {len(ks)} panels")
    fig = round_figure(fig)
    out_poses, records = [], []
    for k in ks:
        pose = rounded(poses[k])
        t = fine[k]
        records.append(dict(panel=k, mismatch=round(mismatch(pose, fig, t), 1), overlap=round(overlap(pose, fig, t), 4),
                            area=round(float(paint(figure.capsules(pose, fig), t).sum()) / t.res ** 2, 1),
                            pinned=pinned(pose, fig, t)))
        out_poses.append(pose)
    return dict(
        source=dict(file=str(Path(photo).relative_to(HERE)) if Path(photo).is_relative_to(HERE) else Path(photo).name,
                    sha256=sha256(photo)),
        settings=dict(gain=GAIN, fine=FINE, coarse=COARSE, below=measure.BELOW, move=MOVE),
        card=dict(size=list(grey.size), mount=[int(v) for v in mount]),
        tones=sample_tones(photo, [frames[k - 1] for k in ks], mount, fig, out_poses),
        panels=[panel_record(frames[k - 1]) for k in ks],
        figure=fig, poses=out_poses, fit=records)


def check(say=print):
    """fitted.json against the photograph: the same file, the same panels, the mismatch it
    records, and no single step that makes any pose fit better by a square inch."""
    got = json.loads(FITTED.read_text(encoding="utf-8"))
    photo = HERE / got["source"]["file"]
    bad = []
    if sha256(photo) != got["source"]["sha256"]:
        bad.append("the photograph is not the file the fit was made on")
    grey = measure.load(photo)
    frames, _ = read_panels(grey)
    for k, (fr, rec, pose, row) in enumerate(zip(frames, got["panels"], got["poses"], got["fit"]), 1):
        if panel_record(fr) != rec:
            bad.append(f"panel {k}: measure.py now reads the panel differently")
        t = Target(grey, fr, FINE)
        now = mismatch(pose, got["figure"], t)
        if abs(now - row["mismatch"]) > 0.2:
            bad.append(f"panel {k}: mismatch {now:.1f} sq in where fitted.json records {row['mismatch']}")
        base = cost(pose, got["figure"], t)
        for key in NUMBERS:
            for sign in (1.0, -1.0):
                trial = dict(pose)
                trial[key] = pose[key] + sign * (0.25 if key in figure.PLACES else 1.0)
                gain = base - cost(trial, got["figure"], t)
                if gain > 1.0:
                    bad.append(f"panel {k}: moving {key} by {sign:+g} fits better by {gain:.1f} sq in")
        say(f"  panel {k:2d}: mismatch {now:6.1f} sq in, overlap {overlap(pose, got['figure'], t):.3f}")
    for line in bad:
        say("  WRONG: " + line)
    return not bad


def overlay(target, got=None, zoom=1.6):
    """The fitted figure's outlines over the photograph, the twelve panels on one sheet."""
    from PIL import Image, ImageDraw
    got = json.loads(FITTED.read_text(encoding="utf-8")) if got is None else got
    photo = Image.open(HERE / got["source"]["file"]).convert("RGB")
    grey = measure.load(HERE / got["source"]["file"])
    frames, _ = read_panels(grey)
    colours = dict(trunk=(255, 210, 0), neck=(255, 210, 0), head=(255, 210, 0), tail=(255, 210, 0),
                   fore_a=(255, 60, 60), hind_a=(255, 60, 60), fore_b=(60, 200, 255), hind_b=(60, 200, 255),
                   rider=(120, 255, 120), rider_leg=(120, 255, 120), rider_arm=(120, 255, 120))
    w = max(fr.box[2] - fr.box[0] for fr in frames)
    h = max(fr.box[3] - fr.box[1] for fr in frames)
    n = len(got["poses"])
    cols = 4 if n > 3 else n
    sheet = Image.new("RGB", (round(cols * (w * zoom + 8)), round(-(-n // cols) * (h * zoom + 8))), (20, 20, 20))
    for i, (fr, pose) in enumerate(zip(frames[:n] if n == 12 else [frames[r["panel"] - 1] for r in got["fit"]], got["poses"])):
        x0, y0, x1, y1 = fr.box
        tile = photo.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * zoom), round((y1 - y0) * zoom)), Image.LANCZOS)
        draw = ImageDraw.Draw(tile)
        for c in figure.capsules(pose, got["figure"]):
            pts = [fr.pixels(*p) for p in capsule.outline(c["a"], c["ra"], c["b"], c["rb"], 6)]
            pts = [((x - x0) * zoom, (y - y0) * zoom) for x, y in pts]
            draw.line(pts + pts[:1], fill=colours[c["group"]], width=1)
        sheet.paste(tile, (round((i % cols) * (w * zoom + 8)), round((i // cols) * (h * zoom + 8))))
    sheet.save(target)


def main(argv):
    if "--check" in argv:
        return 0 if check() else 1
    if "--overlay" in argv:
        overlay(argv[argv.index("--overlay") + 1])
        return 0
    only = [int(v) for v in argv[argv.index("--panels") + 1].split(",")] if "--panels" in argv else None
    got = fit(only=only)
    target = Path(argv[argv.index("--out") + 1]) if "--out" in argv else FITTED
    target.write_text(json.dumps(got, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {target}")
    for row in got["fit"]:
        loose = [k for k, v in row["pinned"].items() if v < 2.0]
        print(f"  panel {row['panel']:2d}: mismatch {row['mismatch']:6.1f} sq in, overlap {row['overlap']:.3f}; "
              f"{len(loose)} of {len(row['pinned'])} numbers not pinned")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
