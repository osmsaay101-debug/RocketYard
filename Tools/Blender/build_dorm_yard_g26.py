"""
G-26: the dorm yard after the cellblock moved 3 m back.

  SM_ConcreteYardPad     24 x 43 m. Cast slabs with open joints, repaired slabs, cracks, a drain channel in front of
                         the door and a low curb along both sides of the cellblock. The old railing that closed the
                         front of the yard is gone. Same asset name as before, so the map keeps its actor.
  SM_Dorm_YardMarkings   worn paint: eight roll-call lines 01-08 and the guards' line in front of them. No collision.

Coordinates below are metres from the pad's actor (12150, -16650, 445) with Unreal's Y; `B` turns them into Blender's
(the FBX import flips Y).

  blender --background --factory-startup --python Tools/Blender/build_dorm_yard_g26.py
"""
import os
import random
import sys

import bpy
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_cellblock as D  # noqa: E402

D.MAT_SPECS["M_Dorm_YardPaint"] = ("#D8C27A", 0.0, 0.9, 0.0)

X0, X1 = -12.0, 12.0
Y0, Y1 = -18.5, 24.5   # back fence .. front fence
MARK_Y = 17.5          # the line the prisoners stand behind
MARK_STEP = 2.4


def B(x, y, z):
    return (x, -y, z)


def build_pad():
    D.reset_scene()
    rng = random.Random(26)
    mb = D.MeshBuilder("SM_ConcreteYardPad", uv_cube_size=8.0)
    cx, cy = (X0 + X1) * 0.5, (Y0 + Y1) * 0.5
    mb.add_box(B(cx, cy, -1.11), (X1 - X0, Y1 - Y0, 2.18), "M_Dorm_ConcreteDark", bevel=0.05)

    nx, ny = 6, 11
    sx, sy = (X1 - X0) / nx, (Y1 - Y0) / ny
    patched = {(1, 7), (4, 9), (0, 5), (5, 6), (3, 10), (2, 8)}
    for i in range(nx):
        for j in range(ny):
            top = 0.006 + rng.random() * 0.006
            mat = "M_Dorm_ConcretePeeling" if (i, j) in patched else "M_Dorm_ConcreteDark"
            mb.add_box(B(X0 + (i + 0.5) * sx, Y0 + (j + 0.5) * sy, top - 0.03), (sx - 0.03, sy - 0.03, 0.06), mat, bevel=0.012)

    # Low curbs along the cellblock only; the front of the yard is open
    # (on the west side only behind the kitchen, which opens onto the yard: G-27)
    for x, y0, y1 in ((X0 + 0.2, -18.3, -11.8), (X1 - 0.2, -18.3, 1.1)):
        mb.add_box(B(x, (y0 + y1) * 0.5, 0.10), (0.34, y1 - y0, 0.26), "M_Dorm_ConcretePeeling", bevel=0.03)

    # Drain channel in front of the door
    dy = 5.0
    for off in (-0.17, 0.17):
        mb.add_box(B(0.0, dy + off, 0.008), (10.0, 0.04, 0.03), "M_Dorm_DirtySteel")
    for k in range(50):
        mb.add_box(B(-4.9 + k * 0.2, dy, 0.006), (0.07, 0.30, 0.02), "M_Dorm_RustyIron")
    mb.add_box(B(0.0, dy, 0.0135), (10.0, 0.30, 0.002), "M_Dorm_WoodCharred")

    # Cracks: short jagged runs of thin dark strips
    for (x, y, a, n) in ((-8.5, 8.0, 0.5, 6), (7.5, 12.6, 2.2, 7), (-3.0, 14.6, 1.1, 5), (9.6, 3.2, 1.9, 6), (-6.2, 21.0, 0.1, 6), (2.8, 22.6, 2.7, 5)):
        for _ in range(n):
            a += rng.uniform(-0.7, 0.7)
            ln = rng.uniform(0.25, 0.6)
            d = Matrix.Rotation(a, 3, "Z") @ D.Vector((ln, 0.0, 0.0))
            mb.add_box(B(x + d.x * 0.5, y + d.y * 0.5, 0.013), (ln * 1.06, rng.uniform(0.012, 0.03), 0.003), "M_Dorm_WoodCharred", rot=(0.0, 0.0, -a))
            x, y = x + d.x, y + d.y
    mb.finalize_and_export(os.path.join(D.OUT_DIR, "SM_ConcreteYardPad.fbx"))


def add_text(mb, text, x, y, size):
    """Flat number, upright for someone who looks along Unreal's +Y (from the door towards the front fence)."""
    cur = bpy.data.curves.new("num", "FONT")
    cur.body, cur.size, cur.align_x, cur.align_y, cur.resolution_u = text, size, "CENTER", "CENTER", 3
    ob = bpy.data.objects.new("num", cur)
    bpy.context.collection.objects.link(ob)
    bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.transform(Matrix.Translation(D.Vector(B(x, y, 0.018))) @ Matrix.Rotation(3.14159265, 4, "Z"))
    n = len(mb.bm.faces)
    mb.bm.from_mesh(me)
    mb.bm.faces.ensure_lookup_table()
    mb._assign_mat(mb.bm.faces[n:], "M_Dorm_YardPaint")
    bpy.data.objects.remove(ob)


def build_marks():
    D.reset_scene()
    mb = D.MeshBuilder("SM_Dorm_YardMarkings", uv_cube_size=8.0)
    P = "M_Dorm_YardPaint"
    for k in range(8):
        x = (3.5 - k) * MARK_STEP  # 01 is on the left of the prisoners, who look at the front fence
        mb.add_box(B(x, MARK_Y, 0.016), (1.5, 0.12, 0.004), P)
        for side in (-0.69, 0.69):
            mb.add_box(B(x + side, MARK_Y - 0.48, 0.016), (0.12, 0.84, 0.004), P)
        add_text(mb, "%02d" % (k + 1), x, MARK_Y + 0.55, 0.8)
    for k in range(11):
        mb.add_box(B((k - 5) * 1.8, MARK_Y + 3.2, 0.016), (1.2, 0.10, 0.004), P)
    # Text faces can come out upside down: every top face must look up
    mb.bm.normal_update()
    for f in mb.bm.faces:
        if len(f.verts) and abs(f.normal.z) > 0.9 and all(abs(v.co.z - 0.018) < 1e-5 for v in f.verts) and f.normal.z < 0:
            f.normal_flip()
    keep = [f for f in mb.bm.faces if all(abs(v.co.z - 0.018) < 1e-4 for v in f.verts)]
    D.bmesh.ops.delete(mb.bm, geom=[f for f in mb.bm.faces if f not in set(keep)], context="FACES")
    D.bmesh.ops.recalc_face_normals = lambda *a, **k: None  # flat open faces: keep the direction set above
    mb.finalize_and_export(os.path.join(D.OUT_DIR, "SM_Dorm_YardMarkings.fbx"))


if __name__ == "__main__":
    build_pad()
    build_marks()
