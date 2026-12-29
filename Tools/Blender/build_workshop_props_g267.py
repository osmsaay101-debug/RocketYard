"""
G-267: what the prisoners before us left in their hidden workshop. One texture set T_Mine_Workshop (2048 px); the drawings have their own picture
(draw_workshop_sheets_g267.py). Everything is made of what one finds on this island: mine timber, tin, barrels, pipes, rope.

  SM_Shop_Bench      heavy bench with vise, tools and a small tin rocket on it
  SM_Shop_BigWall    plank wall with the rocket, its stages, the engine and the parts; stands behind the bench
  SM_Shop_MapWall    smaller one with the island, the volcano, the way up and the count of the days
  SM_Shop_Engine     an engine bell of patched tin, hung from three posts by a chain
  SM_Shop_Anvil      anvil on a stump, hammer, tongs
  SM_Shop_Scrap      pipes, tin and half a barrel
  SM_Shop_Stove      oil drum as a stove, kettle on it, its pipe goes into the rock
  SM_Shop_Bed        straw mat, blanket, a rolled coat
  SM_Shop_CrateTable crate with mugs, a tin and a candle stub
  SM_Shop_GasLamp    gas lantern that stands on the ground

Origin = middle on the floor, the front looks to +X (walls and bench: their back is at X = 0). Metres, Z up; Unreal gets (x, -y, z). Collision: boxes_g267.json.

  blender --background --factory-startup --python Tools/Blender/build_workshop_props_g267.py -- [q=0.5]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_mine_g37_common import *  # noqa: E402,F403
from build_mine_g37_common import OUT, TEX, WORK, kit, road  # noqa: E402
from draw_workshop_sheets_g267 import SHEETS, SIZE  # noqa: E402

T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
style("shop_wood", like="wood_weathered", a="#8A6B48", b="#5A432C", under="#B2946A", wear=0.6, rough=0.86, dust=0.3, grime=0.6)
style("shop_dark", like="wood_dark", a="#6A4E35", b="#402E20", under="#967650", wear=0.5, rough=0.88, dust=0.3, grime=0.7)
style("shop_pale", like="wood_pale", a="#AF8D5D", b="#80613D", under="#CDB081", wear=0.5, rough=0.84, grime=0.5)
style("shop_tin", like="tin", a="#8C908E", b="#6F7473", under="#B9BDBB", rust=0.5, dust=0.15)
style("shop_tin_warm", like="tin", a="#8E7A60", b="#6E5A44", under="#B9AE9E", rust=0.65, dust=0.15)
style("shop_rust", like="steel_rusty", a="#744C35", b="#8E5530", rust=0.8, dust=0.2)
style("shop_iron", like="steel_rusty", a="#4B4541", b="#5E4333", under="#9A958D", rust=0.42, wear=0.9, dust=0.15)
style("shop_copper", like="steel", a="#A9623A", b="#7C4629", under="#D08C5C", rough=0.42, rust=0.2, metal=0.9, dust=0.15)
style("shop_red", like="paint_red", a="#A2402F", b="#7A3026", under="#7C6A58", wear=0.7, rust=0.6, dust=0.2)
style("shop_teal", like="paint_blue", a="#4C7F7A", b="#38625E", under="#7C6A58", wear=0.7, rust=0.6, dust=0.2)
style("shop_straw", like="rope", a="#B79A5C", b="#8C7341", under="#D3BB80", bump=0.6, dust=0.2)
style("shop_wool", like="cloth_canvas", a="#7C4A3A", b="#5C362C", under="#9A6A56", bump=0.5, grime=0.6, dust=0.25)
style("shop_coat", like="cloth_canvas", a="#5F6B62", b="#454F48", under="#828D83", bump=0.5, grime=0.6, dust=0.25)
style("shop_wax", like="ceramic", a="#D9CBA6", b="#BFAE86", under="#EADFC2", rough=0.55, dust=0.0)
style("shop_soot", like="steel_dark", a="#33302E", b="#241F1D", under="#6E655D", rust=0.4, dust=0.3)
SOLID = {}
SHEET = "M_Mine_WorkshopSheets"


def solid(mesh, *boxes):
    """(centre, size, turn in degrees) in Blender's metres"""
    for c, d, *a in boxes:
        SOLID.setdefault(mesh, []).append([round(c[0] * 100, 1), round(-c[1] * 100, 1), round(c[2] * 100, 1), round(d[0] * 100, 1), round(d[1] * 100, 1), round(d[2] * 100, 1), -(a[0] if a else 0), 0, 0])


def pinned(items):
    """Extra faces: papers on a wall that looks to +X. items: (sheet, y, z of the middle, height, turn)"""
    def extra(bm, uv, first):
        for i, (name, y, z, h, turn) in enumerate(items):
            px, py, pw, ph = SHEETS[name]
            w, nu, nv = h * pw / ph, 6, 5
            c, s = math.cos(turn), math.sin(turn)
            g = []
            for b in range(nv + 1):
                row = []
                for a in range(nu + 1):
                    u, v = a / nu, b / nv
                    p, q = (u - 0.5) * w, (v - 0.5) * h
                    curl = 0.012 + 0.030 * h * abs(2 * u - 1) ** 4 * (1 - v) ** 2 + 0.008 * math.sin(5 * u + 7 * v + i) + 0.010 * math.sin(math.pi * v)
                    row.append((bm.verts.new((0.0 + curl, y + p * c - q * s, z + p * s + q * c)), ((px + 2 + u * (pw - 4)) / SIZE, 1 - (py + ph - 2 - v * (ph - 4)) / SIZE)))
                g.append(row)
            for b in range(nv):
                for a in range(nu):
                    cell = (g[b][a], g[b][a + 1], g[b + 1][a + 1], g[b + 1][a])
                    f = bm.faces.new([x[0] for x in cell])
                    f.material_index, f.smooth = first, True
                    for l, x in zip(f.loops, cell):
                        l[uv].uv = x[1]
        return [SHEET]
    return extra


