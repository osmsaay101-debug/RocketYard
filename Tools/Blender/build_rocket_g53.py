"""
G-53: the escape rocket, put together from junk. A skeleton of mine rails, pipes and timber stands there from the first day; the
twelve bought parts and up to eight loose chairs are separate models that go onto it.

  blender -b -P build_rocket_g53.py -- pics=s00,s12,cabin size=0.6 spp=24     (pictures: Tools/Blender/Work/rocket_g53 or out=<dir>)

Models only the shapes and their worn paint so far; baking and export come once the look is approved.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_dorm_kitchen_g27 import cracks
from rocket_kit_g53 import *

ARG = dict(x.split("=", 1) for x in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []) if "=" in x)
OUT = ARG.get("out", os.path.join(os.path.dirname(os.path.abspath(__file__)), "Work", "rocket_g53"))
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
G = {}
GAME = "bake" in ARG  # bake=frame|floor|pad|lamp|wood0..school1|p01..p12|p06d|p11g|p12b: the version for Unreal instead of pictures
Part.lite = 0 if not GAME else 2 if ARG["bake"][:2] in ("p0", "p1") else 1

# ---- the outline ------------------------------------------------------------------------------------------------------------
RB, ZB, ZD, ZM, ZT, ZN = 1.85, 0.95, 2.05, 3.42, 4.75, 8.9
DOOR = -PI / 2
LON = [DOOR + PI / 8 + k * PI / 4 for k in range(8)]  # the eight uprights; bay k lies between upright k-1 and k, bay 0 is the door
BAY = [DOOR + k * PI / 4 for k in range(8)]
TANK = [0.0, PI / 2, PI]
LEG = [PI / 4 + k * PI / 2 for k in range(4)]


def rad(z):
    if z <= ZT:
        return RB + (0.08 * (ZD - z) / (ZD - ZB) if z < ZD else 0.0)
    return RB * math.sqrt(max(0.0004, 1 - ((z - ZT) / (ZN - ZT)) ** 1.35))


def lean(z):  # nobody owned a spirit level
    t = max(0.0, z - ZD)
    return Vector((0.045 * math.sin(t * 0.75), 0.03 * math.sin(t * 0.9 + 0.6) - 0.017, 0))


def P(a, z, o=0.0):
    r = rad(z) + o
    return Vector((r * math.cos(a), r * math.sin(a), z)) + lean(z)


def N(a, z=0.0):
    n = Vector((math.cos(a), math.sin(a), 0))
    if z > ZT:
        n.z = -(rad(z + 0.02) - rad(z - 0.02)) / 0.04
    return n.normalized()


def side(a):
    return Vector((-math.sin(a), math.cos(a), 0))


def reg(name, part):
    if GAME:
        return G.setdefault(name, []).append(part)
    G.setdefault(name, []).append(part.done())


# ---- skins ------------------------------------------------------------------------------------------------------------------
def panel(a, a0, a1, z0, z1, mat, o=0.03, corr=None, dent=0.014, curl=0.02, rag=0.010, nu=None, nv=None, th=0.004, nails=0.17, hole=None, tilt=0.0, drum=False, seam=None, window=None):
    """A sheet bent round the rocket. corr: 'v' upright waves, 'h' lying waves; rag: how crooked it was cut; tilt: radians of lean."""
    sd = a.u(0, 99)
    w, h = (a1 - a0) * rad((z0 + z1) / 2), z1 - z0
    grid = (nu, nv)
    nu = nu or (max(8, round(w / 0.076 * 4)) if corr == "v" else max(6, round(w / 0.13)))
    nv = nv or (max(8, round(h / 0.076 * 4)) if corr == "h" else max(5, round(h / 0.13)))
    if drum:
        nv = max(nv, 18)
    if window:  # a round hole: the points next to its edge are moved onto it
        cu, cv, wr = window

        def hole(u, v):
            return math.hypot((u - cu) * w, (v - cv) * h) < wr

    def fn(u, v, lift=0.0):
        if window:
            d = math.hypot((u - cu) * w, (v - cv) * h)
            if abs(d - wr) < 0.036:
                u, v = cu + (u - cu) * wr / d, cv + (v - cv) * wr / d
        eu, ev = noise.noise((sd, v * 4.1, 3)) * (2 * u - 1), noise.noise((u * 4.7, sd, 5)) * (2 * v - 1)
        z = z0 + h * v + rag * 1.6 * ev + tilt * (u - 0.5) * w
        aa = a0 + (a1 - a0) * u + (rag * 1.6 * eu - tilt * (v - 0.5) * h) / rad(z0)
        q = o + lift + dent * noise.noise((u * w * 1.7 + sd, v * h * 1.7, 1)) * 1.6 - dent * 2.2 * max(0, noise.noise((u * w * 1.1, v * h * 1.1 + sd, 9)) - 0.25)
        if corr == "v":
            q += 0.0085 * math.sin(TAU * u * w / 0.076)
        elif corr == "h":
            q += 0.0085 * math.sin(TAU * v * h / 0.076)
        if drum:
            for c in (0.31, 0.66):
                q += 0.016 * math.exp(-((v - c) * h / 0.018) ** 2)
        c = abs(2 * u - 1) ** 7 * abs(2 * v - 1) ** 5
        q += curl * c * (0.3 + 1.4 * abs(noise.noise((sd + (u > 0.5), (v > 0.5) * 3.3, 7))))
        return P(aa, z, q)
    if a.lite > 1:  # the waves need two points each, the dents one every 12 cm
        def cut(size, waves, k, mid=None):
            if mid is not None:  # finer round the window
                n, m = [max(1, round((x - wr - 0.045) / 0.16)) for x in (mid * size, (1 - mid) * size)]
                p, q = mid - (wr + 0.045) / size, mid + (wr + 0.045) / size
                return [p * i / n for i in range(n)] + [p + (q - p) * i / 10 for i in range(10)] + [q + (1 - q) * i / m for i in range(m + 1)]
            if waves:
                return [0.0] + [(0.019 + 0.038 * i) / size for i in range(int((size - 0.019) / 0.038) + 1) if (0.019 + 0.038 * i) / size < 0.985] + [1.0]
            k = k or max(4, round(size / (0.22 if corr else 0.12)))
            return [i / k for i in range(k + 1)]
        us, vs = cut(w, corr == "v", nu if grid[0] else None, window and cu), cut(h, corr == "h", nv if grid[1] else None, window and cv)
        if drum:
            vs = sorted([v for v in vs if min(abs(v - c) for c in (0.31, 0.66)) * h > 0.05] + [c + s * 0.028 / h for c in (0.31, 0.66) for s in (-1, 0, 1)])
        a.sheet(fn, us, vs, mat, hole)
    else:
        a.shell(fn, nu, nv, th, mat, hole=hole)
    if nails:
        k, m = max(2, round(w / nails)), max(2, round(h / nails))
        for u, v in [(i / k, e) for i in range(k + 1) for e in (0.03, 0.97)] + [(e, j / m) for j in range(1, m) for e in (0.025, 0.975)]:
            u = min(max(u, 0.03), 0.97)
            if a.rng.random() < 0.9 and not (hole and hole(u, v)):
                an = a0 + (a1 - a0) * u
                a.nail(fn(u, v, th * 0.5 + (0.006 if corr else 0.001)), N(an, z0 + h * v), r=0.0135)
    if seam:
        for e in seam:
            pts = [fn(t / 9, e == "t", 0.003) for t in range(10)] if e in "tb" else [fn(e == "r", t / 9, 0.003) for t in range(10)]
            a.weld(pts, 0.009)
    return fn


def boards(a, a0, a1, z0, z1, o=0.02, mats=("wood_grey", "wood_weathered", "wood_dark"), n=None, battens=True):
    n = n or max(3, round((a1 - a0) * rad(z0) / 0.16))
    w = (a1 - a0) / n
    for i in range(n):
        an = a0 + w * (i + 0.5)
        b, t = a.u(0, 0.10), a.u(0, 0.09)
        c = (P(an, z0 + b, o) + P(an, z1 - t, o)) / 2
        a.box((0.024, w * rad(z0) - a.u(0.004, 0.018), z1 - z0 - b - t), c, a.rng.choice(mats), rot=(0, 0, an), bevel=0.004, warp=0.006, cuts=4)
        for z in (z0 + 0.22, z1 - 0.22):
            for s in (-1, 1):
                a.nail(P(an, z + a.u(-0.02, 0.02), o + 0.015) + side(an) * s * w * rad(z0) * 0.28, N(an))
    if battens:
        for z in (z0 + 0.30, z1 - 0.30):
            for i in range(n - 1):
                p, q = P(a0 + w * (i + 0.45), z, o + 0.022), P(a0 + w * (i + 1.55), z + a.u(-0.01, 0.01), o + 0.022)
                a.beam(p, q, 0.06, 0.016, "tin_dead", up=N(a0 + w * (i + 1)), bevel=0.002)


def drum(a, c, h=0.88, r=0.29, mat="drum_blue", lid=True, segs=36):
    """An oil drum: two rolled ribs, rims, dents, bungs. c = middle of its bottom."""
    sd = a.u(0, 99)
    prof = [0, 0.012, 0.03, 0.27, 0.30, 0.325, 0.35, 0.38, 0.62, 0.65, 0.675, 0.70, 0.73, 0.97, 0.988, 1.0]
    add = [0.012, 0.014, 0, 0, 0.012, 0.018, 0.012, 0, 0, 0.012, 0.018, 0.012, 0, 0, 0.014, 0.012]

    def fn(u, v):
        i = min(len(prof) - 1, round(v * (len(prof) - 1)))
        an = u * TAU
        d = 0.035 * max(0, noise.noise((math.cos(an) * 1.2 + sd, math.sin(an) * 1.2, prof[i] * 2.4)) - 0.12) * (0.0 if add[i] > 0.013 else 1)
        rr = r + add[i] - d
        return rr * math.cos(an), rr * math.sin(an), prof[i] * h
    with a.at(c):
        if a.lite > 1:  # lid: True both ends, "b" only the bottom, None neither: what stands on it hides it
            n, m = round(segs * 0.67), len(prof) - 1
            a.sheet(fn, [i / n for i in range(n + 1)], [j / m for j in range(m + 1)], mat, closed=True)
        else:
            a.shell(fn, segs, len(prof) - 1, 0.003, mat)
        for z in (0.012, h - 0.014):
            if a.lite < 2 or lid is True or (lid == "b" and z < 0.1):
                a.lathe([(0, z), (r - 0.01, z), (r - 0.002, z + 0.004)], (0, 0, 0), mat, segs=segs)
        if a.lite > 1 and lid is not True:
            return
        a.cyl(0.032, 0.016, (r * 0.62, 0, h - 0.006), "steel_rusty", segs=10)
        a.cyl(0.018, 0.016, (-r * 0.66, 0.02, h - 0.006), "steel_rusty", segs=8)


def tyre(a, c, n, R=0.31, w=0.17, rim=True, rot0=0.0):
    q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix()
    with a.at(c, q):
        a.lathe([(R * 0.62, -w * 0.38), (R * 0.72, -w * 0.5), (R * 0.93, -w * 0.46), (R, -w * 0.32), (R, w * 0.32), (R * 0.93, w * 0.46), (R * 0.72, w * 0.5), (R * 0.62, w * 0.38), (R * 0.60, 0), (R * 0.62, -w * 0.38)],
                (0, 0, 0), "tyre", segs=36)
        m = 20 if a.lite > 1 else 30
        for k in range(m):
            an = TAU * k / m
            for s in (-1, 1):
                a.box((0.012, R * 3.9 / m, w * 0.36), (R * math.cos(an + s * 0.05), R * math.sin(an + s * 0.05), s * w * 0.17), "tyre", rot=(0, 0, an), bevel=0.0)
        if rim:
            a.lathe([(R * 0.62, w * 0.30), (R * 0.56, w * 0.24), (R * 0.54, -w * 0.1), (R * 0.40, -w * 0.02), (R * 0.36, w * 0.08), (R * 0.2, w * 0.1), (R * 0.18, w * 0.2), (0, w * 0.21)], (0, 0, 0), "tin_dead", segs=28)
            for k in range(5):
                a.bolt((R * 0.29 * math.cos(k * TAU / 5), R * 0.29 * math.sin(k * TAU / 5), w * 0.1), r=0.013)


# ---- there from the first day ------------------------------------------------------------------------------------------------
def skeleton():
    lo, fl = Part("SM_RocketScrap_Frame", 11), Part("SM_RocketScrap_Floor", 13)
    hi = lo if GAME else Part("skeleton_hi", 12)

    def upright(a, k, z0, z1):
        an, p, q = LON[k], P(LON[k], z0, -0.075), P(LON[k], z1, -0.075)
        kind = (0, 1, 2, 3, 0, 2, 1, 3)[k]
        if kind == 0:  # a mine rail
            a.beam(p + N(an) * 0.045, q + N(an) * 0.045, 0.06, 0.03, "rail", up=N(an), bevel=0.008, segs=2)
            a.beam(p, q, 0.014, 0.07, "rail", up=N(an), bevel=0)
            a.beam(p - N(an) * 0.045, q - N(an) * 0.045, 0.105, 0.014, "rail", up=N(an), bevel=0.004)
        elif kind == 1:  # scaffold pipe with couplers
            a.tube([p, q], 0.042, "tin_old", segs=14)
            for f in (0.12, 0.88):
                c = p.lerp(q, f)
                a.cyl(0.055, 0.07, c, "steel_rusty", segs=12, bevel=0.004)
                a.box((0.05, 0.09, 0.05), c + side(an) * 0.05, "steel_rusty", rot=(0, 0, an), bevel=0.004)
                a.bolt(c + side(an) * 0.09 + N(an) * 0.01, normal=N(an), r=0.013)
        elif kind == 2:  # a pit prop, lashed
            a.box((0.11, 0.115, (q - p).length), (p + q) / 2, ("wood_dark", "wood_grey")[k % 2], rot=(0, 0, an), bevel=0.012, warp=0.006, cuts=5)
            for f in (0.1, 0.9):
                a.lash_post(((p.x + q.x) / 2, (p.y + q.y) / 2, p.z + (q.z - p.z) * f), 0.058, 0.0605, an)
        else:
            a.ibeam(p, q, 0.10, 0.10, "primer_old", N(an))
    for k in range(8):
        upright(lo, k, ZB - 0.02, ZD)
        upright(lo, k, ZD, ZM)
        upright(hi, k, ZM, ZT + 0.03)
        an = LON[k]
        for a, z in ((lo, ZB), (lo, ZD), (lo, ZM), (hi, ZT)):  # gusset plates, bolted and welded
            c = P(an, z, 0.004)
            a.box((0.009, a.u(0.20, 0.27), a.u(0.19, 0.26)), c, a.rng.choice(("tin_dead", "primer_old", "steel_rusty")), rot=(a.u(-0.08, 0.08), 0, an), bevel=0.002)
            for s in (-1, 1):
                for t in (-1, 1):
                    a.bolt(c + side(an) * s * 0.075 + UP * t * 0.07 + N(an) * 0.006, normal=N(an), r=0.013)
            a.weld([c + side(an) * -0.12 + UP * 0.115, c + side(an) * 0.12 + UP * 0.11], 0.009)
    for a, zs in ((lo, (ZB, ZD - 0.03, ZM)), (hi, (ZT,))):  # rings: straight lengths of angle iron
        for z in zs:
            for k in range(8):
                if k == 7 and z == ZM:
                    continue  # the way in stays free
                p, q = P(LON[k], z, -0.03), P(LON[(k + 1) % 8], z, -0.03)
                a.angle(p, q, 0.085, ("primer_old", "rail", "steel_rusty")[(k * 5 + round(z * 7)) % 3], (0, 0, 1) if k % 2 else (0, 0, -1), -N((LON[k] + LON[(k + 1) % 8] + (TAU if k == 7 or LON[(k + 1) % 8] < LON[k] else 0)) / 2), t=0.010)
    # nose ribs: bent water pipes and rebar
    hi.density = 0.7
    for k in range(8):
        an = LON[k]
        zs = [ZT + (7.62 - ZT) * i / 9 for i in range(10)]
        hi.tube([P(an, z, -0.05) for z in zs], 0.030 if k % 2 else 0.024, ("tin_dead", "copper_old", "primer_old", "tin_old")[k % 4], segs=9, smooth_path=2)
        for z in (5.95, 7.1):
            hi.lash(P(an, z, -0.05), N(an + PI / 2), 0.036, turns=4, rr=0.004, mat="steel_rusty")
    for z in (5.95, 7.1, 7.62):
        hi.tube([P(DOOR + TAU * k / 28, z, -0.085) for k in range(28)], 0.016, "rail", segs=7, closed=True)
    # diagonals: rebar and chain with a turnbuckle
    hi.density = 1.0
    for k in range(1, 8):
        u, v = LON[k - 1], LON[k]
        (a, z0, z1) = (lo, ZD + 0.05, ZM - 0.05) if k % 2 else (hi, ZM + 0.05, ZT - 0.05)
        p, q = P(u, z0, -0.11), P(v, z1, -0.11)
        if k in (2, 5):
            a.chain(p, p.lerp(q, 0.46)); a.chain(p.lerp(q, 0.56), q)
            a.tube([p.lerp(q, 0.45), p.lerp(q, 0.57)], 0.014, "steel_rusty", segs=8)
        else:
            a.tube([p, q], 0.013, "rail", segs=7)
    # cribbing of sleepers: it carries the thing until the legs are on
    lo.density = 0.6
    for i, z in enumerate((0.09, 0.27, 0.45, 0.63, 0.81)):
        for s in (-1, 1):
            c = Vector((s * 1.02, 0, z)) if i % 2 else Vector((0, s * 1.02, z))
            for e in ((-0.72, -0.05), (0.05, 0.72)) if i == 4 else ((-1.36, 1.36),):
                L = e[1] - e[0]
                m = (e[0] + e[1]) / 2
                lo.box((0.22, L, 0.172) if i % 2 else (L, 0.22, 0.172), c + (Vector((0, m, 0)) if i % 2 else Vector((m, 0, 0))), lo.rng.choice(("wood_dark", "wood_grey")), bevel=0.014, warp=0.006, cuts=4, rot=(0, 0, lo.u(-0.025, 0.025)))
    # the floor: whatever was flat
    x, i = -1.75, 0
    for y in (-1.0, -0.2, 0.65):
        fl.beam((-1.5, y, ZD - 0.055), (1.5, y, ZD - 0.055), 0.09, 0.09, "wood_dark", warp=0.004, cuts=4, bevel=0.008)
    while x < 1.70:
        w = fl.u(0.13, 0.21)
        h = math.sqrt(max(0.0, 1.79 ** 2 - max(abs(x), abs(x + w)) ** 2))
        if h > 0.15:
            m = fl.rng.choice(("wood_grey", "wood_weathered", "wood_dark", "wood_grey", "wood_pale"))
            e0, e1 = -h + fl.u(0, 0.07), h - fl.u(0, 0.07)
            cut = fl.u(-0.4, 0.4) if i % 3 == 0 else None
            for y0, y1, mm in ((e0, e1, m),) if cut is None else ((e0, cut - 0.004, m), (cut + 0.004, e1, "wood_dark")):
                fl.box((w - 0.010, y1 - y0, 0.034), (x + w / 2, (y0 + y1) / 2, ZD + 0.012 + fl.u(-0.004, 0.004)), mm, bevel=0.005, warp=0.004, cuts=5, rot=(0, fl.u(-0.015, 0.015), 0))
            for y in (-1.0, -0.2, 0.65):
                if abs(y) < h - 0.05:
                    for s in (-1, 1):
                        fl.nail((x + w / 2 + s * w * 0.28, y + fl.u(-0.02, 0.02), ZD + 0.031), r=0.009)
        x += w
        i += 1
    fl.box((0.62, 0.52, 0.006), (0.66, 0.62, ZD + 0.034), "tin_dead", rot=(0, 0, 0.12), bevel=0.001)  # a hole covered with tread plate
    for i in range(9):
        for j in range(7):
            fl.box((0.034, 0.009, 0.004), Matrix.Rotation(0.12, 3, "Z") @ Vector((-0.27 + i * 0.067, -0.21 + j * 0.07, 0)) + Vector((0.66, 0.62, ZD + 0.038)), "tin_dead", rot=(0, 0, 0.12 + (0.8 if (i + j) % 2 else -0.8)), bevel=0)
    # ladder: two poles, odd rungs, rope
    top, foot = -2.02, -2.86
    for s in (-1, 1):
        fl.limb((s * 0.27, foot, -0.0), (s * 0.24, top, ZD + 0.42), 0.036, 0.029, "wood_weathered", wob=0.02, n=9, segs=9)
    for i in range(7):
        f = (i + 0.75) / 8.8
        z, y = (ZD + 0.42) * f, foot + (top - foot) * f - 0.028
        if i == 4:
            fl.tube([(-0.36, y, z), (0.35, y, z + 0.02)], 0.016, "rail", segs=8)
        else:
            fl.box((0.70 + fl.u(-0.04, 0.05), 0.030, 0.062), (fl.u(-0.015, 0.015), y, z), fl.rng.choice(("wood_grey", "wood_pale", "wood_dark")), rot=(-0.33, fl.u(-0.05, 0.05), 0), bevel=0.005, warp=0.003, cuts=2)
        for s in (-1, 1):
            fl.lash((s * 0.262, y + 0.012, z), (0.25 * s, 0.3, 1), 0.046, turns=3, rr=0.0065)
    if not GAME:
        reg("skeleton", lo)
        reg("skeleton_hi", hi)
        reg("skeleton_floor", fl)
    return lo, fl


SEAT = [DOOR + 0.66 + k * (TAU - 1.32) / 7.0 for k in range(8)]


def spots(floor=None):
    """Where a chair can stand: four strokes of old paint and a hook to tie it down."""
    a = floor or Part("spots", 21)
    for k, an in enumerate(SEAT):
        c = Vector((1.22 * math.cos(an), 1.22 * math.sin(an), ZD + 0.0335))
        q = an + PI / 2
        for dx, dy, w, h in ((0, 0.255, 0.50, 0.03), (0, -0.255, 0.47, 0.03), (0.255, 0, 0.03, 0.48), (-0.255, 0.01, 0.03, 0.46)):
            a.box((w, h, 0.003), c + Matrix.Rotation(q, 3, "Z") @ Vector((dx, dy, 0)), "chalk", rot=(0, 0, q + a.u(-0.03, 0.03)), bevel=0)
        h = c + N(an) * 0.33
        a.cyl(0.03, 0.008, h, "steel_rusty", segs=10)
        a.tube([h + side(an) * 0.022 * math.cos(t * PI / 6) + UP * (0.012 + 0.032 * math.sin(t * PI / 6)) for t in range(7)], 0.0065, "steel_rusty", segs=6)
    if not floor:
        reg("spots", a)


def chairs():
    for k in range(8):
        an, r = SEAT[k], random.Random(k * 7 + 3)
        c = Vector((1.18 * math.cos(an), 1.18 * math.sin(an), ZD + 0.030))
        G["chair%d" % k] = [chair("chair%d" % k, (k * 3 + 1) % 8, c, an + PI / 2 + r.uniform(-0.14, 0.14))]
        t = Part("tie%d" % k, k)
        h = Vector((1.55 * math.cos(an), 1.55 * math.sin(an), ZD + 0.06))
        for s in (-1, 1):
            t.tube([h, c + N(an) * 0.2 + side(an) * s * 0.17 + UP * 0.40], 0.007, "leather_strap", segs=5)
        G["chair%d" % k].append(t.done())


# ---- the twelve parts ----------------------------------------------------------------------------------------------------------
def p01():
    """Legs: I-beams, lorry springs and wheels for feet. Fins cut from signs and roofing."""
    a = Part("p01", 31)
    for k, an in enumerate(LEG):
        n, t = N(an), side(an)
        f = Vector((2.92 * math.cos(an), 2.92 * math.sin(an), 0))
        a.ibeam(P(an, 1.95, 0.03), f + UP * 1.18 - n * 0.10, 0.09, 0.10, ("primer_old", "rail")[k % 2], UP)
        for s in (-1, 1):
            a.beam(P(an + s * 0.19, 1.02, 0.02), f + UP * 1.0 - n * 0.06 + t * s * 0.05, 0.05, 0.05, "rail", bevel=0.004)
        a.tube([f + UP * 0.30, f + UP * 0.92], 0.032, "steel", segs=14)
        a.tube([f + UP * 0.80, f + UP * 1.36], 0.052, "tin_dead", segs=20)
        a.spring(f + UP * 0.36, f + UP * 0.84, 0.076, 0.012, 7, "ship_red" if k % 2 else "steel_rusty")
        for z in (0.35, 0.85):
            a.cyl(0.092, 0.016, f + UP * z, "steel_rusty", segs=18, bevel=0.003)
        a.box((0.17, 0.13, 0.15), f + UP * 1.18 - n * 0.02, "tin_dead", rot=(0, 0, an), bevel=0.006)
        a.weld([f + UP * 1.26 + t * 0.066 + n * 0.06, f + UP * 1.26 + t * 0.066 - n * 0.09], 0.010)
        tyre(a, f + UP * 0.10, UP, 0.33, 0.19)
        a.cyl(0.05, 0.12, f + UP * 0.22, "steel_rusty", segs=12, bevel=0.004)
        # the fin: two sheets on a rebar frame
        q = axes(n, UP, n.cross(UP))
        r0 = lambda z: rad(z) + 0.05
        out = [(r0(1.3), 1.30), (r0(3.2), 3.25), (2.02, 3.22), (2.36, 2.72), (2.80, 1.78), (2.86, 1.42)]
        m1, m2 = (("ship_red", "sign_yellow"), ("tin_roof", "ship_red"), ("ship_red", "tin_dead"), ("ship_white", "ship_red"))[k]
        sd = a.u(0, 99)

        def bump(x, z):  # beaten flat with a hammer; the frame round it is straight
            e = 9.0
            for (x0, z0), (x1, z1) in zip(out, out[1:] + out[:1]):
                l2 = (x1 - x0) ** 2 + (z1 - z0) ** 2
                w = min(1.0, max(0.0, ((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / l2))
                e = min(e, math.hypot(x - x0 - w * (x1 - x0), z - z0 - w * (z1 - z0)))
            return min(1.0, e / 0.16) * max(-0.004, 0.012 + 0.055 * noise.noise((x * 2.3 + sd, z * 2.3, 0)) + 0.02 * noise.noise((x * 6 + sd, z * 6, 4)))

        def fin(outer, lift, z0, z1, mat):
            """A sheet from the hull's line to the bent line `outer`, points (x, z) from below to above."""
            L = [0.0]
            for (xa, za), (xb, zb) in zip(outer, outer[1:]):
                L.append(L[-1] + math.hypot(xb - xa, zb - za))

            def fn(u, v):
                s = v * L[-1]
                i = min(len(outer) - 2, max(j for j in range(len(outer)) if L[j] <= s + 1e-9))
                f = (s - L[i]) / (L[i + 1] - L[i])
                zi = z0 + (z1 - z0) * v
                x = r0(zi) + (outer[i][0] + (outer[i + 1][0] - outer[i][0]) * f - r0(zi)) * u
                z = zi + (outer[i][1] + (outer[i + 1][1] - outer[i][1]) * f - zi) * u
                return n * x + UP * z + t * (lift + bump(x, z))
            vs = sorted({round(x / L[-1], 4) for x in L} | {k / 12 for k in range(13)})
            a.sheet(fn, [k / 7 for k in range(8)], [v for k, v in enumerate(vs) if k == 0 or v - vs[k - 1] > 0.02 or v == 1.0], mat)
        fin([out[5], out[4], out[3], out[2]], 0.012, 1.30, 3.25, m1)
        fin([(2.80, 1.48), (2.78, 1.76), (2.52, 2.04)], 0.030, 1.36, 2.07, m2)
        a.tube([n * x + UP * z for x, z in out], 0.014, "rail", segs=7, closed=True)
        for (x0, z0), (x1, z1) in (((r0(2.0), 2.09), (2.50, 2.05)), ((r0(1.40), 1.42), (2.76, 1.50)), ((2.06, 1.5), (2.10, 3.0))):
            m = max(3, int(math.hypot(x1 - x0, z1 - z0) / 0.12))
            for i in range(m + 1):
                f_ = i / m
                for s in (-1, 1):
                    x_, z_ = x0 + (x1 - x0) * f_, z0 + (z1 - z0) * f_
                    a.nail(n * x_ + UP * z_ + t * (bump(x_, z_) + ((0.032 if z_ < 2.05 else 0.015) if s > 0 else 0.009)), t * s, r=0.010)
        a.beam(n * 2.0 + UP * 2.75 - t * 0.006, n * 2.45 + UP * 2.35 - t * 0.006, 0.05, 0.02, "wood_grey", up=t, bevel=0.003)
        a.weld([P(an, z, 0.055) + t * 0.018 for z in (1.4, 2.0, 2.6, 3.2)], 0.011)
    reg("p01", a)


