"""Build High-Detail Concept C Cave-Wall Stone Blacksmith Forge & Natural Chimney (SM_MineFurnace.fbx).

Faithfully models every detail of Concept C:
- Flagstone hearth floor + 3-course beveled ashlar stone base
- Thick overhanging stone front work ledge with iron corner strap
- 9-voussoir stone arch firebox wrapped in riveted rusty iron bands + central keystone iron plate
- Brick-lined glowing interior + dark coal chunks + glowing embers + stylized layered flames
- Tapered natural stone chimney hood rising up to cave ceiling (6.2m) + rugged volcanic corner rock backdrop
- Molten-iron crucible pot on left ledge + crossed blacksmith tongs on right ledge
- Iron-banded wooden stump with horned steel blacksmith anvil beside the forge!

Run: blender -b -P build_furnace_concept_c.py
"""

import math
import os
import random
import bpy
import bmesh
from mathutils import Vector, Euler

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")
OUT_FBX = os.path.join(OUT_DIR, "SM_MineFurnace.fbx")
PREVIEW_PNG = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\furnace_concept_c_preview.png"


def make_mat(name, color, metallic=0.0, roughness=0.85, emission=None, em_str=3.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission is not None and "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = em_str
    return m


def noise3(v):
    return (
        math.sin(v.x * 3.1 + v.y * 2.3) * 0.45
        + math.cos(v.y * 2.9 - v.z * 2.7) * 0.35
        + math.sin(v.z * 3.3 + v.x * 1.9) * 0.20
    )


def add_stone_block(parts, loc, dim, rot_deg, mat, bevel=0.032, sculpt=0.018, seed=1.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.scale = dim
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    if bevel > 0.0:
        bev = o.modifiers.new("Bev", "BEVEL")
        bev.width = bevel
        bev.segments = 2
        bpy.ops.object.modifier_apply(modifier=bev.name)

    if sculpt > 0.0:
        for v in o.data.vertices:
            n = noise3(v.co * 2.4 + Vector((seed, seed * 0.7, seed * 1.3)))
            v.co += v.normal * (n * sculpt)

    o.data.materials.append(mat)
    parts.append(o)
    return o


def add_box(parts, loc, dim, rot_deg, mat, bevel=0.008):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    o = bpy.context.active_object
    o.scale = dim
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    if bevel > 0.0:
        bev = o.modifiers.new("Bev", "BEVEL")
        bev.width = bevel
        bev.segments = 1
        bpy.ops.object.modifier_apply(modifier=bev.name)
    o.data.materials.append(mat)
    parts.append(o)
    return o


def add_cyl(parts, loc, rad, depth, rot_deg, mat, verts=16, r2=None):
    if r2 is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=depth, location=loc)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=rad, radius2=r2, depth=depth, location=loc)
    o = bpy.context.active_object
    o.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)
    o.data.materials.append(mat)
    parts.append(o)
    return o


def add_rock_pillar(parts, loc, scale, mat, seed=1.0, subdiv=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdiv, radius=0.5, location=loc)
    o = bpy.context.active_object
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    for v in o.data.vertices:
        n = noise3(v.co * 1.7 + Vector((seed, seed * 1.3, seed * 0.6)))
        v.co += v.co.normalized() * (n * 0.14)
    o.data.materials.append(mat)
    parts.append(o)
    return o


