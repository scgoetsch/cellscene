"""Measure fresh rasterizations of four photo examples, and print auditable JSON.

    python -m examples.photo_report SCENE --blender RENDER.png [--photo SOURCE]

The SVG is rebuilt and rendered at the native frame size, never read from a
previous report or preview. The Blender PNG must be made separately with that
scene's builder. --comparison writes the photo/SVG/Blender triptych for inspection.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import math
import statistics as stats
from pathlib import Path
from tempfile import TemporaryDirectory

from examples.photo_tools import comparison, render_svg


def module(name, file):
    return importlib.import_module(f'examples.{name}.{file}')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require_photo(path, sha):
    if digest(path) != sha:
        raise ValueError(f'not the reference file for this measurement: {path.name}')


def saturn_photo(path, temp):
    """Use the source or the exact quarter-size copy used for the fit."""
    quarter = '5797d32f3d7c4d0346a846c488ce15cec6666e09b3a1009319b22b0d3df7bfa3'
    if digest(path) == quarter:
        return path
    require_photo(path, '0938b9e0c44a1e81efdca6560b1d75200e9e60caa6a02060bac0466357b9bae6')
    from PIL import Image
    target = temp / 'saturn-quarter.jpg'
    with Image.open(path) as im:
        im.resize((2222, 1136), Image.Resampling.LANCZOS).save(target, quality=92)
    require_photo(target, quarter)
    return target


def saturn(files, scene):
    m = module('saturn', 'measure')
    readings = [m.measure(p) for p in files]
    sizes = [v['measured_at_width'] for v in readings]
    if sizes != [int(scene.FRAME[0])] * 3:
        raise ValueError('Saturn readings must use the same frame width')
    limits = dict(ring_major=.002, ring_ratio=.002, ring_tilt_deg=.15, shadow_mid_deg=1.0,
                  shadow_width_deg=1.3, limb_south=.003, limb_slant=.003)
    rows, ok = {}, True
    for label, a, b in (('photo_vs_svg', readings[0], readings[1]),
                        ('photo_vs_blender', readings[0], readings[2]),
                        ('svg_vs_blender', readings[1], readings[2])):
        vals = {k: abs(a[k] - b[k]) for k in limits}
        vals['ring_centre'] = math.dist(a['ring_centre'], b['ring_centre'])
        ok = ok and all(vals[k] <= v for k, v in limits.items()) and vals['ring_centre'] <= .002
        rows[label] = vals
    return dict(readings=dict(zip(('photo','svg','blender'), readings)), differences=rows,
                limits={**limits, 'ring_centre': .002}, model=scene.implied()), ok


def flyer_difference(a, b):
    """Compare trailing edges on shared columns, not at mismatched normalized spans."""
    def at(points, x):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            if x0 <= x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        raise ValueError('no interpolation interval')

    w = a['measured_at_width']
    tips, edges, bands = [], [], []
    for wing in ('lower','upper'):
        x, y = a[wing], b[wing]
        tips.extend(abs(x[k]-y[k])*w for k in ('left','right'))
        le = max(x['edge'][0][0], y['edge'][0][0])
        ri = min(x['edge'][-1][0], y['edge'][-1][0])
        if le >= ri:
            raise ValueError(f'no overlap between {wing} wing edges')
        for j in range(21):
            col = le + (ri-le)*j/20
            edges.append((at(x['edge'],col)-at(y['edge'],col))*w)
        bands.append(abs(x['thickness'][1] - y['thickness'][1])*w)
    for reading in (a, b):
        pairs = reading['struts']
        if len(pairs) != 6 or any(pair is None or len(pair) != 2 for pair in pairs):
            raise ValueError('expected six complete upright pairs in each Flyer reading')
    struts = [abs(u-v)*w for r,s in zip(a['struts'], b['struts']) for u,v in zip(r,s)]
    return dict(max_tip_px=max(tips), rms_edge_px=stats.fmean(x*x for x in edges)**.5,
                max_mid_band_width_px=max(bands), upright_positions=len(struts),
                max_upright_px=max(struts), horizon_centre_px=abs(a['horizon']['at_middle']-b['horizon']['at_middle'])*w)


def flyer(files, scene):
    m = module('flyer', 'measure')
    photo, svg, blend = [m.measure(p) for p in files]
    # Regression bounds for the measured cloth proxy, not historical accuracy
    # criteria. The tip is where a raster band first reaches four pixels thick.
    limits = dict(max_tip_px=18., rms_edge_px=3., max_mid_band_width_px=2., max_upright_px=3., horizon_centre_px=1.)
    cross = dict(max_tip_px=4., rms_edge_px=1.6, max_mid_band_width_px=2., max_upright_px=1.5, horizon_centre_px=1.)
    rows = dict(photo_vs_svg=flyer_difference(photo, svg), photo_vs_blender=flyer_difference(photo, blend),
                svg_vs_blender=flyer_difference(svg, blend))
    ok = all(row['upright_positions'] == 12 and all(row[k] <= lim for k,lim in
             (cross if name == 'svg_vs_blender' else limits).items()) for name,row in rows.items())
    return dict(differences=rows, photo_limits=limits, cross_builder_limits=cross,
                note='Tip and band widths were not physically reconstructed; see the fit hold-out.'), ok


def mask_iou(a, b):
    import numpy as np
    both, either = np.count_nonzero(a & b), np.count_nonzero(a | b)
    if not either:
        raise ValueError('two empty masks; no overlap can be measured')
    return float(both / either)


def skyline_difference(a, b, omit=()):
    omit = set(omit)
    off = [abs(x-y) for i,(x,y) in enumerate(zip(a,b)) if i not in omit and x is not None and y is not None]
    if not off:
        raise ValueError('no shared skyline columns')
    return dict(columns=len(off), median_px=stats.median(off), rms_px=stats.fmean(x*x for x in off)**.5)


def tetons(files, scene):
    m, f = module('tetons', 'measure'), module('tetons', 'fit')
    train = [int(x) for x,y in f.photograph()[::f.EVERY]]
    grey = [m.grey(p) for p in files]
    skylines = [m.skyline(a) for a in grey]
    waters = [m.river(a) for a in grey]
    if any(w is None for w in waters):
        raise ValueError('river not found in all three images')
    rows = {}
    for name,i,j in (('photo_vs_svg',0,1),('photo_vs_blender',0,2),('svg_vs_blender',1,2)):
        rows[name] = skyline_difference(skylines[i], skylines[j], train if i == 0 else ())
        rows[name]['river_iou'] = mask_iou(waters[i]['mask'], waters[j]['mask'])
    ok = all(r['columns'] >= 1300 and r['median_px'] <= (1.2 if k=='svg_vs_blender' else 5.0)
             and r['river_iou'] >= (.88 if k=='svg_vs_blender' else .68) for k,r in rows.items())
    return dict(differences=rows, river_area_share=[w['area'] for w in waters],
                note='Photo skyline differences omit fitted columns, not independent views. River mask was an input.'), ok


def horse(files, scene):
    import numpy as np
    m = module('horse', 'measure')
    ims = [m.load(p) for p in files]
    boxes = [m.find_panels(im)[0] for im in ims]
    if any(len(row) != scene.FRAMES for row in boxes) or any(im.size != tuple(scene.CARD['size']) for im in ims):
        raise ValueError('expected three complete cards in the same scan frame')
    rows = []
    for k, (ref, a, b) in enumerate(zip(*boxes), 1):
        pixels = []
        levels = []
        for im, box in zip(ims,(ref,a,b)):
            fr = m.read_frame(im,box)
            mask, origin = m.figure_mask(im, fr.box, fr.rail, fr.levels, fr.pencil, fr.screen, fr.horse)
            padded = np.zeros(ims[0].size[::-1], dtype=bool)
            x,y = origin
            padded[y:y+mask.height, x:x+mask.width] = np.asarray(mask)>0
            pixels.append(padded)
            levels.extend(fr.as_dict()['level_gap_inches'])
        rows.append(dict(panel=k, photo_vs_svg_iou=mask_iou(pixels[0],pixels[1]),
                         photo_vs_blender_iou=mask_iou(pixels[0],pixels[2]), svg_vs_blender_iou=mask_iou(pixels[1],pixels[2]),
                         photo_level_gaps=levels[:2], svg_level_gaps=levels[2:4], blender_level_gaps=levels[4:]))
    ok = all(min(r['photo_vs_svg_iou'],r['photo_vs_blender_iou']) >= .70 and r['svg_vs_blender_iou'] >= .91 for r in rows)
    advance = scene.advance()
    return dict(panels=rows, trunk_track_steps=[b-a for a,b in zip(advance,advance[1:])],
                note='Segmented silhouette, not hoof agreement; cropped below the datum, and layer order is invented.'), ok


CASES = {'saturn': saturn, 'flyer': flyer, 'tetons': tetons, 'horse': horse}
REFERENCES = {
    'flyer': ('first_flight.jpg', '559040525e80fad3a6305708545973dbe167109bbb965e385645dc68d874f2b1'),
    'tetons': ('079-AAG-01_14-1374M.TIF', 'fd97e66b00762b25e21f49f2e0b4b55ff1d5e1d0092101773afdd4b4e821953d'),
    'horse': ('horse-in-motion-ppmsca-06607.jpg', '5e15954a60c18c9b04352fb84911138e0e13cd7b3de7c7ca953f48198da1e5f6'),
}


def main(argv=None):
    from PIL import Image
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('scene', choices=CASES)
    ap.add_argument('--photo', type=Path, help='source image; required for Saturn')
    ap.add_argument('--blender', type=Path, required=True)
    ap.add_argument('--comparison', type=Path)
    a = ap.parse_args(argv)
    stage_module = module(a.scene, a.scene)
    scene = stage_module.scene
    st = stage_module.stage()
    size = tuple(map(int, scene.CARD['size'] if a.scene=='horse' else scene.FRAME))
    with Image.open(a.blender) as im:
        if im.size != size:
            raise ValueError(f'Blender PNG is {im.size}, expected {size}')
    with TemporaryDirectory(prefix='cellscene-photo-report-') as d:
        d = Path(d)
        if a.scene == 'saturn':
            if a.photo is None:
                ap.error('Saturn needs the independently downloaded image (--photo)')
            photo = saturn_photo(a.photo, d)
        else:
            filename, sha = REFERENCES[a.scene]
            photo = a.photo or scene.HERE / 'reference' / filename
            require_photo(photo, sha)
        svg, png = d/'scene.svg', d/'svg.png'
        st.write(svg)
        render_svg(svg, png, size)
        report, ok = CASES[a.scene]((photo, png, a.blender), scene)
        report.update(scene=a.scene, passed=ok, frame=size, sha256={
            'photo_measured':digest(photo),'generated_svg':digest(svg),'blender_png':digest(a.blender)})
        if a.comparison:
            comparison(photo, png, a.blender, a.comparison)
    print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    return 0 if ok else 1


if __name__ == '__main__':
    raise SystemExit(main())
