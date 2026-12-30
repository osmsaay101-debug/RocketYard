"""
G-323, G-324: the bağlama of cell 2 and the dart board of cell 6 as things of their own (they are played now), and one dart.
They were part of the cell decor (build_dorm_cell_decor_g47.py, things "saz" and "dartboard"); the same kit, the same look, one baked set each.

  SM_Dorm_Baglama     origin: the bottom end of the bowl, on the middle line, in the plane of the soundboard's edge.
                      +Z along the neck to the pegs, +X out of the soundboard (the side of the strings).
  SM_Dorm_DartBoard   origin: the bull's centre on the face. +X out of the face to the thrower, +Z up (20 at the top).
                      True size (factor 1.0): double ring 162-170 mm, treble 99-107 mm, outer bull 15.9 mm, bull 6.35 mm.
                      The face is the tile "dart" of the papers sheet (build_dorm_cell_papers_new_g60.py, dart()).
  SM_Dorm_Dart        origin: the tip of the point, +X from the tip back to the flights, 15 cm. Slot 0 the body, slot 1 "Flights".

  blender -b --python-exit-code 1 --python Tools/Blender/build_dorm_games_g323.py [-- baglama | board | dart]
Then Tools/UE5/import_dorm_games_g323.py. PLACE at the end of the run: where the two stood, in Unreal cm and degrees.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cell_decor_g47 as dc
import build_dorm_cell_decor_new_g60 as new
import build_dorm_cell_props_g47 as pr
import dorm_detail_kit as kit
from dorm_detail_kit import Asset

PI = math.pi
T3, RX, RY, RZ = new.T3, new.RX, new.RY, new.RZ
# the saz as it leaned in cell 2: the instrument's own frame -> the thing's frame (x out of the wall, z up, the floor at z = 0)
LEAN = Matrix.Translation((0.235, 0, 0.012)) @ Matrix.Rotation(-0.185, 4, "Y") @ Matrix.Rotation(0.05, 4, "X")
FACE = 0.0415                                                                # the board's face stands this far off the wall
BOARD_R = 0.208                                                              # the printed disc; the double ring's outer edge is 0.170


def library(name, thing, z0):
    a = dc.Library(name)
    a.slot = a.bm.faces.layers.int.new("slot")
    a.thing(thing, z0)
    return a


def mark(a, n0, slot):
    a.bm.faces.ensure_lookup_table()
    for f in a.bm.faces[n0:]:
        f[a.slot] = slot


# -- the bağlama -----------------------------------------------------------------------------------------------------
BOWL = ((0.0, 0.018, 0.012), (0.012, 0.050, 0.034), (0.03, 0.082, 0.062), (0.07, 0.112, 0.090), (0.11, 0.121, 0.100), (0.15, 0.124, 0.104), (0.19, 0.117, 0.098),
        (0.23, 0.100, 0.085), (0.27, 0.080, 0.070), (0.31, 0.060, 0.056), (0.35, 0.042, 0.044), (0.39, 0.026, 0.033), (0.42, 0.018, 0.026))   # z, half width, depth
NUT, BRIDGE = 1.0, 0.10


def neck_ring(z, out=0.0):
    """round the neck at the height z: flat in front (the finger board), round behind"""
    w = (0.016 + 0.003 * (1.0 - (z - 0.40) / 0.60)) + out
    return [(0.012 + out, -w, z), (0.012 + out, w, z)] + [(0.003 - (0.017 + out) * math.sin(PI * k / 6), w * math.cos(PI * k / 6), z) for k in range(7)]


def baglama():
    a = library("SM_Dorm_Baglama", "baglama", 0.0)
    M, fr = LEAN, LEAN.to_3x3().to_4x4()
    P = lambda *p: tuple(M @ Vector(p))
    # the bowl, carved from one piece
    a.loft([[P(0.0 if k in (0, 12) else -dp * math.sin(PI * k / 12), w * math.cos(PI * k / 12), z) for k in range(13)] + [P(0.003, -w * 0.6 + 0.6 * w * k, z) for k in range(3)] for z, w, dp in BOWL], "saz_wood")
    # the soundboard: pale, a drop that follows the bowl; the bowl's rim shows round it
    rim = [(0.93 * w, z) for z, w, dp in BOWL[1:-1]]
    edge = [(w, z) for w, z in rim] + [(-w, z) for w, z in rim[::-1]]
    a.loft([[P(x, y, z) for y, z in edge] for x in (0.001, 0.0058)], "wood_pale", smooth=False)
    # neck, head, nut, bridge, the piece the strings are tied to
    a.loft([[P(*p) for p in neck_ring(z)] for z in (0.40, 0.60, 0.80, 1.005)], "saz_wood")
    H = M @ T3(-0.010, 0, 1.062) @ RY(-0.18)
    new.bx(a, H, (0.022, 0.032, 0.135), (0, 0, 0), "saz_wood", bevel=0.005, segs=2)
    a.box((0.0045, 0.030, 0.005), P(0.0135, 0, NUT), "bone", rot=fr, bevel=0.001)
    a.box((0.012, 0.052, 0.006), P(0.0118, 0, BRIDGE), "wood_pale", rot=fr, bevel=0.0015)
    a.box((0.007, 0.030, 0.012), P(0.0055, 0, 0.016), "saz_wood", rot=fr, bevel=0.002)
    # seven pegs: four through the sides, three from the front
    for i, z in enumerate((-0.045, -0.016, 0.013, 0.042)):
        s = 1 if i % 2 else -1
        new.cy(a, H, 0.0033, 0.034, (0.0, s * 0.027, z), "wood_pale", "Y", segs=6)
        a.sphere(0.0085, H @ Vector((0.0, s * 0.048, z)), "chess_black", scale=(0.55, 1, 1), rot=H.to_3x3().to_4x4(), u=8, v=5)
    for z in (-0.030, 0.0, 0.030):
        new.cy(a, H, 0.0033, 0.030, (0.020, 0, z), "wood_pale", "X", segs=6)
        a.sphere(0.0085, H @ Vector((0.038, 0, z)), "chess_black", scale=(1, 0.55, 1), rot=H.to_3x3().to_4x4(), u=8, v=5)
    # tied frets, closer together toward the bowl
    for n in range(1, 17):
        z = NUT - (NUT - BRIDGE) * (1.0 - 2.0 ** (-n / 12.0))
        a.tube([P(*p) for p in neck_ring(z, 0.0010)], 0.0010, "rope", segs=3, closed=True)
    # seven strings in three courses
    for y in (-0.0088, -0.0070, -0.0009, 0.0009, 0.0056, 0.0072, 0.0088):
        a.tube([P(0.0085, y * 0.8, 0.018), P(0.0186, y, BRIDGE), P(0.0166, y, NUT), P(0.0040, y * 1.2, NUT + 0.022)], 0.00055, "steel", segs=3)
    a.close()
    lo = [min(v.co[i] for v in a.bm.verts) for i in range(3)]
    if lo[0] < -0.006 or lo[2] < 0.003:
        raise SystemExit("[G323] the bağlama goes through the wall or the floor: %s" % [round(x, 4) for x in lo])
    boxes = [(Vector((-0.042, 0, 0.21)), (0.125, 0.25, 0.42)), (Vector((-0.004, 0, 0.775)), (0.05, 0.06, 0.71))]
    return a, M.inverted(), boxes, 1024, (1.0, -0.8, 0.25)


# -- the dart board --------------------------------------------------------------------------------------------------
def board():
    a = library("SM_Dorm_DartBoard", "dartboard", 1.0)
    W = "wood_weathered"
    a.box((0.014, 0.50, 0.50), (0.008, 0, 0), W, bevel=0.004, warp=0.001)
    for z in (-0.17, 0.17):
        a.box((0.010, 0.44, 0.040), (0.004, 0, z), W, bevel=0.0)
    a.cyl(0.212, 0.026, (0.028, 0, 0), "rubber", rot=(0, PI / 2, 0), segs=48)
    new.disc(a, "dart", BOARD_R, T3(FACE, 0, 0), segs=48, density=3.0)       # the face is what the game is read from: all the sharpness it can get
    a.tube([(0.042, 0.213 * math.cos(2 * PI * k / 48), 0.213 * math.sin(2 * PI * k / 48)) for k in range(48)], 0.0035, "steel", segs=4, closed=True)
    a.close()
    return a, T3(-FACE, 0, 0), [(Vector((0.0235 - FACE, 0, 0)), (0.047, 0.50, 0.50))], 2048, (1.0, -0.5, 0.2)


# -- one dart --------------------------------------------------------------------------------------------------------
def dart():
    a = library("SM_Dorm_Dart", "dart", 1.0)
    a.density = 3.0
    X = (0, PI / 2, 0)                                                       # a lathe's own Z along the dart
    a.lathe([(0.0, 0.0), (0.0010, 0.012), (0.0012, 0.034)], (0, 0, 0), "steel", rot=X, segs=6)
    grip = [(0.0012, 0.030), (0.0029, 0.034), (0.0037, 0.040), (0.0037, 0.044)]
    for k in range(8):                                                       # grooves for the fingers
        z = 0.046 + 0.004 * k
        grip += [(0.0031, z), (0.0031, z + 0.0015), (0.0037, z + 0.002), (0.0037, z + 0.0035)]
    a.lathe(grip + [(0.0037, 0.080), (0.0027, 0.085), (0.0, 0.085)], (0, 0, 0), "brass_old", rot=X, segs=10)
    a.lathe([(0.0023, 0.083), (0.0025, 0.087), (0.0019, 0.100), (0.0016, 0.124), (0.0011, 0.127), (0.0010, 0.148), (0.0, 0.150)], (0, 0, 0), "steel_dark", rot=X, segs=8)
    n0 = len(a.bm.faces)
    t = bmesh.new()
    kite = ((0.111, 0.0008), (0.119, 0.0140), (0.137, 0.0190), (0.150, 0.0170), (0.146, 0.0008))
    for q in range(4):
        R = Matrix.Rotation(PI / 4 + q * PI / 2, 4, "X")
        A, B = [[t.verts.new(R @ Vector((x, s * 0.0003, r))) for x, r in kite] for s in (-1, 1)]
        t.faces.new(A[::-1])
        t.faces.new(B)
        for i in range(5):
            j = (i + 1) % 5
            t.faces.new((A[i], A[j], B[j], B[i]))
    a.add(t, "plastic_white")
    mark(a, n0, 1)
    a.close()
    return a, Matrix.Identity(4), [], 512, (0.5, -1.0, 0.35)


SLOTS = {"SM_Dorm_Dart": ["Flights"]}                                         # slot 0 is the baked set, slot 1 the flights (tinted a player in code)


def build(make):
    a, frame, boxes, tex, cam = make()
    name, o = a.name, list(a.things.values())[0][1]
    dc.dress(a)
    ob = Asset.finish(a, tex=tex, preview=False)
    me = ob.data
    slot = [d.value for d in me.attributes["slot"].data]
    me.transform(frame @ Matrix.Translation(-o))
    for i, n in enumerate(SLOTS.get(name, []), 1):
        m = me.materials[0].copy()
        m.name = n
        me.materials.append(m)
        for p, s in zip(me.polygons, slot):
            if s == i:
                p.material_index = i
    for k in ("grp", "iuv", "slot"):
        if k in me.attributes:
            me.attributes.remove(me.attributes[k])
    pr.export(ob, name, boxes)
    lo, hi = [[f(v.co[i] for v in me.vertices) for i in range(3)] for f in (min, max)]
    print("[G323] %s: %d tris, x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f m, slots %s" % (
        name, sum(len(p.vertices) - 2 for p in me.polygons), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], [m.name for m in me.materials]))
    if os.environ.get("DORM_PREVIEW"):
        kit.shoot(name, (lo, hi), cam, lens=60)


# -- where they stood ------------------------------------------------------------------------------------------------
def unreal(M):
    """A Blender frame in the building (metres) -> Unreal location (cm) and rotation (pitch, yaw, roll in degrees). Unreal flips Y."""
    S = Matrix.Diagonal((1, -1, 1, 1))
    U = S @ M @ S
    x, y, z = [Vector((U[0][i], U[1][i], U[2][i])) for i in range(3)]
    pitch, yaw, roll = math.asin(max(-1, min(1, x.z))), math.atan2(x.y, x.x), math.atan2(-y.z, z.z)
    cp, sp, cy, sy, cr, sr = math.cos(pitch), math.sin(pitch), math.cos(yaw), math.sin(yaw), math.cos(roll), math.sin(roll)
    back = (Vector((cp * cy, cp * sy, sp)), Vector((sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp)), Vector((-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp)))
    assert all((p - q).length < 1e-4 for p, q in zip((x, y, z), back)), "not Unreal's rotator"
    return [round(v * 100, 2) for v in U.to_translation()], [round(math.degrees(v), 3) for v in (pitch, yaw, roll)]


def place():
    cells = {2: [dc.at("saz", 0.10, 3.58, 0, "L")], 6: [dc.wall_o("dartboard", 0.82, 1.72)]}      # as they stood in CELLS
    keep, dc.CELLS = dc.CELLS, cells
    try:
        put = dict(dc.places([2, 6], False))
    finally:
        dc.CELLS = keep
    for name, M in (("SM_Dorm_Baglama", put["saz"] @ LEAN), ("SM_Dorm_DartBoard", put["dartboard"] @ T3(FACE, 0, 0))):
        loc, rot = unreal(M)
        print("[G323] PLACE %s: location (%.2f, %.2f, %.2f) cm, rotation pitch %.3f yaw %.3f roll %.3f" % (name, *loc, *rot))
    print("[G323] PLACE floor Z %.1f cm, double ring outer radius %.1f cm, printed disc %.1f cm" % (dc.FLOOR * 100, 17.0, BOARD_R * 100))


def main():
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for k, make in (("baglama", baglama), ("board", board), ("dart", dart)):
        if not arg or k in arg:
            build(make)
    place()


if __name__ == "__main__":
    main()
