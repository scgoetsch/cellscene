"""Regression and known-answer tests for the additional photo examples."""
from pathlib import Path
import hashlib
import math
import os
import subprocess
import sys
import unittest

from support import ROOT, failed
from examples import photo_report, photo_tools
from examples.flyer import flyer
from examples.horse import horse
from examples.saturn import saturn
from examples.tetons import tetons


class TheSVGs(unittest.TestCase):
    def test_all_four_builds_are_editable_and_equal_the_held_files(self):
        for writer in (saturn, tetons, flyer, horse):
            with self.subTest(writer=writer.__name__):
                self.assertEqual(failed(writer.stage), [])
                reference = Path(writer.__file__).with_suffix('.svg')
                self.assertEqual(writer.stage().svg(), reference.read_text(encoding='utf-8'))

    def test_photo_imports_leave_earthrise_reader_resolvable(self):
        code = '''
from importlib import import_module
from pathlib import Path
import sys
root = Path.cwd()
earthrise = root / 'examples' / 'earthrise'
names = ('saturn.saturn', 'tetons.tetons', 'tetons.blender_build', 'tetons.fit',
         'flyer.flyer', 'flyer.fit', 'horse.horse', 'horse.fit')
def load_photos():
    for name in names:
        import_module('examples.' + name)
if sys.argv[1] == 'photos-first':
    load_photos()
sys.path.insert(0, str(earthrise))
import report  # its measurement reader is imported lazily
if sys.argv[1] == 'earthrise-first':
    load_photos()
import measure
assert Path(measure.__file__).parent == earthrise, measure.__file__
assert callable(measure.measure)
'''
        for order in ('earthrise-first', 'photos-first'):
            with self.subTest(order=order):
                subprocess.run([sys.executable, '-B', '-c', code, order], cwd=ROOT, check=True)

    def test_reference_hashes_are_the_files_measured(self):
        for name, (file, sha) in photo_report.REFERENCES.items():
            with self.subTest(name=name):
                p = ROOT / 'examples' / name / 'reference' / file
                self.assertEqual(photo_report.digest(p), sha)
        self.assertEqual(horse.scene.FITTED['source']['sha256'], photo_report.REFERENCES['horse'][1])
        self.assertEqual(hashlib.sha256((tetons.HERE / 'terrain.bin').read_bytes()).hexdigest(),
                         '658a83d46cba9b9c768d44a5453ff7cde185e6ebd6cdc30302341ac0d800a187')


