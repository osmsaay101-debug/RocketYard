"""
Dorm island (G-122): the tall floodlight mast of the yard, and the light that comes out of its lamps.

  blender --background --factory-startup --python Tools/Blender/build_dorm_yardmast_g122.py -- [--tex=512] [--light]      (--light: only the last two)

SM_Dorm_YardMast        10.8 m: concrete foot, pole in three flanged lengths, switch cabinet, ladder with a cage, service platform, three floodlights
SM_Dorm_YardMast_Glass  the three panes (UV 0..1 on each pane); the game lights them up at night
SM_Dorm_YardMast_Beam   slot 0 the beams under the panes (V runs from the pane to the end of the beam), slot 1 the haze round each pane, slot 2 the light on the inside of the visors
All three share the mast's origin. The lamps look along -Y; the place and direction of the game's light are printed (LAMP).
"""
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_gym_g27 as gym
import dorm_detail_kit as kit
from build_dorm_gym_g27 import PI, X, Y, Z, at, beam, block, circle, dens, frame, gusset, link, plate, rotm, smooth_pts, strap, turn, weld_line, weld_ring, wrap
from dorm_detail_kit import Asset, shoot, style

H, R0, R1, FOOT = 10.35, 0.150, 0.082, 0.36                   # top of the pole, its radius below and above, top of the foot
R = lambda z: R0 + (R1 - R0) * z / H
JOINTS = (3.95, 7.15)
DECK, DECK_R = 9.05, 0.74
BAR_Z, BAR_Y = 10.02, -0.98                                   # the bar that carries the lamps
W, HH = 0.64, 0.48                                            # a lamp's front
PANE = (0.545, 0.385)
LAMPS = [(-0.92, -26.0), (0.0, 0.0), (0.92, 26.0)]            # x on the bar, turned out (degrees)
TILT = math.radians(44)


def lamp_frame(x, yaw):
    yaw = math.radians(yaw)
    d = Vector((math.sin(yaw) * math.cos(TILT), -math.cos(yaw) * math.cos(TILT), -math.sin(TILT)))
    return frame(d, Z, (x, BAR_Y - 0.03, BAR_Z - 0.40)), Vector((math.cos(yaw), math.sin(yaw), 0))


