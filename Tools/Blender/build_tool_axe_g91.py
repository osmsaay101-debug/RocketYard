"""
G-91: the wood axe, five complete models. Handles, grips, straps and pictures come from the pickaxe (build_tool_pick_g91.py).

  blender --background --factory-startup --python Tools/Blender/build_tool_axe_g91.py -- [1..5] [bake] [draft] [look] [near] [icon]

The blade is on +x, the poll (the hammer end) on -x; the same places for the hands as on the pickaxe.
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_tool_pick_g91 import (BACK, FRONT, bent_nail, bolted, collar, grip, handle, knot, langets, lash, lerp, on, round_handle, run, skin,
                                 strap_grip, through, turned_end, wedge)                          # noqa: E402
from tool_kit_g91 import PI, Shaft, style                                                          # noqa: E402

style("axe_bare", like="tk_edge", a="#989C9B", b="#74706A", under="#CDD1D2", rough=0.42, rust=0.12, bump=0.2)     # L1: ground by hand, long ago


def bezier(p, t):
    a, b, c, d = (Vector(q) for q in p)
    return a * (1 - t) ** 3 + b * 3 * t * (1 - t) ** 2 + c * 3 * t * t * (1 - t) + d * t ** 3


class Blade:
    """The head as a surface: u from the root of the blade (0) to its edge (1), v from its lower side (0) to its upper one (1); u < 0 is the eye and, at -1, the poll.
    back: rows (x, bottom, top, half thickness) from the poll to the root; top, low: (x, z) points from the root to the horn and to the beard;
    edge: four points of a curve from the beard up to the horn; thick: rows (u, half thickness)"""
    def __init__(self, back, top, low, edge, thick, bulge=0.14):
        self.back, self.edge, self.thick, self.bulge = back, edge, thick, bulge
        self.top, self.low = ([(i / (len(p) - 1), *q) for i, q in enumerate(p)] for p in (top, low))
        self.root = back[-1]

    def xz(self, u, v):
        if u <= 0:
            x = lerp(self.root[0], self.back[0][0], -u)
            lo, hi = through(self.back, x)[:2]
            return Vector((x, lerp(lo, hi, v)))
        e = lambda t: bezier(self.edge, t)
        r = lambda t: Vector((self.root[0], lerp(self.root[1], self.root[2], t)))
        b, t = Vector(through(self.low, u)), Vector(through(self.top, u))
        return b * (1 - v) + t * v + r(v) * (1 - u) + e(v) * u - ((r(0) * (1 - v) + r(1) * v) * (1 - u) + (e(0) * (1 - v) + e(1) * v) * u)

    def half(self, u, v=0.5):
        w = through(self.back, lerp(self.root[0], self.back[0][0], -u))[2] if u <= 0 else through(self.thick, u)[0]
        return w * (1 - self.bulge * (2 * min(1, max(0, v)) - 1) ** 2)

    def point(self, u, v, s):
        p = self.xz(u, v)
        return Vector((p.x, s * self.half(u, v), p.y))

    def at(self, u, v, s, out=0.0):
        e = 0.004
        n = (self.point(u + e, v, s) - self.point(u - e, v, s)).cross(self.point(u, v + e, s) - self.point(u, v - e, s)).normalized()
        return self.point(u, v, s) + (n if n.y * s > 0 else -n) * out

    def cheek(self, s):
        """The surface of a side: q is u, t is v"""
        return lambda q, t, out: self.at(q, t, s, out)

    def back_to(self, v, d):
        """u at d metres back from the edge"""
        return 1 - d / max(0.02, (self.xz(1, v) - self.xz(0.02, v)).length)

    def section(self, u, out=0.0, c=0.0065):
        """The outline of the head at u, its corners bevelled"""
        lo, hi = self.xz(u, 0), self.xz(u, 1)
        long = (hi - lo).length
        c = min(c, self.half(u) * 0.5)
        vs = [-out / long, (c - out) / long, 0.2, 0.4, 0.6, 0.8, 1 - (c - out) / long, 1 + out / long]
        side = []
        for i, v in enumerate(vs):
            p = self.xz(u, v)
            side.append((p, self.half(u, v) + out - (c if i in (0, 7) else 0)))
        return [Vector((p.x, y, p.y)) for p, y in side] + [Vector((p.x, -y, p.y)) for p, y in side[::-1]]


def body(a, b, mat, end, rough=0.0, n=9, poll=1.0):
    """Poll, eye and cheeks in one piece, up to u = end where the ground edge takes over"""
    us = [-poll, -poll * 0.94, -0.80, -0.62, -0.45, -0.28, -0.12] + [end * i / n for i in range(n + 1)]
    rows = []
    for i, u in enumerate(us):
        r = b.section(u)
        if i == 0:                                                                                 # the bevel round the face of the poll
            mid = sum(r, Vector()) / len(r)
            r = [mid + (p - mid) * 0.90 for p in r]
        if rough and 0 < i and u < end * 0.8:                                                      # not where the ground edge begins
            r = [p + Vector((0, a.rng.uniform(-rough, rough), a.rng.uniform(-rough, rough))) for p in r]
        rows.append(r)
    a.loft(rows, mat, angle=0.45)


def ground(a, b, border, mat, thick, ridge, n=25, over=0.012, keen=0.0011):
    """The ground edge: a wedge that sits over the blade like a shoe. border(v), ridge(v): metres back from the edge"""
    rows = []
    vs = [-over + (1 + 2 * over) * i / n for i in range(n + 1)]
    for v in vs:
        w = min(1, max(0, v))
        u0, u1, u2 = b.back_to(w, border(w)), b.back_to(w, ridge(w)), 1.0
        lift = thick * (0.55 if v in (vs[0], vs[-1]) else 1.0)
        side = []
        for u, y in ((u0, b.half(u0, w) - 0.003), (u0, b.half(u0, w) + lift * 0.6), (u0 + 0.012, b.half(u0 + 0.012, w) + lift), (u1, b.half(u1, w) + lift * 0.9), (u2, keen)):
            p = b.xz(u, v)
            side.append((p, y))
        rows.append([Vector((p.x, y, p.y)) for p, y in side] + [Vector((p.x, -y, p.y)) for p, y in side[::-1]])
    a.loft(rows, mat, angle=0.30)


def worn_edge(a, b, mat, bare, nicks, corner, n=30, keen=0.0013):
    """The blade's own plate ground thin, badly: nicks (v, metres deep, reach below, reach above) and a broken lower corner (reach, deep) are cut
    out of one flat wedge, and along what is left of the edge the rust is gone"""
    vs = sorted({-0.006 + 1.012 * i / n for i in range(n + 1)} | {c + k for c, _, lo, up in nicks for k in (-lo, -lo * 0.45, 0, up * 0.4, up)} | {corner[0], corner[0] * 0.55})

    def gone(v):
        g = 0.0012 * (1 + math.sin(31 * v + 1))
        for c, deep, lo, up in nicks:
            g = max(g, deep * (1 - (c - v) / lo if v < c else 1 - (v - c) / up))
        return max(g, corner[1] * (1 - (max(0, v) / corner[0]) ** 1.6))
    old, new = [], []
    for v in vs:
        w = min(1, max(0, v))
        g, d = 0.036 + 0.0025 * math.sin(13 * v) + 0.0015 * math.sin(37 * v), gone(v)
        e = max(0.0095 + 0.0025 * math.sin(19 * v) + 0.0018 * math.sin(47 * v), d + 0.0045)
        h = b.half(b.back_to(w, g), w) + 0.0004
        y = lambda x: lerp(keen, h, x / g)
        put = lambda x: b.xz(b.back_to(w, x), v)
        for rows, side in ((old, ((put(g + 0.004), h - 0.002), (put(g), h), (put(e), y(e)))), (new, ((put(e), y(e)), (put(d), y(d))))):
            rows.append([Vector((p.x, k, p.y)) for p, k in side] + [Vector((p.x, -k, p.y)) for p, k in side[::-1]])
    a.loft(old, mat, angle=0.8)
    a.loft(new, bare, angle=0.8)


def waves(base, deep, lobes, ends=0.0):
    """A border of waves; ends: how much nearer to the edge it comes at the horn and the beard"""
    return lambda v: base + deep * math.cos(2 * PI * lobes * (v - 0.5)) - ends * (2 * v - 1) ** 4


def riveted(a, b, border, lobes, mat, thick, r=0.0065, back=0.011):
    """A rivet in every wave of the border"""
    for i in range(-(lobes // 2), lobes // 2 + 1):
        v = 0.5 + i / lobes
        if 0.04 < v < 0.96:
            for s in (-1, 1):
                p, n = on(b.cheek(s), b.back_to(v, border(v) - back), v, thick)
                a.rivet(p, n, mat, r)


def cheek_plate(a, b, rows, mat, thick, bolts=(), out=0.0, nut="tk_steel", washer=None, r=0.0085, rivets=()):
    """A shaped plate on both cheeks: rows of (v, from u, to u); bolts and rivets at (u, v)"""
    for s in (-1, 1):
        f = b.cheek(s)
        skin(a, f, rows, out + thick, mat, m=7, sink=0.012)                                        # deep: the cheek is hollow, a flat back near its surface would come through
        for u, v in bolts:
            bolted(a, f, u, v, out + thick, r, nut, washer)
        for u, v in rivets:
            p, n = on(f, u, v, out + thick)
            a.rivet(p, n, nut, 0.0058)


def crest(a, b, u0, u1, high, mat, n=16):
    """A weight along the top of the head; high(k): how high it stands at k = 0..1 of its length"""
    rows = []
    for i in range(n + 1):
        u, h = lerp(u0, u1, i / n), high(i / n)
        w, p = b.half(u, 1) - 0.0045, b.xz(u, 1)
        d = (b.xz(u + 0.01, 1) - b.xz(u - 0.01, 1)).normalized()
        d = d if d.x > 0 else -d
        up = Vector((-d.y, 0, d.x))
        at = lambda y, o: Vector((p.x, y, p.y)) + up * o
        rows.append([at(-w, -0.004), at(-w, h - 0.003), at(-w + 0.003, h), at(w - 0.003, h), at(w, h - 0.003), at(w, -0.004)])
    a.loft(rows, mat, angle=0.6)


def band(a, b, u0, u1, out, mat):
    """A band round the poll"""
    e = 0.004 / (b.root[0] - b.back[0][0])
    a.loft([b.section(u0, -0.001), b.section(u0, out - 0.002), b.section(u0 + e, out), b.section(u1 - e, out), b.section(u1, out - 0.002), b.section(u1, -0.001)], mat, angle=0.5)


def poll_face(a, b, long, mat, out=0.003):
    """The hammer's face, a block set on the end of the poll"""
    r = b.section(-1.0, out)
    mid = sum(r, Vector()) / len(r)
    put = lambda f, x: [Vector((x, p.y * f, mid.z + (p.z - mid.z) * f)) for p in r]
    x = b.back[0][0]
    a.loft([put(0.94, x + 0.006), put(1.0, x + 0.002), put(1.0, x - long + 0.006), put(0.90, x - long)], mat, angle=0.45)


