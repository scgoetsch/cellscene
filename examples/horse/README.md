# The Horse in Motion

![Reference print, SVG, and Blender render](../../docs/img/horse.three.png)

[Muybridge's albumen print](reference/README.md), eleven galloping poses and one standing pose, redrawn in its panel arrangement. Every panel uses the same jointed figure and proportions. The scene shares the capsule geometry with the fitter: the SVG contains editable contours and the Blender file extrudes them as shallow solids with separate depth ordering. The relief's depth is **not** a recovered 3D pose. Neither builder tries to reproduce the historic paper texture or lettering.

| Number type | Examples |
|---|---|
| Documented | Screen mark spacings, printed panel numbering and exposure cadence. |
| Derived | Screen scale in each panel and track position relative to its numbered grid; contour and camera projection. |
| Fitted | Screen line pencil, poses, common capsule dimensions and the palette. |
| Invented | Limb identity in depth, occluded joints, joint limits, drawn line widths and solid thickness. |

`fit.py --check` verifies that the fit names the correct plate, still reproduces all 12 panel registrations and their recorded residuals, and does not improve materially on the script's single-parameter probes. The [pixel report](../../docs/horse-measured.json) independently reads the rendered files at scan scale, then compares their segmented dark masks to the photo and to each other. Minimum photo/SVG and photo/Blender intersection-over-union are about 0.81 across the panels; the minimum SVG/Blender overlap is about 0.996. This is a silhouette test, not a test of hoof locations or near/far limb identity. The very pale shirt sometimes reads as a gap under the head; the real print also gives little contrast there. Apparent frame-to-frame trunk steps range from about 0.30 to 1.72 screen marks, not one mark each; this is not a calibrated measurement of speed.

```sh
python -m cellscene build examples/horse/horse.py -o horse.svg
python examples/horse/fit.py --check
python examples/horse/blender_build.py --png horse.png --blend horse.blend
python -m examples.photo_report horse --blender horse.png --comparison horse-comparison.png
```