def glow(build, slot):
    def extra(bm, uv, first):
        tint(bm, uv, build, first)
        return [slot]
    return extra


def turned_glass(at, profile, segs=10):
    def build(t):
        rows = [[t.verts.new((at[0] + r * math.cos(2 * PI * k / segs), at[1] + r * math.sin(2 * PI * k / segs), at[2] + z)) for k in range(segs)] for r, z in profile]
        for a, b in zip(rows, rows[1:]):
            for k in range(segs):
                t.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
        t.faces.new(rows[-1])
    return build


# ---- pieces ----------------------------------------------------------------------------------------------------------
def hammer(s, at, yaw, L=0.34, head=0.030):
    with s.at(at, R(yaw)):
        s.tube([(0, 0, 0.018), (L * 0.6, 0.004, 0.016), (L, 0, 0.020)], 0.0125, "shop_pale", segs=6)
        s.box((head * 1.5, head * 4.2, head * 1.5), (L, 0, 0.024), "shop_iron", bevel=0.006)


def wrench(s, at, yaw, L=0.30):
    with s.at(at, R(yaw)):
        s.box((L, 0.024, 0.010), (0, 0, 0.007), "shop_iron", bevel=0.003)
        for e in (1, -1):
            s.prism([(0.045 * math.cos(a), 0.045 * math.sin(a)) for a in [0.45 + k * 0.6 for k in range(10)]] + [(0.012, -0.012), (0.012, 0.012)], 0.013, "shop_iron", (e * L / 2 + e * 0.02, 0, 0.0075), (0, 0, 0 if e > 0 else PI))


