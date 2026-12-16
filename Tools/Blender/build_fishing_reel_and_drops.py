"""
RocketYard - Step 2 Asset Builder
1. Separates/cleans SM_Tool_FishingRod.fbx and exports SM_FishingRod_Reel.fbx
   (centered at exact reel axle so Roll rotates both spool face & crank handle in 1st-person view).
2. Builds SM_Item_Tallow.fbx (Hurda-Pop tallow grease jar) and SM_Item_FishMeat.fbx (salmon steak cut).
3. Generates 2D Concept C textures:
   - T_Icon_FishMeat.png (128x128)
   - T_UI_FishDialFrame.png (512x288)
   - T_UI_FishDialNeedle.png (64x256, pivot at (0.5, 0.85))
"""

import os
import math
import zlib
import struct
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

PROJECT_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
TOOLS_DIR = os.path.join(PROJECT_ROOT, "SourceArt", "Art", "Tools")
FISH_DIR = os.path.join(PROJECT_ROOT, "SourceArt", "Art", "Fishing")
UI_DIR = os.path.join(PROJECT_ROOT, "SourceArt", "UI", "Theme", "ConceptC")

ROD_FBX = os.path.join(TOOLS_DIR, "SM_Tool_FishingRod.fbx")
ROD_BACKUP_FBX = os.path.join(TOOLS_DIR, "SM_Tool_FishingRod_ORIG_BAK.fbx")
REEL_FBX = os.path.join(TOOLS_DIR, "SM_FishingRod_Reel.fbx")
TALLOW_FBX = os.path.join(FISH_DIR, "SM_Item_Tallow.fbx")
FISHMEAT_FBX = os.path.join(FISH_DIR, "SM_Item_FishMeat.fbx")


