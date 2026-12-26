"""
G-182: what stands at the front of the canteen's counter for the glasses of the game tables: a teapot and four jars of oralet powder. No words on them:
the fruit on the lid says which one it is.

  blender -b --python-exit-code 1 --python Tools/Blender/build_oralet_g182.py            bakes and exports
  ... -- pic      only a picture of the baked set (Saved/DormPreview)

  SourceArt/Art/DormIsland/Canteen/   SM_Canteen_Cay, _Kivi, _Oralet, _Muz, _Cilek.fbx    origin at the middle of the bottom, about 13 cm high, slot M_Canteen_Oralet
                                      Textures/T_Canteen_Oralet_BC, _N, _ORM (1024, all five)
Import: Tools/UE5/import_oralet_g182.py
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cell_props_g47 as props
import build_okey_table_g109 as ok
import dorm_detail_kit as kit
from build_yard_tables_g128 import painted, join
from dorm_detail_kit import Asset, style

PI, cos, sin = math.pi, math.cos, math.sin
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "DormIsland", "Canteen")
kit.OUT = props.OUT = ok.OUT = OUT
kit.TEX = os.path.join(OUT, "Textures")
P = dict(kind="plain", dust=0.0, streaks=0.0)
POWDER = {"Kivi": ("#6FA81E", "#4F8412", "#9CCB45"), "Oralet": ("#F07A12", "#D05A08", "#FFA544"), "Muz": ("#F4C63A", "#DDA41E", "#FFE07A"), "Cilek": ("#D8203C", "#AE1230", "#F2607A")}
for n, (a, b, c) in POWDER.items():
    style("p_" + n, a=a, b=b, under=c, wear=0.15, rough=0.16, bump=0.05, grime=0.08, **P)
    style("top_" + n, a=c, b=a, under=c, wear=0.0, rough=0.16, bump=0.05, grime=0.0, **P)
style("jar", a="#C9DAD6", b="#AFC6C2", under="#FFFFFF", wear=0.1, rough=0.10, bump=0.02, grime=0.12, **P)
style("cork", a="#B98A55", b="#8F6436", under="#D9B07C", wear=0.4, rough=0.85, bump=0.5, grime=0.35, edge=0.002, **P)
style("cord", a="#D8C59A", b="#A8905E", under="#EFE2BF", wear=0.2, rough=0.9, bump=0.5, grime=0.3, **P)
style("enamel", a="#B3202A", b="#8E161F", under="#E8DCCB", wear=0.35, rough=0.16, bump=0.03, grime=0.35, edge=0.002, **P)
style("cream", a="#EFE6D2", b="#DDD0B6", under="#FFFFFF", wear=0.15, rough=0.2, bump=0.02, grime=0.2, **P)
style("black", a="#23201F", b="#151313", under="#4A4543", wear=0.3, rough=0.4, bump=0.05, grime=0.1, edge=0.001, **P)
style("leaf", a="#3E8C2A", b="#2B6A1C", under="#77B95A", wear=0.1, rough=0.5, bump=0.2, grime=0.1, **P)
style("kiwi_skin", a="#7A5A2C", b="#5A3F1C", under="#A98853", wear=0.3, rough=0.95, bump=0.8, grime=0.2, **P)
style("kiwi_flesh", a="#8CC63A", b="#6FAF24", under="#B5DE72", wear=0.1, rough=0.35, bump=0.1, grime=0.0, **P)
style("kiwi_heart", a="#EEF0C4", b="#DDE3A2", under="#FFFFFF", wear=0.0, rough=0.4, bump=0.1, grime=0.0, **P)
style("orange_skin", a="#F28A1C", b="#DD6E0C", under="#FFB45C", wear=0.1, rough=0.45, bump=0.7, grime=0.05, **P)
style("banana_skin", a="#F6CF3C", b="#E2B321", under="#FFE98C", wear=0.15, rough=0.45, bump=0.1, grime=0.15, **P)
style("berry", a="#DB1F2F", b="#B5121F", under="#F46A6A", wear=0.05, rough=0.25, bump=0.2, grime=0.0, **P)
style("seed", a="#F3D77A", b="#E0BC52", under="#FFF0B8", wear=0.0, rough=0.5, bump=0.0, grime=0.0, **P)

NAMES = ("Cay", "Kivi", "Oralet", "Muz", "Cilek")
SPOT = {n: Vector((0.0, 0.30 * i, 0.0)) for i, n in enumerate(NAMES)}                    # where they stand during the bake
LID = 0.0960                                                                              # the fruit lies on it


def jar(a, n):
    a.start(NAMES.index(n) + 1, SPOT[n])
    a.density = 1.0
    r = 0.0440
    a.lathe([(0.0, 0.0012), (r * 0.80, 0.0012), (r * 0.86, 0.0), (r * 0.95, 0.0016), (r, 0.0070), (r, 0.0100)], (0, 0, 0), "jar", segs=28)
    a.lathe([(r, 0.0100), (r * 1.004, 0.0300), (r * 1.004, 0.0560), (r, 0.0610)], (0, 0, 0), "p_" + n, segs=28)
    a.lathe([(r, 0.0610), (r, 0.0632)], (0, 0, 0), "top_" + n, segs=28)
    a.lathe([(r, 0.0632), (r * 0.985, 0.0680), (r * 0.90, 0.0745), (r * 0.80, 0.0780), (r * 0.79, 0.0815), (r * 0.86, 0.0830), (r * 0.86, 0.0850), (r * 0.70, 0.0856)], (0, 0, 0), "jar", segs=28)
    a.lathe([(r * 0.70, 0.0840), (r * 0.74, 0.0850), (r * 0.80, 0.0900), (r * 0.80, 0.0945), (r * 0.76, LID), (0.0, LID)], (0, 0, 0), "cork", segs=24)
    a.tube([(r * 0.80 * cos(q), r * 0.80 * sin(q), 0.0798 + 0.0006 * sin(3 * q)) for q in [2 * PI * i / 20 for i in range(20)]], 0.0022, "cord", segs=6, closed=True)
    for q, long in ((0.25, 0.024), (-0.22, 0.019)):                                       # the ends of the knot, to the customer
        a.tube([(r * 0.82, 0.004 * q, 0.0795), (r * 1.00, 0.030 * q, 0.0740), (r * 1.06, 0.050 * q, 0.0740 - long)], 0.0015, "cord", segs=5, smooth_path=2)
    a.sphere(0.0036, (r * 0.86, 0.0, 0.0796), "cord", u=8, v=6)


def kiwi(a):
    """Half of one, cut side to the customer and a little up"""
    c, R = Vector((0.0, 0.0, LID + 0.0205)), Matrix.Rotation(1.12, 4, "Y")
    a.lathe([(0.0, -0.0240), (0.0090, -0.0225), (0.0165, -0.0170), (0.0208, -0.0085), (0.0216, 0.0), (0.0206, 0.0008)], c, "kiwi_skin", rot=R, segs=22)
    a.lathe([(0.0206, 0.0008), (0.0195, 0.0014), (0.0070, 0.0017)], c, "kiwi_flesh", rot=R, segs=22)
    a.lathe([(0.0070, 0.0017), (0.0062, 0.0022), (0.0, 0.0024)], c, "kiwi_heart", rot=R, segs=14)
    for i in range(14):
        q = 2 * PI * i / 14
        p = c + R @ Vector((0.0098 * cos(q), 0.0098 * sin(q), 0.0018))
        a.sphere(1.0, p, "black", scale=(0.0020, 0.0010, 0.0008), rot=(0, 1.12, 0) if False else R @ Matrix.Rotation(q, 4, "Z"), u=6, v=4)


def orange(a):
    a.sphere(0.0205, (0, 0, LID + 0.0185), "orange_skin", scale=(1, 1, 0.94), u=24, v=16)
    a.lathe([(0.0, 0.0), (0.0032, 0.0), (0.0026, 0.0022), (0.0, 0.0030)], (0, 0, LID + 0.0372), "leaf", segs=8)
    for q, k in ((0.5, 1.0), (2.9, 0.8)):
        leaf(a, Vector((0, 0, LID + 0.0385)), q, 0.021 * k, 0.0075 * k, 0.35)


def leaf(a, at, q, long, wide, drop, mat="leaf"):
    R = Matrix.Rotation(q, 4, "Z") @ Matrix.Rotation(drop, 4, "Y")
    a.sphere(1.0, at + R @ Vector((long * 0.5, 0, 0)), mat, scale=(long * 0.5, wide * 0.5, 0.0009), rot=R, u=10, v=6)


def banana(a):
    """Two of them, side by side"""
    for y, lean in ((-0.0072, 0.10), (0.0072, -0.12)):
        R = Matrix.Translation((0, y, LID + 0.0085)) @ Matrix.Rotation(PI / 2 + lean, 4, "Z")
        pts, n = [], 9
        for i in range(n):
            q = -1.05 + 2.10 * i / (n - 1)
            pts.append(R @ Vector((0.030 * sin(q), 0.0, 0.030 * (1 - cos(q)))))
        a.tube(pts, 0.0082, "banana_skin", segs=9, smooth_path=1)
        for p, d in ((pts[0], pts[0] - pts[1]), (pts[-1], pts[-1] - pts[-2])):
            d.normalize()
            up = p is pts[-1]
            a.lathe([(0.0080, -0.0006), (0.0062, 0.0040), (0.0030, 0.0070), (0.0026, 0.0125 if up else 0.0082), (0.0, 0.0128 if up else 0.0086)], p, "banana_skin" if up else "black",
                    rot=Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4(), segs=9)


def strawberry(a):
    R = Matrix.Rotation(2.05, 4, "Y")                                                     # the tip to the customer, the leaves up
    c = Vector((-0.004, 0.0, LID + 0.0190))
    prof = [(0.0, 0.0235), (0.0050, 0.0215), (0.0108, 0.0150), (0.0158, 0.0060), (0.0182, -0.0040), (0.0172, -0.0120), (0.0120, -0.0165), (0.0, -0.0175)]
    a.lathe(prof, c, "berry", rot=R, segs=22)
    for j, (r, z) in enumerate(((0.0085, 0.0184), (0.0140, 0.0104), (0.0172, 0.0020), (0.0183, -0.0065))):
        k = (5, 8, 10, 10)[j]
        for i in range(k):
            q = 2 * PI * (i + 0.5 * (j % 2)) / k
            a.sphere(1.0, c + R @ Vector((r * cos(q), r * sin(q), z)), "seed", scale=(0.0009, 0.0009, 0.0015), rot=R, u=6, v=4)
    for i in range(6):
        leaf_at = R @ Matrix.Rotation(2 * PI * i / 6, 4, "Z") @ Matrix.Rotation(-0.10, 4, "Y")
        a.sphere(1.0, c + R @ Vector((0, 0, -0.0178)) + leaf_at @ Vector((0.0085, 0, 0)) - (leaf_at @ Vector((0, 0, 0.0))), "leaf", scale=(0.0088, 0.0034, 0.0011), rot=leaf_at, u=8, v=5)
    a.tube([c + R @ Vector((0, 0, -0.0170)), c + R @ Vector((0.001, 0, -0.0240)), c + R @ Vector((0.005, 0, -0.0290))], 0.0015, "leaf", segs=6, smooth_path=1)


def teapot(a):
    """Red enamel with a cream belt; the spout looks half to the customer"""
    a.start(1, SPOT["Cay"])
    a.density = 1.0
    k, segs = 0.88, 32
    def turn(p):
        return [(r * k, z * k) for r, z in p]
    a.lathe(turn([(0.0, 0.0010), (0.046, 0.0010), (0.048, 0.0), (0.052, 0.0020), (0.066, 0.0200), (0.0705, 0.0330)]), (0, 0, 0), "enamel", segs=segs)
    a.lathe(turn([(0.0705, 0.0330), (0.0716, 0.0345), (0.0722, 0.0480), (0.0705, 0.0560), (0.0690, 0.0575)]), (0, 0, 0), "cream", segs=segs)
    a.lathe(turn([(0.0690, 0.0575), (0.0600, 0.0800), (0.0450, 0.0935), (0.0420, 0.0950), (0.0440, 0.0975), (0.0450, 0.0992), (0.0430, 0.1010), (0.0300, 0.1100), (0.0100, 0.1160), (0.0080, 0.1200)]), (0, 0, 0), "enamel", segs=segs)
    a.lathe(turn([(0.0080, 0.1200), (0.0120, 0.1235), (0.0150, 0.1300), (0.0120, 0.1375), (0.0, 0.1400)]), (0, 0, 0), "black", segs=16)
    R = Matrix.Rotation(-0.75, 4, "Z")
    at = lambda p: [R @ (Vector(q) * k) for q in p]
    a.tube(at([(0.0580, 0, 0.0300), (0.0850, 0, 0.0440), (0.0960, 0, 0.0720), (0.1080, 0, 0.0930)]), 0.0088, "enamel", segs=10, smooth_path=3)
    a.lathe([(0.0088, -0.001), (0.0098, 0.0010), (0.0092, 0.0026), (0.0066, 0.0020), (0.0, 0.0004)], at([(0.1080, 0, 0.0930)])[0], "cream",
            rot=Vector((0, 0, 1)).rotation_difference((R @ Vector((0.0120, 0, 0.0210))).normalized()).to_matrix().to_4x4(), segs=12)
    a.tube(at([(-0.0520, 0, 0.0850), (-0.0900, 0, 0.0920), (-0.1020, 0, 0.0640), (-0.0880, 0, 0.0400), (-0.0660, 0, 0.0330)]), 0.0060, "black", segs=8, smooth_path=3)


def build():
    a = ok.Set()
    a.name = "SM_Canteen_Oralet"
    teapot(a)
    for n, fruit in (("Kivi", kiwi), ("Oralet", orange), ("Muz", banana), ("Cilek", strawberry)):
        jar(a, n)
        fruit(a)
    ob = Asset.finish(painted(a), tex=1024, samples=48, preview=False)
    for m in ob.data.materials:
        m.name = "M_Canteen_Oralet"
    if "pic" in sys.argv:
        vs = [v.co for v in ob.data.vertices]
        kit.shoot("oralet", ([min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]), (1.0, 0.0, 0.45), size=(1800, 600), lens=70)
    ok.NAMES = tuple(("SM_Canteen_" + n, i + 1, SPOT[n]) for i, n in enumerate(NAMES))
    for n, o in ok.split(ob).items():
        props.export(join(n, o), n)


build()