def p02():
    """The tail: drums cut open and rolled flat."""
    a = Part("p02", 32)
    ms = ("drum_blue", "tin_roof", "ship_navy", "tin_dead", "drum_green", "tin_roof", "primer_old", "drum_blue", "tin_dead", "ship_green", "tin_roof", "ship_navy")
    for i in range(12):
        c = DOOR + i * TAU / 12
        w = TAU / 24 * a.u(1.02, 1.12)
        kind = i % 3
        panel(a, c - w, c + w, ZB + a.u(-0.05, 0.02), ZD - 0.05 + a.u(-0.02, 0.03), ms[i], o=0.03 + 0.012 * (i % 2), corr="v" if kind == 1 else None, drum=kind == 0, dent=0.02, curl=0.022, tilt=a.u(-0.02, 0.02), seam="l" if kind == 2 else None)
    a.tube([P(DOOR + TAU * k / 40, 1.02, 0.062) for k in range(40)], 0.010, "steel_rusty", segs=6, closed=True)
    reg("p02", a)


def p03():
    """Door sill and rails: a lorry's tailboard, rebar, a steel belt with turnbuckles, tyres for bumpers."""
    a = Part("p03", 33)
    a.box((1.16, 0.30, 0.012), (0, -1.968, ZD + 0.015), "tin_dead", bevel=0.002, rot=(0, 0, 0.01))
    for i in range(17):
        for j in range(4):
            c, q = Vector((-0.52 + i * 0.065, -2.075 + j * 0.068, ZD + 0.025)), Matrix.Rotation(0.8 if (i + j) % 2 else -0.8, 3, "Z")
            if a.lite > 1:
                a.sheet(lambda u, v: c + q @ Vector(((u - 0.5) * 0.034, (v - 0.5) * 0.009, -0.0005)), (0, 1), (0, 1), "tin_dead")
            else:
                a.box((0.034, 0.009, 0.004), c - UP * 0.002, "tin_dead", rot=(0, 0, 0.8 if (i + j) % 2 else -0.8), bevel=0)
    a.angle((-0.58, -2.12, ZD + 0.02), (0.58, -2.12, ZD + 0.02), 0.07, "sign_yellow", (0, 0, -1), (0, 1, 0))
    for s in (-1, 1):
        a.beam((s * 0.45, -2.07, ZD - 0.03), P(DOOR + s * 0.24, 1.30, 0.06), 0.05, 0.05, "rail", bevel=0.004)
        x = s * 0.60
        a.tube([(x, -2.09, ZD - 0.05), (x, -2.10, ZD + 0.86), (x, -2.07, ZD + 0.97), (x + s * 0.02, -1.90, ZD + 1.0)], 0.017, "sign_yellow" if s < 0 else "tin_dead", segs=9, smooth_path=3)
        a.tube([(x, -2.095, ZD + 0.48), (x + s * 0.03, -1.86, ZD + 0.50)], 0.012, "rail", segs=7)
        a.wrap((x, -2.0985, ZD + 0.72), UP, 0.018, 0.15, "cloth_red" if s > 0 else "tape_grey")
    for z in (ZD - 0.13, ZD - 0.07):
        a.tube([P(DOOR + 0.33 + (TAU - 0.66) * k / 48, z, 0.075) for k in range(49)], 0.0085, "steel_rusty", segs=5)
    for an in (DOOR - 0.52, DOOR + 1.15, DOOR + 2.6):
        a.box((0.03, 0.18, 0.05), P(an, ZD - 0.10, 0.088), "steel", rot=(0, 0, an), bevel=0.006)
    for an in (DOOR - 0.45, DOOR + 0.45):
        c = P(an, 1.50, 0.16)
        tyre(a, c, N(an), 0.27, 0.15, rim=False)
        for s in (-1, 1):
            a.tube([c + UP * 0.21 + side(an) * s * 0.02, P(an + s * 0.02, ZD - 0.04, 0.09)], 0.011, "rope", segs=6)
    reg("p03", a)


