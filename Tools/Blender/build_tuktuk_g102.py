"""
G-102: the island's tuktuk, new and bigger: four seats in two rows, a steering wheel before the driver, a flat bed with a tailgate.

The measures are those of Source/RocketYard/WorkStations/TuktukShape.h (metres here, and y the other way round: the driver sits at +y).
Origin: on the ground, in the middle between the wheels' sides. Moving parts get their own pivot when they are exported:
  Cab, Bed   everything that stands still (origin of the vehicle)
  Steer      fork and front mudguard; turns round HEAD
  Helm       steering wheel: local +Z looks at the driver, +X is twelve o'clock
  Gate       tailgate; its inner face lies in the plane x = 0 of the hinge, so that it is level with the floor when it is folded down
  Chain      both chains of the gate, hang down from the corner posts; folded down gate = turned 45 degrees backwards
  Wheel      one wheel round its axle

  blender --background --factory-startup --python Tools/Blender/build_tuktuk_g102.py -- sketch [views=front,rear,open,side,cab,driver,top] [sitters=x.blend]
     pictures with the procedural materials, nothing is baked -> Saved/TuktukPreview
  ... -- count                       triangles of the game's pieces
  ... -- bake [Cab Bed ...]          one baked texture set and simple collision (UCX) each -> SourceArt/Art/Props/Tuktuk
"""
import contextlib
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_tuktuk_g79 as old                                                                       # noqa: E402
import dorm_detail_kit as kit                                                                        # noqa: E402
from build_dorm_gym_g27 import around, at, beam, dens, hard, loft, move, pipe, plate, rotm, strap, turn     # noqa: E402
from build_tuktuk_g79 import Light, bar, rivets                                                      # noqa: E402
from dorm_detail_kit import style                                                                    # noqa: E402

PI = math.pi
FRONT, REAR, TRACK, R = 1.40, -1.50, 0.66, 0.28            # x of the axles, half the rear track, wheel radius
FLOOR, SEAT = 0.46, 0.74                                   # where the soles stand, top of the cushions
SOLE, BACK = (0.58, -0.18), 0.49                           # x of the soles, front and rear row (y = +-0.33); the backrest is so far behind them
BF, BB, BS, BED, TOP = -0.72, -2.58, 0.75, 0.72, 1.16      # inside of the bed: front, back, side, floor, upper edge of its boards
HINGE = Vector((-2.60, 0, BED))
ROOF0, ROOF1, RAIL = -0.68, 1.12, 2.058                    # canvas from .. to, height of the side rails (nothing below 2.04)
HEAD = (Vector((1.30, 0, 0.66)), Vector((-0.25, 0, 1.0)).normalized())
HELM, HELM_N, HELM_R = Vector((0.83, 0.33, 1.24)), Vector((-0.79, 0, 0.61)).normalized(), 0.17
HANDLE, GRAB = Vector((0.84, -0.68, 1.22)), (-0.02, 1.12)  # upright handle of the one in front on the right; x, z of the bar for the rear row
EYE = Vector((0.54, 0.33, 1.56))
CHAIN = Vector((-2.60, 0.795, 1.12))                       # upper end of the chains; 0.40 below it is the hinge
POST_B, POST_C = 0.04, -0.66
BOWS = (1.04, 0.54, POST_B, -0.31, POST_C)

style("tt_body", like="paint_red", a="#2F6CA3", b="#235283", under="#7C776F", wear=0.5, rough=0.42, rust=0.4)
style("tt_canvas", kind="plain", a="#DAD3BF", b="#BEB49B", under="#ECE6D6", wear=0.3, rough=0.94, bump=0.28, streaks=0.55, grime=0.7)
style("tt_patch", like="tt_canvas", a="#A9A38E", b="#8C866F")
style("tt_board", like="wood_weathered", a="#8F7250", b="#5F482F", under="#BE9E74", edge=0.010)
style("tt_board2", like="wood_pale", a="#A5834F", b="#785A34", edge=0.010)
style("tt_grip", kind="plain", a="#2B2523", b="#1E1A19", under="#5E4C3E", wear=0.35, rough=0.55, bump=0.12)
style("tt_glow", kind="plain", a="#D8E2DE", b="#BCCBC8", under="#EEF4F2", wear=0.1, rough=0.1, bump=0.02, grime=0.1)


class Game(Light):
    """What the game gets: a little lighter still"""
    lean = 0.57
    out = None                                                                                       # which way open parts look (see seen_from)

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None):
        n = len(self.bm.faces)
        super().add(tmp, mat, loc, rot, smooth, pc)
        if self.out:
            d = (rot.to_3x3() if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix()) @ self.out
            new = list(self.bm.faces)[n:]
            for f in new:
                f.normal_update()
            if sum(f.normal.dot(d) * f.calc_area() for f in new) < 0:
                bmesh.ops.reverse_faces(self.bm, faces=new)

    def box(self, size, loc, mat, rot=(0, 0, 0), bevel=0.004, segs=1, warp=0.0, cuts=0):
        super().box(size, loc, mat, rot, bevel if min(size) >= 0.018 and max(size) >= 0.09 else 0.0, segs, warp, cuts)


@contextlib.contextmanager
def seen_from(a, *d):
    """Open parts added inside (a sheet, a disc) turn their face to the direction d: the game does not draw backs"""
    was, a.out = a.out, Vector(d)
    try:
        yield
    finally:
        a.out = was


def shell(a, fn, nu, nv, mat):
    """fn(u, v, w): w = 1 the front, 0 the back. The numbers are those of the game's mesh"""
    old.gym.shell(a, fn, nu, nv, mat)


def sheet(a, fn, nu, nv, mat, d, smooth=True, td=1.0):
    """One face only, seen from the direction d; td: its share of the texture"""
    t = bmesh.new()
    g = [[t.verts.new(fn(i / nu, j / nv)) for i in range(nu + 1)] for j in range(nv + 1)]
    for j in range(nv):
        for i in range(nu):
            t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])).smooth = smooth
    with seen_from(a, *d), dens(a, a.density * td):
        a.add(t, mat)


def stitch(a, p, yaw, ln):
    """One stitch"""
    t = bmesh.new()
    d, n = Vector((math.cos(yaw), math.sin(yaw), 0)) * ln, Vector((-math.sin(yaw), math.cos(yaw), 0)) * 0.0028
    t.faces.new([t.verts.new(p + q) for q in (-n, d - n, d + n, n)])
    with seen_from(a, 0, 0, 1):
        a.add(t, "thread")


def rib(a, x0, x1, y, z, w, h, mat):
    """A flat bar along x that lies on something: only the three faces one sees"""
    t = bmesh.new()
    k = w / 2
    rows = [[t.verts.new((x, y + dy, z + dz)) for dy, dz in ((-k, 0), (-k * 0.75, h), (k * 0.75, h), (k, 0))] for x in (x0, x1)]
    for j in range(3):
        t.faces.new((rows[0][j], rows[0][j + 1], rows[1][j + 1], rows[1][j]))
    a.add(t, mat)


def nut(a, p, nrm, r, mat="steel_rusty", n=5):
    """A bolt head without its hidden side"""
    t, M = bmesh.new(), around(nrm, p)
    lo, hi = ([t.verts.new(M @ Vector((q * math.cos(2 * PI * i / n), q * math.sin(2 * PI * i / n), z))) for i in range(n)] for q, z in ((r, -0.001), (r * 0.86, r * 0.75)))
    for i in range(n):
        t.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    t.faces.new(hi)
    a.add(t, mat)


# -- wheel -----------------------------------------------------------------------------------------------------------
def wheel(a, out=1):
    """Round Y, nuts and hub cap on the side out"""
    w = 0.068
    with at(a, around((0, out, 0))):
        turn(a, [(0.170, -w * 0.78), (0.190, -w * 1.02), (0.234, -w * 1.08), (0.262, -w * 0.86), (R - 0.007, -w * 0.5), (R - 0.007, w * 0.5), (0.262, w * 0.86), (0.234, w * 1.08), (0.190, w * 1.02), (0.170, w * 0.78)],
             (0, 0, 0), "rubber", segs=42)
        n = 21                                                                                       # tread blocks, left and right in turn, over the shoulder
        for i in range(n):
            for s in (-1, 1):
                t = bmesh.new()
                h, g = 2 * PI * (i + (0.5 if s > 0 else 0)) / n, 2 * PI / n * 0.30
                P = [(R - 0.010, 0.003), (R, 0.006), (R, 0.036), (0.2665, 0.0600), (0.2500, 0.0632)]
                rows = [[t.verts.new((r * math.cos(h + e * g * (1 if j else 1.1) + s * 0.10 * (z / 0.06)), r * math.sin(h + e * g * (1 if j else 1.1) + s * 0.10 * (z / 0.06)), s * z)) for j, (r, z) in enumerate(P)] for e in (-1, 1)]
                for j in range(len(P) - 1):
                    t.faces.new((rows[0][j], rows[0][j + 1], rows[1][j + 1], rows[1][j]))
                for row in rows:
                    t.faces.new(row)
                a.add(t, "rubber")
        with seen_from(a, 0, 0, 1):
            turn(a, [(0.178, w * 0.78), (0.172, w * 0.90), (0.160, w * 0.62), (0.142, w * 0.34), (0.112, w * 0.12), (0.082, w * 0.44), (0.030, w * 0.46)], (0, 0, 0), "tt_cream", segs=34)
        with seen_from(a, 0, 0, -1):
            turn(a, [(0.178, -w * 0.78), (0.172, -w * 0.90), (0.150, -w * 0.45), (0.080, -w * 0.25), (0.0, -w * 0.25)], (0, 0, 0), "tt_cream", segs=26)
        for i in range(8):                                                                           # holes in the rim: dark ovals in the trough
            with at(a, Matrix.Rotation(2 * PI * (i + 0.5) / 8, 4, "Z") @ move(0.1275, 0, w * 0.235) @ rotm("Y", -28)):
                t = bmesh.new()
                t.faces.new([t.verts.new((0.013 * math.cos(2 * PI * k / 8), 0.019 * math.sin(2 * PI * k / 8), 0.0025)) for k in range(8)])
                with seen_from(a, 0, 0, 1):
                    a.add(t, "iron_cast")
        for i in range(5):
            nut(a, (0.056 * math.cos(2 * PI * i / 5), 0.056 * math.sin(2 * PI * i / 5), w * 0.45), (0, 0, 1), 0.0115, n=6)
        turn(a, [(0.034, w * 0.42), (0.034, w * 0.74), (0.026, w * 0.96), (0.0, w * 1.02)], (0, 0, 0), "tt_chrome", segs=22)
        bar(a, [(0.146, 0, w * 0.50), (0.138, 0, w * 0.92)], 0.0045, "rubber", 6)


# -- nose -----------------------------------------------------------------------------------------------------------
def nose(u, v, w=1):
    """Skin of the front: u -1..1 across, v 0..1 upwards; its lower edge leaves room for the wheel in every position"""
    z0 = 0.42 + 0.24 * math.exp(-(u / 0.36) ** 4)
    z1 = 1.10 + 0.035 * (1 - u * u) - 0.17 * max(0.0, (abs(u) - 0.74) / 0.26) ** 1.8
    z = z0 + (z1 - z0) * v
    t = max(0.0, (z - 0.42) / 0.72)
    x = 1.655 + 0.075 * math.sin(PI * min(1, t * 0.85 + 0.12)) - 0.24 * t ** 2.2 - (0.50 - 0.23 * t ** 1.5) * abs(u) ** 2.9
    return Vector((x - (1 - w) * 0.012, u * (0.705 - 0.045 * t * t - (1 - w) * 0.010), z))


