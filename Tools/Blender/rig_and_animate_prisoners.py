"""Rig both optimized prisoner characters (12-bone humanoid) and export UE5.8 Idle/Walk/Run FBXs."""

import math
import os
import bpy
from mathutils import Vector

CHAR_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Characters"
RIGGED_DIR = os.path.join(CHAR_DIR, "Rigged")
FPS = 30


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS


def world_dims(obj: bpy.types.Object) -> tuple:
    mw = obj.matrix_world
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for v in obj.data.vertices:
        w = mw @ v.co
        mn.x = min(mn.x, w.x); mn.y = min(mn.y, w.y); mn.z = min(mn.z, w.z)
        mx.x = max(mx.x, w.x); mx.y = max(mx.y, w.y); mx.z = max(mx.z, w.z)
    return mn, mx, mx - mn


def point_to_segment_dist(p: Vector, a: Vector, b: Vector) -> float:
    ab = b - a
    denom = ab.length_squared
    if denom < 1e-8:
        return (p - a).length
    t = max(0.0, min(1.0, (p - a).dot(ab) / denom))
    proj = a + ab * t
    return (p - proj).length


def build_armature(base_name: str, dims: Vector) -> tuple:
    arm_data = bpy.data.armatures.new(f"{base_name}_Skeleton")
    arm_obj = bpy.data.objects.new(f"{base_name}_Armature", arm_data)
    bpy.context.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="EDIT")

    w_x = dims.x
    arm_sh_x = max(0.24, w_x * 0.30)
    arm_el_x = max(0.34, w_x * 0.41)
    leg_x = max(0.14, w_x * 0.15)

    # (name, parent_name, head, tail, use_deform)
    bone_specs = [
        ("Root", None, (0.0, 0.0, 0.0), (0.0, 0.0, 0.12), False),
        ("Pelvis", "Root", (0.0, 0.0, 0.44), (0.0, 0.0, 0.58), True),
        ("Spine", "Pelvis", (0.0, 0.0, 0.58), (0.0, 0.0, 0.96), True),
        ("Head", "Spine", (0.0, 0.0, 0.96), (0.0, 0.0, 1.48), True),
        ("UpperArm_L", "Spine", (-arm_sh_x, 0.0, 0.88), (-arm_el_x, 0.0, 0.66), True),
        ("LowerArm_L", "UpperArm_L", (-arm_el_x, 0.0, 0.66), (-arm_el_x, -0.05, 0.44), True),
        ("UpperArm_R", "Spine", (arm_sh_x, 0.0, 0.88), (arm_el_x, 0.0, 0.66), True),
        ("LowerArm_R", "UpperArm_R", (arm_el_x, 0.0, 0.66), (arm_el_x, -0.05, 0.44), True),
        ("Thigh_L", "Pelvis", (-leg_x, 0.0, 0.45), (-leg_x, 0.0, 0.25), True),
        ("Calf_L", "Thigh_L", (-leg_x, 0.0, 0.25), (-leg_x, 0.0, 0.05), True),
        ("Thigh_R", "Pelvis", (leg_x, 0.0, 0.45), (leg_x, 0.0, 0.25), True),
        ("Calf_R", "Thigh_R", (leg_x, 0.0, 0.25), (leg_x, 0.0, 0.05), True),
    ]

    ebones = {}
    bone_segments = {}
    fwd_vec = Vector((0.0, -1.0, 0.0))
    for bname, parent_name, head, tail, use_deform in bone_specs:
        eb = arm_data.edit_bones.new(bname)
        eb.head = Vector(head)
        eb.tail = Vector(tail)
        eb.use_deform = use_deform
        eb.align_roll(fwd_vec)
        if parent_name is not None:
            eb.parent = ebones[parent_name]
        ebones[bname] = eb
        if use_deform:
            bone_segments[bname] = (Vector(head), Vector(tail))

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj, bone_segments