def washer(a, an, z, r=0.20, mat="enamel_white"):
    """A washing machine's door for a window."""
    n = N(an, z)
    c = P(an, z, 0.072)  # the wall is dented: the frame must not come through it
    q = Vector((0, 0, 1)).rotation_difference(n).to_matrix()
    with a.at(c, q):
        a.lathe([(r * 0.86, -0.02), (r * 1.34, -0.012), (r * 1.36, 0.008), (r * 1.22, 0.030), (r * 1.18, 0.052), (r * 1.02, 0.058), (r * 0.95, 0.03), (r * 0.90, 0.02)], (0, 0, 0), mat, segs=36)
        a.lathe([(r * 0.93, 0.024), (r * 0.8, 0.044), (r * 0.4, 0.062), (0, 0.066)], (0, 0, 0), "glass_dirty", segs=30)
        a.lathe([(r * 1.05, 0.056), (r * 1.0, 0.066), (r * 0.95, 0.056)], (0, 0, 0), "rubber", segs=30)
        for k in range(10):
            a.bolt((r * 1.28 * math.cos(k * TAU / 10), r * 1.28 * math.sin(k * TAU / 10), 0.018), r=0.012)
        for s in (-1, 1):
            a.box((0.05, 0.055, 0.03), (-r * 1.33, s * r * 0.45, 0.028), "tin_dead", bevel=0.004)
        a.box((0.055, 0.10, 0.028), (r * 1.22, 0, 0.062), "steel", bevel=0.007)
        # the ring that holds it from the inside, over the crooked edge of the hole
        a.lathe([(r * 0.86, -0.02), (r * 0.85, -0.082), (r * 0.90, -0.090), (r * 1.22, -0.084), (r * 1.25, -0.060)], (0, 0, 0), "tin_dead", segs=32)
        for k in range(8):
            a.bolt((r * 1.08 * math.cos(k * TAU / 8 + 0.2), r * 1.08 * math.sin(k * TAU / 8 + 0.2), -0.087), normal=(0, 0, -1), r=0.012)


def ship(a, i, lv, mat, o=0.035, **kw):
    z0, z1 = ((ZD, ZM), (ZM, ZT))[lv]
    w = PI / 8
    return panel(a, BAY[i] - w * kw.pop("wl", 1.02), BAY[i] + w * kw.pop("wr", 1.02), z0 + a.u(-0.03, 0.02), z1 + a.u(-0.01, 0.05), mat, o=o, **kw)


def patch(a, an, z, w, h, mat, o=0.052, tilt=0.0, **kw):
    da = w / 2 / rad(z)
    panel(a, an - da, an + da, z - h / 2, z + h / 2, mat, o=o, dent=0.006, curl=0.012, rag=0.006, nails=kw.pop("nails", 0.09), tilt=tilt, nu=5, nv=5, **kw)


def p04():
    """Seven bays, two storeys, fourteen different bits of junk."""
    w8 = PI / 8
    one = Part("p04", 34) if GAME else None
    for i in range(1, 8):
        for lv in (0, 1):
            a = one or Part("p04_%d_%d" % (i, lv), 0)
            a.rng = random.Random(400 + i * 10 + lv)
            z0, z1 = ((ZD, ZM), (ZM, ZT))[lv]
            c, m = BAY[i], (z0 + z1) / 2
            if (i, lv) == (7, 0):    # left of the door, below: a ship's side, patched
                ship(a, i, lv, "ship_navy", dent=0.03, seam="tl", wl=1.03, wr=0.98)
                patch(a, c + 0.13, m + 0.22, 0.42, 0.34, "tin_dead", tilt=0.10, seam="tb")
                patch(a, c - 0.21, m - 0.36, 0.30, 0.42, "ship_white", tilt=-0.06)
            elif (i, lv) == (7, 1):  # above: white van side with the washing machine door
                ship(a, i, lv, "ship_white", dent=0.02, seam="b", window=(0.5, 0.47, 0.19), nu=30, nv=28)
                panel(a, c - w8, c + w8, z1 - 0.26, z1 - 0.14, "van_blue", o=0.046, dent=0.012, nails=0.3)
            elif (i, lv) == (6, 0):
                ship(a, i, lv, "tin_roof", corr="v", dent=0.02, curl=0.07, wr=0.94)
                patch(a, c + 0.1, m + 0.1, 0.36, 0.5, "drum_green", o=0.065, tilt=0.05)
            elif (i, lv) == (6, 1):
                boards(a, c - w8 * 0.98, c + w8 * 0.98, z0 + 0.02, z1)
                patch(a, c + 0.17, z1 - 0.38, 0.40, 0.30, "sign_yellow", o=0.075, tilt=0.12)
            elif (i, lv) == (1, 0):  # right of the door
                ship(a, i, lv, "primer_old", dent=0.03, seam="t")
                patch(a, c - 0.18, m - 0.1, 0.34, 0.62, "ship_green", tilt=0.04, seam="l")
            elif (i, lv) == (1, 1):
                ship(a, i, lv, "tin_dead", corr="h", dent=0.02, curl=0.06)
                patch(a, c - 0.10, m + 0.05, 0.5, 0.4, "ship_white", o=0.068, tilt=-0.05)
            elif (i, lv) == (2, 0):
                boards(a, c - w8 * 0.98, c + w8 * 0.98, z0, z1 - 0.02)
            elif (i, lv) == (2, 1):
                ship(a, i, lv, "van_blue", dent=0.03, seam="b", window=(0.5, 0.47, 0.19), nu=30, nv=28)
            elif (i, lv) in ((3, 0), (5, 1)):
                ship(a, i, lv, "ship_green" if i == 3 else "ship_white", drum=True, dent=0.03, seam="r")
            elif (i, lv) in ((3, 1), (5, 0)):
                ship(a, i, lv, "tin_roof" if i == 3 else "tin_dead", corr="v", dent=0.02, curl=0.07)
            else:
                ship(a, i, lv, "drum_green" if lv else "ship_navy", dent=0.03, seam="t")
                patch(a, c, m, 0.5, 0.4, "tin_roof", tilt=0.07)
            if not one:
                reg("p04", a)
    if one:
        reg("p04", one)


