"""
G-70: the concrete wall round the dorm island, in place of the wire fence. Built with the tools of build_dorm_cellblock_g47.py.

  SM_Dorm_Wall_A..E       4 m of wall: A plain, B broken open to the iron, C with a pipe and a box, D with a sheet of roofing bolted on, E cracked and stitched
  SM_Dorm_Wall_Hole       4 m of wall with the prisoners' way out; what covers it is SM_Dorm_WallSheet (ADormWallSheet moves it)
  SM_Dorm_Wall_Post       pillar over every joint, with the iron arm for the wire; SM_Dorm_Wall_Corner the thicker one at a corner
  SM_Dorm_Wall_Wire_A, _B 4 m of barbed wire: six strands and a coil

Metres, Z up. Every 4 m piece runs along x from -2 to 2, its middle at y = 0, the ground at z = 0 (it reaches 0.75 m below).
Blender (x, y, z) -> Unreal (x, -y, z): the yard is at -y here, at +Y in Unreal; the wire leans to the yard.
Number 3 of the far versions is also the collision.

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_wall_g70.py [-- blend=<folder>]
"""
import math
import os
import random
import sys

import bpy
from mathutils import Vector as V

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cellblock_g47 as B  # noqa: E402
from build_dorm_cellblock_g47 import BARS, DARK, FRAME, GREY, STEEL, SHEET, W1, ZINC, lin  # noqa: E402

WALL, CAST = "DormB_Wall", "DormB_Slab"
B.SLOTS = (WALL, CAST, STEEL, SHEET)
RUST, RAW = lin("#7A4A30", 1.3), lin("#6A5A50", 1.3)
OLD, PALE = lin("#8A6853", 1.4), lin("#7C918B", 1.4)                        # roof sheet that has lain about for years

HALF, T, TOP, DOWN = 2.0, 0.15, 3.96, -0.75       # half length, half thickness, top of the cast wall, foot under the ground
FOOT, FZ = 0.215, 0.42                            # the foot of the wall: half thickness and height
CAP = TOP + 0.17
LEAN = [(0.0, CAP + 0.42), (-0.46, CAP + 0.80)]   # the iron arm: upright, then towards the yard
COIL_R, COIL_Z = 0.27, CAP + 0.25
# the way out: middle, half width and height that a crouched prisoner needs (as in the dorm), and the piece of wall it is broken out of
HX, HW, HH = -0.75, 0.57, 1.21
HA, HB, HT = HX - 0.86, HX + 0.86, 1.62
SHEET_W, SHEET_H = 1.62, 1.66

bump = lambda t: max(0.0, 1.0 - t)