def bench(s):
    s.begin("bench")
    L, H = 2.30, 0.92                                                              # along y
    for k, w in enumerate((0.27, 0.25, 0.28)):                                     # the top: three thick boards
        x = 0.05 + sum((0.27, 0.25, 0.28)[:k]) + w / 2 + 0.006 * k
        s.box((w, L + s.u(-0.03, 0.04), 0.075), (x, s.u(-0.01, 0.01), H - 0.0375), ("shop_wood", "shop_pale", "shop_wood")[k], bevel=0.012, warp=0.003, cuts=4)
    for y in (-0.98, 0.98):
        for x in (0.13, 0.76):
            s.timber((x, y, 0), (x, y, H - 0.075), 0.115, 0.115, "shop_dark", up=(0, 1, 0), n=4, c=0.012)
        s.timber((0.13, y, 0.24), (0.76, y, 0.24), 0.09, 0.09, "shop_dark", n=3)
        s.timber((0.10, y, H - 0.13), (0.80, y, H - 0.13), 0.08, 0.10, "shop_dark", n=3)
    s.timber((0.76, -0.98, 0.46), (0.76, 0.95, 0.70), 0.05, 0.08, "shop_dark", n=4)                    # a brace, a little crooked
    for k in range(3):
        s.box((0.20, 1.98, 0.028), (0.20 + 0.225 * k, 0, 0.30), "shop_wood", bevel=0.005, warp=0.004, cuts=2)
    for y in (-1.02, -0.94, 0.94, 1.02):
        for x in (0.15, 0.44, 0.74):
            s.nail((x, y, H + 0.001), (0, 0, 1), 0.011)
    # vise at the right end
    with s.at((0.80, -0.72, H)):
        s.box((0.20, 0.15, 0.030), (-0.05, 0, 0.015), "shop_teal", bevel=0.006)
        s.lathe([(0.0, 0.0), (0.072, 0.0), (0.066, 0.045), (0.048, 0.060), (0.0, 0.060)], (-0.05, 0, 0.028), "shop_teal", segs=14)
        s.box((0.115, 0.075, 0.075), (-0.055, 0, 0.115), "shop_teal", bevel=0.010)
        s.box((0.042, 0.165, 0.085), (-0.005, 0, 0.165), "shop_teal", bevel=0.010)
        s.box((0.042, 0.165, 0.105), (0.095, 0, 0.158), "shop_teal", bevel=0.010)
        s.box((0.012, 0.170, 0.030), (0.0215, 0, 0.195), "shop_iron", bevel=0.002)
        s.box((0.012, 0.170, 0.030), (0.0685, 0, 0.195), "shop_iron", bevel=0.002)
        s.box((0.035, 0.05, 0.05), (0.045, 0, 0.115), "shop_iron", bevel=0.003)
        s.cyl(0.017, 0.10, (0.155, 0, 0.13), "shop_iron", rot=(0, PI / 2, 0), segs=10)
        s.tube([(0.20, -0.11, 0.10), (0.20, 0.13, 0.165)], 0.0085, "shop_iron", segs=6)
        for y, z in ((-0.11, 0.10), (0.13, 0.165)):
            s.sphere(0.016, (0.20, y, z), "shop_iron", u=8, v=6)
        s.tube([(0.045, -0.02, 0.21), (0.045, 0.01, 0.40)], 0.022, "shop_copper", segs=10)              # a pipe in its jaws
    # on the bench
    with s.at((0.36, 0.72, H)):                                                    # the small rocket somebody made of tins, on a block
        s.box((0.17, 0.17, 0.05), (0, 0, 0.025), "shop_pale", rot=(0, 0, 0.3), bevel=0.006)
        s.lathe([(0.030, 0.0), (0.045, -0.0), (0.030, 0.045), (0.028, 0.05)], (0, 0, 0.09), "shop_copper", segs=14)
        s.lathe([(0.0, 0.135), (0.050, 0.135), (0.066, 0.15), (0.066, 0.27), (0.0665, 0.272), (0.0665, 0.40), (0.060, 0.45), (0.044, 0.51), (0.022, 0.56), (0.0, 0.585)], (0, 0, 0), "shop_tin", segs=18)
        for z in (0.16, 0.271, 0.40):
            s.lathe([(0.0665, z - 0.006), (0.0705, z - 0.004), (0.0705, z + 0.004), (0.0665, z + 0.006)], (0, 0, 0), "shop_copper", segs=18)
        s.cyl(0.020, 0.012, (0.067, 0, 0.345), "shop_copper", rot=(0, PI / 2, 0), segs=12)
        for k in range(3):
            with s.at((0, 0, 0), R(0.5 + k * 2 * PI / 3)):
                s.prism([(0.060, 0.255), (0.060, 0.15), (0.125, 0.052), (0.130, 0.12)], 0.005, "shop_red", rot=(PI / 2, 0, 0))
    hammer(s, (0.55, 0.05, H), 2.2)
    wrench(s, (0.42, -0.22, H), 1.1)
    wrench(s, (0.60, 0.42, H), 1.75, 0.22)
    with s.at((0.20, 0.28, H)):
        s.can(0.045, 0.11, "shop_tin_warm", open_=True)
        for k in range(5):
            a = k * 1.3
            s.tube([(0.012 * math.cos(a), 0.012 * math.sin(a), 0.02), (0.045 * math.cos(a), 0.045 * math.sin(a), 0.20 + 0.02 * (k % 3))], 0.0055, ("shop_red", "shop_pale", "shop_iron")[k % 3], segs=5)
    with s.at((0.18, -0.30, H)):
        s.bucket(0.085, 0.13, "shop_tin")
    s.tube([(0.50 + (0.085 + 0.004 * k) * math.cos(k * 0.9), -0.46 + (0.085 + 0.004 * (k % 5)) * math.sin(k * 0.9), H + 0.010 + 0.0016 * k) for k in range(26)], 0.0065, "shop_copper", segs=5)    # a coil of copper pipe
    for i in range(9):                                                             # nuts and bolts
        s.cyl(0.012, 0.010, (0.55 + s.u(-0.10, 0.14), 0.22 + s.u(-0.08, 0.08), H + 0.005), "shop_iron", rot=(0, 0, s.u(0, 1)), segs=6)
    # below
    with s.at((0.42, 0.55, 0.315), R(0.12)):
        s.crate(0.42, 0.55, 0.26, "shop_pale")
        for k in range(4):
            s.tube([(-0.12 + 0.07 * k, -0.20, 0.10 + 0.03 * (k % 2)), (-0.10 + 0.06 * k, 0.32, 0.30 + 0.02 * k)], 0.018, ("shop_rust", "shop_tin", "shop_copper")[k % 3], segs=8)
    with s.at((0.44, -0.25, 0.315)):
        s.bucket(0.14, 0.24, "shop_tin_warm")
    with s.at((0.42, -0.68, 0.315)):
        s.can(0.10, 0.22, "shop_red", dent=0.3)
    solid("SM_Shop_Bench", ((0.46, 0, 0.46), (0.84, 2.34, 0.92)), ((0.80, -0.72, 1.04), (0.34, 0.24, 0.24)), ((0.36, 0.72, 1.2), (0.18, 0.18, 0.56)))


def plank_wall(s, tag, W, H, seed):
    """Boards nailed across uprights, front at x = 0"""
    s.begin(tag)
    n = int(round(H / 0.21))
    z = 0.10
    hs = [s.u(0.18, 0.235) for _ in range(n)]
    k = (H - 0.10) / sum(hs)
    for i, h in enumerate(hs):
        h *= k
        L = W + s.u(-0.22, 0.10)
        mat = ("shop_wood", "shop_dark", "shop_wood", "shop_pale")[int(s.u(0, 3.99))]
        s.box((0.028, L, h - 0.012), (-0.018 + s.u(-0.004, 0.0), s.u(-0.05, 0.05), z + h / 2), mat, bevel=0.005, rot=(s.u(-0.006, 0.006), 0, 0), warp=0.003, cuts=3)
        for y in (-W * 0.42, 0.0, W * 0.42):
            for d in (-h * 0.25, h * 0.25):
                s.nail((-0.001, y + s.u(-0.02, 0.02), z + h / 2 + d), (1, 0, 0), 0.0085)
        z += h
    for y in (-W * 0.42, 0.0, W * 0.42):
        s.timber((-0.085, y, 0), (-0.085, y, H + s.u(0.05, 0.22)), 0.10, 0.10, "shop_dark", up=(0, 1, 0), n=5, c=0.010)
    for y in (-W * 0.42, W * 0.42):                                                # stays behind
        s.timber((-0.60, y, 0.0), (-0.12, y, H * 0.72), 0.08, 0.08, "shop_dark", n=4)
        s.lump(0.16, (-0.62, y, 0.05), "concrete", (1.1, 1.0, 0.7), sub=1, rough=0.3)


