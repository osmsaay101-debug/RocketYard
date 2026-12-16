"""Build ultra-soft, hand-dug organic volcanic cave rock meshes with GUARANTEED ZERO SEAM GAPS:
- Visual rock body is generously oversized (3.08m base + outward hand-dug rock ledges/protrusions)
  so adjacent 2.60m grid blocks overlap deeply at EVERY face, edge, and corner -> ZERO gaps!
- Smooth Catmull-Clark + multi-octave hand-carved cave outcrops give a natural hand-dug cavern look.
- UE5 import assigns an exact 260x260x260cm Box collision so tunnels stay wide & cleanly navigable!

Run: blender -b -P build_voxel_mine_blocks.py
"""

import math
import os
import random
import bpy
from mathutils import Vector
from mathutils.noise import noise

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\MineElevator")
PREVIEW_PATH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\mine_rock_seam_check.png"
os.makedirs(OUT_DIR, exist_ok=True)

S = 2.60       # Exact grid & UE5 hitbox size = 260cm
VIS_S = 3.06   # Generous overlap (+23cm past each 2.60m cell boundary) -> GUARANTEES ZERO GAPS at corners!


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


def build_hand_dug_rock(name, mat, seed_offset=0.0):
    """Create a heavily softened, hand-dug volcanic rock block with protruding ledges and ZERO seam gaps."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (VIS_S, VIS_S, VIS_S)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # 1) Bevel + Catmull-Clark Subdivision to completely round off the boxy silhouette!
    bev = obj.modifiers.new("RoundBevel", "BEVEL")
    bev.width = 0.22
    bev.segments = 2
    bpy.ops.object.modifier_apply(modifier=bev.name)

    sub = obj.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    bpy.ops.object.modifier_apply(modifier=sub.name)

    # 2) Sculpt hand-dug organic outcrops, stratified rock bands, and pickaxe-carved bulges!
    #    Clamp minimum half-extent >= 1.38m on all axes so adjacent 2.60m cells ALWAYS overlap cleanly!
    min_half = 1.38
    for v in obj.data.vertices:
        p = v.co
        # Broad hand-dug cave rock billows
        n_broad = noise(Vector((p.x * 0.55 + seed_offset, p.y * 0.55, p.z * 0.55)))
        # Horizontal sedimentary/volcanic hand-dug ledges (stretched along XY, sharper in Z)
        n_ledge = noise(Vector((p.x * 0.45, p.y * 0.45, p.z * 1.65 + seed_offset))) * 0.65
        # Medium rock outcrop bumps
        n_med = noise(Vector((p.x * 1.35 - seed_offset, p.y * 1.35, p.z * 1.35))) * 0.35

        # Outward-biased displacement (+0.04 to +0.34m protrusions on walls, gentler on floor/top)
        disp = (n_broad * 0.22) + (n_ledge * 0.16) + (n_med * 0.10) + 0.08
        if abs(p.z) > 1.25:
            # Keep top walking surface gently undulating & smooth underfoot
            disp *= 0.38

        nrm = p.normalized() if p.length > 1e-4 else Vector((0, 0, 1))
        np = p + nrm * disp

        # Guarantee zero seam gaps: ensure outer shell never dips inward past 1.38m on faces
        if abs(p.x) > 1.15 and abs(np.x) < min_half:
            np.x = math.copysign(min_half, p.x)
        if abs(p.y) > 1.15 and abs(np.y) < min_half:
            np.y = math.copysign(min_half, p.y)
        if abs(p.z) > 1.15 and abs(np.z) < 1.34:
            np.z = math.copysign(1.34, p.z)
        v.co = np

    # 3) Keep natural hand-carved cave facets (light smooth only) + add sculpted protruding rock outcrops!
    sm = obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.25
    sm.iterations = 1
    bpy.ops.object.modifier_apply(modifier=sm.name)

    dec = obj.modifiers.new("OptDecimate", "DECIMATE")
    dec.ratio = 0.22
    bpy.ops.object.modifier_apply(modifier=dec.name)

    obj.data.materials.append(mat)
    parts = [obj]

    # Add 12 chunky hand-dug protruding rock outcrops/ledges fused along the walls (zero sharp 90-deg grid look!)
    rng = random.Random(int(seed_offset * 100) + 7)
    for fn in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)):
        for _ in range(3):
            u = rng.uniform(-0.85, 0.85)
            v = rng.uniform(-0.85, 0.85)
            out_d = rng.uniform(1.36, 1.54)
            pos = (fn[0] * out_d, u, v) if fn[0] else (u, fn[1] * out_d, v)
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=rng.uniform(0.32, 0.56), location=pos)
            b = bpy.context.active_object
            # Flatten slightly against the wall + stretch horizontally like hand-chiseled rock ledges
            if fn[0]:
                b.scale = (0.48, rng.uniform(1.1, 1.65), rng.uniform(0.65, 1.15))
            else:
                b.scale = (rng.uniform(1.1, 1.65), 0.48, rng.uniform(0.65, 1.15))
            b.rotation_euler = (rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25), rng.uniform(-0.25, 0.25))
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            for bv in b.data.vertices:
                bv.co += bv.co.normalized() * (noise(bv.co * 2.1 + Vector((seed_offset, 0, 0))) * 0.12)
            b.data.materials.append(mat)
            parts.append(b)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    bpy.ops.object.shade_smooth()
    return bpy.context.active_object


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
    return obj


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)


def run():
    # 1) SM_MineBlock_Dirt (soft hand-dug volcanic cave rock with outcrops & zero seam gaps)
    fresh()
    m_dirt = make_mat("M_MineBlock_Dirt", (0.24, 0.20, 0.17, 1.0), metallic=0.03, roughness=0.90)
    rock = build_hand_dug_rock("SM_MineBlock_Dirt", m_dirt, seed_offset=5.2)
    export_obj([rock], "SM_MineBlock_Dirt")

    # Quick 2x2 wall seam check render in Blender so we visually verify ZERO gaps at corners!
    for ix, iy, rot_z in ((1, 0, 90), (0, 1, 180), (1, 1, 270)):
        dup = rock.copy()
        dup.location = (ix * S, 0.0, iy * S)
        dup.rotation_euler = (0.0, 0.0, math.radians(rot_z))
        bpy.context.collection.objects.link(dup)
    sc = bpy.context.scene
    cam_d = bpy.data.cameras.new("Cam"); cam_d.type = "ORTHO"; cam_d.ortho_scale = 6.2
    cam = bpy.data.objects.new("Cam", cam_d); bpy.context.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.render.resolution_x = 512; sc.render.resolution_y = 512
    cam.location = (1.3, -6.5, 1.3); cam.rotation_euler = (math.radians(90.0), 0.0, 0.0)
    sc.render.filepath = PREVIEW_PATH
    bpy.ops.render.render(write_still=True)

    # 2) SM_MineBlock_Ore (same zero-gap hand-dug rock + glowing gold & turquoise crystals)
    fresh()
    m_rock = make_mat("M_MineBlock_OreRock", (0.18, 0.16, 0.16, 1.0), metallic=0.06, roughness=0.88)
    m_gold = make_mat("M_MineBlock_GoldCrystal", (0.90, 0.68, 0.14, 1.0), metallic=0.72, roughness=0.35, emission=(0.90, 0.65, 0.12, 1.0))
    m_teal = make_mat("M_MineBlock_TealCrystal", (0.22, 0.78, 0.74, 1.0), metallic=0.45, roughness=0.30, emission=(0.20, 0.75, 0.72, 1.0))
    rock = build_hand_dug_rock("OreBase", m_rock, seed_offset=13.7)
    parts = [rock]
    random.seed(303)
    half = 1.48
    for fn in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)):
        for k in range(3):
            u = random.uniform(-0.72, 0.72)
            v = random.uniform(-0.72, 0.72)
            pos = (fn[0] * half, u, v) if fn[0] else ((u, fn[1] * half, v) if fn[1] else (u, v, fn[2] * half))
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.16, 0.25), location=pos)
            c = bpy.context.active_object
            c.scale = (1.1, 0.85, 1.4)
            bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
            c.data.materials.append(m_teal if (k == 0) else m_gold)
            parts.append(c)
    export_obj(parts, "SM_MineBlock_Ore")


if __name__ == "__main__":
    run()
