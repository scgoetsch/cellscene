"""Teton skyline from DEM sightlines above a graphic Snake River foreground."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
if not __package__:
    sys.path.insert(0, str(HERE.parents[1]))
from examples.tetons import scene
from examples.photo_tools import clip, stage as page_stage


def stage(instances=True):
    w, h = scene.FRAME
    st = page_stage(scene.FRAME, 'The Tetons and the Snake River',
                    ('Sky', 'Range', 'Valley', 'River', 'Foreground'), scene.PALETTE, 'sky', instances)
    rim = [p[:2] for p, _ in scene.crest()]
    loop = rim + [(rim[-1][0], scene.RIDGE_FOOT), (rim[0][0], scene.RIDGE_FOOT)]
    st.shape('DEM_skyline', [clip(loop, (0, 0, w, h))], 'ridge', layer=st.L_RODS)
    for i, (name, pts, tone) in enumerate(scene.foreground()):
        layer = st.L_MEMBRANES if i < 2 else st.L_BODIES if i == 2 else st.L_NOTES
        st.shape(name, [pts], tone, layer=layer, depth=i)
    return st


if __name__ == '__main__':
    stage().write(HERE / 'tetons.svg', overwrite=True)
