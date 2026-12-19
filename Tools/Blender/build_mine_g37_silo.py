"""
The rocket's place in the mountain (G-37), T_Mine_Silo: launch pad (concrete plinth, steel deck, two launch stools, ladder) and the
workshop round it (scaffolds with ladders, fuel drums, pump, pipes, worn concrete floor with a warning line). Rails, cart, crates and
lantern posts come from build_mine_g37_timber.py (run it first, with the same DORM_PREVIEW folder).

  blender --background --factory-startup --python Tools/Blender/build_mine_g37_silo.py -- [q=0.5]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_mine_g37_common import *  # noqa: E402,F403
from build_mine_g37_common import WORK, rnd, road, write_boxes  # noqa: E402
from build_mine_g37_machine import bulb_lamp, chequer, glass, stripes  # noqa: E402

T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
style("pad_concrete", like="concrete", a="#8B8780", b="#6C6862", under="#A9A49B", wear=0.6, rough=0.9, bump=0.5, dust=0.35, grime=0.9)
style("slab", like="concrete", a="#7C7871", b="#5E5A54", under="#98938A", wear=0.5, rough=0.92, bump=0.6, dust=0.4, grime=0.9)
style("fuel_yellow", like="paint_yellow", a="#B98F2C", b="#93701F", under="#7F7166", wear=0.7, rough=0.6, rust=0.65, dust=0.4)
style("fuel_rust", like="paint_red", a="#7E3B28", b="#5C2A1D", under="#7C776F", wear=0.8, rough=0.7, rust=0.8, dust=0.4)
style("pipe", like="steel_paint", a="#6E7672", b="#575F5B", under="#8A8279", wear=0.7, rust=0.6, dust=0.3)
style("valve_red", like="paint_red", a="#A5301F", b="#7E2318", wear=0.7, rust=0.4, dust=0.1)
style("hose", kind="plain", a="#2B2927", b="#1D1B1A", under="#4B4743", wear=0.4, rough=0.75, bump=0.4, dust=0.3)
style("dial", kind="plain", a="#D8D2C2", b="#C2BAA6", under="#A79F8C", wear=0.2, rough=0.4, bump=0.0, dust=0.0)
PITCH = 2.55
PAD = [(-2.72, -1.28), (-2.44, -1.56), (2.18, -1.56), (2.46, -1.28), (2.46, 2.78), (2.18, 3.06), (-2.44, 3.06), (-2.72, 2.78)]
PX, PY = -0.13, 0.75                                                               # middle of the pad
STOOLS = ((-0.81, 1.05), (0.62, 1.06))


def ring(pts, z, grow=0.0):
    return [(PX + (x - PX) * (1 + grow), PY + (y - PY) * (1 + grow), z) for x, y in pts]


def skin(s, rings, mat, lid=True):
    """Side faces from ring to ring and a lid on the last one; what lies below is never seen and gets no texture"""
    t = bmesh.new()
    rows = [[t.verts.new(p) for p in q] for q in rings]
    n = len(rows[0])
    for a, b in zip(rows, rows[1:]):
        for k in range(n):
            t.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]))
    if lid:
        t.faces.new(rows[-1])
    s.add(t, mat)


def pad(s):
    """Pivot 0.65 m over the silo floor, as placed on the map"""
    s.begin("pad")
    s.density = 0.75
    deck = [(x * 0.80 + PX * 0.2, y * 0.80 + PY * 0.2) for x, y in PAD]
    skin(s, [ring(PAD, -0.67, 0.035), ring(PAD, -0.40, 0.035), ring(PAD, -0.34, 0.0), ring(PAD, 0.80, 0.0), ring(PAD, 0.86, -0.022), ring(deck, 0.86, -0.01)], "pad_concrete", lid=False)
    skin(s, [ring(deck, 0.855), ring(deck, 0.965), ring(deck, 0.975, -0.005)], "tread")
    s.density = 1.0
    n = len(deck)
    for k in range(n):                                                             # kerb of square tube, painted
        a, b = deck[k], deck[(k + 1) % n]
        s.beam((*a, 1.005), (*b, 1.005), 0.10, 0.10, "hazard", bevel=0.012)
        long = math.hypot(b[0] - a[0], b[1] - a[1])
        for i in range(int(long / 0.62)):
            u = (i + 0.5) / int(long / 0.62)
            p = Vector((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, 0))
            out = Vector((b[1] - a[1], a[0] - b[0], 0)).normalized()
            s.box((0.09, 0.09, 0.012), p + out * 0.10 + Vector((0, 0, 0.866)), "cast", bevel=0.002)
            s.rivet(p + out * 0.10 + Vector((0, 0, 0.872)), (0, 0, 1), 0.022, "bright", high=1.0)
    for x, y in STOOLS:                                                            # stools the engines stand on
        s.lathe([(0.50, 0.97), (0.50, 1.00), (0.455, 1.01), (0.435, 1.03), (0.42, 1.20), (0.43, 1.385), (0.455, 1.395), (0.455, 1.42), (0.385, 1.42), (0.385, 1.10), (0.0, 1.06)], (x, y, 0), "burnt", segs=26)
        for k in range(8):
            a = k * PI / 4 + 0.2
            c, d = math.cos(a), math.sin(a)
            s.prism([(0.425, 1.005), (0.50, 1.005), (0.485, 1.06), (0.45, 1.385), (0.425, 1.385)], 0.022, "burnt", (x, y, 0), rot=(PI / 2, 0, a), bevel=0.002)
            s.rivet((x + 0.478 * math.cos(a + 0.39), y + 0.478 * math.sin(a + 0.39), 1.004), (0, 0, 1), 0.020, "bright", high=1.0)
    s.box((1.10, 0.16, 0.10), (-0.09, 1.05, 1.02), "burnt", bevel=0.008)
    for sx in (1, -1):                                                             # clamps that hold the rocket down
        for y in (-0.55, 2.35):
            x = PX + sx * 1.45
            s.box((0.34, 0.30, 0.030), (x, y, 0.990), "cast", bevel=0.004)
            for k in (1, -1):
                s.prism([(-0.14, 0.0), (0.14, 0.0), (0.06, 0.26), (-0.02, 0.26)], 0.024, "fuel_yellow", (x, y + k * 0.07, 1.005), rot=(PI / 2, 0, 0 if sx > 0 else PI), bevel=0.003)
            s.cyl(0.028, 0.20, (x + sx * 0.02, y, 1.22), "bright", rot=(PI / 2, 0, 0), segs=8)
            s.beam((x + sx * 0.02, y, 1.22), (x - sx * 0.36, y, 1.10), 0.07, 0.05, "cast", bevel=0.008)
    for y0 in (-0.36, 0.16):                                                       # ladder on the side of the tunnel
        s.tube([(2.47, y0, 0.70), (2.56, y0, 0.72), (2.60, y0, 0.66), (2.60, y0, -0.62)], 0.020, "fuel_yellow", segs=7)
    for i in range(5):
        s.cyl(0.016, 0.52, (2.60, -0.10, -0.46 + 0.27 * i), "bright", rot=(PI / 2, 0, 0), segs=7)
    for y0 in (-0.36, 0.16):
        s.box((0.05, 0.12, 0.12), (2.47, y0, 0.70), "cast", bevel=0.004)
        s.beam((2.46, y0, -0.20), (2.60, y0, -0.20), 0.04, 0.03, "cast", bevel=0)
    for sy, x0, x1 in ((-1, -2.2, 1.95),):                                          # pipes on the side of the pump
        for z, r, m in ((0.10, 0.050, "pipe"), (-0.10, 0.036, "fuel_rust")):
            s.tube([(x0, -1.56, z), (x0, -1.63, z), (x0 + 0.06, -1.66, z), (x1 - 0.10, -1.66, z), (x1, -1.66, z - 0.06), (x1, -1.66, -0.55)], r, m, segs=9)
            for x in (-1.5, -0.1, 1.2):
                s.lathe([(r + 0.002, -0.03), (r + 0.016, -0.03), (r + 0.016, 0.03), (r + 0.002, 0.03)], (x, -1.66, z), "cast", rot=(0, PI / 2, 0), segs=9)
                s.box((0.05, 0.10, 0.03), (x, -1.60, z - r - 0.005), "cast", bevel=0.003)
    for x, y, nx, ny in ((-2.73, 0.9, -1, 0), (-0.5, 3.065, 0, 1)):                  # iron plates cast into the concrete
        s.box((0.03 if nx else 0.62, 0.03 if ny else 0.62, 0.50), (x, y, 0.22), "fuel_rust", bevel=0.005)
        for i in (-0.25, 0.25):
            for j in (-0.18, 0.18):
                s.rivet((x + nx * 0.015 + (0 if nx else i), y + ny * 0.015 + (0 if ny else i), 0.22 + j), (nx, ny, 0), 0.024, "bright", high=0.9)


def scaffold(s):
    s.begin("level")                                                               # one storey: poles, planking at its top, braces
    for sx in (1, -1):
        for sy in (1, -1):
            s.limb((sx * 1.2, sy * 0.85, 0.0), (sx * 1.2, sy * 0.85, PITCH), 0.088, 0.080, "mine_wood", wob=0.008, n=3, segs=7)
            s.lathe([(0.088, -0.07), (0.104, -0.05), (0.104, 0.05), (0.088, 0.07)], (sx * 1.2, sy * 0.85, PITCH - 0.10), "rope", segs=8)
    for sy in (1, -1):
        s.timber((-1.36, sy * 0.76, PITCH - 0.105), (1.36, sy * 0.76, PITCH - 0.105), 0.07, 0.11, "mine_wood_dark", n=3, rough=0.005)
    for i in range(5):
        s.plank((2.65 + s.u(-0.05, 0.06), 0.29, 0.045), (s.u(-0.02, 0.02), -0.70 + i * 0.35, PITCH - 0.018), "mine_wood", rot=(0, 0, s.u(-0.008, 0.008)), bevel=0.006, warp=0.006)
        for sx in (1, -1):
            s.nail((sx * 1.22, -0.70 + i * 0.35, PITCH + 0.005))
    for k in (1, -1):
        s.limb((-1.2 * k, -0.85 - 0.05 * k, 0.10), (1.2 * k, -0.85 - 0.05 * k, PITCH - 0.22), 0.042, 0.036, "mine_wood_dark", wob=0.012, n=4, segs=6)
    s.limb((-1.24, -0.85, 0.12), (-1.24, 0.85, PITCH - 0.25), 0.040, 0.036, "mine_wood_dark", wob=0.010, n=3, segs=6)
    s.begin("guard")                                                               # rail, 0 = the planking
    for z in (0.46, 0.80):
        s.limb((-1.34, -0.85, z), (1.34, -0.85, z + 0.02), 0.040, 0.036, "mine_wood", wob=0.010, n=4, segs=6)
        for sx in (1, -1):
            s.lathe([(0.084, -0.04), (0.098, -0.03), (0.098, 0.03), (0.084, 0.04)], (sx * 1.2, -0.85, z), "rope", segs=8)
    s.begin("stub")                                                                # one pole end
    s.limb((0, 0, 0), (0, 0, 0.90), 0.080, 0.074, "mine_wood", wob=0.006, n=2, segs=8)
    s.begin("ladder")                                                              # PITCH long, stands on the origin
    for x in (-0.25, 0.25):
        s.limb((x, 0, 0), (x, 0, PITCH), 0.037, 0.035, "mine_wood", wob=0.006, n=2, segs=6)
    for i in range(8):
        s.cyl(0.021, 0.58, (0, 0, 0.16 + i * PITCH / 8), "mine_cut", rot=(0, PI / 2, 0), segs=5)
        for x in (-0.25, 0.25):
            s.box((0.050, 0.085, 0.035), (x, 0, 0.16 + i * PITCH / 8), "rope", bevel=0)
    s.begin("bracket")                                                             # lamp arm, the lamp hangs from (0.34, 0, 0)
    s.beam((-0.10, 0, 0.05), (0.44, 0, 0.05), 0.06, 0.07, "mine_wood_dark", up=(0, 0, 1), bevel=0.006)
    s.tube([(0.34, 0, 0.02), (0.34, 0, -0.02)], 0.008, "cast", segs=5)
    s.begin("lamp")
    s.density = 1.4
    bulb_lamp(s, 0.0)
    s.density = 1.0


def stores(s):
    out = {}
    for tag, m in (("drum_y", "fuel_yellow"), ("drum_r", "fuel_rust")):
        o = s.begin(tag)
        p = [(0.0, 0.016), (0.275, 0.016), (0.290, 0.0), (0.308, 0.0), (0.308, 0.030), (0.300, 0.045), (0.300, 0.285), (0.318, 0.300), (0.318, 0.316), (0.300, 0.331), (0.300, 0.595), (0.318, 0.610), (0.318, 0.626), (0.300, 0.641),
             (0.300, 0.880), (0.308, 0.895), (0.308, 0.920), (0.290, 0.920), (0.280, 0.900), (0.0, 0.900)]
        s.lathe(p, (0, 0, 0), m, segs=16)
        s.cyl(0.036, 0.030, (0.17, 0.05, 0.912), "cast", segs=8)
        s.cyl(0.022, 0.026, (-0.19, -0.04, 0.910), "cast", segs=8)
        out[tag] = o
    s.begin("pump")                                                                # motor, pump and gauges on a skid
    for y in (-0.22, 0.22):
        s.hbeam((-0.60, y, 0.05), (0.60, y, 0.05), 0.08, 0.10, "fuel_rust", t=0.012)
    s.box((1.10, 0.50, 0.018), (0, 0, 0.108), "tread", bevel=0.002)
    s.lathe([(0.0, -0.28), (0.15, -0.28), (0.175, -0.25), (0.175, 0.19), (0.15, 0.22), (0.0, 0.22)], (-0.26, 0, 0.32), "pipe", rot=(0, PI / 2, 0), segs=16)
    for k in range(10):
        a = 2 * PI * k / 10
        s.box((0.38, 0.012, 0.030), (-0.28, 0.182 * math.cos(a), 0.32 + 0.182 * math.sin(a)), "pipe", rot=(a + PI / 2, 0, 0), bevel=0)
    s.box((0.34, 0.30, 0.05), (-0.28, 0, 0.14), "cast", bevel=0.005)
    s.cyl(0.035, 0.22, (0.06, 0, 0.32), "bright", rot=(0, PI / 2, 0), segs=10)
    s.lathe([(0.0, -0.10), (0.16, -0.10), (0.19, -0.07), (0.19, 0.07), (0.16, 0.10), (0.0, 0.10)], (0.27, 0, 0.32), "cast", rot=(0, PI / 2, 0), segs=18)
    for k in range(8):
        a = 2 * PI * k / 8
        s.rivet((0.37, 0.15 * math.cos(a), 0.32 + 0.15 * math.sin(a)), (1, 0, 0), 0.018, "bright", high=0.9)
    s.tube([(0.27, 0, 0.48), (0.27, 0, 0.92), (0.27, 0.06, 0.98), (0.27, 0.34, 0.98), (0.27, 0.40, 0.92), (0.27, 0.40, 0.05)], 0.045, "pipe", segs=10)
    for z in (0.56, 0.84):
        s.lathe([(0.046, -0.018), (0.080, -0.018), (0.080, 0.018), (0.046, 0.018)], (0.27, 0, z), "cast", segs=12)
    s.cyl(0.014, 0.14, (0.18, 0, 0.70), "bright", rot=(0, PI / 2, 0), segs=6)                                # hand wheel
    s.tube([(0.10, 0.105 * math.cos(k * PI / 7), 0.70 + 0.105 * math.sin(k * PI / 7)) for k in range(14)], 0.012, "valve_red", segs=6, closed=True)
    for k in range(3):
        s.beam((0.10, 0, 0.70), (0.10, 0.10 * math.cos(k * 2.094), 0.70 + 0.10 * math.sin(k * 2.094)), 0.016, 0.010, "valve_red", bevel=0)
    s.cyl(0.016, 0.10, (0.27, 0.18, 1.05), "bright", segs=6)
    for x, y, z in ((0.27, 0.18, 1.15), (0.27, 0.32, 1.10)):
        s.cyl(0.062, 0.040, (x, y, z), "cast", rot=(0, PI / 2, 0), segs=14, bevel=0.004)
        for sx in (1, -1):
            s.cyl(0.052, 0.004, (x + sx * 0.021, y, z), "dial", rot=(0, PI / 2, 0), segs=14)
            s.beam((x + sx * 0.025, y, z), (x + sx * 0.025, y + 0.03, z + 0.028), 0.007, 0.002, "valve_red", bevel=0)
    s.cyl(0.014, 0.08, (0.27, 0.32, 1.02), "bright", segs=6)
    s.begin("run")                                                                 # 1 m of pipe along X on a saddle
    s.cyl(0.045, 1.0, (0, 0, 0.075), "pipe", rot=(0, PI / 2, 0), segs=10)
    s.lathe([(0.046, -0.02), (0.075, -0.02), (0.075, 0.02), (0.046, 0.02)], (-0.485, 0, 0.075), "cast", rot=(0, PI / 2, 0), segs=12)
    s.lathe([(0.046, -0.02), (0.075, -0.02), (0.075, 0.02), (0.046, 0.02)], (0.48, 0, 0.075), "cast", rot=(0, PI / 2, 0), segs=12)
    s.box((0.10, 0.20, 0.035), (0.1, 0, 0.018), "mine_wood_dark", bevel=0.005)
    s.lathe([(0.046, -0.015), (0.056, -0.015), (0.056, 0.015), (0.046, 0.015)], (0.1, 0, 0.075), "mine_iron", rot=(0, PI / 2, 0), segs=10)
    s.begin("riser")                                                               # fuel line and loose hoses on the tall scaffold
    s.density = 0.8
    for y, r, m in ((-0.10, 0.045, "pipe"), (0.04, 0.032, "fuel_rust")):
        s.tube([(0.0, y, 0.0), (0.0, y, 7.55), (0.05, y, 7.68), (0.16, y, 7.74), (0.50, y, 7.74)], r, m, segs=9)
        for z in (0.30, 2.40, 4.95, 7.45):
            s.lathe([(r + 0.001, -0.025), (r + 0.018, -0.025), (r + 0.018, 0.025), (r + 0.001, 0.025)], (0, y, z), "cast", segs=9)
    s.tube([(0.50, -0.10, 7.74), (0.72, -0.10, 7.70), (0.86, -0.08, 7.40), (0.88, -0.04, 6.70), (0.82, 0.0, 6.10), (0.70, 0.02, 5.75), (0.60, 0.02, 5.70)], 0.050, "hose", segs=9, smooth_path=2)
    s.tube([(0.50, 0.04, 7.74), (0.64, 0.05, 7.68), (0.72, 0.10, 7.30), (0.70, 0.14, 6.80), (0.62, 0.16, 6.45)], 0.034, "hose", segs=8, smooth_path=2)
    s.lathe([(0.0, -0.10), (0.052, -0.10), (0.066, -0.08), (0.066, 0.04), (0.052, 0.06)], (0.55, 0.02, 5.70), "bright", rot=(0, PI / 2, 0), segs=10)
    s.lathe([(0.0, -0.08), (0.040, -0.08), (0.050, -0.06), (0.050, 0.03)], (0.61, 0.16, 6.42), "bright", segs=10)
    s.density = 1.0
    return out


def floor(s):
    """Broken old concrete, 2 m squares that lie on the rock floor"""
    s.density = 0.55
    for tag, seed in (("slab_a", 1), ("slab_b", 2)):
        s.begin(tag)
        cut = [(-0.985, -0.985), (0.985, -0.985), (0.985, 0.985), (-0.985, 0.985)]
        n = 0.12 + 0.08 * seed                                                     # one broken corner
        cut = [(-0.985 + n, -0.985), (0.985, -0.985), (0.985, 0.985 - n * 0.4), (0.985 - n * 1.3, 0.985), (-0.985, 0.985), (-0.985, -0.985 + n * 0.8)]
        skin(s, [[(x, y, -0.03) for x, y in cut], [(x, y, 0.022) for x, y in cut], [(x * 0.988, y * 0.988, 0.034) for x, y in cut]], "slab")
    s.begin("edge")                                                                # rim strip with the warning paint, 2 m along X
    s.density = 0.7
    skin(s, [[(x, y, z) for x, y in ((-0.99 * k, -0.20 * k), (0.99 * k, -0.20 * k), (0.99 * k, 0.20 * k), (-0.99 * k, 0.20 * k))] for z, k in ((-0.03, 1.0), (0.026, 1.0), (0.038, 0.97))], "hazard")
    s.density = 1.0


def main():
    _, q = road.args()
    style("burnt", like="steel_dark", a="#55504B", b="#3B3531", under="#8E877F", rust=0.5, wear=0.6, dust=0.0)
    style("hazard", like="paint_yellow", a="#B58C2A", b="#8E6C20", under="#746E66", wear=0.95, rough=0.75, rust=0.2, dust=0.5)
    s = Parts("Mine_Silo", 9)
    pad(s)
    scaffold(s)
    org = stores(s)
    floor(s)
    stripes(0.36)
    chequer("tread", 0.07)
    txt = text_png("silo", [("FIRLATMA RAMPASI", 0.50, 0.62), ("YAKLAŞMA", 0.34, 0.20)], (1024, 512))
    yak = text_png("fuel", [("YAKIT", 0.52, 0.62), ("ATEŞLE YAKLAŞMA", 0.17, 0.20)], (1024, 512))
    o = s.tags["pad"][2]
    p = Paint("pad_concrete", o)
    for at, u, nrm in (((2.46, 1.62, 0.26), (0, 1, 0), (1, 0, 0)), ((-2.72, -0.35, 0.28), (0, -1, 0), (-1, 0, 0)), ((1.35, 3.06, 0.28), (-1, 0, 0), (0, 1, 0))):
        p.decal(txt, at, u, (0, 0, 1), (1.70, 0.85), nrm, "#A33322", worn=0.6, depth=0.06)
    streak = p.ramp(p.noise(5.0, 5.0, (1, 1, 0.10)), 0.50, 0.66)                     # rain and rust run down the sides
    p.put(p.mul(streak, p.ramp(p.z, -0.65, 0.75), 0.62), lin("#4B382B"), 0.85)
    p.put(p.mul(p.ramp(p.m("ADD", p.z, p.m("MULTIPLY", p.noise(3.0, 4.0), 0.5)), 0.10, -0.35), 0.75), lin("#2F2A24"), 0.75)
    for m in ("tread", "burnt", "pad_concrete"):                                   # scorched round the stools
        p = Paint(m, o)
        d = None
        for x, y in STOOLS:
            dx, dy = p.m("SUBTRACT", p.x, x), p.m("SUBTRACT", p.y, y)
            e = p.m("POWER", p.m("ADD", p.mul(dx, dx), p.mul(dy, dy)), 0.5)
            d = e if d is None else p.m("MINIMUM", d, e)
        p.put(p.mul(p.ramp(p.m("ADD", d, p.m("MULTIPLY", p.noise(3.5, 6.0), 0.9)), 1.75, 0.75), p.m("GREATER_THAN", p.z, 0.7), 0.85), lin("#191513"), 0.85)
    p = Paint("fuel_yellow", org["drum_y"])
    p.decal(yak, (0, -0.30, 0.46), (1, 0, 0), (0, 0, 1), (0.42, 0.21), (0, -1, 0), "#241E1A", worn=0.35, depth=0.12)
    p.decal(yak, (0, 0.30, 0.46), (-1, 0, 0), (0, 0, 1), (0.42, 0.21), (0, 1, 0), "#241E1A", worn=0.35, depth=0.12)
    p = Paint("slab", (0, 0, 0))                                                   # oil and damp
    p.put(p.mul(p.ramp(p.noise(1.3, 4.0), 0.56, 0.66), 0.7), lin("#2A2521"), 0.45)
    crack = p.ramp(p.absv(p.m("SUBTRACT", p.noise(1.7, 5.0), 0.5)), 0.012, 0.0)
    p.relief(crack, 0.010)
    p.put(p.mul(crack, 0.8), lin("#1E1B18"), 0.95)
    s.bake(int(2048 * q), 24 if q == 1 else 8)

    n = "SM_Rocket_LaunchPad"
    s.solid(n, (PX, PY, 0.095), (5.20, 4.10, 1.53))
    s.solid(n, (PX, PY, 0.095), (4.60, 4.62, 1.53))
    s.solid(n, (PX, PY, 0.91), (4.20, 3.75, 0.14))
    for x, y in STOOLS:
        s.solid(n, (x, y, 1.20), (0.80, 0.80, 0.44))
    s.export(n, [("pad", None)], cam=(1.0, -0.9, 0.5), shots=[("close", (1, -0.6, 0.35), (1.6, 0.2, 0.4), 1.4)])

    n = "SM_RocketMineSilo_Workshop"
    items, own, lamps = [], [], []
    for cx, cy, yaw, lv in ((-5.6, -4.4, 0.72, 2), (-5.4, 4.6, -0.78, 3)):
        base = T((cx, cy, 0)) @ R(yaw)
        for k in range(lv):
            items += [("level", base @ T((0, 0, k * PITCH)) @ R(0 if k % 2 == 0 else 0)), ("guard", base @ T((0, 0, (k + 1) * PITCH)))]
            s.solid(n, base @ Vector((0, 0, (k + 1) * PITCH - 0.03)), (2.65, 1.80, 0.08), yaw)
        for sx in (1, -1):
            for sy in (1, -1):
                items.append(("stub", base @ T((sx * 1.2, sy * 0.85, lv * PITCH))))
                s.solid(n, base @ Vector((sx * 1.2, sy * 0.85, (lv * PITCH + 0.9) / 2)), (0.17, 0.17, lv * PITCH + 0.9), yaw)
        lean = math.atan2(0.24, lv * PITCH)
        for k in range(lv):
            items.append(("ladder", base @ T((0.70, 1.20, 0)) @ R(lean, "X") @ T((0, 0, k * PITCH))))
        items.append(("ladder", base @ T((0.70, 1.20, 0)) @ R(lean, "X") @ T((0, 0, lv * PITCH - PITCH + 0.638))))
        s.solid(n, base @ Vector((0.70, 1.06, lv * PITCH / 2)), (0.56, 0.16, lv * PITCH), yaw)
        arm = base @ T((1.2, 0.85 if lv == 3 else -0.85, PITCH - 0.36))
        items.append(("bracket", arm))
        lamps.append(arm @ T((0.34, 0, -0.02)))
    items.append(("riser", T((-5.4, 4.6, 0)) @ R(-0.78) @ T((1.32, -0.30, 0.0))))
    s.solid(n, T((-5.4, 4.6, 0)) @ R(-0.78) @ Vector((1.32, -0.33, 3.8)), (0.12, 0.26, 7.6), -0.78)
    items += [("lamp", m) for m in lamps]
    for tag, x, y, a in (("drum_y", 4.8, -4.8, 0.5), ("drum_r", 5.5, -4.3, 1.1), ("drum_r", -6.4, 1.4, 2.4)):
        items.append((tag, T((x, y, 0)) @ R(a)))
        s.solid(n, (x, y, 0.46), (0.56, 0.56, 0.92), a)
    items.append(("pump", T((3.75, -4.75, 0)) @ R(0.10)))
    s.solid(n, (3.75, -4.75, 0.50), (1.20, 0.56, 1.00), 0.10)
    a, b = Vector((3.95, -4.27, 0)), Vector((1.95, -2.36, 0))                       # fuel line to the pad
    d = (b - a).normalized()
    for k in range(3):
        items.append(("run", T(a + d * (0.45 + 0.93 * k)) @ R(math.atan2(d.y, d.x))))
    for i in range(4):                                                             # concrete round the pad, 8 x 8 m
        for j in range(4):
            x, y = PX - 3 + 2 * i, PY - 3 + 2 * j
            if 1 <= i <= 2 and 1 <= j <= 2:
                continue
            items.append(("slab_a" if (i + j) % 2 else "slab_b", T((x, y, 0.004 * rnd(i, j))) @ R(PI / 2 * int(4 * rnd(i, j, 2))) @ R(0.012 * (rnd(j, i) - 0.5), "X")))
    for k in range(4):
        for i in range(4):
            if k == 0 and i in (1, 2):                                             # the way in from the tunnel stays open for the rails
                continue
            items.append(("edge", T((PX, PY, 0)) @ R(k * PI / 2) @ T((4.20, -3 + 2 * i, 0)) @ R(PI / 2)))
    own = []
    for sy in (1, -1):                                                             # rails from the tunnel to the pad
        for k in range(3):
            own.append(("rail", T((5.90 + 3.0 * k + (0.0 if sy > 0 else 0.0), sy * 0.52, 0.0)) @ R(0 if k % 2 else PI)))
    for k in range(10):
        own.append(("tie_a" if k % 2 else "tie_b", T((4.75 + 0.98 * k, 0.02 * (rnd(k) - 0.5), 0)) @ R(0.05 * (rnd(k, 3) - 0.5) + (PI if rnd(k, 5) > 0.5 else 0))))
    s.solid(n, (9.4, 0.52, 0.16), (10.2, 0.08, 0.10))
    s.solid(n, (9.4, -0.52, 0.16), (10.2, 0.08, 0.10))
    s.solid(n, (9.4, 0, 0.055), (10.2, 1.50, 0.11))
    own.append(("cart", T((7.0, -3.2, 0)) @ R(0.22)))
    s.solid(n, (7.0, -3.2, 0.50), (1.75, 1.02, 1.0), 0.22)
    own += [("crate_a", T((6.2, 3.4, 0)) @ R(0.25)), ("crate_b", T((6.05, 3.4, 0.845)) @ R(-0.15) @ Matrix.Diagonal((0.85, 0.85, 0.85, 1))), ("crate_a", T((-2.6, 6.2, 0)) @ R(0.40))]
    s.solid(n, (6.2, 3.4, 0.42), (0.86, 0.86, 0.84), 0.25)
    s.solid(n, (6.05, 3.4, 1.14), (0.60, 0.60, 0.60), -0.15)
    s.solid(n, (-2.6, 6.2, 0.42), (0.86, 0.86, 0.84), 0.40)
    posts = []
    for x in (10.3, 13.8):                                                         # the old lanterns hung in the air: now they have posts
        for sy in (1, -1):
            m = T((x, sy * 2.41, 0)) @ R(-sy * PI / 2)
            own.append(("lantern", m))
            posts.append(m)
            s.solid(n, (x, sy * 2.41, 1.25), (0.20, 0.20, 2.50))
    cold = json.load(open(os.path.join(WORK, "Mine_Timber.json")))

    def lights(bm, uv, first):
        def build(t):
            glow = [(m @ T((0, 0, 0)), ((0.050, -0.264), (0.063, -0.235), (0.064, -0.170), (0.046, -0.125))) for m in lamps] + \
                   [(m @ T((0.46, 0, 0)), ((0.066, 1.936), (0.076, 1.98), (0.078, 2.10), (0.060, 2.170))) for m in posts]
            for m, prof in glow:
                rows = [[t.verts.new(m @ Vector((r * math.cos(2 * PI * k / 10), r * math.sin(2 * PI * k / 10), z))) for k in range(10)] for r, z in prof]
                for a, b in zip(rows, rows[1:]):
                    for k in range(10):
                        t.faces.new((a[k], a[(k + 1) % 10], b[(k + 1) % 10], b[k]))
        tint(bm, uv, build, first)
        return ["M_Dorm_LampGlow"]
    s.export(n, items, also=(cold, own), extra=lights, cam=(1.0, -1.0, 0.9),
             shots=[("stores", (1, 0.8, 0.5), (4.6, -4.4, 0.6), 1.9), ("scaf", (1, -0.5, 0.15), (-5.2, 4.4, 3.0), 4.2), ("floor", (0.3, -1, 0.8), (1.0, -2.6, 0.2), 3.0)])
    write_boxes(s)


if __name__ == "__main__":
    main()
