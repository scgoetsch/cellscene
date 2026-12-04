"""Layered SVG projection of the Wright Flyer in scene.py."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from examples.flyer import scene
from examples.photo_tools import project, stage as page_stage


def stage(instances=True):
    st = page_stage(scene.FRAME, 'First flight', ('Sky', 'Sand', 'Distance', 'Airframe', 'Cloth'),
                    scene.PALETTE, 'sky', instances)
    for name, points, tone in scene.background():
        st.shape(name, [points], tone, layer=st.L_RODS)
    model = (r for r in scene.model() if '_wing_' not in r[0])
    for i, (name, points, tone) in enumerate(project(scene.page_camera(), model)):
        st.shape(name, [points], tone, layer=st.L_BODIES, depth=i)
    for name, points in scene.cloth_bands():
        st.shape(f'{name}_cloth', [points], 'linen', layer=st.L_NOTES)
    return st


if __name__ == '__main__':
    stage().write(Path(__file__).with_suffix('.svg'), overwrite=True)
