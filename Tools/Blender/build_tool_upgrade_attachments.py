"""
Builds 16 detailed, multi-part 3D upgrade attachment meshes (4 tools x 4 upgrade tiers LV.2..LV.5)
precisely fitted to the exact measured local-space geometry of:
  - SM_Tool_PickAxe.fbx   (Z=[0.00, 0.88], head X=[-0.44, 0.44] @ Z~0.72)
  - SM_Tool_Hoe.fbx       (Z=[0.00, 1.20], head @ Z~1.05)
  - SM_Tool_FishingRod.fbx(Z=[0.00, 1.65], reel @ Z~0.28)
  - SM_Tool_Flashlight.fbx(Z=[0.00, 0.343], head @ Z~0.27..0.343)

Exports FBX files to SourceArt/Art/Tools/Upgrades/SM_Upg_<Tool>_Lv<2..5>.fbx
with 5 clean PBR materials (DarkSteel, AntiqueBrass, LeatherGrip, EmissiveAmber, EmissiveCyan).
"""

import os
import math
import bpy
import bmesh
from mathutils import Matrix, Vector, Euler

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Tools\Upgrades")
os.makedirs(OUT_DIR, exist_ok=True)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_mat(name, base_color, metallic=0.85, roughness=0.35, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission and emission_strength > 0.0:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def create_materials():
    return {
        "steel":  make_mat("M_Upg_DarkSteel",    (0.16, 0.18, 0.21), metallic=0.92, roughness=0.34),
        "brass":  make_mat("M_Upg_AntiqueBrass", (0.72, 0.52, 0.20), metallic=0.94, roughness=0.28),
        "leather":make_mat("M_Upg_LeatherGrip",  (0.24, 0.13, 0.07), metallic=0.05, roughness=0.72),
        "amber":  make_mat("M_Upg_EmissiveAmber",(0.98, 0.62, 0.12), metallic=0.10, roughness=0.18, emission=(1.0, 0.58, 0.10), emission_strength=5.5),
        "cyan":   make_mat("M_Upg_EmissiveCyan", (0.14, 0.88, 0.92), metallic=0.10, roughness=0.18, emission=(0.15, 0.92, 0.98), emission_strength=5.5),
    }


def add_cylinder(parts, mat, loc, radius, depth, rot=(0, 0, 0), segs=20, bevel=0.002):
    bpy.ops.mesh.primitive_cylinder_add(vertices=segs, radius=radius, depth=depth, location=loc, rotation=rot)
    obj = bpy.context.active_object
    if bevel > 0.0:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, radius * 0.25, depth * 0.25), segments=2, affect='EDGES')
        bm.to_mesh(obj.data)
        bm.free()
    obj.data.materials.append(mat)
    parts.append(obj)
    return obj


def add_box(parts, mat, loc, size, rot=(0, 0, 0), bevel=0.002):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0.0:
        bm = bmesh.new()
        bm.from_mesh(obj.data)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=min(bevel, min(size) * 0.22), segments=2, affect='EDGES')
        bm.to_mesh(obj.data)
        bm.free()
    obj.data.materials.append(mat)
    parts.append(obj)
    return obj


def add_torus(parts, mat, loc, major_r, minor_r, rot=(0, 0, 0), maj_segs=28, min_segs=10):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_r, minor_radius=minor_r,
        major_segments=maj_segs, minor_segments=min_segs,
        location=loc, rotation=rot
    )
    obj = bpy.context.active_object
    obj.data.materials.append(mat)
    parts.append(obj)
    return obj


def add_bolt_ring(parts, mat, z, ring_r, count=6, bolt_r=0.0055, bolt_h=0.008):
    for i in range(count):
        ang = (2.0 * math.pi * i) / count
        bx = math.cos(ang) * ring_r
        by = math.sin(ang) * ring_r
        add_cylinder(parts, mat, (bx, by, z), bolt_r, bolt_h, rot=(0.0, math.pi * 0.5, ang), segs=6, bevel=0.001)


def export_parts(parts, filename):
    bpy.ops.object.select_all(action='DESELECT')
    for o in parts:
        o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    merged = bpy.context.active_object
    merged.name = os.path.splitext(filename)[0]
    for poly in merged.data.polygons:
        poly.use_smooth = True
    out_path = os.path.join(OUT_DIR, filename)
    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=True,
        global_scale=1.0,
        apply_scale_options='FBX_SCALE_ALL',
        mesh_smooth_type='FACE',
        add_leaf_bones=False,
    )
    print(f"[UPG_FBX_OK] {filename} (verts={len(merged.data.vertices)})")


