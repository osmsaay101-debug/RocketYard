"""
Machines of the mine (G-37).
  machine   T_Mine_Machine: winch gantry, pulley wheel, cable, floor hatch and the shoring the players build in the shaft (post, beam, brace, lamp)
  cage      T_Mine_Cage: the lift cage with wire mesh, plank sides, corrugated back and roof

Sizes, floor height, hatch opening, button panel and hook stay where MineElevator.cpp expects them.
  blender --background --factory-startup --python Tools/Blender/build_mine_g37_machine.py -- [machine cage] [q=0.5]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_mine_g37_common import *  # noqa: E402,F403
from build_mine_g37_common import road, write_boxes  # noqa: E402

T, R = Matrix.Translation, lambda a, ax="Z": Matrix.Rotation(a, 4, ax)
style("gear_teal", like="paint_blue", a="#2F7F7C", b="#235F5E", under="#7F7166", wear=0.75, rough=0.6, rust=0.6, dust=0.3)
style("hazard", like="paint_yellow", a="#CFA02C", b="#A87F22", under="#6A5244", wear=0.7, rough=0.6, rust=0.55, dust=0.2)
style("cast", like="iron_cast", a="#46413E", b="#352F2C", under="#8B857F", wear=0.7, rust=0.45, dust=0.2)
style("bright", like="steel", a="#9A9894", b="#78736D", rough=0.32, rust=0.2, metal=0.9, dust=0.0)
style("cable", like="steel_dark", a="#57534E", b="#3F3B37", under="#99948C", wear=0.7, rough=0.45, rust=0.35, dust=0.0)
style("tread", like="steel_rusty", a="#63584F", b="#6B4B36", under="#A39D95", rust=0.5, wear=0.7, dust=0.4)
style("lamp_iron", like="steel_dark", a="#4A4744", b="#353230", under="#8A8279", rust=0.6, wear=0.6, dust=0.0)
style("side_plank", like="mine_wood", a="#86653F", b="#5A4129", under="#B08E62", wear=0.65, dust=0.5)
style("sheet", like="tin", a="#848784", b="#6C675F", rust=0.8, dust=0.3)


def stripes(pitch=0.16):
    """Black warning stripes on everything painted `hazard`"""
    p = Paint("hazard", (0, 0, 0))
    f = p.m("FRACT", p.m("DIVIDE", p.m("ADD", p.m("ADD", p.x, p.y), p.z), pitch))
    worn = p.ramp(p.noise(26.0, 6.0), 0.36, 0.46)
    p.put(p.mul(p.m("GREATER_THAN", f, 0.5), worn), lin("#1E1B19"), 0.7)


def chequer(style_, pitch=0.055):
    """Raised lozenges of a tread plate, worn bright on top"""
    p = Paint(style_, (0, 0, 0))
    a, b = p.m("DIVIDE", p.x, pitch), p.m("DIVIDE", p.y, pitch)
    fa, fb = p.m("SUBTRACT", p.m("FRACT", a), 0.5), p.m("SUBTRACT", p.m("FRACT", b), 0.5)
    odd = p.m("GREATER_THAN", p.m("FRACT", p.m("MULTIPLY", p.m("ADD", p.m("FLOOR", a), p.m("FLOOR", b)), 0.5)), 0.25)
    u, v = p.m("ADD", fa, fb), p.m("SUBTRACT", fa, fb)
    el = lambda q, r: p.ramp(p.m("ADD", p.m("POWER", p.absv(p.m("DIVIDE", q, 0.62)), 2.0), p.m("POWER", p.absv(p.m("DIVIDE", r, 0.20)), 2.0)), 1.0, 0.55)
    m = p.m("ADD", p.mul(odd, el(u, v)), p.mul(p.m("SUBTRACT", 1.0, odd), el(v, u)))
    p.relief(m, -0.004)
    p.put(p.mul(m, 0.45), lin("#A39A90"), 0.42)


def bulb_lamp(s, z):
    """A caged mine lamp hanging from z = 0 of its piece down to z - 0.34"""
    s.tube([(0.024 * math.cos(a * PI / 4), 0, z - 0.024 + 0.024 * math.sin(a * PI / 4)) for a in range(8)], 0.006, "lamp_iron", segs=4, closed=True)
    s.cyl(0.013, 0.04, (0, 0, z - 0.062), "lamp_iron", segs=6)
    s.lathe([(0.0, -0.075), (0.036, -0.080), (0.050, -0.100), (0.112, -0.134), (0.118, -0.146), (0.108, -0.146), (0.050, -0.112)], (0, 0, z), "lamp_iron", segs=14)
    s.lathe([(0.055, -0.262), (0.094, -0.268), (0.096, -0.290), (0.070, -0.318), (0.030, -0.338), (0.0, -0.340)], (0, 0, z), "lamp_iron", segs=14)
    for k in range(6):
        a = k * PI / 3
        c, n = math.cos(a), math.sin(a)
        s.tube([(0.092 * c, 0.092 * n, z - 0.142), (0.099 * c, 0.099 * n, z - 0.205), (0.090 * c, 0.090 * n, z - 0.270)], 0.0045, "lamp_iron", segs=4)


def glass(z, at=(0, 0)):
    def f(bm, uv, first):
        def build(t):
            rows = []
            for r, h in ((0.050, -0.264), (0.063, -0.235), (0.064, -0.170), (0.046, -0.125)):
                rows.append([t.verts.new((at[0] + r * math.cos(2 * PI * k / 10), at[1] + r * math.sin(2 * PI * k / 10), z + h)) for k in range(10)])
            for a, b in zip(rows, rows[1:]):
                for k in range(10):
                    t.faces.new((a[k], a[(k + 1) % 10], b[(k + 1) % 10], b[k]))
        tint(bm, uv, build, first)
        return ["M_Dorm_LampGlow"]
    return f


# -- winch, hatch, shoring -------------------------------------------------------------------------------------------
def side_frame(s):
    """One A-frame on y = 0, feet at x = +-1.2"""
    s.begin("side")
    s.timber((-1.40, 0, 0.12), (1.40, 0, 0.12), 0.26, 0.24, "mine_wood_dark", n=6, rough=0.010, c=0.02)
    for sx in (1, -1):
        s.timber((sx * 1.215, 0, 0.16), (sx * 0.19, 0, 2.40), 0.24, 0.24, "mine_wood", up=(0, 1, 0), n=6, rough=0.010, c=0.02)
        lean = sx * -0.4292
        s.box((0.34, 0.30, 0.22), (sx * 1.20, 0, 0.23), "mine_iron", bevel=0.012)                           # iron shoe
        for sy in (1, -1):
            for x in (-0.11, 0.11):
                s.rivet((sx * 1.20 + x, sy * 0.150, 0.25), (0, sy, 0), 0.022, "cast", high=0.8)
            s.prism([(-0.15, -0.05), (0.15, -0.05), (0.11, 0.24), (-0.11, 0.24)], 0.014, "mine_iron", (sx * 1.09, sy * 0.127, 0.40), rot=(PI / 2, 0, 0), bevel=0.003)
        s.box((0.262, 0.262, 0.06), (sx * 0.62, 0, 1.46), "mine_iron", rot=(0, lean, 0), bevel=0.004)
    s.timber((-0.62, 0, 1.28), (0.62, 0, 1.28), 0.16, 0.20, "mine_wood_dark", n=3, rough=0.008, c=0.02)       # collar tie
    s.box((0.60, 0.32, 0.07), (0, 0, 2.18), "cast", bevel=0.010)                                             # bearing block
    s.loft([[(x, y, 2.21) for x, y in ((-0.20, -0.13), (0.20, -0.13), (0.20, 0.13), (-0.20, 0.13))], [(x, y, 2.36) for x, y in ((-0.18, -0.13), (0.18, -0.13), (0.18, 0.13), (-0.18, 0.13))],
            [(x, y, 2.48) for x, y in ((-0.11, -0.12), (0.11, -0.12), (0.11, 0.12), (-0.11, 0.12))], [(x, y, 2.53) for x, y in ((-0.05, -0.11), (0.05, -0.11), (0.05, 0.11), (-0.05, 0.11))]], "cast", smooth=False)
    for sx in (1, -1):
        for y in (-0.09, 0.09):
            s.rivet((sx * 0.25, y, 2.215), (0, 0, 1), 0.026, "bright", high=0.9)
    s.cyl(0.020, 0.05, (0, 0, 2.545), "bright", segs=6)                                                      # grease cup


def winch(s):
    side_frame(s)
    s.begin("top")
    s.cyl(0.085, 3.94, (0, 0, 2.35), "bright", rot=(PI / 2, 0, 0), segs=14, bevel=0.012)
    for sy in (1, -1):
        s.lathe([(0.086, 0), (0.135, 0), (0.135, 0.05), (0.086, 0.05)], (0, sy * 1.46 - 0.025, 2.35), "cast", rot=(-PI / 2, 0, 0), segs=14)
    for sx in (1, -1):
        s.timber((sx * 0.35, -1.85, 2.13), (sx * 0.35, 1.85, 2.13), 0.21, 0.21, "mine_wood_dark", n=8, rough=0.010, c=0.02)
        for y in (-1.15, 1.15):
            s.box((0.232, 0.07, 0.232), (sx * 0.35, y, 2.13), "mine_iron", bevel=0.004)
    s.box((0.014, 1.24, 0.17), (0.462, 0, 2.13), "hazard", bevel=0.003)
    for y in (-0.56, 0.56):
        s.rivet((0.469, y, 2.13), (1, 0, 0), 0.016, "bright")
    s.begin("drum")                                                                # the counterweight barrel in its cradle
    prof = [(0.0, -0.600), (0.385, -0.600), (0.395, -0.628), (0.418, -0.628), (0.420, -0.600), (0.415, -0.22), (0.432, -0.20), (0.432, -0.18), (0.415, -0.16), (0.415, 0.16), (0.432, 0.18), (0.432, 0.20), (0.415, 0.22),
            (0.420, 0.600), (0.418, 0.628), (0.395, 0.628), (0.385, 0.600), (0.0, 0.600)]
    s.lathe(prof, (-1.05, 0, 0.78), "gear_teal", rot=(PI / 2, 0, 0), segs=22)
    for y in (-0.42, 0.42):                                                        # iron straps and saddles
        s.lathe([(0.420, -0.030), (0.428, -0.030), (0.428, 0.030), (0.420, 0.030)], (-1.05, y, 0.78), "mine_iron", rot=(PI / 2, 0, 0), segs=22)
        s.box((0.10, 0.030, 0.06), (-1.05, y, 1.222), "mine_iron", bevel=0.006)
        s.rivet((-1.05, y, 1.252), (0, 0, 1), 0.02, "bright", high=1.0)
        s.prism([(-0.36, -0.16), (0.36, -0.16), (0.36, 0.16)] + [(0.40 * math.sin(a), 0.42 - 0.43 * math.cos(a)) for a in (0.75, 0.45, 0.15, -0.15, -0.45, -0.75)] + [(-0.36, 0.16)], 0.16, "mine_wood", (-1.05, y, 0.34),
                rot=(PI / 2, 0, 0), bevel=0.008)
    s.timber((-1.05, -1.64, 0.11), (-1.05, 1.64, 0.11), 0.24, 0.20, "mine_wood_dark", n=6, rough=0.010, c=0.02)
    s.cyl(0.035, 0.03, (-1.05 + 0.2, 0.612, 0.92), "bright", rot=(PI / 2, 0, 0), segs=8)
    s.begin("pulley")                                                              # turns round Y; one red spoke shows it turning
    s.lathe([(0.60, -0.115), (0.625, -0.105), (0.625, -0.080), (0.560, -0.028), (0.545, 0.0), (0.560, 0.028), (0.625, 0.080), (0.625, 0.105), (0.60, 0.115), (0.520, 0.075), (0.505, 0.0), (0.520, -0.075), (0.60, -0.115)],
            (0, 0, 0), "cast", rot=(PI / 2, 0, 0), segs=32)
    s.lathe([(0.088, -0.20), (0.150, -0.20), (0.165, -0.18), (0.165, 0.18), (0.150, 0.20), (0.088, 0.20)], (0, 0, 0), "cast", rot=(PI / 2, 0, 0), segs=16)
    for k in range(6):
        a = k * PI / 3
        u = Vector((math.cos(a), 0, math.sin(a)))
        s.beam(u * 0.15, u * 0.52, 0.10, 0.045, "hazard" if k % 2 else "gear_red", up=(0, 1, 0), bevel=0.010)
        s.rivet(u * 0.115 + Vector((0, -0.20, 0)), (0, -1, 0), 0.02, "bright", high=0.8)
    n = 26                                                                         # toothed wheel on the side of the motor
    ring = []
    for k in range(n):
        for da, r in ((-0.30, 0.625), (-0.16, 0.705), (0.16, 0.705), (0.30, 0.625)):
            a = 2 * PI * (k + da) / n
            ring.append((r * math.cos(a), r * math.sin(a)))
    t = bmesh.new()
    rows = []
    for y in (-0.030, 0.030):
        rows.append([t.verts.new((x, y, z)) for x, z in ring])
    inner = [[t.verts.new((0.50 * x / math.hypot(x, z), y, 0.50 * z / math.hypot(x, z))) for x, z in ring] for y in (-0.030, 0.030)]
    m = len(ring)
    for k in range(m):
        j = (k + 1) % m
        for q in ((rows[0][k], rows[0][j], rows[1][j], rows[1][k]), (rows[0][k], rows[0][j], inner[0][j], inner[0][k]), (rows[1][k], rows[1][j], inner[1][j], inner[1][k]), (inner[0][k], inner[0][j], inner[1][j], inner[1][k])):
            t.faces.new(q)
    s.add(t, "mine_iron", (0, 0.30, 0))
    for k in range(6):
        a = (k + 0.5) * PI / 3
        u = Vector((math.cos(a), 0, math.sin(a)))
        s.beam(u * 0.10 + Vector((0, 0.30, 0)), u * 0.52 + Vector((0, 0.30, 0)), 0.09, 0.040, "mine_iron", up=(0, 1, 0), bevel=0.006)
    s.cyl(0.13, 0.12, (0, 0.28, 0), "cast", rot=(PI / 2, 0, 0), segs=14, bevel=0.01)
    s.begin("cable")                                                               # six strands, one metre, stretched by the code
    s.loft([[((0.036 + 0.009 * math.cos(6 * a)) * math.cos(a + tw), (0.036 + 0.009 * math.cos(6 * a)) * math.sin(a + tw), -z) for a in [2 * PI * k / 18 for k in range(18)]] for z, tw in ((0.0, 0.0), (0.25, 0.5), (0.5, 1.0), (0.75, 1.5), (1.0, 2.0))], "cable")


def hatch(s):
    s.begin("hatch")
    c = 0.72
    s.box((1.30, 1.30, 0.030), (c, 0, 0.066), "tread", bevel=0.004)
    for sy in (1, -1):
        s.box((1.43, 0.085, 0.085), (c, sy * 0.675, 0.048), "hazard", bevel=0.008)
    for x in (0.05, 1.39):
        s.box((0.085, 1.26, 0.085), (x, 0, 0.048), "hazard", bevel=0.008)
    for y in (-0.36, 0.0, 0.36):
        s.box((1.24, 0.05, 0.05), (c, y, 0.028), "mine_iron", bevel=0.004)                                  # ribs, seen when it stands open
    for sy in (1, -1):                                                             # hinges
        s.cyl(0.026, 0.20, (0.022, sy * 0.48, 0.098), "cast", rot=(PI / 2, 0, 0), segs=10)
        s.box((0.26, 0.13, 0.012), (0.17, sy * 0.48, 0.096), "mine_iron", bevel=0.002)
        for x in (0.11, 0.24):
            s.rivet((x, sy * 0.48, 0.102), (0, 0, 1), 0.018, "bright")
    s.box((0.22, 0.26, 0.010), (1.14, 0, 0.083), "cast", bevel=0.002)                                        # ring in its plate
    s.tube([(1.14 + 0.065 * math.cos(k * PI / 5), 0.065 * math.sin(k * PI / 5), 0.098) for k in range(10)], 0.011, "bright", segs=5, closed=True)
    s.box((0.05, 0.07, 0.030), (1.205, 0, 0.098), "cast", bevel=0.005)
    s.box((0.10, 0.05, 0.045), (1.33, 0.45, 0.105), "bright", bevel=0.006)                                   # bolt


def shoring(s):
    s.begin("post")
    s.density = 1.2
    s.timber((0, 0, -1.04), (0, 0, 1.04), 0.18, 0.18, "mine_wood", up=(1, 0, 0), n=4, rough=0.008, c=0.015)
    s.box((0.26, 0.26, 0.09), (0, 0, -0.992), "mine_wood_dark", bevel=0.010)
    for z, h in ((0.92, 0.08), (0.0, 0.06)):
        s.box((0.205, 0.205, h), (0, 0, z), "mine_iron", bevel=0.004)
        for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
            s.rivet(Vector(v) * 0.1025 + Vector((0, 0, z)), v, 0.015, segs=5)
    s.begin("beam")
    s.timber((-1.03, 0, 0), (1.03, 0, 0), 0.18, 0.195, "mine_wood", n=4, rough=0.008, c=0.015)
    for sx in (1, -1):
        s.timber((sx * 0.895, 0, -0.475), (sx * 0.505, 0, -0.085), 0.12, 0.12, "mine_wood_dark", up=(0, 1, 0), n=2, rough=0.005, c=0.012)
        s.box((0.06, 0.188, 0.205), (sx * 0.52, 0, 0), "mine_iron", bevel=0.003)
        s.box((0.12, 0.10, 0.010), (sx * 0.66, 0, -0.165), "mine_iron", rot=(0, sx * PI / 4, 0), bevel=0.0)
    s.begin("brace")
    s.hbeam((-0.335, 0, -0.335), (0.335, 0, 0.335), 0.15, 0.12, "cast", t=0.016, up=(0, 1, 0))
    s.box((0.06, 0.178, 0.24), (-0.34, 0, -0.34), "mine_iron", bevel=0.006)
    s.box((0.24, 0.178, 0.06), (0.34, 0, 0.34), "mine_iron", bevel=0.006)
    for a, b in ((-0.42, -0.30), (0.30, 0.42)):
        for k in (a, b):
            if k < 0:
                for y in (-0.05, 0.05):
                    s.rivet((-0.31, y, k + 0.01), (1, 0, 0), 0.015, "bright")
            else:
                for y in (-0.05, 0.05):
                    s.rivet((k, y, 0.31), (0, 0, -1), 0.015, "bright")
    s.begin("lamp")
    s.density = 1.5
    bulb_lamp(s, 0.0)


def tilted(s, mesh, c, size, pitch):
    """A collision box tipped round Y (Blender radians): the file keeps yaw, pitch, roll in degrees, Unreal axes"""
    s.boxes.setdefault(mesh, []).append([round(c[0] * 100, 1), round(-c[1] * 100, 1), round(c[2] * 100, 1), *[round(x * 100, 1) for x in size], 0.0, round(-math.degrees(pitch), 2), 0.0])


def machine(q):
    s = Parts("Mine_Machine", 7)
    style("gear_red", like="paint_red", a="#A03A2A", b="#7B2C20", wear=0.7, rust=0.5)
    winch(s)
    hatch(s)
    shoring(s)
    stripes()
    chequer("tread")
    n = "SM_MineWinch_Frame"
    for y in (1.75, -1.75):
        s.solid(n, (0, y, 0.12), (2.8, 0.26, 0.24))
        for sx in (1, -1):
            tilted(s, n, (sx * 0.70, y, 1.25), (0.24, 0.24, 2.46), sx * -0.4292)
        s.solid(n, (0, y, 2.35), (0.50, 0.32, 0.40))
    for sx in (1, -1):
        s.solid(n, (sx * 0.35, 0, 2.15), (0.22, 3.7, 0.22))
    s.solid(n, (-1.05, 0, 0.78), (0.70, 1.26, 0.84))
    s.solid("SM_MineWinch_Pulley", (0, 0, 0), (0.9, 0.7, 0.9))
    s.solid("SM_MineWinch_Cable", (0, 0, -0.5), (0.08, 0.08, 1.0))
    s.solid("SM_MineElevator_FloorHatch", (0.72, 0, 0.056), (1.44, 1.44, 0.112))
    s.solid("SM_MineTimber_Post", (0, 0, 0), (0.20, 0.20, 2.08))
    s.solid("SM_MineTimber_Beam", (0, 0, 0), (2.06, 0.18, 0.20))
    for sx in (1, -1):
        tilted(s, "SM_MineTimber_Beam", (sx * 0.70, 0, -0.28), (0.56, 0.12, 0.12), sx * PI / 4)
    tilted(s, "SM_MineTimber_MetalBrace", (0, 0, 0), (0.95, 0.15, 0.12), -PI / 4)
    s.solid("SM_MineTimber_Lamp", (0, 0, -0.17), (0.20, 0.20, 0.34))
    s.bake(int(2048 * q), 24 if q == 1 else 8)
    s.export(n, [("side", T((0, 1.75, 0))), ("side", T((0, -1.75, 0)) @ R(PI)), ("top", None), ("drum", None)])
    s.export("SM_MineWinch_Pulley", [("pulley", None)])
    s.export("SM_MineWinch_Cable", [("cable", None)], show=False)
    s.export("SM_MineElevator_FloorHatch", [("hatch", None)])
    s.export("SM_MineTimber_Post", [("post", None)])
    s.export("SM_MineTimber_Beam", [("beam", None)])
    s.export("SM_MineTimber_MetalBrace", [("brace", None)])
    s.export("SM_MineTimber_Lamp", [("lamp", None)], extra=glass(0.0))
    write_boxes(s)


# -- lift cage -------------------------------------------------------------------------------------------------------
W, TOP = 1.17, 2.52                                                                # middle of the corner posts, middle of the roof frame


def cage(q):
    txt = text_png("lift", [("MADEN ASANSÖRÜ", 0.62, 0.5)], (1024, 128), 1.05)
    s = Parts("Mine_Cage", 11)
    o = s.begin("cage")
    for sx in (1, -1):
        for sy in (1, -1):
            x, y = sx * W, sy * W
            s.box((0.012, 0.11, 2.42), (x + sx * 0.050, y, 1.31), "rust_frame", bevel=0.002)                # corner posts of rolled angle
            s.box((0.11, 0.012, 2.42), (x, y + sy * 0.050, 1.31), "rust_frame", bevel=0.002)
            s.box((0.07, 0.07, 2.38), (x, y, 1.31), "rust_frame", bevel=0.004)
            for z0, up in ((0.10, 1), (2.60, -1)):                                  # painted corner irons with bolts
                tri = [(0.095, 0.0), (0.095, up * 0.26), (0.03, up * 0.26), (-0.17, up * 0.06), (-0.17, 0.0)]
                for ax in (0, 1):
                    sa, sb = (sx, sy) if ax == 0 else (sy, sx)
                    pts = [(sa * u, v) for u, v in tri]
                    rot = (PI / 2, 0, 0) if ax == 0 else (PI / 2, 0, PI / 2)
                    loc = (x, sy * (W + 0.064), z0) if ax == 0 else (sx * (W + 0.064), y, z0)
                    s.prism(pts, 0.012, "gear_teal", loc, rot=rot, bevel=0.002)
                    for u, v in ((0.045, 0.045), (0.045, 0.20), (-0.11, 0.032)):
                        p = (x + sa * u, sy * (W + 0.070), z0 + up * v) if ax == 0 else (sx * (W + 0.070), y + sa * u, z0 + up * v)
                        s.rivet(p, (0, sy, 0) if ax == 0 else (sx, 0, 0), 0.020, "bright", high=0.8)
    for z, h in ((0.145, 0.15), (TOP, 0.13)):                                      # channel frames below and above
        for k in (1, -1):
            s.hbeam((-W + 0.04, k * (W - 0.005), z), (W - 0.04, k * (W - 0.005), z), 0.085, h, "rust_frame", t=0.014)
            s.hbeam((k * (W - 0.005), -W + 0.04, z), (k * (W - 0.005), W - 0.04, z), 0.085, h, "rust_frame", t=0.014)
    for k in (1, -1):                                                              # floor: tread plates round the hatch
        s.box((2.28, 0.46, 0.020), (0, k * 0.91, 0.230), "tread", bevel=0.003)
        s.box((0.46, 1.36, 0.020), (k * 0.91, 0, 0.230), "tread", bevel=0.003)
        s.box((1.42, 0.045, 0.13), (0, k * 0.700, 0.160), "rust_frame", bevel=0.004)
        s.box((0.045, 1.38, 0.13), (k * 0.700, 0, 0.160), "rust_frame", bevel=0.004)
        for x in (-1.0, -0.5, 0.0, 0.5, 1.0):
            s.rivet((x, k * 1.08, 0.240), (0, 0, 1), 0.016, "bright", high=0.35)
    for k in (1, -1):                                                              # sides: planks below, mesh above
        y = k * 1.115
        for i in range(5):
            s.box((2.20, 0.026, 0.182), (0, y + s.u(-0.003, 0.003), 0.335 + 0.188 * i), "side_plank", rot=(0, s.u(-0.003, 0.003), 0), bevel=0.005, warp=0.003, cuts=2)
        for z in (0.26, 1.235, 2.43):
            s.box((2.24, 0.050, 0.055), (0, k * 1.105, z), "rust_frame", bevel=0.004)
        for x in (-0.38, 0.38):
            s.box((0.055, 0.016, 2.16), (x, k * 1.092, 1.34), "rust_frame", bevel=0.003)
            s.box((0.055, 0.016, 2.16), (x, k * 1.142, 1.34), "rust_frame", bevel=0.003)
            for z in (0.34, 0.72, 1.10):
                s.rivet((x, k * 1.150, z), (0, k, 0), 0.016, "bright")
                s.rivet((x, k * 1.084, z), (0, -k, 0), 0.016, "bright")
        s.tube([(-0.92, k * 1.08, 1.06), (-0.92, k * 1.00, 1.08), (-0.86, k * 0.985, 1.08), (0.86, k * 0.985, 1.08), (0.92, k * 1.00, 1.08), (0.92, k * 1.08, 1.06)], 0.019, "bright", segs=8)      # hand rail
        s.box((0.60, 0.012, 0.36), (0.72 * k, k * 1.136, 0.62), "patch", rot=(0, 0.05, 0), bevel=0.002)      # a patch of tin
        for dx in (-0.26, 0.26):
            for dz in (-0.14, 0.14):
                s.rivet((0.72 * k + dx, k * 1.142, 0.62 + dz), (0, k, 0), 0.012, "bright")
    s.sheet((2.22, 1.02), (-1.115, 0, 0.745), "sheet", rot=(PI / 2, 0, PI / 2), pitch=0.085, amp=0.011, rows=2, per=5)                     # back: corrugated sheet, mesh above
    for z in (0.26, 1.265, 2.43):
        s.box((0.050, 2.24, 0.060), (-1.100, 0, z), "rust_frame", bevel=0.004)
    for y in (-0.42, 0.42):
        s.box((0.026, 0.060, 2.16), (-1.098, y, 1.34), "rust_frame", bevel=0.003)
    s.box((0.020, 0.80, 1.24), (-1.086, 0, 1.10), "panel", bevel=0.003)                                      # plate that carries the buttons
    for y in (-0.36, 0.36):
        for z in (0.54, 1.10, 1.66):
            s.rivet((-1.076, y, z), (1, 0, 0), 0.016, "bright")
    s.box((0.088, 0.34, 0.54), (-1.034, 0, 1.17), "gear_teal", bevel=0.012)                                  # button box, its face at x = -0.99
    s.box((0.012, 0.29, 0.40), (-0.987, 0, 1.155), "cast", bevel=0.003)
    for y in (-0.145, 0.145):
        for z in (0.945, 1.395):
            s.rivet((-0.990, y, z), (1, 0, 0), 0.011, "bright")
    s.tube([(-1.04, 0.09, 1.44), (-1.04, 0.09, 2.33), (-1.00, 0.09, 2.40), (-0.42, 0.04, 2.40), (-0.35, 0.0, 2.40)], 0.014, "cast", segs=6)         # cable pipe to the lamp
    s.tube([(-1.04, -0.09, 0.90), (-1.04, -0.09, 0.56), (-1.04, -0.15, 0.50), (-1.04, -0.60, 0.50), (-1.04, -0.66, 0.44), (-1.04, -0.66, 0.25)], 0.014, "cast", segs=6)
    for z in (1.75, 2.15):
        s.box((0.016, 0.07, 0.026), (-1.052, 0.09, z), "bright", bevel=0.002)
    for i in range(3):                                                             # roof: corrugated sheets on three bars
        s.sheet((0.82, 2.36), (-0.78 + 0.78 * i, 0, 2.602 + 0.006 * (i % 2)), "sheet", pitch=0.085, amp=0.010, rows=2, per=5, rot=(0, 0, 0))
        s.box((0.05, 2.24, 0.05), (-0.78 + 0.78 * i, 0, 2.565), "rust_frame", bevel=0.004)
    with s.at((-0.35, 0, 2.415)):
        bulb_lamp(s, 0.0)
    s.box((0.10, 2.20, 0.17), (W + 0.02, 0, TOP), "cast", bevel=0.005)                                       # name board over the entrance
    s.box((0.010, 1.30, 0.15), (W + 0.076, 0, TOP), "sign_plate", bevel=0.002)
    for k in (1, -1):
        s.box((0.016, 0.085, 1.05), (W + 0.063, k * W, 0.98), "hazard", bevel=0.002)
        s.box((0.012, 0.34, 0.12), (W + 0.078, k * 0.86, TOP), "hazard", bevel=0.002)
    eye = Vector((0, 0, 3.36))
    for sx in (1, -1):                                                             # four ropes to the hook block
        for sy in (1, -1):
            c = Vector((sx * 1.10, sy * 1.10, 2.66))
            s.cyl(0.045, 0.030, c + Vector((0, 0, -0.03)), "bright", segs=8)
            s.tube([c + Vector((sx * 0.04 * math.cos(a), sy * 0.04 * math.cos(a), 0.03 + 0.045 * math.sin(a))) for a in [k * PI / 4 for k in range(8)]], 0.012, "cast", segs=5, closed=True)
            d = (eye - c).normalized()
            a, b = c + d * 0.07, eye - d * 0.07
            s.tube([a, b], 0.015, "cable", segs=6)
            s.cyl(0.026, 0.16, a + d * 0.12, "cast", rot=Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4(), segs=7)
    s.box((0.18, 0.09, 0.17), (0, 0, 3.37), "gear_teal", bevel=0.020)
    s.cyl(0.030, 0.14, (0, 0, 3.37), "bright", rot=(PI / 2, 0, 0), segs=8)
    s.tube([(0.065 * math.cos(a), 0, 3.505 + 0.070 * math.sin(a)) for a in [k * PI / 5 for k in range(10)]], 0.020, "cast", segs=6, closed=True)
    stripes()
    chequer("tread")
    p = Paint("sign_plate", o)
    p.decal(txt, (W + 0.081, 0, TOP), (0, 1, 0), (0, 0, 1), (1.12, 0.14), (1, 0, 0), "#E0D6BF", worn=0.25, depth=0.03)
    n = "SM_MineElevator_Cage"
    for k in (1, -1):
        s.solid(n, (0, k * 0.93, 0.165), (2.36, 0.50, 0.15))
        s.solid(n, (k * 0.93, 0, 0.165), (0.50, 1.36, 0.15))
        s.solid(n, (0, k * 1.11, 1.36), (2.30, 0.06, 2.24))
        s.solid(n, (W, k * W, 1.35), (0.12, 0.13, 2.45))
    s.solid(n, (-1.09, 0, 1.36), (0.08, 2.24, 2.24))
    s.solid(n, (0, 0, 2.54), (2.44, 2.44, 0.14))
    s.bake(int(2048 * q), 24 if q == 1 else 8)

    def more(bm, uv, first):
        glass(2.415, (-0.35, 0))(bm, uv, first)
        e = 1 / 0.6
        for k in (1, -1):
            y = k * 1.116
            for x0, x1 in ((-1.12, -0.38), (-0.38, 0.38), (0.38, 1.12)):
                quad(bm, uv, [(x0, y, 1.26), (x1, y, 1.26), (x1, y, 2.41), (x0, y, 2.41)], [(x0 * e, 1.26 * e), (x1 * e, 1.26 * e), (x1 * e, 2.41 * e), (x0 * e, 2.41 * e)], first + 1)
        for y0, y1 in ((-1.12, -0.42), (-0.42, 0.42), (0.42, 1.12)):
            z0 = 1.71 if abs(y0) < 0.5 and y1 < 0.5 and y0 > -0.5 else 1.29
            quad(bm, uv, [(-1.10, y0, z0), (-1.10, y1, z0), (-1.10, y1, 2.41), (-1.10, y0, 2.41)], [(y0 * e, z0 * e), (y1 * e, z0 * e), (y1 * e, 2.41 * e), (y0 * e, 2.41 * e)], first + 1)
        return ["M_Dorm_LampGlow", "M_Road_ChainLink"]
    s.export(n, [("cage", None)], extra=more, cam=(1.35, -1.0, 0.35), shots=[("in", (1.0, -0.25, 0.10), (-0.9, 0, 1.4), 0.75), ("back", (-1.2, 0.8, 0.5), (0, 0, 1.6), 1.3)])
    write_boxes(s)


style("rust_frame", like="steel_rusty", a="#6A4536", b="#7C4A30", under="#8E8780", rust=0.7, wear=0.6, dust=0.3, edge=0.008)
style("patch", like="tin", a="#7E8180", b="#6A665F", rust=0.75, dust=0.2)
style("panel", like="steel_paint", a="#5F6A64", b="#49534E", rust=0.75, wear=0.8)
style("sign_plate", like="paint_blue", a="#274F4E", b="#1D3D3D", under="#7F7166", wear=0.55, rust=0.5, dust=0.0)

if __name__ == "__main__":
    which, q_ = road.args()
    for f in (machine, cage):
        if not which or f.__name__ in which:
            f(q_)