def nose_v(u, z):
    z0, z1 = nose(u, 0).z, nose(u, 1).z
    return (z - z0) / (z1 - z0)


def nose_n(u, v):
    e, u = 0.01, max(-0.98, min(0.98, u))
    return ((nose(u + e, v) - nose(u - e, v)).cross(nose(u, v + e) - nose(u, v - e))).normalized()


def on(u, z, h=0.0):
    """A point on the skin, h above it"""
    v = nose_v(u, z)
    return nose(u, v) + nose_n(u, v) * h


def post_a(s, z):
    """The post left (1) or right (-1) of the bonnet, above the nose"""
    e, r = nose(s, 1), Vector((1.04, s * 0.652, RAIL))
    return e.lerp(r, (z - e.z) / (r.z - e.z))


def lamp(a, u, z, r, deep, glass, guard=False):
    n = nose_n(u, nose_v(u, z))
    n = Vector((n.x, n.y * 0.45, n.z * 0.25)).normalized()
    with at(a, around(n, on(u, z))):
        turn(a, [(r * 0.85, -0.06), (r * 1.06, -0.03), (r * 1.10, deep * 0.7)], (0, 0, 0), "tt_body", segs=26 if guard else 16)
        turn(a, [(r * 1.07, deep * 0.52), (r * 1.17, deep * 0.66), (r * 1.15, deep * 0.94), (r * 0.99, deep * 1.06), (r * 0.94, deep * 0.80)], (0, 0, 0), "tt_chrome", segs=30 if guard else 16)
        turn(a, [(r * 0.96, deep * 0.86), (r * 0.68, deep * 1.10), (0.0, deep * 1.22)], (0, 0, 0), glass, segs=24 if guard else 14)
        if guard:
            for i in (-1, 0, 1):
                x = i * r * 0.5
                q = math.sqrt(r * r - x * x)
                a.tube([(x, -q, deep * 0.98), (x, -q * 0.55, deep * 1.50), (x, q * 0.55, deep * 1.50), (x, q, deep * 0.98)], 0.0034, "steel_dark", segs=6, smooth_path=2)
            a.tube([(-r, 0, deep * 0.98), (-r * 0.55, 0, deep * 1.56), (r * 0.55, 0, deep * 1.56), (r, 0, deep * 0.98)], 0.0034, "steel_dark", segs=6, smooth_path=2)


def front(a):
    sheet(a, lambda u, v: nose(u * 2 - 1, v), 26, 8, "tt_body", (1, 0, 0), td=1.25)
    sheet(a, lambda u, v: nose(1 - u * 2, v, -0.3 if 0.01 < u < 0.99 and 0.01 < v < 0.99 else 0.8), 26, 4, "tt_body", (-1, 0, 0), td=0.35)
    a.tube([nose(-1 + i / 12, 0) for i in range(25)], 0.010, "tt_body", segs=8)
    a.tube([nose(-1 + i / 10, 1) + Vector((0, 0, 0.002)) for i in range(21)], 0.013, "tt_body", segs=9)
    # grille between the lamps: dark ground, slats, bright frame
    g0, g1, gu = 0.715, 0.935, 0.255
    rows = [[on(u, z, h) for z, h in ((g0, 0.001), (g0 + 0.004, 0.004), (g1 - 0.004, 0.004), (g1, 0.001))] for u in [gu * (-1 + i / 4) for i in range(9)]]
    loft(a, rows, "iron_cast")
    for k in range(6):
        z = g0 + 0.030 + 0.032 * k
        loft(a, [[on(u, z - 0.009, 0.003), on(u, z - 0.007, 0.012), on(u, z + 0.004, 0.017), on(u, z + 0.009, 0.004)] for u in [gu * 0.97 * (-1 + i / 4) for i in range(9)]], "tt_cream", smooth=False)
    fr = [(gu * t, g1) for t in (-0.8, -0.4, 0, 0.4, 0.8)] + [(gu, g1 - 0.03), (gu, (g0 + g1) / 2), (gu, g0 + 0.03)] + [(gu * t, g0) for t in (0.8, 0.4, 0, -0.4, -0.8)] + [(-gu, g0 + 0.03), (-gu, (g0 + g1) / 2), (-gu, g1 - 0.03)]
    a.tube([on(u, z, 0.006) for u, z in fr], 0.0085, "tt_chrome", segs=9, closed=True)
    a.box((0.012, 0.018, g1 - g0 - 0.01), on(0, (g0 + g1) / 2, 0.012), "tt_chrome", rot=(0, -0.10, 0), bevel=0.003)
    a.tube([on(0, z, 0.003) for z in (g1 + 0.012, 1.00, 1.06, 1.115)], 0.006, "tt_chrome", segs=8)      # spine over the bonnet
    for s in (1, -1):
        lamp(a, s * 0.50, 0.850, 0.092, 0.050, "tt_lamp", True)
        lamp(a, s * 0.795, 0.800, 0.033, 0.032, "tt_amber")
        # cream band round the nose, a bright strip below it
        with hard(a, 0.5):
            loft(a, [[on(u, z, h) for z, h in ((0.640, 0.001), (0.643, 0.005), (0.683, 0.005), (0.686, 0.001))] for u in [s * (0.285 + 0.71 * i / 10) for i in range(11)]], "tt_cream")
        a.tube([on(s * (0.44 + 0.54 * i / 9), 0.535, 0.004) for i in range(10)], 0.0058, "tt_chrome", segs=6)
        for k in range(4):                                                                              # air slots behind the lamps
            u, z = s * 0.925, 0.735 + 0.030 * k
            n = nose_n(u, nose_v(u, z))
            a.box((0.010, 0.085, 0.011), on(u, z, 0.002), "iron_cast", rot=(0, 0, math.atan2(n.y, n.x)), bevel=0.003)
        # A-post: follows the edge of the nose and goes on to the roof
        bar(a, [nose(s, i / 5) for i in range(6)] + [post_a(s, z) for z in (1.06, 1.50, RAIL)], 0.0165, "tt_body", 14)
    # bumper tube with two uprights
    b = [(1.225, 0.700, 0.47), (1.46, 0.640, 0.465), (1.655, 0.40, 0.468), (1.738, 0.14, 0.472), (1.738, -0.14, 0.472), (1.655, -0.40, 0.468), (1.46, -0.640, 0.465), (1.225, -0.700, 0.47)]
    bar(a, b, 0.0195, "tt_chrome", 13, 4)
    for s in (1, -1):
        bar(a, [(1.708, s * 0.27, 0.45), (1.728, s * 0.27, 0.53), (1.722, s * 0.27, 0.605), (1.690, s * 0.27, 0.632)], 0.013, "tt_chrome", 10, 3)
        beam(a, (1.55, s * 0.42, 0.462), (1.635, s * 0.42, 0.467), 0.035, 0.014, "tt_dark")
    # inside: cover over the wheel, boards for the toes left and right of it
    W, c = 0.285, Vector((1.395, 0, 0.28))
    arc = [math.radians(150 - 110 * i / 7) for i in range(8)]
    sheet(a, lambda u, v: c + Vector((0.362 * math.cos(arc[round(u * 7)]), W * (2 * v - 1), 0.362 * math.sin(arc[round(u * 7)]))), 7, 1, "tt_dark", (0, 0, 1))
    sheet(a, lambda u, v: c + Vector((0.357 * math.cos(arc[round(u * 7)]), W * (1 - 2 * v), 0.357 * math.sin(arc[round(u * 7)]))), 7, 1, "tt_dark", (0, 0, -1), td=0.4)
    for s in (1, -1):
        loft(a, [[c + Vector((r * math.cos(g), s * (W - e), r * math.sin(g))) for r, e in ((0.362, 0), (0.362, 0.006), (0.330, 0.006), (0.330, 0))] for g in arc], "tt_dark")
        plate(a, [(1.085, s * W, 0.446)] + [tuple(c + Vector((0.360 * math.cos(g), s * W, 0.360 * math.sin(g)))) for g in arc[1:]] + [(1.672, s * W, 0.446)], 0.006, "tt_dark", bevel=0)
        p = [nose(s * u, nose_v(u, max(nose(u, 0).z, 0.45)), 0) for u in (0.985, 0.90, 0.75, 0.60, 0.44)]
        plate(a, [(1.045, s * W, 0.449), (1.045, s * 0.690, 0.449)] + [(q.x, q.y, 0.449) for q in p] + [(1.62, s * W, 0.449)], 0.016, "tt_dark", bevel=0)


def bulkhead(a):
    W = 0.285
    top, low = (1.185, 0.930), (1.420, 0.462)
    for s in (1, -1):
        T, L = [Vector((top[0], s * y, top[1])) for y in (W, 0.670)], [Vector((low[0], s * y, low[1])) for y in (W, 0.585)]
        n = (T[1] - T[0]).cross(L[0] - T[0]).normalized() * (1 if s < 0 else -1)
        n = n if n.x < 0 else -n
        prof = ((0, 0), (0.16, 0), (0.20, 0.010), (0.30, 0.010), (0.34, 0), (0.44, 0), (0.48, 0.010), (0.58, 0.010), (0.62, 0), (0.72, 0), (0.76, 0.010), (0.86, 0.010), (0.90, 0), (1, 0))    # pressed ribs
        sheet(a, lambda u, v: T[round(v)].lerp(L[round(v)], prof[round(u * 13)][0]) + n * prof[round(u * 13)][1], 13, 1, "tt_dark", (-1, 0, 0), smooth=False)
        plate(a, [(top[0], s * W, top[1]), (1.245, s * W, 0.600), (1.340, s * W, 0.630)], 0.004, "tt_dark", bevel=0)
        # shield before the legs: takes the edge of the nose down to the sill in a curve
        e = [nose(s, k) for k in (0.0, 0.35, 0.70, 1.0)]
        inner = [Vector((x, s * 0.690, z)) for x, z in ((1.122, 0.455), (1.128, 0.600), (1.155, 0.760), (1.222, 0.915))]
        loft(a, [[q, q + Vector((0, -s * 0.010, 0)), i + Vector((0, -s * 0.010, 0)), i] for q, i in zip(e, inner)], "tt_body")
        bar(a, inner, 0.0090, "tt_body", 9, 2)
    sheet(a, lambda u, v: Vector((1.185 + 0.06 * u, W * (2 * v - 1), 0.930 - 0.33 * u)), 1, 1, "tt_dark", (-1, 0, 0))
    # console from the dash down to the tunnel, with slots for warm air
    k = 0.105
    side = [(1.108, 0.945), (1.195, 0.945), (1.235, 0.560), (1.065, 0.455), (1.036, 0.500), (1.040, 0.560)]
    with hard(a, 0.5):
        loft(a, [[Vector((x, y * k, z)) for x, z in side] for y in (-1, 1)], "tt_dark")
    d = (Vector((1.040, 0, 0.560)) - Vector((1.108, 0, 0.945))).normalized()
    for i in range(5):
        c = Vector((1.108, 0, 0.945)) + d * (0.115 + 0.030 * i)
        a.box((0.008, 0.130, 0.012), c, "tt_chrome" if i in (0, 4) else "iron_cast", rot=(0, 0.17, 0), bevel=0)
    a.box((0.545, 0.135, 0.075), (0.782, 0.0, FLOOR + 0.030), "tt_dark", bevel=0.012, segs=1)          # tunnel to the seats
    # shelf and foot rest on the right
    a.box((0.125, 0.490, 0.008), (1.125, -0.390, 0.868), "tt_dark", bevel=0)
    a.box((0.008, 0.490, 0.040), (1.062, -0.390, 0.884), "tt_body", bevel=0.002)
    for y in (-0.630, -0.150):
        plate(a, [(1.062, y, 0.905), (1.062, y, 0.866), (1.185, y, 0.866), (1.185, y, 0.950), (1.110, y, 0.950)], 0.005, "tt_dark", bevel=0)
    bar(a, [(1.230, -0.330, 0.462), (1.165, -0.330, 0.545), (1.165, -0.600, 0.545), (1.230, -0.600, 0.462)], 0.0110, "tt_chrome", 10, 0)
    # brake cylinder and a loom of cables on the driver's side
    pipe(a, (1.245, 0.315, 0.800), (1.175, 0.315, 0.800), 0.019, "steel", 14)
    bar(a, [(1.200, 0.560, 0.935), (1.225, 0.580, 0.800), (1.290, 0.550, 0.680), (1.360, 0.480, 0.580)], 0.0065, "rubber", 8, 2)
    bar(a, [(1.200, 0.535, 0.935), (1.235, 0.555, 0.790), (1.300, 0.520, 0.670), (1.370, 0.450, 0.560)], 0.0045, "tt_ruby", 7, 2)


