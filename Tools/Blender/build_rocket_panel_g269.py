"""
G-269: the panel beside the rocket, new and in detail: SM_RocketPanel (one set of textures, T_RocketPanel, and the slot of the lamps that always burn)
and SM_RocketPanel_Lens, the lit glass that ARocketSiteBase puts over a dark one. Nobody uses the panel, it only shows: a sheet cut like the rocket
with a lamp for each of the twelve parts, where that part sits, and eight lamps for the chairs that are tied down.

  blender -b --factory-startup -P build_rocket_panel_g269.py -- [q=0.25] [pics=<folder>] [work=<folder>]

Metres; built with x to the right, y away from the one who looks at it, z up. In Unreal its front looks along +X, the origin on the floor under its middle.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_rocket_delivery_g216 as g216  # noqa: E402
from build_rocket_delivery_g216 import ART, PI, Q, RUST, STEEL, TAU, Detail, Matrix, Part, Vector, axes, bpy, kit, math, noise, picture, rk, road, see, style, write  # noqa: E402

road.OUT = os.path.join(ART, "Rocket", "Panel")
kit.TEX = road.TEX = os.path.join(road.OUT, "Textures")
os.makedirs(kit.TEX, exist_ok=True)
rk._YOUNG += ("pn_",)
style("pn_dark", like="steel_dark", a="#2C2F31", b="#1F2122", under="#6A6C6D", rust=0.25, rough=0.62)
style("pn_paper", kind="plain", a="#CDBF9C", b="#AD9C74", under="#E0D5BA", wear=0.2, rough=0.95, grime=0.5)
style("pn_bake", kind="plain", a="#241C18", b="#191310", under="#5B4636", wear=0.35, rough=0.32, bump=0.05)
style("pn_cream", like="paint_white", a="#B9AE93", b="#938768", under="#6E6259", wear=0.9, rust=0.40, rough=0.66, streaks=0.8)

S8, C8 = math.sin(0.12), math.cos(0.12)
BACK = axes((1, 0, 0), (0, S8, C8), (0, -C8, S8))                                  # the upright board: x right, y up, z towards the one who looks
FOOT = Vector((0, 0.165, 1.03))                                                    # its lower edge
DV = Vector((0, 0.535, 0.153)).normalized()
DESK = axes((1, 0, 0), DV, Vector((1, 0, 0)).cross(DV))                            # the sloping desk
TOP = Vector((0, -0.1375, 0.9365))                                                    # its middle
# where each part's lamp sits on the board, 1..12, from the middle of the sheet
PARTS = ((-0.150, -0.262), (0.0, -0.150), (0.0, -0.058), (-0.048, 0.030), (0.0, 0.300), (0.048, 0.030), (0.048, 0.195), (-0.048, 0.195), (-0.152, -0.020), (0.0, -0.262),
         (0.0, 0.112), (0.152, -0.020))
SHEET = Vector((0, 0.475, 0.034))                                                  # the middle of that sheet on the board
CHAIRS = [(-0.150 + 0.050 * k, 0.062) for k in range(8)]
SOCKET = 0.0165
LENSES = []


def frame_and_desk(a):
    # legs and rails of angle iron, on plates that are bolted to the floor
    for sx in (-1, 1):
        for y, h in ((-0.33, 0.83), (0.33, 1.80)):
            x = sx * 0.90
            a.angle((x, y, 0.0), (x, y, h), 0.052, "rail", (-sx, 0, 0), (0, 1 if y < 0 else -1, 0), 0.007)
            a.box((0.13, 0.13, 0.010), (x - sx * 0.02, y, 0.005), RUST, bevel=0.002)
            for dx, dy in ((-0.045, -0.045), (0.045, 0.045), (-0.045, 0.045)):
                a.bolt((x - sx * 0.02 + dx, y + dy, 0.011), r=0.010)
        for z in (0.17, 0.80):
            a.angle((sx * 0.90, -0.33, z), (sx * 0.90, 0.33, z), 0.045, "rail", (0, 0, -1), (-sx, 0, 0), 0.006)
        a.beam((sx * 0.905, -0.30, 0.22), (sx * 0.905, 0.31, 0.74), 0.030, 0.006, "tin_dead", up=(1, 0, 0), bevel=0)
        for y, z in ((-0.30, 0.22), (0.31, 0.74), (0.0, 0.475)):
            a.bolt((sx * 0.912, y, z), normal=(sx, 0, 0), r=0.011)
        a.weld([(sx * 0.875, -0.325, 0.795), (sx * 0.875, -0.27, 0.795)], 0.007)
    for y in (-0.33, 0.33):
        for z in (0.17, 0.80):
            a.angle((-0.90, y, z), (0.90, y, z), 0.045, "rail", (0, 0, -1), (0, 1 if y < 0 else -1, 0), 0.006)
    for k in range(4):                                                             # the shelf
        a.box((1.80, 0.158, 0.026), (0.004 * (-1) ** k, -0.245 + 0.163 * k, 0.186 + 0.002 * (k % 2)), ("wood_dark", "wood_grey", "wood_weathered", "wood_dark")[k], bevel=0.004)
        for x in (-0.84, 0.0, 0.84):
            for d in (-0.045, 0.045):
                a.nail((x, -0.245 + 0.163 * k + d, 0.201))
    # the desk: a box of sheet with a sloping top
    side = [(-0.405, 0.735), (0.33, 0.735), (0.33, 1.005), (0.13, 1.005), (-0.405, 0.852)]
    for sx in (-1, 1):
        a.prism(side, 0.008, "ship_green", loc=(sx * 0.93 + 0.004, 0, 0), rot=axes((0, 1, 0), (0, 0, 1), (1, 0, 0)))
        for y, z in ((-0.36, 0.77), (-0.36, 0.835), (-0.1, 0.77), (0.15, 0.77), (0.30, 0.77), (0.30, 0.97), (0.14, 0.97), (-0.1, 0.905)):
            a.stud((sx * 0.938, y, z), (sx, 0, 0), 0.010)
    a.box((1.86, 0.008, 0.120), (0, -0.402, 0.793), "ship_green", bevel=0.002)
    a.box((1.86, 0.70, 0.008), (0, -0.04, 0.738), "tin_dead", bevel=0)
    a.box((1.86, 0.21, 0.008), (0, 0.225, 1.003), "ship_green", bevel=0.002)
    with a.at(TOP, DESK):
        a.box((1.87, 0.565, 0.010), (0, 0, -0.007), "ship_green", bevel=0.002)
        a.box((1.88, 0.030, 0.022), (0, -0.283, -0.002), STEEL, bevel=0.005)        # the worn edge the hands lean on
    for k in range(17):                                                            # yellow bars on the front
        x = -0.86 + k * 0.1075
        a.prism([(x - 0.052, 0.735), (x - 0.004, 0.735), (x + 0.052, 0.850), (x + 0.004, 0.850)], 0.0014, "sign_yellow", loc=(0, -0.4061, 0), rot=axes((1, 0, 0), (0, 0, 1), (0, -1, 0)))
    for x in (-0.88, -0.44, 0.0, 0.44, 0.88):
        for z in (0.745, 0.842):
            a.stud((x, -0.4075, z), (0, -1, 0), 0.010)
    # the upright board
    with a.at(FOOT, BACK):
        a.box((1.84, 0.80, 0.022), (0, 0.41, -0.012), "ply", bevel=0.003)
        for x in (-0.905, 0.905):
            a.box((0.045, 0.86, 0.034), (x, 0.41, 0.0), "rail", bevel=0.002)
            for y in (0.06, 0.23, 0.41, 0.59, 0.76):
                a.stud((x, y, 0.017), (0, 0, 1), 0.011)
        a.box((1.86, 0.040, 0.034), (0, 0.822, 0.0), "rail", bevel=0.002)
        a.box((1.84, 0.80, 0.004), (0, 0.41, -0.026), "tin_roof", bevel=0)
    for sx in (-1, 1):
        a.beam((sx * 0.87, 0.31, 1.76), (sx * 0.87, 0.255, 1.80), 0.045, 0.012, RUST, up=(1, 0, 0), bevel=0)
        a.beam((sx * 0.50, 0.33, 0.82), (sx * 0.50, 0.29, 1.75), 0.05, 0.03, "wood_dark", up=(0, 1, 0), bevel=0.003)


def socket(a, x, y, z, r=SOCKET, dark="tk_glass"):
    a.lathe([(r * 1.62, 0.0), (r * 1.62, 0.006), (r * 1.25, 0.011), (r * 1.08, 0.011)], (x, y, z), "brass", segs=12)
    a.lathe([(r * 1.08, 0.006), (r * 0.98, 0.013), (r * 0.62, 0.021), (0, 0.024)], (x, y, z), dark, segs=12)


def rocket_board(a):
    """The middle: the rocket cut out of white sheet, a dark lamp for every part, and the row for the chairs"""
    with a.at(FOOT, BACK):
        a.box((0.545, 0.800, 0.008), (0, 0.405, 0.004), "ship_navy", bevel=0.002)
        for x in (-0.258, 0.258):
            for y in (0.02, 0.21, 0.40, 0.59, 0.785):
                a.stud((x, y, 0.008), (0, 0, 1), 0.009)
        a.strap([(-0.272, 0.128, 0.008), (0.272, 0.128, 0.008)], [(0, 0, 1)] * 2, 0.020, STEEL, 0.09, 1, r=0.006, th=0.003, deep=0.0)
        with a.at(SHEET):
            half = [(0.0, 0.372), (0.030, 0.345), (0.060, 0.295), (0.084, 0.235), (0.098, 0.165), (0.102, 0.08), (0.102, -0.180), (0.085, -0.205), (0.060, -0.210)]
            hull = [(-x, y) for x, y in half[1:]][::-1] + half
            a.prism(hull, 0.006, "ship_white", loc=(0, 0, -0.018))
            for s in (-1, 1):
                a.prism([(s * x, y) for x, y in ((0.110, -0.110), (0.110, -0.215), (0.205, -0.330), (0.205, -0.255), (0.165, -0.165))][::s], 0.005, "ship_red", loc=(0, 0, -0.018))
                tank = [(s * (0.152 + 0.032 * math.cos(t)), (0.050 if 0 < t < PI else -0.085) + 0.032 * math.sin(t)) for t in [k * TAU / 12 + 0.01 for k in range(12)]]
                a.prism(tank[::s], 0.005, "sign_yellow", loc=(0, 0, -0.018))
                a.box((0.022, 0.014, 0.004), (s * 0.112, 0.03, -0.0175), RUST, bevel=0)
                a.box((0.022, 0.014, 0.004), (s * 0.112, -0.07, -0.0175), RUST, bevel=0)
            a.prism([(-0.045, -0.214), (-0.075, -0.312), (0.075, -0.312), (0.045, -0.214)], 0.005, "tin_dead", loc=(0, 0, -0.018))
            for y in (0.235, 0.155, 0.070, -0.010, -0.105, -0.180):                 # seams and rivets of the plates
                w = 0.084 if y > 0.2 else 0.097
                a.box((2 * w, 0.0035, 0.003), (0, y, -0.0135), RUST, bevel=0)
                for x in (-0.86, -0.43, 0.43, 0.86):
                    a.stud((x * w, y + 0.009, -0.0142), (0, 0, 1), 0.0045)
            a.tube([(0.0, 0.372, -0.016), (0.0, 0.405, -0.012)], 0.003, STEEL, segs=4)
            for i, (x, y) in enumerate(PARTS):
                z = -0.0145 if i not in (0, 8, 11, 9) else -0.0155
                socket(a, x, y, z)
                LENSES.append(("part", FOOT + BACK.to_3x3() @ (SHEET + Vector((x, y, z)))))
        for x, y in CHAIRS:
            socket(a, x, y, 0.008, SOCKET * 0.85)
            LENSES.append(("chair", FOOT + BACK.to_3x3() @ Vector((x, y, 0.008))))
        with a.at((-0.217, 0.058, 0.012)):                                         # a chair bent from wire says what the row is
            for p in ([(-0.016, 0.040), (-0.016, -0.028)], [(-0.016, 0.0), (0.018, 0.0), (0.018, -0.028)]):
                a.tube([(x, y, 0) for x, y in p], 0.0032, "brass", segs=5)


def tube_set(a):
    """Left: an old television as a scope, with its knobs"""
    with a.at(FOOT, BACK):
        with a.at((-0.585, 0.500, 0.0)):
            a.box((0.53, 0.46, 0.13), (0, 0, 0.055), "pn_cream", bevel=0.014)
            a.box((0.40, 0.355, 0.012), (-0.045, 0.018, 0.122), "pn_dark", bevel=0.004)
            a.shell(lambda u, v: ((u - 0.5) * 0.355 - 0.045, (v - 0.5) * 0.305 + 0.018, 0.126 + 0.020 * (1 - (2 * u - 1) ** 2) * (1 - (2 * v - 1) ** 2)), 8, 7, 0.003, "dv_screen", smooth=True)
            for x, y, w, h in ((-0.045, 0.185, 0.40, 0.024), (-0.045, -0.149, 0.40, 0.024), (-0.235, 0.018, 0.024, 0.355), (0.145, 0.018, 0.024, 0.355)):
                a.box((w, h, 0.024), (x, y, 0.130), "pn_bake", bevel=0.005)
            for k, (y, r, t) in enumerate(((0.135, 0.030, 0.7), (0.050, 0.030, 2.4), (-0.025, 0.020, 1.5), (-0.080, 0.020, 0.2))):
                a.lathe([(r * 1.15, 0.0), (r * 1.1, 0.006), (r, 0.008), (r * 0.88, 0.030), (r * 0.7, 0.034), (0, 0.034)], (0.208, y, 0.120), "pn_bake", segs=14)
                a.box((r * 0.9, 0.004, 0.003), (0.208 + 0.42 * r * math.cos(t), y + 0.42 * r * math.sin(t), 0.1555), "pn_paper", rot=(0, 0, t), bevel=0)
                for j in range(7):
                    b = -0.6 + j * 0.72
                    a.box((0.007, 0.0022, 0.0012), (0.208 + r * 1.33 * math.cos(b), y + r * 1.33 * math.sin(b), 0.1206), "pn_dark", rot=(0, 0, b), bevel=0)
            for k in range(6):                                                     # the slots in front of its loudspeaker
                a.box((0.30, 0.006, 0.004), (-0.05, -0.178 - 0.0085 * k, 0.1205), "pn_dark", bevel=0)
            a.strap([(-0.21, 0.232, 0.02), (-0.21, 0.236, 0.10), (-0.21, 0.234, 0.12)], [(0, 1, 0)] * 3, 0.026, RUST, 0.05, 1, r=0.006, th=0.004)
            a.strap([(0.17, 0.232, 0.02), (0.17, 0.236, 0.10), (0.17, 0.234, 0.12)], [(0, 1, 0)] * 3, 0.026, RUST, 0.05, 1, r=0.006, th=0.004)
            for s in (-1, 1):                                                      # rabbit ears
                a.tube([(-0.03 + s * 0.012, 0.23, 0.055), (-0.03 + s * 0.15, 0.40, 0.045 - 0.01 * s)], 0.0028, STEEL, segs=5)
                a.sphere(0.006, (-0.03 + s * 0.15, 0.40, 0.045 - 0.01 * s), STEEL, u=6, v=4)
            a.cyl(0.026, 0.020, (-0.03, 0.238, 0.055), "pn_bake", rot=(PI / 2, 0, 0), segs=12)
        # under it a strip of switches, each with a small lamp
        a.box((0.53, 0.165, 0.010), (-0.585, 0.155, 0.005), "tin_old", bevel=0.003)
        for x in (-0.835, -0.335):
            for y in (0.09, 0.22):
                a.stud((x, y, 0.010), (0, 0, 1), 0.008)
        for k in range(6):
            x = -0.80 + 0.086 * k
            a.toggle(x, 0.125, k in (0, 1, 4))
            with a.at((0, 0, 0.0)):
                a.wrap((x, 0.195, 0.012), (0, 0, 1), 0.010, 0.010, "brass")
                a.sphere(0.0098, (x, 0.195, 0.014), ("tk_red", "tk_green", "tk_glass", "tk_green", "tk_red", "tk_glass")[k], u=8, v=5)
            a.box((0.052, 0.013, 0.0015), (x, 0.090, 0.0107), "pn_paper", rot=(0, 0, 0.03 * (-1) ** k), bevel=0)


def gauges(a):
    """Right: dials that never matched, breakers, a knife switch"""
    I3 = Matrix.Identity(3)
    with a.at(FOOT, BACK):
        a.box((0.56, 0.52, 0.008), (0.590, 0.545, 0.004), "tin_old", bevel=0.003)
        a.box((0.27, 0.225, 0.006), (0.460, 0.680, 0.010), "ship_red", rot=(0, 0, 0.02), bevel=0.002)
        for x in (0.325, 0.855):
            for y in (0.31, 0.47, 0.63, 0.785):
                a.stud((x, y, 0.008), (0, 0, 1), 0.009)
        for x, y, r, h, m in ((0.455, 0.680, 0.090, 2.1, "brass"), (0.690, 0.700, 0.070, 0.8, RUST), (0.812, 0.725, 0.036, 1.7, "brass"), (0.812, 0.632, 0.036, 0.4, "brass"),
                              (0.400, 0.490, 0.052, 2.8, RUST), (0.535, 0.495, 0.052, 1.1, "pn_dark"), (0.690, 0.510, 0.078, 1.9, "pn_cream")):
            a.gauge((x, y, 0.040), I3, r, h, m)
            a.cyl(r * 0.80, 0.034, (x, y, 0.020), "pn_dark", segs=14)
            for k in range(13):                                                    # fine marks
                t = math.radians(-30 + k * 20)
                a.box((r * 0.10, r * 0.022, 0.0012), (x + r * 0.80 * math.cos(t), y + r * 0.80 * math.sin(t), 0.0480), "pn_dark", rot=(0, 0, t), bevel=0)
        for k in range(3):                                                         # an old meter with drums
            a.box((0.030, 0.040, 0.010), (0.352 + 0.034 * k, 0.375, 0.014), "pn_paper", bevel=0.002)
            a.box((0.006, 0.026, 0.002), (0.352 + 0.034 * k, 0.375, 0.0195), "pn_dark", rot=(0, 0, 0.0), bevel=0)
        a.box((0.120, 0.060, 0.012), (0.386, 0.375, 0.008), "pn_bake", bevel=0.003)
        for k in range(5):                                                         # breakers
            x = 0.500 + 0.056 * k
            a.box((0.046, 0.105, 0.046), (x, 0.365, 0.026), "pn_bake", bevel=0.004)
            on = k != 3
            a.box((0.017, 0.040, 0.034), (x, 0.375 if on else 0.350, 0.056), ("sign_yellow", "tk_red")[k == 3], rot=(-0.4 if on else 0.4, 0, 0), bevel=0.003)
        a.beam((0.478, 0.300, 0.030), (0.746, 0.300, 0.030), 0.016, 0.006, "brass", up=(0, 0, 1), bevel=0)
        # the knife switch: open, its handle down
        with a.at((0.595, 0.155, 0.0)):
            a.box((0.50, 0.185, 0.020), (0, 0, 0.010), "wood_dark", bevel=0.004)
            for x in (-0.215, 0.215):
                for y in (-0.065, 0.065):
                    a.stud((x, y, 0.020), (0, 0, 1), 0.008)
            for y in (-0.045, 0.0, 0.045):
                for x in (-0.09, 0.09):
                    a.box((0.024, 0.018, 0.034), (x, y, 0.036), "brass", bevel=0.002)
                    a.stud((x + math.copysign(0.032, x), y, 0.021), (0, 0, 1), 0.009, "brass")
                a.beam((-0.09, y, 0.047), (0.065, y, 0.150), 0.009, 0.013, "copper_old", up=(0, 0, 1), bevel=0)
            a.beam((0.062, -0.060, 0.148), (0.062, 0.060, 0.148), 0.018, 0.018, "pn_bake", up=(0, 0, 1), bevel=0.002)
            a.tube([(0.062, 0, 0.150), (0.105, 0, 0.178)], 0.008, STEEL, segs=6)
            a.lathe([(0.010, 0), (0.016, 0.012), (0.016, 0.060), (0.010, 0.072), (0, 0.074)], (0.105, 0, 0.178), "tk_red", rot=Vector((0, 0, 1)).rotation_difference(Vector((0.84, 0, 0.55))).to_matrix(), segs=10)
            for k, m in enumerate(("cloth_red", "rubber", "cloth_red")):
                a.cable([(-0.125, -0.045 + 0.045 * k, 0.026), (-0.165, -0.045 + 0.045 * k, 0.040), (-0.225, -0.030 + 0.03 * k, 0.030), (-0.262, -0.02 + 0.02 * k, 0.006)], 0.0055, m, segs=5)


def desk_things(a):
    """What the hands of the old ones lay on: throttles, selectors, buttons under lids, the telephone, papers"""
    with a.at(TOP, DESK):
        # a plate for each of the three fields
        for x, w, m in ((-0.60, 0.58, "tin_old"), (0.0, 0.56, "pn_cream"), (0.60, 0.58, "tin_old")):
            a.box((w, 0.475, 0.006), (x, 0.0, 0.001), m, bevel=0.002)
            for sx in (-1, 1):
                for y in (-0.215, 0.0, 0.215):
                    a.stud((x + sx * (w / 2 - 0.018), y, 0.004), (0, 0, 1), 0.008)
        # middle: a quadrant with three throttles
        with a.at((0.0, 0.035, 0.004)):
            a.box((0.250, 0.300, 0.030), (0, 0, 0.012), "pn_dark", bevel=0.006)
            for k, (t, m) in enumerate(((-0.42, "tk_red"), (0.10, "pn_bake"), (0.38, "sign_yellow"))):
                x = -0.075 + 0.075 * k
                a.box((0.014, 0.245, 0.004), (x, 0, 0.0285), "soot", bevel=0)
                arc = [(0.0235 + x, 0.115 * math.sin(b), -0.045 + 0.115 * math.cos(b)) for b in [-0.75 + j * 0.25 for j in range(7)]]
                a.tube(arc, 0.0035, "brass", segs=4)
                d = Vector((0, math.sin(t), math.cos(t)))
                a.tube([Vector((x, 0, -0.02)) + d * 0.045, Vector((x, 0, -0.02)) + d * 0.165], 0.0065, STEEL, segs=7)
                a.lathe([(0.0, 0), (0.014, 0.004), (0.019, 0.016), (0.019, 0.030), (0.013, 0.042), (0, 0.045)], Vector((x, 0, -0.02)) + d * 0.160, m, rot=Vector((0, 0, 1)).rotation_difference(d).to_matrix(), segs=12)
            for j in range(9):
                a.box((0.012, 0.0025, 0.0015), (0.1105, -0.11 + 0.0275 * j, 0.0278), "pn_paper", bevel=0)
        for k in range(4):                                                         # two rows of keys beside it
            for s in (-1, 1):
                x, y = s * 0.190, -0.105 + 0.075 * k
                a.box((0.062, 0.052, 0.010), (x, y, 0.008), "pn_bake", bevel=0.003)
                a.box((0.044, 0.034, 0.014), (x, y, 0.017), (("pn_paper", "tk_glass", "tk_green", "pn_paper"), ("tk_red", "pn_paper", "pn_paper", "tk_glass"))[s > 0][k], bevel=0.0045)
        a.box((0.40, 0.045, 0.012), (0.0, -0.180, 0.008), "wood_dark", bevel=0.004)   # a rail for the pencil
        a.tube([(-0.14, -0.180, 0.019), (0.02, -0.176, 0.019)], 0.0042, "sign_yellow", segs=6)
        # left: selectors with marks, a key in its lock, buttons under a lid
        for k, (x, y, t) in enumerate(((-0.800, 0.115, 0.9), (-0.660, 0.115, 2.2), (-0.520, 0.115, 1.5), (-0.800, -0.045, 2.6), (-0.660, -0.045, 0.5))):
            for j in range(9):
                b = -0.5 + j * 0.52
                a.box((0.011, 0.0028, 0.0012), (x + 0.050 * math.cos(b), y + 0.050 * math.sin(b), 0.0047), "pn_dark", rot=(0, 0, b), bevel=0)
            a.lathe([(0.040, 0), (0.038, 0.005), (0.029, 0.008), (0.026, 0.026), (0.020, 0.030), (0, 0.030)], (x, y, 0.004), "pn_bake", segs=14)
            a.box((0.056, 0.011, 0.012), (x, y, 0.035), "pn_bake", rot=(0, 0, t), bevel=0.003)
            a.box((0.016, 0.003, 0.0015), (x + 0.019 * math.cos(t), y + 0.019 * math.sin(t), 0.0415), "pn_paper", rot=(0, 0, t), bevel=0)
        with a.at((-0.520, -0.045, 0.004)):
            a.lathe([(0.030, 0), (0.029, 0.005), (0.020, 0.010), (0, 0.010)], (0, 0, 0), "brass", segs=14)
            a.box((0.004, 0.020, 0.030), (0, 0, 0.022), STEEL, bevel=0)
            a.tube([(0.013 * math.cos(b), 0.0, 0.046 + 0.013 * math.sin(b)) for b in [j * TAU / 9 for j in range(9)]], 0.0025, STEEL, segs=4, closed=True)
            a.chain((0.0, -0.005, 0.034), (0.052, -0.030, 0.006), link=0.013, r=0.0014, seg=5)
        for k in range(4):
            a.box((0.070, 0.066, 0.012), (-0.800 + 0.090 * k, -0.160, 0.008), "pn_dark", bevel=0.002)
            a.lathe([(0.019, 0), (0.019, 0.013), (0.016, 0.016), (0, 0.017)], (-0.800 + 0.090 * k, -0.160, 0.012), ("tk_green", "pn_cream", "tk_glass", "pn_cream")[k], segs=12)
            if k in (0, 2):                                                        # a lid of wire
                for sx in (-1, 1):
                    a.tube([(-0.800 + 0.090 * k + sx * 0.030, -0.128, 0.014), (-0.800 + 0.090 * k + sx * 0.030, -0.140, 0.042), (-0.800 + 0.090 * k + sx * 0.030, -0.190, 0.040), (-0.800 + 0.090 * k + sx * 0.030, -0.193, 0.014)], 0.0026, STEEL, segs=4)
                a.tube([(-0.830 + 0.090 * k, -0.160, 0.042), (-0.770 + 0.090 * k, -0.160, 0.042)], 0.0026, STEEL, segs=4)
        # right: the telephone and a board with papers
        with a.at((0.455, 0.060, 0.006), (0, 0, -0.10)):
            a.box((0.185, 0.205, 0.040), (0, 0, 0.018), "pn_bake", bevel=0.012)
            a.box((0.150, 0.110, 0.030), (0, 0.040, 0.050), "pn_bake", bevel=0.010)
            a.lathe([(0.052, 0), (0.050, 0.006), (0.044, 0.008), (0.044, 0.006), (0, 0.006)], (0, -0.048, 0.038), "pn_cream", segs=18)
            for j in range(10):
                b = 0.3 + j * 0.52
                a.cyl(0.0072, 0.003, (0.034 * math.cos(b), -0.048 + 0.034 * math.sin(b), 0.0455), "pn_dark", segs=8)
            a.cyl(0.016, 0.006, (0, -0.048, 0.047), "brass", segs=10)
            for s in (-1, 1):
                a.box((0.018, 0.050, 0.024), (s * 0.055, 0.045, 0.075), "pn_bake", bevel=0.004)
                a.lathe([(0.020, -0.010), (0.034, -0.004), (0.034, 0.014), (0.022, 0.030), (0, 0.032)], (s * 0.108, 0.045, 0.080), "pn_bake", segs=14)
            a.tube([(-0.108, 0.045, 0.108), (-0.055, 0.045, 0.118), (0.055, 0.045, 0.118), (0.108, 0.045, 0.108)], 0.013, "pn_bake", segs=9, smooth_path=2)
            a.spring((-0.116, 0.045, 0.082), (-0.135, -0.110, 0.012), 0.009, 0.0026, 13, "rubber")
        with a.at((0.735, -0.010, 0.006), (0, 0, 0.10)):
            a.box((0.215, 0.300, 0.006), (0, 0, 0.003), "wood_pale", bevel=0.002)
            a.shell(lambda u, v: ((u - 0.5) * 0.190, (v - 0.5) * 0.255 - 0.010, 0.008 + 0.016 * max(0, u - 0.6) ** 2 * (1 - v) * 6), 5, 5, 0.0010, "pn_paper", smooth=True)
            for j in range(8):                                                     # lines, no words
                a.box((0.135 - 0.045 * (j % 3 == 2), 0.0028, 0.0006), (-0.018 - 0.022 * (j % 3 == 2), 0.075 - 0.022 * j, 0.0103), "pn_dark", bevel=0)
            a.box((0.090, 0.026, 0.010), (0, 0.140, 0.012), STEEL, bevel=0.003)
            a.tube([(-0.030, 0.150, 0.016), (-0.020, 0.170, 0.026), (0.020, 0.170, 0.026), (0.030, 0.150, 0.016)], 0.003, STEEL, segs=5)
        with a.at((0.455, -0.150, 0.006), (0, 0, 0.35)):
            a.lathe([(0, 0), (0.036, 0.0015), (0.039, 0.080), (0.036, 0.080), (0.033, 0.012), (0, 0.010)], (0, 0, 0), "enamel_white", segs=16)
            a.lathe([(0.0345, 0.055), (0, 0.055)], (0, 0, 0), "soot", segs=14)
            a.tube([(0.037, 0, 0.066), (0.062, 0, 0.060), (0.062, 0, 0.028), (0.037, 0, 0.022)], 0.0048, "enamel_white", segs=6, smooth_path=2)


def around(a):
    """Lamp, horn, beacon, headset, fuse box, pipes with a wheel, batteries, looms"""
    # the lamp on its bent pipe
    a.tube([(0.30, 0.29, 1.80), (0.30, 0.27, 2.02), (0.27, 0.18, 2.13), (0.20, 0.02, 2.13), (0.16, -0.06, 2.07)], 0.013, "tin_dead", segs=8, smooth_path=3)
    a.flange((0.30, 0.292, 1.81), (0, 0, 1), 0.038, bolts=4)
    d = Vector((-0.30, -0.35, -0.90)).normalized()
    q = Vector((0, 0, -1)).rotation_difference(d).to_matrix()
    with a.at((0.155, -0.075, 2.055), q):
        a.lathe([(0, 0.030), (0.026, 0.028), (0.030, -0.030), (0.055, -0.050), (0.110, -0.105), (0.114, -0.112), (0.107, -0.108), (0.050, -0.054), (0, -0.046)], (0, 0, 0), "ship_green", segs=20)
        for k in range(4):
            b = k * TAU / 4 + 0.3
            a.tube([(0.108 * math.cos(b), 0.108 * math.sin(b), -0.108), (0.060 * math.cos(b), 0.060 * math.sin(b), -0.150), (0, 0, -0.158)], 0.0028, STEEL, segs=4)
    a.cable([(0.31, 0.30, 1.72), (0.325, 0.30, 1.95), (0.30, 0.20, 2.155), (0.20, 0.03, 2.150), (0.16, -0.05, 2.10)], 0.0055, "rubber", 0.16, segs=5)
    # a horn and a caged lamp on the top rail
    with a.at((-0.72, 0.265, 1.935), axes((1, 0, 0), (0, S8, C8), (0, -C8, S8))):
        a.lathe([(0, -0.095), (0.036, -0.090), (0.040, -0.030), (0.022, -0.020), (0.026, 0.020), (0.052, 0.070), (0.098, 0.115), (0.104, 0.118), (0.095, 0.112), (0.045, 0.060), (0, 0.010)], (0, 0, 0), "pn_cream", segs=20)
        a.beam((0, -0.020, -0.045), (0, -0.115, -0.045), 0.040, 0.008, RUST, up=(0, 0, 1), bevel=0)
        for s in (-1, 1):
            a.bolt((s * 0.021, -0.040, -0.040), normal=(s, 0, 0), r=0.009)
        a.cable([(0, 0.020, -0.085), (0.05, -0.02, -0.105), (0.09, -0.12, -0.075), (0.10, -0.24, -0.06)], 0.005, "cloth_red", segs=5)
    a.lamp((0.74, 0.262, 1.868), (0, 0, 1))
    a.cable([(0.80, 0.262, 1.862), (0.86, 0.29, 1.84), (0.88, 0.315, 1.70), (0.86, 0.32, 1.40)], 0.006, "rubber", 0.2, segs=5)
    # right side: the fuse box, open
    with a.at((0.945, 0.02, 0.50), axes((0, 1, 0), (0, 0, 1), (1, 0, 0))):
        for x, y, w, h in ((-0.145, 0, 0.010, 0.36), (0.145, 0, 0.010, 0.36), (0, -0.175, 0.30, 0.010), (0, 0.175, 0.30, 0.010)):
            a.box((w, h, 0.085), (x, y, 0.042), "ship_navy", bevel=0)
        a.box((0.29, 0.36, 0.006), (0, 0, 0.0), "tin_dead", bevel=0)
        a.box((0.285, 0.36, 0.010), (0.285, 0, 0.146), "ship_navy", rot=(0, -0.42, 0), bevel=0.002)  # its door, folded back
        for j in range(3):
            a.box((0.245, 0.016, 0.010), (0, 0.105 - 0.105 * j, 0.010), "pn_bake", bevel=0)
            for k in range(4):
                a.cyl(0.017, 0.030, (-0.090 + 0.060 * k, 0.105 - 0.105 * j, 0.027), ("enamel_white", "enamel_white", "tk_red")[(k * 2 + j) % 3], segs=11)
                a.cyl(0.010, 0.008, (-0.090 + 0.060 * k, 0.105 - 0.105 * j, 0.045), "brass", segs=8)
        for k in range(4):
            a.cable([(-0.09 + 0.06 * k, -0.120, 0.025), (-0.08 + 0.05 * k, -0.175, 0.060), (-0.03 + 0.02 * k, -0.27, 0.035), (-0.03 + 0.02 * k, -0.42, 0.02)], 0.0060, ("cloth_red", "rubber", "sign_yellow", "rubber")[k], segs=5)
    # left side: a pipe with a wheel and its own dial, and the headset on its hook
    for x, y, r, m in ((-0.985, 0.22, 0.024, "copper_old"), (-0.985, 0.12, 0.018, "tin_dead")):
        a.tube([(x, y, 0.0), (x, y, 1.28), (x + 0.02, y + 0.03, 1.36), (x + 0.10, y + 0.05, 1.40)], r, m, segs=9, smooth_path=2)
        for z in (0.30, 1.14):
            a.box((0.080, r * 2 + 0.02, 0.026), (x + 0.040, y, z), RUST, bevel=0)
        a.flange((x, y, 0.017), (0, 0, 1), r * 2.3)
        a.flange((x, y, 0.94), (0, 0, 1), r * 2.1, bolts=5)
    a.lathe([(0.024, -0.060), (0.040, -0.040), (0.044, 0), (0.040, 0.040), (0.024, 0.060)], (-0.985, 0.22, 0.62), "iron_cast", segs=14)
    a.wheel_valve((-1.075, 0.22, 0.62), (-1, 0, 0), 0.080, "ship_red")
    a.tube([(-1.03, 0.22, 0.62), (-0.985, 0.22, 0.62)], 0.012, STEEL, segs=7)
    a.gauge((-0.985, 0.075, 1.165), axes((1, 0, 0), (0, 0, 1), (0, -1, 0)).to_3x3(), 0.045, 1.0)
    a.tube([(-0.985, 0.12, 1.165), (-0.985, 0.085, 1.165)], 0.008, "brass", segs=6)
    with a.at((-0.955, -0.225, 0.72)):
        a.tube([(0.020, 0, 0.0), (-0.030, 0, 0.0), (-0.040, 0, 0.024)], 0.006, STEEL, segs=6)
        a.tube([(-0.026, 0.066 * math.sin(b), -0.075 + 0.078 * math.cos(b)) for b in [-1.75 + j * 0.35 for j in range(11)]], 0.006, "leather_strap", segs=6)
        for s in (-1, 1):
            a.lathe([(0.0, -0.016), (0.028, -0.016), (0.034, 0.0), (0.030, 0.014), (0.012, 0.018), (0, 0.018)], (-0.026, s * 0.064, -0.098), "pn_bake", rot=(s * PI / 2, 0, 0), segs=14)
        a.cable([(-0.026, 0.070, -0.125), (-0.03, 0.090, -0.27), (-0.02, 0.05, -0.38), (0.02, 0.02, -0.36), (0.05, 0.03, -0.28)], 0.0042, "rubber", segs=5)
    # on the shelf: three batteries on one lead, a motor that makes the current, a can, a reel
    for k in range(3):
        x = -0.70 + 0.255 * k
        a.box((0.225, 0.175, 0.165), (x, 0.02, 0.284), ("pn_dark", "ship_navy", "pn_dark")[k], bevel=0.007)
        a.box((0.232, 0.182, 0.020), (x, 0.02, 0.372), "pn_bake", bevel=0.004)
        for j in range(6):
            a.cyl(0.0125, 0.012, (x - 0.080 + 0.032 * j, 0.02, 0.387), ("sign_yellow", "tk_red", "sign_yellow")[k], segs=9)
        for s in (-1, 1):
            a.cyl(0.011, 0.026, (x + s * 0.088, -0.045, 0.393), "brass", segs=9)
            a.wrap((x + s * 0.088, -0.045, 0.396), (0, 0, 1), 0.012, 0.016, "tin_dead")
        a.strap([(x - 0.114, -0.070, 0.300), (x + 0.114, -0.070, 0.300)], [(0, -1, 0)] * 2, 0.030, "leather_strap", 0, th=0.002)
        if k < 2:
            a.cable([(x + 0.088, -0.045, 0.404), (x + 0.105, -0.055, 0.440), (x + 0.150, -0.055, 0.440), (x + 0.167, -0.045, 0.404)], 0.008, ("cloth_red", "rubber")[k], segs=6)
    a.cable([(-0.788, -0.045, 0.404), (-0.815, -0.02, 0.50), (-0.80, 0.10, 0.62), (-0.76, 0.14, 0.735)], 0.009, "cloth_red", segs=6)
    a.cable([(-0.102, -0.045, 0.404), (-0.07, -0.03, 0.50), (-0.05, 0.10, 0.64), (-0.02, 0.14, 0.735)], 0.009, "rubber", segs=6)
    a.pump((0.25, 0.06, 0.318), Matrix.Identity(3), 1.10, "iron_cast", "ship_red")
    a.cable([(0.36, 0.06, 0.43), (0.38, 0.05, 0.56), (0.34, 0.10, 0.66), (0.33, 0.12, 0.735)], 0.010, "hose_old", segs=6)
    a.cable([(0.14, 0.20, 0.47), (0.13, 0.24, 0.60), (-0.10, 0.27, 0.66), (-0.60, 0.28, 0.67), (-0.90, 0.26, 0.60), (-0.965, 0.22, 0.50)], 0.013, "copper_old", segs=7)
    a.lathe([(0, 0), (0.075, 0.0), (0.078, 0.010), (0.075, 0.020), (0.075, 0.150), (0.078, 0.158), (0.050, 0.185), (0.022, 0.192), (0.022, 0.212), (0, 0.212)], (0.60, 0.13, 0.201), "tin_old", segs=20)
    a.tube([(0.540, 0.13, 0.385), (0.545, 0.13, 0.440), (0.655, 0.13, 0.440), (0.660, 0.13, 0.385)], 0.0045, STEEL, segs=5, smooth_path=1)
    for z in (0.0, 0.082):                                                         # the reel lies on its side
        a.cyl(0.125, 0.012, (0.70, -0.135, 0.208 + z), "wood_pale", segs=24)
    a.cyl(0.040, 0.082, (0.70, -0.135, 0.249), "wood_dark", segs=12)
    a.lathe([(0.045, -0.034)] + [(0.092 + 0.006 * (j % 2), -0.034 + 0.0085 * j) for j in range(9)] + [(0.045, 0.034)], (0.70, -0.135, 0.249), "rubber", segs=20)
    a.cable([(0.795, -0.135, 0.25), (0.83, -0.20, 0.235), (0.80, -0.29, 0.212), (0.70, -0.315, 0.206)], 0.0065, "rubber", segs=5)
    # looms under the desk and up the back of the board, bound with tape
    rng = a.rng
    for k in range(5):
        y, z, m = 0.22 + 0.014 * (k % 3), 0.700 - 0.013 * (k // 2), ("rubber", "cloth_red", "cloth_blue", "sign_yellow", "hose_old")[k]
        a.tube([(-0.86, y, z - 0.03), (-0.45, y + rng.uniform(-0.01, 0.01), z - 0.035), (0.0, y, z), (0.45, y + rng.uniform(-0.01, 0.01), z - 0.040), (0.86, y, z - 0.02)], 0.0062, m, segs=5, smooth_path=3)
    for x in (-0.66, -0.25, 0.22, 0.64):
        a.wrap((x, 0.234, 0.664), (1, 0, 0), 0.027, 0.035, "tape_grey")
    for k, x in enumerate((-0.62, -0.10, 0.05, 0.40, 0.62)):
        a.cable([(x, 0.325, 0.99), (x + 0.03, 0.345, 1.15), (x * 0.8, 0.335, 1.35), (x * 0.85, 0.310, 1.55)], 0.0085, ("rubber", "cloth_red", "hose_old", "rubber", "cloth_blue")[k], 0.18, segs=5)
    # and out to the rocket: a box on the floor behind it
    a.jbox((0.42, 0.42, 0.10), axes((1, 0, 0), (0, 0, 1), (0, -1, 0)), 0.26, 0.20, 0.10, "ship_green")
    for k in range(3):
        a.cable([(0.35 + 0.06 * k, 0.36, 0.195), (0.36 + 0.06 * k, 0.35, 0.34), (0.30 + 0.05 * k, 0.33, 0.55), (0.28 + 0.05 * k, 0.29, 0.735)], 0.011, ("rubber", "cloth_red", "hose_old")[k], segs=6)
    # a patch and a weld or two: it was mended often
    a.box((0.20, 0.004, 0.075), (-0.60, -0.4085, 0.790), "tin_dead", rot=(0, 0.05, 0), bevel=0)
    for x in (-0.68, -0.60, -0.52):
        for z in (0.763, 0.818):
            a.stud((x, -0.4105, z), (0, -1, 0), 0.008)


def glow(a):
    """What always burns: the trace on the scope and the bulb of the lamp"""
    with a.at(FOOT, BACK):
        with a.at((-0.585, 0.500, 0.0)):
            dome = lambda x, y: 0.1305 + 0.020 * (1 - ((x + 0.045) / 0.1775) ** 2) * (1 - ((y - 0.018) / 0.1525) ** 2)
            pts = []
            for k in range(34):
                x = -0.205 + 0.32 * k / 33
                y = 0.018 + 0.055 * math.sin(k * 0.62) * math.exp(-((k - 17) / 9.0) ** 2) + 0.004 * noise.noise((k * 1.3, 0, 0))
                pts.append((x, y, dome(x, y)))
            a.tube(pts, 0.0021, "tk_glass", segs=4)
            for y in (-0.08, 0.115):
                a.tube([(x, y, dome(x, y)) for x in [-0.19 + 0.29 * k / 6 for k in range(7)]], 0.0008, "tk_glass", segs=3)
    d = Vector((-0.30, -0.35, -0.90)).normalized()
    with a.at((0.155, -0.075, 2.055), Vector((0, 0, -1)).rotation_difference(d).to_matrix()):
        a.lathe([(0, -0.136), (0.022, -0.130), (0.034, -0.108), (0.030, -0.085), (0.016, -0.060)], (0, 0, 0), "tk_glass", segs=14)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    Part.lite = 2
    s = Detail("RocketPanel", 269)
    s.begin("panel")
    s.density = 1.1
    for part in (frame_and_desk, rocket_board, tube_set, gauges, desk_things, around):
        part(s)
    s.begin("glow")
    s.density = 0.4
    glow(s)
    s.begin("lens")                                                                # a little larger than the dark glass
    r = SOCKET
    s.lathe([(r * 1.12, 0.006), (r * 1.04, 0.0145), (r * 0.68, 0.0230), (0, 0.0265)], (0, 0, 0), "tk_glass", segs=12)
    s.bake(int(2048 * Q), 24 if Q == 1 else 6)
    see(s)
    way = Matrix(((0, -1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))       # its front is Unreal's +X, its right side Unreal's -Y
    ob = write(s, "SM_RocketPanel", [("panel", way)], [("glow", way)])
    lens = write(s, "SM_RocketPanel_Lens", [("lens", Matrix.Diagonal((1, 1, 1, 1)))])
    n = way.to_3x3() @ (BACK.to_3x3() @ Vector((0, 0, 1)))
    print("[G269] the lamps look along (%.4f, %.4f, %.4f)" % tuple(n))
    for kind, p in LENSES:
        p = way @ p
        print("[G269] %s FVector(%.2f, %.2f, %.2f)" % (kind, 100 * p.x, 100 * p.y, 100 * p.z))
    lit = []
    for i, (kind, p) in enumerate(LENSES):                                         # for the pictures: some of them burn
        if (kind == "part" and i in (0, 1, 2, 3, 4)) or (kind == "chair" and i < 15):
            o = lens.copy()
            m = bpy.data.materials.get(kind) or bpy.data.materials.new(kind)
            m.use_nodes = True
            b = next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
            b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = ((0.3, 1, 0.3, 1) if kind == "part" else (1, 0.6, 0.2, 1)), 4
            o.data = lens.data.copy()
            o.data.materials.clear()
            o.data.materials.append(m)
            q = way @ p
            k = 0.85 if kind == "chair" else 1.0
            o.matrix_world = Matrix.Translation((q.x, -q.y, q.z)) @ Vector((0, 0, 1)).rotation_difference(Vector((n.x, -n.y, n.z))).to_matrix().to_4x4() @ Matrix.Diagonal((k, k, k, 1))
            bpy.context.scene.collection.objects.link(o)
            lit.append(o)
    show = [ob] + lit
    picture("panel_front", show, (2.9, -0.5, 1.75), (0, 0, 1.02), 50, (1100, 950))
    picture("panel_eye", show, (1.05, 0.05, 1.70), (0, 0, 1.22), 78, (1200, 850))
    picture("panel_left", show, (1.7, 2.0, 1.55), (0, 0.1, 0.95), 50, (1000, 900))
    picture("panel_right", show, (1.7, -2.0, 1.35), (0, -0.1, 0.95), 50, (1000, 900))
    picture("panel_board", show, (0.62, 0.0, 1.62), (-0.15, 0.0, 1.45), 60, (1000, 900))
    picture("panel_desk", show, (0.72, -0.55, 1.45), (0.12, -0.42, 0.98), 60, (1000, 800))
    picture("panel_back", show, (-2.6, 0.8, 1.6), (0, 0, 0.95), 48, (1000, 900))


if __name__ == "__main__":
    main()
