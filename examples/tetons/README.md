# The Tetons and the Snake River

![Reference photograph, SVG, and Blender render](../../docs/img/tetons.three.png)

A contour study of [Ansel Adams's photograph](reference/README.md). The range edge comes from line-of-sight high points in modern USGS terrain; the photo supplies the camera fit and a mask of the river. The SVG keeps those as separate vector shapes. The Blender file has an editable range curtain whose crest points sit at their computed 3D positions, and distinct graphic planes for river and foreground. It is not a full DEM surface, a photorealistic rendering, or a reconstruction of the river or trees in 1942.

| Number type | Examples |
|---|---|
| Documented | Scan dimensions, DEM elevations and spacing, reference ellipsoid. |
| Derived | Tangent-plane coordinates and curvature adjustment, terrain crest points, their projected profile. |
| Fitted | Six camera parameters, conditional on starts near the modern overlook; river contour segmented from the scan. |
| Invented | 2 m camera height, the near-range cutoff of 7.5 km (only the distant range is fitted), stylized foreground, ridge base, atmospheric correction and colours. |

The candidate was chosen by robust skyline loss from nine local starts, not an exhaustive historical search. The best start moved roughly 235 m west of the modern viewpoint. A different local candidate was farther west with a similar-looking skyline. The NPS does not locate Adams's exact spot, and neither does the fit. In the retained candidate, selected interleaved columns are used for fitting and the remainder (spatially correlated, not separate observations) for the [pixel check](../../docs/tetons-measured.json). At 2000 px across the scan, the two renders differ from the photo on those columns by about 2.1 px median and 6.3 px RMS; they differ from each other by about 0.06 px median. The river-mask overlaps are measured separately and are not independent evidence because that contour is an input. The photo contains surface detail, clouds and foreground depth that this diagram omits.

```sh
python -m cellscene build examples/tetons/tetons.py -o tetons.svg
python examples/tetons/fit.py --check
python examples/tetons/fit.py --near-overlook  # slower; reruns all local starts
python examples/tetons/blender_build.py --png tetons.png --blend tetons.blend
python -m examples.photo_report tetons --blender tetons.png --comparison tetons-comparison.png
```
