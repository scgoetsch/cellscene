# The photograph

`SIA-SIA2013-09114.jpg` is one of Wilson A. Bentley's photomicrographs of snow crystals: his
No. 842, a print he sent to the Smithsonian in 1903, now in the Smithsonian Institution
Archives.

| | |
|---|---|
| Record | Smithsonian Institution Archives, "Wilson Bentley Photomicrograph of Fernlike Stellar Snowflake No. 842", record `siris_arc_403556`: <https://siarchives.si.edu/collections/siris_arc_403556> |
| Read from | the Smithsonian Open Access catalogue, <https://api.si.edu/openaccess/api/v1.0/content/edanmdm:siris_arc_403556>, on 2026-12-04 (4,458 bytes, SHA-256 `4ce48518da4da0743695498937fb785436128c0856227087bd151eec7dc43088`) |
| File | <https://ids.si.edu/ids/deliveryService?id=SIA-SIA2013-09114> as served on 2026-12-04, unchanged: 3000 x 2579 px, 870,945 bytes |
| SHA-256 | `7387676c85584f3c3153dbf64fbb845c52ab71d264bb3bdaaacf419fda549bef` |
| Cite as | Smithsonian Institution Archives, Record Unit 31, Image No. SIA2013-09114 |

**It is not covered by this repository's MIT licence.** The record's own statement of its
rights, under the label "Restrictions & Rights", is two entries, in full:

> No access restrictions

> No Copyright – United States

The record's descriptive data is marked `"metadata_usage": [{"access": "CC0"}]`. That mark is
on the data, and the record as the catalogue serves it has no separate mark on the image; what
is relied on here is "No Copyright – United States". It is kept here as the thing the scene
is measured against. Nothing in this repository is endorsed by the Smithsonian.

The rest of what the record says, as the catalogue gives it:

| Label | Content |
|---|---|
| Creator | Bentley, W.A. (Wilson Alwyn), 1865-1931 |
| Date | Circa 1890 |
| Notes | Bentley No. 842 |
| Type | Black-and-white photographs |
| Physical description | 3.5 x 3 |
| Local number | SIA RU000031 [SIA2013-09114] |

and one longer note:

> Wilson A. Bentley first became fascinated with snow during his childhood on a Vermont farm,
> and he experimented for years with ways to view individual snowflakes in order to study their
> crystalline structure. He eventually attached a camera to his microscope, and in 1885 he
> successfully photographed the flakes. This photomicrograph and more than five thousand others
> supported the belief that no two snowflakes are alike, leading scientists to study his work
> and publish it in numerous scientific articles and magazines. In 1903 Bentley sent prints of
> his snowflakes to the Smithsonian, hoping they might be of interest to Secretary Samuel P.
> Langley.

## What the record does not say

- **How big the crystal was.** There is no magnification and no size of the crystal. "3.5 x 3"
  has no unit and is the print: the scan is 3000 x 2579 px, the same shape to within half a
  per cent. So the scene has no scale: its unit is the crystal's own arm.
- **When, to the day.** "Circa 1890" is the catalogue's date.
- **How the print was made.** The crystal stands on a black disc on a pale card. Nothing in the
  record says how the field came to be black, or whether the crystal's outline was touched.

## What was not read

The record's own page, <https://siarchives.si.edu/collections/siris_arc_403556>, answered an
automated request with "403 Forbidden" on 2026-12-04 and was not read. Everything above is
from the Open Access catalogue's copy of the record.

## Why this one

A search of the catalogue for Bentley's stellar snowflakes returned sixty records. The first
thirty were looked at, as small pictures side by side, and this one chosen among them: it has
six whole arms, they are close to equal, and each is made of a few plain pieces. No. 332
(SIA2013-09132) and No. 1152 (SIA2013-09131) were looked at beside it at 1600 px and set
aside as less regular. The other thirty were not looked at.

## `measured.json`

What `measure.py` reads off the photograph: where the crystal's centre is, which way its arms
point, each arm's reach and turn, how far each of the twelve half-arms is from their average,
that average as a grid, and the dark field's circle. `fit.py` lays the description on the
average; `scene.py` takes the arms' direction, the field and the three greys from it.
