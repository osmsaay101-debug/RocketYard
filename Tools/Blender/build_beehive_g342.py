"""
G-342: the wild beehive that hangs on some trees, and one bee of the swarm.

  blender --background --factory-startup --python Tools/Blender/build_beehive_g342.py -- [Beehive] [Bee] [bake]
  without bake: only pictures with the procedural materials (Saved/BeehiveG342)
SourceArt/Art/Props/Wild: SM_Wild_<Name>.fbx, Textures/T_Wild_<Name>_{BC,N,ORM}.png

Built with the front to -y and turned at the export: the hole of the hive looks along +X in Unreal, the stub of its branch goes back (-X) into the
trunk, the origin is in the middle of the underside. The bee flies along +X.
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
from build_bag_shop_g238 import NEAR, Made, layer, line                                            # noqa: E402
from build_trade_goods_g98 import _curve                                                           # noqa: E402
from build_workzones_g35_kit import COATS                                                          # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Wild")
shop.LOOK = LOOK = os.path.join(kit.ROOT, "Saved", "BeehiveG342")

_soft = dict(kind="plain", wear=0.45, rough=0.86, grime=0.55, **NEAR)
style("h_paper", a="#C98F3E", b="#9A6326", under="#F0C573", bump=0.5, **_soft)
style("h_comb", a="#D98F1E", b="#A8620F", under="#FFCF62", bump=0.3, **_soft)
style("h_dark", kind="plain", a="#1C0F07", b="#100804", under="#2B1A0E", wear=0.1, rough=0.95, bump=0.2, grime=0.2, **NEAR)
style("h_honey", kind="plain", a="#E8930F", b="#C46A05", under="#FFC23C", wear=0.15, rough=0.12, bump=0.03, grime=0.0, **NEAR)
style("h_bark", kind="wood", a="#6B4A31", b="#452D1C", under="#9A7550", wear=0.5, rough=0.93, bump=1.0, grime=0.6, **NEAR)
style("h_wood", kind="wood", a="#D9B27A", b="#B98C52", under="#F0D7A6", wear=0.3, rough=0.8, bump=0.4, grime=0.3, **NEAR)
style("h_leaf", a="#5E7F2E", b="#3F5C1E", under="#93B050", bump=0.3, **_soft)
style("bee_yellow", kind="plain", a="#F2B21C", b="#D98F0C", under="#FFD85A", wear=0.2, rough=0.8, bump=0.3, grime=0.1, **NEAR)
style("bee_black", kind="plain", a="#2A1C12", b="#1A100A", under="#4A3524", wear=0.2, rough=0.6, bump=0.2, grime=0.1, **NEAR)
style("bee_wing", kind="plain", a="#E6EEF2", b="#C9D6DD", under="#FFFFFF", wear=0.1, rough=0.25, bump=0.02, grime=0.0, **NEAR)


def _paper(m):
    """pc = (round it, up along it, 0): thin layers of chewed wood, each its own shade, pale at the lower rim"""
    x = lambda N: N.xyz(N.pc)
    wavy = lambda N, s, k: N.m("ADD", x(N)[1], N.mul(N.noise(N.pos, s, 4.0), k))
    layer(m, "#E9BC66", lambda N: N.ramp(N.m("SINE", N.mul(wavy(N, 7.0, 0.05), 2 * PI / 0.030)), 0.15, 0.85, 0.75), depth=0.0012, keep=0.45)
    layer(m, "#7A4A1C", lambda N: N.ramp(N.m("SINE", N.mul(wavy(N, 9.0, 0.06), 2 * PI / 0.071)), 0.55, 0.95, 0.65), depth=-0.0010, keep=0.45)
    layer(m, "#F6D793", lambda N: N.ramp(N.noise(N.vec(N.pos, (1.0, 1.0, 3.2)), 6.0, 5.0, 0.6), 0.58, 0.72, 0.55), keep=0.5)
    layer(m, "#5A3414", lambda N: N.mul(line(N, N.noise(N.pos, 6.5, 7.0, 0.66), 0.52, 0.0065), 0.75), depth=-0.0022, keep=0.3)                          # cracks


COATS.update({"h_paper": _paper,
              "h_comb": lambda m: layer(m, "#FFE08A", lambda N: N.ramp(N.noise(N.pos, 22.0, 4.0), 0.5, 0.68, 0.6), keep=0.4),
              "h_bark": lambda m: (layer(m, "#2C1B10", lambda N: N.ramp(N.noise(N.vec(N.pos, (1.0, 0.25, 1.0)), 34.0, 4.0), 0.52, 0.66, 0.8), depth=-0.004, keep=0.4),
                                   layer(m, "#7E8B45", lambda N: N.ramp(N.noise(N.pos, 9.0, 6.0), 0.56, 0.68, 0.7), depth=0.002, keep=0.4)),
              "h_leaf": lambda m: layer(m, "#A9C46A", lambda N: line(N, N.xyz(N.pc)[1], 0.0, 0.0022), keep=0.3)})

H = 0.50
# the outline: (radius, height), rolls of paper that lie one over the other like scales
SHAPE = [(0.050, 0.012), (0.100, 0.045), (0.142, 0.098), (0.168, 0.160), (0.180, 0.225), (0.174, 0.292), (0.152, 0.352), (0.116, 0.404), (0.072, 0.446), (0.040, 0.474)]
HOLE = Vector((0.0, 0.175))                                                                        # across, height


def _outline(z):
    for (r0, z0), (r1, z1) in zip(SHAPE, SHAPE[1:]):
        if z <= z1:
            f = max(0.0, (z - z0) / (z1 - z0))
            f = f * f * (3 - 2 * f) * 0.35 + f * 0.65
            return r0 + (r1 - r0) * f
    return SHAPE[-1][0]


def skin_point(z, g, roll):
    """roll 0..1: how far this place stands out as the rim of its layer"""
    r = _outline(z) * (1.0 + 0.035 * sin(2 * g + 1.1) + 0.02 * sin(3 * g + z * 9))
    r += 0.0135 * roll + 0.008 * noise.noise(Vector((cos(g) * 1.6, sin(g) * 1.6, z * 7.0)))
    p = Vector((r * cos(g), r * sin(g), z))
    # the lip of the hole
    d = math.hypot((p.x - HOLE.x) / 1.0, (z - HOLE.y) / 0.9) if p.y < 0 else 9.0
    if d < 0.085:
        p.y -= 0.020 * math.exp(-((d - 0.052) / 0.016) ** 2)
    return p


def Beehive():
    a = Made("SM_Wild_Beehive", 342)
    n, rolls = 44, 9
    ang = [2 * PI * k / n for k in range(n)]
    rows, up = [[Vector((0, 0, 0.0))]], [0.0]
    z0, z1 = 0.012, 0.470
    for i in range(rolls):
        for f, roll in ((0.0, 0.10), (0.10, 0.95), (0.30, 1.0), (0.62, 0.62), (0.98, 0.0)):
            row = []
            for g in ang:
                wave = 0.010 * sin(3 * g + i * 1.9) + 0.006 * sin(5 * g + i * 4.1)
                z = z0 + (z1 - z0) * (i + f) / rolls + wave * min(1.0, i / 1.5) * (1.0 if i < rolls - 1 else 1.0 - f)
                row.append(skin_point(min(max(z, z0), z1), g, roll))
            rows.append(row)
            up.append(z0 + (z1 - z0) * (i + f) / rolls)
    rows.append([Vector((0, 0, 0.486))])
    up.append(0.486)
    a.grid(rows, "h_paper", lambda i, k: (ang[k % n] * 0.16 if len(rows[i]) > 1 else 0.0, up[i], 0.0), loop=True, crease=1.0)
    # the hole: a dark hollow behind a rolled lip
    y = skin_point(HOLE.y, -PI / 2, 0.5).y
    P = [Vector((0.047 * cos(t) * (1 + 0.08 * sin(3 * t)), y - 0.012 + 0.10 * abs(cos(t)) ** 2 * 0.10, HOLE.y + 0.042 * sin(t))) for t in np.linspace(0, 2 * PI, 19)[:-1]]
    a.rope(P, 0.0125, "h_paper", segs=8, closed=True)
    a.lathe([(0.046, -0.004), (0.043, 0.006), (0.030, 0.0085), (0, 0.0095)], (0, y - 0.006, HOLE.y), "h_dark", shop.FRONT, segs=20)
    # honey runs out of it
    for x, long_, r in ((-0.018, 0.085, 0.0095), (0.012, 0.128, 0.0115), (0.031, 0.058, 0.0075)):
        path = []
        for f in np.linspace(0, 1, 7):
            z = HOLE.y - 0.034 - long_ * f
            g = math.atan2(-0.17, x * (1 + 0.15 * f))
            q = skin_point(z, g, 0.75)
            path.append(q + Vector((q.x, q.y, 0)).normalized() * 0.002)
        a.rope(_curve(path, 2), r * 0.72, "h_honey", segs=7)
        a.ball(r * 1.15, path[-1], "h_honey") if hasattr(a, "ball") else a.lathe([(0, -r * 1.3), (r * 0.9, -r * 0.7), (r * 1.15, 0), (r * 0.8, r * 0.8), (0, r * 1.2)], path[-1], "h_honey", segs=9)
    # a side is torn open: the comb shows, cell beside cell
    side = -PI / 2 + 1.12
    mid = skin_point(0.300, side, 0.6)
    out = Vector((cos(side), sin(side), 0.22)).normalized()
    M = Matrix.Translation(mid + out * 0.001) @ Vector((0, 0, 1)).rotation_difference(out).to_matrix().to_4x4()
    s = 0.0128
    edge = [M @ Vector((0.064 * cos(t) * (1 + 0.14 * sin(3 * t + 1)), 0.052 * sin(t) * (1 + 0.12 * sin(4 * t)), 0.004 + 0.004 * sin(5 * t))) for t in np.linspace(0, 2 * PI, 23)[:-1]]
    a.rope(edge, 0.0085, "h_paper", segs=6, closed=True)
    a.grid([[M @ Vector((0, 0, 0.0035))], [M @ Vector((0.060 * cos(t), 0.049 * sin(t), 0.001)) for t in np.linspace(0, 2 * PI, 23)[:-1]]], "h_dark", lambda i, k: (0, 0, 0), loop=True, to=lambda p: out)
    for r_ in range(-4, 5):
        for q_ in range(-5, 6):
            cx, cy = (q_ + 0.5 * (r_ % 2)) * s * 1.76, r_ * s * 1.52
            if (cx / 0.055) ** 2 + (cy / 0.045) ** 2 > 1.0:
                continue
            hexa = lambda k_, z: [M @ Vector((cx + k_ * s * cos(PI / 6 + PI / 3 * j), cy + k_ * s * sin(PI / 6 + PI / 3 * j), z)) for j in range(6)]
            full = (r_ * 7 + q_ * 3) % 4 == 0
            deep = 0.0105 if full else 0.002
            a.grid([hexa(1.0, 0.0), hexa(0.99, 0.0145), hexa(0.80, 0.0145), hexa(0.76, deep)], "h_comb", lambda i, k: (0, 0, 0), loop=True, crease=0.5)
            a.grid([hexa(0.80, deep), [M @ Vector((cx, cy, deep + (0.0025 if full else 0.0)))]], "h_honey" if full else "h_dark", lambda i, k: (0, 0, 0), loop=True, to=lambda p: out, crease=2.0)
    # the branch it hangs on: a stub that goes back into the trunk, broken off in front, held by a collar of paper
    path = _curve([(0.012, 0.300, 0.440), (0.006, 0.160, 0.472), (0.0, 0.030, 0.492), (-0.010, -0.075, 0.500), (-0.026, -0.150, 0.522)], 4)
    rad = np.linspace(0.034, 0.021, len(path))
    ring = []
    for i, p in enumerate(path):
        d = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
        u = d.cross(Vector((0, 0, 1))).normalized()
        v = u.cross(d)
        ring.append([p + (u * cos(t) + v * sin(t)) * rad[i] * (1 + 0.13 * sin(3 * t + i * 0.8) + 0.10 * noise.noise(Vector((i * 0.9, t * 1.7, 3)))) for t in np.linspace(0, 2 * PI, 12)[:-1]])
    a.grid(ring, "h_bark", lambda i, k: (0, 0, 0), loop=True, crease=1.0)
    d = (path[-1] - path[-2]).normalized()
    a.grid([ring[-1], [p + d * (0.010 * ((k * 5) % 3)) + (path[-1] - p) * 0.35 for k, p in enumerate(ring[-1])], [path[-1] + d * 0.006]], "h_wood", lambda i, k: (0, 0, 0), loop=True, crease=0.6)
    for x, r in ((0.060, 0.022), (0.020, 0.027), (-0.024, 0.024)):                                 # the paper that wraps it
        c = Vector((0.0, x, 0.485 + 0.008 * (x < 0)))
        a.rope([c + Vector((0.040 * cos(t), 0.012 * sin(2 * t + x * 40), 0.036 * sin(t) - 0.004)) for t in np.linspace(0, 2 * PI, 15)[:-1]], r * 0.55, "h_paper", segs=7, closed=True)
    # a twig with leaves
    twig = _curve([(-0.016, -0.112, 0.512), (-0.055, -0.140, 0.545), (-0.105, -0.150, 0.560)], 3)
    a.rope(twig, 0.0060, "h_bark", segs=5)
    for i, (p, dr) in enumerate(((twig[-1], (-0.9, -0.25, 0.25)), (twig[3], (-0.35, -0.6, 0.6)), (twig[4], (-0.4, 0.7, 0.35)), (path[-1], (0.45, -0.7, 0.45)), (path[-3], (0.9, -0.1, 0.5)))):
        a.blade(p, dr, (0, 0, 1), 0.115 - 0.010 * (i % 3), 0.050, "h_leaf", droop=0.9, fold=0.22, rows=5)
    return a


def Bee():
    """Built big, it shrinks at the export"""
    a = Made("SM_Wild_Bee", 343)
    n = 12
    prof = [(-0.300, 0.000), (-0.285, 0.045), (-0.235, 0.075), (-0.170, 0.066), (-0.120, 0.098), (-0.050, 0.118), (0.020, 0.112), (0.062, 0.076), (0.100, 0.116), (0.170, 0.142), (0.250, 0.132), (0.320, 0.092), (0.370, 0.045), (0.405, 0.000)]
    pt = lambda y, r, k: Vector((r * cos(2 * PI * k / n), y, 0.2 - 0.30 * max(0.0, y - 0.05) ** 1.5 + r * sin(2 * PI * k / n) * 0.95))
    row = lambda y, r: [pt(y, 0, 0)] if r == 0 else [pt(y, r, k) for k in range(n)]
    parts = (("bee_black", 0, 4), ("bee_yellow", 3, 8), ("bee_yellow", 7, 9), ("bee_black", 8, 10), ("bee_yellow", 9, 11), ("bee_black", 10, 12), ("bee_yellow", 11, 13), ("bee_black", 12, 14))
    for mat, i0, i1 in parts:
        a.grid([row(*p) for p in prof[i0:i1]], mat, lambda i, k: (0, 0, 0), loop=True, crease=2.0)
    for sx in (-1, 1):
        a.lathe([(0.030, -0.01), (0.026, 0.018), (0, 0.028)], (0.050 * sx, -0.245, 0.225), "bee_wing", Vector((0, 0, 1)).rotation_difference(Vector((0.8 * sx, -0.5, 0.35))).to_matrix().to_4x4(), segs=8)
        a.rope([Vector((0.025 * sx, -0.285, 0.245)), Vector((0.050 * sx, -0.345, 0.290)), Vector((0.075 * sx, -0.390, 0.285))], 0.008, "bee_black", segs=4)
        for dr, long_, w in (((0.95 * sx, 0.10, 0.62), 0.340, 0.150), ((0.80 * sx, 0.62, 0.42), 0.240, 0.110)):
            a.blade(Vector((0.055 * sx, -0.045, 0.300)), dr, (0, 0.2, 1), long_, w, "bee_wing", droop=0.12, fold=0.06, rows=4)
        for y in (-0.10, -0.03, 0.04):
            a.rope([Vector((0.06 * sx, y, 0.120)), Vector((0.120 * sx, y + 0.02, 0.075)), Vector((0.105 * sx, y + 0.05, 0.010))], 0.0085, "bee_black", segs=4)
    return a


THINGS = {"Beehive": (Beehive, 0.86, 1024), "Bee": (Bee, 0.055, 256)}

if __name__ == "__main__":
    words = tk.words()
    os.makedirs(LOOK, exist_ok=True)
    for name in [w for w in words if w in THINGS] or list(THINGS):
        make, scale, tex = THINGS[name]
        shop.into(OUT)
        tk.LOOK = LOOK
        bpy.ops.wm.read_factory_settings(use_empty=True)
        thing = make()
        full = thing.name
        ob = thing.finish_made(scale, tex, "bake" in words)
        if "bake" in words:
            bpy.ops.wm.read_factory_settings(use_empty=True)
            ob = tk.baked(full)[0]
        shop.look(name, ob, "bake" in words)
