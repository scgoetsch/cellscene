from cellscene import Stage, View, turtle


def stage(instances=True):
    # 900 x 500 page pixels; one scene unit is 50 of them, which sets the size of a lipid
    st = Stage(View((0, 0, 900, 500), unit=50, rows=3), "First_scene", instances=instances)

    # a membrane is a walk of lines ("L", length) and arcs ("A", radius, degrees)
    walk = [("L", 250), ("A", 300, 25), ("A", 300, -50), ("A", 300, 25), ("L", 200)]
    st.membrane("Membrane", turtle(0, walk, 0, (-20, 150)))

    st.protein("Receptor", "teal", "Receptor", (455, 245), 170, 56, angle=90, box=True)
    st.protein("Kinase", "orange", "Kinase", (230, 390), 170, 100)
    st.arrow("signal", [(415, 330), (360, 362), (322, 372)], "blue")
    st.text("Caption", "Cytoplasm", (720, 440), 0.6)
    return st