def p05():
    """The nose: sheets over the pipes, a mooring buoy on top."""
    a = Part("p05", 35)
    ms = ("ship_white", "tin_dead", "ship_navy", "ship_white", "tin_roof", "primer_old", "ship_white", "ship_green", "tin_roof", "ship_white", "van_blue")
    n = 11
    for i in range(n):
        c, w = DOOR + (i + 0.3) * TAU / n, TAU / n / 2 * a.u(1.02, 1.09)
        panel(a, c - w, c + w, ZT - 0.02 + a.u(0, 0.04), 5.98 + a.u(-0.02, 0.05), ms[i], o=0.036 + 0.010 * (i % 2), corr="v" if i in (4, 8) else None, dent=0.022, curl=0.03, nv=10, seam="r" if i % 3 == 0 else None)
    ms = ("tin_roof", "ship_white", "tin_dead", "ship_red", "ship_white", "tin_roof", "ship_navy", "ship_white")
    for i in range(8):
        c, w = DOOR + (i - 0.15) * TAU / 8, TAU / 16 * a.u(1.02, 1.08)
        panel(a, c - w, c + w, 5.93 + a.u(-0.02, 0.02), 7.12 + a.u(0, 0.04), ms[i], o=0.046 + 0.010 * (i % 2), corr="v" if i in (0, 5) else None, dent=0.022, curl=0.03, nv=10, seam="l" if i % 2 else None)
    patch(a, DOOR - 0.78, 5.45, 0.46, 0.36, "sign_yellow", o=0.066, tilt=0.15)
    patch(a, DOOR - 0.35, 6.42, 0.36, 0.44, "tin_dead", o=0.075, tilt=-0.1)
    for z in (5.96,):
        for k in range(26):
            p, q = P(DOOR + TAU * k / 26, z, 0.066), P(DOOR + TAU * (k + 1) / 26, z, 0.066)
            a.beam(p, q, 0.055, 0.008, "steel_rusty", up=N(DOOR + TAU * (k + 0.5) / 26), bevel=0)
            a.nail(p.lerp(q, 0.5) + N(DOOR + TAU * (k + 0.5) / 26) * 0.006, N(DOOR + TAU * (k + 0.5) / 26), r=0.012)
    zb = 7.10
    r0 = rad(zb) + 0.075
    with a.at(lean(zb) + UP * zb, (0.02, -0.025, 0)):  # the buoy
        a.hollow([(r0 - 0.03, 0), (r0 + 0.02, 0.0), (r0 + 0.03, 0.03), (r0, 0.07), (r0 * 0.94, 0.30), (r0 * 0.955, 0.325), (r0 * 0.925, 0.35), (r0 * 0.78, 0.72), (r0 * 0.56, 1.02), (r0 * 0.36, 1.20), (r0 * 0.20, 1.27), (0, 1.28)], "buoy", n=48, dent=0.05, h=1.3)
        for k in range(16):
            an = TAU * k / 16
            a.bolt(((r0 + 0.012) * math.cos(an), (r0 + 0.012) * math.sin(an), 0.052), normal=(math.cos(an), math.sin(an), 0.5), r=0.018)
        shape = [(r0 * 1.004, 0.07), (r0 * 0.945, 0.30), (r0 * 0.93, 0.35), (r0 * 0.865, 0.54), (r0 * 0.785, 0.72), (r0 * 0.68, 0.88), (r0 * 0.565, 1.02), (r0 * 0.365, 1.20), (r0 * 0.21, 1.27)]
        for k in range(6):  # its plates were welded once, and again
            an = TAU * k / 6 + 0.12
            a.weld([Vector((q * math.cos(an), q * math.sin(an), w)) for q, w in shape], 0.013)
        for an, w0, w1, m in ((DOOR - 0.62, 1, 3, "tin_dead"), (DOOR + 0.55, 3, 5, "ship_white"), (DOOR + 2.4, 2, 4, "tin_dead")):

            def scab(u, v):
                f = w0 + (w1 - w0) * v + 0.4
                i = int(f)
                q, w = [shape[i][j] + (shape[i + 1][j] - shape[i][j]) * (f - i) for j in (0, 1)]
                b = an + (u - 0.5) * 0.40
                return Vector(((q + 0.012) * math.cos(b), (q + 0.012) * math.sin(b), w + 0.008))
            a.shell(scab, 6, 6, 0.005, m)
            for j in range(5):
                for u in (0.05, 0.95):
                    a.nail(scab(u, 0.05 + 0.9 * j / 4), (math.cos(an), math.sin(an), 0.5), r=0.014)
        a.tube([((shape[4][0] + 0.012) * math.cos(TAU * k / 44), (shape[4][0] + 0.012) * math.sin(TAU * k / 44), 0.72) for k in range(44)], 0.011, "steel_rusty", segs=6, closed=True)
        for k in range(3):  # lifting eyes
            an = TAU * k / 3 + 0.5
            c = Vector((r0 * 0.655 * math.cos(an), r0 * 0.655 * math.sin(an), 0.87))
            a.tube([c + (N(an) * 0.5 + UP) .normalized() * 0.07 * math.sin(t * PI / 6) + side(an) * 0.06 * math.cos(t * PI / 6) for t in range(7)], 0.014, "steel_rusty", segs=7)
        a.cyl(0.10, 0.05, (0, 0, 1.29), "tin_dead", segs=16, bevel=0.005)
        for k in range(4):  # lamp cage
            an = TAU * k / 4 + 0.3
            a.tube([(0.085 * math.cos(an), 0.085 * math.sin(an), 1.30), (0.095 * math.cos(an), 0.095 * math.sin(an), 1.46), (0.03 * math.cos(an), 0.03 * math.sin(an), 1.56)], 0.008, "steel_rusty", segs=6, smooth_path=3)
        a.lathe([(0.05, 1.31), (0.062, 1.36), (0.055, 1.45), (0.0, 1.49)], (0, 0, 0), "glass_dirty", segs=16)
        a.tube([(0, 0, 1.54), (0.01, 0, 2.05), (0.045, 0.01, 2.42)], 0.010, "rail", segs=7)
        a.lash((0.004, 0, 1.70), UP, 0.013, turns=5, rr=0.004, mat="copper_old")
    reg("p05", a)


DOOR_AT = Vector((0.47, -(RB + 0.11), 0))


def p06():
    """A prison cell door, and washing machine doors for windows."""
    a = Part("p06", 36)
    x0, x1, y, z0, z1 = -0.47, 0.47, -(RB + 0.075), ZD + 0.03, ZD + 1.98
    for x, d in ((x0 - 0.03, 1), (x1 + 0.03, -1)):
        a.angle((x, y, z0 - 0.03), (x, y, z1 + 0.05), 0.075, "primer_old", (-d, 0, 0), (0, 1, 0))
    a.angle((x0 - 0.10, y, z1 + 0.05), (x1 + 0.10, y, z1 + 0.05), 0.075, "primer_old", (0, 0, 1), (0, 1, 0))
    w8 = PI / 8
    for s in (-1, 1):  # what is left of the bay beside and above the door
        e = DOOR + s * 0.285
        panel(a, min(e, DOOR + s * w8), max(e, DOOR + s * w8), ZD, ZM + 0.62, "tin_roof" if s < 0 else "ship_green", o=0.03, corr="v" if s < 0 else None, curl=0.0, nails=0.2)
    panel(a, DOOR - w8 * 1.02, DOOR + w8 * 1.02, z1 + 0.05, ZT + 0.03, "ship_white", o=0.04, seam="b", dent=0.02)
    for i in (7, 2):
        washer(a, BAY[i], ZM + 0.47 * (ZT - ZM) + 0.01, 0.20, "enamel_white")
    # the leaf, local x runs back to the lock side. In the game it is a model of its own, so that the door can swing; its origin is the foot of the hinge
    if GAME:
        reg("p06", a)
        a = Part("p06d", 37)
    with a.at(*((-UP * z0,) if GAME else (DOOR_AT, (0, 0, math.radians(float(ARG.get("door", 110))))))):
        L, H = x1 - x0, z1 - z0
        wz0, wz1, wx0, wx1 = H * 0.66, H * 0.86, -L * 0.72, -L * 0.28

        def leaf(u, v):
            return -L * u, 0.004 * noise.noise((u * 3, v * 5, 2)), z0 + H * v
        bars = lambda u, v: 0.27 < u < 0.73 and 0.66 < v < 0.87
        if a.lite > 1:
            for back in (0, 1):  # seen from both sides close by: each has its own paint
                a.sheet(lambda u, v: Vector(leaf(u if back else 1 - u, v)) + Vector((0, 0.005 * back, 0)), (0, 0.27, 0.5, 0.73, 1), (0, 0.16, 0.33, 0.5, 0.66, 0.87, 1), "cell_door", bars)
        else:
            a.shell(leaf, 16, 30, 0.006, "cell_door", hole=bars)
        for z, h in ((z0 + 0.05, 0.09), (z0 + H * 0.46, 0.07), (z1 - 0.05, 0.09), (z0 + H * 0.655, 0.05), (z0 + H * 0.88, 0.05)):
            a.box((L - 0.01, 0.022, h), (-L / 2, -0.012, z), "cell_door", bevel=0.004)
        for x, w in ((-0.045, 0.08), (-L + 0.045, 0.08)):
            a.box((w, 0.022, H), (x, -0.013, z0 + H / 2), "cell_door", bevel=0.004)
        for i in range(6):
            x = wx0 + (wx1 - wx0) * (i + 0.5) / 6
            a.tube([(x, 0.0, z0 + wz0 - 0.03), (x, 0.0, z0 + wz1 + 0.03)], 0.010, "steel_rusty", segs=8)
        a.box((0.34, 0.020, 0.15), (-L / 2, -0.018, z0 + H * 0.53), "tin_dead", bevel=0.004)  # food hatch
        a.box((0.10, 0.03, 0.02), (-L / 2, -0.034, z0 + H * 0.56), "steel_rusty", bevel=0.004)
        a.box((0.17, 0.045, 0.24), (-L + 0.10, -0.034, z0 + H * 0.46), "tin_dead", bevel=0.006)  # lock box
        a.tube([(-L - 0.05, -0.066, z0 + H * 0.49), (-L + 0.30, -0.066, z0 + H * 0.49)], 0.016, "steel", segs=10)
        a.tube([(-L + 0.10, -0.066, z0 + H * 0.49), (-L + 0.10, -0.14, z0 + H * 0.49)], 0.011, "steel", segs=8)
        a.cyl(0.013, 0.01, (-L + 0.10, -0.058, z0 + H * 0.42), "soot", rot=(PI / 2, 0, 0), segs=10)
        # the side one sees while climbing in: flat iron against bending, a grip, a wooden bar to shut it with
        for p, q, m in (((-0.05, 0.10), (-0.05, H - 0.06), "steel_rusty"), ((-L + 0.05, 0.10), (-L + 0.05, H - 0.06), "steel_rusty"), ((-0.08, 0.16), (-L + 0.08, H * 0.60), "tin_dead"), ((-0.08, H * 0.62), (-L + 0.08, H * 0.62), "tin_dead")):
            p, q = [Vector((v[0], 0.012 if m == "steel_rusty" else 0.017, z0 + v[1])) for v in (p, q)]
            a.beam(p, q, 0.055, 0.010, m, up=(0, 1, 0), bevel=0)
            k = max(3, round((q - p).length / 0.24))
            for i in range(k + 1):
                a.nail(p.lerp(q, 0.03 + 0.94 * i / k) + Vector((0, 0.006, 0)), (0, 1, 0), r=0.012)
        a.tube([(-L + 0.13, 0.01, z0 + H * 0.36), (-L + 0.13, 0.06, z0 + H * 0.38), (-L + 0.13, 0.06, z0 + H * 0.46), (-L + 0.13, 0.01, z0 + H * 0.48)], 0.010, "steel", segs=8)
        a.box((0.40, 0.030, 0.075), (-L + 0.22, 0.036, z0 + H * 0.545), "wood_grey", bevel=0.004, rot=(0, 0.03, 0))
        a.bolt((-L + 0.36, 0.052, z0 + H * 0.545), normal=(0, 1, 0), r=0.016)
        for i in range(10):
            for x in (-0.045, -L + 0.045):
                a.nail((x, -0.025, z0 + 0.1 + i * (H - 0.2) / 9), (0, -1, 0), r=0.011)
        for z in (z0 + 0.25, z0 + H * 0.60, z1 - 0.22):
            a.box((0.20, 0.012, 0.055), (-0.10, -0.030, z), "steel_rusty", bevel=0.003)
            a.cyl(0.020, 0.10, (0.004, -0.018, z), "steel_rusty", segs=10, bevel=0.003)
        a.weld([(-0.2, -0.02, z0 + 0.33), (-0.42, -0.02, z0 + 0.47), (-0.62, -0.02, z0 + 0.40)], 0.011)
    reg("p06d" if GAME else "p06", a)


def column(a, an):
    return Vector((math.cos(an), math.sin(an), 0)) * (RB + 0.50)


def p07():
    """Fuel lines: water pipes, garden hose, valves off the old boiler."""
    a = Part("p07", 37)
    for i, an in enumerate(TANK):
        col = column(a, an)
        for s in (-1, 1):
            b = an + s * 0.235
            pts = [P(b, 1.35, 0.08), P(b, 1.35, 0.23), P(b, 1.95, 0.23), P(b, 2.12, 0.15), P(b, 2.6, 0.15), P(b + s * 0.03, 2.75, 0.15), P(b + s * 0.03, 4.45, 0.15), P(b, 4.95, 0.20), col + UP * 5.22]
            m = "copper_old" if s < 0 else "tin_dead"
            a.tube(pts, 0.027, m, segs=10)
            for p in pts[1:-1]:
                a.sphere(0.037, p, m, u=8 if a.lite > 1 else 10, v=4 if a.lite > 1 else 7)
            for z in (1.75, 2.35, 3.2, 4.1):
                zz = b if z < 2.7 else b + s * 0.03
                o = 0.23 if z < 2 else 0.15  # below it goes round the mattresses
                a.wrap(P(zz, z, o), UP, 0.027, 0.03, "steel_rusty")
                a.box((o - 0.02, 0.035, 0.022), P(zz, z, o / 2 + 0.01), "steel_rusty", rot=(0, 0, zz), bevel=0.002)
            a.wrap(P(b + s * 0.03, 3.65, 0.15), UP, 0.028, 0.16, ("tape_grey", "cloth_red")[s > 0])
        a.wheel_valve(P(an - 0.235, 2.22, 0.24), N(an - 0.235), 0.10)
        a.wheel_valve(P(an + 0.265, 3.45, 0.24), N(an + 0.265), 0.075, "sign_yellow")
    h = [P(DOOR - 0.60, 1.25, 0.07), P(DOOR - 0.78, 1.10, 0.18), P(DOOR - 1.0, 1.32, 0.13), P(DOOR - 1.22, 1.12, 0.20), P(PI + 0.25, 1.36, 0.22)]
    a.tube(h, 0.024, "hose_old", segs=9, smooth_path=6)
    reg("p07", a)