class Kit(B.Kit):
    def face(self, side, a0, a1, z0, z1, y=T, slot=WALL, hole=None, spots=(), damp=(), step=0.36, tint=W1, low=False, off=(0, 0)):
        """Upright face at |y|. spots: broken places (a, z, half width, half height, depth) that are really hollow near by."""
        L = self.L
        step = {0: step, 1: step * 1.7, 2: step * 3.2, 3: 99}[L]
        A, Z = {a0, a1}, {z0, z1}
        if hole:
            A |= {hole[0], hole[1]}
            Z |= {hole[2], hole[3]}
        for a, z, w, h, _ in spots if L < 2 else ():
            n = 10 if L == 0 else 4
            A |= {min(max(a + (2 * i / n - 1) * w * 1.35, a0), a1) for i in range(n + 1)}
            Z |= {min(max(z + (2 * i / n - 1) * h * 1.35, z0), z1) for i in range(n + 1)}

        def fill(s):
            s, out = sorted(s), []
            s = [s[0]] + [q for p, q in zip(s, s[1:]) if q - p > 1e-5]
            for p, q in zip(s, s[1:]):
                k = max(1, math.ceil((q - p) / step - 0.01))
                out += [p + (q - p) * i / k for i in range(k)]
            return out + [s[-1]]
        A, Z = fill(A), fill(Z)

        def broken(a, z):
            """0 sound .. 1 in the middle of a broken place, with a ragged outline"""
            v = 0.0
            for i, (ca, cz, w, h, dep) in enumerate(spots):
                da, dz = (a - ca) / w, (z - cz) / h
                t = math.atan2(dz, da)
                rag = 1.0 + 0.16 * math.sin(3 * t + i * 2.1 + ca) + 0.10 * math.sin(7 * t + i) + 0.06 * math.sin(13 * t + ca * 5)
                v = max(v, bump(math.hypot(da, dz) / rag))
            return v

        def deep(a, z):
            v = broken(a, z)
            if L > 1 or v <= 0.05:
                return 0.0
            d = max(s[4] for s in spots)
            return min(1.0, (v - 0.05) / 0.22) * d * (0.72 + 0.28 * math.sin(a * 41 + z * 17) * math.sin(z * 37 - a * 11))

        def mark(a, z):
            d = 0.0
            for x, zt, w, reach in damp:
                s = bump(abs(a - x) / (w * 1.5))
                d = max(d, s * (bump((zt - z) / reach) if z <= zt else bump((z - zt) / 0.25)))
            return (min(1.0, 0.33 + broken(a, z) * 1.9) if broken(a, z) > 0.0 else 0.0, d) if L < 3 else (0.0, 0.0)

        def shade(a, z):
            q = 0.40 * math.exp(-(z - z0) / 0.22) if low else 0.14 * math.exp(-(TOP - z) / 0.16)
            return max(0.0, 1.0 - max(q, min(0.38, broken(a, z) * 0.75) if L < 2 else 0.0))
        for a, b in zip(A, A[1:]):
            for c, d in zip(Z, Z[1:]):
                if hole and hole[0] < (a + b) / 2 < hole[1] and hole[2] < (c + d) / 2 < hole[3]:
                    continue
                P = [(a, c), (b, c), (b, d), (a, d)]
                pts = [V((p, side * (y - deep(p, q)), q)) for p, q in P]
                uv = [(p * side + off[0], q + off[1]) for p, q in P]
                mk, sh = [mark(*p) for p in P], [shade(*p) for p in P]
                flat = abs((pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized().dot((pts[2] - pts[0]).cross(pts[3] - pts[0]).normalized()))
                if flat > 0.99999:
                    self.poly(pts, slot, tint, (0, side, 0), uv, mk, sh)
                else:
                    for t in ((0, 1, 2), (0, 2, 3)):
                        self.poly([pts[i] for i in t], slot, tint, (0, side, 0), [uv[i] for i in t], [mk[i] for i in t], [sh[i] for i in t])

    def lump(self, c, s, seed, slot=WALL):
        """A broken piece of concrete: a rough eight-cornered stone that shows its gravel."""
        r = random.Random(seed)
        c, turn = V(c), r.uniform(0, 6.3)
        q = [V(((x + r.uniform(-0.28, 0.28)) * s[0], (y + r.uniform(-0.28, 0.28)) * s[1], (z + r.uniform(-0.2, 0.25)) * s[2])) for x in (-0.5, 0.5) for y in (-0.5, 0.5) for z in (-0.5, 0.5)]
        ca, sa = math.cos(turn), math.sin(turn)
        q = [c + V((p.x * ca - p.y * sa, p.x * sa + p.y * ca, p.z)) for p in q]
        o = self.some()
        for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            m = sum((q[i] for i in f), V((0, 0, 0))) / 4 - c
            bare = 0.0 if r.random() < 0.25 else 1.0
            for t in ((0, 1, 2), (0, 2, 3)):
                self.poly([q[f[i]] for i in t], slot, W1, m, uv1=[(bare, 0)] * 3, ao=[0.62 if q[f[i]].z < c.z else 1.0 for i in t], off=o)


def cap(k, r):
    """The top: cast stones a metre long that shed the rain to both sides, none quite in line with the next."""
    if k.L >= 2:
        k.box((0, 0, TOP + 0.05), (4.0, 0.46, 0.10), CAST, W1, skip="xX")
        for s in (-1, 1):
            k.poly([(-2, s * 0.23, TOP + 0.10), (2, s * 0.23, TOP + 0.10), (2, 0, CAP), (-2, 0, CAP)], CAST, W1, (0, s, 1))
        return
    for i in range(4):
        a, b = -2 + i + (0.006 if i else 0), -1 + i - (0.006 if i < 3 else 0)
        dy, dz = r.uniform(-0.010, 0.010), r.uniform(-0.006, 0.006)
        o = k.some()
        prof = [(-0.215, 0.0), (-0.235, 0.022), (-0.235, 0.085), (-0.215, 0.105), (-0.02, 0.17), (0.02, 0.17), (0.215, 0.105), (0.235, 0.085), (0.235, 0.022), (0.215, 0.0)]
        P = [(dy + y, TOP + dz + z) for y, z in prof]
        run = 0.0
        for (y0, z0), (y1, z1) in zip(P, P[1:] + P[:1]):
            d = math.hypot(y1 - y0, z1 - z0)
            k.poly([(a, y0, z0), (b, y0, z0), (b, y1, z1), (a, y1, z1)], CAST, W1, (0, z1 - z0, y0 - y1) if (y0 * (z1 - z0) - (z0 - TOP - 0.08) * (y1 - y0)) > 0 else (0, z0 - z1, y1 - y0),
                   [(a, run), (b, run), (b, run + d), (a, run + d)], off=o, ao=[0.62 if z1 < TOP + 0.02 and z0 < TOP + 0.02 else 1.0] * 4)
            run += d
        for x, n in ((a, -1), (b, 1)):
            k.poly([(x, y, z) for y, z in P], CAST, W1, (n, 0, 0), ao=[0.5] * len(P))


def foot(k, s, cuts=((-HALF, HALF),), damp=()):
    for a, b in cuts:
        k.face(s, a, b, 0.0, FZ - 0.05, FOOT, damp=damp, low=True, step=0.40, off=(1.3, 0.4))
        k.face(s, a, b, DOWN, 0.0, FOOT, step=2.0, off=(1.3, 0.4))
        k.poly([(a, s * FOOT, FZ - 0.05), (b, s * FOOT, FZ - 0.05), (b, s * T, FZ + 0.03), (a, s * T, FZ + 0.03)], WALL, W1, (0, s, 1.0), ao=[1, 1, 0.75, 0.75], off=(0.3, 0.8))


def ties(k, s, skip=lambda a, z: False):
    """The holes left by the ties of the boards, each with its worn lip."""
    if k.L:
        return
    for a in (-1.55, -0.52, 0.52, 1.55):
        for z in (0.95, 2.05, 3.15):
            if skip(a, z):
                continue
            for rad, d, t, ao in ((0.034, 0.0012, (0.80, 0.78, 0.74), 0.9), (0.021, 0.0022, (0.25, 0.23, 0.21), 0.2)):
                k.poly([(a + rad * math.cos(q * math.pi / 5), s * (T + d), z + rad * math.sin(q * math.pi / 5)) for q in range(10)], WALL, t, (0, s, 0), ao=[ao] * 10)


def joint(k, s, z, a0=-HALF, a1=HALF):
    """Where one day's concrete ended and the next began."""
    if k.L < 2:
        k.box(((a0 + a1) / 2, s * (T + 0.004), z), (a1 - a0, 0.012, 0.022), WALL, (0.86, 0.85, 0.83), skip="xX" + ("y" if s > 0 else "Y"))


def irons(k, s, spot, seed, bars=(3, 2)):
    """The reinforcement in a broken place: it lies in the hollow, one bar has come loose."""
    if k.L > 1:
        return
    r = random.Random(seed)
    a, z, w, h, dep = spot
    y = s * (T - dep * 0.35)
    for i in range(bars[0]):
        x = a + w * 0.95 * (2 * (i + 0.5) / bars[0] - 1)
        half = h * math.sqrt(max(0.1, 1 - ((x - a) / w) ** 2)) * 0.98
        if i == 1 and k.L == 0:
            k.pipe([(x, y, z + half), (x + 0.004, y, z + half * 0.25), (x + 0.02, y + s * 0.035, z - half * 0.05), (x + 0.06, y + s * 0.10, z - half * 0.16)], 0.0085, tint=RUST, seg=6, caps=True)
            k.pipe([(x, y, z - half), (x - 0.006, y, z - half * 0.45)], 0.0085, tint=RUST, seg=6, caps=True)
        else:
            k.pipe([(x, y, z - half), (x + r.uniform(-0.01, 0.01), y, z), (x, y, z + half)], 0.0085, tint=RUST, seg=6)
    for i in range(bars[1]):
        q = z + h * 0.62 * (2 * (i + 0.5) / bars[1] - 1) * 1.3
        half = w * math.sqrt(max(0.1, 1 - ((q - z) / h) ** 2)) * 0.98
        k.pipe([(a - half, y - s * 0.014, q), (a, y - s * 0.014, q + r.uniform(-0.012, 0.012)), (a + half, y - s * 0.014, q)], 0.0065, tint=RUST, seg=6)


def crumbs(k, s, a, n, seed, spread=0.35):
    """What fell out of the wall and still lies at its foot."""
    if k.L:
        return
    r = random.Random(seed)
    for i in range(n):
        q = r.uniform(0.03, 0.11) if i % 3 else r.uniform(0.10, 0.17)
        k.lump((a + r.gauss(0, spread), s * (FOOT + 0.04 + q * 0.5 + abs(r.gauss(0, 0.07))), q * 0.28), (q, q * 0.8, q * 0.65), seed * 50 + i)


def plate(k, s, a, z, w, h, seed, tint, second=None):
    """A piece of roof sheet bolted over a bad place, with two flat irons across it."""
    r = random.Random(seed)
    y = s * (T + 0.028)
    k.corrugated((a - w / 2, y, z - h / 2), (1, 0, 0), (0, 0, 1), (0, s, 0), w, h, round(w / 0.105), 0.013, tint, seg=6, both=False)
    if second:                                                                           # two sheets, as on the way out: one more patch among others
        k.corrugated((a - 0.05, y + s * 0.012, z - h / 2 + 0.01), (1, 0, 0), (0, 0, 1), (0, s, 0), w / 2 + 0.05, h - 0.035, 8, 0.013, second, seg=6, both=False)
    if k.L < 2:
        for q in (-0.30, 0.31):
            k.box((a + r.uniform(-0.02, 0.02), s * (T + (0.060 if second else 0.047)), z + q * h), (w + 0.10, 0.010, 0.05), STEEL, FRAME, rot=(0, r.uniform(-0.015, 0.015), 0), bevel=0.002)
            for i in range(4):
                k.bolt((a + (w + 0.02) * (i / 3 - 0.5), s * (T + (0.065 if second else 0.052)), z + q * h), (0, s, 0), 0.016, ZINC, 6)


def panel(k, kind):
    r = random.Random(700 + ord(kind))
    joints = {"A": 2.62, "B": 2.40, "C": 2.62, "D": 2.40, "E": 2.62}[kind]
    # broken places and wet ones: yard side, outer side
    spots = {"A": ([(1.32, 3.62, 0.26, 0.20, 0.045)], [(-1.25, 1.25, 0.28, 0.24, 0.05)]),
             "B": ([(-0.35, 1.62, 0.62, 0.46, 0.075), (1.35, 0.78, 0.22, 0.17, 0.045)], [(0.75, 2.85, 0.45, 0.32, 0.07)]),
             "C": ([(-1.30, 0.86, 0.30, 0.22, 0.05)], [(1.10, 0.90, 0.36, 0.24, 0.055), (-0.6, 3.4, 0.28, 0.2, 0.05)]),
             "D": ([(1.42, 2.95, 0.24, 0.30, 0.05)], [(-0.9, 2.2, 0.42, 0.5, 0.07)]),
             "E": ([(-1.36, 3.30, 0.24, 0.24, 0.05)], [(0.2, 0.95, 0.5, 0.3, 0.06)])}[kind]
    damps = {"A": [(-0.7, 3.96, 0.5, 1.7), (0.9, 0.55, 0.6, 0.6)], "B": [(-0.35, 1.25, 0.6, 1.0), (1.5, 3.96, 0.4, 1.3)], "C": [(1.2, 2.2, 0.35, 2.0), (-0.9, 3.96, 0.45, 0.9)],
             "D": [(-0.4, 3.96, 0.7, 2.2)], "E": [(0.5, 3.96, 0.4, 2.6), (-1.5, 0.6, 0.5, 0.6)]}[kind]
    at = lambda s: spots[0 if s < 0 else 1]
    for s in (-1, 1):
        k.face(s, -HALF, HALF, FZ + 0.03, TOP, spots=at(s), damp=damps, off=((ord(kind) - 65) * 0.77, (0.0 if s < 0 else 1.1)))
        foot(k, s, damp=damps)
        near = lambda a, z, s=s: any(abs(a - q[0]) < q[2] * 1.3 and abs(z - q[1]) < q[3] * 1.3 for q in at(s)) or (kind == "D" and s < 0 and a < 0.6 and z < 2.3)
        ties(k, s, near)
        joint(k, s, joints)
        for i, q in enumerate(at(s)):
            if q[2] > 0.27:
                irons(k, s, q, 10 * ord(kind) + i + s, (max(2, round(q[2] / 0.17)), 2))
        big = max(at(s), key=lambda q: q[2])
        if big[2] > 0.29:
            crumbs(k, s, big[0], 9, ord(kind) * 3 + s)
        # a pipe through the foot lets the water out, white lime under it
        if k.L == 0 and kind in "ACE":
            x = {"A": 0.9, "C": 1.62, "E": -1.0}[kind]
            k.pipe([(x, s * (T - 0.02), 0.60), (x, s * (T + 0.075), 0.585)], 0.036, tint=GREY, seg=10)
            k.poly([(x + 0.030 * math.cos(q * math.pi / 4), s * (T + 0.0745), 0.585 + 0.030 * math.sin(q * math.pi / 4)) for q in range(8)], STEEL, (0.02, 0.02, 0.02), (0, s, 0), ao=[0.1] * 8)
    s, near = -1, k.L < 2
    if kind == "C" and near:
        # the cable for the lamps comes down here: pipe, clamps, box, and a bend into the foot
        x, y = 0.98, s * (T + 0.030)
        k.pipe([(x, s * 0.262, TOP + 0.20), (x, s * 0.262, TOP - 0.03), (x, y - s * -0.03, TOP - 0.12), (x, y, TOP - 0.22), (x, y, 1.78)], 0.019, tint=GREY, seg=8)
        k.pipe([(x, y, 1.42), (x, y, 0.60), (x, s * (FOOT + 0.028), 0.44), (x, s * (FOOT + 0.028), 0.02)], 0.019, tint=GREY, seg=8)
        k.box((x, s * (T + 0.055), 1.60), (0.27, 0.11, 0.37), STEEL, BARS, bevel=0.010, skip="Y")
        k.box((x, s * (T + 0.114), 1.60), (0.235, 0.012, 0.335), STEEL, POST_TINT, bevel=0.004, skip="Y")
        if k.L == 0:
            for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
                k.bolt((x + a * 0.095, s * (T + 0.120), 1.60 + b * 0.145), (0, s, 0), 0.010, ZINC, 6)
            k.box((x + 0.085, s * (T + 0.135), 1.60), (0.020, 0.030, 0.075), STEEL, DARK, bevel=0.004)
            for z in (3.35, 2.80, 2.25, 1.10):
                k.box((x, y + s * 0.006, z), (0.105, 0.030, 0.028), STEEL, FRAME, bevel=0.004)
                for a in (-1, 1):
                    k.bolt((x + a * 0.040, y + s * 0.021, z), (0, s, 0), 0.008, ZINC, 5)
    if kind == "D":
        plate(k, s, -0.75, 1.24, SHEET_W, 1.56, 5, OLD, PALE)
        plate(k, 1, 0.95, 1.65, 0.95, 1.10, 6, ZINC)
    if kind == "E" and near:
        # a crack from top to bottom, sewn up with iron and half filled with fresh mortar
        P = [(0.62, 3.95), (0.50, 3.55), (0.60, 3.20), (0.38, 2.75), (0.46, 2.36), (0.20, 1.95), (0.28, 1.50), (0.02, 1.12), (0.08, 0.80), (-0.10, 0.46)]
        w = [0.004, 0.007, 0.011, 0.014, 0.012, 0.016, 0.012, 0.014, 0.009, 0.006]
        if k.L == 0:
            fine, wide = [], []
            for i in range(len(P) - 1):
                for t in range(5):
                    e = 0.0 if t == 0 else r.uniform(-0.030, 0.030)
                    fine.append((P[i][0] + (P[i + 1][0] - P[i][0]) * (t / 5) + e, P[i][1] + (P[i + 1][1] - P[i][1]) * (t / 5 + (r.uniform(-0.06, 0.06) if t else 0))))
                    wide.append((w[i] + (w[i + 1] - w[i]) * t / 5) * r.uniform(0.35, 1.15))
            P, w = fine + [P[-1]], wide + [w[-1]]
        for i in range(len(P) - 1):
            (a, z), (b, q) = P[i], P[i + 1]
            for g, t, d, ao in ((3.4, (0.80, 0.77, 0.72), 0.0010, 0.95), (1.0, (0.16, 0.15, 0.14), 0.0022, 0.25)):
                k.poly([(a - w[i] * g, s * (T + d), z), (a + w[i] * g, s * (T + d), z), (b + w[i + 1] * g, s * (T + d), q), (b - w[i + 1] * g, s * (T + d), q)], WALL, t, (0, s, 0), ao=[ao] * 4)
        for i, (z, tilt) in enumerate(((3.38, 0.12), (2.56, -0.10), (1.72, 0.08), (0.96, -0.06))):
            j = next(q for q in range(len(P) - 1) if P[q + 1][1] <= z <= P[q][1])
            t = (P[j][1] - z) / (P[j][1] - P[j + 1][1])
            x = P[j][0] + (P[j + 1][0] - P[j][0]) * t
            k.box((x, s * (T + 0.008), z), (0.46, 0.016, 0.075), STEEL, (FRAME, RUST, FRAME, RUST)[i], rot=(0, tilt, 0), bevel=0.003, skip="Y")
            for a in ((-0.18, -0.09, 0.09, 0.18) if k.L == 0 else ()):
                k.bolt((x + a * math.cos(tilt), s * (T + 0.016), z - a * math.sin(tilt)), (0, s, 0), 0.014, ZINC, 6)
        # the mason's patch
        N = 18
        c = (-1.02, 1.62)
        ring = [(c[0] + (0.50 + 0.05 * math.sin(3 * q) + 0.04 * math.sin(7 * q + 1)) * math.cos(q), c[1] + (0.36 + 0.04 * math.sin(4 * q + 2)) * math.sin(q)) for q in (2 * math.pi * i / N for i in range(N))]
        inner = [(c[0] + (a - c[0]) * 0.93, c[1] + (z - c[1]) * 0.93) for a, z in ring]
        tone = (1.16, 1.15, 1.12)
        k.poly([(a, s * (T + 0.014), z) for a, z in inner], CAST, tone, (0, s, 0), [(a * 0.6, z * 0.6) for a, z in inner])
        for i in range(N):
            j = (i + 1) % N
            k.poly([(*ring[i], ), (*ring[j], ), (*inner[j], ), (*inner[i], )] and [(ring[i][0], s * T, ring[i][1]), (ring[j][0], s * T, ring[j][1]), (inner[j][0], s * (T + 0.014), inner[j][1]), (inner[i][0], s * (T + 0.014), inner[i][1])],
                   CAST, tone, (math.cos(2 * math.pi * i / N), s * 0.6, math.sin(2 * math.pi * i / N)), ao=[0.75, 0.75, 1, 1])
    cap(k, r)


POST_TINT = lin("#8D968A", 1.5)


def gap_shape(n=40):
    """Outline of the hole, from the ground on the right over the top to the ground on the left: (a, z) from its middle, all of it outside HW x HH."""
    out = []
    for i in range(n + 1):
        t = math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        box = min(HW / abs(c) if abs(c) > 1e-6 else 99, HH / s if s > 1e-6 else 99)
        rag = 1.045 + 0.055 * abs(math.sin(5 * t + 0.4)) + 0.050 * abs(math.sin(11 * t + 1.3)) + 0.03 * abs(math.sin(23 * t))
        out.append((c * box * rag, s * box * rag))
    return out


def hole_panel(k):
    r = random.Random(770)
    rect = (HA, HB, 0.0, HT)
    for s in (-1, 1):
        k.face(s, -HALF, HALF, FZ + 0.03, TOP, hole=(HA, HB, FZ + 0.03, HT), damp=[(1.2, 3.96, 0.5, 1.6), (-1.7, 0.6, 0.4, 0.6)], off=(2.2, 0.3 if s < 0 else 1.7), spots=[(1.35, 1.9, 0.24, 0.2, 0.045)] if s > 0 else [])
        foot(k, s, ((-HALF, HA), (HB, HALF)))
        k.face(s, HA, HB, DOWN, 0.0, FOOT, step=2.0)
        for x, n in ((HA, 1), (HB, -1)):
            k.poly([(x, s * T, 0), (x, s * FOOT, 0), (x, s * FOOT, FZ - 0.05), (x, s * T, FZ + 0.03)], WALL, W1, (n, 0, 0), uv1=[(1, 0)] * 4, ao=[0.6, 0.8, 0.9, 0.8])
        ties(k, s, lambda a, z: HA - 0.1 < a < HB + 0.1 and z < HT + 0.3)
        joint(k, s, 2.62)
    k.poly([(HA, -FOOT, 0.012), (HB, -FOOT, 0.012), (HB, FOOT, 0.012), (HA, FOOT, 0.012)], WALL, W1, (0, 0, 1), uv1=[(1, 0)] * 4, ao=[0.75] * 4)
    if k.L >= 2:
        # plain opening: exactly what a crouched prisoner needs, also in the collision
        a, b, z = HX - HW, HX + HW, HH
        for s in (-1, 1):
            for p, q, u, w in ((HA, a, 0, HT), (b, HB, 0, HT), (a, b, z, HT)):
                k.poly([(p, s * T, u), (q, s * T, u), (q, s * T, w), (p, s * T, w)], WALL, W1, (0, s, 0), uv1=[(0.6, 0)] * 4)
        for p, n in ((a, 1), (b, -1)):
            k.poly([(p, -T, 0), (p, T, 0), (p, T, z), (p, -T, z)], WALL, W1, (n, 0, 0), uv1=[(1, 0)] * 4, ao=[0.6] * 4)
        k.poly([(a, -T, z), (b, -T, z), (b, T, z), (a, T, z)], WALL, W1, (0, 0, -1), uv1=[(1, 0)] * 4, ao=[0.45] * 4)
        cap(k, r)
        return
    n = 40 if k.L == 0 else 20
    g = gap_shape(n)

    def border(t):
        c, s = math.cos(t), math.sin(t)
        q = min((HB - HX) / abs(c) if abs(c) > 1e-6 else 99, HT / s if s > 1e-6 else 99)
        return c * q, s * q
    # corner points of the rectangle belong to its outline
    out = [border(math.pi * i / n) for i in range(n + 1)]
    for c in (((HB - HX), HT), (-(HB - HX), HT)):
        i = min(range(n + 1), key=lambda i: math.hypot(out[i][0] - c[0], out[i][1] - c[1]))
        out[i] = c
    rings = {}
    for s in (-1, 1):
        # from the sound wall to the edge: first the skin breaks, then the core shows
        lip = [(g[i][0] * 1.0 + (out[i][0] - g[i][0]) * (0.30 + 0.18 * math.sin(i * 1.7 + s)), g[i][1] + (out[i][1] - g[i][1]) * (0.30 + 0.18 * math.sin(i * 1.7 + s))) for i in range(n + 1)]
        depth = [0.022 + 0.018 * abs(math.sin(i * 2.3 + s)) for i in range(n + 1)]
        R0 = [V((HX + a, s * T, z)) for a, z in out]
        R1 = [V((HX + a, s * T, z)) for a, z in lip]
        R2 = [V((HX + a, s * (T - d), z)) for (a, z), d in zip([(p[0] * 1.03, p[1] * 1.02) for p in g], depth)]
        rings[s] = R2
        for i in range(n):
            k.poly([R0[i], R0[i + 1], R1[i + 1], R1[i]], WALL, W1, (0, s, 0), [(p.x * s + 2.2, p.z + (0.3 if s < 0 else 1.7)) for p in (R0[i], R0[i + 1], R1[i + 1], R1[i])], [(0, 0), (0, 0), (0.36, 0), (0.36, 0)])
            for t in ((0, 1, 2), (0, 2, 3)):
                q = [R1[i], R1[i + 1], R2[i + 1], R2[i]]
                k.poly([q[j] for j in t], WALL, W1, (0, s, 0), uv1=[((0.40, 0.40, 1, 1)[j], 0) for j in t], ao=[(0.95, 0.95, 0.7, 0.7)[j] for j in t])
    # the thickness of the wall, rough in the middle
    m = [V((HX + a * (1.0 + 0.012 * math.sin(i * 3.1)), 0.02 * math.sin(i * 1.9), z * (1.0 + 0.008 * math.sin(i * 2.7)))) for i, (a, z) in enumerate(g)]
    for i in range(n):
        mid = V((HX, 0, 0.6))
        for a, b in ((rings[-1], m), (m, rings[1])):
            for q in ([a[i], a[i + 1], b[i + 1]], [a[i], b[i + 1], b[i]]):
                c = (q[0] + q[1] + q[2]) / 3
                k.poly(q, WALL, W1, V((mid.x - c.x, 0, mid.z - c.z)), [(p.x + p.y, p.z + p.y) for p in q], [(1, 0)] * 3, [0.62] * 3)
    # cut iron all round the edge
    for i, (a, z, dx, dz) in enumerate(((-0.42, 1.44, 0.0, -1), (-0.10, 1.44, 0.02, -1), (0.24, 1.44, -0.02, -1), (0.47, 1.44, 0.0, -1), (-0.77, 0.95, 1, 0), (-0.77, 0.42, 1, 0), (0.77, 0.70, -1, 0), (0.77, 0.24, -1, 0))):
        L = (0.05, 0.11, 0.07, 0.04, 0.06, 0.10, 0.09, 0.05)[i]
        y = 0.05 * (-1) ** i
        p = V((HX + a, y, z))
        d = V((dx, 0, dz))
        k.pipe([p, p + d * (0.13 + L * 0.5), p + d * (0.145 + L * 0.72) + V((0, (-1) ** i * L * 0.45, 0))], 0.0095, tint=RUST, seg=6, caps=True)
    if k.L == 0:
        # carried out and thrown down on the far side; only crumbs on the side of the yard
        for i in range(22):
            q = r.uniform(0.09, 0.24)
            a = HX + (r.choice((-1, 1)) * r.uniform(0.66, 1.10) if i < 15 else r.uniform(-0.5, 0.5))
            q *= 1.0 if i < 15 else 0.35
            k.lump((a, FOOT + 0.10 + abs(r.gauss(0, 0.16)), q * 0.26 + (0.10 if i in (3, 7, 11) else 0)), (q, q * 0.85, q * 0.7), 900 + i)
        for i in range(12):
            q = r.uniform(0.02, 0.05)
            k.lump((HX + r.uniform(-0.8, 0.9), -FOOT - 0.06 - r.random() * 0.22, q * 0.3), (q, q, q * 0.7), 950 + i)
    cap(k, r)


def arm(k, dirs=((0, -1),)):
    """Flat foot, upright and the leaning part of angle iron that carries the wire."""
    for dx, dy in dirs:
        w = 0.05
        rot = math.atan2(dx, -dy)
        P = [(-q[0], q[1]) for q in LEAN]                                                # distance to the yard, height
        k.pipe([(0, 0, CAP - 0.02), (0, 0, P[0][1]), (dx * P[1][0], dy * P[1][0], P[1][1])], 0.030, tint=FRAME, seg=4, caps=True)
        if k.L == 0:
            k.box((dx * 0.14, dy * 0.14, P[0][1] - 0.07), (w * 0.4, 0.012, 0.34), STEEL, FRAME, rot=(0.75 if not dx else 0.0, 0, rot), bevel=0.002) if not dx else None
            for t in (0.28, 0.62, 0.97):
                q = V((dx * P[1][0] * t, dy * P[1][0] * t, P[0][1] + (P[1][1] - P[0][1]) * t))
                k.bolt(q + V((0, 0, 0.028)), (0, 0, 1), 0.013, ZINC, 5)


def post(k, w=0.56, d=0.52, dirs=((0, -1),), corner=False):
    top = TOP + (0.16 if corner else 0.05)
    # the foot
    k.box((0, 0, (0.55 + DOWN) / 2), (w + 0.12, d + 0.12, 0.55 - DOWN), WALL, W1, bevel=0.035, skip="z")
    e = 0.045
    if k.L < 2:
        # body with broken-off edges: eight sides, each from squares so that dirt and wet can lie on them
        A, C = w / 2, d / 2
        ring = [(-A + e, -C), (A - e, -C), (A, -C + e), (A, C - e), (A - e, C), (-A + e, C), (-A, C - e), (-A, -C + e)]
        Z = [0.5, 0.8, 1.2, 1.7, 2.2, 2.7, 3.2, top] if k.L == 0 else [0.5, 1.5, top]
        run = 0.0
        for i in range(8):
            a, b = ring[i], ring[(i + 1) % 8]
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            n = V((b[1] - a[1], a[0] - b[0], 0))
            for z0, z1 in zip(Z, Z[1:]):
                P = [(*a, z0), (*b, z0), (*b, z1), (*a, z1)]
                wet = lambda z: max(0.0, 0.7 - (top - z) * 0.55) if i in (0, 4) else 0.0
                k.poly(P, WALL, W1, n, [(run, z0), (run + L, z0), (run + L, z1), (run, z1)], [(0, wet(q[2])) for q in P], [0.72 if q[2] < 0.6 else 1.0 for q in P])
            run += L
        # a groove round the neck and the head
        k.box((0, 0, top - 0.14), (w + 0.05, d + 0.05, 0.05), CAST, W1, bevel=0.012)
    else:
        k.box((0, 0, (0.5 + top) / 2), (w, d, top - 0.5), WALL, W1, skip="zZ")
    hw, hd = w / 2 + 0.075, d / 2 + 0.075
    k.box((0, 0, top + 0.05), (hw * 2, hd * 2, 0.10), CAST, W1, bevel=0.018, skip="Z")
    a, b, z0, z1 = hw - 0.012, hd - 0.012, top + 0.098, top + 0.20
    q0, q1 = [(-a, -b), (a, -b), (a, b), (-a, b)], [(-0.09, -0.09), (0.09, -0.09), (0.09, 0.09), (-0.09, 0.09)]
    for i in range(4):
        j = (i + 1) % 4
        k.poly([(*q0[i], z0), (*q0[j], z0), (*q1[j], z1), (*q1[i], z1)], CAST, W1, (q0[i][0] + q0[j][0], q0[i][1] + q0[j][1], 0.5))
    k.poly([(*q, z1) for q in q1], CAST, W1, (0, 0, 1))
    if k.L < 3:
        k.box((0, 0, z1 + 0.006), (0.15, 0.15, 0.012), STEEL, FRAME, bevel=0.002)
        arm(k, dirs)
    if k.L == 0:
        for x in (-1, 1):
            for y in (-1, 1):
                k.bolt((x * 0.055, y * 0.055, z1 + 0.012), (0, 0, 1), 0.012, ZINC, 6)
        for z in (1.25, 2.95):                                                           # iron bands hold the old pillar together
            for s in (-1, 1):
                k.box((0, s * (d / 2 + 0.004), z), (w - 0.03, 0.009, 0.06), STEEL, RUST, bevel=0.002)
                k.box((s * (w / 2 + 0.004), 0, z), (0.009, d - 0.03, 0.06), STEEL, RUST, bevel=0.002)
                for x in (-1, 1):
                    k.bolt((x * (w / 2 - 0.09), s * (d / 2 + 0.008), z), (0, s, 0), 0.015, ZINC, 6)


def wire(k, kind):
    r = random.Random(ord(kind) * 31)
    L = k.L
    if L == 3:
        return                                                                           # nothing to stand on or bump into up there; see main()
    (_, z0), (y1, z1) = LEAN
    lines = [(0.0, CAP + 0.10), (0.0, CAP + 0.36)] + [(y1 * t, z0 + (z1 - z0) * t + 0.03) for t in (0.28, 0.62, 0.97)]
    N = {0: 8, 1: 4, 2: 2}[L]
    thick = {0: 0.0042, 1: 0.0055, 2: 0.0085}[L]
    for i, (y, z) in enumerate(lines):
        sag = r.uniform(0.015, 0.045)
        at = lambda t: V((-2 + 4 * t, y + 0.006 * math.sin(t * 9 + i), z - sag * 4 * t * (1 - t)))
        k.pipe([at(q / N) for q in range(N + 1)], thick, tint=RAW, seg=3)
        if L == 0:                                                                       # the barbs: two twisted ends every 13 cm
            for q in range(30):
                c = at((q + 0.5) / 30)
                for g in (0, 1):
                    u = r.uniform(0, 3.14)
                    d = V((0.35 * (-1) ** g, math.cos(u), math.sin(u))).normalized() * 0.023
                    e = d.cross(V((1, 0, 0))).normalized() * 0.0036
                    for f in (e, e.cross(d).normalized() * 0.0036):
                        k.poly([c - f, c + d, c + f, c - d], STEEL, ZINC, d.cross(f))
                        k.poly([c - f, c + d, c + f, c - d], STEEL, ZINC, -d.cross(f))
    # the coil
    turns, seg = 15, {0: 14, 1: 9, 2: 6}[L]
    P = []
    for i in range(turns * seg + 1):
        t = 2 * math.pi * i / seg
        wob = 1.0 + 0.05 * math.sin(t * 0.37 + ord(kind)) + 0.03 * math.sin(t * 1.13)
        P.append(V((-2 + 4 * i / (turns * seg) + 0.05 * math.sin(t * 0.21), 0.02 + COIL_R * wob * math.cos(t), COIL_Z + COIL_R * wob * math.sin(t))))
    k.pipe(P, {0: 0.0045, 1: 0.0062, 2: 0.0095}[L], tint=ZINC, seg=3)
    if L == 0:                                                                           # its blades
        for i in range(0, len(P) - 1, 1):
            for h in (0.25, 0.75):
                c = P[i].lerp(P[i + 1], h)
                d = (P[i + 1] - P[i]).normalized()
                o = (c - V((c.x, 0.02, COIL_Z))).normalized()
                w = d.cross(o)
                a = (o * math.cos(h * 9 + i) + w * math.sin(h * 9 + i))
                for n in (1, -1):
                    k.poly([c - d * 0.017 + a * 0.012, c - d * 0.007, c + d * 0.017 + a * 0.012, c + d * 0.017 - a * 0.012, c + d * 0.007, c - d * 0.017 - a * 0.012], STEEL, ZINC, d.cross(a) * n)
    if kind == "B" and L < 2:                                                            # a rag that somebody left behind
        c = V((0.62, y1 * 0.62, z0 + (z1 - z0) * 0.62 + 0.03))
        G = [[c + V((0.055 * i - 0.10 + 0.02 * math.sin(j * 2.1), 0.022 * math.sin(i * 1.9 + j * 1.3), -0.075 * j - 0.03 * (i % 2) * (j == 4))) for i in range(5)] for j in range(5)]
        o = k.some()
        for j in range(4):
            for i in range(4):
                if (i, j) in ((3, 3), (0, 3)):
                    continue
                for n in (1, -1):
                    q = [G[j][i], G[j][i + 1], G[j + 1][i + 1], G[j + 1][i]]
                    for t in ((0, 1, 2), (0, 2, 3)):
                        k.poly([q[h] for h in t], CAST, lin("#6F7F86", 1.5), (0, n, 0), uv=[(q[h].x, q[h].z) for h in t], off=o)


def sheet(k):
    """What hides the way out: roof sheet with two flat irons. Its middle is x = 0, it stands on z = 0 and leans on the wall behind it (+y)."""
    w, h = SHEET_W, SHEET_H
    foot_y, head_y = -0.125, -0.020                                                      # y = 0 is the face of the wall; the foot of the wall sticks out below
    up = V((0, head_y - foot_y, h)).normalized()
    n = V((0, -up.z, up.y))
    o = V((-w / 2, foot_y, 0.004))
    k.corrugated(o, (1, 0, 0), up, n, w / 2 + 0.05, h, 8, 0.013, OLD, seg=6)
    k.corrugated(o + V((w / 2 - 0.05, 0, 0.012)) + n * 0.004, (1, 0, 0), up, n, w / 2 + 0.05, h - 0.035, 8, 0.013, PALE, seg=6)
    if k.L < 3:
        tilt = math.atan2(head_y - foot_y, h)
        for q in (0.32, 1.30):
            for s in (1, -1):                                                            # an iron on each side, bolted through
                c = V((0, foot_y, 0)) + up * q + n * (0.019 * s)
                k.box(c, (w - 0.04, 0.010, 0.055), STEEL, FRAME if s > 0 else RUST, rot=(-tilt, 0.010 * (1 if q < 1 else -1), 0), bevel=0.002)
            if k.L == 0:
                for i in range(6):
                    x = (w - 0.16) * (i / 5 - 0.5)
                    for s in (1, -1):
                        k.bolt(V((x, foot_y, 0)) + up * q + n * (0.024 * s), n * s, 0.015, ZINC, 6)
    if k.L < 2:                                                                          # a bent iron to pull it by
        for s in (1, -1):
            c = V((-w / 2 + 0.14, foot_y, 0)) + up * 0.80 + n * (0.013 * s)
            k.pipe([c - up * 0.10, c - up * 0.10 + n * 0.045 * s, c + up * 0.10 + n * 0.045 * s, c + up * 0.10], 0.009, tint=DARK, seg=6)


PARTS = {"SM_Dorm_Wall_" + q: (lambda k, q=q: panel(k, q)) for q in "ABCDE"}
PARTS.update({
    "SM_Dorm_Wall_Hole": hole_panel,
    "SM_Dorm_Wall_Post": post,
    "SM_Dorm_Wall_Corner": lambda k: post(k, 0.80, 0.80, ((0.707, -0.707),), True),
    "SM_Dorm_Wall_Wire_A": lambda k: wire(k, "A"),
    "SM_Dorm_Wall_Wire_B": lambda k: wire(k, "B"),
    "SM_Dorm_WallSheet": sheet,
})

if __name__ == "__main__":
    blend = next((a[6:] for a in sys.argv if a.startswith("blend=")), None)
    only = next((a[5:].split(",") for a in sys.argv if a.startswith("only=")), None)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for name, make in PARTS.items():
        if only and name not in only:
            continue
        for lod in (0, 1, 2) if "Wire" in name else (0, 1, 2, 3):
            k = Kit(lod)
            make(k)
            k.export(os.path.join(B.OUT, name + ".fbx") if lod == 0 else os.path.join(B.OUT, "LOD", "%s_LOD%d.fbx" % (name, lod)), name)
            if blend and lod == 0:
                bpy.ops.wm.save_as_mainfile(filepath=os.path.join(blend, name + ".blend"))