# -- the five levels -------------------------------------------------------------------------------------------------------------
def axe1(a):
    """Hand-me-down: a small rusty head with a gap in its edge, lashed onto a thick old handle"""
    sh = Shaft([(0.0, 0.055, 0.047, 0.010, 0), (0.05, 0.055, 0.047, 0.006, 0), (0.12, 0.0465, 0.0395, 0.001, 0), (0.31, 0.0455, 0.0390, 0.0, 0), (0.34, 0.051, 0.0440, 0.002, 0),
                (0.41, 0.0510, 0.0440, 0.001, 0), (0.49, 0.0510, 0.0440, -0.001, 0), (0.57, 0.050, 0.044, -0.007, 0), (0.65, 0.050, 0.044, -0.004, 0), (0.74, 0.049, 0.043, 0, 0), (0.846, 0.047, 0.041, 0, 0)])
    handle(a, sh, "tk_wood_old", cracks=((0.50, 0.835, FRONT + 0.45, 0.010), (0.33, 0.60, BACK + 0.30, 0.010), (0.01, 0.118, FRONT - 0.6, 0.009)))
    b = Blade([(-0.082, 0.700, 0.784, 0.040), (-0.055, 0.695, 0.788, 0.055), (-0.02, 0.688, 0.791, 0.064), (0.015, 0.688, 0.791, 0.064), (0.045, 0.692, 0.790, 0.055), (0.075, 0.697, 0.790, 0.042)],
              [(0.075, 0.790), (0.120, 0.792), (0.166, 0.812), (0.208, 0.838)], [(0.075, 0.697), (0.115, 0.694), (0.160, 0.672), (0.202, 0.638)],
              [(0.202, 0.638), (0.244, 0.690), (0.250, 0.785), (0.208, 0.838)], [(0, 0.042), (0.25, 0.031), (0.6, 0.0205), (1.0, 0.011)])
    body(a, b, "tk_iron_rust", 0.80, rough=0.0018)
    worn_edge(a, b, "tk_iron_rust", "axe_bare", ((0.68, 0.021, 0.036, 0.060), (0.47, 0.005, 0.030, 0.016), (0.30, 0.010, 0.018, 0.040)), (0.13, 0.021))
    top = lambda x: b.xz(-(0.075 - x) / 0.157, 1).y if x < 0.075 else through([(p[1], p[2]) for p in b.top], x)[0]
    low = lambda x: b.xz(-(0.075 - x) / 0.157, 0).y if x < 0.075 else through([(p[1], p[2]) for p in b.low], x)[0]
    side = lambda x, z: b.half(-(0.075 - x) / 0.157 if x < 0.075 else (x - 0.075) / 0.16, (z - 0.69) / 0.1) - (0.006 if not 0.698 < z < 0.782 else 0)
    lash(a, side, top, low, 0.080, -0.056, 0.0052, "tk_cord", loops=3)
    a.cord(sh, 0.630, 0.676, 0.0052, "tk_cord", segs=12, sides=5)
    knot(a, round_handle(sh, FRONT - 0.4), 0, 0.652, "tk_cord", 0.010, tails=((-0.5, 0.080), (0.25, 0.055)))
    wedge(a, sh, "tk_wood_ash", size=(0.070, 0.013, 0.040), rise=0.011, lean=-0.05)
    a.wrap(sh, 0.128, 0.318, "tk_cloth", wide=0.036, thick=0.0042, segs=14)
    knot(a, round_handle(sh, FRONT - 0.30), 0, 0.312, "tk_cloth", 0.0125, tails=((-0.55, 0.058), (0.35, 0.048)), wide=0.0125)
    a.cord(sh, 0.530, 0.560, 0.0042, "tk_cord", segs=12, sides=5)
    for z, g, d in ((0.598, FRONT - 0.15, (-0.6, 0, 1)), (0.050, FRONT + 0.3, (0.8, 0, 0.6))):
        p, n = on(round_handle(sh, g), 0, z)
        bent_nail(a, p, n, d, long=0.026)


