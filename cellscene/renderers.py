"""Does a second renderer draw the same picture?

Renders a scene with cairosvg and with librsvg (rsvg-convert) and asks three things:

  shapes     with the type taken out, do the two renderers draw the same pixels?
  instances  does each renderer draw the build without instances the same as the one with?
  type       where does each renderer set each piece of type, against the Stage's own record?

What to expect, from the scenes this was written on (cairosvg 2.8.2, librsvg 2.62.4): shapes
and instances agree. Type does not: cairosvg centres a word's ink on its anchor where SVG
centres its advance width, and it does not kern, so its labels sit up to about a page pixel
off; librsvg sets type where the Stage records it, narrower by exactly the font's kerning.
Only librsvg's type is held to a limit here.

What this cannot show: both renderers rasterise with cairo, so it compares two READINGS of the
SVG (transforms, gradients, <use>, strokes, text layout), not two rasterisers.

The limits on shapes were set on an earlier set of scenes, at about twice the worst pixel those
measured (17 of 255) and well above their worst tile (3.9 %); the examples in this repository
measure less. The limit on type is half a page pixel.

Needs cairosvg, Pillow and the rsvg-convert program.
"""
from __future__ import annotations

import copy
import io
import math
import re
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree as ET

NS = "http://www.w3.org/2000/svg"
SCALE = 2            # render pixels per page pixel: whole, so neither renderer rounds the scale
TYPE_SCALE = 8       # the same, for one piece of type on its own
TILE = 16            # render pixels: an area is judged tile by tile, so one small object counts
LEVEL = 8            # of 255: a pixel "differs" when a channel is further apart than this
PIXEL_LIMIT = 32     # of 255: no pixel of the shapes may be further apart
TILE_LIMIT = 10.0    # %: no tile may have more of its pixels differing
TYPE_TOL = 0.5       # page px: centre and width of each piece of type, librsvg against the Stage
KINDS = ("shapes", "instances", "type")


class NotCompared(RuntimeError):
    """The comparison could not be made: a renderer is missing."""


