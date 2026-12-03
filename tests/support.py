"""Shared by the tests: the example scenes, and a way to break something for one test."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAMPLES = ("first_scene", "protrusion", "vesicles", "swatches")
sys.path.insert(0, str(ROOT))

from cellscene import Stage, Style, View  # noqa: E402
from cellscene.checks import check_scene  # noqa: E402


def example(name):
    """-> the example's module (loaded once)."""
    key = "cellscene_example_" + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, ROOT / "examples" / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[key] = module
        spec.loader.exec_module(module)
    return sys.modules[key]


def with_style(name, **changes):
    """-> a maker for an example drawn under a Style with these fields changed."""
    module = example(name)

    def make(instances=True):
        st = Stage(module.VIEW, name.capitalize(), Style(**changes), instances)
        module.build(st)
        return st
    return make


def overlap(instances=True):
    """Two bodies, the nearer one lying across the other's label: the label has to be lifted."""
    st = Stage(View((0, 0, 600, 400), 50.0), "Overlap", instances=instances)
    st.protein("Under", "sky", "Under", (250, 200), 260, 110, layer=-1)
    st.protein("Over", "orange", "Over", (330, 215), 200, 90)
    return st


def squeezed(instances=True):
    """Two straight membranes with five rows a side, two units apart: the front rows are well
    clear of each other, and the fifth rows, which step furthest into the gap, meet."""
    from cellscene import turtle
    st = Stage(View((0, 0, 600, 400), 50.0, rows=5), "Squeezed", instances=instances)
    st.membrane_pair("", turtle(0.0, [("L", 640)], 0, (-20.0, 150.0)),
                     turtle(0.0, [("L", 640)], 0, (-20.0, 250.0)))
    return st


def failed(make):
    """-> the names of the checks that fail on a scene."""
    return [name for name, ok, _ in check_scene(make) if not ok]


class swapped:
    """Replace one attribute for the length of a `with` block."""

    def __init__(self, obj, name, value):
        self.obj, self.name, self.value = obj, name, value

    def __enter__(self):
        self.keep = getattr(self.obj, self.name)
        setattr(self.obj, self.name, self.value)

    def __exit__(self, *exc):
        setattr(self.obj, self.name, self.keep)


def renderers_or_skip(case):
    """-> a Renderers, or skip the test. With CELLSCENE_REQUIRE_RENDERERS set a missing
    renderer is a failure: a comparison that did not run must not look like one that passed."""
    from cellscene import renderers
    try:
        return renderers.Renderers()
    except renderers.NotCompared as e:
        if os.environ.get("CELLSCENE_REQUIRE_RENDERERS"):
            case.fail(f"renderers are required here and are missing: {e}")
        case.skipTest(str(e))


def faint(instances=True, on_the_instance=False):
    """A shape with faint instances of a symbol placed on it. `on_the_instance` writes each
    opacity on the instance itself, which is valid SVG and which cairosvg ignores."""
    st = Stage(View((0, 0, 400, 300), 50.0), "Faint", instances=instances)
    st.shape("Field", [[(20, 20), (380, 20), (380, 280), (20, 280)]], "#405060")
    fade = st.gradient("Dot_fade", [(0, "#ffffff", 1), (1, "#ffffff", 0.2)], circle=(0, 0, 1))
    st.symbol("Dot", f'<circle r="1" fill="{fade}"/>')
    st.place("Dots", "Dot", [((30 + 4 * k, 0, 0, 18 + 2 * k, 70 + 52 * k, 70 + 30 * k), 0.25 + 0.1 * k)
                             for k in range(6)], within="Field")
    if on_the_instance:
        import re
        keep = st.svg

        def svg():
            return re.sub(r'<g opacity="([\d.]+)"><use ([^>]*)/></g>', r'<use \2 opacity="\1"/>', keep())
        st.svg = svg
    return st
