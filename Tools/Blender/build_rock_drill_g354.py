"""
G-354: the runaway drill of the mine and the hard stone it splits.

  blender --background --factory-startup --python Tools/Blender/build_rock_drill_g354.py -- [names] [bake]
  names: RockDrill RockDrill_Bit RockDrill_Cord HardStone_L HardStone_R HardStone_Crack; without bake: only pictures (Saved/RockDrillG354)
SourceArt/Art/Props/Drill: SM_Drill_<Name>.fbx, Textures/T_Drill_<Name>_{BC,N,ORM}.png

Built with the front to -y and turned at the export: in Unreal the bit points along +X, the origin is in the middle of the underside. The bit has the origin of
the machine, the cord's handle its own. The halves of the stone and the glowing crack share one origin: the middle of the stone's foot, the
hole for the bit looks along +X, HOLE_Z over the ground. The crack brings its own paint: U = 0 at the hole .. 1 behind the stone.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_bag_shop_g238 as shop                                                                 # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_bag_shop_g238 import FRONT, NEAR, Made, layer, line                                     # noqa: E402
from build_workzones_g35_kit import COATS                                                          # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
Rot, T = Matrix.Rotation, Matrix.Translation
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Drill")
shop.LOOK = LOOK = os.path.join(kit.ROOT, "Saved", "RockDrillG354")
BACK, SIDE = Rot(-PI / 2, 4, "X"), Rot(PI / 2, 4, "Y")                                             # an axis that looks back, to +x

style("rd_paint", like="paint_red", a="#C9871E", b="#9C6212", under="#8E9194", wear=0.75, rough=0.48, metal=0.0, rust=0.35, bump=0.25, grime=0.7, **NEAR)
style("rd_red", like="paint_red", a="#9E2B1F", b="#75190F", under="#8E9194", wear=0.7, rough=0.45, metal=0.0, rust=0.3, bump=0.2, grime=0.6, **NEAR)
style("rd_iron", like="iron_cast", a="#54504C", b="#3A3735", under="#A39E97", wear=0.65, rough=0.62, metal=0.7, rust=0.35, bump=0.35, **NEAR)
style("rd_steel", like="steel_dark", a="#7A8084", b="#5D6367", under="#C9CFD2", wear=0.65, rough=0.36, metal=0.88, rust=0.08, bump=0.14, **NEAR)
style("rd_bright", like="steel_dark", a="#C4C9CB", b="#A3A9AC", under="#F0F3F4", wear=0.6, rough=0.42, metal=0.35, rust=0.04, bump=0.12, **NEAR)
style("rd_soot", like="steel_rusty", a="#4A3A30", b="#2E241E", under="#8A6E58", wear=0.5, rough=0.86, metal=0.35, rust=0.6, bump=0.4, **NEAR)
style("rd_rubber", kind="plain", a="#2A2826", b="#1B1A19", under="#5B5651", wear=0.5, rough=0.8, bump=0.25, grime=0.5, **NEAR)
style("rd_tape", kind="plain", a="#B9AE93", b="#94896E", under="#DDD3BA", wear=0.5, rough=0.9, bump=0.35, grime=0.8, **NEAR)
style("rd_rock", kind="plain", a="#4B4F58", b="#333740", under="#7D8490", wear=0.85, rough=0.90, bump=1.2, grime=0.55, dust=0.0, streaks=0.0, edge=0.016)
style("rd_core", kind="plain", a="#8C8A86", b="#6C6B69", under="#BDBAB3", wear=0.5, rough=0.86, bump=1.3, grime=0.15, dust=0.0, streaks=0.0, edge=0.010)
style("rd_chalk", kind="plain", a="#E8E2CF", b="#C9C1A9", under="#FFFFFF", wear=0.5, rough=0.98, bump=0.5, grime=0.3, **NEAR)
style("rd_hole", kind="plain", a="#17181B", b="#0D0E10", under="#26282C", wear=0.1, rough=0.95, bump=0.3, grime=0.1, **NEAR)


def _rock(m):
    """Hard and dark, pale specks, thin pale veins, chipped edges"""
    layer(m, "#9AA3B2", lambda N: N.ramp(N.noise(N.pos, 60.0, 3.0), 0.66, 0.74, 0.75), keep=0.3)
    layer(m, "#20232A", lambda N: N.ramp(N.noise(N.pos, 3.4, 6.0, 0.6), 0.50, 0.66, 0.55), keep=0.4)
    layer(m, "#A7ADB8", lambda N: N.mul(line(N, N.noise(N.pos, 2.3, 6.0, 0.6), 0.47, 0.006), 0.6), depth=0.002, keep=0.4)
    layer(m, "#14161A", lambda N: N.mul(line(N, N.noise(N.pos, 4.1, 7.0, 0.66), 0.53, 0.008), 0.85), depth=-0.008, keep=0.3)


def _core(m):
    """Freshly split: pale, glittering, with threads of ore"""
    layer(m, "#5A5B60", lambda N: N.ramp(N.noise(N.pos, 7.0, 6.0, 0.62), 0.50, 0.64, 0.6), keep=0.4)
    layer(m, "#F2EFE6", lambda N: N.ramp(N.noise(N.pos, 70.0, 3.0), 0.66, 0.72, 0.8), keep=0.2)
    layer(m, "#E0A83A", lambda N: N.mul(line(N, N.noise(N.pos, 3.2, 6.0, 0.62), 0.51, 0.018), N.ramp(N.noise(N.pos, 5.0, 3.0), 0.42, 0.56, 1.0)), depth=0.004, keep=0.15)


COATS.update({"rd_rock": _rock, "rd_core": _core})


# ---- the machine ----------------------------------------------------------------------------------------------------
AXIS = 0.27                                                                                        # the bit's height over the ground


def RockDrill():
    a = Made("SM_Drill_RockDrill", 354)
    ax = lambda y, x=0.0, z=0.0: Vector((x, y, AXIS + z))
    turn = lambda prof, y, mat, segs=24, x=0.0, z=0.0, rot=FRONT: a.lathe(prof, ax(y, x, z), mat, rot, segs=segs)
    # the chuck with its spring latch
    turn([(0.030, 0.125), (0.041, 0.118), (0.046, 0.080), (0.046, 0.050), (0.056, 0.044), (0.056, 0.0)], -0.215, "rd_steel")
    a.tube([ax(-0.345, x, z) for x, z in ((-0.030, 0.040), (0.030, 0.040), (0.058, 0.0), (0.036, -0.044), (-0.036, -0.044), (-0.058, 0.0))], 0.0065, "rd_steel", segs=6, closed=True)
    for s in (-1, 1):
        a.tube([ax(-0.345, 0.058 * s, 0.0), ax(-0.28, 0.066 * s, 0.006), ax(-0.21, 0.062 * s, 0.0)], 0.0065, "rd_steel", segs=6)
    # the barrel: cast iron, ribs all along
    prof = [(0.056, 0.265)]
    for i in range(7):
        z = 0.245 - i * 0.034
        prof += [(0.060, z), (0.087, z - 0.004), (0.087, z - 0.014), (0.062, z - 0.018)]
    turn(prof + [(0.070, 0.0), (0.0, -0.01)], 0.035, "rd_iron", segs=26)
    # four long bolts hold it together
    for x, z in ((-1, 1), (1, 1), (1, -1), (-1, -1)):
        a.tube([ax(-0.235, 0.066 * x, 0.066 * z), ax(0.08, 0.066 * x, 0.066 * z)], 0.0085, "rd_steel", segs=7)
        a.nut(ax(-0.238, 0.066 * x, 0.066 * z), (0, -1, 0), "rd_steel", 0.016)
        turn([(0.016, 0.02), (0.016, -0.02)], 0.0, "rd_iron", 8, 0.066 * x, 0.066 * z)
    # crankcase: two halves with a flange, painted long ago
    a.box((0.215, 0.250, 0.215), ax(0.170), "rd_paint", bevel=0.030)
    a.box((0.238, 0.024, 0.238), ax(0.170), "rd_iron", bevel=0.010)
    for x, z in ((-1, 1), (1, 1), (1, -1), (-1, -1), (0, 1), (0, -1)):
        a.nut(ax(0.156, 0.102 * x, 0.102 * z), (0, -1, 0), "rd_steel", 0.011)
    a.box((0.236, 0.050, 0.236), ax(0.050), "rd_iron", bevel=0.014)
    # the cylinder stands on it: fins, head, spark plug and its cable
    for i in range(6):
        k = 1.0 - 0.05 * abs(i - 2)
        a.box((0.168 * k, 0.168 * k, 0.009), ax(0.150, 0, 0.128 + i * 0.021), "rd_iron", bevel=0.003)
    a.lathe([(0.058, 0.0), (0.058, 0.135), (0.044, 0.152), (0.0, 0.156)], ax(0.150, 0, 0.100), "rd_iron", segs=18)
    a.lathe([(0.013, 0.0), (0.013, 0.012), (0.009, 0.014), (0.009, 0.034), (0.0, 0.036)], ax(0.150, 0, 0.252), "rd_tape", segs=10)
    a.lathe([(0.015, 0.0), (0.016, 0.022), (0.0, 0.028)], ax(0.150, 0, 0.276), "rd_rubber", segs=10)
    a.rope([ax(0.150, 0.0, 0.296), ax(0.185, 0.020, 0.312), ax(0.245, 0.050, 0.280), ax(0.275, 0.075, 0.190), ax(0.262, 0.088, 0.110)], 0.0062, "rd_rubber", segs=6)
    # the exhaust on the operator's right, black with soot, held by a strap
    a.tube([ax(0.110, -0.060, 0.170), ax(0.100, -0.115, 0.170), ax(0.080, -0.150, 0.150)], 0.020, "rd_soot", segs=10)
    a.lathe([(0.0, -0.105), (0.040, -0.102), (0.049, -0.090), (0.049, 0.090), (0.040, 0.102), (0.0, 0.105)], ax(0.090, -0.168, 0.110), "rd_soot", FRONT, segs=18)
    for z in (-0.055, 0.0, 0.055):
        a.lathe([(0.0505, -0.005), (0.054, -0.003), (0.054, 0.003), (0.0505, 0.005)], ax(0.090 + z, -0.168, 0.110), "rd_iron", FRONT, segs=18)
    a.tube([ax(0.150, -0.176, 0.150), ax(0.168, -0.188, 0.195), ax(0.200, -0.192, 0.220)], 0.0155, "rd_soot", segs=9)
    a.lathe([(0.0, 0.001), (0.0125, 0.0015)], ax(0.200, -0.192, 0.220), "rd_hole", Vector((0, 0, 1)).rotation_difference(Vector((0, 0.8, 0.6))).to_matrix().to_4x4(), segs=9)
    # the starter on the left: a ribbed drum, slots, the mouth of the cord behind
    a.lathe([(0.100, 0.0), (0.104, 0.012), (0.098, 0.034), (0.070, 0.050), (0.030, 0.054), (0.0, 0.054)], ax(0.170, 0.106, 0.0), "rd_red", SIDE, segs=26)
    for i in range(10):
        g = 2 * PI * i / 10
        a.box((0.012, 0.011, 0.040), ax(0.170, 0.151, 0.0) + Vector((0, sin(g) * 0.064, cos(g) * 0.064)), "rd_hole", rot=Rot(-g, 4, "X"), bevel=0.002)
    a.lathe([(0.026, 0.0), (0.024, 0.010), (0.0, 0.013)], ax(0.170, 0.159, 0.0), "rd_steel", SIDE, segs=14)
    a.lathe([(0.020, 0.0), (0.018, 0.022), (0.009, 0.026)], ax(0.246, 0.128, 0.058), "rd_steel", BACK, segs=12)
    # the tank over the rear, strapped down, with its cap and a dent of old repairs
    a.lathe([(0.0, -0.142), (0.062, -0.138), (0.077, -0.120), (0.079, -0.112), (0.077, 0.0), (0.079, 0.112), (0.077, 0.120), (0.062, 0.138), (0.0, 0.142)], ax(0.330, 0, 0.150), "rd_paint", SIDE, segs=24)
    for x in (-0.070, 0.070):
        a.lathe([(0.0785, -0.011), (0.083, -0.009), (0.083, 0.009), (0.0785, 0.011)], ax(0.330, x, 0.150), "rd_steel", SIDE, segs=24)
    a.lathe([(0.026, 0.0), (0.026, 0.014), (0.031, 0.015), (0.031, 0.036), (0.026, 0.041), (0.0, 0.042)], ax(0.330, 0.018, 0.222), "rd_red", segs=14)
    a.box((0.150, 0.110, 0.080), ax(0.330, 0, 0.050), "rd_iron", bevel=0.012)
    a.rope([ax(0.290, -0.10, 0.085), ax(0.255, -0.118, 0.060), ax(0.232, -0.105, 0.030)], 0.0055, "rd_tape", segs=6)
    # the yoke on two fat springs, and the handle bar
    for s in (-1, 1):
        coil = [ax(0.292 + 0.085 * t, s * 0.075 + 0.021 * cos(t * 2 * PI * 5), -0.035 + 0.021 * sin(t * 2 * PI * 5)) for t in np.linspace(0, 1, 46)]
        a.tube(coil, 0.0052, "rd_steel", segs=5)
        turn([(0.030, 0.008), (0.030, -0.006)], 0.294, "rd_iron", 14, s * 0.075, -0.035)
        a.tube([ax(0.292, s * 0.075, -0.035), ax(0.395, s * 0.075, -0.035)], 0.010, "rd_steel", segs=8)
        a.tube([ax(0.386, s * 0.075, -0.035), ax(0.470, s * 0.090, -0.020), ax(0.560, s * 0.150, 0.020), ax(0.640, s * 0.185, 0.050)], 0.0155, "rd_paint", segs=10, smooth_path=1)
        # each grip: rubber with rings, taped where it tore
        a.lathe([(0.0165, 0.0), (0.0235, 0.004)] + [(0.0225 - 0.003 * (k % 2), 0.012 + 0.0125 * k) for k in range(11)] + [(0.026, 0.150), (0.026, 0.160), (0.0, 0.166)],
                ax(0.655, s * 0.190, 0.055), "rd_rubber", Rot(s * PI / 2, 4, "Y"), segs=14)
    a.box((0.190, 0.030, 0.060), ax(0.389, 0, -0.035), "rd_iron", bevel=0.010)
    a.tube([ax(0.655, x, 0.055) for x in (-0.215, 0.215)], 0.0165, "rd_steel", segs=12)
    a.lathe([(0.0275, -0.022), (0.029, 0.0), (0.0275, 0.022)], ax(0.655, 0.318, 0.055), "rd_tape", SIDE, segs=12)
    a.lathe([(0.0275, -0.016), (0.0285, 0.0), (0.0275, 0.016)], ax(0.655, -0.236, 0.055), "rd_tape", SIDE, segs=12)
    # gas lever under the right grip, its cable to the carburettor
    a.tube([ax(0.640, -0.205, 0.030), ax(0.625, -0.250, 0.010), ax(0.628, -0.330, 0.012)], 0.0062, "rd_steel", segs=6)
    a.rope([ax(0.640, -0.205, 0.030), ax(0.560, -0.180, 0.070), ax(0.430, -0.140, 0.060), ax(0.300, -0.112, 0.010)], 0.0050, "rd_rubber", segs=5)
    a.box((0.050, 0.070, 0.070), ax(0.250, -0.128, -0.010), "rd_steel", bevel=0.010)
    a.lathe([(0.030, 0.0), (0.034, 0.010), (0.034, 0.034), (0.0, 0.040)], ax(0.250, -0.150, -0.010), "rd_soot", Rot(-PI / 2, 4, "Y"), segs=16)
    # two bent feet, so that it lies on the ground without the bit in the dirt
    for y, w in ((-0.120, 0.150), (0.235, 0.190)):
        a.tube([ax(y, -0.070, -0.085), ax(y, -w * 0.72, -0.150), ax(y - 0.01, -w, -AXIS + 0.013), ax(y - 0.01, w, -AXIS + 0.013), ax(y, w * 0.72, -0.150), ax(y, 0.070, -0.085)], 0.013, "rd_steel", segs=8, smooth_path=1)
    # a rag tied round the barrel's end where it drips
    a.lathe([(0.066, -0.020), (0.076, -0.010), (0.074, 0.004), (0.078, 0.014), (0.066, 0.022)], ax(-0.222), "rd_tape", FRONT, segs=18)
    return a


def RockDrill_Bit():
    """Its hexagonal rod with a cutting head; the origin is that of the machine"""
    a = Made("SM_Drill_RockDrill_Bit", 355)
    at = Vector((0, -0.300, AXIS))
    # G-360: pale and with a bold thread: it has to be seen turning and going in, in the dark of the mine
    a.lathe([(0.0, 0.0), (0.0185, 0.001), (0.0185, 0.372), (0.024, 0.382), (0.037, 0.400), (0.039, 0.426), (0.030, 0.437), (0.0, 0.434)], at, "rd_bright", FRONT, segs=8)
    for g in (0, PI / 2, PI, 1.5 * PI):
        a.box((0.010, 0.036, 0.026), at + Vector((cos(g) * 0.0235, -0.434, sin(g) * 0.0235)), "rd_iron", rot=Rot(-g + PI / 2, 4, "Y"), bevel=0.0025)
    P = [at + Vector((0.0205 * cos(t * 30), -0.02 - 0.35 * t, 0.0205 * sin(t * 30))) for t in np.linspace(0, 1, 76)]
    a.tube(P, 0.0080, "rd_steel", segs=5)
    return a


def RockDrill_Cord():
    """The wooden handle of the starter's cord: along x, its cord leaves to -y"""
    a = Made("SM_Drill_RockDrill_Cord", 356)
    a.lathe([(0.0, -0.056), (0.011, -0.054), (0.0155, -0.040), (0.013, -0.012), (0.0165, 0.0), (0.013, 0.012), (0.0155, 0.040), (0.011, 0.054), (0.0, 0.056)], (0, 0, 0.0165), "tk_wood_red", SIDE, segs=14)
    a.lathe([(0.0062, 0.0), (0.0090, 0.012), (0.0050, 0.020)], (0, -0.012, 0.0165), "rd_tape", FRONT, segs=8)
    return a