# ============================================================================
# 1. PICKAXE ATTACHMENTS (Z=[0.00..0.88], handle radius ~0.028, head Z~0.72)
# ============================================================================
def build_pickaxe_upgrades():
    # LV 2: 3 Bolted Steel Handle Bands + Leather Wrap + Heavy Pommel Cap with Lanyard Ring
    clear_scene(); m = create_materials(); parts = []
    for z in [0.16, 0.34, 0.52]:
        add_cylinder(parts, m["steel"], (0, 0, z), 0.036, 0.032, segs=18, bevel=0.003)
        add_bolt_ring(parts, m["brass"], z, 0.037, count=6, bolt_r=0.005, bolt_h=0.008)
    add_cylinder(parts, m["leather"], (0, 0, 0.25), 0.033, 0.145, segs=16, bevel=0.002)
    add_cylinder(parts, m["steel"], (0, 0, 0.015), 0.041, 0.038, segs=16, bevel=0.004)
    add_torus(parts, m["brass"], (0, 0, -0.015), 0.022, 0.0055, rot=(math.pi * 0.5, 0, 0))
    export_parts(parts, "SM_Upg_PickAxe_Lv2.fbx")

    # LV 3: Heavy Armored Cheek Plates + 8 Brass Bolts + Diagonal Neck Struts
    clear_scene(); m = create_materials(); parts = []
    for sy in [-1.0, 1.0]:
        add_box(parts, m["steel"], (0.0, sy * 0.056, 0.725), (0.20, 0.018, 0.115), bevel=0.004)
        add_box(parts, m["brass"], (0.0, sy * 0.064, 0.725), (0.14, 0.010, 0.065), bevel=0.003)
        for bx in [-0.072, 0.072]:
            for bz in [0.688, 0.762]:
                add_cylinder(parts, m["brass"], (bx, sy * 0.069, bz), 0.008, 0.012, rot=(math.pi * 0.5, 0, 0), segs=6, bevel=0.001)
    for sx in [-1.0, 1.0]:
        add_box(parts, m["steel"], (sx * 0.068, 0.0, 0.615), (0.022, 0.052, 0.145), rot=(0, sx * 0.42, 0), bevel=0.003)
        add_cylinder(parts, m["brass"], (sx * 0.038, 0.0, 0.56), 0.010, 0.065, rot=(math.pi * 0.5, 0, 0), segs=6, bevel=0.001)
    export_parts(parts, "SM_Upg_PickAxe_Lv3.fbx")

    # LV 4: Serrated Saw-Tooth Spine Ridge + Twin Brass Hydraulic Pistons
    clear_scene(); m = create_materials(); parts = []
    add_box(parts, m["steel"], (0.0, 0.0, 0.822), (0.26, 0.036, 0.026), bevel=0.003)
    for i in range(6):
        tx = -0.105 + i * 0.042
        add_box(parts, m["brass"], (tx, 0.0, 0.848), (0.022, 0.022, 0.034), rot=(0, 0.38, 0), bevel=0.002)
    for sx in [-1.0, 1.0]:
        add_cylinder(parts, m["brass"], (sx * 0.098, 0.0, 0.635), 0.014, 0.16, rot=(0, sx * 0.32, 0), segs=12, bevel=0.002)
        add_cylinder(parts, m["steel"], (sx * 0.112, 0.0, 0.675), 0.020, 0.065, rot=(0, sx * 0.32, 0), segs=12, bevel=0.002)
    export_parts(parts, "SM_Upg_PickAxe_Lv4.fbx")

    # LV 5: Glowing Molten-Amber Mine Core Reactor + Armored Cage Ribs
    clear_scene(); m = create_materials(); parts = []
    add_cylinder(parts, m["amber"], (0.0, 0.0, 0.775), 0.038, 0.115, rot=(0, math.pi * 0.5, 0), segs=20, bevel=0.003)
    for xoff in [-0.048, 0.0, 0.048]:
        add_torus(parts, m["brass"], (xoff, 0.0, 0.775), 0.044, 0.007, rot=(0, math.pi * 0.5, 0))
    for ang_deg in [35, 145, 215, 325]:
        rad = math.radians(ang_deg)
        add_box(parts, m["steel"], (0.0, math.cos(rad) * 0.046, 0.775 + math.sin(rad) * 0.046), (0.125, 0.010, 0.010), bevel=0.002)
    for sy in [-1.0, 1.0]:
        add_box(parts, m["amber"], (0.0, sy * 0.046, 0.65), (0.016, 0.012, 0.15), bevel=0.002)
    export_parts(parts, "SM_Upg_PickAxe_Lv5.fbx")


