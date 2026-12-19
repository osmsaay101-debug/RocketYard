"""
Night ships (G-09): what the three trader ships carry at night, in the hull's local space. No collision; nothing hangs lower than
2.2 m over the deck where players walk.

  blender --background --factory-startup --python Tools/Blender/build_ship_interiors_g09_night.py -- [--tex=512] [Rich Weed Antique]

SM_Ship_Rich_NightKit     radar arch and mast over the cockpit, white bulbs bow - mast - stern, glowing gold strips along the hull
SM_Ship_Weed_NightKit     flag with a leaf at the stern, green paper lanterns to the ship's mast and the bow
SM_Ship_Antique_NightKit  mast with a patched gaff sail along the ship, amber lanterns on the stay and the boom
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_interiors_g09_common import *

style("white_paint", like="paint_white", a="#C9C8C0", b="#ABA9A0", wear=0.35, rust=0.25, rough=0.45, **CLEAN)
style("cable", kind="plain", a="#25221F", b="#191715", under="#4A443E", wear=0.3, rough=0.7, bump=0.1, **CLEAN)
style("flag_green", kind="plain", a="#3F6B33", b="#2C4F25", under="#7C9C66", wear=0.35, rough=0.95, bump=0.4, streaks=0.2, **CLEAN)
style("flag_cream", like="flag_green", a="#D7CBA6", b="#BBAD86", under="#EFE6CC")
style("canvas", kind="plain", a="#B5A480", b="#8D7C5B", under="#D3C5A4", wear=0.4, rough=0.95, bump=0.5, streaks=0.5, **CLEAN)
style("canvas_red", like="canvas", a="#8F4A36", b="#6B3527", under="#B98670")
style("canvas_blue", like="canvas", a="#5B7082", b="#425463", under="#95A6B2")
style("canvas_dark", like="canvas", a="#7A6847", b="#5A4C33")
style("spar", like="wood_weathered", a="#8A6B45", b="#5C452B", under="#B7976C", wear=0.5, bump=0.6, **CLEAN)


def sagging(p, q, sag, n=16):
    p, q = Vector(p), Vector(q)
    return [p.lerp(q, i / n) - Z * sag * 4 * (i / n) * (1 - i / n) for i in range(n + 1)]


def bulbs(a, g, line, step, glow_, r=0.034):
    way = Path(line)
    a.tube(line, 0.008, "cable", segs=5)
    n = int(way.len / step)
    for i in range(n):
        p = way.on(step * (i + 0.5))
        a.cyl(0.016, 0.045, p - Z * 0.026, "brass_old", segs=8, bevel=0.002)
        g.lathe([(0.013, 0), (0.020, -0.010), (r, -0.036), (r * 0.86, -0.062), (0.012, -0.082), (0, -0.084)], p - Z * 0.046, glow_, segs=9)


def paper_lantern(a, g, p, r, glow_):
    """A ribbed paper lantern; p: the hook above it"""
    p = Vector(p)
    a.tube([p, p - Z * 0.10], 0.004, "cable", segs=4)
    c = p - Z * (0.10 + r * 0.95)
    n = 9
    prof = []
    for i in range(n + 1):
        t = -PI / 2 + PI * i / n
        rr = max(math.cos(t) * r, r * 0.34)
        prof.append((rr * (1.0 if i % 2 else 0.965), math.sin(t) * r * 0.92))
    g.lathe(prof, c, glow_, segs=16)
    for s in (-1, 1):
        a.cyl(r * 0.37, 0.030, c + Z * s * r * 0.92, "bamboo_knot", segs=14, bevel=0.004)
    a.tube([c - Z * r * 0.94, c - Z * (r * 0.94 + 0.13)], 0.009, "cloth_red", segs=6)


def ship_lantern(a, g, p, glow_, s=1.0):
    """A hexagonal ship's lantern hanging from p"""
    p = Vector(p)
    a.tube([p + Vector((math.cos(t) * 0.028 * s, 0, math.sin(t) * 0.028 * s)) for t in [2 * PI * i / 10 for i in range(10)]], 0.005 * s, "iron_ship", segs=5, closed=True)
    t0 = p - Z * 0.028 * s
    for prof, m in (([(0.0, 0.0), (0.022, 0.0), (0.030, -0.030), (0.105, -0.085), (0.115, -0.100), (0.100, -0.104), (0, -0.104)], "iron_ship"),
                    ([(0, -0.330), (0.100, -0.330), (0.108, -0.342), (0.108, -0.366), (0.060, -0.384), (0.016, -0.392), (0.010, -0.412), (0, -0.414)], "iron_ship")):
        a.lathe([(r * s, z * s) for r, z in reversed(prof)], t0, m, segs=6)
    for k in range(6):
        t = 2 * PI * k / 6
        e = Vector((math.cos(t), math.sin(t), 0)) * 0.097 * s
        a.tube([t0 + e - Z * 0.095 * s, t0 + e - Z * 0.338 * s], 0.0075 * s, "brass_old", segs=5)
    g.lathe([(0.082 * s, -0.330 * s), (0.084 * s, -0.22 * s), (0.082 * s, -0.104 * s)], t0, glow_, segs=6)