# -- what the driver has before him -------------------------------------------------------------------------------------
def dial(a, r, needle, n=9):
    """A gauge in the plane z = 0, seen from +z"""
    turn(a, [(0.0, -0.045), (r * 0.80, -0.045), (r * 1.04, -0.010), (r * 1.16, 0.006), (r * 1.16, 0.012)], (0, 0, 0), "tt_body" if r > 0.05 else "tt_dark", segs=48 if r > 0.05 else 26)
    turn(a, [(r * 1.18, 0.006), (r * 1.18, 0.014), (r * 1.08, 0.018), (r * 0.98, 0.006)], (0, 0, 0), "tt_chrome", segs=48 if r > 0.05 else 26)
    with seen_from(a, 0, 0, 1):
        turn(a, [(r, 0.004), (0.0, 0.004)], (0, 0, 0), "tt_dial", segs=40 if r > 0.05 else 24)
    for i in range(n):
        with at(a, Matrix.Rotation(math.radians(-130 + 260 * i / (n - 1)), 4, "Z")):
            a.box((r * (0.17 if i % 2 else 0.26), r * 0.05, 0.001), (r * 0.80, 0, 0.0050), "tt_ruby" if i >= n - 2 else "tt_dark", bevel=0)
    with at(a, Matrix.Rotation(math.radians(needle), 4, "Z")):
        a.box((r * 0.78, r * 0.055, 0.0015), (r * 0.30, 0, 0.0075), "tt_ruby", bevel=0)
    a.cyl(r * 0.11, 0.005, (0, 0, 0.0075), "tt_dark", segs=10)


def dash(a):
    X = 1.10                                                                                        # its face towards the seats
    rows = []
    for i in range(15):
        u = 0.93 * (-1 + i / 7)
        e = nose(u, 1, 0)
        z = min(1.118, e.z - 0.010)
        rows.append([(e.x - 0.002, e.y, z), (X + 0.028, e.y * 0.985, z), (X, e.y * 0.985, z - 0.026), (X + 0.012, e.y * 0.985, z - 0.165), (X + 0.10, e.y * 0.985, z - 0.185)])
    with hard(a, 0.5):
        loft(a, rows, "tt_body")
    ends = [nose(-1 + i / 7, 1, 0.8) - Vector((0, 0, 0.006)) for i in range(15)]
    sheet(a, lambda u, v: ends[round(u * 14)].lerp(Vector(rows[round(u * 14)][0]), v), 14, 1, "tt_body", (0, 0, 1))
    a.tube([(X + 0.012, r[1][1], r[1][2] - 0.004) for r in rows], 0.011, "tt_grip", segs=8)          # padded edge
    # big gauge in front of the driver, looks him in the eyes
    c = Vector((1.165, HELM.y, 1.166))
    with at(a, around(EYE - c, c)):
        dial(a, 0.066, 215)
    a.box((0.090, 0.100, 0.060), (1.215, HELM.y, 1.115), "tt_body", bevel=0.014, segs=1)
    face = lambda y, z: around((-1, 0, 0.10), (X - 0.004, y, z))
    with at(a, face(0.125, 1.035)):
        dial(a, 0.030, 160, 5)
    for y, m in ((0.065, "tt_ruby"), (0.035, "tt_amber"), (0.005, "tt_glow")):
        with at(a, face(y, 1.052)):
            turn(a, [(0.0095, -0.004), (0.0105, 0.004), (0.0080, 0.006)], (0, 0, 0), "tt_chrome", segs=12)
            with seen_from(a, 0, 0, 1):
                turn(a, [(0.0080, 0.004), (0.0, 0.009)], (0, 0, 0), m, segs=10)
    for y in (0.060, 0.030, 0.000):                                                                  # switches
        with at(a, face(y, 1.012)):
            a.cyl(0.0085, 0.006, (0, 0, 0.002), "tt_chrome", segs=10)
            a.cyl(0.0042, 0.024, (0, 0.004, 0.012), "tt_chrome", rot=(0.45 if y else -0.45, 0, 0), segs=8, r2=0.0058)
    with at(a, face(0.215, 1.010)):                                                                  # ignition key
        a.cyl(0.013, 0.010, (0, 0, 0.004), "tt_chrome", segs=14, bevel=0.002)
        a.box((0.004, 0.020, 0.026), (0, 0, 0.022), "brass", bevel=0.001)
        a.tube([(0.004 + 0.012 * math.cos(g), -0.004, 0.038 + 0.012 * math.sin(g)) for g in [2 * PI * k / 9 for k in range(9)]], 0.0013, "tt_chrome", segs=6, closed=True)
    # glove box, a rail over it
    a.box((0.010, 0.33, 0.092), (X - 0.001, -0.330, 1.012), "tt_dark", rot=(0, 0.08, 0), bevel=0.004)
    a.box((0.012, 0.046, 0.016), (X - 0.010, -0.330, 1.040), "tt_chrome", bevel=0.003)
    bar(a, [(X + 0.01, -0.150, 1.078), (X - 0.040, -0.160, 1.084), (X - 0.048, -0.185, 1.085), (X - 0.048, -0.475, 1.085), (X - 0.040, -0.500, 1.084), (X + 0.01, -0.510, 1.078)], 0.0105, "tt_chrome", 11, 2)
    # steering column with its cover, stalk for the indicators, bracket below the dash
    pipe(a, HELM - HELM_N * 0.026, HELM - HELM_N * 0.62, 0.0135, "steel_dark", 12)
    with at(a, around(-HELM_N, HELM)):
        turn(a, [(0.020, 0.034), (0.034, 0.040), (0.037, 0.075), (0.034, 0.150), (0.026, 0.180), (0.024, 0.330), (0.036, 0.336), (0.036, 0.360)], (0, 0, 0), "tt_dark", segs=20)
        a.tube([(0.0265 * math.cos(2 * PI * k / 12), 0.0265 * math.sin(2 * PI * k / 12), 0.262) for k in range(12)], 0.0045, "tt_chrome", segs=6, closed=True)
    h = HELM - HELM_N * 0.066
    for s, ln in ((1, 0.128), (-1, 0.105)):
        q = [h + Vector((0, s * 0.028, 0)), h + Vector((0.004, s * 0.08, 0.004)), h + Vector((0.014, s * ln, 0.016))]
        bar(a, q, 0.0045, "tt_chrome", 8, 2)
        a.sphere(0.0105, q[-1], "tt_grip", scale=(1, 1.35, 1), u=14, v=10)
    # pedals: gas on the floor, brake and clutch hang
    with at(a, move(0.880, 0.190, 0.520) @ rotm("Y", -38)):
        a.box((0.150, 0.060, 0.010), (0, 0, 0), "tt_dark", bevel=0.003)
        for k in range(5):
            a.box((0.010, 0.052, 0.006), (-0.054 + 0.027 * k, 0, 0.007), "rubber", bevel=0.002)
    bar(a, [(0.895, 0.190, 0.46), (0.915, 0.190, 0.535)], 0.0070, "steel_dark", 8)
    for y in (0.315, 0.470):
        bar(a, [(1.185, y, 0.900), (1.110, y, 0.740), (0.945, y, 0.592)], 0.0085, "steel_dark", 8, 3)
        with at(a, around((-0.72, 0, 0.70), (0.932, y, 0.580))):
            a.box((0.072, 0.062, 0.012), (0, 0, 0), "tt_dark", bevel=0.003)
            for k in (-0.019, 0, 0.019):
                a.box((0.008, 0.056, 0.006), (k, 0, 0.008), "rubber", bevel=0.002)
    # gear stick with its boot, hand brake between the seats
    g = Vector((0.735, 0.012, FLOOR + 0.066))
    turn(a, [(0.054, 0.0), (0.050, 0.014), (0.035, 0.026), (0.037, 0.034), (0.024, 0.048), (0.025, 0.055), (0.010, 0.074), (0.0, 0.074)], g, "rubber", segs=18)
    k = g + Vector((-0.055, 0.010, 0.290))
    bar(a, [g + Vector((0, 0, 0.05)), g + Vector((0.014, 0.002, 0.16)), k], 0.0075, "tt_chrome", 9, 3)
    a.sphere(0.027, k + Vector((0, 0, 0.012)), "tt_grip", scale=(1, 1, 0.92), u=18, v=12)
    a.cyl(0.011, 0.002, k + Vector((-0.002, 0, 0.0365)), "tt_cream", segs=12)
    a.box((0.34, 0.120, 0.060), (0.345, 0.0, FLOOR + 0.024), "tt_dark", bevel=0.010, segs=1)
    hb = [Vector((0.40, -0.040, 0.525)), Vector((0.49, -0.040, 0.585)), Vector((0.630, -0.040, 0.675))]
    beam(a, hb[0], hb[1].lerp(hb[2], 0.35), 0.012, 0.028, "steel_dark")
    bar(a, [hb[1].lerp(hb[2], 0.25), hb[2]], 0.0145, "tt_grip", 12)
    a.cyl(0.0085, 0.016, hb[2] + Vector((0.006, 0, 0.004)), "tt_ruby", rot=(0, 0.99, 0), segs=10)
    plate(a, [(0.36, -0.052, 0.515), (0.46, -0.052, 0.515), (0.45, -0.052, 0.570), (0.40, -0.052, 0.580)], 0.005, "steel_rusty", bevel=0)
    # bulb horn on the left
    h = Vector((1.200, 0.560, 1.172))
    with at(a, around((1, 0.10, 0.06), h)):
        turn(a, [(0.0065, -0.03), (0.008, 0.02), (0.012, 0.06), (0.024, 0.098), (0.049, 0.128), (0.045, 0.127), (0.021, 0.100), (0.009, 0.064), (0.0, 0.060)], (0, 0, 0), "brass", segs=32)
        turn(a, [(0.0, -0.125), (0.022, -0.118), (0.033, -0.088), (0.027, -0.054), (0.010, -0.036), (0.008, -0.026)], (0, 0, 0), "rubber", segs=18)
    a.box((0.020, 0.016, 0.055), h + Vector((-0.004, 0, -0.030)), "tt_dark", bevel=0.003)


