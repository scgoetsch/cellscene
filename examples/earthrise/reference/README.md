# The photograph

`AS08-14-2383.jpg` is NASA photograph AS08-14-2383, "Earthrise": the Earth over the Moon's
horizon, taken from Apollo 8 on 24 December 1968.

| | |
|---|---|
| Source | NASA Image and Video Library, item `as08-14-2383`: <https://images.nasa.gov/details/as08-14-2383> |
| File | `as08-14-2383~orig.jpg` as served there on 2026-12-03, unchanged: 3000 x 3000 px, 494,374 bytes |
| SHA-256 | `4b1484e9bb55652e30a56c03c27141938885a09e4b3c0bcabb8841e1e94ed9d9` |
| Credit | NASA |

**It is not covered by this repository's MIT licence.** NASA's media usage guidelines
(<https://www.nasa.gov/nasa-brand-center/images-and-media/>, read on 2026-12-03) say that
"NASA content – images, audio, video, and media files used in the rendition of 3-dimensional
models, such as texture maps and polygon data in any format – generally are not subject to
copyright in the United States", that "NASA should be acknowledged as the source of the
material", and that it may be used "in a factual manner that does not imply endorsement".
It is kept here as the thing the scene is measured against. Nothing in this repository is
endorsed by NASA.

NASA's caption for it, in full, as given by the library's metadata:

> AS08-14-2383 (24 Dec. 1968) --- The rising Earth is about five degrees above the lunar
> horizon in this telephoto view taken from the Apollo 8 spacecraft near 110 degrees east
> longitude. The horizon, about 570 kilometers (350 statute miles) from the spacecraft, is near
> the eastern limb of the moon as viewed from Earth. Width of the view at the horizon is about
> 150 kilometers (95 statute miles). On Earth 240,000 statute miles away the sunset terminator
> crosses Africa. The crew took the photo around 10:40 a.m. Houston time on the morning of Dec.
> 24, and that would make it 15:40 GMT on the same day. The South Pole is in the white area near
> the left end of the terminator. North and South America are under the clouds.

Houston kept Central Standard Time, six hours behind Greenwich, so 10:40 a.m. there was 16:40
GMT, not 15:40. `scene.py` uses 16:39:39.8 UT; see "The time" below.

`measured.json` is what `measure.py` reads off the photograph: six numbers, and the Earth's
phase. The camera in `scene.py` is fitted to five of the six. The sixth, the Earth's radius, is
read 1.2 % too large in this copy, and the fit takes it from the film ("The Earth's edge",
below). The phase is not fitted to.

## The time

`scene.py` has the photograph at 16:39:39.8 UT on 24 December 1968. Read on 2026-12-03:

| | |
|---|---|
| The photograph on the mission's clock | NASA Scientific Visualization Studio, *Earthrise: The 45th Anniversary* (2013), <https://svs.gsfc.nasa.gov/4129>, which rebuilt these minutes from the flight's photographs and a model of the terrain: "The first frame corresponds to 10:37:19 a.m. Central Standard (Houston) Time, 16:37:19.0 Universal Time, and 75:46:19.0 Mission Elapsed Time", and the three photographs "correspond to frames 1092, 2814, and 3545 of the 1920 × 1080 frames, and to frames 2502, 4224, and 4955 of the 3840 × 2160 frames. The original photographs are AS08-13-2329, AS08-14-2383, and AS08-14-2384". The frames are thirty to the second and numbered from 1 (its file listing), and the smaller set starts "47 seconds (1410 frames) later". Frame 4224 is 140.8 seconds after the first: 75:48:39.8 on the clock |
| Where the clock started | *Apollo 8 Mission Report*, MSC-PA-R-69-1 (February 1969), <https://ntrs.nasa.gov/citations/19700033031>, page 2-1: "All times in this report are based on range zero, the integral second before lift-off. Range zero for this mission was 12:51:00 G.m.t." The launch vehicle's own report (MPR-SAT-FE-69-1, <https://ntrs.nasa.gov/citations/19690015314>, section 2.1) has the same: range zero "is 7:51:00 Eastern Standard Time (EST) (12:51:00 Universal Time [UT])" |
| The same, elsewhere | The Apollo Flight Journal, <https://apollojournals.org/afj/ap08fj/16day4_orbit4.html>: "The first of two colour images of the Earthrise is taken at 075:48:39" |

12:51:00 on the 21st and 75:48:39.8 make 16:39:39.8 on the 24th, the Universal Time NASA's page
gives its own frames. That time is a reconstruction made in 2013 from the photographs and the
spacecraft's roll. No clock was read when the shutter opened.

NASA's earlier page, <https://svs.gsfc.nasa.gov/3936> (2012), is where `report.py` has the
spacecraft's position from: "110 km (68 miles, 60 nautical miles) above the surface of the Moon
at 11.2°S 113.8°E when the Earthrise photograph was taken". It shows "a two-minute interval
centered on 16:39:06 UT" and does not say what time it took the photograph to be.

## The sky

`sky.py` works out where the Sun, the Earth and the Moon were from the time alone.

| | |
|---|---|
| The Moon | The principal periodic terms of the ELP-2000/82 lunar theory (M. Chapront-Touzé and J. Chapront) as tabulated by J. Meeus, *Astronomical Algorithms*, 2nd edition, chapter 47, with the worked example given there: 1992 April 12 at 0h, longitude 133.162655, latitude -3.229126, distance 368409.7 km. The 120 rows in `sky.py` were compared, row for row, with a second copy of the table (PyMeeus, `Moon.py`) |
| Uniform time less UT | NASA's polynomial expressions, <https://eclipse.gsfc.nasa.gov/SEcat5/deltatpoly.html> (F. Espenak and J. Meeus) |
| What it is checked against | JPL Horizons, <https://ssd.jpl.nasa.gov/horizons/>, ephemeris DE441, on 2026-12-03; `tests/test_earthrise.py` has the values and the settings they were asked for with |

At the photograph's time the two centres were 378,136.3 km apart by JPL and 378,130.8 by
`sky.py`. An observer table from Horizons gives a "range" of 378,171.4 km for the same moment:
that is the path the light took, with the Earth moving 30 km a second while the light was on
its way. The first version of `sky.py`, four terms from the Astronomical Almanac's low-precision
formula, had 377,488 km.

## The lens and the film

`scene.py` takes neither from the record: the camera's field of view is fitted. They are here
to hold the fit against (`report.py`, section 4).

| | |
|---|---|
| The lens, by name | NASA SP-201, *Analysis of Apollo 8 Photography and Visual Observations* (1969), <https://ntrs.nasa.gov/citations/19700005062>. Table A-IV, "Apollo 8 Magazine B, SO-368 Film", has against frame 2383: "Earth above hor, good 250-mm". Page 108: "No specific tolerance information is available for the Sonnar f/5.6, 250-mm lens", which "has a field of view of 12.5° side and 17.6° diagonal". For the 80-mm lens the same pages give a "Calibrated focal length (CFL), 79.9 ±0.8" |
| What NASA measured of it | The same. Page 65: stellar calibrations were made of six combinations, among them "Camera 1024 with 250-mm lens and magazine B", this photograph's magazine, "with the standard error of the plate residuals at the star images ranging from 10µ to 14µ". The focal length they found is not in the report. Page 77: "the CFL of the 250-mm lens may differ very greatly from its designed value". Page 123, on an optical bench with "250-mm lens no. 11": "Assuming a nominal focal length without a filter ... The 250-mm lens focuses at 250.22 mm in the blue and 249.62 mm in the red". That is how far the focus moves with colour, about a focal length that is assumed. An earlier version of this page gave it as a measurement of the focal length; it is not one. The page goes on: the lens "is obviously a poor achromat" |
| The lens, by its maker | Carl Zeiss's data sheets for the Sonnar f/5.6 250 mm for Hasselblad, read on 2026-12-03 in the Internet Archive's copies (Zeiss's own addresses for them answer "not found"). The C T* lens, Cat. No. 101026: "Number of lens elements: 4", "Number of components: 3", "Focal length: 248.4 mm" (<https://web.archive.org/web/20240618161502id_/https://www.zeiss.es/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-c/en/datasheet-zeiss-sonnar-56250-en.pdf>, sha256 `8fc09f485f3d617838eebf462c2da3c6ea1671ca7d5c17a85fef6a7071fd5c31`; in German, "Brennweite: 248,4 mm", <https://web.archive.org/web/20250913081450id_/https://www.zeiss.de/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-c/de/datasheet-zeiss-sonnar-56250-de.pdf>, sha256 `a209dbbd0f5e15f1d3b17e6222cd4cd53ac49d6aa5573d605a094dd28f3ec6be`). The later CF lens, Cat. No. 101115, has the same 248.4 mm (<https://web.archive.org/web/20250811180644id_/https://www.zeiss.com/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-cf/en/datasheet-zeiss-sonnar-56250-en.pdf>, sha256 `220a4ed6c2022238c500b091feca8860f8a665ee3bd6b8d4bc900d5722dec32e`). The CFi sheet prints "243.4 mm", a misprint by its own figures: its principal plane H' is "128.5 mm in front of the last lens vertex" and its "Back focal distance 120.0 mm", which make 248.5 (<https://web.archive.org/web/20250808135048id_/https://www.zeiss.com/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-cfi-cfe/en/datasheet-zeiss-sonnar-56250-cfi-en.pdf>, sha256 `32b117b6bf606153378fb94f8c616b718a23c7230c5bdfdeaebebe18f05494f8`). All of these sheets are later than the lens that flew in 1968. That its design is the one they describe is assumed here, not checked, and none of them is a measurement of that lens |
| The frame | The same, page 65: "The photography was exposed on 70-mm film, resulting in a format size of 55 by 55 mm" |
| The film strip | The raw scan of this frame made for NASA's Johnson Space Center and Arizona State University, <https://tothemoon.im-ldi.com/data_a70/AS08/raw/AS08-14-2383.tif> (1.36 GB): 14161 x 16021 px and, by its own header, 2019.64 px per cm across the film and 2019.72 along it. The archive says its raw scans "are in the public domain". `frame.py` reads the quarter-size copy beside it, <https://tothemoon.im-ldi.com/data_a70/AS08/extra/AS08-14-2383.med.png> (11,812,205 bytes, sha256 `d219b408f0df326f222d6ea86a2934dbfb5f6ce780b3afa79624a0153eac6d95` on 2026-12-03). Neither is kept here |
| The perforations | SMPTE ST 119:2011, <https://pub.smpte.org/doc/st119/20111003-pub/st0119-2011.pdf>, a standard for 70-mm motion-picture film: "Perforation pitch 0.1870 ± 0.0004" in, 4.75 ± 0.01 mm, and over "100 consecutive perforation pitches" 474.98 ± 0.38 mm. Of the stock still cameras used it says only that its perforations "have the same size and pitch as those described by ISO 14546, type II"; ISO 14546 itself was not read. The scan has them 4.7496 and 4.7497 mm apart, so the scan's header and the standard agree to 0.004 %, where the standard allows the film 0.08 % over a hundred holes and film shrinks with age besides. By the "200 pixels/mm (5 microns)" the archive's pages give for its scanner, they would be 4.796 mm apart, 1 % out |

`frame.json` is what `frame.py` measures on that scan: the frame is 55.36 mm along the film,
and NASA's copy shows 99.6 % of it, 55.14 mm. The frame's other side, across the film, ends
in black sky against black film and was not measured.

## The Earth's edge

`limb.json` is what `limb.py` measures on the raw scan itself, 16 bits to the colour. The scan
is an uncompressed TIFF with one row to a strip and its first row at byte 128,513, so rows 6100
to 8449 are bytes 518,421,113 to 718,091,212 of the file: 199,670,100 bytes, sha256
`cad83f0e9f66920e8b6c202787c871a419df5258ecfc5515d33e3fe3f4aadcf7` on 2026-12-03. They are not
kept here; `limb.py` says how to fetch them.

On those rows the Earth's edge, read where the scan is half way from the sky's value to the
disc's, is a circle of radius 845.8 px, 4.188 mm, to within 0.6 px along the sunward arc. The
scan falls from 90 to 10 % of the disc's value over 6 px. Beyond that is a faint glow: the scan
is still at 2 % of the disc 7 px out and at 1 % 12 px out. NASA's copy, read at level 40 of
255 as `measure.py` reads it, has the edge 10 px out, 1.2 % of the radius, where the scan is at
1.2 % of the disc. So the fit is made to the film's radius and not the copy's.

| | |
|---|---|
| The air | *Apollo 8 Mission Report* (as above), pages 6-41 and 6-42, of the sextant sightings on the Earth's horizon made for navigation on the way out: "The initial sets of earth sightings made between 40 and 50 thousand n. mi. from the earth were used to establish and verify the altitude of the visible horizon threshold. As a result, the onboard computer correction factor for horizon altitude was changed from 32.8 to 18.2 kilometers." That is where a man at a sextant put the horizon. Where this film puts it was not found |
| The Earth's figure | EPSG Geodetic Parameter Registry, ellipsoid 7030, "WGS 84", <https://apps.epsg.org/api/v1/Ellipsoid/7030/> on 2026-12-03: semi-major axis 6378137.0 m, inverse flattening 298.257223563, which make the polar radius 6356.752 km |

`scene.py` draws the Earth as a sphere of 6371 km and says what that leaves out of the circle
fitted to the sunward arc: the flattening -0.27 %, 18.2 km of air +0.29 %, together +0.02 %.

What is not established:

- **What the film did with the light.** The edge is read at half the scan's value. Whether
  that is half the light depends on the film's response and the scanner's, and neither is known
  here. Read a quarter or three quarters of the way, the radius moves by 0.2 % either way.
- **The scan's scale across the film.** Its header gives 2019.64 px per cm across and 2019.72
  along. The perforations check the second; nothing here checks the first, and the Earth's own
  shape, an ellipse by 0.3 %, would hide a difference of that size.
- **The air, on the film.** The blue edge reads 2.2 px (17 km) outside the red, which is the
  way air would have it. But the blue is at the scan's ceiling on half the edge, the lens "is
  obviously a poor achromat" (SP-201, above), and the Moon's edge in the same rows, which has
  no air, puts red 1.6 px from green. The Moon's edge is no sharper than the Earth's either.

## The coastlines

`../land.json` is Natural Earth's 1:110m land polygons, which are in the public domain
(<https://www.naturalearthdata.com/about/terms-of-use/>); the file itself says which version.