def finish(a, g, tex, scale, views):
    ob = export(a, tex or 1024, g, (), scale)
    pictures(ob, views)


def Rich(tex):
    a, g = Asset("SM_Ship_Rich_NightKit", seed=61), None
    g = layer(a)
    warm, gold, red = glow("bulb", "#FFEBCB", 1.0), glow("gold", "#FFB44D", 0.30), glow("red", "#FF3A22", 0.5)
    # arch: two swept legs, cross plate with the radar drum
    for s in (-1, 1):
        for x0, x1 in ((-3.72, -3.02), (-3.22, -2.78)):
            a.tube([Vector((x0, s * 2.36, 2.80)), Vector((x0 + (x1 - x0) * 0.45, s * 2.32, 3.75)), Vector((x1 - 0.05, s * 2.08, 4.55)), Vector((x1, s * 1.70, 4.86))], 0.042, "white_paint", segs=12, smooth_path=5)
            a.box((0.20, 0.13, 0.016), (x0, s * 2.36, 2.806), "steel", bevel=0.004)
            for k in (-1, 1):
                a.bolt((x0 + k * 0.07, s * 2.36, 2.814), "steel", r=0.011)
        for k in (0.35, 0.62):
            p = Vector((-3.72, s * 2.36, 2.80)).lerp(Vector((-3.05, s * 2.10, 4.55)), k) + Vector((0.03, s * 0.10 * math.sin(k * PI), 0))
            q = Vector((-3.22, s * 2.36, 2.80)).lerp(Vector((-2.83, s * 2.10, 4.55)), k) + Vector((0.0, s * 0.10 * math.sin(k * PI), 0))
            a.tube([p, q], 0.022, "white_paint", segs=8)
        g.sphere(0.045, (-2.90, s * 1.95, 4.86), red if s < 0 else glow("green", "#38FF7A", 0.45), u=10, v=7)
        a.cyl(0.05, 0.03, (-2.90, s * 1.95, 4.815), "brass", segs=12)
    a.tube([Vector((-3.02, -1.75, 4.86)), Vector((-3.02, 1.75, 4.86))], 0.042, "white_paint", segs=12)
    a.tube([Vector((-2.78, -1.75, 4.86)), Vector((-2.78, 1.75, 4.86))], 0.042, "white_paint", segs=12)
    a.box((0.60, 1.10, 0.05), (-2.90, 0, 4.92), "white_paint", bevel=0.015, segs=2)
    for y in (-1.15, 1.15):  # two flood lamps looking to the bow
        with at(a, frame((1, 0, -0.45), loc=(-2.70, y, 4.98))):
            turn(a, [(0, -0.12), (0.06, -0.11), (0.11, -0.03), (0.12, 0.03), (0.105, 0.035), (0.10, 0.01), (0, 0.01)], (0, 0, 0), "white_paint", segs=18)
        with at(g, frame((1, 0, -0.45), loc=(-2.70, y, 4.98))):
            g.cyl(0.098, 0.006, (0, 0, 0.018), warm, segs=16)
        a.cyl(0.018, 0.10, (-2.74, y, 4.90), "steel", segs=8)
    # radar, mast, aerials
    turn(a, [(0, 0), (0.16, 0), (0.19, 0.03), (0.19, 0.12), (0.13, 0.19), (0.05, 0.22), (0.05, 0.27), (0, 0.27)], (-3.05, 0, 4.945), "white_paint", segs=24)
    a.box((0.11, 1.25, 0.10), (-3.05, 0, 5.26), "white_paint", rot=(0, 0, 0.5), bevel=0.03, segs=3)
    turn(a, [(0.060, 0), (0.060, 0.05), (0.038, 0.09), (0.030, 1.35), (0.018, 1.40), (0.016, 1.75), (0, 1.76)], (-2.70, 0, 4.945), "white_paint", segs=14)
    top = Vector((-2.70, 0, 6.62))
    a.tube([top + Vector((0, -0.42, -0.36)), top + Vector((0, 0.42, -0.36))], 0.015, "white_paint", segs=8)
    for y, h in ((-0.42, 0.75), (0.42, 0.55)):
        a.tube([top + Vector((0, y, -0.36)), top + Vector((-0.04, y, h - 0.36))], 0.006, "cable", segs=5)
    g.sphere(0.055, top + Z * 0.13, warm, u=12, v=8)
    # strings: mast - bow pole, mast - stern pole, a swag across the arch
    bow, stern = Vector((6.82, 0, 5.72)), Vector((-6.90, 0, 4.55))
    for p, z0 in ((bow, 2.92), (stern, 2.40)):
        turn(a, [(0.050, 0), (0.050, 0.02), (0.026, 0.05), (0.020, (p.z - z0) * 0.5), (0.016, p.z - z0)], (p.x, p.y, z0), "brass", segs=12)
        a.sphere(0.036, p + Z * 0.03, "brass", u=12, v=8)
    bulbs(a, g, sagging(top, bow, 0.42, 24), 0.42, warm)
    bulbs(a, g, sagging(top, stern, 0.28, 14), 0.42, warm)
    for s in (-1, 1):
        bulbs(a, g, sagging(Vector((-2.78, s * 1.72, 4.90)), Vector((-2.72, 0, 6.28)), 0.12, 8), 0.36, warm, r=0.028)
    # glowing gold strip in a brass rail along both sides
    side = [(-3.60, 2.43), (-2.8, 2.54), (-2.0, 2.63), (-1.2, 2.69), (0, 2.735), (1.2, 2.71), (2.0, 2.63), (2.8, 2.50), (3.6, 2.33), (4.4, 2.08), (5.2, 1.76), (5.8, 1.46), (6.4, 1.06), (6.75, 0.80)]
    for s in (-1, 1):
        P = smooth_pts([Vector((x, s * (y + 0.018), 2.30)) for x, y in side], 4)
        for dz in (-0.030, 0.030):
            a.tube([p + Z * dz for p in P], 0.011, "brass", segs=6)
        strap(g, P, Z, 0.036, 0.014, gold)
    finish(a, g, tex, 2.1, {"side": ((1.5, -15.5, 5.5), (0, 0, 4.2), 34), "arch": ((1.6, -4.6, 5.2), (-2.9, 0, 4.6), 34)})


