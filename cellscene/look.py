"""Render a drawing so that it can be LOOKED at.

A scene can pass every check and still be wrong: a protein sitting on a membrane, an arrow
missing its target. Those are found by looking, and a full-page overview is too small to look
at closely, so this writes close-ups as well:

    overview   the whole drawing as one PNG
    tiles      RxC overlapping close-ups
    crop       one region, x,y,w,h in the drawing's own page pixels: a true vector zoom
    grid       a labelled coordinate grid in page pixels, so "the label at (640, 880)" means
               the same thing in the picture and in the scene file

Two renderers are known. librsvg (the `rsvg-convert` program) sets type where the SVG standard
puts it. cairosvg (a Python package) centres a word's ink rather than its advance and does not
kern, so labels land up to a page pixel or so off; shapes are the same in both. `auto` takes
rsvg-convert when it is on PATH, cairosvg otherwise.

The source file is never modified. Standard library only, apart from the renderer.
"""
from __future__ import annotations

import math
import re
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

ROOT_RE = re.compile(r"<svg\b[^>]*>", re.S)
GRID_INK = "#c800c8"
OVERLAP = 0.06      # tiles overlap, so nothing is seen only at a seam


class NotRendered(RuntimeError):
    """The drawing has not been seen: no renderer, or the renderer failed."""


def find_renderer(wanted: str = "auto") -> str:
    have_rsvg = shutil.which("rsvg-convert") is not None
    try:
        import cairosvg  # noqa: F401
        have_cairo = True
    except Exception:          # ImportError, or OSError when the cairo library is missing
        have_cairo = False
    if wanted == "librsvg" and have_rsvg or wanted == "auto" and have_rsvg:
        return "librsvg"
    if wanted == "cairosvg" and have_cairo or wanted == "auto" and have_cairo:
        return "cairosvg"
    raise NotRendered(
        "no renderer" + ("" if wanted == "auto" else f" called {wanted}") + ". Install librsvg "
        "(the rsvg-convert program: `apt install librsvg2-bin`, `brew install librsvg`, "
        "`conda install librsvg`) or `pip install cairosvg`.")


def render_png(svg: str, width: int, height: int, renderer: str) -> bytes:
    """The SVG text as PNG bytes, exactly width x height pixels."""
    if renderer == "librsvg":
        r = subprocess.run(["rsvg-convert", "-w", str(width), "-h", str(height)],
                           input=svg.encode("utf-8"), capture_output=True)
        if r.returncode != 0 or not r.stdout:
            raise NotRendered("rsvg-convert failed: "
                              + (r.stderr.decode("utf-8", "replace").strip() or "no error text"))
        return r.stdout
    import cairosvg
    return cairosvg.svg2png(bytestring=svg.encode("utf-8"), output_width=width,
                            output_height=height)


def png_size(png: bytes):
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise NotRendered("the renderer wrote something that is not a PNG")
    return struct.unpack(">II", png[16:24])


def png_is_blank(png: bytes) -> bool:
    """True when every pixel of an 8-bit PNG is the same. Stops at the first that differs."""
    width, height, depth, kind, _, _, interlace = struct.unpack(">IIBBBBB", png[16:29])
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(kind)
    if depth != 8 or channels is None or interlace:
        return False                                     # cannot tell: do not call it blank
    data, at = b"", 8
    while at < len(png):
        length, tag = struct.unpack(">I4s", png[at:at + 8])
        if tag == b"IDAT":
            data += png[at + 8:at + 8 + length]
        at += 12 + length
    raw, stride = zlib.decompress(data), width * channels
    first, before = None, bytes(stride)
    for y in range(height):
        f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        if f:
            for i in range(stride):
                a = line[i - channels] if i >= channels else 0
                b = before[i]
                c = before[i - channels] if i >= channels else 0
                if f == 1:
                    pred = a
                elif f == 2:
                    pred = b
                elif f == 3:
                    pred = (a + b) // 2
                else:
                    p = a + b - c
                    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                    pred = a if pa <= pb and pa <= pc else b if pb <= pc else c
                line[i] = (line[i] + pred) & 255
        first = bytes(line[:channels]) if first is None else first
        if bytes(line) != first * width:
            return False
        before = line
    return True


# ---------------------------------------------------------------- the SVG, seen through a box
def _attr(tag, name):
    m = re.search(r'(?<![\w:-])%s\s*=\s*(["\'])(.*?)\1' % re.escape(name), tag, re.S)
    return m.group(2) if m else None


def _set_attr(tag, name, value):
    pat = re.compile(r'(?<![\w:-])%s\s*=\s*(["\']).*?\1' % re.escape(name), re.S)
    new = f'{name}="{value}"'
    if pat.search(tag):
        return pat.sub(lambda _m: new, tag, count=1)
    end = -2 if tag.endswith("/>") else -1
    return f"{tag[:end].rstrip()} {new}{tag[end:]}"


def _fmt(v):
    return f"{v:.6g}"


def view_box(svg: str):
    root = ROOT_RE.search(svg)
    if not root:
        raise NotRendered("no <svg> root element")
    vb = _attr(root.group(0), "viewBox")
    if not vb:
        raise NotRendered("the root <svg> has no viewBox, so there is nothing to crop or grid in")
    x, y, w, h = (float(v) for v in re.split(r"[\s,]+", vb.strip()))
    if w <= 0 or h <= 0:
        raise NotRendered(f"degenerate canvas {w} x {h}")
    return x, y, w, h


