"""figure.py -- one jointed figure: a horse in segments, with a rider.

The figure is a list of tapered capsules (capsule.py). Its proportions, the same in every
panel, are a dict:

    trunk     {"rear": [x, y, r], "mid": r, "front": [x, y, r]}: two capsules that meet at
              the trunk's middle, which is the origin the rest is measured from
    attach    where the neck, tail, fore legs, hind legs and the rider's seat join the trunk
    bones     {name: [length, half-width at the near end, half-width at the far end]}
    head_r, head_off, arm_at   the rider's head, and where his arm leaves his back

and a pose is a dict of the numbers in POSE_KEYS. Places are in the panel's inches (scene.py);
every angle is the direction of a bone from its upper end to its lower, in degrees
anticlockwise from the way the mare faces, so a leg hanging straight down is at -90 whatever
the trunk does.

Nothing here is measured: the proportions and poses are FITTED and live in fitted.json; what
is in this file is the structure, and the INVENTED numbers the photograph cannot give.
Standard library only.
"""
from __future__ import annotations

import math

if __package__:
    from . import capsule
else:
    import capsule

FORE = ("humerus", "forearm", "cannon", "pastern")
HIND = ("thigh", "gaskin", "cannon", "pastern")
LEGS = dict(fore=FORE, hind=HIND)
BONES = dict(fore=("humerus", "forearm", "fore_cannon", "fore_pastern"),
             hind=("thigh", "gaskin", "hind_cannon", "hind_pastern"))
POSE_KEYS = (
    "trunk_u", "trunk_v", "trunk_pitch", "neck", "head", "tail1", "tail2",
    *(f"fore_{s}_{b}" for s in "ab" for b in FORE),
    *(f"hind_{s}_{b}" for s in "ab" for b in HIND),
    "seat_du", "seat_dv", "rider_hips", "rider_torso", "rider_arm", "rider_thigh",
)
PLACES = ("trunk_u", "trunk_v", "seat_du", "seat_dv")          # inches; the rest are degrees

# The turn at each joint of a leg, from the bone above to the bone below, least and most, in
# degrees: an elbow and a hock close forward, a knee and a stifle backward, and a fetlock
# gives both ways. Wide enough for a gallop; a fit is held inside them.            INVENTED
JOINT_LIMITS = dict(
    fore=((-10.0, 160.0), (-160.0, 12.0), (-130.0, 80.0)),
    hind=((-165.0, -5.0), (-12.0, 160.0), (-130.0, 80.0)),
)
# A leg hanging at rest, to which a bone nothing can be seen of is left.          INVENTED
NEUTRAL = dict(neck=50.0, head=-45.0, tail1=215.0, tail2=230.0,
               humerus=-100.0, forearm=-88.0, fore_cannon=-88.0, fore_pastern=-60.0,
               thigh=-65.0, gaskin=-115.0, hind_cannon=-85.0, hind_pastern=-55.0)
RIDER_SHIN = -105.0        # the rider's lower leg, from the trunk's line: dark on dark, unseen   INVENTED
EAR = 118.0                # the ear, from the line of the head                                  INVENTED
DARK = ("horse", "rider")  # the tones that make the silhouette
# How far each group stands toward the camera from the plane the figure is drawn in, in
# inches, for a builder that works in three dimensions. Which of a pair of legs is the
# nearer cannot be told from a silhouette: "a" is put nearer.                      INVENTED
DEPTH = dict(tail=0.0, trunk=0.0, neck=0.0, head=0.0, fore_b=-5.0, hind_b=-5.5, fore_a=5.0, hind_a=5.5,
             rider=0.0, rider_leg=9.0, rider_arm=7.0)
THICKNESS = 0.8            # a solid's depth as a share of its width                             INVENTED


