"""
G-91: the pickaxe, five complete models, and what it shares with the axe (build_tool_axe_g91.py): handles, grips, collars, straps, lashings.

  blender --background --factory-startup --python Tools/Blender/build_tool_pick_g91.py -- [1..5] [bake] [draft] [look] [near] [icon]
      draft: the chosen levels side by side with the procedural materials; look: the baked ones, and one near picture each

The point is on +x, the chisel on -x. Hands: z 0.16-0.25 and 0.41-0.49, there the handle with its grip is 0.049-0.055 by 0.042-0.047.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tool_kit_g91 import PI, Shaft, Tool, baked, icon, studio, words                              # noqa: E402

Z = 0.74                                                                                           # the middle of the head
FRONT, BACK = -PI / 2, PI / 2                                                                      # the two faces of a tool, as angles round the handle


def lerp(a, b, u):
    return a + (b - a) * u


def smooth(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def through(rows, t):
    """What a smooth curve through rows (t, a, b, ...) is at t"""
    if t <= rows[0][0]:
        return rows[0][1:]
    for i in range(len(rows) - 1):
        a, b = rows[i], rows[i + 1]
        if t <= b[0]:
            p, q, u = rows[max(0, i - 1)], rows[min(len(rows) - 1, i + 2)], (t - a[0]) / max(1e-9, b[0] - a[0])
            m = [(y - x) / max(1e-9, b[0] - p[0]) * (b[0] - a[0]) for x, y in zip(p[1:], b[1:])]
            n = [(y - x) / max(1e-9, q[0] - a[0]) * (b[0] - a[0]) for x, y in zip(a[1:], q[1:])]
            h = (2 * u ** 3 - 3 * u * u + 1, u ** 3 - 2 * u * u + u, 3 * u * u - 2 * u ** 3, u ** 3 - u * u)
            return tuple(h[0] * x + h[1] * mx + h[2] * y + h[3] * my for x, mx, y, my in zip(a[1:], m, b[1:], n))
    return rows[-1][1:]


# -- shared: things that lie on a surface f(q, t, out) -------------------------------------------------------------------------
def on(f, q, t, out=0.0):
    """A point on a surface and the way it faces there"""
    p = f(q, t, out)
    return p, (f(q, t, out + 0.01) - p).normalized()


def round_handle(sh, g0=0.0):
    """The surface of a handle: q is an angle from g0, t the height"""
    return lambda q, t, out: sh.at(t, g0 + q, out)


def skin(a, f, rows, thick, mat, m=5, sink=0.002, edge=0.0015):
    """A plate that follows a surface: rows of (t, from q, to q); its rim is bevelled"""
    e = min(edge, thick * 0.45)
    t0, t1 = rows[0][0], rows[-1][0]
    rows = [(rows[0], e)] + [((t0 + (rows[1][0] - t0) * 0.12, *rows[0][1:]), 0)] + [(r, 0) for r in rows[1:-1]] + [((t1 - (t1 - rows[-2][0]) * 0.12, *rows[-1][1:]), 0)] + [(rows[-1], e)]
    out = []
    for (t, lo, hi), low in rows:
        w = (hi - lo) * 0.06
        qs = [lo] + [lerp(lo + w, hi - w, j / (m - 2)) for j in range(m - 1)] + [hi]
        out.append([f(q, t, thick - (e if j in (0, m) else low)) for j, q in enumerate(qs)] + [f(hi, t, -sink), f(lo, t, -sink)])
    a.loft(out, mat, angle=0.7)


def collar(a, sh, lo, hi, thick, mat, segs=28, b=0.003, belly=0.0, sink=0.002):
    """A sleeve round the handle between two lines that may wave: lo and hi are heights or functions of the angle"""
    lo, hi = (x if callable(x) else (lambda g, x=x: x) for x in (lo, hi))
    rows = []
    for k in range(segs):
        g = 2 * PI * k / segs
        l, h = lo(g), hi(g)
        mid = [(lerp(l + b, h - b, u), thick + belly * 4 * u * (1 - u)) for u in ((0.25, 0.5, 0.75) if belly else ())]
        rows.append([sh.at(z, g, o) for z, o in [(l, -sink), (l, thick - b), (l + b, thick)] + mid + [(h - b, thick), (h, thick - b), (h, -sink)]])
    a.loft(rows, mat, closed=True, angle=0.6)


def turned_end(a, sh, z, rows, mat, segs=18):
    """A cap or a pommel: rows of (height, scale, out) whose outline is the handle's at z"""
    _, _, cx, cy = sh.row(z)
    out = []
    for h, f, o in rows:
        out.append([Vector((cx + (p.x - cx) * f, cy + (p.y - cy) * f, h)) for p in (sh.at(z, 2 * PI * k / segs, o) for k in range(segs))])
    a.loft(out, mat, angle=0.55)