def p08():
    """Insulation: cell mattresses tied round the waist, oxygen bottles strapped beside the door."""
    a = Part("p08", 38)
    n = 9
    for i in range(n):
        g = 0.36
        a0 = DOOR + g + (TAU - 2 * g) * i / n + 0.012
        a1 = DOOR + g + (TAU - 2 * g) * (i + 1) / n - 0.012
        sd = a.u(0, 99)
        z0, z1 = 1.24 + a.u(-0.05, 0.04), 1.86 + a.u(-0.03, 0.02)

        def fn(u, v, th=0.13):
            e = (1 - abs(2 * u - 1) ** 6) * (1 - abs(2 * v - 1) ** 6)
            pinch = 0.055 * sum(math.exp(-((v - c) / 0.05) ** 2) for c in (0.28, 0.74))
            tuft = 0.02 * math.exp(-min((u - p) ** 2 * 6 + (v - q) ** 2 for p in (0.2, 0.5, 0.8) for q in (0.5,)) / 0.006)
            return P(a0 + (a1 - a0) * u, z0 + (z1 - z0) * v - 0.02 * math.sin(u * PI), 0.05 + (th - pinch - tuft + 0.02 * noise.noise((u * 5 + sd, v * 4, 0))) * e)
        m = ("mattress", "mattress", "blanket")[i % 3 == 2 and 2 or 0]
        if a.lite > 1:  # points where the ropes and the buttons pull it in
            a.sheet(fn, (0, 0.04, 0.12, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.88, 0.96, 1), (0, 0.05, 0.12, 0.20, 0.28, 0.36, 0.44, 0.5, 0.56, 0.66, 0.74, 0.82, 0.90, 0.95, 1), m)
        else:
            a.shell(fn, 18, 18, 0.006, m)
        if i in (1, 6):  # burst: the foam comes out
            a.lump(0.10, fn(0.30, 0.52) , "foam", (0.8, 1.1, 1.0), sub=2, rough=0.5, smooth=True)
        for v in (0.28, 0.74):
            a.tube([Vector(fn(t / 8, v)) + N(a0 + (a1 - a0) * t / 8) * 0.008 for t in range(9)], 0.011, "rope" if v < 0.5 else "leather_strap", segs=6)
    for s in (-1, 1):
        an = DOOR + s * 0.56
        for k in (-1, 1):
            b = an + k * 0.063
            c = P(b, 2.18, 0.17)
            m = (("drum_green", "van_blue"), ("ship_white", "drum_green"))[s > 0][k > 0]
            a.lathe([(0, 0), (0.07, 0.006), (0.098, 0.03), (0.102, 0.10), (0.102, 0.80), (0.085, 0.90), (0.045, 0.955), (0.034, 0.97), (0.034, 1.0)], c, m, segs=22)
            a.cyl(0.026, 0.06, c + UP * 1.02, "brass", segs=10, bevel=0.003)
            a.tube([c + UP * 1.03, c + UP * 1.03 + N(b) * 0.07], 0.011, "brass", segs=7)
            a.lathe([(0.104, 0.60), (0.105, 0.60), (0.105, 0.68), (0.104, 0.68)], c, "sign_yellow", segs=22)
        for z in (2.36, 2.86):
            p = [P(an - 0.135, z, 0.05), P(an - 0.125, z, 0.24), P(an - 0.06, z, 0.285), P(an + 0.06, z, 0.285), P(an + 0.125, z, 0.24), P(an + 0.135, z, 0.05)]
            for q, r in zip(p, p[1:]):
                a.beam(q, r, 0.045, 0.006, "leather_strap", up=((q + r) / 2 - Vector((0, 0, z))).normalized(), bevel=0)
        a.box((0.23, 0.44, 0.03), P(an, 2.165, 0.14), "wood_grey", rot=(0, 0, an), bevel=0.004)
    reg("p08", a)


def p09():
    """Tanks: oil drums welded on top of each other, and one old gas tank."""
    a = Part("p09", 39)
    cols = {2: ("drum_blue", "tin_dead", "ship_red", "drum_blue"), 1: ("drum_green", "drum_blue", "tin_dead", "ship_white")}
    for i, an in enumerate(TANK):
        c, r = column(a, an), 0.345
        if i == 0:
            with a.at(c + UP * 1.30):
                a.hollow([(0, 0), (0.19, 0.02), (0.315, 0.12), (0.365, 0.30), (0.365, 1.25), (0.372, 1.27), (0.365, 1.29), (0.365, 2.50), (0.372, 2.52), (0.365, 2.54), (0.365, 3.40), (0.315, 3.62), (0.19, 3.74), (0, 3.76)], "ship_white", n=40, dent=0.06, h=3.76)
                a.lathe([(0.3695, 1.75), (0.371, 1.75), (0.371, 2.02), (0.3695, 2.02)], (0, 0, 0), "ship_red", segs=40)
                a.cyl(0.07, 0.10, (0, 0, 3.78), "brass", segs=14, bevel=0.005)
        else:
            for k in range(4):
                a.density = 1.3 if k < 2 else 0.75  # the lower ones stand at eye level
                drum(a, c + UP * (1.28 + k * 0.905) + Vector((a.u(-0.012, 0.012), a.u(-0.012, 0.012), 0)), 0.90, r, cols[i][k], lid=None if k else "b")
                a.density = 1.0
                if k:
                    z = 1.28 + k * 0.905
                    a.weld([c + UP * z + Vector(((r + 0.012) * math.cos(t * TAU / 30), (r + 0.012) * math.sin(t * TAU / 30), 0)) for t in range(31)], 0.014)
            a.lathe([(0.36, 4.90), (0.30, 5.02), (0.12, 5.20), (0.055, 5.24), (0.05, 5.32), (0, 5.33)], c, "tin_dead", segs=30)  # a funnel for a cap
        for z in (1.62, 2.98, 4.36):  # brackets and chains round the tank
            for s in (-1, 1):
                a.beam(P(an + s * 0.10, z, 0.0), c + UP * z + side(an) * s * 0.12 - N(an) * 0.26, 0.05, 0.05, "rail", bevel=0.003)
            nc = 8 if a.lite > 1 and z != 2.98 else 12
            pts = [P(an - 0.19, z, 0.03)] + [c + UP * (z - 0.0) + Vector(((r + 0.045) * math.cos(an + t), (r + 0.045) * math.sin(an + t), 0)) for t in [-1.9 + 3.8 * j / nc for j in range(nc + 1)]] + [P(an + 0.19, z, 0.03)]
            if a.lite > 1 and z == 2.98:  # one bent strip
                mid = c + UP * z
                a.sheet(lambda u, v: pts[round(u * (len(pts) - 1))] + (pts[round(u * (len(pts) - 1))] - mid).normalized() * 0.004 + UP * (v - 0.5) * 0.055, [k / (len(pts) - 1) for k in range(len(pts))], (0, 1), "steel_rusty")
                continue
            for p, q in zip(pts, pts[1:]):
                a.chain(p, q, link=0.085 if a.lite > 1 else 0.062, r=0.009 if a.lite > 1 else 0.0075, seg=8 if z < 2 else 6) if z != 2.98 else a.beam(p, q, 0.055, 0.007, "steel_rusty", up=((p + q) / 2 - c - UP * z).normalized(), bevel=0)
    reg("p09", a)


def p10():
    """The engine: a hammered bell under a lorry's block and radiator."""
    a = Part("p10", 41)
    bell = [(0.80, 0.12), (0.70, 0.30), (0.57, 0.52), (0.43, 0.74), (0.31, 0.92), (0.27, 1.02)]

    def br(v):
        f = v * (len(bell) - 1)
        i = min(len(bell) - 2, int(f))
        return [bell[i][j] + (bell[i + 1][j] - bell[i][j]) * (f - i) for j in (0, 1)]
    for i in range(10):  # overlapping plates
        c, sd = TAU * i / 10, a.u(0, 99)

        def fn(u, v):
            r, z = br(v)
            an = c + (u - 0.5) * TAU / 10 * 1.12
            r += 0.007 * (i % 2) + 0.018 * noise.noise((u * 3 + sd, v * 4, 0))
            return r * math.cos(an), r * math.sin(an), z
        m = ("copper_old", "tin_dead", "steel_dark", "copper_old", "steel_rusty")[i % 5]
        if a.lite > 1:
            a.sheet(fn, [k / 4 for k in range(5)], [k / 7 for k in range(8)], m)
        else:
            a.shell(fn, 5, 9, 0.006, m)
        a.weld([Vector(fn(0.98, v / 7)) * 1.004 for v in range(8)], 0.010)
    for v in (0.02, 0.35, 0.7):
        r, z = br(v)
        a.tube([(r * 1.03 * math.cos(k * TAU / 30), r * 1.03 * math.sin(k * TAU / 30), z) for k in range(30)], 0.014, "steel_rusty", segs=6, closed=True)
    a.cyl(0.30, 0.10, (0, 0, 1.06), "iron_cast", segs=24, bevel=0.01)
    a.box((0.86, 0.46, 0.42), (0, 0, 1.33), "iron_cast", bevel=0.02)
    for s in (-1, 1):
        a.box((0.80, 0.16, 0.12), (0, s * 0.20, 1.60), "ship_red", bevel=0.015, rot=(s * 0.3, 0, 0))
        for k in range(4):
            x = -0.30 + k * 0.2
            a.tube([(x, s * 0.24, 1.42), (x, s * 0.42, 1.40), (x * 0.9, s * 0.52, 1.22), (x * 0.6, s * 0.40, 1.02), (x * 0.4, s * 0.25, 0.98)], 0.030, "steel_rusty", segs=9, smooth_path=3)
            a.bolt((x, s * 0.235, 1.50), normal=(0, s, 0), r=0.016)
    a.cyl(0.13, 0.05, (0.48, 0, 1.30), "steel_rusty", rot=(0, PI / 2, 0), segs=20, bevel=0.005)
    a.cyl(0.075, 0.05, (0.48, 0.02, 1.52), "steel_rusty", rot=(0, PI / 2, 0), segs=16, bevel=0.004)
    for s in (-1, 1):
        a.beam((-0.35, s * 0.23, 1.30), (-0.9, s * 1.35, 1.10), 0.07, 0.07, "rail", bevel=0.004)
        a.beam((0.35, s * 0.23, 1.30), (0.9, s * 1.35, 1.10), 0.07, 0.07, "rail", bevel=0.004)
    reg("p10", a)