def axe2(a):
    """Workshop: a clean forest axe with an iron ferrule, a wedge and a leather strap"""
    sh = Shaft([(0.0, 0.058, 0.046, 0.014, 0), (0.035, 0.059, 0.048, 0.010, 0), (0.085, 0.050, 0.043, 0.001, 0), (0.13, 0.0460, 0.0390, 0, 0), (0.30, 0.0455, 0.0385, 0, 0), (0.335, 0.0500, 0.0430, 0, 0),
                (0.41, 0.0510, 0.0440, 0, 0), (0.49, 0.0510, 0.0440, 0, 0), (0.60, 0.048, 0.042, -0.003, 0), (0.66, 0.050, 0.044, 0, 0), (0.74, 0.050, 0.044, 0, 0), (0.850, 0.049, 0.043, 0, 0)])
    handle(a, sh, "tk_wood_ash")
    b = Blade([(-0.096, 0.698, 0.788, 0.042), (-0.065, 0.692, 0.792, 0.054), (-0.025, 0.678, 0.797, 0.066), (0.015, 0.676, 0.798, 0.067), (0.050, 0.686, 0.796, 0.057), (0.080, 0.692, 0.796, 0.045)],
              [(0.080, 0.796), (0.132, 0.798), (0.190, 0.818), (0.246, 0.858)], [(0.080, 0.692), (0.128, 0.688), (0.182, 0.660), (0.238, 0.612)],
              [(0.238, 0.612), (0.298, 0.672), (0.302, 0.795), (0.246, 0.858)], [(0, 0.045), (0.25, 0.032), (0.6, 0.0205), (1.0, 0.010)])
    body(a, b, "tk_iron", 0.80)
    ground(a, b, waves(0.048, 0.0, 1, 0.006), "tk_edge", 0.0010, lambda v: 0.034 - 0.006 * (2 * v - 1) ** 4, over=0.004)
    a.ring(sh, 0.606, 0.660, 0.0065, "tk_iron", lip=0.0035, segs=20)
    for g in (FRONT, BACK):
        a.rivet(sh.at(0.633, g, 0.0065), sh.normal(0.633, g), "tk_steel", 0.0085)
    wedge(a, sh, "tk_iron", size=(0.072, 0.010, 0.030), rise=0.006)
    strap_grip(a, sh)


