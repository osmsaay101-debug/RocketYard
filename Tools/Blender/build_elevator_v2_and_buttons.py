"""Export the user's new 4-button Tripo Concept A elevator cage (scaled 3.6x, entrance facing +X)
and model 4 crisp Hurda-Pop 3D chevron buttons:
  - SM_ElevatorBtn_Up1.fbx     (Top-Left:  single ^ chevron  -> 1 floor UP)
  - SM_ElevatorBtn_Down1.fbx   (Bot-Left:  single v chevron  -> 1 floor DOWN)
  - SM_ElevatorBtn_UpTop.fbx   (Top-Right: triple ^^^ chevron -> TOP / Ground Floor)
  - SM_ElevatorBtn_DownBot.fbx (Bot-Right: triple vvv chevron -> BOTTOM / Deepest Floor)

Run: blender -b -P build_elevator_v2_and_buttons.py
"""

import math
import os
import bpy

SRC_FBX = r"C:\Users\Taha\Downloads\Compressed\elevator\tripo_convert_2c7ed99d-c2e6-44c4-aba5-c8dc399ed99d.fbx"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")
PREVIEW_PATH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\elevator_v2_buttons_check.png"
os.makedirs(OUT_DIR, exist_ok=True)


def make_mat(name, rgba, metallic=0.25, roughness=0.45, emission=None, em_strength=1.4):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = em_strength
    return mat


def add_box(name, loc, dim, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = dim
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    return o


def add_cyl(name, loc, radius, depth, mat, rot=(0.0, 0.0, 0.0), verts=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.data.materials.append(mat)
    return o


def export_new_cage():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    bpy.ops.import_scene.fbx(filepath=SRC_FBX)
    cage = next(o for o in sc.objects if o.type == "MESH")
    cage.name = "SM_MineElevator_Cage"

    vw = [cage.matrix_world @ v.co for v in cage.data.vertices]
    cx = 0.5 * (min(v.x for v in vw) + max(v.x for v in vw))
    cy = 0.5 * (min(v.y for v in vw) + max(v.y for v in vw))
    minz = min(v.z for v in vw)

    cage.location = (-cx, -cy, -minz)
    bpy.context.view_layer.objects.active = cage
    cage.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Open side was -Y -> rotate +90 deg around Z so open entrance faces +X!
    cage.rotation_euler = (0.0, 0.0, math.radians(90.0))
    cage.scale = (3.6, 3.6, 3.6)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Measure exact front face of the control panel box on the back (-X) interior wall!
    # Control panel is around Y in [-0.20, +0.20], Z in [0.85, 1.55], X < -0.50
    panel_xs = [v.co.x for v in cage.data.vertices if abs(v.co.y) < 0.20 and 0.90 < v.co.z < 1.55 and v.co.x < -0.50]
    panel_front_x = max(panel_xs) if panel_xs else -0.96
    print(f"[PANEL_MEASURE] panel_front_x={panel_front_x:.3f}m ({panel_front_x*100:.1f}cm)")

    out_path = os.path.join(OUT_DIR, "SM_MineElevator_Cage.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out_path, use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE",
    )
    print(f"[CAGE_V2_OK] {out_path}")
    return panel_front_x


def build_chevron_button(name, count, point_up, body_rgba, arrow_rgba):
    """Build a single 3D elevator button facing +X with 1 or 3 crisp raised '<'-style chevron triangles!"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    mat_rim = make_mat(f"M_{name}_Rim", (0.22, 0.19, 0.17, 1.0), metallic=0.72, roughness=0.55)
    mat_cap = make_mat(f"M_{name}_Cap", body_rgba, metallic=0.18, roughness=0.45)
    mat_arr = make_mat(f"M_{name}_Arrow", arrow_rgba, metallic=0.10, roughness=0.35, emission=arrow_rgba, em_strength=2.2)

    parts = []
    # Metal housing bezel (deep & wide enough to 100% swallow/cover the Tripo panel bumps!)
    parts.append(add_cyl("Bezel", (0.028, 0.0, 0.0), 0.084, 0.056, mat_rim, rot=(0.0, math.radians(90.0), 0.0), verts=24))
    # Colored button cap sticking out toward +X cleanly past the bezel
    parts.append(add_cyl("Cap", (0.056, 0.0, 0.0), 0.068, 0.028, mat_cap, rot=(0.0, math.radians(90.0), 0.0), verts=24))

    # Build 1 or 3 crisp '<'-style chevron arrows (^ or v) raised on the front face (x = 0.072)
    # Note: Looking from +X toward -X: +Y is LEFT, -Y is RIGHT.
    # For UP (^): Left bar (+Y) slopes UP-RIGHT -> tilts -42 deg around X!
    sign = -1.0 if point_up else 1.0
    if count == 1:
        z_offsets = [0.0]
        bar_len = 0.060
        bar_thick = 0.016
    else:
        z_offsets = [-0.028, 0.0, 0.028]
        bar_len = 0.048
        bar_thick = 0.011

    tilt = math.radians(42.0) * sign
    for idx, zo in enumerate(z_offsets):
        half_span = bar_len * 0.34
        z_mid = zo + (0.008 * sign)
        parts.append(add_box(f"ChevL_{idx}", (0.072,  half_span, z_mid), (0.014, bar_len, bar_thick), mat_arr, rot=( tilt, 0.0, 0.0)))
        parts.append(add_box(f"ChevR_{idx}", (0.072, -half_span, z_mid), (0.014, bar_len, bar_thick), mat_arr, rot=(-tilt, 0.0, 0.0)))

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    out = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out, use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE",
    )
    print(f"[BTN_OK] {name} -> {out} ({len(obj.data.polygons)} faces)")


def run():
    export_new_cage()
    # 1) Top-Left: Single ^ (1 floor UP) - Warm Crimson/Orange cap + bright Cream-Yellow chevron
    build_chevron_button("SM_ElevatorBtn_Up1",     1, True,  (0.72, 0.20, 0.16, 1.0), (1.00, 0.94, 0.72, 1.0))
    # 2) Bot-Left: Single v (1 floor DOWN) - Mustard Yellow cap + bright Cream/White chevron
    build_chevron_button("SM_ElevatorBtn_Down1",   1, False, (0.80, 0.62, 0.14, 1.0), (1.00, 0.98, 0.88, 1.0))
    # 3) Top-Right: Triple ^^^ (TOP / Ground Floor) - Rocket Teal-Green cap + bright White-Cyan chevrons
    build_chevron_button("SM_ElevatorBtn_UpTop",   3, True,  (0.18, 0.56, 0.42, 1.0), (0.90, 1.00, 0.95, 1.0))
    # 4) Bot-Right: Triple vvv (BOTTOM / Deepest Floor) - Cobalt Blue cap + bright Sky-White chevrons
    build_chevron_button("SM_ElevatorBtn_DownBot", 3, False, (0.18, 0.36, 0.66, 1.0), (0.85, 0.95, 1.00, 1.0))


if __name__ == "__main__":
    run()
