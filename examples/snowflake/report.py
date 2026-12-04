#!/usr/bin/env python3
"""report.py -- the photograph, the description and the two builds, measured the same way.

Five questions, kept apart:

  1. How regular is the crystal in the photograph?   Its six arms, arm by arm: how far each
     reaches, how far it is turned from its place, how much each of its two halves differs
     from the average of all twelve.
  2. How close is the description to the photograph?   It was fitted to the AVERAGE half-arm
     (fit.py), so it is set beside that average, beside the least any single shape could
     differ from it, and beside each of the twelve real half-arms, which the fit never saw
     one by one. Then the profile along an arm and across it.
  3. Can the measuring be trusted?   The same code reads a picture drawn plainly from the
     description, moved, turned and blurred: its answers are known.
  4. Do the two builds show what the description says?   measure.py reads a render of the
     SVG and the Blender render; they must match the description, and each other.
  5. How close is each render to the photograph?   Compare the measured, registered
     half-arm profiles directly. This is a fit residual, not a fidelity threshold.

    python examples/snowflake/report.py [--blender PNG] [--save FILE]

Rendering the SVG needs librsvg or cairosvg; measuring any picture needs Pillow and NumPy.
Exit 0: measured, and both builds match the description. 1: a build does not. 2: something
could not be measured (it says what); nothing unmeasured is ever reported as a match.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE), str(HERE.parent.parent)) if p not in sys.path]

import drawn  # noqa: E402
import measure  # noqa: E402
import scene  # noqa: E402

MEASURED = HERE / "reference" / "measured.json"
PHOTO_SHA256 = "7387676c85584f3c3153dbf64fbb845c52ab71d264bb3bdaaacf419fda549bef"
ACROSS = (0.5, 0.6, 0.7, 0.85, 0.9, 0.95)       # arm lengths out: where the arm's width is compared
# What a build may differ from the description by. Section 3 says what the measuring itself
# is good for; these are above that, and far inside what any of the faults in
# tests/test_snowflake.py does.
LIMITS = dict(
    centre=0.7,         # page px
    arm_length=0.01,    # of itself
    direction=0.15,     # degrees
    reach=0.01,         # each arm, of the average
    turned=0.25,        # each arm, degrees
    half=0.025,         # each half-arm from the picture's own average, share of the ice
    shape=0.05,         # the picture's average half-arm from the described one, share of the ice
    field_radius=0.015, # of itself
    field_offset=0.01,  # arm lengths
    level=0.02,         # grey, 0 to 1
    builds=0.03,        # one build's average half-arm from the other's, share of the ice
)


def disagreements(got, want=None, colours=None):
    """What measure.py read in a picture of the scene against what the description says:
    -> [(what, the value, the limit, whether it is within it)]."""
    want = scene.expected() if want is None else want
    colours = {k: scene.grey(k) for k in ("field", "ice", "card")} if colours is None else colours
    frame = scene.FRAME
    rows = [
        ("centre, page px off", frame * math.hypot(got["centre"][0] - want["centre"][0],
                                                   got["centre"][1] - want["centre"][1]), LIMITS["centre"]),
        ("arm length, off by (share)", abs(got["arm_length"] / want["arm_length"] - 1), LIMITS["arm_length"]),
        ("arm direction, degrees off", abs((got["arm_direction_deg"] - want["arm_direction_deg"] + 30) % 60 - 30),
         LIMITS["direction"]),
        ("an arm's reach from the average, most", max(abs(a["tip"] - 1) for a in got["arms"]), LIMITS["reach"]),
        ("an arm's turn from its place, most, degrees", max(abs(a["turned_deg"]) for a in got["arms"]),
         LIMITS["turned"]),
        ("a half-arm from the picture's average, most", max(v for a in got["arms"] for v in a["differs"]),
         LIMITS["half"]),
        ("average half-arm from the described one", scene.apart(want["average"], got["average"]), LIMITS["shape"]),
    ]
    if got["field"] is None:
        rows.append(("the dark field", float("nan"), 0.0))
    else:
        rows += [
            ("field radius, off by (share)", abs(got["field"]["radius"] / want["field"]["radius"] - 1),
             LIMITS["field_radius"]),
            ("field centre, arm lengths off", math.hypot(got["field"]["offset"][0] - want["field"]["offset"][0],
                                                         got["field"]["offset"][1] - want["field"]["offset"][1]),
             LIMITS["field_offset"]),
        ]
    rows += [(f"grey of the {name}, off", abs(got["levels"][key] - colours[name]), LIMITS["level"])
             for name, key in (("field", "field"), ("ice", "crystal"), ("card", "card"))]
    return [(what, value, limit, value <= limit) for what, value, limit in rows]


def floor(average):
    """The least that any one hard-edged shape, the same for all twelve half-arms, can differ
    from their average by: in each cell it is ice or it is not."""
    least = ice = 0.0
    for i, row in enumerate(average):
        w = (i + 0.5) * 0.01
        least += w * sum(min(v, 1 - v) for v in row)
        ice += w * sum(row)
    return least / ice


def measure_svg(say):
    """-> (measure.py's numbers for a render of snowflake.svg, the renderer), or (None, None)
    having said why."""
    try:
        from cellscene import look
        renderer = look.find_renderer("auto")
        svg = (HERE / "snowflake.svg").read_text(encoding="utf-8")
        size = int(scene.FRAME)
        with tempfile.TemporaryDirectory() as tmp:
            png = Path(tmp) / "snowflake.png"
            png.write_bytes(look.render_png(look.through(svg, look.view_box(svg), "none")[0],
                                            size, size, renderer))
            return measure.measure(png), renderer
    except ImportError as e:
        say(f"  the SVG: NOT MEASURED: needs Pillow and NumPy ({e})")
    except FileNotFoundError:
        say("  the SVG: NOT MEASURED: examples/snowflake/snowflake.svg is not built")
    except Exception as e:                                  # no renderer, or one that failed
        say(f"  the SVG: NOT MEASURED: {e}")
    return None, None


def measure_picture(path, name, say, **how):
    try:
        return measure.measure(Path(path), **how)
    except ImportError as e:
        say(f"  {name}: NOT MEASURED: needs Pillow and NumPy ({e})")
    except FileNotFoundError:
        say(f"  {name}: NOT MEASURED: {Path(path).name} is not there")
    except ValueError as e:
        say(f"  {name}: NOT MEASURED: {e}")
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--blender", default=str(HERE / "snowflake_blender.png"))
    ap.add_argument("--save", help="also write the report to this file")
    a = ap.parse_args(argv)
    lines = []

    def say(text=""):
        lines.append(text)
        print(text)

    say("Snowflake: the photograph, the description and the two builds")
    say("(lengths in arm lengths, centre to tip, unless it says otherwise; a share 'of the ice' is")
    say(" an area as a share of the area of ice in the photograph's average half-arm)")
    say()
    source = HERE / "reference" / "SIA-SIA2013-09114.jpg"
    if not source.is_file() or hashlib.sha256(source.read_bytes()).hexdigest() != PHOTO_SHA256:
        say("report: the exact Smithsonian reference JPEG is missing or has changed")
        return 2
    photo = measure_picture(source, "the photograph", say, halves=True)
    svg, renderer = measure_svg(say)
    blender = measure_picture(a.blender, "the Blender render", say)
    if photo is None:
        say("report: the photograph could not be measured; nothing is reported")
        return 2
    held = json.loads(MEASURED.read_text(encoding="utf-8"))
    described = scene.average()

    # ---- 1 ----
    say("1. THE CRYSTAL IN THE PHOTOGRAPH")
    say(f"   centre {photo['centre'][0]:.4f}, {photo['centre'][1]:.4f} of the picture's width; an arm is "
        f"{photo['arm_length']:.4f} of it;")
    say(f"   the arms point {photo['arm_direction_deg']:.2f} degrees clockwise from the picture's right, and every "
        f"60 from there.")
    say(f"   {'arm':6s}{'reaches':>9s}{'turned':>9s}{'one half differs':>19s}{'the other':>11s}")
    for k, arm in enumerate(photo["arms"]):
        say(f"   {k + 1:<6d}{arm['tip']:>9.3f}{arm['turned_deg']:>+9.2f}{100 * arm['differs'][0]:>17.1f} %"
            f"{100 * arm['differs'][1]:>9.1f} %")
    differs = [v for arm in photo["arms"] for v in arm["differs"]]
    say("   'reaches': of the six arms' average. 'turned': degrees from where six equal arms would put")
    say("   it. 'differs': the area on which that half-arm and the average of all twelve disagree.")
    say(f"   So the arms' lengths spread over {100 * (max(x['tip'] for x in photo['arms']) - min(x['tip'] for x in photo['arms'])):.1f} % "
        f"of their average, their directions over "
        f"{max(x['turned_deg'] for x in photo['arms']) - min(x['turned_deg'] for x in photo['arms']):.2f} degrees,")
    say(f"   and a half-arm differs from the average half-arm on {100 * min(differs):.0f} to {100 * max(differs):.0f} % of the ice "
        f"(mean {100 * sum(differs) / 12:.1f} %).")
    f = photo["field"]
    say(f"   The dark field is a circle of radius {f['radius']:.3f}, its centre {f['offset'][0]:+.3f} across and "
        f"{f['offset'][1]:+.3f} down from the")
    say(f"   crystal's. Its edge was found in {f['found']} of 360 directions; the circle goes through the {f['rays']} that")
    say(f"   agree on one, and nine tenths of the edge lie within {f['ragged']:.3f} of it: it is not quite round.")
    say(f"   Greys, 0 to 1: field {photo['levels']['field']:.3f}, crystal {photo['levels']['crystal']:.3f}, "
        f"card {photo['levels']['card']:.3f}.")
    stale = max(abs(p - q) for row_p, row_q in zip(photo["average"], held["average"]) for p, q in zip(row_p, row_q))
    say(f"   reference/measured.json, which fit.py and the tests read, is this measurement"
        f"{'' if stale < 5e-4 else ': NO, it is STALE (differs by %.4f)' % stale}.")
    say()

    # ---- 2 ----
    say("2. THE DESCRIPTION AGAINST THE PHOTOGRAPH")
    weights = [(i + 0.5) * 0.01 for i in range(len(described))]
    ice = sum(w * sum(row) for w, row in zip(weights, photo["average"]))
    each = [sum(w * sum(abs(p - q) for p, q in zip(row_h, row_d)) for w, row_h, row_d in zip(weights, half, described)) / ice
            for half in photo["halves"]]
    say(f"   the described half-arm differs from the photograph's average half-arm on "
        f"{100 * scene.apart(photo['average'], described):.1f} % of the ice;")
    say(f"   the least any one hard-edged shape could differ from that average is {100 * floor(photo['average']):.1f} %, because the")
    say("   twelve do not agree with each other.")
    say(f"   Against the twelve real half-arms one by one, it differs on {100 * min(each):.0f} to {100 * max(each):.0f} % "
        f"(mean {100 * sum(each) / 12:.1f} %); they differ")
    say(f"   from their own average on {100 * min(differs):.0f} to {100 * max(differs):.0f} % (mean {100 * sum(differs) / 12:.1f} %). "
        f"It describes the average")
    say("   half-arm, not any one of the twelve.")
    al_p, al_d = scene.along(photo["average"]), scene.along(described)
    gap = [abs(p - q) for p, q in zip(al_p, al_d)]
    say(f"   ALONG the arm (share of a twelfth of the circle that is ice, at each hundredth of the arm):")
    say(f"   mean difference {sum(gap) / len(gap):.3f}, largest {max(gap):.2f} at {0.01 * (gap.index(max(gap)) + 0.5):.2f} of the arm.")
    say(f"   {'at':>8s}" + "".join(f"{0.1 * k:>7.1f}" for k in range(1, 11)))
    for name, prof in (("photo", al_p), ("descr.", al_d)):
        say(f"   {name:>8s}" + "".join(f"{sum(prof[10 * k - 5:10 * k + 5]) / 10:>7.2f}" for k in range(1, 11)))
    say("   ACROSS the arm (the ice within 12 degrees of the axis, as a width in arm lengths):")
    say(f"   {'at':>8s}" + "".join(f"{u:>7.2f}" for u in ACROSS))
    for name, grid in (("photo", photo["average"]), ("descr.", described)):
        say(f"   {name:>8s}" + "".join(f"{scene.half_width(grid, u):>7.3f}" for u in ACROSS))
    say()

    # ---- 3 ----
    say("3. THE MEASURING, ON A PICTURE WITH KNOWN ANSWERS")
    size, centre, arm_px, turned = (1400, 1200), (650.3, 580.7), 380.0, 7.3
    known = measure.measure(drawn.picture(size=size, centre=centre, arm_px=arm_px, turned=turned, blur=1.0))
    say(f"   The description drawn plainly, {size[0]} by {size[1]} px, its centre at {centre[0]}, {centre[1]}, an arm of "
        f"{arm_px:.0f} px,")
    say(f"   turned {turned} degrees, blurred by 1 px, and read:")
    say(f"   centre {known['centre'][0] * size[0] - centre[0]:+.2f}, {known['centre'][1] * size[0] - centre[1]:+.2f} px off; "
        f"arm length {100 * (known['arm_length'] * size[0] / arm_px - 1):+.2f} %; direction "
        f"{(known['arm_direction_deg'] - scene.ARM_DIRECTION - turned + 30) % 60 - 30:+.2f} degrees;")
    say(f"   arms reach {min(x['tip'] for x in known['arms']):.4f} to {max(x['tip'] for x in known['arms']):.4f}, turned "
        f"{min(x['turned_deg'] for x in known['arms']):+.2f} to {max(x['turned_deg'] for x in known['arms']):+.2f}; "
        f"half-arms differ on at most {100 * max(v for x in known['arms'] for v in x['differs']):.1f} %;")
    say(f"   average half-arm {100 * scene.apart(described, known['average']):.1f} % from the described one; field radius "
        f"{100 * (known['field']['radius'] / scene.FIELD_RADIUS - 1):+.2f} %.")
    say("   The arm reads short because blur rounds a pointed tip, and the field's radius, counted")
    say("   in arm lengths, reads long by as much. That is what the measuring is good for.")
    say()

    # ---- 4 ----
    say("4. THE BUILDS AGAINST THE DESCRIPTION")
    off, unmeasured = [], (svg is None) + (blender is None)
    rows = {name: disagreements(m) if m else None for name, m in (("SVG", svg), ("Blender", blender))}
    template = disagreements(scene.expected() | dict(arms=[dict(tip=1.0, turned_deg=0.0, differs=[0.0, 0.0])] * 6,
                                                     levels=dict(field=scene.grey("field"), crystal=scene.grey("ice"),
                                                                 card=scene.grey("card"))))
    say(f"   {'':46s}{'SVG':>9s}{'Blender':>9s}{'may be':>9s}")
    for i, (what, _, limit, _) in enumerate(template):
        cells = ""
        for name in ("SVG", "Blender"):
            if rows[name] is None:
                cells += f"{'-':>9s}"
            else:
                _, value, _, ok = rows[name][i]
                cells += f"{value:>9.4f}"
                if not ok:
                    off.append(f"{name}: {what} is {value:.4f}, over {limit}")
        say(f"   {what:46s}{cells}{limit:>9.3f}")
    if svg and blender:
        between = scene.apart(svg["average"], blender["average"])
        say(f"   {'one build against the other, average half-arm':46s}{between:>18.4f}{LIMITS['builds']:>9.3f}")
        if between > LIMITS["builds"]:
            off.append(f"the two builds differ on {between:.4f} of the ice, over {LIMITS['builds']}")
    if svg:
        say(f"   The SVG was rendered by {renderer}; both pictures were read at {measure.WORK} px.")
    say("   The builds were fitted to nothing: they are measured. 'may be' is the limit for a build.")
    say()
    say("5. EACH BUILD AGAINST THE PHOTOGRAPH")
    for name, reading in (("SVG", svg), ("Blender", blender)):
        if reading is None:
            say(f"   {name}: NOT MEASURED")
        else:
            error = scene.apart(photo["average"], reading["average"])
            say(f"   {name}: average half-arm differs from the photograph on {100 * error:.1f} % of the ice.")
    say("   Each image is aligned by its measured centre, orientation and arm length before comparison.")
    say("   The model was fitted to the photo's average: this is not independent validation.")
    say()
    if unmeasured:
        say(f"report: {unmeasured} of the two builds could not be measured; no match is claimed")
        code = 2
    elif off:
        for line in off:
            say(f"report: {line}")
        say("report: a build does NOT match the description")
        code = 1
    else:
        say("report: both builds match the description")
        code = 0
    if a.save:
        Path(a.save).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main())