# ============================================================================
# 2. HOE ATTACHMENTS (Z=[0.00..1.20], head @ Z~1.05)
# ============================================================================
def build_hoe_upgrades():
    # LV 2: 3 Bolted Brass Shaft Ferrules + Spiked Iron Pommel
    clear_scene(); m = create_materials(); parts = []
    for z in [0.22, 0.52, 0.80]:
        add_cylinder(parts, m["steel"], (0, 0, z), 0.032, 0.036, segs=18, bevel=0.003)
        add_bolt_ring(parts, m["brass"], z, 0.033, count=6, bolt_r=0.0045, bolt_h=0.007)
    add_cylinder(parts, m["leather"], (0, 0, 0.37), 0.029, 0.24, segs=16, bevel=0.002)
    add_cylinder(parts, m["brass"], (0, 0, 0.018), 0.036, 0.042, segs=16, bevel=0.004)
    export_parts(parts, "SM_Upg_Hoe_Lv2.fbx")

    # LV 3: Forged Side Wing Guards + Twin Diagonal Brace Struts
    clear_scene(); m = create_materials(); parts = []
    add_cylinder(parts, m["steel"], (0, 0, 1.02), 0.044, 0.085, segs=18, bevel=0.004)
    for sx in [-1.0, 1.0]:
        add_box(parts, m["steel"], (sx * 0.095, 0.0, 1.04), (0.12, 0.022, 0.068), rot=(0, sx * -0.25, 0), bevel=0.003)
        add_box(parts, m["brass"], (sx * 0.055, 0.0, 0.93), (0.018, 0.042, 0.16), rot=(0, sx * 0.36, 0), bevel=0.003)
    export_parts(parts, "SM_Upg_Hoe_Lv3.fbx")

    # LV 4: Triple Cultivator Tines + Brass Crossbar
    clear_scene(); m = create_materials(); parts = []
    add_box(parts, m["brass"], (0.0, 0.0, 1.11), (0.24, 0.034, 0.032), bevel=0.004)
    for tx in [-0.095, 0.0, 0.095]:
        add_box(parts, m["steel"], (tx, -0.055, 1.11), (0.022, 0.12, 0.024), rot=(0.35, 0, 0), bevel=0.002)
        add_cylinder(parts, m["brass"], (tx, 0.0, 1.132), 0.009, 0.014, segs=6, bevel=0.001)
    export_parts(parts, "SM_Upg_Hoe_Lv4.fbx")

    # LV 5: Caged Amber Resonance Core & Brass Crown
    clear_scene(); m = create_materials(); parts = []
    add_cylinder(parts, m["amber"], (0.0, 0.0, 0.97), 0.046, 0.065, segs=20, bevel=0.003)
    add_torus(parts, m["brass"], (0.0, 0.0, 1.005), 0.052, 0.008)
    add_torus(parts, m["brass"], (0.0, 0.0, 0.935), 0.052, 0.008)
    for i in range(4):
        ang = i * math.pi * 0.5
        add_box(parts, m["steel"], (math.cos(ang) * 0.052, math.sin(ang) * 0.052, 0.97), (0.012, 0.012, 0.085), bevel=0.002)
    export_parts(parts, "SM_Upg_Hoe_Lv5.fbx")


# ============================================================================
# 3. FISHING ROD ATTACHMENTS (Z=[0.00..1.65], reel @ Z~0.28)
# ============================================================================
def build_rod_upgrades():
    # LV 2: Machined Brass Reel Seat + Knurled Locking Nuts + Weighted Butt Cap
    clear_scene(); m = create_materials(); parts = []
    add_cylinder(parts, m["brass"], (0, 0, 0.22), 0.028, 0.036, segs=20, bevel=0.003)
    add_cylinder(parts, m["brass"], (0, 0, 0.34), 0.026, 0.032, segs=20, bevel=0.003)
    add_cylinder(parts, m["leather"], (0, 0, 0.11), 0.025, 0.17, segs=18, bevel=0.002)
    add_cylinder(parts, m["brass"], (0, 0, 0.015), 0.030, 0.032, segs=18, bevel=0.004)
    export_parts(parts, "SM_Upg_Rod_Lv2.fbx")

    # LV 3: 6 Precision Brass Line-Guide Rings up the Rod Shaft
    clear_scene(); m = create_materials(); parts = []
    guides = [(0.50, 0.032), (0.72, 0.028), (0.94, 0.024), (1.16, 0.020), (1.36, 0.017), (1.54, 0.014)]
    for gz, gr in guides:
        add_cylinder(parts, m["brass"], (0, 0, gz), 0.016, 0.018, segs=12, bevel=0.002)
        add_box(parts, m["steel"], (-gr * 0.9, 0.0, gz), (gr * 1.4, 0.007, 0.008), bevel=0.001)
        add_torus(parts, m["brass"], (-gr * 1.6, 0.0, gz), gr, 0.0038, rot=(0, 0, 0), maj_segs=20, min_segs=8)
    export_parts(parts, "SM_Upg_Rod_Lv3.fbx")

    # LV 4: Twin-Gear Brass Winch Stabilizer Frame near Reel
    clear_scene(); m = create_materials(); parts = []
    add_cylinder(parts, m["brass"], (-0.055, 0.048, 0.28), 0.042, 0.016, rot=(math.pi * 0.5, 0, 0), segs=16, bevel=0.002)
    add_cylinder(parts, m["steel"], (-0.055, 0.058, 0.28), 0.022, 0.018, rot=(math.pi * 0.5, 0, 0), segs=12, bevel=0.002)
    add_box(parts, m["steel"], (-0.028, 0.042, 0.28), (0.068, 0.014, 0.032), bevel=0.002)
    add_torus(parts, m["brass"], (0.0, 0.0, 0.40), 0.024, 0.006)
    export_parts(parts, "SM_Upg_Rod_Lv4.fbx")

    # LV 5: Luminous Cyan Deep-Sea Sonar Beacon & Glowing Tip Collar
    clear_scene(); m = create_materials(); parts = []
    add_torus(parts, m["cyan"], (0.0, 0.0, 1.60), 0.024, 0.0065)
    add_cylinder(parts, m["cyan"], (-0.055, 0.068, 0.28), 0.016, 0.014, rot=(math.pi * 0.5, 0, 0), segs=16, bevel=0.002)
    add_torus(parts, m["cyan"], (0.0, 0.0, 0.34), 0.030, 0.0055)
    add_torus(parts, m["brass"], (0.0, 0.0, 1.56), 0.022, 0.005)
    export_parts(parts, "SM_Upg_Rod_Lv5.fbx")