def handle(a, sh, mat, cracks=(), segs=16, step=0.042):
    """The handle, with cracks (from z, to z, angle, depth) that run along the grain"""
    z0, z1 = sh.rows[0][0], sh.rows[-1][0]
    n = round((z1 - z0) / step)
    gs = [2 * PI * k / segs - PI for k in range(segs)]
    for c in cracks:
        gs = [g for g in gs if abs(math.remainder(g - c[2], 2 * PI)) > 0.26] + [c[2] - 0.12, c[2], c[2] + 0.12]
    gs.sort()

    def point(z, g, o):
        for c0, c1, g0, deep in cracks:
            u = (z - c0) / (c1 - c0)
            if abs(g - g0) < 0.13 and 0 < u < 1:
                k = math.sin(PI * u) ** 0.6
                if g == g0:
                    o -= deep * k
                g = g0 + 0.10 * math.sin(z * 46) + (g - g0) * (0.35 + 0.65 * k)
        return sh.at(z, g, o)
    zs = [(z0, -0.009), (z0 + 0.003, -0.003), (z0 + 0.010, 0.0)] + [(lerp(z0, z1, i / n), 0.0) for i in range(1, n)] + [(z1 - 0.009, 0.0), (z1 - 0.003, -0.003), (z1, -0.008)]
    a.loft([[point(z, g, o) for g in gs] for z, o in zs], mat, angle=0.8)


def wedge(a, sh, mat, x=0.0, size=(0.074, 0.011, 0.030), rise=0.004, lean=0.0):
    """Driven into the top of the handle to spread it in the eye"""
    z = sh.rows[-1][0]
    a.box(size, (x + sh.row(z)[2], 0, z + rise - size[2] / 2), mat, rot=(0, lean, 0), bevel=0.002)


def bolted(a, f, q, t, out, r, mat="tk_steel", washer="tk_steel", density=1.0):
    p, n = on(f, q, t, out)
    a.nut(p, n, mat, r, washer)


def knot(a, f, q, t, mat, r=0.0085, tails=((0.5, 0.055), (-0.2, 0.040)), wide=0.0):
    """A knot with loose ends: cord (wide=0) or strips of cloth or leather"""
    p, n = on(f, q, t, r * 0.5)
    a.sphere(r, p, mat, scale=(1.15, 0.9, 1.0), u=8, v=6)
    for side, long in tails:
        steps = 5
        pts = [f(q + side * (0.25 + 0.75 * i / steps), t - long * (i / steps) ** 1.15, 0.0045 + 0.007 * math.sin(PI * min(1, i / steps * 1.15)) + 0.002) for i in range(steps + 1)]
        if not wide:
            a.tube(pts, r * 0.42, mat, segs=6)
            continue
        rows = []
        for i, c in enumerate(pts):
            d = (pts[min(steps, i + 1)] - pts[max(0, i - 1)]).normalized()
            nn = on(f, q + side * i / steps, t - long * i / steps)[1]
            s, w = d.cross(nn).normalized(), wide * (0.45 + 0.55 * min(1, i / 2.0))
            rows.append([c - s * w - nn * 0.001, c - s * w + nn * 0.0012, c + nn * 0.0026, c + s * w + nn * 0.0012, c + s * w - nn * 0.001])
        a.loft(rows, mat)


def bent_nail(a, p, n, turn, mat="tk_iron_rust", long=0.030, r=0.0030):
    """Hammered over instead of driven home"""
    p, n, d = Vector(p), Vector(n).normalized(), Vector(turn).normalized()
    top = p + n * r * 1.2 + d * long
    a.tube([p - n * 0.004, p + n * 0.004, p + n * r * 1.7 + d * r * 2.5, p + n * r * 1.4 + d * long * 0.6, top], r, mat, segs=6)
    a.cyl(r * 2.0, r * 1.0, top, mat, rot=Vector((0, 0, 1)).rotation_difference((d + n * 0.35).normalized()).to_matrix().to_4x4(), segs=8)


def grip(a, sh, z0, z1, mat, thick=0.0042, thread="tk_thread", rows=(True, True), lace=5):
    """A sleeve of leather sewn on: a row of stitches at each end, its two edges laced together at the back"""
    collar(a, sh, z0, z1, thick, mat, segs=20, b=0.0015)
    for z, yes in ((z0 + 0.009, rows[0]), (z1 - 0.009, rows[1])):
        if yes:
            gs = [2 * PI * k / 24 for k in range(25)]
            a.seam([sh.at(z, g, thick + 0.0004) for g in gs], [sh.normal(z, g + PI / 24) for g in gs[:-1]], thread, long=0.0085, gap=0.0052, r=0.0012)
    f = round_handle(sh, PI)
    skin(a, f, [(z0 + 0.001, -0.02, 0.02), (z1 - 0.001, -0.02, 0.02)], thick + 0.0004, "tk_wood_old", m=3, edge=0.0002)
    for i in range(lace):
        z = lerp(z0 + 0.024, z1 - 0.024, i / max(1, lace - 1))
        for s in (-1, 1):
            p, q = f(-0.22 * s, z - 0.0085, thick + 0.0010), f(0.22 * s, z + 0.0085, thick + 0.0010)
            a.tube([p - (sh.normal(z, PI)) * 0.002, p.lerp(f(0, z, thick + 0.0026), 0.5), f(0, z, thick + 0.0030), q.lerp(f(0, z, thick + 0.0026), 0.5), q - sh.normal(z, PI) * 0.002], 0.0015, thread, segs=5)