def big_wall(s):
    plank_wall(s, "bigwall", 4.6, 2.75, 3)
    for y in (0.35, 0.55, 0.75):                                                   # tools on nails, over the bench
        s.nail((0.012, y, 1.36), (1, 0, 0), 0.010)
    with s.at((0.022, 0.35, 1.36), Euler((0, PI / 2, 0)).to_matrix().to_4x4()):
        wrench(s, (0.13, 0, 0), 0.05, 0.24)
    with s.at((0.022, 0.55, 1.30), Euler((0, PI / 2, 0)).to_matrix().to_4x4()):
        hammer(s, (0.30, 0, -0.01), PI, 0.28)
    s.tube([(0.020, 0.75 + 0.075 * math.cos(a), 1.26 + 0.10 * math.sin(a)) for a in [k * PI / 6 for k in range(12)]], 0.011, "rope", segs=6, closed=True)
    s.box((0.17, 2.0, 0.030), (0.085, -1.05, 2.66), "shop_wood", bevel=0.006)        # a shelf with tins at the top
    for y in (-1.9, -0.25):
        s.box((0.15, 0.03, 0.12), (0.08, y, 2.59), "shop_dark", bevel=0.004)
    for y, r, h, m in ((-1.80, 0.055, 0.13, "shop_red"), (-1.62, 0.045, 0.10, "shop_tin"), (-1.30, 0.060, 0.15, "shop_teal"), (-1.13, 0.042, 0.11, "shop_tin_warm"), (-0.62, 0.055, 0.12, "shop_tin"), (-0.42, 0.045, 0.14, "shop_copper")):
        with s.at((0.085, y, 2.675)):
            s.can(r, h, m, dent=0.2)
    solid("SM_Shop_BigWall", ((-0.06, 0, 1.38), (0.14, 4.7, 2.76)), ((-0.4, 0, 0.7), (0.55, 4.0, 1.4)))


def map_wall(s):
    plank_wall(s, "mapwall", 3.3, 2.35, 5)
    s.tube([(0.02, -1.55, 2.33), (0.05, -0.8, 2.22), (0.05, 0.1, 2.20), (0.05, 0.9, 2.23), (0.02, 1.55, 2.33)], 0.006, "rope", segs=5, smooth_path=3)
    solid("SM_Shop_MapWall", ((-0.06, 0, 1.18), (0.14, 3.4, 2.36)), ((-0.4, 0, 0.6), (0.55, 2.9, 1.2)))


