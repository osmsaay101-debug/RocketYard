"""Build 4 Hurda-Pop Mine & Smelting 3D assets:
  1) SM_MineFurnace.fbx          - Cave stone smelting furnace with glowing hearth + natural rock chimney up to ceiling (6.2m)
  2) SM_MineOreNode_Iron.fbx     - Rust-style metallic iron ore boulder with protruding iron veins
  3) SM_MineTimber_MetalBrace.fbx - Riveted steel diagonal support strut (4 per voxel block, costs MetalSupport)
  4) SM_MineSoilChunk.fbx        - Organic sculpted sub-voxel soil/rock chunk (2x2x2 per 260cm block for localized digging!)

Run: blender -b -P build_mine_smelting_kit.py
"""

import math
import os
import random
import bpy
from mathutils import Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")


def make_mat(name, color, metallic=0.0, roughness=0.85, emission=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = 3.5
    return m


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)


def noise3(v):
    return (
        math.sin(v.x * 2.7 + v.y * 1.9) * 0.45
        + math.cos(v.y * 3.1 - v.z * 2.3) * 0.35
        + math.sin(v.z * 2.9 + v.x * 2.1) * 0.20
    )


def export_joined(parts, name, smooth=False):
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1:
        bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = name
    if smooth:
        bpy.ops.object.shade_smooth()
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
    print(f"[SMELT_KIT_OK] {name} dims={tuple(round(x,2) for x in obj.dimensions)} faces={len(obj.data.polygons)}")


def add_box(parts, loc, dim, rot_deg, mat):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.scale = dim
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    parts.append(o)


def add_rock_blob(parts, loc, scale, mat, seed=1.0, subdiv=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=0.5, location=loc)
    o = bpy.context.active_object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in o.data.vertices:
        n = noise3(v.co * 1.8 + Vector((seed, seed * 0.7, seed * 1.3)))
        v.co += v.co.normalized() * (n * 0.14)
    o.data.materials.append(mat)
    parts.append(o)


def build_furnace():
    fresh()
    m_stone  = make_mat("M_Furnace_Stone",  (0.24, 0.22, 0.21, 1.0), 0.05, 0.92)
    m_stone2 = make_mat("M_Furnace_StoneDk",(0.16, 0.15, 0.14, 1.0), 0.06, 0.94)
    m_iron   = make_mat("M_Furnace_Iron",   (0.18, 0.16, 0.15, 1.0), 0.80, 0.48)
    m_ember  = make_mat("M_Furnace_Ember",  (0.95, 0.34, 0.05, 1.0), 0.0,  0.40, emission=(1.0, 0.36, 0.04, 1.0))

    parts = []
    rng = random.Random(404)

    # Heavy circular stone hearth base (Z=0..0.45m)
    add_rock_blob(parts, (0.0, 0.0, 0.22), (2.4, 2.3, 0.55), m_stone2, seed=2.1)

    # Stacked natural stone furnace dome walls leaving front (+X) firebox arch open!
    for ring_idx, (z, rad, count) in enumerate(((0.62, 0.95, 10), (1.08, 0.88, 9), (1.55, 0.76, 8), (1.98, 0.62, 7))):
        for k in range(count):
            ang = (k / float(count)) * math.pi * 2.0 + ring_idx * 0.3
            # Leave front (+X, ang near 0) open on lower 2 rings for glowing firebox!
            if ring_idx < 2 and (ang < 0.58 or ang > math.pi * 2.0 - 0.58):
                continue
            bx = math.cos(ang) * rad
            by = math.sin(ang) * rad
            sx = rng.uniform(0.58, 0.76)
            sy = rng.uniform(0.55, 0.72)
            sz = rng.uniform(0.42, 0.56)
            add_rock_blob(parts, (bx, by, z), (sx, sy, sz), m_stone if (k % 2 == 0) else m_stone2, seed=ring_idx * 10 + k)

    # Natural tapered volcanic stone chimney rising all the way to cave ceiling (Z=2.2m .. 6.2m!)
    for step in range(9):
        t = step / 8.0
        cz = 2.30 + t * 3.85
        crad = 0.54 - t * 0.14
        # Slight organic lean toward back-wall rock
        ox = -0.18 * t + math.sin(step * 1.1) * 0.05
        oy = math.cos(step * 0.9) * 0.05
        for k in range(6):
            ang = (k / 6.0) * math.pi * 2.0 + step * 0.45
            bx = ox + math.cos(ang) * crad
            by = oy + math.sin(ang) * crad
            add_rock_blob(parts, (bx, by, cz), (0.48, 0.46, 0.56), m_stone if ((step + k) % 2 == 0) else m_stone2, seed=100 + step * 7 + k, subdiv=1)

    # Rusty iron reinforcing bands around furnace belly + firebox arch lintel + grate bars
    add_box(parts, (0.86, 0.0, 1.32), (0.24, 1.15, 0.14), (0, 0, 0), m_iron)
    for gy in (-0.32, -0.16, 0.0, 0.16, 0.32):
        add_box(parts, (0.74, gy, 0.52), (0.06, 0.05, 0.50), (0, 0, 0), m_iron)
    # Iron crucible tray & tongs resting on front stone lip
    add_box(parts, (1.05, 0.0, 0.44), (0.44, 0.95, 0.10), (0, 0, 0), m_iron)

    # Glowing hot ember coal bed inside firebox
    add_rock_blob(parts, (0.15, 0.0, 0.56), (1.15, 1.05, 0.38), m_ember, seed=77.7, subdiv=2)
    for k in range(5):
        add_rock_blob(parts, (0.45 + rng.uniform(-0.18, 0.18), rng.uniform(-0.28, 0.28), 0.72), (0.28, 0.26, 0.22), m_ember, seed=90 + k, subdiv=1)

    export_joined(parts, "SM_MineFurnace", smooth=True)


