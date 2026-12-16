"""Quick Hurda-Pop stylized Taser (Stun Gun) mesh for the Guard.
Compact grey/slate body with yellow hazard band, black grip, and two metal prongs pointing +X (forward).
Run: blender -b -P build_taser_mesh.py
"""

import math
import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_FBX = os.path.join(_RY_ROOT, "SourceArt", r"Art\Tools\SM_Tool_Taser.fbx")


def make_mat(name, rgba, metallic=0.1, roughness=0.55):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def add_box(name, loc, scale, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    obj.data.materials.append(mat)
    return obj


def add_cyl(name, loc, radius, depth, mat, rot=(0.0, 0.0, 0.0), verts=12):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.data.materials.append(mat)
    return obj


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    mat_grey = make_mat("M_Taser_Body", (0.36, 0.39, 0.42, 1.0), metallic=0.25, roughness=0.50)
    mat_dark = make_mat("M_Taser_Grip", (0.12, 0.13, 0.15, 1.0), metallic=0.10, roughness=0.72)
    mat_yellow = make_mat("M_Taser_Hazard", (0.88, 0.68, 0.12, 1.0), metallic=0.05, roughness=0.45)
    mat_metal = make_mat("M_Taser_Prongs", (0.78, 0.82, 0.86, 1.0), metallic=0.90, roughness=0.22)

    parts = []
    # Main stun-gun rectangular housing (pointing +X, ~22cm long)
    parts.append(add_box("Body", (0.06, 0.0, 0.03), (0.20, 0.055, 0.065), mat_grey))
    # Yellow hazard band near the front
    parts.append(add_box("HazardStripe", (0.12, 0.0, 0.03), (0.045, 0.059, 0.069), mat_yellow))
    # Dark rubber handle angled slightly down
    parts.append(add_box("Grip", (-0.01, 0.0, -0.045), (0.055, 0.048, 0.11), mat_dark, rot=(0.0, math.radians(-14.0), 0.0)))
    # Front emitter block
    parts.append(add_box("FrontCap", (0.165, 0.0, 0.03), (0.025, 0.050, 0.056), mat_dark))
    # Two metallic electric prongs sticking out +X
    parts.append(add_cyl("Prong_L", (0.195,  0.014, 0.03), 0.0045, 0.045, mat_metal, rot=(0.0, math.radians(90.0), 0.0)))
    parts.append(add_cyl("Prong_R", (0.195, -0.014, 0.03), 0.0045, 0.045, mat_metal, rot=(0.0, math.radians(90.0), 0.0)))

    # Join all parts into one static mesh
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    taser = bpy.context.active_object
    taser.name = "SM_Tool_Taser"

    os.makedirs(os.path.dirname(OUT_FBX), exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=OUT_FBX,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    print(f"[TASER_FBX_OK] Exported {OUT_FBX}")


if __name__ == "__main__":
    run()