def p11():
    """The helm: a school desk with an old television, car clocks and a wheel; outside a wok for a dish, headlamps, a horn."""
    a = Part("helm", 42)
    glow = Part("p11g", 45) if GAME else a  # what shines is a model of its own in the game
    z = ZD + 0.03
    with a.at((0, 0.1, z), (0, 0, 0.12)):
        for x in (-0.31, 0.31):
            for y in (-0.19, 0.19):
                a.tube([(x * 1.06, y * 1.08, 0), (x, y, 0.66)], 0.014, "steel_rusty", segs=9)
            a.tube([(x, -0.19, 0.12), (x, 0.19, 0.12)], 0.011, "steel_rusty", segs=8)
        a.box((0.74, 0.50, 0.026), (0, 0, 0.675), "ply", bevel=0.005)
        a.box((0.70, 0.46, 0.10), (0, 0, 0.61), "tin_dead", bevel=0.004)
        a.box((0.40, 0.34, 0.33), (-0.10, 0.06, 0.855), "wood_dark", bevel=0.02, segs=2)  # television
        a.box((0.27, 0.02, 0.23), (-0.14, -0.115, 0.865), "plastic_old", bevel=0.012)
        glow.frame = a.frame.copy()
        glow.shell(lambda u, v: (-0.14 + (u - 0.5) * 0.225, -0.128 - 0.018 * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2), 0.865 + (v - 0.5) * 0.185), 8, 7, 0.003, "screen_on")
        for i in range(3):
            a.cyl(0.018, 0.02, (0.055, -0.122, 0.93 - i * 0.055), "plastic_old", rot=(PI / 2, 0, 0), segs=12, bevel=0.003)
        for s in (-1, 1):
            a.tube([(-0.10, 0.10, 1.02), (-0.10 + s * 0.16, 0.12, 1.34)], 0.0035, "steel", segs=5)
        for i, (x, r) in enumerate(((0.18, 0.055), (0.285, 0.045))):
            a.cyl(r, 0.05, (x, 0.02, 0.76 + r * 0.3), "steel_rusty", rot=(1.15, 0, 0), segs=20, bevel=0.004)
            a.cyl(r * 0.85, 0.052, (x, 0.018, 0.763 + r * 0.3), "enamel_white", rot=(1.15, 0, 0), segs=20)
            with a.at((x, 0.018, 0.763 + r * 0.3), (1.15, 0, 0)):  # figures and a hand
                for k in range(7):
                    t = math.radians(-30 + k * 40)
                    a.box((r * 0.20, 0.0035, 0.002), (r * 0.70 * math.cos(t), r * 0.70 * math.sin(t), 0.0265), "rubber", rot=(0, 0, t), bevel=0)
                t = (2.2, 0.7)[i]
                a.box((r * 0.70, 0.0045, 0.002), (r * 0.27 * math.cos(t), r * 0.27 * math.sin(t), 0.0275), "ship_red", rot=(0, 0, t), bevel=0)
                a.cyl(0.006, 0.004, (0, 0, 0.0275), "rubber", segs=10)
        with a.at((-0.255, -0.175, 0.690), (0.03, 0, 0.22)):  # the chip, on the board it came with
            a.box((0.150, 0.095, 0.004), (0, 0, 0.004), "board_green", bevel=0)
            a.box((0.042, 0.042, 0.009), (-0.022, 0.004, 0.010), "rubber", bevel=0)
            a.box((0.018, 0.018, 0.002), (-0.022, 0.004, 0.0155), "steel", bevel=0)
            for k in range(5):
                for s in (-1, 1):
                    a.box((0.0035, 0.008, 0.003), (-0.038 + k * 0.008, 0.004 + s * 0.025, 0.0075), "steel", bevel=0)
            for k in range(3):
                a.cyl(0.006, 0.018, (0.030 + k * 0.017, 0.030, 0.015), ("cloth_blue", "ship_red", "steel")[k], segs=8)
            a.box((0.050, 0.010, 0.008), (0.040, -0.028, 0.010), "plastic_old", bevel=0)
            for k, m in enumerate(("cloth_red", "sign_yellow", "cloth_blue")):
                a.tube([(0.024 + k * 0.015, -0.028, 0.012), (0.045 + k * 0.012, -0.040 - k * 0.006, 0.030), (0.120 + k * 0.012, 0.020 - k * 0.012, 0.012), (0.235, 0.020 - k * 0.012, 0.030)], 0.0028, m, segs=5, smooth_path=3)
        a.box((0.26, 0.13, 0.06), (0.21, -0.12, 0.715), "tin_roof", bevel=0.005, rot=(0.12, 0, 0))
        for i in range(5):
            a.tube([(0.12 + i * 0.045, -0.12, 0.74), (0.12 + i * 0.045, -0.12 - 0.018 * (-1) ** i, 0.785)], 0.006, "steel", segs=6)
        a.cyl(0.05, 0.035, (0.02, -0.19, 0.70), "sign_yellow", segs=18, bevel=0.004)  # the button
        a.cyl(0.039, 0.022, (0.02, -0.19, 0.728), "button_red", segs=26, r2=0.034, bevel=0.006)
        for i, m in enumerate(("cloth_red", "cloth_blue", "sign_yellow", "rubber")):
            a.tube([(0.24, 0.20 - i * 0.02, 0.68), (0.36 + i * 0.015, 0.23, 0.55), (0.34, 0.24 + i * 0.012, 0.20), (0.2 + i * 0.05, 0.33 + i * 0.05, 0.012), (0.3 + i * 0.06, 0.95, 0.012)], 0.006, m, segs=5, smooth_path=4)
    if GAME:
        a.rng = random.Random(43)
    else:
        reg("helm", a)
        a = glow = Part("p11", 43)
    an, z = DOOR + 0.62, 6.2
    b = P(an, z, 0.04)
    d = (N(an) * 0.6 + UP * 0.8).normalized()
    a.tube([b, b + N(an) * 0.22, b + N(an) * 0.30 + UP * 0.42], 0.018, "tin_dead", segs=9, smooth_path=3)
    q = Vector((0, 0, 1)).rotation_difference(d).to_matrix()
    with a.at(b + N(an) * 0.31 + UP * 0.46, q):
        a.lathe([(0, 0), (0.12, 0.012), (0.24, 0.055), (0.33, 0.125), (0.345, 0.128), (0.335, 0.118), (0.24, 0.047), (0.12, 0.005), (0, -0.006)], (0, 0, 0), "steel_rusty", segs=32)
        for k in range(3):
            a.tube([(0.31 * math.cos(k * TAU / 3), 0.31 * math.sin(k * TAU / 3), 0.12), (0, 0, 0.30)], 0.005, "steel", segs=5)
        a.cyl(0.026, 0.06, (0, 0, 0.30), "tin", segs=12, bevel=0.004)
    for s in (-1, 1):  # headlamps over the door
        c = P(DOOR + s * 0.245, 4.33, 0.15)
        a.box((0.045, 0.17, 0.045), P(DOOR + s * 0.245, 4.28, 0.07), "rail", rot=(0, 0, DOOR), bevel=0.003)
        with a.at(c, axes((1, 0, 0), (0, 0.3, 0.954), (0, -0.954, 0.3)) @ Matrix.Rotation(-0.55, 4, "X")):
            a.lathe([(0, -0.11), (0.05, -0.10), (0.10, -0.03), (0.115, 0.03), (0.125, 0.045), (0.115, 0.058), (0.105, 0.045)], (0, 0, 0), "tin_dead" if s < 0 else "sign_yellow", segs=24)
            glow.frame = a.frame.copy()
            glow.lathe([(0.108, 0.042), (0.06, 0.058), (0, 0.064)], (0, 0, 0), "lamp_on", segs=24)
        a.tube([c + Vector((0, 0.1, 0)), P(DOOR + s * 0.30, 4.45, 0.07), P(DOOR + s * 0.36, 4.62, 0.06)], 0.007, "rubber", segs=5, smooth_path=3)
    c = P(DOOR - 1.18, 4.98, 0.10)  # a yard loudspeaker
    with a.at(c, axes(side(DOOR - 1.18), UP, side(DOOR - 1.18).cross(UP))):
        a.lathe([(0.03, 0.0), (0.045, 0.10), (0.09, 0.20), (0.18, 0.29), (0.19, 0.29), (0.10, 0.195), (0.055, 0.09), (0.05, -0.07), (0, -0.075)], (0, 0, 0), "tin_roof", segs=26)
    reg("p11", a)
    if GAME:
        reg("p11g", glow)


def p12():
    """Side thrusters from exhaust pipes and buckets; the igniter is a lorry battery with jump leads."""
    a = Part("p12", 44)
    for i, an in enumerate(TANK):
        c = column(a, an)
        with a.at(c):
            a.lathe([(0.29, 0.40), (0.31, 0.41), (0.30, 0.44), (0.235, 0.70), (0.155, 0.92), (0.145, 0.91), (0.225, 0.69), (0.285, 0.42)], (0, 0, 0), ("steel_dark", "copper_old", "tin_dead")[i], segs=30)
            for z, r in ((0.52, 0.288), (0.72, 0.236)):
                a.tube([(r * math.cos(k * TAU / 24), r * math.sin(k * TAU / 24), z) for k in range(24)], 0.011, "steel_rusty", segs=6, closed=True)
            a.cyl(0.13, 0.20, (0, 0, 1.0), "iron_cast", segs=18, bevel=0.01)
            a.cyl(0.20, 0.04, (0, 0, 1.12), "steel_rusty", segs=22, bevel=0.004)
            for k in range(8):
                a.bolt((0.165 * math.cos(k * TAU / 8), 0.165 * math.sin(k * TAU / 8), 1.142), r=0.014)
            for k in range(3):
                b = TAU * k / 3 + an
                a.tube([(0.14 * math.cos(b), 0.14 * math.sin(b), 0.98), (0.26 * math.cos(b), 0.26 * math.sin(b), 1.08), (0.25 * math.cos(b), 0.25 * math.sin(b), 1.30)], 0.020, "steel_rusty", segs=8, smooth_path=3)
    if GAME:  # the battery stays on the pad when the rocket goes
        reg("p12", a)
        a = Part("p12b", 46)
    c = Vector((2.2, -2.45, 0))
    with a.at(c, (0, 0, 0.5)):
        a.box((0.34, 0.19, 0.20), (0, 0, 0.10), "rubber", bevel=0.008)
        a.box((0.33, 0.18, 0.012), (0, 0, 0.206), "plastic_old", bevel=0.003)
        for s in (-1, 1):
            a.cyl(0.013, 0.03, (s * 0.12, 0.05, 0.225), "steel", segs=10)
            a.box((0.05, 0.022, 0.030), (s * 0.13, 0.055, 0.236), "copper_old", bevel=0.004, rot=(0, 0, s * 0.5))  # clamp
        for k in range(6):
            a.cyl(0.013, 0.012, (-0.125 + k * 0.05, -0.045, 0.217), "ship_red", segs=8)
        a.box((0.345, 0.195, 0.022), (0, 0, 0.165), "tin_dead", bevel=0.003)
        a.box((0.16, 0.004, 0.08), (-0.02, -0.097, 0.085), "sign_yellow", bevel=0.001)
        a.tube([(-0.13, 0.0, 0.21), (-0.10, 0.0, 0.285), (0.10, 0.0, 0.285), (0.13, 0.0, 0.21)], 0.008, "rope", segs=6, smooth_path=3)
    for s, m in ((-1, "cloth_red"), (1, "rubber")):
        a.tube([c + Vector((s * 0.11, 0.05 + s * 0.05, 0.235)), c + Vector((s * 0.12 - 0.2, 0.25, 0.10)), Vector((1.6, -1.75 + s * 0.12, 0.013)), Vector((1.1 + s * 0.1, -1.72, 0.013)), Vector((0.66, -0.95 + s * 0.05, 0.02)), Vector((0.70 + s * 0.05, -0.25, 0.30))], 0.010, m, segs=6, smooth_path=6)
    reg("p12b" if GAME else "p12", a)


# ---- the crater round it (pictures only) ---------------------------------------------------------------------------------------
def crater():
    a = Part("env", 51)
    a.box((6.8, 6.8, 0.75), (0, 0, -0.78), "slab", bevel=0.05, segs=2)
    a.box((6.1, 6.1, 0.40), (0, 0, -0.205), "slab", bevel=0.03, segs=2)
    t, n, m = bmesh.new(), 150, 60
    g = [[t.verts.new(Vector((math.cos(TAU * i / n), math.sin(TAU * i / n), 0)) * (8.9 + 1.6 * noise.fractal(Vector((3 * math.cos(TAU * i / n), 3 * math.sin(TAU * i / n), j * 0.09)), 1.0, 2.0, 6)
                       + 0.5 * noise.fractal(Vector((11 * math.cos(TAU * i / n), 11 * math.sin(TAU * i / n), j * 0.30)), 1.0, 2.0, 4) + 0.05 * j * 0.3) + UP * (-1.15 + j * 0.28)) for i in range(n)] for j in range(m)]
    for j in range(m - 1):
        for i in range(n):
            if (g[j][i].co.y + g[j][(i + 1) % n].co.y) / 2 > -2.4:
                t.faces.new((g[j][i], g[j][(i + 1) % n], g[j + 1][(i + 1) % n], g[j + 1][i]))
    for v in [v for v in t.verts if not v.link_faces]:
        t.verts.remove(v)
    a.add(t, "rock", smooth=True)
    a.box((60, 60, 0.4), (0, 0, -1.36), "ground", bevel=0)
    for i in range(70):
        an, d = a.u(0, TAU), a.u(4.6, 8.5)
        if math.sin(an) * d > -3.5:
            r = a.u(0.05, 0.34) if d > 6 else a.u(0.03, 0.12)
            a.lump(r, (d * math.cos(an), d * math.sin(an), -1.16 + r * 0.3), "rock", (1.2, 1, 0.75), sub=1, rough=0.4)
    # left over: a heap of what the rocket is made of
    drum(a, Vector((4.15, 0.55, -1.16)), 0.88, 0.29, "drum_blue")
    drum(a, Vector((4.75, 0.95, -1.16)), 0.88, 0.29, "tin_dead")
    tyre(a, Vector((4.05, -0.45, -1.07)), UP, 0.33, 0.19)
    tyre(a, Vector((4.09, -0.42, -0.89)), (0.05, 0.03, 1), 0.32, 0.18)
    for i in range(7):
        a.box((1.9, a.u(0.12, 0.2), 0.03), (-4.55 + a.u(-0.1, 0.1), -0.5 + a.u(-0.25, 0.25), -1.13 + i * 0.033), a.rng.choice(("wood_grey", "wood_dark", "wood_weathered")), rot=(0, 0, 1.3 + a.u(-0.15, 0.15)), bevel=0.004, warp=0.01, cuts=4)
    a.tin(0.9, 1.9, (4.95, 2.1, -0.35), "tin_dead", rot=(1.25, 0, 0.5), bent=0.05, pitch=0.076, amp=0.01)
    a.box((0.52, 0.24, 0.22), (2.45, -1.75, 0.11), "ship_red", rot=(0, 0, 0.8), bevel=0.008)
    a.tube([(2.32, -1.88, 0.24), (2.36, -1.84, 0.31), (2.54, -1.66, 0.31), (2.58, -1.62, 0.24)], 0.011, "steel", segs=7)
    for i in range(3):
        a.tube([(1.75 + i * 0.1, -2.5 + i * 0.04, 0.012), (2.05 + i * 0.07, -2.05 - i * 0.1, 0.012)], 0.010, "steel_rusty", segs=6)
    for x, y in ((3.75, -2.2), (-4.05, -1.9)):
        for k in range(3):
            an = TAU * k / 3 + 0.4
            a.tube([(x, y, -0.55), (x + 0.38 * math.cos(an), y + 0.38 * math.sin(an), -1.14)], 0.014, "sign_yellow", segs=7)
        a.tube([(x, y, -0.6), (x, y, 1.25)], 0.018, "tin_dead", segs=9)
        d = Vector((-x, -y, 0)).normalized()
        yaw = math.atan2(d.y, d.x) - PI / 2
        with a.at((x, y, 1.36), Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(0.35, 4, "X")):
            a.box((0.30, 0.13, 0.23), (0, 0, 0), "steel_dark", bevel=0.012)
            a.box((0.25, 0.008, 0.18), (0, 0.068, 0), "lamp_on", bevel=0)
            for k in range(4):
                a.tube([(-0.12 + k * 0.08, 0.085, -0.11), (-0.12 + k * 0.08, 0.085, 0.11)], 0.004, "steel_rusty", segs=4)
    reg("env", a)
    a = Part("figure", 52)  # 1.80 m, for the size
    with a.at((-2.05, -2.45, 0), (0, 0, 0.7)):
        for s in (-1, 1):
            a.tube([(0.10 * s, 0, 0.06), (0.10 * s, 0.01, 0.48), (0.09 * s, 0, 0.90)], 0.075, "dummy", segs=12, smooth_path=3)
            a.tube([(0.21 * s, 0, 1.44), (0.26 * s, 0.01, 1.14), (0.25 * s, -0.08, 0.86)], 0.050, "dummy", segs=12, smooth_path=3)
            a.box((0.10, 0.26, 0.09), (0.10 * s, -0.05, 0.045), "dummy", bevel=0.02, segs=2)
        a.lathe([(0, 0.84), (0.15, 0.86), (0.165, 0.95), (0.15, 1.12), (0.20, 1.38), (0.17, 1.48), (0.06, 1.53), (0.055, 1.58)], (0, 0, 0), "dummy", segs=20)
        a.sphere(0.112, (0, -0.01, 1.68), "dummy", scale=(0.9, 1.0, 1.15))
    reg("figure", a)