def lamp(a, x, yaw):
    M, sx = lamp_frame(x, yaw)
    with at(a, M):
        # body, cooling fins and the driver box behind them
        a.box((W - 0.07, HH - 0.07, 0.11), (0, 0, -0.045), "lamp_grey", bevel=0.022, segs=2)
        for k in range(12):
            a.box((0.009, HH - 0.12, 0.075), (-0.242 + 0.044 * k, 0, -0.132), "lamp_grey", bevel=0.002)
        a.box((0.27, 0.17, 0.075), (0, 0.02, -0.196), "lamp_grey", bevel=0.010, segs=2)
        for u in (1, -1):
            for v in (1, -1):
                a.bolt((u * 0.115, 0.02 + v * 0.065, -0.233), normal=(0, 0, -1), r=0.008)
        # front frame round the pane, with clips
        for v in (1, -1):
            a.box((W, 0.052, 0.050), (0, v * (HH / 2 - 0.026), 0.030), "lamp_grey", bevel=0.010, segs=2)
            a.box((0.050, HH - 0.09, 0.046), (v * (W / 2 - 0.025), 0, 0.030), "lamp_grey", bevel=0.008, segs=2)
        a.box((PANE[0] + 0.01, PANE[1] + 0.01, 0.006), (0, 0, 0.016), "steel_dark", bevel=0)               # behind the pane
        for u in (1, -1):
            for v in (1, -1):
                a.box((0.030, 0.060, 0.012), (u * 0.20, v * (HH / 2 + 0.002), 0.030), "steel_rusty", bevel=0.003)
                a.bolt((u * (W / 2 - 0.028), v * (HH / 2 - 0.028), 0.054), normal=(0, 0, 1), r=0.009)
        # visor: roof and cheeks
        t, dp = 0.004, 0.25
        plate(a, [(-W / 2 - 0.004, HH / 2 + 0.004, 0.030), (W / 2 + 0.004, HH / 2 + 0.004, 0.030), (W / 2 + 0.018, HH / 2 + 0.040, dp + 0.03), (-W / 2 - 0.018, HH / 2 + 0.040, dp + 0.03)], t, "lamp_grey", 0.001)
        a.tube([(-W / 2 - 0.018, HH / 2 + 0.040, dp + 0.03), (W / 2 + 0.018, HH / 2 + 0.040, dp + 0.03)], 0.006, "lamp_grey", segs=6)
        for u in (1, -1):
            e = u * (W / 2 + 0.004)
            plate(a, [(e, HH / 2 + 0.004, 0.030), (e + u * 0.014, HH / 2 + 0.040, dp + 0.03), (e + u * 0.006, -0.06, 0.12), (e, -HH / 2 + 0.03, 0.040)], t, "lamp_grey", 0.001)
        # wire guard, a bit dented
        with dens(a, 0.7):
            for k in range(5):
                q = (-0.40 + 0.20 * k) * W
                a.tube([(q, HH / 2 - 0.02, 0.055), (q, HH / 2 - 0.06, 0.088), (q + 0.006 * math.sin(k * 5), 0, 0.100), (q, -HH / 2 + 0.06, 0.088), (q, -HH / 2 + 0.02, 0.055)], 0.0038, "steel_rusty", segs=5)
            for v in (0.115, -0.015, -0.135):
                a.tube([(-W / 2 + 0.02, v, 0.055), (-W / 2 + 0.06, v, 0.094), (W / 2 - 0.06, v, 0.094), (W / 2 - 0.02, v, 0.055)], 0.0038, "steel_rusty", segs=5)
        for u in (1, -1):                                     # pivots with a grip nut
            a.cyl(0.020, 0.030, (u * (W / 2 + 0.006), 0, -0.02), "steel_dark", rot=(0, PI / 2, 0), segs=12)
            a.cyl(0.034, 0.014, (u * (W / 2 + 0.034), 0, -0.02), "steel_rusty", rot=(0, PI / 2, 0), segs=8, bevel=0.003)
    # bracket up to the bar
    piv, half, zu = M @ Vector((0, 0, -0.02)), W / 2 + 0.022, BAR_Z - 0.045
    P = [piv + sx * half - Z * 0.03, piv + sx * half + Z * 0.02, Vector((*(piv + sx * half).xy, zu - 0.05)), Vector((*(piv + sx * (half - 0.05)).xy, zu))]
    P += [p - sx * 2 * (p - piv).dot(sx) for p in reversed(P)]
    strap(a, P, Z.cross(sx), 0.050, 0.007, "steel_rusty")
    c = Vector((piv.x, piv.y, zu))
    a.cyl(0.050, 0.012, c + Z * 0.008, "steel_dark", segs=14)
    a.bolt(c - Z * 0.004, normal=(0, 0, -1), r=0.018)
    # cable, hanging in a bow to the bar
    b = M @ Vector((0, 0.06, -0.235))
    a.cyl(0.018, 0.03, M @ Vector((0, 0.06, -0.240)), "steel_dark", rot=M.to_3x3().to_4x4(), segs=10)
    a.tube(smooth_pts([b, b + Vector((0, 0.05, 0.03)), Vector((x + 0.10, BAR_Y + 0.12, BAR_Z - 0.10)), Vector((x + 0.17, BAR_Y + 0.045, BAR_Z - 0.01)), Vector((x + 0.17, BAR_Y + 0.045, BAR_Z + 0.02))], 4), 0.009, "rubber", segs=6)


