"""
The miner's bench where a pick head is made wider (G-72): SM_PickBench with LOD 1 and 2, FBX in SourceArt/Art/MainIsland/Mine.

Plank bench with a treadle grindstone at the left, a vise at the right, and a board behind it on which the same pick head hangs three
times with a wider and wider blade. No new textures: the parts wear the baked sets of the mine timber and the furnace (build_cave_props_g43.py).
The vertex colour is multiplied onto them: age of each timber, soot, and the shade of corners (the headlamp in the mine casts no shadows).

Axes: metres, Z up, +X = front, +Y = right hand of who stands before it; Unreal gets (x, -y, z). Table top at z 0.88, back at x = -0.35.
  blender --background --factory-startup --python Tools/Blender/build_pick_bench_g72.py -- [show] [lods]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_cave_elevator_g45 import *  # noqa: E402,F403
from build_cave_elevator_g45 import GLOW, IRON, LONG, OUT, PALE, PI, R, RED, STEEL, T, TIM, WOOD, Kit, Matrix, Swatch, Vector, bpy, g43, math  # noqa: E402
from mathutils import noise  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

FUR = "M_Mine_Furnace"                                                             # the old furnace: chipped stone, forged plates, soot
g43.PICS[FUR] = os.path.join(OUT, "Textures", "T_Mine_Furnace")
F = lambda *a, **k: Swatch(FUR, *a, **{"size": 2048.0, "dens": 260.0, **k})
BOARD, TOP, END = LONG, PALE, [Swatch(TIM, 252, 512, 322, 594), Swatch(TIM, 722, 398, 768, 512)]
RUST = [Swatch(TIM, 686, 1060, 744, 1270), Swatch(TIM, 950, 355, 1070, 440)]
WORN, WORN_DARK = [Swatch(TIM, 872, 1040, 902, 1420)], WOOD                        # rubbed edges, lighter than the faces
FORGED = [F(380, 1018, 434, 1168), F(488, 1020, 543, 1170)]
SCALE = [F(686, 1198, 858, 1266, "x")]                                              # forged, darker
BRIGHT, BLACK = STEEL, [F(1085, 1042, 1212, 1082, "x")]
P_RUST, P_STEEL = [F(922, 1708, 1066, 1848)], FORGED
GRIT, GRIT2 = F(402, 1868, 478, 2036), F(192, 1025, 268, 1168)
DULL = [GRIT, GRIT2]
WHITE_HOT = Swatch(GLOW, 0, 0, 64, 64, size=64.0)
WHEEL = Vector((0.14, -0.605, 0.735))
FLAME = Vector((0.03, -0.665, 1.565))                                              # middle of the lantern glass
EDGE = 0.325                                                                       # front edge of the table


def noisy(*k):
    return noise.noise(Vector(k))


# -- parts --------------------------------------------------------------------------------------------------------------
def strap(p, pts, w, t, side, sw=IRON, bolts=(), nrm=None, r=0.011):
    """Flat iron bent along pts (one plane), t thick, w wide along `side`"""
    s, rows, Q = Vector(side).normalized(), [], [Vector(q) for q in pts]
    for i, q in enumerate(Q):
        a = (q - Q[i - 1]).normalized() if i else None
        b = (Q[i + 1] - q).normalized() if i < len(Q) - 1 else None
        d = ((a or b) + (b or a)).normalized()
        u = d.cross(s) * (t / 2 / max(0.4, d.dot(a or b)))
        rows.append([q - s * w / 2 - u, q + s * w / 2 - u, q + s * w / 2 + u, q - s * w / 2 + u])
    p.loft(rows, sw)
    for b, n in bolts:
        p.bolt(b, n, r, RUST, segs=6, high=0.55)


def pick_head(p, key, m, hw, new=False, point=0.21, blade=0.215, straps=1):
    """The head of the prisoners' pick. Own axes: Z = length (point up, blade down), Y = width, X = thickness; hw: half the width of the blade"""
    old, lod = p.frame, p.lod
    p.frame = old @ m
    p.seed("head", key)
    L0, far = lod == 0, lod == 2
    # block round the eye
    c = 0.010
    ring = lambda x, y, z: [(-x + c, -y, z), (x - c, -y, z), (x, -y + c, z), (x, y - c, z), (x - c, y, z), (-x + c, y, z), (-x, y - c, z), (-x, -y + c, z)] if not far else [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    rows = [(0.029, 0.041, -0.057), (0.036, 0.047, -0.048), (0.036, 0.048, 0.0), (0.036, 0.046, 0.048), (0.028, 0.040, 0.057)]
    p.loft([ring(*q) for q in (rows if L0 else rows[1::2] if lod == 1 else [(0.036, 0.047, -0.055), (0.036, 0.046, 0.055)])], SCALE)
    if not far:
        for s in (1, -1):                                                          # the eye for the handle
            q = [(0.021 * math.cos(2 * PI * k / 8), s * 0.0492, 0.030 * math.sin(2 * PI * k / 8)) for k in range(8)]
            p.one(q[::-1] if s > 0 else q, BLACK)
        for z in (-0.027, 0.027):
            p.bolt((0.0355, 0.0, z), (1, 0, 0), 0.0125, RUST, segs=6, high=0.6)
    # point
    n = 6 if L0 else 3 if lod == 1 else 2
    rows = []
    for i in range(n):
        t = i / (n - 1)
        y, x = 0.030 * (1 - t) ** 0.72 + 0.0035, 0.023 * (1 - t) ** 0.8 + 0.0030
        g = 0.0018 if 0 < i < n - 1 else 0
        o = -0.055 * t * t + noisy(t * 5, hw * 40, 1) * g
        z = 0.050 + point * t
        rows.append([(-x, o - y * 0.55, z), (-x * 0.35, o - y, z), (x * 0.35, o - y, z), (x, o - y * 0.55, z), (x, o + y * 0.55, z), (x * 0.35, o + y, z), (-x * 0.35, o + y, z), (-x, o + y * 0.55, z)] if not far
                    else [(-x, o - y, z), (x, o - y, z), (x, o + y, z), (-x, o + y, z)])
    k = n - 2 if L0 else n
    p.loft(rows[:k + 1], FORGED, caps=(False, not L0), round_=not far)
    if L0:
        p.loft(rows[k:], BRIGHT, caps=(False, True), round_=True)
    # blade: sheets front and back, a ground edge at the end
    cols = 9 if L0 else 5 if lod == 1 else 3
    ts = (0.0, 0.16, 0.36, 0.58, 0.80, 1.0) if L0 else (0.0, 0.4, 0.80, 1.0) if lod == 1 else (0.0, 0.8, 1.0)
    neck, rows = 0.027, []
    for t in ts:
        w = neck + (hw - neck) * (t ** 1.55 if hw > neck else t)
        th = 0.0215 - 0.0125 * min(t / 0.8, 1.0) if t < 0.99 else 0.0008
        r = []
        for side in (1, -1):
            for j in range(cols):
                s = (-1 + 2 * j / (cols - 1)) * side
                sag = 0.055 * hw / 0.15 * (1 - s * s)                              # the edge is a bow
                z = -0.050 - t * (blade - 0.055 * hw / 0.15 + sag)
                y = s * w
                if L0 and t > 0.99:                                                # nicks
                    z += max(0.0, noisy(s * 4.1, hw * 77, 3)) * min(0.016, hw * 0.13)
                if L0 and 0 < t < 0.9:
                    y += noisy(t * 6, s * 3, hw * 50) * 0.003
                x = side * th * (1.0 - 0.42 * abs(s) ** 3)
                r.append((x, y, z + 0.0))
        rows.append(r[::-1])
    p.loft(rows[:-1], FORGED if not new else BRIGHT, caps=(False, False), round_=True, dens=300 if new else None)
    p.loft(rows[-2:], BRIGHT, caps=(False, False), round_=True, dens=170)
    if new and not far:                                                            # the old narrow blade, wings riveted to both sides of it
        q = lambda x: [(x, -0.030, -0.052), (x, 0.030, -0.052), (x, 0.040, -0.150), (x, 0.022, -0.186), (x, -0.026, -0.182), (x, -0.041, -0.148)]
        for s in (1, -1):
            a, b = [(s * u, v, w) for u, v, w in q(0.017)], [(s * u, v, w) for u, v, w in q(0.024)]
            p.loft([a, b] if s < 0 else [a[::-1], b[::-1]], RUST, caps=(False, True))
        for z in (-0.105, -0.150):
            strap(p, [(0.0245, -hw * (0.62 if z > -0.12 else 0.80), z), (0.0245, hw * (0.62 if z > -0.12 else 0.80), z)], 0.020, 0.008, (0, 0, 1), IRON)
            for y in (-0.62, -0.18, 0.18, 0.62):
                p.bolt((0.028, y * hw * (0.85 if z > -0.12 else 1.1), z), (1, 0, 0), 0.0075, STEEL, segs=5, high=0.7)
    elif straps and not far:                                                       # bands as on the pick in the hand
        for i in range(straps):
            t = 0.27 + 0.24 * i
            w, th = neck + (hw - neck) * t ** 1.55 + 0.003, 0.0215 - 0.0125 * t / 0.8 + 0.0035
            z = -0.050 - t * (blade - 0.02)
            ring = lambda z: [(-th, -w, z), (th, -w, z), (th, w, z), (-th, w, z)]
            p.loft([ring(z - 0.012), ring(z + 0.012)], RUST)
            for y in (-0.6, 0.6):
                p.bolt((th, y * w, z), (1, 0, 0), 0.0075, IRON, segs=5, high=0.7)
    p.frame = old


def grindstone(p):
    L0, far = p.lod == 0, p.lod == 2
    n = (32, 16, 10)[p.lod]
    rad = 0.245
    p.seed("stone")
    old = p.frame
    p.frame = old @ T(WHEEL) @ R(0.12, "X")
    # rings: (radius, x)
    prof = [(0.045, 0.040), (0.120, 0.043), (0.222, 0.045), (0.240, 0.036), (rad, 0.020), (rad - 0.004, 0.0), (rad, -0.020), (0.240, -0.036), (0.222, -0.045), (0.045, -0.040)]
    if not L0:
        prof = [(0.045, 0.042), (0.228, 0.045), (rad, 0.028), (rad, -0.028), (0.228, -0.045), (0.045, -0.042)] if p.lod == 1 else [(0.02, 0.045), (rad, 0.040), (rad, -0.040), (0.02, -0.045)]
    V = []
    for i, (r, x) in enumerate(prof):
        row = []
        for k in range(n):
            a = 2 * PI * k / n
            wear = noisy(math.cos(a) * 1.6, math.sin(a) * 1.6, 7) * 0.007 + (noisy(k * 2.3, i * 1.9, 2) * 0.0035 if L0 else 0)
            q = r + (wear if r > 0.2 else 0)
            row.append((Vector((x + (noisy(k * 1.3, i, 9) * 0.002 if L0 and r > 0.1 else 0), q * math.cos(a), q * math.sin(a))), a, r))
        V.append([(p.bm.verts.new(p.frame @ v), v, a) for v, a, r in row])
    side = lambda v: GRIT.uv(3 + abs(v.z) / 0.262 * (GRIT.long - 6), 3 + abs(v.y) / 0.262 * (GRIT.wide - 6))   # one quarter of the face, mirrored
    for i in range(len(prof) - 1):
        face_on = abs(prof[i][0] - prof[i + 1][0]) > abs(prof[i][1] - prof[i + 1][1]) * 0.8
        for k in range(n):
            j = (k + 1) % n
            q = [V[i][k], V[i + 1][k], V[i + 1][j], V[i][j]]
            if face_on:
                uv = [side(v) for _, v, _ in q]
            else:
                fold = lambda k: abs((k * 8 / n) % 2 - 1)
                e = lambda k, r: GRIT.uv(3 + fold(k) * (GRIT.long - 6), 40 + (r / (len(prof) - 1)) * 60)
                uv = [e(k, i), e(k, i + 1), e(k + 1, i + 1), e(k + 1, i)]
            p.face([a for a, _, _ in q], uv, GRIT.slot, True)
    p.frame = old
    if far:
        p.box(WHEEL - Vector((0.11, 0.012, 0.012)), WHEEL + Vector((0.13, 0.012, 0.012)), IRON)
    # flanges, axle, bearings
    X = lambda x, y=0.0, z=0.0: (x, WHEEL.y + y, WHEEL.z + z)
    if not far:
        p.seed("axle")
        g = 10 if L0 else 6
        for s in (1, -1):
            p.lathe([(0.062, 0.0), (0.060, 0.008), (0.030, 0.013), (0.030, 0.026)] if L0 else [(0.062, 0.0), (0.050, 0.012)], X(WHEEL.x + s * 0.040), (s, 0, 0), RUST, g)
        p.tube([X(0.035), X(0.285)], 0.0135, STEEL, segs=8 if L0 else 4)
    # fork: two flat irons on each side, spread to the sills
    for x in (0.075, 0.212):
        p.seed("fork", round(x, 2))
        if far:
            for s in (1, -1):
                p.bar(X(x, 0, 0.0), (x, WHEEL.y + s * 0.200, 0.07), 0.034, 0.012, FORGED, up=(1, 0, 0))
            continue
        for s in (1, -1):
            ex = 0.0065 * s
            strap(p, [(x + ex, WHEEL.y - s * 0.012, WHEEL.z + 0.030), (x + ex, WHEEL.y + s * 0.195, 0.115), (x + ex, WHEEL.y + s * 0.200, 0.035)], 0.012, 0.036, (1, 0, 0), FORGED,
                  [((x + ex + 0.006, WHEEL.y + s * 0.200, 0.055), (1, 0, 0))])
        strap(p, [(x + 0.016, WHEEL.y - 0.158, 0.285), (x + 0.016, WHEEL.y + 0.158, 0.285)], 0.028, 0.009, (0, 0, 1), RUST, [((x + 0.0205, WHEEL.y + s * 0.142, 0.285), (1, 0, 0)) for s in (1, -1)])
        p.lathe([(0.036, 0.0), (0.034, 0.022), (0.026, 0.027)] if L0 else [(0.036, 0.0), (0.030, 0.026)], X(x - 0.010), (1, 0, 0), SCALE, 10 if L0 else 6)
        p.bolt((x + 0.004, WHEEL.y, WHEEL.z + 0.046), (0, 0, 1), 0.010, STEEL, high=0.6)    # oil cup
    # water trough below the stone
    p.seed("trough")
    y0, y1, zt = WHEEL.y - 0.150, WHEEL.y + 0.150, 0.560
    q = lambda e, z, w: [(0.144 - w, e[0], z), (0.144 + w, e[0], z), (0.144 + w, e[1], z), (0.144 - w, e[1], z)]
    if L0:
        p.loft([q((y0 + 0.045, y1 - 0.045), 0.440, 0.036), q((y0, y1), zt, 0.056)], P_RUST, caps=(True, False))
        p.loft([q((y0 + 0.004, y1 - 0.004), zt, 0.052), q((y0 + 0.035, y1 - 0.035), 0.470, 0.036)], RUST, caps=(False, False))
        p.one(q((y0 + 0.012, y1 - 0.012), 0.532, 0.0475), BLACK)
    elif p.lod == 1:
        p.loft([q((y0 + 0.045, y1 - 0.045), 0.440, 0.036), q((y0, y1), zt, 0.056)], P_RUST, caps=(True, True))
    for s in (1, -1) if L0 else ():
        strap(p, [(0.075, WHEEL.y + s * 0.118, 0.430), (0.224, WHEEL.y + s * 0.118, 0.430)], 0.022, 0.007, (0, 1, 0), IRON)
    # crank, rod, treadle
    a = -0.75
    pin = Vector((0.0, 0.085 * math.sin(-a), 0.085 * -math.cos(a)))
    foot = Vector((0.262, WHEEL.y, 0.142))
    p.seed("crank")
    if not far:
        d = pin.normalized()
        p.bar(Vector(X(0.245)) - d * 0.030, Vector(X(0.245)) + pin + d * 0.018, 0.036, 0.014, IRON, up=(1, 0, 0), w1=0.026, c=0.003 if L0 else 0)
        p.tube([Vector(X(0.245)) + pin, Vector(X(0.292)) + pin], 0.0095, STEEL, segs=6 if L0 else 4)
        p.bolt(Vector(X(0.292)) + pin, (1, 0, 0), 0.016, RUST, segs=6, high=0.5)
    top = Vector(X(0.274)) + pin
    d = (foot - top).normalized()
    p.tube([top + d * 0.012, top.lerp(foot, 0.5), foot], 0.0085, RUST, segs=6 if L0 else 3, caps=(False, False))
    if L0:
        p.lathe([(0.022, -0.009), (0.022, 0.009)], top, (1, 0, 0), RUST, 8, caps=(True, True))
        p.lathe([(0.020, -0.010), (0.020, 0.010)], foot, (0, 1, 0), RUST, 8, caps=(True, True))
    p.seed("treadle")
    h0, h1 = Vector((-0.03, WHEEL.y, 0.060)), Vector((0.335, WHEEL.y, 0.128))
    if far:
        p.bar(h0, h1, 0.22, 0.03, TOP)
    else:
        for i, w in enumerate((0.108, 0.112)):
            y = (-0.057, 0.057)[i]
            p.timber(h0 + Vector((0, y, 0)), h1 + Vector((p.u(-0.012, 0.0), y, 0)), w, 0.028, WOOD, n=4 if L0 else 2, rough=0.003, c=0.006)
        for f in (0.20, 0.86):
            c = h0.lerp(h1, f) + Vector((-0.003, 0, 0.0175))
            strap(p, [c - Vector((0, 0.108, 0)), c + Vector((0, 0.108, 0))], 0.030, 0.007, h1 - h0, IRON, [(c + Vector((0, y, 0.003)), (-0.18, 0, 1)) for y in (-0.085, -0.03, 0.03, 0.085)], r=0.008)
        p.tube([(-0.025, WHEEL.y - 0.20, 0.050), (-0.025, WHEEL.y + 0.20, 0.050)], 0.011, RUST, segs=6 if L0 else 4)
    for s in (1, -1):                                                              # sills
        p.seed("sill", s)
        y = WHEEL.y + s * 0.200
        p.timber((-0.12, y, 0.040), (0.325, y, 0.040), 0.068, 0.080, BOARD, n=5 if L0 else 2, rough=0.005, c=0.010, cap_sw=END) if not far else p.box((-0.12, y - 0.034, 0), (0.325, y + 0.034, 0.08), BOARD, skip="z-")


def vise(p):
    L0, far = p.lod == 0, p.lod == 2
    old = p.frame
    p.frame = old @ T((0.145, 0.565, 0.88)) @ R(math.radians(38))
    p.seed("vise")
    if far:
        p.box((-0.10, -0.045, 0.0), (0.10, 0.045, 0.14), RED)
        p.box((-0.085, -0.065, 0.12), (0.085, 0.065, 0.205), RED)
    else:
        g = 14 if L0 else 8
        p.lathe([(0.092, 0.0), (0.092, 0.014), (0.080, 0.022), (0.058, 0.026), (0.050, 0.052)] if L0 else [(0.092, 0.0), (0.088, 0.018), (0.050, 0.050)], (-0.02, 0, 0.0), (0, 0, 1), RED, g)
        for k in range(4):
            a = PI / 4 + k * PI / 2
            p.bolt((-0.02 + 0.074 * math.cos(a), 0.074 * math.sin(a), 0.019), (0, 0, 1), 0.012, STEEL, segs=6, high=0.8)

        def body(s, x):
            """A cast half: foot on the slide, neck, wide jaw; s: which way its grip looks"""
            c = 0.008
            rows = []
            for z, a, b, y in ((0.046, 0.0, 0.085, 0.040), (0.112, 0.0, 0.080, 0.043), (0.138, 0.0, 0.052, 0.050), (0.158, 0.0, 0.046, 0.066), (0.196, 0.0, 0.046, 0.067), (0.203, 0.004, 0.040, 0.063)):
                u, v = sorted((x + s * a, x + s * b))
                rows.append([(u + c, -y, z), (v - c, -y, z), (v, -y + c, z), (v, y - c, z), (v - c, y, z), (u + c, y, z), (u, y - c, z), (u, -y + c, z)])
            p.loft(rows if L0 else rows[::2] + rows[-1:], RED)
        g0 = 0.037
        body(-1, -g0 - 0.004)
        body(1, g0 + 0.004)
        for s in (1, -1):                                                          # steel jaws with teeth
            x = s * (g0 + 0.002)
            p.box((x - 0.005, -0.069, 0.160), (x + 0.005, 0.069, 0.209), BRIGHT, c=0.002 if L0 else 0, dens=200)
        p.box((-0.150, -0.024, 0.060), (0.075, 0.024, 0.102), IRON, c=0.006 if L0 else 0)            # slide
        p.lathe([(0.030, 0.0), (0.030, 0.012), (0.022, 0.018)] if L0 else [(0.030, 0.0), (0.024, 0.016)], (0.124, 0, 0.080), (1, 0, 0), RUST, 10 if L0 else 6)
        p.tube([(0.120, 0, 0.080), (0.182, 0, 0.080)], 0.0125, STEEL, segs=8 if L0 else 4)
        p.lathe([(0.018, 0.0), (0.021, 0.006), (0.021, 0.026), (0.015, 0.032)] if L0 else [(0.021, 0.0), (0.018, 0.030)], (0.166, 0, 0.080), (1, 0, 0), IRON, 10 if L0 else 5)
        d = Vector((0, math.sin(0.62), math.cos(0.62)))
        c = Vector((0.182, 0, 0.080)) + d * 0.018
        p.tube([c - d * 0.090, c + d * 0.090], 0.0070, IRON, segs=6 if L0 else 3)
        for s in (1, -1) if L0 else ():
            p.lathe([(0.006, -0.010), (0.0125, -0.004), (0.0125, 0.004), (0.006, 0.010)], c + d * s * 0.090, d, IRON, 6, caps=(True, True))
    pick_head(p, "work", T((0, 0, 0.180)) @ R(PI, "X"), 0.112, new=True, point=0.05, blade=0.200)
    p.frame = old


def lantern(p):
    L0, far = p.lod == 0, p.lod == 2
    x, y, z = FLAME
    p.seed("arm")
    za = 1.800
    p.timber((-0.255, y, za), (x + 0.055, y, za), 0.046, 0.050, WOOD, n=5 if L0 else 2, rough=0.004, c=0.007 if not far else 0.001, cap_sw=END)
    p.bar((-0.245, y, za - 0.215), (-0.075, y, za - 0.030), 0.036, 0.030, WOOD, up=(0, 1, 0), c=0.005 if L0 else 0)
    if not far:
        p.box((x + 0.020, y - 0.0265, za - 0.029), (x + 0.046, y + 0.0265, za + 0.029), IRON, dens=200)
        strap(p, [(-0.2445, y, za - 0.30), (-0.2445, y, za + 0.075)], 0.060, 0.008, (0, 1, 0), IRON, [((-0.2405, y + s * 0.0, za + dz), (1, 0, 0)) for s, dz in ((0, 0.052), (0, -0.265))])
    g = 12 if L0 else 8 if p.lod == 1 else 5
    A = lambda dz: (x, y, z + dz)
    # hook and ring
    if L0:
        p.tube([(x, y, za - 0.020), (x, y, za - 0.046), (x + 0.012, y, za - 0.060), (x, y, za - 0.072), (x - 0.012, y, za - 0.062)], 0.0045, STEEL, segs=5)
        n = 12
        p.ring([(x, y + 0.060 * math.cos(2 * PI * k / n), z + 0.118 + (0.058 if math.sin(2 * PI * k / n) > 0 else 0.022) * math.sin(2 * PI * k / n)) for k in range(n)], 0.0040, STEEL, segs=4)
    else:
        p.box((x - 0.004, y - 0.004, z + 0.10), (x + 0.004, y + 0.004, za - 0.02), STEEL, skip="z- z+")
    # hood with chimney, glass, tank
    p.seed("lantern")
    p.lathe([(0.052, 0.052), (0.080, 0.058), (0.082, 0.064), (0.046, 0.088), (0.030, 0.094), (0.030, 0.112), (0.039, 0.115), (0.034, 0.124), (0.012, 0.133)] if L0 else [(0.080, 0.055), (0.040, 0.090), (0.034, 0.124)], A(0), (0, 0, 1), RUST, g, caps=(True, True))
    p.loft([[(x + r * math.cos(2 * PI * k / g), y + r * math.sin(2 * PI * k / g), z + h) for k in range(g)] for r, h in
            ([(0.030, -0.056), (0.043, -0.036), (0.050, -0.008), (0.047, 0.022), (0.036, 0.046), (0.033, 0.056)] if L0 else [(0.036, -0.056), (0.050, -0.006), (0.034, 0.056)])], [WHITE_HOT], round_=True, caps=(False, False))
    p.lathe([(0.052, -0.118), (0.062, -0.112), (0.064, -0.084), (0.056, -0.072), (0.040, -0.066), (0.040, -0.054), (0.030, -0.052)] if L0 else [(0.060, -0.118), (0.062, -0.080), (0.036, -0.054)], A(0), (0, 0, 1), RUST, g, caps=(True, True))
    if L0:
        for k in range(4):                                                         # wires of the cage
            a = PI / 4 + k * PI / 2
            c, s = math.cos(a), math.sin(a)
            p.tube([(x + r * c, y + r * s, z + h) for r, h in ((0.055, -0.080), (0.063, -0.030), (0.063, 0.020), (0.064, 0.060))], 0.0030, STEEL, segs=4, caps=(False, False))
        n = 16
        p.ring([(x + 0.0635 * math.cos(2 * PI * k / n), y + 0.0635 * math.sin(2 * PI * k / n), z - 0.006) for k in range(n)], 0.0026, STEEL, segs=3)
        p.tube([(x + 0.058, y, z - 0.094), (x + 0.082, y, z - 0.094)], 0.004, STEEL, segs=5)
        p.lathe([(0.011, 0.0), (0.011, 0.007)], (x + 0.080, y, z - 0.094), (1, 0, 0), RUST, 8, caps=(True, True))


def tools(p):
    """Hammer, tongs, file on the board"""
    if p.lod == 2:
        p.box((-0.242, 0.440, 1.43), (-0.220, 0.470, 1.73), WOOD, skip="x-")
        p.box((-0.245, 0.385, 1.70), (-0.200, 0.525, 1.75), IRON, skip="x-")
        p.box((-0.242, 0.590, 1.36), (-0.225, 0.640, 1.74), IRON, skip="x-")
        p.box((-0.242, 0.728, 1.40), (-0.228, 0.758, 1.72), P_STEEL, skip="x-")
        return
    L0 = p.lod == 0
    X = -0.222
    # hammer
    p.seed("hammer")
    old = p.frame
    p.frame = old @ T((X, 0.455, 1.715)) @ R(0.05, "X")
    oval = lambda z, a, b, n=8: [(a * math.cos(2 * PI * k / n), b * math.sin(2 * PI * k / n), z) for k in range(n)]
    p.loft([oval(*q) for q in ((-0.330, 0.012, 0.016), (-0.315, 0.015, 0.020), (-0.24, 0.013, 0.017), (-0.10, 0.010, 0.012), (0.0, 0.011, 0.014), (0.042, 0.011, 0.014))[:: 1 if L0 else 2]], WOOD, round_=True, cap_sw=END)
    sq = lambda y, a, c: [(-a + c, y, a), (a - c, y, a), (a, y, a - c), (a, y, -a + c), (a - c, y, -a), (-a + c, y, -a), (-a, y, -a + c), (-a, y, a - c)]
    p.loft([sq(*q) for q in ((-0.074, 0.021, 0.007), (-0.068, 0.025, 0.008), (-0.044, 0.025, 0.008), (-0.034, 0.018, 0.006), (-0.022, 0.024, 0.005), (0.024, 0.024, 0.005))], FORGED, caps=(True, True))
    p.loft([[(-a, y, b), (a, y, b), (a, y, -b), (-a, y, -b)] for y, a, b in ((0.024, 0.021, 0.021), (0.085, 0.020, 0.005))], FORGED)
    p.frame = old
    for y in (0.424, 0.486):
        p.tube([(-0.252, y, 1.684), (-0.196, y, 1.688)], 0.0045, STEEL, segs=5 if L0 else 3)
        p.bolt((-0.197, y, 1.688), (1, 0, 0), 0.009, RUST, segs=6, high=0.4)
    # tongs
    p.seed("tongs")
    X = -0.236
    for s in (1, -1):
        dx = 0.006 * s
        pts = [(X + dx, 0.615 + s * u, v) for u, v in ((0.032, 1.745), (0.036, 1.70), (0.026, 1.60), (0.0, 1.492), (-0.024, 1.462), (-0.027, 1.425), (-0.008, 1.385))]
        strap(p, pts if L0 else pts[::2], 0.011, 0.015, (1, 0, 0), IRON if s > 0 else RUST)
    p.lathe([(0.014, 0.0), (0.012, 0.010)], (X + 0.010, 0.615, 1.492), (1, 0, 0), STEEL, 8 if L0 else 5)
    for y in (0.590, 0.640):
        p.tube([(-0.252, y, 1.718 if False else 1.688), (-0.212, y, 1.692)], 0.0045, STEEL, segs=5 if L0 else 3)
    # file
    p.seed("file")
    old = p.frame
    p.frame = old @ T((-0.234, 0.742, 1.735)) @ R(-0.04, "X")
    fl = lambda z, y, x: [(-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    p.loft([fl(-0.355, 0.009, 0.003), fl(-0.300, 0.014, 0.005), fl(-0.115, 0.015, 0.006), fl(-0.100, 0.006, 0.004)], P_STEEL)
    p.loft([oval(*q) for q in ((-0.112, 0.009, 0.010), (-0.098, 0.012, 0.014), (-0.045, 0.011, 0.012), (-0.012, 0.014, 0.017), (0.006, 0.010, 0.012))[:: 1 if L0 else 2]], WOOD, round_=True)
    p.lathe([(0.0115, 0.0), (0.0115, 0.014)], (0, 0, -0.116), (0, 0, 1), RUST, 8 if L0 else 5, caps=(True, True))
    p.frame = old
    p.ring([(-0.234, 0.742 + 0.012 * math.cos(2 * PI * k / 8), 1.752 + 0.014 * math.sin(2 * PI * k / 8)) for k in range(8)], 0.0025, RUST, segs=3) if L0 else None
    p.tube([(-0.252, 0.742, 1.762), (-0.216, 0.742, 1.765)], 0.0045, STEEL, segs=5 if L0 else 3)


def litter(p):
    """What lies on the top and on the shelf"""
    lod, L0 = p.lod, p.lod == 0
    Z = 0.881
    # whetstone in its tray
    p.seed("whet")
    m = T((0.185, -0.075, Z)) @ R(0.22)
    p.box((-0.042, -0.125, 0.0), (0.042, 0.125, 0.026), WOOD, c=0.005 if L0 else 0, skip="z-", m=m)
    old = p.frame
    p.frame = old @ m
    c = 0.004
    ring = lambda y, z1: [(-0.030, y, 0.024), (0.030, y, 0.024), (0.030, y, z1 - c), (0.030 - c, y, z1), (-0.030 + c, y, z1), (-0.030, y, z1 - c)][::-1]
    p.loft([ring(-0.105, 0.052), ring(-0.05, 0.048), ring(0.03, 0.046), ring(0.105, 0.052)] if L0 else [ring(-0.105, 0.052), ring(0.105, 0.052)], [GRIT2], skip=(5,), dens=250)
    p.frame = old
    if lod == 2:
        p.box((-0.20, -0.25, 0.25), (0.10, 0.40, 0.33), WOOD, skip="z-")
        p.box((-0.12, 0.47, 0.25), (0.10, 0.69, 0.47), FORGED, skip="z-")
        return
    p.tiny = True
    # offcuts: trimmed corners of the blades
    cuts = [((0.262, 0.190), 0.5, [(0, 0), (0.105, 0.010), (0.020, 0.062)], 0.0), ((0.170, 0.262), 2.4, [(0, 0), (0.085, 0.0), (0.070, 0.028), (0.010, 0.040)], 0.0),
            ((0.236, 0.215), 1.5, [(0, 0), (0.070, 0.008), (0.012, 0.045)], 0.009), ((-0.010, 0.205), 0.2, [(0, 0), (0.120, 0.0), (0.112, 0.045), (0.006, 0.050)], 0.0),
            ((0.050, 0.222), 0.9, [(0, 0), (0.080, 0.0), (0.020, 0.050)], 0.008)]
    for i, (at, a, q, h) in enumerate(cuts if L0 else cuts[::2]):
        p.seed("cut", i)
        old = p.frame
        p.frame = old @ T((at[0], at[1], Z + h)) @ R(a) @ R(0.09 if h else 0.0, "X")
        p.loft([[(x, y, 0) for x, y in q], [(x, y, 0.008) for x, y in q]], [IRON, BRIGHT, RUST][i % 3], caps=(False, True))
        p.frame = old
    # bars of new iron at the back
    for i, (y0, y1, x, w, z) in enumerate(((-0.12, 0.40, -0.165, 0.040, 0.0), (-0.06, 0.36, -0.120, 0.034, 0.0), (-0.02, 0.43, -0.146, 0.036, 0.0125))):
        p.seed("bar", i)
        p.bar((x, y0, Z + 0.006 + z), (x + 0.012 * (i - 1), y1, Z + 0.006 + z), w, 0.012, (RUST, IRON, P_STEEL)[i])
    # tin of nails
    p.seed("tin")
    x, y, g = -0.115, -0.235, 12 if L0 else 7
    p.lathe([(0.045, 0.0), (0.046, 0.005), (0.044, 0.010), (0.044, 0.072), (0.047, 0.076)] if L0 else [(0.045, 0.0), (0.046, 0.076)], (x, y, Z), (0, 0, 1), P_RUST, g, caps=(False, not L0), dens=200)
    if L0:
        c = lambda r, h: [(x + r * math.cos(2 * PI * k / g), y + r * math.sin(2 * PI * k / g), Z + h) for k in range(g)]
        p.loft([c(0.045, 0.076), c(0.040, 0.040)], RUST, caps=(False, True))
    nail = lambda a, d, n=0.060: (p.tube([a, Vector(a) + Vector(d).normalized() * n], 0.0028, STEEL, segs=4, caps=(False, False), r1=0.0022), p.lathe([(0.007, -0.0015), (0.007, 0.002)], a, d, RUST, 6, caps=(True, True)))
    if L0:
        for i, (dx, dy, dz) in enumerate(((0.5, 0.2, 1.0), (-0.5, 0.3, 1.0), (0.1, -0.55, 1.0), (0.2, 0.6, 1.0))):
            d = Vector((dx, dy, dz)).normalized()
            nail(Vector((x, y, Z + 0.045)) + d * 0.062, -d, 0.058)
        for x_, y_, a in ((0.270, 0.065, 0.4), (0.235, 0.085, 2.0), (0.295, 0.120, 1.2), (0.055, 0.085, 2.9), (0.205, 0.120, 0.1)):
            nail(Vector((x_, y_, Z + 0.006)), (math.cos(a), math.sin(a), -0.06))
    # chips of stone round the wheel and the whetstone
    chips = ((0.300, -0.290, 0.017), (0.262, -0.262, 0.010), (0.045, -0.285, 0.020), (0.085, -0.255, 0.012), (0.285, -0.215, 0.008), (0.020, -0.225, 0.009), (0.105, -0.215, 0.007), (0.110, 0.060, 0.008), (0.300, 0.010, 0.009), (-0.02, 0.180, 0.012), (0.010, 0.215, 0.008))
    for i, (x, y, r) in enumerate(chips if L0 else chips[:3]):
        p.seed("chip", i)
        k5 = lambda f, z: [(x + r * f * math.cos(2 * PI * k / 5 + i) * p.u(0.75, 1.2), y + r * f * math.sin(2 * PI * k / 5 + i) * p.u(0.75, 1.2), Z + z) for k in range(5)]
        p.loft([k5(1.0, -0.001), k5(0.6, r * p.u(0.7, 1.0))], DULL, caps=(False, True))
    p.tiny = False
    # shelf: new handles, a bucket of scrap
    S0 = 0.252
    for i, (x, z, dy) in enumerate(((-0.150, 0.0, 0.0), (-0.098, 0.0, 0.03), (-0.044, 0.0, -0.02), (0.014, 0.0, 0.015), (-0.122, 0.043, 0.02), (-0.066, 0.044, -0.01))):
        p.seed("handle", i)
        a, b = p.u(0.017, 0.019), p.u(0.021, 0.024)
        s = lambda y, k: [(x + (y - 0.05) * 0.03 * (i % 3 - 1) + a * k * math.cos(2 * PI * j / 8), y + dy, S0 + 0.023 + z + b * k * math.sin(2 * PI * j / 8)) for j in range(8)][::-1]
        ys = ((-0.26, 0.85), (-0.24, 1.0), (0.0, 0.85), (0.25, 0.95), (0.36, 1.12), (0.375, 1.0))
        p.loft([s(*q) for q in (ys if L0 else ys[1::3])], PALE, round_=True, cap_sw=END)
    p.seed("bucket")
    x, y, g = -0.015, 0.575, 16 if L0 else 8
    p.lathe([(0.092, 0.0), (0.094, 0.012), (0.090, 0.016), (0.112, 0.180), (0.117, 0.186), (0.119, 0.200)] if L0 else [(0.092, 0.0), (0.118, 0.200)], (x, y, S0), (0, 0, 1), FORGED, g, caps=(False, not L0), dens=170)
    if L0:
        c = lambda r, h: [(x + r * math.cos(2 * PI * k / g), y + r * math.sin(2 * PI * k / g), S0 + h) for k in range(g)]
        p.loft([c(0.115, 0.199), c(0.100, 0.140)], RUST, caps=(False, True))
        for s in (1, -1):
            p.lathe([(0.012, 0.0), (0.010, 0.006)], (x, y + s * 0.113, S0 + 0.176), (0, s, 0), RUST, 6)
        p.tube([(x + 0.045 * math.sin(k * PI / 8), y - 0.120 * math.cos(k * PI / 8), S0 + 0.176 + 0.085 * math.sin(k * PI / 8)) for k in range(9)], 0.0042, STEEL, segs=4)
        for i, (dx, dy, a, b) in enumerate(((0.02, 0.03, 0.4, 0.5), (-0.03, -0.02, 1.7, -0.45), (0.03, -0.04, 2.6, 0.6))):
            p.box((-0.022, -0.004, -0.02), (0.022, 0.004, 0.115), (IRON, BRIGHT, RUST)[i], m=T((x + dx, y + dy, S0 + 0.135)) @ R(a) @ R(b, "X"))


class Bench(Kit):
    def loft(self, rings, sw, *at, **k):
        """Hewn wood gets lighter wood on its four broken edges"""
        metal = {id(STEEL): 1.0, id(FORGED): 0.60, id(SCALE): 0.66, id(DULL): 0.62}.get(id(sw))
        with Tone(self, metal or getattr(self, "tone", None)):
            V = super().loft(rings, sw, *at, **k)
        if not self.lod and getattr(self, "worn", None):
            slot, last = self.slot(self.worn[0].slot), len(V) - 1
            for e in (1, 3, 5, 7):
                w = self.rng.choice(self.worn)
                q = self.u(0, w.wide - 6)
                for i in range(last):
                    f = self.bm.faces.get((V[i][e], V[i][(e + 1) % 8], V[i + 1][(e + 1) % 8], V[i + 1][e]))
                    f.material_index = slot
                    for l in f.loops:
                        row = i if l.vert in V[i] else i + 1
                        wear = max(0.40, min(0.92, 0.66 + 0.40 * noisy(row * 0.9, e * 3.7, q)))
                        l[self.col] = (wear, wear * 0.97, wear * 0.92, 1)
                        l[self.uv].uv = w.uv(1 + (w.long - 2) * row / last, q + (5 if l.vert in (V[i][e], V[i + 1][e]) else 0))
        return V

    def timber(self, a, b, w, h, sw, **k):
        self.worn = WORN_DARK if sw is BOARD else WORN
        with self.aged(sw):
            super().timber(a, b, w, h, sw, **k)
        self.worn = None

    def fine(self, x, eps):
        """Cuts the long front faces of the last timber small, so that the shade of what hangs before them can be seen"""
        self.bm.faces.ensure_lookup_table()
        self.bm.normal_update()
        self.worn = WORN_DARK                                                      # the warm tone of old wood
        for f in [f for f in self.bm.faces[-90:] if f.normal.x > 0.95 and len(f.verts) == 4 and f.calc_area() > 0.02 and abs(f.calc_center_median().x - x) < eps]:
            ls = list(f.loops)
            k = max(range(4), key=lambda i: ls[i].vert.co.z - ls[i].vert.co.y * 0.5)
            ls = ls[k:] + ls[:k]                                                   # upper left, round
            P, Q, C0 = [l.vert.co.copy() for l in ls], [l[self.uv].uv.copy() for l in ls], ls[0][self.col][0]
            nu, nv = (4, 3) if abs(P[1].y - P[0].y) > abs(P[1].z - P[0].z) else (3, 4)
            at = lambda q, u, v: (q[0] * (1 - u) + q[1] * u) * (1 - v) + (q[3] * (1 - u) + q[2] * u) * v
            g = [[self.bm.verts.new(at(P, i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
            slot = self.slots[f.material_index]
            for i in range(nu):
                for j in range(nv):
                    ij = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                    with Tone(self, C0):
                        self.face([g[a][b] for a, b in ij], [at(Q, a / nu, b / nv) for a, b in ij], slot)
            self.bm.faces.remove(f)
        self.worn = None

    def aged(self, sw):
        """Every piece of old wood is dark in its own way"""
        r = noisy(len(self.bm.faces) * 0.37, 5.1, self.base) + 0.5
        return Tone(self, 0.40 + 0.16 * r if sw is BOARD else 0.52 + 0.20 * r)

    def face(self, vs, uvs, slot, smooth=False, col=(1, 1, 1, 1)):
        t = getattr(self, "tone", None) or {TIM: 0.72, FUR: 0.60, GLOW: 1.0}[slot]
        warm = (1.0, 0.92, 0.80) if getattr(self, "worn", None) else (1.0, 1.0, 1.0)
        f = super().face(vs, uvs, slot, smooth, (t * warm[0], t * warm[1], t * warm[2], 1))
        if getattr(self, "tiny", False):
            self.small.add(f)
        return f

    def save(self, *a, **k):
        self.shade()
        super().save(*a, **k)

    def shade(self, rays=56, far=0.34):
        """Corners that see little of the room get darker"""
        bm = self.bm
        bm.normal_update()
        bm.verts.index_update()
        every = BVHTree.FromBMesh(bm)                                              # nails and chips throw no shade on the planks, whose corners are far apart
        large = BVHTree.FromPolygons([v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces if f not in self.small])
        dirs = []
        for i in range(rays):
            r, f = math.sqrt((i + 0.5) / rays), i * 2.399963
            dirs.append((r * math.cos(f), r * math.sin(f), math.sqrt(1 - r * r)))
        glow, seen = self.slot(GLOW), {}
        for f in bm.faces:
            if f.material_index == glow:
                continue
            mid, tree = f.calc_center_median(), every if f in self.small else large
            for l in f.loops:
                n = (l.vert.normal + f.normal).normalized() if f.smooth else f.normal
                key = (l.vert.index, tuple(round(x, 2) for x in n), 0 if f.smooth else f.index)
                if key not in seen or l.vert.index < 0:
                    u = n.orthogonal().normalized()
                    v = n.cross(u)
                    o = l.vert.co.lerp(mid, 0.06) + f.normal * 0.0025
                    hit = 0.0
                    for x, y, z in dirs:
                        d = u * x + v * y + n * z
                        q = tree.ray_cast(o, d, far)[3]
                        if d.z < -0.01 and o.z / -d.z < (q if q is not None else far):
                            q = max(0.0, o.z / -d.z)
                        if q is not None:
                            hit += (1 - q / far) ** 0.7
                    seen[key] = 1.0 - hit / rays
                k = 0.26 + 0.74 * seen[key] ** 1.35
                c = l[self.col]
                l[self.col] = (c[0] * k, c[1] * k, c[2] * k, 1)


class Tone:
    def __init__(self, p, t):
        self.p, self.t = p, t

    def __enter__(self):
        self.old, self.p.tone = getattr(self.p, "tone", None), self.t

    def __exit__(self, *a):
        self.p.tone = self.old


def bench(lod=0):
    p = Bench("SM_PickBench", lod, 72)
    p.small = set()
    L0, far = lod == 0, lod == 2
    beam = lambda key, a, b, w, h, sw, n=5, rough=0.006, c=0.010, up=(0, 0, 1), torn=(0.0, 0.0): (p.seed(key), p.timber(a, b, w, h, sw, n=n if L0 else 3 if lod == 1 and n > 5 else 2, rough=rough if L0 else rough * 0.4, c=c if L0 else c * 0.8, up=up,
                                                                                                 torn=torn if L0 else (0, 0), cap_sw=END) if not far else p.bar(a, b, w, h, sw, up=up, cap_sw=END))
    if far:
        plain = beam

        def beam(key, a, b, w, h, sw, **k):
            with p.aged(sw):
                plain(key, a, b, w, h, sw, **k)
    # top: three planks; the two at the front end before the wheel
    for i, (x0, x1, y0, y1) in enumerate(((-0.246, -0.058, -0.845, 0.850), (-0.052, 0.132, -0.338, 0.835), (0.139, EDGE, -0.325, 0.848))):
        dz = (0.0, -0.003, 0.001)[i]
        beam("top%d" % i, ((x0 + x1) / 2, y0, 0.846 + dz), ((x0 + x1) / 2, y1, 0.846 + dz), x1 - x0, 0.068, (BOARD, TOP, TOP)[i], n=9, rough=0.004, c=0.011)
    # legs; the outer back ones run up and carry the board
    beam("postL", (-0.306, -0.790, 0.0), (-0.306, -0.790, 1.895), 0.076, 0.082, BOARD, n=7, up=(0, 1, 0), c=0.012)
    beam("postR", (-0.306, 0.790, 0.0), (-0.306, 0.785, 1.862), 0.076, 0.082, BOARD, n=7, up=(0, 1, 0), c=0.012)
    beam("legM", (-0.225, -0.275, 0.0), (-0.225, -0.275, 0.812), 0.088, 0.088, BOARD, up=(0, 1, 0))
    beam("legR", (0.262, 0.765, 0.0), (0.262, 0.765, 0.812), 0.100, 0.098, BOARD, up=(0, 1, 0), rough=0.010, n=7)
    beam("legL", (0.262, -0.270, 0.0), (0.262, -0.270, 0.812), 0.100, 0.098, BOARD, up=(0, 1, 0), rough=0.010, n=7)
    for y, x0 in ((0.765, -0.30), (-0.270, -0.27)):
        beam("rail%.1f" % y, (x0, y + 0.012, 0.185), (0.300, y + 0.012, 0.185), 0.060, 0.078, BOARD)
        beam("head%.1f" % y, (x0, y + 0.012, 0.772), (0.212, y + 0.012, 0.772), 0.066, 0.076, BOARD)
    beam("apron", (0.270, -0.218, 0.756), (0.270, 0.713, 0.756), 0.052, 0.110, WOOD, n=7, rough=0.009)
    beam("back", (-0.250, -0.750, 0.765), (-0.250, 0.750, 0.765), 0.050, 0.090, BOARD, n=4)
    if not far:
        for y, s in ((0.705, -1), (-0.210, 1)):
            beam("brace%d" % s, (0.272, y, 0.500), (0.272, y + s * 0.215, 0.715), 0.044, 0.056, WOOD, n=3, up=(1, 0, 0), c=0.007)
    # shelf
    for i, (x0, x1) in enumerate(((-0.262, -0.098), (-0.090, 0.082), (0.090, 0.252))):
        beam("shelf%d" % i, ((x0 + x1) / 2, -0.325 + 0.02 * (i % 2), 0.238), ((x0 + x1) / 2, 0.822 - 0.015 * i, 0.238), x1 - x0, 0.028, BOARD, n=6, rough=0.0035, c=0.006)
    # board
    z = 0.888
    for i in range(5):
        h = (0.182, 0.170, 0.186, 0.176, 0.190)[i]
        y0, y1 = (-0.842, -0.850, -0.836, -0.848, -0.840)[i], (0.848, 0.822, 0.846, 0.832, 0.848)[i]
        beam("board%d" % i, (-0.264, y0, z + h / 2), (-0.264, y1, z + h / 2 + (0.0, 0.003, -0.002, 0.002, -0.003)[i]), h - 0.007, 0.027, BOARD, n=8, rough=0.0035, c=0.006, up=(1, 0, 0),
             torn=((0, 0), (0, 0.030), (0, 0), (0.026, 0), (0, 0))[i])
        if L0:
            p.fine(-0.2502, 0.012)
        if not far:
            for y in (-0.79, 0.788):
                for dz in (0.045, h - 0.050):
                    p.bolt((-0.2505, y + p.u(-0.012, 0.012), z + dz), (1, 0, 0), 0.0105, RUST, segs=5, high=0.5)
        z += h
    # iron on the wood
    if not far:
        for y in (-0.285, 0.330, 0.795):
            p.seed("strap", y)
            f = EDGE + 0.004
            strap(p, [(-0.235, y, 0.8835), (f - 0.004, y, 0.8845), (f, y, 0.880), (f, y, 0.795)], 0.046, 0.007, (0, 1, 0), IRON,
                  [((x, y + p.u(-0.006, 0.006), 0.887), (0, 0, 1)) for x in (-0.195, -0.095, 0.085, 0.185, 0.290)] + [((f + 0.003, y, 0.838), (1, 0, 0))], r=0.0115)
        for key, x, y, a, b in (("legR", 0.262, 0.765, 0.052, 0.051), ("legL", 0.262, -0.270, 0.052, 0.051)):
            p.seed("shoe", key)
            for z0, z1 in ((0.0, 0.085), (0.592, 0.628)):
                g = 0.0035
                p.box((x - a - g, y - b - g, z0 + 0.001), (x + a + g, y + b + g, z1), IRON if z0 else RUST, skip="z-" if not z0 else "", dens=200, c=0.006 if L0 else 0)
            for q in (-0.024, 0.024):
                p.bolt((x + a + g, y + q, 0.045), (1, 0, 0), 0.010, IRON, high=0.6)
                p.bolt((x + a + g, y + q, 0.610), (1, 0, 0), 0.010, STEEL, high=0.6)
            p.bolt((x + 0.050, y, 0.185), (1, 0, 0), 0.019, RUST, segs=6, high=0.55)
        for y in (-0.10, 0.24, 0.58):
            p.bolt((0.2965, y, 0.756), (1, 0, 0), 0.0145, RUST, segs=6, high=0.5)
        for y in (-0.79, 0.787):                                                   # caps of the posts
            zt = 1.897 if y < 0 else 1.864
            p.box((-0.349, y - 0.045, zt - 0.045), (-0.270, y + 0.045, zt), IRON, c=0.006 if L0 else 0)
    # the same head three times, wider and wider
    for key, y, hw, z, n in (("a", -0.415, 0.030, 1.505, 0), ("b", -0.165, 0.072, 1.500, 1), ("c", 0.175, 0.152, 1.505, 2)):
        pick_head(p, key, T((-0.212, y, z)) @ R({"a": 0.03, "b": -0.025, "c": 0.015}[key], "X"), hw, straps=n)
        if not far:
            for s in (1, -1):                                                      # hooks it hangs on
                p.seed("hook", key, s)
                v = y + s * 0.036
                p.tube([(-0.252, v, z - 0.066), (-0.176, v, z - 0.066), (-0.166, v, z - 0.056), (-0.166, v, z - 0.034)] if L0 else [(-0.252, v, z - 0.066), (-0.166, v, z - 0.060)], 0.0060, STEEL, segs=6 if L0 else 3)
    grindstone(p)
    vise(p)
    lantern(p)
    tools(p)
    litter(p)
    p.out((12000, 5000, 1500)[lod], (("34", (1.0, -0.85, 0.42), (0, 0, 0.93), 1.05), ("front", (1.0, 0.0, 0.12), (0, 0, 0.95), 1.02), ("board", (1.0, 0.25, 0.1), (-0.2, 0.1, 1.45), 0.62), ("top", (0.9, 0.45, 0.8), (0.1, 0.25, 0.95), 0.55),
                                     ("wheel", (1.0, -0.6, 0.35), (0.14, -0.6, 0.55), 0.55), ("right", (0.7, 1.0, 0.35), (0, 0, 0.93), 1.05)))


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for l_ in range(3):
        bench(l_)
    print("[G72] flame, Unreal cm: %.1f %.1f %.1f" % (FLAME.x * 100, -FLAME.y * 100, FLAME.z * 100))
