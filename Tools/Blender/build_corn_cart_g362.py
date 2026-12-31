"""
G-362: the corn cart of the field: pushed through the rows, its two rubber rollers strip the cobs, a wire cage holds them, a stovepipe throws them out.

  blender --background --factory-startup --python Tools/Blender/build_corn_cart_g362.py -- [names] [bake]
  names: CornCart CornCart_Roller CornCart_Wheel CornCart_Pipe CornCart_Husk; without bake: only pictures (Saved/CornCartG362)
SourceArt/Art/Props/CornCart: SM_CornCart*.fbx, Textures/T_CornCart*_{BC,N,ORM}.png

Built with the front to -y and turned at the export: in Unreal the mouth looks along +X. The cart has its origin on the ground between the wheels. The roller
turns about its own X and has its origin at its back end; the wheel turns about Y, origin in the hub; the pipe has its origin where it turns on the cage's
collar and blows along +X.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_bag_shop_g238 as shop                                                                 # noqa: E402
import tool_kit_g91 as tk                                                                          # noqa: E402
from build_bag_shop_g238 import FRONT, NEAR, Made                                                  # noqa: E402
from tool_kit_g91 import kit, style                                                                # noqa: E402

PI, sin, cos = math.pi, math.sin, math.cos
Rot, T = Matrix.Rotation, Matrix.Translation
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "CornCart")
shop.LOOK = LOOK = os.path.join(kit.ROOT, "Saved", "CornCartG362")
BACK, SIDE = Rot(-PI / 2, 4, "X"), Rot(PI / 2, 4, "Y")

style("cc_green", like="paint_red", a="#4F7A3A", b="#38592A", under="#8E9194", wear=0.8, rough=0.5, metal=0.0, rust=0.45, bump=0.25, grime=0.7, **NEAR)
style("cc_yellow", like="paint_red", a="#D9A02A", b="#AA7718", under="#8E9194", wear=0.8, rough=0.5, metal=0.0, rust=0.4, bump=0.25, grime=0.65, **NEAR)
style("cc_iron", like="iron_cast", a="#54504C", b="#3A3735", under="#A39E97", wear=0.65, rough=0.62, metal=0.7, rust=0.4, bump=0.35, **NEAR)
style("cc_steel", like="steel_dark", a="#7A8084", b="#5D6367", under="#C9CFD2", wear=0.65, rough=0.38, metal=0.85, rust=0.12, bump=0.14, **NEAR)
style("cc_rust", like="steel_rusty", a="#7A4A2C", b="#54301D", under="#A9795A", wear=0.55, rough=0.82, metal=0.4, rust=0.7, bump=0.4, **NEAR)
style("cc_rubber", kind="plain", a="#2E2A28", b="#1C1A19", under="#6A5F55", wear=0.6, rough=0.82, bump=0.3, grime=0.6, **NEAR)
style("cc_tape", kind="plain", a="#B9AE93", b="#94896E", under="#DDD3BA", wear=0.5, rough=0.9, bump=0.35, grime=0.8, **NEAR)
style("cc_straw", kind="plain", a="#D8BE74", b="#A98B45", under="#F0DFA6", wear=0.5, rough=0.95, bump=0.5, grime=0.3, **NEAR)
style("cc_leaf", kind="plain", a="#A9B46A", b="#7F8A45", under="#D6D9A0", wear=0.4, rough=0.9, bump=0.4, grime=0.3, **NEAR)

V = Vector
COLLAR = V((0.0, 0.10, 1.10))                                                                      # where the pipe turns


def CornCart():
    a = Made("SM_CornCart", 362)
    # two rails from the handles to the mouth, the axle and its bearings
    for s in (-1, 1):
        a.tube([V((0.30 * s, 0.98, 0.94)), V((0.30 * s, 0.80, 0.90)), V((0.31 * s, 0.60, 0.56)), V((0.31 * s, 0.42, 0.40)), V((0.31 * s, -0.42, 0.36)), V((0.40 * s, -0.86, 0.26))],
               0.0185, "cc_rust", segs=9, smooth_path=1)
        a.box((0.075, 0.12, 0.13), V((0.34 * s, 0.0, 0.335)), "cc_iron", bevel=0.014)
        for y in (-0.035, 0.035):
            a.nut(V((0.38 * s, y, 0.385)), (s, 0, 0), "cc_steel", 0.012)
        # it stands on two legs when nobody holds it
        a.tube([V((0.30 * s, 0.50, 0.44)), V((0.33 * s, 0.56, 0.02)), V((0.33 * s, 0.68, 0.014))], 0.014, "cc_rust", segs=8, smooth_path=1)
        # grips
        a.lathe([(0.020, 0.0), (0.028, 0.004)] + [(0.027 - 0.003 * (k % 2), 0.012 + 0.0125 * k) for k in range(11)] + [(0.031, 0.150), (0.031, 0.160), (0.0, 0.166)],
                V((0.30 * s, 0.965, 0.937)), "cc_rubber", Rot(-PI / 2 - 0.2, 4, "X"), segs=14)
    a.tube([V((-0.40, 0.0, 0.30)), V((0.40, 0.0, 0.30))], 0.021, "cc_steel", segs=12)
    a.tube([V((-0.30, 0.76, 0.83)), V((0.30, 0.76, 0.83))], 0.014, "cc_rust", segs=9)
    # the trough under the cage: patched sheet, painted green long ago
    a.grid([[V((x * k, y, z)) for x, y in ((-1, 0.42), (-1, -0.40), (1, -0.40), (1, 0.42))] for z, k in ((0.40, 0.24), (0.52, 0.335), (0.545, 0.35), (0.565, 0.35))], "cc_green", lambda i, k: (0, 0, 0), loop=True, crease=0.6,
           to=lambda p: V((p.x, p.y, 0.1)))
    a.box((0.48, 0.82, 0.014), V((0, 0.01, 0.405)), "cc_iron", bevel=0.004)
    a.box((0.19, 0.010, 0.10), V((0.10, 0.425, 0.475)), "cc_yellow", bevel=0.003)
    for x in (0.02, 0.18):
        a.nut(V((x, 0.432, 0.475)), (0, 1, 0), "cc_steel", 0.009)
    # the cage: corner posts, three hoops, a mesh of wire, not a straight one
    top, low = 1.03, 0.56
    C = [(-0.335, -0.385), (0.335, -0.385), (0.335, 0.405), (-0.335, 0.405)]
    for x, y in C:
        a.tube([V((x, y, low - 0.05)), V((x * 1.01, y, 0.80)), V((x * 0.98, y * 0.98, top))], 0.0135, "cc_yellow", segs=8)
    for z in (low, 0.80, top):
        a.tube([V((x * (1.0 if z < 1 else 0.98), y, z)) for x, y in C], 0.0115, "cc_yellow", segs=8, closed=True)
    r = np.random.RandomState(5)
    for (x0, y0), (x1, y1) in zip(C, C[1:] + C[:1]):
        n = 9 if abs(x1 - x0) > 0.1 else 10
        out = V(((y1 - y0), -(x1 - x0), 0)).normalized() * -0.012
        for i in range(1, n):
            k = i / n
            b = 0.012 * r.randn()
            a.tube([V((x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, low)), V((x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, 0.79)) + out * (1 + b * 40), V((x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, top))], 0.0034, "cc_steel", segs=4)
        for z in (0.62, 0.68, 0.74, 0.86, 0.92, 0.98):
            w = 0.006 * r.randn()
            a.tube([V((x0, y0, z)), V(((x0 + x1) / 2, (y0 + y1) / 2, z + w)) + out, V((x1, y1, z))], 0.0034, "cc_steel", segs=4)
    # the lid with the collar the pipe turns on
    a.box((0.68, 0.80, 0.022), V((0, 0.01, top + 0.012)), "cc_green", bevel=0.008)
    for x, y in ((-0.29, -0.33), (0.29, -0.33), (0.29, 0.35), (-0.29, 0.35)):
        a.nut(V((x, y, top + 0.024)), (0, 0, 1), "cc_steel", 0.012)
    a.lathe([(0.165, 0.0), (0.165, 0.016), (0.132, 0.022), (0.128, 0.060), (0.140, 0.064), (0.140, 0.074), (0.110, 0.078), (0.0, 0.078)], V((COLLAR.x, COLLAR.y, top + 0.020)), "cc_iron", segs=26)
    # the mouth: a floor that dives to the ground, two wings that gather the stalks
    a.grid([[V((-0.21, y, z)), V((-0.07, y, z - 0.012)), V((0.07, y, z - 0.012)), V((0.21, y, z))] for y, z in ((-0.36, 0.50), (-0.58, 0.40), (-0.80, 0.25), (-0.90, 0.17))], "cc_iron", lambda i, k: (0, 0, 0),
           to=lambda p: V((0, -0.4, 1)))
    for s in (-1, 1):
        wing = [[V((s * x, y, z)) for x, y, z in row] for row in (
            ((0.235, -0.38, 0.66), (0.30, -0.66, 0.60), (0.40, -0.94, 0.47), (0.46, -1.08, 0.36)),
            ((0.255, -0.38, 0.52), (0.32, -0.66, 0.42), (0.43, -0.94, 0.28), (0.49, -1.10, 0.20)),
            ((0.235, -0.38, 0.40), (0.30, -0.66, 0.28), (0.40, -0.94, 0.14), (0.46, -1.08, 0.09)))]
        a.grid(wing, "cc_green", lambda i, k: (0, 0, 0), to=lambda p: V((s, -0.2, 0)), crease=0.5)
        back = [[p - V((s * 0.014, 0, 0)) for p in row] for row in wing]
        a.grid(back, "cc_rust", lambda i, k: (0, 0, 0), to=lambda p: V((-s, 0.2, 0)), crease=0.5)
        a.tube(wing[0] + [wing[1][-1]] + wing[2][::-1], 0.0125, "cc_yellow", segs=7)
        # what the roller hangs on
        a.box((0.115, 0.05, 0.12), V((0.135 * s, -0.365, 0.565)), "cc_iron", bevel=0.012)
        a.tube([V((0.135 * s, -0.955, 0.285)), V((0.27 * s, -0.955, 0.250)), V((0.41 * s, -0.93, 0.24))], 0.012, "cc_steel", segs=8, smooth_path=1)
        a.tube([V((0.33 * s, -0.40, 0.98)), V((0.36 * s, -0.70, 0.74)), V((0.40 * s, -0.94, 0.48))], 0.011, "cc_rust", segs=7, smooth_path=1)
    # the little motor sits on the right side of the lid's back, belt drum, exhaust, pull cord
    M = V((-0.02, 0.445, 0.68))
    a.box((0.30, 0.13, 0.20), M + V((0, 0.065, 0)), "cc_iron", bevel=0.022)
    for i in range(5):
        a.box((0.032, 0.150, 0.17), M + V((-0.11 + i * 0.046, 0.075, 0.01)), "cc_iron", bevel=0.004)
    a.lathe([(0.070, 0.0), (0.074, 0.010), (0.068, 0.030), (0.030, 0.040), (0.0, 0.040)], M + V((0.145, 0.066, 0.0)), "cc_yellow", SIDE, segs=22)
    a.lathe([(0.045, 0.0), (0.045, 0.028), (0.0, 0.030)], M + V((-0.150, 0.066, 0.0)), "cc_steel", Rot(-PI / 2, 4, "Y"), segs=18)
    a.lathe([(0.0, -0.075), (0.050, -0.070), (0.055, -0.056), (0.055, 0.056), (0.050, 0.070), (0.0, 0.075)], M + V((0.03, 0.066, 0.155)), "cc_yellow", SIDE, segs=18)
    a.lathe([(0.018, 0.0), (0.018, 0.012), (0.022, 0.013), (0.022, 0.030), (0.0, 0.032)], M + V((0.05, 0.066, 0.205)), "cc_iron", segs=12)
    a.tube([M + V((-0.10, 0.12, 0.06)), M + V((-0.17, 0.15, 0.10)), M + V((-0.20, 0.15, 0.22)), M + V((-0.205, 0.17, 0.36))], 0.0165, "cc_rust", segs=9, smooth_path=1)
    a.rope([M + V((-0.165, 0.10, 0.03)), M + V((-0.19, -0.10, -0.06)), M + V((-0.23, -0.40, -0.12)), V((-0.24, -0.33, 0.55))], 0.009, "cc_rubber", segs=6)
    # string and tape where it broke, straw that got caught
    a.lathe([(0.0225, -0.05), (0.025, -0.02), (0.023, 0.0), (0.025, 0.03), (0.0225, 0.05)], V((0.31, 0.60, 0.56)), "cc_tape", Rot(0.75, 4, "X"), segs=10)
    a.lathe([(0.0150, -0.04), (0.0185, -0.01), (0.017, 0.012), (0.0150, 0.04)], V((-0.335, -0.385, 0.90)), "cc_tape", segs=10)
    for x, y, z, g in ((0.36, -0.93, 0.47, 0.5), (-0.28, -0.60, 0.60, 2.2), (-0.31, 0.36, 0.57, 4.0)):
        for k in range(5):
            d = V((cos(g + k * 0.8) * 0.12, sin(g + k * 0.8) * 0.12, 0.015 + 0.02 * r.rand()))
            a.rope([V((x, y, z)) - d * 0.4, V((x, y, z + 0.012)), V((x, y, z)) + d], 0.0032, "cc_straw", segs=4)
    return a


def CornCart_Roller():
    """Rubber fingers in a spiral on a drum; from its back end (origin) to the front"""
    a = Made("SM_CornCart_Roller", 363)
    L = 0.60
    a.lathe([(0.0, -0.025), (0.018, -0.025), (0.018, 0.0), (0.040, 0.004), (0.046, 0.03), (0.046, L - 0.08), (0.030, L - 0.02), (0.016, L), (0.016, L + 0.035), (0.0, L + 0.036)], (0, 0, 0), "cc_iron", FRONT, segs=16)
    for w in range(3):
        for i in range(12):
            y = 0.045 + i * (L - 0.15) / 11
            g = w * 2 * PI / 3 + i * 0.42
            h = 0.044 if i < 10 else 0.034
            a.box((0.020, 0.036, h), V((sin(g) * (0.044 + h / 2 - 0.004), -y, cos(g) * (0.044 + h / 2 - 0.004))), "cc_rubber", rot=Rot(g, 4, "Y"), bevel=0.007)
    return a


def CornCart_Wheel():
    a = Made("SM_CornCart_Wheel", 364)
    R = 0.295
    a.lathe([(R - 0.030, -0.030), (R - 0.004, -0.034), (R, -0.028), (R, 0.028), (R - 0.004, 0.034), (R - 0.030, 0.030), (R - 0.022, 0.0), (R - 0.030, -0.030)], (0, 0, 0), "cc_rust", SIDE, segs=36)
    for i in range(18):
        g = 2 * PI * i / 18
        a.box((0.062, 0.014, 0.012), V((0, sin(g) * (R + 0.003), cos(g) * (R + 0.003))), "cc_iron", rot=Rot(-g, 4, "X"), bevel=0.003)
    a.lathe([(0.0, -0.052), (0.030, -0.050), (0.042, -0.040), (0.046, -0.018), (0.046, 0.018), (0.042, 0.040), (0.030, 0.050), (0.0, 0.052)], (0, 0, 0), "cc_yellow", SIDE, segs=18)
    for i in range(9):
        g = 2 * PI * i / 9
        s = 0.016 if i % 2 else -0.016
        a.tube([V((s, sin(g) * 0.038, cos(g) * 0.038)), V((s * 0.4, sin(g + (0.10 if i == 4 else 0)) * 0.17, cos(g + (0.10 if i == 4 else 0)) * 0.17)), V((0, sin(g) * (R - 0.022), cos(g) * (R - 0.022)))], 0.0082, "cc_rust", segs=7)
    return a


def CornCart_Pipe():
    """A stovepipe with an elbow, blows along the front, its foot turns on the collar"""
    a = Made("SM_CornCart_Pipe", 365)
    R = 0.088
    a.lathe([(0.112, -0.004), (0.116, 0.004), (0.116, 0.030), (R + 0.006, 0.040), (R, 0.046), (R, 0.092)], (0, 0, 0), "cc_iron", segs=24)
    # the elbow in five folded segments
    rows, mid = [], V((0, -0.17, 0.085))
    for i in range(6):
        g = i / 5 * (PI / 2 - 0.16)
        c = mid + V((0, cos(g) * 0.17, sin(g) * 0.17))
        x, n = V((1, 0, 0)), V((0, cos(g), sin(g)))
        rows.append([c + x * cos(t) * R + n * sin(t) * R for t in np.linspace(0, 2 * PI, 25)[:-1]])
    a.grid(rows, "cc_steel", lambda i, k: (0, 0, 0), loop=True, crease=1.0, to=lambda p: p - V((0, -0.06, 0.13)))
    for row in rows[1:-1]:
        a.tube(row, 0.0045, "cc_steel", segs=5, closed=True)
    end = sum(rows[-1], V()) / 24
    way = V((0, -cos(0.16), sin(0.16)))
    turn = V((0, 0, 1)).rotation_difference(way).to_matrix().to_4x4()
    prof = [(R, 0.0), (R + 0.006, 0.004), (R + 0.006, 0.020), (R, 0.026), (R - 0.002, 0.19), (R + 0.008, 0.196), (R + 0.008, 0.215), (R - 0.002, 0.222), (R - 0.002, 0.36), (R + 0.004, 0.40), (R + 0.034, 0.50), (R + 0.040, 0.505), (R + 0.030, 0.502),
            (R - 0.006, 0.40), (R - 0.010, 0.20), (0.0, 0.19)]
    a.lathe(prof, end, "cc_steel", turn, segs=26)
    a.lathe([(R + 0.002, 0.27), (R + 0.007, 0.28), (R + 0.005, 0.30), (R + 0.008, 0.315), (R + 0.002, 0.33)], end, "cc_tape", turn, segs=26)
    # the ring at the mouth and a strut that holds the pipe up
    a.lathe([(R + 0.033, 0.488), (R + 0.043, 0.494), (R + 0.043, 0.506), (R + 0.033, 0.512)], end, "cc_yellow", turn, segs=26)
    tip = end + way * 0.21
    for s in (-1, 1):
        a.tube([V((0.095 * s, 0.03, 0.02)), V((0.105 * s, -0.10, 0.08)), tip + V((0.090 * s, 0, -0.02))], 0.0085, "cc_rust", segs=7)
    return a


def CornCart_Husk():
    """What a stripped row leaves on the ground: husks and straw, flat"""
    a = Made("SM_CornCart_Husk", 366)
    r = np.random.RandomState(9)
    for i in range(15):
        g, d = r.rand() * 2 * PI, 0.12 + 0.42 * r.rand() ** 0.7
        c, w, l = V((cos(g) * d, sin(g) * d, 0.012)), 0.022 + 0.014 * r.rand(), 0.13 + 0.10 * r.rand()
        h = r.rand() * 2 * PI
        u, n = V((cos(h), sin(h), 0)), V((-sin(h), cos(h), 0))
        up = 0.008 + 0.022 * r.rand()
        rows = [[c + u * l * (t - 0.5) + n * w * s * sin(PI * (0.12 + 0.86 * t)) + V((0, 0, up * (2 * t - 1) ** 2 + 0.014 * s * s)) for s in (-1, 0, 1)] for t in (0.0, 0.3, 0.65, 1.0)]
        a.grid(rows, "cc_leaf" if i % 3 else "cc_straw", lambda i, k: (0, 0, 0), to=lambda p: V((0, 0, 1)))
    for i in range(16):
        g, d, h = r.rand() * 2 * PI, 0.55 * r.rand() ** 0.6, r.rand() * 2 * PI
        c, u = V((cos(g) * d, sin(g) * d, 0.010)), V((cos(h), sin(h), 0)) * (0.07 + 0.09 * r.rand())
        a.tube([c - u, c + V((0, 0, 0.012 * r.rand())), c + u + V((0, 0, 0.02 * r.rand()))], 0.0042, "cc_straw", segs=3)
    return a


def ROLLER(s):
    """Where the rollers hang: from the trough down to the bar at the mouth, close together"""
    a, b = V((0.105 * s, -0.375, 0.545)), V((0.135 * s, -0.955, 0.285))
    return T(a) @ V((0, -1, 0)).rotation_difference(b - a).to_matrix().to_4x4()


THINGS = {"CornCart": (CornCart, 2048), "CornCart_Roller": (CornCart_Roller, 512), "CornCart_Wheel": (CornCart_Wheel, 512), "CornCart_Pipe": (CornCart_Pipe, 1024), "CornCart_Husk": (CornCart_Husk, 256)}


def save(ob, path):
    ob.data.transform(Rot(PI / 2, 4, "Z"))
    if "glow" in ob.data.attributes:
        ob.data.attributes.remove(ob.data.attributes["glow"])
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


if __name__ == "__main__":
    words = tk.words()
    os.makedirs(LOOK, exist_ok=True)
    bake = "bake" in words
    if "look" in words:                                                                            # the whole cart put together, with cobs in the cage
        bpy.ops.wm.read_factory_settings(use_empty=True)
        tk.LOOK = LOOK
        at = {"CornCart": [Matrix()], "CornCart_Roller": [ROLLER(-1), ROLLER(1)], "CornCart_Wheel": [T((0.445, 0, 0.30)), T((-0.445, 0, 0.30))],
              "CornCart_Pipe": [T(COLLAR) @ Rot(0.5, 4, "Z")], "CornCart_Husk": [T((0.75, -0.6, 0)), T((0.1, 1.1, 0))]}
        for name in at:                                                                            # every piece starts with an empty scene
            ob = THINGS[name][0]().done(bake=False)
            bpy.ops.wm.save_as_mainfile(filepath=os.path.join(LOOK, name + ".blend"), copy=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        for name, places in at.items():
            with bpy.data.libraries.load(os.path.join(LOOK, name + ".blend")) as (src, dst):
                dst.meshes = [n for n in src.meshes if n.startswith("SM_")]
            for m in places:
                one = bpy.data.objects.new(name, dst.meshes[0])
                bpy.context.scene.collection.objects.link(one)
                one.matrix_world = m
        tk.studio("Cart_front", (-2.2, -2.9, 1.7), (0, -0.1, 0.6), (1100, 800), 48)
        tk.studio("Cart_back", (1.9, 2.7, 1.9), (0, 0.0, 0.6), (1100, 800), 45)
        tk.studio("Cart_eye", (0, 1.35, 1.66), (0, -1.6, 0.75), (1100, 800), 24)
        sys.exit()
    for name in [w for w in words if w in THINGS] or list(THINGS):
        shop.into(OUT)
        tk.LOOK = LOOK
        bpy.ops.wm.read_factory_settings(use_empty=True)
        make, tex = THINGS[name]
        thing = make()
        full = thing.name
        ob = thing.done(tex=tex, samples=24, bake=bake)
        if bake:
            save(ob, os.path.join(kit.OUT, full + ".fbx"))