def build_iron_ore_node():
    fresh()
    m_rock = make_mat("M_OreNode_Rock", (0.20, 0.19, 0.19, 1.0), 0.08, 0.90)
    m_iron = make_mat("M_OreNode_Iron", (0.58, 0.42, 0.28, 1.0), 0.85, 0.36, emission=(0.45, 0.26, 0.10, 1.0))

    parts = []
    # Main Rust-style chunky boulder base grounded at Z=0
    add_rock_blob(parts, (0.0, 0.0, 0.52), (1.55, 1.35, 1.18), m_rock, seed=11.3, subdiv=3)
    add_rock_blob(parts, (0.38, -0.22, 0.36), (0.85, 0.78, 0.74), m_rock, seed=21.7, subdiv=2)
    add_rock_blob(parts, (-0.36, 0.28, 0.34), (0.82, 0.88, 0.68), m_rock, seed=31.4, subdiv=2)

    # Protruding metallic iron-vein ore clusters (distinctive Rust metal-node silhouette!)
    rng = random.Random(515)
    for k in range(14):
        ang = (k / 14.0) * math.pi * 2.0 + rng.uniform(-0.2, 0.2)
        elev = rng.uniform(0.15, 0.92)
        rad = 0.62 * (1.0 - elev * 0.45)
        px = math.cos(ang) * rad * 1.15
        py = math.sin(ang) * rad * 1.00
        pz = 0.25 + elev * 0.78
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=rng.uniform(0.14, 0.22), location=(px, py, pz))
        c = bpy.context.active_object
        c.scale = (rng.uniform(0.9, 1.4), rng.uniform(0.8, 1.2), rng.uniform(1.1, 1.6))
        c.rotation_euler = (rng.uniform(0, 3.14), rng.uniform(0, 3.14), rng.uniform(0, 3.14))
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        c.data.materials.append(m_iron)
        parts.append(c)

    export_joined(parts, "SM_MineOreNode_Iron", smooth=False)


def build_metal_brace():
    fresh()
    m_steel = make_mat("M_MineSupport_Iron", (0.28, 0.31, 0.34, 1.0), 0.85, 0.42)
    m_bolt  = make_mat("M_MineSupport_WoodDk", (0.45, 0.24, 0.10, 1.0), 0.65, 0.55)

    parts = []
    # Diagonal heavy steel strut reinforcing a vertical post to the overhead beam (fits inside inset 2.14m frame!)
    # Pivot at (0,0,0), strut spans diagonally along +X / +Z
    add_box(parts, (0.0, 0.0, 0.0), (0.95, 0.11, 0.11), (0, -45.0, 0), m_steel)
    # Flange ribs
    add_box(parts, (0.0, 0.0, 0.0), (0.88, 0.15, 0.035), (0, -45.0, 0), m_steel)
    # Two riveted steel mounting gusset plates at ends
    add_box(parts, (-0.34, 0.0, -0.34), (0.06, 0.18, 0.24), (0, 0, 0), m_bolt)
    add_box(parts, ( 0.34, 0.0,  0.34), (0.24, 0.18, 0.06), (0, 0, 0), m_bolt)
    export_joined(parts, "SM_MineTimber_MetalBrace", smooth=False)


def build_soil_chunk():
    """Organic sculpted 1.30m sub-voxel soil/rock chunk (2x2x2 = 8 chunks fill one 260cm block seamlessly!)."""
    fresh()
    m_dirt = make_mat("M_MineBlock_Dirt", (0.25, 0.20, 0.17, 1.0), 0.03, 0.91)
    # Base 1.34m cube (4cm overlap so 2x2x2 chunks have ZERO cracks) with subdivided organic sculpted surface
    bpy.ops.mesh.primitive_cube_add(size=1.34, location=(0.0, 0.0, 0.0))
    obj = bpy.context.active_object
    sub = obj.modifiers.new("Sub", "SUBSURF")
    sub.subdivision_type = "SIMPLE"
    sub.levels = 2
    sub.render_levels = 2
    bpy.ops.object.modifier_apply(modifier=sub.name)

    for v in obj.data.vertices:
        p = v.co
        # Round corners slightly & sculpt organic hand-dug lumpiness while keeping seam overlap
        n = noise3(p * 1.9 + Vector((4.2, 1.7, 8.1)))
        v.co = p + p.normalized() * (n * 0.09)

    obj.data.materials.append(m_dirt)
    export_joined([obj], "SM_MineSoilChunk", smooth=True)


def run():
    build_furnace()
    build_iron_ore_node()
    build_metal_brace()
    build_soil_chunk()


if __name__ == "__main__":
    run()
