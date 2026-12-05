"""Optimize rocket GLB (~35k tris, 11m, 2048px textures), split 5 stages, and rig liftoff + flame animation."""

import math
import os
import shutil
import bmesh
import bpy
from mathutils import Vector

SRC_GLB = r"c:\Users\Taha\Downloads\071ea606289e2bfcf0aaa770808ecb3e.glb"
ROCKET_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Rocket"
TEX_DIR = os.path.join(ROCKET_DIR, "Textures")
RIGGED_DIR = os.path.join(ROCKET_DIR, "Rigged")

TARGET_HEIGHT_M = 11.0
TARGET_TRIS = 35000
TARGET_TEX_SIZE = 2048
FPS = 30


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS


def classify_slot(img_name: str) -> str:
    low = img_name.lower()
    if "normal" in low:
        return "Normal"
    if "metallic" in low or "roughness" in low:
        return "ORM"
    return "BaseColor"


def world_bounds(obj: bpy.types.Object) -> tuple:
    mw = obj.matrix_world
    mn = Vector((1e9, 1e9, 1e9))
    max_c = Vector((-1e9, -1e9, -1e9))
    for v in obj.data.vertices:
        w = mw @ v.co
        mn.x = min(mn.x, w.x); mn.y = min(mn.y, w.y); mn.z = min(mn.z, w.z)
        max_c.x = max(max_c.x, w.x); max_c.y = max(max_c.y, w.y); max_c.z = max(max_c.z, w.z)
    return mn, max_c


def make_flame_mat(name: str, rgba: tuple, emission_strength: float) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = 0.25
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = rgba
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def export_static_fbx(obj: bpy.types.Object, fbx_path: str) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.fbx(
        filepath=fbx_path,
        use_selection=True,
        object_types={"MESH"},
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        path_mode="COPY",
        embed_textures=True,
        add_leaf_bones=False,
    )
    print(f"[Exported Static] {fbx_path} ({os.path.getsize(fbx_path)} bytes)")


def create_sliced_stage(base_obj: bpy.types.Object, stage_name: str, z_cut: float | None) -> bpy.types.Object:
    dup = base_obj.copy()
    dup.data = base_obj.data.copy()
    bpy.context.collection.objects.link(dup)
    dup.name = stage_name
    dup.data.name = f"{stage_name}_Mesh"

    if z_cut is not None:
        bm = bmesh.new()
        bm.from_mesh(dup.data)
        bmesh.ops.bisect_plane(
            bm,
            geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=(0.0, 0.0, z_cut),
            plane_no=(0.0, 0.0, 1.0),
            clear_outer=True,
        )
        bm.to_mesh(dup.data)
        bm.free()
        dup.data.update()
    return dup


def add_flame_cones(name: str, offsets: list, radius: float, length: float, mat: bpy.types.Material) -> bpy.types.Object:
    """Create stylized exhaust flame cones pointing downward (-Z) from nozzle heights."""
    created = []
    for i, (ox, oy, oz) in enumerate(offsets):
        bpy.ops.mesh.primitive_cone_add(
            vertices=14,
            radius1=radius,
            radius2=0.05,
            depth=length,
            location=(ox, oy, oz - length * 0.5),
            rotation=(math.radians(180.0), 0.0, 0.0),
        )
        c = bpy.context.active_object
        c.name = f"{name}_{i}"
        for p in c.data.polygons:
            p.use_smooth = True
        created.append(c)

    bpy.ops.object.select_all(action="DESELECT")
    for c in created:
        c.select_set(True)
    bpy.context.view_layer.objects.active = created[0]
    if len(created) > 1:
        bpy.ops.object.join()
    joined = bpy.context.active_object
    joined.name = name
    joined.data.materials.append(mat)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    return joined