# ---- the stone ------------------------------------------------------------------------------------------------------
HOLE_Z = 0.75
MID = Vector((0.0, 0.0, HOLE_Z))
HALF = Vector((0.86, 0.66, 0.80))
CHOPS = [(Vector(v).normalized(), d) for v, d in (((0.75, -0.55, 0.45), 0.93), ((-0.62, -0.70, 0.30), 0.90), ((0.35, -0.30, 0.95), 0.90), ((-0.65, 0.10, 0.80), 0.92), ((0.95, 0.35, 0.05), 0.93),
                                                  ((-0.98, -0.12, -0.05), 0.93), ((0.55, -0.80, -0.25), 0.94), ((-0.45, -0.85, -0.20), 0.95), ((0.10, 0.75, 0.65), 0.90))]


def skin(d):
    """The stone's outside in this direction (unit vector)"""
    q = Vector((d.x, d.y, d.z))
    for n, far in CHOPS:                                                                           # flat faces, as a hard stone breaks
        over = q.dot(n)
        if over > far:
            q *= (far / over) ** 0.85
    q *= 1.0 + 0.055 * noise.noise(d * 2.1 + Vector((3, 1, 7))) + 0.028 * noise.noise(d * 5.3) + 0.010 * noise.noise(d * 13.0)
    # square rather than round
    k = (abs(d.x) ** 3.4 + abs(d.y) ** 3.4 + abs(d.z) ** 3.4) ** (-1 / 3.4)
    q *= 0.45 + 0.55 * k
    p = MID + Vector((q.x * HALF.x, q.y * HALF.y, q.z * HALF.z))
    p.z = max(p.z, -0.04)
    return p


