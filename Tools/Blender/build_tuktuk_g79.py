"""
G-79: the tuktuk of the island, a three-wheeled cargo tuktuk with a cab for the driver and a bed for wood, corn and goods.

Metres, Z up, X = forwards (Unreal gets (x, -y, z)). Origin: on the ground, in the middle between the wheels.
Moving parts are built round their own pivot, so that the game can turn them:
  body     everything that stands still
  steer    fork, front mudguard and handlebar; turns round the slanted axis HEAD (pivot, direction)
  wheel    one wheel round its axle (front and rear are the same)
  gate     tailgate, folds down round its lower edge

  blender --background --factory-startup --python Tools/Blender/build_tuktuk_g79.py -- sketch [red blue yellow] [views=front,rear,side,cab,loaded]
     sketch = pictures with the procedural materials, nothing is baked or exported -> Saved/TuktukPreview
  ... -- count                       triangles of the game's pieces
  ... -- bake [Cab Bed Gate ...]     the game's pieces: fewer segments, one baked texture set each -> SourceArt/Art/Props/Tuktuk
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_gym_g27 as gym                                                                   # noqa: E402
import dorm_detail_kit as kit                                                                      # noqa: E402
from build_dorm_gym_g27 import around, at, beam, dens, hard, loft, move, pipe, rotm, strap, turn     # noqa: E402
from dorm_detail_kit import Asset, style                                                           # noqa: E402

PI = math.pi
if "DORM_PREVIEW" not in os.environ:
    kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "TuktukPreview")

FRONT, REAR, TRACK, R = 1.10, -0.95, 0.56, 0.255          # x of the axles, half the rear track, wheel radius
FLOOR = 0.42                                              # floor of the cab
BED0, BED1, BEDW, BED = -1.72, -0.20, 0.70, 0.66          # bed: rear and front end, half width, height of its floor
SIDE = 0.40                                               # height of the boards round the bed
ROOF = 1.86
HEAD = (Vector((0.98, 0, 0.62)), Vector((-0.34, 0, 1.0)).normalized())                             # steering axis

PAINTS = {"red": ("#A93A2C", "#86291F"), "blue": ("#2F6CA3", "#235283"), "yellow": ("#D09A34", "#A87723")}
style("tt_cream", like="paint_white", a="#D9CDAE", b="#B9AC8C", wear=0.55, rust=0.35)
style("tt_dark", like="paint_red", a="#3A3C3C", b="#2B2D2D", wear=0.5, rough=0.6)
style("tt_seat", like="leather_black", a="#5A3B28", b="#45301F", under="#A07850", wear=0.6, rough=0.6, bump=0.3)
style("tt_chrome", like="steel", a="#B4B7B6", b="#95999A", under="#D2D5D5", rough=0.28, rust=0.22)
style("tt_lamp", kind="plain", a="#F1E6BE", b="#E4D6A4", under="#F6EFD4", wear=0.1, rough=0.12, bump=0.02, grime=0.1)
style("tt_amber", kind="plain", a="#D9791E", b="#C0661A", under="#E8A55A", wear=0.15, rough=0.2, bump=0.03, grime=0.15)
style("tt_ruby", kind="plain", a="#A81F1A", b="#8A1713", under="#C9544E", wear=0.15, rough=0.2, bump=0.03, grime=0.15)
style("tt_dial", kind="plain", a="#E6E0CC", b="#D5CDB4", under="#E6E0CC", wear=0.1, rough=0.4, bump=0.02)


class Light(Asset):
    """The same shapes with fewer segments: what the game gets"""
    lean = 0.66

    def tube(self, pts, r, mat, segs=10, closed=False, smooth_path=0):
        pts = list(pts)
        if not smooth_path and len(pts) >= 22:
            pts = pts[::2] if closed else pts[:-1:2] + [pts[-1]]
        super().tube(pts, r, mat, max(4 if r < 0.0065 else 6, round(segs * (0.5 if r < 0.0065 else 0.62))), closed, (max(2, round(smooth_path * 0.6)) if smooth_path else 0))

    def lathe(self, profile, loc, mat, rot=(0, 0, 0), segs=24):
        super().lathe(profile, loc, mat, rot, max(8, round(segs * self.lean)))

    def cyl(self, r, h, loc, mat, rot=(0, 0, 0), segs=20, r2=None, bevel=0.0, cap=True):
        super().cyl(r, h, loc, mat, rot, 5 if r < 0.0088 and segs == 6 else max(6, round(segs * 0.7)), r2, bevel if r > 0.03 else 0.0, cap)

    def sphere(self, r, loc, mat, scale=(1, 1, 1), rot=(0, 0, 0), u=20, v=12):
        super().sphere(r, loc, mat, scale, rot, max(8, round(u * 0.6)), max(5, round(v * 0.6)))

    def box(self, size, loc, mat, rot=(0, 0, 0), bevel=0.004, segs=1, warp=0.0, cuts=0):
        super().box(size, loc, mat, rot, bevel if min(size) >= 0.012 and max(size) > 0.05 else 0.0, 1, warp, min(cuts, 3))


def shell(a, fn, nu, nv, mat):
    k = 0.70 if isinstance(a, Light) else 1.0
    gym.shell(a, fn, max(4, round(nu * k)), max(5, round(nv * k)), mat)


def bar(a, pts, r, mat, segs=10, smooth=0):
    a.tube(pts, r, mat, segs=segs, smooth_path=smooth)


def rivets(a, pts, nrm, r=0.006, mat="steel"):
    for p in pts:
        a.bolt(p, mat, nrm, r)


def line(p, q, n):
    p, q = Vector(p), Vector(q)
    return [p.lerp(q, i / (n - 1)) for i in range(n)]


# -- wheel -----------------------------------------------------------------------------------------------------------
def wheel(a, out=1):
    """Round Y, its valve and nuts on the side out"""
    lay = around((0, out, 0))
    with at(a, lay):
        w = 0.062
        turn(a, [(0.150, -w * 0.72), (0.168, -w), (0.215, -w * 1.06), (0.243, -w * 0.82), (R - 0.006, -w * 0.45), (R - 0.004, 0), (R - 0.006, w * 0.45),
                 (0.243, w * 0.82), (0.215, w * 1.06), (0.168, w), (0.150, w * 0.72)], (0, 0, 0), "rubber", segs=40)
        for i in range(30):                                                                        # tread blocks, left and right in turn
            g = 2 * PI * i / 30
            for s in (-1, 1):
                h = g + (PI / 30 if s > 0 else 0)
                with at(a, Matrix.Rotation(h, 4, "Z")):
                    a.box((0.012, 0.030, 0.040), (R - 0.004, 0, s * 0.027), "rubber", rot=(s * 0.35, 0, 0), bevel=0.003)
                    a.box((0.020, 0.026, 0.018), (0.243, 0, s * 0.054), "rubber", rot=(0, -s * 0.8, 0), bevel=0.003)
        for r0 in (0.180, 0.196):                                                                  # ribs of the tyre wall
            for s in (-1, 1):
                a.tube([(r0 * math.cos(2 * PI * k / 36), r0 * math.sin(2 * PI * k / 36), s * w * 1.04) for k in range(36)], 0.0028, "rubber", segs=5, closed=True)
        turn(a, [(0.156, -w * 0.86), (0.160, -w * 0.80), (0.146, -w * 0.62), (0.128, -w * 0.5), (0.128, w * 0.35), (0.146, w * 0.62), (0.160, w * 0.80), (0.156, w * 0.86),
                 (0.150, w * 0.80), (0.138, w * 0.55), (0.120, w * 0.30), (0.100, w * 0.10), (0.072, w * 0.42), (0.030, w * 0.42), (0.0, w * 0.42)], (0, 0, 0), "tt_cream", segs=36)
        turn(a, [(0.120, -w * 0.3), (0.060, -w * 0.2), (0.0, -w * 0.2)], (0, 0, 0), "tt_dark", segs=24)
        for i in range(8):                                                                         # holes of the rim, seen as dark ovals with a pressed edge
            with at(a, Matrix.Rotation(2 * PI * (i + 0.5) / 8, 4, "Z")):
                a.sphere(0.016, (0.108, 0, w * 0.20), "tt_dark", scale=(0.9, 1.25, 0.25), rot=(0, 0.42, 0), u=12, v=8)
        for i in range(5):
            g = 2 * PI * i / 5
            a.cyl(0.0095, 0.016, (0.050 * math.cos(g), 0.050 * math.sin(g), w * 0.42 + 0.007), "steel_rusty", segs=6, bevel=0.0015)
        turn(a, [(0.030, w * 0.40), (0.030, w * 0.72), (0.024, w * 0.92), (0.0, w * 0.98)], (0, 0, 0), "tt_chrome", segs=20)
        bar(a, [(0.128, 0, w * 0.55), (0.122, 0, w * 0.95)], 0.004, "rubber", 6)


# -- steering --------------------------------------------------------------------------------------------------------
def steer(a):
    """In the place it has on the tuktuk; the game turns it round HEAD"""
    p, d = HEAD
    top = p + d * 0.50
    bar(a, [p - d * 0.10, top], 0.024, "steel_dark", 14)
    ax = Vector((FRONT, 0, R))
    crown = p - d * 0.10
    a.box((0.10, 0.23, 0.035), crown, "tt_dark", rot=(0, -0.33, 0), bevel=0.008)
    for s in (1, -1):                                                                              # leading link fork with a spring on each side
        hip = crown + Vector((0, s * 0.098, 0))
        knee = Vector((FRONT - 0.13, s * 0.098, R + 0.03))
        bar(a, [hip, hip.lerp(knee, 0.5) + Vector((-0.012, 0, 0)), knee], 0.018, "tt_dark", 12, 5)
        beam(a, knee, ax + Vector((0.03, s * 0.098, 0)), 0.018, 0.042, "tt_dark", bevel=0.005)
        lo, hi = ax + Vector((-0.02, s * 0.118, 0.03)), crown + Vector((0.045, s * 0.118, -0.01))
        bar(a, [lo, hi], 0.009, "tt_chrome", 8)
        ln, M = (hi - lo).length, around(hi - lo, lo)
        n = 8 * 9
        a.tube([M @ Vector((0.021 * math.cos(2 * PI * k / 9), 0.021 * math.sin(2 * PI * k / 9), ln * (0.16 + 0.68 * k / n))) for k in range(n + 1)], 0.0042, "steel_rusty", segs=6)
        for f in (0.13, 0.87):
            with at(a, M):
                a.cyl(0.026, 0.008, (0, 0, ln * f), "tt_dark", segs=14, bevel=0.002)
        a.bolt(knee + Vector((0, s * 0.010, 0)), "steel_rusty", (0, s, 0), 0.013)
        a.bolt(ax + Vector((0, s * 0.112, 0)), "steel_rusty", (0, s, 0), 0.016)
    a.cyl(0.010, 0.25, ax, "steel_dark", rot=(PI / 2, 0, 0), segs=12)

    def guard(u, v, w):                                                                            # mudguard close to the wheel
        g = math.radians(-12 + 150 * u)
        y = (v - 0.5) * 2
        r = R + 0.040 + 0.012 * (1 - y * y) + 0.003 * w - 0.030 * abs(y) ** 5
        return Vector((FRONT + r * math.cos(g), y * 0.082, R + r * math.sin(g)))
    shell(a, guard, 22, 8, "tt_body")
    for s in (1, -1):
        a.tube([guard(i / 22, 0.5 + 0.5 * s, 1) for i in range(23)], 0.0045, "tt_body", segs=6)
    # head with dial, bar, grips, levers, horn
    with at(a, around(d, top)):
        turn(a, [(0.0, -0.05), (0.034, -0.05), (0.040, -0.02), (0.075, 0.012), (0.078, 0.040), (0.070, 0.048), (0.066, 0.040), (0.0, 0.040)], (0, 0, 0), "tt_body", segs=28)
        turn(a, [(0.0, 0.0405), (0.060, 0.0405)], (0, 0, 0), "tt_dial", segs=28)
        turn(a, [(0.060, 0.040), (0.066, 0.052), (0.072, 0.049)], (0, 0, 0), "tt_chrome", segs=28)
        for i in range(9):
            with at(a, Matrix.Rotation(math.radians(-120 + 30 * i), 4, "Z")):
                a.box((0.010 if i % 2 else 0.015, 0.0025, 0.001), (0.048, 0, 0.0415), "tt_dark", bevel=0)
        with at(a, Matrix.Rotation(math.radians(-95), 4, "Z")):
            a.box((0.045, 0.003, 0.0015), (0.018, 0, 0.043), "tt_ruby", bevel=0)
        a.cyl(0.006, 0.005, (0, 0, 0.043), "tt_dark", segs=10)
    c = top + Vector((-0.02, 0, -0.005))
    ends = []
    for s in (1, -1):
        e = [c, c + Vector((0.0, s * 0.10, 0.012)), c + Vector((-0.02, s * 0.20, 0.05)), c + Vector((-0.07, s * 0.29, 0.055)), c + Vector((-0.12, s * 0.40, 0.045))]
        bar(a, e, 0.0125, "tt_chrome", 10, 5)
        g0, g1 = e[3].lerp(e[4], 0.12), e[4]
        bar(a, [g0, g1], 0.0185, "rubber", 14)
        for k in range(7):
            with at(a, around(g1 - g0, g0.lerp(g1, 0.08 + 0.14 * k))):
                a.cyl(0.0205, 0.005, (0, 0, 0), "rubber", segs=14, bevel=0.001)
        with at(a, around(g1 - g0, g1)):
            a.cyl(0.0225, 0.008, (0, 0, 0.002), "rubber", segs=14, bevel=0.002)
        q = e[3] + Vector((0.018, 0, -0.004))
        a.box((0.035, 0.030, 0.026), e[3] + Vector((0.008, 0, 0)), "tt_dark", rot=(0, 0, s * -0.45), bevel=0.005)
        bar(a, [q, q + Vector((0.035, s * 0.03, -0.004)), q + Vector((0.012, s * 0.10, -0.008)), q + Vector((-0.012, s * 0.15, -0.004))], 0.0055, "tt_chrome", 7, 4)
        bar(a, [q, q + Vector((0.06, -s * 0.03, -0.03)), c + Vector((0.075, s * 0.07, -0.10)), p + d * 0.20 + Vector((0.03, s * 0.03, 0))], 0.0045, "rubber", 6, 5)   # cables
        ends.append(e)
    h = ends[0][2] + Vector((0.03, 0.02, 0.03))                                                    # bulb horn on the left
    with at(a, around((1, 0.12, 0.10), h)):
        turn(a, [(0.006, -0.03), (0.008, 0.02), (0.012, 0.06), (0.024, 0.10), (0.046, 0.125), (0.050, 0.125), (0.026, 0.096), (0.010, 0.05), (0.0, 0.02)], (0, 0, 0), "brass", segs=24)
        turn(a, [(0.0, -0.115), (0.022, -0.108), (0.032, -0.082), (0.026, -0.052), (0.010, -0.036), (0.008, -0.026)], (0, 0, 0), "rubber", segs=18)
    a.box((0.022, 0.018, 0.05), h + Vector((-0.012, -0.006, -0.02)), "tt_dark", bevel=0.004)


# -- cab ------------------------------------------------------------------------------------------------------------
def nose(u, v, w=1):
    """Skin of the front: u -1..1 across, v 0..1 upwards"""
    arch = 0.20 * math.exp(-(u / 0.24) ** 4)
    z0, z1 = FLOOR - 0.04 + arch, 1.04 + 0.035 * (1 - u * u) - 0.17 * max(0.0, (abs(u) - 0.74) / 0.26) ** 1.8
    z = z0 + (z1 - z0) * v
    t = (z - 0.38) / 0.70
    front = 1.36 + 0.075 * math.sin(PI * min(1, max(0, t * 0.85 + 0.12))) - 0.26 * max(0, t) ** 2.2
    half = 0.63 - 0.05 * max(0, t) ** 2
    x = front - 0.46 * abs(u) ** 2.9 - (1 - w) * 0.012
    return Vector((x, u * (half - (1 - w) * 0.010), z))


def nose_at(u, z):
    """v of the height z"""
    z0, z1 = nose(u, 0).z, nose(u, 1).z
    return (z - z0) / (z1 - z0)


def nose_nrm(u, v):
    e = 0.01
    return ((nose(u + e, v) - nose(u - e, v)).cross(nose(u, v + e) - nose(u, v - e))).normalized()


def lamp(a, u, v, r, deep, glass, guard=False):
    n = nose_nrm(u, v)
    n = Vector((n.x, n.y * 0.55, n.z * 0.4)).normalized()
    with at(a, around(n, nose(u, v))):
        turn(a, [(0.0, -0.09), (r * 0.7, -0.08), (r * 1.02, -0.02), (r * 1.06, deep * 0.7)], (0, 0, 0), "tt_body", segs=32)
        turn(a, [(r * 1.04, deep * 0.55), (r * 1.13, deep * 0.62), (r * 1.13, deep * 0.90), (r * 1.02, deep * 1.05), (r * 0.94, deep * 0.98), (r * 0.94, deep * 0.7)], (0, 0, 0), "tt_chrome", segs=32)
        turn(a, [(r * 0.95, deep * 0.86), (r * 0.75, deep * 1.05), (r * 0.4, deep * 1.17), (0.0, deep * 1.2)], (0, 0, 0), glass, segs=28)
        if guard:
            for i in range(-2, 3):
                x = i * r * 0.36
                q = math.sqrt(max(0.0, r * r - x * x))
                a.tube([(x, -q, deep * 0.95), (x, -q * 0.6, deep * 1.42), (x, 0, deep * 1.55), (x, q * 0.6, deep * 1.42), (x, q, deep * 0.95)], 0.0032, "steel_rusty", segs=6, smooth_path=3)
            a.tube([(-r, 0, deep * 0.95), (-r * 0.6, 0, deep * 1.50), (0, 0, deep * 1.62), (r * 0.6, 0, deep * 1.50), (r, 0, deep * 0.95)], 0.0032, "steel_rusty", segs=6, smooth_path=3)


def cab(a):
    # floor with ribs, sill on both sides
    a.box((1.02, 1.16, 0.022), (0.46, 0, FLOOR), "tt_dark", bevel=0.004)
    for i in range(9):
        a.box((0.50, 0.018, 0.007), (0.68, -0.44 + 0.11 * i, FLOOR + 0.014), "rubber", bevel=0.002)
    for s in (1, -1):
        a.box((1.06, 0.050, 0.085), (0.43, s * 0.585, FLOOR - 0.022), "tt_body", bevel=0.014, segs=3)
        a.box((0.46, 0.115, 0.016), (0.60, s * 0.650, FLOOR - 0.055), "steel_rusty", bevel=0.004)          # step
        for i in range(7):
            a.box((0.012, 0.10, 0.008), (0.41 + 0.063 * i, s * 0.650, FLOOR - 0.045), "steel", bevel=0.002)
        for x in (0.43, 0.77):
            beam(a, (x, s * 0.56, FLOOR - 0.075), (x, s * 0.69, FLOOR - 0.066), 0.024, 0.012, "tt_dark")
    # the nose, skin with rolled edges
    shell(a, lambda u, v, w: nose(u * 2 - 1, v, w), 40, 16, "tt_body")
    for v, r in ((0.0, 0.010), (1.0, 0.013)):
        a.tube([nose(-1 + i / 20, v) for i in range(41)], r, "tt_body", segs=8)
    for s in (1, -1):
        a.tube([nose(s, i / 12) for i in range(13)], 0.012, "tt_body", segs=8)
        a.tube([nose(u, nose_at(u, 0.505)) + nose_nrm(u, nose_at(u, 0.505)) * 0.004 for u in [s * (0.42 + 0.50 * i / 16) for i in range(17)]], 0.006, "tt_chrome", segs=6)
    for k in range(-3, 4):                                                                         # cooling slots under the lamp
        for z in (0.655, 0.680, 0.705) if abs(k) < 3 else (0.680,):
            u = k * 0.052
            v = nose_at(u, z)
            a.box((0.014, 0.045, 0.010), nose(u, v) + nose_nrm(u, v) * 0.001, "tt_dark", rot=(0, 0, math.atan2(nose_nrm(u, v).y, nose_nrm(u, v).x)), bevel=0.003)
    lamp(a, 0.0, 0.74, 0.085, 0.045, "tt_lamp", True)
    for s in (1, -1):
        lamp(a, s * 0.70, 0.60, 0.036, 0.030, "tt_amber")
    # cream band round the nose, a bumper bar in front
    for s in (1, -1):
        rows = []
        for i in range(19):
            u = s * (0.24 + 0.755 * i / 18)
            rows.append([nose(u, nose_at(u, z)) + nose_nrm(max(-0.97, min(0.97, u)), nose_at(u, z)) * h for z, h in ((0.660, 0.001), (0.663, 0.0045), (0.697, 0.0045), (0.700, 0.001))])
        with hard(a, 0.5):
            loft(a, rows, "tt_cream")
    b = [(1.12, 0.58, 0.44), (1.40, 0.40, 0.44), (1.475, 0.16, 0.45), (1.475, -0.16, 0.45), (1.40, -0.40, 0.44), (1.12, -0.58, 0.44)]
    bar(a, b, 0.019, "tt_chrome", 12, 6)
    for s in (1, -1):
        bar(a, [(1.44, s * 0.27, 0.45), (1.43, s * 0.27, 0.60), (1.35, s * 0.27, 0.66)], 0.013, "tt_chrome", 10, 4)
    # dash board inside, tray, key
    with hard(a, 0.5):
        rows = []
        for i in range(17):                                                                        # follows the inside of the nose
            u = -0.76 + 1.52 * i / 16
            k = 1 - 0.55 * abs(u / 0.76) ** 3
            f, low = nose(u, nose_at(u, 0.985), 0), nose(u, nose_at(u, 0.86), 0)
            rows.append([(f.x - 0.004, f.y, 0.985), (f.x - 0.15 * k, f.y * 0.97, 0.990), (f.x - 0.19 * k, f.y * 0.96, 0.965), (f.x - 0.17 * k, f.y * 0.96, 0.87), (low.x - 0.004, low.y, 0.86)])
        loft(a, rows, "tt_dark")
    a.cyl(0.013, 0.02, (nose(-0.40, 0.92).x - 0.186, -0.24, 0.925), "tt_chrome", rot=(0, PI / 2, 0), segs=14, bevel=0.002)
    a.box((0.03, 0.004, 0.014), (nose(-0.40, 0.92).x - 0.205, -0.24, 0.925), "brass", bevel=0.001)
    for y in (0.20, 0.27):
        a.cyl(0.010, 0.02, (nose(0.40, 0.92).x - 0.186, y, 0.925), "tt_ruby" if y > 0.25 else "tt_amber", rot=(0, PI / 2, 0), segs=12, bevel=0.002)
    # open windscreen: a frame with rubber where the glass used to be
    lo, hi = [nose(s * 0.80, 1) for s in (1, -1)], [Vector((0.760, s * 0.520, ROOF - 0.05)) for s in (1, -1)]
    top = Vector((0.835, 0, ROOF - 0.015))
    for s in (0, 1):
        bar(a, [lo[s], hi[s]], 0.020, "tt_body", 12)
    sill = [nose(0.80 - 0.4 * i, 1) + Vector((0, 0, 0.022)) for i in range(5)]
    head = [hi[0], hi[0].lerp(top, 0.55) + Vector((0.02, 0, 0.008)), top, hi[1].lerp(top, 0.55) + Vector((0.02, 0, 0.008)), hi[1]]
    bar(a, sill, 0.016, "tt_body", 10, 6)
    bar(a, head, 0.016, "tt_body", 10, 6)
    for k, r, m in ((0.045, 0.007, "rubber"), (0.955, 0.007, "rubber")):
        bar(a, [s.lerp(h, k) for s, h in zip(sill, head)], r, m, 7, 6)
    # posts behind the driver, wall with a barred window
    for s in (1, -1):
        bar(a, [(-0.060, s * 0.575, FLOOR), (-0.060, s * 0.575, 1.30), (-0.050, s * 0.555, ROOF - 0.045)], 0.020, "tt_body", 12, 5)
        bar(a, [hi[0 if s > 0 else 1], (0.35, s * 0.565, ROOF - 0.038), (-0.050, s * 0.555, ROOF - 0.045)], 0.016, "tt_body", 10, 6)
        bar(a, [(-0.06, s * 0.590, 1.26), (0.02, s * 0.615, 1.25), (0.045, s * 0.620, 1.17), (0.020, s * 0.615, 0.98), (-0.06, s * 0.590, 0.96)], 0.010, "tt_chrome", 8, 5)   # hand rail
    a.box((0.020, 1.12, 0.62), (-0.065, 0, 0.87), "tt_body", bevel=0.005)
    for z in (0.66, 0.92, 1.10):                                                                   # pressed ribs
        a.box((0.014, 0.98, 0.030), (-0.078, 0, z), "tt_body", bevel=0.007, segs=2)
    bar(a, [(-0.063, -0.56, 1.185), (-0.063, 0.56, 1.185)], 0.014, "tt_body", 10)
    bar(a, [(-0.058, -0.55, 1.62), (-0.058, 0.55, 1.62)], 0.012, "tt_body", 10)
    for i in range(9):
        y = -0.44 + 0.11 * i
        bar(a, [(-0.062, y, 1.18), (-0.058, y, 1.62)], 0.006, "steel_rusty", 7)
    # roof: pressed ribs, rolled edge, a peak in front

    def roof(u, v, w):
        x = -0.18 + 1.19 * u
        y = (v - 0.5) * 2
        z = ROOF + 0.062 * (1 - y * y) - 0.055 * max(0, (u - 0.78) / 0.22) ** 2 - 0.020 * max(0, (0.10 - u) / 0.10) ** 2 - 0.030 * abs(y) ** 8
        z += 0.006 * max(0, math.cos(y * PI * 6)) ** 4 * (1 - abs(y) ** 6) * min(1, u * 8) * min(1, max(0, (0.80 - u) * 8))
        half = 0.635 - 0.045 * max(0, (u - 0.80) / 0.20) ** 2
        return Vector((x + 0.03 * (1 - y * y) * u, y * half, z + (w - 1) * 0.010))
    shell(a, roof, 26, 48, "tt_cream")
    rim = [roof(i / 20, 0, 1) for i in range(21)] + [roof(1, i / 20, 1) for i in range(1, 21)] + [roof(1 - i / 20, 1, 1) for i in range(1, 21)] + [roof(0, 1 - i / 20, 1) for i in range(1, 20)]
    a.tube([p + Vector((0, 0, -0.006)) for p in rim], 0.010, "tt_cream", segs=8, closed=True)
    for x in (0.12, 0.42, 0.66):                                                                   # bows below the roof
        bar(a, [(x, -0.555, ROOF - 0.036), (x, -0.30, ROOF + 0.020), (x, 0, ROOF + 0.036), (x, 0.30, ROOF + 0.020), (x, 0.555, ROOF - 0.036)], 0.009, "tt_dark", 8, 4)
    # bench: box with a lid, two cushions with piping
    a.box((0.40, 1.02, 0.25), (0.165, 0, FLOOR + 0.135), "tt_body", bevel=0.012, segs=2)
    for s in (1, -1):
        for k in range(4):
            a.box((0.008, 0.17, 0.012), (0.367, s * 0.29, FLOOR + 0.09 + 0.033 * k), "tt_dark", bevel=0.003)
    a.box((0.012, 0.09, 0.022), (0.370, 0, FLOOR + 0.20), "tt_chrome", bevel=0.004)

    def cushion(c, size, puff, M=Matrix()):
        def skin(u, v, w):
            x, y = (u - 0.5) * 2, (v - 0.5) * 2
            e = (1 - abs(x) ** 7) * (1 - abs(y) ** 12)
            seams = 0.014 * max(0, math.cos(y * PI * 4)) ** 14
            return M @ Vector((c[0] + x * size[0] * (0.5 + 0.0 * w), c[1] + y * size[1] * 0.5, c[2] + (puff * max(0.0, e) ** 0.45 - seams * max(0, e) if w else -0.02)))
        shell(a, skin, 14, 44, "tt_seat")
        rim = [skin(i / 12, 0, 1) for i in range(13)] + [skin(1, i / 24, 1) for i in range(1, 25)] + [skin(1 - i / 12, 1, 1) for i in range(1, 13)] + [skin(0, 1 - i / 24, 1) for i in range(1, 24)]
        a.tube(rim, 0.007, "leather_black", segs=6, closed=True)
    cushion((0.175, 0, FLOOR + 0.285), (0.42, 1.00), 0.075)
    cushion((0, 0, 0), (0.36, 0.96), 0.060, move(-0.030, 0, 0.965) @ rotm("Y", 80))
    # gear stick, hand brake, pedal, fire bottle under the dash
    bar(a, [(0.52, -0.18, FLOOR + 0.02), (0.55, -0.18, FLOOR + 0.20), (0.50, -0.17, FLOOR + 0.32)], 0.008, "tt_chrome", 8, 4)
    a.sphere(0.024, (0.50, -0.17, FLOOR + 0.335), "leather_black", u=16, v=10)
    turn(a, [(0.050, 0.0), (0.046, 0.016), (0.026, 0.040), (0.012, 0.060)], (0.52, -0.18, FLOOR + 0.012), "rubber", segs=18)
    a.box((0.10, 0.065, 0.012), (0.86, -0.16, FLOOR + 0.075), "rubber", rot=(0, -0.75, 0), bevel=0.004)
    bar(a, [(0.90, -0.16, FLOOR + 0.03), (0.86, -0.16, FLOOR + 0.07)], 0.007, "steel_dark", 8)
    # mirrors
    for s in (1, -1):
        p = lo[0 if s > 0 else 1].lerp(hi[0 if s > 0 else 1], 0.14)
        q = p + Vector((0.10, s * 0.13, 0.13))
        bar(a, [p, p + Vector((0.05, s * 0.09, 0.02)), q], 0.006, "tt_chrome", 8, 4)
        with at(a, around((-1, -s * 0.18, 0.0), q + Vector((0, s * 0.01, 0.035)))):
            turn(a, [(0.0, -0.030), (0.040, -0.026), (0.062, -0.008), (0.064, 0.004), (0.058, 0.006), (0.056, 0.001)], (0, 0, 0), "tt_dark", segs=26)
            turn(a, [(0.057, 0.002), (0.0, 0.002)], (0, 0, 0), "bright_cut", segs=26)


# -- frame, engine, axle ----------------------------------------------------------------------------------------------
def under(a):
    for s in (1, -1):
        beam(a, (BED1 + 0.02, s * 0.30, 0.545), (BED0 + 0.06, s * 0.30, 0.565), 0.045, 0.085, "tt_dark", bevel=0.006)
        beam(a, (0.98, s * 0.26, 0.365), (0.02, s * 0.30, 0.365), 0.045, 0.070, "tt_dark", bevel=0.006)
        beam(a, (0.05, s * 0.30, 0.350), (BED1 - 0.02, s * 0.30, 0.560), 0.045, 0.075, "tt_dark", bevel=0.006)
        # leaf springs with shackles, buckle over the axle
        y = s * 0.37
        for k, l in enumerate((0.36, 0.28, 0.20, 0.12)):
            z = R + 0.075 - 0.010 * k
            strap(a, [(REAR + l * t, y, z + 0.085 * (l / 0.36 * t) ** 2) for t in [-1 + 0.2 * i for i in range(11)]], (0, 1, 0), 0.050, 0.008, "steel_rusty" if k % 2 else "steel_dark")
        for x in (-0.36, 0.36):
            beam(a, (REAR + x, y, R + 0.155), (REAR + x * 1.02, y, 0.53), 0.060, 0.014, "tt_dark", up=(1, 0, 0))
            a.cyl(0.010, 0.085, (REAR + x, y, R + 0.160), "steel_rusty", rot=(PI / 2, 0, 0), segs=10)
        for x in (-0.032, 0.032):
            a.tube([(REAR + x, y - 0.032, R + 0.098), (REAR + x, y - 0.032, R - 0.028), (REAR + x, y, R - 0.044), (REAR + x, y + 0.032, R - 0.028), (REAR + x, y + 0.032, R + 0.098)], 0.0055, "steel", segs=7, smooth_path=3)
        a.box((0.10, 0.085, 0.012), (REAR, y, R + 0.088), "tt_dark", bevel=0.003)
        # mudguard over the wheel

        def guard(u, v, w):
            g = math.radians(2 + 176 * u)
            q = (v - 0.5) * 2
            r = R + 0.055 + 0.004 * w - 0.022 * abs(q) ** 6
            return Vector((REAR + r * math.cos(g), s * TRACK + q * 0.088, R + r * math.sin(g) * 0.985))
        shell(a, guard, 24, 8, "tt_body")
        a.tube([guard(i / 24, 0.5 + s * 0.5, 1) for i in range(25)], 0.0055, "tt_body", segs=6)
        a.box((0.008, 0.17, 0.20), (REAR - R - 0.060, s * TRACK, R - 0.065), "rubber", rot=(0, 0.06, 0), bevel=0.003)                     # flap
        a.box((0.012, 0.17, 0.020), (REAR - R - 0.062, s * TRACK, R + 0.030), "steel_rusty", bevel=0.003)
    for x in (-0.30, -0.72, -1.22, BED0 + 0.08):
        beam(a, (x, -0.62, 0.592), (x, 0.62, 0.592), 0.045, 0.050, "tt_dark", bevel=0.005)
    # axle tube, differential, shaft
    pipe(a, (REAR, -TRACK + 0.06, R), (REAR, TRACK - 0.06, R), 0.026, "iron_cast", 14)
    a.sphere(0.098, (REAR, 0, R), "iron_cast", scale=(1.0, 0.78, 1.0), u=22, v=14)
    with at(a, around((-1, 0, 0), (REAR - 0.052, 0, R))):
        turn(a, [(0.086, 0.0), (0.086, 0.014), (0.070, 0.034), (0.030, 0.046), (0.0, 0.048)], (0, 0, 0), "iron_cast", segs=22)
        rivets(a, [(0.079 * math.cos(2 * PI * i / 10), 0.079 * math.sin(2 * PI * i / 10), 0.014) for i in range(10)], (0, 0, 1), 0.007, "steel_rusty")
    pipe(a, (REAR + 0.08, 0, R + 0.01), (-0.36, 0, 0.36), 0.018, "steel_dark", 12)
    # the engine hangs in front of the bed, below the bench; cooling fins and a pull starter to the right
    a.box((0.30, 0.30, 0.20), (-0.22, 0, 0.36), "iron_cast", bevel=0.020, segs=3)
    for k in range(9):
        a.box((0.20, 0.205, 0.006), (-0.22, -0.02, 0.465 + 0.013 * k), "tin", bevel=0.002)
    a.box((0.13, 0.13, 0.13), (-0.22, -0.02, 0.51), "iron_cast", bevel=0.01)
    with at(a, around((0, -1, 0), (-0.22, -0.150, 0.36))):
        turn(a, [(0.100, 0.0), (0.100, 0.020), (0.086, 0.040), (0.040, 0.046), (0.036, 0.058), (0.0, 0.060)], (0, 0, 0), "tt_dark", segs=28)
        for i in range(12):
            with at(a, Matrix.Rotation(2 * PI * i / 12, 4, "Z")):
                a.box((0.030, 0.006, 0.004), (0.064, 0, 0.0435), "steel", bevel=0.001)
    # exhaust along the left side, dented silencer with a heat shield
    bar(a, [(-0.16, 0.10, 0.47), (-0.12, 0.24, 0.45), (-0.20, 0.42, 0.34), (-0.36, 0.46, 0.30)], 0.019, "steel_rusty", 12, 6)
    with at(a, around((-1, 0, 0), (-0.34, 0.46, 0.30))):
        turn(a, [(0.0, 0.0), (0.030, 0.0), (0.054, 0.025), (0.056, 0.07), (0.052, 0.074), (0.056, 0.080), (0.056, 0.20), (0.050, 0.235), (0.020, 0.250), (0.0, 0.250)], (0, 0, 0), "steel_rusty", segs=24)
    bar(a, [(-0.57, 0.46, 0.30), (-0.62, 0.47, 0.29), (-0.64, 0.56, 0.27), (-0.64, 0.66, 0.265)], 0.014, "steel_rusty", 12, 5)
    # tank on the right with its cap, strapped to the frame
    with at(a, around((-1, 0, 0), (-0.28, -0.47, 0.40))):
        turn(a, [(0.0, 0.0), (0.075, 0.0), (0.092, 0.014), (0.094, 0.05), (0.094, 0.29), (0.092, 0.325), (0.075, 0.34), (0.0, 0.34)], (0, 0, 0), "tt_cream", segs=30)
        for z in (0.07, 0.27):
            a.tube([(0.0965 * math.cos(2 * PI * k / 26), 0.0965 * math.sin(2 * PI * k / 26), z) for k in range(26)], 0.006, "tt_dark", segs=6, closed=True)
    for x in (-0.35, -0.55):
        beam(a, (x, -0.47, 0.50), (x, -0.47, 0.59), 0.030, 0.010, "tt_dark", up=(1, 0, 0))
    with at(a, around((0, -0.75, 0.66), (-0.42, -0.535, 0.460))):
        a.cyl(0.026, 0.024, (0, 0, 0.008), "tt_dark", segs=18, bevel=0.004)
        for i in range(8):
            with at(a, Matrix.Rotation(2 * PI * i / 8, 4, "Z")):
                a.box((0.006, 0.008, 0.020), (0.026, 0, 0.008), "tt_dark", bevel=0.002)


# -- bed ------------------------------------------------------------------------------------------------------------
def side_boards(a, x0, x1, y, s):
    """Three planks on iron posts along x; s = which side is outside"""
    for k in range(3):
        a.box((x1 - x0, 0.024, 0.112), ((x0 + x1) / 2, y + a.rng.uniform(-0.002, 0.002), BED + 0.070 + 0.128 * k), "wood_weathered", rot=(a.rng.uniform(-0.02, 0.02), a.rng.uniform(-0.004, 0.004), 0),
              bevel=0.005, warp=0.004, cuts=6)
    n = 4
    for i in range(n):
        x = x0 + 0.07 + (x1 - x0 - 0.14) * i / (n - 1)
        a.box((0.044, 0.012, SIDE + 0.10), (x, y + s * 0.020, BED + SIDE / 2 - 0.035), "tt_body", bevel=0.003)
        for k in range(3):
            for dz in (-0.028, 0.028):
                a.bolt((x, y + s * 0.026, BED + 0.070 + 0.128 * k + dz), "steel_rusty", (0, s, 0), 0.0075)
    a.box((x1 - x0 + 0.03, 0.040, 0.014), ((x0 + x1) / 2, y + s * 0.004, BED + SIDE + 0.004), "tt_body", bevel=0.004)      # iron on the top edge


def bed(a):
    w = (2 * BEDW - 0.03) / 8
    for i in range(8):                                                                             # floor boards with gaps
        a.box((BED1 - BED0 - 0.02, w - 0.007, 0.030), ((BED0 + BED1) / 2, -BEDW + 0.015 + w * (i + 0.5), BED - 0.018), "wood_weathered" if i % 3 else "wood_pale", bevel=0.004, warp=0.003, cuts=5)
        for x in (-0.30, -0.72, -1.22, BED0 + 0.08):
            a.bolt((x, -BEDW + 0.015 + w * (i + 0.5) + a.rng.uniform(-0.02, 0.02), BED - 0.004), "steel_rusty", (0, 0, 1), 0.006)
    for s in (1, -1):
        beam(a, (BED1 + 0.012, s * (BEDW - 0.002), BED - 0.035), (BED0 - 0.010, s * (BEDW - 0.002), BED - 0.035), 0.036, 0.075, "tt_body", bevel=0.005)
        side_boards(a, BED0 + 0.01, BED1 - 0.005, s * (BEDW - 0.022), s)
        for i in range(4):                                                                         # hooks for the rope
            x = BED0 + 0.22 + 0.36 * i
            bar(a, [(x - 0.022, s * (BEDW + 0.018), BED - 0.030), (x - 0.022, s * (BEDW + 0.045), BED - 0.045), (x, s * (BEDW + 0.052), BED - 0.050), (x + 0.022, s * (BEDW + 0.045), BED - 0.045),
                    (x + 0.022, s * (BEDW + 0.018), BED - 0.030)], 0.0055, "steel", 7, 3)
        a.box((0.05, 0.05, SIDE + 0.10), (BED0 + 0.012, s * (BEDW - 0.012), BED + SIDE / 2 - 0.030), "tt_body", bevel=0.005)
        # lamps behind, reflector on the side
        x, z = BED0 - 0.016, BED - 0.13
        a.box((0.022, 0.20, 0.090), (x + 0.004, s * 0.56, z), "tt_dark", bevel=0.006)
        for y, m in ((0.61, "tt_ruby"), (0.52, "tt_amber")):
            with at(a, around((-1, 0, 0), (x - 0.006, s * y, z))):
                turn(a, [(0.034, 0.0), (0.036, 0.010), (0.031, 0.013)], (0, 0, 0), "tt_chrome", segs=20)
                turn(a, [(0.031, 0.010), (0.022, 0.019), (0.0, 0.023)], (0, 0, 0), m, segs=20)
        beam(a, (BED0 + 0.02, s * 0.56, BED - 0.10), (BED0 + 0.02, s * 0.56, BED - 0.05), 0.03, 0.010, "tt_dark", up=(1, 0, 0))
        with at(a, around((0, s, 0), (-0.42, s * (BEDW + 0.018), BED - 0.036))):
            a.cyl(0.024, 0.008, (0, 0, 0.002), "tt_amber", segs=18, bevel=0.002)
    # front wall of the bed, a little higher, with a rack that keeps logs away from the cab
    for k in range(4):
        a.box((0.024, 2 * BEDW - 0.05, 0.112), (BED1 - 0.018, 0, BED + 0.070 + 0.128 * k), "wood_weathered", bevel=0.005, warp=0.004, cuts=6)
    for y in (-0.56, -0.19, 0.19, 0.56):
        a.box((0.012, 0.044, 0.60), (BED1 + 0.000, y, BED + 0.23), "tt_body", bevel=0.003)
        for k in range(4):
            a.bolt((BED1 - 0.030, y, BED + 0.070 + 0.128 * k), "steel_rusty", (-1, 0, 0), 0.0075)
    pts = [(BED1 - 0.012, -0.62, BED + 0.50), (BED1 - 0.012, -0.62, BED + 0.70), (BED1 - 0.012, -0.55, BED + 0.76), (BED1 - 0.012, 0.55, BED + 0.76), (BED1 - 0.012, 0.62, BED + 0.70), (BED1 - 0.012, 0.62, BED + 0.50)]
    bar(a, pts, 0.017, "tt_body", 12, 4)
    for y in (-0.31, 0.0, 0.31):
        bar(a, [(BED1 - 0.012, y, BED + 0.52), (BED1 - 0.012, y, BED + 0.755)], 0.009, "tt_body", 8)
    # bumper with a step behind, tow hook
    bar(a, [(BED0 + 0.10, 0.44, 0.47), (BED0 - 0.045, 0.44, 0.40), (BED0 - 0.045, -0.44, 0.40), (BED0 + 0.10, -0.44, 0.47)], 0.020, "tt_chrome", 12, 0)
    for s in (1, -1):
        beam(a, (BED0 + 0.08, s * 0.30, 0.54), (BED0 - 0.03, s * 0.30, 0.41), 0.030, 0.014, "tt_dark")
    bar(a, [(BED0 + 0.02, 0, 0.53), (BED0 - 0.045, 0, 0.525), (BED0 - 0.075, 0, 0.505), (BED0 - 0.070, 0, 0.475), (BED0 - 0.040, 0, 0.470)], 0.010, "steel_rusty", 10, 4)
    # a rope hung over the front rack
    for k in range(5):
        r, y = 0.105 + 0.006 * k, -0.40 + 0.011 * k
        a.tube([(BED1 - 0.012 - 0.030 * math.cos(2 * PI * i / 22) * (1 if k % 2 else 0.8) - 0.018, y + 0.62 * r * math.sin(2 * PI * i / 22), BED + 0.665 + r * math.cos(2 * PI * i / 22)) for i in range(22)], 0.0085, "rope", segs=7, closed=True)


def gate(a):
    """Tailgate, standing up; the hinge is at x BED0, z BED"""
    x = BED0 - 0.006
    for k in range(3):
        a.box((0.024, 2 * BEDW - 0.10, 0.112), (x, 0, BED + 0.070 + 0.128 * k), "wood_weathered" if k != 1 else "wood_pale", bevel=0.005, warp=0.004, cuts=6)
    for y in (-0.50, 0.0, 0.50):
        a.box((0.012, 0.050, SIDE + 0.02), (x - 0.018, y, BED + SIDE / 2), "tt_body", bevel=0.003)
        for k in range(3):
            a.bolt((x - 0.024, y, BED + 0.070 + 0.128 * k), "steel_rusty", (-1, 0, 0), 0.0085)
        a.cyl(0.013, 0.080, (x - 0.018, y, BED - 0.006), "steel_dark", rot=(PI / 2, 0, 0), segs=12, bevel=0.002)
    a.box((0.040, 2 * BEDW - 0.09, 0.014), (x - 0.004, 0, BED + SIDE + 0.004), "tt_body", bevel=0.004)
    for s in (1, -1):                                                                              # latches and chains
        a.box((0.020, 0.12, 0.026), (x - 0.022, s * 0.625, BED + 0.33), "steel", bevel=0.004)
        bar(a, [(x - 0.030, s * 0.59, BED + 0.33), (x - 0.052, s * 0.575, BED + 0.315), (x - 0.050, s * 0.560, BED + 0.265)], 0.007, "tt_chrome", 8, 4)
        gym.chain(a, [Vector((x - 0.020, s * 0.60, BED + 0.29)), Vector((x - 0.055, s * 0.625, BED + 0.20)), Vector((x - 0.052, s * 0.650, BED + 0.16)), Vector((x - 0.030, s * 0.690, BED + 0.30))], "steel_rusty")


# -- load, only for the pictures ----------------------------------------------------------------------------------------
def load(a):
    rng = a.rng
    for i, (y, z, r) in enumerate(((-0.50, 0.095, 0.092), (-0.31, 0.092, 0.090), (-0.12, 0.096, 0.093), (-0.41, 0.250, 0.088), (-0.21, 0.252, 0.090), (-0.31, 0.405, 0.086))):
        n, L = 16, 1.36 + 0.10 * rng.random()
        seed = rng.uniform(0, 50)
        rings = []
        for k in range(9):
            t = k / 8
            rings.append([Vector((-0.96 - L / 2 + L * t, y + r * (1 + 0.05 * math.sin(3 * g + seed) + 0.03 * math.sin(7 * g + 9 * t + seed)) * math.cos(g), BED + z + r * (1 + 0.05 * math.sin(3 * g + seed)) * math.sin(g)))
                          for g in [2 * PI * j / n for j in range(n)]])
        with hard(a, 0.8):
            loft(a, rings, "wood_dark")
        for e in (0, 8):
            c = sum(rings[e], Vector()) / n
            s = -1 if e == 0 else 1
            with at(a, around((s, 0, 0), c)):
                turn(a, [(r * 0.90, 0.001), (r * 0.88, 0.004), (0.0, 0.004)], (0, 0, 0), "wood_pale", segs=16)
    for x in (-0.52, -1.08):                                                                       # two baskets of corn
        c = Vector((x, 0.32, BED))
        turn(a, [(0.0, 0.004), (0.175, 0.004), (0.215, 0.13), (0.245, 0.29), (0.250, 0.30), (0.236, 0.30), (0.205, 0.13), (0.0, 0.05)], c, "rope", segs=28)
        for k in range(6):
            rr = 0.182 + 0.012 * k
            a.tube([c + Vector((rr * math.cos(2 * PI * j / 48), rr * math.sin(2 * PI * j / 48), 0.030 + 0.048 * k + 0.006 * (1 if j % 4 < 2 else -1))) for j in range(48)], 0.011, "rope", segs=6, closed=True)
        for k in range(26):
            g, rr = rng.uniform(0, 2 * PI), 0.19 * math.sqrt(rng.random())
            p = c + Vector((rr * math.cos(g), rr * math.sin(g), 0.33 + 0.07 * (1 - (rr / 0.19) ** 2)))
            M = move(*p) @ Matrix.Rotation(rng.uniform(0, 2 * PI), 4, "Z") @ Matrix.Rotation(PI / 2 + rng.uniform(-0.35, 0.35), 4, "Y")
            with at(a, M):
                turn(a, [(0.0, -0.085), (0.020, -0.078), (0.026, -0.03), (0.024, 0.03), (0.013, 0.080), (0.0, 0.088)], (0, 0, 0), "tt_corn", segs=10)
                turn(a, [(0.0, -0.10), (0.018, -0.095), (0.030, -0.045), (0.029, 0.0), (0.0, 0.0)], (0, 0, 0), "tt_husk", segs=8)


style("tt_corn", kind="plain", a="#E0B238", b="#C8932A", under="#F0D070", wear=0.2, rough=0.6, bump=0.3)
style("tt_husk", kind="plain", a="#8FA04E", b="#6E813A", under="#B9C27E", wear=0.2, rough=0.85, bump=0.2)


def sketch(colour, views):
    style("tt_body", like="paint_red", a=PAINTS[colour][0], b=PAINTS[colour][1], under="#7C776F", wear=0.5, rough=0.42, rust=0.4)
    for group in ({"loaded"} & set(views), set(views) - {"loaded"}):
        if not group:
            continue
        a = Asset("SM_Tuktuk", 79)
        cab(a), under(a), bed(a), gate(a), steer(a)
        for M, out in ((move(FRONT, 0, R), 1), (move(REAR, TRACK, R), 1), (move(REAR, -TRACK, R), -1)):
            with at(a, M):
                wheel(a, out)
        if "loaded" in group:
            load(a)
        me = bpy.data.meshes.new(a.name)
        a.bm.to_mesh(me)
        for m in a.mats:
            me.materials.append(kit._material(m))
        ob = bpy.data.objects.new(a.name, me)
        bpy.context.scene.collection.objects.link(ob)
        lo = [min(v.co[i] for v in me.vertices) for i in range(3)]
        hi = [max(v.co[i] for v in me.vertices) for i in range(3)]
        print("[G79] %s %s: %d tris, %.2f long, %.2f wide, %.2f high" % (colour, sorted(group), sum(len(p.vertices) - 2 for p in me.polygons), hi[0] - lo[0], hi[1] - lo[1], hi[2]))
        box = ((-1.7, -0.7, 0.0), (1.45, 0.7, 1.9))
        cams = {"front": dict(cam=(1.0, 0.95, 0.42)), "rear": dict(cam=(-1.0, -0.85, 0.55)), "side": dict(cam=(0.03, -1.0, 0.10), lens=60),
                "cab": dict(box=((-0.1, -0.6, 0.5), (1.2, 0.6, 1.7)), cam=(-0.25, -1.0, 0.35)), "loaded": dict(cam=(-0.75, 1.0, 0.75))}
        for v in group:
            kw = dict(cams[v])
            kit.shoot("tuktuk_%s_%s" % (colour, v), kw.pop("box", box), size=(1280, 860), **kw)


# -- the game's pieces --------------------------------------------------------------------------------------------------
def fish(a, c, yaw, ln, mat):
    """Lies on its side, head towards -x: back, pale belly, fins, eye, gill"""
    prof = ((0.0, 0.004, 0.005), (0.05, 0.018, 0.013), (0.14, 0.032, 0.021), (0.30, 0.043, 0.026), (0.50, 0.040, 0.025), (0.68, 0.027, 0.018), (0.80, 0.014, 0.011), (0.86, 0.011, 0.008))
    with at(a, move(*c) @ rotm("Z", yaw) @ rotm("X", a.rng.uniform(-10, 10))):
        for m, y0, k in ((mat, 0.0, 1.0), ("tt_belly", -0.0045, 0.955)):
            loft(a, [[Vector(((t - 0.5) * ln, w * k * math.cos(g) + y0, h * (1.0 if m == mat else 1.035) * math.sin(g))) for g in ([2 * PI * j / 10 for j in range(10)] if m == mat else [PI + PI * j / 6 for j in range(7)] + [0.0])] for t, w, h in prof], m)
        fin = lambda pts, m=mat: loft(a, [[Vector((x * ln, y, z)) for z in (-0.0022, 0.0022)] + [Vector((x * ln, y2, 0.0012)), Vector((x * ln, y2, -0.0012))] for x, y, y2 in pts], m, smooth=False)
        fin([(0.34, -0.009, 0.009), (0.42, -0.026, 0.026), (0.51, -0.050, 0.048)])
        fin([(-0.18, 0.036, 0.042), (-0.08, 0.036, 0.062), (0.08, 0.034, 0.052), (0.18, 0.022, 0.030)])
        fin([(0.08, -0.034, -0.030), (0.14, -0.048, -0.024), (0.22, -0.036, -0.014)])
        loft(a, [[Vector(((x) * ln, y, z)) for y, z in ((0.004 + s, 0.026), (-0.012 - s, 0.025), (-0.012 - s, 0.029), (0.004 + s, 0.030))] for x, s in ((-0.24, 0.001), (-0.17, 0.006), (-0.10, 0.012))], mat, smooth=False)
        a.sphere(0.0066, (-0.395 * ln, 0.008, 0.0185), "tt_dial", scale=(1, 1, 0.5), u=14, v=8)
        a.sphere(0.0040, (-0.395 * ln, 0.008, 0.0215), "tt_dark", scale=(1, 1, 0.5), u=14, v=8)
        a.tube([(-0.285 * ln, y, 0.0255 - 11 * (y - 0.002) ** 2) for y in (0.030, 0.016, 0.002, -0.012, -0.026)], 0.0014, "tt_dark", segs=8)


def crate(a, lid=False):
    """0.44 x 0.54, 0.25 high, stands on the origin"""
    x, y, h = 0.44, 0.54, 0.25
    for i in range(4):
        a.box((x / 4 - 0.006, y - 0.03, 0.012), (-x / 2 + x / 4 * (i + 0.5), 0, 0.010), "wood_weathered", bevel=0.002)
    for k in range(2):
        z = 0.068 + 0.116 * k
        for s in (1, -1):
            a.box((x, 0.016, 0.104), (0, s * (y / 2 - 0.008), z), "wood_pale" if (k + s) % 3 else "wood_weathered", rot=(0, a.rng.uniform(-0.01, 0.01), 0), bevel=0.003)
            a.box((0.016, y - 0.034, 0.104), (s * (x / 2 - 0.008), 0, z), "wood_weathered" if k else "wood_pale", rot=(a.rng.uniform(-0.01, 0.01), 0, 0), bevel=0.003)
    for s in (1, -1):
        for t in (1, -1):
            a.box((0.034, 0.034, h - 0.02), (s * (x / 2 - 0.034), t * (y / 2 - 0.034), h / 2), "wood_pale", bevel=0.003)
    if lid:
        for i in range(4):
            a.box((x / 4 - 0.005, y + 0.01, 0.014), (-x / 2 + x / 4 * (i + 0.5), 0, h + 0.004), "wood_weathered" if i % 2 else "wood_pale", rot=(0, 0, a.rng.uniform(-0.01, 0.01)), bevel=0.002)
        for t in (1, -1):
            a.box((x - 0.01, 0.040, 0.012), (0, t * 0.17, h + 0.016), "wood_weathered", bevel=0.002)
            for i in range(4):
                a.bolt((-x / 2 + x / 4 * (i + 0.5), t * 0.17, h + 0.022), "steel_rusty", (0, 0, 1), 0.005)


def load_fish(a):
    crate(a)
    a.box((0.40, 0.50, 0.02), (0, 0, 0.150), "tt_ice", bevel=0.004)
    for i in range(24):                                                                            # broken ice
        a.box((0.03, 0.025, 0.02), (a.rng.uniform(-0.17, 0.17), a.rng.uniform(-0.22, 0.22), 0.166), "tt_ice", rot=tuple(a.rng.uniform(0, 3) for _ in range(3)), bevel=0.0)
    for i in range(10):
        fish(a, (a.rng.uniform(-0.025, 0.025), -0.185 + 0.041 * i, 0.190 + 0.022 * (i % 2)), a.rng.uniform(-9, 9) + (180 if i % 4 == 1 else 0), a.rng.uniform(0.27, 0.32), "tt_fish2" if i in (2, 5, 8) else "tt_fish")


def load_stone(a):
    crate(a)
    for i in range(17):
        r = a.rng.uniform(0.050, 0.078)
        t = bpy_stone(a.rng, r)
        a.add(t, "tt_stone" if i % 4 else "tt_ore", (a.rng.uniform(-0.13, 0.13), -0.20 + 0.40 * i / 16, 0.175 + 0.05 * a.rng.random() + (0.045 if i % 2 else 0)), (a.rng.uniform(0, 6), a.rng.uniform(0, 6), a.rng.uniform(0, 6)))


def bpy_stone(rng, r):
    import bmesh
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=1, radius=r)
    for v in t.verts:
        v.co *= rng.uniform(0.82, 1.15)
        v.co.z *= 0.8
    return t


def load_corn(a):
    turn(a, [(0.0, 0.004), (0.175, 0.004), (0.215, 0.13), (0.245, 0.29), (0.250, 0.30), (0.236, 0.30), (0.216, 0.22), (0.0, 0.22)], (0, 0, 0), "rope", segs=36)
    for k in range(6):
        rr = 0.182 + 0.012 * k
        a.tube([(rr * math.cos(2 * PI * j / 40), rr * math.sin(2 * PI * j / 40), 0.030 + 0.048 * k + 0.006 * (1 if j % 4 < 2 else -1)) for j in range(40)], 0.011, "rope", segs=6, closed=True)
    for k in range(24):
        g, rr = k * 2.39996, 0.185 * math.sqrt((k + 0.5) / 24)
        with at(a, move(rr * math.cos(g), rr * math.sin(g), 0.285 + 0.075 * (1 - (rr / 0.19) ** 2)) @ rotm("Z", a.rng.uniform(0, 360)) @ rotm("Y", 90 + a.rng.uniform(-20, 20))):
            turn(a, [(0.0, -0.085), (0.026, -0.03), (0.024, 0.03), (0.013, 0.080), (0.0, 0.088)], (0, 0, 0), "tt_corn", segs=10)
            turn(a, [(0.0, -0.10), (0.020, -0.092), (0.031, -0.045), (0.029, 0.0)], (0, 0, 0), "tt_husk", segs=10)


def load_log(a):
    """1.38 long along x, its middle on the origin"""
    n, L, r = 12, 1.38, 0.090
    rings = [[Vector((-L / 2 + L * k / 6, r * (1 + 0.05 * math.sin(3 * g) + 0.03 * math.sin(7 * g + k)) * math.cos(g), r * (1 + 0.05 * math.sin(3 * g + 1)) * math.sin(g))) for g in [2 * PI * j / n for j in range(n)]] for k in range(7)]
    with hard(a, 0.8):
        loft(a, rings, "wood_dark")
    for s in (-1, 1):
        with at(a, around((s, 0, 0), (s * L / 2, 0, 0))):
            turn(a, [(r * 0.92, 0.001), (r * 0.89, 0.004), (0.0, 0.004)], (0, 0, 0), "wood_pale", segs=18)
    for x, g in ((-0.35, 0.8), (0.28, 2.6)):                                                       # cut branches
        d = Vector((0.25, math.cos(g), math.sin(g))).normalized()
        with at(a, around(d, Vector((x, r * 0.8 * math.cos(g), r * 0.8 * math.sin(g))))):
            turn(a, [(0.026, 0.0), (0.020, 0.030), (0.018, 0.032), (0.0, 0.032)], (0, 0, 0), "wood_dark", segs=10)


style("tt_ice", kind="plain", a="#BFD0D2", b="#A7BCC0", under="#D8E4E6", wear=0.3, rough=0.25, bump=0.4)
style("tt_fish", kind="plain", a="#7E949B", b="#5D747D", under="#B9C6C8", wear=0.4, rough=0.3, bump=0.25)
style("tt_belly", kind="plain", a="#D2D3C6", b="#B9BDB2", under="#E9E8DC", wear=0.3, rough=0.3, bump=0.2)
style("tt_fish2", kind="plain", a="#A9654F", b="#8B4C3B", under="#D3A48F", wear=0.4, rough=0.3, bump=0.25)
style("tt_stone", kind="plain", a="#7D7A74", b="#64615C", under="#A29E95", wear=0.4, rough=0.9, bump=0.5)
style("tt_ore", kind="plain", a="#8C6A50", b="#6E513D", under="#B98F6C", wear=0.4, rough=0.8, bump=0.5)


def moved(fn, x, y, z):
    def build(a):
        with at(a, move(x, y, z)):
            fn(a)
    return build


def cab_all(a):
    cab(a)
    with dens(a, 0.7):
        under(a)


# piece: (builder, texture size). Steer and gate are moved so that their pivot is the origin
PIECES = {"Cab": (cab_all, 2048), "Bed": (bed, 2048), "Gate": (moved(gate, -BED0, 0, -BED), 1024), "Steer": (moved(steer, *(-HEAD[0])), 1024), "Wheel": (wheel, 1024),
          "Load_Log": (load_log, 512), "Load_Corn": (load_corn, 1024), "Load_Fish": (load_fish, 1024), "Load_Stone": (load_stone, 1024), "Load_Crate": (lambda a: crate(a, True), 512)}


def pieces(names, bake, colour="blue"):
    style("tt_body", like="paint_red", a=PAINTS[colour][0], b=PAINTS[colour][1], under="#7C776F", wear=0.5, rough=0.42, rust=0.4)
    kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Tuktuk")
    kit.TEX = os.path.join(kit.OUT, "Textures")
    os.makedirs(kit.TEX, exist_ok=True)
    whole = 0
    for n in names:
        fn, tex = PIECES[n]
        a = Light("SM_Tuktuk_" + n, 79)
        fn(a)
        tris = sum(len(f.verts) - 2 for f in a.bm.faces)
        whole += tris * (3 if n == "Wheel" else 0 if n.startswith("Load") else 1)
        print("[G79] %s: %d tris" % (n, tris))
        if bake:
            a.finish(tex=tex, samples=16, preview=True, cam=(-0.7, -1.2, 0.6))
    print("[G79] tuktuk without load: %d tris" % whole)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    shots = next((x[6:].split(",") for x in args if x.startswith("views=")), ["front", "rear", "side", "cab", "loaded"])
    if "sketch" in args:
        for name in [x for x in args if x in PAINTS] or ["blue"]:
            sketch(name, shots)
    if "count" in args or "bake" in args:
        pieces([x for x in args if x in PIECES] or list(PIECES), "bake" in args)