def engine(s):
    s.begin("engine")
    top = Vector((0, 0, 2.75))
    for k in range(3):                                                             # three posts, tied at the top
        a = 0.5 + k * 2 * PI / 3
        foot = Vector((1.05 * math.cos(a), 1.05 * math.sin(a), 0))
        s.timber(foot, top + Vector((0.12 * math.cos(a + 2.6), 0.12 * math.sin(a + 2.6), 0.18)), 0.105, 0.105, "shop_dark", up=(math.cos(a + 1.57), math.sin(a + 1.57), 0), n=7, rough=0.010, c=0.018)
    for i in range(5):
        s.tube([(0.135 * math.cos(q) , 0.135 * math.sin(q), 2.60 + 0.024 * i + 0.012 * math.sin(2 * q + i)) for q in [k * PI / 6 for k in range(12)]], 0.013, "rope", segs=6, closed=True)
    z = 2.55
    while z > 1.93:                                                                # chain
        odd = int(round(z / 0.052)) % 2
        s.tube([((0.016 * math.cos(q)) * (1 - odd), (0.016 * math.cos(q)) * odd, z + 0.036 * math.sin(q)) for q in [k * PI / 4 for k in range(8)]], 0.0062, "shop_iron", segs=4, closed=True)
        z -= 0.052
    s.tube([(0.0, -0.30, 1.72), (0.0, -0.02, 1.92), (0.0, 0.02, 1.92), (0.0, 0.30, 1.72)], 0.010, "rope", segs=6)
    # chamber and bell: beaten from sheets, riveted; hollow
    prof = [(0.27, 1.70), (0.30, 1.66), (0.30, 1.38), (0.24, 1.26), (0.155, 1.17), (0.150, 1.12), (0.20, 1.00), (0.30, 0.82), (0.40, 0.60), (0.475, 0.36)]
    s.lathe([(0.0, 1.70)] + prof[:4], (0, 0, 0), "shop_tin", segs=28)
    s.lathe(prof[3:6], (0, 0, 0), "shop_copper", segs=28)
    s.lathe(prof[5:] + [(0.462, 0.36), (0.385, 0.60), (0.285, 0.82), (0.185, 1.00), (0.12, 1.12)], (0, 0, 0), "shop_tin_warm", segs=28)
    for r, z in ((0.302, 1.64), (0.302, 1.40), (0.155, 1.145), (0.305, 0.815), (0.404, 0.595), (0.478, 0.37)):
        s.lathe([(r - 0.004, z - 0.022), (r + 0.012, z - 0.018), (r + 0.012, z + 0.018), (r - 0.004, z + 0.022)], (0, 0, 0), "shop_iron", segs=28)
        if r > 0.2:
            for k in range(14):
                a = 2 * PI * k / 14
                s.rivet((math.cos(a) * (r + 0.012), math.sin(a) * (r + 0.012), z), (math.cos(a), math.sin(a), 0), 0.012, "bolt")
    for a0, z, m in ((0.9, 1.52, "shop_red"), (3.4, 0.70, "shop_tin"), (5.0, 0.52, "shop_teal")):          # patches
        r = 0.303 if z > 1.2 else 0.30 + (0.82 - z) * 0.45
        lean = 0.0 if z > 1.2 else 0.43
        s.shell(lambda u, v: ((r + (0.5 - v) * 0.16 * lean * 1.05 + 0.006) * math.cos(a0 + (u - 0.5) * 0.62), (r + (0.5 - v) * 0.16 * lean * 1.05 + 0.006) * math.sin(a0 + (u - 0.5) * 0.62), z + (v - 0.5) * 0.16), 5, 1, 0.004, m)
    for k in range(10):                                                            # cooling pipes run down the bell
        a = 2 * PI * k / 10 + 0.2
        c, n = math.cos(a), math.sin(a)
        s.tube([(0.318 * c, 0.318 * n, 1.34), (0.262 * c, 0.262 * n, 1.245), (0.180 * c, 0.180 * n, 1.165), (0.172 * c, 0.172 * n, 1.11), (0.222 * c, 0.222 * n, 0.985), (0.322 * c, 0.322 * n, 0.80), (0.424 * c, 0.424 * n, 0.57), (0.492 * c, 0.492 * n, 0.40)], 0.011, "shop_copper", segs=6)
    s.tube([(0.10, 0.10, 1.69), (0.12, 0.13, 1.84), (0.32, 0.30, 1.86), (0.42, 0.36, 1.70), (0.40, 0.34, 1.52), (0.27, 0.22, 1.48)], 0.030, "shop_copper", segs=9, smooth_path=3)
    s.tube([(-0.12, 0.08, 1.69), (-0.15, 0.10, 1.80), (-0.36, 0.14, 1.80), (-0.42, 0.15, 1.60), (-0.29, 0.10, 1.55)], 0.022, "shop_iron", segs=8, smooth_path=3)
    s.lathe([(0.0, 0.0), (0.055, 0.0), (0.055, 0.010), (0.0, 0.012)], (0.42, 0.36, 1.70), "shop_red", rot=(0, PI / 2, 0.7), segs=12)
    for x, y in ((0.0, 0.0),):                                                     # a tray under it and what fell off
        s.lathe([(0.0, 0.0), (0.30, 0.0), (0.33, 0.055), (0.318, 0.055), (0.29, 0.012), (0.0, 0.012)], (x, y, 0.0), "shop_rust", segs=20)
    hammer(s, (0.75, -0.30, 0.0), 0.7, 0.36)
    solid("SM_Shop_Engine", ((0, 0, 1.55), (0.62, 0.62, 0.45)), ((0, 0, 0.72), (0.80, 0.80, 0.74)), ((0, 0, 0.72), (0.80, 0.80, 0.74), 45))
    for k in range(3):
        a = 0.5 + k * 2 * PI / 3
        SOLID["SM_Shop_Engine"].append([round(100 * 0.80 * math.cos(a), 1), round(-100 * 0.80 * math.sin(a), 1), 62.0, 26.0, 16.0, 124.0, round(-math.degrees(a), 1), 0, 0])


def anvil(s):
    s.begin("anvil")
    s.lathe([(0.0, 0.0), (0.27, 0.0), (0.245, 0.10), (0.235, 0.50), (0.228, 0.52), (0.0, 0.52)], (0, 0, 0), "shop_dark", segs=16)
    s.lathe([(0.0, 0.0), (0.222, 0.0), (0.218, 0.004), (0.0, 0.004)], (0, 0, 0.519), "shop_pale", segs=16)
    for z in (0.12, 0.42):
        s.lathe([(0.238, z - 0.02), (0.250, z - 0.02), (0.250, z + 0.02), (0.238, z + 0.02)], (0, 0, 0), "shop_iron", segs=16)
    sec = lambda w, l, z: [(-w, -l, z), (w, -l, z), (w, l, z), (-w, l, z)]
    s.loft([sec(0.085, 0.16, 0.523), sec(0.085, 0.155, 0.555), sec(0.050, 0.085, 0.60), (sec(0.046, 0.080, 0.655)), sec(0.062, 0.16, 0.70), sec(0.064, 0.20, 0.72), sec(0.064, 0.20, 0.775)], "shop_iron", smooth=False)
    s.loft([[(0.052 * math.cos(a) * k, y, 0.735 + dz + 0.036 * math.sin(a) * k) for a in [q * PI / 4 for q in range(8)]] for y, k, dz in ((0.19, 1.05, 0), (0.27, 0.90, 0.004), (0.36, 0.55, 0.012), (0.43, 0.15, 0.022))], "shop_iron")
    hammer(s, (0.02, -0.16, 0.775), 1.35, 0.32, 0.034)
    for k in (1, -1):                                                              # tongs lean on the stump
        s.tube([(0.30 + 0.02 * k, 0.10 + 0.05 * k, 0.0), (0.27, 0.05 + 0.01 * k, 0.38), (0.255, 0.03 - 0.02 * k, 0.50), (0.25, 0.03, 0.60)], 0.010, "shop_iron", segs=5)
    s.tube([(-0.10, 0.10, 0.532), (0.10, 0.17, 0.532)], 0.013, "shop_rust", segs=6)
    solid("SM_Shop_Anvil", ((0, 0, 0.26), (0.46, 0.46, 0.52)), ((0, 0.05, 0.65), (0.16, 0.62, 0.26)))


