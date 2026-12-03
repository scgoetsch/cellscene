#!/usr/bin/env python3
"""vesicles.py -- one membrane, two vesicles, a filament track and a key.

A toy layout with placeholder names. It is not a figure and says nothing about biology. It is
here to show the calls protrusion.py does not use: a single membrane with a field beyond it,
closed membranes, bodies inside a lumen, a key panel and a block arrow.

    python -m cellscene build examples/vesicles.py -o my_vesicles.svg
"""
from cellscene import Stage, View, turtle

U = 56.0
VIEW = View((0, 0, 1500, 1000), U, rows=3, label_px=32.0)

# The cell's edge, left to right: level, a shallow dip toward the docking site, level again.
EDGE = [("L", 250), ("A", 600, 20), ("A", 600, -40), ("A", 600, 20), ("L", 520)]
DOCK = (663.0, 575.0)         # the vesicle waiting under the dip
RIDER = (1120.0, 640.0)       # the vesicle on the track
TRACK = [((700, 940), (1500, 800)), ((700, 968), (1500, 828))]
KEY = (40, 790, 440, 960)     # the key panel


def build(st: Stage) -> None:
    # the membrane, its rows stepping up into the field outside the cell
    edge = st.membrane("Cell_edge", turtle(0.0, EDGE, 0, (-30.0, 300.0)), side=1.0)
    st.region("Outside", st.edge(edge) + [(1530, -30), (-30, -30)])

    # filaments: a stiff track, and a loose network that keeps clear of membranes and the key
    st.rods("Track", TRACK, radius=0.12, key="filament")
    st.rods("Network", st.network([(20, 470), (520, 470), (600, 770), (20, 770)], 26,
                                  (80, 220, 140), seed=7, clear_px=60),
            radius=0.07, key="filament_pale", jitter=0.2, seed=7)

    # two vesicles; the one on the track is drawn larger, with a second row and its cargo
    st.vesicle("Vesicle_docked", DOCK, 95)
    st.vesicle("Vesicle_riding", RIDER, 120, rows=2)
    st.protein("Cargo_1", "yellow", "Cargo", (RIDER[0] - 30, RIDER[1] - 28), 92, 54, angle=20)
    st.protein("Cargo_2", "salmon", "Cargo", (RIDER[0] + 26, RIDER[1] + 32), 92, 54, angle=-15)

    # a tether in each membrane, side by side across the space between them
    st.protein("Tether_B", "teal", "Tether B", (632, 428), 172, 54, angle=90, box=True, layer=-1)
    st.protein("Tether_A", "violet", "Tether A", (696, 462), 172, 54, angle=90, box=True)

    # the motor that carries the riding vesicle along the track
    st.protein("Motor", "orange", "Motor", (1128, 838), 150, 62, angle=10, box=True)
    st.arrow("transport", [(1300, 762), (1440, 737)], "blue")
    st.arrow("route", [(960, 612), (900, 590), (850, 578), (812, 574)], "grey", dotted=True)

    # a block arrow: what the whole drawing is about
    st.block_arrow("Delivery", [(1350, 590), (1350, 470), (1320, 470), (1380, 385), (1440, 470),
                                (1410, 470), (1410, 590)], "vermilion", (1380, 590), (1380, 385))
    st.text("Text_delivery", "Delivery", (1380, 505), 0.5, "white", angle=90)

    # the key
    st.panel("Key", KEY)
    st.rods("Key_track", [((70, 830), (150, 830))], radius=0.12, key="filament")
    st.text("Key_track_text", "Filament track", (175, 830), 0.42, "ink", align="LEFT")
    st.arrow("key_transport", [(70, 876), (150, 876)], "blue", scale=0.8)
    st.text("Key_transport_text", "Transport", (175, 876), 0.42, "ink", align="LEFT")
    st.arrow("key_route", [(70, 922), (150, 922)], "grey", dotted=True, scale=0.8)
    st.text("Key_route_text", "Predicted route", (175, 922), 0.42, "ink", align="LEFT")

    st.text("Text_outside", "Outside", (170, 110), 0.7, "ink")
    st.text("Text_cytoplasm", "Cytoplasm", (1300, 945), 0.7, "ink", halo="background")


def stage(instances: bool = True) -> Stage:
    st = Stage(VIEW, "Vesicles", instances=instances)
    build(st)
    return st
