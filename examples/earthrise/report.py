#!/usr/bin/env python3
"""report.py -- the photograph, the description and the two builds, measured the same way.

Four questions, kept apart:

  1. Do the two builds show what the description says?   measure.py reads the same six numbers
     off a render of the SVG and off the Blender render; they must match the geometry.
  2. Does the description match the photograph where it was NOT fitted to it?   The Earth's
     phase comes from the date alone; the photograph's is measured.
  3. Does the fit agree with the record?   Where the spacecraft was is fitted from the
     photograph; NASA published where it was, from the flight's own tracking.
  4. And the lens?   The fit gives the camera a field of view, from the size of the Earth on
     the film (limb.py) and the width of film NASA's copy shows (frame.py). NASA's index of
     the film names the lens, its maker's data sheet gives the design's focal length, and
     NASA's stellar calibrations of two other lenses of the design say what a
     measured one looks like: this lens's own has not been found.

    python examples/earthrise/report.py [--blender PNG] [--save FILE]

Rendering the SVG needs librsvg or cairosvg, and measuring any picture needs Pillow. Exit 0:
measured, and both builds match the description. 1: a build does not. 2: something could not
be measured (it says what); nothing unmeasured is ever reported as a match.
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

import fit
import scene
import sky

HERE = Path(__file__).resolve().parent
ROWS = (  # label, how to read it from a measurement, tolerance for a build against the model
    ("Earth's centre, across", lambda m: m["earth_centre"][0], 0.001),
    ("Earth's centre, down", lambda m: m["earth_centre"][1], 0.001),
    ("Earth's radius", lambda m: m["earth_radius"], 0.001),
    ("horizon under the middle, down", lambda m: m["horizon_at_centre"][1], 0.0015),
    ("horizon's tilt, degrees", lambda m: m["horizon_tilt_deg"], 0.15),
    ("Sun's direction on the disc, degrees", lambda m: m["sun_direction_deg"], 1.5),
)
# NASA Scientific Visualization Studio, "Earthrise" (svs.gsfc.nasa.gov/3936, 2012), from the state
# vector in the Apollo 8 Mission Report: "The spacecraft was 110 km (68 miles, 60 nautical
# miles) above the surface of the Moon at 11.2 S 113.8 E when the Earthrise photograph was taken."
# The page does not say what time it took that to be; the Studio's timing of the photograph to a
# tenth of a second (svs.gsfc.nasa.gov/4129, which scene.py uses) came the year after.
PUBLISHED = dict(longitude=113.8, latitude=-11.2, altitude=110.0)
MOON_GM = 4902.8             # km^3 / s^2: the Moon's mass times the constant of gravitation
# The lens. NASA SP-201 (1969), table A-IV, has "250-mm" against this frame: the lens's name.
# Zeiss's data sheet for the design, the Sonnar f/5.6 250 mm, has "Focal length: 248.4 mm".
# Neither is a measurement of the lens that flew (reference/README.md has what SP-201 says).
LENS_NAMED = 250.0
LENS_DATA_SHEET = 248.4
# The same sheet's curve of distortion, read off the printed plot at 38 mm from the centre: the
# image lies that share farther out than "with perfectly distortion-free imaging (pincushion)".
LENS_DATA_SHEET_PINCUSHION = (38.0, 0.0107)


def measure_svg(say):
    """-> measure.py's numbers for a render of earthrise.svg, or None (having said why)."""
    try:
        import measure
        from cellscene import look
        renderer = look.find_renderer("auto")
        svg = (HERE / "earthrise.svg").read_text(encoding="utf-8")
        size = int(scene.FRAME)
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "earthrise.png"
            png.write_bytes(look.render_png(look.through(svg, look.view_box(svg), "none")[0],
                                            size, size, renderer))
            return measure.measure(png), renderer
    except ImportError:
        say("  the SVG: NOT MEASURED: needs Pillow")
    except FileNotFoundError:
        say("  the SVG: NOT MEASURED: examples/earthrise/earthrise.svg is not built")
    except Exception as e:                      # look.NotRendered, or a renderer that failed
        say(f"  the SVG: NOT MEASURED: {e}")
    return None, None