LEAF = [(0.0, 1.00, 0.135), (0.72, 0.86, 0.120), (-0.72, 0.86, 0.120), (1.35, 0.62, 0.095), (-1.35, 0.62, 0.095), (2.05, 0.36, 0.070), (-2.05, 0.36, 0.070)]


def Weed(tex):
    a = Asset("SM_Ship_Weed_NightKit", seed=67)
    g = layer(a)
    green, lime = glow("green", "#4BE052", 0.55), glow("lime", "#B4E64A", 0.50)
    # flag pole at the stern: bamboo with rope lashings; the flag flies to the stern
    foot, head = Vector((-5.10, 1.45, 1.45)), Vector((-5.22, 1.50, 6.95))
    a.tube([foot, foot.lerp(head, 0.5) + Vector((0.02, 0.02, 0)), head], 0.045, "bamboo", segs=12, smooth_path=4)
    for k in range(9):
        p = foot.lerp(head, 0.06 + 0.11 * k)
        a.cyl(0.050, 0.016, p, "bamboo_knot", segs=12, bevel=0.003)
    for j in range(5):
        a.tube([foot + Vector((math.cos(t) * 0.055, math.sin(t) * 0.055, 0.10 + j * 0.022 + 0.010 * math.sin(t))) for t in [2 * PI * i / 10 for i in range(10)]], 0.011, "rope_ship", segs=5, closed=True)
    a.sphere(0.06, head + Z * 0.04, "brass_old", u=12, v=8)
    FW, FH = 2.05, 1.30
    o = head + Vector((-0.05, 0, -0.18 - FH))

    def flag(u, v):
        """u 0 at the pole .. 1, v 0 below .. 1"""
        wave = 0.13 * math.sin(u * 7.5 + 0.8 * v) * (0.25 + 0.75 * u)
        tear = 0.035 * math.sin(v * 31) * max(0.0, (u - 0.93) / 0.07)
        return o + Vector((-(u * FW * 0.97) + tear, wave, v * FH - 0.10 * u - 0.05 * u * math.sin(v * 3)))
    shell(a, lambda u, v, w: flag(u, v) + Y * (w - 0.5) * 0.006, 30, 12, "flag_green")
    for v0, v1 in ((0.0, 0.07), (0.93, 1.0)):
        shell(a, lambda u, v, w: flag(u, v0 + (v1 - v0) * v) + Y * (w - 0.5) * 0.013, 30, 1, "flag_cream")
    # the leaf: seven blades, sewn on both sides
    cu, cv = 0.46, 0.30
    for ang, ln, wd in LEAF:
        d, n_ = Vector((math.sin(ang), math.cos(ang))), Vector((math.cos(ang), -math.sin(ang)))

        def blade(u, v, w):
            t = u
            half = wd * math.sin(PI * min(1, t * 0.97 + 0.03)) ** 0.8 * (1 + 0.16 * math.sin(t * 34)) * (1.15 - 0.35 * t)
            q = d * ln * t * 0.78 + n_ * half * (v * 2 - 1) * 0.80
            return flag(cu + q.x / FW, cv + q.y / FH) + Y * (w - 0.5) * 0.019
        shell(a, blade, 14, 2, "flag_cream")
    a.tube([flag(cu, cv), flag(cu + 0.015, cv - 0.18)], 0.016, "flag_cream", segs=6)
    for v in (0.02, 0.5, 0.98):
        p = flag(0, v)
        a.tube([p + Vector((0.05 + math.cos(t) * 0.058, math.sin(t) * 0.058, 0)) for t in [2 * PI * i / 12 for i in range(12)]], 0.007, "rope_ship", segs=5, closed=True)
    # lines: pole - ship's mast (x 2.5, z 5.3) - bow, with lanterns
    mast, bow = Vector((2.50, 0, 5.28)), Vector((6.35, 0, 2.95))
    for line, where in ((sagging(head - Z * 0.10, mast, 0.55, 20), ((0.17, green), (0.33, lime), (0.50, green), (0.67, green), (0.84, lime))), (sagging(mast, bow, 0.12, 10), ((0.16, green), (0.36, lime)))):
        rope(a, line, 0.010, "rope_ship", step=0.10, segs=5)
        way = Path(line)
        for k, m in where:
            paper_lantern(a, g, way.on(way.len * k), a.rng.uniform(0.15, 0.185), m)
    turn(a, [(0.040, 0), (0.036, 0.6), (0.028, 1.25), (0, 1.26)], (6.35, 0, 1.72), "bamboo", segs=10)
    for x, y in ((-3.3, 2.43), (-3.3, -2.43), (3.45, 2.20), (3.45, -2.20)):  # tin lamps on the gunwale
        turn(a, [(0, 0), (0.065, 0), (0.070, 0.01), (0.060, 0.05), (0.040, 0.06)], (x, y, 1.64), "nail_rust", segs=14)
        g.lathe([(0.040, 0.06), (0.056, 0.10), (0.054, 0.16), (0.036, 0.20)], (x, y, 1.64), green, segs=12)
        turn(a, [(0.036, 0.20), (0.062, 0.205), (0.030, 0.25), (0, 0.262)], (x, y, 1.64), "nail_rust", segs=14)
    finish(a, g, tex, 1.8, {"side": ((-0.5, -15.5, 4.5), (0, 0, 3.9), 34), "flag": ((-5.2, -4.8, 5.2), (-5.7, 1.5, 5.7), 34)})