def run():
    os.makedirs(os.path.dirname(PREVIEW_PNG), exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    # Concept C Material Palette (+X is front facing player!)
    m_stone_lt = make_mat("M_Furnace_Stone",   (0.32, 0.31, 0.30, 1.0), 0.04, 0.88)
    m_stone_dk = make_mat("M_Furnace_StoneDk", (0.19, 0.20, 0.22, 1.0), 0.06, 0.92)
    m_brick    = make_mat("M_Furnace_Brick",   (0.38, 0.24, 0.16, 1.0), 0.02, 0.90)
    m_iron     = make_mat("M_Furnace_Iron",    (0.20, 0.19, 0.18, 1.0), 0.82, 0.44)
    m_steel    = make_mat("M_Furnace_Steel",   (0.46, 0.48, 0.52, 1.0), 0.88, 0.32)
    m_wood     = make_mat("M_Furnace_Wood",    (0.36, 0.22, 0.10, 1.0), 0.00, 0.86)
    m_coal     = make_mat("M_Furnace_Coal",    (0.06, 0.05, 0.05, 1.0), 0.08, 0.92)
    m_ember    = make_mat("M_Furnace_Ember",   (1.00, 0.42, 0.05, 1.0), 0.00, 0.35, emission=(1.0, 0.38, 0.04, 1.0), em_str=4.0)
    m_molten   = make_mat("M_Furnace_Molten",  (1.00, 0.68, 0.12, 1.0), 0.00, 0.25, emission=(1.0, 0.62, 0.08, 1.0), em_str=5.5)

    parts = []
    rng = random.Random(707)

    # =========================================================================
    # 1. FLAGSTONE HEARTH FLOOR SLABS (Z = 0 .. 0.08m)
    # =========================================================================
    flagstones = [
        (0.70, -0.75, 0.85, 0.72), (0.82, 0.05, 0.92, 0.80), (0.72, 0.88, 0.88, 0.76),
        (1.45, -0.55, 0.72, 0.68), (1.42, 0.32, 0.78, 0.75), (1.15, 1.48, 0.96, 0.92),
        (0.35, 1.45, 0.92, 0.88),
    ]
    for idx, (fx, fy, fw, fd) in enumerate(flagstones):
        add_stone_block(parts, (fx, fy, 0.035), (fw, fd, 0.075), (0, 0, rng.uniform(-8, 8)),
                        m_stone_dk if idx % 2 else m_stone_lt, bevel=0.025, sculpt=0.012, seed=10 + idx)

    # =========================================================================
    # 2. ASHLAR STONE BASE PEDESTAL (Z = 0.06 .. 0.72m, Y = -1.05 .. +1.05, X = -0.75 .. +0.62)
    # =========================================================================
    # Solid dark mortar core so zero light leaks through stone joints
    add_box(parts, (-0.08, 0.0, 0.40), (1.30, 1.98, 0.68), (0, 0, 0), m_stone_dk, bevel=0.01)
    for row in range(3):
        rz = 0.18 + row * 0.22
        offset = 0.14 if (row % 2 == 1) else 0.0
        # Front face stones (+X)
        for col in range(5):
            cy = -0.84 + col * 0.42 + (offset if col < 4 else -0.04)
            add_stone_block(parts, (0.56, cy, rz), (0.28, 0.39, 0.20), (0, 0, 0),
                            m_stone_lt if (row + col) % 2 == 0 else m_stone_dk, bevel=0.028, sculpt=0.014, seed=20 + row * 7 + col)
        # Side stones (-Y and +Y)
        for sy in (-0.98, 0.98):
            for col in range(3):
                cx = -0.45 + col * 0.42
                add_stone_block(parts, (cx, sy, rz), (0.39, 0.26, 0.20), (0, 0, 0),
                                m_stone_lt if (row + col) % 2 else m_stone_dk, bevel=0.028, sculpt=0.014, seed=50 + row * 5 + col)

    # =========================================================================
    # 3. THICK OVERHANGING STONE WORK LEDGE (Z = 0.72 .. 0.90m)
    # =========================================================================
    ledge_slabs = [
        (0.08, -0.74, 1.56, 0.72),
        (0.10,  0.00, 1.62, 0.76),
        (0.08,  0.74, 1.56, 0.72),
    ]
    for i, (lx, ly, lw, ld) in enumerate(ledge_slabs):
        add_stone_block(parts, (lx, ly, 0.81), (lw, ld, 0.19), (0, 0, 0),
                        m_stone_lt, bevel=0.036, sculpt=0.015, seed=80 + i)
    # Rusty iron corner reinforcement strap on left ledge corner (matches Concept C!)
    add_box(parts, (0.58, -1.08, 0.81), (0.56, 0.14, 0.14), (0, 0, 0), m_iron, bevel=0.008)
    add_box(parts, (0.86, -0.94, 0.81), (0.14, 0.38, 0.14), (0, 0, 0), m_iron, bevel=0.008)
    for ry in (-1.04, -0.86):
        add_cyl(parts, (0.935, ry, 0.81), 0.022, 0.022, (0, 90, 0), m_steel, verts=8)

    # =========================================================================
    # 4. FIREBOX WALLS, BRICK INTERIOR & 9-VOUSSOIR STONE ARCH (Z = 0.90 .. 2.38m)
    # =========================================================================
    # Back stone & warm brick-lined firebox interior
    add_box(parts, (-0.56, 0.0, 1.58), (0.34, 1.88, 1.38), (0, 0, 0), m_stone_dk, bevel=0.02)
    # Inner firebrick lining rows (visible inside glowing hearth!)
    for brow in range(5):
        bz = 1.00 + brow * 0.21
        for bcol in range(5):
            by = -0.62 + bcol * 0.31 + (0.08 if brow % 2 else 0.0)
            add_stone_block(parts, (-0.36, by, bz), (0.14, 0.28, 0.18), (0, 0, 0), m_brick, bevel=0.016, sculpt=0.008, seed=110 + brow * 6 + bcol)

    # Left & right thick stone piers supporting the arch
    for sy in (-0.82, 0.82):
        for row in range(3):
            rz = 1.04 + row * 0.24
            add_stone_block(parts, (-0.06, sy, rz), (0.94, 0.38, 0.22), (0, 0, 0),
                            m_stone_lt if row % 2 == 0 else m_stone_dk, bevel=0.03, sculpt=0.016, seed=150 + row + (10 if sy > 0 else 0))

    # 9-Voussoir Semicircular Stone Arch (centered at X=0.0, Y=0.0, Z=1.50, Radius=0.80m)
    ARCH_Z = 1.48
    ARCH_R = 0.82
    NUM_V = 9
    for i in range(NUM_V):
        ang = math.pi * (i + 0.5) / float(NUM_V)  # 0 (right +Y) .. pi (left -Y)
        vy = math.cos(ang) * ARCH_R
        vz = ARCH_Z + math.sin(ang) * ARCH_R
        rot_x = math.degrees(ang) - 90.0
        # Keystone (middle i==4) slightly taller/proud
        rad_thick = 0.34 if i == 4 else 0.29
        add_stone_block(parts, (0.04, vy, vz), (0.92, 0.30, rad_thick), (rot_x, 0, 0),
                        m_stone_lt if i % 2 == 0 else m_stone_dk, bevel=0.03, sculpt=0.014, seed=200 + i)

    # Riveted Rusty Iron Arch Straps & Keystone Plate (signature detail of Concept C!)
    # Central riveted keystone iron band
    add_box(parts, (0.08, 0.0, ARCH_Z + ARCH_R + 0.02), (0.98, 0.34, 0.34), (0, 0, 0), m_iron, bevel=0.012)
    for rx in (-0.28, 0.28):
        for ry in (-0.10, 0.10):
            add_cyl(parts, (0.58, ry, ARCH_Z + ARCH_R + 0.02 + rx * 0.25), 0.024, 0.025, (0, 90, 0), m_steel, verts=8)
    # Left & Right curved iron arch straps with rivets
    for sgn in (-1.0, 1.0):
        # Upper diagonal arch band
        add_box(parts, (0.08, sgn * 0.72, 2.02), (0.98, 0.16, 0.42), (sgn * 42.0, 0, 0), m_iron, bevel=0.01)
        # Side horizontal retaining strap with rivets
        add_box(parts, (0.14, sgn * 0.96, 1.34), (0.76, 0.10, 0.16), (0, 0, 0), m_iron, bevel=0.008)
        for rx in (-0.18, 0.12, 0.38):
            add_cyl(parts, (rx, sgn * 1.02, 1.34), 0.022, 0.02, (90, 0, 0), m_steel, verts=8)

    # Glowing Ember Coal Bed + Stylized Layered Flames inside Firebox!
    add_rock_pillar(parts, (-0.02, 0.0, 0.95), (0.85, 1.18, 0.24), m_ember, seed=300.1, subdiv=2)
    for k in range(18):
        cx = rng.uniform(-0.28, 0.24)
        cy = rng.uniform(-0.54, 0.54)
        cz = rng.uniform(0.96, 1.10)
        add_rock_pillar(parts, (cx, cy, cz), (rng.uniform(0.14, 0.24), rng.uniform(0.14, 0.24), rng.uniform(0.10, 0.18)),
                        m_coal if k % 3 != 0 else m_ember, seed=310 + k, subdiv=1)
    # Stylized bright tongues of fire
    for fx, fy, fh, fr in ((-0.05, 0.0, 0.58, 0.20), (-0.08, -0.20, 0.44, 0.15), (-0.02, 0.22, 0.46, 0.15), (0.04, -0.06, 0.36, 0.13)):
        add_cyl(parts, (fx, fy, 1.04 + fh * 0.45), fr, fh, (rng.uniform(-8, 8), rng.uniform(-8, 8), 0), m_molten, verts=8, r2=0.02)

    # =========================================================================
    # 5. TAPERED NATURAL STONE CHIMNEY HOOD -> RISES TO CAVE CEILING (Z = 2.25 .. 6.10m)
    # =========================================================================
    # Inner dark chimney core
    add_cyl(parts, (-0.24, 0.0, 4.15), 0.54, 3.85, (0, 0, 0), m_stone_dk, verts=8, r2=0.38)
    # Stacked chunky carved stones wrapping the tapered chimney all the way up (clear of front arch keystone!)
    for tier in range(10):
        t = tier / 9.0
        tz = 2.62 + t * 3.50
        trad = 0.64 - t * 0.20
        ox = -0.30 - t * 0.10
        n_stones = 6 if tier < 4 else 5
        for k in range(n_stones):
            ang = (k / float(n_stones)) * math.pi * 2.0 + tier * 0.52
            sx = ox + math.cos(ang) * trad
            sy = math.sin(ang) * trad
            add_stone_block(parts, (sx, sy, tz), (0.44, 0.48, 0.38), (0, 0, math.degrees(ang)),
                            m_stone_lt if (tier + k) % 2 == 0 else m_stone_dk, bevel=0.032, sculpt=0.022, seed=400 + tier * 9 + k)

    # =========================================================================
    # 6. RUGGED VOLCANIC CORNER ROCK BACKDROP (frames the forge naturally!)
    # =========================================================================
    backdrop_rocks = [
        (-0.85, -1.25, 1.25, (1.15, 0.95, 2.55)),
        (-0.92,  1.28, 1.30, (1.20, 1.05, 2.65)),
        (-1.05,  0.00, 1.85, (1.10, 2.15, 3.30)),
        (-0.55, -1.55, 0.65, (0.90, 0.85, 1.35)),
        (-0.48,  1.65, 0.75, (0.95, 0.95, 1.55)),
        (-0.15, -1.42, 0.28, (0.55, 0.52, 0.58)),
    ]
    for idx, (rx, ry, rz, rsc) in enumerate(backdrop_rocks):
        add_rock_pillar(parts, (rx, ry, rz), rsc, m_stone_dk, seed=500 + idx * 7, subdiv=2)

    # =========================================================================
    # 7. LEFT LEDGE: MOLTEN IRON CRUCIBLE POT | RIGHT LEDGE: BLACKSMITH TONGS
    # =========================================================================
    # Crucible pot (left front of stone ledge, Z = 0.90m)
    CR_X, CR_Y, CR_Z = 0.52, -0.44, 0.90
    add_cyl(parts, (CR_X, CR_Y, CR_Z + 0.11), 0.11, 0.22, (0, 0, 0), m_iron, verts=14, r2=0.15)
    add_cyl(parts, (CR_X, CR_Y, CR_Z + 0.205), 0.12, 0.03, (0, 0, 0), m_molten, verts=14)
    # Tiny dark iron ore nuggets beside crucible
    for nx, ny in ((0.64, -0.66), (0.72, -0.58), (0.60, -0.22)):
        add_rock_pillar(parts, (nx, ny, CR_Z + 0.04), (0.09, 0.08, 0.07), m_coal, seed=600 + nx * 10, subdiv=1)

    # Crossed blacksmith tongs resting on right front of stone ledge
    TG_X, TG_Y, TG_Z = 0.58, 0.44, 0.925
    add_box(parts, (TG_X, TG_Y, TG_Z), (0.04, 0.62, 0.025), (0, 0,  14.0), m_iron, bevel=0.005)
    add_box(parts, (TG_X, TG_Y, TG_Z + 0.015), (0.04, 0.62, 0.025), (0, 0, -14.0), m_iron, bevel=0.005)
    add_cyl(parts, (TG_X, TG_Y - 0.04, TG_Z + 0.01), 0.026, 0.045, (0, 0, 0), m_steel, verts=8)

    # =========================================================================
    # 8. IRON-BANDED WOODEN STUMP + HORNED STEEL BLACKSMITH ANVIL (Right side!)
    # =========================================================================
    AX, AY = 0.72, 1.48
    # Chunky wooden stump (Z = 0.05 .. 0.65m)
    add_cyl(parts, (AX, AY, 0.35), 0.30, 0.60, (0, 0, 0), m_wood, verts=14, r2=0.27)
    # Riveted rusty iron hoop band around stump
    add_cyl(parts, (AX, AY, 0.42), 0.295, 0.08, (0, 0, 0), m_iron, verts=14)
    for k in range(6):
        ang = (k / 6.0) * math.pi * 2.0
        add_cyl(parts, (AX + math.cos(ang) * 0.30, AY + math.sin(ang) * 0.30, 0.42), 0.018, 0.02, (0, 90, math.degrees(ang)), m_steel, verts=8)

    # Horned Steel Blacksmith Anvil sitting on top of stump (Z = 0.65 .. 1.05m)
    AZ = 0.65
    add_box(parts, (AX, AY, AZ + 0.045), (0.34, 0.22, 0.09), (0, 0, 0), m_iron, bevel=0.012)   # Anvil foot
    add_box(parts, (AX, AY, AZ + 0.145), (0.22, 0.14, 0.14), (0, 0, 0), m_iron, bevel=0.010)   # Waist
    add_box(parts, (AX, AY, AZ + 0.275), (0.44, 0.20, 0.14), (0, 0, 0), m_steel, bevel=0.012)  # Top working face
    add_cyl(parts, (AX + 0.30, AY, AZ + 0.29), 0.085, 0.24, (0, 90, 0), m_steel, verts=10, r2=0.015)  # Pointed horn (+X)
    add_box(parts, (AX - 0.27, AY, AZ + 0.30), (0.14, 0.15, 0.09), (0, 0, 0), m_steel, bevel=0.010)   # Heel (-X)

    # Join & Export
    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = "SM_MineFurnace"
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    bpy.ops.export_scene.fbx(
        filepath=OUT_FBX,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )
    print(f"[FURNACE_C_OK] {OUT_FBX} dims={tuple(round(x,2) for x in obj.dimensions)} faces={len(obj.data.polygons)}")

    # Render 3/4 verification preview!
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 42.0
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    sc.camera = cam
    cam.location = (5.0, -3.6, 3.1)
    direction = Vector((0.0, 0.2, 1.4)) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.light = "STUDIO"
    sc.render.resolution_x = 640
    sc.render.resolution_y = 640
    sc.render.filepath = PREVIEW_PNG
    bpy.ops.render.render(write_still=True)
    print(f"[FURNACE_C_PREVIEW] {PREVIEW_PNG}")


if __name__ == "__main__":
    run()