def axe3(a):
    """Reinforced: a wider steel blade with a wavy bright edge riveted on, straps bolted down the handle"""
    sh = Shaft([(0.0, 0.052, 0.044, 0.008, 0), (0.05, 0.053, 0.045, 0.004, 0), (0.11, 0.0480, 0.0410, 0, 0), (0.15, 0.0465, 0.0395, 0, 0), (0.27, 0.0465, 0.0395, 0, 0), (0.31, 0.0500, 0.0430, 0, 0),
                (0.41, 0.0510, 0.0440, 0, 0), (0.49, 0.0510, 0.0440, 0, 0), (0.56, 0.049, 0.042, 0, 0), (0.74, 0.049, 0.043, 0, 0), (0.852, 0.049, 0.043, 0, 0)])
    handle(a, sh, "tk_wood_ash")
    b = Blade([(-0.104, 0.694, 0.794, 0.046), (-0.070, 0.690, 0.797, 0.055), (-0.025, 0.674, 0.802, 0.067), (0.015, 0.672, 0.803, 0.068), (0.050, 0.682, 0.801, 0.058), (0.082, 0.688, 0.801, 0.046)],
              [(0.082, 0.801), (0.145, 0.802), (0.216, 0.826), (0.284, 0.880)], [(0.082, 0.688), (0.140, 0.684), (0.206, 0.655), (0.272, 0.592)],
              [(0.272, 0.592), (0.342, 0.655), (0.347, 0.805), (0.284, 0.880)], [(0, 0.046), (0.25, 0.033), (0.6, 0.0215), (1.0, 0.011)])
    body(a, b, "tk_steel", 0.84)
    line = waves(0.066, 0.009, 4, 0.010)
    ground(a, b, line, "tk_edge", 0.0052, lambda v: 0.036 - 0.008 * (2 * v - 1) ** 4, n=36)
    riveted(a, b, line, 4, "tk_steel", 0.0052)
    cheek_plate(a, b, [(0.16, -0.02, 0.10), (0.24, -0.06, 0.24), (0.38, -0.08, 0.30), (0.50, -0.08, 0.40), (0.62, -0.08, 0.30), (0.76, -0.06, 0.24), (0.84, -0.02, 0.10)], "tk_brass_old", 0.0036,
                bolts=((0.06, 0.32), (0.06, 0.68)), r=0.0088, washer="tk_steel")
    langets(a, sh, 0.515, 0.690, "tk_steel", (0.548, 0.632), r=0.0092)
    collar(a, sh, 0.580, 0.602, 0.0072, "tk_brass_old", segs=22, b=0.002)
    wedge(a, sh, "tk_steel", size=(0.072, 0.010, 0.030), rise=0.006)
    grip(a, sh, 0.140, 0.276, "tk_leather")
    a.ring(sh, 0.0, 0.050, 0.0055, "tk_steel", lip=0.0025, segs=20)
    for i in range(4):
        g = FRONT + i * PI / 2
        a.rivet(sh.at(0.026, g, 0.0055), sh.normal(0.026, g), "tk_brass_old", 0.0070)


