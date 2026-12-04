# First flight reference

[Library of Congress item 00652085](https://www.loc.gov/item/00652085/), “First flight, 120 feet in 12 seconds, 10:35 a.m.; Kitty Hawk, North Carolina,” 17 December 1903, photograph by John T. Daniels, reproduction **LC-DIG-ppprs-00626**, call number LC-W86-35. Credit: Library of Congress, Prints and Photographs Division. The [item's JSON record](https://www.loc.gov/pictures/item/00652085/?fo=json), read 4 December 2026, says **“No known restrictions on publication.”** That is the institution's advisory, not an assertion that the scan is licensed under MIT.

- [TIFF from the original negative](https://tile.loc.gov/storage-services/master/pnp/ppprs/00600/00626u.tif), 5000 × 3604, SHA-256 `6d6f3ecd694155fa847b74b20ad9eb11b8dfb4d21f45e6dbfeeb55aef97553c5`.
- `first_flight.jpg`: LANCZOS half size, 2500 × 1802, grayscale JPEG quality 92 (`optimize=True`, Pillow 11.3.0 and libjpeg-turbo 3.1.0), SHA-256 `559040525e80fad3a6305708545973dbe167109bbb965e385645dc68d874f2b1`. The border/truncated corner are in the scan, not the reconstructed scene.
- `measured.json` is measured from that JPEG. It stores the two bright bands, six upright pairs, and horizon used for placement or fit.

## Dimensions and context

- [Smithsonian NASM 1903 Wright Flyer](https://airandspace.si.edu/collection-objects/1903-wright-flyer/nasm_A19610048000): overall span 40 ft 4 in and length 21 ft 1 in.
- [Wright Brothers Aeroplane Company, Flyer I](https://wright-brothers.org/Information_Desk/Just_the_Facts/Airplanes/Flyer_I.htm), citing McFarland (ed.), *The Papers of Wilbur and Orville Wright* (1953): geometry including chord 6.5 ft, gap 6.2 ft, droop 0.83 ft, camber 1:20, right wing 4 in longer, 8-ft propellers, approximate control surface areas.
- The [Library of Congress collection's background](https://www.loc.gov/collections/wilbur-and-orville-wright-papers/about-this-collection/) says Daniels was to snap the shutter as the aircraft reached the end of the rail and rose about two feet. The lens and full camera calibration were not found. Scan DPI is a scan header, not the camera's calibration.
