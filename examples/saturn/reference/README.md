# Cassini reference: PIA06193

NASA Photojournal, [The Greatest Saturn Portrait ...Yet](https://science.nasa.gov/photojournal/the-greatest-saturn-portrait-yet/), PIA06193, credit **NASA/JPL/Space Science Institute**. The caption dates the mosaic to 6 October 2004 and gives an approximate range of 6.3 million km and phase angle of 72°. It is a mosaic of 126 narrow-angle camera images taken over about two hours, not an instantaneous exposure.

- [Source JPEG](https://assets.science.nasa.gov/content/dam/science/psd/photojournal/pia/pia06/pia06193/PIA06193.jpg): 8888 × 4544, 5,662,681 bytes, SHA-256 `0938b9e0c44a1e81efdca6560b1d75200e9e60caa6a02060bac0466357b9bae6`.
- Photo actually measured: quarter size (2222 × 1136), Pillow 11.3.0 LANCZOS, libjpeg-turbo 3.1.0, JPEG quality 92, SHA-256 `5797d32f3d7c4d0346a846c488ce15cec6666e09b3a1009319b22b0d3df7bfa3`. `examples.photo_report` accepts either exact input and verifies the hash after any reduction. To reproduce the JPEG byte for byte, use the Pillow and JPEG codec versions above.
- `measured.json` is the output of the edge/shadow measurement; `tones.json` is sampled colour parameters, not a texture or raster crop.

## Use and attribution

[NASA's Images and Media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/) state that NASA imagery generally is not subject to copyright in the United States, allow factual educational and informational use, and specify: “NASA should be acknowledged as the source of the material.” They also warn that NASA sometimes uses third-party material with permission. The [JPL Image Use Policy](https://www.jpl.nasa.gov/jpl-image-use-policy/) says: “Unless otherwise noted, images and video on JPL public web sites (public sites ending with a jpl.nasa.gov address) may be used for any purpose without prior permission, subject to the special cases noted below.” The caption has the joint credit above but no separate copyright statement. The exact JPEG and composites containing it are **not redistributed here**; download it from NASA for the optional local comparison. Neither builder embeds any pixels from it.

## Model sources

- [NAIF pck00010.tpc](https://naif.jpl.nasa.gov/pub/naif/generic_kernels/pck/pck00010.tpc), SHA-256 `59468328349aa730d18bf1f8d7e86efe6e40b75dfb921908f99321b3a7a701d2`: Saturn's pole and equatorial/polar radii. The reference epoch and rates live in `orbit.py`.
- [NSSDCA ring fact sheet](https://nssdc.gsfc.nasa.gov/planetary/factsheet/satringfact.html): radial boundaries of the A, B and C rings, inner edge of the Encke gap, and F ring position. Fine ring structure and optical depth are not determined by these dimensions.
- [JPL approximate planet positions](https://ssd.jpl.nasa.gov/planets/approx_pos.html), table 1: Saturn's heliocentric elements used to get the Sun's latitude over the plane. [Horizons](https://ssd.jpl.nasa.gov/horizons/) is a cross-check, not the source of the fitted camera.

The source caption and the policies were inspected on 4 December 2026. Nothing here implies sponsorship or endorsement.