# ============================================================================
# 4. FLASHLIGHT ATTACHMENTS (Z=[0.00..0.343], body r~0.048, bezel Z~0.27..0.343)
# ============================================================================
def build_flashlight_upgrades():
    # LV 2: 4 Knurled Tactical Grip Collars + Brass Tail Bumper
    clear_scene(); m = create_materials(); parts = []
    for z in [0.06, 0.11, 0.16, 0.21]:
        add_torus(parts, m["steel"], (0, 0, z), 0.052, 0.009)
    add_cylinder(parts, m["brass"], (0, 0, 0.018), 0.056, 0.034, segs=20, bevel=0.004)
    add_bolt_ring(parts, m["brass"], 0.135, 0.056, count=6, bolt_r=0.0045, bolt_h=0.007)
    export_parts(parts, "SM_Upg_Flash_Lv2.fbx")

    # LV 3: Radial Cooling Fins + 4 Armored Lens Guard Cage Bars
    clear_scene(); m = create_materials(); parts = []
    for z in [0.245, 0.268, 0.290]:
        add_torus(parts, m["steel"], (0, 0, z), 0.072, 0.0075)
    add_torus(parts, m["brass"], (0, 0, 0.352), 0.086, 0.008)
    for i in range(4):
        ang = i * math.pi * 0.5 + math.pi * 0.25
        cx, cy = math.cos(ang) * 0.086, math.sin(ang) * 0.086
        add_box(parts, m["steel"], (cx, cy, 0.312), (0.012, 0.012, 0.095), bevel=0.002)
    export_parts(parts, "SM_Upg_Flash_Lv3.fbx")

    # LV 4: Side-Mounted Dual-Cell Brass Battery Pack & Clamps
    clear_scene(); m = create_materials(); parts = []
    for sy in [-0.022, 0.022]:
        add_cylinder(parts, m["steel"], (0.078, sy, 0.135), 0.020, 0.135, segs=16, bevel=0.003)
        add_cylinder(parts, m["brass"], (0.078, sy, 0.205), 0.022, 0.018, segs=16, bevel=0.002)
        add_cylinder(parts, m["brass"], (0.078, sy, 0.065), 0.022, 0.018, segs=16, bevel=0.002)
    for cz in [0.095, 0.175]:
        add_box(parts, m["brass"], (0.056, 0.0, cz), (0.048, 0.068, 0.018), bevel=0.002)
    export_parts(parts, "SM_Upg_Flash_Lv4.fbx")

    # LV 5: Overclocked Gold-Brass Tactical Shroud & Glowing Power Rings
    clear_scene(); m = create_materials(); parts = []
    add_torus(parts, m["amber"], (0, 0, 0.335), 0.092, 0.0085)
    add_torus(parts, m["cyan"],  (0, 0, 0.228), 0.062, 0.007)
    add_cylinder(parts, m["cyan"], (0.096, 0.0, 0.135), 0.012, 0.065, segs=14, bevel=0.002)
    add_torus(parts, m["brass"], (0, 0, 0.368), 0.094, 0.009)
    export_parts(parts, "SM_Upg_Flash_Lv5.fbx")


def run():
    build_pickaxe_upgrades()
    build_hoe_upgrades()
    build_rod_upgrades()
    build_flashlight_upgrades()
    print("[ALL_16_UPGRADE_ATTACHMENTS_OK]")


if __name__ == "__main__":
    run()