def skin_mesh_guaranteed(mesh_obj: bpy.types.Object, arm_obj: bpy.types.Object, bone_segments: dict) -> str:
    """Try ARMATURE_AUTO first; fall back to clean distance-weighted skinning if >5% unweighted."""
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj

    heat_ok = False
    try:
        bpy.ops.object.parent_set(type="ARMATURE_AUTO")
        total_v = len(mesh_obj.data.vertices)
        unweighted = sum(1 for v in mesh_obj.data.vertices if len(v.groups) == 0)
        if total_v > 0 and (unweighted / float(total_v)) <= 0.05:
            heat_ok = True
    except Exception:
        heat_ok = False

    if heat_ok:
        return "ARMATURE_AUTO"

    # Clean fallback: remove any partial parent/groups and assign smooth nearest-2 bone weights
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    if mesh_obj.parent is not None:
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    mesh_obj.vertex_groups.clear()
    for mod in list(mesh_obj.modifiers):
        if mod.type == "ARMATURE":
            mesh_obj.modifiers.remove(mod)

    mesh_obj.parent = arm_obj
    arm_mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    arm_mod.object = arm_obj

    vgroups = {bname: mesh_obj.vertex_groups.new(name=bname) for bname in bone_segments}
    mw = mesh_obj.matrix_world
    seg_items = list(bone_segments.items())

    for idx, v in enumerate(mesh_obj.data.vertices):
        p = mw @ v.co
        scored = []
        for bname, (a, b) in seg_items:
            d = point_to_segment_dist(p, a, b)
            # Prevent left/right cross-pulling across center plane
            if bname.endswith("_L") and p.x > 0.03:
                d += 1.5
            elif bname.endswith("_R") and p.x < -0.03:
                d += 1.5
            # Prevent legs pulling upper torso or arms pulling legs
            if bname.startswith(("Thigh", "Calf")) and p.z > 0.56:
                d += 0.8
            if bname.startswith(("UpperArm", "LowerArm")) and p.z < 0.36:
                d += 0.8
            scored.append((d, bname))

        scored.sort(key=lambda item: item[0])
        d0, b0 = scored[0]
        d1, b1 = scored[1]
        if d0 < 1e-5:
            vgroups[b0].add([idx], 1.0, "REPLACE")
        else:
            w0 = 1.0 / (d0 * d0 + 1e-5)
            w1 = 1.0 / (d1 * d1 + 1e-5)
            tot = w0 + w1
            vgroups[b0].add([idx], w0 / tot, "REPLACE")
            vgroups[b1].add([idx], w1 / tot, "REPLACE")

    return "DISTANCE_FALLBACK"


def reset_pose(arm_obj: bpy.types.Object) -> None:
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "XYZ"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_euler = (0.0, 0.0, 0.0)


def key_all_bones(arm_obj: bpy.types.Object, frame: int) -> None:
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="location", frame=frame)
        pb.keyframe_insert(data_path="rotation_euler", frame=frame)


def deg_xyz(rx: float = 0.0, ry: float = 0.0, rz: float = 0.0) -> tuple:
    return (math.radians(rx), math.radians(ry), math.radians(rz))


