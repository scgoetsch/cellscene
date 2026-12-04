#!/usr/bin/env python3
"""report.py -- the photograph, the description and the two builds, measured the same way.

Four questions, kept apart:

  1. Do the two builds show what the description says?   measure.py reads the same six numbers
     off a render of the SVG and off the Blender render; they must match the geometry.
  2. Does the description match the photograph where it was NOT fitted to it?   The Earth's
     phase comes from the date alone; the photograph's is measured.
  3. Does the fit agree with the record?   Where the spacecraft was is fitted from the
     photograph; NASA published where it was, from the flight's own tracking.
  4. And the lens?   The fit gives the camera a field of view; NASA's index of the film says
     which lens was on it, and frame.py measured how much film NASA's copy shows.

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
        found = [fit.fit(measure.measure(lit_level=level))[:2] for level in (12, 20, 30, 40, 60, 90)]
    except ImportError:
        return None
    return ((min(f[0] for f in found), max(f[0] for f in found)),
            (min(f[1] for f in found), max(f[1] for f in found)))


def lens(say, fitted):
    """The field of view the fit found, beside the one the record gives: frame.py measured how
    much film NASA's copy shows (reference/frame.json), and NASA says which lens was on."""
    import math
    at = HERE / "reference" / "frame.json"
    if not at.is_file():
        say("   NOT MEASURED: no reference/frame.json (frame.py writes it)")
        return None
    got = json.loads(at.read_text())
    film, focal = got["copy"]["width_mm"], got["lens_mm"]
    record = math.degrees(2 * math.atan(film / 2 / focal))
    say(f"   field of view of NASA's copy   fitted from the photograph               {fitted:.2f} degrees")
    say(f"                                  the record: {focal:.0f} mm and {film:.2f} mm of film  "
        f"{record:.2f} degrees   (the fit is {100 * abs(fitted / record - 1):.1f} % "
        f"{'under' if fitted < record else 'over'})")
    say(f"   The lens is on record. NASA's index of this film (SP-201, table A-IV) notes \"250-mm\" against")
    say(f"   frame 2383, and gives that lens \"a field of view of 12.5 [degrees] side\" on a \"format size of 55")
    say(f"   by 55 mm\". The film is measured (frame.py): in a scan of the strip the frame is "
        f"{got['frame']['along_the_film_mm']:.2f} mm along")
    say(f"   the film, and NASA's copy shows {100 * got['copy']['share_of_the_frame']:.1f} % of that. "
        f"The scan's pixel is checked on the film's own")
    say(f"   perforations: " + " and ".join(f"{row['pitch_mm']:.4f}" for row in got["perforations"])
        + f" mm apart in the scan, {got['perforation_pitch_mm']:.4f} by the standard for 70 mm film.")
    edge = got["earth_edge"]
    views = [reading["field_of_view"] for reading in edge["readings"].values()]
    say(f"   The photograph cannot settle the lens much more closely than that. The Earth's edge is blurred")
    say(f"   over {100 * edge['falls_over_share_of_radius']:.1f} % of its radius, and the fit follows "
        f"wherever on that the edge is read, from {min(views):.2f} to {max(views):.2f} degrees:")
    for name, reading in edge["readings"].items():
        say(f"       {name:42s} {reading['field_of_view']:.2f} degrees")
    say(f"   The record's {record:.2f} is " + ("inside" if min(views) <= record <= max(views) else "OUTSIDE")
        + " that range.")
    return record


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--blender", default=str(HERE / "earthrise_blender.png"))
    ap.add_argument("--save", help="also write the report to this file")
    a = ap.parse_args(argv)
    lines = []

    def say(text=""):
        lines.append(text)
        print(text)

    photo = json.loads((HERE / "reference" / "measured.json").read_text(encoding="utf-8"))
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
        say(f"   Reading the photograph's sunlit edge at other brightness levels (12 to 90 of 255) moves")
        say(f"   the fit between {wander[0][0]:.1f} and {wander[0][1]:.1f} E, {-wander[1][1]:.1f} and "
            f"{-wander[1][0]:.1f} S: that is how well the photograph pins it.")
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
    lens(say, implied["field_of_view"])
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