def measure_picture(path, what, say):
    try:
        import measure
        return measure.measure(path)
    except ImportError:
        say(f"  {what}: NOT MEASURED: needs Pillow")
    except FileNotFoundError:
        say(f"  {what}: NOT MEASURED: no such file: {path}")
    return None


def spread(say):
    """How far the fitted position moves when the photograph's sunlit edge is read at other
    brightness levels -> (longitude range, latitude range), or None without Pillow."""
    try:
        import measure
    except ImportError:
        return None
    try:
        found = [fit.fit(fit.on_the_film(measure.measure(lit_level=level)))[:2]
                 for level in (12, 20, 30, 40, 60, 90)]
    except ImportError:
        return None
    return ((min(f[0] for f in found), max(f[0] for f in found)),
            (min(f[1] for f in found), max(f[1] for f in found)))


def view(focal):
    """Degrees across a frame whose width is 1, for a lens of this focal length."""
    import math
    return math.degrees(2 * math.atan(0.5 / focal))


def lens(say, implied):
    """The lens the fit found, beside the two the record offers; how well the film's edge pins
    it; and what the picture's edge is not: the copy's reading, a bare sphere's.
    -> the numbers said, or None where a file is missing."""
    here = HERE / "reference"
    if not (here / "frame.json").is_file() or not (here / "limb.json").is_file():
        say("   NOT MEASURED: reference/frame.json and reference/limb.json are needed "
            "(frame.py and limb.py write them)")
        return None
    film = json.loads((here / "frame.json").read_text())
    limb = json.loads((here / "limb.json").read_text())
    width, edge = film["copy"]["width_mm"], limb["earth"]
    radius = edge["radius_px"]
    fitted_mm = scene.FOCAL * width
    out = dict(fitted_mm=fitted_mm, fitted=implied["field_of_view"],
               data_sheet=view(LENS_DATA_SHEET / width), named=view(LENS_NAMED / width))

    def against(angle):
        return (f"(the fit is {100 * abs(out['fitted'] / angle - 1):.1f} % "
                f"{'under' if out['fitted'] < angle else 'over'})")

    say(f"   the Earth's radius on the film (limb.py)       {radius:.1f} px of the 16-bit scan, "
        f"{edge['radius_mm']:.3f} mm")
    say(f"   the Earth is {sky.EARTH_RADIUS:.0f} km in radius and was {implied['earth_distance']:,.0f} km away, "
        f"so the lens was     {fitted_mm:.1f} mm")
    say(f"   and NASA's copy, {width:.2f} mm of film wide, takes in"
        f"                           {out['fitted']:.2f} degrees")
    marks = film["perforations"]
    say(f"   The film is measured (frame.py): in a scan of the strip the frame is "
        f"{film['frame']['along_the_film_mm']:.2f} mm along the film, and")
    say(f"   NASA's copy shows {100 * film['copy']['share_of_the_frame']:.1f} % of that. The scan's pixel is checked "
        f"on the film's own perforations:")
    say("   " + " and ".join(f"{row['pitch_mm']:.4f}" for row in marks) + " mm apart in the scan, "
        f"{film['perforation_pitch_mm']:.4f} by the standard for 70 mm film.")
    say(f"       Zeiss's data sheet for this design       {LENS_DATA_SHEET:.1f} mm   {out['data_sheet']:.2f} degrees   "
        + against(out["data_sheet"]))
    say(f"       NASA's index of the film names it        \"{LENS_NAMED:.0f}-mm\"   {out['named']:.2f} degrees   "
        + against(out["named"]))
    say("   Neither is a measurement of the lens that flew. NASA's report on this photography (SP-201)")
    say("   has \"No specific tolerance information\" for it. It records that the lens was calibrated on")
    say("   the stars with this photograph's magazine (one 250-mm lens was carried) and does not give")
    say("   the result. None was found (reference/README.md says where it was looked for).")
    sisters(say, out, width)
    shares = edge["px_outward_by_share_of_the_way_from_sky_to_disc"]
    quarter, three = ((shares[k] - shares["0.5"]) / radius for k in ("0.25", "0.75"))
    arcs = [v / radius - 1 for v in edge["radius_px_by_half_arc_deg"].values()] + [0.0]
    out["by_level_mm"] = (fitted_mm * (1 + three), fitted_mm * (1 + quarter))
    out["by_arc_mm"] = (fitted_mm * (1 + min(arcs)), fitted_mm * (1 + max(arcs)))
    say(f"   How well the film pins it. The scan falls from 90 to 10 % of the disc's value over "
        f"{edge['fall_from_90_to_10_percent_px']['all']:.1f} px, and the")
    say(f"   edge is read half way. Read a quarter or three quarters of the way instead, the lens is "
        f"{out['by_level_mm'][1]:.1f} or")
    say(f"   {out['by_level_mm'][0]:.1f} mm; with the circle fitted to a wider or a narrower arc of the edge, "
        f"{out['by_arc_mm'][0]:.1f} to {out['by_arc_mm'][1]:.1f} mm.")
    low = min(out["by_level_mm"][0], out["by_arc_mm"][0])
    high = max(out["by_level_mm"][1], out["by_arc_mm"][1])
    out["range_mm"] = (low, high)
    say(f"   The data sheet's {LENS_DATA_SHEET:.1f} mm is "
        + ("inside" if low <= LENS_DATA_SHEET <= high else "OUTSIDE") + f" {low:.1f} to {high:.1f} mm; the name's "
        f"{LENS_NAMED:.0f} is " + ("inside" if low <= LENS_NAMED <= high else "outside") + ".")
    # the same choices of reading, for a camera bent as a sister lens bends: the range moves with the fit
    below = [s for s in out["sisters"] if s["centre"] < low * s["fit_centre_mm"] / fitted_mm]
    out["sisters_below"] = len(below)
    say("   The two sister lenses' centre figures, " + " and ".join(f"{s['centre']:.1f}" for s in out["sisters"])
        + " mm, are " + {0: "inside it", 1: "one inside it and one below", 2: "both below it"}[len(below)]
        + ", with the camera bent as they bend.")
    say("   That range is what those choices of reading span, not a limit of error. Two things are taken")
    say("   on trust: that half the scan's value is half the light (the film's response is not known")
    say("   here), and the scan's scale across the film, which is its header's (the perforations check")
    say("   it along the film only).")
    copy = limb["nasas_copy"]["40"]
    out["copy_beyond"] = copy["beyond_the_edge_px"] / radius
    say(f"   NASA's copy does not show where the edge is. Read at level 40 of 255, as the builds are, it has")
    say(f"   the Earth {100 * out['copy_beyond']:.1f} % larger ({copy['beyond_the_edge_px']:.0f} px of the scan): "
        f"out there the scan is at {100 * copy['share_of_the_discs_value_there']:.1f} % of the disc, in a")
    say(f"   faint glow round the Earth. A render has no glow, so the same level means the edge in one and")
    out["as_the_copy_reads"] = view(fit.fit(dict(fit.photograph(), earth_radius=copy["earth_radius"]))[5])
    say(f"   the glow in the other. (With the copy's radius the fit is {out['as_the_copy_reads']:.2f} degrees.)")
    left = implied["sphere_leaves_out"]
    out.update(flattening=left["flattening"], air=left["air"], together=left["together"])
    say(f"   What a sphere of {sky.EARTH_RADIUS:.0f} km leaves out. The Earth is flattened, and the circle is fitted to the")
    say(f"   sunward arc of an ellipse: {100 * left['flattening']:+.2f} % in its radius. The edge a picture shows is the air's,")
    say(f"   {scene.HORIZON_HEIGHT} km up by this flight's own sextant sightings: {100 * left['air']:+.2f} %. "
        f"Together {100 * left['together']:+.2f} %: they cancel.")
    colours, moon = edge["half_by_colour_px"], limb["moon"]
    say(f"   The film does not show the air directly. Blue reads {colours['blue'] - colours['red']:.1f} px larger than red, "
        f"but blue is at the scan's")
    say(f"   ceiling on {100 * edge['blue_rays_within_2_percent_of_the_ceiling']:.0f} % of the rays, and the Moon's edge "
        f"in the same rows, which has no air, puts red")
    say(f"   {abs(moon['red_minus_green_px']):.1f} px from green. Nor is the Moon's edge the sharper: it rises over "
        f"{min(moon['fall_from_10_to_90_percent_px'].values()):.1f} to "
        f"{max(moon['fall_from_10_to_90_percent_px'].values()):.1f} px.")
    return out


