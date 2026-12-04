"""snowflake.py -- Bentley's snow crystal No. 842 as a layered, editable SVG, from scene.py.

    python -m cellscene build examples/snowflake/snowflake.py -o snowflake.svg
    python -m cellscene check examples/snowflake/snowflake.py
    python -m cellscene look  examples/snowflake/snowflake.py --out /tmp/look

The same description that blender_build.py turns into a lit relief, drawn flat:

  the card       the page itself
  the field      one dark shape, a circle drawn as a many-sided figure
  the plate      one shape, the hexagon at the crystal's middle
  the crystal    ONE half-arm, defined once and placed twelve times: six turns, each with
                 its mirror image. It is defined in two parts, its ice and the dark lines down
                 the middle of its pieces, and every half-arm's ice is laid before any lines,
                 so that no arm's ice covers its neighbour's lines.

Standard library only.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent.parent)) if p not in sys.path]

import scene  # noqa: E402
from cellscene import COLOURS, Stage, Style, View  # noqa: E402

LAYERS = ("Card", "Field", "Plate", "Ice", "Ridges")
STYLE = Style(colours={**COLOURS, **scene.COLOURS}, background="card", backdrop_id="Card_ground",
              layers=LAYERS)
FIELD_SIDES = 720       # the circle as a figure of this many sides: within 0.01 px of round


def points(poly) -> str:
    return " ".join(f"{x:.5f},{y:.5f}" for x, y in poly)


def matrix(degrees, side, p):
    """The half-arm's own point (u, v), in arm lengths, onto the page: mirrored if `side` is
    -1, turned `degrees` clockwise from the picture's right, scaled, moved to the centre."""
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    k = p["arm_px"]
    return (k * c, k * s, -k * s * side, k * c * side, p["centre"][0], p["centre"][1])


def stage(instances=True):
    p = scene.page()
    st = Stage(View((0.0, 0.0, scene.FRAME, scene.FRAME), unit=p["arm_px"], dpi=300.0), "Snowflake",
               STYLE, instances)
    cx, cy = p["field"]
    ring = [(cx + p["field_radius"] * math.cos(2 * math.pi * k / FIELD_SIDES),
             cy + p["field_radius"] * math.sin(2 * math.pi * k / FIELD_SIDES)) for k in range(FIELD_SIDES)]
    st.shape("Field_disc", [ring], "field", layer=st.L_RODS)
    plate = scene.laid(scene.plate(), (0.0, 0.0), scene.ARM_DIRECTION)
    st.shape("Plate_hexagon", [[(p["centre"][0] + p["arm_px"] * x, p["centre"][1] + p["arm_px"] * y) for x, y in plate]],
             "ice", layer=st.L_MEMBRANES, within="Field_disc")
    pieces = scene.half_arm()
    ice, ridge = st.s.colour("ice"), st.s.colour("ridge")
    st.symbol("Half_arm", "".join(f'<polygon points="{points(poly)}" fill="{ice}"/>' for _, poly, _ in pieces),
              reach=scene.reach())
    st.symbol("Half_arm_ridges",
              "".join(f'<polygon points="{points(scene.strip(a, b, wide))}" fill="{ridge}"/>'
                      for _, _, (a, b, wide) in pieces), reach=scene.reach())
    where = [(matrix(degrees, side, p), 1.0) for degrees, side in scene.instances()]
    st.place("Crystal", "Half_arm", where, layer=st.L_BODIES, within="Field_disc")
    st.place("Crystal_ridges", "Half_arm_ridges", where, layer=st.L_NOTES, within="Field_disc")
    return st


def main() -> int:
    target = HERE / "snowflake.svg"
    st = stage()
    st.write(target, overwrite=True)
    print(f"snowflake: wrote {target.name}: {len(st.placed['Crystal']['where'])} half-arms of "
          f"{len(scene.half_arm())} pieces each")
    return 0


if __name__ == "__main__":
    sys.exit(main())
