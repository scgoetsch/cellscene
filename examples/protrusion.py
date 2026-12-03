#!/usr/bin/env python3
"""protrusion.py -- two cells, one pushing a finger into the other.

A toy layout with placeholder names, written to show what describing a drawing looks like. It
is not a figure and says nothing about biology.

Everything below is rules and a few anchor points. No lipid, filament or gradient is placed by
hand: the membranes are a walk of lines and arcs, the second membrane is the same walk a fixed
distance to one side, and the filaments are scattered inside a polygon.

    python -m cellscene build examples/protrusion.py -o my_protrusion.svg
"""
import math

from cellscene import Stage, View, offset_steps, turtle

U = 60.0                      # page px per scene unit: sets how big a lipid is drawn
VIEW = View((0, 0, 1400, 960), U, rows=3, rise=0.13, label_px=37.0)

APART = 2.4 * U               # between the two midlines; under about 1.7 units the rows would meet
# Cell B's membrane, top to bottom: down the cell edge, round into the finger, along it, round
# its tip (anticlockwise), back, and round to the cell edge again.
WALK = [("L", 150), ("A", APART + 80, 90), ("L", 520), ("A", 110, -180), ("L", 520),
        ("A", APART + 80, 90), ("L", 150)]
START = (1100.0, -2.0)        # where that walk begins, heading straight down the page


def build(st: Stage) -> None:
    # cell A's membrane is the same walk, APART to the right-hand side of the direction of travel
    st.membrane_pair("", turtle(90.0, offset_steps(WALK, APART), 0, (START[0] - APART, START[1])),
                     turtle(90.0, WALK, 0, START), names=("Cell_A", "Cell_B"))

    # cell B: stiff bundles down the finger, a loose network behind it
    st.rods("Bundles", [((350, 446), (1310, 438)), ((318, 482), (1330, 482)),
                        ((350, 518), (1310, 526))], radius=0.13, key="filament")
    cell_b = [(1160, 20), (1385, 20), (1385, 940), (1160, 940), (1160, 640), (1010, 560),
              (1010, 410), (1160, 330)]
    st.rods("Network", st.network(cell_b, 46, (70, 230, 130), seed=4, clear_px=52,
                                  avoid=[(1175, 50, 1375, 135)]),
            radius=0.075, key="filament_pale", jitter=0.2, seed=4)

    # a receptor in each membrane, lying on one line and meeting end to end in the middle of
    # the gap; each centre is half a body back from that meeting point
    meet, tilt, length = (640.0, 300.0), -35.0, 205.0
    along = (math.cos(math.radians(tilt)), -math.sin(math.radians(tilt)))   # page y runs down
    back = 0.5 * length - 5.0                                               # 10 px of overlap
    st.protein("Receptor_B", "sage", "Receptor B",
               (meet[0] + back * along[0], meet[1] + back * along[1]), length, 72, angle=tilt,
               box=True, layer=-1)
    st.protein("Receptor_A", "brick", "Receptor A",
               (meet[0] - back * along[0], meet[1] - back * along[1]), length, 72, angle=tilt,
               box=True)

    # a short pathway in cell A, kept clear of the membrane
    st.protein("Adaptor", "lime", "Adaptor", (440, 105), 168, 100)
    st.protein("Kinase", "orange", "Kinase", (140, 160), 172, 108)
    st.arrow("activate", [(350, 118), (240, 146)], "blue")
    st.arrow("predicted", [(132, 222), (112, 262), (100, 300), (96, 326)], "grey", dotted=True)

    st.text("Text_cell_a", "Cell A", (300, 880), 0.71, "ink")
    st.text("Text_cell_b", "Cell B", (1275, 92), 0.71, "ink", halo="background")


def stage(instances: bool = True) -> Stage:
    st = Stage(VIEW, "Protrusion", instances=instances)
    build(st)
    return st