def build_idle_action(arm_obj: bpy.types.Object) -> int:
    """Tense breathing & nervous left/right glance loop (0..60 @ 30fps = 2.0s)."""
    arm_obj.animation_data_clear()
    reset_pose(arm_obj)

    frames = [0, 15, 30, 45, 60]
    for f in frames:
        reset_pose(arm_obj)
        pb = arm_obj.pose.bones
        if f in (0, 60):
            pb["Spine"].rotation_euler = deg_xyz(2.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(0.0, -4.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(3.0, 0.0, -4.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(3.0, 0.0, 4.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-16.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-16.0, 0.0, 0.0)
        elif f == 15:
            pb["Pelvis"].location = (0.0, 0.012, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(-1.5, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-2.0, 10.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, -7.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, 7.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
        elif f == 30:
            pb["Spine"].rotation_euler = deg_xyz(2.5, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(2.0, -10.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(4.0, 0.0, -4.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(4.0, 0.0, 4.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-16.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-16.0, 0.0, 0.0)
        elif f == 45:
            pb["Pelvis"].location = (0.0, 0.012, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(-1.5, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-1.0, 6.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, -7.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, 7.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
        key_all_bones(arm_obj, f)
    return 60


def build_walk_action(arm_obj: bpy.types.Object) -> int:
    """Stocky waddling convict walk loop (0..30 @ 30fps = 1.0s)."""
    arm_obj.animation_data_clear()
    reset_pose(arm_obj)

    for f in (0, 8, 15, 23, 30):
        reset_pose(arm_obj)
        pb = arm_obj.pose.bones
        if f in (0, 30):
            # Left leg forward, Right arm forward
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, -4.5)
            pb["Spine"].rotation_euler = deg_xyz(4.0, 5.0, 3.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-28.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(12.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(24.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(18.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(22.0, 0.0, -6.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(-22.0, 0.0, 6.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-18.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-24.0, 0.0, 0.0)
        elif f == 8:
            # Passing bounce + knee bend
            pb["Pelvis"].location = (0.0, 0.035, 0.0)
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(6.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-4.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(6.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-10.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(30.0, 0.0, 0.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
        elif f == 15:
            # Right leg forward, Left arm forward
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, 4.5)
            pb["Spine"].rotation_euler = deg_xyz(4.0, -5.0, -3.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(24.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(18.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-28.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(12.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(-22.0, 0.0, -6.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(22.0, 0.0, 6.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-24.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-18.0, 0.0, 0.0)
        elif f == 23:
            pb["Pelvis"].location = (0.0, 0.035, 0.0)
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(6.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-10.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(30.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-4.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(6.0, 0.0, 0.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-20.0, 0.0, 0.0)
        key_all_bones(arm_obj, f)
    return 30


def build_run_action(arm_obj: bpy.types.Object) -> int:
    """Energetic panicked convict run loop (0..20 @ 30fps = 0.67s)."""
    arm_obj.animation_data_clear()
    reset_pose(arm_obj)

    for f in (0, 5, 10, 15, 20):
        reset_pose(arm_obj)
        pb = arm_obj.pose.bones
        if f in (0, 20):
            pb["Pelvis"].location = (0.0, -0.015, 0.0)
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, -6.0)
            pb["Spine"].rotation_euler = deg_xyz(14.0, 8.0, 3.0)
            pb["Head"].rotation_euler = deg_xyz(-10.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-44.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(24.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(38.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(42.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(42.0, 0.0, -10.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(-42.0, 0.0, 10.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-45.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-55.0, 0.0, 0.0)
        elif f == 5:
            pb["Pelvis"].location = (0.0, 0.055, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(16.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-12.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-8.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(10.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-18.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(52.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, -10.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, 10.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-48.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-48.0, 0.0, 0.0)
        elif f == 10:
            pb["Pelvis"].location = (0.0, -0.015, 0.0)
            pb["Pelvis"].rotation_euler = deg_xyz(0.0, 0.0, 6.0)
            pb["Spine"].rotation_euler = deg_xyz(14.0, -8.0, -3.0)
            pb["Head"].rotation_euler = deg_xyz(-10.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(38.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(42.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-44.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(24.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(-42.0, 0.0, -10.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(42.0, 0.0, 10.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-55.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-45.0, 0.0, 0.0)
        elif f == 15:
            pb["Pelvis"].location = (0.0, 0.055, 0.0)
            pb["Spine"].rotation_euler = deg_xyz(16.0, 0.0, 0.0)
            pb["Head"].rotation_euler = deg_xyz(-12.0, 0.0, 0.0)
            pb["Thigh_L"].rotation_euler = deg_xyz(-18.0, 0.0, 0.0)
            pb["Calf_L"].rotation_euler = deg_xyz(52.0, 0.0, 0.0)
            pb["Thigh_R"].rotation_euler = deg_xyz(-8.0, 0.0, 0.0)
            pb["Calf_R"].rotation_euler = deg_xyz(10.0, 0.0, 0.0)
            pb["UpperArm_L"].rotation_euler = deg_xyz(0.0, 0.0, -10.0)
            pb["UpperArm_R"].rotation_euler = deg_xyz(0.0, 0.0, 10.0)
            pb["LowerArm_L"].rotation_euler = deg_xyz(-48.0, 0.0, 0.0)
            pb["LowerArm_R"].rotation_euler = deg_xyz(-48.0, 0.0, 0.0)
        key_all_bones(arm_obj, f)
    return 20


def process_character(src_fbx: str, base_name: str) -> None:
    reset_scene()
    bpy.ops.import_scene.fbx(filepath=src_fbx, use_image_search=True)
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    mesh_obj = meshes[0]
    mesh_obj.name = f"SK_{base_name}"

    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    for img in bpy.data.images:
        if img.size[0] > 0 and not img.packed_file:
            img.pack()

    _, _, dims = world_dims(mesh_obj)
    arm_obj, bone_segments = build_armature(base_name, dims)
    skin_mode = skin_mesh_guaranteed(mesh_obj, arm_obj, bone_segments)
    print(f"[Rigged] SK_{base_name}: skin={skin_mode}, bones={len(arm_obj.data.bones)}, dims=({dims.x:.2f},{dims.y:.2f},{dims.z:.2f})")

    os.makedirs(RIGGED_DIR, exist_ok=True)

    # 1. Export Skeletal Mesh (Rest Pose, embedded textures)
    reset_pose(arm_obj)
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    sk_path = os.path.join(RIGGED_DIR, f"SK_{base_name}.fbx")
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

    # 2. Export 3 Animation-Only FBXs
    anim_builders = [
        ("Idle", build_idle_action),
        ("Walk", build_walk_action),
        ("Run", build_run_action),
    ]
    scene = bpy.context.scene
    for anim_name, builder in anim_builders:
        end_frame = builder(arm_obj)
        scene.frame_start = 0
        scene.frame_end = end_frame
        bpy.ops.object.select_all(action="DESELECT")
        arm_obj.select_set(True)
        bpy.context.view_layer.objects.active = arm_obj
        anim_path = os.path.join(RIGGED_DIR, f"Anim_{base_name}_{anim_name}.fbx")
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
        print(f"[Exported Anim] {anim_path} ({os.path.getsize(anim_path)} bytes, frames 0..{end_frame})")


def main() -> None:
    targets = [
        (os.path.join(CHAR_DIR, "SM_Prisoner_Striped.fbx"), "Prisoner_Striped"),
        (os.path.join(CHAR_DIR, "SM_Prisoner_Orange.fbx"), "Prisoner_Orange"),
    ]
    for src_fbx, base_name in targets:
        process_character(src_fbx, base_name)


if __name__ == "__main__":
    main()