def helm(a):
    """In its own frame: +z looks at the driver, +x is twelve o'clock"""
    n = 48
    t, rings = bmesh.new(), []
    for k in range(n):
        d = Vector((math.cos(2 * PI * k / n), math.sin(2 * PI * k / n), 0))
        ring = []
        for j in range(8):
            g = 2 * PI * j / 8
            r = 0.0150 * (1 - (0.13 if k % 2 and math.cos(g) < 0.3 else 0.0))                        # waves for the fingers
            ring.append(t.verts.new(d * (HELM_R + r * math.cos(g)) + Vector((0, 0, r * math.sin(g)))))
        rings.append(ring)
    for k in range(n):
        for j in range(8):
            t.faces.new((rings[k][j], rings[k][(j + 1) % 8], rings[(k + 1) % n][(j + 1) % 8], rings[(k + 1) % n][j])).smooth = True
    a.add(t, "tt_grip")
    for g in (90, -90, 180):                                                                         # three spokes with holes, lower at the hub than at the rim
        with at(a, rotm("Z", g)):
            loft(a, [[Vector((x, y * w, z + e)) for y, e in ((-1, -0.0025), (1, -0.0025), (1, 0.0025), (-1, 0.0025))] for x, w, z in ((0.030, 0.021, -0.016), (0.068, 0.016, -0.013), (0.115, 0.013, -0.006), (0.165, 0.015, 0.0))], "tt_chrome", smooth=False)
            for x, z in ((0.072, -0.0097), (0.096, -0.0062), (0.119, -0.0026)):
                t = bmesh.new()
                t.faces.new([t.verts.new((x + 0.0064 * math.cos(2 * PI * q / 8), 0.0064 * math.sin(2 * PI * q / 8), z + 0.0012 + 0.13 * 0.0064 * math.cos(2 * PI * q / 8))) for q in range(8)])
                with seen_from(a, 0, 0, 1):
                    a.add(t, "iron_cast")
            a.cyl(0.0182, 0.030, (HELM_R, 0, 0), "tt_chrome", rot=(PI / 2, 0, 0), segs=12, bevel=0.002)
    turn(a, [(0.0, -0.036), (0.030, -0.036), (0.040, -0.026), (0.046, -0.012), (0.044, 0.002), (0.034, 0.008)], (0, 0, 0), "tt_dark", segs=36)
    turn(a, [(0.036, 0.004), (0.036, 0.010), (0.030, 0.013), (0.028, 0.009)], (0, 0, 0), "tt_chrome", segs=36)
    turn(a, [(0.029, 0.008), (0.027, 0.014), (0.016, 0.019), (0.0, 0.020)], (0, 0, 0), "tt_cream", segs=32)                 # horn button


# -- seats ------------------------------------------------------------------------------------------------------------
def cushion(a, M, sx, sy, puff, pleats, nu=5):
    """Upholstery in the plane z = 0 of M, puff thick: tubes sewn along x, a flat border, piping round the edge"""
    nv, deep = pleats * 3, min(0.016, puff * 0.35)

    def skin(u, v):
        x, y = u * 2 - 1, v * 2 - 1
        e = max(0.0, (1 - abs(x) ** 6) * (1 - abs(y) ** 14))
        k = round(v * nv)
        dip = deep if k % 3 == 0 and 0 < k < nv else 0.0
        return M @ Vector((x * sx / 2, y * sy / 2, puff * (0.42 + 0.58 * e ** 0.5) - dip * e ** 0.5))
    sheet(a, skin, nu, nv, "tt_seat", M.to_3x3() @ Vector((0, 0, 1)))
    q = pleats if pleats < 8 else pleats // 2
    ring = [(i / nu, 0) for i in range(nu)] + [(1, j / q) for j in range(q)] + [(1 - i / nu, 1) for i in range(nu)] + [(0, 1 - j / q) for j in range(q)]
    I = M.inverted()
    top = [I @ skin(u, v) for u, v in ring]
    t = bmesh.new()
    rows = [[t.verts.new(M @ Vector((p.x * k, p.y * k, z(p)))) for p in top] for k, z in ((1.0, lambda p: p.z), (1.012, lambda p: p.z * 0.5), (0.99, lambda p: -0.018 if puff > 0.03 else 0.0))]
    for A, B in zip(rows, rows[1:]):
        for i in range(len(ring)):
            t.faces.new((A[i], A[(i + 1) % len(ring)], B[(i + 1) % len(ring)], B[i])).smooth = True
    a.add(t, "tt_seat")
    kit.Asset.tube(a, [M @ p for p in top], 0.0066, "leather_black", 3, True)


def seats(a):
    base, xb = SEAT - 0.075, SOLE[0] - BACK                                                          # below the cushion, face of the backrest
    for s in (1, -1):
        y = s * 0.33
        xm = xb + 0.205
        a.box((0.400, 0.480, 0.016), (xm, y, base - 0.028), "tt_dark", bevel=0.004)
        for x in (0.158, 0.455):                                                                     # legs: open below, the rear row puts its feet there
            z = base - 0.043
            bar(a, [(x, y - 0.215, FLOOR), (x, y - 0.215, z - 0.035), (x, y - 0.185, z), (x, y + 0.185, z), (x, y + 0.215, z - 0.035), (x, y + 0.215, FLOOR)], 0.0115, "tt_chrome", 10, 0)
            for q in (-0.215, 0.215):
                a.box((0.050, 0.050, 0.006), (x, y + q, FLOOR + 0.002), "tt_dark", bevel=0)
        for q in (-0.215, 0.215):
            bar(a, [(0.158, y + q, 0.500), (0.455, y + q, 0.560)], 0.007, "tt_chrome", 7)
        cushion(a, move(xm, y, base), 0.41, 0.50, 0.075, 5)
        B = move(xb - 0.055, y, 0.915) @ rotm("Y", 84)
        cushion(a, B, 0.245, 0.47, 0.055, 5, 4)
        with at(a, B):
            a.box((0.247, 0.473, 0.008), (0, 0, -0.021), "tt_body", bevel=0.003)
            for k in (-0.12, -0.04, 0.04, 0.12):
                a.box((0.15, 0.026, 0.007), (0.0, k, -0.026), "tt_body", bevel=0.003)
            bar(a, [(0.285, -0.215, 0.000), (0.18, -0.243, -0.010), (-0.080, -0.243, -0.010), (-0.112, -0.215, -0.010), (-0.112, 0.215, -0.010), (-0.080, 0.243, -0.010), (0.18, 0.243, -0.010), (0.285, 0.215, 0.000)],
                0.0110, "tt_chrome", 10, 2)
    # the bar the rear row holds on to, from post to post, with two feet on the seats
    gx, gz = GRAB
    bar(a, [(POST_B, 0.670, gz), (gx + 0.012, 0.632, gz), (gx, 0.600, gz), (gx, -0.600, gz), (gx + 0.012, -0.632, gz), (POST_B, -0.670, gz)], 0.0150, "tt_chrome", 13, 0)
    for y in (0.070, -0.070):
        bar(a, [(gx, y, gz), (gx + 0.012, y, 1.040), (gx + 0.044, y * 1.45, 0.980)], 0.0100, "tt_chrome", 9, 2)
        a.cyl(0.0205, 0.030, (gx, y, gz), "tt_dark", rot=(PI / 2, 0, 0), segs=12)
    # rear row: a box with a lid and air slots, one bench; its back lies on the wall
    xb = SOLE[1] - BACK
    a.box((0.370, 1.27, base - 0.017 - FLOOR), (xb + 0.172, 0, (FLOOR + base - 0.017) / 2), "tt_body", bevel=0.010, segs=1)
    for s in (1, -1):
        for k in range(4):
            a.box((0.010, 0.27, 0.012), (xb + 0.358, s * 0.31, 0.505 + 0.028 * k), "iron_cast", bevel=0.003)
    a.box((0.014, 0.085, 0.024), (xb + 0.360, 0, 0.590), "tt_chrome", bevel=0.004)
    cushion(a, move(xb + 0.205, 0, base), 0.41, 1.27, 0.075, 10)
    cushion(a, move(xb - 0.0195, 0, 0.930) @ rotm("Y", 90), 0.350, 1.25, 0.0195, 10, 3)


# -- cab ------------------------------------------------------------------------------------------------------------
def roof_at(x, q, h=0.0):
    """The canvas: q -1..1 across; hangs a little between the bows, drawn down at its edges"""
    i = next((k for k in range(len(BOWS) - 1) if x >= BOWS[k + 1]), len(BOWS) - 2)
    f = min(1.0, max(0.0, (x - BOWS[i + 1]) / (BOWS[i] - BOWS[i + 1])))
    z = RAIL + 0.027 + 0.092 * (1 - abs(q) ** 2.2) - 0.013 * math.sin(PI * f) * (1 - 0.4 * abs(q))
    z -= 0.022 * max(0.0, (abs(q) - 0.93) / 0.07) + (1 - 0.85 * q * q) * (0.032 * max(0.0, (x - 1.05) / 0.07) ** 2 + 0.018 * max(0.0, (-0.655 - x) / 0.025) ** 2)
    return Vector((x + 0.012 * (1 - q * q) * (1 if x > 0.9 else 0), q * 0.702, z + h))