def build_rigged_rocket_and_liftoff(rocket_obj: bpy.types.Object) -> None:
    """Build 4-bone rocket + flame rig and export SK_Rocket_Launch.fbx + Anim_Rocket_Liftoff.fbx."""
    os.makedirs(RIGGED_DIR, exist_ok=True)

    # Create flame meshes at lower engine exits (Z=1.35 pointing downward)
    m_flame_outer = make_flame_mat("M_Rocket_FlameOuter", (1.0, 0.30, 0.02, 1.0), 8.0)
    m_flame_inner = make_flame_mat("M_Rocket_FlameInner", (1.0, 0.92, 0.35, 1.0), 14.0)

    nozzle_pts = [
        (0.0, 1.5, 1.45),      # Main rear booster / tank nozzle
        (-0.75, -1.25, 1.80),  # Left shuttle nozzle
        (0.75, -1.25, 1.80),   # Right shuttle nozzle
    ]
    flame_outer_obj = add_flame_cones("FlameOuterMesh", nozzle_pts, radius=0.68, length=3.4, mat=m_flame_outer)
    flame_inner_obj = add_flame_cones("FlameInnerMesh", nozzle_pts, radius=0.38, length=2.2, mat=m_flame_inner)

    # Physically bisect LaunchPad (Z <= 1.30m) from RocketBody (Z >= 1.30m) so zero triangles stretch
    pad_obj = rocket_obj.copy()
    pad_obj.data = rocket_obj.data.copy()
    bpy.context.collection.objects.link(pad_obj)
    pad_obj.name = "LaunchPadMesh"
    bm_pad = bmesh.new()
    bm_pad.from_mesh(pad_obj.data)
    bmesh.ops.bisect_plane(
        bm_pad,
        geom=bm_pad.verts[:] + bm_pad.edges[:] + bm_pad.faces[:],
        plane_co=(0.0, 0.0, 1.30),
        plane_no=(0.0, 0.0, 1.0),
        clear_outer=True,
    )
    bm_pad.to_mesh(pad_obj.data)
    bm_pad.free()
    pad_obj.data.update()

    body_obj = rocket_obj.copy()
    body_obj.data = rocket_obj.data.copy()
    bpy.context.collection.objects.link(body_obj)
    body_obj.name = "SK_Rocket_Launch"
    bm_body = bmesh.new()
    bm_body.from_mesh(body_obj.data)
    bmesh.ops.bisect_plane(
        bm_body,
        geom=bm_body.verts[:] + bm_body.edges[:] + bm_body.faces[:],
        plane_co=(0.0, 0.0, 1.30),
        plane_no=(0.0, 0.0, 1.0),
        clear_inner=True,
    )
    bm_body.to_mesh(body_obj.data)
    bm_body.free()
    body_obj.data.update()

    print(f"[Rocket Split] LaunchPad verts={len(pad_obj.data.vertices)}, RocketBody verts={len(body_obj.data.vertices)}")

    for obj, gname in (
        (pad_obj, "LaunchPad"),
        (body_obj, "RocketBody"),
        (flame_outer_obj, "FlameOuter"),
        (flame_inner_obj, "FlameInner"),
    ):
        vg = obj.vertex_groups.new(name=gname)
        vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    body_obj.select_set(True)
    pad_obj.select_set(True)
    flame_outer_obj.select_set(True)
    flame_inner_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()
    rocket_sk = bpy.context.active_object
    rocket_sk.name = "SK_Rocket_Launch"
    rocket_sk.data.name = "SK_Rocket_Launch_Mesh"

    # Build 5-bone Armature (LaunchPad stays stationary on ground)
    arm_data = bpy.data.armatures.new("Rocket_Skeleton")
    arm_obj = bpy.data.objects.new("Rocket_Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    fwd_vec = Vector((0.0, -1.0, 0.0))
    bone_defs = [
        ("Root", None, (0.0, 0.0, 0.0), (0.0, 0.0, 0.5), False),
        ("LaunchPad", "Root", (0.0, 0.0, 0.0), (0.0, 0.0, 0.8), True),
        ("RocketBody", "Root", (0.0, 0.0, 0.5), (0.0, 0.0, 3.0), True),
        ("FlameOuter", "RocketBody", (0.0, 0.0, 1.55), (0.0, 0.0, 0.35), True),
        ("FlameInner", "RocketBody", (0.0, 0.0, 1.55), (0.0, 0.0, 0.55), True),
    ]
    ebones = {}
    for bname, pname, head, tail, deform in bone_defs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        eb.use_deform = deform
        eb.align_roll(fwd_vec)
        if pname is not None:
            eb.parent = ebones[pname]
        ebones[bname] = eb

    bpy.ops.object.mode_set(mode="OBJECT")

    rocket_sk.parent = arm_obj
    arm_mod = rocket_sk.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = arm_obj

    # 1. Export Rest-Pose Skeletal Mesh
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)
        pb.scale = (1.0, 1.0, 1.0)

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    rocket_sk.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    sk_path = os.path.join(RIGGED_DIR, "SK_Rocket_Launch.fbx")
    bpy.ops.export_scene.fbx(
        filepath=sk_path,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        mesh_smooth_type="FACE",
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="COPY",
        embed_textures=True,
    )
    print(f"[Exported SK] {sk_path} ({os.path.getsize(sk_path)} bytes)")

    # 2. Keyframe 5.0-second Liftoff + Flame Animation (0..150 @ 30fps)
    arm_obj.animation_data_clear()
    scene = bpy.context.scene
    scene.frame_start = 0
    scene.frame_end = 150

    pb = arm_obj.pose.bones
    for bname in ("LaunchPad", "RocketBody", "FlameOuter", "FlameInner"):
        pb[bname].scale = (1.0, 1.0, 1.0)

    for f in range(0, 151, 2):
        # Rocket lift & shake + pure-translation flame flicker (keeps scale strictly 1.0)
        if f <= 10:
            lift_z = 0.0
            sx, sy = 0.0, 0.0
            rx, ry = 0.0, 0.0
            f_y_out = -4.2
            f_y_in = -3.5
        elif f <= 45:
            t_ign = (f - 10) / 35.0
            lift_z = 0.08 * t_ign
            sx = 0.08 * math.sin(f * 2.3)
            sy = 0.07 * math.cos(f * 2.9)
            rx = math.radians(1.4 * math.sin(f * 1.9))
            ry = math.radians(1.2 * math.cos(f * 2.5))
            f_y_out = -4.2 * (1.0 - t_ign) + 0.35 * math.sin(f * 3.7) * t_ign
            f_y_in = -3.5 * (1.0 - t_ign) - 0.25 * math.sin(f * 4.3) * t_ign
        else:
            t_fly = (f - 45) / 105.0
            lift_z = 0.08 + 45.0 * (t_fly * t_fly)
            sx = 0.04 * math.sin(f * 2.1)
            sy = 0.04 * math.cos(f * 2.7)
            rx = math.radians(0.8 * math.sin(f * 1.7))
            ry = math.radians(0.8 * math.cos(f * 2.2))
            f_y_out = 0.25 + 0.45 * math.sin(f * 4.1)
            f_y_in = 0.15 - 0.35 * math.sin(f * 4.7)

        # Remember bone local +Y points world +Z on RocketBody, and world -Z on FlameOuter/Inner!
        pb["LaunchPad"].location = (0.0, 0.0, 0.0)
        pb["LaunchPad"].rotation_euler = (0.0, 0.0, 0.0)
        pb["RocketBody"].location = (sx, lift_z, sy)
        pb["RocketBody"].rotation_euler = (rx, 0.0, ry)
        pb["FlameOuter"].location = (0.0, f_y_out, 0.0)
        pb["FlameOuter"].rotation_euler = (0.0, 0.0, 0.0)
        pb["FlameInner"].location = (0.0, f_y_in, 0.0)
        pb["FlameInner"].rotation_euler = (0.0, 0.0, 0.0)

        for bname in ("LaunchPad", "RocketBody", "FlameOuter", "FlameInner"):
            pb[bname].keyframe_insert(data_path="location", frame=f)
            pb[bname].keyframe_insert(data_path="rotation_euler", frame=f)

    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    anim_path = os.path.join(RIGGED_DIR, "Anim_Rocket_Liftoff.fbx")
    bpy.ops.export_scene.fbx(
        filepath=anim_path,
        use_selection=True,
        object_types={"ARMATURE"},
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Z",
        axis_up="Y",
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )
    print(f"[Exported Anim] {anim_path} ({os.path.getsize(anim_path)} bytes, frames 0..150)")


