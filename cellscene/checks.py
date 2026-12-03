"""Checks on the WRITTEN SVG: what a drawing program or a renderer will be given.

    from cellscene.checks import check_scene
    for name, ok, detail in check_scene(make):      # make(instances=True) -> a populated Stage
        ...

Each check reads the file's own text back. The Stage's record of what it placed is used only
for what the file cannot say: which body a label belongs to, how long a path is.

What these checks cannot know is what you MEANT. Nothing in a scene says that a protein should
clear a membrane or that an arrow should end on its target, so a scene can pass every check and
still be laid out wrong. Render it and look (python -m cellscene look).
"""
from __future__ import annotations

import math
import re
from xml.etree import ElementTree as ET

from .geometry import cumulative, sub

SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"
FOREIGN = {"filter", "image", "mask", "clipPath", "foreignObject", "style", "pattern", "script"}


def nearest_gap(points, cell):
    """Smallest distance between two different points, by spatial hashing."""
    grid = {}
    for i, p in enumerate(points):
        grid.setdefault((int(p[0] // cell), int(p[1] // cell)), []).append(i)
    best = float("inf")
    for (gx, gy), members in grid.items():
        for i in members:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in grid.get((gx + dx, gy + dy), ()):
                        if j > i:
                            best = min(best, math.dist(points[i], points[j]))
    return best


def nearest_between(a, b, cell):
    """Smallest distance from a point of `a` to a point of `b`, looking no further than `cell`
    (returns infinity when nothing is that close)."""
    grid = {}
    for q in b:
        grid.setdefault((int(q[0] // cell), int(q[1] // cell)), []).append(q)
    best = float("inf")
    for p in a:
        gx, gy = int(p[0] // cell), int(p[1] // cell)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in grid.get((gx + dx, gy + dy), ()):
                    best = min(best, math.dist(p, q))
    return best if best <= cell else float("inf")


def translate_of(el):
    m = re.match(r"translate\(([-\d.]+) ([-\d.]+)\)", el.get("transform", ""))
    return (float(m.group(1)), float(m.group(2))) if m else None


def turning(pts) -> float:
    """Total turn of a polyline in radians, clockwise as seen (the page's y runs down)."""
    total = 0.0
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        u, v = sub(b, a), sub(c, b)
        total += math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])
    return total


def expected_lipids(st, mem) -> float:
    """How many lipids a membrane should hold, worked out a second way: a curve moved sideways
    by d grows by d times the angle it turns through, so each row's length follows from the
    path's length and total turn without placing a single lipid."""
    S, U = st.s, st.v.U
    path = mem["path"]
    pts = path.sample(24)
    length, turn = cumulative(pts)[-1], turning(pts)
    if path.closed:      # the turn at the seam closes the loop
        turn = math.copysign(2 * math.pi, turn)
    step, want = S.spacing * U, 0.0
    for (label, k) in mem["rows"]:
        sign = 1.0 if label == "row" else -1.0
        own = length + mem["side"] * (S.leaflet * sign + st.rise * k) * U * turn
        if path.closed:
            want += int(own / step)
        else:
            want += int((own - (0.5 * step if k % 2 else 0.0)) / step) + 1
    return want


def check_scene(make, tag: str = "") -> list:
    """Every check on one scene -> [(name, passed, detail)]. `make(instances=True)` returns a
    freshly populated Stage each time it is called."""
    out = []

    def check(name, ok, detail=""):
        out.append((tag + name, bool(ok), detail))

    st = make()
    text = st.svg()
    S, v, U = st.s, st.v, st.v.U
    root = ET.fromstring(text)
    by_id, clash = {}, []
    for el in root.iter():
        if el.get("id"):
            if el.get("id") in by_id:
                clash.append(el.get("id"))
            by_id[el.get("id")] = el

    # 1. the file itself
    check("the same input writes the same bytes twice", make().svg() == text)
    check("every id is used once", not clash, ", ".join(clash[:5]))
    broken = [el.get(XLINK) for el in root.iter() if el.get(XLINK) and el.get(XLINK)[1:] not in by_id]
    broken += [m for el in root.iter() for a in ("fill", "stroke")
               for m in re.findall(r"url\(#([^)]+)\)", el.get(a, "")) if m not in by_id]
    check("every instance and gradient reference resolves", not broken, ", ".join(broken[:5]))
    foreign = sorted({el.tag.replace(SVG, "") for el in root.iter()} & FOREIGN)
    check("nothing but shapes, gradients, instances and live text (no filter, image, mask)",
          not foreign, ", ".join(foreign))
    layers = [g.get("id") for g in root.findall(SVG + "g")]
    check("top-level groups are the five named layers, back to front",
          layers == list(S.layers), str(layers))

    # 2. membranes, read back from the instances in the file
    crowd, touch, short, bent = [], [], [], []
    tightest, apart, n_lipids = float("inf"), float("inf"), 0
    facing = {}
    for mem in st.membranes:
        group = by_id[mem["name"]]
        rows_of = facing.setdefault(mem["name"], {})
        for row in group.findall(SVG + "g"):
            pts = []
            for lipid in row.findall(SVG + "g"):
                uses = lipid.findall(SVG + "use")
                refs = [u.get(XLINK) for u in uses]
                if (len(uses) != 2 or not refs[0].startswith("#Lipid_tails_r")
                        or not refs[1].startswith("#Lipid_head_r")
                        or not re.fullmatch(r"rotate\([-\d.]+\)", uses[0].get("transform", ""))
                        or uses[1].get("transform") or translate_of(lipid) is None):
                    bent.append(row.get("id"))
                    break
                pts.append(translate_of(lipid))
            n_lipids += len(pts)
            k = int(row.get("id")[-1])
            gap = nearest_gap(pts, 2 * U) if len(pts) > 1 else float("inf")
            tightest = min(tightest, gap / U)
            if gap < 2 * S.head_r * S.row_shrink ** k * U * 0.9:
                crowd.append(f"{row.get('id')}: heads {gap / U:.2f} apart")
            if re.search(r"_row\d$", row.get("id")):      # the rows that step toward a gap
                rows_of[k] = pts
        want = expected_lipids(st, mem)
        got = sum(len(row.findall(SVG + "g")) for row in group.findall(SVG + "g"))
        if abs(got - want) > max(2 * len(mem["rows"]), 0.02 * want):
            short.append(f"{mem['name']}: {got} in the file, {want:.0f} expected")
    for pair in st.pairs:
        # every row of one membrane against every row of the other: the further rows step into
        # the gap, so it is they that meet first when two membranes stand too close
        a, b = (facing[m["name"]] for m in pair["lipids"])
        for ka, pa in a.items():
            for kb, pb in b.items():
                room = S.head_r * (S.row_shrink ** ka + S.row_shrink ** kb) + 0.05
                closest = nearest_between(pa, pb, 4 * U) / U
                apart = min(apart, closest - room)
                if closest < room:
                    touch.append(f"{pair['tag'] or 'pair'}: row {ka} and row {kb} have heads "
                                 f"{closest:.2f} units apart, and need {room:.2f}")
    if st.membranes:
        check("every membrane is written as lipid instances, both leaflets, every row, as many "
              "as its length and bends call for", not short and n_lipids > 0,
              "; ".join(short) or f"{n_lipids} lipids")
        check("a lipid is one reused head that keeps its light and one reused tail pair that "
              "only turns: no scaling, no skew", not bent, ", ".join(bent[:4]))
        check("no two heads of a row overlap, bends included", not crowd, "; ".join(crowd[:4]) or
              f"closest two heads of one row {tightest:.2f} units apart, head diameter "
              f"{2 * S.head_r:.2f}")
    if st.pairs:
        check("facing membranes never touch, in any row", not touch, "; ".join(touch[:3]) or
              (f"the closest two heads across a gap have {apart:.2f} units to spare"
               if apart < float("inf") else "no two heads across a gap within 4 units"))

    # 3. bodies and labels
    if st.labels:
        outside = [lab["name"] for lab in st.labels
                   if not all(st.covers(st.bodies[lab["body"]], p) for p in lab["corners"])]
        check("every label lies inside its own body", not outside, ", ".join(outside))
        orphan, buried = [], []
        arrows = {"Arrow_" + a["name"]: a for a in st.arrows}
        for lab in st.labels:
            el = by_id[lab["name"]]
            home = by_id[lab["body"]]
            in_home = any(e is el for e in home.iter())
            if in_home == lab["lifted"]:
                orphan.append(lab["name"])
            # anything written after the label that covers it would hide it: read the order
            # of the file, not the kit's own record of what it lifted
            after, seen = [], False
            for e in root.iter():
                seen = seen or e is el
                if seen and e is not home and (e.get("id") in st.bodies
                                               or e.get("id", "").startswith("Arrow_")):
                    after.append(e.get("id"))
            (x0, y0), (x1, y1), _, (x3, y3) = lab["corners"][:4]
            probe = [(x0 + (x1 - x0) * i / 8 + (x3 - x0) * j / 4,
                      y0 + (y1 - y0) * i / 8 + (y3 - y0) * j / 4)
                     for i in range(9) for j in range(5)]
            for name in after:
                if name in st.bodies:
                    hit = any(st.covers(st.bodies[name], q) for q in probe)
                else:
                    a = arrows.get(name)
                    hit = a is not None and any(math.dist(q, r) < a["width"] / 2
                                                for q in probe for r in a["pts"])
                if hit:
                    buried.append(f"{lab['name']} under {name}")
        lifted = sum(lab["lifted"] for lab in st.labels)
        check("a label is grouped with its body unless something nearer would cover it",
              not orphan, ", ".join(orphan) or
              f"{len(st.labels) - lifted} of {len(st.labels)} labels grouped, {lifted} lifted")
        check("no label is covered by a body or an arrow written after it", not buried,
              ", ".join(buried[:4]))

    # 4. text, measured on the font, inside the frame; and it is still text
    x0, y0, x1, y1 = v.box
    if st.texts or st.labels:
        spilled = [t["name"] for t in st.texts + st.labels
                   if not all(x0 <= x <= x1 and y0 <= y <= y1 for x, y in t["corners"])]
        check("all text is inside the frame (measured on the font file)", not spilled,
              ", ".join(spilled))
        said = sorted("".join(el.itertext()) for el in root.iter(SVG + "text")
                      if not el.get("id", "").endswith(("_shadow", "_halo")))
        meant = sorted(t["text"].replace("\n", "") for t in st.texts + st.labels)
        check("every label and caption is a live <text> with its words intact", said == meant,
              f"{len(said)} text elements, {len(meant)} strings")

    # 5. arrows: a stroke, dashed only when dotted, a head that ends on the curve's end
    wrong = []
    for arrow in st.arrows:
        group = by_id["Arrow_" + arrow["name"]]
        shaft = group.find(SVG + "path")
        polys = group.findall(SVG + "polygon")
        if bool(shaft.get("stroke-dasharray")) != arrow["dotted"]:
            wrong.append(arrow["name"] + ": dashes")
        if len(polys) != (2 if arrow["both"] else 1):
            wrong.append(arrow["name"] + ": heads")
        tip = tuple(float(c) for c in polys[0].get("points").split()[:2])
        if math.dist(tip, arrow["pts"][-1]) > 0.02:
            wrong.append(arrow["name"] + ": tip off the end")
    if st.arrows:
        check("arrows are strokes with a head on the curve's end; dotted ones are dashed, "
              "double ones have two heads", not wrong, "; ".join(wrong[:4]))

    # 6. the fallback without instances draws the same lipids as plain shapes
    if st.membranes:
        plain = ET.fromstring(make(instances=False).svg())
        membranes = next(g for g in plain.findall(SVG + "g") if g.get("id") == S.layers[2])
        check("with instances off, every lipid is written out as its own head and tails",
              not list(plain.iter(SVG + "use"))
              and len(list(membranes.iter(SVG + "circle"))) == n_lipids
              and len(list(membranes.iter(SVG + "path"))) == n_lipids,
              f"{len(list(membranes.iter(SVG + 'circle')))} heads, no <use>")
    return out


def run(make, tag: str = "", say=print) -> bool:
    """Run the checks and print them. -> True when all passed."""
    results = check_scene(make, tag)
    for name, ok, detail in results:
        say(f"  {'ok  ' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""))
    return all(ok for _, ok, _ in results)