def jag(g):
    """How far the crack leaves the middle, by its angle from the hole (0) over the top (pi/2) to the back (pi)"""
    return min(1.0, abs(math.remainder(g, 2 * PI)) / 0.45) * (0.085 * noise.noise(Vector((cos(g) * 2.0, sin(g) * 2.0, 5.0))) + 0.045 * noise.noise(Vector((cos(g) * 6.0, sin(g) * 6.0, 1.0))))


def rim(g):
    p = skin(Vector((0.0, -cos(g), sin(g))))
    return Vector((jag(g) * 1.6, p.y, p.z))


N = 72


def half(side, name, seed):
    a = Made(name, seed)
    ang = [2 * PI * k / N for k in range(N)]
    rows = []
    for f in (0.0, 0.035, 0.09, 0.17, 0.26, 0.36, 0.47, 0.58, 0.69, 0.80, 0.90):
        t, row = f * PI / 2, []
        for g in ang:
            p = skin(Vector((side * sin(t), -cos(t) * cos(g), cos(t) * sin(g))))
            row.append(p + Vector((jag(g) * 1.6 * (1 - f) ** 2, 0, 0)))
        rows.append(row)
    rows[0] = [rim(g) for g in ang]
    rows.append([skin(Vector((side, 0, 0)))])
    a.grid(rows, "rd_rock", lambda i, k: (0, 0, 0), loop=True, crease=0.9)
    # the broken face, the same on both halves
    core = [rows[0]]
    inner = lambda y, z: 0.075 * noise.noise(Vector((y * 3.1, z * 3.1, 2.0))) + 0.030 * noise.noise(Vector((y * 9.0, z * 9.0, 4.0)))
    for t in (0.955, 0.88, 0.76, 0.62, 0.47, 0.31, 0.15):
        row = []
        for r in rows[0]:
            y, z = MID.y + (r.y - MID.y) * t, MID.z + (r.z - MID.z) * t
            row.append(Vector((r.x * t ** 14 + inner(y, z) * min(1.0, (1 - t) * 7), y, z)))
        core.append(row)
    core.append([Vector((inner(MID.y, MID.z), MID.y, MID.z))])
    a.grid(core, "rd_core", lambda i, k: (0, 0, 0), loop=True, to=lambda p: Vector((-side, 0, 0)), crease=0.8)
    # chalk round the place for the bit, half of the ring on each half, and the first dent of the hole
    ring = []
    for t in np.linspace(-PI / 2 + 0.06, PI / 2 - 0.06, 12):
        q = MID + Vector((side * 0.125 * cos(t), -1.0, 0.125 * sin(t)))
        ring.append(front(q.x, q.z) + Vector((0, -0.002, 0)))
    a.rope(ring, 0.0085, "rd_chalk", segs=5)
    dent = [front(side * 0.030 * cos(t), HOLE_Z + 0.030 * sin(t)) + Vector((0, -0.003, 0)) for t in np.linspace(-PI / 2, PI / 2, 9)]
    a.grid([dent, [front(0.0, HOLE_Z) + Vector((0, 0.004, 0))]], "rd_hole", lambda i, k: (0, 0, 0), to=lambda p: Vector((0, -1, 0)))
    return a