style("rock", kind="plain", a="#4B3F36", b="#2C2520", under="#6B5C4E", wear=0.5, rough=0.97, bump=1.0, grime=1.0, dust=0.0)
style("ground", like="dirt", a="#4A3E33", b="#332A23")
style("slab", like="concrete", a="#7E786D", b="#58534B", dust=0.0)
style("dummy", kind="plain", a="#74797C", b="#6B7073", under="#83888B", wear=0.0, rough=0.8, bump=0.0, dust=0.0, streaks=0.0, grime=0.2)
style("screen_on", like="glass_green", a="#7FBF97", b="#5FA37E", streaks=0.1, grime=0.2, dust=0.0)
style("lamp_on", like="glass_green", a="#FFE2AE", b="#FFD592", streaks=0.2, grime=0.2, dust=0.0)
style("board_green", like="plastic_red", a="#2F6A41", b="#255536", dust=0.3, grime=0.5)
style("button_red", like="plastic_red", a="#C22B20", b="#A3241B", dust=0.0, grime=0.3)


def block(p, q, w, t=None, up=UP):
    """Eight corners of a straight bar, for the collision."""
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    x = Vector(up).cross(d).normalized() if abs(d.dot(Vector(up))) < 0.99 else d.orthogonal().normalized()
    y = d.cross(x)
    return [e + x * i * w / 2 + y * j * (t or w) / 2 for e in (p, q) for i in (-1, 1) for j in (-1, 1)]


def disc(r, z0, z1, n=12):
    return [(r * math.cos(k * TAU / n), r * math.sin(k * TAU / n), z) for k in range(n) for z in (z0, z1)]


def slab(a, half, z0, z1, inner=None):
    """A cast slab with broken edges. inner: half size of the slab that stands on it, nothing is made under that."""
    sd, n = a.u(0, 99), 34
    side_ = [(-1 + 2 * i / n, -1) for i in range(n)] + [(1, -1 + 2 * i / n) for i in range(n)] + [(1 - 2 * i / n, 1) for i in range(n)] + [(-1, 1 - 2 * i / n) for i in range(n)]

    def ring(z, inset, chip):
        out = []
        for x, y in side_:
            k = max(0.0, noise.noise((x * half * 1.3 + sd, y * half * 1.3, 0)) - 0.12) * chip + 0.012 * abs(noise.noise((x * half * 6, y * half * 6, sd))) * (chip > 0)
            corner = max(0.0, abs(x) + abs(y) - 1.93) * half * 0.5
            q = 1 - (inset + k + corner) / half
            out.append(Vector((x * half * q, y * half * q, z)))
        return out
    t = bmesh.new()
    rs = [ring(z0, -0.015, 0), ring(z1 - 0.10, 0.0, 0.05), ring(z1 - 0.045, 0.012, 0.20), ring(z1 - 0.004, 0.035, 0.34)]
    if inner:
        rs.append([Vector((x * inner, y * inner, z1)) for x, y in side_])
    R = [[t.verts.new(p) for p in r] for r in rs]
    m = len(side_)
    for i, (A, B) in enumerate(zip(R, R[1:])):
        for k in range(m):
            t.faces.new((A[k], A[(k + 1) % m], B[(k + 1) % m], B[k])).smooth = i > 2
    if not inner:
        t.faces.new(R[-1])
    a.add(t, "slab")


def pad():
    """The concrete under the rocket: two steps of 32 cm. Its top is z = 0, the silo's floor -0.65."""
    a = Part("SM_RocketScrap_Pad", 61)
    slab(a, 3.40, -0.68, -0.325, inner=2.55)
    slab(a, 3.05, -0.40, 0.0)
    for x, y in ((1, 1), (-1, 1), (1, -1), (-1, -1)):  # an anchor plate with a ring in every corner
        c = Vector((x * 2.52, y * 2.52, 0.004))
        a.box((0.26, 0.26, 0.012), c, "steel_rusty", rot=(0, 0, a.u(-0.06, 0.06)), bevel=0)
        for i, j in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            a.bolt(c + Vector((i * 0.09, j * 0.09, 0.006)), r=0.016)
        a.tube([c + Vector((0.065 * math.cos(k * TAU / 10), 0.065 * math.sin(k * TAU / 10), 0.018)) for k in range(10)], 0.012, "steel_rusty", segs=6, closed=True)
    for x, y, r in ((3.33, 0.9, 0.0), (3.35, 1.05, 0.2), (-1.3, 3.34, 1.6), (-3.33, -1.7, 3.1)):  # iron that came out where the edge broke off
        d = Vector((math.cos(r), math.sin(r), 0))
        a.tube([Vector((x, y, -0.40)) - d * 0.12, Vector((x, y, -0.395)) + d * 0.06, Vector((x, y, -0.36)) + d * 0.15 + UP * a.u(0, 0.06)], 0.009, "steel_rusty", segs=6)
    return a


def worklamp():
    """A site lamp on a tripod. It shines along +Y, 0.35 rad down; the pane itself is its own little mesh."""
    a = Part("SM_RocketScrap_WorkLamp", 62)
    for k in range(3):
        an = TAU * k / 3 + PI / 6
        a.tube([(0, 0, 0.64), (0.40 * math.cos(an), 0.40 * math.sin(an), 0.015)], 0.014, "sign_yellow", segs=8)
        a.tube([(0, 0, 0.30), (0.215 * math.cos(an), 0.215 * math.sin(an), 0.315)], 0.007, "steel_rusty", segs=5)
        a.wrap((0.39 * math.cos(an), 0.39 * math.sin(an), 0.03), (math.cos(an), math.sin(an), -1.6), 0.016, 0.05, "rubber")
    a.tube([(0, 0, 0.26), (0, 0, 1.80)], 0.018, "tin_dead", segs=10)
    a.cyl(0.032, 0.07, (0, 0, 0.66), "sign_yellow", segs=12, bevel=0.004)
    a.wrap((0, 0, 1.25), UP, 0.018, 0.12, "tape_grey")
    a.tube([(-0.19, 0, 1.96), (-0.19, 0, 1.80), (0.19, 0, 1.80), (0.19, 0, 1.96)], 0.010, "steel_rusty", segs=7, smooth_path=2)
    with a.at((0, 0, 1.96), (-0.35, 0, 0)):
        a.box((0.32, 0.12, 0.24), (0, -0.01, 0), "steel_dark", bevel=0.010, segs=2)
        for i in range(7):
            a.box((0.012, 0.045, 0.20), (-0.12 + i * 0.04, -0.09, 0), "steel_dark", bevel=0)
        for s in (-1, 1):
            a.box((0.34, 0.05, 0.012), (0, 0.065, s * 0.122), "sign_yellow", bevel=0)
            a.box((0.012, 0.05, 0.25), (s * 0.165, 0.065, 0), "sign_yellow", bevel=0)
            a.cyl(0.022, 0.03, (s * 0.18, 0, 0), "steel_rusty", rot=(0, PI / 2, 0), segs=10)
        for i in range(5):
            a.tube([(-0.12 + i * 0.06, 0.088, -0.118), (-0.12 + i * 0.06, 0.088, 0.118)], 0.004, "steel_rusty", segs=4)
        a.tube([(-0.155, 0.088, 0), (0.155, 0.088, 0)], 0.004, "steel_rusty", segs=4)
    a.tube([(0.02, -0.08, 1.90), (0.05, -0.10, 1.6), (0.03, -0.03, 1.2), (0.035, 0.0, 0.7), (0.05, -0.12, 0.3), (0.10, -0.30, 0.012), (0.36, -0.52, 0.012)], 0.007, "rubber", segs=5, smooth_path=4)
    return a


def lamppane():
    with_ = Matrix.Translation((0, 0, 1.96)) @ Euler((-0.35, 0, 0)).to_matrix().to_4x4()
    me = bpy.data.meshes.new("SM_RocketScrap_WorkLampPane")
    me.from_pydata([with_ @ Vector((x, 0.056, z)) for x, z in ((0.155, -0.115), (-0.155, -0.115), (-0.155, 0.115), (0.155, 0.115))], [], [(0, 1, 2, 3)])
    me.uv_layers.new()
    ob = bpy.data.objects.new(me.name, me)
    sc.collection.objects.link(ob)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.ROOT, "SourceArt", "Art", "Rocket", "Scrap", me.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", bake_anim=False)


def hulls_of(what):
    """Collision of the bought parts."""
    if what == "p01":
        out = []
        for an in LEG:
            n, t = N(an), side(an)
            f = n * 2.92
            out += [disc(0.33, 0, 0.2, 10), block(f + UP * 0.2, f + UP * 1.36, 0.14), block(P(an, 1.95, 0.03), f + UP * 1.18 - n * 0.1, 0.10)]
            out[-3] = [Vector(p) + f for p in out[-3]]
            out.append([p + UP * z for p in (P(an + 0.19, 1.02), P(an - 0.19, 1.02), f + UP * 0.98) for z in (0, 0.06)])
            out.append([n * x + UP * z + t * s for x, z in ((rad(1.3), 1.3), (rad(3.2), 3.25), (2.02, 3.22), (2.36, 2.72), (2.80, 1.78), (2.86, 1.42)) for s in (-0.01, 0.035)])
        return out
    if what == "p02":
        return [[P(DOOR + (i + s) * TAU / 12, z, o) for s in (-0.5, 0, 0.5) for z in (ZB - 0.02, ZD - 0.03) for o in (0.0, 0.05)] for i in range(12)]
    if what == "p03":
        out = [[(x, y, z) for x in (-0.58, 0.58) for y in (-2.12, -1.82) for z in (ZD - 0.05, ZD + 0.021)]]
        for s in (-1, 1):
            out.append([(s * x, y, z) for x in (0.58, 0.64) for y, z in ((-2.12, ZD), (-2.12, ZD + 0.9), (-2.08, ZD + 1.0), (-1.88, ZD + 1.02), (-1.88, ZD))])
            c, n, t = P(DOOR + s * 0.45, 1.50, 0.16), N(DOOR + s * 0.45), side(DOOR + s * 0.45)
            out.append([c + n * h + (t * math.cos(k * TAU / 8) + UP * math.sin(k * TAU / 8)) * 0.27 for h in (-0.07, 0.07) for k in range(8)])
        return out
    wall = lambda a0, a1, z0, z1: [P(a, z, o) for a in (a0, (a0 + a1) / 2, a1) for z in (z0, z1) for o in (0.0, 0.05)]
    if what == "p04":  # each bay in two halves, so that the room inside stays round
        return [wall(BAY[i] + s * PI / 8, BAY[i] + (s + 1) * PI / 8, ZD, ZT) for i in range(1, 8) for s in (-1, 0)]
    if what == "p05":  # closed: nobody climbs up there
        return [[P(k * TAU / 16, z, 0.05) for z in (ZT + 0.03, 5.96, 7.12) for k in range(16)] + [P(k * TAU / 8, 8.2, 0.05) for k in range(8)]]
    y = -(RB + 0.075)
    if what == "p06":
        out = [wall(*sorted((DOOR + s * 0.285, DOOR + s * PI / 8)), ZD, ZD + 2.03) for s in (-1, 1)] + [wall(DOOR - PI / 8, DOOR + PI / 8, ZD + 2.03, ZT)]
        return out + [[(x + d, yy, z) for d in (-0.02, 0.02) for yy in (y, y + 0.075) for z in (ZD, ZD + 2.03)] for x in (-0.52, 0.52)]
    if what == "p06d":
        return [[(x, yy, z) for x in (-0.94, 0.0) for yy in (-0.035, 0.005) for z in (0, 1.95)]]
    if what == "p07":  # pipes close to the wall: nothing to walk into
        return []
    if what == "p08":
        return [[P(DOOR + s * 0.56 + k * 0.12, z, o) for k in (-1, 1) for z in (2.16, 3.22) for o in (0.05, 0.28)] for s in (-1, 1)]
    if what == "p09":
        return [[Vector(p) + column(None, an) for p in disc(0.375, 1.28, 5.1, 10)] for an in TANK]
    if what == "p10":
        return [disc(0.78, 0.12, 0.5, 10), disc(0.5, 0.5, 1.68, 10)]
    if what == "p11":  # the desk and the television
        q = Matrix.Translation((0, 0.1, ZD + 0.03)) @ Matrix.Rotation(0.12, 4, "Z")
        return [[q @ Vector((x, y, z)) for x in xs for y in ys for z in zs] for xs, ys, zs in (((-0.37, 0.37), (-0.25, 0.25), (0, 0.69)), ((-0.30, 0.10), (-0.13, 0.23), (0.69, 1.02)))]
    if what == "p12":
        return [[Vector(p) + column(None, an) for p in disc(0.30, 0.40, 1.28, 10)] for an in TANK]
    if what == "p12b":
        q = Matrix.Translation((2.2, -2.45, 0)) @ Matrix.Rotation(0.5, 4, "Z")
        return [[q @ Vector((x, y, z)) for x in (-0.17, 0.17) for y in (-0.095, 0.095) for z in (0, 0.23)]]


