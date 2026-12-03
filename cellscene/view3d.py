"""A camera, and what a sphere looks like through it.

For scenes that are described in three dimensions and drawn flat: a planet lit by a sun, a
ground seen at a slant. Everything here turns 3D positions into page points; nothing draws.

    cam = Camera(position, right, up, forward, focal=4.5, box=(0, 0, 1500, 1500))
    x, y, depth = cam.project(point)
    outline = sphere_outline(cam, centre, radius)                  # the disc's edge on the page
    loops = shade_region(cam, centre, radius, toward_sun, 0.0)     # the night side of it
    loop = ring_on_sphere(cam, centre, radius, normals)            # a coastline, a marking
    m = cam.affine(point, ex, ey)                                  # an instance's matrix there

Vectors are 3-tuples in any one unit. The page is in page pixels with y down, like the rest of
the package. Standard library only.
"""
from __future__ import annotations

import math


# ---- vectors ---------------------------------------------------------------------------------
def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def vadd(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def vsub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def vmul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def length(a):
    return math.sqrt(dot(a, a))


def unit3(a):
    n = length(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def rotate(v, axis, degrees):
    """v turned about a unit axis, right-handed (Rodrigues)."""
    q = math.radians(degrees)
    c, s = math.cos(q), math.sin(q)
    return vadd(vadd(vmul(v, c), vmul(cross(axis, v), s)), vmul(axis, dot(axis, v) * (1 - c)))


def perpendiculars(axis):
    """Two unit vectors a, b with (a, b, axis) right-handed."""
    a = unit3(cross((0.0, 0.0, 1.0) if abs(axis[2]) < 0.9 else (1.0, 0.0, 0.0), axis))
    return a, cross(axis, a)


# ---- the camera ------------------------------------------------------------------------------
class Camera:
    """A pinhole camera.

    position            where it is
    right, up, forward  its three axes, unit and mutually perpendicular (right = forward x up)
    focal               focal length in units of the frame's WIDTH: lens / film width
    box                 (x0, y0, x1, y1), the page pixels the frame fills
    """

    def __init__(self, position, right, up, forward, focal, box):
        self.position, self.focal, self.box = tuple(position), float(focal), tuple(box)
        self.right, self.up, self.forward = unit3(right), unit3(up), unit3(forward)
        for a, b in ((self.right, self.up), (self.up, self.forward), (self.forward, self.right)):
            if abs(dot(a, b)) > 1e-9:
                raise ValueError("a camera's axes must be perpendicular to one another")
        if dot(cross(self.forward, self.up), self.right) < 0.999999:
            raise ValueError("a camera's right axis must be forward x up (a mirrored camera)")
        x0, y0, x1, y1 = self.box
        self.cx, self.cy, self.scale = (x0 + x1) / 2, (y0 + y1) / 2, self.focal * (x1 - x0)

    def project(self, point):
        """-> (x, y, depth) on the page, or None for a point behind the camera."""
        return self.project_direction(vsub(point, self.position))

    def project_direction(self, d):
        """The same for a direction: where a point infinitely far that way would appear."""
        z = dot(d, self.forward)
        if z <= 0:
            return None
        return (self.cx + self.scale * dot(d, self.right) / z,
                self.cy - self.scale * dot(d, self.up) / z, z)

    def ray(self, x, y):
        """The unit direction that lands on page point (x, y)."""
        return unit3(vadd(vmul(self.forward, self.scale),
                          vadd(vmul(self.right, x - self.cx), vmul(self.up, self.cy - y))))

    def affine(self, point, ex, ey):
        """The SVG matrix (a, b, c, d, e, f) that carries a flat unit shape to the page as if it
        lay at `point` with its x axis along the 3D vector ex and its y axis along ey: the
        projection's own derivative there. Exact at the point, and a good stand-in across a
        shape that is small beside its distance."""
        d = vsub(point, self.position)
        z = dot(d, self.forward)
        if z <= 0:
            raise ValueError("the point is behind the camera")
        x, y = dot(d, self.right), dot(d, self.up)

        def step(e):
            ez = dot(e, self.forward)
            return (self.scale * (dot(e, self.right) * z - x * ez) / (z * z),
                    -self.scale * (dot(e, self.up) * z - y * ez) / (z * z))

        (a, b), (c, dd) = step(ex), step(ey)
        return (a, b, c, dd, self.cx + self.scale * x / z, self.cy - self.scale * y / z)

    def hit_sphere(self, x, y, centre, radius):
        """Where the ray through page point (x, y) first meets a sphere, or None."""
        d = self.ray(x, y)
        oc = vsub(self.position, centre)
        b = dot(oc, d)
        disc = b * b - (dot(oc, oc) - radius * radius)
        if disc < 0:
            return None
        t = -b - math.sqrt(disc)
        return vadd(self.position, vmul(d, t)) if t > 0 else None

    def in_frame(self, x, y, margin=0.0):
        x0, y0, x1, y1 = self.box
        return x0 - margin <= x <= x1 + margin and y0 - margin <= y <= y1 + margin


# ---- a sphere seen through it ----------------------------------------------------------------
def _sight(camera, centre, radius):
    """-> (unit vector from the sphere's centre to the camera, cosine of the angle from that
    vector to the edge of what the camera sees). A surface normal n is in view when n . c
    exceeds that cosine: nearer than a hemisphere, and much nearer for a camera close by."""
    to_camera = vsub(camera.position, centre)
    distance = length(to_camera)
    if distance <= radius:
        raise ValueError("the camera is inside the sphere")
    return unit3(to_camera), radius / distance


def circle_about(axis, cosine, n, start=0.0, stop=2 * math.pi, closed=True):
    """Unit vectors at a fixed angle from an axis (given as that angle's cosine): a circle on
    the unit sphere. Cosine 0 about the direction of the light is the terminator."""
    a, b = perpendiculars(axis)
    sine = math.sqrt(max(0.0, 1 - cosine * cosine))
    steps = n if closed else n + 1
    return [vadd(vmul(axis, cosine),
                 vmul(vadd(vmul(a, math.cos(t)), vmul(b, math.sin(t))), sine))
            for t in (start + (stop - start) * i / n for i in range(steps))]


def sphere_edge(camera, centre, radius, n=360):
    """Unit vectors from the sphere's centre to the points of its edge as the camera sees it,
    in order round the line of sight."""
    c, cosine = _sight(camera, centre, radius)
    return circle_about(c, cosine, n)


def sphere_outline(camera, centre, radius, n=360):
    """The sphere's edge as the camera sees it -> [(x, y)], or None where a point of it is
    behind the camera. Under perspective the edge is the circle where sight lines graze the
    sphere, which is nearer than its widest circle; for a close camera that matters."""
    out = []
    for normal in sphere_edge(camera, centre, radius, n):
        p = camera.project(vadd(centre, vmul(normal, radius)))
        out.append(p and (p[0], p[1]))
    return out


def in_view(camera, centre, radius, normal, margin=0.0):
    """Is the surface point with this unit normal on the side the camera sees?"""
    c, cosine = _sight(camera, centre, radius)
    return dot(normal, c) > cosine + margin


def _crossing(f, t0, t1):
    """A root of f between t0 and t1, where f changes sign."""
    f0 = f(t0)
    for _ in range(60):
        mid = (t0 + t1) / 2
        if (f(mid) > 0) == (f0 > 0):
            t0 = mid
        else:
            t1 = mid
    return (t0 + t1) / 2


def _run(flags):
    """-> (first, last) indices of the one unbroken run of True in a ring of flags."""
    n = len(flags)
    first = next(i for i in range(n) if flags[i] and not flags[i - 1])
    last = first
    while flags[(last + 1) % n]:
        last += 1
    return first, last          # last may run past n: it is an index round the ring


def shade_region(camera, centre, radius, toward_light, level, n=180):
    """The part of the sphere's visible face where the light strikes at a cosine of `level` or
    less -> a list of loops of page points, to be filled with the even-odd rule. level 0 is
    the night side; a level near 1 is everything but a small cap under the light.

    The edge of that part is a circle on the sphere (all the places the light strikes at one
    angle), cut off where it passes out of view, and closed along the sphere's edge."""
    light = unit3(toward_light)
    c, cosine = _sight(camera, centre, radius)

    def page(normal):
        p = camera.project(vadd(centre, vmul(normal, radius)))
        if p is None:
            raise ValueError("part of the sphere is behind the camera")
        return (p[0], p[1])

    edge = circle_about(c, cosine, n)
    if level >= 1:
        return [[page(v) for v in edge]]
    if level <= -1:
        return []
    ring = circle_about(light, level, n)
    seen = [dot(v, c) > cosine for v in ring]
    dark = [dot(v, light) <= level for v in edge]
    if all(seen):                # the bright cap is wholly in view: the face with a hole in it
        return [[page(v) for v in edge], [page(v) for v in ring]]
    if not any(seen):            # the dividing circle is out of view: all one side
        return [[page(v) for v in edge]] if all(dark) else []

    two_pi = 2 * math.pi
    a, b = _run(seen)            # the stretch of the dividing circle that is in view
    t0 = _crossing(lambda t: dot(circle_about(light, level, 1, t, t, False)[0], c) - cosine,
                   (a - 1) * two_pi / n, a * two_pi / n)
    t1 = _crossing(lambda t: dot(circle_about(light, level, 1, t, t, False)[0], c) - cosine,
                   b * two_pi / n, (b + 1) * two_pi / n)
    arc = circle_about(light, level, max(8, b - a + 2), t0, t1, False)
    a, b = _run(dark)            # the stretch of the sphere's edge on the dark side
    s0 = _crossing(lambda t: level - dot(circle_about(c, cosine, 1, t, t, False)[0], light),
                   (a - 1) * two_pi / n, a * two_pi / n)
    s1 = _crossing(lambda t: level - dot(circle_about(c, cosine, 1, t, t, False)[0], light),
                   b * two_pi / n, (b + 1) * two_pi / n)
    rim = circle_about(c, cosine, max(8, b - a + 2), s0, s1, False)
    loop = [page(v) for v in arc]
    rim_page = [page(v) for v in rim]
    if math.dist(loop[-1], rim_page[0]) > math.dist(loop[-1], rim_page[-1]):
        rim_page.reverse()
    return [loop + rim_page]


def clamp_to_view(camera, centre, radius, normal):
    """A normal that is out of view, slid along the sphere to the nearest point of its edge.
    Draw an outline that runs round the back of a sphere with every hidden point clamped like
    this and the hidden part folds flat onto the edge."""
    c, cosine = _sight(camera, centre, radius)
    along = dot(normal, c)
    if along > cosine:
        return normal
    side = vsub(normal, vmul(c, along))
    if length(side) < 1e-12:                       # dead behind: any point of the edge
        side = perpendiculars(c)[0]
    return vadd(vmul(c, cosine), vmul(unit3(side), math.sqrt(1 - cosine * cosine)))


def ring_on_sphere(camera, centre, radius, normals, step=2.0):
    """A closed ring drawn on a sphere -> its loop on the page, or None when the camera sees
    none of it. `normals` are unit vectors from the sphere's centre through the ring's corners.

    Where the ring passes behind the sphere, the loop runs along the sphere's edge instead,
    the same way round as the hidden stretch went and by the same net turn, so that filling
    the loop fills exactly the part of the ring's inside that is in view. (Sliding each hidden
    corner to the edge by itself would do nearly that, but a hidden stretch that wanders to
    and fro leaves hairlines along the edge.) Keep the corners close together: the last side
    before the edge is drawn straight."""
    c, cosine = _sight(camera, centre, radius)
    seen = [dot(v, c) > cosine for v in normals]
    if not any(seen):
        return None

    def page(v):
        q = camera.project(vadd(centre, vmul(v, radius)))
        return (q[0], q[1])

    if all(seen):
        return [page(v) for v in normals]
    a, b = perpendiculars(c)
    sine = math.sqrt(1 - cosine * cosine)

    def turn(v):                # the angle of a corner round the line of sight
        return math.atan2(dot(v, b), dot(v, a))

    first = next(i for i in range(len(normals)) if seen[i] and not seen[i - 1])
    ring, flags = normals[first:] + normals[:first], seen[first:] + seen[:first]
    out, i = [], 0
    while i < len(ring):
        if flags[i]:
            out.append(page(ring[i]))
            i += 1
            continue
        j = i
        while j < len(ring) and not flags[j]:
            j += 1
        start = at = turn(ring[i])
        total = 0.0
        for v in ring[i + 1:j]:
            now = turn(v)
            total += (now - at + math.pi) % (2 * math.pi) - math.pi
            at = now
        pieces = max(1, math.ceil(abs(total) / math.radians(step)))
        for k in range(pieces + 1):
            t = start + total * k / pieces
            out.append(page(vadd(vmul(c, cosine),
                                 vmul(vadd(vmul(a, math.cos(t)), vmul(b, math.sin(t))), sine))))
        i = j
    return out
