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
GMT, not 15:40. NASA's Scientific Visualization Studio, which rebuilt the view from the
flight's tracking (<https://svs.gsfc.nasa.gov/3936>), centres it on 16:39:06 UT; `scene.py`
uses 16:40.

`measured.json` is what `measure.py` reads off the photograph: the six numbers the camera in
`scene.py` is fitted to, and the Earth's phase, which it is not.

## The lens and the film

`scene.py` takes neither from the record: the camera's field of view is fitted. They are here
to hold the fit against (`report.py`, section 4).

| | |
|---|---|
| The lens | NASA SP-201, *Analysis of Apollo 8 Photography and Visual Observations* (1969), <https://ntrs.nasa.gov/citations/19700005062>. Table A-IV, "Apollo 8 Magazine B, SO-368 Film", has against frame 2383: "Earth above hor, good 250-mm". Page 108: the Sonnar f/5.6, 250-mm lens "has a field of view of 12.5° side and 17.6° diagonal". Page 123, measured on the flight hardware: "The 250-mm lens focuses at 250.22 mm in the blue and 249.62 mm in the red" |
| The frame | The same, page 65: "The photography was exposed on 70-mm film, resulting in a format size of 55 by 55 mm" |
| The film strip | The raw scan of this frame made for NASA's Johnson Space Center and Arizona State University, <https://tothemoon.im-ldi.com/data_a70/AS08/raw/AS08-14-2383.tif> (1.36 GB): 14161 x 16021 px and, by its own header, 2019.64 px per cm across the film and 2019.72 along it. The archive says its raw scans "are in the public domain". `frame.py` reads the quarter-size copy beside it, <https://tothemoon.im-ldi.com/data_a70/AS08/extra/AS08-14-2383.med.png> (11,812,205 bytes, sha256 `d219b408f0df326f222d6ea86a2934dbfb5f6ce780b3afa79624a0153eac6d95` on 2026-12-03). Neither is kept here |
| The perforations | SMPTE ST 119:2011, <https://pub.smpte.org/doc/st119/20111003-pub/st0119-2011.pdf>, a standard for 70-mm motion-picture film: "Perforation pitch 0.1870 ± 0.0004" in, 4.75 ± 0.01 mm, and over "100 consecutive perforation pitches" 474.98 ± 0.38 mm. Of the stock still cameras used it says only that its perforations "have the same size and pitch as those described by ISO 14546, type II"; ISO 14546 itself was not read. The scan has them 4.7496 and 4.7497 mm apart, so the scan's header and the standard agree to 0.004 %, where the standard allows the film 0.08 % over a hundred holes and film shrinks with age besides. By the "200 pixels/mm (5 microns)" the archive's pages give for its scanner, they would be 4.796 mm apart, 1 % out |

`frame.json` is what `frame.py` measures on that scan: the frame is 55.36 mm along the film,
and NASA's copy shows 99.6 % of it, 55.14 mm. The frame's other side, across the film, ends
in black sky against black film and was not measured.

## The coastlines

`../land.json` is Natural Earth's 1:110m land polygons, which are in the public domain
(<https://www.naturalearthdata.com/about/terms-of-use/>); the file itself says which version.
