"""
G-363: the fight ring round the club ship's podium, everything that is not part of the ship itself. The ship's own meshes are not touched.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_club_ring_g363.py -- [out=<folder for one picture>]
  -> SourceArt/Art/Ships/G50/SM_ClubRing_*.fbx, imported by Tools/UE5/import_club_ring_g363.py

Six posts with two velvet ropes come out from under the podium: brass arms reach out from beneath it, the posts rise at their ends. Metres, x forward,
y left (the game's y is the other way round). Origins:
  Base, Posts   the middle of the podium's top (StagePath[0]); Posts is modelled raised and sinks by SINK, then only a brass dome is left in the socket
  Rope          one of six sides: the middle between two posts at the height of the podium's top, x outwards, y along the ropes; sinks with the posts
  Stand         the floor under it, x towards the podium            Gong    where it hangs on the stand's bar (0, 0, GONG_Z)
  Lamp_*        the middle of a lamp, a little bigger than the dark one of the stand: laid over it when a round is won
  Glove_*       the wrist, fingers +z, thumb +x, a right hand; the left one is it with x turned round
  Card_*        its middle, the front looks to +x                    Star    its middle, flat to +x
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from build_ship_casino_g50 import *  # noqa: E402,F403
from build_ship_casino_g50 import small_parts, tidy  # noqa: E402

PI = math.pi
R, SINK, FLOOR = 1.64, 1.40, -0.322             # ClubRing.cpp: RingRadius, SinkDepth
STEPS = math.radians(39)                        # the podium's steps: the ropes there are one side, no post stands in the way
POST = [STEPS + math.radians(30 + 60 * q) for q in range(6)]
HALF = R * math.sin(PI / 6)                     # half a side
APO = R * math.cos(PI / 6)                      # the ropes' distance from the middle
ROSE, PINKY, HONEY = lin("#B0186A", 1.5), lin("#FF3CA0", 1.35), lin("#FFC23C", 1.35)
SILVER = lin("#C8CCD4", 1.5)
RED, BLUE = "#C4161C", "#1B4FC4"
GONG_Z, LAMP_Z, LAMPS = 1.60, 1.74, (0.20, 0.33)


def at(a, r, z=0.0):
    return V((r * math.cos(a), r * math.sin(a), z))


def base(k):
    for a in POST:
        M = Matrix.Rotation(a, 3, "Z")
        k.box(at(a, 1.47, FLOOR + 0.016), (0.32, 0.075, 0.030), BRASS, GOLD, rot=M, bevel=0.006)
        k.box(at(a, 1.47, FLOOR + 0.033), (0.30, 0.022, 0.008), BRASS, lin("#8A6420", 1.2), rot=M, bevel=0.002)
        k.lathe([(0.072, 0.0), (0.112, 0.0), (0.112, 0.022), (0.098, 0.036), (0.072, 0.036), (0.068, 0.030), (0.068, -0.10)], at(a, R, FLOOR), BRASS, GOLD, 26)
        k.lathe([(0.068, -0.03), (0, -0.03)], at(a, R, FLOOR), FABRIC, lin("#120A14", 1.0), 18)
    for q in range(6):                          # the slots the ropes come out of
        m = STEPS + math.radians(60 * q)
        M = Matrix.Rotation(m, 3, "Z")
        up = 0.11 if q == 0 else 0.0            # over the lower step, over the floor
        for s in (-1, 1) if q == 0 else (0,):
            c, w = (at(m, APO), 2 * HALF - 0.24) if s == 0 else (at(m, APO) + M @ V((0, s * (HALF + 0.43 - 0.12) / 2, 0)), HALF - 0.43 - 0.12)
            k.box(c + V((0, 0, FLOOR + 0.004)), (0.075, w, 0.008), BRASS, GOLD, rot=M, bevel=0.002)
            k.box(c + V((0, 0, FLOOR + 0.0085)), (0.045, w - 0.03, 0.002), FABRIC, lin("#120A14", 1.0), rot=M, bevel=0)
        if q == 0:                              # on top of the upper step (z .22 over the deck)
            k.box(at(m, APO, -0.33 + 0.223), (0.075, 0.80, 0.006), BRASS, GOLD, rot=M, bevel=0.002)
            k.box(at(m, APO, -0.33 + 0.2265), (0.045, 0.77, 0.002), FABRIC, lin("#120A14", 1.0), rot=M, bevel=0)


def posts(k):
    for a in POST:
        b = at(a, R)
        k.lathe([(0.062, FLOOR), (0.062, FLOOR + 0.20), (0.050, FLOOR + 0.22)], b, BRASS, GOLD, 20)
        k.lathe([(0.050, FLOOR + 0.20), (0.054, FLOOR + 0.26), (0.057, 0.30), (0.056, 0.94), (0.048, 0.98)], b, FABRIC, ROSE, 20)
        for z in (0.02, 0.50, 0.88):
            k.lathe([(0.055, -0.026), (0.064, -0.020), (0.068, 0.0), (0.064, 0.020), (0.055, 0.026)], b + V((0, 0, z)), BRASS, GOLD, 20)
        for z in (0.50, 0.88):                  # the rings the ropes hang in
            for s in (-1, 1):
                d = V((math.cos(a + s * math.radians(120)), math.sin(a + s * math.radians(120)), 0))
                k.pipe([b + d * 0.058 + V((0, 0, z)), b + d * 0.095 + V((0, 0, z))], 0.016, BRASS, GOLD, 8, caps=True)
        k.lathe([(0.050, 0.97), (0.060, 0.985), (0.060, 0.995), (0.040, 1.005)], b, BRASS, GOLD, 20)
        k.ball(b + V((0, 0, 1.03)), 0.056, BRASS, GOLD, 18)


def rope(k):
    for z, tint in ((0.50, PINKY), (0.88, HONEY)):
        n, P = 18, []
        for w in range(n + 1):
            u = w / n
            P.append(V((0, (HALF - 0.085) * (2 * u - 1), z - 0.030 * math.sin(PI * u))))
        k.pipe(P, 0.022, FABRIC, tint, 12)
        for s in (-1, 1):                       # brass ends
            k.pipe([V((0, s * (HALF - 0.125), z - 0.007)), V((0, s * (HALF - 0.080), z))], 0.027, BRASS, GOLD, 12, caps=True)


def stand(k):
    k.lathe([(0.24, 0), (0.24, 0.025), (0.21, 0.035), (0.10, 0.05), (0.035, 0.09), (0.026, 0.2), (0.026, 1.72), (0.045, 1.74), (0.045, 1.80), (0.025, 1.84), (0, 1.86)], V((0, 0, 0)), BRASS, GOLD, 28)
    k.pipe([V((0, -0.40, 1.66)), V((0, 0.40, 1.66))], 0.018, BRASS, GOLD, 12, caps=True)
    for s in (-1, 1):
        k.ball(V((0, s * 0.41, 1.66)), 0.030, BRASS, GOLD, 14)
    b = V((0.0, 0, 0.92))                       # the bowl for the money, open to the podium
    k.lathe([(0.028, -0.05), (0.05, -0.01), (0.13, 0.03), (0.20, 0.10), (0.225, 0.19), (0.232, 0.195), (0.222, 0.20), (0.19, 0.10), (0.12, 0.045), (0, 0.035)], b, BRASS, SILVER, 34)
    for s, tint in ((-1, RED), (1, BLUE)):      # y > 0 is the blue side
        for y in LAMPS:
            p = V((0, s * y, LAMP_Z))
            k.lathe([(0.020, -0.07), (0.022, -0.05), (0.050, -0.030), (0.054, -0.018), (0.046, -0.005)], p, BRASS, GOLD, 18)
            k.ball(p + V((0, 0, 0.012)), 0.040, GLOW, shade(lin(tint), 0.10), 16)
        for y in (0.13, 0.27):                  # hooks for the gloves
            k.pipe([V((0.0, s * y + s * 0.03, 1.655)), V((0.03, s * y + s * 0.03, 1.60)), V((0.055, s * y + s * 0.03, 1.585)), V((0.075, s * y + s * 0.03, 1.61))], 0.006, BRASS, GOLD, 7)


def gong(k):
    """Hangs on two cords; its middle 34 cm under the bar, the face to the podium."""
    c = V((0.09, 0, -0.33))
    for s in (-1, 1):
        k.pipe([V((0.0, s * 0.11, 0.055)), c + V((-0.005, s * 0.105, 0.165))], 0.006, FABRIC, ROSE, 7)
    k.lathe([(0, 0.022), (0.03, 0.030), (0.05, 0.030), (0.062, 0.016), (0.10, 0.013), (0.17, 0.010), (0.200, 0.004), (0.208, -0.012), (0.205, -0.03), (0.19, -0.03), (0.185, -0.012), (0, -0.008)], c, BRASS, lin("#D89A3C", 1.4), 40, rot=(0, PI / 2, 0))


def lamp(tint):
    return lambda k: k.ball(V((0, 0, 0.012)), 0.043, GLOW, shade(lin(tint), 1.3), 16)


def star(k):
    P = [(0, (0.050 if q % 2 == 0 else 0.022) * math.sin(q * PI / 5), (0.050 if q % 2 == 0 else 0.022) * math.cos(q * PI / 5)) for q in range(10)]
    for s in (-1, 1):
        for q in range(10):
            k.poly([(s * 0.014, 0, 0), P[q], P[(q + 1) % 10]], GLOW, shade(lin("#FFD23C"), 1.0 if q % 2 else 0.75), (s, 0, 0))


def lay(k, me, tint_of, M=Matrix(), smooth=True):
    """A Blender mesh into the kit; tint_of: material index -> (slot, tint)."""
    me.calc_loop_triangles()
    N = [(M.to_3x3() @ v.normal).normalized() for v in me.vertices]
    if smooth:                                                 # shared corners, or the light breaks at every face
        slot, tint = tint_of[0]
        b = len(k.v)
        for v in me.vertices:
            p = M @ v.co
            k.v.append(p)
            k.uv.append((p.x, p.z))
            k.uv1.append((0.0, 0.0))
            k.col.append((*tint, 1.0))
        for p in me.polygons:
            k.f.append(tuple(b + i for i in p.vertices))
            k.slot.append(kit.SLOTS.index(slot))
            k.smooth.append(True)
        return
    for p in me.polygons:
        slot, tint = tint_of[p.material_index]
        q = [M @ me.vertices[i].co for i in p.vertices]
        k.poly(q, slot, tint, sum((N[i] for i in p.vertices), V((0, 0, 0))), smooth=smooth)


def glove(tint):
    def f(k):
        def ball(c, r):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=20, location=c)
            bpy.context.object.scale = r
            return bpy.context.object
        obs = [ball((0.004, 0.0, 0.150), (0.098, 0.082, 0.098)), ball((0.0, -0.040, 0.165), (0.088, 0.062, 0.078)), ball((0.0, 0.006, 0.085), (0.080, 0.072, 0.080)),
               ball((0.082, -0.036, 0.115), (0.036, 0.040, 0.068))]
        bpy.ops.object.select_all(action="DESELECT")
        for o in obs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = obs[0]
        bpy.ops.object.join()
        ob = bpy.context.object
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        r = ob.modifiers.new("r", "REMESH")
        r.mode, r.voxel_size = "VOXEL", 0.0055
        s = ob.modifiers.new("s", "SMOOTH")
        s.factor, s.iterations = 0.6, 5
        d = ob.modifiers.new("d", "DECIMATE")
        d.ratio = 0.16
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        for p in me.polygons:
            p.material_index = 0
        lay(k, me, {0: (VARNISH, lin(tint, 1.25))})
        bpy.data.objects.remove(ob)
        IV = lin("#EFE6D2", 1.1)
        k.lathe([(0.076, 0.062), (0.084, 0.03), (0.090, -0.052), (0.080, -0.054), (0.070, -0.02), (0.05, 0.01)], V((0, 0, 0)), FABRIC, IV, 26)
        for z, rr in ((-0.052, 0.088), (0.060, 0.078)):
            k.lathe([(rr - 0.004, z - 0.008), (rr + 0.006, z - 0.004), (rr + 0.006, z + 0.004), (rr - 0.004, z + 0.008)], V((0, 0, 0)), VARNISH, lin(tint, 0.8), 26)
        k.pipe([V((0.02 * s, 0.085 - 0.004 * w, -0.03 + 0.022 * w)) for w in range(4) for s in ((-1, 1) if w % 2 == 0 else (1, -1))], 0.0035, FABRIC, W1, 5)      # laces
    return f


def card(n):
    def f(k):
        k.box((0, 0, 0), (0.012, 0.50, 0.40), VARNISH, lin("#F5EFE0", 1.3), bevel=0)
        for y, z, a, b in ((0, 0.208, 0.54, 0.018), (0, -0.208, 0.54, 0.018), (0.259, 0, 0.018, 0.40), (-0.259, 0, 0.018, 0.40)):
            k.box((0, y, z), (0.020, a, b), BRASS, GOLD, bevel=0.003)
        c = bpy.data.curves.new("n", "FONT")
        c.body, c.size, c.align_x, c.align_y, c.extrude, c.offset = str(n), 0.42, "CENTER", "CENTER", 0.002, 0.010
        ob = bpy.data.objects.new("n", c)
        bpy.context.scene.collection.objects.link(ob)
        bpy.context.view_layer.update()
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        for p in me.polygons:
            p.material_index = 0
        for s in (1, -1):
            M = Matrix.Translation((s * 0.008, 0, 0)) @ Matrix.Rotation(s * PI / 2, 4, "Z") @ Matrix.Rotation(PI / 2, 4, "X")
            lay(k, me, {0: (VARNISH, ROSE)}, M, smooth=False)
        bpy.data.objects.remove(ob)
    return f


PARTS = {"SM_ClubRing_Base": base, "SM_ClubRing_Posts": posts, "SM_ClubRing_Rope": rope, "SM_ClubRing_Stand": stand, "SM_ClubRing_Gong": gong, "SM_ClubRing_Lamp_Red": lamp(RED),
         "SM_ClubRing_Lamp_Blue": lamp(BLUE), "SM_ClubRing_Glove_Red": glove(RED), "SM_ClubRing_Glove_Blue": glove(BLUE), "SM_ClubRing_Card_1": card(1), "SM_ClubRing_Card_2": card(2),
         "SM_ClubRing_Card_3": card(3), "SM_ClubRing_Star": star}

if __name__ == "__main__":
    only = [a[5:] for a in sys.argv if a.startswith("only=")]   # only=Glove: just those
    small_parts({n: f for n, f in PARTS.items() if not only or any(o in n for o in only)})
