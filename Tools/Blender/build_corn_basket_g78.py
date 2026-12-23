"""
G-78: the corn basket, woven of flat splints round upright staves, and the bench it is taken from in the farm shed.
Then cobs are dropped into the basket one after the other (rigid bodies); where each came to rest is where the game shows it.

  blender --background --factory-startup --python Tools/Blender/build_corn_basket_g78.py -- [basket] [rack] [drop] [bake]
      -> SourceArt/Art/Props/Goods (fbx, textures), pictures in Saved/GoodsPreview;
      drop: Source/RocketYard/WorkStations/CornBasketCobs.h
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("DORM_PREVIEW", "1")
import build_tuktuk_g79 as tt                                                                      # noqa: E402
import dorm_detail_kit as kit                                                                      # noqa: E402
from dorm_detail_kit import style                                                                  # noqa: E402

PI = math.pi
OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "Props", "Goods")
kit.PREVIEW = os.path.join(kit.ROOT, "Saved", "GoodsPreview")
style("bk_splint", kind="wood", a="#C79A5C", b="#9A6D3A", under="#E3C48E", wear=0.35, rough=0.72, bump=0.45, grime=0.35)
style("bk_stave", kind="wood", a="#AE7F47", b="#7F5529", under="#D9B57C", wear=0.35, rough=0.74, bump=0.5, grime=0.45)
style("bk_hoop", kind="wood", a="#8C5F34", b="#643F1F", under="#C99C63", wear=0.55, rough=0.62, bump=0.4, grime=0.3)
style("bk_cord", kind="plain", a="#D8C08F", b="#A98A58", under="#EBDCB6", wear=0.3, rough=0.85, bump=0.4)
style("bk_bench", kind="wood", a="#8F7A5E", b="#5F4B36", under="#C2AC88", wear=0.5, rough=0.8, bump=0.9, grime=0.5)

H, R0, R1, STAVES, BANDS = 0.330, 0.168, 0.232, 22, 7                                              # inside height, radius of floor and rim
COBS, COB = 20, 1.06                                                                               # so many go in; how much bigger than its model a cob is in there (a loose one: 1.16)

COBS_H = '''// G-78: where the cobs lie in the basket, from the first one that goes in to the last (cm, from the middle of the basket's underside).
// Written by Tools/Blender/build_corn_basket_g78.py (drop): each cob really fell onto the ones before it.
#pragma once

#include "CoreMinimal.h"

namespace CornBasket
{
	constexpr float CobScale = %.2ff;
	struct FCob { FVector3f At; FQuat4f Rot; };
	inline const FCob Cobs[] = {
%s
	};
}
'''


def rad(z):
    return R0 + (R1 - R0) * max(0.0, z / H) ** 0.75


def strip(a, ring, mat, across):
    """A closed or open band: ring = list of 4-point sections, grain along it"""
    t = bmesh.new()
    rows = [[t.verts.new(p) for p in sec] for sec in ring]
    n, closed = len(rows), across == "closed"
    for i in range(n if closed else n - 1):
        p, q = rows[i], rows[(i + 1) % n]
        for k in range(4):
            t.faces.new((p[k], p[(k + 1) % 4], q[(k + 1) % 4], q[k]))
    if not closed:
        t.faces.new(rows[0])
        t.faces.new(list(reversed(rows[-1])))
    at = {}
    run = 0.0
    for i, r in enumerate(rows):
        run += (r[0].co - rows[i - 1][0].co).length if i else 0.0
        for k, v in enumerate(r):
            at[v] = (run, 0.02 * k, 0.0)
    a.add(t, mat, pc=lambda v: at[v])


def hoop(a, z0, z1, off, thick, mat, segs=36):
    strip(a, [[Vector((r * math.cos(g), r * math.sin(g), z)) for r, z in ((rad(z0) + off, z0), (rad(z1) + off, z1), (rad(z1) + off + thick, z1), (rad(z0) + off + thick, z0))]
              for g in (2 * PI * i / segs for i in range(segs))], mat, "closed")


def basket(a):
    n = STAVES * 2
    for b in range(BANDS):                                                                         # the weave: over one stave, under the next, the other way round in the next row
        z0 = 0.022 + b * 0.0405
        z1, s = z0 + 0.036, 1 if b % 2 else -1
        wob = a.rng.uniform(0, 6.28)
        sec = []
        for i in range(n):
            g = 2 * PI * i / n
            o, dz = s * 0.0052 * math.cos(STAVES * g / 2), 0.0016 * math.sin(3 * g + wob)
            sec.append([Vector(((rad(z) + o + t) * math.cos(g), (rad(z) + o + t) * math.sin(g), z + dz)) for z, t in ((z0, -0.0016), (z1, -0.0016), (z1, 0.0016), (z0, 0.0016))])
        strip(a, sec, "bk_splint", "closed")
    for i in range(STAVES):
        g, w = 2 * PI * i / STAVES, 0.0135 + a.rng.uniform(-0.001, 0.001)
        out, side = Vector((math.cos(g), math.sin(g), 0)), Vector((-math.sin(g), math.cos(g), 0))
        zs = [0.004, 0.06, 0.14, 0.23, H - 0.006]
        strip(a, [[out * (rad(z) + t) + side * (q * w * (0.86 + 0.5 * z)) + Vector((0, 0, z)) for q, t in ((-1, -0.0017), (1, -0.0017), (1, 0.0017), (-1, 0.0017))] for z in zs], "bk_stave", "open")
    hoop(a, 0.0, 0.026, 0.0045, 0.005, "bk_hoop")
    hoop(a, H - 0.034, H, 0.006, 0.0065, "bk_hoop")
    hoop(a, H - 0.034, H, -0.0115, 0.0055, "bk_hoop")
    for i in range(STAVES):                                                                        # the rim is lashed between the staves
        g = 2 * PI * (i + 0.5) / STAVES
        r, z = rad(H - 0.017), H - 0.017
        with a.at_turn(g):
            a.box((0.0275, 0.0085, 0.0405), (r + 0.0005, 0, z), "bk_cord", rot=(0.28, 0.13, 0), bevel=0.0)
    for k in range(7):                                                                             # the floor: splints crossed
        y = -0.138 + 0.046 * k
        L = 2 * math.sqrt(max(0.0, (R0 - 0.004) ** 2 - (abs(y) + 0.02) ** 2))
        a.box((L, 0.040, 0.004), (0, y, 0.0075), "bk_splint", bevel=0.0)
        a.box((0.040, L, 0.004), (y, 0, 0.0115), "bk_stave", bevel=0.0)
    for s in (-1, 1):                                                                              # two bent handles, their ends down between hoop and staves
        pts = []
        for k in range(15):
            t = k / 14
            u = (t - 0.5) * 2
            x = 0.078 * (u if abs(u) < 0.72 else math.copysign(0.72 + (abs(u) - 0.72) * 0.35, u)) / 0.82
            z = H + 0.052 * math.sqrt(max(0.0, 1 - (min(abs(u), 0.72) / 0.72) ** 2.4)) - max(0.0, abs(u) - 0.72) / 0.28 * 0.105
            pts.append(Vector((x, s * (rad(min(z, H)) + 0.0165), z)))
        a.tube(pts, 0.0088, "bk_hoop", segs=11)
        for x in (-0.072, 0.072):
            a.box((0.026, 0.010, 0.014), (x * 0.98, s * (rad(H - 0.05) + 0.021), H - 0.056), "bk_cord", bevel=0.0)


def rack(a):
    """Low bench along x: two piles of baskets stand on it"""
    L, D, Z = 1.24, 0.56, 0.38
    for i in range(4):
        a.box((L + a.rng.uniform(-0.02, 0.02), 0.128, 0.028), (a.rng.uniform(-0.008, 0.008), -D / 2 + 0.07 + 0.139 * i, Z), "bk_bench", rot=(0, a.rng.uniform(-0.004, 0.004), a.rng.uniform(-0.008, 0.008)), bevel=0.004, warp=0.003, cuts=2)
        for x in (-0.50, 0.50):
            for o in (-0.028, 0.028):
                a.bolt((x + o * 0.6, -D / 2 + 0.07 + 0.139 * i + o, Z + 0.0145), "bk_hoop", (0, 0, 1), 0.005)
    for x in (-0.50, 0.50):
        a.box((0.07, D - 0.04, 0.055), (x, 0, Z - 0.043), "bk_bench", bevel=0.005)
        for s in (-1, 1):
            a.box((0.062, 0.062, Z - 0.02), (x, s * (D / 2 - 0.065), (Z - 0.02) / 2), "bk_bench", rot=(s * 0.05, 0, 0), bevel=0.006)
        a.box((0.03, D - 0.10, 0.07), (x + 0.012, 0, 0.13), "bk_bench", bevel=0.004)
    a.box((1.02, 0.03, 0.075), (0, 0, 0.13), "bk_bench", bevel=0.004, warp=0.002, cuts=1)


class Part(tt.Light):
    """at_turn(g): what is added inside is turned round z"""
    class _T:
        def __init__(self, a, g): self.a, self.g = a, g
        def __enter__(self): self.a.spin = Matrix.Rotation(self.g, 4, "Z")
        def __exit__(self, *_): self.a.spin = None
    spin = None

    def at_turn(self, g):
        return Part._T(self, g)

    def add(self, tmp, mat, loc=(0, 0, 0), rot=(0, 0, 0), smooth=False, pc=None):
        if self.spin is not None:
            r = rot if isinstance(rot, Matrix) else Euler(rot, "XYZ").to_matrix().to_4x4()
            m = self.spin @ Matrix.Translation(Vector(loc)) @ r
            loc, rot = m.translation, m.to_3x3().to_4x4()
        super().add(tmp, mat, loc, rot, smooth, pc)


# -- cobs, one after the other -----------------------------------------------------------------------------------------
def baked(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(os.path.join(OUT, "Textures", "T_%s_BC.png" % name))
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.7
    m.node_tree.links.new(t.outputs[0], b.inputs["Base Color"])
    return m


def drop(picture=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SM_Goods_Corn.fbx"))
    cob = [o for o in sc.objects if o.type == "MESH"][0]
    bpy.context.view_layer.update()
    me = cob.data.copy()
    me.transform(cob.matrix_world)
    bpy.data.objects.remove(cob)
    lo = Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
    hi = Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
    print("[G78] cob model %s..%s" % (lo[:], hi[:]))
    hull = bmesh.new()                                                                             # what it collides with: seven rings of eight
    prof = ((-0.150, 0.010), (-0.125, 0.034), (-0.06, 0.038), (0.03, 0.036), (0.08, 0.030), (0.125, 0.012))
    rows = [[hull.verts.new((x * COB, r * COB * math.cos(PI * k / 4), r * COB * math.sin(PI * k / 4))) for k in range(8)] for x, r in prof]
    for p, q in zip(rows, rows[1:]):
        for k in range(8):
            hull.faces.new((p[k], p[(k + 1) % 8], q[(k + 1) % 8], q[k]))
    hull.faces.new(rows[0]), hull.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(hull, faces=hull.faces)
    hm = bpy.data.meshes.new("hull")
    hull.to_mesh(hm)
    w = bmesh.new()                                                                                # the basket's inside, its wall 6 cm thick so that nothing slips through
    prof = [(0.0, 0.016), (rad(0.02) - 0.012, 0.016)] + [(rad(H * i / 5) - 0.012, H * i / 5) for i in range(1, 6)] + [(rad(H) + 0.06, H), (R0 + 0.06, -0.06), (0.0, -0.06)]
    rings = [[w.verts.new((r * math.cos(2 * PI * k / 28), r * math.sin(2 * PI * k / 28), z)) for k in range(28)] if r > 0 else [w.verts.new((0, 0, z))] for r, z in prof]
    for p, q in zip(rings, rings[1:]):
        for k in range(28):
            f = [p[k % len(p)], q[k % len(q)], q[(k + 1) % len(q)], p[(k + 1) % len(p)]]
            w.faces.new(list(dict.fromkeys(f)))
    bmesh.ops.recalc_face_normals(w, faces=w.faces)
    wm = bpy.data.meshes.new("wall")
    w.to_mesh(wm)
    bpy.ops.rigidbody.world_add()
    sc.rigidbody_world.substeps_per_frame, sc.rigidbody_world.solver_iterations = 20, 30
    sc.render.fps = 60
    last = 150
    sc.rigidbody_world.point_cache.frame_start, sc.rigidbody_world.point_cache.frame_end = 1, last

    def body(name, mesh, kind, shape):
        o = bpy.data.objects.new(name, mesh)
        sc.collection.objects.link(o)
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.rigidbody.object_add(type=kind)
        o.select_set(False)
        o.rigid_body.collision_shape, o.rigid_body.friction, o.rigid_body.restitution = shape, 0.55, 0.0
        o.rigid_body.use_margin, o.rigid_body.collision_margin = True, 0.001
        o.rigid_body.linear_damping, o.rigid_body.angular_damping = 0.25, 0.45
        return o

    body("basket", wm, "PASSIVE", "MESH")
    rng, lie, tries = random.Random(78), [], 0
    while len(lie) < COBS and tries < 160:
        tries += 1
        sc.frame_set(1)
        o = body("cob%d" % tries, hm, "ACTIVE", "CONVEX_HULL")
        o.rigid_body.mass = 0.3
        r, g = 0.10 * math.sqrt(rng.random()), rng.uniform(0, 2 * PI)
        top = max([m.translation.z for m in lie], default=0.10)
        tilt = rng.uniform(-0.5, 0.5) if len(lie) > 8 else rng.choice((-1, 1)) * rng.uniform(0.5, 1.2)
        o.matrix_world = Matrix.Translation((r * math.cos(g), r * math.sin(g), max(0.24, top + 0.16))) @ Euler((rng.uniform(0, 6.28), tilt, rng.uniform(0, 6.28))).to_matrix().to_4x4()
        bpy.context.view_layer.update()
        for f in range(1, last + 1):
            sc.frame_set(f)
        m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()
        ends = [m @ Vector((x * COB, 0, 0)) for x in (-0.15, 0.125)]
        far = max(math.hypot(e.x, e.y) for e in ends)
        good = min(e.z for e in ends) > 0.02 and max(e.z for e in ends) < 0.47 and far < 0.265 and math.hypot(m.translation.x, m.translation.y) < 0.20
        sc.frame_set(1)
        if not good:
            bpy.data.objects.remove(o)
            continue
        o.matrix_world = m
        o.rigid_body.type = "PASSIVE"
        bpy.context.view_layer.update()
        lie.append(m)
    print("[G78] %d cobs lie in it after %d tries, the highest end at %.2f m" % (len(lie), tries, max(max((m @ Vector((x * COB, 0, 0))).z for x in (-0.15, 0.125)) for m in lie)))
    rows = []
    for m in lie:                                                                                  # Unreal: cm, y the other way round
        q, t = m.to_quaternion(), m.translation
        rows.append(dict(at=[round(100 * t.x, 2), round(-100 * t.y, 2), round(100 * t.z, 2)], quat=[round(-q.x, 5), round(q.y, 5), round(-q.z, 5), round(q.w, 5)]))
    if picture:
        me.materials.clear()
        me.materials.append(baked("Goods_Corn"))
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SM_Goods_CornBasket.fbx"))
        ob = [o for o in bpy.context.selected_objects if o.type == "MESH"][0]
        ob.data.materials.clear()
        ob.data.materials.append(baked("Goods_CornBasket"))
        for o in list(sc.objects):
            if o.name.startswith("cob") or o.name.startswith("basket"):
                bpy.data.objects.remove(o)
        for i, m in enumerate(lie):
            o = bpy.data.objects.new("show%d" % i, me)
            sc.collection.objects.link(o)
            o.matrix_world = m @ Matrix.Scale(COB, 4)
            if i + 1 in (7, 13, len(lie)):
                kit.shoot("Fill_%02d" % (i + 1), ((-0.26, -0.26, 0), (0.26, 0.26, 0.42)), (0.8, -1.0, 0.95), (760, 620))
    text = COBS_H % (COB, "\n".join("\t\t{ FVector3f(%.2ff, %.2ff, %.2ff), FQuat4f(%.5ff, %.5ff, %.5ff, %.5ff) }," % (*r["at"], *r["quat"]) for r in rows))
    open(os.path.join(kit.ROOT, "Source", "RocketYard", "WorkStations", "CornBasketCobs.h"), "w", newline="\r\n").write(text)
    return me, lie


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    kit.OUT, kit.TEX = OUT, os.path.join(OUT, "Textures")
    os.makedirs(kit.PREVIEW, exist_ok=True)
    for want, name, fn, tex, cam in (("basket", "SM_Goods_CornBasket", basket, 1024, (0.9, -1.0, 0.95)), ("rack", "SM_Farm_BasketRack", rack, 1024, (0.6, 1.2, 0.8))):
        if want in args:
            a = Part(name, 78)
            fn(a)
            print("[G78] %s: %d tris" % (name, sum(len(f.verts) - 2 for f in a.bm.faces)))
            if "bake" in args:
                a.finish(tex=tex, samples=24, preview=True, cam=cam)
    if "drop" in args:
        drop()