def scrap(s):
    s.begin("scrap")
    s.lathe([(0.30, 0.0), (0.315, 0.0), (0.322, 0.20), (0.312, 0.215), (0.312, 0.42), (0.298, 0.42)], (-0.10, -0.55, 0.0), "shop_rust", segs=20)        # half a barrel with pipes
    s.lathe([(0.0, 0.03), (0.30, 0.03), (0.30, 0.0)], (-0.10, -0.55, 0.0), "shop_rust", segs=20)
    for k in range(9):
        a, h = s.u(0, 6.28), s.u(0.75, 1.75)
        r = s.u(0.05, 0.20)
        m = ("shop_rust", "shop_copper", "shop_tin", "shop_iron", "shop_teal")[k % 5]
        s.tube([(-0.10 + r * math.cos(a), -0.55 + r * math.sin(a), 0.04), (-0.10 + (r + 0.13 * h) * math.cos(a), -0.55 + (r + 0.13 * h) * math.sin(a), h)], s.u(0.014, 0.034), m, segs=8)
    for k, (x, y, z, a, m) in enumerate(((0.10, 0.35, 0.05, 0.2, "shop_tin"), (0.05, 0.42, 0.09, -0.3, "shop_tin_warm"), (0.12, 0.30, 0.13, 0.5, "shop_rust"))):     # tin sheets, a stack
        s.tin(0.75, 0.95, (x, y, z), m, rot=(0.05 * (k - 1), 0.04 * k, a), rows=3, bent=0.10)
    s.tin(0.80, 1.35, (-0.42, 0.45, 0.66), "shop_tin_warm", rot=(0, -1.25, 0.05), rows=3, bent=0.05, fold=0.12)                             # one leans on the rock
    s.lathe([(0.10, -0.04), (0.235, -0.035), (0.235, 0.035), (0.10, 0.04), (0.10, -0.04)], (0.52, 0.05, 0.10), "shop_iron", rot=(1.15, 0.2, 0.3), segs=18)      # a wheel
    for k in range(10):
        a = k * PI / 5
        with s.at((0.52, 0.05, 0.10), Euler((1.15, 0.2, 0.3)).to_matrix().to_4x4() @ R(a)):
            s.box((0.05, 0.055, 0.062), (0.245, 0, 0), "shop_iron", bevel=0.004)
    s.tube([(0.35, -0.75, 0.05), (0.75, -0.35, 0.05), (0.80, 0.10, 0.05)], 0.045, "shop_rust", segs=9, smooth_path=4)
    s.tube([(0.30, -0.35, 0.035), (0.62, -0.62, 0.035)], 0.035, "shop_copper", segs=9)
    s.lathe([(0.0, 0.0), (0.13, 0.0), (0.13, 0.02), (0.05, 0.03), (0.05, 0.12), (0.0, 0.12)], (0.40, 0.85, 0.0), "shop_red", segs=14)
    solid("SM_Shop_Scrap", ((-0.10, -0.55, 0.45), (0.62, 0.62, 0.9)), ((0.10, 0.36, 0.10), (0.85, 1.0, 0.20)), ((-0.45, 0.45, 0.6), (0.40, 0.85, 1.2)), ((0.52, 0.05, 0.13), (0.45, 0.35, 0.26)))