TEXEL = {"p01": 2048, "p02": 2048, "p03": 1024, "p04": 4096, "p05": 2048, "p06": 2048, "p06d": 1024, "p07": 1024, "p08": 2048, "p09": 2048, "p10": 2048, "p11": 2048, "p12": 1024, "p12b": 512}


def stripes(mat, colour, pitch):  # ticking
    def mask(n, pos):
        x = n("ShaderNodeSeparateXYZ", {0: pos}, 2)
        s = n("ShaderNodeMath", {0: n("ShaderNodeMath", {0: x, 1: TAU / pitch}, operation="MULTIPLY")}, operation="SINE")
        return n("ShaderNodeMapRange", {"Value": s, "From Min": 0.55, "From Max": 0.75, "To Max": 0.55})
    overlay(mat, colour, mask)


def shining():
    """The headlamps' glass and the television's picture: no texture, two slots."""
    p11()
    a = G["p11g"][0]
    a.name = "SM_RocketPart_11_Glow"
    ob = a.done()
    uv, me = ob.data.uv_layers.new().data, ob.data
    tele = [p for p in me.polygons if me.materials[p.material_index].name.startswith("screen")]
    co = [me.vertices[i].co for p in tele for i in p.vertices]
    x0, x1, z0, z1 = min(v.x for v in co), max(v.x for v in co), min(v.z for v in co), max(v.z for v in co)
    for p in tele:  # the picture fills the screen, top left is 0, 0 in the engine
        for i in p.loop_indices:
            v = me.vertices[me.loops[i].vertex_index].co
            uv[i].uv = ((v.x - x0) / (x1 - x0), (v.z - z0) / (z1 - z0))
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.ROOT, "SourceArt", "Art", "Rocket", "Scrap", ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", bake_anim=False)
    print("[KIT]", ob.name, ob["tris"], [m.name for m in ob.data.materials])


def bake(what):
    if what == "p11g":
        return shining()
    if what in TEXEL:
        globals()[what[:3]]()
        a = G[what][0]
        if what == "p08":
            stripes("mattress", "#4B5C70", 0.085)
        a.name = "SM_RocketPart_" + what[1:3] + {"": "", "d": "_Door", "b": "_Igniter"}[what[3:]]
        return a.bake(TEXEL[what], hulls_of(what))
    if what == "pad":
        return pad().bake(2048, [[(x, y, z) for x in (-h, h) for y in (-h, h) for z in (z0, z1)] for h, z0, z1 in ((3.38, -0.68, -0.325), (3.02, -0.40, 0.0))])
    if what == "lamp":
        lamppane()
        bpy.data.objects.remove(bpy.context.view_layer.objects.active)
        return worklamp().bake(1024, [[(x, y, z) for x in (-0.06, 0.06) for y in (-0.06, 0.06) for z in (0, 1.8)], [(x, y, z) for x in (-0.19, 0.19) for y in (-0.12, 0.10) for z in (1.80, 2.10)]])
    if what in ("frame", "floor"):
        frame, floor = skeleton()
        if what == "frame":
            floor.bm.free()
            hulls = [block(P(a, ZB, -0.075), P(a, ZT, -0.075), 0.13) for a in LON]
            hulls += [block(P(LON[k], z, -0.05), P(LON[(k + 1) % 8], z, -0.05), 0.10) for z in (ZM, ZT) for k in range(7 if z == ZM else 8)]
            hulls.append([(x, y, z) for x in (-1.3, 1.3) for y in (-1.3, 1.3) for z in (0, 0.9)])
            return frame.bake(2048, hulls)
        frame.bm.free()
        spots(floor)
        floor.bake(2048, [disc(1.78, ZD - 0.10, ZD + 0.030, 16)])
    else:
        i, v = "wood fold plastic school".split().index(what[:-1]), int(what[-1])
        a = Part("SM_RocketChair_%s%s" % (("Wood", "Fold", "Plastic", "School")[i], "_B" if v else ""), 40 + i)
        CHAIRS[i](a, v)
        a.bake(1024, [[(x, y, z) for x in (-0.21, 0.21) for y in (-0.22, 0.21) for z in (0, 0.46)], [(x, y, z) for x in (-0.20, 0.20) for y in (-0.29, -0.19) for z in (0.46, 0.86)]])
        if v:  # only other paint: the mesh is that of variant 0
            os.remove(os.path.join(kit.OUT, a.name + ".fbx"))



def old_slab():
    """Cast in four fields, oil and damp soaked in over the years."""
    def soaked(n, pos):
        v = n("ShaderNodeTexNoise", {"Vector": pos, "Scale": 0.75, "Detail": 10.0, "Roughness": 0.62})
        return n("ShaderNodeMapRange", {"Value": v, "From Min": 0.50, "From Max": 0.64, "To Max": 0.62})

    def pale(n, pos):
        v = n("ShaderNodeTexNoise", {"Vector": n("ShaderNodeVectorMath", {0: pos, 1: (7.3, 2.1, 0)}, operation="ADD"), "Scale": 1.4, "Detail": 12.0, "Roughness": 0.7})
        return n("ShaderNodeMapRange", {"Value": v, "From Min": 0.56, "From Max": 0.66, "To Max": 0.5})

    def joints(n, pos):
        x = n("ShaderNodeSeparateXYZ", {0: pos}, 0)
        y = n("ShaderNodeSeparateXYZ", {0: pos}, 1)
        d = n("ShaderNodeMath", {0: n("ShaderNodeMath", {0: x}, operation="ABSOLUTE"), 1: n("ShaderNodeMath", {0: y}, operation="ABSOLUTE")}, operation="MINIMUM")
        return n("ShaderNodeMapRange", {"Value": d, "From Min": 0.012, "From Max": 0.006, "To Max": 0.85})
    overlay("slab", "#A29B8D", pale)
    overlay("slab", "#37322B", soaked)
    overlay("slab", "#211D19", joints)
    cracks("slab", 0.9, 0.010)


old_slab()
if GAME:
    bake(ARG["bake"])
    ob = bpy.context.view_layer.objects.active
    lo_, hi_ = ([f(v.co[i] for v in ob.data.vertices) for i in range(3)] for f in (min, max))
    kit.PREVIEW = OUT
    for i, d in enumerate(((-0.6, -1.4, 0.5), (0.7, 1.2, 0.9))):
        kit.shoot("%s_%d" % (ob.name, i), (lo_, hi_), d, size=(800, 800))
    sys.exit()
for f in (skeleton, spots, chairs, p01, p02, p03, p04, p05, p06, p07, p08, p09, p10, p11, p12, crater):
    f()


stripes("mattress", "#4B5C70", 0.085)
for m, e in (("screen_on", 1.6), ("lamp_on", 11.0)):
    b = next(x for x in bpy.data.materials[m].node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Emission Color"].default_value = kit.lin(kit.STYLES[m]["a"])
    b.inputs["Emission Strength"].default_value = e
tot = {k: sum(o["tris"] for o in v) for k, v in G.items()}
print("[TRIS]", tot, "rocket", sum(v for k, v in tot.items() if k not in ("env", "figure") and not k.startswith("chair")), "chairs", sum(v for k, v in tot.items() if k.startswith("chair")))


# ---- light and camera ------------------------------------------------------------------------------------------------------------
def lamp(kind, p, e, col, t=None, s=1.0):
    l = bpy.data.lights.new("l", kind)
    l.energy, l.color = e, col
    if kind == "AREA":
        l.size = s
    else:
        l.shadow_soft_size = s
    o = bpy.data.objects.new("l", l)
    o.location = p
    if t is not None:
        o.rotation_euler = (Vector(t) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(o)
    return l


lamp("AREA", (1.5, -2.5, 15), 2600, (0.80, 0.90, 1.0), (0, 0, 2), 4)
lamp("AREA", (-8, -9, 6.5), 1150, (1.0, 0.84, 0.64), (0, 0, 3.6), 2.5)
lamp("AREA", (8, -6, 3.5), 560, (1.0, 0.72, 0.46), (0, 0, 3.4), 2)
lamp("AREA", (5, 6, 9), 800, (0.62, 0.78, 1.0), (0, 0, 5), 2.5)
for x, y in ((3.75, -2.2), (-4.05, -1.9)):
    lamp("POINT", (x * 0.93, y * 0.93, 1.42), 85, (1.0, 0.77, 0.48), s=0.1)
inside = lamp("POINT", (0, -0.2, 4.25), 60, (1.0, 0.80, 0.56), s=0.15)
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND")
bg.inputs[0].default_value, bg.inputs[1].default_value = (0.16, 0.20, 0.27, 1), 0.5
cd = bpy.data.cameras.new("c")
cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam)
sc.camera = cam
sc.render.engine = "CYCLES"
kit._gpu(sc)
sc.cycles.samples, sc.cycles.use_denoising = int(ARG.get("spp", 32)), True
sc.view_settings.view_transform, sc.view_settings.exposure = "AgX", 0.45
sc.render.image_settings.file_format, sc.render.image_settings.quality = "JPEG", 90
WANT = [x for x in ARG.get("pics", "").split(",") if x]
K = float(ARG.get("size", 0.6))


def show(names, drop=lambda o: False):
    for g, obs in G.items():
        for o in obs:
            o.hide_render = g not in names or drop(o)


def shot(n, pos, tgt, lens, wh):
    if n not in WANT:
        return
    cam.location = pos
    cam.rotation_euler = (Vector(tgt) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    cd.lens = lens
    sc.render.resolution_x, sc.render.resolution_y = int(wh[0] * K), int(wh[1] * K)
    sc.render.filepath = os.path.join(OUT, n + ".jpg")
    bpy.ops.render.render(write_still=True)
    print("[SHOT]", n)


BASE = ["env", "figure", "skeleton", "skeleton_hi", "skeleton_floor", "spots"]
PN = lambda n: ["p%02d" % i for i in range(1, n + 1)] + (["helm"] if n > 10 else [])
CH, ORDER = [0, 0, 1, 2, 3, 3, 4, 4, 5, 6, 6, 7, 8], [6, 3, 5, 1, 2, 4, 0, 7]
for i in range(13):
    inside.energy = 45
    show(BASE + PN(i) + ["chair%d" % k for k in ORDER[:CH[i]]])
    shot("s%02d" % i, (-6.7, -13.4, 4.4), (0, 0, 4.25), 40.5, (900, 1200))
full = BASE + PN(12) + ["chair%d" % k for k in range(8)]
show([g for g in full if g != "figure"])
shot("near", (-3.9, -5.6, 3.5), (-0.45, -1.2, 3.15), 34, (1200, 900))
shot("foot", (-4.4, -4.6, 1.5), (-1.3, -0.9, 1.15), 34, (1200, 900))
shot("nose", (-4.6, -7.0, 7.6), (0, 0, 7.0), 42, (1200, 900))
# the cabin with the front and the nose off
inside.energy = 120
low = [g for g in full if g not in ("p04", "skeleton_hi", "p05", "p06", "p07", "p08", "p09", "p11", "p12", "p01", "chair1", "chair4")]
show(low + ["p04"], lambda o: o.name.startswith("p04") and (o.name.endswith("_1") or o.name[4] in "17"))
G["loose"] = [chair("loose", 0, (2.25, -1.0, 0.0), 2.6), chair("loose2", 2, (2.55, -0.2, 0.0), 1.9)] if "cabin" in WANT else []
sc.view_settings.exposure = 0.5
shot("cabin", (-2.3, -6.3, 7.7), (0.3, -0.2, 2.1), 42, (1400, 1000))
sc.view_settings.exposure = 0.2
shot("sit", (0.1, -1.75, 3.65), (0, 0.9, 2.45), 20, (1400, 1000))
