"""Exact world-space rest-delta retargeter: Mixamo FBX -> AccuRIG UE5 Mannequin SkeletalMesh."""

import math
import os
import bpy
from mathutils import Matrix, Vector

ACCURIG_FBX = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\accurig_prisoner\Actor\SK_Prisoner_V2\autorig_actor.fbx"
MIXAMO_WALK_FBX = r"c:\Users\Taha\Downloads\Walking.fbx"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\AccuRIG")
PREVIEW_PATH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\accurig_walk_check.png"

os.makedirs(OUT_DIR, exist_ok=True)

# Ordered parent -> child so parent world rotations are always up to date!
BONE_MAP = [
    ("mixamorig:Hips",          "pelvis"),
    ("mixamorig:Spine",         "spine_01"),
    ("mixamorig:Spine1",        "spine_02"),
    ("mixamorig:Spine2",        "spine_03"),
    ("mixamorig:Neck",          "neck_01"),
    ("mixamorig:Head",          "head"),
    ("mixamorig:LeftShoulder",  "clavicle_l"),
    ("mixamorig:LeftArm",       "upperarm_l"),
    ("mixamorig:LeftForeArm",   "lowerarm_l"),
    ("mixamorig:LeftHand",      "hand_l"),
    ("mixamorig:RightShoulder", "clavicle_r"),
    ("mixamorig:RightArm",      "upperarm_r"),
    ("mixamorig:RightForeArm",  "lowerarm_r"),
    ("mixamorig:RightHand",     "hand_r"),
    ("mixamorig:LeftUpLeg",     "thigh_l"),
    ("mixamorig:LeftLeg",       "calf_l"),
    ("mixamorig:LeftFoot",      "foot_l"),
    ("mixamorig:LeftToeBase",   "ball_l"),
    ("mixamorig:RightUpLeg",    "thigh_r"),
    ("mixamorig:RightLeg",      "calf_r"),
    ("mixamorig:RightFoot",     "foot_r"),
    ("mixamorig:RightToeBase",  "ball_r"),
]


