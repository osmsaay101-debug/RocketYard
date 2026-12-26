"""
G-199: the grinder beside the fisher's hut that makes bait of fish: half a drum as its funnel, two toothed rollers, a cast barrel with a screw, a flywheel, an old motor.

  blender --background --factory-startup --python Tools/Blender/build_bait_grinder_g199.py -- [bake]        without bake: only pictures in Saved/G199

SourceArt/Art/Fishing/G199: SM_BaitGrinder (stands still), SM_BaitGrinder_Wheel and SM_BaitGrinder_Rollers (each turns round its own X; the roller is used twice), one set T_BaitGrinder_{BC,N,ORM} (2048).
Metres, Z up, front = -y here, +Y in Unreal: (x, y, z) becomes (x, -y, z). The places below are those of ABaitGrinder; Tools/UE5/import_bait_grinder_g199.py repeats the boxes.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_fish_station_g163 as fs                                                               # noqa: E402
import build_trade_goods_g98 as g98                                                                # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_dorm_gym_g27 import beam, hard                                                          # noqa: E402
from build_workzones_g35_kit import COATS, layer                                                   # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
T, Rot = Matrix.Translation, Matrix.Rotation
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Fishing", "G199")
LOOK = os.path.join(kit.ROOT, "Saved", "G199")

WHEEL = Vector((-0.340, 0.0, 0.620))
ROLLERS = (Vector((0.0, 0.070, 0.840)), Vector((0.0, -0.070, 0.840)))
MOUTH = Vector((0.0, -0.300, 0.525))                                                               # of the spout
BUCKET, MASH = Vector((0.0, -0.338, 0.158)), 0.352
SHAFT, MOTOR = 0.620, Vector((0.055, 0.115, 0.262))
TO_X = Rot(PI / 2, 4, "Y")                                                                         # what is turned round Z lies along X

N = dict(edge=0.006, dust=0.0, streaks=0.25)
style("bg_drum", like="fs_sea", a="#CC8B2C", b="#A96A1E", under="#8C877E", wear=0.66, rough=0.50, rust=0.62, bump=0.28)
style("bg_inside", like="steel", a="#8B8983", b="#6A6660", under="#C9CAC6", wear=0.6, rough=0.42, metal=0.55, rust=0.42, bump=0.25, grime=0.8, edge=0.005, dust=0.0, streaks=0.5)
style("bg_angle", like="steel_rusty", a="#5B4A40", b="#74492E", under="#A7A098", wear=0.5, rough=0.74, metal=0.4, rust=0.55, bump=0.35, **N)
style("bg_red", like="fs_sea", a="#B23A28", b="#8E2A1E", under="#8D8A85", wear=0.62, rough=0.46, rust=0.45, bump=0.2)
style("bg_motor", like="fs_sea", a="#5E6A54", b="#48523F", under="#9A968C", wear=0.55, rough=0.5, rust=0.42, bump=0.22)
style("bg_wheel", like="iron_cast", a="#45484A", b="#34373A", under="#A9A7A2", wear=0.68, rough=0.5, metal=0.6, rust=0.16, bump=0.28, **N)
style("bg_spoke", like="fs_knob", a="#D23A26", b="#B22C1E", wear=0.35, rust=0.05)
style("bg_teeth", like="steel", a="#8C9092", b="#6A6E70", under="#E4E7E7", wear=0.75, rough=0.32, metal=0.6, rust=0.22, bump=0.2, grime=0.7, edge=0.005, dust=0.0, streaks=0.0)
style("bg_bucket", like="tin", a="#9DA3A2", b="#7F8685", under="#D6DAD9", wear=0.55, rough=0.42, metal=0.5, rust=0.42, bump=0.2, grime=0.7, edge=0.005, dust=0.0, streaks=0.4)
style("bg_hole", kind="plain", a="#1E1310", b="#130C0A", under="#2C1C17", wear=0.0, rough=0.6, bump=0.3, grime=0.2, edge=0.002, dust=0.0, streaks=0.0)
style("bg_mash", kind="plain", a="#A04A3E", b="#7C302A", under="#C9867A", wear=0.0, rough=0.24, bump=0.4, grime=0.0, edge=0.003, dust=0.0, streaks=0.0)
style("bg_cable", kind="plain", a="#26231F", b="#1B1916", under="#4A453E", wear=0.3, rough=0.6, bump=0.1, grime=0.4, edge=0.002, dust=0.0, streaks=0.0)
style("bg_fin", kind="plain", a="#6F93A8", b="#4F7389", under="#C4D6DE", wear=0.3, rough=0.25, bump=0.2, grime=0.0, edge=0.002, dust=0.0, streaks=0.0)


def _inside(m):
    layer(m, "#DADCD8", lambda n: n.ramp(n.noise(n.vec(n.pos, (60.0, 60.0, 7.0)), 1.0, 3.0), 0.58, 0.70, 0.55), rough=0.30, depth=-0.0006)       # scratched by what slides down
    layer(m, "#5A1F18", lambda n: n.mul(n.ramp(n.m("ADD", n.xyz(n.pos)[2], n.mul(n.noise(n.vec(n.pos, (16.0, 16.0, 3.0)), 1.0, 4.0), 0.26)), 1.10, 0.99), 0.72), rough=0.26, keep=0.5)
    fs.spots(m, "#7C2A20", 17.0, 0.60, 0.66, 0.6)


def _teeth(m):
    layer(m, "#6A241C", lambda n: n.ramp(n.noise(n.pos, 13.0, 4.0), 0.50, 0.62, 0.65), rough=0.25, keep=0.4)
    fs.ao(m, "#2A0F0C", 0.03, 0.8)


def _mash(m):
    fs.spots(m, "#DDAA97", 42.0, 0.60, 0.66, 0.85, 0.003)
    fs.spots(m, "#5E1C1A", 30.0, 0.60, 0.70, 0.75, -0.003)
    layer(m, "#CFE0E6", lambda n: n.mul(n.ramp(n.cells(n.pos, 70.0), 0.24, 0.18), n.ramp(n.noise(n.pos, 11.0, 2.0), 0.54, 0.60), 0.9), rough=0.12, depth=0.0010)       # scales
    fs.lit(m, "#D9786A", 0.30)
    fs.ao(m, "#3A100E", 0.03, 0.7)


COATS.update({"bg_inside": _inside, "bg_teeth": _teeth, "bg_mash": _mash})


# ---- helpers --------------------------------------------------------------------------------------------------------
def angle(a, p, q, corner, w=0.042, t=0.0055, mat="bg_angle", bow=0.0):
    """An L of steel from p to q; its corner line runs there, its legs point to the two directions in corner"""
    p, q = Vector(p), Vector(q)
    d = (q - p).normalized()
    u = Vector(corner[0])
    u = (u - d * u.dot(d)).normalized()
    v = Vector(corner[1])
    v = (v - d * v.dot(d) - u * (v - d * v.dot(d)).dot(u)).normalized()
    L = [(0, 0), (w, 0), (w, t), (t, t), (t, w), (0, w)]
    rows = [[p.lerp(q, f) + u * (x + bow * sin(PI * f)) + v * y for x, y in L] for f in ((0, 0.5, 1) if bow else (0, 1))]
    a.loft(rows, mat, angle=0.6)


def nuts(a, pts, n, r=0.0095, mat="fs_rust"):
    for p in pts:
        q = Vector((0, 0, 1)).rotation_difference(Vector(n)).to_matrix().to_4x4() @ Rot(a.rng.uniform(0, 1), 4, "Z")
        a.lathe([(r * 1.04, -0.001), (r * 0.94, r * 0.8), (0, r * 0.86)], p, mat, q, segs=6)


def weld(a, pts, r=0.0052):
    """A lumpy seam"""
    a.worm(pts, [r * a.rng.uniform(0.75, 1.3) for _ in pts], "fs_nail", segs=4, ends=0.2)


def hull(circles, n=20):
    """The outline of a belt round circles (u, v, r)"""
    P = sorted({(round(u + r * cos(2 * PI * k / n), 5), round(v + r * sin(2 * PI * k / n), 5)) for u, v, r in circles for k in range(n)})
    turn = lambda o, p, q: (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    out = []
    for part in (P, P[::-1]):
        H = []
        for p in part:
            while len(H) > 1 and turn(H[-2], H[-1], p) <= 1e-9:
                H.pop()
            H.append(p)
        out += H[:-1]
    return out


def polar(g, w, h, k):
    """The radius of a rounded box (k small: rounder) in the direction g"""
    return ((abs(cos(g)) / w) ** k + (abs(sin(g)) / h) ** k) ** (-1 / k)


# ---- the funnel and what is below it ----------------------------------------------------------------------------------
SEG = 28
FRONT = -PI / 2


def far(g, c):
    return abs((g - c + PI) % (2 * PI) - PI)


def rim_z(g):
    """The drum was cut lower at the front, where the fish go in"""
    f = max(0.0, 1 - far(g, FRONT) / 1.15)
    return 1.112 - 0.040 * f * f * (3 - 2 * f) + 0.003 * sin(3 * g)


def drum(g, v, out=0.0):
    """v 0..1 from the seam to the rim"""
    z = 0.945 + (rim_z(g) - 0.945) * v
    r = 0.256 + 0.0035 * noise.noise(Vector((cos(g) * 2.0, sin(g) * 2.0, z * 7)))
    r += 0.0085 * math.exp(-((z - 1.030) / 0.0085) ** 2)                                            # the bead every drum has
    for c, h, deep, wide, high in ((-2.35, 0.995, 0.026, 0.30, 0.035), (0.25, 1.075, 0.018, 0.26, 0.040), (1.9, 0.985, 0.020, 0.34, 0.030)):
        r -= deep * math.exp(-(far(g, c) / wide) ** 2 - ((z - h) / high) ** 2)
    return Vector(((r + out) * cos(g), (r + out) * sin(g), z))


def funnel(a):
    G = [2 * PI * k / SEG for k in range(SEG)]
    V = (0.0, 0.22, 0.42, 0.50, 0.58, 0.78, 1.0)

    def low(z, w, h, k, mix, out=0.0):
        """Between the round drum and the box of the rollers"""
        return [Vector(((r + out) * cos(g), (r + out) * sin(g), z)) for g in G for r in ((1 - mix) * 0.256 + mix * polar(g, w, h, k),)]
    out = lambda p: Vector((p.x, p.y, 0))
    into = lambda p: Vector((-p.x, -p.y, 0.3))
    R = [[drum(g, v) for g in G] for v in V]
    a.grid(R, "bg_drum", lambda i, k: (G[k] * 0.256, R[i][k].z, 0.0), loop=True, to=out, crease=1.2)
    S = [low(0.945, 0.196, 0.180, 9, 0.0, 0.004), low(0.915, 0.196, 0.180, 9, 0.42, 0.002), low(0.878, 0.196, 0.180, 9, 1.0), low(0.752, 0.196, 0.180, 12, 1.0)]
    a.grid(S, "bg_drum", lambda i, k: (G[k] * 0.22, S[i][k].z, 0.0), loop=True, to=out, crease=0.5)
    with a.fine(1.15):
        I = [[drum(g, v, -0.006) for g in G] for v in V[::-1]] + [low(0.915, 0.176, 0.164, 9, 0.45, -0.005), low(0.880, 0.176, 0.164, 11, 1.0), low(0.752, 0.176, 0.164, 14, 1.0)]
        a.grid(I, "bg_inside", lambda i, k: tuple(I[i][k]), loop=True, to=into, crease=0.6)
    with a.fine(0.4):
        a.box((0.345, 0.32, 0.006), (0, 0, 0.756), "bg_hole", bevel=0.0)
    a.tube([drum(g, 1.0, -0.003) + Vector((0, 0, 0.002)) for g in G], 0.0095, "bg_drum", segs=5, closed=True)
    for k in range(6):                                                                              # the cone was cut into petals, bent and welded
        g = 0.35 + k * PI / 3
        p = lambda z, m: Vector((((1 - m) * 0.258 + m * polar(g, 0.196, 0.180, 9)) * cos(g), ((1 - m) * 0.258 + m * polar(g, 0.196, 0.180, 9)) * sin(g), z))
        weld(a, [p(0.942, 0.0), p(0.921, 0.32), p(0.900, 0.66), p(0.880, 0.98)], 0.0062)
    g0 = -1.05                                                                                      # a patch over a hole
    rows = [[drum(g0 + (u - 0.5) * 0.50, 0.12 + 0.62 * v, 0.0080 + 0.002 * (u in (0, 1))) for u in (0, 0.25, 0.5, 0.75, 1)] for v in (0, 0.33, 0.66, 1)]
    a.grid(rows, "fs_patch", lambda i, k: tuple(rows[i][k]), to=out, crease=1.2)
    for u in (0.07, 0.5, 0.93):
        for v in (0.07, 0.93):
            g = g0 + (u - 0.5) * 0.50
            a.nail(drum(g, 0.12 + 0.62 * v, 0.0100), (cos(g), sin(g), 0), 0.0075)
    for g in (0.45, PI - 0.45):                                                                      # handles of round bar at its sides, to lift it off
        c, t = drum(g, 0.24, 0.0), Vector((-sin(g), cos(g), 0))
        o = Vector((cos(g), sin(g), 0))
        a.tube(g98._curve([c - t * 0.055, c - t * 0.052 + o * 0.030, c + o * 0.040, c + t * 0.052 + o * 0.030, c + t * 0.055], 1), 0.0062, "bg_angle", segs=5)
    # the bearings of the rollers: on the left caps, on the right a cover over their gears
    for y in (-0.070, 0.070):
        with hard(a, 0.6):
            a.lathe([(0.046, 0.190), (0.046, 0.206), (0.034, 0.212), (0.030, 0.226), (0.016, 0.230), (0, 0.230)], (0, y, 0.840), "bg_wheel", Rot(-PI / 2, 4, "Y"), segs=14)
        for g in (0.8, 2.35, 3.95, 5.5):
            a.nail((-0.2065, y + 0.040 * cos(g), 0.840 + 0.040 * sin(g)), (-1, 0, 0), 0.0065)
    a.plate(hull([(-0.070, 0.828, 0.055), (0.070, 0.828, 0.055), (0.0, 0.700, 0.045)], 14), 0.194, 0.240, "bg_red", bevel=0.007, axis="X")
    nuts(a, [(0.240, y, z) for y, z in ((-0.092, 0.852), (0.092, 0.852), (0.0, 0.690))], (1, 0, 0), 0.0075)


def barrel(a):
    """The cast body with the screw, its spout, and what comes out of it"""
    with hard(a, 0.55):
        a.lathe([(0.0, -0.252), (0.050, -0.252), (0.056, -0.236), (0.112, -0.234), (0.116, -0.228), (0.116, -0.209), (0.090, -0.200), (0.086, -0.120), (0.099, -0.095), (0.099, 0.095), (0.086, 0.120), (0.090, 0.200),
                 (0.116, 0.209), (0.116, 0.230), (0.0, 0.236)], (0, 0, SHAFT), "fs_sea", TO_X, segs=18)
    nuts(a, [(-0.234, 0.098 * cos(g), SHAFT + 0.098 * sin(g)) for g in (2 * PI * k / 6 + 0.3 for k in range(6))], (-1, 0, 0), 0.0095)
    S = lambda w, h, z, k: [Vector((polar(g, w, h, k) * cos(g), polar(g, w, h, k) * sin(g), z)) for g in (2 * PI * k_ / 20 for k_ in range(20))]
    a.loft([S(0.186, 0.168, 0.762, 9), S(0.186, 0.168, 0.744, 9), S(0.150, 0.132, 0.738, 7), S(0.112, 0.092, 0.706, 5), S(0.100, 0.078, 0.660, 4)], "fs_sea", angle=0.7)
    nuts(a, [(x, y, 0.738) for x in (-0.165, 0.165) for y in (-0.145, 0.145)], (0, 0, -1), 0.0085)
    for s in (-1, 1):                                                                               # feet on the frame
        for x in (-0.135, 0.135):
            a.loft([[Vector((x + u * 0.030, s * (y + v), z)) for u, v in ((-1, 0), (1, 0), (1, 0.030), (-1, 0.030))] for y, z in ((0.040, 0.560), (0.075, 0.548), (0.105, 0.532))], "fs_sea", angle=0.6)
            a.box((0.078, 0.075, 0.012), (x, s * 0.128, 0.531), "fs_sea", bevel=0.003)
            nuts(a, [(x, s * 0.146, 0.537)], (0, 0, 1), 0.0095)
    # spout
    with hard(a, 0.6):
        a.lathe([(0.066, 0.070), (0.088, 0.096), (0.090, 0.102), (0.090, 0.128), (0.086, 0.133), (0.060, 0.135)], (0, 0, SHAFT), "fs_sea", Rot(PI / 2, 4, "X"), segs=18)
    nuts(a, [(0.077 * cos(g), -0.133, SHAFT + 0.077 * sin(g)) for g in (0.52, 1.57, 2.62, 3.67, 5.76)], (0, -1, 0), 0.0085)
    path, rad = [(0, -0.125, SHAFT), (0, -0.175, 0.617), (0, -0.225, 0.603), (0, -0.268, 0.572), (0, -0.294, 0.535)], [0.062, 0.058, 0.055, 0.054, 0.055]
    P, rows = [Vector(p) for p in path], []
    for i, p in enumerate(P):
        d = (P[min(i + 1, 4)] - P[max(i - 1, 0)]).normalized()
        up = d.cross(Vector((1, 0, 0))).normalized()
        rows.append([p + (Vector((1, 0, 0)) * cos(2 * PI * k / 14) + up * sin(2 * PI * k / 14)) * rad[i] for k in range(14)])
    end = (P[4] - P[3]).normalized()
    ring = lambda r, along: [P[4] + end * along + (Vector((1, 0, 0)) * cos(2 * PI * k / 14) + end.cross(Vector((1, 0, 0))).normalized() * sin(2 * PI * k / 14)) * r for k in range(14)]
    rows += [ring(0.061, 0.002), ring(0.063, 0.008), ring(0.061, 0.014), ring(0.049, 0.014)]
    a.grid(rows, "fs_sea", lambda i, k: tuple(rows[i][k]), loop=True, crease=0.7)
    deep = [ring(0.049, 0.014), ring(0.046, -0.018)]
    a.grid(deep, "bg_hole", lambda i, k: tuple(deep[i][k]), loop=True, to=lambda p: P[4] - p)
    c = P[4]                                                                                        # it is never quite clean
    lump(a, c - end * 0.012, (0.043, 0.043, 0.024), 3.0, Vector((0, 0, 1)).rotation_difference(end))
    for x, y, L in ((-0.014, -0.004, 0.036), (0.016, 0.008, 0.022)):
        a.worm([c + Vector((x, y, -0.004)), c + Vector((x * 1.1, y - 0.002, -0.004 - L * 0.6)), c + Vector((x * 1.15, y - 0.002, -0.004 - L))], [0.012, 0.009, 0.007], "bg_mash", segs=6, ends=0.7)


def lump(a, at, size, seed, turn=None):
    t = bmesh.new()
    bmesh.ops.create_icosphere(t, subdivisions=1, radius=1.0)
    for v in t.verts:
        k = 1 + 0.38 * noise.noise(v.co * 1.7 + Vector((seed * 7.3, seed, 0)))
        v.co = Vector((v.co.x * size[0] * k, v.co.y * size[1] * k, v.co.z * size[2] * k))
    a.add(t, "bg_mash", at, turn.to_matrix().to_4x4() if turn else (0, 0, seed), smooth=True)


# ---- the stand ------------------------------------------------------------------------------------------------------
def stand(a):
    TOP = 0.525
    for sx in (-1, 1):
        for sy in (-1, 1):
            foot, head = Vector((sx * 0.285, sy * 0.250, 0.008)), Vector((sx * 0.255, sy * 0.215, TOP))
            angle(a, foot, head, ((-sx, 0, 0), (0, -sy, 0)), 0.046, bow=0.004 if (sx, sy) == (1, -1) else 0.0)
            a.box((0.085, 0.085, 0.008), (sx * 0.275, sy * 0.240, 0.004), "bg_angle", rot=(0, 0, 0.12 * sx), bevel=0.0)
            # posts that carry the box of the rollers
            angle(a, (sx * 0.190, sy * 0.172, TOP - 0.004), (sx * 0.190, sy * 0.172, 0.748), ((-sx, 0, 0), (0, -sy, 0)), 0.034, 0.005)
            a.plate([(sx * 0.188, TOP), (sx * 0.252, TOP), (sx * 0.188, 0.592)], sy * 0.186, sy * 0.191, "bg_angle", bevel=0.0)                         # a gusset, welded on
    for s in (-1, 1):
        angle(a, (-0.262, s * 0.222, TOP), (0.262, s * 0.222, TOP), ((0, -s, 0), (0, 0, -1)), 0.044)
        angle(a, (s * 0.262, -0.216, TOP - 0.001), (s * 0.262, 0.216, TOP - 0.001), ((-s, 0, 0), (0, 0, -1)), 0.044)
        a.box((0.044, 0.41, 0.007), (s * 0.135, 0, TOP - 0.004), "bg_angle", bevel=0.0)                                                                   # what the barrel stands on
        angle(a, (-0.268, s * 0.243, 0.130), (0.268, s * 0.243, 0.130), ((0, -s, 0), (0, 0, -1)), 0.036, 0.005)
        nuts(a, [(sx * 0.255, s * 0.245, 0.112) for sx in (-1, 1)], (0, s, 0))
        nuts(a, [(sx * 0.232, s * 0.224, 0.502) for sx in (-1, 1)], (0, s, 0))
    a.box((0.030, 0.006, 0.62), (0, 0.250, 0.320), "bg_angle", rot=(0.035, 0.98, 0), bevel=0.0)                                                           # a brace of flat steel at the back
    # shelf: three boards, longer at the front, on two blocks
    with a.fine(0.85):
        for x, w, m, L in ((-0.165, 0.158, "fs_grey", 0.700), (0.0, 0.160, "fs_blue", 0.716), (0.165, 0.156, "fs_grey", 0.694)):
            a.box((w, L, 0.024), (x, -0.112, 0.144), m, rot=(0, 0, a.rng.uniform(-0.01, 0.01)), bevel=0.004)
            for y in (-0.232, 0.222):
                for u in (-0.045, 0.045):
                    a.nail((x + u, y + a.rng.uniform(-0.006, 0.006), 0.1562), r=0.008)
        for x, m in ((-0.150, "fs_dark"), (0.155, "fs_new")):
            a.box((0.090, 0.070, 0.130), (x, -0.412, 0.066), m, rot=(0, 0, 0.1 * (1 if x > 0 else -1)), bevel=0.005)


def bucket(a):
    n = 20

    def side(g, v, out=0.0):
        r = 0.096 + 0.040 * v + 0.003 * noise.noise(Vector((cos(g) * 1.5, sin(g) * 1.5, v * 3)))
        for c, h, deep in ((-1.0, 0.55, 0.020), (-2.5, 0.30, 0.013), (0.7, 0.75, 0.012)):
            r -= deep * math.exp(-(far(g, c) / 0.42) ** 2 - ((v - h) / 0.20) ** 2)
        return BUCKET + Vector(((r + out) * cos(g), (r + out) * sin(g), 0.250 * v + 0.004 * sin(2 * g) * v))
    G = [2 * PI * k / n for k in range(n)]
    out = [[side(g, v) for g in G] for v in (0.0, 0.10, 0.35, 0.60, 0.82, 1.0)]
    a.grid(out, "bg_bucket", lambda i, k: tuple(out[i][k]), loop=True, to=lambda p: Vector((p.x, p.y - BUCKET.y, 0)))
    v0 = (MASH - 0.022 - BUCKET.z) / 0.250
    inn = [[side(g, v, -0.003) for g in G] for v in (1.0, 0.86, v0)]
    a.grid(inn, "bg_inside", lambda i, k: tuple(inn[i][k]), loop=True, to=lambda p: Vector((-p.x, BUCKET.y - p.y, 0)))
    a.tube([side(g, 1.0, 0.001) for g in G], 0.0055, "bg_bucket", segs=4, closed=True)
    for s in (0, PI):                                                                               # ears and the bail, fallen to the front
        e = side(s, 0.90, 0.002)
        a.box((0.006, 0.030, 0.036), e, "fs_rust", bevel=0.0015)
    e0, e1 = side(PI, 0.92, 0.007), side(0, 0.92, 0.007)
    a.tube([e0.lerp(e1, (1 - cos(g)) / 2) + Vector((0, -0.151 * sin(g), -0.030 * sin(g))) for g in (PI * k / 9 for k in range(10))], 0.0036, "fs_rust", segs=4)
    # fish mash
    M = [[Vector((BUCKET.x, BUCKET.y + 0.010, MASH + 0.012))]]
    for q, z in ((0.40, 0.007), (0.75, -0.001), (1.0, -0.010)):
        M.append([BUCKET + Vector(((side(g, 0.76) - BUCKET).x * q * 0.985, (side(g, 0.76) - BUCKET).y * q * 0.985, MASH - BUCKET.z + z + 0.012 * noise.noise(Vector((cos(g) * q * 4, sin(g) * q * 4, 9))))) for g in G])
    with a.fine(1.3):
        a.grid(M, "bg_mash", lambda i, k: tuple(M[i][min(k, len(M[i]) - 1)]), loop=True, to=lambda p: Vector((0, 0, 1)), crease=3.0)
        for i, (x, y, r) in enumerate(((0.030, 0.045, 0.019), (-0.045, 0.030, 0.015), (0.060, -0.020, 0.016), (-0.020, -0.055, 0.020))):
            lump(a, BUCKET + Vector((x, y, MASH - BUCKET.z + 0.004)), (r * 1.3, r, r * 0.75), i + 1.0)
        # a tail that did not go through the rollers
        base = BUCKET + Vector((-0.030, 0.000, MASH - BUCKET.z))
        with a.moved(T(base) @ Rot(0.35, 4, "X") @ Rot(-0.30, 4, "Y") @ Rot(-0.25, 4, "Z") @ Matrix.Scale(1.3, 4)):
            a.worm([(0, 0, -0.012), (0, 0, 0.018), (0, 0, 0.046)], [0.014, 0.010, 0.006], "bg_fin", segs=6, squash=0.5)
            a.plate([(0.0, 0.026), (0.010, 0.030), (0.024, 0.048), (0.035, 0.074), (0.015, 0.058), (0.0, 0.052), (-0.015, 0.060), (-0.037, 0.078), (-0.024, 0.049), (-0.010, 0.030)], -0.0016, 0.0016, "bg_fin", bevel=0.0)


def drive(a):
    """The motor, the guard over its belt, the battery it runs on, the switch"""
    m = MOTOR
    prof = [(0.0, -0.118), (0.040, -0.118), (0.066, -0.108), (0.076, -0.092), (0.076, -0.080)]
    for k in range(4):
        x = -0.068 + 0.038 * k
        prof += [(0.087, x + 0.004), (0.075, x + 0.021)]
    prof += [(0.077, 0.084), (0.070, 0.098), (0.044, 0.108), (0.020, 0.112), (0.020, 0.200)]
    with hard(a, 0.5):
        a.lathe(prof, m, "bg_motor", TO_X, segs=14)
    a.box((0.150, 0.120, 0.016), (m.x, m.y, 0.166), "bg_angle", bevel=0.002)
    for s in (-1, 1):
        a.box((0.110, 0.020, 0.050), (m.x, m.y + s * 0.045, 0.192), "bg_motor", bevel=0.0)
    a.box((0.075, 0.060, 0.034), (m.x - 0.010, m.y - 0.010, m.z + 0.096), "bg_motor", bevel=0.005)
    nuts(a, [(m.x - 0.010 + s * 0.026, m.y - 0.010, m.z + 0.113) for s in (-1, 1)], (0, 0, 1), 0.0055)
    # belt guard: a deep pressed cover, with slots and a strap that holds it to the frame
    a.plate(hull([(m.y, m.z, 0.076), (0.0, SHAFT, 0.104)], 18), 0.250, 0.306, "bg_red", bevel=0.010, axis="X")
    a.plate(hull([(m.y, m.z, 0.050), (0.0, SHAFT, 0.074)], 12), 0.304, 0.3095, "bg_red", bevel=0.003, axis="X")
    up = (Vector((0, 0, SHAFT)) - Vector((0, m.y, m.z))).normalized()
    side = Vector((0, up.z, -up.y))
    for k in range(5):
        c = Vector((0.3098, m.y, m.z)) + up * (0.085 + 0.046 * k)
        beam(a, c - side * 0.034, c + side * 0.034, 0.012, 0.002, "bg_hole", up=(1, 0, 0), bevel=0.0)
        beam(a, c - side * 0.036 + up * 0.0085, c + side * 0.036 + up * 0.0085, 0.006, 0.008, "bg_red", up=(1, 0, 0), bevel=0.0)
    with hard(a, 0.6):
        a.lathe([(0.026, 0.300), (0.026, 0.316), (0.020, 0.320), (0, 0.320)], (0, 0, SHAFT), "bg_wheel", TO_X, segs=12)
    nuts(a, [(0.308, p.y, p.z) for p in (Vector((0, 0.0, SHAFT + 0.088)), Vector((0, -0.088, SHAFT)), Vector((0, m.y - 0.056, m.z - 0.022)), Vector((0, m.y + 0.060, m.z + 0.010)))], (1, 0, 0), 0.0085)
    # battery
    b = Vector((-0.165, 0.130, 0.157))
    with a.moved(T(b) @ Rot(0.12, 4, "Z")):
        a.box((0.150, 0.118, 0.112), (0, 0, 0.056), "fs_iron", bevel=0.005)
        a.box((0.156, 0.124, 0.018), (0, 0, 0.120), "fs_knob", bevel=0.004)
        for s in (-1, 1):
            a.cyl(0.009, 0.018, (s * 0.050, -0.030, 0.137), "fs_brass", segs=8)
            a.box((0.026, 0.018, 0.009), (s * 0.050, -0.030, 0.143), "fs_rust", rot=(0, 0, 0.3 * s), bevel=0.0)
    # switch at the front of the frame
    s = Vector((0.205, -0.243, 0.468))
    a.box((0.078, 0.036, 0.104), s, "bg_motor", bevel=0.006)
    with hard(a, 0.6):
        a.lathe([(0.012, 0.0), (0.012, 0.012), (0.021, 0.014), (0.021, 0.022), (0.014, 0.028), (0, 0.029)], s + Vector((0, -0.017, 0.022)), "fs_knob", Rot(PI / 2, 4, "X"), segs=12)
        a.lathe([(0.014, 0.0), (0.014, 0.006), (0.009, 0.007), (0.009, 0.013), (0, 0.014)], s + Vector((0, -0.017, -0.026)), "fs_brass", Rot(PI / 2, 4, "X"), segs=10)
    cur = g98._curve
    a.tube(cur([s + Vector((0, 0.004, -0.050)), (0.206, -0.225, 0.330), (0.190, -0.120, 0.215), (0.130, -0.010, 0.215), (0.110, 0.055, 0.330), (0.072, 0.090, 0.362)], 2), 0.0055, "bg_cable", segs=4)
    a.tube(cur([b + Vector((0.055, -0.024, 0.142)), b + Vector((0.075, -0.080, 0.190)), (-0.030, 0.040, 0.310), (0.010, 0.090, 0.358)], 3), 0.0048, "fs_knob", segs=4)
    a.tube(cur([b + Vector((-0.045, -0.036, 0.142)), b + Vector((0.010, -0.110, 0.200)), (-0.040, 0.020, 0.280), (0.000, 0.080, 0.352)], 3), 0.0048, "bg_cable", segs=4)


# ---- what turns -----------------------------------------------------------------------------------------------------
def wheel(a):
    """Round X; the outside of the machine is -x"""
    with hard(a, 0.5):
        a.lathe([(0.203, -0.013), (0.214, -0.021), (0.240, -0.018), (0.240, 0.018), (0.214, 0.021), (0.203, 0.013), (0.203, -0.013)], (0, 0, 0), "bg_wheel", TO_X, segs=28)
        a.lathe([(0, -0.040), (0.026, -0.040), (0.036, -0.034), (0.040, -0.026), (0.040, 0.026), (0.034, 0.034), (0.017, 0.036), (0.017, 0.112)], (0, 0, 0), "bg_wheel", TO_X, segs=14)
    for k in range(5):
        with a.moved(Rot(2 * PI * k / 5, 4, "X")):
            rows = []
            for f in (0.0, 0.33, 0.66, 1.0):                                                       # bent spokes, thinner outwards
                z, y = 0.030 + 0.178 * f, 0.022 * sin(PI * f)
                w, t = 0.019 - 0.006 * f, 0.0115 - 0.003 * f
                rows.append([Vector((t * u, y + w * v, z)) for u, v in ((-1, -0.45), (-0.45, -1), (0.45, -1), (1, -0.45), (1, 0.45), (0.45, 1), (-0.45, 1), (-1, 0.45))])
            a.loft(rows, "bg_spoke" if k == 0 else "bg_wheel", angle=0.9, caps=False)
    with a.moved(Rot(2 * PI * 0.5 / 5, 4, "X") @ T((0, 0, 0.196))):                                  # the crank: from the days before the motor
        a.box((0.016, 0.046, 0.044), (-0.012, 0, 0.008), "bg_wheel", bevel=0.004)
        a.lathe([(0.0085, -0.018), (0.0085, -0.034), (0.014, -0.036), (0.0165, -0.050), (0.0175, -0.080), (0.0155, -0.108), (0.011, -0.116), (0, -0.117)], (0, 0, 0.008), "fs_new", TO_X, segs=10)
        a.cyl(0.0125, 0.005, (-0.034, 0, 0.008), "fs_rust", rot=TO_X, segs=8)
    nuts(a, [(-0.040, 0, 0)], (-1, 0, 0), 0.017)


def roller(a):
    """Seven teeth to a disc, every second disc half a tooth on: two of them turning against each other then never touch"""
    n, p = 7, 2 * PI / 7
    with a.fine(1.2):
        for i in range(5):
            x = -0.126 + 0.063 * i
            pts = []
            for k in range(n):
                g = p * (k + 0.5 * (i % 2))
                for d, r in ((-0.30, 0.054), (-0.085, 0.0775), (0.085, 0.0775), (0.30, 0.054)):
                    pts.append((r * cos(g + d * p), r * sin(g + d * p)))
            rows = [[Vector((x + dx, u * q, v * q)) for u, v in pts] for dx, q in ((-0.0205, 0.90), (-0.0150, 1.0), (0.0150, 1.0), (0.0205, 0.90))]
            a.loft(rows, "bg_teeth", angle=0.45)
        with hard(a, 0.6):
            a.lathe([(0.038, -0.160), (0.038, 0.160)], (0, 0, 0), "bg_teeth", TO_X, segs=10)
            a.lathe([(0.020, -0.180), (0.020, 0.180)], (0, 0, 0), "bg_wheel", TO_X, segs=8)


def Grinder(bake):
    a = fs.Work("SM_BaitGrinder", 199)
    with a.piece("SM_BaitGrinder"):
        funnel(a)
        barrel(a)
        with a.fine(0.8):
            stand(a)
        bucket(a)
        with a.fine(0.85):
            drive(a)
    with a.piece("SM_BaitGrinder_Wheel", T((-1.7, 0, 0.62))):
        wheel(a)
    with a.piece("SM_BaitGrinder_Rollers", T((1.7, 0, 0.62))):
        roller(a)
    o = a.split(2048, bake)
    o["SM_BaitGrinder_Wheel"].matrix_world = T(WHEEL) @ Rot(0.25, 4, "X")
    r = o["SM_BaitGrinder_Rollers"]
    r.matrix_world = T(ROLLERS[0]) @ Rot(0.2, 4, "X")
    q = bpy.data.objects.new("second", r.data)
    bpy.context.scene.collection.objects.link(q)
    q.matrix_world = T(ROLLERS[1]) @ Rot(-0.2, 4, "X")
    print("[G199] all: %d tris (the roller counted once)" % sum(len(p.vertices) - 2 for x in o.values() for p in x.data.polygons))
    tk.studio("Grinder_front", (-1.35, -2.25, 1.55), (-0.03, -0.06, 0.55), size=(1100, 1200), lens=62)
    tk.studio("Grinder_right", (1.95, -1.75, 1.35), (0, -0.06, 0.55), size=(1100, 1200), lens=62)
    tk.studio("Grinder_back", (1.2, 2.3, 1.5), (0, 0, 0.55), size=(1100, 1200), lens=62)
    tk.studio("Grinder_player", (0.25, -1.05, 1.68), (0, -0.05, 0.86), size=(1200, 900), lens=38)
    tk.studio("Grinder_spout", (-0.50, -1.00, 0.82), (0, -0.28, 0.42), size=(1100, 900), lens=60)
    tk.studio("Grinder_down", (0.0, -0.33, 1.75), (0, -0.02, 0.9), size=(1000, 900), lens=48)


if __name__ == "__main__":
    fs.OUT = tk.OUT = kit.OUT = OUT
    kit.TEX = os.path.join(OUT, "Textures")
    fs.LOOK = tk.LOOK = kit.PREVIEW = LOOK
    for d_ in (OUT, kit.TEX, LOOK):
        os.makedirs(d_, exist_ok=True)
    Grinder("bake" in tk.words())