def roof(a):
    xs = sorted({ROOF0, 1.06, 1.092, ROOF1 - 0.012} | set(BOWS) | {(BOWS[i] + BOWS[i + 1]) / 2 for i in range(4)} | {BOWS[i] * k + BOWS[i + 1] * (1 - k) for i in (0, 1) for k in (0.25, 0.75)})
    qs = [-1, -0.955, -0.88, -0.66, -0.36, 0, 0.36, 0.66, 0.88, 0.955, 1]
    nu, nv = len(xs) - 1, len(qs) - 1
    sheet(a, lambda u, v: roof_at(xs[round(u * nu)], qs[round(v * nv)], 0.004), nu, nv, "tt_canvas", (0, 0, 1), td=0.62)
    xl, ql = sorted({ROOF0, 1.06, 1.092, ROOF1 - 0.012} | set(BOWS) | {(BOWS[i] + BOWS[i + 1]) / 2 for i in range(4)}), qs
    sheet(a, lambda u, v: roof_at(xl[round(u * (len(xl) - 1))], -ql[round(v * nv)], -0.004), len(xl) - 1, nv, "tt_canvas", (0, 0, -1), td=0.5)
    rim = [roof_at(x, -1) for x in xs] + [roof_at(xs[-1], q) for q in qs[1:-1]] + [roof_at(x, 1) for x in reversed(xs)] + [roof_at(xs[0], q) for q in reversed(qs[1:-1])]
    kit.Asset.tube(a, rim, 0.0085, "tt_canvas", 4, True)
    for x in BOWS[1:4]:                                                                              # seams over the bows
        sheet(a, lambda u, v: roof_at(x + (-0.024, -0.020, 0.020, 0.024)[round(u * 3)], qs[round(v * nv)] * 0.985, (0.004, 0.0085, 0.0085, 0.004)[round(u * 3)]), 3, nv, "tt_canvas", (0, 0, 1), smooth=False)
    # a patch sewn onto it
    P = lambda u, v, h=0.0085: roof_at(0.33 + 0.24 * (u - 0.5) + 0.05 * (v - 0.5), 0.42 + 0.36 * (v - 0.5) - 0.05 * (u - 0.5), h)
    shell(a, lambda u, v, w: P(u, v, 0.004 + 0.0045 * w), 3, 3, "tt_patch")
    for k in range(24):
        t = (k % 6 + 0.5) / 6
        u, v, sw = ((t, 0.05, 0), (t, 0.95, 0), (0.05, t, 1), (0.95, t, 1))[k // 6]
        g = (0 if sw else PI / 2) + a.rng.uniform(-0.25, 0.25)
        p, d = P(u, v, 0.0105), Vector((math.cos(g), math.sin(g), 0))
        stitch(a, p - d * 0.013, g, 0.026)
    for s in (1, -1):
        bar(a, [(1.04, s * 0.652, RAIL), (POST_B, s * 0.654, RAIL), (POST_C, s * 0.652, RAIL)], 0.0150, "tt_body", 12)
        # the cord that ties the canvas to the rail
        cord, n = [], 11
        for k in range(n):
            x = 1.02 - 1.64 * k / (n - 1)
            cord += [roof_at(x, s * 0.985, 0.006), Vector((x - 0.030, s * 0.700, RAIL - 0.0105)), Vector((x - 0.062, s * 0.648, RAIL - 0.0135)), Vector((x - 0.095, s * 0.636, RAIL + 0.010))]
            with at(a, around((0, s * 0.8, 0.6), roof_at(x, s * 0.978, 0.005))):
                nut(a, (0, 0, 0), (0, 0, 1), 0.0095, "brass", 7)
        a.tube(cord[:-3], 0.0042, "rope", segs=6)
    for x in BOWS:
        d = 0.008 if x > 1 else 0.0
        bar(a, [(x, 0.652, RAIL), (x + d, 0.53, RAIL + 0.040), (x + d, 0.30, RAIL + 0.076), (x + d, 0, RAIL + 0.090), (x + d, -0.30, RAIL + 0.076), (x + d, -0.53, RAIL + 0.040), (x, -0.652, RAIL)], 0.0105, "tt_body" if x > 1 else "tt_dark", 9, 0)


def cab(a):
    front(a)
    with dens(a, 0.7):
        bulkhead(a)
    with dens(a, 1.5):                                                                               # the driver has it before his eyes all the time
        dash(a)
    seats(a)
    with dens(a, 0.85):
        roof(a)
    # floor with four rubber mats, sills, running boards
    with dens(a, 0.6):
        a.box((1.735, 1.34, 0.020), (0.1825, 0, 0.443), "tt_dark", bevel=0.003)
    a.box((0.070, 0.580, 0.018), (1.070, 0, 0.443), "tt_dark", bevel=0)
    for s in (1, -1):
        for x0, x1 in ((0.490, 1.030), (-0.285, 0.300)):
            a.box((x1 - x0, 0.40, 0.006), ((x0 + x1) / 2, s * 0.35, 0.4545), "rubber", bevel=0)
            for k in range(8):
                rib(a, x0 + 0.015, x1 - 0.015, s * 0.35 - 0.168 + 0.048 * k, 0.4570, 0.024, 0.0035, "rubber")
        a.box((1.885, 0.052, 0.098), (0.252, s * 0.674, 0.413), "tt_body", bevel=0.012, segs=2)
        a.box((1.70, 0.006, 0.013), (0.262, s * 0.701, 0.424), "tt_chrome", bevel=0.002)
        with dens(a, 0.6):
            a.box((1.700, 0.098, 0.012), (0.235, s * 0.748, 0.300), "steel_rusty", bevel=0.003)
        bar(a, [(1.10, s * 0.700, 0.300), (1.10, s * 0.785, 0.300), (1.075, s * 0.798, 0.300), (-0.605, s * 0.798, 0.300), (-0.63, s * 0.785, 0.300), (-0.63, s * 0.700, 0.300)], 0.0095, "steel_dark", 9, 0)
        for x in (0.79, -0.31):                                                                      # tread where one steps on it
            for k in range(6):
                rib(a, x - 0.23, x + 0.23, s * (0.716 + 0.0135 * k), 0.3055, 0.009, 0.006, "steel")
        for x in (1.02, 0.25, -0.58):
            beam(a, (x, s * 0.655, 0.372), (x, s * 0.770, 0.292), 0.030, 0.012, "tt_dark")
        # posts between and behind the rows, handles to climb in with
        for x in (POST_B, POST_C):
            bar(a, [(x, s * 0.674, 0.42), (x, s * 0.672, 1.30), (x, s * 0.652, RAIL)], 0.0185, "tt_body", 13)
            a.cyl(0.030, 0.012, (x, s * 0.674, 0.466), "tt_body", segs=14, bevel=0.003)
        x = POST_B
        bar(a, [(x - 0.006, s * 0.672, 1.300), (x - 0.060, s * 0.674, 1.315), (x - 0.068, s * 0.674, 1.350), (x - 0.068, s * 0.670, 1.510), (x - 0.060, s * 0.668, 1.545), (x - 0.006, s * 0.665, 1.560)], 0.0095, "tt_chrome", 9, 2)
        # mirror
        p = post_a(s, 1.14)
        q = Vector((p.x + 0.060, s * 0.744, 1.330)) if s < 0 else Vector((p.x - 0.150, s * 0.744, 1.350))
        k = 1 if s < 0 else -1.6
        bar(a, [p, p + Vector((0.034 * k, s * 0.045, 0.010)), Vector((q.x + 0.018, q.y, q.z - 0.095)), q + Vector((0.018, 0, -0.02))], 0.0058, "tt_chrome", 8, 3)
        a.box((0.036, 0.022, 0.040), p, "tt_dark", bevel=0.005)
        with at(a, around((-1, -s * 0.30, 0.03), q)):
            turn(a, [(0.0, -0.030), (0.040, -0.026), (0.060, -0.008), (0.062, 0.004), (0.057, 0.006), (0.055, 0.001)], (0, 0, 0), "tt_dark", segs=34)
            with seen_from(a, 0, 0, 1):
                turn(a, [(0.056, 0.002), (0.0, 0.002)], (0, 0, 0), "bright_cut", segs=30)
    # upright handle for the one in front on the right, a bow that comes back from the post
    H = HANDLE
    lo, hi = post_a(-1, 1.055), post_a(-1, 1.400)
    bar(a, [lo, Vector((H.x + 0.060, H.y, H.z - 0.150)), Vector((H.x + 0.012, H.y, H.z - 0.128)), Vector((H.x, H.y, H.z - 0.095)), Vector((H.x, H.y, H.z + 0.095)), Vector((H.x + 0.012, H.y, H.z + 0.128)),
            Vector((H.x + 0.060, H.y, H.z + 0.150)), hi], 0.0125, "tt_chrome", 12, 0)
    pipe(a, H - Vector((0, 0, 0.088)), H + Vector((0, 0, 0.088)), 0.0150, "tt_grip", 14)
    for k in range(5):
        a.cyl(0.0162, 0.004, H + Vector((0, 0, -0.070 + 0.035 * k)), "tt_grip", segs=14)
    for p in (lo, hi):
        a.box((0.040, 0.040, 0.040), p, "tt_dark", bevel=0.006)
    # wall behind the rear row
    with dens(a, 0.5):
        a.box((0.005, 1.33, 0.800), (-0.6935, 0, 0.840), "tt_body", bevel=0)
    bar(a, [(-0.684, -0.672, 1.245), (-0.684, 0.672, 1.245)], 0.0115, "tt_body", 11)


# -- frame, engine, axle ----------------------------------------------------------------------------------------------
def under(a):
    for s in (1, -1):
        beam(a, (1.03, s * 0.31, 0.398), (-0.60, s * 0.31, 0.398), 0.045, 0.070, "tt_dark", bevel=0.005)
        beam(a, (-0.575, s * 0.31, 0.385), (-0.775, s * 0.31, 0.640), 0.045, 0.075, "tt_dark", bevel=0.005)
        beam(a, (-0.750, s * 0.31, 0.632), (-2.565, s * 0.31, 0.632), 0.045, 0.072, "tt_dark", bevel=0.005)
        # leaf springs with shackles, buckle over the axle
        y = s * 0.425
        for k, l in enumerate((0.38, 0.30, 0.21, 0.13)):
            z = R + 0.080 - 0.011 * k
            strap(a, [(REAR + l * t, y, z + 0.085 * (l / 0.38 * t) ** 2) for t in (-1, -0.55, 0, 0.55, 1)], (0, 1, 0), 0.054, 0.0085, "steel_rusty" if k % 2 else "steel_dark")
        for x in (-0.38, 0.38):
            beam(a, (REAR + x, y, R + 0.160), (REAR + x * 1.03, y, 0.640), 0.062, 0.014, "tt_dark", up=(1, 0, 0))
            a.cyl(0.0105, 0.090, (REAR + x, y, R + 0.166), "steel_rusty", rot=(PI / 2, 0, 0), segs=10)
        for x in (-0.034, 0.034):
            a.tube([(REAR + x, y - 0.034, R + 0.104), (REAR + x, y - 0.034, R - 0.022), (REAR + x, y, R - 0.042), (REAR + x, y + 0.034, R - 0.022), (REAR + x, y + 0.034, R + 0.104)], 0.0060, "steel", segs=7)
        a.box((0.105, 0.090, 0.012), (REAR, y, R + 0.094), "tt_dark", bevel=0.003)
        pipe(a, (REAR + 0.11, y - s * 0.055, R + 0.05), (REAR + 0.20, y - s * 0.10, 0.615), 0.019, "tt_dark", 12)     # shock absorber
        pipe(a, (REAR + 0.10, y - s * 0.050, R + 0.02), (REAR + 0.15, y - s * 0.075, 0.45), 0.011, "tt_chrome", 10)

        def guard(u, v, w):
            g = math.radians(4 + 172 * u)
            q = v * 2 - 1
            r = R + 0.050 + 0.003 * w - 0.020 * abs(q) ** 6
            return Vector((REAR + r * math.cos(g), s * TRACK + q * 0.092, R + r * math.sin(g)))
        shell(a, guard, 11, 4, "tt_body")
        a.tube([guard(i / 11, 0.5 + s * 0.5, 1) for i in range(12)], 0.0055, "tt_body", segs=7)
        for x in (0.20, -0.20):
            beam(a, (REAR + x, s * 0.34, 0.615), (REAR + x, s * 0.66, 0.572), 0.028, 0.010, "tt_dark")
        a.box((0.008, 0.175, 0.200), (REAR - R - 0.056, s * TRACK, R - 0.050), "rubber", rot=(0, 0.07, 0), bevel=0.002)      # flap
        a.box((0.013, 0.178, 0.022), (REAR - R - 0.057, s * TRACK, R + 0.046), "steel_rusty", bevel=0.003)
    # axle tube, differential, shaft
    pipe(a, (REAR, -TRACK + 0.06, R), (REAR, TRACK - 0.06, R), 0.028, "iron_cast", 14)
    a.sphere(0.100, (REAR, 0, R), "iron_cast", scale=(1.0, 0.78, 1.0), u=20, v=13)
    with at(a, around((-1, 0, 0), (REAR - 0.052, 0, R))):
        turn(a, [(0.088, 0.0), (0.088, 0.014), (0.070, 0.034), (0.030, 0.046), (0.0, 0.048)], (0, 0, 0), "iron_cast", segs=22)
        rivets(a, [(0.080 * math.cos(2 * PI * i / 8), 0.080 * math.sin(2 * PI * i / 8), 0.014) for i in range(8)], (0, 0, 1), 0.007, "steel_rusty")
    pipe(a, (REAR + 0.08, 0, R + 0.01), (-1.06, 0, 0.40), 0.019, "steel_dark", 12)
    # engine below the front of the bed: crankcase, finned cylinder, starter wheel to the right
    E = Vector((-0.925, -0.02, 0))
    a.box((0.29, 0.30, 0.19), E + Vector((0, 0.02, 0.395)), "iron_cast", bevel=0.018, segs=2)
    for k in range(7):
        a.box((0.20, 0.205, 0.0065), E + Vector((0, 0, 0.500 + 0.0155 * k)), "tin", bevel=0)
    a.box((0.13, 0.13, 0.13), E + Vector((0, 0, 0.550)), "iron_cast", bevel=0.008)
    with at(a, around((0, -1, 0), E + Vector((0, -0.130, 0.395)))):
        turn(a, [(0.098, 0.0), (0.098, 0.020), (0.086, 0.040), (0.040, 0.046), (0.036, 0.058), (0.0, 0.060)], (0, 0, 0), "tt_dark", segs=26)
        for i in range(10):
            with at(a, Matrix.Rotation(2 * PI * i / 10, 4, "Z")):
                a.box((0.032, 0.007, 0.004), (0.064, 0, 0.0435), "steel", bevel=0)
    # exhaust to the left, silencer with two bands, the pipe ends before the wheel
    bar(a, [(-0.870, 0.08, 0.52), (-0.830, 0.24, 0.49), (-0.785, 0.42, 0.36), (-0.775, 0.53, 0.300)], 0.0190, "steel_rusty", 12, 3)
    with at(a, around((-1, 0, 0), (-0.755, 0.545, 0.292))):
        turn(a, [(0.0, 0.0), (0.032, 0.0), (0.057, 0.024), (0.059, 0.070), (0.055, 0.074), (0.059, 0.080), (0.059, 0.190), (0.055, 0.194), (0.059, 0.200), (0.057, 0.245), (0.024, 0.262), (0.0, 0.262)], (0, 0, 0), "steel_rusty", segs=24)
    bar(a, [(-1.01, 0.545, 0.292), (-1.065, 0.555, 0.285), (-1.085, 0.62, 0.275), (-1.090, 0.735, 0.268)], 0.0145, "steel_rusty", 12, 3)
    # tool box over it
    a.box((0.315, 0.155, 0.150), (-0.915, 0.690, 0.505), "tt_dark", bevel=0.008)
    a.box((0.325, 0.165, 0.026), (-0.915, 0.690, 0.585), "tt_dark", bevel=0.007)
    for x in (-1.005, -0.825):
        a.box((0.024, 0.008, 0.050), (x, 0.772, 0.560), "tt_chrome", bevel=0.002)
    bar(a, [(-0.965, 0.772, 0.505), (-0.962, 0.792, 0.500), (-0.868, 0.792, 0.500), (-0.865, 0.772, 0.505)], 0.0055, "tt_chrome", 8, 0)
    for x in (-1.02, -0.81):
        beam(a, (x, 0.33, 0.605), (x, 0.70, 0.602), 0.026, 0.010, "tt_dark")
    # tank on the right with its cap, in two straps
    with at(a, around((-1, 0, 0), (-0.735, -0.665, 0.490))):
        turn(a, [(0.0, 0.0), (0.080, 0.0), (0.100, 0.014), (0.103, 0.045), (0.103, 0.315), (0.100, 0.346), (0.080, 0.360), (0.0, 0.360)], (0, 0, 0), "tt_cream", segs=28)
        for z in (0.075, 0.285):
            a.tube([(0.1055 * math.cos(2 * PI * k / 18), 0.1055 * math.sin(2 * PI * k / 18), z) for k in range(18)], 0.0062, "tt_dark", segs=6, closed=True)
    for x in (-0.81, -1.02):
        beam(a, (x, -0.33, 0.605), (x, -0.70, 0.602), 0.026, 0.010, "tt_dark")
    with at(a, around((0, -0.80, 0.60), (-0.880, -0.745, 0.550))):
        a.cyl(0.027, 0.026, (0, 0, 0.008), "tt_dark", segs=18, bevel=0.004)
        for i in range(8):
            with at(a, Matrix.Rotation(2 * PI * i / 8, 4, "Z")):
                a.box((0.006, 0.009, 0.022), (0.027, 0, 0.008), "tt_dark", bevel=0)
    # spare wheel below the tail
    c = Vector((-2.215, 0, 0.500))
    turn(a, [(0.168, -0.050), (0.194, -0.068), (0.244, -0.066), (0.276, -0.026), (0.276, 0.026), (0.244, 0.066)], c, "rubber", segs=38)
    with seen_from(a, 0, 0, -1):
        turn(a, [(0.173, -0.054), (0.150, -0.036), (0.120, -0.034), (0.080, -0.010), (0.0, -0.016)], c, "tt_cream", segs=28)
    beam(a, c + Vector((0, 0.33, -0.030)), c + Vector((0, -0.33, -0.030)), 0.045, 0.012, "steel_rusty")
    a.cyl(0.018, 0.030, c + Vector((0, 0, -0.045)), "steel_rusty", segs=8)
    for s in (1, -1):
        beam(a, c + Vector((0, s * 0.325, -0.036)), c + Vector((0, s * 0.325, 0.105)), 0.045, 0.012, "steel_rusty", up=(0, 1, 0))


# -- steering ---------------------------------------------------------------------------------------------------------
def steer(a):
    """In its place; the game turns it round HEAD"""
    p, d = HEAD
    ax, crown = Vector((FRONT, 0, R)), p - d * 0.012
    pipe(a, crown, p + d * 0.16, 0.024, "steel_dark", 14)
    a.cyl(0.036, 0.030, p + d * 0.045, "tt_dark", rot=around(d), segs=18, bevel=0.004)
    beam(a, p + d * 0.085, p + d * 0.085 + Vector((0.03, 0.13, 0)), 0.030, 0.014, "steel_dark")        # arm for the steering rod
    a.sphere(0.017, p + d * 0.085 + Vector((0.03, 0.13, 0.004)), "steel_rusty", u=14, v=10)
    a.box((0.095, 0.275, 0.030), crown, "tt_dark", rot=(0, -0.245, 0), bevel=0.007)
    for s in (1, -1):                                                                                # leading link fork with a spring on each side
        hip = crown + Vector((0, s * 0.118, 0))
        knee = Vector((FRONT - 0.150, s * 0.118, R + 0.030))
        bar(a, [hip, hip.lerp(knee, 0.5) + Vector((-0.016, 0, 0)), knee], 0.0190, "tt_dark", 13, 3)
        beam(a, knee, ax + Vector((0.034, s * 0.118, 0)), 0.019, 0.046, "tt_dark", bevel=0.005)
        lo, hi = ax + Vector((-0.020, s * 0.140, 0.032)), crown + Vector((0.040, s * 0.126, -0.012))
        bar(a, [lo, hi], 0.0095, "tt_chrome", 9)
        ln, M = (hi - lo).length, around(hi - lo, lo)
        n = 7 * 8
        a.tube([M @ Vector((0.0215 * math.cos(2 * PI * k / 8), 0.0215 * math.sin(2 * PI * k / 8), ln * (0.14 + 0.70 * k / n))) for k in range(n + 1)], 0.0044, "steel_rusty", segs=6, smooth_path=0)
        for f in (0.11, 0.87):
            with at(a, M):
                a.cyl(0.027, 0.009, (0, 0, ln * f), "tt_dark", segs=14)
        a.bolt(knee + Vector((0, s * 0.010, 0)), "steel_rusty", (0, s, 0), 0.0135)
        a.bolt(ax + Vector((0, s * 0.130, 0)), "steel_rusty", (0, s, 0), 0.0165)
    a.cyl(0.0105, 0.270, ax, "steel_dark", rot=(PI / 2, 0, 0), segs=12)

    def guard(u, v, w):
        g = math.radians(-8 + 152 * u)
        y = v * 2 - 1
        r = R + 0.032 + 0.012 * (1 - y * y) + 0.003 * w - 0.026 * abs(y) ** 5
        return Vector((FRONT + r * math.cos(g), y * 0.086, R + r * math.sin(g)))
    shell(a, guard, 14, 5, "tt_body")
    for s in (0, 1):
        a.tube([guard(i / 14, s, 1) for i in range(15)], 0.0048, "tt_body", segs=7)
    with at(a, move(*guard(1.0, 0.5, 0)) @ rotm("Y", 28)):                                          # flap behind the wheel
        a.box((0.007, 0.160, 0.120), (0, 0, -0.050), "rubber", bevel=0.002)
    for s in (1, -1):
        bar(a, [(FRONT + 0.02, s * 0.120, R), (FRONT + 0.10, s * 0.112, R + 0.14), (FRONT + 0.165, s * 0.086, R + 0.252)], 0.0060, "steel_dark", 7, 2)


# -- bed ------------------------------------------------------------------------------------------------------------
def deck(a, x0, x1, y0, y1, z, n):
    """Boards side by side with their faces exactly at z; only thin grooves between them"""
    w = (y1 - y0) / n
    for i in range(n):
        y = y0 + w * (i + 0.5)
        t, k = bmesh.new(), w / 2
        rows = [[t.verts.new((x - (x0 + x1) / 2, yy, zz)) for yy, zz in ((-k, -0.008), (-k + 0.0035, 0), (k - 0.0035, 0), (k, -0.008))] for x in (x0, x1)]
        for j in range(3):
            t.faces.new((rows[0][j], rows[0][j + 1], rows[1][j + 1], rows[1][j]))
        a.add(t, "tt_board2" if i % 4 == 1 else "tt_board", ((x0 + x1) / 2, y, z))


def bed(a):
    H, n = TOP - BED - 0.008, 3
    deck(a, HINGE.x + 0.002, BF, -BS, BS, BED, 10)
    a.box((0.004, 2 * BS, 0.0085), (HINGE.x + 0.0045, 0, BED - 0.0048), "tt_board", bevel=0)
    with dens(a, 0.4):
        a.box((BF - HINGE.x - 0.004, 2 * BS - 0.01, 0.022), ((BF + HINGE.x) / 2, 0, BED - 0.020), "tt_board", bevel=0)
        for x in (-0.80, -1.24, -1.72, -2.14):
            beam(a, (x, -0.745, 0.668), (x, 0.745, 0.668), 0.046, 0.046, "tt_dark", bevel=0.004)
    beam(a, (HINGE.x + 0.026, -0.789, 0.6645), (HINGE.x + 0.026, 0.789, 0.6645), 0.046, 0.095, "tt_body", bevel=0.005)
    ph, xs = H / n, [BF - 0.010 - 0.450 * i for i in range(4)]
    for s in (1, -1):
        beam(a, (BF + 0.024, s * 0.770, 0.668), (HINGE.x + 0.003, s * 0.770, 0.668), 0.040, 0.086, "tt_body", bevel=0.005)
        for k in range(n):                                                                           # boards, irons with bolts, iron on the upper edge
            a.box((BF - HINGE.x + 0.018, 0.024, ph + (0 if k else 0.016)), ((BF + HINGE.x) / 2 + 0.010, s * (BS + 0.012), BED + ph * (k + 0.5) - (0 if k else 0.008)), "tt_board2" if (k + (s > 0)) % 3 == 0 else "tt_board", bevel=0.004)
        for x in xs:
            a.box((0.050, 0.012, 0.548), (x, s * (BS + 0.030), 0.886), "tt_body", bevel=0.003)
            for k in range(n):
                for dz in (-0.036, 0.036):
                    nut(a, (x, s * (BS + 0.036), BED + ph * (k + 0.5) + dz), (0, s, 0), 0.0090)
        a.box((BF - HINGE.x + 0.020, 0.040, 0.010), ((BF + HINGE.x) / 2 + 0.008, s * (BS + 0.020), TOP - 0.005), "tt_body", bevel=0.003)
        # corner post with the lug of the chain and the eye for the bolt of the gate
        a.box((0.050, 0.0275, 0.560), (HINGE.x + 0.026, s * (BS + 0.0148), 0.890), "tt_body", bevel=0.004)
        for z in (0.80, 0.95, 1.10):
            nut(a, (HINGE.x + 0.036, s * (BS + 0.0285), z), (0, s, 0), 0.0095)
        a.tube([CHAIN + Vector((0.012 * math.cos(g), s * (CHAIN.y - 0.010) - CHAIN.y, 0.012 * math.sin(g) + 0.010)) for g in [2 * PI * k / 8 for k in range(8)]], 0.0040, "steel", segs=6, closed=True)
        # hooks for the ropes
        for i in range(4):
            x = BF - 0.235 - 0.450 * i
            bar(a, [(x - 0.020, s * 0.786, 0.690), (x - 0.020, s * 0.803, 0.674), (x + 0.020, s * 0.803, 0.674), (x + 0.020, s * 0.786, 0.690)], 0.0058, "steel", 7, 0)
        # lamps, flap irons, reflector
        a.box((0.024, 0.235, 0.098), (HINGE.x + 0.006, s * 0.655, 0.558), "tt_dark", bevel=0.006)
        for y, m, r in ((0.710, "tt_ruby", 0.036), (0.612, "tt_amber", 0.032)):
            with at(a, around((-1, 0, 0), (HINGE.x - 0.006, s * y, 0.558))):
                with seen_from(a, 0, 0, 1):
                    turn(a, [(r + 0.002, 0.0), (r + 0.001, 0.011), (r - 0.005, 0.011)], (0, 0, 0), "tt_chrome", segs=20)
                    turn(a, [(r - 0.004, 0.009), (r * 0.6, 0.019), (0.0, 0.023)], (0, 0, 0), m, segs=18)
        beam(a, (HINGE.x + 0.022, s * 0.655, 0.590), (HINGE.x + 0.022, s * 0.655, 0.640), 0.040, 0.010, "tt_dark", up=(1, 0, 0))
        for x in (-1.05, -1.98):
            with at(a, around((0, s, 0), (x, s * 0.790, 0.668))):
                a.cyl(0.023, 0.008, (0, 0, 0.002), "tt_amber", segs=16, bevel=0.002)
    # front wall and the rack over it, which keeps long things away from the cab
    for k in range(n):
        a.box((0.020, 2 * BS + 0.040, ph + (0 if k else 0.016)), (BF + 0.010, 0, BED + ph * (k + 0.5) - (0 if k else 0.008)), "tt_board" if k != 1 else "tt_board2", bevel=0.004)
    a.box((0.028, 2 * BS + 0.075, 0.010), (BF + 0.0145, 0, TOP - 0.005), "tt_body", bevel=0.003)
    r0 = BF + 0.017
    bar(a, [(r0, 0.765, 0.700), (r0, 0.765, 1.440), (r0, 0.745, 1.495), (r0, 0.690, 1.515), (r0, -0.690, 1.515), (r0, -0.745, 1.495), (r0, -0.765, 1.440), (r0, -0.765, 0.700)], 0.0160, "tt_body", 12)
    bar(a, [(r0, 0.765, 1.335), (r0, -0.765, 1.335)], 0.0100, "tt_body", 9)
    for i in range(7):
        y = -0.57 + 0.19 * i
        bar(a, [(r0, y, TOP - 0.01), (r0, y, 1.510)], 0.0080, "tt_body", 8)
    # number plate without a number, bumper with a step, tow hook
    a.box((0.008, 0.300, 0.085), (HINGE.x - 0.001, 0, 0.560), "tt_cream", bevel=0.003)
    a.box((0.006, 0.316, 0.100), (HINGE.x + 0.004, 0, 0.560), "tt_dark", bevel=0.002)
    for y in (-0.115, 0.115):
        a.bolt((HINGE.x - 0.004, y, 0.560), "steel", (-1, 0, 0), 0.0070)
        beam(a, (HINGE.x + 0.018, y, 0.560), (HINGE.x + 0.018, y, 0.640), 0.024, 0.008, "tt_dark", up=(1, 0, 0))
    bar(a, [(-2.44, 0.600, 0.560), (-2.560, 0.600, 0.440), (-2.612, 0.560, 0.418), (-2.612, -0.560, 0.418), (-2.560, -0.600, 0.440), (-2.44, -0.600, 0.560)], 0.0200, "tt_chrome", 12, 0)
    for s in (1, -1):
        beam(a, (-2.50, s * 0.310, 0.615), (-2.600, s * 0.310, 0.425), 0.034, 0.014, "tt_dark")
        a.box((0.070, 0.300, 0.012), (-2.590, s * 0.420, 0.440), "steel_rusty", bevel=0.003)
    bar(a, [(-2.570, 0.0, 0.500), (-2.612, 0, 0.498), (-2.630, 0, 0.480), (-2.626, 0, 0.455), (-2.604, 0, 0.446)], 0.0095, "steel_rusty", 10, 2)
    beam(a, (-2.550, 0, 0.640), (-2.570, 0, 0.490), 0.050, 0.014, "tt_dark")
    # a rope along the hooks on the left, a coil of it on the right
    P = []
    for i in range(4):
        x = BF - 0.235 - 0.450 * i
        P += [(x, 0.800, 0.668), (x - 0.12, 0.798, 0.628), (x - 0.225, 0.797, 0.612), (x - 0.335, 0.798, 0.628)] if i < 3 else [(x, 0.800, 0.668)]
    bar(a, P, 0.0075, "rope", 8, 2)
    x = BF - 0.235 - 0.450
    for k in range(2):
        r = 0.100 + 0.013 * k
        a.tube([(x + r * 0.82 * math.sin(2 * PI * i / 16), -0.787 - 0.008 * (k % 2), 0.800 - 0.008 * k + r * math.cos(2 * PI * i / 16)) for i in range(16)], 0.0066, "rope", segs=8, closed=True)
    a.tube([(x + 0.03 * math.cos(g), -0.789 + 0.014 * math.sin(g), 0.900) for g in [2 * PI * i / 8 for i in range(8)]], 0.0070, "rope", segs=6, closed=True)


def gate(a):
    """In the frame of the hinge, standing up: its inner face is x = 0"""
    H, W = TOP - BED, 0.790
    ph = (H - 0.008) / 3
    for k in range(3):
        a.box((0.024, 2 * W - 0.012, ph + (0.0 if k else 0.006)), (-0.0125, 0, ph * (k + 0.5) - (0.0 if k else 0.003)), "tt_board2" if k == 1 else "tt_board", bevel=0.0035)
    a.box((0.034, 2 * W, 0.009), (-0.017, 0, H - 0.0045), "tt_body", bevel=0.003)
    for s in (1, -1):                                                                                # irons at the ends, there the chains hold
        a.box((0.034, 0.010, H - 0.030), (-0.017, s * (W - 0.004), H / 2 + 0.008), "tt_body", bevel=0.003)
        a.tube([(-0.017 + 0.010 * math.cos(g), s * CHAIN.y, 0.400 + 0.010 * math.sin(g)) for g in [2 * PI * k / 8 for k in range(8)]], 0.0040, "steel", segs=6, closed=True)
        # sliding bolt that holds the gate shut
        a.box((0.006, 0.150, 0.050), (-0.027, s * 0.690, 0.345), "steel_dark", bevel=0.002)
        bar(a, [(-0.036, s * 0.625, 0.345), (-0.036, s * 0.788, 0.345)], 0.0075, "tt_chrome", 10)
        bar(a, [(-0.036, s * 0.665, 0.345), (-0.042, s * 0.665, 0.330), (-0.044, s * 0.665, 0.300)], 0.0062, "tt_chrome", 8)
        for y in (0.640, 0.735):
            a.box((0.020, 0.018, 0.026), (-0.036, s * y, 0.345), "steel", bevel=0.003)
    for y in (-0.56, -0.19, 0.19, 0.56):                                                             # hinge irons
        a.box((0.010, 0.052, H - 0.020), (-0.029, y, H / 2 + 0.002), "tt_body", bevel=0.003)
        for k in range(3):
            for dz in (-0.034, 0.034):
                nut(a, (-0.034, y, ph * (k + 0.5) + dz), (-1, 0, 0), 0.0092)
        a.cyl(0.0125, 0.086, (-0.020, y, -0.004), "steel_dark", rot=(PI / 2, 0, 0), segs=13, bevel=0.002)
    bar(a, [(-0.026, 0.085, 0.300), (-0.049, 0.078, 0.300), (-0.049, -0.078, 0.300), (-0.026, -0.085, 0.300)], 0.0070, "tt_chrome", 10, 0)


def chains(a):
    """In the frame of their upper ends (y = 0 in the middle): hang down, 0.566 long; the lower end reaches the lug of the folded gate"""
    for s in (1, -1):
        y = s * CHAIN.y
        n, r, w = 10, 0.0047, 0.0106
        p = 0.560 / n
        for i in range(n):
            c, d = -0.003 - p * (i + 0.5), Vector((1, 0, 0) if i % 2 else (0, 1, 0))
            a.tube([Vector((0, y, c + z)) + d * q for q, z in ((w, 0.017), (0, 0.031), (-w, 0.017), (-w, -0.017), (0, -0.031), (w, -0.017))], r, "steel", segs=6, closed=True)


# -- the pieces --------------------------------------------------------------------------------------------------------
HELM_AT = Matrix.Translation(HELM) @ Matrix((Vector((HELM_N.z, 0, -HELM_N.x)), Vector((0, 1, 0)), HELM_N)).transposed().to_4x4()


def cab_all(a):
    cab(a)
    with dens(a, 0.5):
        under(a)


def box(x0, x1, y0, y1, z0, z1):
    return [Vector((x, y, z)) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]


def both(*b):
    return [box(*b), box(b[0], b[1], -b[3], -b[2], b[4], b[5])]


def cab_hulls():
    n = lambda us, vs: [nose(u, v) for u in us for v in vs]
    out = [box(-0.690, 1.10, -0.70, 0.70, 0.355, FLOOR)]                                              # floor
    side = lambda s: n((s, s * 0.7, s * 0.34), (0, 0.5, 1)) + [Vector((1.12, s * 0.69, z)) for z in (0.42, 0.93)] + [Vector((1.12, s * 0.24, z)) for z in (0.62, 1.10)]
    out += [side(-1), n((-0.34, 0, 0.34), (0, 0.5, 1)) + [Vector((1.12, y, z)) for y in (-0.24, 0.24) for z in (0.66, 1.12)], side(1)]
    out += both(0.09, 0.50, 0.08, 0.58, 0.625, SEAT) + both(0.005, 0.09, 0.09, 0.57, 0.65, 1.05)       # front seats
    out += [box(-0.69, -0.26, -0.635, 0.635, 0.46, SEAT), box(-0.696, -0.670, -0.67, 0.67, 0.46, 1.25)]
    out += [[roof_at(x, q, h) for x in (ROOF0, 1.10) for q in (-1, -0.6, 0.6, 1) for h in (0.0, 0.004)] + [Vector((x, y, RAIL - 0.008)) for x in (ROOF0, 1.10) for y in (-0.66, 0.66)]]
    for p0, p1 in ((tuple(nose(1, 1)), (1.04, 0.652, RAIL)), ((POST_B, 0.673, 0.46), (POST_B, 0.654, RAIL)), ((POST_C, 0.673, 1.24), (POST_C, 0.654, RAIL))):
        for s in (1, -1):
            out.append([Vector((p[0] + dx, s * p[1] + dy, p[2])) for p in (p0, p1) for dx in (-0.018, 0.018) for dy in (-0.018, 0.018)])
    out += both(-0.63, 1.10, 0.700, 0.800, 0.285, 0.312)                                              # running boards
    out += [box(-1.10, -0.70, -0.76, 0.76, 0.30, 0.60)] + both(REAR - 0.33, REAR + 0.33, 0.57, 0.75, 0.30, 0.61)
    return out


def bed_hulls():
    x0 = HINGE.x
    return [box(x0, BF, -BS, BS, 0.62, BED)] + both(x0, BF, BS, 0.800, 0.62, TOP) + \
           [box(BF, BF + 0.028, -0.790, 0.790, 0.62, TOP), box(BF + 0.001, BF + 0.033, -0.780, 0.780, TOP, 1.530), box(-2.632, -2.50, -0.60, 0.60, 0.40, 0.60)]


# piece: builder, texture size, its place on the tuktuk (= pivot), collision in the place it has there
PIECES = {"Cab": (cab_all, 2048, Matrix(), cab_hulls), "Bed": (bed, 1024, Matrix(), bed_hulls),
          "Gate": (gate, 1024, Matrix.Translation(HINGE), lambda: [box(HINGE.x - 0.034, HINGE.x, -0.790, 0.790, BED, TOP)]),
          "Chain": (chains, 256, Matrix.Translation((CHAIN.x, 0, CHAIN.z)), None), "Steer": (steer, 1024, Matrix.Translation(HEAD[0]), None),
          "Helm": (helm, 512, HELM_AT, None), "Wheel": (wheel, 1024, Matrix.Translation((0, 0, R)), None)}
IN_PLACE = ("Steer",)                                                                                # built where it stands, not round its pivot


def build(a, n, at_=None):
    fn, _, M, _ = PIECES[n]
    with at(a, Matrix() if n in IN_PLACE else (at_ or M)):
        fn(a)


def hull(name, pts):
    t = bmesh.new()
    for p in pts:
        t.verts.new(p)
    r = bmesh.ops.convex_hull(t, input=t.verts)
    bmesh.ops.delete(t, geom=[v for v in set(r["geom_interior"]) | set(r["geom_unused"]) if isinstance(v, bmesh.types.BMVert) and v.is_valid], context="VERTS")
    me = bpy.data.meshes.new(name)
    t.to_mesh(me)
    t.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def export(a, n):
    """Bakes the piece in its place on the tuktuk (dust comes from below there), then moves its pivot to the origin"""
    _, tex, M, hulls = PIECES[n]
    ob = a.finish(tex=tex, samples=20, preview=False)
    I = M.inverted()
    ob.data.transform(I)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    extra = [hull("UCX_%s_%02d" % (a.name, i), [I @ p for p in pts]) for i, pts in enumerate(hulls() if hulls else [])]
    for h in extra:
        h.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, a.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, object_types={"MESH"})
    print("[G102] %s exported, %d collision hulls" % (n, len(extra)))
    for h in extra:
        bpy.data.objects.remove(h)
    kit.shoot("g102_" + n.lower(), ([min(v.co[i] for v in ob.data.vertices) for i in range(3)], [max(v.co[i] for v in ob.data.vertices) for i in range(3)]), (-0.7, -1.2, 0.6))