def Antique(tex):
    a = Asset("SM_Ship_Antique_NightKit", seed=71)
    g = layer(a)
    amber = glow("amber", "#FFA43C", 0.60)
    M = Vector((-4.35, 0, 1.84))
    H = 6.35
    turn(a, [(0.16, 0), (0.16, 0.10), (0.115, 0.14), (0.110, 1.0), (0.085, 4.6), (0.060, 5.9), (0.045, H), (0.075, H + 0.02), (0.060, H + 0.08), (0, H + 0.09)], M, "spar", segs=16)
    for z in (0.16, 1.05, 2.55, 4.50, 5.75):
        a.cyl(0.125 - 0.011 * z, 0.05, M + Z * z, "iron_ship", segs=16, bevel=0.006)
    # boom and gaff, forward along the ship
    b0, b1 = M + Vector((0.12, 0, 2.62)), Vector((-0.15, 0.10, 4.62))
    g0, g1 = M + Vector((0.12, 0, 5.05)), Vector((-1.35, 0.05, 8.02))
    for p, q, r in ((b0, b1, 0.055), (g0, g1, 0.046)):
        a.tube([p, p.lerp(q, 0.5) + Z * 0.02, q], r, "spar", segs=12, smooth_path=3)
        for k in (0.02, 0.98):
            a.cyl(r * 1.25, 0.05, p.lerp(q, k), "iron_ship", rot=around(q - p), segs=12, bevel=0.006)
    s0, s1, s2, s3 = b0 + Vector((0.10, 0, 0.16)), b1 + Vector((-0.20, 0, 0.14)), g1 + Vector((-0.16, 0, -0.16)), g0 + Vector((0.10, 0, -0.10))

    def sail(u, v):
        p = s0.lerp(s1, u).lerp(s3.lerp(s2, u), v)
        belly = 0.34 * math.sin(PI * u) * math.sin(PI * min(1, v * 0.95 + 0.05)) + 0.025 * math.sin(u * 16 + v * 5) + 0.018 * math.sin(v * 22 - u * 4)
        leech = 0.10 * math.sin(PI * v) * u + 0.012 * math.sin(v * 60) * (1 if u > 0.97 else 0)
        return p + Vector((-leech, belly, -0.05 * math.sin(PI * u) * (1 - v)))
    cloths = 5
    for i in range(cloths):  # sewn strips, each with its own tone
        u0, u1 = i / cloths, (i + 1) / cloths + (0.008 if i < cloths - 1 else 0)
        shell(a, lambda u, v, w: sail(u0 + (u1 - u0) * u, v) + Y * ((w - 0.5) * 0.008 + 0.003 * (i % 2)), 5, 22, "canvas")
    for uc, vc, du, dv, m, rot_ in ((0.30, 0.34, 0.085, 0.085, "canvas_red", 0.15), (0.62, 0.58, 0.075, 0.070, "canvas_blue", -0.2), (0.74, 0.22, 0.070, 0.060, "canvas_dark", 0.1), (0.18, 0.74, 0.070, 0.050, "canvas_dark", -0.1),
                                    (0.50, 0.84, 0.060, 0.045, "canvas_red", 0.25)):
        def patch(u, v, w):
            x, y = (u - 0.5) * 2 * du, (v - 0.5) * 2 * dv
            return sail(uc + x * math.cos(rot_) - y * math.sin(rot_), vc + x * math.sin(rot_) + y * math.cos(rot_)) + Y * (w - 0.5) * 0.026
        shell(a, patch, 6, 6, m)
        runs = []
        for k in range(26):  # big stitches round the patch
            t = k / 26 * 4
            e, f = int(t), t - int(t)
            x, y = ((f * 2 - 1, -1), (1, f * 2 - 1), (1 - f * 2, 1), (-1, 1 - f * 2))[e]
            for s in (-1, 1):
                P = []
                for q in (0.90, 1.12):
                    X_, Y_ = x * du * q, y * dv * q
                    P.append(sail(uc + X_ * math.cos(rot_) - Y_ * math.sin(rot_), vc + X_ * math.sin(rot_) + Y_ * math.cos(rot_)) + Y * s * 0.017)
                runs.append(P)
        cords(a, runs, 0.0045, "twine")
    edge = [sail(u / 10, 0) for u in range(11)] + [sail(1, v / 12) for v in range(1, 13)] + [sail(1 - u / 10, 1) for u in range(1, 11)] + [sail(0, 1 - v / 12) for v in range(1, 13)]
    rope(a, edge, 0.014, "rope_ship", step=0.11, segs=6)
    for k in range(8):  # lacing to the spars, hoops on the mast
        u = (k + 0.5) / 8
        for v, p, q, r in ((0, b0, b1, 0.055), (1, g0, g1, 0.046)):
            c = p.lerp(q, 0.03 + 0.93 * u)
            c = p + (q - p) * ((sail(u, v) - p).dot(q - p) / (q - p).length_squared)
            e = sail(u, v)
            a.tube([e, c + Vector((0, r + 0.012, 0)), c + Vector((0, 0, (r + 0.012) * (1 if v else -1))), c + Vector((0, -r - 0.012, 0)), e], 0.006, "rope_ship", segs=4)
    for k in range(6):
        e = sail(0, 0.08 + 0.17 * k)
        c = Vector((M.x, M.y, e.z))
        a.tube([c + Vector((math.cos(t) * 0.135 + 0.015, math.sin(t) * 0.135, 0)) for t in [2 * PI * i / 14 for i in range(14)]], 0.011, "oak_old", segs=5, closed=True)
    # standing lines
    head = M + Z * (H - 0.15)
    bow = Vector((7.00, 0, 3.75))
    stay = sagging(head, bow, 0.10, 14)
    rope(a, stay, 0.015, "rope_ship", step=0.12, segs=6)
    rope(a, sagging(head, g1, 0.04, 6), 0.011, "rope_ship", step=0.12, segs=5)
    rope(a, sagging(g1, b1 + Vector((0.02, 0, 0)), 0.02, 6), 0.010, "rope_ship", step=0.12, segs=5)
    for s in (-1, 1):
        rope(a, [head - Z * 0.1, Vector((-4.75, s * 2.52, 2.30))], 0.014, "rope_ship", step=0.15, segs=6)
        rope(a, [head - Z * 0.1, Vector((-5.75, s * 2.10, 2.35))], 0.014, "rope_ship", step=0.15, segs=6)
        a.box((0.10, 0.05, 0.14), (-4.75, s * 2.52, 2.27), "oak_dark", bevel=0.012, segs=2)
        a.box((0.10, 0.05, 0.14), (-5.75, s * 2.10, 2.32), "oak_dark", bevel=0.012, segs=2)
        for k in range(7):  # ratlines
            p, q = (head - Z * 0.1).lerp(Vector((-4.75, s * 2.52, 2.30)), 0.42 + 0.075 * k), (head - Z * 0.1).lerp(Vector((-5.75, s * 2.10, 2.35)), 0.42 + 0.075 * k)
            rope(a, sagging(p, q, 0.015, 4), 0.008, "rope_ship", step=0.12, segs=5)
    turn(a, [(0.055, 0), (0.050, 0.8), (0.036, 1.75), (0.055, 1.78), (0, 1.83)], (7.00, 0, 1.95), "spar", segs=12)
    # amber lanterns
    way = Path(stay)
    for k, drop in ((0.40, 0.45), (0.56, 0.22), (0.70, 0.0)):
        p = way.on(way.len * k)
        if drop:
            a.tube([p, p - Z * drop], 0.006, "rope_ship", segs=5)
        ship_lantern(a, g, p - Z * (drop + 0.03), amber, 1.15)
    ship_lantern(a, g, b1 + Vector((-0.10, 0, -0.09)), amber, 1.0)
    for s in (-1, 1):
        a.tube([Vector((-5.2, s * 2.34, 2.62)), Vector((-5.2, s * 2.34, 3.42)), Vector((-5.2, s * 2.20, 3.56)), Vector((-5.2, s * 2.04, 3.52))], 0.016, "iron_ship", segs=8, smooth_path=3)
        ship_lantern(a, g, Vector((-5.2, s * 2.04, 3.48)), amber, 1.2)
    finish(a, g, tex, 2.0, {"side": ((-1.0, -15.5, 5.0), (0, 0, 4.8), 32), "sail": ((1.2, -7.0, 4.6), (-2.2, 0, 5.4), 32)})


if __name__ == "__main__":
    run(dict(Rich=Rich, Weed=Weed, Antique=Antique))