class Renderers:
    names = ("cairosvg", "librsvg")

    def __init__(self, rsvg=None):
        try:
            import cairosvg
            from PIL import Image, ImageChops
        except Exception as e:
            raise NotCompared(f"needs cairosvg and Pillow ({e}). pip install cairosvg pillow")
        self.rsvg = rsvg or shutil.which("rsvg-convert")
        if not self.rsvg or not Path(self.rsvg).exists():
            raise NotCompared("needs the rsvg-convert program (librsvg) on PATH")
        self._cairosvg, self.Image, self.ImageChops = cairosvg, Image, ImageChops
        ET.register_namespace("", NS)
        ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

    def versions(self) -> str:
        rsvg = subprocess.run([self.rsvg, "--version"], capture_output=True, text=True).stdout
        return f"cairosvg {self._cairosvg.__version__} against {rsvg.splitlines()[0]}"

    def cairosvg(self, svg: str, w=None, h=None, dpi=96) -> bytes:
        return self._cairosvg.svg2png(bytestring=svg.encode("utf-8"), output_width=w,
                                      output_height=h, dpi=dpi)

    def librsvg(self, svg: str, w=None, h=None, dpi=96) -> bytes:
        size = ["-w", str(w), "-h", str(h)] if w else ["-d", str(dpi), "-p", str(dpi)]
        return subprocess.run([self.rsvg, *size], input=svg.encode("utf-8"), check=True,
                              capture_output=True).stdout

    def flat(self, png: bytes):
        im = self.Image.open(io.BytesIO(png)).convert("RGBA")
        paper = self.Image.new("RGBA", im.size, (255, 255, 255, 255))
        return self.Image.alpha_composite(paper, im).convert("RGB")

    def apart(self, a, b) -> dict:
        """How far apart two renders are. `share` is the percentage of pixels with a channel
        more than LEVEL apart; `tile` the same within the worst TILE-px square (one lipid a
        pixel out of place fills a tile and does not move `share`); `worst` the largest
        difference of any pixel."""
        if a.size != b.size:
            return dict(sizes=(a.size, b.size), share=100.0, tile=100.0, worst=255, picture=None)
        channels = self.ImageChops.difference(a, b).split()
        most = self.ImageChops.lighter(self.ImageChops.lighter(channels[0], channels[1]), channels[2])
        hist = most.histogram()
        over = most.point(lambda v: 255 if v > LEVEL else 0)
        tiles = over.resize((max(1, a.width // TILE), max(1, a.height // TILE)), self.Image.BOX)
        return dict(share=100 * sum(hist[LEVEL + 1:]) / sum(hist),
                    tile=100 * tiles.getextrema()[1] / 255,
                    worst=max(i for i, c in enumerate(hist) if c), picture=most)


def without_type(svg: str) -> str:
    root = ET.fromstring(svg)
    for parent in list(root.iter()):
        for el in [e for e in parent if e.tag == f"{{{NS}}}text"]:
            parent.remove(el)
    return ET.tostring(root, encoding="unicode")


def type_boxes(st, svg: str, r: Renderers) -> list:
    """-> a row for each piece of type: its name, its words, the ink box the Stage records, how
    much the font's kerning narrows it, and for each renderer the ink box it drew. Page px, in
    the type's own unturned frame: each piece is rendered alone where the file puts it, with its
    turn taken off."""
    root = ET.fromstring(svg)
    by_id = {e.get("id"): e for e in root.iter() if e.get("id")}
    font = st.font
    rows = []
    for info in st.texts + st.labels:
        el = by_id.get(info["name"] + "_type")
        el = by_id[info["name"]] if el is None else el
        ax, ay = info["at"]
        c, s = math.cos(math.radians(info["angle"])), math.sin(math.radians(info["angle"]))
        own = [((x - ax) * c - (y - ay) * s, (x - ax) * s + (y - ay) * c) for x, y in info["corners"]]
        lines = info["text"].split("\n")
        centred = el.get("text-anchor") == "middle"
        kit, kerned = [], []
        for i, line in enumerate(lines):
            xs, ys = [p[0] for p in own[4 * i:4 * i + 4]], [p[1] for p in own[4 * i:4 * i + 4]]
            k = font.kerning(line) * info["px"]
            kit.append((min(xs), min(ys), max(xs), max(ys)))
            kerned.append((min(xs) - k / 2, max(xs) + k / 2) if centred else (min(xs), max(xs) + k))
        want = (min(b[0] for b in kit), min(b[1] for b in kit),
                max(b[2] for b in kit), max(b[3] for b in kit))
        # the same box as a renderer that kerns sets it: a centred line closes in from both
        # ends, any other from its far end only, which moves its centre
        tight = (min(b[0] for b in kerned), want[1], max(b[1] for b in kerned), want[3])
        narrower = (want[2] - want[0]) - (tight[2] - tight[0])
        half_w = math.ceil(max(abs(want[0]), abs(want[2])) + 16)
        half_h = math.ceil(max(abs(want[1]), abs(want[3])) + 16)
        alone = copy.deepcopy(el)
        alone.set("transform", re.sub(r"\s*rotate\([^)]*\)", "", el.get("transform", "")))
        alone.set("fill", "#000000")
        left, top = math.floor(ax) - half_w, math.floor(ay) - half_h
        doc = (f'<svg xmlns="{NS}" viewBox="{left} {top} {2 * half_w} {2 * half_h}">'
               + ET.tostring(alone, encoding="unicode") + "</svg>")
        drew = {}
        for name in r.names:
            png = getattr(r, name)(doc, 2 * half_w * TYPE_SCALE, 2 * half_h * TYPE_SCALE)
            ink = r.Image.open(io.BytesIO(png)).convert("RGBA").getchannel("A")
            box = ink.point(lambda v: 255 if v > 24 else 0).getbbox()
            drew[name] = box and (left + box[0] / TYPE_SCALE - ax, top + box[1] / TYPE_SCALE - ay,
                                  left + box[2] / TYPE_SCALE - ax, top + box[3] / TYPE_SCALE - ay)
        rows.append(dict(name=info["name"], words=" / ".join(lines), kit=want, tight=tight,
                         narrower=narrower, drew=drew))
    return rows


def page_sizes(st, svg: str, r: Renderers) -> dict:
    """The pixel size each renderer gives the page when asked for its dpi and nothing else."""
    head = svg[:svg.index(">", svg.index("<svg")) + 1]
    return {name: r.Image.open(io.BytesIO(getattr(r, name)(head + "</svg>", dpi=st.v.dpi))).size
            for name in r.names}


def compare(name: str, make, r: Renderers, only=KINDS, damage=None, save=None) -> dict:
    """Every measurement on one scene. `make(instances=True)` returns a populated Stage.
    `damage`, for the tests, is {kind: function on the SVG text} that spoils what librsvg
    (shapes), the build without instances (instances) or the type measurement (type) is given."""
    damage = damage or {}
    st = make()
    written = st.svg()
    x0, y0, x1, y1 = st.v.box
    w, h = round((x1 - x0) * SCALE), round((y1 - y0) * SCALE)
    if (w, h) != ((x1 - x0) * SCALE, (y1 - y0) * SCALE):
        raise NotCompared(f"{name}: the frame is not a whole number of page pixels")
    m = dict(scene=name, size=(w, h), dpi=st.v.dpi,
             page=((x1 - x0, y1 - y0), page_sizes(st, written, r)))

    def keep(tag, picture):
        if save is not None and picture is not None:
            picture.save(Path(save) / f"{name}.{tag}.png")

    if set(only) == set(KINDS):          # the file as it stands, type and all: for the record
        whole = {n: r.flat(getattr(r, n)(written, w, h)) for n in r.names}
        m["whole"] = r.apart(whole["cairosvg"], whole["librsvg"])
        for n in r.names:
            keep(n, whole[n])
        keep("apart", m["whole"]["picture"].point(lambda v: min(255, 4 * v)))
    if "shapes" in only or "instances" in only:
        bare = without_type(written)
        shapes = {n: r.flat(getattr(r, n)(bare, w, h)) for n in r.names}
    if "shapes" in only:
        spoiled = (r.flat(r.librsvg(without_type(damage["shapes"](written)), w, h))
                   if "shapes" in damage else shapes["librsvg"])
        m["shapes"] = r.apart(shapes["cairosvg"], spoiled)
        keep("apart_shapes", m["shapes"]["picture"].point(lambda v: min(255, 4 * v)))
    if "instances" in only:
        plain = without_type(damage.get("instances", str)(make(instances=False).svg()))
        m["instances"] = {n: r.apart(shapes[n], r.flat(getattr(r, n)(plain, w, h)))
                          for n in r.names}
    if "type" in only:
        m["type"] = type_boxes(st, damage.get("type", str)(written), r)
    return m


def report(m: dict, say=print) -> dict:
    """Print one scene's measurements; -> {kind: agrees?} for the kinds that were measured."""
    verdict = {}
    (pw, ph), sizes = m["page"]
    say(f"[{m['scene']}]  compared at {m['size'][0]} x {m['size'][1]} px, {SCALE} per page pixel")
    say(f"  page at {m['dpi']:g} per inch    {pw:g} x {ph:g} page px; "
        + "; ".join(f"{n} makes it {s[0]} x {s[1]}" for n, s in sizes.items()))
    if "whole" in m:
        say(f"  as written          {m['whole']['share']:.3f} % of pixels more than {LEVEL} levels "
            f"apart, worst pixel {m['whole']['worst']}   (no limit: the type differs, see below)")
    if "shapes" in m:
        a = m["shapes"]
        verdict["shapes"] = a["worst"] <= PIXEL_LIMIT and a["tile"] <= TILE_LIMIT
        say(f"  shapes (no type)    {a['share']:.4f} % of pixels more than {LEVEL} levels apart; "
            f"worst pixel {a['worst']} (limit {PIXEL_LIMIT}); worst {TILE}-px tile {a['tile']:.1f} % "
            f"(limit {TILE_LIMIT:g})" + ("" if verdict["shapes"] else "   DIFFERENT"))
    if "instances" in m:
        verdict["instances"] = True
        for name, a in m["instances"].items():
            ok = a["worst"] == 0
            verdict["instances"] = verdict["instances"] and ok
            say(f"  instances, {name:9s} with instances against written out: worst pixel {a['worst']}"
                + (" (the same picture)" if ok else f", {a['share']:.4f} % apart   DIFFERENT"))
    if "type" in m:
        rows = m["type"]
        lost = [row["name"] for row in rows if None in row["drew"].values()]
        verdict["type"] = not lost
        if lost:
            say(f"  type                {len(lost)} pieces drew nothing: {', '.join(lost[:4])}   "
                "DIFFERENT")
        elif rows:
            def centre_off(row, name, kerned):
                (a, b, c, d), (e, f, g, h) = row["drew"][name], row["tight" if kerned else "kit"]
                return math.hypot((a + c - e - g) / 2, (b + d - f - h) / 2)

            def width_off(row, name, kerned):
                return (row["drew"][name][2] - row["drew"][name][0]) - (
                    row["kit"][2] - row["kit"][0] - (row["narrower"] if kerned else 0.0))

            for name, kerned in (("cairosvg", False), ("librsvg", True)):
                far = max(rows, key=lambda row: centre_off(row, name, kerned))
                wide = max(rows, key=lambda row: abs(width_off(row, name, kerned)))
                line = (f"  type, {name:9s}     {len(rows)} pieces. Centre: up to "
                        f"{centre_off(far, name, kerned):.2f} px from the Stage's record"
                        + (", kerned" if kerned else "") + f" ('{far['words']}'). "
                        f"Width: within {abs(width_off(wide, name, kerned)):.2f} px of its "
                        f"measure" + (" less the font's kerning" if kerned else ", unkerned")
                        + f" ('{wide['words']}')")
                if name == "librsvg":
                    ok = (centre_off(far, name, kerned) <= TYPE_TOL
                          and abs(width_off(wide, name, kerned)) <= TYPE_TOL)
                    verdict["type"] = ok
                    line += f"   (limit {TYPE_TOL} px)" + ("" if ok else "   DIFFERENT")
                say(line)
            most = max(rows, key=lambda row: row["narrower"])
            if most["narrower"] > 0.005:
                say(f"  kerning             narrows {sum(row['narrower'] > 0.005 for row in rows)} "
                    f"of {len(rows)} pieces, most '{most['words']}': {most['narrower']:.2f} px, "
                    f"{100 * most['narrower'] / (most['kit'][2] - most['kit'][0]):.1f} % of its width")
            else:
                say(f"  kerning             narrows none of the {len(rows)} pieces")
    return verdict


def main(names, makers, save=None) -> int:
    """Compare each scene and print the result. -> 0 the renderers agree, 1 they do not."""
    r = Renderers()
    if save is not None:
        if Path(save).exists():
            raise NotCompared(f"{save} exists; give a new directory")
        Path(save).mkdir(parents=True)
    print("cellscene renderers: " + r.versions())
    verdicts = [report(compare(Path(n).stem, make, r, save=save)) for n, make in zip(names, makers)]
    bad = sorted({k for v in verdicts for k, ok in v.items() if not ok})
    print("cellscene renderers: " + ("the two renderers agree on the shapes, on instances and on "
                                     "where type sits" if not bad else "DIFFERENT in " + ", ".join(bad)))
    return 1 if bad else 0