def turn(p, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return (p[0] * c - p[1] * s, p[0] * s + p[1] * c)


def step(p, length, deg):
    return (p[0] + length * math.cos(math.radians(deg)), p[1] + length * math.sin(math.radians(deg)))


def wrap(deg):
    return (deg + 180.0) % 360.0 - 180.0


def capsules(pose, f, shirt_dark=None):
    """The figure in one pose -> its parts, back to front. Each is a dict: `name`, `bone` (which
    of the figure's bones it is: the same bone in another place has the same shape), the ends
    `a` and `b` and the half-widths `ra` and `rb`, `angle`, `tone` and `group`."""
    dark_shirt = bool(pose.get("shirt_dark", False)) if shirt_dark is None else shirt_dark
    origin, pitch = (pose["trunk_u"], pose["trunk_v"]), pose["trunk_pitch"]

    def place(p):
        q = turn(p, pitch)
        return (origin[0] + q[0], origin[1] + q[1])

    parts = []

    def part(name, bone, a, ra, b, rb, tone, group):
        parts.append(dict(name=name, bone=bone, a=a, ra=ra, b=b, rb=rb, tone=tone, group=group,
                          angle=math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))))

    def chain(start, bones, angles, tone, group, names=None):
        at = start
        for i, (bone, angle) in enumerate(zip(bones, angles)):
            length, ra, rb = f["bones"][bone]
            end = step(at, length, angle)
            part(names[i] if names else bone, bone, at, ra, end, rb, tone, group)
            at = end
        return at

    def legs(side):
        for limb in ("hind", "fore"):
            chain(place(f["attach"][limb]), BONES[limb], [pose[f"{limb}_{side}_{b}"] for b in LEGS[limb]],
                  "horse", f"{limb}_{side}", [f"{limb}_{side}_{b}" for b in LEGS[limb]])

    legs("b")                                                   # the far pair, behind everything
    chain(place(f["attach"]["tail"]), ("tail1", "tail2"), (pose["tail1"], pose["tail2"]), "horse", "tail")
    rear, front, mid = f["trunk"]["rear"], f["trunk"]["front"], f["trunk"]["mid"]
    part("trunk_rear", "trunk_rear", place(rear[:2]), rear[2], origin, mid, "horse", "trunk")
    part("trunk_front", "trunk_front", origin, mid, place(front[:2]), front[2], "horse", "trunk")
    poll = chain(place(f["attach"]["neck"]), ("neck",), (pose["neck"],), "horse", "neck")
    chain(poll, ("ear",), (pose["head"] + EAR,), "horse", "head")
    chain(poll, ("head",), (pose["head"],), "horse", "head")
    # the rider: his seat moves on the mare's back
    seat = place((f["attach"]["seat"][0] + pose["seat_du"], f["attach"]["seat"][1] + pose["seat_dv"]))
    waist = step(seat, f["bones"]["rider_hips"][0], pose["rider_hips"])
    shoulders = chain(waist, ("rider_torso",), (pose["rider_torso"],), "rider" if dark_shirt else "shirt", "rider")
    chain(seat, ("rider_hips",), (pose["rider_hips"],), "rider", "rider")
    centre = step(shoulders, f["head_off"], pose["rider_torso"])
    part("rider_head", "rider_head", centre, f["head_r"], centre, f["head_r"], "rider", "rider")
    legs("a")                                                   # the near pair
    chain(seat, ("rider_thigh", "rider_shin"), (pose["rider_thigh"], pitch + RIDER_SHIN), "rider", "rider_leg")
    elbow = step(waist, f["arm_at"] * f["bones"]["rider_torso"][0], pose["rider_torso"])
    chain(elbow, ("rider_arm",), (pose["rider_arm"],), "rider", "rider_arm")
    return parts


def bends(pose):
    """The turn at each joint of each leg -> {leg: (three turns)}."""
    out = {}
    for limb, bones in LEGS.items():
        for side in "ab":
            angles = [pose[f"{limb}_{side}_{b}"] for b in bones]
            out[f"{limb}_{side}"] = tuple(wrap(b - a) for a, b in zip(angles, angles[1:]))
    return out


def beyond_limits(pose):
    """By how many degrees each joint is outside JOINT_LIMITS -> {leg: (three excesses)}."""
    return {leg: tuple(max(lo - t, t - hi, 0.0) for t, (lo, hi) in zip(turns, JOINT_LIMITS[leg[:4]]))
            for leg, turns in bends(pose).items()}


def inside(p, parts):
    """Is a point on the silhouette? The last part painted over it decides."""
    for c in reversed(parts):
        if capsule.distance(p, c["a"], c["ra"], c["b"], c["rb"]) <= 0.0:
            return c["tone"] in DARK
    return False


def box_of(parts):
    """(left, bottom, right, top) of the dark parts."""
    boxes = [capsule.bounds(c["a"], c["ra"], c["b"], c["rb"]) for c in parts if c["tone"] in DARK]
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