def stove(s):
    s.begin("stove")
    s.lathe([(0.0, 0.16), (0.285, 0.16), (0.292, 0.18), (0.292, 0.44), (0.304, 0.45), (0.304, 0.47), (0.292, 0.48), (0.292, 0.76), (0.304, 0.775), (0.300, 0.79), (0.0, 0.79)], (0, 0, 0), "shop_soot", segs=22)
    for k in range(3):
        a = 0.6 + k * 2 * PI / 3
        with s.at((0.20 * math.cos(a), 0.20 * math.sin(a), 0), R(a)):
            s.cinder(0.20, 0.13, 0.16)
    with s.at((0.283, 0, 0.36)):                                                    # the door stands ajar
        for y in (-0.135, 0.135):
            s.box((0.030, 0.022, 0.26), (0.0, y, 0), "shop_iron", bevel=0.003)
        for z in (-0.125, 0.125):
            s.box((0.030, 0.29, 0.022), (0.0, 0, z), "shop_iron", bevel=0.003)
        s.box((0.012, 0.25, 0.235), (0.118, 0.210, 0), "shop_rust", rot=(0, 0, -0.95), bevel=0.003)
    # G-300: the pipe goes on into the rock, which begins 1.72 behind the stove's place on the map at this height; a tin collar covers the hole
    s.tube([(-0.12, 0, 0.78), (-0.12, 0, 1.35), (-0.16, 0, 1.62), (-0.42, 0, 1.82), (-0.80, 0, 1.92), (-1.35, 0, 2.00), (-1.92, 0, 2.08)], 0.066, "shop_rust", segs=12, smooth_path=3)
    along = R(0.139 - PI / 2, "Y")                                                 # local z runs along the last length of the pipe
    for x, z in ((-0.86, 1.929), (-1.36, 2.001)):
        with s.at((x, 0, z), along):
            s.lathe([(0.066, -0.022), (0.075, -0.019), (0.075, 0.019), (0.066, 0.022)], (0, 0, 0), "shop_soot", segs=14)
    with s.at((-1.635, 0, 2.040), along):
        s.lathe([(0.066, -0.040), (0.082, -0.038), (0.088, 0.0), (0.150, 0.016), (0.172, 0.022), (0.180, 0.034), (0.176, 0.060), (0.170, 0.24)], (0, 0, 0), "shop_tin_warm", segs=22)
        for k in range(6):
            a = 0.3 + k * PI / 3
            s.sphere(0.011, (0.140 * math.cos(a), 0.140 * math.sin(a), 0.012), "shop_iron", u=6, v=4)
    for y in (-1, 1):                                                              # a wire on each side carries its weight
        s.tube([(-1.11, 0.062 * y, 1.985), (-1.40, 0.16 * y, 2.24), (-1.86, 0.30 * y, 2.62)], 0.005, "shop_iron", segs=5)
    with s.at((-1.11, 0, 1.965), along):
        s.lathe([(0.066, -0.012), (0.072, -0.010), (0.072, 0.010), (0.066, 0.012)], (0, 0, 0), "shop_iron", segs=14)
    for z in (0.98, 1.28):
        s.lathe([(0.066, z - 0.02), (0.074, z - 0.018), (0.074, z + 0.018), (0.066, z + 0.02)], (-0.12, 0, 0), "shop_soot", segs=14)
    with s.at((0.10, 0.04, 0.792)):                                                 # kettle
        s.lathe([(0.0, 0.0), (0.098, 0.0), (0.112, 0.02), (0.108, 0.085), (0.072, 0.130), (0.050, 0.136), (0.0, 0.142)], (0, 0, 0), "shop_teal", segs=20)
        s.lathe([(0.0, 0.0), (0.012, 0.0), (0.015, 0.012), (0.0, 0.022)], (0, 0, 0.141), "shop_iron", segs=8)
        s.tube([(0.0, 0.095, 0.045), (0.0, 0.145, 0.075), (0.0, 0.170, 0.128)], 0.014, "shop_teal", segs=8, smooth_path=3)
        s.tube([(0, -0.085, 0.115), (0, -0.060, 0.195), (0, 0.0, 0.225), (0, 0.060, 0.195), (0, 0.075, 0.125)], 0.007, "shop_iron", segs=6, smooth_path=2)
    for k in range(7):                                                             # firewood beside it
        r, x = s.u(0.035, 0.055), -0.18 + 0.115 * (k % 4) + (0.055 if k > 3 else 0)
        s.cyl(r, 0.42, (x, -0.58, 0.05 + (0.088 if k > 3 else 0)), "shop_dark", rot=(PI / 2, 0, s.u(-0.08, 0.08)), segs=8)
    solid("SM_Shop_Stove", ((0, 0, 0.40), (0.56, 0.56, 0.80)), ((-0.12, 0, 1.1), (0.15, 0.15, 0.6)), ((0, -0.58, 0.09), (0.52, 0.42, 0.18)))


def coals(t):
    """What glows behind the stove's open door"""
    vs = [t.verts.new((0.296, y, z)) for y, z in ((-0.122, 0.245), (0.122, 0.245), (0.122, 0.36), (0.06, 0.41), (-0.02, 0.385), (-0.08, 0.42), (-0.122, 0.37))]
    t.faces.new(vs)


def bed(s):
    s.begin("bed")
    n = 15
    for i in range(n):                                                             # rolls of straw side by side
        y = -0.42 + 0.84 * i / (n - 1)
        s.tube([(-0.98 + s.u(-0.05, 0.03), y, 0.030), (-0.3, y + s.u(-0.01, 0.01), 0.034), (0.4, y, 0.032), (0.98 + s.u(-0.03, 0.05), y, 0.030)], 0.034, "shop_straw", segs=6)
    for x in (-0.72, 0.0, 0.72):
        s.tube([(x, -0.47, 0.03), (x, -0.40, 0.069), (x, 0.40, 0.069), (x, 0.47, 0.03)], 0.007, "rope", segs=4)

    def cover(u, v):
        x, y = -0.20 + 1.16 * u, -0.56 + 1.10 * v
        edge = max(0.0, abs(y) - 0.42)
        return x + 0.05 * math.sin(5 * v) * (1 - u), y, max(0.012, 0.122 + 0.026 * math.sin(7 * u + 2.5 * math.sin(3 * v)) * (1 - 0.4 * v) + 0.045 * math.exp(-((u - 0.04) / 0.06) ** 2) - 1.2 * edge)
    s.shell(cover, 14, 12, 0.014, "shop_wool")
    s.loft([[(-0.76 + 0.10 * k * math.cos(a), y, 0.150 + 0.080 * k * math.sin(a)) for a in [q * PI / 5 for q in range(10)]] for y, k in ((-0.30, 0.55), (-0.27, 0.95), (-0.1, 1.05), (0.1, 1.0), (0.26, 0.95), (0.30, 0.5))], "shop_coat")
    for y in (-0.15, 0.16):
        s.tube([(-0.76 + 0.108 * math.cos(a), y, 0.150 + 0.088 * math.sin(a)) for a in [q * PI / 5 for q in range(10)]], 0.006, "rope", segs=4, closed=True)
    solid("SM_Shop_Bed", ((0, 0, 0.05), (2.0, 0.95, 0.10)))


