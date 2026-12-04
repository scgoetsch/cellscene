# The Wright Flyer's first flight

![Reference photograph, SVG, and Blender render](../../docs/img/flyer.three.png)

John T. Daniels's [photograph](reference/README.md) identifies the instant and gives a view to model. The two builders use one fitted description of the Flyer in its own body coordinates. The Blender file carries cambered mesh wings, rods, propellers and controls; the editable SVG uses the projected frame and pale cloth bands. The same cloth bands appear as view-facing highlight planes in Blender. They approximate the bright fabric as seen in the print: they are **not** a reconstruction of transmitted light or a second estimate of airfoil shape.

| Number type | Examples |
|---|---|
| Documented | Wingspan, chord, separation, camber, droop, approximate control dimensions and propeller length. |
| Derived | Tip span from the wing asymmetry, pinhole projection, trailing edges and intersections of each upright with the image's reading line. |
| Fitted | Camera pose and focal ratio, rear spar, six upright stations, horizon and cloth band thickness at three span fractions. |
| Invented | Tip rounding, parabolic droop profile, strut widths and unmeasured strut stations, highlight/tone choices. The figures, the rail, and several airframe details are schematic; apparent positions for the rail and Wilbur were taken by eye. |

The [pixel report](../../docs/flyer-measured.json) measures all six upright pairs in each output. At 2500 px across the scan, the projected bright-band edges have about 1.3 px RMS difference from the photo in the common columns, but the largest wing-tip discrepancy is about 13 px. The renders agree with each other much more closely along the bands. Both highlight width and view were informed by the photo; these are reconstruction residuals, not independent validation.

As a test of the fitted camera/geometry, we released the documented gap and droop and refit: the gap was about 6.28 ft versus 6.2 ft recorded, and droop about 0.64 ft versus 0.83 ft recorded. The droop test **did not reproduce** the record. The model retains the documented values; this experiment does not independently identify the historical camera, lens or wing angle.

```sh
python -m cellscene build examples/flyer/flyer.py -o flyer.svg
python examples/flyer/fit.py
python examples/flyer/blender_build.py --png flyer.png --blend flyer.blend
python -m examples.photo_report flyer --blender flyer.png --comparison flyer-comparison.png
```