def sisters(say, out, width):
    """What a stellar calibration of a lens of this design gives (scene.SISTER_LENSES), and what
    the fit has when the camera bends the picture as those lenses do. Adds to `out`."""
    import math
    at, sheet = LENS_DATA_SHEET_PINCUSHION
    photo = fit.photograph()
    off = math.hypot(photo["earth_centre"][0] - 0.5, photo["earth_centre"][1] - 0.5) * width
    out["earth_from_centre_mm"] = off
    out["sisters"] = []
    say("   What such a calibration gives is known from two other lenses of the design, calibrated on")
    say("   the stars for Apollo 15's command-module cameras:")
    for name, calibrated, k in scene.SISTER_LENSES:
        left = fit.pinhole_leaves_out(k, width, photo)
        row = dict(lens=name, calibrated=calibrated, centre=scene.centre_focal(calibrated, k),
                   pincushion=scene.pincushion(k, at), fit_centre_mm=left["focal"] * width,
                   moved_km=left["moved_km"], longitude=left["longitude"], latitude=left["latitude"])
        row["fit_over"] = row["fit_centre_mm"] / row["centre"] - 1
        out["sisters"].append(row)
        say(f"       lens {name}   calibrated {calibrated:.3f} mm   at the frame's centre {row['centre']:.2f} mm   "
            f"pincushion {100 * row['pincushion']:.2f} % at {at:.0f} mm")
    say(f"       Zeiss's data sheet                             its focal length  {LENS_DATA_SHEET:.1f} mm    "
        f"pincushion {100 * sheet:.2f} % at {at:.0f} mm")
    rows = out["sisters"]
    say("   A calibrated focal length is balanced against the lens's distortion over the whole frame, and")
    say("   this lens stretches the picture toward its corners: the same lens is "
        f"{100 * (1 - rows[0]['centre'] / rows[0]['calibrated']):.1f} % shorter at the centre.")
    say(f"   The Earth's centre is {off:.1f} mm from the middle of NASA's copy, so the fit reads the centre. "
        "With the")
    centres = sorted(r["fit_centre_mm"] for r in rows)
    moved = sorted(r["moved_km"] for r in rows)
    out["fit_centre_mm"] = centres[-1]
    say(f"   camera bent as either of those lenses bends, the fit has {centres[0]:.1f} mm there where the pinhole has "
        f"{out['fitted_mm']:.1f},")
    say(f"   and the spacecraft {moved[-1]:.1f} km from where the pinhole has it, at "
        f"{rows[0]['longitude']:.1f} E {-rows[0]['latitude']:.1f} S still.")
    overs = sorted(100 * r["fit_over"] for r in rows)
    out["over_the_sheet"] = centres[-1] / LENS_DATA_SHEET - 1
    say(f"   That is {overs[0]:.1f} and {overs[1]:.1f} % over the two sister lenses' centre figures, and "
        f"{100 * out['over_the_sheet']:.1f} % over Zeiss's sheet,")
    say("   taking its focal length for the centre's. So this lens was not quite those two, or something is")
    out["longer_at_250_m"] = LENS_DATA_SHEET / 250e3
    say("   unaccounted for. One thing not on record is where the lens was focused: set nearer than infinity")
    say(f"   it is longer ({100 * out['longer_at_250_m']:.1f} % at 250 m), and a calibration on the stars is made at infinity.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--blender", default=str(HERE / "earthrise_blender.png"))
    ap.add_argument("--save", help="also write the report to this file")
    a = ap.parse_args(argv)
    lines = []

    def say(text=""):
        lines.append(text)
        print(text)

    photo = fit.photograph()
    model = scene.expected(scene.camera(), scene.HEAVENS)
    implied = scene.implied()
    say("Earthrise: the photograph, the description and the two builds")
    say("(positions and sizes as fractions of the frame's width)")
    say()
    svg, renderer = measure_svg(say)
    blender = measure_picture(a.blender, "the Blender render", say)
    unmeasured = (svg is None) + (blender is None)

    def cell(m, read, places=4):
        return f"{read(m):>11.{places}f}" if m else f"{'-':>11s}"

    say("1. THE BUILDS AGAINST THE DESCRIPTION")
    say(f"   {'':38s}{'photograph':>11s}{'description':>12s}{'SVG':>11s}{'Blender':>11s}")
    off = []
    for label, read, tolerance in ROWS:
        places = 2 if "degrees" in label else 4
        say(f"   {label:38s}{cell(photo, read, places)}{read(model):>12.{places}f}"
            f"{cell(svg, read, places)}{cell(blender, read, places)}")
        for name, m in (("SVG", svg), ("Blender", blender)):
            if m and abs(read(m) - read(model)) > tolerance:
                off.append(f"{name}: {label} is {read(m):.{places}f}, the description says "
                           f"{read(model):.{places}f} (allowed {tolerance})")
    say("   The description has these six from the photograph (fit.py), so the first two columns")
    say("   agree by construction. The builds were not fitted to anything: they are measured.")
    say(f"   The photograph's radius is the film's own (limb.py). NASA's copy, read as the builds are, has")
    say(f"   {photo['earth_radius_in_the_copy']:.4f}: section 4.")
    if svg:
        say(f"   The SVG was rendered by {renderer}; both pictures were read at "
            f"{svg['measured_at_width']} px.")
    for line in off:
        say("   DIFFERENT  " + line)
    say()

    say("2. THE DESCRIPTION AGAINST THE PHOTOGRAPH, WHERE IT WAS NOT FITTED")
    read = lambda m: m["terminator_ratio"]                                     # noqa: E731
    say(f"   {'':38s}{'photograph':>11s}{'description':>12s}{'SVG':>11s}{'Blender':>11s}")
    say(f"   {'terminator (0 half lit, 1 full)':38s}{cell(photo, read, 3)}{read(model):>12.3f}"
        f"{cell(svg, read, 3)}{cell(blender, read, 3)}")
    read = lambda m: m["lit_fraction"]                                         # noqa: E731
    say(f"   {'so, share of the disc sunlit':38s}{cell(photo, read, 3)}{read(model):>12.3f}"
        f"{cell(svg, read, 3)}{cell(blender, read, 3)}")
    say(f"   The description's is geometry: the Sun, the Earth and the camera made an angle of "
        f"{implied['phase_angle']:.1f}")
    say("   degrees, from the date alone. A picture's is where its brightness crosses a level,")
    say("   and light fades toward a terminator, so every picture reads less sunlit than the")
    say("   geometry: by how much depends on its exposure and on what lies along the terminator.")
    say(f"   (The photograph reads 0.683 at level 12 of 255, {photo['lit_fraction']:.3f} at "
        f"{photo['lit_level']}, 0.660 at 90.)")
    say()

    say("3. THE FIT AGAINST THE RECORD")
    dlon = scene.LONGITUDE - PUBLISHED["longitude"]
    dlat = scene.LATITUDE - PUBLISHED["latitude"]
    apart = (dlon * sky.cosd(scene.LATITUDE)) ** 2 + dlat ** 2
    say(f"   where the spacecraft was    fitted from the photograph  {scene.LONGITUDE:.1f} E  "
        f"{-scene.LATITUDE:.1f} S")
    say(f"                               NASA, from the tracking     {PUBLISHED['longitude']:.1f} E  "
        f"{-PUBLISHED['latitude']:.1f} S   ({apart ** 0.5:.2f} degrees apart,")
    say(f"                               {apart ** 0.5 * 3.14159 / 180 * sky.MOON_RADIUS:.0f} km on the ground)")
    orbit = 2 * 3.14159265 * ((sky.MOON_RADIUS + scene.ALTITUDE) ** 3 / MOON_GM) ** 0.5       # seconds
    say(f"   NASA's page gives that position for \"when the Earthrise photograph was taken\" and not the time")
    say(f"   it took that to be. At this height the spacecraft crossed a degree every {orbit / 360:.0f} seconds.")
    wander = spread(say)
    if wander:
        east = (f"leaves the fit at {wander[0][0]:.1f} E and moves it between"
                if f"{wander[0][0]:.1f}" == f"{wander[0][1]:.1f}" else
                f"moves the fit between {wander[0][0]:.1f} and {wander[0][1]:.1f} E,")
        say(f"   Reading the photograph's sunlit side at other brightness levels (12 to 90 of 255)")
        say(f"   {east} {-wander[1][1]:.1f} and {-wander[1][0]:.1f} S: that is how well the photograph pins it.")
    else:
        say("   (How far the fit moves with the brightness level: NOT MEASURED, needs Pillow.)")
    say("   NASA's caption for the photograph says:                    the description gives:")
    for said, gives in (
            ('"near 110 degrees east longitude"', f"{scene.LONGITUDE:.1f} E"),
            ('"about five degrees above the lunar horizon"',
             f"centre {implied['earth_above_horizon']:.1f}, top "
             f"{implied['earth_above_horizon'] + implied['earth_angular_radius']:.1f} degrees"),
            ('"the horizon, about 570 kilometers"', f"{implied['horizon_distance']:.0f} km"),
            ('"width of the view at the horizon is about 150 kilometers"',
             f"{implied['width_at_horizon']:.0f} km"),
            ('"Earth 240,000 statute miles away"',
             f"{implied['earth_distance'] / 1.609344:,.0f} miles"),
            ('"the sunset terminator crosses Africa"',
             f"{100 * implied['terminator_on_land']:.0f} % of it between 30 S and 30 N is over land, "
             f"at {implied['terminator_30S_to_30N'][0]:.0f} to {implied['terminator_30S_to_30N'][1]:.0f} E"),
            ('"the South Pole ... near the left end of the terminator"',
             f"{implied['south_pole_from_left_end']:.2f} Earth radii from the left end, "
             f"{implied['south_pole_from_right_end']:.2f} from the right"),
            ('"North and South America are under the clouds"',
             "; ".join(f"{name} " + ("in view and sunlit" if all(implied["places"][name])
                                      else "in view, in the night" if implied["places"][name][0]
                                      else "beyond the edge") for name, _, _ in scene.AMERICAS))):
        say(f"     {said:60s} {gives}")
    say()

    say("4. THE LENS AND THE FILM")
    lens(say, implied)
    say()
    if off:
        say(f"report: {len(off)} measurement(s) of a build do not match the description")
    elif unmeasured:
        say(f"report: {unmeasured} of the 2 builds could NOT be measured; the rest match")
    else:
        say("report: both builds match the description in all six measurements")
    if a.save:
        Path(a.save).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 1 if off else 2 if unmeasured else 0


if __name__ == "__main__":
    sys.exit(main())
