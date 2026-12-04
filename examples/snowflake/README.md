# A snow crystal: one half-arm, twelve times

![Bentley's photograph, the SVG and the Blender render](../../docs/img/snowflake.three.png)

Wilson Bentley's snow crystal No. 842 (Smithsonian Institution Archives, image SIA2013-09114;
[`reference/README.md`](reference/README.md) has the source and its rights) beside two pictures
built from one description of it.

A crystal of this kind is one shape repeated: six arms a sixth of a turn apart, each the same
on both sides of its axis. [`scene.py`](scene.py) describes **one half-arm** as five
straight-sided pieces of ice and says where the twelve copies go. It draws nothing.

- [`snowflake.py`](snowflake.py) writes [`snowflake.svg`](snowflake.svg): the half-arm defined
  once and placed twelve times (six turns, each with its mirror image) on a dark disc. No
  image, filter, mask or clipping path.
- [`blender_build.py`](blender_build.py) builds the same description as a thin plate standing
  on a dark disc, with a groove along each ridge, lit from straight above and photographed
  from straight above: [`snowflake_blender.png`](snowflake_blender.png).
- [`measure.py`](measure.py) reads the photograph and both builds the same way;
  [`fit.py`](fit.py) lays the half-arm on the photograph; [`report.py`](report.py) sets them
  side by side and writes [`docs/snowflake-measured.txt`](../../docs/snowflake-measured.txt).

```
python examples/snowflake/snowflake.py
python -m cellscene check examples/snowflake/snowflake.py
python examples/snowflake/blender_build.py --png examples/snowflake/snowflake_blender.png
python examples/snowflake/report.py --save docs/snowflake-measured.txt
python examples/snowflake/fit.py --check
```

## What kind each number is

| | |
|---|---|
| **Derived** | Six arms, 60 degrees between them and between an arm and its branches, 120-degree corners, each arm its own mirror image: what ice is. The tilt of a groove's sides in the Blender build, 59.9 degrees: the tilt at which a face lit from above reads as the ridge's grey. |
| **Documented** | Only that the print is "3.5 x 3" with no unit, and that there is no scale. |
| **Fitted** | The half-arm's twenty numbers: the middle plate, the rib and its spear-shaped tip, three branches and a twig (`fit.py`, from starting values read off by eye). Which way the arms point, the dark field's radius and where its centre is, and the greys of field, ice and card (`measure.py`). |
| **Invented** | That no arm is turned from its place and all are the same length. The dark lines down the middle of each piece: where they run, how wide, how dark. The plate's thickness. The frame. |

## How regular the real crystal is

Measured on the photograph, arm by arm (the report has the table): the six arms reach
0.98 to 1.03 of their average length and are turned -0.44 to +0.32 degrees from where six
equal arms would be. Each of the twelve half-arms differs from the average of the twelve on
between 16 and 27 % of the ice (mean 19.4 %). The crystal is six-fold to within half a degree
and a few per cent in its skeleton, and not in its detail.

## How close the description is

The described half-arm differs from the photograph's **average** half-arm on 17.4 % of the
ice. The least any single hard-edged shape could differ from that average is 16.7 %, because
the twelve half-arms disagree with each other. Against the twelve real half-arms one at a
time, which the fit never saw separately, it differs on 14 to 27 % (mean 20.0 %); they differ
from their own average by 19.4 % on the mean. So the description is of the average arm, and
is about as far from any real arm as the average is.

Along the arm, the share of ice at each distance differs from the photograph's by 0.034 on
the mean and by 0.28 at worst, at 0.35 of the arm, where the real crystal has small plates
and gaps that five straight pieces do not have. Across the arm, the width of ice within 12
degrees of the axis agrees to 0.01 arm lengths from 0.6 to 0.95 of the arm and is 0.023 too
wide at 0.5.

## How close the two builds are

Both are measured, not fitted. Against the description: the centre within 0.05 px of 1400,
the arms' direction within 0.001 degree, no arm turned by more than 0.01 degree, no half-arm
more than 0.6 % from its picture's average, and the three greys exact. The average half-arm
of each differs from the described one on 2.9 % of the ice, and the two builds from each
other on 0.2 %.

That 2.9 % is the measuring, not the builds. The arm reads 0.5 % short in both, because blur
rounds a pointed tip, and everything counted in arm lengths shifts with it; the same code
reads a plain drawing of the description, with known answers, 0.8 % short and 4.3 % off in
shape at a smaller size. The limits a build must meet are set above that and far below what
a real fault does: an arm turned by three degrees reads as turned by 2.8 and puts its two
halves 28 % from the average.

## What was not established

- **The crystal's size.** No magnification is on record. The scene's unit is the arm.
- **How the photograph was lit, and how the Blender build would have to be to match it.**
  Bentley's crystal was lit from behind, through the ice. The Blender scene sends no light
  through anything: it is a matt relief lit from the camera's side. It shares with the
  photograph where the ice is and that the ridges are dark, and nothing about how ice bends
  light.
- **The detail inside the ice.** The photograph shows ridges, ribs and bubbles in every piece.
  The description has one invented dark line per piece.
- **Whether the outline is all crystal.** The crystal's edge is read off a print, a quarter of
  the way from the field's grey to the crystal's. Nothing in the record says how the field came to
  be black or whether the outline was touched in making the print, and no negative was seen.
- **Any one arm.** The description is of the average of twelve half-arms. No arm of the real
  crystal is it.
- **The inner part.** Between 0.2 and 0.4 of the arm the real crystal has small rounded plates
  on short stalks. The description has one short branch there and misses them.
- **The field's shape.** It is described as a circle. On the print nine tenths of its edge lie
  within 0.04 arm lengths of one, and the print's top edge cuts it.

## Leads not followed

- The record's own page was not readable by an automated request (403); it may say more than
  the catalogue's copy, such as a magnification.
- Bentley and Humphreys' *Snow Crystals* (1931) reproduces his plates; whether No. 842 is in
  it, and with a magnification, was not looked for.
- The tip is read short by blur. A reading that follows the arm's taper to its point would
  remove most of the 2.9 %.
