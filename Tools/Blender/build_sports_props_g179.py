"""
Dorm island (G-179): what the referee holds and what the two teams wear.

  blender --background --factory-startup --python Tools/Blender/build_sports_props_g179.py -- [--tex=512]

SM_Dorm_RefWhistle            a small worn metal whistle on a cord, 5 cm; origin: where thumb and index hold it, the mouthpiece looks to +X, up is +Z
SM_Dorm_RefCard_Yellow/_Red   cardboard, painted by hand, 9 x 12 cm; origin: the middle of the lower edge, upright along +Z, its front to +X
SM_Dorm_TeamBand_Red/_Blue    a cloth tied round the upper arm; origin: the middle of the arm, +Z along the bone to the shoulder, the knot on +X (outside).
                              The same in front and behind, so one mesh fits both arms. Its inside is the sleeve half way down the arm (SLEEVE)
All five share one baked set (T_Dorm_RefParts). They are built several times as big, for the wear of the kit's paint has the size of furniture.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from dorm_detail_kit import Asset, shoot, style

# how far the widest sleeve of the jumpsuit, the work shirt, the T-shirt, the striped shirt and the sweatshirt reaches from the bone (cm), every 30 degrees from
# 15 on; 0 = ahead, 90 = away from the body when the arm hangs, 270 = to the body
SLEEVE = (9.8, 9.4, 9.4, 9.4, 9.4, 9.8, 11.6, 12.6, 12.7, 12.7, 12.6, 11.6)
HIGH = 7.0
BIG, BIG_BAND = 6.0, 1.6
cm = 0.01


def styles():
    style("whistle", like="steel", a="#A9A79C", b="#7E7B70", under="#CFCDC4", wear=0.75, rough=0.38, metal=0.9, rust=0.30)
    style("hole", kind="plain", a="#141312", b="#0D0C0C", under="#141312", wear=0.0, rough=0.9, bump=0.0)
    style("cord", like="rope", a="#4C4640", b="#332F2B", under="#6F675C")
    style("card_yellow", kind="plain", a="#D8AE36", b="#BE9327", under="#A98F66", wear=0.85, rough=0.85, bump=0.30)
    style("card_red", kind="plain", a="#B23A2C", b="#962D22", under="#A98F66", wear=0.85, rough=0.85, bump=0.30)
    style("cloth_red", like="cloth_canvas", a="#B4493C", b="#8F342A", under="#CC8176", wear=0.45, bump=0.30)
    style("cloth_blue", like="cloth_canvas", a="#456F9E", b="#325780", under="#86A3C2", wear=0.45, bump=0.30)


def whistle(a, at, k):
    V = lambda x, y, z: at + Vector((x, y, z)) * cm * k
    q = cm * k
    side = (math.pi / 2, 0, 0)
    a.cyl(1.05 * q, 1.42 * q, V(0, 0, 0), "whistle", rot=side, segs=18, bevel=0.07 * q)                       # the chamber with the pea
    for s in (1, -1):
        a.cyl(0.80 * q, 0.06 * q, V(0, s * 0.735, 0), "whistle", rot=side, segs=14)                             # its pressed lids
    a.box((3.55 * q, 1.42 * q, 0.62 * q), V(2.10, 0, 0.73), "whistle", bevel=0.09 * q, segs=1)                 # the mouthpiece
    a.box((0.34 * q, 1.56 * q, 0.78 * q), V(3.35, 0, 0.73), "whistle", bevel=0.08 * q)                         # the edge the teeth hold
    a.box((0.55 * q, 1.02 * q, 0.10 * q), V(0.88, 0, 1.035), "hole", bevel=0)                                   # the window
    a.box((0.10 * q, 1.10 * q, 0.16 * q), V(0.55, 0, 1.06), "whistle", bevel=0.02 * q, rot=(0, 0.5, 0))
    a.box((0.02 * q, 1.02 * q, 0.30 * q), V(3.88, 0, 0.73), "hole", bevel=0)
    ring = [V(-1.32 + 0.36 * math.cos(t), 0, 0.10 + 0.36 * math.sin(t)) for t in (2 * math.pi * i / 10 for i in range(10))]
    a.tube(ring, 0.075 * q, "steel_rusty", segs=5, closed=True)
    cord = [(-1.55, 0, 0.10), (-2.0, 0.35, -0.9), (-2.35, 0.85, -2.8), (-2.30, 1.05, -5.0), (-2.25, 0.35, -6.6), (-2.25, -0.45, -6.5), (-2.35, -1.0, -4.8), (-2.30, -0.75, -2.6), (-1.95, -0.30, -0.8)]
    a.tube([V(*p) for p in cord], 0.13 * q, "cord", segs=5, closed=True, smooth_path=2)
    a.sphere(0.24 * q, V(-1.98, 0.02, -0.85), "cord", scale=(1, 1.5, 1), u=7, v=5)


def card(a, at, mat, k, seed):
    """A bent sheet with thickness; the corners are rubbed round, one is folded"""
    q, t = cm * k, bmesh.new()
    nx, nz, w, h, thick = 6, 7, 9.0, 12.0, 0.16
    a.rng.seed(seed)
    fold = a.rng.choice((-1, 1))
    lay = []
    for s in (1, -1):
        g = []
        for j in range(nz + 1):
            row = []
            for i in range(nx + 1):
                u, v = i / nx * 2 - 1, j / nz * 2 - 1
                y, z = u * w / 2, (v + 1) * h / 2
                c = max(0.0, abs(u) + abs(v) - 1.62)                                                            # corners drawn in
                y, z = y * (1 - 0.13 * c), h / 2 + (z - h / 2) * (1 - 0.10 * c)
                x = 0.42 * (1 - u * u) + 0.55 * (v * 0.5 + 0.5) ** 2 + 0.05 * math.sin(3 * u + 5 * v + seed)     # held below, the top leans forward a little
                x += (1.5 if fold > 0 else 1.1) * max(0.0, fold * u + v - 1.35) * (1 if fold > 0 else -1)        # the dog-ear
                row.append(t.verts.new(Vector((x - 0.42 + s * thick / 2, y, z)) * q))
            g.append(row)
        lay.append(g)
    for g in lay:
        for j in range(nz):
            for i in range(nx):
                t.faces.new((g[j][i], g[j][i + 1], g[j + 1][i + 1], g[j + 1][i])).smooth = True
    rim = [((j, i), (j, i + 1)) for j in (0, nz) for i in range(nx)] + [((j, i), (j + 1, i)) for i in (0, nx) for j in range(nz)]
    for p, r in rim:
        t.faces.new((lay[0][p[0]][p[1]], lay[0][r[0]][r[1]], lay[1][r[0]][r[1]], lay[1][p[0]][p[1]]))
    a.add(t, mat, at)


def sleeve(deg):
    """Smooth through SLEEVE"""
    f = ((deg - 15) / 30) % 12
    i, u = int(f), f % 1
    p = [SLEEVE[(i + j) % 12] for j in (-1, 0, 1, 2)]
    return 0.5 * (2 * p[1] + (p[2] - p[0]) * u + (2 * p[0] - 5 * p[1] + 4 * p[2] - p[3]) * u * u + (3 * p[1] - p[0] - 3 * p[2] + p[3]) * u ** 3)


def band(a, at, mat, k, seed):
    """x = away from the body (90 degrees), y = ahead, z = up the arm"""
    q, t, n = cm * k, bmesh.new(), 30
    rows = [(-0.50, 0.05), (-0.46, 0.75), (-0.20, 0.62), (0.02, 0.92), (0.22, 0.66), (0.47, 0.78), (0.50, 0.05)]      # (height, how far off the sleeve): a cloth laid in folds
    a.rng.seed(seed)
    ph = [a.rng.uniform(0, 6.28) for _ in range(4)]
    ring = []
    for z, d in rows:
        r_ = []
        for i in range(n):
            th = 2 * math.pi * i / n                                                                            # from +x towards +y
            knot = math.exp(-(((th + math.pi) % (2 * math.pi) - math.pi) / 0.34) ** 2)                          # drawn together at the knot
            hh = HIGH * (1 - 0.50 * knot) * (1 + 0.07 * math.sin(2 * th + ph[0]) + 0.05 * math.sin(5 * th + ph[1]))
            off = d + 0.10 * math.sin(3 * th + ph[2] + 5 * z) + 0.10 * math.sin(7 * th + ph[3] - 7 * z) + 0.35 * knot * (abs(z) < 0.48)
            R = sleeve(90 - math.degrees(th)) + (max(off, 0.45) if d > 0.3 else 0.05)
            r_.append(t.verts.new(Vector((R * math.cos(th), R * math.sin(th), z * hh + 0.25 * math.sin(th + ph[1]))) * q))
        ring.append(r_)
    for A, B in zip(ring, ring[1:]):
        for i in range(n):
            t.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i])).smooth = True
    a.add(t, mat, at)
    X = sleeve(90)
    V = lambda x, y, z: at + Vector((x, y, z)) * q
    a.sphere(1.30 * q, V(X + 1.35, 0, 0.1), mat, scale=(0.80, 1.0, 1.25), rot=(0.35, 0, 0), u=10, v=7)
    a.tube([V(X + 1.35, 0.6, 1.5), V(X + 2.30, 0.9, 0.9), V(X + 2.45, 0.0, 0.2), V(X + 2.25, -0.9, -0.6)], 0.42 * q, mat, segs=6)
    for s, long_ in ((1, 5.6), (-1, 4.4)):                                                                       # the two ends hang to the elbow
        e = bmesh.new()
        m, g = 5, []
        for f in (1, -1):
            lay = []
            for j in range(m + 1):
                u = j / m
                w = 0.55 + 0.95 * min(1, u * 1.7)
                mid = Vector((X + 1.65 + 0.55 * math.sin(2.6 * u) - 0.55 * u, s * (0.55 + 1.55 * u), -0.5 - long_ * u))
                ti = 0.55 * math.sin(3 * u + s)
                lay.append([e.verts.new((mid + Vector((c * w * math.sin(ti) + f * 0.13, c * w * math.cos(ti), (0.55 * c * s if j == m else 0)))) * q) for c in (-1, 0, 1)])
            g.append(lay)
        for lay in g:
            for j in range(m):
                for i in range(2):
                    e.faces.new((lay[j][i], lay[j][i + 1], lay[j + 1][i + 1], lay[j + 1][i])).smooth = True
        rim = [((j, i), (j + 1, i)) for i in (0, 2) for j in range(m)] + [((j, i), (j, i + 1)) for j in (0, m) for i in range(2)]
        for p, r in rim:
            e.faces.new((g[0][p[0]][p[1]], g[0][r[0]][r[1]], g[1][r[0]][r[1]], g[1][p[0]][p[1]]))
        a.add(e, mat, at)


def main():
    a = Asset("SM_Dorm_RefParts", seed=179)
    styles()
    things = []
    for i, (name, k, make, dens) in enumerate((
            ("SM_Dorm_RefWhistle", BIG, lambda p, k: whistle(a, p, k), 1.0),
            ("SM_Dorm_RefCard_Yellow", BIG, lambda p, k: card(a, p, "card_yellow", k, 1), 0.50), ("SM_Dorm_RefCard_Red", BIG, lambda p, k: card(a, p, "card_red", k, 2), 0.50),
            ("SM_Dorm_TeamBand_Red", BIG_BAND, lambda p, k: band(a, p, "cloth_red", k, 3), 0.8), ("SM_Dorm_TeamBand_Blue", BIG_BAND, lambda p, k: band(a, p, "cloth_blue", k, 4), 0.8))):
        at = Vector((0, 3.0 * i, 3.0))
        a.density = dens
        make(at, k)
        things.append((name, at, k))
    ob = a.finish(tex=TEXS or 512, preview=False)
    os.remove(os.path.join(kit.OUT, ob.name + ".fbx"))                                                          # only the sheet the five are cut from
    keep = []
    for i, (name, at, k) in enumerate(things):
        me = bpy.data.meshes.new(name)
        b = bmesh.new()
        b.from_mesh(ob.data)
        bmesh.ops.delete(b, geom=[f for f in b.faces if round(f.calc_center_median().y / 3.0) != i], context="FACES")
        bmesh.ops.translate(b, vec=-at, verts=b.verts)
        bmesh.ops.scale(b, vec=(1 / k,) * 3, verts=b.verts)
        b.to_mesh(me)
        b.free()
        me.materials.append(ob.data.materials[0])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        co = [v.co for v in me.vertices]
        print("[G179] %s: %d tris, cm %s..%s" % (name, sum(len(p.vertices) - 2 for p in me.polygons), [round(100 * min(c[j] for c in co), 2) for j in range(3)], [round(100 * max(c[j] for c in co), 2) for j in range(3)]))
        keep.append(o)
    ob.hide_render = True
    for o in keep:
        o.hide_render = True
    for i, (cam, tag) in enumerate((((1, -.9, .7), "Whistle"), ((1, -.45, .2), "Yellow"), ((1, .5, .1), "Red"), ((1, -.6, .4), "Band_Red"), ((.8, .7, .1), "Band_Blue"))):
        o = keep[i]
        o.hide_render, o.location, s = False, (0, 0, 1), 10.
        o.scale = (s, s, s)
        co = [v.co * s + Vector((0, 0, 1)) for v in o.data.vertices]
        shoot("G179_" + tag, ([min(c[j] for c in co) for j in range(3)], [max(c[j] for c in co) for j in range(3)]), cam, size=(700, 640))
        o.hide_render = True


TEXS = next((int(x[6:]) for x in sys.argv if x.startswith("--tex=")), 0)
main()
