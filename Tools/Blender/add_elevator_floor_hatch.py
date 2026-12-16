"""Remove 100% of the old Tripo perforated floor grate (|x|<0.95, |y|<0.95) from SM_MineElevator_Cage.fbx,
weld a clean solid steel perimeter collar (0.68..0.97m) leaving a crisp 1.36m x 1.36m center opening,
and build a 100% SOLID (non-perforated) armored steel SM_MineElevator_FloorHatch.fbx (1.44m x 1.44m)
that sits cleanly on top without showing any trace of the old grate!

Run: blender --background --python Tools/Blender/add_elevator_floor_hatch.py
"""

import math
import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
ART_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")
CAGE_FBX = os.path.join(ART_DIR, "SM_MineElevator_Cage.fbx")
HATCH_FBX = os.path.join(ART_DIR, "SM_MineElevator_FloorHatch.fbx")


def make_mat(name, rgba, metallic=0.5, roughness=0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def add_box(name, loc, dim, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = dim
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if mat is not None:
        o.data.materials.append(mat)
    return o


def add_cyl(name, loc, radius, depth, mat, rot=(0.0, 0.0, 0.0), verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    if mat is not None:
        o.data.materials.append(mat)
    return o


def set_uniform_uv(obj, uv_x=0.315, uv_y=0.250):
    """Map every face loop UV to a clean dark painted steel spot in M_MineElevator_Cage."""
    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    uvl = obj.data.uv_layers.active.data
    for loop in uvl:
        loop.uv = (uv_x, uv_y)


def carve_cage_floor_opening():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    bpy.ops.import_scene.fbx(filepath=CAGE_FBX)
    cage = next(o for o in sc.objects if o.type == "MESH")
    cage.name = "SM_MineElevator_Cage"
    cage_mat = cage.data.materials[0] if len(cage.data.materials) > 0 else None

    # 1) Remove ENTIRE old Tripo perforated floor grate footprint (|x| < 0.95, |y| < 0.95, z < 0.36)
    grate_verts = [
        v for v in cage.data.vertices
        if abs(v.co.x) < 0.92 and abs(v.co.y) < 0.92 and v.co.z < 0.36
    ]
    print(f"[CAGE_PRE_CUT] residual_inner_verts={len(grate_verts)}")

    if len(grate_verts) > 0:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.14))
        cutter = bpy.context.active_object
        cutter.name = "OldGrateCutter"
        cutter.scale = (1.90, 1.90, 0.52)  # -0.12m .. +0.40m Z, +-0.95m X/Y
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        mod = cage.modifiers.new(name="RemoveOldGrate", type="BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cutter

        bpy.ops.object.select_all(action="DESELECT")
        cage.select_set(True)
        bpy.context.view_layer.objects.active = cage
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(cutter, do_unlink=True)

    # 2) Build clean SOLID steel floor apron covering 0.68..0.98m perimeter around the 1.36x1.36m shaft opening
    # Check if collar already exists (idempotency if script runs twice): check verts at (0.82, 0.0, 0.22)
    existing_collar = [
        v for v in cage.data.vertices
        if 0.78 < abs(v.co.x) < 0.86 and abs(v.co.y) < 0.20 and 0.19 < v.co.z < 0.26
    ]
    if len(existing_collar) == 0:
        collar_z = 0.165
        collar_h = 0.15  # 0.09 .. 0.24m (flush with outer cage frame at Z=0.24m!)
        collar_parts = [
            add_box("Collar_Back",  (-0.83,  0.00, collar_z), (0.30, 1.96, collar_h), cage_mat),
            add_box("Collar_Front", ( 0.83,  0.00, collar_z), (0.30, 1.96, collar_h), cage_mat),
            add_box("Collar_Left",  ( 0.00, -0.83, collar_z), (1.36, 0.30, collar_h), cage_mat),
            add_box("Collar_Right", ( 0.00,  0.83, collar_z), (1.36, 0.30, collar_h), cage_mat),
        ]
        for cp in collar_parts:
            set_uniform_uv(cp, 0.315, 0.250)

        bpy.ops.object.select_all(action="DESELECT")
        cage.select_set(True)
        for cp in collar_parts:
            cp.select_set(True)
        bpy.context.view_layer.objects.active = cage
        bpy.ops.object.join()

    # Verify clean 1.36m x 1.36m center opening AND solid walkable collar
    post_hole_verts = [
        v for v in cage.data.vertices
        if abs(v.co.x) < 0.65 and abs(v.co.y) < 0.65 and v.co.z < 0.34
    ]
    print(f"[CAGE_POST_CUT] post_hole_verts={len(post_hole_verts)} total_verts={len(cage.data.vertices)}")
    if len(post_hole_verts) > 0:
        raise RuntimeError(f"Cage center shaft hole still has {len(post_hole_verts)} verts!")

    bpy.ops.object.select_all(action="DESELECT")
    cage.select_set(True)
    bpy.context.view_layer.objects.active = cage
    bpy.ops.export_scene.fbx(
        filepath=CAGE_FBX,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    print(f"[CAGE_EXPORTED] {CAGE_FBX}")


def build_floor_hatch():
    """Build 100% SOLID (no open grate gaps!) SM_MineElevator_FloorHatch.fbx.
    Origin/pivot at back hinge edge (0, 0, 0).
    Extends along +X from 0.00 to 1.44m, Y from -0.72 to +0.72m, Z from 0.00 to 0.06m.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    mat_steel = make_mat("M_Hatch_Steel", (0.24, 0.27, 0.30, 1.0), metallic=0.80, roughness=0.45)
    mat_hazard = make_mat("M_Hatch_Hazard", (0.86, 0.62, 0.10, 1.0), metallic=0.25, roughness=0.42)

    parts = []
    span = 1.44
    half_y = span * 0.5
    deck_h = 0.048

    # 1) Full solid armored steel hatch base plate (zero gaps/holes!)
    parts.append(add_box("SolidPlate", (half_y, 0.0, deck_h * 0.5), (span, span, deck_h), mat_steel))

    # 2) Raised reinforced perimeter steel frame (1.44m x 1.44m)
    rim_h = 0.062
    rim_z = rim_h * 0.5
    bar_w = 0.095
    parts.append(add_box("Rim_Back",  (bar_w * 0.5, 0.0, rim_z),               (bar_w, span, rim_h), mat_steel))
    parts.append(add_box("Rim_Front", (span - bar_w * 0.5, 0.0, rim_z),        (bar_w, span, rim_h), mat_steel))
    parts.append(add_box("Rim_Left",  (half_y, -half_y + bar_w * 0.5, rim_z),  (span - 2 * bar_w, bar_w, rim_h), mat_steel))
    parts.append(add_box("Rim_Right", (half_y,  half_y - bar_w * 0.5, rim_z),  (span - 2 * bar_w, bar_w, rim_h), mat_steel))

    # 3) Raised tread ribs across the solid deck (looks industrial & sturdy)
    for i in range(4):
        rx = 0.28 + i * 0.29
        parts.append(add_box(f"TreadRib_{i}", (rx, 0.0, deck_h + 0.008), (0.055, span - 0.24, 0.016), mat_steel))

    # 4) Two hinge barrels flush inside back edge (X = 0.04, Y = +-0.46m)
    for hy in (-0.46, 0.46):
        parts.append(add_cyl(
            f"Hinge_{hy}", (0.04, hy, rim_z),
            radius=0.030, depth=0.18, mat=mat_steel,
            rot=(math.radians(90.0), 0.0, 0.0), verts=16
        ))

    # 5) Hazard-yellow rim trim + raised front grab handle loop (slot 1)
    parts.append(add_box("Hazard_Front", (span - 0.048, 0.0, rim_h + 0.005),      (0.07, span - 0.06, 0.010), mat_hazard))
    parts.append(add_box("Hazard_Left",  (half_y, -half_y + 0.048, rim_h + 0.005), (span - 0.16, 0.06, 0.010), mat_hazard))
    parts.append(add_box("Hazard_Right", (half_y,  half_y - 0.048, rim_h + 0.005), (span - 0.16, 0.06, 0.010), mat_hazard))

    parts.append(add_cyl("Handle_PostL", (1.30, -0.15, rim_h + 0.025), 0.018, 0.055, mat_hazard))
    parts.append(add_cyl("Handle_PostR", (1.30,  0.15, rim_h + 0.025), 0.018, 0.055, mat_hazard))
    parts.append(add_cyl("Handle_Grip",  (1.30,  0.00, rim_h + 0.052), 0.022, 0.32, mat_hazard, rot=(math.radians(90.0), 0.0, 0.0)))

    for rx in (0.05, span - 0.05):
        for ry in (-half_y + 0.05, half_y - 0.05):
            parts.append(add_cyl(f"Rivet_{rx}_{ry}", (rx, ry, rim_h + 0.007), 0.018, 0.012, mat_steel, verts=10))

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    hatch = bpy.context.active_object
    hatch.name = "SM_MineElevator_FloorHatch"

    sc.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.export_scene.fbx(
        filepath=HATCH_FBX,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    vw = [hatch.matrix_world @ v.co for v in hatch.data.vertices]
    print(f"[HATCH_EXPORTED] {HATCH_FBX} verts={len(hatch.data.vertices)} faces={len(hatch.data.polygons)} bb=({min(v.x for v in vw):.3f},{min(v.y for v in vw):.3f},{min(v.z for v in vw):.3f})->({max(v.x for v in vw):.3f},{max(v.y for v in vw):.3f},{max(v.z for v in vw):.3f})")


if __name__ == "__main__":
    carve_cage_floor_opening()
    build_floor_hatch()
