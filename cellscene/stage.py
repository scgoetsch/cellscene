"""The stage: describe a scene as calls, get layered, editable SVG.

    st = Stage(View((0, 0, 1400, 960), unit=60), "My_scene")
    st.membrane_pair("", knots_a, knots_b)
    st.protein("Kinase", "orange", "Kinase", (140, 160), 172, 108)
    st.arrow("activate", [(350, 118), (240, 146)], "blue")
    st.write("my_scene.svg")

How it arrives at the picture:

  * OBJECTS, NOT STROKES. A lipid, a body, a rod is placed by rule (spaced along its own offset
    line, fitted to its box, scattered inside a polygon); nothing is drawn at a typed coordinate.
  * ONE LIGHT. Every gradient is computed from the Style's two lamps, so a sphere, an ellipsoid
    at any angle and a rod at any angle agree about where the light is.
  * DEPTH. Each item carries a depth and is written back to front.

What a renderer does and this cannot: shadows, reflections, noise textures. What this gives and
a render cannot: every lipid a reusable instance, every body a shape with a gradient, every
label live text, every arrow a stroke.

Coordinates are page pixels, y down. Sizes of lipids, rods and type are in scene units; a View
says how many page pixels one unit is. Standard library only.
"""
from __future__ import annotations

import math
import random
from pathlib import Path as FsPath
from xml.sax.saxutils import escape

from .font import Font
from .geometry import (Chain, Path, add, auto_handles, circle_knots, cumulative, extend_knots,
                       gap_side, hash_random, left, loop_tangents, mix, mul, num,
                       point_in_polygon, pt, resample, spread_along, spread_around, sub,
                       superellipse, tangents, trim, unit)
from .light import _unit3, shade, to_lin
from .style import Style


def stops_xml(stops) -> str:
    return "".join(f'<stop offset="{num(t)}" stop-color="{c}"/>' for t, c in stops)


def fine(v: float) -> str:
    """A number for a matrix: four decimals, where num() keeps two."""
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# =========================================================================================
# the frame
# =========================================================================================
class View:
    """A rectangle of the page and its scale.

    box       (x0, y0, x1, y1) in page pixels: what the drawing shows
    unit      page pixels per scene unit: sets how big a lipid, a rod and type are drawn
    rows      how many rows of lipids a membrane's gap-facing leaflet shows
    rise      how far each further row steps toward the gap, in units (default: the Style's)
    label_px  the largest a label fitted inside a body may be set, in page px of type size
              (default 0.55 unit)
    dpi       page pixels per inch: the physical size the SVG declares
    """

    def __init__(self, box, unit, rows=4, rise=None, label_px=None, dpi=600.0):
        self.box, self.U, self.dpi = tuple(box), float(unit), float(dpi)
        self.rows, self.rise = rows, rise
        self.label_px = 0.55 * self.U if label_px is None else label_px
        x0, y0, x1, y1 = self.box
        if not (x1 > x0 and y1 > y0 and self.U > 0):
            raise ValueError("a View needs x1 > x0, y1 > y0 and a positive unit")
        self.W, self.H = (x1 - x0) / self.U, (y1 - y0) / self.U