class KnownAnswers(unittest.TestCase):
    def test_projection_inverse_known_points(self):
        cam = flyer.scene.page_camera()
        pts = [(1, 5), (400, 200), (1242.5, 46.25)]
        for p, q in zip(photo_tools.on_plane(cam, pts, 100), pts):
            x, y, z = cam.project(p)
            self.assertLess(math.dist((x,y),q), 1e-10)
            self.assertAlmostEqual(z, 100.0, places=9)

    def test_clip_intersects_each_side_and_refuses_outside(self):
        box = (0, 0, 2, 2)
        p = photo_tools.clip([(-1,1),(1,-1),(3,1),(1,3)], box)
        self.assertEqual(set(p), {(0,0),(2,0),(2,2),(0,2)})
        self.assertEqual(photo_tools.clip([(5,0),(6,0),(6,1)],box), [])

    def test_tetons_skyline_ignores_omitted_and_missing_columns(self):
        a, b = [3., None, 300., 5., 11.], [1., 200., 0., 1., 11.]
        got = photo_report.skyline_difference(a,b,omit=[2])
        self.assertEqual(got['columns'], 3)
        self.assertEqual(got['median_px'], 2.)
        self.assertAlmostEqual(got['rms_px'],(20/3)**.5)
        with self.assertRaises(ValueError):
            photo_report.skyline_difference([0, None], [None, 1])

    def test_flyer_report_compares_edges_at_the_same_x(self):
        def reading(x0,x1,y,shift):
            def line(x): return y + x/4 + shift
            wing = {'left':x0, 'right':x1, 'edge':[(x0,line(x0)), (x1,line(x1))], 'thickness':[.01]*3}
            return {'upper':wing, 'lower':wing, 'measured_at_width':1000, 'struts':[(.20,.22)]*6,
                    'horizon':{'at_middle': .31}}
        a = reading(.2,.6,.1,0)
        b = reading(.3,.7,.1,.006)
        d = photo_report.flyer_difference(a,b)
        self.assertAlmostEqual(d['rms_edge_px'], 6.)
        self.assertAlmostEqual(d['max_tip_px'],100.)
        self.assertEqual(d['upright_positions'],12)
        b['struts'][1] = (.20,)
        with self.assertRaisesRegex(ValueError, 'six complete upright pairs'):
            photo_report.flyer_difference(a,b)

    def test_overlap_of_known_masks_is_not_union_or_accuracy(self):
        try:
            import numpy as np
        except ImportError:
            if os.environ.get('CELLSCENE_REQUIRE_RENDERERS'):
                raise
            self.skipTest('requires NumPy')
        a = np.array([[1,1,0],[0,0,0]], dtype=bool)
        b = np.array([[0,1,1],[0,0,0]], dtype=bool)
        self.assertAlmostEqual(photo_report.mask_iou(a,b),1/3)
        self.assertEqual(photo_report.mask_iou(a,a),1.)
        with self.assertRaises(ValueError):
            photo_report.mask_iou(a & False,b & False)

    def test_saturn_equator_and_shadow_have_known_geometric_limits(self):
        s = saturn.scene
        sun = (1.,0.,0.)
        self.assertIsNone(s.hit((2*s.EQUATOR,0,0),sun))
        hit = s.hit((2*s.EQUATOR,0,0),(-1.,0.,0.))
        self.assertAlmostEqual(hit[0],s.EQUATOR,places=6)
        self.assertTrue(s.shadowed_by_saturn((-2*s.EQUATOR,0,0),sun))
        self.assertFalse(s.shadowed_by_saturn((2*s.EQUATOR,0,0),sun))
        self.assertFalse(s.shadowed_by_saturn((-2*s.EQUATOR,1.01*s.EQUATOR,0),sun))

    def test_horse_panel_and_layer_order(self):
        s = horse.scene
        p=s.panel(1)
        for v in (0, 30, 100):
            for j in (0,1,4):
                x,y = p.pixels(p.line_u(j,v),v)
                self.assertAlmostEqual(p.line_behind(*p.inches(x,y)), j)
        first=[row for row in s.plate() if row[0].startswith('Panel_01_') and row[3]==4]
        depths={n:z for n,_,_,_,z,_ in first}
        low=min(z for n,z in depths.items() if 'trunk' in n)
        high=max(z for n,z in depths.items() if 'trunk' in n)
        self.assertLess(max(z for n,z in depths.items() if 'fore_b' in n or 'hind_b' in n),low)
        self.assertGreater(min(z for n,z in depths.items() if 'fore_a' in n or 'hind_a' in n),high)
        for (n,_,_,_,z,t),(next_,_,_,_,far,thick) in zip(first,first[1:]):
            self.assertLess(z,far, (n,next_))
            self.assertLessEqual(far-thick,far)


