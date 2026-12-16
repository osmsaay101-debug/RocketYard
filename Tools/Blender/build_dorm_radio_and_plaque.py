"""Build 2 Hurda-Pop Dorm props:
  1) SM_PrisonRadio.fbx      - Small scrap metal nightstand + retro prison tabletop radio with antenna, speaker grille & glowing tuning dial
  2) SM_CellNumberPlaque.fbx - Riveted steel cell number plaque mounted above each cell doorway

Run: blender -b -P build_dorm_radio_and_plaque.py
"""

import math
import os
import bpy

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\DormIsland")


def make_mat(name, color, metallic=0.0, roughness=0.75, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = 2.6
    return m


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)


def add_box(parts, loc, dim, rot_deg, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.scale = dim
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    parts.append(o)


def add_cyl(parts, loc, rad, depth, rot_deg, mat, verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=depth, location=loc)
    o = bpy.context.active_object
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.data.materials.append(mat)
    parts.append(o)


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
    print(f"[DORM_RADIO_MESH_OK] {name} dims={tuple(round(x,2) for x in obj.dimensions)} faces={len(obj.data.polygons)}")


def build_radio():
    fresh()
    m_body   = make_mat("M_Radio_Body",   (0.24, 0.56, 0.54, 1.0), 0.25, 0.58)
    m_grille = make_mat("M_Radio_Grille", (0.12, 0.11, 0.10, 1.0), 0.75, 0.45)
    m_chrome = make_mat("M_Radio_Chrome", (0.78, 0.80, 0.82, 1.0), 0.90, 0.25)
    m_dial   = make_mat("M_Radio_Dial",   (0.85, 0.68, 0.24, 1.0), 0.05, 0.35, emission=(0.45, 0.32, 0.08, 1.0))

    parts = []
    # Compact shelf-sized retro prison radio (0.11m deep x 0.25m wide x 0.14m tall, sits flat at Z=0!)
    add_box(parts, (0.0, 0.0, 0.072), (0.11, 0.25, 0.144), (0, 0, 0), m_body)
    # Recessed dark speaker grille on left side of front face (+X)
    add_box(parts, (0.056, -0.048, 0.072), (0.010, 0.115, 0.105), (0, 0, 0), m_grille)
    for sy in (-0.090, -0.069, -0.048, -0.027, -0.006):
        add_box(parts, (0.061, sy, 0.072), (0.006, 0.007, 0.092), (0, 0, 0), m_chrome)
    # Soft warm tuning dial on right side of front face
    add_box(parts, (0.056, 0.062, 0.095), (0.008, 0.082, 0.042), (0, 0, 0), m_dial)
    # Two chrome rotary knobs below dial
    add_cyl(parts, (0.060, 0.042, 0.042), 0.015, 0.014, (0, 90, 0), m_chrome)
    add_cyl(parts, (0.060, 0.084, 0.042), 0.015, 0.014, (0, 90, 0), m_chrome)
    # Top chrome carry handle
    add_box(parts, (0.0, 0.0, 0.172), (0.016, 0.16, 0.014), (0, 0, 0), m_chrome)
    add_box(parts, (0.0, -0.075, 0.156), (0.016, 0.014, 0.032), (0, 0, 0), m_chrome)
    add_box(parts, (0.0,  0.075, 0.156), (0.016, 0.014, 0.032), (0, 0, 0), m_chrome)
    # Short angled telescoping antenna on right corner (stays clear of mirror!)
    add_cyl(parts, (-0.025, 0.115, 0.245), 0.004, 0.22, (16, -8, 0), m_chrome, verts=10)
    add_cyl(parts, (-0.040, 0.145, 0.348), 0.008, 0.012, (0, 0, 0), m_chrome, verts=10)

    export_joined(parts, "SM_PrisonRadio")


def build_cell_plaque():
    fresh()
    m_plate = make_mat("M_CellPlaque_Steel", (0.14, 0.15, 0.16, 1.0), 0.72, 0.50)
    m_rim   = make_mat("M_CellPlaque_Mustard", (0.86, 0.68, 0.16, 1.0), 0.30, 0.55)
    parts = []
    # Plaque faces +X, 0.54m wide (Y) x 0.32m tall (Z) x 0.035m thick (X)
    add_box(parts, (0.0, 0.0, 0.0), (0.030, 0.54, 0.32), (0, 0, 0), m_rim)
    add_box(parts, (0.006, 0.0, 0.0), (0.026, 0.48, 0.26), (0, 0, 0), m_plate)
    # 4 corner rivets
    for ry in (-0.21, 0.21):
        for rz in (-0.10, 0.10):
            add_cyl(parts, (0.020, ry, rz), 0.012, 0.010, (0, 90, 0), m_rim, verts=8)
    export_joined(parts, "SM_CellNumberPlaque")


def run():
    build_radio()
    build_cell_plaque()


if __name__ == "__main__":
    run()