def strap_grip(a, sh):
    """Level 2: a leather strap wound round the handle, its ends tied down with cord"""
    a.wrap(sh, 0.128, 0.306, "tk_leather", wide=0.027, thick=0.0042, segs=14)
    a.cord(sh, 0.110, 0.130, 0.0036, "tk_cord", segs=12, sides=5)
    a.cord(sh, 0.302, 0.322, 0.0036, "tk_cord", segs=12, sides=5)
    knot(a, round_handle(sh, FRONT + 0.45), 0, 0.312, "tk_cord", 0.0082, tails=((0.45, 0.056), (-0.25, 0.044)))


def langets(a, sh, z0, z1, mat, bolts, wide=0.30, thick=0.0042, nut="tk_steel", washer="tk_brass_old", r=0.0085, tip=1.0):
    """Straps down both faces of the handle: a leaf at the end, broad where a bolt goes through"""
    zs = sorted(bolts)
    rows = [(z0, 0.03 * tip), (z0 + 0.008, wide * 0.50), (z0 + 0.018, wide * 0.86)]
    for i, z in enumerate(zs):
        rows += [(z, wide)] + ([(lerp(z, zs[i + 1], u), wide * w) for u, w in ((0.35, 0.72), (0.65, 0.72))] if i + 1 < len(zs) else [(z + 0.026, wide * 0.78)])
    rows += [(z1, wide * 1.05)]
    for g in (FRONT, BACK):
        f = round_handle(sh, g)
        skin(a, f, [(z, -w, w) for z, w in rows], thick, mat, m=5)
        for z in zs:
            bolted(a, f, 0, z, thick, r, nut, washer)


# -- the head of a pick --------------------------------------------------------------------------------------------------------
def _round(half):
    """Points (y, up) down the +y side, then the same up the other"""
    return half + [(-y, -u) for y, u in half]


SHAPES = {"body": _round([(0, 1), (0.5, 1), (0.93, 0.62), (1, 0.46), (1, 0.24), (1, -0.24), (1, -0.46), (0.93, -0.62), (0.5, -1)]),
          "spike": _round([(0, 1), (0.25, 0.75), (0.5, 0.5), (0.72, 0.28), (0.97, 0.05), (0.97, -0.05), (0.72, -0.28), (0.5, -0.5), (0.25, -0.75)]),
          "flat": _round([(0, 1), (0.6, 1), (0.96, 1), (1, 0.7), (1, 0.24), (1, -0.24), (1, -0.7), (0.96, -1), (0.6, -1)])}
SIDE = [0, 1, 1.35, 1.7, 2, 2.5, 3, 3.5, 4, 4.17, 4.33, 4.5, 4.67, 4.83, 5, 5.5, 6, 6.5, 7, 7.3, 7.65, 8]
WAVES = [(0, 1.0), (0.10, 0.95), (0.20, 0.62), (0.30, 0.26), (0.40, 0.24), (0.50, 0.50), (0.60, 0.62), (0.70, 0.50), (0.85, 0.12), (1.0, 0.0)]   # the border of a tip, from the middle of its side to its top


class Arm:
    """One arm of the head. rows: (distance from the eye's middle, half height, half width); it rises by lift and then falls by drop.
    k runs round its section: 0 the top, 4.5 the middle of the +y side, 9 below, 13.5 the middle of the -y side"""
    def __init__(self, side, reach, lift, drop, rows, tip, power=2.0, flute=0.0, spine=0.0, facet=0.55):
        self.side, self.reach, self.lift, self.drop, self.rows, self.tip, self.power = side, reach, lift, drop, rows, tip, power
        self.flute, self.spine, self.facet = flute, spine, facet

    def centre(self, d):
        u = d / self.reach
        return Vector((self.side * d, 0, Z + self.lift * (1 - math.cos(PI * min(1, u / 0.55))) / 2 - self.drop * u ** self.power))

    def section(self, d):
        h, w = through(self.rows, d)
        u = d / self.reach
        on_ = smooth((d - 0.045) / 0.03) * smooth((self.facet + 0.05 - u) / 0.16)                  # flute and spine run out in the eye and at the tip
        t, res = smooth((u - self.facet) / 0.14), []
        for k, ((y, v), (y1, v1)) in enumerate(zip(SHAPES["body"], SHAPES[self.tip])):
            if k in (4, 5, 13, 14):
                y *= 1 - self.flute * on_
            if k == 0:
                v += self.spine * on_
            res.append((lerp(y, y1, t) * w, lerp(v, v1, t) * h))
        return res

    def at(self, d, k, out=0.0):
        i, u = int(k) % 18, k % 1
        s = self.section(d)

        def corner(j):
            p, a, b = (Vector(s[x % 18]) for x in (j, j - 1, j + 1))
            m, n = (p - a), (b - p)
            m, n = Vector((-m.y, m.x)).normalized(), Vector((-n.y, n.x)).normalized()
            q = (m + n).normalized() if (m + n).length > 1e-4 else m
            return p + q * (out / max(0.6, q.dot(m)))
        y, v = corner(i).lerp(corner(i + 1), u) if u else corner(i)
        t = (self.centre(d + 0.002) - self.centre(max(0, d - 0.002))).normalized() * self.side
        return self.centre(d) + Vector((-t.z, 0, t.x)) * v + Vector((0, y, 0))

    def face(self, s):
        """The surface of its side (s = 1: +y): q goes from its lower edge (-1) to its upper one (1), t outwards along the arm"""
        return lambda q, t, out: self.at(t, 4.5 - 2.0 * q if s > 0 else 13.5 + 2.0 * q, out)

    def steps(self, d0, d1, n):
        return [lerp(d0, d1, i / n) for i in range(n + 1)]