def get_rest_world_rot(arm_obj, bone_name):
    b = arm_obj.data.bones.get(bone_name)
    if not b:
        return None
    return (arm_obj.matrix_world @ b.matrix_local).to_3x3().normalized()


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = 30

    # 1) Import AccuRIG UE5 Character
    bpy.ops.import_scene.fbx(filepath=ACCURIG_FBX)
    dst_objs = list(bpy.context.selected_objects)
    dst_arm = next(o for o in dst_objs if o.type == "ARMATURE")
    dst_mesh = next(o for o in dst_objs if o.type == "MESH")
    dst_arm.name = "SK_Prisoner_AccuRIG_Armature"
    dst_mesh.name = "SK_Prisoner_AccuRIG"
    dst_arm.animation_data_clear()

    # Export clean bind-pose SK FBX first
    bind_fbx = os.path.join(OUT_DIR, "SK_Prisoner_AccuRIG.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    dst_arm.select_set(True)
    dst_mesh.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=bind_fbx,
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=True,
        add_leaf_bones=False,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
        mesh_smooth_type="FACE",
    )

    # 2) Import Mixamo Walking FBX
    bpy.ops.import_scene.fbx(filepath=MIXAMO_WALK_FBX)
    src_objs = list(bpy.context.selected_objects)
    src_arm = next(o for o in src_objs if o.type == "ARMATURE")
    src_arm.name = "Mixamo_Source"

    # Determine frame range from source action
    act = src_arm.animation_data.action if src_arm.animation_data else None
    f_start = int(act.frame_range[0]) if act else 1
    f_end = int(act.frame_range[1]) if act else 41

    # Cache rest world rotations & hip heights
    src_rest = {}
    dst_rest = {}
    valid_pairs = []
    for sb, db in BONE_MAP:
        sr = get_rest_world_rot(src_arm, sb)
        dr = get_rest_world_rot(dst_arm, db)
        if sr is not None and dr is not None:
            src_rest[sb] = sr
            dst_rest[db] = dr
            valid_pairs.append((sb, db))

    # Compensate T-Pose (Mixamo) vs 45-deg A-Pose (AccuRIG) on arms!
    # In Blender (-Y forward, +Z up): character's Left arm is +X, Right arm is -X.
    # Rotating Left arm (+X) UP/OUTWARD around +Y is -42 deg; Right arm (-X) UP/OUTWARD around +Y is +42 deg!
    a_to_t_l = Matrix.Rotation(math.radians(-42.0), 3, "Y")
    a_to_t_r = Matrix.Rotation(math.radians( 42.0), 3, "Y")
    arm_offset = {
        "upperarm_l": a_to_t_l, "lowerarm_l": a_to_t_l, "hand_l": a_to_t_l,
        "upperarm_r": a_to_t_r, "lowerarm_r": a_to_t_r, "hand_r": a_to_t_r,
    }
    eye3 = Matrix.Identity(3)

    src_hip_rest_z = (src_arm.matrix_world @ src_arm.data.bones["mixamorig:Hips"].head_local).z
    dst_hip_rest_z = (dst_arm.matrix_world @ dst_arm.data.bones["pelvis"].head_local).z
    hip_scale = dst_hip_rest_z / max(src_hip_rest_z, 1e-4)

    # Set quaternion mode on dst pose bones
    for _, db in valid_pairs:
        dst_arm.pose.bones[db].rotation_mode = "QUATERNION"

    # 3) Frame-by-frame world-space delta retargeting (with In-Place hip bounce!)
    dst_arm.animation_data_clear()
    for f in range(f_start, f_end + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()

        for sb, db in valid_pairs:
            spb = src_arm.pose.bones[sb]
            dpb = dst_arm.pose.bones[db]

            src_cur_w = (src_arm.matrix_world @ spb.matrix).to_3x3().normalized()
            delta_w = src_cur_w @ src_rest[sb].inverted()
            target_w = delta_w @ arm_offset.get(db, eye3) @ dst_rest[db]

            # Convert target world rotation into dpb's local pose rotation
            if dpb.parent:
                parent_cur_w = (dst_arm.matrix_world @ dpb.parent.matrix).to_3x3().normalized()
                parent_rest_w = (dst_arm.matrix_world @ dpb.parent.bone.matrix_local).to_3x3().normalized()
                rest_rel = parent_rest_w.inverted() @ dst_rest[db]
                local_rot = (parent_cur_w @ rest_rel).inverted() @ target_w
            else:
                local_rot = dst_rest[db].inverted() @ target_w

            dpb.rotation_quaternion = local_rot.to_quaternion()
            dpb.keyframe_insert(data_path="rotation_quaternion", frame=f)

            # In-place vertical hip bounce only (zero X/Y drift!)
            if db == "pelvis":
                src_hip_cur_z = (src_arm.matrix_world @ spb.matrix.translation).z
                dz_world = (src_hip_cur_z - src_hip_rest_z) * hip_scale
                # Convert world Z offset to pelvis bone local space
                bone_rest_w = (dst_arm.matrix_world @ dpb.bone.matrix_local).to_3x3().normalized()
                local_off = bone_rest_w.inverted() @ Vector((0.0, 0.0, dz_world))
                dpb.location = local_off
                dpb.keyframe_insert(data_path="location", frame=f)

            bpy.context.view_layer.update()

    # 4) Export retargeted Walk Animation FBX for UE5
    scene.frame_start = f_start
    scene.frame_end = f_end
    walk_fbx = os.path.join(OUT_DIR, "Anim_Prisoner_AccuRIG_Walk.fbx")
    bpy.ops.object.select_all(action="DESELECT")
    dst_arm.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=walk_fbx,
        use_selection=True,
        object_types={"ARMATURE"},
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_simplify_factor=0.0,
        axis_forward="-Y",
        axis_up="Z",
        apply_scale_options="FBX_SCALE_ALL",
    )
    print(f"[RETARGET_OK] Mapped {len(valid_pairs)} bones, frames {f_start}..{f_end} -> {walk_fbx}")

    # 5) Render mid-stride visual verification (hide Mixamo source)
    for o in src_objs:
        o.hide_render = True
        o.hide_viewport = True
    scene.frame_set(f_start + (f_end - f_start) // 4)
    bpy.context.view_layer.update()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.2
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    cam.location = (1.8, -3.5, 0.92)
    cam.rotation_euler = (math.radians(90.0), 0.0, math.radians(27.0))
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.render.filepath = PREVIEW_PATH
    bpy.ops.render.render(write_still=True)
    print(f"[RETARGET_PREVIEW_OK] {PREVIEW_PATH}")


if __name__ == "__main__":
    run()