def mast():
    a = Asset("SM_Dorm_YardMast", seed=122)
    style("pole", like="grey_paint", a="#77827D", b="#5D6762", rust=0.55, wear=0.55)
    style("lamp_grey", like="grey_paint", a="#565E5D", b="#434A49", rust=0.30, wear=0.55)
    style("deck", like="steel", a="#7D8385", b="#5F6567", rust=0.45)
    # foot with a sloped top edge, base plate, ribs, anchor bolts
    block(a, (0.98, 0.98, 0.50), (0, 0, FOOT - 0.25), chips=8, chip=0.07, bevel=0.030, grid=0.10)
    a.box((0.60, 0.60, 0.026), (0, 0, FOOT + 0.013), "pole", bevel=0.004)
    top = FOOT + 0.026
    for k in range(8):
        g = PI / 4 * k + PI / 8
        gusset(a, Z * top + Vector((math.cos(g), math.sin(g), 0)) * (R0 - 0.004), (math.cos(g), math.sin(g), 0), Z, 0.12, 0.26, "pole", 0.012)
    weld_ring(a, (0, 0, top + 0.004), Z, R0 + 0.002, 0.009, 24)
    for u in (1, -1):
        for v in (1, -1):
            b = Vector((u * 0.245, v * 0.245, top))
            a.cyl(0.032, 0.006, b + Z * 0.003, "steel_rusty", segs=14)
            a.cyl(0.015, 0.085, b + Z * 0.040, "steel_rusty", segs=10)
            for q in (0.017, 0.040):
                a.cyl(0.027, 0.021, b + Z * q, "steel_rusty", segs=6, bevel=0.003, rot=(0, 0, q * 9))
    # the pole in lengths, flanged together
    cuts = [FOOT + 0.02, 1.2, 2.5, JOINTS[0], 5.5, JOINTS[1], 8.7, H]
    for za, zb, d in zip(cuts, cuts[1:], (1, 0.9, 0.75, 0.6, 0.5, 0.45, 0.5)):
        with dens(a, d):
            turn(a, [(R(za), za), (R((za + zb) / 2), (za + zb) / 2), (R(zb), zb)], (0, 0, 0), "pole", segs=22)
    for z in JOINTS:
        with dens(a, 0.8):
            for s in (1, -1):
                turn(a, [(R(z) - 0.01, s * 0.002), (R(z) + 0.072, s * 0.002), (R(z) + 0.075, s * 0.006), (R(z) + 0.075, s * 0.020), (R(z) + 0.070, s * 0.024), (R(z) - 0.01, s * 0.024)][::s], (0, 0, z), "pole", segs=22)
                weld_ring(a, (0, 0, z + s * 0.027), Z, R(z) + 0.003, 0.007, 18)
            for k in range(8):
                g = PI / 4 * k + 0.2
                p = Vector((math.cos(g), math.sin(g), 0)) * (R(z) + 0.043) + Z * z
                a.cyl(0.010, 0.085, p, "steel_rusty", segs=8)
                for s in (1, -1):
                    a.cyl(0.019, 0.015, p + Z * s * 0.031, "steel_rusty", segs=6)
    turn(a, [(0, 0.055), (0.025, 0.050), (0.060, 0.026), (R1 + 0.012, 0.0), (R1 + 0.012, -0.022), (R1 - 0.004, -0.022)], (0, 0, H), "pole", segs=20)
    a.cyl(0.010, 0.62, (0, 0, H + 0.34), "steel", segs=8, r2=0.004)                                          # lightning rod
    for k in range(5):                                        # hazard bands
        z = 0.62 + k * 0.13
        turn(a, [(R(z) - 0.002, z), (R(z) + 0.0012, z + 0.001), (R(z + 0.13) + 0.0012, z + 0.129), (R(z + 0.13) - 0.002, z + 0.13)], (0, 0, 0), ("hazard", "black_paint")[k % 2], segs=22)
    # hand hole
    with at(a, frame(-Y, Z, (0, -R(1.62) + 0.008, 1.62))):
        a.box((0.15, 0.31, 0.030), (0, 0, 0.0), "pole", bevel=0.006)
        a.box((0.125, 0.28, 0.008), (0.002, 0.002, 0.019), "steel_rusty", bevel=0.002, rot=(0, 0, 0.02))
        for v in (-0.12, 0.123):
            a.bolt((0.002, v, 0.023), r=0.010)
    # lightning sign
    with at(a, frame(-Y, Z, (0, -R(2.12) - 0.005, 2.12)) @ rotm("Z", 2)):
        plate(a, [(-0.135, -0.09, 0), (-0.128, -0.10, 0), (0.128, -0.10, 0), (0.135, -0.09, 0), (0.008, 0.145, 0), (-0.008, 0.145, 0)], 0.003, "hazard", 0.0006)
        for p, q in (((-0.122, -0.089), (0.122, -0.089)), ((0.125, -0.085), (0.005, 0.133)), ((-0.005, 0.133), (-0.125, -0.085))):
            beam(a, (*p, 0.0018), (*q, 0.0018), 0.009, 0.0014, "black_paint", bevel=0)
        plate(a, [(0.019, 0.080, 0.002), (-0.032, -0.013, 0.002), (-0.003, -0.013, 0.002), (-0.019, -0.074, 0.002), (0.035, 0.010, 0.002), (0.006, 0.010, 0.002)], 0.0014, "black_paint")
    for z in (2.045, 2.215):
        strap(a, [p + Z * z for p in circle(R(z) + 0.003, 22)], Z, 0.014, 0.0016, "steel_rusty", closed=True)
    # switch cabinet with a rain roof, on the +x side
    bx = R(1.65)
    with at(a, frame(X, Z, (bx, 0, 1.62))):
        for v in (0.20, -0.20):
            a.box((0.20, 0.045, 0.030), (0, v, 0.010), "pole", bevel=0.003)
        a.box((0.34, 0.56, 0.17), (0, 0, 0.105), "lamp_grey", bevel=0.008)
        a.box((0.318, 0.535, 0.016), (0, 0, 0.196), "grey_paint", bevel=0.006, rot=(0.0, 0.012, 0.0))
        plate(a, [(-0.19, 0.30, -0.002), (0.19, 0.30, -0.002), (0.19, 0.282, 0.245), (-0.19, 0.282, 0.245)], 0.005, "lamp_grey", 0.001)
        for v in (-0.17, 0.17):
            a.cyl(0.011, 0.07, (-0.168, v, 0.190), "steel_rusty", rot=(PI / 2, 0, 0), segs=8)
        for k in range(5):
            a.box((0.15, 0.007, 0.006), (0, -0.155 - 0.018 * k, 0.206), "black_paint", bevel=0.001)
        a.box((0.030, 0.085, 0.012), (0.125, 0.02, 0.208), "steel_dark", bevel=0.003)
        a.cyl(0.010, 0.05, (0.125, 0.045, 0.222), "steel", rot=(PI / 2, 0, 0), segs=8)
        link(a, (0.125, -0.040, 0.220), Y, X, 0.045, 0.030, 0.004, "steel", 6)
        a.box((0.042, 0.034, 0.017), (0.125, -0.074, 0.221), "brass", bevel=0.004)
        plate(a, [(-0.085, 0.085, 0.2055), (0.035, 0.085, 0.2055), (-0.025, 0.195, 0.2055)], 0.002, "hazard", 0.0004)
        for u in (0.075, -0.075):
            a.cyl(0.024, 0.030, (u, -0.292, 0.10), "steel_dark", rot=(PI / 2, 0, 0), segs=10)
        a.cyl(0.026, 0.030, (0.0, 0.295, 0.075), "steel_dark", rot=(PI / 2, 0, 0), segs=10)
    # conduit up to the platform, clamped, and the supply cables into the ground
    cx = bx + 0.075
    way = smooth_pts([(cx, 0, 1.92), (cx, 0, 2.05), (R(2.45) + 0.034, 0, 2.40), (R(2.7) + 0.030, 0, 2.70)], 4) + [Vector((R(z) + 0.030, 0, z)) for z in (3.4,)]
    way += [Vector((R(3.7) + 0.032, 0, 3.70)), Vector((R(4) + 0.100, 0, 3.86)), Vector((R(4) + 0.100, 0, 4.04)), Vector((R(4.2) + 0.032, 0, 4.20)), Vector((R(6) + 0.030, 0, 6.0))]
    way += [Vector((R(6.9) + 0.032, 0, 6.90)), Vector((R(7) + 0.100, 0, 7.06)), Vector((R(7) + 0.100, 0, 7.24)), Vector((R(7.4) + 0.032, 0, 7.40)), Vector((R(9) + 0.030, 0, 9.0)), Vector((R(9.7) + 0.030, 0, 9.70))]
    way += [Vector((R(9.9) + 0.030, -0.05, 9.86)), Vector((0.10, -0.40, BAR_Z + 0.02)), Vector((0.10, BAR_Y + 0.05, BAR_Z + 0.02))]
    with dens(a, 0.6):
        a.tube(way, 0.021, "steel", segs=8)
        for z in (2.75, 3.4, 4.5, 5.3, 6.1, 6.7, 7.7, 8.5):
            strap(a, [Vector(((R(z) + 0.004) * math.cos(g), (R(z) + 0.004) * math.sin(g), z)) for g in [0.45 + (2 * PI - 0.9) * i / 16 for i in range(17)]] + [Vector((R(z) + 0.053, 0, z))], Z, 0.026, 0.003, "steel_rusty", closed=True)
    for u, end in ((0.075, 0.33), (-0.075, 0.24)):
        low = smooth_pts([(bx + 0.10, u, 1.32), (bx + 0.10, u, 1.18), (R(0.9) + 0.030, u * 0.8, 0.95), (R(0.6) + 0.028, u * 0.9, 0.62), (0.215, u * 1.3, 0.46), (end + 0.09, u * 1.8, 0.392), (0.515, u * 2.1, 0.350), (0.532, u * 2.1, 0.10), (0.535, u * 2.1, -0.08)], 4)
        a.tube(low, 0.013, "rubber", segs=7)
    strap(a, [p + Z * 0.80 for p in circle(R(0.80) + 0.006, 22)], Z, 0.022, 0.003, "steel_rusty", closed=True)
    # ladder with a cage behind the pole
    ly, lw, z0, z1 = 0.36, 0.20, 2.55, DECK + 0.98
    with dens(a, 0.55):
        for s in (1, -1):
            beam(a, (s * lw, ly, z0), (s * lw, ly, z1), 0.012, 0.046, "pole", up=Y, bevel=0.002)
        n = int((DECK - z0) / 0.30)
        for k in range(n + 1):
            z = z0 + 0.12 + k * 0.30
            a.tube([(-lw, ly, z), (lw, ly, z)], 0.011, "steel_rusty", segs=6)
        for z in (2.8, 4.6, 6.4, 8.2):
            for s in (1, -1):
                beam(a, (s * lw, ly - 0.02, z), (s * R(z) * 0.55, R(z) * 0.80, z), 0.035, 0.010, "pole", bevel=0.001)
            strap(a, [p + Z * z for p in circle(R(z) + 0.004, 20)], Z, 0.045, 0.006, "pole", closed=True)
        hoop = [Vector((0.37 * math.cos(g), ly + 0.10 + 0.40 * math.sin(g), 0)) for g in [-0.25 + (PI + 0.5) * i / 14 for i in range(15)]]
        hoop = [Vector((lw, ly, 0))] + hoop + [Vector((-lw, ly, 0))]
        for z in (4.4, 5.5, 6.6, 7.7, DECK - 0.05):
            strap(a, [p + Z * z for p in hoop], Z, 0.040, 0.005, "pole")
        for i in (3, 5, 8, 11, 13):
            p = hoop[i]
            beam(a, (p.x, p.y, 4.38), (p.x, p.y, DECK - 0.03), 0.030, 0.005, "pole", up=(p - Vector((0, ly + 0.10, 0))).normalized(), bevel=0)
        # chain across the foot of the ladder: closed
        link(a, (0, ly - 0.02, z0 + 0.30), X, Y, 0.36, 0.05, 0.006, "steel", 5)
    # platform: rings and bars to look through, toe board, railing, brackets
    gap = lambda g: abs((g - PI / 2 + PI) % (2 * PI) - PI) < 0.42                                            # the ladder comes up here
    with dens(a, 0.55):
        for q in (0.24, 0.36, 0.48, 0.60):
            strap(a, [p + Z * DECK for p in circle(q, 24)], Z, 0.030, 0.006, "deck", closed=True)
        for k in range(24):
            g = 2 * PI * k / 24 + 0.01
            d = Vector((math.cos(g), math.sin(g), 0))
            beam(a, d * (R(DECK) + 0.01) + Z * DECK, d * (DECK_R - 0.01) + Z * DECK, 0.006, 0.034, "deck", bevel=0)
        strap(a, [p + Z * (DECK + 0.04) for p in circle(DECK_R, 32)], Z, 0.14, 0.007, "pole", closed=True)
        turn(a, [(R(DECK) - 0.005, DECK - 0.10), (R(DECK) + 0.045, DECK - 0.09), (R(DECK) + 0.045, DECK + 0.02), (R(DECK) - 0.005, DECK + 0.03)], (0, 0, 0), "pole", segs=20)
        for k in range(6):
            g = PI / 3 * k + PI / 6
            d = Vector((math.cos(g), math.sin(g), 0))
            beam(a, d * (R(8.3) - 0.01) + Z * 8.32, d * (DECK_R - 0.05) + Z * (DECK - 0.03), 0.045, 0.045, "pole", bevel=0.004)
            beam(a, d * (R(DECK) + 0.02) + Z * (DECK - 0.040), d * (DECK_R - 0.005) + Z * (DECK - 0.040), 0.045, 0.040, "pole", bevel=0.003)
            weld_line(a, d * (R(8.3) + 0.01) + Z * 8.30, d * (R(8.3) + 0.012) + Z * 8.36, 0.006)
        for zr in (0.52, 1.00):
            P = [Vector((DECK_R * math.cos(g), DECK_R * math.sin(g), DECK + zr)) for g in [PI / 2 + 0.44 + (2 * PI - 0.88) * i / 28 for i in range(29)]]
            a.tube(P, 0.017, "pole", segs=7)
        for k in range(9):
            g = PI / 2 + 0.44 + (2 * PI - 0.88) * k / 8
            d = Vector((math.cos(g), math.sin(g), 0)) * DECK_R
            a.tube([d + Z * (DECK - 0.02), d + Z * (DECK + 1.0)], 0.017, "pole", segs=7)
    # lamp bar on two arms, braced
    with dens(a, 0.7):
        zq = BAR_Z
        beam(a, (-1.30, BAR_Y, zq), (1.30, BAR_Y, zq), 0.085, 0.085, "pole", bevel=0.007)
        for s in (1, -1):
            a.box((0.008, 0.094, 0.094), (s * 1.304, BAR_Y, zq), "steel_rusty", bevel=0.002)
            beam(a, (s * 0.030, -R(zq) + 0.02, zq), (s * 0.40, BAR_Y + 0.045, zq), 0.060, 0.070, "pole", bevel=0.004)
            beam(a, (s * 0.44, BAR_Y + 0.03, zq + 0.03), (s * 0.02, -R(H) + 0.02, H - 0.05), 0.035, 0.035, "pole", bevel=0.003)
            gusset(a, (s * 0.44, BAR_Y + 0.042, zq), (s, 0, 0), Y, 0.14, 0.12, "pole", 0.010)
            weld_line(a, (s * 0.35, BAR_Y + 0.046, zq + 0.040), (s * 0.46, BAR_Y + 0.046, zq + 0.040), 0.006)
        strap(a, [p + Z * zq for p in circle(R(zq) + 0.006, 20)], Z, 0.12, 0.010, "pole", closed=True)
        a.box((0.17, 0.10, 0.10), (0.10, BAR_Y + 0.02, zq + 0.09), "lamp_grey", bevel=0.008)               # junction box
        a.tube([(-1.09, BAR_Y + 0.045, zq + 0.02), (1.09, BAR_Y + 0.045, zq + 0.02)], 0.011, "steel", segs=6)
    for x, yaw in LAMPS:
        lamp(a, x, yaw)
    return a


