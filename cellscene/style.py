"""The look of a drawing, in one place: colours, lipid proportions, depth order, exposure.

A scene says WHAT is where. A Style says how things look. Change a Style and every drawing made
with it changes together; nothing in a scene file carries a colour value or a gradient.

Lengths here are in scene units (a View says how many page pixels one unit is), so the same
Style serves an overview and a close-up.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .font import BUNDLED_FAMILY, BUNDLED_FONT
from .light import Light, luminance, to_hex, to_lin

HEX = re.compile(r"#[0-9a-fA-F]{6}")

# Named colours: the page, the membrane, and the inks for type and arrows.
COLOURS = {
    "background": "#cbd0ec",   # the cytoplasm: a pale lavender
    "gap": "#141211",          # the space between two membranes, and a vesicle's inside
    "outside": "#e9ebf6",      # a paler field, for a region beyond a single membrane
    "panel": "#eceef8",        # legend panels
    "ink": "#1b1a19",
    "white": "#ffffff",
    "head": "#ee62b0",         # lipid head, front row
    "head_far": "#8e2466",     # ... toward which rows further back are mixed
    "tail": "#f9bedd",
    "red": "#e23b3e",
    "blue": "#3f86cf",
    "green": "#0d9f47",
    "grey": "#5d5e60",
    "magenta": "#c2338f",
}

# Body colours: name -> (colour, its pale tint, the ink a label takes on it).
PALETTE = {
    "brick": ("#8f1410", "#cf6a58", "white"),
    "vermilion": ("#e44a2e", "#f8a188", "white"),
    "salmon": ("#f08a6c", "#fbcbb9", "ink"),
    "orange": ("#f59c3c", "#fcd29c", "ink"),
    "yellow": ("#f5e420", "#fdf6a0", "ink"),
    "lime": ("#84c13a", "#cdea96", "ink"),
    "olive": ("#7f9f58", "#c6d9a8", "ink"),
    "mint": ("#9ad493", "#def3da", "ink"),
    "sage": ("#74b0a6", "#d6ebe6", "ink"),
    "teal": ("#226a70", "#62a9ab", "white"),
    "sky": ("#1fa3e0", "#8dd2f3", "white"),
    "blue": ("#3684c6", "#8cbce6", "white"),
    "periwinkle": ("#a9bfe8", "#dfe8f8", "ink"),
    "lilac": ("#cfb0d5", "#eee0f1", "ink"),
    "purple": ("#a563ab", "#d4a9d8", "white"),
    "violet": ("#8f2a90", "#c67dc7", "white"),
    "magenta": ("#e3098a", "#f582c2", "white"),
    "pink": ("#e765a8", "#f9bcd8", "ink"),
    "silver": ("#b4b5b8", "#e9eaeb", "ink"),
    "filament": ("#63bd58", "#a9e09f", None),        # stiff bundles
    "filament_pale": ("#a3d49a", "#cfe9c8", None),   # the loose network behind them
}

LAYERS = ("Background", "Filaments", "Membranes", "Proteins", "Annotations")


@dataclass
class Style:
    colours: dict = field(default_factory=lambda: dict(COLOURS))
    palette: dict = field(default_factory=lambda: dict(PALETTE))
    background: str = "background"      # which of `colours` fills the page
    backdrop_id: str = "Backdrop"
    # The five top-level groups of the file, back to front: page and fills, filaments,
    # membranes, bodies, then type and arrows. The names are what a drawing program shows.
    layers: tuple = LAYERS

    # ---- type ----
    font_path: object = BUNDLED_FONT    # a TrueType file: what labels are measured on
    font_family: str = BUNDLED_FAMILY   # what the SVG asks the reader's machine for
    font_weight: str = "bold"
    # "em": a text size is the font's em size. "bbox": it is the height of the font's bounding
    # box, which is how Blender sizes type; use it for a scene shared with a Blender build.
    type_unit: str = "em"

    # ---- a lipid, in scene units ----
    head_r: float = 0.225      # head radius
    leaflet: float = 0.33      # midplane to the line of heads
    tail_r: float = 0.028
    spacing: float = 0.52      # head to head along a row
    row_rise: float = 0.16     # each further row steps this far toward the gap
    row_shrink: float = 0.97   # ... and is this much smaller
    row_darken: float = 0.16   # ... and this much nearer the far head colour
    max_rows: int = 5
    max_back: int = 2

    # ---- depth: larger is further from the eye. Items are written back to front. ----
    y_text: float = -3.0
    y_arrow: float = -2.6
    y_protein: float = -1.4
    y_filament: float = 2.2
    y_panel: float = 2.9
    y_gap: float = 3.2
    y_back: float = 4.0

    # ---- exposure, by kind of object ----
    # These are NOT derived. They were fitted so that the mean colour of each kind matched a
    # ray-traced render of the same scenes under the same two lamps, and they stand for what
    # the light model leaves out: lipids and rods sit in one another's shadow, bodies do not.
    body_level: float = 0.80
    head_level: float = 0.72
    tail_level: float = 0.60
    rod_level: float = 0.86
    rod_levels: dict = field(default_factory=lambda: {"filament": 0.88, "filament_pale": 0.84})
    rod_flat: float = 0.45     # rods glow a little, which flattens their shading this much
    row_shade: tuple = (1.0, 0.89, 0.85, 0.82, 0.80)   # rows further back sit deeper in shadow
    mottle_mean: float = 0.20  # bodies are mixed this far toward their pale tint
    sheath_turn: float = 1.0   # which way a positive wobble turns a sheath pair on the page

    light: Light = field(default_factory=Light)

    def __post_init__(self):
        if self.type_unit not in ("em", "bbox"):
            raise ValueError('type_unit is "em" or "bbox"')
        if len(self.layers) != 5 or len(set(self.layers)) != 5:
            raise ValueError("a Style has five different layer names, back to front")
        if len(self.row_shade) < self.max_rows:
            raise ValueError("row_shade needs a value for every row up to max_rows")

    def colour(self, name: str) -> str:
        """A named colour, or the value itself when it is written as '#rrggbb'. Anything else
        is refused: a misspelt name would otherwise reach the file and be drawn black, or not
        at all, depending on the renderer."""
        if name in self.colours:
            return self.colours[name]
        if isinstance(name, str) and HEX.fullmatch(name):
            return name
        raise KeyError(f"{name!r} is not a named colour or a '#rrggbb' value. "
                       f"Named: {', '.join(sorted(self.colours))}")

    def tint(self, key):
        """-> (id-safe name, colour, pale tint, label ink) for a body colour given as a palette
        name, as '#rrggbb', or as a (colour, pale tint, label ink) tuple.

        For a bare hex the pale tint is the colour mixed half-way to white in linear light, and
        the label is white on a dark colour and ink on a light one."""
        if isinstance(key, (tuple, list)):
            base, pale, ink = key
            return "c" + base.lstrip("#"), base, pale, ink
        if key in self.palette:
            return (key,) + tuple(self.palette[key])
        if isinstance(key, str) and HEX.fullmatch(key):
            lin = to_lin(key)
            pale = to_hex(tuple(c + (1.0 - c) * 0.5 for c in lin))
            return "c" + key[1:].lower(), key, pale, "white" if luminance(lin) < 0.25 else "ink"
        raise KeyError(f"{key!r} is not a palette name, a '#rrggbb' colour or a "
                       f"(colour, pale, ink) tuple. Palette: {', '.join(sorted(self.palette))}")