def pieces(names, bake):
    kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Tuktuk")
    kit.TEX = os.path.join(kit.OUT, "Textures")
    os.makedirs(kit.TEX, exist_ok=True)
    whole = 0
    for n in names:
        a = Game("SM_Tuktuk_" + n, 102)
        build(a, n)
        tris = sum(len(f.verts) - 2 for f in a.bm.faces)
        whole += tris * (3 if n == "Wheel" else 1)
        print("[G102] %s: %d tris" % (n, tris))
        if bake:
            export(a, n)
    print("[G102] tuktuk: %d tris" % whole)


# -- pictures ----------------------------------------------------------------------------------------------------------
def assemble(open_=0.0, turn_=0.0):
    a = Game("SM_Tuktuk", 102)
    build(a, "Cab"), build(a, "Bed")
    build(a, "Gate", Matrix.Translation(HINGE) @ rotm("Y", -90 * open_))
    build(a, "Chain", PIECES["Chain"][2] @ rotm("Y", 45 * open_))
    build(a, "Helm", HELM_AT @ rotm("Z", turn_ * 1.7))
    S = Matrix.Translation(HEAD[0]) @ Matrix.Rotation(math.radians(turn_), 4, HEAD[1]) @ Matrix.Translation(-HEAD[0])
    with at(a, S):
        steer(a)
        with at(a, move(FRONT, 0, R)):
            wheel(a, 1)
    for s in (1, -1):
        with at(a, move(REAR, s * TRACK, R)):
            wheel(a, s)
    me = bpy.data.meshes.new(a.name)
    a.bm.to_mesh(me)
    for m in a.mats:
        me.materials.append(kit._material(m))
    ob = bpy.data.objects.new(a.name, me)
    bpy.context.scene.collection.objects.link(ob)
    lo, hi = ([f(v.co[i] for v in me.vertices) for i in range(3)] for f in (min, max))
    print("[G102] whole: %d tris, x %.3f..%.3f, y %.3f..%.3f, z %.3f..%.3f" % (sum(len(p.vertices) - 2 for p in me.polygons), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    return ob


ALL = ((-2.64, -0.8, 0.0), (1.76, 0.8, 2.15))
VIEWS = {"front": dict(cam=(1.0, 0.95, 0.42)), "front2": dict(cam=(1.0, -0.42, 0.20)), "rear": dict(cam=(-1.0, -0.85, 0.50)), "side": dict(cam=(0.0, 1.0, 0.08), lens=62), "top": dict(cam=(-0.25, 0.3, 1.0)),
         "open": dict(cam=(-1.0, 0.72, 0.62), box=((-3.05, -0.8, 0.0), (0.4, 0.8, 1.9))), "bed": dict(cam=(-1.0, 0.25, 0.95), box=((-3.05, -0.8, 0.4), (-0.7, 0.8, 1.2))),
         "cab": dict(cam=(-0.05, 1.0, 0.36), box=((-0.6, -0.6, 0.45), (1.3, 0.6, 1.6))), "dash": dict(cam=(-1.0, 0.45, 0.75), box=((0.70, -0.3, 0.75), (1.3, 0.55, 1.35))),
         "nose": dict(cam=(1.0, 0.45, 0.15), box=((1.1, -0.65, 0.3), (1.75, 0.65, 1.2))), "tail": dict(cam=(-1.0, 0.5, 0.05), box=((-2.6, -0.8, 0.2), (-2.4, 0.8, 1.2))),
         "under": dict(cam=(-0.5, 1.0, -0.12), box=((-2.4, -0.7, 0.1), (-0.6, 0.7, 0.75)))}


def look(name, eye, to, lens, size=(1280, 800)):
    """A picture from a certain point"""
    eye, to = Vector(eye), Vector(to)
    r = (eye - to).length * 13.5 / lens / math.sqrt(3)
    q = Vector((r, r, r))
    kit.shoot(name, (to - q, to + q), eye - to, size=size, lens=lens)


def backs():
    """Looking for holes: the back of a face, which the game does not draw, glows"""
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        nt = m.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL" and n.inputs[0].links), None)
        if out:
            mix, geo, em = (nt.nodes.new("ShaderNode" + k) for k in ("MixShader", "NewGeometry", "Emission"))
            em.inputs[0].default_value, em.inputs[1].default_value = (1, 0, 0.8, 1), 3.0
            src = out.inputs[0].links[0].from_socket
            nt.links.new(geo.outputs["Backfacing"], mix.inputs[0]), nt.links.new(src, mix.inputs[1]), nt.links.new(em.outputs[0], mix.inputs[2]), nt.links.new(mix.outputs[0], out.inputs[0])


def sketch(views, tag="", sitters=None, holes=False, swap=0):
    for op in (0.0, 1.0):
        group = [v for v in views if (v in ("open", "bed")) == bool(op)]
        if not group:
            continue
        assemble(op, 0 if op or "turned" not in views else 24)
        if sitters:
            with bpy.data.libraries.load(sitters) as (src, dst):
                dst.objects = [o for o in src.objects if o.startswith("body_")]
            grey = bpy.data.materials.new("grey")
            grey.diffuse_color = (0.6, 0.45, 0.3, 1)
            for i, (x, y) in enumerate(((0.58, 0.33), (0.58, -0.33), (-0.18, 0.33), (-0.18, -0.33))):
                clip, who = ("Drive", "RideFront", "RideBack", "RideBack")[i], ("koca", "zargana")[(i + i // 2 + swap) % 2]
                o = bpy.data.objects.new("sit%d" % i, next(b.data for b in dst.objects if b.name.startswith("body_%s_%s" % (clip, who))))
                o.data.materials.clear()
                o.data.materials.append(grey)
                o.matrix_world = Matrix.Translation((x, y, FLOOR)) @ Matrix.Rotation(PI / 2, 4, "Z")
                bpy.context.scene.collection.objects.link(o)
        if holes:
            backs()
        for v in group:
            if v == "driver":
                look("g102_driver" + tag, EYE, EYE + Vector((1, -0.06, -0.24)), 18)
            elif v == "back":
                look("g102_back" + tag, (-0.42, -0.33, 1.54), (0.8, 0.12, 1.12), 20)
            elif v == "wheel":
                look("g102_wheel" + tag, (0.36, 0.66, 1.56), (0.98, 0.26, 1.06), 26)
            elif v == "feet":
                look("g102_feet" + tag, (0.42, 0.62, 1.05), (1.05, 0.16, 0.56), 22)
            elif ":" in v:                                                                           # name:eye:to:lens, points as x/y/z
                n, e, t, l = v.split(":")
                look("g102_" + n + tag, [float(x) for x in e.split("/")], [float(x) for x in t.split("/")], float(l))
            elif v in VIEWS:
                kw = dict(VIEWS[v])
                kit.shoot("g102_%s%s" % (v, tag), kw.pop("box", ALL), size=(1280, 860), **kw)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    opt = dict(x.split("=", 1) for x in args if "=" in x)
    if "sketch" in args:
        sketch(opt.get("views", "front,rear,side,cab,driver,dash,open,bed").split(","), opt.get("tag", ""), opt.get("sitters"), "holes" in args, int(opt.get("swap", 0)))
    if "count" in args or "bake" in args:
        pieces([x for x in args if x in PIECES] or list(PIECES), "bake" in args)