class TheReaders(unittest.TestCase):
    def need(self, name):
        import importlib
        try:
            return importlib.import_module(name)
        except ImportError:
            if os.environ.get('CELLSCENE_REQUIRE_RENDERERS'):
                raise
            self.skipTest(f'requires {name}')

    def test_saturn_reads_known_ellipse_and_shadow(self):
        Image, Draw = self.need('PIL.Image'), self.need('PIL.ImageDraw')
        m = photo_report.module('saturn', 'measure')
        ellipse = (1100.3, 560.7, 868.4, 224.9, 1.7)
        w, h, scale = 2222, 1136, 3
        pic = Image.new('L',(w*scale,h*scale),0)
        d = Draw.Draw(pic)
        def put(points, level):
            d.polygon([(x*scale,y*scale) for x,y in points],fill=level)
        for radius,level in ((1.,120),(.55,0)):
            put([saturn.scene.on_ellipse(ellipse,t/4,radius) for t in range(1440)], level)
        put([ellipse[:2]]+[saturn.scene.on_ellipse(ellipse,170+t/4,1.3) for t in range(85)],0)
        d.ellipse(tuple(x*scale for x in (741,241,1471,919)),fill=220)
        got = m.measure(pic.resize((w,h),Image.Resampling.LANCZOS))
        self.assertAlmostEqual(got['ring_centre'][0]*w,ellipse[0],delta=.35)
        self.assertAlmostEqual(got['ring_major']*w,ellipse[2],delta=.35)
        self.assertAlmostEqual(got['ring_ratio'],ellipse[3]/ellipse[2],delta=.0008)
        self.assertAlmostEqual(got['shadow_mid_deg'],180.5,delta=.22)
        self.assertAlmostEqual(got['shadow_width_deg'],21.0,delta=.35)

    def test_flyer_reads_drawn_band_with_known_edge(self):
        Image, Draw = self.need('PIL.Image'), self.need('PIL.ImageDraw')
        m = photo_report.module('flyer','measure')
        w, h, scale = 2500, 1800, 2
        pic = Image.new('L',(w*scale,h*scale),181)
        d = Draw.Draw(pic)
        horizon = .312*w*scale
        d.rectangle((0,horizon,w*scale,h*scale),fill=150)
        xl,xr = .332,.801
        def edge(x):
            f = (x-xl)/(xr-xl)
            return .276-.036*f-.044*f*(1-f)
        us = [xl+(xr-xl)*i/200 for i in range(201)]
        d.polygon([(x*w*scale,edge(x)*w*scale) for x in us] +
                  [(x*w*scale,(edge(x)-.0065)*w*scale) for x in reversed(us)],fill=213)
        p = m.Picture(pic.resize((w,h),Image.Resampling.LANCZOS))
        got = m.wing(p,'upper')
        self.assertAlmostEqual(got['left'],xl,delta=.002)
        self.assertAlmostEqual(got['right'],xr,delta=.002)
        self.assertLess(max(abs(y-edge(x)) for x,y in got['edge'])*w,1.2)
        self.assertAlmostEqual(m.horizon(p)['at_middle'],.312,delta=.0005)

    def test_tetons_reads_known_range_profile(self):
        np = self.need('numpy')
        m = photo_report.module('tetons','measure')
        x = np.arange(360)
        profile = (70 + 14*np.sin(x/30)).round()
        image = np.where(np.arange(250)[:,None] < profile[None,:], .58, .31)
        measured = m.skyline(image)
        errs = [abs(row-given) for row,given in zip(measured,profile) if row is not None]
        self.assertGreater(len(errs),280)
        self.assertLess(max(errs),1.1)

    def test_horse_keeps_a_disconnected_head_but_discards_edge_artifact(self):
        Image, Draw = self.need('PIL.Image'), self.need('PIL.ImageDraw')
        m = photo_report.module('horse','measure')
        pic = Image.new('L',(100,100))
        d = Draw.Draw(pic)
        d.rectangle((10,45,80,75),fill=255)
        d.rectangle((60,25,68,33),fill=255)
        d.rectangle((0,19,32,23),fill=255)
        mask = m.keep_figure(pic,11)
        self.assertEqual(mask.getpixel((63,29)),255)
        self.assertEqual(mask.getpixel((0,20)),0)
        self.assertEqual(sum(mask.histogram()[1:]),71*31+9*9)


if __name__ == '__main__':
    unittest.main()
