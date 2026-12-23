"""
G-89: single pieces of goods that have no model of their own yet: one cob of corn, lying along x, its middle on the origin.

  blender --background --factory-startup --python Tools/Blender/build_goods_g89.py -- [count] [bake]      -> SourceArt/Art/Props/Goods, picture in Saved/GoodsPreview
"""
import math
import os
import sys

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DORM_PREVIEW", "1")
import build_tuktuk_g79 as tt                                                                      # noqa: E402
import dorm_detail_kit as kit                                                                      # noqa: E402
from build_dorm_gym_g27 import hard, loft                                                          # noqa: E402
from dorm_detail_kit import style                                                                  # noqa: E402

PI = math.pi
kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "GoodsPreview")
style("gd_corn", kind="plain", a="#EDB62F", b="#D6932A", under="#F7DC86", wear=0.35, rough=0.42, bump=0.12, grime=0.25)
style("gd_husk", kind="plain", a="#8FA24A", b="#6F8637", under="#C6C884", wear=0.45, rough=0.75, bump=0.35)


def cob(a):
    L, R, rows, rings = 0.27, 0.031, 14, 15
    seg = rows * 2
    body = []
    for k in range(rings * 2 + 1):                                                                 # every kernel is one bump: high in its middle, low in the seams
        t = k / (rings * 2)
        r = R * (1 - 0.62 * max(0.0, (t - 0.55) / 0.45) ** 2.2) * (0.45 + 0.55 * min(1.0, t / 0.16))
        x = -L * 0.44 + L * 0.92 * t
        body.append([Vector((x, r * (1.0 if (j % 2 and k % 2) else 0.86 if (j % 2 or k % 2) else 0.76) * math.cos(2 * PI * (j + 0.35 * t * 2) / seg),
                             r * (1.0 if (j % 2 and k % 2) else 0.86 if (j % 2 or k % 2) else 0.76) * math.sin(2 * PI * (j + 0.35 * t * 2) / seg))) for j in range(seg)])
    loft(a, body, "gd_corn")
    a.tube([(-L * 0.42, 0, 0), (-L * 0.50, 0.002, 0.001), (-L * 0.60, 0.006, 0.004)], 0.0085, "gd_husk", segs=8)
    for i in range(5):                                                                             # the husk, peeled back round the lower third
        g0, reach, out = 2 * PI * i / 5 + a.rng.uniform(-0.15, 0.15), a.rng.uniform(0.32, 0.50), a.rng.uniform(0.010, 0.026)
        leaf = []
        for k in range(8):
            t = k / 7
            wide = 0.78 * math.sin(PI * min(1.0, 0.16 + 0.84 * t)) ** 0.7 + 0.02
            rr = R * 0.55 + (R * 0.55) * min(1.0, t * 3.2) + out * t ** 2.4
            leaf.append([Vector((-L * 0.47 + L * reach * t, rr * (1 + 0.05 * math.cos(PI * s)) * math.cos(g0 + wide * s), rr * (1 + 0.05 * math.cos(PI * s)) * math.sin(g0 + wide * s))) for s in (-1, -0.5, 0, 0.5, 1)])
        back = [[p * 1.0 + Vector((0, p.y, p.z)).normalized() * 0.0014 for p in ring] for ring in leaf]
        loft(a, [up + list(reversed(down)) for up, down in zip(back, leaf)], "gd_husk")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Goods")
    kit.TEX = os.path.join(kit.OUT, "Textures")
    os.makedirs(kit.TEX, exist_ok=True)
    os.makedirs(kit.PREVIEW, exist_ok=True)
    a = tt.Light("SM_Goods_Corn", 89)
    cob(a)
    print("[G89] cob: %d tris" % sum(len(f.verts) - 2 for f in a.bm.faces))
    if "bake" in args:
        a.finish(tex=512, samples=16, preview=True, cam=(-0.5, -1.0, 0.7))
