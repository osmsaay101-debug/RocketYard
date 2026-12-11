"""Build softened, organic Hurda-Pop sculpted cave rock meshes for the 2.60m (X x X x X) Voxel Mine Grid:
- Visual rock meshes are organically rounded/bumpy and slightly oversized (2.78m) so adjacent blocks
  blend together like natural volcanic cavern walls/ceilings instead of sharp Minecraft cubes!
- Collision remains a crisp 260cm x 260cm x 260cm box in UE5 so walking & grid digging stay clean.

1. SM_MineBlock_Dirt.fbx         (Organic sculpted volcanic rock/earth block)
2. SM_MineBlock_Ore.fbx          (Organic sculpted volcanic rock with jagged crystal clusters)
3. SM_MineBlock_TimberFrame.fbx  (Walkable 2.60m wooden shoring frame)

Run: blender -b -P build_voxel_mine_blocks.py
"""

import math
import os
import random
import bpy
from mathutils import Vector
from mathutils.noise import noise

OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\MineElevator"
os.makedirs(OUT_DIR, exist_ok=True)
S = 2.60       # Exact grid/hitbox size = 260cm
VIS_S = 2.76   # Slightly oversized visual rock so neighboring cells overlap organically with zero grid seams!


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


def build_organic_rock_cube(name, mat, seed_offset=0.0):
    """Create a softly rounded, bumpy stylized volcanic cave rock block (non-boxy silhouette!)."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (VIS_S, VIS_S, VIS_S)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Heavy bevel to soften all 12 sharp cube edges into natural rock contours!
    bev = obj.modifiers.new("SoftBevel", "BEVEL")
    bev.width = 0.24
    bev.segments = 2
    bpy.ops.object.modifier_apply(modifier=bev.name)

    # Subdivide for natural undulating cave-rock relief
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide(number_cuts=2)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Apply multi-frequency organic 3D Perlin displacement (stronger on sides, gentler on floor/top so it stays walkable!)
    for v in obj.data.vertices:
        p = v.co
        n1 = noise(Vector((p.x * 0.65 + seed_offset, p.y * 0.65, p.z * 0.65)))
        n2 = noise(Vector((p.x * 1.45 - seed_offset, p.y * 1.45, p.z * 1.45))) * 0.45
        amp = 0.19
        # Slightly flatter relief on very top/bottom face so floor feels smooth underfoot
        if abs(p.z) > VIS_S * 0.44:
            amp = 0.09
        nrm = p.normalized() if p.length > 1e-4 else Vector((0, 0, 1))
        v.co = p + nrm * ((n1 + n2) * amp)

    # Subtle smooth pass to eliminate any harsh angular kinks
    sm = obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.45
    sm.iterations = 2
    bpy.ops.object.modifier_apply(modifier=sm.name)

    bpy.ops.object.shade_smooth()
    obj.data.materials.append(mat)
    return obj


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
    # 1) SM_MineBlock_Dirt (soft organic volcanic cave rock matching Room 1 palette)
    fresh()
    m_dirt = make_mat("M_MineBlock_Dirt", (0.24, 0.20, 0.17, 1.0), metallic=0.03, roughness=0.90)
    rock = build_organic_rock_cube("SM_MineBlock_Dirt", m_dirt, seed_offset=3.7)
    export_obj([rock], "SM_MineBlock_Dirt")

    # 2) SM_MineBlock_Ore (soft organic rock with glowing gold & turquoise crystal clusters)
    fresh()
    m_rock = make_mat("M_MineBlock_OreRock", (0.18, 0.16, 0.16, 1.0), metallic=0.06, roughness=0.88)
    m_gold = make_mat("M_MineBlock_GoldCrystal", (0.90, 0.68, 0.14, 1.0), metallic=0.72, roughness=0.35, emission=(0.90, 0.65, 0.12, 1.0))
    m_teal = make_mat("M_MineBlock_TealCrystal", (0.22, 0.78, 0.74, 1.0), metallic=0.45, roughness=0.30, emission=(0.20, 0.75, 0.72, 1.0))
    rock = build_organic_rock_cube("OreBase", m_rock, seed_offset=11.3)
    parts = [rock]
    random.seed(303)
    half = VIS_S * 0.48
    face_normals = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)]
    for fn in face_normals:
        for k in range(3):
            u = random.uniform(-0.72, 0.72)
            v = random.uniform(-0.72, 0.72)
            if fn[0] != 0:
                pos = (fn[0] * half, u, v)
            elif fn[1] != 0:
                pos = (u, fn[1] * half, v)
            else:
                pos = (u, v, fn[2] * half)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.14, 0.22), location=pos)
            c = bpy.context.active_object
            c.scale = (1.1, 0.85, 1.35)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            c.data.materials.append(m_teal if (k == 0) else m_gold)
            parts.append(c)
    export_obj(parts, "SM_MineBlock_Ore")

    # 3) SM_MineBlock_TimberFrame (walkable 2.60m wooden tunnel shoring)
    fresh()
    m_wood = make_mat("M_MineSupport_Wood", (0.36, 0.22, 0.11, 1.0), metallic=0.02, roughness=0.82)
    m_wood2 = make_mat("M_MineSupport_WoodDk", (0.24, 0.14, 0.07, 1.0), metallic=0.02, roughness=0.85)
    m_iron = make_mat("M_MineSupport_Iron", (0.26, 0.20, 0.16, 1.0), metallic=0.65, roughness=0.60)
    parts = []
    half_s = S * 0.5
    p_off = half_s - 0.11
    for sx in (-p_off, p_off):
        for sy in (-p_off, p_off):
            parts.append(add_box(f"P_{sx}_{sy}", (sx, sy, 0.0), (0.18, 0.18, S), m_wood))
            parts.append(add_box(f"BT_{sx}_{sy}", (sx, sy, half_s - 0.14), (0.22, 0.22, 0.16), m_iron))
            parts.append(add_box(f"BB_{sx}_{sy}", (sx, sy, -half_s + 0.14), (0.22, 0.22, 0.16), m_iron))
    top_z = half_s - 0.10
    parts.append(add_box("TopX1", (0.0,  p_off, top_z), (S, 0.18, 0.18), m_wood2))
    parts.append(add_box("TopX2", (0.0, -p_off, top_z), (S, 0.18, 0.18), m_wood2))
    parts.append(add_box("TopY1", ( p_off, 0.0, top_z), (0.18, S, 0.18), m_wood2))
    parts.append(add_box("TopY2", (-p_off, 0.0, top_z), (0.18, S, 0.18), m_wood2))
    for ox in (-0.48, 0.48):
        parts.append(add_box(f"Joist_{ox}", (ox, 0.0, top_z + 0.02), (0.16, S - 0.10, 0.10), m_wood))
    bot_z = -half_s + 0.04
    parts.append(add_box("BotX1", (0.0,  p_off, bot_z), (S, 0.14, 0.08), m_wood2))
    parts.append(add_box("BotX2", (0.0, -p_off, bot_z), (S, 0.14, 0.08), m_wood2))
    parts.append(add_box("BotY1", ( p_off, 0.0, bot_z), (0.14, S, 0.08), m_wood2))
    parts.append(add_box("BotY2", (-p_off, 0.0, bot_z), (0.14, S, 0.08), m_wood2))
    export_obj(parts, "SM_MineBlock_TimberFrame")


if __name__ == "__main__":
    run()
