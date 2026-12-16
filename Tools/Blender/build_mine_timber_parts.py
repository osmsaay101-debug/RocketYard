"""Build 2 modular mine timber shoring pieces for The Forest-style 8-piece construction:
  1) SM_MineTimber_Post.fbx (4 vertical corner posts per block)
  2) SM_MineTimber_Beam.fbx (4 overhead crossbeams with 45-deg knee braces per block)

Matches the inset 2.14m x 2.14m x 2.21m dimensions inside the 260cm voxel mine block.
Run: blender -b -P build_mine_timber_parts.py
"""

import math
import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")


def make_mat(name, color, metallic=0.0, roughness=0.85):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return m


def add_box(parts, loc, dim, rot_deg, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.scale = dim
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    parts.append(o)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)


def export_joined(parts, name):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
    out = os.path.join(OUT_DIR, f"{name}.fbx")
    bpy.ops.export_scene.fbx(
        filepath=out,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    print(f"[TIMBER_PART_OK] {name} dims={tuple(round(x,3) for x in obj.dimensions)} faces={len(obj.data.polygons)}")


def run():
    # 1) SM_MineTimber_Post (centered at origin, height 2.08m: -1.04 .. +1.04)
    fresh()
    m_wood = make_mat("M_MineSupport_Wood", (0.34, 0.20, 0.09, 1.0), 0.0, 0.86)
    m_iron = make_mat("M_MineSupport_Iron", (0.16, 0.15, 0.14, 1.0), 0.78, 0.52)
    m_wdk  = make_mat("M_MineSupport_WoodDk", (0.23, 0.13, 0.06, 1.0), 0.0, 0.90)

    parts = []
    POST_H = 2.08
    POST_W = 0.18
    add_box(parts, (0.0, 0.0, 0.0), (POST_W, POST_W, POST_H), (0, 0, 0), m_wood)
    add_box(parts, (0.0, 0.0, -POST_H * 0.5 + 0.05), (POST_W + 0.08, POST_W + 0.08, 0.10), (0, 0, 0), m_wdk)
    add_box(parts, (0.0, 0.0,  POST_H * 0.5 - 0.12), (POST_W + 0.03, POST_W + 0.03, 0.09), (0, 0, 0), m_iron)
    add_box(parts, (0.0, 0.0,  0.0),                 (POST_W + 0.025, POST_W + 0.025, 0.07), (0, 0, 0), m_iron)
    export_joined(parts, "SM_MineTimber_Post")

    # 2) SM_MineTimber_Beam (runs along X, span 2.06m, plus 2 diagonal 45-deg knee braces underneath)
    fresh()
    m_wood = make_mat("M_MineSupport_Wood", (0.34, 0.20, 0.09, 1.0), 0.0, 0.86)
    m_wdk  = make_mat("M_MineSupport_WoodDk", (0.23, 0.13, 0.06, 1.0), 0.0, 0.90)

    parts = []
    SPAN = 2.06
    add_box(parts, (0.0, 0.0, 0.0), (SPAN, 0.18, 0.20), (0, 0, 0), m_wood)
    # 2 corner knee braces hanging down at -/+ 0.70m along X
    add_box(parts, (-0.70, 0.0, -0.28), (0.56, 0.12, 0.12), (0, -45.0, 0), m_wdk)
    add_box(parts, ( 0.70, 0.0, -0.28), (0.56, 0.12, 0.12), (0,  45.0, 0), m_wdk)
    export_joined(parts, "SM_MineTimber_Beam")


if __name__ == "__main__":
    run()