def axe4(a):
    """Craftsman: a blued, bearded blade with brass cheek plates, an oiled red handle with a curved foot"""
    sh = Shaft([(0.0, 0.058, 0.045, 0.028, 0), (0.03, 0.059, 0.047, 0.021, 0), (0.07, 0.051, 0.0435, 0.006, 0), (0.11, 0.0480, 0.0410, -0.002, 0), (0.15, 0.0465, 0.0395, -0.001, 0), (0.27, 0.0465, 0.0395, 0, 0),
                (0.31, 0.0495, 0.0425, 0, 0), (0.41, 0.0510, 0.0440, -0.001, 0), (0.49, 0.0510, 0.0440, 0, 0), (0.57, 0.047, 0.0415, -0.008, 0), (0.66, 0.049, 0.043, -0.003, 0), (0.74, 0.050, 0.044, 0, 0), (0.862, 0.050, 0.044, 0, 0)])
    handle(a, sh, "tk_wood_red")
    b = Blade([(-0.110, 0.690, 0.800, 0.048), (-0.075, 0.686, 0.803, 0.056), (-0.025, 0.666, 0.808, 0.068), (0.015, 0.664, 0.809, 0.069), (0.050, 0.676, 0.807, 0.059), (0.085, 0.686, 0.806, 0.047)],
              [(0.085, 0.806), (0.150, 0.806), (0.215, 0.822), (0.272, 0.852), (0.322, 0.892)], [(0.085, 0.686), (0.145, 0.690), (0.196, 0.658), (0.222, 0.592), (0.252, 0.556), (0.308, 0.548)],
              [(0.308, 0.548), (0.386, 0.620), (0.394, 0.800), (0.322, 0.892)], [(0, 0.047), (0.2, 0.035), (0.6, 0.0215), (1.0, 0.0105)])
    body(a, b, "tk_blue", 0.86, n=11)
    line = waves(0.068, 0.010, 5, 0.012)
    ground(a, b, line, "tk_edge", 0.0055, lambda v: 0.038 - 0.008 * (2 * v - 1) ** 4, n=42)
    riveted(a, b, line, 5, "tk_brass", 0.0055)
    cheek_plate(a, b, [(0.16, -0.02, 0.12), (0.23, -0.07, 0.25), (0.33, -0.09, 0.27), (0.42, -0.09, 0.36), (0.50, -0.09, 0.44), (0.58, -0.09, 0.36), (0.67, -0.09, 0.27), (0.77, -0.07, 0.25), (0.85, -0.02, 0.12)],
                "tk_brass", 0.0042, bolts=((0.07, 0.30), (0.07, 0.70)), r=0.0095, washer="tk_edge", rivets=((0.30, 0.50),))
    band(a, b, -0.93, -0.80, 0.0045, "tk_brass")
    a.ring(sh, 0.588, 0.640, 0.0070, "tk_brass", lip=0.0035, segs=22)
    for g in (FRONT, BACK):
        a.rivet(sh.at(0.614, g, 0.0070), sh.normal(0.614, g), "tk_steel", 0.0080)
    wedge(a, sh, "tk_brass", size=(0.074, 0.011, 0.030), rise=0.006)
    grip(a, sh, 0.140, 0.284, "tk_leather_dark")
    for z in (0.133, 0.291):
        collar(a, sh, z - 0.006, z + 0.006, 0.0058, "tk_brass", segs=20, b=0.002)
    turned_end(a, sh, 0.012, [(-0.001, 0.30, 0.004), (0.000, 0.80, 0.004), (0.005, 0.97, 0.005), (0.012, 1, 0.006), (0.034, 1, 0.006), (0.037, 1, 0.004), (0.038, 1, -0.002)], "tk_brass")