def write_png_rgba(filepath, arr):
    """arr is (H, W, 4) uint8 numpy array."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    h, w, c = arr.shape
    assert c == 4
    raw = b"".join(b"\x00" + arr[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    with open(filepath, "wb") as f:
        f.write(png)
    print(f"[PNG_OK] {filepath} ({w}x{h})")


def make_mat(name, base_color, roughness=0.55, metallic=0.0):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def clean_rod_and_build_reel():
    import shutil
    if not os.path.exists(ROD_BACKUP_FBX):
        shutil.copy2(ROD_FBX, ROD_BACKUP_FBX)

    # First strip old static outer cap & protruding crank from backup FBX, preserving UVs & Material.001
    clear_scene()
    bpy.ops.import_scene.fbx(filepath=ROD_BACKUP_FBX)
    rod_obj = [o for o in bpy.data.objects if o.type == "MESH"][0]
    me = rod_obj.data

    bm = bmesh.new()
    bm.from_mesh(me)

    # Find connected components
    visited = set()
    to_delete = set()
    for v in bm.verts:
        if v.index in visited:
            continue
        stack = [v]
        comp = []
        while stack:
            cur = stack.pop()
            if cur.index in visited:
                continue
            visited.add(cur.index)
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    stack.append(ov)
        xs = [c.co.x for c in comp]
        ys = [c.co.y for c in comp]
        zs = [c.co.z for c in comp]
        # Delete the far +X static crank plates/handle AND far -X flat cap plate so our spinning reel sits cleanly
        if 0.27 <= min(zs) and max(zs) <= 0.56:
            if min(xs) > 0.028:
                to_delete.update(comp)
            elif max(xs) < -0.142:
                to_delete.update(comp)

    bmesh.ops.delete(bm, geom=list(to_delete), context="VERTS")
    bm.to_mesh(me)
    bm.free()
    me.update()

    bpy.ops.object.select_all(action="DESELECT")
    rod_obj.select_set(True)
    bpy.context.view_layer.objects.active = rod_obj
    bpy.ops.export_scene.fbx(
        filepath=ROD_FBX,
        use_selection=True,
        apply_unit_scale=True,
        global_scale=1.0,
        axis_forward="Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
    )
    print(f"[ROD_CLEANED] verts={len(me.vertices)} deleted={len(to_delete)}")

    # Now build high-detail spinning SM_FishingRod_Reel.fbx
    # Mounted at local (-15.5, 0.1, 44.3) cm -> axis is X (Roll in UE5 rotates around X!)
    clear_scene()
    m_brass = make_mat("M_Reel_Brass", (0.76, 0.54, 0.17), roughness=0.30, metallic=0.88)
    m_steel = make_mat("M_Reel_Gunmetal", (0.14, 0.16, 0.19), roughness=0.40, metallic=0.82)
    m_knob = make_mat("M_Reel_CrimsonKnob", (0.78, 0.20, 0.12), roughness=0.48, metallic=0.05)
    m_line = make_mat("M_Reel_Line", (0.58, 0.80, 0.88), roughness=0.25, metallic=0.10)

    parts = []

    def add_mesh_part(name, mat, bm_fn):
        mesh = bpy.data.meshes.new(name)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        bm = bmesh.new()
        bm_fn(bm)
        bm.to_mesh(mesh)
        bm.free()
        obj.data.materials.append(mat)
        for p in obj.data.polygons:
            p.use_smooth = True
        parts.append(obj)
        return obj

    # 1. Gunmetal backing disc (rotates around X; X near +0.02..-0.015 relative to pivot)
    def mk_disc(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=28,
            radius1=0.092, radius2=0.088, depth=0.022,
            matrix=Matrix.Rotation(math.pi / 2.0, 4, "Y") @ Matrix.Translation((0, 0, 0.008))
        )
    add_mesh_part("ReelBackingDisc", m_steel, mk_disc)

    # 2. Inner wound fishing line coil (visible ring behind cutouts/spokes)
    def mk_line(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=28,
            radius1=0.072, radius2=0.072, depth=0.032,
            matrix=Matrix.Rotation(math.pi / 2.0, 4, "Y") @ Matrix.Translation((0, 0, 0.018))
        )
    add_mesh_part("ReelLineCoil", m_line, mk_line)

    # 3. Brass Outer Rim Ring + 5 Radial Spokes + Center Hex Nut (facing camera at -X!)
    def mk_brass(bm):
        # Center hub
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=18,
            radius1=0.028, radius2=0.022, depth=0.036,
            matrix=Matrix.Rotation(math.pi / 2.0, 4, "Y") @ Matrix.Translation((0, 0, -0.004))
        )
        # Outer rim torus-like ring (16 segments around YZ plane)
        segs = 28
        r_mid, r_thick = 0.088, 0.010
        ring_verts = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            cy, cz = r_mid * math.cos(a), r_mid * math.sin(a)
            loop = []
            for j in range(8):
                b = 2.0 * math.pi * j / 8
                px = -0.012 + r_thick * math.cos(b)
                rr = r_mid + r_thick * math.sin(b)
                py, pz = rr * math.cos(a), rr * math.sin(a)
                loop.append(bm.verts.new((px, py, pz)))
            ring_verts.append(loop)
        for i in range(segs):
            l1 = ring_verts[i]
            l2 = ring_verts[(i + 1) % segs]
            for j in range(8):
                nj = (j + 1) % 8
                bm.faces.new([l1[j], l1[nj], l2[nj], l2[j]])
        # 5 Brass Spokes connecting center to rim (super clear when spinning!)
        for k in range(5):
            ang = 2.0 * math.pi * k / 5.0
            mat = (
                Matrix.Rotation(ang, 4, "X")
                @ Matrix.Translation((-0.010, 0.0, 0.052))
                @ Matrix.Scale(1.0, 4)
            )
            bmesh.ops.create_cube(bm, size=1.0, matrix=mat @ Matrix.Diagonal((0.012, 0.014, 0.068, 1.0)))
    add_mesh_part("ReelBrassSpokes", m_brass, mk_brass)

    # 4. Prominent L-Crank Arm protruding outward to R=0.115 + back toward -X=-0.065 so player clearly sees it spin!
    def mk_crank_arm(bm):
        # Arm along +Z out to Z=0.115 at X=-0.028
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((-0.028, 0.0, 0.058)) @ Matrix.Diagonal((0.012, 0.020, 0.125, 1.0))
        )
        # Brass counterweight nub on opposite side (-Z)
        bmesh.ops.create_cube(
            bm, size=1.0,
            matrix=Matrix.Translation((-0.028, 0.0, -0.032)) @ Matrix.Diagonal((0.014, 0.024, 0.030, 1.0))
        )
    add_mesh_part("ReelCrankArm", m_steel, mk_crank_arm)

    def mk_crank_knob(bm):
        # Safety-orange/red barrel knob sticking along -X at crank tip Z=0.112
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.017, radius2=0.022, depth=0.055,
            matrix=Matrix.Translation((-0.056, 0.0, 0.112)) @ Matrix.Rotation(math.pi / 2.0, 4, "Y")
        )
        # End cap dome
        bmesh.ops.create_uvsphere(
            bm, u_segments=14, v_segments=8, radius=0.021,
            matrix=Matrix.Translation((-0.082, 0.0, 0.112))
        )
    add_mesh_part("ReelCrankKnob", m_knob, mk_crank_knob)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    reel_obj = bpy.context.active_object
    reel_obj.name = "SM_FishingRod_Reel"

    bpy.ops.export_scene.fbx(
        filepath=REEL_FBX,
        use_selection=True,
        apply_unit_scale=True,
        global_scale=1.0,
        axis_forward="Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
    )
    print(f"[REEL_OK] {REEL_FBX} verts={len(reel_obj.data.vertices)}")


def build_tallow_jar():
    """Hurda-Pop golden tallow grease jar (~22cm tall, pivot z=0)."""
    clear_scene()
    m_wax = make_mat("M_Tallow_Wax", (0.86, 0.68, 0.24), roughness=0.42, metallic=0.02)
    m_lid = make_mat("M_Tallow_Lid", (0.36, 0.31, 0.26), roughness=0.58, metallic=0.72)
    m_label = make_mat("M_Tallow_Label", (0.82, 0.74, 0.54), roughness=0.82, metallic=0.0)
    m_twine = make_mat("M_Tallow_Twine", (0.48, 0.34, 0.18), roughness=0.88, metallic=0.0)

    parts = []

    def add_part(name, mat, fn):
        mesh = bpy.data.meshes.new(name)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        bm = bmesh.new()
        fn(bm)
        bm.to_mesh(mesh)
        bm.free()
        obj.data.materials.append(mat)
        for p in obj.data.polygons:
            p.use_smooth = True
        parts.append(obj)

    # Squat rounded jar body filled with golden tallow
    def mk_body(bm):
        profile = [
            (0.001, 0.000),
            (0.072, 0.000),
            (0.095, 0.022),
            (0.104, 0.075),
            (0.098, 0.135),
            (0.076, 0.165),
            (0.072, 0.192),
            (0.001, 0.192),
        ]
        segs = 24
        rings = []
        for r, z in profile:
            ring = []
            for i in range(segs):
                a = 2.0 * math.pi * i / segs
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), z)))
            rings.append(ring)
        for k in range(len(rings) - 1):
            r1, r2 = rings[k], rings[k + 1]
            for i in range(segs):
                ni = (i + 1) % segs
                bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    add_part("TallowJarBody", m_wax, mk_body)

    # Paper waist band
    def mk_label(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=False, cap_tris=False, segments=24,
            radius1=0.106, radius2=0.102, depth=0.064,
            matrix=Matrix.Translation((0, 0, 0.088))
        )
    add_part("TallowLabel", m_label, mk_label)

    # Rusted tin lid with slight bevel
    def mk_lid(bm):
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.082, radius2=0.078, depth=0.036,
            matrix=Matrix.Translation((0, 0, 0.200))
        )
        # Top bulge disc
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=24,
            radius1=0.068, radius2=0.062, depth=0.010,
            matrix=Matrix.Translation((0, 0, 0.218))
        )
    add_part("TallowLid", m_lid, mk_lid)

    # Hemp twine collar around jar neck
    def mk_twine(bm):
        segs = 24
        r_mid, r_t = 0.076, 0.008
        rings = []
        for i in range(segs):
            a = 2.0 * math.pi * i / segs
            loop = []
            for j in range(8):
                b = 2.0 * math.pi * j / 8
                rr = r_mid + r_t * math.cos(b)
                zz = 0.172 + r_t * math.sin(b)
                loop.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), zz)))
            rings.append(loop)
        for i in range(segs):
            l1, l2 = rings[i], rings[(i + 1) % segs]
            for j in range(8):
                nj = (j + 1) % 8
                bm.faces.new([l1[j], l1[nj], l2[nj], l2[j]])
    add_part("TallowTwine", m_twine, mk_twine)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = "SM_Item_Tallow"
    bpy.ops.export_scene.fbx(
        filepath=TALLOW_FBX,
        use_selection=True,
        apply_unit_scale=True,
        global_scale=1.0,
        axis_forward="Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
    )
    print(f"[TALLOW_OK] {TALLOW_FBX} verts={len(obj.data.vertices)}")


def build_fish_meat():
    """Hurda-Pop chunky salmon horseshoe fillet cut (~26cm x 18cm x 6.5cm, z=0 bottom)."""
    clear_scene()
    m_flesh = make_mat("M_FishMeat_Flesh", (0.86, 0.36, 0.26), roughness=0.45, metallic=0.02)
    m_skin = make_mat("M_FishMeat_Skin", (0.20, 0.27, 0.34), roughness=0.35, metallic=0.25)
    m_bone = make_mat("M_FishMeat_Bone", (0.94, 0.90, 0.80), roughness=0.60, metallic=0.0)

    parts = []

    def add_part(name, mat, fn):
        mesh = bpy.data.meshes.new(name)
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        bm = bmesh.new()
        fn(bm)
        bm.to_mesh(mesh)
        bm.free()
        obj.data.materials.append(mat)
        for p in obj.data.polygons:
            p.use_smooth = True
        parts.append(obj)

    # Outer horseshoe salmon steak cross-section (thick slab lying flat on XY)
    # Parametric horseshoe C-arc from -140 deg to +140 deg around origin
    def horseshoe_pts(n=20, rx=0.125, ry=0.095, inner_rx=0.052, inner_ry=0.028):
        outer = []
        inner = []
        for i in range(n + 1):
            t = -0.82 * math.pi + (1.64 * math.pi) * (i / n)
            outer.append((rx * math.cos(t), ry * math.sin(t)))
            inner.append((inner_rx * math.cos(t) - 0.015, inner_ry * math.sin(t)))
        return outer, list(reversed(inner))

    def mk_flesh(bm):
        outer, inner = horseshoe_pts(22, 0.122, 0.094, 0.044, 0.026)
        poly2d = outer + inner
        m = len(poly2d)
        bot_v = [bm.verts.new((x, y, 0.002)) for (x, y) in poly2d]
        top_v = [bm.verts.new((x * 0.96, y * 0.96, 0.056)) for (x, y) in poly2d]
        bm.faces.new(list(reversed(bot_v)))
        bm.faces.new(top_v)
        for i in range(m):
            ni = (i + 1) % m
            bm.faces.new([bot_v[i], bot_v[ni], top_v[ni], top_v[i]])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    add_part("FishMeatFlesh", m_flesh, mk_flesh)

    # Outer silver-blue skin band hugging the outer curve of the horseshoe
    def mk_skin(bm):
        outer, _ = horseshoe_pts(22, 0.126, 0.098, 0.044, 0.026)
        inner_skin, _ = horseshoe_pts(22, 0.118, 0.090, 0.044, 0.026)
        m = len(outer)
        for i in range(m - 1):
            b0 = bm.verts.new((outer[i][0], outer[i][1], 0.000))
            b1 = bm.verts.new((outer[i + 1][0], outer[i + 1][1], 0.000))
            t1 = bm.verts.new((outer[i + 1][0] * 0.97, outer[i + 1][1] * 0.97, 0.057))
            t0 = bm.verts.new((outer[i][0] * 0.97, outer[i][1] * 0.97, 0.057))
            bm.faces.new([b0, b1, t1, t0])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    add_part("FishMeatSkin", m_skin, mk_skin)

    # Center ivory vertebra spine disc + radial fat/bone marbling ribs
    def mk_bones(bm):
        # Vertebra disc seated at center-back of horseshoe
        bmesh.ops.create_cone(
            bm, cap_ends=True, cap_tris=False, segments=16,
            radius1=0.022, radius2=0.020, depth=0.062,
            matrix=Matrix.Translation((0.022, 0.0, 0.030))
        )
        # Small marbling rib spokes
        for ang in (-0.9, -0.45, 0.0, 0.45, 0.9):
            mat = (
                Matrix.Translation((0.022, 0.0, 0.030))
                @ Matrix.Rotation(ang, 4, "Z")
                @ Matrix.Translation((0.044, 0.0, 0.0))
                @ Matrix.Diagonal((0.068, 0.007, 0.058, 1.0))
            )
            bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    add_part("FishMeatBones", m_bone, mk_bones)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    obj = bpy.context.active_object
    obj.name = "SM_Item_FishMeat"
    bpy.ops.export_scene.fbx(
        filepath=FISHMEAT_FBX,
        use_selection=True,
        apply_unit_scale=True,
        global_scale=1.0,
        axis_forward="Y",
        axis_up="Z",
        mesh_smooth_type="FACE",
    )
    print(f"[FISHMEAT_OK] {FISHMEAT_FBX} verts={len(obj.data.vertices)}")


def gen_fishmeat_icon():
    """128x128 Hurda-Pop stylized salmon steak icon matching Concept C outline aesthetic."""
    w, h = 128, 128
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    # Normalize around center (64, 66) rotated slightly -20 deg for dynamism
    cx, cy = 64.0, 66.0
    ang = math.radians(-22.0)
    dx = (xx - cx) * math.cos(ang) - (yy - cy) * math.sin(ang)
    dy = (xx - cx) * math.sin(ang) + (yy - cy) * math.cos(ang)

    # Outer ellipse minus lower-right V notch (horseshoe steak shape!)
    r_out = np.sqrt((dx / 45.0) ** 2 + (dy / 36.0) ** 2)
    r_belly = np.sqrt(((dx - 16.0) / 22.0) ** 2 + ((dy - 4.0) / 14.0) ** 2)
    in_steak = (r_out <= 1.0) & (r_belly >= 0.72) & ~((dx > 12.0) & (np.abs(dy - 2.0) < (dx - 12.0) * 0.42))

    # Signed-ish border mask via radial steps
    outline = ((r_out <= 1.12) & (r_belly >= 0.56) & ~((dx > 15.0) & (np.abs(dy - 2.0) < (dx - 15.0) * 0.30)))
    skin_band = outline & (r_out >= 0.86) & (dx <= 26.0)

    # Center bone & ribs
    r_spine = np.sqrt(((dx + 6.0) / 9.5) ** 2 + ((dy - 1.0) / 9.5) ** 2)
    ribs = np.zeros((h, w), dtype=bool)
    for ra in (-1.0, -0.45, 0.0, 0.45, 1.0):
        px = dx + 6.0
        py = dy - 1.0
        along = px * math.cos(ra + math.pi) + py * math.sin(ra + math.pi)
        perp = -px * math.sin(ra + math.pi) + py * math.cos(ra + math.pi)
        ribs |= (along > 4.0) & (along < 31.0) & (np.abs(perp) < 2.2)

    img = np.zeros((h, w, 4), dtype=np.uint8)
    # Dark comic outline base
    img[outline] = [28, 22, 20, 255]
    # Silver-blue outer fish skin rim
    img[skin_band] = [56, 78, 96, 255]
    # Rich Hurda-Pop salmon flesh
    shade = np.clip(1.0 - 0.16 * r_out + 0.08 * np.sin((dx + dy) * 0.15), 0.75, 1.12)
    flesh_r = np.clip(226 * shade, 0, 255).astype(np.uint8)
    flesh_g = np.clip(96 * shade, 0, 255).astype(np.uint8)
    flesh_b = np.clip(74 * shade, 0, 255).astype(np.uint8)
    flesh_mask = in_steak & ~skin_band
    img[flesh_mask, 0] = flesh_r[flesh_mask]
    img[flesh_mask, 1] = flesh_g[flesh_mask]
    img[flesh_mask, 2] = flesh_b[flesh_mask]
    img[flesh_mask, 3] = 255

    # White marbling ribs + ivory center spine
    rib_mask = in_steak & ribs & ~skin_band
    img[rib_mask] = [248, 212, 186, 255]
    spine_outer = in_steak & (r_spine <= 1.0)
    spine_hole = in_steak & (r_spine <= 0.42)
    img[spine_outer] = [245, 236, 212, 255]
    img[spine_hole] = [95, 58, 48, 255]

    write_png_rgba(os.path.join(UI_DIR, "T_Icon_FishMeat.png"), img)


def gen_dial_frame_and_needle():
    """
    1. T_UI_FishDialFrame.png (512x288): Semi-circular gunmetal + brass riveted speedometer housing.
       Dial circle center is at (256, 240), outer radius = 224, inner radius = 128.
    2. T_UI_FishDialNeedle.png (64x256): Gold & crimson needle pointing straight UP (-Y),
       pivot brass cap centered at (32, 218) -> UV pivot (0.5, 0.851).
    """
    # --- FRAME ---
    w, h = 512, 288
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = 256.0, 244.0
    dx, dy = xx - cx, yy - cy
    dist = np.sqrt(dx * dx + dy * dy)
    ang = np.arctan2(-dy, dx)  # 0 at right, pi/2 at top, pi at left

    in_upper = dy <= 34.0
    # Outer brass rim + dark gunmetal body + inner bezel
    chassis = in_upper & (dist <= 232.0) & (dist >= 112.0)
    bottom_plinth = (np.abs(dx) <= 232.0) & (dy >= -4.0) & (dy <= 34.0) & (dist >= 76.0)
    hub_dome = (dist <= 78.0) & (dy <= 34.0)
    frame_mask = chassis | bottom_plinth | hub_dome

    img = np.zeros((h, w, 4), dtype=np.uint8)
    # Dark gunmetal base inside frame
    img[frame_mask] = [34, 38, 44, 242]

    # Outer brass bevel ring (dist 216..232 or plinth bottom edge)
    outer_brass = frame_mask & ((dist >= 216.0) | (dy >= 24.0) | (np.abs(dx) >= 218.0))
    img[outer_brass] = [184, 134, 48, 255]
    # Inner dark rim + hairline brass border
    inner_brass = frame_mask & (dist >= 112.0) & (dist <= 122.0)
    img[inner_brass] = [168, 122, 44, 255]
    hub_rim = hub_dome & (dist >= 64.0)
    img[hub_rim] = [176, 128, 46, 255]

    # Crisp radial tick marks between dist 130..144 along upper semicircle (0..180 deg)
    for step in range(13):
        ta = math.pi * (1.0 - step / 12.0)  # pi -> 0
        # angle match
        d_ang = np.abs(np.arctan2(np.sin(ang - ta), np.cos(ang - ta)))
        major = (step % 3 == 0)
        r_lo, r_hi = (128.0, 148.0) if major else (132.0, 144.0)
        w_ang = 0.018 if major else 0.010
        tick = (dy <= 6.0) & (dist >= r_lo) & (dist <= r_hi) & (d_ang <= w_ang)
        if step in (4, 8):
            # Sweet-spot boundary markers highlighted bright gold
            img[tick] = [245, 200, 68, 255]
        else:
            img[tick] = [235, 224, 198, 240]

    # Corner brass rivets around plinth & top crown
    rivets = [(-206, 16), (-142, 16), (142, 16), (206, 16), (0, -223), (-158, -158), (158, -158)]
    for rx, ry in rivets:
        rd = np.sqrt((dx - rx) ** 2 + (dy - ry) ** 2)
        img[rd <= 7.0] = [212, 164, 68, 255]
        img[(rd > 7.0) & (rd <= 9.5)] = [26, 20, 16, 255]

    write_png_rgba(os.path.join(UI_DIR, "T_UI_FishDialFrame.png"), img)

    # --- NEEDLE ---
    nw, nh = 64, 256
    ny, nx = np.mgrid[0:nh, 0:nw].astype(np.float32)
    ncx, ncy = 32.0, 218.0  # Pivot at (0.5, 0.8515)
    ndx, ndy = nx - ncx, ny - ncy
    nimg = np.zeros((nh, nw, 4), dtype=np.uint8)

    # Tapered spear pointer going UP from y=218 to y=22 (length ~196 px)
    t_up = np.clip((218.0 - ny) / 196.0, 0.0, 1.0)
    half_w = 9.0 * (1.0 - t_up) + 1.5
    shaft = (ny >= 22.0) & (ny <= 228.0) & (np.abs(ndx) <= half_w)
    border = (ny >= 18.0) & (ny <= 232.0) & (np.abs(ndx) <= half_w + 2.5)
    cap_d = np.sqrt(ndx * ndx + ndy * ndy)

    nimg[border] = [24, 18, 16, 255]
    nimg[shaft] = [245, 194, 58, 255]
    # Crimson tip highlight
    tip = shaft & (ny <= 68.0)
    nimg[tip] = [232, 68, 52, 255]
    # Brass & gunmetal center pivot boss
    nimg[cap_d <= 20.0] = [24, 18, 16, 255]
    nimg[cap_d <= 17.5] = [208, 156, 54, 255]
    nimg[cap_d <= 8.5] = [44, 48, 56, 255]

    write_png_rgba(os.path.join(UI_DIR, "T_UI_FishDialNeedle.png"), nimg)


if __name__ == "__main__":
    clean_rod_and_build_reel()
    build_tallow_jar()
    build_fish_meat()
    gen_fishmeat_icon()
    gen_dial_frame_and_needle()
    print("[STEP2_ASSETS_COMPLETE]")