def rows_of(end, eye, root, tip, mid=0.74, last=0.42, flare=1.0, neck=0.095):
    """The rows of an arm: the eye, its root and tip as (half height, half width)"""
    at = lambda f: neck + (end - neck) * f
    return [(0, *eye), (0.030, eye[0], eye[1] * 0.97), (0.064, lerp(root[0], eye[0], 0.45), lerp(root[1], eye[1], 0.42)), (neck, *root),
            (at(0.45), root[0] * mid, root[1] * lerp(0.9, 1.0, flare - 1)), (at(0.78), root[0] * last, lerp(root[1], tip[1], 0.42)), (end, *tip)]


def head(a, point, chisel, mat, ends=(1.0, 1.0), rough=0.0, chips=()):
    """Point, eye and chisel in one piece. rough: how uneven the smith left it; chips: (k, metres) broken out of the chisel's edge"""
    r, sections = a.rng, []
    for arm, end, n in ((chisel, ends[1], 12), (point, ends[0], 16)):
        ds = [0.0, 0.022, 0.045, 0.068, 0.090] + arm.steps(0.118, arm.reach * end, n - 4)
        rows = []
        for i, d in enumerate(ds):
            lump = 1 + rough * r.uniform(-9, 9) if 0.06 < d < arm.reach * 0.97 else 1.0
            row = []
            for k in range(18):
                back = dict(chips).get(k, 0.0) if arm is chisel and i == len(ds) - 1 else 0.0
                row.append(arm.at(d - back, k, (lump - 1) * 0.03 + (rough * 0.13 * r.uniform(-1, 1) if rough else 0.0)))
            rows.append(row)
        sections = rows[::-1] if arm is chisel else sections + rows[1:]
    a.loft(sections, mat, angle=0.5)


def tip(a, arm, start, mat, thick=0.0055, wave=0.018, n=6, over=0.0025, rivets="tk_steel", r=0.0062, rivet_at=(0.0,)):
    """A ground tip riveted on: it fits over the arm like a thimble, its border in waves"""
    ks = SIDE + [9 + k for k in SIDE]

    def border(k):
        return start - wave * through(WAVES, abs(arm_u(k)))[0]
    rows = []
    for i, (t, o) in enumerate([(0, -0.002), (0, thick - 0.0018), (0.02, thick)] + [(j / n, lerp(thick, over, (j / n) ** 1.5)) for j in range(1, n + 1)]):
        rows.append([arm.at(lerp(border(k), arm.reach, t) + (0.0025 if i == 2 else 0), k, o) for k in ks])
    a.loft(rows, mat, angle=0.42)
    for s in (-1, 1):
        for q in rivet_at:
            p, m = on(arm.face(s), q, start + (0.004 - wave * 0.35 if abs(q) < 0.1 else 0.004), thick)
            a.rivet(p, m, rivets, r)


def arm_u(k):
    """How high k is on the section: 1 the top, -1 below"""
    k = k % 18
    i, u, s = int(k), k % 1, SHAPES["body"]
    return lerp(s[i][1], s[(i + 1) % 18][1], u)


def lash(a, cheek, upper, lower, front, back, r, mat, loops=3):
    """Cord crossed over the eye: over the head in front of it, down across the cheek, under it at the back, and the other way round.
    cheek(x, z): how far out its side is; upper(x), lower(x): its top and its bottom; front, back: x of the innermost loop"""
    for hand in (1, -1):
        for j in range(loops):
            x0, x1 = front + j * 2.15 * r, back - j * 2.15 * r
            z0, z1 = (upper(x0) + r * 0.8, lower(x1) - r * 0.8) if hand > 0 else (lower(x0) - r * 0.8, upper(x1) + r * 0.8)
            pts = []
            for s in (1, -1):
                for i in range(8):
                    u = i / 7 if s > 0 else 1 - i / 7
                    x, z = lerp(x0, x1, u), lerp(z0, z1, smooth(u) * 0.35 + u * 0.65) + hand * (j - (loops - 1) / 2) * 1.2 * r * math.sin(PI * u)
                    pts.append((x, s * (cheek(x, z) + r * (0.85 if hand > 0 else 2.1)), z))
            a.tube(pts, r, mat, segs=5, closed=True)