# =========================================================================================
# the stage
# =========================================================================================
class Stage:
    def __init__(self, view: View, name: str, style: Style | None = None, instances: bool = True):
        """`instances=False` writes every lipid out in full instead of reusing one definition,
        for a program that mishandles <use>; the file comes out about twice the size."""
        self.v, self.name, self.instances = view, name, instances
        s = self.s = style or Style()
        self.font = Font(s.font_path)
        self.em = self.font.bbox_em if s.type_unit == "bbox" else 1.0
        self.rise = s.row_rise if view.rise is None else view.rise
        self.L_BACK, self.L_RODS, self.L_MEMBRANES, self.L_BODIES, self.L_NOTES = s.layers
        self.defs = {}
        self.items = {layer: [] for layer in s.layers}
        self.bodies, self.labels, self.arrows, self.pairs = {}, [], [], []
        self.membranes, self.texts = [], []
        self.rod_groups, self.sheaths = {}, {}
        self.shapes, self.symbols, self.placed = {}, {}, {}
        self._seq = 0
        self._closed = False
        x0, y0, x1, y1 = view.box
        self._put(self.L_BACK, s.y_back, f'<rect id="{s.backdrop_id}" x="{num(x0)}" '
                  f'y="{num(y0)}" width="{num(x1 - x0)}" height="{num(y1 - y0)}" '
                  f'fill="{s.colour(s.background)}"/>')

    # ---- bookkeeping ---------------------------------------------------------------------
    def _put(self, layer, depth, xml):
        self._seq += 1
        self.items[layer].append((-depth, self._seq, xml))

    def _def(self, key, xml):
        self.defs.setdefault(key, xml)
        return key

    # ---- membranes -----------------------------------------------------------------------
    def path(self, name, knots, extend_px=0.0, closed=False):
        """A Bezier path from knots. `extend_px` runs both ends straight on, so a membrane that
        stops at the frame leaves it."""
        return Path(name, extend_knots(knots, extend_px) if extend_px else knots, closed)

    def _lipid_defs(self, k):
        """One lipid of depth row k: a shaded head and two wavy tails. Defined once and
        reused by reference; or, with instances off, written out in full every time. Returns
        the XML of one lipid, with {turn} for the angle its tails take."""
        S, lamp = self.s, self.s.light
        U, s = self.v.U, S.row_shrink ** k
        head = mix(to_lin(S.colours["head"]), to_lin(S.colours["head_far"]),
                   min(1.0, k * S.row_darken))
        centre = math.hypot(lamp.HALF[0], lamp.HALF[1])    # the gradient is centred on the gloss
        self._def(f"Lipid_head_light_r{k}",
                  f'<radialGradient id="Lipid_head_light_r{k}" cx="{num(0.5 + centre * lamp.TOWARD[0] / 2)}" '
                  f'cy="{num(0.5 + centre * lamp.TOWARD[1] / 2)}" r="{num((1 + centre) / 2)}">'
                  + stops_xml(lamp.ball_stops(head, centre, S.head_level * S.row_shade[k], gloss=0.6))
                  + '</radialGradient>')
        head_xml = f'r="{num(S.head_r * U * s)}" fill="url(#Lipid_head_light_r{k})"/>'
        top, bottom = S.head_r * 0.7 * U * s, (S.leaflet - 0.005) * U * s
        d = ""
        for sx in (-0.085, 0.085):
            wave = [((sx + 0.03 * math.sin(i / 8 * math.pi * 3.0)) * U * s,
                     top + (bottom - top) * i / 8) for i in range(9)]
            d += "M" + "L".join(pt(p) for p in wave)
        tails_xml = (f'd="{d}" fill="none" '
                     f'stroke="{shade(to_lin(S.colours["tail"]), S.tail_level * S.row_shade[k])}" '
                     f'stroke-width="{num(1.7 * S.tail_r * U * s)}" '
                     f'stroke-linecap="round" stroke-linejoin="round"')
        if self.instances:
            self._def(f"Lipid_head_r{k}", f'<circle id="Lipid_head_r{k}" {head_xml}')
            self._def(f"Lipid_tails_r{k}", f'<path id="Lipid_tails_r{k}" {tails_xml}/>')
            return ('<use xlink:href="#Lipid_tails_r%d" transform="rotate({turn})"/>'
                    '<use xlink:href="#Lipid_head_r%d"/>' % (k, k))
        return f'<path {tails_xml} transform="rotate({{turn}})"/><circle {head_xml}'

    def lipids(self, name, path, side, rows, back_rows=1):
        """Two leaflets of rigid lipids on a path. Every row is spaced along ITS OWN head line
        (the path offset by that row's distance), so a bend holds fewer lipids inside and more
        outside. The leaflet on `side` (+1: the left of the path's direction as seen, -1: the
        right) repeats in `rows` rows that step further that way; the other leaflet has
        `back_rows`."""
        S, U = self.s, self.v.U
        dense = resample(path.sample(24), 0.04 * U)
        normal = [left(t) for t in (loop_tangents(dense) if path.closed else tangents(dense))]
        record, groups = {}, []
        for sign, count, label in ((1.0, min(rows, S.max_rows), "row"),
                                   (-1.0, min(back_rows, S.max_back), "back")):
            for k in range(count):
                reach = side * (S.leaflet * sign + self.rise * k) * U
                line = [add(p, mul(n, reach)) for p, n in zip(dense, normal)]
                if path.closed:   # odd rows start half a spacing round: the sheet packs like a lattice
                    seats = spread_around(line, S.spacing * U, 0.5 if k % 2 else 0.0)
                else:
                    if k % 2:     # odd rows start half a spacing along
                        line = trim(line, 0.5 * S.spacing * U)
                    seats = spread_along(line, S.spacing * U)
                record[(label, k)] = [(p, mul(left(t), side * sign)) for p, t in seats]
        for (label, k), row in sorted(record.items(), key=lambda kv: (-kv[0][1], kv[0][0])):
            lipid = self._lipid_defs(k)
            body = "".join(
                f'<g transform="translate({pt(p)})">'
                + lipid.format(turn=num(math.degrees(math.atan2(o[0], -o[1])))) + '</g>'
                for p, o in row)
            groups.append(f'<g id="{name}_{label}{k}">{body}</g>')
        self._put(self.L_MEMBRANES, 0.0, f'<g id="{name}">{"".join(groups)}</g>')
        rec = dict(name=name, path=path, side=side, rows=record)
        self.membranes.append(rec)
        return rec

    def membrane(self, name, knots, side=1.0, rows=None, back_rows=1, extend_px=0.0):
        """One membrane on its own. `side` is the side its rows step toward: +1 the left of the
        path's direction as seen, -1 the right."""
        path = self.path(name + "_path", knots, extend_px)
        return self.lipids(name, path, side, self.v.rows if rows is None else rows, back_rows)

    def membrane_pair(self, tag, a_knots, b_knots, rows=None, extend_px=0.0, names=("A", "B")):
        """Two membranes facing each other across a gap: paths, lipids, and the gap fill. The
        two paths must run the same way. Groups are named {tag}{name}_lipids and {tag}Gap."""
        S, U, rows = self.s, self.v.U, rows or self.v.rows
        pa = self.path(f"{tag}{names[0]}_path", a_knots, extend_px)
        pb = self.path(f"{tag}{names[1]}_path", b_knots, extend_px)
        sa, sb = pa.sample(24), pb.sample(24)
        if (math.dist(sa[0], sb[0]) + math.dist(sa[-1], sb[-1])
                > math.dist(sa[0], sb[-1]) + math.dist(sa[-1], sb[0])):
            raise RuntimeError(f"{tag}: the two paths of a pair must run the same way")
        side_a, side_b = gap_side(sa, sb, 12.0 * U), gap_side(sb, sa, 12.0 * U)
        outline = []
        for path, side, backwards in ((pa, side_a, False), (pb, side_b, True)):
            dense = resample(path.sample(24), 0.1 * U)
            edge = [add(p, mul(left(t), side * S.leaflet * U))
                    for p, t in zip(dense, tangents(dense))]
            outline += edge[::-1] if backwards else edge
        self._put(self.L_BACK, S.y_gap, f'<path id="{tag}Gap" d="M{"L".join(pt(p) for p in outline)}Z" '
                  f'fill="{S.colours["gap"]}"/>')
        la = self.lipids(f"{tag}{names[0]}_lipids", pa, side_a, rows)
        lb = self.lipids(f"{tag}{names[1]}_lipids", pb, side_b, rows)
        pair = dict(tag=tag, paths=(pa, pb), lipids=(la, lb), sides=(side_a, side_b), rows=rows,
                    gap=outline)
        self.pairs.append(pair)
        return pair

    def vesicle(self, name, at, radius_px, rows=1, back_rows=1, lumen="gap"):
        """A closed round membrane, `radius_px` to its midplane. Its rows step inward, toward
        the lumen, which is filled with the colour `lumen` (None for no fill)."""
        S, U = self.s, self.v.U
        path = Path(name + "_path", circle_knots(at, radius_px), closed=True)
        pts = path.sample(24)
        out = left(unit(sub(pts[1], pts[0])))
        side = 1.0 if out[0] * (at[0] - pts[0][0]) + out[1] * (at[1] - pts[0][1]) > 0 else -1.0
        inner = radius_px - (S.leaflet + self.rise * (min(rows, S.max_rows) - 1) + S.head_r) * U
        if inner <= 0:
            raise ValueError(f"{name}: a vesicle this small has no room for {rows} row(s) of lipids")
        if lumen:
            dense = resample(pts, 0.1 * U)
            edge = [add(p, mul(left(t), side * S.leaflet * U))
                    for p, t in zip(dense, loop_tangents(dense))]
            self._put(self.L_BACK, S.y_gap, f'<path id="{name}_lumen" '
                      f'd="M{"L".join(pt(p) for p in edge[:-1])}Z" fill="{S.colour(lumen)}"/>')
        rec = self.lipids(name, path, side, rows, back_rows)
        rec.update(at=at, radius=radius_px)
        return rec

    def edge(self, mem, step=0.1):
        """Page-px points along the line of heads on a membrane's row side: where a fill that
        stops at the membrane should end. `mem` is what membrane(), lipids() or vesicle()
        returned. Join it to a few frame corners to outline a region."""
        U, path = self.v.U, mem["path"]
        dense = resample(path.sample(24), step * U)
        own = loop_tangents(dense) if path.closed else tangents(dense)
        return [add(p, mul(left(t), mem["side"] * self.s.leaflet * U)) for p, t in zip(dense, own)]

    def region(self, name, outline, colour="outside"):
        """A flat fill behind everything else: the field on one side of a membrane, say.
        `outline` is page-px points; it is closed for you."""
        self._put(self.L_BACK, self.s.y_gap, f'<path id="{name}" d="M{"L".join(pt(p) for p in outline)}Z" '
                  f'fill="{self.s.colour(colour)}"/>')

    # ---- bodies --------------------------------------------------------------------------
    def body(self, name, key, at, long_px, short_px, angle=0.0, square=1.0, layer=0, thick=0.68):
        """A glossy superellipsoid: an oval (square=1) or a rounded box (square < 1), its long
        axis turned `angle` degrees anticlockwise as the eye sees it. `key` is a palette name,
        '#rrggbb', or (colour, pale tint, label ink). A higher `layer` is nearer the eye."""
        self._seq += 1
        self.bodies[name] = dict(name=name, key=key, tint=self.s.tint(key), at=at, a=long_px / 2,
                                 b=short_px / 2, angle=angle, square=square, layer=layer,
                                 thick=thick, seq=self._seq, labels=[])
        return self.bodies[name]

    def protein(self, name, key, label, at, long_px, short_px, angle=0.0, box=False, layer=0,
                label_at=None, label_angle=None):
        """A body with its label fitted inside it."""
        self.body(name, key, at, long_px, short_px, angle, square=0.42 if box else 1.0, layer=layer)
        if label:
            self.label(name, label, label_at or at, angle if label_angle is None else label_angle)

    def label(self, body_name, text, at, angle):
        """Type fitted inside a body: as large as fits, up to the View's label_px."""
        rec = self.bodies[body_name]
        w1, h1 = self.text_size(text)
        a, b = rec["a"], rec["b"]
        if rec["square"] < 1.0:
            size = min(0.84 * 2 * a / w1, 0.74 * 2 * b / h1)
        else:   # the corners of the text box must stay inside the ellipse
            size = math.sqrt(0.88 / ((w1 / (2 * a)) ** 2 + (h1 / (2 * b)) ** 2))
        size = min(size, self.v.label_px)
        xml, info = self._type("Label_" + body_name, text, at, size, rec["tint"][3] or "ink", angle)
        label = dict(info, body=body_name, xml=xml)
        rec["labels"].append(label)
        self.labels.append(label)
        return label

    def _local(self, rec, v):
        """A page vector (x, y[, z]) in a body's own frame: x along its long axis."""
        c, s = math.cos(math.radians(rec["angle"])), math.sin(math.radians(rec["angle"]))
        return (v[0] * c - v[1] * s, v[0] * s + v[1] * c) + tuple(v[2:])

    @staticmethod
    def inside(rec, x, y, slack=1.0):
        """Is a point of the body's own frame inside its outline?"""
        e = 2.0 / rec["square"]
        return (abs(x) / rec["a"]) ** e + (abs(y) / rec["b"]) ** e <= slack

    def covers(self, rec, p):
        """Does this body cover a page point?"""
        return self.inside(rec, *self._local(rec, sub(p, rec["at"])))

    def _body_xml(self, rec):
        S, lamp = self.s, self.s.light
        name, a, b, sq = rec["name"], rec["a"], rec["b"], rec["square"]
        tid, base, hi, _ = rec["tint"]
        c = b * rec["thick"]

        def where(n):
            """Where an ellipsoid of half-axes (a, b, c) has surface normal n: its own frame."""
            n = self._local(rec, n)
            d = math.sqrt((a * n[0]) ** 2 + (b * n[1]) ** 2 + (c * n[2]) ** 2)
            return (a * a * n[0] / d, b * b * n[1] / d)

        # the body colour: a radial gradient centred where the surface turns toward the light,
        # reaching the far edge, with the stops a lit sphere has along that line
        g = where(lamp.sphere_normal(lamp.centre_at))
        gx, gy = g[0] / a, g[1] / b
        fill = self._def(f"{name}_light",
                         f'<radialGradient id="{name}_light" gradientUnits="userSpaceOnUse" '
                         f'cx="{num(gx)}" cy="{num(gy)}" r="{num(1.0 + math.hypot(gx, gy))}" '
                         f'gradientTransform="scale({num(a)} {num(b)})">'
                         + stops_xml(lamp.ball_stops(mix(to_lin(base), to_lin(hi), S.mottle_mean),
                                                     lamp.centre_at, S.body_level))
                         + '</radialGradient>')
        # the limb: a form darkens toward its outline, which is what tells two touching bodies
        # apart. One shared gradient, stretched over each outline's own box.
        # A rounded box reaches further from its centre at the corners than an oval does, so
        # its limb is spread over a wider circle.
        kind, reach, ramp = (("Limb", 0.5, ((0.0, 0.0), (0.72, 0.0), (0.86, 0.07), (0.95, 0.2),
                                            (1.0, 0.36))) if sq == 1.0 else
                             ("Limb_box", 0.62, ((0.0, 0.0), (0.55, 0.0), (0.72, 0.07),
                                                 (0.86, 0.18), (1.0, 0.32))))
        rim = self._def(kind, f'<radialGradient id="{kind}" r="{num(reach)}">' + "".join(
            f'<stop offset="{num(t)}" stop-color="#000000" stop-opacity="{num(o)}"/>'
            for t, o in ramp) + '</radialGradient>')
        if sq == 1.0:
            outline = f'rx="{num(a)}" ry="{num(b)}"'
            shape = (f'<ellipse id="{name}_shape" {outline} fill="url(#{fill})"/>',
                     f'<ellipse id="{name}_limb" {outline} fill="url(#{rim})"/>')
        else:
            outline = f'd="{superellipse(a, b, sq)}"'
            shape = (f'<path id="{name}_shape" {outline} fill="url(#{fill})"/>',
                     f'<path id="{name}_limb" {outline} fill="url(#{rim})"/>')

        # mottle: soft lighter patches, placed where they fit wholly inside the outline
        rng = random.Random(name)
        tints = []
        for tag, colour in (("pale", hi), ("deep", shade(to_lin(base), 0.8))):
            tints.append(self._def(
                f"Mottle_{tid}_{tag}", f'<radialGradient id="Mottle_{tid}_{tag}">'
                f'<stop offset="0" stop-color="{colour}" stop-opacity="0.5"/>'
                f'<stop offset="0.6" stop-color="{colour}" stop-opacity="0.22"/>'
                f'<stop offset="1" stop-color="{colour}" stop-opacity="0"/></radialGradient>'))
        patches, made = "", 0
        want = max(6, min(16, round(a * b / (0.11 * self.v.U ** 2))))
        for _ in range(400):
            if made >= want:
                break
            r = rng.uniform(0.16, 0.38) * b
            q, rad = rng.uniform(0, 2 * math.pi), math.sqrt(rng.uniform(0, 1)) * 0.9
            x, y = rad * a * math.cos(q), rad * b * math.sin(q)
            if all(self.inside(rec, x + r * math.cos(w), y + r * math.sin(w))
                   for w in (i * math.pi / 6 for i in range(12))):
                patches += (f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}" '
                            f'fill="url(#{tints[made % 2]})"/>')
                made += 1

        # gloss: a soft white patch where the surface mirrors the lamp to the eye
        half, cone = lamp.HALF, lamp.GLOSS_CONE
        hx, hy = where(half)
        u = _unit3((half[2], 0.0, -half[0]))
        w = (half[1] * u[2] - half[2] * u[1], half[2] * u[0] - half[0] * u[2],
             half[0] * u[1] - half[1] * u[0])
        rx = ry = 0.0
        for i in range(12):
            q = i * math.pi / 6
            n = tuple(math.cos(cone) * half[j] + math.sin(cone)
                      * (math.cos(q) * u[j] + math.sin(q) * w[j]) for j in range(3))
            px, py = where(n)
            rx, ry = max(rx, abs(px - hx)), max(ry, abs(py - hy))
        rx, ry = min(rx, 2.2 * ry), min(ry, 2.2 * rx)   # a highlight, not a streak
        while not all(self.inside(rec, hx + rx * math.cos(q), hy + ry * math.sin(q))
                      for q in (i * math.pi / 6 for i in range(12))):
            rx, ry = rx * 0.92, ry * 0.92
        gloss = self._def("Gloss", '<radialGradient id="Gloss">' + "".join(
            f'<stop offset="{num(f)}" stop-color="#ffffff" stop-opacity="{num(o)}"/>'
            for f, o in ((0.0, 0.95), (0.3, 0.88), (0.5, 0.55), (0.7, 0.22), (0.85, 0.07),
                         (1.0, 0.0))) + '</radialGradient>')
        shine = (f'<ellipse id="{name}_gloss" cx="{num(hx)}" cy="{num(hy)}" rx="{num(rx)}" '
                 f'ry="{num(ry)}" fill="url(#{gloss})"/>')
        turn = f' rotate({num(-rec["angle"])})' if rec["angle"] else ""
        return (f'<g id="{name}_body" transform="translate({pt(rec["at"])}){turn}">{shape[0]}'
                f'<g id="{name}_mottle">{patches}</g>{shape[1]}{shine}</g>')

    # ---- text ----------------------------------------------------------------------------
    def text_size(self, body):
        """Ink width and height of a one-line string at size 1."""
        _, x0, x1, y0, y1 = self.font.measure(body)
        return ((x1 - x0) * self.em, (y1 - y0) * self.em)

    def _type(self, name, body, at, size, ink, angle=0.0, align="CENTER", halo=None):
        """Live text at a page point; `size` is in page px of the Style's type unit. It is
        centred on the font's ascent and descent, lines set 0.95 of the font's bounding box
        apart. White type gets a dark copy nudged down and right; `halo` gives it an outline in
        a background colour so it reads over a network. Returns the XML and the ink box."""
        S, f, lines = self.s, self.font, body.split("\n")
        px = size * self.em
        box = size / (f.bbox_em / self.em)      # the same size as a bounding-box height
        pitch = 0.95 * box
        first = (f.asc + f.desc) / f.upm / 2 * px - (len(lines) - 1) * pitch / 2
        style = (f'font-family="{S.font_family}" font-weight="{S.font_weight}" font-size="{num(px)}" '
                 f'text-anchor="{"middle" if align == "CENTER" else "start"}"')
        turn = f' rotate({num(-angle)})' if angle else ""

        def one(ident, colour, dx=0.0, dy=0.0, extra=""):
            where = f'transform="translate({num(at[0] + dx)} {num(at[1] + dy)}){turn}"'
            if len(lines) == 1:
                inner, y = escape(body), f' y="{num(first)}"'
            else:
                inner, y = "".join(f'<tspan x="0" y="{num(first + i * pitch)}">{escape(line)}</tspan>'
                                   for i, line in enumerate(lines)), ""
            return (f'<text id="{ident}" {where}{y} {style} fill="{S.colour(colour)}"'
                    f'{extra}>{inner}</text>')

        parts = []
        if halo:
            edge = S.colour(halo)
            parts.append(one(name + "_halo", halo, extra=f' stroke="{edge}" stroke-width='
                             f'"{num(0.15 * box)}" stroke-linejoin="round"'))
        if ink == "white":
            parts.append(one(name + "_shadow", "ink", 0.032 * box, 0.032 * box))
        parts.append(one(name if not parts else name + "_type", ink))
        xml = parts[0] if len(parts) == 1 else f'<g id="{name}">{"".join(parts)}</g>'

        # the ink box, as page corners, for the checks
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        corners, own = [], []
        for i, line in enumerate(lines):
            adv, x0, x1, y0, y1 = f.measure(line)
            start = -adv * px / 2 if align == "CENTER" else 0.0
            for x, y in ((start + x0 * px, first + i * pitch - y1 * px),
                         (start + x1 * px, first + i * pitch - y1 * px),
                         (start + x1 * px, first + i * pitch - y0 * px),
                         (start + x0 * px, first + i * pitch - y0 * px)):
                own.append((x, y))
                corners.append((at[0] + x * c + y * s, at[1] - x * s + y * c))
        ink_box = (max(x for x, _ in own) - min(x for x, _ in own),
                   max(y for _, y in own) - min(y for _, y in own))
        return xml, dict(name=name, text=body, at=at, px=px, angle=angle, corners=corners,
                         ink=ink_box, align=align)

    def text(self, name, body, at, size, ink="ink", angle=0.0, align="CENTER", halo=None, y=None):
        """A caption: `size` in scene units, `ink` and `halo` colour names or values, `angle`
        anticlockwise as seen, "\\n" for a new line, align "CENTER" or "LEFT"."""
        xml, info = self._type(name, body, at, size * self.v.U, ink, angle, align, halo)
        self._put(self.L_NOTES, self.s.y_text if y is None else y, xml)
        self.texts.append(info)
        return info

    # ---- arrows --------------------------------------------------------------------------
    def arrow(self, name, pts, colour, dotted=False, both=False, scale=1.0, y=None):
        """A stroke through the points with a head aimed at its end: solid, or dashed; `both`
        gives it a head at each end."""
        U = self.v.U * scale
        width, dash, gap, head, spread = 0.15 * U, 0.19 * U, 0.12 * U, 0.48 * U, 0.46 * U
        ch = Chain(auto_handles([tuple(map(float, p)) for p in pts]))
        if ch.length <= head * (2 if both else 1):
            raise ValueError(f"arrow {name}: {ch.length:.0f} px is too short for its head"
                             f"{'s' if both else ''} ({head:.0f} px each)")
        s0 = head - 0.02 * U if both else 0.5 * dash
        s1 = ch.length - head + 0.02 * U
        ink = self.s.colour(colour)
        if dotted:   # dashes centred on evenly spread points
            count = int((s1 - s0) / (dash + gap)) + 1
            pitch = (s1 - s0) / (count - 1) if count > 1 else dash + gap
            shaft = (f'<path id="Arrow_{name}_shaft" d="{ch.d(s0 - dash / 2, min(ch.length, s1 + dash / 2))}" '
                     f'fill="none" stroke="{ink}" stroke-width="{num(width)}" '
                     f'stroke-dasharray="{num(dash)} {num(pitch - dash)}"/>')
        else:
            shaft = (f'<path id="Arrow_{name}_shaft" d="{ch.d(s0, s1)}" fill="none" '
                     f'stroke="{ink}" stroke-width="{num(width)}"/>')
        heads, tips = "", []
        for base, tip, tag in ((ch.at(ch.length - head), ch.pts[-1], "head"),
                               (ch.at(head), ch.pts[0], "tail_head")):
            if tag == "tail_head" and not both:
                continue
            side = mul(left(unit(sub(tip, base))), spread / 2)
            heads += (f'<polygon id="Arrow_{name}_{tag}" points="{pt(tip)} {pt(add(base, side))} '
                      f'{pt(sub(base, side))}" fill="{ink}"/>')
            tips.append((base, tip))
        self._put(self.L_NOTES, self.s.y_arrow if y is None else y,
                  f'<g id="Arrow_{name}">{shaft}{heads}</g>')
        self.arrows.append(dict(name=name, dotted=dotted, both=both, pts=ch.pts, width=width,
                                tips=tips, spread=spread, segs=ch.segs))
        return self.arrows[-1]

    def arc_arrow(self, name, centre, radius_px, a0, a1, colour, n=9):
        """A circular arrow from angle a0 to a1 (degrees, anticlockwise as seen)."""
        pts = []
        for i in range(n):
            q = math.radians(a0 + (a1 - a0) * i / (n - 1))
            pts.append((centre[0] + radius_px * math.cos(q), centre[1] - radius_px * math.sin(q)))
        return self.arrow(name, pts, colour)

    # ---- filaments -----------------------------------------------------------------------
    def _rod(self, a, b, radius, key):
        """One straight rod: a rectangle shaded across its width as a lit cylinder lying at
        that angle. Angles are binned to 7.5 degrees so rods share their gradients."""
        S, lamp = self.s, self.s.light
        tid, colour, pale, _ = S.tint(key)
        base = mix(to_lin(colour), to_lin(pale), S.mottle_mean)
        level = S.rod_levels.get(key, S.rod_level) if isinstance(key, str) else S.rod_level
        turn = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        slot = round(turn / 7.5) % 48
        q = math.radians(slot * 7.5)
        across = (-math.sin(q), math.cos(q))
        stops = []
        for s in (-1.0, -0.82, -0.55, -0.25, 0.0, 0.25, 0.55, 0.82, 1.0):
            n = (s * across[0], s * across[1], math.sqrt(1.0 - s * s))
            light = level * (S.rod_flat + (1.0 - S.rod_flat) * lamp.lit(n))
            stops.append(((s + 1) / 2, shade(base, light, 0.1 * lamp.gleam(n))))
        fill = self._def(f"Rod_{tid}_{slot}", f'<linearGradient id="Rod_{tid}_{slot}" x1="0" y1="0" '
                         f'x2="0" y2="1">{stops_xml(stops)}</linearGradient>')
        return (f'<rect y="{num(-radius)}" width="{num(math.dist(a, b))}" height="{num(2 * radius)}" '
                f'transform="translate({pt(a)}) rotate({num(turn)})" fill="url(#{fill})"/>')

    def rods(self, name, segs, radius, key="filament_pale", jitter=0.0, seed=1, y=None):
        """Straight glossy rods from page-px end points [((x, y), (x, y)), ...], one group;
        `radius` in units. `jitter` scatters them in depth, which decides which lies over which."""
        y = self.s.y_filament if y is None else y
        rng = random.Random(seed)
        order = sorted(((y + rng.uniform(-jitter, jitter), i, a, b)
                        for i, (a, b) in enumerate(segs)), key=lambda r: (-r[0], r[1]))
        self.rod_groups[name] = sorted((i, a, b, depth) for depth, i, a, b in order)
        self._put(self.L_RODS, y, f'<g id="{name}">'
                  + "".join(self._rod(a, b, radius * self.v.U, key) for _, _, a, b in order)
                  + '</g>')

    def walls(self):
        """Points along every membrane drawn so far: what a network keeps clear of."""
        seen, out = set(), []
        for path in ([p for pair in self.pairs for p in pair["paths"]]
                     + [m["path"] for m in self.membranes]):
            if id(path) not in seen:
                seen.add(id(path))
                out += path.sample(12)
        return out

    def network(self, polygon, n, lengths, seed, clear_px=0.0, avoid=(), tries=14):
        """Random filament end points inside a page-px polygon, spread evenly, kept `clear_px`
        away from every membrane path and out of the `avoid` rectangles (x0, y0, x1, y1).
        `lengths` is (shortest, longest, commonest) in page px. Hand the result to rods()."""
        rng = random.Random(seed)
        walls = self.walls()
        x0, x1 = min(p[0] for p in polygon), max(p[0] for p in polygon)
        y0, y1 = min(p[1] for p in polygon), max(p[1] for p in polygon)

        def ok(p):
            if not point_in_polygon(p, polygon):
                return False
            if any(r[0] <= p[0] <= r[2] and r[1] <= p[1] <= r[3] for r in avoid):
                return False
            return all((p[0] - w[0]) ** 2 + (p[1] - w[1]) ** 2 >= clear_px ** 2 for w in walls)

        segs, centres = [], []
        for _ in range(n):
            best = None
            for _ in range(tries):
                c = (rng.uniform(x0, x1), rng.uniform(y0, y1))
                q, half = rng.uniform(0, math.pi), rng.triangular(*lengths) / 2
                a = (c[0] - half * math.cos(q), c[1] - half * math.sin(q))
                b = (c[0] + half * math.cos(q), c[1] + half * math.sin(q))
                if not all(ok((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
                           for u in (0.0, 0.25, 0.5, 0.75, 1.0)):
                    continue
                far = min(((c[0] - o[0]) ** 2 + (c[1] - o[1]) ** 2 for o in centres), default=1e12)
                if best is None or far > best[0]:
                    best = (far, a, b, c)
            if best:
                segs.append((best[1], best[2]))
                centres.append(best[3])
        return segs

    def sheath(self, name, path, offset, spacing=1.25, start=0.0, end=1.0, radius=0.06,
               length=1.9, cross=35.0, wobble=0.3, key="filament"):
        """Crossed filaments riding along a path, `offset` units to its left as seen (negative:
        its right), between the fractions `start` and `end` of its length. Each pair leans off
        the path by a repeatable random angle up to `wobble` radians."""
        U = self.v.U
        dense = resample(path.sample(24), 0.08 * U)
        line = [add(p, mul(left(t), offset * U)) for p, t in zip(dense, tangents(dense))]
        total = cumulative(line)[-1]
        seats = spread_along(trim(line, start * total, end * total), spacing * U)
        body, record = "", []
        for i, (p, t) in enumerate(seats):
            lean = math.atan2(t[1], t[0]) + self.s.sheath_turn * (2.0 * hash_random(i) - 1.0) * wobble
            record.append((p, lean))
            # the pair is two rods at -/+ cross; the first lies further back, so it is written first
            for q in (-math.radians(cross), math.radians(cross)):
                d = (math.cos(lean + q) * length * U / 2, math.sin(lean + q) * length * U / 2)
                body += self._rod(sub(p, d), add(p, d), radius * U, key)
        self.sheaths[name] = record
        self._put(self.L_RODS, self.s.y_filament, f'<g id="{name}">{body}</g>')

    # ---- block arrows, panels, frames ------------------------------------------------------
    def block_arrow(self, name, outline, key, pale_at, deep_at, bevel=0.14):
        """A flat slab (page-px outline), shaded pale -> deep between two page points. It faces
        the eye, so it shows the colours as they are. The stroke grows it by `bevel` units with
        mitred corners: a sharp barb comes out longer."""
        _, base, hi, _ = self.s.tint(key)
        face = self._def(f"{name}_face",
                         f'<linearGradient id="{name}_face" gradientUnits="userSpaceOnUse" '
                         f'x1="{num(pale_at[0])}" y1="{num(pale_at[1])}" x2="{num(deep_at[0])}" '
                         f'y2="{num(deep_at[1])}"><stop offset="0" stop-color="{hi}"/>'
                         f'<stop offset="1" stop-color="{base}"/></linearGradient>')
        self._put(self.L_BODIES, self.s.y_protein,
                  f'<polygon id="{name}" points="{" ".join(pt(p) for p in outline)}" '
                  f'fill="url(#{face})" stroke="url(#{face})" '
                  f'stroke-width="{num(2 * bevel * self.v.U)}" stroke-linejoin="miter" '
                  'stroke-miterlimit="12"/>')

    def panel(self, name, box, edge_px=4.0):
        """A pale legend panel with a dark hairline edge."""
        S = self.s
        x0, y0, x1, y1 = box
        e = edge_px
        self._put(self.L_BACK, S.y_panel, f'<rect id="{name}" x="{num(x0 - e / 2)}" y="{num(y0 - e / 2)}" '
                  f'width="{num(x1 - x0 + e)}" height="{num(y1 - y0 + e)}" fill="{S.colours["panel"]}" '
                  f'stroke="{S.colours["ink"]}" stroke-width="{num(e)}"/>')

    def frame(self, name, box, edge_px=4.0, colour="ink"):
        """A hairline rectangle: marks where a zoomed view sits."""
        x0, y0, x1, y1 = box
        e = edge_px
        self._put(self.L_NOTES, self.s.y_arrow, f'<rect id="{name}" x="{num(x0 + e / 2)}" y="{num(y0 + e / 2)}" '
                  f'width="{num(x1 - x0 - e)}" height="{num(y1 - y0 - e)}" fill="none" '
                  f'stroke="{self.s.colour(colour)}" stroke-width="{num(e)}"/>')

    # ---- flat shapes and placed instances: for scenes that are not membranes ----------------
    def gradient(self, name, stops, line=None, circle=None):
        """A colour ramp -> the fill to hand to shape(), or to write into a symbol.
        stops: [(offset 0..1, colour, opacity)]. Give `line` (x1, y1, x2, y2) for a ramp along
        a line, or `circle` (cx, cy, r) for one outward from a centre, in the coordinates of
        whatever it fills: page pixels for a shape, the symbol's own for a symbol."""
        if (line is None) == (circle is None):
            raise ValueError("a gradient runs along a line or out from a circle: give one")
        body = "".join(f'<stop offset="{num(t)}" stop-color="{self.s.colour(c)}"'
                       + ("" if a >= 1 else f' stop-opacity="{num(a)}"') + "/>"
                       for t, c, a in stops)
        if line:
            head = ('linearGradient', f'x1="{fine(line[0])}" y1="{fine(line[1])}" '
                    f'x2="{fine(line[2])}" y2="{fine(line[3])}"')
        else:
            head = ('radialGradient', f'cx="{fine(circle[0])}" cy="{fine(circle[1])}" '
                    f'r="{fine(circle[2])}"')
        self._def(name, f'<{head[0]} id="{name}" gradientUnits="userSpaceOnUse" {head[1]}>'
                        f'{body}</{head[0]}>')
        return f"url(#{name})"

    def shape(self, name, loops, fill, opacity=1.0, layer=None, depth=0.0, within=None):
        """A flat filled shape: one or more closed loops of page points. Where loops overlap,
        the even-odd rule decides, so a loop inside another cuts a hole in it. `fill` is a
        colour or what gradient() returned. `within` names an earlier shape that this one is
        meant to lie inside; the checks hold it to that."""
        loops = [list(loop) for loop in loops if len(loop) >= 3]
        if within is not None and within not in self.shapes:
            raise KeyError(f"shape {name!r} is to lie within {within!r}, which is not drawn yet")
        layer = self.L_BODIES if layer is None else layer
        paint = fill if fill.startswith("url(#") else self.s.colour(fill)
        d = "".join("M" + "L".join(pt(q) for q in loop) + "Z" for loop in loops)
        self.shapes[name] = dict(name=name, loops=loops, within=within)
        self._put(layer, depth, f'<path id="{name}" d="{d}" fill="{paint}" fill-rule="evenodd"'
                  + ("" if opacity >= 1 else f' fill-opacity="{num(opacity)}"') + "/>")

    def symbol(self, key, xml, reach=1.0):
        """Something to draw many times: its SVG, in its own coordinates about its own origin.
        `reach` is how far from that origin it extends; the checks use it to hold instances
        inside the shape they are placed on."""
        self.symbols[key] = dict(xml=xml, reach=float(reach))
        if self.instances:
            self._def(key, f'<g id="{key}">{xml}</g>')
        return key

    def place(self, name, key, where, layer=None, depth=0.0, within=None):
        """Instances of a symbol, as one group. where: [(matrix, opacity)], and a matrix is
        (a, b, c, d, e, f) as SVG writes it: the symbol's point (x, y) lands on the page at
        (a x + c y + e, b x + d y + f). Camera.affine() makes one for a flat thing lying
        somewhere in three dimensions. `within` names the shape the instances sit on.

        An instance that is not fully opaque is written inside a group that carries the
        opacity. Written on the instance itself it is valid SVG, and cairosvg ignores it."""
        if key not in self.symbols:
            raise KeyError(f"no symbol called {key!r}")
        if within is not None and within not in self.shapes:
            raise KeyError(f"{name!r} is placed within {within!r}, which is not drawn yet")
        layer = self.L_BODIES if layer is None else layer
        body = []
        for m, opacity in where:
            how = f'transform="matrix({" ".join(fine(c) for c in m)})"'
            faint = "" if opacity >= 1 else f' opacity="{num(opacity)}"'
            if not self.instances:
                body.append(f'<g {how}{faint}>{self.symbols[key]["xml"]}</g>')
            elif faint:
                body.append(f'<g{faint}><use xlink:href="#{key}" {how}/></g>')
            else:
                body.append(f'<use xlink:href="#{key}" {how}/>')
        self.placed[name] = dict(name=name, key=key, where=[(tuple(m), o) for m, o in where],
                                 within=within)
        self._put(layer, depth, f'<g id="{name}">{"".join(body)}</g>')

    # ---- writing ---------------------------------------------------------------------------
    def hidden_by(self, label):
        """Whatever is drawn over a body and would cover this label: a nearer body, an arrow."""
        rec = self.bodies[label["body"]]
        (x0, y0), (x1, y1), (x2, y2), (x3, y3) = label["corners"][:4]
        probe = [(x0 + (x1 - x0) * i / 6 + (x3 - x0) * j / 3, y0 + (y1 - y0) * i / 6 + (y3 - y0) * j / 3)
                 for i in range(7) for j in range(4)]
        over = [o["name"] for o in self.bodies.values()
                if (o["layer"], o["seq"]) > (rec["layer"], rec["seq"])
                and any(self.covers(o, p) for p in probe)]
        for arrow in self.arrows:
            reach = max(arrow["width"], arrow["spread"]) / 2
            if any(math.dist(p, q) < reach for p in probe for q in arrow["pts"]):
                over.append("Arrow_" + arrow["name"])
        return over

    def _place_bodies(self):
        """Bodies go down far to near. A label stays in its body's group, so the two move as
        one, unless something nearer would cover it: then it is lifted to the top layer."""
        S = self.s
        for rec in sorted(self.bodies.values(), key=lambda r: (r["layer"], r["seq"])):
            kept = ""
            for label in rec["labels"]:
                label["lifted"] = bool(self.hidden_by(label))
                if label["lifted"]:
                    self._put(self.L_NOTES, S.y_text, label["xml"])
                else:
                    kept += label["xml"]
            self._put(self.L_BODIES, S.y_protein - 0.25 * rec["layer"],
                      f'<g id="{rec["name"]}">{self._body_xml(rec)}{kept}</g>')

    def svg(self) -> str:
        """The drawing as SVG text. Call it when the scene is complete: it places the bodies,
        and nothing can be added afterwards."""
        if not self._closed:
            self._place_bodies()
            self._closed = True
        x0, y0, x1, y1 = self.v.box
        w, h = x1 - x0, y1 - y0
        out = ['<?xml version="1.0" encoding="UTF-8"?>',
               '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
               f'viewBox="{num(x0)} {num(y0)} {num(w)} {num(h)}" width="{w / self.v.dpi:.4f}in" '
               f'height="{h / self.v.dpi:.4f}in">',
               f'<title>{escape(self.name)}</title>',
               '<defs>', *self.defs.values(), '</defs>']
        for layer in self.s.layers:
            out.append(f'<g id="{layer}">')
            out += [xml for _, _, xml in sorted(self.items[layer], key=lambda it: it[:2])]
            out.append('</g>')
        out.append('</svg>')
        return "\n".join(out) + "\n"

    def write(self, target, overwrite=False) -> FsPath:
        """Write the SVG to a file. An existing file is an error unless `overwrite`."""
        target = FsPath(target)
        if target.exists() and not overwrite:
            raise FileExistsError(f"refusing to overwrite {target}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(self.svg(), encoding="utf-8")
        return target