def main() -> None:
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=SRC_GLB)

    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()

    rocket = bpy.context.active_object
    rocket.name = "SM_Rocket_Full"
    rocket.data.name = "SM_Rocket_Full_Mesh"

    for idx, mat in enumerate(rocket.data.materials):
        if mat is not None:
            mat.name = "M_SM_Rocket" if idx == 0 else f"M_SM_Rocket_{idx}"

    # Scale to 11.0m tall, center X/Y at 0, ground MinZ at 0
    mn, mx = world_bounds(rocket)
    scale_f = TARGET_HEIGHT_M / max(0.001, mx.z - mn.z)
    rocket.scale = (scale_f, scale_f, scale_f)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    mn, mx = world_bounds(rocket)
    rocket.location = (-0.5 * (mn.x + mx.x), -0.5 * (mn.y + mx.y), -mn.z)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

    # Decimate to ~35k tris
    before_tris = sum(max(0, len(p.vertices) - 2) for p in rocket.data.polygons)
    if before_tris > TARGET_TRIS:
        mod = rocket.modifiers.new("Decimate", "DECIMATE")
        mod.decimate_type = "COLLAPSE"
        mod.ratio = TARGET_TRIS / float(before_tris)
        mod.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="Decimate")

    after_tris = sum(max(0, len(p.vertices) - 2) for p in rocket.data.polygons)
    mn_f, mx_f = world_bounds(rocket)
    dims_f = mx_f - mn_f
    print(f"[Rocket Optimized] Tris: {before_tris} -> {after_tris}, Dims(m): ({dims_f.x:.2f}, {dims_f.y:.2f}, {dims_f.z:.2f})")

    # Resize textures to 2048px, save PNGs, and pack for FBX embed
    os.makedirs(TEX_DIR, exist_ok=True)
    for img in bpy.data.images:
        if img.size[0] == 0 or img.size[1] == 0:
            continue
        if img.size[0] > TARGET_TEX_SIZE or img.size[1] > TARGET_TEX_SIZE:
            img.scale(TARGET_TEX_SIZE, TARGET_TEX_SIZE)
        slot = classify_slot(img.name)
        tex_path = os.path.join(TEX_DIR, f"T_SM_Rocket_{slot}.png")
        img.file_format = "PNG"
        img.filepath_raw = tex_path
        img.save()
        img.pack()

    # Export Full Static Rocket
    os.makedirs(ROCKET_DIR, exist_ok=True)
    export_static_fbx(rocket, os.path.join(ROCKET_DIR, "SM_Rocket_Full.fbx"))

    # Export 5 Build Stages matching DT_RocketParts.csv
    stages = [
        ("SM_Rocket_Stage1_Frame", 2.3),
        ("SM_Rocket_Stage2_Hull", 5.5),
        ("SM_Rocket_Stage3_Fuel", 8.2),
        ("SM_Rocket_Stage4_Engine", 9.8),
        ("SM_Rocket_Stage5_Full", None),
    ]
    for sname, zcut in stages:
        st_obj = create_sliced_stage(rocket, sname, zcut)
        export_static_fbx(st_obj, os.path.join(ROCKET_DIR, f"{sname}.fbx"))
        bpy.data.objects.remove(st_obj, do_unlink=True)

    # Export Rigged Launch Skeletal Mesh + Liftoff/Flame Animation
    build_rigged_rocket_and_liftoff(rocket)


if __name__ == "__main__":
    main()
