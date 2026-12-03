"""cellscene: cell-biology schematics as layered, editable SVG, from a short scene description.

    from cellscene import Stage, View, turtle

See README.md, and examples/ for scenes to start from.
"""
from .font import Font
from .geometry import (Path, circle_knots, extend_knots, knots_from_segments, offset_steps,
                       turtle)
from .light import Light
from .stage import Stage, View
from .style import COLOURS, LAYERS, PALETTE, Style

__version__ = "0.1.0"
__all__ = ["Stage", "View", "Style", "Light", "Font", "Path", "turtle", "offset_steps",
           "knots_from_segments", "circle_knots", "extend_knots", "COLOURS", "PALETTE", "LAYERS",
           "__version__"]