# -- the five levels -------------------------------------------------------------------------------------------------------------
def pick1(a):
    """Hand-me-down: a hand-forged, rusty head packed with a wedge and lashed on, a cracked handle bound with cloth and cord"""
    sh = Shaft([(0.0, 0.052, 0.045, 0.008, 0), (0.05, 0.054, 0.046, 0.006, 0), (0.12, 0.0460, 0.0390, 0.001, 0), (0.31, 0.0450, 0.0385, 0.0, 0), (0.34, 0.050, 0.0430, -0.002, 0),
                (0.41, 0.0505, 0.0435, -0.001, 0), (0.49, 0.0510, 0.0440, 0.001, 0), (0.57, 0.049, 0.043, 0.006, 0), (0.65, 0.049, 0.043, 0.003, 0), (0.74, 0.048, 0.042, 0, 0), (0.852, 0.046, 0.040, 0, 0)])
    handle(a, sh, "tk_wood_old", cracks=((0.325, 0.62, FRONT - 0.30, 0.011), (0.52, 0.845, BACK + 0.35, 0.009), (0.01, 0.115, FRONT + 0.75, 0.008)))
    point = Arm(1, 0.340, 0.004, 0.062, rows_of(0.340, (0.056, 0.064), (0.046, 0.036), (0.011, 0.010), 0.76, 0.50), "body")
    chisel = Arm(-1, 0.222, 0.006, 0.030, rows_of(0.222, (0.056, 0.064), (0.044, 0.036), (0.0045, 0.041), 0.72, 0.40), "flat", facet=0.72)
    head(a, point, chisel, "tk_iron_rust", rough=0.011, chips=((0, 0.004), (1, 0.017), (8, 0.017), (9, 0.004), (17, 0.0), (2, 0.004), (7, 0.004)))
    def cheek(x, z):
        arm = point if x > 0 else chisel
        h, w = through(arm.rows, abs(x))
        v = abs(z - arm.centre(abs(x)).z) / h
        return w * (1.0 if v < 0.46 else lerp(1.0, 0.93, (v - 0.46) / 0.16) if v < 0.62 else lerp(0.93, 0.5, min(1, (v - 0.62) / 0.38)))
    rim = lambda s: lambda x: (lambda arm: arm.centre(abs(x)).z + s * through(arm.rows, abs(x))[0])(point if x > 0 else chisel)
    lash(a, cheek, rim(1), rim(-1), 0.094, -0.094, 0.0052, "tk_cord")
    a.cord(sh, 0.640, 0.676, 0.0052, "tk_cord", segs=12, sides=5)
    knot(a, round_handle(sh, FRONT + 0.5), 0, 0.655, "tk_cord", 0.010, tails=((0.55, 0.075), (-0.25, 0.050)))
    a.box((0.017, 0.058, 0.075), (0.053, 0.002, 0.795), "tk_wood_ash", rot=(0.05, -0.10, 0), bevel=0.003)          # packing in the eye
    wedge(a, sh, "tk_iron_rust", size=(0.066, 0.010, 0.034), rise=0.007, lean=0.06)
    a.wrap(sh, 0.128, 0.318, "tk_cloth", wide=0.036, thick=0.0042, segs=14)
    knot(a, round_handle(sh, FRONT + 0.35), 0, 0.312, "tk_cloth", 0.0125, tails=((0.55, 0.058), (-0.35, 0.050)), wide=0.0125)
    a.cord(sh, 0.352, 0.384, 0.0040, "tk_cord", segs=12, sides=5)
    a.cord(sh, 0.532, 0.556, 0.0040, "tk_cord", segs=12, sides=5)
    p, n = on(round_handle(sh, FRONT + 0.25), 0, 0.590)
    bent_nail(a, p, n, (0.5, 0, 1))
    p, n = on(round_handle(sh, FRONT - 0.75), 0, 0.045)
    bent_nail(a, p, n, (0.8, 0, 0.5), long=0.022)


def pick2(a):
    """Workshop: a clean forged head, an iron ferrule, a leather strap wound round the handle"""
    sh = Shaft([(0.0, 0.053, 0.046, 0.002, 0), (0.035, 0.058, 0.050, 0.002, 0), (0.085, 0.050, 0.043, 0, 0), (0.13, 0.0460, 0.0390, 0, 0), (0.30, 0.0455, 0.0385, 0, 0), (0.335, 0.0500, 0.0430, 0, 0),
                (0.41, 0.0510, 0.0440, 0, 0), (0.49, 0.0510, 0.0440, 0, 0), (0.60, 0.049, 0.043, 0, 0), (0.66, 0.050, 0.044, 0, 0), (0.74, 0.050, 0.044, 0, 0), (0.848, 0.049, 0.043, 0, 0)])
    handle(a, sh, "tk_wood_ash")
    point = Arm(1, 0.380, 0.004, 0.098, rows_of(0.380, (0.066, 0.068), (0.045, 0.036), (0.003, 0.003), 0.80, 0.50), "spike", facet=0.68)
    chisel = Arm(-1, 0.255, 0.002, 0.044, rows_of(0.255, (0.066, 0.068), (0.044, 0.036), (0.0020, 0.046), 0.70, 0.36), "flat", facet=0.66)
    head(a, point, chisel, "tk_iron", ends=(0.80, 0.86))
    tip(a, point, 0.278, "tk_edge", thick=0.0018, wave=0.012, over=0.0012, rivet_at=())
    tip(a, chisel, 0.200, "tk_edge", thick=0.0018, wave=0.010, over=0.0012, rivet_at=())
    a.ring(sh, 0.612, 0.664, 0.0065, "tk_iron", lip=0.0035, segs=20)
    for g in (FRONT, BACK):
        a.rivet(sh.at(0.638, g, 0.0065), sh.normal(0.638, g), "tk_steel", 0.0085)
    wedge(a, sh, "tk_iron", size=(0.072, 0.010, 0.030), rise=0.006)
    strap_grip(a, sh)


