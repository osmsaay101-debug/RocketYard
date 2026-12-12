"""Carve a centered 1.36m x 1.36m floor opening in SM_MineElevator_Cage.fbx
and model a matching hinged grate floor hatch SM_MineElevator_FloorHatch.fbx.

Run: blender --background --python Tools/Blender/add_elevator_floor_hatch.py
"""

import math
import os
import bpy

ART_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\MineElevator"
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
    o.data.materials.append(mat)
    return o


def add_cyl(name, loc, radius, depth, mat, rot=(0.0, 0.0, 0.0), verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o


def carve_cage_floor_opening():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    bpy.ops.import_scene.fbx(filepath=CAGE_FBX)
    cage = next(o for o in sc.objects if o.type == "MESH")
    cage.name = "SM_MineElevator_Cage"

    # Check if any floor geometry sits inside the 1.36m x 1.36m center footprint (z < 0.34m)
    interior_floor_verts = [
        v for v in cage.data.vertices
        if abs(v.co.x) < 0.62 and abs(v.co.y) < 0.62 and v.co.z < 0.36
    ]
    print(f"[CAGE_PRE_CUT] interior_floor_verts={len(interior_floor_verts)}")

    if len(interior_floor_verts) > 0:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, 0.0, 0.12))
        cutter = bpy.context.active_object
        cutter.name = "FloorHoleCutter"
        cutter.scale = (1.36, 1.36, 0.48)  # -0.12m .. +0.36m Z, +-0.68m X/Y
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

        mod = cage.modifiers.new(name="CarveFloorHole", type="BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.solver = "EXACT"
        mod.object = cutter

        bpy.ops.object.select_all(action="DESELECT")
        cage.select_set(True)
        bpy.context.view_layer.objects.active = cage
        bpy.ops.object.modifier_apply(modifier=mod.name)

        bpy.data.objects.remove(cutter, do_unlink=True)

    # Verify interior opening and walkable perimeter rim
    post_hole_verts = [
        v for v in cage.data.vertices
        if abs(v.co.x) < 0.62 and abs(v.co.y) < 0.62 and v.co.z < 0.34
    ]
    rim_floor_verts = [
        v for v in cage.data.vertices
        if (abs(v.co.x) > 0.72 or abs(v.co.y) > 0.72) and v.co.z < 0.36
    ]
    print(f"[CAGE_POST_CUT] post_hole_verts={len(post_hole_verts)} rim_floor_verts={len(rim_floor_verts)} total_verts={len(cage.data.vertices)}")

    if len(post_hole_verts) > 0 or len(rim_floor_verts) < 100:
        raise RuntimeError(f"Cage floor cut validation failed: hole={len(post_hole_verts)}, rim={len(rim_floor_verts)}")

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
    """Build SM_MineElevator_FloorHatch.fbx with pivot/origin at back hinge edge (0, 0, 0).
    Extends along +X from 0.00 to 1.42m, Y from -0.71 to +0.71m, Z from 0.00 to 0.055m
    so it sits flush atop the 1.36m x 1.36m carved floor opening with a 3cm overlap rim!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    mat_steel = make_mat("M_Hatch_Steel", (0.24, 0.27, 0.30, 1.0), metallic=0.80, roughness=0.45)
    mat_hazard = make_mat("M_Hatch_Hazard", (0.86, 0.62, 0.10, 1.0), metallic=0.25, roughness=0.42)

    parts = []
    span = 1.42
    half_y = span * 0.5
    frame_h = 0.055
    frame_z = frame_h * 0.5
    bar_w = 0.095

    # 1) Outer steel frame (1.42m x 1.42m)
    parts.append(add_box("Frame_Back",  (bar_w * 0.5, 0.0, frame_z),              (bar_w, span, frame_h), mat_steel))
    parts.append(add_box("Frame_Front", (span - bar_w * 0.5, 0.0, frame_z),       (bar_w, span, frame_h), mat_steel))
    parts.append(add_box("Frame_Left",  (half_y, -half_y + bar_w * 0.5, frame_z), (span - 2 * bar_w, bar_w, frame_h), mat_steel))
    parts.append(add_box("Frame_Right", (half_y,  half_y - bar_w * 0.5, frame_z), (span - 2 * bar_w, bar_w, frame_h), mat_steel))

    # 2) Heavy industrial grate grid (6 x-bars and 6 y-bars inside frame)
    grate_span = span - 2.0 * bar_w
    for i in range(6):
        t = (i + 1) / 7.0
        gy = -half_y + span * t
        gx = span * t
        parts.append(add_box(f"GrateX_{i}", (half_y, gy, frame_z), (grate_span, 0.032, 0.038), mat_steel))
        parts.append(add_box(f"GrateY_{i}", (gx, 0.0, frame_z),    (0.032, grate_span, 0.038), mat_steel))

    # 3) Two hinge barrels flush inside back edge (X = 0.035, Y = +-0.45m)
    for hy in (-0.45, 0.45):
        parts.append(add_cyl(
            f"Hinge_{hy}", (0.035, hy, frame_z),
            radius=0.030, depth=0.18, mat=mat_steel,
            rot=(math.radians(90.0), 0.0, 0.0), verts=16
        ))

    # 4) Hazard-yellow rim trim + raised front grab handle loop (slot 1)
    parts.append(add_box("Hazard_Front", (span - 0.045, 0.0, frame_h + 0.004),      (0.07, span - 0.06, 0.010), mat_hazard))
    parts.append(add_box("Hazard_Left",  (half_y, -half_y + 0.045, frame_h + 0.004), (span - 0.16, 0.06, 0.010), mat_hazard))
    parts.append(add_box("Hazard_Right", (half_y,  half_y - 0.045, frame_h + 0.004), (span - 0.16, 0.06, 0.010), mat_hazard))

    # Grab handle arch near front edge (X = 1.28m)
    parts.append(add_cyl("Handle_PostL", (1.28, -0.14, frame_h + 0.025), 0.018, 0.055, mat_hazard))
    parts.append(add_cyl("Handle_PostR", (1.28,  0.14, frame_h + 0.025), 0.018, 0.055, mat_hazard))
    parts.append(add_cyl("Handle_Grip",  (1.28,  0.00, frame_h + 0.052), 0.022, 0.30, mat_hazard, rot=(math.radians(90.0), 0.0, 0.0)))

    # Corner rivets
    for rx in (0.05, span - 0.05):
        for ry in (-half_y + 0.05, half_y - 0.05):
            parts.append(add_cyl(f"Rivet_{rx}_{ry}", (rx, ry, frame_h + 0.006), 0.018, 0.012, mat_steel, verts=10))

    # Join all hatch parts into one mesh and lock origin to exact (0, 0, 0) hinge line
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
