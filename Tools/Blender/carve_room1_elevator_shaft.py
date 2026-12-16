"""Carve an exact 262cm x 262cm vertical elevator shaft opening in the floor of SM_Cave_CentralHall.obj
right at local (0, 0, floorZ) so the Concept A Mine Elevator and its exact-width diggable rock layers
never clip or collide with the old Room 1 cave floor!

Run: blender -b -P carve_room1_elevator_shaft.py
"""

import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OBJ_PATH = os.path.join(_RY_ROOT, "SourceArt", r"Art\Cave\SM_Cave_CentralHall.obj")


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=OBJ_PATH)
    hall = next(o for o in bpy.context.scene.objects if o.type == "MESH")

    xs = [v.co.x for v in hall.data.vertices]
    ys = [v.co.y for v in hall.data.vertices]
    zs = [v.co.z for v in hall.data.vertices]
    span_x = max(xs) - min(xs)
    min_z, max_z = min(zs), max(zs)
    print(f"[HALL_BEFORE] verts={len(hall.data.vertices)} faces={len(hall.data.polygons)} X=[{min(xs):.2f},{max(xs):.2f}] Y=[{min(ys):.2f},{max(ys):.2f}] Z=[{min_z:.2f},{max_z:.2f}]")

    # Detect whether OBJ is in centimeters (span > 200) or meters (span < 100)
    unit_scale = 100.0 if span_x > 200.0 else 1.0
    hole_w = 2.62 * unit_scale   # 262cm exact match to 259cm elevator cage (+1.5cm clearance per side)
    cut_z_min = min_z - 1.5 * unit_scale
    cut_z_max = min_z + 1.4 * unit_scale  # Cuts ONLY the floor slab, NEVER touches the cave ceiling!
    cut_h = cut_z_max - cut_z_min
    cut_z_mid = 0.5 * (cut_z_min + cut_z_max)

    # Create exact rectangular floor-shaft cutter box at (0, 0, cut_z_mid)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, cut_z_mid))
    cutter = bpy.context.active_object
    cutter.name = "ShaftCutter"
    cutter.scale = (hole_w, hole_w, cut_h)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Apply Boolean Difference (EXACT solver) on SM_Cave_CentralHall
    bpy.ops.object.select_all(action="DESELECT")
    hall.select_set(True)
    bpy.context.view_layer.objects.active = hall
    bm_mod = hall.modifiers.new("CarveShaft", "BOOLEAN")
    bm_mod.operation = "DIFFERENCE"
    bm_mod.solver = "EXACT"
    bm_mod.object = cutter
    bpy.ops.object.modifier_apply(modifier=bm_mod.name)

    # Remove any leftover faces strictly inside the floor cutout (in case the floor is a single-sided sheet)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(hall.data)
    half = hole_w * 0.5
    to_del = []
    for f in bm.faces:
        c = f.calc_center_median()
        if abs(c.x) < half and abs(c.y) < half and c.z < cut_z_max:
            to_del.append(f)
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
        bm.to_mesh(hall.data)
        hall.data.update()
        print(f"[HALL_SHEET_CLEAN] Removed {len(to_del)} interior floor faces inside +/-{half:.2f}")
    bm.free()

    bpy.data.objects.remove(cutter, do_unlink=True)
    print(f"[HALL_AFTER] verts={len(hall.data.vertices)} faces={len(hall.data.polygons)} hole={hole_w:.2f} (unit_scale={unit_scale})")

    bpy.ops.object.select_all(action="DESELECT")
    hall.select_set(True)
    bpy.ops.wm.obj_export(
        filepath=OBJ_PATH,
        export_selected_objects=True,
        export_uv=True,
        export_normals=True,
        export_materials=True,
    )
    print(f"[HALL_SAVED] {OBJ_PATH}")


if __name__ == "__main__":
    run()