def pick3(a):
    """Reinforced: bright tips riveted onto steel arms, straps bolted down the handle, stitched leather"""
    sh = Shaft([(0.0, 0.050, 0.043, 0, 0), (0.05, 0.053, 0.046, 0, 0), (0.11, 0.0480, 0.0410, 0, 0), (0.15, 0.0465, 0.0395, 0, 0), (0.27, 0.0465, 0.0395, 0, 0), (0.31, 0.0500, 0.0430, 0, 0),
                (0.41, 0.0510, 0.0440, 0, 0), (0.49, 0.0510, 0.0440, 0, 0), (0.56, 0.049, 0.042, 0, 0), (0.74, 0.049, 0.043, 0, 0), (0.852, 0.049, 0.043, 0, 0)])
    handle(a, sh, "tk_wood_ash")
    point = Arm(1, 0.410, 0.006, 0.128, rows_of(0.410, (0.058, 0.055), (0.048, 0.038), (0.003, 0.003), 0.82, 0.50), "spike", facet=0.66)
    chisel = Arm(-1, 0.280, 0.004, 0.060, rows_of(0.280, (0.058, 0.055), (0.047, 0.038), (0.0020, 0.054), 0.72, 0.38), "flat", facet=0.68)
    head(a, point, chisel, "tk_steel", ends=(0.92, 0.93))
    tip(a, point, 0.252, "tk_edge", rivet_at=(0.0,), wave=0.026)
    tip(a, chisel, 0.186, "tk_edge", rivet_at=(0.0,), wave=0.022)
    collar(a, sh, lambda g: Z - 0.056 - 0.026 * abs(math.sin(g)) ** 3, lambda g: Z + 0.056 + 0.012 * math.sin(g) ** 2, 0.023, "tk_steel", belly=0.003)
    for g in (FRONT, BACK):
        f = round_handle(sh, g)
        bolted(a, f, 0, Z - 0.004, 0.0255, 0.0125, washer="tk_brass_old")
        for q, z in ((-0.46, 0.040), (0.46, 0.040), (-0.40, -0.052), (0.40, -0.052)):
            p, n = on(f, q, Z + z, 0.0242)
            a.rivet(p, n, "tk_brass_old", 0.0066)
    langets(a, sh, 0.515, 0.690, "tk_steel", (0.548, 0.632), r=0.0092)
    collar(a, sh, 0.580, 0.602, 0.0072, "tk_brass_old", segs=22, b=0.002)
    wedge(a, sh, "tk_steel", size=(0.072, 0.010, 0.030), rise=0.006)
    grip(a, sh, 0.140, 0.276, "tk_leather")
    a.ring(sh, 0.0, 0.050, 0.0055, "tk_steel", lip=0.0025, segs=20)
    for i in range(4):
        g = FRONT + i * PI / 2
        a.rivet(sh.at(0.026, g, 0.0055), sh.normal(0.026, g), "tk_brass_old", 0.0070)


def eye_plate(a, sh, out, mat, bolt="tk_steel", washer="tk_edge", s=1.0, r=0.0125):
    """A shaped plate on each cheek of the eye, four lobes with a great bolt in the middle and a rivet above and below"""
    shape = [(z, w) for z, w in ((-0.060, 0.08), (-0.056, 0.17), (-0.046, 0.25), (-0.034, 0.25), (-0.026, 0.27), (-0.020, 0.42), (-0.011, 0.57), (0, 0.63))]
    shape += [(-z, w) for z, w in shape[-2::-1]]
    for g in (FRONT, BACK):
        f = round_handle(sh, g)
        skin(a, f, [(Z - 0.006 + z * s, -w * s, w * s) for z, w in shape], out + 0.0042, mat, m=6, sink=-out + 0.002)
        bolted(a, f, 0, Z - 0.006, out + 0.0042, r, bolt, washer)
        for z in (-0.043, 0.043):
            p, n = on(f, 0, Z - 0.006 + z * s, out + 0.0042)
            a.rivet(p, n, bolt, 0.0062)


