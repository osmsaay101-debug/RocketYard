"""F4-H1: centre the elevator shaft hole in the floor of SM_Cave_CentralHall.

The hole carved earlier (carve_room1_elevator_shaft.py) ended up off the elevator: in the OBJ it spans
x -131..131, y -214..76, so the hall floor (top z 0, bottom z -64, local cm) still covers about 60 cm of the cage and
riders hit it on the way up (test_f4_04_elevator with the cave interior loaded). The elevator stands at the origin.

A boolean does not work here (the floor is several overlapping open sheets; the exact solver deleted half of it), so
the floor is edited directly:
  1. the floor faces are cut along the lines of the new hole (x = +-140, y = +-140),
  2. floor faces inside the new 280 x 280 cm hole and the old hole's walls are deleted,
  3. the part of the old hole outside the new one (y -214..-140) gets a top and a bottom face,
  4. the new hole gets four rock walls from z -64 to 0.
Everything else is untouched. Axes stay as in the file (up Z, forward Y), so Unreal imports it as before.

Run: blender -b -P Tools/Blender/recarve_central_hall_shaft_f4_h1.py
"""
import os
import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OBJ_PATH = os.path.normpath(os.path.join(HERE, "..", "..", "SourceArt", "Art", "Cave", "SM_Cave_CentralHall.obj"))
H = 140.0                 # new hole half width (259 cm cage + 10 cm a side)
TOP, BOTTOM = 0.0, -64.0
OLD_X, OLD_Y0, OLD_Y1 = 131.0, -214.0, 76.0
EPS = 0.6


def is_floor(f):
    return all(v.co.z < TOP + EPS for v in f.verts)


def horizontal(f):
    return abs(f.normal.z) > 0.9


def floor_area(bm):
    return sum(f.calc_area() for f in bm.faces if is_floor(f) and horizontal(f) and abs(f.calc_center_median().z - TOP) < EPS)


def uv_fit(bm, uv_layer, probe_xy):
    """Affine (x, y) -> uv of the top floor face under probe_xy, to texture new faces like their neighbours."""
    best = None
    for f in bm.faces:
        if horizontal(f) and abs(f.calc_center_median().z - TOP) < EPS and len(f.loops) >= 3:
            d = (f.calc_center_median().xy - Vector(probe_xy)).length
            if best is None or d < best[0]:
                best = (d, f)
    f = best[1]
    import numpy as np
    A = np.array([[l.vert.co.x, l.vert.co.y, 1.0] for l in f.loops])
    U = np.array([[l[uv_layer].uv.x, l[uv_layer].uv.y] for l in f.loops])
    M, *_ = np.linalg.lstsq(A, U, rcond=None)
    return lambda x, y: (float(x * M[0][0] + y * M[1][0] + M[2][0]), float(x * M[0][1] + y * M[1][1] + M[2][1]))


def add_face(bm, pts, mat, uv_layer, uvf, normal_hint):
    vs = [bm.verts.new(p) for p in pts]
    f = bm.faces.new(vs)
    f.material_index = mat
    f.normal_update()
    if f.normal.dot(Vector(normal_hint)) < 0:
        f.normal_flip()
    for l in f.loops:
        l[uv_layer].uv = uvf(l.vert.co)
    return f


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=OBJ_PATH, forward_axis="Y", up_axis="Z")
    hall = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    rock = next(i for i, m in enumerate(hall.data.materials) if m and m.name.startswith("Rock"))
    bm = bmesh.new()
    bm.from_mesh(hall.data)
    uv_layer = bm.loops.layers.uv.active
    a0 = floor_area(bm)
    print("[HALL_BEFORE] verts %d faces %d floor top area %.0f cm2" % (len(bm.verts), len(bm.faces), a0))

    # 1. cut the floor along the new hole's lines
    for co, no in (((H, 0, 0), (1, 0, 0)), ((-H, 0, 0), (1, 0, 0)), ((0, H, 0), (0, 1, 0)), ((0, -H, 0), (0, 1, 0))):
        geom = [f for f in bm.faces if is_floor(f)]
        geom = list({e for f in geom for e in f.edges}) + list({v for f in geom for v in f.verts}) + geom
        bmesh.ops.bisect_plane(bm, geom=geom, plane_co=co, plane_no=no, dist=0.01)
    bm.faces.ensure_lookup_table()

    # 2. delete floor inside the new hole and the old hole's walls
    dead = []
    for f in bm.faces:
        if not is_floor(f):
            continue
        c = f.calc_center_median()
        if horizontal(f) and abs(c.x) < H - 0.01 and abs(c.y) < H - 0.01:
            dead.append(f)
        elif not horizontal(f) and all(abs(v.co.x) <= OLD_X + EPS and OLD_Y0 - EPS <= v.co.y <= OLD_Y1 + EPS and v.co.z >= BOTTOM - EPS for v in f.verts):
            dead.append(f)
    bmesh.ops.delete(bm, geom=dead, context="FACES")
    print("[HALL_CUT] deleted %d faces" % len(dead))

    # 3. close the old hole outside the new one; 4. walls of the new hole
    uvf2 = uv_fit(bm, uv_layer, (0.0, -260.0))
    uv_top = lambda co: uvf2(co.x, co.y)
    add_face(bm, [(-OLD_X, OLD_Y0, TOP), (OLD_X, OLD_Y0, TOP), (OLD_X, -H, TOP), (-OLD_X, -H, TOP)], rock, uv_layer, uv_top, (0, 0, 1))
    add_face(bm, [(-OLD_X, OLD_Y0, BOTTOM), (OLD_X, OLD_Y0, BOTTOM), (OLD_X, -H, BOTTOM), (-OLD_X, -H, BOTTOM)], rock, uv_layer, uv_top, (0, 0, -1))
    uv_wall_x = lambda co: uvf2(co.y, co.z)
    uv_wall_y = lambda co: uvf2(co.x, co.z)
    for s in (-1, 1):
        # wall at x = s*H faces the hole (normal -s along x)
        add_face(bm, [(s * H, -H, BOTTOM), (s * H, H, BOTTOM), (s * H, H, TOP), (s * H, -H, TOP)], rock, uv_layer, uv_wall_x, (-s, 0, 0))
        add_face(bm, [(-H, s * H, BOTTOM), (H, s * H, BOTTOM), (H, s * H, TOP), (-H, s * H, TOP)], rock, uv_layer, uv_wall_y, (0, -s, 0))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.05)

    left = [f for f in bm.faces if abs(f.calc_center_median().x) < H - 1 and abs(f.calc_center_median().y) < H - 1 and f.calc_center_median().z < 300]
    a1 = floor_area(bm)
    print("[HALL_AFTER] verts %d faces %d floor top area %.0f cm2 (change %+.0f cm2), faces left in the shaft %d" % (
        len(bm.verts), len(bm.faces), a1, a1 - a0, len(left)))
    bm.to_mesh(hall.data)
    bm.free()
    hall.data.update()

    bpy.ops.object.select_all(action="DESELECT")
    hall.select_set(True)
    bpy.ops.wm.obj_export(filepath=OBJ_PATH, export_selected_objects=True, export_uv=True, export_normals=True,
                          export_materials=True, forward_axis="Y", up_axis="Z")
    print("[HALL_SAVED] " + OBJ_PATH)


run()
