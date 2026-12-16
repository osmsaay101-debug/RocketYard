"""Model 4 detailed stylized Hurda-Pop sea catches in SourceArt/Art/Fishing/:
  1. SM_Fish_Mackerel.fbx     (~48 cm streamlined ocean-blue mackerel)
  2. SM_Fish_Snapper.fbx      (~56 cm deep-bodied crimson-orange reef snapper)
  3. SM_Catch_YellowBoot.fbx  (~38 cm chunky weathered mustard-yellow rain boot)
  4. SM_Catch_GoldNecklace.fbx (~26 cm metallic gold chain + ruby medallion)

Run: blender --background --python Tools/Blender/build_fishing_catches.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Vector

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Fishing")
os.makedirs(OUT_DIR, exist_ok=True)


def make_mat(name, rgba, metallic=0.1, roughness=0.45, emission=None, em_str=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission and em_str > 0.0:
            bsdf.inputs["Emission Color"].default_value = emission
            bsdf.inputs["Emission Strength"].default_value = em_str
    return mat


def export_selected(filepath):
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.export_scene.fbx(
        filepath=filepath,
        use_selection=True,
        object_types={"MESH"},
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )


def create_loft_body(name, profile_rings, mats, mat_split_z=None):
    """Create a smooth multi-ring lofted fish torso facing +X (profile_rings: [(x, rx_half_width_y, rz_half_height_z, z_off), ...])."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    seg = 12

    rings = []
    for x, ry, rz, z_off in profile_rings:
        ring = []
        for i in range(seg):
            ang = (2.0 * math.pi * i) / seg
            y = math.sin(ang) * ry
            z = math.cos(ang) * rz + z_off
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    # Cap front nose & tail tip
    nose = bm.verts.new((profile_rings[0][0] + 0.028, 0.0, profile_rings[0][3]))
    tail = bm.verts.new((profile_rings[-1][0] - 0.02, 0.0, profile_rings[-1][3]))

    for i in range(seg):
        ni = (i + 1) % seg
        bm.faces.new([nose, rings[0][ni], rings[0][i]])
        bm.faces.new([tail, rings[-1][i], rings[-1][ni]])

    for r in range(len(rings) - 1):
        r0, r1 = rings[r], rings[r + 1]
        for i in range(seg):
            ni = (i + 1) % seg
            f = bm.faces.new([r0[i], r0[ni], r1[ni], r1[i]])
            if mat_split_z is not None and len(mats) > 1:
                cz = sum(v.co.z for v in f.verts) / 4.0
                f.material_index = 0 if cz >= mat_split_z else 1

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    for m in mats:
        obj.data.materials.append(m)
    return obj


