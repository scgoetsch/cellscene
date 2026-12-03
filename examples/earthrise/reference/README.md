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

## The coastlines

`../land.json` is Natural Earth's 1:110m land polygons, which are in the public domain
(<https://www.naturalearthdata.com/about/terms-of-use/>); the file itself says which version.