def _nice_step(span):
    raw = span / 10.0
    mag = 10 ** math.floor(math.log10(raw))
    return next(m * mag for m in (1, 2, 5, 10) if raw <= m * mag)


def grid_group(box, step=None):
    x, y, w, h = box
    step = step or _nice_step(max(w, h))
    lw, fs = max(w, h) / 900.0, max(w, h) / 62.0
    lines, labels = [], []
    k = math.ceil(x / step)
    while k * step <= x + w:
        gx = k * step
        lines.append(f'<line x1="{_fmt(gx)}" y1="{_fmt(y)}" x2="{_fmt(gx)}" y2="{_fmt(y + h)}"/>')
        labels.append((gx + fs * 0.15, y + fs * 1.05, _fmt(gx)))
        k += 1
    k = math.ceil(y / step)
    while k * step <= y + h:
        gy = k * step
        lines.append(f'<line x1="{_fmt(x)}" y1="{_fmt(gy)}" x2="{_fmt(x + w)}" y2="{_fmt(gy)}"/>')
        if gy - y > fs * 2.4:          # keep the corner for the x labels
            labels.append((x + fs * 0.15, gy - fs * 0.2, _fmt(gy)))
        k += 1
    out = [f'<g id="look-grid" font-family="DejaVu Sans, Helvetica, Arial, sans-serif" '
           f'font-size="{_fmt(fs)}" font-weight="bold">',
           f'<g stroke="{GRID_INK}" stroke-width="{_fmt(lw)}" stroke-opacity="0.5">'
           + "".join(lines) + "</g>"]
    for tx, ty, s in labels:
        for extra in (f'fill="none" stroke="#ffffff" stroke-width="{_fmt(fs / 4)}" '
                      'stroke-linejoin="round"', f'fill="{GRID_INK}"'):
            out.append(f'<text x="{_fmt(tx)}" y="{_fmt(ty)}" {extra}>{s}</text>')
    return "".join(out) + "</g>", step


def through(svg: str, box, bg="#ffffff", grid=False, step=None):
    """The same drawing seen through `box` (x, y, w, h), on paper, optionally with a grid."""
    root = ROOT_RE.search(svg)
    x, y, w, h = box
    tag = _set_attr(root.group(0), "viewBox", " ".join(_fmt(v) for v in box))
    tag = _set_attr(_set_attr(tag, "width", _fmt(w)), "height", _fmt(h))
    under = "" if bg == "none" else (f'<rect id="look-paper" x="{_fmt(x)}" y="{_fmt(y)}" '
                                     f'width="{_fmt(w)}" height="{_fmt(h)}" fill="{bg}"/>')
    over, used = grid_group(box, step) if grid else ("", None)
    body = svg[root.end():]
    close = body.rfind("</svg>")
    if close < 0:
        raise NotRendered("no closing </svg>")
    return svg[:root.start()] + tag + under + body[:close] + over + body[close:], used


def tile_boxes(box, rows, cols):
    x, y, w, h = box
    tw, th = w / cols, h / rows
    out = []
    for r in range(rows):
        for c in range(cols):
            x0, y0 = max(x, x + c * tw - tw * OVERLAP), max(y, y + r * th - th * OVERLAP)
            x1 = min(x + w, x + (c + 1) * tw + tw * OVERLAP)
            y1 = min(y + h, y + (r + 1) * th + th * OVERLAP)
            out.append((f"r{r + 1}c{c + 1}", (x0, y0, x1 - x0, y1 - y0)))
    return out


def look(svg: str, stem: str, out_dir, width=1400, max_side=2000, crop=None, tiles=None,
         grid=None, bg="#ffffff", renderer="auto", say=print) -> int:
    """Write the PNGs and say what each covers. -> 0 rendered, 1 the overview is blank.
    Raises NotRendered when nothing could be drawn. `grid` is None (no grid), 0 (a grid with
    an automatic step) or a step in page pixels; `tiles` is (rows, cols); `crop` (x, y, w, h)."""
    renderer = find_renderer(renderer)
    full = view_box(svg)
    region, tag = (crop, "crop_" + "_".join(_fmt(v) for v in crop)) if crop else (full, "full")
    views = [(tag, region)] + (tile_boxes(region, *tiles) if tiles else [])
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    say(f"{stem}: page x {_fmt(full[0])}..{_fmt(full[0] + full[2])}  "
        f"y {_fmt(full[1])}..{_fmt(full[1] + full[3])}  (page px), rendered by {renderer}")
    code = 0
    for name, box in views:
        w = width
        if w * box[3] / box[2] > max_side:
            w = max(1, int(max_side * box[2] / box[3]))
        h = max(1, round(w * box[3] / box[2]))
        text, step = through(svg, box, bg, grid is not None, grid or None)
        png = render_png(text, w, h, renderer)
        pw, ph = png_size(png)
        target = out_dir / f"{stem}.{name}{'.grid' if grid is not None else ''}.png"
        target.write_bytes(png)
        note = ""
        if png_is_blank(png):
            note = "  BLANK (every pixel identical)"
            code = 1 if name == "full" else code       # a uniform close-up can be legitimate
        if w < width:
            note += f"  [shrunk to fit {max_side} px; use tiles for detail]"
        say(f"{target}  x {_fmt(box[0])}..{_fmt(box[0] + box[2])}  y {_fmt(box[1])}.."
            f"{_fmt(box[1] + box[3])}  {pw}x{ph} px  {pw / box[2]:.3g} px per page px"
            + (f"  grid every {_fmt(step)}" if step else "") + note)
    return code