def add_fin_prism(name, verts_2d, thickness, mat, rot_x=0.0, loc=(0, 0, 0)):
    """Extrude an XZ polygon into a crisp 3D stylized fin."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    ht = thickness * 0.5
    front = [bm.verts.new((x, -ht, z)) for x, z in verts_2d]
    back = [bm.verts.new((x,  ht, z)) for x, z in verts_2d]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    n = len(verts_2d)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new([front[i], front[ni], back[ni], back[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    obj.rotation_euler = (rot_x, 0.0, 0.0)
    obj.location = loc
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.select_set(False)
    return obj


def add_sphere(name, loc, scale, mat):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=1.0, location=loc)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    o.data.materials.append(mat)
    return o


def build_mackerel():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    mat_back = make_mat("M_Fish_MackerelBack", (0.12, 0.36, 0.56, 1.0), metallic=0.45, roughness=0.32)
    mat_belly = make_mat("M_Fish_MackerelBelly", (0.86, 0.90, 0.92, 1.0), metallic=0.35, roughness=0.35)
    mat_fin = make_mat("M_Fish_MackerelFin", (0.20, 0.44, 0.52, 1.0), metallic=0.20, roughness=0.50)
    mat_eye = make_mat("M_Fish_Eye", (0.05, 0.05, 0.06, 1.0), metallic=0.10, roughness=0.15)
    mat_sclera = make_mat("M_Fish_Sclera", (0.95, 0.94, 0.88, 1.0), metallic=0.0, roughness=0.25)

    # Streamlined 48cm mackerel body (+X = head, -X = tail)
    profile = [
        ( 0.21, 0.016, 0.022,  0.002),
        ( 0.16, 0.036, 0.048,  0.004),
        ( 0.09, 0.048, 0.064,  0.005),
        ( 0.01, 0.050, 0.068,  0.004),
        (-0.08, 0.040, 0.054,  0.002),
        (-0.15, 0.022, 0.030,  0.001),
        (-0.20, 0.012, 0.016,  0.000),
    ]
    parts = [create_loft_body("MackerelBody", profile, [mat_back, mat_belly], mat_split_z=-0.004)]

    # Forked caudal tail fin
    parts.append(add_fin_prism("TailFin", [
        (-0.19,  0.010), (-0.28,  0.075), (-0.24,  0.000), (-0.28, -0.075), (-0.19, -0.010)
    ], 0.010, mat_fin))
    # First & second dorsal fins
    parts.append(add_fin_prism("DorsalMain", [(0.06, 0.056), (-0.01, 0.115), (-0.05, 0.052)], 0.009, mat_fin))
    parts.append(add_fin_prism("DorsalRear", [(-0.08, 0.044), (-0.12, 0.078), (-0.15, 0.028)], 0.008, mat_fin))
    # Ventral & anal fins
    parts.append(add_fin_prism("VentralFin", [(-0.07, -0.042), (-0.12, -0.078), (-0.15, -0.026)], 0.008, mat_fin))
    # Twin pectoral fins
    parts.append(add_fin_prism("PecL", [(0.09, 0.0), (0.01, 0.026), (0.02, -0.022)], 0.008, mat_fin, rot_x=math.radians(52.0), loc=(0.01,  0.045, -0.012)))
    parts.append(add_fin_prism("PecR", [(0.09, 0.0), (0.01, 0.026), (0.02, -0.022)], 0.008, mat_fin, rot_x=math.radians(-52.0), loc=(0.01, -0.045, -0.012)))
    # Gill ridge collar
    parts.append(add_fin_prism("GillL", [(0.11, -0.025), (0.10, 0.025), (0.085, 0.0)], 0.008, mat_back, loc=(0.0,  0.042, 0.0)))
    parts.append(add_fin_prism("GillR", [(0.11, -0.025), (0.10, 0.025), (0.085, 0.0)], 0.008, mat_back, loc=(0.0, -0.042, 0.0)))

    # Bulging Hurda-Pop eyes + pupils
    for side in (-1.0, 1.0):
        parts.append(add_sphere(f"Sclera_{side}", (0.155, side * 0.032, 0.018), (0.016, 0.012, 0.016), mat_sclera))
        parts.append(add_sphere(f"Pupil_{side}",  (0.160, side * 0.039, 0.019), (0.009, 0.008, 0.009), mat_eye))

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.context.active_object.name = "SM_Fish_Mackerel"

    out_path = os.path.join(OUT_DIR, "SM_Fish_Mackerel.fbx")
    export_selected(out_path)
    print(f"[FISH_1_OK] {out_path} verts={len(bpy.context.active_object.data.vertices)}")


def build_snapper():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0

    mat_body = make_mat("M_Fish_SnapperBody", (0.86, 0.25, 0.14, 1.0), metallic=0.18, roughness=0.38)
    mat_belly = make_mat("M_Fish_SnapperBelly", (0.95, 0.72, 0.56, 1.0), metallic=0.12, roughness=0.40)
    mat_fin = make_mat("M_Fish_SnapperFin", (0.94, 0.72, 0.16, 1.0), metallic=0.10, roughness=0.42)
    mat_eye = make_mat("M_Fish_Eye", (0.05, 0.05, 0.06, 1.0), metallic=0.10, roughness=0.15)
    mat_sclera = make_mat("M_Fish_Sclera", (0.96, 0.94, 0.86, 1.0), metallic=0.0, roughness=0.25)

    # Chunky 56cm reef snapper (+X head, -X tail)
    profile = [
        ( 0.23, 0.022, 0.032,  0.000),
        ( 0.17, 0.048, 0.072,  0.004),
        ( 0.09, 0.062, 0.096,  0.006),
        (-0.01, 0.060, 0.098,  0.004),
        (-0.10, 0.044, 0.070,  0.002),
        (-0.18, 0.024, 0.034,  0.000),
        (-0.23, 0.014, 0.020,  0.000),
    ]
    parts = [create_loft_body("SnapperBody", profile, [mat_body, mat_belly], mat_split_z=-0.022)]

    # Wide spiky dorsal crest
    parts.append(add_fin_prism("DorsalSpiky", [
        (0.11, 0.080), (0.07, 0.145), (0.03, 0.130), (-0.01, 0.148),
        (-0.06, 0.128), (-0.11, 0.132), (-0.15, 0.055), (-0.08, 0.065), (0.03, 0.082)
    ], 0.012, mat_fin))
    # Fan tail fin
    parts.append(add_fin_prism("SnapperTail", [
        (-0.21,  0.015), (-0.31,  0.088), (-0.33,  0.035), (-0.30,  0.000),
        (-0.33, -0.035), (-0.31, -0.088), (-0.21, -0.015)
    ], 0.012, mat_fin))
    # Anal & pelvic fins
    parts.append(add_fin_prism("AnalFin", [(-0.05, -0.076), (-0.11, -0.125), (-0.16, -0.045)], 0.011, mat_fin))
    parts.append(add_fin_prism("PelvicL", [(0.05, -0.082), (0.00, -0.126), (-0.04, -0.080)], 0.009, mat_fin))
    # Big pectoral side fins
    parts.append(add_fin_prism("PecL", [(0.08, 0.0), (-0.02, 0.042), (-0.01, -0.036)], 0.010, mat_fin, rot_x=math.radians(48.0), loc=(0.02,  0.056, -0.018)))
    parts.append(add_fin_prism("PecR", [(0.08, 0.0), (-0.02, 0.042), (-0.01, -0.036)], 0.010, mat_fin, rot_x=math.radians(-48.0), loc=(0.02, -0.056, -0.018)))

    # Chunky lower lip bump
    parts.append(add_sphere("LipBump", (0.240, 0.0, -0.008), (0.018, 0.024, 0.012), mat_belly))

    # Eyes
    for side in (-1.0, 1.0):
        parts.append(add_sphere(f"Sclera_{side}", (0.168, side * 0.042, 0.028), (0.020, 0.014, 0.020), mat_sclera))
        parts.append(add_sphere(f"Pupil_{side}",  (0.174, side * 0.050, 0.029), (0.011, 0.009, 0.011), mat_eye))

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.context.active_object.name = "SM_Fish_Snapper"

    out_path = os.path.join(OUT_DIR, "SM_Fish_Snapper.fbx")
    export_selected(out_path)
    print(f"[FISH_2_OK] {out_path} verts={len(bpy.context.active_object.data.vertices)}")


def build_yellow_boot():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    mat_yellow = make_mat("M_Boot_Yellow", (0.92, 0.72, 0.12, 1.0), metallic=0.04, roughness=0.42)
    mat_sole = make_mat("M_Boot_Sole", (0.12, 0.12, 0.13, 1.0), metallic=0.05, roughness=0.78)
    mat_cuff = make_mat("M_Boot_Cuff", (0.76, 0.56, 0.10, 1.0), metallic=0.05, roughness=0.52)

    parts = []
    def add_box(name, loc, dim, mat, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
        o = bpy.context.active_object; o.name = name; o.scale = dim
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        o.data.materials.append(mat); parts.append(o); return o

    def add_cyl(name, loc, rad, dep, mat, verts=16, rot=(0, 0, 0)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=rad, depth=dep, location=loc, rotation=rot)
        o = bpy.context.active_object; o.name = name
        o.data.materials.append(mat); parts.append(o); return o

    # Thick dark treaded rubber sole + heel block (Z = 0.0 .. 0.045)
    add_box("SoleMain", (0.03, 0.0, 0.020), (0.31, 0.145, 0.036), mat_sole)
    add_box("SoleHeel", (-0.09, 0.0, 0.026), (0.11, 0.150, 0.048), mat_sole)
    for t in range(5):
        add_box(f"Tread_{t}", (-0.09 + t * 0.055, 0.0, 0.004), (0.024, 0.150, 0.012), mat_sole)

    # Boot vamp & rounded steel-toe cap (+X front)
    add_box("VampBase", (0.02, 0.0, 0.082), (0.27, 0.138, 0.105), mat_yellow)
    parts.append(add_sphere("ToeCap", (0.145, 0.0, 0.072), (0.088, 0.074, 0.055), mat_yellow))
    add_box("ToeGuard", (0.165, 0.0, 0.046), (0.070, 0.146, 0.042), mat_sole)

    # Vertical rubber ankle shaft (Z = 0.10 .. 0.36)
    shaft = add_cyl("AnkleShaft", (-0.045, 0.0, 0.235), 0.076, 0.27, mat_yellow, verts=18)
    shaft.scale = (1.10, 0.92, 1.0)
    bpy.context.view_layer.objects.active = shaft
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Ankle crease rings & rolled top cuff collar
    for cz in (0.155, 0.195):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.076, minor_radius=0.011, location=(-0.045, 0.0, cz), major_segments=18, minor_segments=8)
        cr = bpy.context.active_object; cr.name = f"Crease_{cz}"
        cr.scale = (1.08, 0.92, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        cr.data.materials.append(mat_cuff); parts.append(cr)

    bpy.ops.mesh.primitive_torus_add(major_radius=0.079, minor_radius=0.015, location=(-0.045, 0.0, 0.368), major_segments=18, minor_segments=10)
    cuff = bpy.context.active_object; cuff.name = "TopCuff"
    cuff.scale = (1.10, 0.94, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    cuff.data.materials.append(mat_cuff); parts.append(cuff)

    # Dark interior well & heel pull strap
    add_cyl("InteriorHole", (-0.045, 0.0, 0.355), 0.062, 0.04, mat_sole, verts=16)
    add_box("HeelStrap", (-0.125, 0.0, 0.352), (0.022, 0.028, 0.055), mat_sole)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.context.active_object.name = "SM_Catch_YellowBoot"
    sc.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    out_path = os.path.join(OUT_DIR, "SM_Catch_YellowBoot.fbx")
    export_selected(out_path)
    print(f"[BOOT_OK] {out_path} verts={len(bpy.context.active_object.data.vertices)}")


def build_gold_necklace():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    sc.cursor.location = (0.0, 0.0, 0.0)

    mat_gold = make_mat("M_Necklace_Gold", (0.98, 0.78, 0.22, 1.0), metallic=0.92, roughness=0.22)
    mat_ruby = make_mat("M_Necklace_Ruby", (0.88, 0.08, 0.14, 1.0), metallic=0.15, roughness=0.10,
                        emission=(0.55, 0.04, 0.06, 1.0), em_str=0.8)

    parts = []
    # Oval necklace chain of 22 interlocking angled gold links lying cleanly on XY plane
    num_links = 22
    rx, ry = 0.095, 0.115
    for i in range(num_links):
        t = (2.0 * math.pi * i) / num_links
        lx = math.cos(t) * rx
        ly = math.sin(t) * ry
        tangent_yaw = t + math.pi * 0.5
        link_roll = math.radians(40.0) if (i % 2 == 0) else math.radians(-40.0)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.017, minor_radius=0.0055,
            location=(lx, ly, 0.012),
            rotation=(link_roll, 0.0, tangent_yaw),
            major_segments=12, minor_segments=6,
        )
        lk = bpy.context.active_object
        lk.name = f"ChainLink_{i}"
        lk.data.materials.append(mat_gold)
        parts.append(lk)

    # Ornate hanging gold medallion at bottom loop (+X = +0.125)
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.042, depth=0.016, location=(0.132, 0.0, 0.014))
    med = bpy.context.active_object; med.name = "MedallionBase"; med.data.materials.append(mat_gold); parts.append(med)

    bpy.ops.mesh.primitive_torus_add(major_radius=0.042, minor_radius=0.007, location=(0.132, 0.0, 0.018), major_segments=16, minor_segments=8)
    bezel = bpy.context.active_object; bezel.name = "MedallionBezel"; bezel.data.materials.append(mat_gold); parts.append(bezel)

    # Faceted crimson ruby gemstone inset in medallion center
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=5, radius=0.024, location=(0.132, 0.0, 0.022))
    gem = bpy.context.active_object; gem.name = "CenterRuby"
    gem.scale = (1.0, 1.0, 0.55)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    gem.data.materials.append(mat_ruby); parts.append(gem)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    bpy.context.active_object.name = "SM_Catch_GoldNecklace"
    sc.cursor.location = (0.0, 0.0, 0.0)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR")

    out_path = os.path.join(OUT_DIR, "SM_Catch_GoldNecklace.fbx")
    export_selected(out_path)
    print(f"[NECKLACE_OK] {out_path} verts={len(bpy.context.active_object.data.vertices)}")


if __name__ == "__main__":
    build_mackerel()
    build_snapper()
    build_yellow_boot()
    build_gold_necklace()