# -- the light -------------------------------------------------------------------------------------------------------
def export(name, faces, slots):
    """faces: ([(point, uv), ...], slot, normal or None)"""
    me, co, uv, ix, mi = bpy.data.meshes.new(name), [], [], [], []
    for pts, slot in faces:
        ix.append(range(len(co), len(co) + len(pts)))
        co += [p for p, _ in pts]
        uv += [u for _, u in pts]
        mi.append(slot)
    me.from_pydata(co, [], [list(i) for i in ix])
    lay = me.uv_layers.new(name="UVMap")
    for p, s in zip(me.polygons, mi):
        p.material_index, p.use_smooth = s, True
        for li in p.loop_indices:
            lay.data[li].uv = uv[me.loops[li].vertex_index]
    for s in slots:
        me.materials.append(bpy.data.materials.new(s))
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)   # smooth round the beam; the UVs are kept per corner
    bm.to_mesh(me)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[KIT] %s: %d faces, slots %s" % (name, len(me.polygons), slots))
    return ob


def light():
    panes, rays = [], []
    LEN, SEG, RINGS = 6.5, 36, 6
    for x, yaw in LAMPS:
        M, _ = lamp_frame(x, yaw)
        w, h = PANE[0] / 2, PANE[1] / 2
        quad = lambda w, h, z: [(M @ Vector((u * w, v * h, z)), ((u + 1) / 2, (v + 1) / 2)) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        panes.append((quad(w, h, 0.024), 0))
        rays.append((quad(0.95, 0.80, 0.115), 1))
        k, zs = 0.007, (0.034, 0.10, 0.18, 0.276)             # on the inside of the visor: its roof and its cheeks
        rw, rh = lambda z: W / 2 + 0.004 + 0.014 * (z - 0.03) / 0.25 - k, lambda z: HH / 2 + 0.004 + 0.036 * (z - 0.03) / 0.25 - k
        low = lambda z: -HH / 2 + 0.03 + (z - 0.04) / 0.08 * (HH / 2 - 0.09) if z < 0.12 else -0.06 + (z - 0.12) / 0.16 * (HH / 2 + 0.09)
        for za, zb in zip(zs, zs[1:]):
            ta, tb = za / 0.28, zb / 0.28
            rays.append(([(M @ Vector((-rw(za), rh(za), za)), (0, ta)), (M @ Vector((rw(za), rh(za), za)), (1, ta)), (M @ Vector((rw(zb), rh(zb), zb)), (1, tb)), (M @ Vector((-rw(zb), rh(zb), zb)), (0, tb))], 2))
            for u in (1, -1):
                rays.append(([(M @ Vector((u * rw(za), low(za) + k, za)), (0, ta)), (M @ Vector((u * rw(za), rh(za), za)), (1, ta)), (M @ Vector((u * rw(zb), rh(zb), zb)), (1, tb)), (M @ Vector((u * rw(zb), min(rh(zb), low(zb) + k), zb)), (0, tb))], 2))

        def ring(j):
            t = (j / RINGS) ** 1.5
            z = 0.03 + LEN * t
            rw, rh = w + z * math.tan(math.radians(25)), h + z * math.tan(math.radians(21))
            e = 0.42 + 0.58 * min(1.0, t * 3)                 # from the pane's corners to round
            out = []
            for i in range(SEG + 1):
                g = 2 * PI * i / SEG
                c, s = math.cos(g), math.sin(g)
                out.append((M @ Vector((rw * math.copysign(abs(c) ** e, c), rh * math.copysign(abs(s) ** e, s), z)), (i / SEG, t)))
            return out
        G = [ring(j) for j in range(RINGS + 1)]
        for A, B in zip(G, G[1:]):
            for i in range(SEG):
                rays.append(([A[i], A[i + 1], B[i + 1], B[i]], 0))
    export("SM_Dorm_YardMast_Glass", panes, ["M_Glass"])
    export("SM_Dorm_YardMast_Beam", rays, ["M_Beam", "M_Haze", "M_Shine"])
    M, _ = lamp_frame(*LAMPS[1])
    p, d = M @ Vector((0, 0, 0.34)), M.to_3x3() @ Vector((0, 0, 1))
    print("[MAST] LAMP at %.1f %.1f %.1f cm (Unreal), pitch %.1f" % (p.x * 100, -p.y * 100, p.z * 100, math.degrees(math.asin(d.z))))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if "--light" in argv:
        return light()
    a = mast()
    ob = a.finish(tex=next((int(x[6:]) for x in argv if x.startswith("--tex=")), 2048), preview=False)
    lo, hi = [Vector([f(v.co[i] for v in ob.data.vertices) for i in range(3)]) for f in (min, max)]
    shoot(ob.name, (lo, hi), cam=(0.9, -1.3, 0.05), size=(700, 1200))
    for tag, c, r, cam in (("head", (0, -0.5, 9.7), 1.25, (0.8, -1.2, -0.55)), ("back", (0, 0.1, 9.4), 1.35, (0.7, 1.2, -0.25)), ("lamp", (0.0, -1.0, 9.62), 0.45, (0.5, -1, -0.5)),
                           ("cabinet", (0.1, 0, 1.6), 0.62, (0.9, -0.9, 0.15)), ("foot", (0, 0, 0.45), 0.75, (0.6, -1, 0.5)), ("ladder", (0, 0.4, 5.4), 1.4, (0.9, 0.9, 0.0))):
        v = Vector((r, r, r)) / math.sqrt(3)
        shoot("%s_%s" % (ob.name, tag), (Vector(c) - v, Vector(c) + v), cam, size=(900, 700))
    light()


if __name__ == "__main__":
    main()