def axe5(a):
    """The great bearded axe: horn and beard, a stepped cheek, brass round the poll and along the top, a walnut handle with a shapely foot"""
    sh = Shaft([(0.0, 0.062, 0.044, 0.040, 0), (0.025, 0.063, 0.047, 0.032, 0), (0.06, 0.054, 0.0445, 0.012, 0), (0.10, 0.0480, 0.0415, -0.003, 0), (0.15, 0.0465, 0.0395, -0.002, 0), (0.27, 0.0465, 0.0395, 0, 0),
                (0.31, 0.0490, 0.0420, 0, 0), (0.41, 0.0515, 0.0445, -0.001, 0), (0.49, 0.0515, 0.0445, 0, 0), (0.56, 0.046, 0.0405, -0.009, 0), (0.64, 0.048, 0.042, -0.004, 0), (0.74, 0.050, 0.044, 0, 0), (0.876, 0.050, 0.044, 0, 0)], square=2.6)
    handle(a, sh, "tk_wood_dark")
    b = Blade([(-0.108, 0.684, 0.804, 0.050), (-0.075, 0.680, 0.807, 0.057), (-0.025, 0.656, 0.812, 0.069), (0.015, 0.654, 0.813, 0.070), (0.050, 0.668, 0.811, 0.060), (0.088, 0.682, 0.810, 0.048)],
              [(0.088, 0.810), (0.155, 0.808), (0.226, 0.818), (0.290, 0.850), (0.346, 0.908)], [(0.088, 0.682), (0.155, 0.690), (0.212, 0.660), (0.236, 0.590), (0.262, 0.545), (0.330, 0.532)],
              [(0.330, 0.532), (0.424, 0.612), (0.434, 0.810), (0.346, 0.908)], [(0, 0.048), (0.2, 0.036), (0.6, 0.0225), (1.0, 0.0105)])
    body(a, b, "tk_blue", 0.87, n=12)
    line = waves(0.074, 0.011, 5, 0.014)
    ground(a, b, line, "tk_edge", 0.0060, lambda v: 0.041 - 0.009 * (2 * v - 1) ** 4, n=44)
    riveted(a, b, line, 5, "tk_brass", 0.0060)
    for s in (-1, 1):                                                                              # a brass line that follows the edge
        a.tube([b.at(b.back_to(v, 0.044 - 0.010 * (2 * v - 1) ** 4), v, s, 0.0052) for v in (0.03 + 0.94 * i / 18 for i in range(19))], 0.0026, "tk_brass", segs=6)
    step = [(0.13, -0.02, 0.16), (0.19, -0.12, 0.30), (0.29, -0.16, 0.36), (0.38, -0.16, 0.37), (0.46, -0.16, 0.45), (0.54, -0.16, 0.53), (0.62, -0.16, 0.45), (0.70, -0.16, 0.37), (0.79, -0.16, 0.36), (0.87, -0.12, 0.30), (0.92, -0.02, 0.16)]
    cheek_plate(a, b, step, "tk_steel", 0.0050)
    cheek_plate(a, b, [(0.20, -0.02, 0.12), (0.27, -0.09, 0.24), (0.36, -0.12, 0.26), (0.45, -0.12, 0.34), (0.54, -0.12, 0.42), (0.63, -0.12, 0.34), (0.72, -0.12, 0.26), (0.80, -0.09, 0.24), (0.87, -0.02, 0.12)],
                "tk_brass", 0.0040, out=0.0050, bolts=((0.06, 0.34), (0.06, 0.74)), r=0.0098, washer="tk_edge", rivets=((0.28, 0.54),))
    band(a, b, -0.97, -0.80, 0.0050, "tk_brass")
    poll_face(a, b, 0.020, "tk_edge")
    crest(a, b, -0.72, 0.66, lambda k: lerp(0.012 + 0.007 * abs(math.sin(PI * 4 * k)) ** 0.8, 0.0035, max(0, k - 0.75) / 0.25), "tk_brass", n=30)
    langets(a, sh, 0.530, 0.672, "tk_blue", (0.566,), r=0.0085, washer="tk_brass")
    for z, w, o in ((0.612, 0.011, 0.0078), (0.500, 0.0045, 0.0032), (0.391, 0.0045, 0.0032)):
        collar(a, sh, z - w, z + w, o, "tk_brass", segs=20, b=0.002)
    grip(a, sh, 0.140, 0.284, "tk_leather_red")
    for z in (0.132, 0.292):
        collar(a, sh, z - 0.007, z + 0.007, 0.0066, "tk_brass", segs=20, b=0.0025)
    turned_end(a, sh, 0.010, [(-0.001, 0.30, 0.004), (0.000, 0.82, 0.004), (0.004, 0.97, 0.005), (0.010, 1, 0.006), (0.022, 1, 0.006), (0.025, 1, 0.004), (0.026, 1, -0.002)], "tk_brass", segs=20)
    wedge(a, sh, "tk_brass", size=(0.074, 0.012, 0.030), rise=0.006)


if __name__ == "__main__":
    run("Axe", (axe1, axe2, axe3, axe4, axe5), (((0.10, 0, 0.665), (0.46, -1.05, 1.00)), ((0.09, 0, 0.62), (-0.62, 0.95, 1.10))),
        ("Axe", 3, (0.22, -1.0, 0.22), 0.74, 0, 1.5), middle=0.12)
