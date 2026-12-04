# cellscene

[![tests](https://github.com/scgoetsch/cellscene/actions/workflows/tests.yml/badge.svg)](https://github.com/scgoetsch/cellscene/actions/workflows/tests.yml)

Describe a cell-biology schematic as objects placed by rule, and get a layered SVG that opens in
a drawing program with every lipid, protein, label and arrow still an object you can move.

![two cells, one pushing a finger into the other](docs/img/protrusion.full.png)

The picture above is [`examples/protrusion.py`](examples/protrusion.py): 37 lines of code, most
of them names. Nothing in it is drawn at a typed coordinate except a handful of anchor points.
The 616 lipids are spaced along their own membrane by rule, the second membrane is the first one
moved sideways, the filaments are scattered inside a polygon, and every gradient is worked out
from the same two lamps.

It needs Python 3.9 or later and nothing else. A renderer is needed only to look at the result.

The same approach reaches past cells. [Further down](#one-description-two-builders-earthrise),
one description of the Apollo 8 Earthrise photograph is built twice, as an SVG by this package
and as a ray-traced scene by Blender, and both are measured against the photograph.

## Why

A membrane schematic written as SVG by hand, or by a program emitting coordinates, goes wrong in
ways nobody can see in the source: lipids bunch on the inside of a bend, a label runs out of its
protein, a highlight sits on the wrong side of one shape. And a rendered picture, from a 3D
program, cannot be edited afterwards.

This takes the approach a 3D scene takes, and writes vector shapes instead of pixels:

- **Objects, not strokes.** You say "a membrane along this path", "a protein here, this big".
  The kit places the parts.
- **One light.** Spheres, ovals at any angle and rods at any angle are shaded from the same two
  lamps, so they agree about where the light is.
- **Depth.** Everything carries a depth and is written back to front.
- **The file is checked, not trusted.** The checks read the written SVG back and count, measure
  and compare. Each check has a test that breaks the kit on purpose and requires that check to fail.

## Start

```sh
git clone https://github.com/scgoetsch/cellscene
cd cellscene
python -m cellscene build examples/first_scene.py -o first_scene.svg
python -m cellscene check examples/first_scene.py
```

Or install it (it is not on PyPI): `pip install git+https://github.com/scgoetsch/cellscene`.

A scene is a Python file with one function, `stage(instances=True)`, that returns a populated
`Stage`. This is all of [`examples/first_scene.py`](examples/first_scene.py):

```python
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
```

![the scene above](docs/img/first_scene.full.png)

## What you can place

| Call | What it draws |
|---|---|
| `st.membrane(name, knots, side, rows)` | one bilayer along a path, its extra rows stepping to one side |
| `st.membrane_pair(tag, a_knots, b_knots)` | two bilayers facing each other, and the gap between them |
| `st.vesicle(name, at, radius_px, rows)` | a closed round bilayer and its lumen |
| `st.region(name, outline, colour)` | a flat field behind everything; `st.edge(membrane)` gives the line where it should stop |
| `st.protein(name, colour, label, at, long_px, short_px, angle, box)` | a glossy oval or rounded box with its label fitted inside |
| `st.text(name, words, at, size)` | a caption: live text, optionally with a halo |
| `st.arrow(name, points, colour, dotted, both)` and `st.arc_arrow(...)` | a stroke through points with a head on its end |
| `st.rods(name, segments, radius, key)` | straight glossy filaments |
| `st.network(polygon, n, lengths, seed)` | end points for a loose mesh of filaments that keeps clear of membranes; hand it to `rods` |
| `st.sheath(name, path, offset)` | crossed filaments riding along a membrane |
| `st.block_arrow(name, outline, colour, pale_at, deep_at)` | a flat shaded slab |
| `st.panel(name, box)`, `st.frame(name, box)` | a key panel; a hairline rectangle |

Paths come from `turtle(heading, steps, anchor_step, anchor_at)`, a walk of lines and arcs joined
tangent to tangent; `offset_steps(steps, d)` is the same walk a fixed distance to its right;
`circle_knots(centre, radius)` is a closed circle; `knots_from_segments(...)` takes Bezier
segments you already have. Colours are names (`python -m cellscene palette` lists them),
`'#rrggbb'`, or for a body your own `(colour, pale tint, label ink)`. A name that is not known is
an error, not a black shape.

Everything else that decides the look (colours, lipid proportions, the lamps, the font, the layer
names) is a field of `Style`: `Stage(view, name, Style(spacing=0.6, background="#ffffff"))`.

[`examples/vesicles.py`](examples/vesicles.py) and [`examples/swatches.py`](examples/swatches.py)
use the calls the first two examples do not.

![one membrane, two vesicles, a filament track and a key](docs/img/vesicles.full.png)
![the palette, the arrows, filaments and membranes](docs/img/swatches.full.png)

### Flat shapes, placed instances and a camera

For a scene that is not membranes, four more calls and a camera:

| Call | What it does |
|---|---|
| `st.shape(name, loops, fill, opacity, within)` | a flat filled shape from closed loops of page points; a loop inside another cuts a hole |
| `st.gradient(name, stops, line or circle)` | a colour ramp to fill a shape or a symbol with |
| `st.symbol(key, xml)` and `st.place(name, key, where, within)` | something drawn once and placed many times, each time by a matrix and an opacity |
| `Camera(position, right, up, forward, focal, box)` | a pinhole camera: `project(point)`, and `affine(point, ex, ey)`, the matrix that lays a flat instance somewhere in three dimensions |
| `sphere_outline`, `shade_region`, `ring_on_sphere` (in `cellscene.view3d`) | a sphere's edge under perspective; the part of its face where the light stands lower than a given height; a ring drawn on it, carried along its edge where it passes behind |

`within` names the shape something is drawn on, and the checks hold it inside that shape.

### Conventions

- Positions and lengths ending in `_px` are **page pixels**, y down. Sizes of lipids, rods and
  type are in **scene units**; the `View` says how many page pixels one unit is.
- A walk's heading is 0 to the right and 90 **down** the page, and a positive arc turns
  **clockwise** as you look at it.
- The angle of a body, a label, a caption and an arc arrow is **anticlockwise** as you look at it.
- A membrane's `side` is +1 for the left of its path's direction as you look at it, -1 for the right.
- A membrane's further rows step toward the gap, so two facing membranes with many rows need
  more room between them. When any row of one meets any row of the other, the check says so.
- The same scene file writes the same bytes every time: everything random takes a seed.

## What is in the file

- Five top-level groups, back to front: `Background`, `Filaments`, `Membranes`, `Proteins`,
  `Annotations`. Every object is a named group inside one of them.
- A lipid is two `<use>` references to one head and one pair of tails per row, so a figure with
  several hundred lipids stays small and a drawing program can treat them as symbols.
  `--no-instances` writes each one out in full for a program that mishandles `<use>`; the examples
  come out 1.7 to 2.3 times the size.
- A label is live `<text>`, grouped with its protein so the two move together, unless something
  nearer would cover it: then it is lifted to the top layer.
- Arrows are strokes with a separate head. Shading is gradients only: no filters, masks, clip
  paths or embedded images.
- Type is Liberation Sans Bold, named in the file with Arial and Helvetica as fallbacks. The font
  is bundled so that a label is measured the same on every machine, but it is not embedded in the
  SVG: a machine without it shows a fallback, and the labels will set a little differently.

## Checks

`python -m cellscene check SCENE.py` reads the written SVG back. A scene gets the checks that
apply to what it contains, up to sixteen:

1. the same input writes the same bytes twice
2. every id is used once
3. every instance and gradient reference resolves
4. nothing but shapes, gradients, instances and live text
5. the top-level groups are the five layers, in order
6. every membrane holds as many lipids as its length and bends call for (the expected number is
   worked out a second way, from the path's length and total turning, without placing a lipid)
7. a lipid is one reused head and one reused tail pair that only turns: no scaling, no skew
8. no two heads of a row overlap, bends included
9. facing membranes never touch, in any row
10. every label lies inside its own body, measured on the font file
11. a label is grouped with its body unless something nearer would cover it
12. no label is covered by a body or an arrow written after it
13. all text is inside the frame
14. every label and caption is live text with its words intact
15. arrows are strokes with a head on the curve's end; dotted ones are dashed, double ones have two heads
16. with instances off, every lipid is written out as its own head and tails

A scene of flat shapes and placed instances gets four more in place of the membrane and label
checks:

- a shape drawn on another stays inside it
- every placed instance is in the file, of its symbol, where the scene put it
- nothing placed on a shape reaches outside it
- with instances off, every placed instance is written out in full

**What the checks cannot know is what you meant.** Nothing in a scene says that a protein should
clear a membrane or that an arrow should end on its target. A scene can pass all sixteen and be
laid out wrong, so look at it:

```sh
python -m cellscene look first_scene.svg --out look --tiles 2x2     # overview and four close-ups
python -m cellscene look first_scene.svg --out look --crop 300,150,300,250 --grid
```

`look` needs a renderer: the `rsvg-convert` program (librsvg), or `pip install cairosvg`. With
neither it exits 2 and says so. `--grid` overlays page-pixel coordinates, so a place in the
picture can be named in the scene file.

## One description, two builders: Earthrise

![NASA's photograph, the SVG and the Blender render](docs/img/earthrise.three.png)

Left: NASA photograph AS08-14-2383, the Earth over the Moon's horizon, taken from Apollo 8 on
24 December 1968. Middle: an SVG written by this package. Right: a Blender render. The middle
and the right are built from one file,
[`examples/earthrise/scene.py`](examples/earthrise/scene.py), which draws nothing. It says where
the Sun, the Earth, the Moon and the camera were, and every number in it is one of four kinds:

- **Derived** from the date and time: where the Sun and the Moon were and how the Earth and the
  Moon were turned ([`sky.py`](examples/earthrise/sky.py): the principal terms of the lunar
  theory; at eight dates from 1910 to 2024 a test holds the Moon within 0.003 degrees and 10 km
  of the JPL Horizons ephemeris).
- **Documented**: the time, 16:39:39.8 UT, from NASA's reconstruction of those minutes and the
  mission's clock, and the height of the orbit.
- **Fitted**: six numbers, to six measurements of the photograph
  ([`measure.py`](examples/earthrise/measure.py), [`limb.py`](examples/earthrise/limb.py),
  [`fit.py`](examples/earthrise/fit.py)): where the spacecraft was, where the camera pointed
  and how it was rolled, and its field of view.
- **Invented**: the lunar terrain and the weather. The real ones are in no data used here, so
  the craters and clouds are of the right general kind and in no particular place.

[`earthrise.py`](examples/earthrise/earthrise.py) draws that description flat;
[`blender_build.py`](examples/earthrise/blender_build.py) builds it at its true sizes and
distances and lets Blender light it. Neither takes anything from the other.

![the Earth in each](docs/img/earthrise.earth.png)

Six unknowns fitted to six measurements prove nothing, so the test is what the fit was not
given ([the full report](docs/earthrise-measured.txt), written by
[`report.py`](examples/earthrise/report.py)):

| | |
|---|---|
| Where the spacecraft was | Fitted from the photograph alone: 113.9 E, 11.1 S. NASA, from the flight's tracking: 113.8 E, 11.2 S. That is 4 km apart on the ground. Read at other brightness levels the photograph's sunlit side gives 10.0 to 11.7 S, so it pins the latitude to about a degree and the closeness of the match is partly luck. NASA's page does not say what moment it took the photograph to be; the spacecraft crossed a degree of longitude every 20 seconds |
| The Earth's phase | From the date alone, 0.700 of the disc is sunlit. The photograph reads 0.677, the SVG 0.691, the Blender render 0.690: a picture reads less than the geometry, because light fades toward a terminator |
| NASA's caption | "The sunset terminator crosses Africa", "the South Pole is ... near the left end of the terminator", the Americas sunlit: all three follow from the description. Its "about five degrees above the lunar horizon" does not: the Earth's centre is 3.3 degrees up |
| The lens | On the film the Earth's radius is 4.188 mm (the 16-bit scan of the strip, its pixel size checked on the film's own perforations). The Earth is 6371 km in radius and was 378,654 km away, so the lens was 248.8 mm, and NASA's copy, 55.14 mm of film wide, takes in 12.65 degrees. Zeiss's data sheet for this design gives 248.4 mm, 12.67 degrees: the fit is 0.2 % under. NASA's index of the film names the lens "250-mm", 12.59 degrees: 0.5 % over. Neither is a measurement of the lens that flew. Read a quarter or three quarters of the way down the Earth's edge instead of half, or with the circle fitted to another arc of it, the lens is 248.3 to 249.3 mm. NASA calibrated this lens on the stars and did not print the result; it was not found. Its calibrations of two other lenses of the design, for Apollo 15, have 249.414 and 249.650 mm, balanced across the frame, and 247.07 and 247.38 mm at the frame's centre, which is where the Earth is: with the camera bent as they bend, the fit is 0.5 and 0.6 % over those |
| The two builds | Measured the way the photograph was, both put the Earth's centre, its radius and the horizon within 0.0006 of the frame's width of where the description says (under a pixel at 1500 px), the horizon's tilt within 0.05 degrees and the Sun's direction within 0.2 |
| The two cameras | Blender's own camera and this package's put 70 points within 0.01 px of each other on a 1500 px frame |

The measuring is tested too, on pictures drawn for the purpose whose answers are known
([`frame.py`](examples/earthrise/frame.py) lays NASA's copy on a scan of the film;
[`limb.py`](examples/earthrise/limb.py) reads the Earth's edge on that scan, and finds a drawn
Earth's radius to a twentieth of a pixel whatever glow is put round it). Those tests found two
mistakes before the numbers were used: the horizon was read up to a pixel low, which moved the
answer by 0.1 %, and rays that met the Earth's terminator before its edge shrank the Earth
by 1 %.

Two things the description takes from outside were then checked at their sources, and both
moved. The time: NASA's caption says "around 10:40 a.m. Houston time"; NASA's reconstruction
of the flight has the shutter at 16:39:39.8 UT, twenty seconds before that. The Moon's distance:
the four-term series first used here had the Moon 648 km too near, 0.17 %, so the Earth was
drawn 0.17 % too large and the fitted field of view came out 0.17 % too wide. The series now
used is within 6 km. Corrected, the fit moved from 12.52 to 12.50 degrees: away from the
12.59 that a 250 mm lens makes, not toward it. The check had a trap of its own. An ephemeris table's "range" to the Moon
is the path the light took, and the Earth moves 30 km a second while the light is on its way:
at this moment that path was 35 km longer than the distance between the two centres. The test
takes the distance from a vector with no corrections
([sources](examples/earthrise/reference/README.md)).

A third check began as a guess. The fit stood 0.7 % under a 250 mm lens, and the edge a picture
shows is the Earth's air, not its ground: would that account for it? The size of the guess
held. This flight's own sextant sightings put "the altitude of the visible horizon threshold"
at 18.2 km, which is 0.29 % of the Earth's radius. But the Earth is also flattened, the
measuring fits a circle to the sunward arc of an ellipse, and that takes 0.27 % off. The two
cancel, and the description keeps its sphere. The 0.7 % came apart instead, into two mistakes.
NASA's copy is an 8-bit picture made to be looked at: where it passes level 40 of 255, the
scan of the film is at about a hundredth of the disc's value, and the film has a faint glow of
that strength round the Earth. The copy had been read 1.2 % outside the edge, in the glow. A render has no glow, so
the same level was the edge in one picture and the glow in the other: "measured the same way"
was not the same measurement. The Earth's radius is now read on the 16-bit scan of the film,
half way down its edge, and the fit has 12.65 degrees. And "250 mm" is the lens's name; the
maker's data sheet has 248.4 mm. The film cannot show the air directly
either: blue reads larger than red, as air would have it, but the Moon's edge in the same rows
of the scan, which has no air, puts the colours as far apart.

A fourth check went looking for a measurement of the lens itself. NASA's report says the lens
was calibrated on the stars with this photograph's magazine, and does not give the result. It
was not found ([where it was looked for](examples/earthrise/reference/README.md)). What turned
up is a calibration of two other lenses of the design, made for the same laboratory for Apollo
15, and it changes what "the focal length" of this lens means. Their calibrated focal lengths are
249.414 and 249.650 mm. But a calibrated focal length is balanced against the lens's distortion
across the whole frame, and this design stretches the picture toward its corners, by 1.15 and
1.11 % at 38 mm from the centre (the maker's sheet has 1.07 %). At the centre of the frame those
two lenses are 247.07 and 247.38 mm: 0.9 % shorter. The description's camera is a pinhole and
bends nothing, and the Earth is 4 mm from the middle of the frame, so the fit reads the
centre. With the camera bent as those lenses bend, the fit has 248.6 mm there, and puts the
spacecraft 0.6 km from where the pinhole has it. That is 0.5 and 0.6 % over the two sister
lenses and 0.1 % over the maker's sheet: the lens that flew in 1968 was not quite those two, or
something is still unaccounted for. Where the lens was focused is not on record, and set
nearer than infinity it is longer. One sentence of the account above is withdrawn. NASA's
report was quoted here as saying that this lens's calibrated focal length "may differ very
greatly from its designed value". That was one author's guess at why two photographs would not
make a stereo model, offered beside two others, and the sister lenses calibrate within 0.3 % of
250 mm. Of his guesses the one they bear out is the second: "the lens may cause large
distortions".

The SVG holds no image, filter, mask or clipping path. The Earth's falling light is a stack of
20 black shapes, each the part of the face where the Sun stands lower than some height; each
cloud, crater and patch of ground is an instance of one symbol, laid on its surface by the
camera: 2,507 clouds, 449 craters, 185 patches.

Building it found three things, each in a different way:

- **A check.** A layer and a group of instances were both named `Craters`; "every id is used
  once" failed on the first build.
- **The renderer comparison.** cairosvg ignores `opacity` written on an instance, which is valid
  SVG and which librsvg honours, so every faint crater and patch came out at full strength in
  one renderer only. `st.place` now writes a group round a faint instance, and a check refuses
  the other form. After that the two renderers agree on this scene to 3 levels of 255 at the
  worst pixel ([output](docs/earthrise-renderers.txt)).
- **Looking.** The craters first read as plates lying on the ground, not hollows: a hard dark
  edge on the near side. No check could know that. They are now two soft blobs, a lit far wall
  and a dim near one, as the Blender render shows them.

```sh
python -m cellscene build examples/earthrise/earthrise.py -o earthrise.svg
python examples/earthrise/blender_build.py --png earthrise_blender.png   # needs bpy, numpy, Pillow
python examples/earthrise/report.py                                       # needs Pillow and a renderer
python examples/earthrise/frame.py STRIP.png                              # needs numpy, Pillow and a scan it names
python examples/earthrise/limb.py ROWS                                    # needs numpy, Pillow and 200 MB of a scan
```

The photograph is NASA's and is not under this repository's licence; see
[examples/earthrise/reference/README.md](examples/earthrise/reference/README.md).

## More photographs as scenes

Each example has an editable SVG, a Blender builder, a reference image or download record,
source and rights notes, and a measurement report. These are geometric illustrations, not
photorealistic reproductions or unique reconstructions of the original cameras.

- [Cassini's Saturn mosaic](examples/saturn/README.md): an oblate globe, ring geometry, and mutual shadows. The source photo is downloaded separately.
- [Ansel Adams's Tetons and Snake River](examples/tetons/README.md): a DEM-derived ridge above a graphic foreground.
- [First flight of the Wright Flyer](examples/flyer/README.md): a projected airframe calibrated to features in the print. The held-out droop test did not reproduce the documented value.
- [Bentley's snow crystal No. 842](examples/snowflake/README.md): one half-arm instanced twelve times, as an editable SVG and a Blender relief.
- [Muybridge's Horse in Motion](examples/horse/README.md): all twelve poses from one articulated figure, with an explicitly invented depth ordering.

Build each SVG with `python -m cellscene build examples/NAME/NAME.py -o NAME.svg`.
Each example's `blender_build.py` can save a `.blend` and render a PNG, and the links give the
exact commands to check the outputs. Local Blender validation used Blender 4.5.3 LTS (`bpy`),
Python 3.11, and measured the renders separately from the SVGs.

## Two renderers, measured

`python -m cellscene renderers SCENE.py` draws a scene with cairosvg and with librsvg and compares
them. On the four examples, with cairosvg 2.8.2 and librsvg 2.62.4 on 2026-12-03
([the full output](docs/renderers-measured.txt)):

| | |
|---|---|
| Shapes, with the type taken out | at most 0.0004 % of pixels more than 8 of 255 levels apart; worst pixel 15; worst 16-px tile 2.4 % |
| Instances against lipids written out | the same picture in both renderers, to the pixel |
| Type in librsvg, 45 pieces | centre within 0.07 page px of where the kit records it; width within 0.20 px once the font's kerning is taken off |
| Type in cairosvg, 45 pieces | centre up to 0.93 px off; width up to 0.88 px off |
| Kerning | narrows 6 of the 45 pieces; the most is 'Tether A', 3.56 px, 2.8 % of its width |
| Page size at 600 px per inch | librsvg makes three of the four pages one pixel larger in one direction |

Two things follow. **cairosvg is not the reference for type**: it centres a word's ink on its
anchor where SVG centres its advance width, and it does not kern, so use librsvg to judge where a
label sits. And **the kit measures type without kerning**, so a kerned label is slightly narrower
than the box the checks hold it to; the error is on the safe side.

Both renderers rasterise with cairo. The comparison is of two readings of the SVG (transforms,
gradients, `<use>`, strokes, text layout), not of two rasterisers.

### Where the files have been opened

| Program | |
|---|---|
| cairosvg 2.8.2 | measured, above |
| librsvg 2.62.4 | measured, above |
| librsvg 2.58.4 | measured the same way: the same numbers |
| cairosvg 2.9.1 with librsvg 2.58.0 (Ubuntu 24.04, the CI machine) | measured on every push; on 2026-12-03, the same numbers |
| Adobe Illustrator | files written by this code were opened by the author and reported to work; the version was not recorded and nothing was measured |
| A web browser | the same; and on 2026-12-04 the author opened `examples/earthrise/earthrise.svg` in a browser and reported that it works. Which browser and which version were not recorded, and nothing was measured |
| Inkscape, Affinity Designer, a print or CMYK workflow | not tested |

The Illustrator report and the first browser report are of an earlier set of scenes, not of the
examples here. There is no report of the Earthrise file in Illustrator.

## Tests

```sh
python -m unittest discover -s tests
```

156 tests discovered in a standard-library environment; the 35 that need a renderer, Pillow, numpy, Blender or
a scan that is not kept here skip without them, and with `CELLSCENE_REQUIRE_RENDERERS=1` a
missing renderer, Pillow or numpy is a failure instead. Among them:

- **17 deliberate faults against the checks**: lipids spaced too tightly, two membranes whose
  fifth rows meet, a label moved out of its body, a word changed in the file, a filter slipped in,
  six lipids missing from a vesicle, dice that ignore their seed, and so on. Each must fail the
  one check meant to catch it.
- **6 deliberate faults against the renderer comparison**: one lipid a pixel to the right, one
  gradient 12 levels lighter, one protein half a pixel wider, one lipid missing from the
  written-out build, one label a pixel to the right, all type 3 % larger.
- **5 deliberate faults against the Earthrise scene**: a cloud reaching past the Earth's edge,
  coastlines on a sphere 6 % too large, the shading bands in the wrong order, a layer and a group
  with one name, a cloud missing from the file.
- The Sun, the Moon and the turn of each body against the JPL Horizons ephemeris at four dates.
- The committed example SVGs are what their scene files write, byte for byte.

## Limits

- It is not a renderer: no cast shadows, reflections or textures. Mottling on a body is a few
  soft discs.
- The SVG kit has no general mesh renderer or depth buffer. Example geometry can project its own
  surfaces or contours; the companion Blender builders handle mesh occlusion where needed.
- The parts are the ones listed above. A new kind of object means writing a new method.
- One font at a time, TrueType outlines only, one weight.
- A label is fitted inside its body by shrinking it; a label too long for its body comes out small.
- Pictures are checked for consistency, not for biology. The examples are toy layouts with
  placeholder names.
- Version 0.3: names and defaults may change.

## Where it came from

The placement rules were first written for a kit that builds the same scenes in Blender, and
this code was made to draw the same scene description as vector shapes. That comparison is not
part of this repository.

## Licence

The code is MIT; see [LICENSE](LICENSE). The bundled font, Liberation Sans Bold 2.1.5, is not
covered by that licence: it is under the SIL Open Font License 1.1; see
[cellscene/fonts/LICENSE-OFL.txt](cellscene/fonts/LICENSE-OFL.txt).
The photographs and terrain-derived data are not covered by the code licence. Each photo example's
`reference/README.md` gives the specific source, rights statement, and credit. For Earthrise's
NASA photograph and Natural Earth coastlines, see [its reference notes](examples/earthrise/reference/README.md).
