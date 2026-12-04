# Saturn and its rings

![Editable SVG (left) and Blender render (right)](../../docs/img/saturn.two.png)

From [Cassini PIA06193](reference/README.md). Start with one oblate globe, a plane of concentric rings, a Sun direction, and a pinhole camera. The SVG builds editable shapes for the planet, bands, shadows and translucent foreground rings. Blender constructs a spheroidal mesh and ring meshes in model space; light and transmission come from the same analytic shadow and tone model. Neither uses the other's image. Both simplify the real ring structure and omit nightside scatter and atmospheric haze.

| Number type | Examples |
|---|---|
| Documented | Radii, pole, ring boundaries, date and approximate range, from the linked source record and tables. |
| Derived | Sun latitude from approximate orbits; the globe limb, shadow reach, light falloff, and optical path through the rings. |
| Fitted | Six camera parameters from the A-ring ellipse and the shadow midpoint; band and ring colours sampled from the photo. |
| Invented | Optical-depth values within the zones, the Encke gap width, simplified band boundaries, and mesh/contour sampling. |

The [measurement report](../../docs/saturn-measured.json) uses the exact quarter-size source, and fresh renders at the same width. The ring axis ratio differs from the photo by 0.00010 in SVG and 0.00032 in Blender; the shadow width (not fitted) differs by 0.27° and 0.08° respectively. The two renders disagree by about 0.35° in shadow width. Limb readings also were not fitted. The model phase angle is 72.60°; the caption rounds it to 72°. This is not an independent calibration of Cassini's camera. The bands and abrupt transitions in the SVG are graphics, not evidence about Saturn's atmosphere.

```sh
python -m cellscene build examples/saturn/saturn.py -o saturn.svg
python examples/saturn/fit.py --check
python examples/saturn/blender_build.py --png saturn.png --blend saturn.blend
python -m examples.photo_report saturn --blender saturn.png --photo PIA06193.jpg --comparison saturn-comparison.png
```

The build needs `bpy`; the report needs Pillow and an SVG renderer. The source URL and exact hash are in [reference/README.md](reference/README.md); the photo stays external. For byte-identical reduction from the master use Pillow 11.3.0.