def front(x, z):
    """The point of the front face at this place"""
    d = Vector((x / HALF.x, -1.0, (z - HOLE_Z) / HALF.z))
    for _ in range(12):
        p = skin(d.normalized())
        d.x += (x - p.x) / HALF.x * 0.9
        d.z += (z - p.z) / HALF.z * 0.9
    return skin(d.normalized())


def HardStone_L():
    return half(1, "SM_Drill_HardStone_L", 357)                                                    # blender's +x is the left of somebody who looks at the machine from behind


def HardStone_R():
    return half(-1, "SM_Drill_HardStone_R", 358)


def crack(path):
    """A thin ribbon along the seam"""
    import bmesh
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    rnd = np.random.RandomState(4)
    for way in (1, -1):
        pts, n = [], 60
        for i in range(n + 1):
            g = way * PI * i / n
            p = rim(g)
            pts.append(p + (p - MID).normalized() * 0.007)
        prev = None
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized()
            s = d.cross((p - MID).normalized()).normalized()
            w = (0.016 + 0.010 * rnd.rand()) * (1.0 if i % 2 else 0.6)
            now = (bm.verts.new(p + s * w), bm.verts.new(p - s * w), i / n)
            if prev:
                f = bm.faces.new((prev[0], now[0], now[1], prev[1]) if way > 0 else (prev[1], now[1], now[0], prev[0]))
                for l, u in zip(f.loops, ((prev[2], 0), (now[2], 0), (now[2], 1), (prev[2], 1)) if way > 0 else ((prev[2], 1), (now[2], 1), (now[2], 0), (prev[2], 0))):
                    l[uv].uv = u
            # small branches
            if i % 9 == 5 and i < n - 4:
                q = p + s * (0.10 if (i // 9) % 2 else -0.10) + d * 0.09
                q = skin((q - MID).normalized()) if q.y < 0 else q
                q = q + (q - MID).normalized() * 0.009
                f = bm.faces.new((bm.verts.new(p + d * 0.012), bm.verts.new(p - d * 0.012), bm.verts.new(q)))
                for l in f.loops:
                    l[uv].uv = (i / n + 0.02, 0.5)
            prev = now
    me = bpy.data.meshes.new("SM_Drill_HardStone_Crack")
    bm.to_mesh(me)
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(bpy.data.materials.new("Crack"))
    save(ob, path)


def save(ob, path):
    """Turned to +X, nothing is moved: all pieces of a thing share their origin"""
    ob.data.transform(Rot(PI / 2, 4, "Z"))
    if "glow" in ob.data.attributes:
        ob.data.attributes.remove(ob.data.attributes["glow"])
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


THINGS = {"RockDrill": (RockDrill, 2048), "RockDrill_Bit": (RockDrill_Bit, 512), "RockDrill_Cord": (RockDrill_Cord, 256), "HardStone_L": (HardStone_L, 2048), "HardStone_R": (HardStone_R, 2048)}

if __name__ == "__main__":
    words = tk.words()
    os.makedirs(LOOK, exist_ok=True)
    bake = "bake" in words
    picked = [w for w in words if w in THINGS or w == "HardStone_Crack"] or list(THINGS) + ["HardStone_Crack"]
    for name in picked:
        shop.into(OUT)
        tk.LOOK = LOOK
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if name == "HardStone_Crack":
            crack(os.path.join(OUT, "SM_Drill_HardStone_Crack.fbx"))
            continue
        make, tex = THINGS[name]
        thing = make()
        full = thing.name
        ob = thing.done(tex=tex, samples=24, bake=bake)
        if bake:
            save(ob, os.path.join(kit.OUT, full + ".fbx"))
            P = [v.co for v in ob.data.vertices]
            print("[G354] %s: %d tris, low %s high %s" % (full, sum(len(p.vertices) - 2 for p in ob.data.polygons), [round(min(p[i] for p in P) * 100, 1) for i in range(3)], [round(max(p[i] for p in P) * 100, 1) for i in range(3)]))
            bpy.ops.wm.read_factory_settings(use_empty=True)
            ob = tk.baked(full)[0]
        shop.look(name, ob, bake)
