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
| What NASA measured of it | The same. Page 65: stellar calibrations were made of six combinations, among them "Camera 1024 with 250-mm lens and magazine B", this photograph's magazine, "with the standard error of the plate residuals at the star images ranging from 10µ to 14µ". The focal length they found is not in the report. Page 104 lists what flew: "Two 70-mm Hasselblad electric cameras", "One 250-mm lens", "Two 80-mm lenses". So the lens calibrated with magazine B is this photograph's lens, whichever of the two cameras took the frame. Pages 68 and 77 (S. S. C. Wu) are not measurements. A stereo model from two photographs taken with this lens "would not converge", and "This phenomenon has several possible causes. First, the actual lens focal length is possibly different from the designed 250-mm lens. Second, the lens may cause large distortions. Third, the photographs were taken when the Apollo 8 spacecraft was not in lunar orbit"; page 77 repeats the first, "This may mean that the CFL of the 250-mm lens may differ very greatly from its designed value", having had calibration data "for only the 80-mm lens". An earlier version of this page and of the README quoted that sentence as if the report asserted it. Page 123, on an optical bench with "250-mm lens no. 11": "Assuming a nominal focal length without a filter ... The 250-mm lens focuses at 250.22 mm in the blue and 249.62 mm in the red". That is how far the focus moves with colour, about a focal length that is assumed. An earlier version of this page gave it as a measurement of the focal length; it is not one. The page goes on: the lens "is obviously a poor achromat" |
| The lens, by its maker | Carl Zeiss's data sheets for the Sonnar f/5.6 250 mm for Hasselblad, read on 2026-12-03 in the Internet Archive's copies (Zeiss's own addresses for them answer "not found"). The C T* lens, Cat. No. 101026: "Number of lens elements: 4", "Number of components: 3", "Focal length: 248.4 mm" (<https://web.archive.org/web/20240618161502id_/https://www.zeiss.es/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-c/en/datasheet-zeiss-sonnar-56250-en.pdf>, sha256 `8fc09f485f3d617838eebf462c2da3c6ea1671ca7d5c17a85fef6a7071fd5c31`; in German, "Brennweite: 248,4 mm", <https://web.archive.org/web/20250913081450id_/https://www.zeiss.de/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-c/de/datasheet-zeiss-sonnar-56250-de.pdf>, sha256 `a209dbbd0f5e15f1d3b17e6222cd4cd53ac49d6aa5573d605a094dd28f3ec6be`). The later CF lens, Cat. No. 101115, has the same 248.4 mm (<https://web.archive.org/web/20250811180644id_/https://www.zeiss.com/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-cf/en/datasheet-zeiss-sonnar-56250-en.pdf>, sha256 `220a4ed6c2022238c500b091feca8860f8a665ee3bd6b8d4bc900d5722dec32e`). The CFi sheet prints "243.4 mm", a misprint by its own figures: its principal plane H' is "128.5 mm in front of the last lens vertex" and its "Back focal distance 120.0 mm", which make 248.5 (<https://web.archive.org/web/20250808135048id_/https://www.zeiss.com/content/dam/consumer-products/downloads/historical-products/photography/hasselblad-cfi-cfe/en/datasheet-zeiss-sonnar-56250-cfi-en.pdf>, sha256 `32b117b6bf606153378fb94f8c616b718a23c7230c5bdfdeaebebe18f05494f8`). All of these sheets are later than the lens that flew in 1968. That its design is the one they describe is assumed here, not checked, and none of them is a measurement of that lens |
| Two other lenses of the design, measured | *Synopsis of Camera Calibration Results for Apollo Mission 15 Hasselblad Cameras*, Lockheed Electronics Company for the Mapping Sciences Branch of NASA's Manned Spacecraft Center, LEC/HASD No. 640-TR-007, 22 July 1971, prepared by R. C. Malhotra: <https://apollo.im-ldi.com/SUPPORT_DATA/AS15_HASSELBLAD_CAL.pdf> (62 scanned pages with no text layer, read as page images on 2026-12-04; sha256 `21bc501f9bc2e5ea6a08563211dfab1419da5f3f17df13d57293a2262e1f4145`). "Stellar calibration was performed for the 250 mm and the 500 mm focal length cameras", reduced "by DBA's SMAC program". Page 56, camera S/N 1054 with "250 mm lens cone S/N 1016", from "274 star image measurements" with "a final mean error of 4.6 micrometers": calibrated focal length 249.414 ± 0.014 mm; radial lens distortion coefficients K1 +0.9472912 x 10^-2, K3 -0.9123677 x 10^-5, K5 +0.8352030 x 10^-9, K7 +0.4794406 x 10^-23. Page 58, camera S/N 1057 with lens S/N 1017, 327 stars, 4.8 micrometers: 249.650 ± 0.014 mm; K1 +0.9193490 x 10^-2, K3 -0.8474799 x 10^-5, K5 +0.5546985 x 10^-9, K7 -0.7674422 x 10^-24. The principal point is given as 0.000, 0.000 for both. These are `scene.SISTER_LENSES`. The report's contents list each as "CSM CAMERA - HASSELBLAD (NO RESEAU)" with a "250 MM" lens; it does not name the lens's maker or design, or say whether both flew. That they are of the 1968 lens's design is taken here, and the next row is the evidence for it. Neither is the lens that flew on Apollo 8, and the calibrations were made two and a half years after it |
| Which way those coefficients act | The report does not say. They are read here as corrections: K1 r + K3 r^3 + K5 r^5 + K7 r^7, added to a point's distance r from the centre, puts it where a pinhole of the calibrated focal length would. Read so, both lenses have pincushion distortion: the image lies 0.09, 0.35, 0.75 and 1.15 % (lens 1016) and 0.08, 0.33, 0.72 and 1.11 % (lens 1017) farther out at 10, 20, 30 and 38 mm than at the centre's scale. Zeiss's sheet for the design (the row above) plots "Distortion in % of image height", "a positive value for V means that the actual image point is further from the image center than with perfectly distortion-free imaging (pincushion distortion)", and its curve, read off the printed plot, has +0.06, +0.25, +0.65 and +1.07 % at those heights. Read the other way the same numbers would be a barrel distortion, and lenses of 251.8 and 251.9 mm at the centre. A second source agrees. The same report's 500 mm lenses have coefficients of the same pattern (for one, K1 +0.0198, K3 -0.175 x 10^-4), and Zeiss's own factory table for a 500 mm flight lens is of the pincushion kind: -124, -150, 0 and +388 micrometres at 10, 20, 30 and 39 mm, in Kenefick, Gyer and Harp, *In-flight calibration of the Apollo 14 500 mm Hasselblad camera* (DBA Systems, 1971), <https://ntrs.nasa.gov/citations/19710026042> (sha256 `55af455340bcabb21d15dd21270935ecc9e322b993c46cd2b5e63f229a52e2a5`), table 5. Its table 6 has NASA's stellar calibration of that lens as k0' -0.14741 x 10^-1 and k1' +0.17241 x 10^-4, a distortion "defined to be positive when directed away from the principal point": the opposite signs to the Apollo 15 report's, for a lens of the same design. The convention is inferred from those two sources. It is not stated in anything read |
| The frame | The same, page 65: "The photography was exposed on 70-mm film, resulting in a format size of 55 by 55 mm" |
| The film strip | The raw scan of this frame made for NASA's Johnson Space Center and Arizona State University, <https://tothemoon.im-ldi.com/data_a70/AS08/raw/AS08-14-2383.tif> (1.36 GB): 14161 x 16021 px and, by its own header, 2019.64 px per cm across the film and 2019.72 along it. The archive says its raw scans "are in the public domain". `frame.py` reads the quarter-size copy beside it, <https://tothemoon.im-ldi.com/data_a70/AS08/extra/AS08-14-2383.med.png> (11,812,205 bytes, sha256 `d219b408f0df326f222d6ea86a2934dbfb5f6ce780b3afa79624a0153eac6d95` on 2026-12-03). Neither is kept here |
| The perforations | SMPTE ST 119:2011, <https://pub.smpte.org/doc/st119/20111003-pub/st0119-2011.pdf>, a standard for 70-mm motion-picture film: "Perforation pitch 0.1870 ± 0.0004" in, 4.75 ± 0.01 mm, and over "100 consecutive perforation pitches" 474.98 ± 0.38 mm. Of the stock still cameras used it says only that its perforations "have the same size and pitch as those described by ISO 14546, type II"; ISO 14546 itself was not read. The scan has them 4.7496 and 4.7497 mm apart, so the scan's header and the standard agree to 0.004 %, where the standard allows the film 0.08 % over a hundred holes and film shrinks with age besides. By the "200 pixels/mm (5 microns)" the archive's pages give for its scanner, they would be 4.796 mm apart, 1 % out |

What a calibration of this lens would give is therefore two numbers, not one. A calibrated
focal length is chosen so that the corrections are as small as they can be made across the
whole frame at once; the first coefficient, K1, is what that choice put in, and the lens's
focal length at the centre of the frame is the calibrated one divided by 1 + K1: 247.07 and
247.38 mm for the two lenses above, 0.9 % shorter. Zeiss's 248.4 mm is taken here to be a
centre figure. `fit.pinhole_leaves_out()` fits the photograph through a camera that bends as
each of those lenses does (`scene.Bent`): 248.6 mm at the centre, where the pinhole has 248.8,
and the spacecraft 0.6 km from where the pinhole has it. The lens's axis is taken to meet the
film at the middle of NASA's copy; set 0.7 mm any way from there, the answers move by 0.02 %
and 0.2 km.

**Where the calibration of this lens was looked for, and what is still unread.** In SP-201
itself; in NASA's report server (the search was checked on a title it does hold): nothing for
Apollo 8 under Hasselblad, stellar or calibration; in SP-232, the Apollo 10 volume ("No camera
calibration data were available"); in the U.S. Geological Survey's reports on calibrating Apollo
cameras (Borgeson and Batson, 1969, is method only) and its Professional Paper 1046-D (cites
the SP-201 chapter); in the support data of the archive that holds the scans, which has the
Apollo 15 report above and nothing of the kind for Apollo 8. Two papers by the chapter's first
author are listed on the report server without a scan. One has since been read: P. E. Norman,
"Out-of-this-World Photogrammetry", *Photogrammetric Engineering*, July 1969, pages 693 to 701
(<https://ntrs.nasa.gov/citations/19690058942>; the society's scan, `1969_jul_693-701.pdf`,
sha256 `f3d6466c09726597170af82c6ee278bdfc45fd96b8954fefa79b98ddec6d6381`, read whole on
2026-12-04). It does not have the number. It is about the Lunar Orbiter photographs and says
nothing of Apollo 8's cameras; the flights round the Moon are still ahead in it: "Several
manned missions involving no lunar landing are scheduled to go into lunar orbit prior to the
actual lunar-landing missions." The other was not read: "Apollo 8 photogrammetry", a paper to
the American Society of Photogrammetry's fall convention at Portland, Oregon, in September 1969
(<https://ntrs.nasa.gov/citations/19700038502>), which the report server describes as "Lunar
surface far side stereoscopic photography by Apollo 8 mission considered for lunar control".
Whether it gives the number is not known.

Not established: where the lens was focused for this frame. A calibration on the stars is made
at infinity,
and a lens of this kind, focused by moving the whole of it forward, is longer when set nearer:
by its focal length squared over the distance, 0.1 % at 250 m. The horizon cannot show the
distortion either: a pinhole and a smooth Moon bow it by 0.0044 of the frame's width and a
lens like the two above by 0.0052, but the photograph's skyline, which is real ground, bows by
0.0009, and a pixel there is 0.09 km of height.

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
