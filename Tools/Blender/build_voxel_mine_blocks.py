"""Build the 3 modular 2.60m x 2.60m x 2.60m (X x X x X) Voxel Mine Grid meshes in Blender:
1. SM_MineBlock_Dirt.fbx         (Diggable volcanic earth/rock cube, 2.60m cube, pivot at center)
2. SM_MineBlock_Ore.fbx          (Diggable ore-veined cube with glowing crystal clusters, 2.60m cube, pivot at center)
3. SM_MineBlock_TimberFrame.fbx  (Walkable wooden shoring frame: 4 posts + top/bottom beams + iron brackets, 2.60m cube, pivot at center)

Run: blender -b -P build_voxel_mine_blocks.py
"""

import math
import os
import random
import bpy

OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\MineElevator"
os.makedirs(OUT_DIR, exist_ok=True)
S = 2.60  # Exact elevator width X = 260cm


def make_mat(name, rgba, metallic=0.05, roughness=0.88, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = 1.8
    return mat


def add_box(name, loc, dim, mat, rot=(0.0, 0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    o = bpy.context.active_object
    o.name = name
    o.scale = dim
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    return o


def export_obj(parts, name):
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
        filepath=out, use_selection=True, object_types={"MESH"},
        axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE",
    )
    print(f"[VOXEL_MESH_OK] {name} -> {out} ({len(obj.data.polygons)} faces)")


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)


def run():
    # 1) SM_MineBlock_Dirt (compacted diggable sandy-volcanic earth/stone cube, 2.60m)
    fresh()
    m_dirt = make_mat("M_MineBlock_Dirt", (0.28, 0.22, 0.17, 1.0), metallic=0.02, roughness=0.92)
    cube = add_box("SM_MineBlock_Dirt", (0, 0, 0), (S, S, S), m_dirt)
    bev = cube.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.04
    bev.segments = 1
    bpy.ops.object.modifier_apply(modifier=bev.name)
    export_obj([cube], "SM_MineBlock_Dirt")

    # 2) SM_MineBlock_Ore (rock cube with glowing gold & turquoise crystal clusters on all sides!)
    fresh()
    m_rock = make_mat("M_MineBlock_OreRock", (0.19, 0.17, 0.17, 1.0), metallic=0.06, roughness=0.88)
    m_gold = make_mat("M_MineBlock_GoldCrystal", (0.90, 0.68, 0.14, 1.0), metallic=0.72, roughness=0.35, emission=(0.90, 0.65, 0.12, 1.0))
    m_teal = make_mat("M_MineBlock_TealCrystal", (0.22, 0.78, 0.74, 1.0), metallic=0.45, roughness=0.30, emission=(0.20, 0.75, 0.72, 1.0))
    cube = add_box("OreBase", (0, 0, 0), (S, S, S), m_rock)
    parts = [cube]
    random.seed(303)
    half = S * 0.5
    # Add protruding crystal clusters on all 4 vertical faces + top face
    face_normals = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)]
    for fn in face_normals:
        for k in range(3):
            u = random.uniform(-0.75, 0.75)
            v = random.uniform(-0.75, 0.75)
            if fn[0] != 0:
                pos = (fn[0] * (half - 0.02), u, v)
            elif fn[1] != 0:
                pos = (u, fn[1] * (half - 0.02), v)
            else:
                pos = (u, v, fn[2] * (half - 0.02))
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.14, 0.22), location=pos)
            c = bpy.context.active_object
            c.scale = (1.1, 0.85, 1.25)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            c.data.materials.append(m_teal if (k == 0) else m_gold)
            parts.append(c)
    export_obj(parts, "SM_MineBlock_Ore")

    # 3) SM_MineBlock_TimberFrame (walkable 2.60m wooden tunnel shoring: 4 corner posts + top/bottom beams!)
    fresh()
    m_wood = make_mat("M_MineSupport_Wood", (0.36, 0.22, 0.11, 1.0), metallic=0.02, roughness=0.82)
    m_wood2 = make_mat("M_MineSupport_WoodDk", (0.24, 0.14, 0.07, 1.0), metallic=0.02, roughness=0.85)
    m_iron = make_mat("M_MineSupport_Iron", (0.26, 0.20, 0.16, 1.0), metallic=0.65, roughness=0.60)
    parts = []
    p_off = half - 0.11  # Posts hug the outer corners so interior is wide open (~2.38m walkable!)
    # 4 vertical corner posts
    for sx in (-p_off, p_off):
        for sy in (-p_off, p_off):
            parts.append(add_box(f"P_{sx}_{sy}", (sx, sy, 0.0), (0.18, 0.18, S), m_wood))
            parts.append(add_box(f"BT_{sx}_{sy}", (sx, sy, half - 0.14), (0.22, 0.22, 0.16), m_iron))
            parts.append(add_box(f"BB_{sx}_{sy}", (sx, sy, -half + 0.14), (0.22, 0.22, 0.16), m_iron))
    # 4 top ceiling rim beams + 2 overhead ceiling planks (prevents cave-in!)
    top_z = half - 0.10
    parts.append(add_box("TopX1", (0.0,  p_off, top_z), (S, 0.18, 0.18), m_wood2))
    parts.append(add_box("TopX2", (0.0, -p_off, top_z), (S, 0.18, 0.18), m_wood2))
    parts.append(add_box("TopY1", ( p_off, 0.0, top_z), (0.18, S, 0.18), m_wood2))
    parts.append(add_box("TopY2", (-p_off, 0.0, top_z), (0.18, S, 0.18), m_wood2))
    # Overhead shoring joists across the ceiling
    for ox in (-0.48, 0.48):
        parts.append(add_box(f"Joist_{ox}", (ox, 0.0, top_z + 0.02), (0.16, S - 0.10, 0.10), m_wood))
    # 4 low floor sill sleepers flush on ground (visually connects to the brown floor lines in user's drawing!)
    bot_z = -half + 0.04
    parts.append(add_box("BotX1", (0.0,  p_off, bot_z), (S, 0.14, 0.08), m_wood2))
    parts.append(add_box("BotX2", (0.0, -p_off, bot_z), (S, 0.14, 0.08), m_wood2))
    parts.append(add_box("BotY1", ( p_off, 0.0, bot_z), (0.14, S, 0.08), m_wood2))
    parts.append(add_box("BotY2", (-p_off, 0.0, bot_z), (0.14, S, 0.08), m_wood2))
    export_obj(parts, "SM_MineBlock_TimberFrame")


if __name__ == "__main__":
    run()
