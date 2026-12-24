"""
G-143: takes the hood's flap off the guards' drop-off box, so that it can swing open: SM_GuardDropoffBox.fbx keeps everything else,
SM_GuardDropoffFlap.fbx holds the flap and its handle with the pivot on the hinge. Both keep their place on T_Road_Props.
Run it after build_roadside_g36_props.py has written the box again (it stops when the flap is already off).

  blender.exe --background --factory-startup --python split_dropoff_flap_g143.py [-- picture.png]
"""
import os
import sys

import bpy
from mathutils import Vector

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "MainIsland", "Roadside")
HINGE = Vector((0.02, 0.0, 1.250))


def export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.name = ob.data.name = name
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(SRC, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                             axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete()
bpy.ops.import_scene.fbx(filepath=os.path.join(SRC, "SM_GuardDropoffBox.fbx"))
box = next(o for o in bpy.context.scene.objects if o.type == "MESH")
bpy.context.view_layer.objects.active = box
box.select_set(True)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def span(o):
    c = [v.co for v in o.data.vertices]
    return [min(p[i] for p in c) for i in range(3)], [max(p[i] for p in c) for i in range(3)]


print("[FLAP] box", [[round(x, 3) for x in s] for s in span(box)], len(box.data.vertices), "verts")

# parts by vertices at the same place: the file splits them at hard edges
me = box.data
key = {}
root = list(range(len(me.vertices)))


def find(a):
    while root[a] != a:
        root[a] = root[root[a]]
        a = root[a]
    return a


for v in me.vertices:
    k = tuple(round(x, 5) for x in v.co)
    root[find(v.index)] = find(key.setdefault(k, v.index))
for e in me.edges:
    root[find(e.vertices[0])] = find(e.vertices[1])
parts = {}
for v in me.vertices:
    parts.setdefault(find(v.index), []).append(v.index)
mine = set()
for ids in parts.values():
    c = [me.vertices[i].co for i in ids]
    lo, hi = [min(p[i] for p in c) for i in range(3)], [max(p[i] for p in c) for i in range(3)]
    # both lie between the hinge and the front of the mouth; the hinge rod itself (0.80 wide, 0.026 high) stays
    if lo[0] > 0.0 and hi[0] < 0.24 and lo[2] > 1.08 and hi[2] < 1.29 and hi[2] - lo[2] > 0.03:
        print("[FLAP] takes", [round(x, 3) for x in lo], [round(x, 3) for x in hi], len(ids), "verts")
        mine.update(ids)
assert mine, "no flap on this box: it is off already"

normals = [n.vector.copy() for n in me.corner_normals]
flap = box.copy()
flap.data = me.copy()
bpy.context.scene.collection.objects.link(flap)


def keep(ob, wanted):
    """Only the faces whose vertices are wanted, with the shading they had"""
    import bmesh
    kept = [tuple(normals[i]) for p in me_loops for i in p[1] if wanted(p[0])]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not wanted([v.index])], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.normals_split_custom_set(kept)


me_loops = [(list(p.vertices), list(p.loop_indices)) for p in me.polygons]
keep(flap, lambda ids: all(i in mine for i in ids))
keep(box, lambda ids: all(i not in mine for i in ids))
for v in flap.data.vertices:
    v.co -= HINGE
export(box, "SM_GuardDropoffBox")
export(flap, "SM_GuardDropoffFlap")
for o in (box, flap):
    print("[FLAP]", o.name, [[round(x, 3) for x in s] for s in span(o)], sum(len(p.vertices) - 2 for p in o.data.polygons), "tris", [m.name for m in o.data.materials])
