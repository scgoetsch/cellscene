#!/usr/bin/env python3
"""swatches.py -- everything the default Style draws, on one sheet.

The palette as ovals and rounded boxes, bodies in any colour, the kinds of arrow, filaments
at every angle under the one light, and membranes with one to five rows.

    python -m cellscene build examples/swatches.py -o my_swatches.svg
"""
import math

from cellscene import Stage, Style, View, turtle

U = 50.0
VIEW = View((0, 0, 1620, 1200), U, rows=5)
BODIES = [name for name, (_, _, ink) in Style().palette.items() if ink]


def heading(st: Stage, name, words, y):
    st.text(name, words, (40, y), 0.5, "ink", align="LEFT")


def build(st: Stage) -> None:
    # ---- the palette: every body colour, ovals and rounded boxes by turns ----
    heading(st, "Head_palette", "The palette: st.protein(name, colour, label, at, long, short)", 46)
    for i, colour in enumerate(BODIES):
        at = (150 + (i % 7) * 220, 125 + (i // 7) * 98)
        st.protein("Swatch_" + colour, colour, colour, at, 196, 74, box=bool(i % 2))
    # any other colour: a hex value, or your own (colour, pale tint, label ink)
    st.protein("Swatch_hex", "#2e7d6b", "#2e7d6b", (150 + 5 * 220, 125 + 2 * 98), 196, 74, box=True)
    st.protein("Swatch_own", ("#30343f", "#8d93a5", "white"), "your own", (150 + 6 * 220, 125 + 2 * 98),
               196, 74)

    # ---- arrows ----
    heading(st, "Head_arrows", "Arrows: solid, dotted, both ends, through points, an arc", 428)
    st.arrow("solid", [(70, 492), (300, 492)], "blue")
    st.arrow("dotted", [(370, 492), (600, 492)], "grey", dotted=True)
    st.arrow("both", [(670, 492), (900, 492)], "green", both=True)
    st.arrow("curved", [(970, 512), (1085, 462), (1200, 512)], "red")
    st.arc_arrow("arc", (1400, 500), 52, 215, -35, "magenta")

    # ---- filaments: one rod every 15 degrees, then a loose network ----
    heading(st, "Head_filaments", "Filaments: every angle is lit by the same lamps", 596)
    fan = []
    for i in range(12):
        q, c = math.radians(15 * i), (80 + 66 * i, 705)
        fan.append(((c[0] - 30 * math.cos(q), c[1] + 30 * math.sin(q)),
                    (c[0] + 30 * math.cos(q), c[1] - 30 * math.sin(q))))
    st.rods("Fan", fan, radius=0.16, key="filament")
    st.rods("Loose", st.network([(880, 630), (1580, 630), (1580, 780), (880, 780)], 34,
                                (60, 170, 110), seed=3), radius=0.08, key="filament_pale",
            jitter=0.2, seed=3)

    # ---- membranes: a pair with five rows, and one alone with two rows and a sheath ----
    heading(st, "Head_membranes", "Membranes: a pair and its gap; one alone, with a sheath", 860)
    st.membrane_pair("Pair_", turtle(0.0, [("L", 860)], 0, (-20.0, 955.0)),
                     turtle(0.0, [("L", 860)], 0, (-20.0, 955.0 + 3.6 * U)), names=("Upper", "Lower"))
    hump = [("L", 150), ("A", 120, -60), ("A", 120, 120), ("A", 120, -60), ("L", 260)]
    alone = st.membrane("Alone", turtle(0.0, hump, 0, (930.0, 1075.0)), side=1.0, rows=2)
    st.sheath("Sheath", alone["path"], -1.5, start=0.04, end=0.86)


def stage(instances: bool = True) -> Stage:
    st = Stage(VIEW, "Swatches", instances=instances)
    build(st)
    return st
