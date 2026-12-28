"""
G-264: the shaft hole of the volcano's first hall goes from its middle to the side, as wide as the new cage (6 m), the ceiling over it rises for
the winch, and the rails get a bend from the entry tunnel to the cage. The floor pieces of both places change places, so the rock and its
colours stay. Changes SM_Cave_CentralHall.fbx and SM_Cave_CentralHall_Col.fbx, writes SM_Cave_RailBend.fbx; then:
Tools/UE5/import_mine_g37.py import SM_Cave_CentralHall, Tools/UE5/place_hall_g264.py import

  blender --background --factory-startup --python Tools/Blender/move_hall_shaft_g264.py
"""
import math
import os

import bmesh
import bpy

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "MainIsland", "Mine"))
ASIDE = 6.9                                                                        # metres to the west (-Y here, -X in the world)
HX, HY = 3.2, 3.4                                                                  # half size of the pieces that change places
HOLE, WIDE = 1.65, 3.15                                                            # half width of the hole before and after
LOW = 0.35


def load(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), colors_type="LINEAR")
    ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def save(ob, name):
    ob.name = name
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


def cut(bm, faces, co, no):
    geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + list(faces)
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-4, plane_co=co, plane_no=no)


for name in ("SM_Cave_CentralHall", "SM_Cave_CentralHall_Col"):
    ob = load(name)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    if not any(abs(v.co.x) < 1.95 and abs(v.co.y) < 1.8 and v.co.z < -0.1 for v in bm.verts):
        raise SystemExit("[HALL] %s: the hole is not in the middle any more" % name)
    low = lambda: [f for f in bm.faces if max(v.co.z for v in f.verts) < LOW and max(abs(v.co.x) for v in f.verts) < 40]
    for x in (-HX, HX):
        cut(bm, low(), (x, 0, 0), (1, 0, 0))
    for y in (-HY, HY, -ASIDE - HY, -ASIDE + HY):
        cut(bm, low(), (0, y, 0), (0, 1, 0))
    here, there = [], []
    for f in low():
        c = f.calc_center_median()
        if abs(c.x) < HX and abs(c.y) < HY:
            here.append(f)
        elif abs(c.x) < HX and abs(c.y + ASIDE) < HY:
            there.append(f)
    print("[HALL] %s: %d faces with the hole, %d without" % (name, len(here), len(there)))
    moved = []
    for faces, by in ((here, -ASIDE), (there, ASIDE)):
        geom = bmesh.ops.split(bm, geom=faces)["geom"]
        verts = [g for g in geom if isinstance(g, bmesh.types.BMVert)]
        for v in verts:
            v.co.y += by
        moved.append(verts)
    for v in moved[0]:
        y = v.co.y + ASIDE
        t = min(1.0, max(0.0, (HY - abs(y)) / (HY - HOLE)))
        v.co.y = y * (1 + (WIDE / HOLE - 1) * t) - ASIDE
    for v in bm.verts:                                                             # the ceiling (inside and outside alike)
        if v.co.z > 4.0:
            v.co.z += 1.25 * math.exp(-((v.co.x / 3.6) ** 2 + ((v.co.y + ASIDE) / 4.2) ** 2)) * min(1.0, (v.co.z - 4.0) / 1.5)
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if abs(v.co.x) < HX + 0.05 and v.co.z < LOW and -ASIDE - HY - 0.05 < v.co.y < HY + 0.05], dist=0.004)
    bm.to_mesh(ob.data)
    bm.free()
    edge = [v.co for v in ob.data.vertices if v.co.z < -0.1]
    print("[HALL] %s: below the floor x %.2f..%.2f y %.2f..%.2f z %.2f" % (name, min(c.x for c in edge), max(c.x for c in edge), min(c.y for c in edge), max(c.y for c in edge), min(c.z for c in edge)))
    save(ob, name)

# the bend: two arcs that touch, from straight ahead to straight ahead
LONG = 10.10
ob = load("SM_Cave_RailStraight")
me = ob.data
x0, x1 = min(v.co.x for v in me.vertices), max(v.co.x for v in me.vertices)
R = (LONG ** 2 + ASIDE ** 2) / (4 * ASIDE)
A = math.asin(LONG / (2 * R))
total, one = 2 * R * A, (x1 - x0)
n = max(1, round(total / one))
bm = bmesh.new()
for i in range(n):
    before = len(bm.verts)
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    for v in bm.verts[before:]:
        v.co.x = (v.co.x - x0 + i * one) * total / (n * one)
for k in range(1, int(total / 0.3)):
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-4, plane_co=(k * 0.3, 0, 0), plane_no=(1, 0, 0))
for v in bm.verts:
    s, side = v.co.x, v.co.y
    if s <= total / 2:
        a = s / R
        x, y = R * math.sin(a), -(R - R * math.cos(a))
    else:
        a = (total - s) / R
        x, y = LONG - R * math.sin(a), -ASIDE + (R - R * math.cos(a))
    v.co.x, v.co.y = x + side * math.sin(a), y + side * math.cos(a)
bm.to_mesh(me)
bm.free()
print("[HALL] rail bend: %d pieces, %.1f m, radius %.1f m, %d tris" % (n, total, R, sum(len(p.vertices) - 2 for p in me.polygons)))
save(ob, "SM_Cave_RailBend")