def pick4(a):
    """Craftsman: blued arms with a raised spine and a fuller, brass cheeks and collar, an oiled red handle with a hooked foot"""
    sh = Shaft([(0.0, 0.056, 0.045, 0.026, 0), (0.03, 0.058, 0.047, 0.020, 0), (0.07, 0.051, 0.0435, 0.006, 0), (0.11, 0.0480, 0.0410, -0.002, 0), (0.15, 0.0465, 0.0395, -0.001, 0), (0.27, 0.0465, 0.0395, 0, 0),
                (0.31, 0.0495, 0.0425, 0, 0), (0.41, 0.0510, 0.0440, 0.001, 0), (0.49, 0.0510, 0.0440, 0, 0), (0.57, 0.047, 0.0415, -0.006, 0), (0.66, 0.049, 0.043, -0.003, 0), (0.74, 0.050, 0.044, 0, 0), (0.862, 0.050, 0.044, 0, 0)])
    handle(a, sh, "tk_wood_red")
    point = Arm(1, 0.442, 0.010, 0.186, rows_of(0.442, (0.058, 0.050), (0.052, 0.040), (0.003, 0.003), 0.84, 0.52), "spike", flute=0.18, spine=0.26, facet=0.68)
    chisel = Arm(-1, 0.302, 0.006, 0.090, rows_of(0.302, (0.058, 0.050), (0.051, 0.040), (0.0020, 0.062), 0.76, 0.42), "flat", flute=0.18, spine=0.26, facet=0.70)
    head(a, point, chisel, "tk_blue", ends=(0.92, 0.93))
    tip(a, point, 0.300, "tk_edge", wave=0.030, rivet_at=(0.0,), rivets="tk_brass")
    tip(a, chisel, 0.216, "tk_edge", wave=0.024, rivet_at=(0.0,), rivets="tk_brass")
    lo, hi = lambda g: Z - 0.064 - 0.034 * abs(math.sin(g)) ** 3, lambda g: Z + 0.066 + 0.016 * math.sin(g) ** 2
    collar(a, sh, lo, hi, 0.024, "tk_blue", belly=0.003)
    eye_plate(a, sh, 0.0255, "tk_brass")
    a.ring(sh, 0.588, 0.636, 0.0070, "tk_brass", lip=0.0035, segs=22)
    for g in (FRONT, BACK):
        a.rivet(sh.at(0.612, g, 0.0070), sh.normal(0.612, g), "tk_steel", 0.0080)
    wedge(a, sh, "tk_brass", size=(0.074, 0.011, 0.030), rise=0.006)
    grip(a, sh, 0.140, 0.284, "tk_leather_dark")
    for z in (0.133, 0.291):
        collar(a, sh, z - 0.006, z + 0.006, 0.0058, "tk_brass", segs=20, b=0.002)
    turned_end(a, sh, 0.012, [(-0.001, 0.30, 0.004), (0.000, 0.80, 0.004), (0.005, 0.97, 0.005), (0.012, 1, 0.006), (0.034, 1, 0.006), (0.037, 1, 0.004), (0.038, 1, -0.002)], "tk_brass")


