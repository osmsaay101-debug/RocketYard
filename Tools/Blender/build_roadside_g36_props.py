"""
Small things at the checkpoint and on the boats (G-36), one texture set T_Road_Props:
SM_XRay_FuseBox, SM_XRay_FuseLever, SM_GuardDropoffBox, SM_QuotaBin, SM_TradeCrate, SM_BurnBarrel.

  blender.exe --background --factory-startup --python build_roadside_g36_props.py -- [q=0.5]

Metres, Z up, every front looks at +X. Sizes, pivots and the lever's place on the box are those of the old models (C++ uses them).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_roadside_g36_common import *  # noqa: E402,F403

style("fuse_grey", like="paint_blue", a="#69766F", b="#525E58", under="#8A847A", wear=0.6, rough=0.5, rust=0.42, dust=0.0)
style("fuse_yellow", like="paint_yellow", wear=0.5, rust=0.3, dust=0.0)
style("red_grip", like="plastic_orange", a="#B02A20", b="#8A1F18", under="#D9776A", wear=0.4)
style("lever_steel", like="steel", rust=0.3, dust=0.0)
style("drop_green", like="paint_green", a="#4A6350", b="#37503F", under="#83807A", wear=0.7, rust=0.5, dust=0.6)
style("drop_dark", like="paint_blue", a="#3C4341", b="#2C3230", under="#7E7A72", wear=0.7, rust=0.5, dust=0.4)
style("hazard", like="paint_yellow", a="#D0A136", b="#AC842B", wear=0.6, rust=0.35, dust=0.0)
style("plate_white", like="paint_white", a="#CFCABB", b="#B0A995", wear=0.5, rust=0.35, dust=0.0)
style("brass_lock", like="brass", a="#A07F3C", b="#7A5E2A", under="#CDAA62", edge=0.005)
style("bin_wood", like="wood_weathered", a="#927A5B", b="#604C37", under="#BFA583", wear=0.6, dust=0.7)
style("bin_iron", like="steel_rusty", rust=0.75, dust=0.5)
style("sign_wood", like="wood_pale", a="#B99C6C", b="#8C6F47", wear=0.5, dust=0.0)
style("bark", like="wood_dark", a="#6B5743", b="#3F3125", under="#8E7658", bump=1.6, dust=0.1)
style("log_end", kind="wood", a="#C6A575", b="#94744B", under="#DCC298", wear=0.3, bump=0.5, dust=0.0)
style("ingot", like="steel", a="#7B7F82", b="#5E6265", rust=0.3, dust=0.0)
style("chest_wood", like="wood_dark", a="#6E5238", b="#453221", under="#A5835B", wear=0.6, dust=0.35)
style("chest_iron", like="steel_dark", rust=0.45, wear=0.7, dust=0.2)
style("cloth_lining", like="cloth_canvas", a="#7A3A34", b="#5A2925", under="#A8675E", dust=0.0)
style("drum", like="steel_rusty", a="#5E483B", b="#70503C", under="#8D8A85", rust=0.6, dust=0.5)
style("char", like="wood_charred", dust=0.0)


def stripes(mat, org, period=0.14):
    """Slanting black bands over yellow"""
    p = Paint(mat, org)
    w = p.m("FRACT", p.m("DIVIDE", p.m("ADD", p.m("ADD", p.y, p.z), 10.0), period))
    p.put(p.mul(p.ramp(p.absv(p.m("SUBTRACT", w, 0.5)), 0.245, 0.255), p.ramp(p.noise(21.0, 8.0), 0.36, 0.42)), lin("#23201C"), 0.65)


def fuse(s, txt):
    o = s.begin("box")
    s.density = 1.5
    s.box((0.235, 0.46, 0.68), (-0.0025, 0, 0), "fuse_grey", bevel=0.010)
    s.box((0.022, 0.415, 0.625), (0.128, 0, 0), "fuse_grey", bevel=0.006)          # door
    for z in (-0.22, 0.22):
        s.cyl(0.011, 0.085, (0.130, 0.215, z), "fuse_grey", segs=8)
    for k in range(5):                                                             # louvres
        s.box((0.010, 0.20, 0.016), (0.141, 0.0, -0.20 - 0.024 * k), "fuse_grey", rot=(0, 0.5, 0), bevel=0.002)
    s.density = 2.5
    s.box((0.004, 0.20, 0.14), (0.1402, -0.085, 0.225), "fuse_yellow", bevel=0.001)
    s.density = 1.5
    for y, z in ((-0.175, 0.285), (0.005, 0.285), (-0.175, 0.165), (0.005, 0.165)):
        s.rivet((0.142, y, z), (1, 0, 0), 0.006, "galv")
    s.cyl(0.032, 0.012, (0.143, 0.115, 0.24), "lever_steel", rot=(0, PI / 2, 0), segs=14, bevel=0.002)       # signal lamp, the light in the code shines on it
    s.sphere(0.024, (0.148, 0.115, 0.24), "lens", scale=(0.7, 1, 1), u=12, v=8)
    s.box((0.008, 0.13, 0.235), (0.1405, 0, -0.035), "lever_steel", bevel=0.002)   # the lever's plate and its two cheeks
    for sy in (1, -1):
        s.box((0.026, 0.008, 0.075), (0.150, sy * 0.030, -0.02), "lever_steel", bevel=0.003)
        s.rivet((0.1445, sy * 0.052, 0.065), (1, 0, 0), 0.006, "bolt")
        s.rivet((0.1445, sy * 0.052, -0.135), (1, 0, 0), 0.006, "bolt")
    s.box((0.018, 0.03, 0.045), (0.147, -0.185, -0.02), "lever_steel", bevel=0.003)
    for sy, top in ((-0.12, 0.745), (0.12, 0.745)):                                # conduits
        s.cyl(0.030, 0.42, (0, sy, 0.535), "galv", segs=12, cap=False)
        s.lathe([(0.030, 0), (0.042, 0.0), (0.042, 0.035), (0.030, 0.04)], (0, sy, 0.338), "lever_steel", segs=8)
        s.box((0.05, 0.095, 0.022), (-0.02, sy, 0.60), "bin_iron", bevel=0.003)
    s.tube([(-0.02, 0.235, -0.25), (0.02, 0.262, -0.25), (0.03, 0.27, -0.10), (0.0, 0.262, 0.20), (0.0, 0.20, 0.42), (0, 0.15, 0.50)], 0.010, "black_rubber", segs=6, smooth_path=3)
    p = Paint("fuse_yellow", o)
    p.decal(txt, (0.142, -0.085, 0.225), (0, 1, 0), (0, 0, 1), (0.19, 0.13), (1, 0, 0), "#1E1A16", 0.7, 0.15, 0.02)
    s.begin("lever")
    s.cyl(0.013, 0.050, (0, 0, 0), "lever_steel", rot=(PI / 2, 0, 0), segs=10)
    s.beam((0.0, 0, 0.0), (0.092, 0, 0.200), 0.020, 0.016, "lever_steel", up=(0, 1, 0), bevel=0.003)
    s.lathe([(0, -0.072), (0.022, -0.070), (0.026, -0.062), (0.0245, -0.02), (0.0245, 0.02), (0.026, 0.062), (0.022, 0.070), (0, 0.072)], (0.107, 0, 0.222), "red_grip", rot=(PI / 2, 0, 0), segs=14)
    s.solid("SM_XRay_FuseBox", (0.01, 0, 0), (0.27, 0.46, 0.68))
    s.solid("SM_XRay_FuseBox", (0, 0, 0.54), (0.07, 0.31, 0.40))


def dropoff(s, txt):
    o = s.begin("drop")
    s.density = 1.0
    for sx in (1, -1):
        for sy in (1, -1):
            s.box((0.07, 0.07, 0.09), (sx * 0.29, sy * 0.41, 0.045), "bin_iron", bevel=0.005)
    s.box((0.66, 0.90, 0.86), (0, 0, 0.50), "drop_green", bevel=0.014)
    s.box((0.715, 0.955, 0.075), (0, 0, 0.945), "hazard", bevel=0.008)
    # hood: closed at the back and the sides, the mouth looks at the player
    side = [(-0.34, 0.0), (0.30, 0.0), (0.30, 0.06), (0.02, 0.275), (-0.34, 0.275)]
    for sy in (1, -1):
        s.prism(side, 0.018, "drop_dark", (0, sy * 0.41, 0.983), rot=(PI / 2, 0, 0), bevel=0.002)
    s.box((0.018, 0.82, 0.275), (-0.331, 0, 1.12), "drop_dark", bevel=0)
    s.box((0.37, 0.84, 0.018), (-0.16, 0, 1.25), "drop_dark", bevel=0.004)
    s.beam((0.02, 0, 1.248), (0.20, 0, 1.108), 0.80, 0.016, "drop_dark", up=(0, 0, 1), bevel=0.004)    # flap
    s.tube([(0.135, -0.14, 1.172), (0.16, -0.14, 1.20), (0.16, 0.14, 1.20), (0.135, 0.14, 1.172)], 0.010, "galv", segs=7, smooth_path=2)
    s.cyl(0.013, 0.80, (0.02, 0, 1.25), "galv", rot=(PI / 2, 0, 0), segs=8)
    s.box((0.60, 0.80, 0.004), (-0.02, 0, 0.984), "soot", bevel=0)
    s.density = 1.9
    s.box((0.012, 0.62, 0.27), (0.336, 0, 0.66), "plate_white", bevel=0.003)
    s.density = 1.0
    for y in (-0.285, 0.285):
        for z in (0.555, 0.765):
            s.rivet((0.342, y, z), (1, 0, 0), 0.010, "galv")
    s.box((0.016, 0.46, 0.30), (0.336, 0, 0.29), "drop_dark", bevel=0.004)         # emptying door with a padlock
    for z in (0.21, 0.37):
        s.cyl(0.012, 0.07, (0.342, 0.235, z), "galv", segs=7)
    s.box((0.02, 0.07, 0.03), (0.348, -0.205, 0.30), "galv", bevel=0.003)
    s.box((0.022, 0.045, 0.05), (0.353, -0.205, 0.245), "brass_lock", bevel=0.005)
    s.tube([(0.353, -0.219, 0.265), (0.353, -0.219, 0.295), (0.353, -0.205, 0.308), (0.353, -0.191, 0.295), (0.353, -0.191, 0.265)], 0.004, "galv", segs=5, smooth_path=2)
    for f in (1, -1):
        for x in (-0.28, -0.09, 0.09, 0.28):
            for z in (0.12, 0.86):
                s.rivet((x, f * 0.45, z), (0, f, 0), 0.012)
        s.tube([(-0.12, f * 0.45, 0.66), (-0.11, f * 0.478, 0.665), (0.11, f * 0.478, 0.665), (0.12, f * 0.45, 0.66)], 0.011, "galv", segs=7, smooth_path=2)
    for y in (-0.40, 0.40):
        for z in (0.12, 0.50, 0.86):
            s.rivet((0.33, y, z), (1, 0, 0), 0.012)
    stripes("hazard", o)
    Paint("plate_white", o).decal(txt, (0.342, 0, 0.66), (0, 1, 0), (0, 0, 1), (0.58, 0.24), (1, 0, 0), "#8E2A20", 0.7, 0.2, 0.02)
    s.solid("SM_GuardDropoffBox", (0, 0, 0.49), (0.70, 0.94, 0.98))
    s.solid("SM_GuardDropoffBox", (-0.10, 0, 1.12), (0.48, 0.84, 0.28))


def quota(s, txt):
    o = s.begin("quota")
    s.density = 0.75
    L, W, H = 1.0, 1.5, 0.80
    for i in range(5):                                                             # walls of separate boards
        z, h = 0.08 + 0.16 * i, 0.145
        for f in (1, -1):
            s.box((0.024, W - 0.05, h + s.u(-0.008, 0.004)), (f * (L / 2 - 0.026), s.u(-0.006, 0.006), z), "bin_wood", rot=(s.u(-0.006, 0.006), 0, 0), bevel=0.004)
            s.box((L - 0.05, 0.024, h + s.u(-0.008, 0.004)), (s.u(-0.005, 0.005), f * (W / 2 - 0.026), z), "bin_wood", rot=(0, s.u(-0.006, 0.006), 0), bevel=0.004)
    for sx in (1, -1):
        for sy in (1, -1):
            s.box((0.07, 0.07, H), (sx * (L / 2 - 0.07), sy * (W / 2 - 0.07), H / 2), "bin_wood", bevel=0.005)
            for z in (0.10, 0.40, 0.70):                                           # iron corners
                s.box((0.006, 0.10, 0.05), (sx * (L / 2 - 0.012), sy * (W / 2 - 0.058), z), "bin_iron", bevel=0.001)
                s.box((0.10, 0.006, 0.05), (sx * (L / 2 - 0.058), sy * (W / 2 - 0.012), z), "bin_iron", bevel=0.001)
                s.rivet((sx * (L / 2 - 0.009), sy * (W / 2 - 0.085), z), (sx, 0, 0), 0.007)
    s.box((L - 0.08, W - 0.08, 0.02), (0, 0, 0.30), "bin_wood", bevel=0)            # inner floor, hidden under the goods
    for sy in (1, -1):
        s.box((0.07, 0.07, 2.0), (-0.455, sy * 0.69, 1.0), "bin_wood", bevel=0.006)
        s.beam((-0.455, sy * 0.69, 1.28), (-0.455, sy * 0.46, 1.47), 0.03, 0.05, "bin_wood", bevel=0.004)
    for i in range(4):                                                             # sign of four boards
        s.box((0.022, 1.50 + s.u(-0.03, 0.02), 0.128), (-0.408, s.u(-0.01, 0.01), 1.485 + 0.132 * i), "sign_wood", rot=(s.u(-0.004, 0.004), 0, 0), bevel=0.004)
        for y in (-0.69, 0.69):
            s.rivet((-0.397, y, 1.485 + 0.132 * i), (1, 0, 0), 0.008)
    s.density = 1.0                                                                # delivered goods
    for y, z, r in ((-0.50, 0.66, 0.10), (-0.27, 0.63, 0.105), (-0.385, 0.80, 0.095)):
        s.limb((-0.40, y, z), (0.42, y + 0.02, z - 0.01), r, r * 0.94, "bark", wob=0.006, n=2, segs=12)
        for f, x in ((1, 0.421), (-1, -0.401)):
            s.cyl(r * 0.90, 0.006, (x, y + (0.02 if f > 0 else 0), z - (0.01 if f > 0 else 0)), "log_end", rot=(0, PI / 2, 0), segs=12)
    with s.at((0.17, 0.12, 0.40), (0.10, 0.05, 0.4)):
        s.sack(0.42, 0.34, 0.60, "burlap", 2.0, True, 18)
    with s.at((-0.22, 0.16, 0.42), (-0.08, 0.06, 1.2)):
        s.sack(0.38, 0.32, 0.50, "burlap", 5.0, True, 18)
    for i, (x, y, z, w) in enumerate(((0.16, 0.50, 0.66, 0.1), (0.16, 0.61, 0.66, -0.05), (-0.16, 0.52, 0.64, 0.3), (0.14, 0.555, 0.735, 1.3), (-0.17, 0.61, 0.70, 0.9))):
        with s.at((x, y, z), (0, 0, w)):
            s.loft([[(-0.14, -0.045, -0.03), (0.14, -0.045, -0.03), (0.14, 0.045, -0.03), (-0.14, 0.045, -0.03)],
                    [(-0.12, -0.028, 0.035), (0.12, -0.028, 0.035), (0.12, 0.028, 0.035), (-0.12, 0.028, 0.035)]], "ingot", smooth=False)
    Paint("sign_wood", o).decal(txt, (-0.397, 0, 1.685), (0, 1, 0), (0, 0, 1), (1.42, 0.47), (1, 0, 0), "#2A2119", 0.8, 0.5, 0.03)
    s.solid("SM_QuotaBin", (0, 0, 0.40), (1.0, 1.5, 0.80))
    s.solid("SM_QuotaBin", (-0.43, 0, 1.40), (0.08, 1.5, 1.20))


def trade(s):
    s.begin("trade")
    s.density = 1.1
    L, W, H = 0.62, 0.95, 0.56
    for i in range(3):
        z, h = 0.10 + 0.175 * i, 0.168
        for f in (1, -1):
            s.box((0.026, W - 0.03, h), (f * (L / 2 - 0.016), 0, z), "chest_wood", bevel=0.005)
            s.box((L - 0.05, 0.026, h), (0, f * (W / 2 - 0.016), z), "chest_wood", bevel=0.005)
    s.box((L - 0.05, W - 0.05, 0.02), (0, 0, 0.35), "cloth_lining", bevel=0)
    for y in (-0.30, 0.30):                                                        # iron bands round the chest
        s.box((0.006, 0.055, H), (L / 2 - 0.001, y, H / 2), "chest_iron", bevel=0.001)
        s.box((0.006, 0.055, H), (-L / 2 + 0.001, y, H / 2), "chest_iron", bevel=0.001)
        for z in (0.06, 0.20, 0.36, 0.51):
            s.rivet((L / 2 + 0.002, y, z), (1, 0, 0), 0.010, "chest_iron")
    for sx in (1, -1):
        for sy in (1, -1):
            s.box((0.06, 0.008, H), (sx * (L / 2 - 0.028), sy * (W / 2 - 0.001), H / 2), "chest_iron", bevel=0.001)
            s.box((0.008, 0.06, H), (sx * (L / 2 - 0.001), sy * (W / 2 - 0.028), H / 2), "chest_iron", bevel=0.001)
            for z in (0.06, 0.28, 0.50):
                s.rivet((sx * (L / 2 + 0.003), sy * (W / 2 - 0.028), z), (sx, 0, 0), 0.009, "chest_iron")
    for f in (1, -1):
        s.tube([(-0.09, f * 0.478, 0.40), (-0.085, f * 0.484, 0.36), (0.085, f * 0.484, 0.36), (0.09, f * 0.478, 0.40)], 0.011, "rope", segs=7, smooth_path=3)
    with s.at((-0.315, 0, 0.565), (0, -0.24, 0)):                                  # lid, tipped back
        for i in range(3):
            s.box((0.028, W, 0.108), (0, 0, 0.056 + 0.111 * i), "chest_wood", bevel=0.005)
        for y in (-0.30, 0.30):
            s.box((0.036, 0.055, 0.335), (0, y, 0.166), "chest_iron", bevel=0.002)
            s.cyl(0.013, 0.07, (0.014, y, 0.0), "chest_iron", rot=(PI / 2, 0, 0), segs=8)
            for z in (0.06, 0.28):
                s.rivet((0.018, y, z), (1, 0, 0), 0.010, "chest_iron")
    s.box((0.014, 0.10, 0.12), (0.314, 0, 0.47), "brass_lock", bevel=0.004)
    s.cyl(0.010, 0.006, (0.322, 0, 0.475), "soot", rot=(0, PI / 2, 0), segs=8)
    for x, y, m, w in ((0.16, -0.36, "glass_green", 0.0), (0.06, -0.39, "glass_brown", 0.05), (0.17, -0.27, "glass_green", -0.04), (0.17, 0.34, "glass_brown", 0.06)):
        with s.at((x, y, 0.36), (w, 0.05, 0)):
            s.bottle(0.038, 0.31, m, "label", True)
    with s.at((-0.10, 0.28, 0.36), (0, 0, 0.5)):
        s.sack(0.26, 0.24, 0.30, "burlap", 1.0, True, 16)
    for i, (x, y, z, w, m) in enumerate(((0.10, -0.06, 0.385, 0.1, "label"), (0.10, 0.10, 0.385, -0.15, "burlap"), (-0.10, -0.10, 0.39, 0.4, "label"), (0.02, 0.02, 0.455, 0.7, "burlap"), (-0.13, -0.29, 0.40, -0.2, "burlap"))):
        with s.at((x, y, z), (0, 0, w)):                                           # wrapped packets, tied with string
            s.box((0.19, 0.13, 0.075), (0, 0, 0), m, bevel=0.010)
            s.box((0.193, 0.006, 0.078), (0, 0.0, 0), "rope", bevel=0)
            s.box((0.006, 0.133, 0.078), (0.02, 0, 0), "rope", bevel=0)
    for k in range(3):                                                             # tins
        with s.at((-0.02 + 0.085 * k, 0.40 - 0.02 * k, 0.36), (0, 0, k)):
            s.can(0.036, 0.13, "tin_clean", "cloth_red" if k != 1 else None)
    s.solid("SM_TradeCrate", (0, 0, 0.29), (0.64, 0.97, 0.58))
    s.solid("SM_TradeCrate", (-0.36, 0, 0.73), (0.12, 0.95, 0.34))


def barrel(s):
    s.begin("barrel")
    s.density = 0.9
    R, H, n = 0.295, 0.90, 28
    prof = [(0.0, 1.0)]
    del prof

    def rad(z):                                                                    # two rolled hoops, a dent
        return R + 0.014 * (math.exp(-((z - 0.30) / 0.018) ** 2) + math.exp(-((z - 0.60) / 0.018) ** 2)) + 0.008 * math.exp(-((z - H) / 0.012) ** 2)
    zs = [0.0, 0.10, 0.18, 0.26, 0.285, 0.30, 0.315, 0.34, 0.45, 0.56, 0.585, 0.60, 0.615, 0.64, 0.76, 0.875, H]
    holes = lambda u, v: (2 <= int(v * (len(zs) - 1)) < 3 or 13 <= int(v * (len(zs) - 1)) < 14) and int(u * n) % 4 == 1

    def wall(u, v):
        z = zs[round(v * (len(zs) - 1))]
        a = 2 * PI * u
        r = rad(z) * (1 - 0.06 * max(0.0, math.cos(a - 2.2)) ** 6 * math.sin(PI * min(1, z / H)))
        return r * math.cos(a), r * math.sin(a), z + 0.05
    s.shell(wall, n, len(zs) - 1, 0.004, "drum", hole=holes)
    s.cyl(R - 0.004, 0.006, (0, 0, 0.06), "drum", segs=n)
    for k in range(3):                                                             # stands on three bricks
        a = 2.1 * k + 0.4
        s.box((0.20, 0.10, 0.055), (0.22 * math.cos(a), 0.22 * math.sin(a), 0.0275), "porcelain", rot=(0, 0, a + 1.2), bevel=0.006)
    s.cyl(R - 0.01, 0.01, (0, 0, 0.66), "soot", segs=n)
    for k in range(7):                                                             # burnt boards and branches
        a, t = 0.9 * k + s.u(-0.2, 0.2), s.u(0.10, 0.17)
        x, y = 0.17 * math.cos(a), 0.17 * math.sin(a)
        top = s.u(0.98, 1.22)
        if k % 2:
            s.limb((-x * 0.6, -y * 0.6, 0.66), (x * 1.25, y * 1.25, top), 0.032, 0.022, "char", n=3, segs=7)
        else:
            s.beam((-x * 0.4, -y * 0.4, 0.66), (x * 1.3, y * 1.3, top), 0.07, 0.022, "char", bevel=0.003)
        del t
    s.begin("coals")
    s.density = 1.2
    for k in range(34):
        a, d = s.u(0, 2 * PI), 0.25 * math.sqrt(s.rng.random())
        s.lump(s.u(0.032, 0.055), (d * math.cos(a), d * math.sin(a), 0.70 + 0.05 * (1 - d / 0.25) + s.u(-0.01, 0.02)), "coal_glow", (1.2, 0.9, 0.8), sub=0, rough=0.4, rot=(s.u(-1, 1), s.u(-1, 1), s.u(0, 6)))
    p = Paint("coal_glow")
    d = p.n("ShaderNodeTexVoronoi", {"Vector": p.pos, "Scale": 34.0}, "Distance", feature="DISTANCE_TO_EDGE")
    hot = p.ramp(p.noise(11.0), 0.42, 0.6)
    p.put(p.mul(p.ramp(d, 0.16, 0.05), hot), lin("#B3260A"), 0.9)
    p.put(p.mul(p.ramp(d, 0.09, 0.02), hot), lin("#FF6A1E"), 0.9)
    s.solid("SM_BurnBarrel", (0, 0, 0.475), (0.54, 0.54, 0.95))
    s.solid("SM_BurnBarrel", (0, 0, 0.475), (0.54, 0.54, 0.95), PI / 4)


def main(q):
    t1 = text_png("fuse", [("ÖLÜM TEHLİKESİ", 0.17, 0.12), ("X-RAY", 0.36, 0.62)], (512, 350), 1.05)
    t2 = text_png("drop", [("TESLİM KUTUSU", 0.36, 0.64), ("KAÇAK MAL BURAYA", 0.19, 0.22)], (1024, 424), 1.0)
    t3 = text_png("quota", [("GÜNLÜK KOTA", 0.40, 0.66), ("BURAYA BIRAK", 0.24, 0.22)], (1024, 340), 1.05)
    s = Parts("Road_Props", 39)
    fuse(s, t1)
    dropoff(s, t2)
    quota(s, t3)
    trade(s)
    barrel(s)
    s.bake(int(2048 * q))
    s.export("SM_XRay_FuseBox", [("box", None)], cam=(1.0, -0.5, 0.25))
    s.export("SM_XRay_FuseLever", [("lever", None)], cam=(1.0, -0.9, 0.35))
    s.export("SM_GuardDropoffBox", [("drop", None)], cam=(1.0, -0.6, 0.45))
    s.export("SM_QuotaBin", [("quota", None)], cam=(1.0, -0.5, 0.45), shots=[("top", (1, -0.2, 0.7), (0.1, 0, 0.7), 0.7)])
    s.export("SM_TradeCrate", [("trade", None)], cam=(1.0, -0.5, 0.75))
    s.export("SM_BurnBarrel", [("barrel", None), ("coals", None, "M_Road_Embers")], cam=(1.0, -0.6, 0.7))


if __name__ == "__main__":
    main(args()[1])
