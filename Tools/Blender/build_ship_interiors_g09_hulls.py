"""
Night ships (G-09): opens the rail of the rich boat on both sides where the gangplank comes aboard.

  blender --background --factory-startup --python Tools/Blender/build_ship_interiors_g09_hulls.py

SourceArt/Art/Ships/Boat_Rich/SM_Boat_Rich.fbx -> SourceArt/Art/Ships/Interior/SM_Boat_Rich.fbx (same pivot, size, UV, slot).
"""
import os

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))) + "/SourceArt/Art/Ships/"
K = 2.1                                # the actor's scale on the map
X0, X1, Y0 = 3.27, 4.43, 1.6  # metres with that scale; the rail post at x 3.95 goes, two new ones carry the new ends

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=ROOT + "Boat_Rich/SM_Boat_Rich.fbx")
o = next(o for o in bpy.data.objects if o.type == "MESH")
b = bmesh.new()
b.from_mesh(o.data)
n0 = len(b.faces)


def rail():
    """Faces of the tube near the opening, both sides"""
    return [f for f in b.faces if max(v.co.z for v in f.verts) * K > 2.858 and min(abs(v.co.y) for v in f.verts) * K > Y0
            and max(v.co.x for v in f.verts) * K > X0 - 0.001 and min(v.co.x for v in f.verts) * K < X1 + 0.001]


for x in (X0, X1):
    f = rail()
    geom = list({e for q in f for e in q.edges}) + list({v for q in f for v in q.verts}) + f
    bmesh.ops.bisect_plane(b, geom=geom, plane_co=Vector((x / K, 0, 0)), plane_no=Vector((1, 0, 0)), dist=1e-5)
foot = [f for f in b.faces if max(v.co.z for v in f.verts) * K > 2.858 and min(abs(v.co.y) for v in f.verts) * K > Y0 and X0 < f.calc_center_median().x * K < X1]
bmesh.ops.bisect_plane(b, geom=foot + list({e for q in foot for e in q.edges}) + list({v for q in foot for v in q.verts}), plane_co=Vector((0, 0, 2.856 / K)), plane_no=Vector((0, 0, 1)), dist=1e-5)
gone = [f for f in rail() if min(v.co.z for v in f.verts) * K > 2.8555 and X0 < f.calc_center_median().x * K < X1]
bmesh.ops.delete(b, geom=gone, context="FACES")
uv = b.loops.layers.uv.active
caps = 0
for x, out in ((X0, 1), (X1, -1)):
    for side in (-1, 1):  # a round cap on each end
        ring = [v for v in b.verts if abs(v.co.x * K - x) < 2e-3 and v.co.y * side * K > Y0 and v.co.z * K > 2.88]
        c = sum((v.co for v in ring), Vector()) / len(ring)
        r = max((v.co - c).length for v in ring)
        t = ring[0].link_loops[0][uv].uv.copy()
        res = bmesh.ops.create_uvsphere(b, u_segments=12, v_segments=8, radius=r * 1.06)
        for v in res["verts"]:
            v.co = Vector((v.co.x * 0.4, v.co.y, v.co.z)) + c
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.smooth = True
            for lo in f.loops:
                lo[uv].uv = t
        caps += 1
        q = c - Vector((out * 0.10 / K, 0, 0))  # a post under the end
        q.y += out * side * 0.026 / K
        lo_, hi_ = 2.80 / K, c.z
        res = bmesh.ops.create_cone(b, cap_ends=True, segments=12, radius1=0.052 / K, radius2=0.044 / K, depth=hi_ - lo_)
        for v in res["verts"]:
            v.co += Vector((q.x, q.y, (lo_ + hi_) / 2))
        for f in {f for v in res["verts"] for f in v.link_faces}:
            f.smooth = len(f.verts) == 4
            for lo in f.loops:
                lo[uv].uv = t
for side in (-1, 1):  # a flat plate covers what is left of the old foot
    old = [v.co for v in b.verts if 3.75 < v.co.x * K < 4.15 and v.co.y * side * K > 2.08 and abs(v.co.z * K - 2.856) < 2e-3]
    c = sum(old, Vector()) / len(old)
    r = max((v - c).length for v in old) + 0.02 / K
    res = bmesh.ops.create_cone(b, cap_ends=True, segments=20, radius1=r, radius2=r * 0.93, depth=0.07 / K)
    for v in res["verts"]:
        v.co += Vector((c.x, c.y, (2.866 - 0.035) / K))
    for f in {f for v in res["verts"] for f in v.link_faces}:
        for lo in f.loops:
            lo[uv].uv = t
    print("[G09] plate over the old foot: x %.2f y %.2f r %.3f" % (c.x * K, c.y * K, r * K))
bmesh.ops.triangulate(b, faces=b.faces)
print("[G09] SM_Boat_Rich: %d faces, %d removed, now %d" % (n0, len(gone), len(b.faces)))
b.to_mesh(o.data)
b.free()
o.name = o.data.name = "SM_Boat_Rich"
bpy.ops.object.select_all(action="DESELECT")
o.select_set(True)
bpy.context.view_layer.objects.active = o
bpy.ops.export_scene.fbx(filepath=ROOT + "Interior/SM_Boat_Rich.fbx", use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                         mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