def pick5(a):
    """The master's pick: a deep arc with a brass line set in, bright faceted points, a brass-bound eye, walnut with fine collars and a pommel"""
    sh = Shaft([(0.012, 0.048, 0.041, 0, 0), (0.05, 0.049, 0.042, 0, 0), (0.09, 0.0495, 0.0425, 0, 0), (0.15, 0.0465, 0.0395, 0, 0), (0.27, 0.0465, 0.0395, 0, 0), (0.31, 0.0490, 0.0420, 0, 0),
                (0.41, 0.0515, 0.0445, 0, 0), (0.49, 0.0515, 0.0445, 0, 0), (0.555, 0.046, 0.0405, 0, 0), (0.64, 0.048, 0.042, 0, 0), (0.74, 0.050, 0.044, 0, 0), (0.862, 0.050, 0.044, 0, 0)], square=2.6)
    handle(a, sh, "tk_wood_dark")
    point = Arm(1, 0.470, 0.012, 0.252, rows_of(0.470, (0.060, 0.050), (0.055, 0.042), (0.003, 0.003), 0.86, 0.54), "spike", flute=0.17, spine=0.30, facet=0.66)
    chisel = Arm(-1, 0.330, 0.008, 0.130, rows_of(0.330, (0.060, 0.050), (0.054, 0.042), (0.0020, 0.070), 0.78, 0.44), "flat", flute=0.17, spine=0.30, facet=0.68)
    head(a, point, chisel, "tk_blue", ends=(0.92, 0.93))
    tip(a, point, 0.312, "tk_edge", wave=0.034, thick=0.0065, rivet_at=(0.0,), rivets="tk_brass")
    tip(a, chisel, 0.232, "tk_edge", wave=0.026, thick=0.0065, rivet_at=(0.0,), rivets="tk_brass")
    for arm, end in ((point, 0.296), (chisel, 0.222)):                                             # the line set into the fuller
        for s in (-1, 1):
            skin(a, arm.face(s), [(d, -0.085, 0.085) for d in arm.steps(0.070, end, 7)], 0.0030, "tk_brass", m=3)
    lo, hi = lambda g: Z - 0.068 - 0.044 * abs(math.sin(g)) ** 3, lambda g: Z + 0.070 + 0.020 * math.sin(g) ** 2
    collar(a, sh, lo, hi, 0.025, "tk_blue", belly=0.003)
    collar(a, sh, lambda g: lo(g) - 0.003, lambda g: lo(g) + 0.013, 0.0285, "tk_brass", b=0.0035)
    collar(a, sh, lambda g: hi(g) - 0.013, lambda g: hi(g) + 0.003, 0.0285, "tk_brass", b=0.0035)
    eye_plate(a, sh, 0.0262, "tk_brass", s=1.04, r=0.0135)
    langets(a, sh, 0.535, 0.665, "tk_blue", (0.570,), r=0.0085, washer="tk_brass")
    for z, w, o in ((0.612, 0.010, 0.0075), (0.500, 0.0045, 0.0032), (0.391, 0.0045, 0.0032)):
        collar(a, sh, z - w, z + w, o, "tk_brass", segs=20, b=0.002)
    grip(a, sh, 0.140, 0.284, "tk_leather_red")
    for z in (0.132, 0.292):
        collar(a, sh, z - 0.007, z + 0.007, 0.0066, "tk_brass", segs=20, b=0.0025)
    turned_end(a, sh, 0.05, [(0.0, 0.25, 0.004), (0.001, 0.62, 0.004), (0.008, 0.92, 0.006), (0.020, 1, 0.0105), (0.032, 1, 0.0105), (0.044, 1, 0.003), (0.049, 1, 0.003), (0.053, 1, 0.0070), (0.062, 1, 0.0070), (0.066, 1, 0.003), (0.066, 1, -0.002)], "tk_brass", segs=20)
    turned_end(a, sh, 0.85, [(0.838, 1, -0.002), (0.838, 1, 0.005), (0.841, 1, 0.007), (0.862, 1, 0.007), (0.868, 0.97, 0.004), (0.875, 0.78, 0.002), (0.878, 0.30, 0)], "tk_brass", segs=20)
    a.nut((0, 0, 0.877), (0, 0, 1), "tk_steel", 0.0125, "tk_edge")


# -- making them, looking at them --------------------------------------------------------------------------------------------------
def run(tool, make, near, icon_of, apart=0.80, middle=0.06):
    """What the words after -- ask for; near: (to, eye) of the near picture of a level"""
    args = words()
    levels = [n for n in range(1, 6) if str(n) in args] or [1, 2, 3, 4, 5]
    names = {n: "SM_Tool_%s_L%d" % (tool, n) for n in levels}

    def pictures(obs, tag=""):
        if "line" in args or "look" in args:
            for i, n in enumerate(levels):
                for o in obs[n]:
                    o.matrix_world = Matrix.Translation((i * apart, 0, 0)) @ o.matrix_world
            mid = (len(levels) - 1) * apart / 2
            studio("lineup_%s%s" % (tool.lower(), tag), (mid + middle - 0.5, -8.2, 1.9), (mid + middle, 0, 0.445), (2000, 1000) if not tag else (2000, 760), lens=71 if len(levels) > 3 else 110, samples=40)
            for i, n in enumerate(levels):
                for o in obs[n]:
                    o.matrix_world = Matrix.Translation((-i * apart, 0, 0)) @ o.matrix_world
        if "near" in args or "back" in args or "look" in args:
            for n in levels:
                for m in levels:
                    for o in obs[m]:
                        o.hide_render = m != n
                        o.location.z = 0 if m == n else 100                                        # out of the light's measures
                for word, suffix, (to, eye) in (("near", "", near[0]), ("back", "_back", near[1])):
                    if word in args or (word == "near" and "look" in args):
                        for m in levels:
                            for o in obs[m]:
                                o.name = o.name if m == n else o.name
                        studio("near_%s_%d%s%s" % (tool.lower(), n, suffix, tag), eye, to, (1200, 1000), lens=46, samples=40)

    if "bake" in args:
        for n in levels:
            a = Tool(tool, n)
            make[n - 1](a)
            a.done()
    if "draft" in args:
        tools = []
        for n in levels:
            a = Tool(tool, n)
            make[n - 1](a)
            tools.append(a)
        pictures({n: [a.done(bake=False)] for n, a in zip(levels, tools)}, "_draft")
    if any(w in args for w in ("look", "near", "back", "line")) and "draft" not in args:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        pictures({n: baked(names[n]) for n in levels})
    if "icon" in args:
        name, level, cam, up, wide, energy = icon_of
        bpy.ops.wm.read_factory_settings(use_empty=True)
        icon(name, baked("SM_Tool_%s_L%d" % (tool, level)), cam, up, wide, energy)


if __name__ == "__main__":
    run("Pick", (pick1, pick2, pick3, pick4, pick5), (((0.07, 0, 0.665), (0.42, -1.05, 1.02)), ((0.05, 0, 0.60), (-0.62, 0.95, 1.10))),
        ("PickAxe", 3, (0.22, -1.0, 0.22), 0.74, 0, 1.5))
