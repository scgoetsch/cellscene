"""Type, measured on the font file.

A label is fitted inside its body, and text is checked against the frame, by reading advances
and glyph boxes from the font itself: an estimated width cannot police a layout. Standard
library only; TrueType (.ttf) fonts.

The package carries Liberation Sans Bold (SIL Open Font License, see fonts/LICENSE-OFL.txt), so
a scene measures the same on every machine and writes the same bytes. Liberation Sans has the
letter widths of Arial, which is why the SVG names Arial as its fallback.
"""
from __future__ import annotations

import struct
from pathlib import Path as FsPath

BUNDLED_FONT = FsPath(__file__).resolve().parent / "fonts" / "LiberationSans-Bold.ttf"
BUNDLED_FAMILY = "'Liberation Sans', Arial, Helvetica, sans-serif"


class Font:
    """Advances, ink boxes and pair kerning of one TrueType font, read from the file."""

    def __init__(self, path):
        d = self.d = FsPath(path).read_bytes()
        t = {}
        for i in range(struct.unpack_from(">H", d, 4)[0]):
            tag, _, off, _ = struct.unpack_from(">4sIII", d, 12 + 16 * i)
            t[tag.decode("latin1")] = off
        self.upm = struct.unpack_from(">H", d, t["head"] + 18)[0]
        long_loca = struct.unpack_from(">h", d, t["head"] + 50)[0]
        self.asc, self.desc = struct.unpack_from(">hh", d, t["hhea"] + 4)
        y_min, y_max = struct.unpack_from(">h", d, t["head"] + 38)[0], struct.unpack_from(
            ">h", d, t["head"] + 42)[0]
        # Blender sizes type by the font's bounding-box height, not its em: a text object of
        # size 1 is set at this fraction of an em (0.709 for Liberation Sans Bold). Used when a
        # Style asks for type_unit="bbox", so a scene shared with a Blender build sets type the
        # same size.
        self.bbox_em = self.upm / (y_max - y_min)
        n_metric = struct.unpack_from(">H", d, t["hhea"] + 34)[0]
        n_glyph = struct.unpack_from(">H", d, t["maxp"] + 4)[0]
        self.adv = [struct.unpack_from(">H", d, t["hmtx"] + 4 * min(g, n_metric - 1))[0]
                    for g in range(n_glyph)]
        fmt, size, scale = (">I", 4, 1) if long_loca else (">H", 2, 2)
        loca = [struct.unpack_from(fmt, d, t["loca"] + size * g)[0] * scale
                for g in range(n_glyph + 1)]
        if "glyf" not in t:
            raise ValueError(f"{path}: no glyf table. This reader takes TrueType outlines "
                             "(.ttf), not CFF/PostScript ones (most .otf).")
        self.box = [struct.unpack_from(">hhhh", d, t["glyf"] + loca[g] + 2)
                    if loca[g + 1] > loca[g] else None for g in range(n_glyph)]
        self.cmap = self._cmap(t["cmap"])
        self.pairs = self._kern(t.get("kern"))
        self._seen = {}

    def _kern(self, off):
        """{(left glyph, right glyph): font units} from a format-0 `kern` table, if there is one."""
        d, pairs = self.d, {}
        if off is None:
            return pairs
        at = off + 4
        for _ in range(struct.unpack_from(">H", d, off + 2)[0]):
            _, length, coverage = struct.unpack_from(">HHH", d, at)
            if coverage >> 8 == 0 and coverage & 1:          # format 0, horizontal
                for j in range(struct.unpack_from(">H", d, at + 6)[0]):
                    left, right, value = struct.unpack_from(">HHh", d, at + 14 + 6 * j)
                    pairs[(left, right)] = value
            at += length
        return pairs

    def kerning(self, line: str) -> float:
        """How much the font's pair kerning changes the advance of a line at size 1 (usually
        negative). `measure()` leaves kerning out; a renderer that kerns sets the line this much
        narrower."""
        glyphs = [self.cmap[ord(ch)] for ch in line if ord(ch) in self.cmap]
        return sum(self.pairs.get(p, 0) for p in zip(glyphs, glyphs[1:])) / self.upm

    def _cmap(self, off):
        d, found = self.d, {}
        for i in range(struct.unpack_from(">H", d, off + 2)[0]):
            plat, enc, sub_off = struct.unpack_from(">HHI", d, off + 4 + 8 * i)
            found[(plat, enc, struct.unpack_from(">H", d, off + sub_off)[0])] = off + sub_off
        out = {}
        for key in ((3, 1, 4), (0, 3, 4), (0, 4, 4)):
            if key not in found:
                continue
            o = found[key]
            n2 = struct.unpack_from(">H", d, o + 6)[0]
            n = n2 // 2
            ends = struct.unpack_from(f">{n}H", d, o + 14)
            starts = struct.unpack_from(f">{n}H", d, o + 16 + n2)
            deltas = struct.unpack_from(f">{n}h", d, o + 16 + 2 * n2)
            ranges = struct.unpack_from(f">{n}H", d, o + 16 + 3 * n2)
            for i in range(n):
                for c in range(starts[i], min(ends[i], 0xFFFE) + 1):
                    if ranges[i]:
                        at = o + 16 + 3 * n2 + 2 * i + ranges[i] + 2 * (c - starts[i])
                        g = struct.unpack_from(">H", d, at)[0]
                        g = (g + deltas[i]) & 0xFFFF if g else 0
                    else:
                        g = (c + deltas[i]) & 0xFFFF
                    if g:
                        out[c] = g
            return out
        raise RuntimeError("font has no Unicode BMP character map this reader understands")

    def measure(self, line: str):
        """One line at size 1: advance, and the ink box (x0, x1 from the pen start; y0, y1 above
        the baseline). A character the font lacks is an error, not a silent box."""
        if line not in self._seen:
            x, x0, x1, y0, y1 = 0, None, 0, None, None
            for ch in line:
                if ord(ch) not in self.cmap:
                    raise KeyError(f"the label font has no glyph for {ch!r} (U+{ord(ch):04X})")
                g = self.cmap[ord(ch)]
                if self.box[g]:
                    gx0, gy0, gx1, gy1 = self.box[g]
                    x0 = x + gx0 if x0 is None else min(x0, x + gx0)
                    x1 = max(x1, x + gx1)
                    y0 = gy0 if y0 is None else min(y0, gy0)
                    y1 = gy1 if y1 is None else max(y1, gy1)
                x += self.adv[g]
            u = self.upm
            self._seen[line] = (x / u, (x0 or 0) / u, x1 / u, (y0 or 0) / u, (y1 or 0) / u)
        return self._seen[line]
