"""The twelve panels as layered, editable SVG polygons from scene.py."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.horse import scene
from examples.photo_tools import stage as page_stage


def stage(instances=True):
    st = page_stage(scene.CARD['size'], 'The Horse in Motion',
                    ('Card', 'Mount', 'Panels', 'Grid', 'Figures'), scene.TONES, 'card', instances)
    layers = (st.L_BACK, st.L_RODS, st.L_MEMBRANES, st.L_BODIES, st.L_NOTES)
    for name, pts, tone, layer, _, _ in scene.plate():
        st.shape(name, [pts], tone, layer=layers[layer])
    return st


if __name__ == '__main__':
    stage().write(Path(__file__).with_suffix('.svg'), overwrite=True)
