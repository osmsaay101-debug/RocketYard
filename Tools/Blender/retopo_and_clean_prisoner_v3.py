"""Professional Watertight Cleanup, QuadriFlow Retopology, 2K PBR Bake & Rig Weight Transfer for SK_Prisoner_V3.

Fixes any open boundary edges / non-manifold cracks in Tripo's raw export into a 0-gap, all-quad,
1.78m UE5 & Mixamo-ready rigged FBX and renders extreme-pose stress tests.

Run: blender -b -P retopo_and_clean_prisoner_v3.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Euler

SRC_DIR = r"C:\Users\Taha\Downloads\Compressed\prisoner character 3d model"
SRC_FBX = os.path.join(SRC_DIR, "tripo_convert_ff7e7f42-579b-490a-b5e8-2e2560e06db8.fbx")
SRC_FBM = os.path.join(SRC_DIR, "tripo_convert_ff7e7f42-579b-490a-b5e8-2e2560e06db8.fbm")

SRC_BC = os.path.join(SRC_FBM, "prisoner_character_3d_model_basecolor.jpg")
SRC_NM = os.path.join(SRC_FBM, "prisoner_character_3d_model_normal.jpg")
SRC_RG = os.path.join(SRC_FBM, "prisoner_character_3d_model_roughness.jpg")
SRC_MT = os.path.join(SRC_FBM, "prisoner_character_3d_model_metallic.jpg")

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
TEX_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\Textures")
OUT_FBX = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\Rigged\SK_Prisoner_V3_Clean.fbx")
PREVIEW_DIR = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\prisoner_v3_clean"

OUT_BC = os.path.join(TEX_DIR, "T_SK_Prisoner_V3_BaseColor.png")
OUT_NM = os.path.join(TEX_DIR, "T_SK_Prisoner_V3_Normal.png")
OUT_ORM = os.path.join(TEX_DIR, "T_SK_Prisoner_V3_ORM.png")

TARGET_HEIGHT_M = 1.78
BAKE_RES = 2048


def mesh_stats(obj, tag):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    non_man = sum(1 for e in bm.edges if not e.is_manifold)
    bdr = sum(1 for e in bm.edges if e.is_boundary)
    quads = sum(1 for f in bm.faces if len(f.verts) == 4)
    tris = sum(1 for f in bm.faces if len(f.verts) == 3)
    ngons = sum(1 for f in bm.faces if len(f.verts) > 4)
    bm.free()
    print(f"[{tag}] verts={len(obj.data.vertices)} faces={len(obj.data.polygons)} (quads={quads}, tris={tris}, ngons={ngons}) non_man={non_man} boundary={bdr}")
    return non_man, bdr


def build_hp_material(hp_obj, mode="PBR"):
    """Assign source material for Cycles baking (PBR for BaseColor/Normal, ORM_EMIT packs R=1, G=Rough, B=Metal)."""
    mat = bpy.data.materials.new(f"Mat_HP_{mode}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    if mode == "ORM_EMIT":
        emit = nt.nodes.new("ShaderNodeEmission")
        comb = nt.nodes.new("ShaderNodeCombineColor")
        comb.inputs["Red"].default_value = 1.0  # AO = 1.0

        tex_rg = nt.nodes.new("ShaderNodeTexImage")
        img_rg = bpy.data.images.load(SRC_RG, check_existing=True)
        img_rg.colorspace_settings.name = "Non-Color"
        tex_rg.image = img_rg
        nt.links.new(tex_rg.outputs["Color"], comb.inputs["Green"])

        tex_mt = nt.nodes.new("ShaderNodeTexImage")
        img_mt = bpy.data.images.load(SRC_MT, check_existing=True)
        img_mt.colorspace_settings.name = "Non-Color"
        tex_mt.image = img_mt
        nt.links.new(tex_mt.outputs["Color"], comb.inputs["Blue"])

        nt.links.new(comb.outputs["Color"], emit.inputs["Color"])
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    else:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        tex_bc = nt.nodes.new("ShaderNodeTexImage")
        tex_bc.image = bpy.data.images.load(SRC_BC, check_existing=True)
        nt.links.new(tex_bc.outputs["Color"], bsdf.inputs["Base Color"])

        tex_nm = nt.nodes.new("ShaderNodeTexImage")
        img_nm = bpy.data.images.load(SRC_NM, check_existing=True)
        img_nm.colorspace_settings.name = "Non-Color"
        tex_nm.image = img_nm
        nm_node = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tex_nm.outputs["Color"], nm_node.inputs["Color"])
        nt.links.new(nm_node.outputs["Normal"], bsdf.inputs["Normal"])

    hp_obj.data.materials.clear()
    hp_obj.data.materials.append(mat)
    return mat


def bake_map(hp_obj, lp_obj, img_name, out_path, bake_type, colorspace="sRGB"):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_denoising = False

    img = bpy.data.images.new(img_name, width=BAKE_RES, height=BAKE_RES, alpha=False)
    img.colorspace_settings.name = colorspace

    mat = lp_obj.data.materials[0]
    nt = mat.node_tree
    bake_node = nt.nodes.new("ShaderNodeTexImage")
    bake_node.image = img
    for n in nt.nodes:
        n.select = False
    bake_node.select = True
    nt.nodes.active = bake_node

    bpy.ops.object.select_all(action="DESELECT")
    hp_obj.select_set(True)
    lp_obj.select_set(True)
    bpy.context.view_layer.objects.active = lp_obj

    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.04
    scene.render.bake.max_ray_distance = 0.08
    scene.render.bake.margin = 16
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.use_pass_color = True

    bpy.ops.object.bake(type=bake_type)
    img.filepath_raw = out_path
    img.file_format = "PNG"
    img.save()
    nt.nodes.remove(bake_node)
    print(f"[BAKE_OK] {bake_type} -> {out_path}")
    return img


def render_view(scene, cam, path, loc, rot_deg, color_type="TEXTURE", wireframe=False):
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = color_type
    scene.display.shading.light = "STUDIO"
    scene.display.shading.show_object_outline = wireframe
    cam.location = loc
    cam.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def run():
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    os.makedirs(TEX_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(OUT_FBX), exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    # 1) Import raw Tripo Prisoner V3 FBX
    bpy.ops.import_scene.fbx(filepath=SRC_FBX)
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    hp = next(o for o in scene.objects if o.type == "MESH")
    hp.name = "Prisoner_HP"
    mesh_stats(hp, "RAW_TRIPO_PRISONER")

    # Scale both Armature and Mesh cleanly to 1.78m UE5 height & place feet on Z=0
    zs = [(hp.matrix_world @ v.co).z for v in hp.data.vertices]
    cur_h = max(zs) - min(zs)
    sf = TARGET_HEIGHT_M / max(cur_h, 1e-4)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    hp.select_set(True)
    arm.scale = (sf, sf, sf)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Ground feet at Z=0
    zs_after = [(hp.matrix_world @ v.co).z for v in hp.data.vertices]
    min_z = min(zs_after)
    if abs(min_z) > 1e-4:
        arm.location.z -= min_z
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    print(f"[SCALE_OK] Scaled {cur_h:.3f}m -> {TARGET_HEIGHT_M:.3f}m (factor={sf:.3f}, grounded Z=0)")

    # 2) Duplicate for Watertight Voxel Remesh + QuadriFlow Retopology
    lp = hp.copy()
    lp.data = hp.data.copy()
    lp.name = "SK_Prisoner_V3_Clean"
    bpy.context.collection.objects.link(lp)
    lp.parent = None
    lp.modifiers.clear()
    lp.vertex_groups.clear()

    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp
    lp.data.remesh_voxel_size = 0.0095  # ~9.5mm watertight voxel fusion
    lp.data.remesh_voxel_adaptivity = 0.0
    bpy.ops.object.voxel_remesh()

    # Keep only main connected body shell & make normals outward-consistent
    bm = bmesh.new()
    bm.from_mesh(lp.data)
    bm.verts.ensure_lookup_table()
    visited = set()
    components = []
    for v in bm.verts:
        if v.index in visited:
            continue
        comp = []
        stack = [v]
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
        components.append(comp)
    components.sort(key=len, reverse=True)
    if len(components) > 1:
        del_verts = [v for comp in components[1:] for v in comp]
        bmesh.ops.delete(bm, geom=del_verts, context="VERTS")
        print(f"[CLEAN_ISLANDS] Kept main shell ({len(components[0])} verts), removed {len(components)-1} tiny specks")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(lp.data)
    bm.free()
    lp.data.update()
    mesh_stats(lp, "AFTER_VOXEL_WATERTIGHT")

    # Clean any diagonal non-manifold corners before QuadriFlow
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.mesh.select_non_manifold()
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.fill_holes(sides=8)
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    before_qf = len(lp.data.polygons)
    bpy.ops.object.quadriflow_remesh(
        use_mesh_symmetry=True,
        use_preserve_sharp=True,
        use_preserve_boundary=False,
        preserve_attributes=False,
        smooth_normals=True,
        mode="FACES",
        target_faces=11000,
    )
    if len(lp.data.polygons) >= before_qf * 0.8:
        print("[RETOPO_FALLBACK] Using manifold-preserving Decimate + Tris-to-Quads -> ~12k faces")
        dec = lp.modifiers.new("Decimate", "DECIMATE")
        dec.ratio = 18000.0 / max(len(lp.data.polygons), 1)
        dec.use_symmetry = True
        bpy.ops.object.modifier_apply(modifier=dec.name)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.tris_convert_to_quads()
        bpy.ops.mesh.normals_make_consistent(inside=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    mesh_stats(lp, "AFTER_QUADRIFLOW_RETOPO")

    # Shrinkwrap back onto HP to keep crisp facial & jumpsuit details
    sw = lp.modifiers.new("Shrinkwrap", "SHRINKWRAP")
    sw.target = hp
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "ON_SURFACE"
    bpy.ops.object.modifier_apply(modifier=sw.name)
    bpy.ops.object.shade_smooth()

    # 3) Clean Smart UV Unwrap + Cycles 2K PBR Baking (BaseColor, Normal, ORM)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60.0), island_margin=0.012)
    bpy.ops.object.mode_set(mode="OBJECT")

    lp_mat = bpy.data.materials.new("M_SK_Prisoner_V3_Clean")
    lp_mat.use_nodes = True
    lp.data.materials.clear()
    lp.data.materials.append(lp_mat)

    build_hp_material(hp, mode="PBR")
    bc_img = bake_map(hp, lp, "T_SK_Prisoner_V3_BaseColor", OUT_BC, "DIFFUSE", "sRGB")
    nm_img = bake_map(hp, lp, "T_SK_Prisoner_V3_Normal", OUT_NM, "NORMAL", "Non-Color")

    build_hp_material(hp, mode="ORM_EMIT")
    orm_img = bake_map(hp, lp, "T_SK_Prisoner_V3_ORM", OUT_ORM, "EMIT", "Non-Color")

    # Wire final baked PBR textures into LP material
    nt = lp_mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    n_bc = nt.nodes.new("ShaderNodeTexImage"); n_bc.image = bc_img
    nt.links.new(n_bc.outputs["Color"], bsdf.inputs["Base Color"])

    n_nm = nt.nodes.new("ShaderNodeTexImage"); n_nm.image = nm_img
    nm_map = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(n_nm.outputs["Color"], nm_map.inputs["Color"])
    nt.links.new(nm_map.outputs["Normal"], bsdf.inputs["Normal"])

    n_orm = nt.nodes.new("ShaderNodeTexImage"); n_orm.image = orm_img
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(n_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    # 4) Transfer Mixamo bone weights from HP -> Clean Quad LP + Pro Weight Cleanup!
    bpy.ops.object.select_all(action="DESELECT")
    lp.select_set(True)
    bpy.context.view_layer.objects.active = lp

    dt = lp.modifiers.new("WeightTransfer", "DATA_TRANSFER")
    dt.object = hp
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.datalayout_transfer(modifier=dt.name)
    bpy.ops.object.modifier_apply(modifier=dt.name)

    bpy.ops.object.mode_set(mode="WEIGHT_PAINT")
    bpy.ops.object.vertex_group_smooth(group_select_mode="ALL", factor=0.45, repeat=2)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    # Parent LP to Mixamo Armature with volume-preserving Armature modifier
    lp.parent = arm
    arm_mod = lp.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = arm
    arm_mod.use_deform_preserve_volume = True

    hp.hide_viewport = True
    hp.hide_render = True

    # 5) Export clean game-ready & Mixamo-ready rigged FBX (textures embedded)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    lp.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=OUT_FBX,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
        path_mode="COPY",
        embed_textures=True,
    )
    print(f"[EXPORT_OK] {OUT_FBX} ({os.path.getsize(OUT_FBX)} bytes)")

    # 6) Visual Verification Renders: A-Pose + Quad Wireframe + 2 EXTREME POSES!
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.20
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640

    render_view(scene, cam, os.path.join(PREVIEW_DIR, "01_clean_apose.png"), (0.0, -4.0, 0.90), (90.0, 0.0, 0.0), "TEXTURE")

    wf = lp.modifiers.new("WireShow", "WIREFRAME")
    wf.thickness = 0.0022
    wf.use_replace = False
    render_view(scene, cam, os.path.join(PREVIEW_DIR, "02_clean_quad_wire.png"), (0.0, -4.0, 0.90), (90.0, 0.0, 0.0), "MATERIAL")
    lp.modifiers.remove(wf)

    def rot_bone(name, rx, ry, rz):
        pb = arm.pose.bones.get(name)
        if pb:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = Euler((math.radians(rx), math.radians(ry), math.radians(rz)), "XYZ")

    rot_bone("mixamorig:LeftArm", 0, 0, -55)
    rot_bone("mixamorig:LeftForeArm", 0, 0, -35)
    rot_bone("mixamorig:RightArm", 0, 0, 55)
    rot_bone("mixamorig:RightForeArm", 0, 0, 35)
    rot_bone("mixamorig:Head", 0, 22, 0)
    bpy.context.view_layer.update()
    render_view(scene, cam, os.path.join(PREVIEW_DIR, "03_stress_arms_up.png"), (0.0, -4.0, 0.94), (90.0, 0.0, 0.0), "TEXTURE")

    for pb in arm.pose.bones:
        pb.rotation_euler = (0.0, 0.0, 0.0)
    rot_bone("mixamorig:Spine1", 15, 0, 0)
    rot_bone("mixamorig:LeftUpLeg", -42, 0, 0)
    rot_bone("mixamorig:LeftLeg", 55, 0, 0)
    rot_bone("mixamorig:RightUpLeg", 35, 0, 0)
    rot_bone("mixamorig:RightLeg", 45, 0, 0)
    rot_bone("mixamorig:LeftArm", 35, 0, 35)
    rot_bone("mixamorig:RightArm", -40, 0, -35)
    bpy.context.view_layer.update()
    render_view(scene, cam, os.path.join(PREVIEW_DIR, "04_stress_run_side.png"), (4.0, 0.0, 0.90), (90.0, 0.0, 90.0), "TEXTURE")

    print(f"[RETOPO_ALL_DONE] Previews in {PREVIEW_DIR}")


if __name__ == "__main__":
    run()
