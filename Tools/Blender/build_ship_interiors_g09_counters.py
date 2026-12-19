"""
Night ships (G-09): the four traders' counters.

  blender --background --factory-startup --python Tools/Blender/build_ship_interiors_g09_counters.py -- [--tex=512] [Mafia ...]

SM_Ship_Counter_Mafia / _Stoner / _Drunkard / _BlackMarket. Built here with the customers at -y and the trader at +y; turned by 180
degrees on export, so that in Unreal the customers stand at -Y and the trader's feet are at (0, 100, 0) looking to -Y. Origin on the floor.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_ship_interiors_g09_common import *

style("leather_green", like="leather_black", a="#24402F", b="#182C20", under="#5E7A62", wear=0.4, rough=0.5, bump=0.3, **CLEAN)
style("paper", kind="plain", a="#CDBE97", b="#B09F78", under="#E6DAB8", wear=0.3, rough=0.92, bump=0.15, streaks=0.1, **CLEAN)
style("note_green", like="paper", a="#8FA27C", b="#6F845F", under="#C0CBAE")
style("cigar", kind="wood", a="#6B4326", b="#472A17", under="#8C6140", wear=0.2, rough=0.8, bump=0.2, **CLEAN)
style("whisky", kind="plain", a="#8A4A16", b="#6B360E", under="#B87432", wear=0.0, rough=0.08, bump=0.02, grime=0.15, streaks=0.0, **CLEAN)
style("glass_clear", kind="plain", a="#AEBDB8", b="#93A5A0", under="#DDE7E4", wear=0.15, rough=0.10, bump=0.02, grime=0.25, streaks=0.2, **CLEAN)
style("glass_green", like="glass_clear", a="#3F5E44", b="#2B4431", under="#86A68B")
style("glass_brown", like="glass_clear", a="#4E2D15", b="#341D0D", under="#8A5F3B")
style("glass_blue", like="glass_clear", a="#3D5C74", b="#2A4256", under="#8AA7BC")
style("herb", kind="plain", a="#5E7A35", b="#3C5422", under="#8BA257", wear=0.3, rough=0.95, bump=1.4, streaks=0.0, **CLEAN)
style("herb_dry", like="herb", a="#8C8040", b="#665A2A", under="#B0A468")
style("leaf_live", kind="plain", a="#4F7F36", b="#2F5722", under="#86AE5C", wear=0.15, rough=0.55, bump=0.3, streaks=0.0, **CLEAN)
style("clay", kind="plain", a="#A9623E", b="#82482C", under="#C98C68", wear=0.5, rough=0.9, bump=0.4, streaks=0.4, **CLEAN)
style("stripe_red", kind="plain", a="#A23B2C", b="#7F2C21", under="#C9826F", wear=0.35, rough=0.97, bump=0.4, streaks=0.1, **CLEAN)
style("stripe_gold", like="stripe_red", a="#C2913C", b="#9C722B", under="#DDBB7C")
style("stripe_green", like="stripe_red", a="#4C6E3B", b="#37532A", under="#86A273")
style("stripe_cream", like="stripe_red", a="#CDBF9E", b="#AC9D7B", under="#E6DCC4")
style("tin_old", like="tin", a="#8E918D", b="#6E716E", rust=0.45, **CLEAN)
style("enamel", like="enamel_white", a="#D5D3C6", b="#BBB8A8", wear=0.4, rust=0.3, **CLEAN)
style("cork_top", kind="plain", a="#A9794A", b="#7A5431", under="#C99B68", wear=0.4, rough=0.97, bump=0.6, streaks=0.0, **CLEAN)
style("wax", kind="plain", a="#E2D6B4", b="#CBBB92", under="#F2EBD6", wear=0.1, rough=0.45, bump=0.15, streaks=0.1, grime=0.4, **CLEAN)
style("book_red", kind="plain", a="#6E2A22", b="#4D1C17", under="#A57A5F", wear=0.6, rough=0.75, bump=0.25, streaks=0.0, **CLEAN)
style("book_blue", like="book_red", a="#2F4456", b="#213140")
style("book_green", like="book_red", a="#37482F", b="#263322")
style("ink", kind="plain", a="#2A211A", b="#1B1511", under="#4A3D30", wear=0.2, rough=0.9, bump=0.05, streaks=0.0, **CLEAN)
style("sea", kind="plain", a="#4A7280", b="#375864", under="#A8B59C", wear=0.4, rough=0.45, bump=0.08, streaks=0.1, **CLEAN)
style("land", like="sea", a="#B39A5C", b="#8F7943")
style("copper", kind="bare", a="#9A5B3A", b="#6B3D27", under="#D9956B", wear=0.5, rough=0.38, metal=0.9, rust=0.0, grime=0.9, **CLEAN)
style("steel_heat", kind="bare", a="#6E6F72", b="#4A4856", under="#A8AAAC", wear=0.5, rough=0.4, metal=0.85, rust=0.2, **CLEAN)
style("tool_red", like="paint_orange", a="#9C3526", b="#77261B", wear=0.65, rust=0.4, **CLEAN)
style("army", like="paint_green", a="#4E5738", b="#3A4229", wear=0.55, rust=0.35, **CLEAN)
style("grip", kind="plain", a="#2A2827", b="#1D1B1A", under="#5C5853", wear=0.5, rough=0.85, bump=0.2, **CLEAN)

TOP = {}


def panel(a, x0, x1, z0, z1, y, mat, trim, sign=-1):
    """A raised field with a moulding on a front at y (outwards: sign)"""
    cx, cz, w, h = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0
    a.box((w - 0.07, 0.016, h - 0.07), (cx, y + sign * 0.004, cz), mat, bevel=0.006, segs=2)
    for sz in (-1, 1):
        a.box((w, 0.022, 0.026), (cx, y + sign * 0.006, cz + sz * (h / 2 - 0.013)), trim, bevel=0.008, segs=2)
    for sx in (-1, 1):
        a.box((0.026, 0.022, h - 0.052), (cx + sx * (w / 2 - 0.013), y + sign * 0.006, cz), trim, bevel=0.008, segs=2)


def bottle(a, p, kind, glass, label=True, h=1.0):
    """kind: round, square, long, jug"""
    P = {"round": [(0, 0), (0.036, 0), (0.040, 0.006), (0.040, 0.150), (0.034, 0.175), (0.016, 0.200), (0.0135, 0.215), (0.0135, 0.262), (0.017, 0.264), (0.017, 0.276), (0.011, 0.277)],
         "long": [(0, 0), (0.033, 0), (0.037, 0.006), (0.037, 0.165), (0.028, 0.200), (0.014, 0.235), (0.012, 0.300), (0.0155, 0.302), (0.0155, 0.312), (0.010, 0.313)],
         "jug": [(0, 0), (0.050, 0), (0.060, 0.012), (0.066, 0.060), (0.060, 0.110), (0.035, 0.150), (0.016, 0.168), (0.015, 0.200), (0.020, 0.203), (0.020, 0.213), (0.012, 0.214)],
         "flask": [(0, 0), (0.044, 0), (0.048, 0.008), (0.050, 0.070), (0.046, 0.095), (0.018, 0.120), (0.016, 0.150), (0.022, 0.152), (0.022, 0.160), (0.012, 0.161)]}[kind]
    P = [(r, z * h) for r, z in P]
    p = Vector(p)
    turn(a, P, p, glass, segs=18)
    r, z = P[-1]
    a.cyl(r + 0.001, 0.020, p + Z * (z + 0.008), "cork_top", segs=10, bevel=0.002)
    if label and kind != "flask":
        R = max(q for q, _ in P) + 0.0008
        zz = 0.075 * h
        spin = a.rng.uniform(-0.5, 0.5)

        def fn(u, v, w):
            g = -PI / 2 + spin + (u - 0.5) * 2.0
            return p + Vector((math.cos(g) * (R + w * 0.0006), math.sin(g) * (R + w * 0.0006), zz - 0.035 + 0.07 * v))
        if kind != "jug":
            shell(a, fn, 8, 1, "paper")
            for k in (0.3, 0.5, 0.7):
                def fl(u, v, w, k=k):
                    g = -PI / 2 + spin + (u - 0.5) * 1.5
                    return p + Vector((math.cos(g) * (R + 0.0012 + w * 0.0003), math.sin(g) * (R + 0.0012 + w * 0.0003), zz - 0.035 + 0.07 * k + 0.004 * v * (2 if k == 0.5 else 1)))
                shell(a, fl, 6, 1, "ink")


def jar(a, p, r, h, fill, lid="cork"):
    p = Vector(p)
    turn(a, [(0, 0), (r * 0.92, 0), (r, 0.008), (r, h * 0.82), (r * 0.80, h * 0.93), (r * 0.80, h)], p, "glass_clear", segs=20)
    # the herb shows as a rough body just outside the glass, because baked glass cannot be looked through
    n = 20
    z1 = h * a.rng.uniform(0.45, 0.72)
    rings = [[p + Vector((math.cos(2 * PI * i / n) * (r + 0.0020), math.sin(2 * PI * i / n) * (r + 0.0020), z)) for i in range(n)] for z in (0.010, z1 * 0.5)]
    rings.append([p + Vector((math.cos(2 * PI * i / n) * (r + 0.0020), math.sin(2 * PI * i / n) * (r + 0.0020), z1 + a.rng.uniform(-0.010, 0.010))) for i in range(n)])
    loft(a, rings, fill, cap=False)
    if lid == "cork":
        a.cyl(r * 0.80, 0.034, p + Z * (h + 0.008), "cork_top", segs=16, bevel=0.005)
    else:
        turn(a, [(r * 0.84, 0), (r * 0.86, 0.003), (r * 0.86, 0.022), (r * 0.80, 0.028), (0, 0.029)], p + Z * (h - 0.016), "brass_old", segs=20)
    a.tube([p + Vector((math.cos(g) * r * 0.86, math.sin(g) * r * 0.86, h * 0.955)) for g in [2 * PI * i / 14 for i in range(14)]], 0.004, "twine", segs=5, closed=True)
    tag = p + Vector((0.01, -r - 0.004, h * 0.78))
    plate(a, [tag + Vector(q) for q in ((-0.020, 0, 0), (0.020, 0, 0.002), (0.021, 0, -0.026), (0, 0, -0.036), (-0.019, 0, -0.027))], 0.0016, "paper", bevel=0)


def scales(a, p, w=0.21, h=0.36, mat="brass", load=None, tilt=0.06):
    """A balance: base, column, beam, two pans on chains"""
    p = Vector(p)
    turn(a, [(0, 0), (0.070, 0), (0.072, 0.008), (0.058, 0.016), (0.030, 0.024), (0.014, 0.040), (0.011, 0.10), (0.017, 0.115), (0.011, 0.13), (0.009, h - 0.04), (0.016, h - 0.028), (0.016, h - 0.012), (0.006, h), (0.010, h + 0.016), (0, h + 0.026)],
         p, mat, segs=18)
    ends = []
    for s in (-1, 1):
        e = p + Vector((s * w, 0, h - 0.02 - s * tilt * w))
        a.tube([p + Z * (h - 0.02), p + Vector((s * w * 0.4, 0, h + 0.004 - s * tilt * w * 0.4)), p + Vector((s * w * 0.8, 0, h - 0.014 - s * tilt * w * 0.8)), e], 0.0055, mat, segs=7, smooth_path=2)
        ends.append(e)
        a.sphere(0.009, e, mat, u=8, v=6)
        pan = Vector((e.x, e.y, e.z - 0.20))
        turn(a, [(0, 0), (0.035, 0.002), (0.062, 0.014), (0.068, 0.018), (0.062, 0.018), (0.034, 0.006), (0, 0.004)], pan, mat, segs=18)
        for k in range(3):
            g = 2 * PI * k / 3 + 0.4
            a.tube([e - Z * 0.008, pan + Vector((math.cos(g) * 0.063, math.sin(g) * 0.063, 0.017))], 0.0016, mat, segs=4)
        if load and s in load:
            load[s](pan + Z * 0.006)


def bundle(a, p, yaw, n=1, mat="note_green"):
    """Banded bank notes"""
    for k in range(n):
        R = rotm("Z", math.degrees(yaw) + a.rng.uniform(-7, 7))
        q = Vector(p) + Z * (0.011 + 0.0225 * k)
        a.box((0.150, 0.066, 0.021), q, mat, rot=R, bevel=0.0015)
        a.box((0.026, 0.0675, 0.0222), q, "paper", rot=R, bevel=0.0012)


def coin_stack(a, p, n, r=0.013):
    for k in range(n):
        a.cyl(r, 0.0024, Vector(p) + Vector((a.rng.uniform(-0.0012, 0.0012), a.rng.uniform(-0.0012, 0.0012), 0.0014 + 0.0027 * k)), "brass", segs=12, bevel=0.0005)


def done(a, tex, hulls, g=None):
    for v in a.bm.verts:
        v.co = Vector((-v.co.x, -v.co.y, v.co.z))
    if g:
        for v in g.bm.verts:
            v.co = Vector((-v.co.x, -v.co.y, v.co.z))
    hulls = [[Vector((-p.x, -p.y, p.z)) for p in h] for h in hulls]
    ob = export(a, tex or 2048, g, hulls)
    pictures(ob, {"front": ((-0.75, 1.75, 1.65), (0, 0, 0.66), 30), "top": ((0.45, 0.95, 1.72), (0.05, 0, 0.95), 28), "back": ((0.9, -1.6, 1.7), (0, 0, 0.6), 28)})


# ------------------------------------------------------------------------------------------------------------------------------
def Mafia(tex):
    a = Asset("SM_Ship_Counter_Mafia", seed=11)
    W, D, H = 0.80, 0.30, 0.98
    a.box((2 * W - 0.06, 2 * D - 0.08, 0.09), (0, 0.01, 0.045), "black_wood", bevel=0.004)
    a.box((2 * W - 0.05, 0.004, 0.075), (0, -D + 0.048, 0.048), "brass", bevel=0.001)  # kick plate
    a.box((2 * W, 2 * D, 0.03), (0, 0, 0.105), "lacquer_hi", bevel=0.010, segs=2)
    a.box((2 * W - 0.05, 0.025, 0.76), (0, -D + 0.045, 0.50), "lacquer", bevel=0.002)
    for s in (-1, 1):
        a.box((0.025, 2 * D - 0.06, 0.76), (s * (W - 0.035), 0, 0.50), "lacquer", bevel=0.002)
    for i in range(3):
        c = (i - 1) * 0.495
        panel(a, c - 0.215, c + 0.215, 0.17, 0.84, -D + 0.033, "lacquer_hi", "lacquer")
        with at(a, frame((0, -1, 0), loc=(c, -D + 0.018, 0.505))):  # brass rosette
            turn(a, [(0.040, 0), (0.038, 0.005), (0.026, 0.006), (0.022, 0.012), (0.010, 0.014), (0, 0.017)], (0, 0, 0), "brass", segs=20)
            for k in range(8):
                g = 2 * PI * k / 8
                a.sphere(0.0065, (math.cos(g) * 0.032, math.sin(g) * 0.032, 0.005), "brass", u=7, v=5)
    for x in (-0.7425, -0.2475, 0.2475, 0.7425):  # half columns with brass feet and heads
        turn(a, [(0.030, 0), (0.030, 0.05), (0.022, 0.07), (0.024, 0.35), (0.021, 0.64), (0.030, 0.67), (0.030, 0.72)], (x, -D + 0.030, 0.13), "black_wood", segs=14)
        for z in (0.135, 0.805):
            turn(a, [(0.031, 0), (0.034, 0.006), (0.034, 0.034), (0.031, 0.040)], (x, -D + 0.030, z), "brass", segs=14)
    for s in (-1, 1):
        panel2 = [(s * (W - 0.018), y, z) for y, z in ((-0.19, 0.20), (0.19, 0.20), (0.19, 0.80), (-0.19, 0.80))]
        plate(a, panel2, 0.014, "lacquer_hi", bevel=0.005)
    # inside: shelves with ledgers and money
    a.box((2 * W - 0.10, 2 * D - 0.12, 0.02), (0, 0.02, 0.50), "oak_dark", bevel=0.002)
    for x in (-0.26, 0.26):
        a.box((0.02, 2 * D - 0.12, 0.74), (x, 0.02, 0.50), "oak_dark", bevel=0.002)
    for i in range(7):
        a.box((0.032, 0.17, 0.235 + 0.01 * (i % 3)), (-0.70 + i * 0.037, 0.12, 0.630), ("book_red", "book_green", "book_blue")[i % 3], bevel=0.003)
    for i in range(3):
        bundle(a, (0.0 + (i - 1) * 0.16, 0.14, 0.51), PI / 2, 3)
    a.box((0.30, 0.24, 0.20), (0.52, 0.10, 0.61), "iron_ship", bevel=0.008, segs=2)  # small safe
    with at(a, frame((0, 1, 0), loc=(0.52, 0.222, 0.61))):
        turn(a, [(0.040, 0), (0.038, 0.010), (0.016, 0.012), (0.014, 0.026), (0, 0.027)], (0.04, 0, 0), "brass", segs=18)
        a.box((0.06, 0.012, 0.012), (-0.06, 0, 0.014), "brass", bevel=0.003)
    # top
    a.box((2 * W + 0.03, 2 * D + 0.05, 0.022), (0, 0, 0.895), "lacquer", bevel=0.008, segs=2)
    a.box((2 * W + 0.08, 2 * D + 0.10, 0.034), (0, 0, 0.925), "lacquer_hi", bevel=0.012, segs=3)
    a.box((2 * W - 0.10, 2 * D - 0.08, 0.006), (0, 0, 0.9435), "leather_green", bevel=0.002)
    for s in (-1, 1):
        a.box((2 * W - 0.07, 0.014, 0.008), (0, s * (D - 0.035), 0.944), "brass", bevel=0.002)
        a.box((0.014, 2 * D - 0.06, 0.008), (s * (W - 0.045), 0, 0.944), "brass", bevel=0.002)
        for t in (-1, 1):
            a.box((0.075, 0.075, 0.042), (s * (W + 0.006), t * (D + 0.016), 0.925), "brass", bevel=0.010, segs=2)
    # brass foot rail
    for x in (-0.62, 0, 0.62):
        a.tube([(x, -D + 0.04, 0.16), (x, -D - 0.06, 0.16), (x, -D - 0.085, 0.185)], 0.011, "brass", segs=8, smooth_path=2)
    a.cyl(0.019, 1.56, (0, -D - 0.085, 0.20), "brass", rot=(0, PI / 2, 0), segs=14)
    for s in (-1, 1):
        a.sphere(0.028, (s * 0.79, -D - 0.085, 0.20), "brass", u=12, v=8)
    z = 0.947
    scales(a, (-0.46, 0.02, z), load={1: lambda p: coin_stack(a, p, 3), -1: lambda p: [a.sphere(0.012, p + Vector((x, y, 0.006)), "brass", u=7, v=5) for x, y in ((0, 0), (0.02, 0.01), (-0.015, 0.015))]})
    # cash box with its lid open towards the trader
    with at(a, move(0.10, 0.10, z) @ rotm("Z", -8)):
        a.box((0.34, 0.22, 0.008), (0, 0, 0.004), "iron_ship", bevel=0.002)
        for s in (-1, 1):
            a.box((0.34, 0.006, 0.10), (0, s * 0.107, 0.052), "army", bevel=0.002)
            a.box((0.006, 0.21, 0.10), (s * 0.167, 0, 0.052), "army", bevel=0.002)
        with at(a, move(0, 0.110, 0.102) @ rotm("X", -106)):
            a.box((0.345, 0.226, 0.010), (0, -0.113, 0.0), "army", bevel=0.004)
            a.box((0.345, 0.010, 0.020), (0, -0.222, -0.010), "army", bevel=0.003)
        for i in range(2):
            bundle(a, (-0.083 + i * 0.165, 0.005, 0.02), 0, 3)
        a.box((0.05, 0.006, 0.030), (0, -0.112, 0.070), "brass", bevel=0.002)
        a.box((0.11, 0.012, 0.010), (0, -0.126, 0.050), "brass", bevel=0.004)
    # cigar box
    with at(a, move(0.46, -0.03, z) @ rotm("Z", 12)):
        a.box((0.24, 0.17, 0.045), (0, 0, 0.0225), "cigar", bevel=0.003)
        a.box((0.215, 0.145, 0.006), (0, 0, 0.046), "paper", bevel=0.001)
        with at(a, move(0, 0.085, 0.048) @ rotm("X", 74)):
            a.box((0.24, 0.17, 0.010), (0, 0.085, 0), "cigar", bevel=0.003)
            a.box((0.20, 0.13, 0.002), (0, 0.085, 0.0062), "paper", bevel=0)
            a.cyl(0.035, 0.002, (0, 0.085, 0.0080), "book_red", segs=18)
        for i in range(9):
            x = -0.094 + i * 0.0235
            a.lathe([(0, 0), (0.006, 0.002), (0.0095, 0.012), (0.0102, 0.07), (0.0090, 0.118), (0.0040, 0.130), (0, 0.131)], (x, -0.066, 0.056), "cigar", rot=(-PI / 2, 0, 0), segs=9)
            a.cyl(0.0107, 0.013, (x, 0.030, 0.056), "brass" if i % 2 else "book_red", rot=(PI / 2, 0, 0), segs=9)
    # decanter, glasses, bell, coins, ash tray
    turn(a, [(0, 0), (0.052, 0), (0.056, 0.010), (0.056, 0.070)], (0.66, 0.17, z), "whisky", segs=14)
    turn(a, [(0.056, 0.070), (0.056, 0.105), (0.030, 0.140), (0.014, 0.155), (0.013, 0.185), (0.022, 0.192), (0.014, 0.193)], (0.66, 0.17, z), "glass_clear", segs=14)
    a.sphere(0.021, (0.66, 0.17, z + 0.210), "glass_clear", u=8, v=6)
    for x, y in ((0.55, 0.20), (0.71, 0.05)):
        turn(a, [(0, 0), (0.028, 0), (0.030, 0.006), (0.0305, 0.030)], (x, y, z), "whisky", segs=16)
        turn(a, [(0.0305, 0.030), (0.034, 0.080), (0.031, 0.080), (0.028, 0.031), (0, 0.031)], (x, y, z), "glass_clear", segs=16)
    turn(a, [(0, 0), (0.044, 0), (0.046, 0.008), (0.040, 0.012), (0.040, 0.018), (0.034, 0.036), (0.018, 0.048), (0.005, 0.051), (0.005, 0.062), (0.010, 0.066), (0, 0.071)], (-0.13, -0.19, z), "brass", segs=20)
    for x, y, n in ((-0.30, -0.17, 7), (-0.268, -0.185, 4), (-0.292, -0.137, 3), (-0.66, -0.15, 5)):
        coin_stack(a, (x, y, z), n)
    turn(a, [(0, 0.004), (0.045, 0.004), (0.050, 0.020), (0.058, 0.022), (0.060, 0), (0, 0)], (0.28, -0.20, z), "glass_clear", segs=16)
    a.cyl(0.0085, 0.075, (0.315, -0.20, z + 0.026), "cigar", rot=(0, 1.35, 0.3), segs=9)
    bundle(a, (-0.22, 0.10, z), 0.5, 2)
    a.box((0.20, 0.145, 0.016), (-0.70, 0.16, z + 0.008), "book_red", rot=(0, 0, 0.12), bevel=0.003)
    done(a, tex, [box_hull((0, 0, 0.47), (1.68, 0.70, 0.94)), box_hull((0.08, 0.05, 1.02), (1.50, 0.36, 0.16))])


def Stoner(tex):
    a = Asset("SM_Ship_Counter_Stoner", seed=23)
    rng = a.rng
    H = 0.90
    # two drift logs and crossed sticks carry the planks
    for s in (-1, 1):
        for y in (-0.20, 0.20):
            p = [Vector((s * 0.62 + rng.uniform(-0.02, 0.02), y * (1.15 - 0.3 * k), 0.0 + H * k)) + Vector((rng.uniform(-0.02, 0.02), rng.uniform(-0.015, 0.015), 0)) for k in (0, 0.33, 0.66, 0.98)]
            a.tube(p, 0.044, "drift", segs=11, smooth_path=2)
        for z in (0.20, 0.74):
            a.tube([Vector((s * 0.62, -0.30, z + 0.02)), Vector((s * 0.63, 0, z)), Vector((s * 0.62, 0.30, z - 0.01))], 0.026, "drift_warm", segs=9, smooth_path=2)
            for y in (-0.20, 0.20):
                for j in range(4):
                    g0 = 0.5 * j
                    a.tube([Vector((s * 0.62 + math.cos(g) * 0.050, y * (1.15 - 0.3 * z / H) + math.sin(g) * 0.050, z + (j - 1.5) * 0.013 + 0.016 * math.sin(g + g0))) for g in [2 * PI * i / 10 for i in range(10)]], 0.0065, "rope_ship", segs=5, closed=True)
    beam(a, (-0.70, 0.17, 0.10), (0.70, 0.15, 0.60), 0.045, 0.030, "drift", up=Y, bevel=0.006)
    beam(a, (0.70, 0.20, 0.10), (-0.70, 0.18, 0.60), 0.045, 0.030, "drift_warm", up=Y, bevel=0.006)
    a.box((1.30, 0.40, 0.022), (0, 0.03, 0.235), "drift", bevel=0.004, warp=0.004, cuts=3)  # lower shelf
    # top: uneven planks
    ys = [-0.335, -0.205, -0.07, 0.055, 0.195, 0.325]
    for i in range(5):
        w = ys[i + 1] - ys[i] - 0.006
        L = 1.58 + rng.uniform(-0.05, 0.05)
        a.box((L, w, 0.030), (rng.uniform(-0.02, 0.02), (ys[i] + ys[i + 1]) / 2, H + 0.015 - rng.uniform(0, 0.003)), ("drift", "drift_warm")[i % 2], rot=(0, 0, rng.uniform(-0.006, 0.006)), bevel=0.006, segs=2, warp=0.004, cuts=4)
        for s in (-1, 1):
            nail(a, Vector((s * 0.62, (ys[i] + ys[i + 1]) / 2, H + 0.030)), Z, r=0.006, mat="nail_rust")
    # striped cloth over the front edge, with a fringe
    bands = ["stripe_red", "stripe_gold", "stripe_green", "stripe_cream", "stripe_red", "stripe_gold", "stripe_green", "stripe_cream", "stripe_red", "stripe_gold", "stripe_green", "stripe_cream"]
    x0, x1 = -0.56, 0.50
    n = len(bands)

    def cloth(x, v):
        """v 0..1 from the back of the cloth over the edge down the front"""
        s = v * 0.78
        fold = 0.012 * math.sin(x * 21) + 0.008 * math.sin(x * 47 + 1)
        if s < 0.30:
            return Vector((x, -0.06 - s, H + 0.034 + 0.0015 * math.sin(x * 30 + s * 20)))
        if s < 0.36:
            g = (s - 0.30) / 0.06 * PI / 2
            return Vector((x, -0.36 - 0.022 * math.sin(g), H + 0.034 - 0.022 * (1 - math.cos(g))))
        k = (s - 0.36) / 0.42
        return Vector((x + 0.015 * math.sin(k * 3 + x * 5) * k, -0.382 - 0.010 - fold * k * 1.6 - 0.02 * k, H + 0.012 - (s - 0.36) - 0.03 * k * math.sin(x * 3)))
    for i, m in enumerate(bands):
        xa, xb = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
        shell(a, lambda u, v, w: cloth(xa + (xb - xa) * u, v) + Vector((0, -0.0035 * w if v > 0.45 else 0, 0.0035 * w if v <= 0.45 else 0)), 3, 22, m)
    runs = []
    for i in range(54):
        x = x0 + (x1 - x0) * (i + 0.5) / 54
        p = cloth(x, 1.0)
        runs.append([p, p + Vector((rng.uniform(-0.006, 0.006), -0.003, -0.030)), p + Vector((rng.uniform(-0.010, 0.010), 0.002, -0.060))])
    cords(a, runs, 0.0030, "twine")
    z = H + 0.031
    # jars behind, a second row in front on the cloth
    for x, y, r, h, f, lid in ((-0.62, 0.20, 0.062, 0.21, "herb", "cork"), (-0.46, 0.23, 0.055, 0.17, "herb_dry", "tin"), (-0.31, 0.20, 0.066, 0.23, "herb", "cork"), (0.36, 0.22, 0.058, 0.19, "herb", "tin"),
                               (0.51, 0.24, 0.050, 0.15, "herb_dry", "cork"), (-0.40, 0.06, 0.042, 0.12, "herb", "cork")):
        jar(a, (x, y, z), r, h, f, lid)
    # spring scale with a pan and a dial
    with at(a, move(-0.06, 0.12, z)):
        a.box((0.17, 0.15, 0.030), (0, 0, 0.015), "enamel", bevel=0.008, segs=2)
        loft(a, [[Vector((x * k, y * k, zz)) for x, y in ((-0.075, -0.055), (0.075, -0.055), (0.075, 0.055), (-0.075, 0.055))] for zz, k in ((0.028, 1.0), (0.14, 0.62), (0.165, 0.60))], "enamel", smooth=False)
        with at(a, frame((0, -1, 0.32), loc=(0, -0.0515, 0.088))):
            turn(a, [(0.048, 0), (0.048, 0.007), (0.044, 0.009), (0.043, 0.006), (0, 0.006)], (0, 0, 0), "brass_old", segs=22)
            a.cyl(0.0425, 0.002, (0, 0, 0.0065), "paper", segs=22)
            for k in range(12):
                g = 2 * PI * k / 12
                a.box((0.0022, 0.008, 0.0012), (math.cos(g) * 0.036, math.sin(g) * 0.036, 0.0080), "ink", rot=(0, 0, g - PI / 2), bevel=0)
            a.box((0.0035, 0.036, 0.0014), (0.010, 0.012, 0.0086), "stripe_red", rot=(0, 0, -0.75), bevel=0)
        turn(a, [(0, 0.165), (0.015, 0.165), (0.015, 0.180), (0.060, 0.184), (0.098, 0.206), (0.101, 0.206), (0.062, 0.180), (0, 0.178)], (0, 0, 0), "tin_old", segs=24)
        for _ in range(16):
            g, q = rng.uniform(0, 2 * PI), rng.uniform(0, 0.055)
            a.sphere(rng.uniform(0.010, 0.019), (math.cos(g) * q, math.sin(g) * q, 0.197 + 0.018 * (1 - q / 0.055)), "herb", scale=(1, 0.8, 0.75), rot=(rng.uniform(0, 3), 0, rng.uniform(0, 3)), u=7, v=5)
    # wooden bowl, tray with papers, little bags
    turn(a, [(0, 0), (0.045, 0), (0.050, 0.006), (0.085, 0.045), (0.088, 0.055), (0.080, 0.055), (0.048, 0.016), (0, 0.014)], (0.22, -0.12, z + 0.004), "oak_old", segs=22)
    for _ in range(14):
        g, q = rng.uniform(0, 2 * PI), rng.uniform(0, 0.045)
        a.sphere(rng.uniform(0.010, 0.018), (0.22 + math.cos(g) * q, -0.12 + math.sin(g) * q, z + 0.030 + 0.016 * (1 - q / 0.045)), "herb_dry", scale=(1, 0.8, 0.7), rot=(0, 0, rng.uniform(0, 3)), u=7, v=5)
    with at(a, move(-0.28, -0.17, z + 0.004) @ rotm("Z", 9)):
        a.box((0.24, 0.16, 0.010), (0, 0, 0.005), "bamboo", bevel=0.003)
        for s in (-1, 1):
            a.box((0.24, 0.010, 0.020), (0, s * 0.077, 0.010), "bamboo_knot", bevel=0.003)
            a.box((0.010, 0.145, 0.020), (s * 0.117, 0, 0.010), "bamboo_knot", bevel=0.003)
        for k in range(4):
            a.box((0.075, 0.036, 0.0012), (-0.05 + 0.006 * k, 0.02 - 0.004 * k, 0.0115 + 0.0014 * k), "paper", rot=(0, 0, 0.2 * k), bevel=0)
        for _ in range(12):
            a.sphere(rng.uniform(0.004, 0.008), (rng.uniform(0.01, 0.09), rng.uniform(-0.05, 0.05), 0.013), "herb", u=6, v=4)
    for x, y, m in ((0.40, -0.10, "cloth_canvas"), (0.47, -0.19, "cloth_canvas"), (0.36, -0.22, "cloth_canvas")):
        turn(a, [(0, 0), (0.030, 0.002), (0.038, 0.022), (0.030, 0.048), (0.012, 0.060), (0.011, 0.066), (0.022, 0.084), (0.016, 0.084), (0, 0.070)], (x, y, z + 0.004), m, segs=12)
        a.tube([Vector((x + math.cos(g) * 0.0125, y + math.sin(g) * 0.0125, z + 0.067)) for g in [2 * PI * i / 9 for i in range(9)]], 0.0028, "twine", segs=5, closed=True)
    # pot with a leafy plant
    c = Vector((0.67, 0.05, z))
    turn(a, [(0, 0), (0.050, 0), (0.066, 0.090), (0.074, 0.092), (0.075, 0.115), (0.066, 0.115), (0.060, 0.098), (0, 0.098)], c, "clay", segs=20)
    a.cyl(0.061, 0.006, c + Z * 0.099, "herb_dry", segs=16)
    for s in range(5):
        g, tip = 2 * PI * s / 5 + 0.3, None
        top = c + Vector((math.cos(g) * (0.05 + 0.02 * (s % 2)), math.sin(g) * 0.06, 0.25 + 0.05 * (s % 3)))
        a.tube([c + Z * 0.10, (c + Z * 0.18).lerp(top, 0.5), top], 0.0035, "leaf_live", segs=5, smooth_path=2)
        for hh in (0.55, 1.0):
            b = (c + Z * 0.10).lerp(top, hh)
            for k in range(7):
                q = g + (k - 3) * 0.62
                L = (0.085 - 0.008 * abs(k - 3)) * (0.75 + 0.35 * hh)
                dr = Vector((math.cos(q), math.sin(q), 0.25 - 0.10 * abs(k - 3)))
                sd = dr.cross(Z).normalized() * L * 0.12
                plate(a, [b, b + dr * L * 0.45 + sd, b + dr * L - Z * 0.018, b + dr * L * 0.45 - sd], 0.0016, "leaf_live", bevel=0)
    # crate and sacks below
    a.box((0.44, 0.30, 0.20), (-0.34, 0.06, 0.350), "crate_wood", bevel=0.004)
    for zz in (0.30, 0.40):
        a.box((0.46, 0.014, 0.075), (-0.34, -0.098, zz), "crate_wet", bevel=0.003)
    for x, y, m in ((0.14, 0.04, "cloth_canvas"), (0.42, 0.06, "cloth_canvas")):
        turn(a, [(0, 0), (0.10, 0.004), (0.135, 0.06), (0.130, 0.15), (0.095, 0.23), (0.040, 0.262), (0.036, 0.275), (0.060, 0.32), (0.045, 0.322), (0, 0.285)], (x, y, 0.247), m, segs=16)
        rope(a, [Vector((x + math.cos(g) * 0.040, y + math.sin(g) * 0.040, 0.520)) for g in [2 * PI * i / 12 for i in range(13)]], 0.006, "rope_ship", step=0.03, segs=6)
    done(a, tex, [box_hull((0, 0, 0.465), (1.60, 0.70, 0.93)), box_hull((0.0, 0.16, 1.03), (1.46, 0.30, 0.20))])


def Drunkard(tex):
    a = Asset("SM_Ship_Counter_Drunkard", seed=37)
    rng = a.rng
    W, D, H = 0.79, 0.31, 0.93
    # an old chest of drawers used as a bar
    for s in (-1, 1):
        for y in (-1, 1):
            turn(a, [(0.030, 0), (0.040, 0.015), (0.042, 0.040), (0.026, 0.060), (0.034, 0.085)], (s * (W - 0.07), y * (D - 0.06), 0), "oak_dark", segs=14)
    a.box((2 * W - 0.02, 2 * D - 0.01, 0.045), (0, 0, 0.105), "oak_dark", bevel=0.012, segs=2)
    a.box((2 * W - 0.07, 2 * D - 0.07, 0.75), (0, 0, 0.49), "oak_old", bevel=0.004)
    for x in (-0.735, -0.245, 0.245, 0.735):
        a.box((0.055, 0.030, 0.74), (x, -D + 0.030, 0.49), "oak_dark", bevel=0.006, segs=2)
    for row, (z0, z1) in enumerate(((0.145, 0.365), (0.380, 0.600), (0.615, 0.835))):
        for i in range(3):
            c = (i - 1) * 0.49
            pull = 0.085 if (row, i) == (2, 2) else 0.028 if (row, i) == (1, 0) else 0.0
            y = -D + 0.022 - pull
            a.box((0.425, 0.022, z1 - z0), (c, y, (z0 + z1) / 2), "oak_old", bevel=0.005, segs=2)
            a.box((0.355, 0.012, z1 - z0 - 0.07), (c, y - 0.012, (z0 + z1) / 2), "oak_dark", bevel=0.005, segs=2)
            if pull:
                for s in (-1, 1):
                    a.box((0.012, pull + 0.02, z1 - z0 - 0.03), (c + s * 0.200, y + pull / 2, (z0 + z1) / 2), "oak_dark", bevel=0.001)
                if pull > 0.05:
                    for k in range(3):
                        a.box((0.11, 0.004, 0.07), (c - 0.11 + 0.10 * k, y + 0.03, z1 - 0.005), ("paper", "cloth_red", "paper")[k], rot=(0.3, 0.2 * (k - 1), 0), bevel=0)
            for s in (-1, 1):  # drop handles
                q = Vector((c + s * 0.09, y - 0.019, (z0 + z1) / 2 + 0.012))
                with at(a, frame((0, -1, 0), loc=q)):
                    turn(a, [(0.020, 0), (0.018, 0.004), (0.008, 0.006), (0.007, 0.012), (0, 0.014)], (0, 0, 0), "brass_old", segs=12)
                a.tube([q + Vector((-0.014, -0.011, 0)), q + Vector((-0.020, -0.013, -0.018)), q + Vector((0, -0.014, -0.032)), q + Vector((0.020, -0.013, -0.018)), q + Vector((0.014, -0.011, 0))], 0.0035, "brass_old", segs=6, smooth_path=2)
            with at(a, frame((0, -1, 0), loc=(c, y - 0.018, (z0 + z1) / 2))):
                a.cyl(0.011, 0.003, (0, 0, 0.001), "brass_old", segs=12)
                a.box((0.003, 0.010, 0.001), (0, -0.002, 0.0028), "ink", bevel=0)
    for s in (-1, 1):  # iron corners and a worn strap
        for z in (0.16, 0.80):
            a.box((0.004, 0.16, 0.05), (s * (W - 0.034), -D + 0.12, z), "iron_ship", bevel=0.001)
            for k in (0, 1):
                a.bolt((s * (W - 0.031), -D + 0.08 + 0.08 * k, z), "iron_ship", normal=X * s, r=0.008)
    with at(a, move(0, 0, 0)):
        a.box((2 * W + 0.01, 2 * D + 0.01, 0.022), (0, 0, 0.880), "oak_dark", bevel=0.008, segs=2)
        for i, (y0, y1) in enumerate(((-0.335, -0.12), (-0.12, 0.105), (0.105, 0.335))):
            a.box((2 * W + 0.06, y1 - y0 - 0.003, 0.034), (0, (y0 + y1) / 2, 0.908), "oak_old", bevel=0.006, segs=2, warp=0.0015, cuts=3)
    z = 0.926
    # lace cloth that hangs over the front
    def lace(u, v, w):
        x = -0.50 + 0.46 * u
        s = v * 0.36
        if s < 0.22:
            return Vector((x, -0.115 - s, z + 0.001 + 0.002 * w))
        k = (s - 0.22) / 0.14
        return Vector((x, -0.340 - 0.004 - 0.006 * math.sin(x * 40) * k - 0.002 * w, z - 0.004 - (s - 0.22) + 0.030 * abs(math.sin(u * PI * 4)) * k))
    shell(a, lace, 24, 14, "stripe_cream")
    # bottles
    for x, y, k, gl, h in ((-0.70, 0.22, "long", "glass_green", 1.0), (-0.60, 0.25, "round", "glass_brown", 1.05), (-0.50, 0.22, "long", "glass_brown", 0.92), (-0.66, 0.11, "jug", "glass_clear", 1.0), (-0.53, 0.10, "flask", "glass_blue", 1.0),
                           (-0.40, 0.26, "round", "glass_green", 0.9), (0.70, 0.24, "long", "glass_green", 0.95)):
        bottle(a, (x, y, z), k, gl, h=h)
    a.lathe([(0, 0), (0.033, 0), (0.037, 0.006), (0.037, 0.165), (0.028, 0.200), (0.014, 0.235), (0.012, 0.300), (0.0155, 0.302), (0.0155, 0.312), (0, 0.313)], (0.06, -0.235, z + 0.037), "glass_green", rot=(0, PI / 2, 0.22), segs=16)  # empty one
    # mantel clock
    with at(a, move(-0.16, 0.17, z) @ rotm("Z", 6)):
        a.box((0.27, 0.135, 0.030), (0, 0, 0.015), "black_wood", bevel=0.008, segs=2)
        a.box((0.215, 0.105, 0.155), (0, 0, 0.107), "lacquer", bevel=0.004)
        top = [Vector((0.1075 * math.cos(PI * i / 14), 0, 0.185 + 0.082 * math.sin(PI * i / 14))) for i in range(15)]
        loft(a, [[p + Y * s * 0.0525 for p in top] for s in (-1, 1)], "lacquer", smooth=False)
        strap(a, [p * 1.0 + Vector((0, 0, 0.004)) for p in top], Y, 0.122, 0.010, "black_wood")
        for s in (-1, 1):
            turn(a, [(0.013, 0), (0.013, 0.012), (0.008, 0.020), (0.009, 0.110), (0.013, 0.118), (0.013, 0.130)], (s * 0.098, -0.058, 0.030), "brass", segs=12)
        with at(a, frame((0, -1, 0), loc=(0, -0.053, 0.165))):
            turn(a, [(0.074, 0), (0.074, 0.007), (0.067, 0.011), (0.064, 0.006), (0, 0.006)], (0, 0, 0), "brass", segs=28)
            a.cyl(0.063, 0.002, (0, 0, 0.0065), "paper", segs=28)
            for k in range(12):
                g = 2 * PI * k / 12
                a.box((0.0035 if k % 3 else 0.006, 0.013, 0.0012), (math.cos(g) * 0.052, math.sin(g) * 0.052, 0.0080), "ink", rot=(0, 0, g - PI / 2), bevel=0)
            a.box((0.005, 0.034, 0.0014), (-0.012, 0.011, 0.0088), "ink", rot=(0, 0, 0.83), bevel=0)
            a.box((0.0035, 0.048, 0.0014), (0.018, 0.015, 0.0098), "ink", rot=(0, 0, -0.88), bevel=0)
            a.sphere(0.005, (0, 0, 0.010), "brass", u=8, v=5)
        a.sphere(0.014, (0, 0, 0.288), "brass", u=10, v=7)
    # globe
    c = Vector((0.14, 0.20, z))
    turn(a, [(0, 0), (0.060, 0), (0.062, 0.010), (0.030, 0.022), (0.012, 0.045), (0.011, 0.065), (0, 0.066)], c, "oak_dark", segs=18)
    a.sphere(0.085, c + Z * 0.165, "sea", rot=(0.4, 0, 0), u=24, v=15)
    for g, q, r in ((4.3, 0.25, 0.045), (5.1, -0.35, 0.036), (5.6, 0.35, 0.030), (3.6, -0.1, 0.030)):
        nn = Vector((math.cos(g) * math.cos(q), math.sin(g) * math.cos(q), math.sin(q)))
        F = frame(nn, loc=(0, 0, 0))
        ol = [(F @ Vector((math.cos(t) * r * (1 + 0.35 * math.sin(3 * t + g)), math.sin(t) * r * (1 + 0.25 * math.cos(2 * t + q)), 0.0855))).normalized() * 0.0862 + c + Z * 0.165 for t in [2 * PI * i / 12 for i in range(12)]]
        t = bmesh.new()
        m = t.verts.new(nn * 0.0866 + c + Z * 0.165)
        vs = [t.verts.new(p) for p in ol]
        for i in range(12):
            t.faces.new((m, vs[i], vs[(i + 1) % 12])).smooth = True
        a.add(t, "land")
    a.tube([c + Z * 0.165 + Vector((0.094 * math.cos(t) * 0.92, 0, 0.094 * math.sin(t))) for t in [-PI / 2 + PI * i / 12 for i in range(13)]], 0.004, "brass", segs=6)
    # candle stick, telescope, books, mug, frame, pocket watch
    c = Vector((0.30, 0.05, z))
    turn(a, [(0, 0), (0.048, 0), (0.050, 0.006), (0.022, 0.014), (0.010, 0.030), (0.016, 0.045), (0.009, 0.060), (0.011, 0.110), (0.026, 0.118), (0.026, 0.123), (0.013, 0.125), (0.013, 0.135), (0, 0.135)], c, "brass_old", segs=18)
    turn(a, [(0.0115, 0.130), (0.0115, 0.205), (0.009, 0.212), (0, 0.210)], c, "wax", segs=12)
    a.tube([c + Vector((0.011, 0, 0.205)), c + Vector((0.0135, 0.002, 0.18)), c + Vector((0.013, 0.003, 0.155))], 0.004, "wax", segs=6)
    a.cyl(0.0014, 0.014, c + Z * 0.216, "ink", segs=5)
    for i, (m, yaw) in enumerate((("book_blue", 0.10), ("book_red", -0.08), ("book_green", 0.22))):
        q = Vector((0.53, 0.20, z + 0.019 + 0.036 * i))
        a.box((0.21 - 0.012 * i, 0.145 - 0.006 * i, 0.034), q, m, rot=(0, 0, yaw), bevel=0.004)
        a.box((0.196 - 0.012 * i, 0.140 - 0.006 * i, 0.026), q + Vector((0.010, -0.005, 0)), "paper", rot=(0, 0, yaw), bevel=0.001)
    with at(a, move(0.56, -0.20, z + 0.030) @ rotm("Z", 12) @ rotm("Y", 90)):
        turn(a, [(0, -0.17), (0.021, -0.17), (0.026, -0.165), (0.026, -0.150), (0.0225, -0.147), (0.0225, -0.04), (0.0245, -0.035), (0.0245, -0.025), (0.0195, -0.022), (0.0195, 0.075), (0.0215, 0.08), (0.0215, 0.09), (0.0165, 0.093), (0.0165, 0.165), (0.021, 0.17), (0.021, 0.185), (0.012, 0.187), (0, 0.183)],
             (0, 0, 0), "brass", segs=20)
        a.cyl(0.0232, 0.095, (0, 0, -0.094), "book_red", segs=20)
    turn(a, [(0, 0), (0.040, 0), (0.042, 0.005), (0.038, 0.10), (0.040, 0.104), (0.034, 0.104), (0.033, 0.012), (0, 0.012)], (-0.08, -0.17, z), "tin_old", segs=20)
    a.tube([Vector((-0.08 + 0.038, -0.17, z + 0.085)), Vector((-0.08 + 0.070, -0.172, z + 0.080)), Vector((-0.08 + 0.072, -0.172, z + 0.035)), Vector((-0.08 + 0.040, -0.17, z + 0.025))], 0.005, "tin_old", segs=7, smooth_path=3)
    with at(a, move(0.66, 0.02, z) @ rotm("Z", -18) @ rotm("X", -14)):  # picture frame leaning on a stay
        for s in (-1, 1):
            a.box((0.20, 0.016, 0.024), (0, 0, 0.125 + s * 0.112), "brass_old", bevel=0.006, segs=2)
            a.box((0.024, 0.016, 0.224), (s * 0.088, 0, 0.125), "brass_old", bevel=0.006, segs=2)
        a.box((0.158, 0.006, 0.206), (0, 0.002, 0.125), "sea", bevel=0)
        plate(a, [(-0.060, -0.003, 0.075), (0.060, -0.003, 0.075), (0.045, -0.003, 0.055), (-0.045, -0.003, 0.055)], 0.003, "ink", bevel=0)
        plate(a, [(-0.030, -0.003, 0.080), (0.045, -0.003, 0.085), (-0.010, -0.003, 0.185)], 0.003, "paper", bevel=0)
        a.tube([Vector((0, 0.005, 0.20)), Vector((0, 0.090, 0.018))], 0.004, "iron_ship", segs=6)
    for x, y, n in ((0.20, -0.18, 4), (0.235, -0.16, 2), (0.21, -0.145, 1)):
        coin_stack(a, (x, y, z), n)
    # inside for the trader: a shelf board with bottles on the back
    a.box((2 * W - 0.14, 0.012, 0.66), (0, D - 0.030, 0.49), "oak_dark", bevel=0.002)
    for zz in (0.30, 0.60):
        a.box((2 * W - 0.12, 0.10, 0.018), (0, D + 0.010, zz), "oak_old", bevel=0.003)
        for i in range(6):
            bottle(a, (-0.60 + i * 0.235 + rng.uniform(-0.03, 0.03), D + 0.012, zz + 0.009), rng.choice(("round", "long")), rng.choice(("glass_green", "glass_brown", "glass_clear")), label=False, h=0.75)
    done(a, tex, [box_hull((0, 0.02, 0.463), (1.66, 0.74, 0.926)), box_hull((0.0, 0.17, 1.05), (1.50, 0.28, 0.26))])


def BlackMarket(tex):
    a = Asset("SM_Ship_Counter_BlackMarket", seed=53)
    g = layer(a)
    rng = a.rng

    def crate(c, size, boards=4, mat="rough_board", lid=True):
        """An open-slat crate round a dark box; c: middle of its floor"""
        c, (w, d, h) = Vector(c), size
        a.box((w - 0.05, d - 0.05, h - 0.02), c + Z * (h / 2), "ink", bevel=0)
        for s in (-1, 1):
            for i in range(boards):
                bh = h / boards
                q = c + Z * (bh * (i + 0.5))
                a.box((w - 0.01, 0.018, bh - 0.012), q + Y * s * (d / 2 - 0.012), mat, bevel=0.003, warp=0.002, cuts=2)
                a.box((0.018, d - 0.05, bh - 0.012), q + X * s * (w / 2 - 0.012), mat, bevel=0.003, warp=0.002, cuts=2)
            for t in (-1, 1):
                a.box((0.055, 0.020, h), c + Vector((s * (w / 2 - 0.030), t * (d / 2 + 0.004), h / 2)), "rough_dark", bevel=0.004)
                for zz in (0.10, 0.90):
                    for dx in (-0.014, 0.014):
                        nail(a, c + Vector((s * (w / 2 - 0.030) + dx, t * (d / 2 + 0.014), h * zz)), Y * t, r=0.005, mat="nail_rust")
        if lid:
            n = max(3, round(d / 0.12))
            for i in range(n):
                a.box((w + 0.01, d / n - 0.007, 0.020), c + Vector((0, -d / 2 + (i + 0.5) * d / n, h + 0.010)), mat if i % 2 else "rough_dark", bevel=0.004, warp=0.002, cuts=2)

    crate((-0.46, 0, 0), (0.66, 0.56, 0.44))
    crate((-0.43, 0.01, 0.46), (0.60, 0.52, 0.40), boards=3, mat="drift")
    crate((0.40, 0.01, 0), (0.78, 0.58, 0.42), boards=4, mat="drift")
    crate((0.47, 0.0, 0.44), (0.58, 0.52, 0.42), boards=4)
    # planks across the top
    for i, (y0, y1) in enumerate(((-0.335, -0.165), (-0.165, 0.02), (0.02, 0.17), (0.17, 0.33))):
        a.box((1.60 + rng.uniform(-0.06, 0.05), y1 - y0 - 0.006, 0.034), (rng.uniform(-0.015, 0.015), (y0 + y1) / 2, 0.905 - rng.uniform(0, 0.003)), ("rough_board", "rough_dark", "drift", "rough_board")[i], rot=(0, 0, rng.uniform(-0.008, 0.008)), bevel=0.006, segs=2, warp=0.003, cuts=4)
        for s in (-1, 1):
            nail(a, Vector((s * 0.66, (y0 + y1) / 2, 0.922)), Z, r=0.007, mat="nail_rust")
    for s in (-1, 1):
        a.box((0.05, 0.56, 0.022), (s * 0.70 - 0.02, 0, 0.885), "rough_dark", bevel=0.004)
    z = 0.924
    # tarp thrown over the left end, hanging down front and side
    def tarp(u, v, w):
        x = -0.865 + 0.64 * u
        s = (v - 0.36) * 1.30  # along y and down the front
        wr = 0.006 * math.sin(x * 33 + v * 9) + 0.005 * math.sin(x * 15 - v * 21)
        edge = 0.020 * math.sin(u * 17)
        if s > -0.06:
            k = s + 0.06
            y, zz = -0.350 - 0.030 * min(1, k * 8) - wr * 0.9 * min(1, k * 3) - 0.04 * k, z + 0.010 - k * (0.78 + edge)
        else:
            y, zz = -0.350 - (s + 0.06), z + 0.010 + abs(wr) * 0.9
        drop = max(0.0, (0.10 - u) / 0.10)
        zz -= drop * 0.16
        return Vector((x + drop * 0.035, y - (0.004 * w if s > -0.06 else 0), zz + (0.004 * w if s <= -0.06 else 0)))
    shell(a, tarp, 24, 30, "tarp_green")
    for u in (0.12, 0.40, 0.68, 0.95):  # eyelets
        p = tarp(u, 0.965, 1)
        with at(a, frame((0, -1, 0), loc=p)):
            turn(a, [(0.009, -0.001), (0.017, 0), (0.016, 0.004), (0.009, 0.004)], (0, 0, 0), "brass_old", segs=12)
    rope(a, [tarp(0.95, 0.965, 1), tarp(0.95, 0.965, 1) + Vector((0.02, -0.01, -0.10)), tarp(0.95, 0.965, 1) + Vector((0.05, -0.005, -0.24))], 0.007, "rope_ship", step=0.04, segs=6)
    # stencil rocket on the right crate
    with at(a, frame((0, -1, 0), loc=(0.47, -0.263, 0.65)) @ rotm("Z", -20)):
        plate(a, [(-0.030, -0.09, 0), (0.030, -0.09, 0), (0.034, 0.03, 0), (0.020, 0.085, 0), (0, 0.115, 0), (-0.020, 0.085, 0), (-0.034, 0.03, 0)], 0.002, "stripe_red", bevel=0)
        for s in (-1, 1):
            plate(a, [(s * 0.034, -0.03, 0), (s * 0.072, -0.085, 0), (s * 0.072, -0.125, 0), (s * 0.034, -0.088, 0)], 0.002, "stripe_red", bevel=0)
        plate(a, [(-0.018, -0.10, 0), (0.018, -0.10, 0), (0, -0.15, 0)], 0.002, "stripe_gold", bevel=0)
    # rocket engine bell with its pipes
    c = Vector((0.47, 0.08, z))
    prof = [(0.135, 0), (0.139, 0.004), (0.130, 0.030), (0.108, 0.085), (0.080, 0.140), (0.050, 0.185), (0.043, 0.205), (0.050, 0.225), (0.066, 0.245), (0.068, 0.300), (0.052, 0.318), (0.030, 0.325), (0.028, 0.345), (0, 0.346)]
    turn(a, prof, c, "steel_heat", segs=36)
    for zz, r in ((0.030, 0.133), (0.085, 0.111), (0.140, 0.083)):
        a.tube([c + Vector((math.cos(t) * r, math.sin(t) * r, zz)) for t in [2 * PI * i / 32 for i in range(32)]], 0.0055, "copper", segs=6, closed=True)
    for k in range(4):
        t = PI / 4 + k * PI / 2
        e = Vector((math.cos(t), math.sin(t), 0))
        a.tube([c + e * 0.112 + Z * 0.085, c + e * 0.125 + Z * 0.15, c + e * 0.105 + Z * 0.24, c + e * 0.066 + Z * 0.275], 0.0070, "copper", segs=8, smooth_path=3)
        a.cyl(0.011, 0.016, c + e * 0.072 + Z * 0.274, "brass", rot=around(e), segs=6, bevel=0.002)
    for k in range(8):
        t = 2 * PI * k / 8
        a.bolt(c + Vector((math.cos(t) * 0.042, math.sin(t) * 0.042, 0.3225)), "steel_rusty", r=0.006)
    # toolbox, open
    with at(a, move(-0.02, 0.17, z) @ rotm("Z", -5)):
        a.box((0.36, 0.17, 0.006), (0, 0, 0.003), "tool_red", bevel=0.001)
        for s in (-1, 1):
            a.box((0.36, 0.006, 0.12), (0, s * 0.083, 0.06), "tool_red", bevel=0.002)
            a.box((0.006, 0.165, 0.12), (s * 0.177, 0, 0.06), "tool_red", bevel=0.002)
        with at(a, move(0, 0.088, 0.122) @ rotm("X", -112)):
            a.box((0.364, 0.176, 0.006), (0, -0.088, 0), "tool_red", bevel=0.002)
        for i, (m, L) in enumerate((("steel", 0.30), ("grip", 0.26), ("steel", 0.28), ("stripe_gold", 0.24), ("grip", 0.29))):
            a.cyl(0.011, L, (0, -0.06 + i * 0.030, 0.095 + 0.010 * (i % 2)), m, rot=(0, PI / 2 + rng.uniform(-0.05, 0.05), rng.uniform(-0.05, 0.05)), segs=10, bevel=0.003)
    # big wrench and crowbar in front
    with at(a, move(-0.02, -0.20, z + 0.011) @ rotm("Z", 11)):
        a.box((0.30, 0.030, 0.012), (0, 0, 0), "steel_dark", bevel=0.005, segs=2)
        for s in (-1, 1):
            F = [(s * x, y, 0) for x, y in ((0.14, -0.018), (0.165, -0.036), (0.205, -0.030), (0.212, -0.014), (0.180, -0.012), (0.180, 0.014), (0.212, 0.016), (0.205, 0.032), (0.165, 0.036), (0.14, 0.018))]
            loft(a, [[Vector(p) + Z * h for p in F] for h in (-0.008, 0.008)], "steel_dark", smooth=False)
    bar = [Vector(p) for p in ((-0.12, -0.285, 0.012), (0.20, -0.292, 0.012), (0.34, -0.285, 0.012), (0.375, -0.265, 0.014), (0.380, -0.232, 0.020))]
    a.tube([p + Z * z for p in bar], 0.0095, "tool_red", segs=8, smooth_path=3)
    # round gauge, ammo tin, walkie talkie
    with at(a, move(0.23, -0.10, z) @ rotm("Z", 15) @ rotm("X", -18)):
        with at(a, frame((0, -1, 0), loc=(0, 0.01, 0.055))):
            turn(a, [(0.050, -0.030), (0.054, -0.028), (0.054, 0), (0.050, 0.006), (0.047, 0.002), (0, 0.002)], (0, 0, 0), "brass_old", segs=26)
            a.cyl(0.0465, 0.002, (0, 0, 0.0025), "enamel", segs=26)
            for k in range(9):
                t = -0.7 + (PI + 1.4) * k / 8
                a.box((0.0022, 0.009, 0.001), (math.cos(t) * 0.038, math.sin(t) * 0.038, 0.004), "ink" if k < 7 else "stripe_red", rot=(0, 0, t - PI / 2), bevel=0)
            a.box((0.003, 0.036, 0.0012), (0.010, 0.012, 0.0048), "stripe_red", rot=(0, 0, -0.7), bevel=0)
        a.cyl(0.012, 0.030, (0, 0.02, 0.000), "brass", segs=6, bevel=0.002)
    a.box((0.20, 0.10, 0.13), (-0.36, 0.22, z + 0.083), "army", rot=(0, 0, 0.1), bevel=0.005, segs=2)
    a.box((0.206, 0.106, 0.022), (-0.36, 0.22, z + 0.152), "army", rot=(0, 0, 0.1), bevel=0.005, segs=2)
    a.tube([Vector((-0.42, 0.215, z + 0.163)), Vector((-0.41, 0.216, z + 0.185)), Vector((-0.31, 0.226, z + 0.185)), Vector((-0.30, 0.227, z + 0.163))], 0.005, "steel_dark", segs=7, smooth_path=2)
    with at(a, move(0.71, -0.19, z) @ rotm("Z", -30)):
        a.box((0.060, 0.034, 0.145), (0, 0, 0.0725), "grip", bevel=0.007, segs=2)
        a.cyl(0.0045, 0.15, (-0.020, 0.004, 0.215), "grip", segs=8)
        for k in range(5):
            a.box((0.038, 0.002, 0.003), (0.0, -0.0175, 0.085 + 0.009 * k), "ink", bevel=0)
        a.box((0.034, 0.002, 0.018), (0, -0.0175, 0.055), "stripe_gold", bevel=0)
    # storm lantern: the only glowing thing
    c = Vector((-0.64, 0.10, z + 0.014))
    turn(a, [(0, 0), (0.070, 0), (0.074, 0.008), (0.074, 0.040), (0.050, 0.056), (0.040, 0.060), (0.040, 0.072), (0, 0.072)], c, "pipe_rust", segs=24)
    turn(a, [(0.036, 0.205), (0.052, 0.210), (0.054, 0.222), (0.030, 0.245), (0.028, 0.268), (0.034, 0.272), (0.012, 0.288), (0, 0.289)], c, "pipe_rust", segs=24)
    for s in (-1, 1):
        a.tube([c + Vector((s * 0.066, 0, 0.045)), c + Vector((s * 0.085, 0, 0.09)), c + Vector((s * 0.085, 0, 0.19)), c + Vector((s * 0.050, 0, 0.232))], 0.0065, "pipe_rust", segs=8, smooth_path=3)
    for k in range(4):
        t = PI / 4 + k * PI / 2
        a.tube([c + Vector((math.cos(t) * r, math.sin(t) * r, zz)) for r, zz in ((0.042, 0.070), (0.056, 0.105), (0.058, 0.145), (0.044, 0.205))], 0.0022, "steel_rusty", segs=5, smooth_path=2)
    a.tube([c + Vector((-0.085, 0, 0.17)), c + Vector((-0.075, -0.03, 0.30)), c + Vector((0, -0.04, 0.345)), c + Vector((0.075, -0.03, 0.30)), c + Vector((0.085, 0, 0.17))], 0.0025, "steel_rusty", segs=5, smooth_path=4)
    turn(g, [(0.034, 0.073), (0.050, 0.105), (0.052, 0.140), (0.040, 0.190), (0.034, 0.206)], c, glow("lamp", "#FFB45A", 0.55), segs=20)
    # chain and padlock on the lower crate
    chain(a, hang_line(Vector((0.05, -0.305, 0.36)), Vector((0.75, -0.305, 0.36)), 0.12), "chain_ship", ln=0.052, w=0.032, r=0.0048, segs=5)
    a.box((0.055, 0.022, 0.050), (0.40, -0.318, 0.215), "brass_old", bevel=0.005, segs=2)
    done(a, tex, [box_hull((0, 0, 0.462), (1.64, 0.70, 0.924)), box_hull((-0.05, 0.14, 1.03), (1.40, 0.32, 0.22))], g)


def hang_line(p, q, sag, n=12):
    return [p.lerp(q, i / n) - Z * sag * 4 * (i / n) * (1 - i / n) for i in range(n + 1)]


if __name__ == "__main__":
    run(dict(Mafia=Mafia, Stoner=Stoner, Drunkard=Drunkard, BlackMarket=BlackMarket))