def crate_table(s):
    s.begin("cratetable")
    s.crate(0.62, 0.80, 0.42, "shop_wood")
    for k in range(4):
        s.box((0.155, 0.84, 0.022), (-0.24 + 0.16 * k, s.u(-0.01, 0.01), 0.435), "shop_pale" if k % 2 else "shop_wood", bevel=0.004, warp=0.002)
    for x, y in ((0.14, 0.20), (-0.12, 0.05), (0.16, -0.24)):
        with s.at((x, y, 0.447), R(s.u(0, 6))):
            s.mug(0.040, 0.078, "enamel_white", "paint_blue")
    with s.at((-0.14, -0.22, 0.447)):
        s.can(0.055, 0.075, "shop_tin", open_=True)
        s.cyl(0.020, 0.075, (0, 0, 0.055), "shop_wax", segs=9)
    s.box((0.10, 0.075, 0.016), (0.02, 0.32, 0.455), "shop_red", rot=(0, 0, 0.4), bevel=0.002)                        # a pack of cards, two beside it
    s.box((0.075, 0.052, 0.003), (0.17, 0.02, 0.4485), "shop_wax", rot=(0, 0, 1.2), bevel=0)
    s.box((0.075, 0.052, 0.003), (0.02, -0.08, 0.4485), "shop_wax", rot=(0, 0, 0.3), bevel=0)
    solid("SM_Shop_CrateTable", ((0, 0, 0.225), (0.66, 0.84, 0.45)))


def gas_lamp(s):
    s.begin("gaslamp")
    s.density = 1.3
    s.lathe([(0.0, 0.0), (0.098, 0.0), (0.105, 0.010), (0.105, 0.075), (0.092, 0.098), (0.050, 0.108), (0.050, 0.125), (0.074, 0.132), (0.074, 0.142), (0.0, 0.142)], (0, 0, 0), "shop_red", segs=20)
    s.cyl(0.014, 0.026, (0.082, 0.05, 0.100), "shop_iron", segs=8)
    s.tube([(0.075, -0.05, 0.095), (0.120, -0.075, 0.120)], 0.0055, "shop_iron", segs=5)
    s.lathe([(0.0, 0.306), (0.070, 0.306), (0.092, 0.312), (0.086, 0.330), (0.055, 0.345), (0.050, 0.372), (0.062, 0.380), (0.036, 0.398), (0.0, 0.402)], (0, 0, 0), "shop_soot", segs=18)
    for k in range(4):
        a = PI / 4 + k * PI / 2
        s.tube([(0.080 * math.cos(a), 0.080 * math.sin(a), 0.135), (0.086 * math.cos(a), 0.086 * math.sin(a), 0.315)], 0.0045, "shop_iron", segs=5)
    s.tube([(0.080 * math.cos(q), 0.080 * math.sin(q), 0.225) for q in [k * PI / 7 for k in range(14)]], 0.0032, "shop_iron", segs=4, closed=True)
    s.tube([(0, -0.092, 0.318), (0, -0.112, 0.40), (0, -0.05, 0.485), (0, 0.05, 0.485), (0, 0.112, 0.40), (0, 0.092, 0.318)], 0.0045, "shop_iron", segs=5, smooth_path=3)
    s.density = 1.0
    solid("SM_Shop_GasLamp", ((0, 0, 0.2), (0.21, 0.21, 0.40)))


BIG = [("rocket", 1.42, 1.60, 1.98, 0.015), ("stages", -0.62, 2.02, 0.80, -0.02), ("engine", -1.86, 1.72, 0.92, 0.03), ("parts", -0.85, 1.32, 0.36, 0.012), ("chair", 0.62, 1.86, 0.30, -0.05)]
MAP = [("island", -0.42, 1.42, 1.32, 0.012), ("volcano", 1.07, 1.62, 0.76, -0.025), ("orbit", 0.98, 0.98, 0.40, 0.03), ("tally", -0.95, 0.52, 0.34, -0.03)]
GLASS = turned_glass((0, 0, 0), ((0.056, 0.142), (0.072, 0.190), (0.070, 0.255), (0.052, 0.306)))


def main():
    _, q = road.args()
    s = Parts("Mine_Workshop", 267)
    for f in (bench, big_wall, map_wall, engine, anvil, scrap, stove, bed, crate_table, gas_lamp):
        f(s)
    s.bake(int(2048 * q), 32 if q == 1 else 8)
    json.dump(SOLID, open(os.path.join(OUT, "boxes_g267.json"), "w"), indent=0)
    cam = (1.0, -0.8, 0.45)
    done = {}
    for tag, mesh, extra in (("bench", "SM_Shop_Bench", None), ("bigwall", "SM_Shop_BigWall", pinned(BIG)), ("mapwall", "SM_Shop_MapWall", pinned(MAP)), ("engine", "SM_Shop_Engine", None), ("anvil", "SM_Shop_Anvil", None),
                             ("scrap", "SM_Shop_Scrap", None), ("stove", "SM_Shop_Stove", glow(coals, "M_Mine_Ember")), ("bed", "SM_Shop_Bed", None), ("cratetable", "SM_Shop_CrateTable", None),
                             ("gaslamp", "SM_Shop_GasLamp", glow(GLASS, "M_Dorm_LampGlow"))):
        done[mesh] = s.export(mesh, [(tag, None)], extra=extra, cam=(1.0, -0.25, 0.1) if "Wall" in mesh else cam)
    print("[SHOP] together %d triangles" % sum(len(p.vertices) - 2 for o in done.values() for p in o.data.polygons))


if __name__ == "__main__":
    main()
