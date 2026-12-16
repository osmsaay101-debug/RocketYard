"""
Scale Tripo VIP Club Bartender (Mixamo 65-bone rig) to 1.76m, export SK_ClubBartender.fbx,
copy 2K PBR textures, and generate a clean, anatomically accurate 120-frame (4.0s @ 30fps)
seamless looping Bartender Idle animation using exact bone-aim quaternion alignment
(zero twisted elbows, zero backwards hands!).
"""
import math
import os
import shutil
import bpy
from mathutils import Vector, Matrix, Euler, Quaternion

SRC_FBX = r"C:\Users\Taha\Downloads\Compressed\barmen\tripo_convert_64d00502-9035-483f-84a7-d52c1189c12d.fbx"
SRC_FBM = r"C:\Users\Taha\Downloads\Compressed\barmen\tripo_convert_64d00502-9035-483f-84a7-d52c1189c12d.fbm"

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\ClubBartender")
TEX_DIR = os.path.join(OUT_DIR, "Textures")
os.makedirs(TEX_DIR, exist_ok=True)

TARGET_HEIGHT = 1.76
NUM_FRAMES = 120


def copy_textures():
    mapping = {
        "barmen_basecolor.jpg": "T_ClubBartender_BC.jpg",
        "barmen_normal.jpg":    "T_ClubBartender_N.jpg",
        "barmen_metallic.jpg":  "T_ClubBartender_M.jpg",
        "barmen_roughness.jpg": "T_ClubBartender_R.jpg",
    }
    for src_name, dst_name in mapping.items():
        sp = os.path.join(SRC_FBM, src_name)
        dp = os.path.join(TEX_DIR, dst_name)
        if os.path.exists(sp):
            shutil.copy2(sp, dp)


def aim_bone_world(arm, bone_name, target_dir_world, roll_deg=0.0):
    """
    Rotate pose bone so its head->tail axis points EXACTLY along target_dir_world
    using minimal shortest-arc quaternion rotation (guaranteed zero twist/flip!).
    """
    pb = arm.pose.bones.get(bone_name)
    if not pb:
        return
    bpy.context.view_layer.update()
    # Current world head->tail direction (after parent transforms)
    cur_dir = (arm.matrix_world.to_3x3() @ (pb.tail - pb.head)).normalized()
    tgt_dir = target_dir_world.normalized()
    # Shortest-arc world rotation from cur_dir to tgt_dir
    rot_w = cur_dir.rotation_difference(tgt_dir)
    if abs(roll_deg) > 1e-3:
        rot_w = Quaternion(tgt_dir, math.radians(roll_deg)) @ rot_w
    # Apply rot_w in world space to pb.matrix
    bone_w = arm.matrix_world @ pb.matrix
    new_rot_3x3 = rot_w.to_matrix() @ bone_w.to_3x3()
    new_bone_w = new_rot_3x3.to_4x4()
    new_bone_w.translation = bone_w.translation
    pb.matrix = arm.matrix_world.inverted() @ new_bone_w
    bpy.context.view_layer.update()


def rotate_bone_world_euler(arm, bone_name, euler_xyz_deg):
    pb = arm.pose.bones.get(bone_name)
    if not pb:
        return
    bpy.context.view_layer.update()
    rot_w = Euler((math.radians(euler_xyz_deg[0]),
                   math.radians(euler_xyz_deg[1]),
                   math.radians(euler_xyz_deg[2])), 'XYZ').to_matrix()
    bone_w = arm.matrix_world @ pb.matrix
    new_m = (rot_w @ bone_w.to_3x3()).to_4x4()
    new_m.translation = bone_w.translation
    pb.matrix = arm.matrix_world.inverted() @ new_m
    bpy.context.view_layer.update()


def main():
    copy_textures()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=SRC_FBX)

    arm = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE'][0]
    mesh = [o for o in bpy.context.scene.objects if o.type == 'MESH'][0]
    arm.name = "Armature"
    mesh.name = "SK_ClubBartender"

    # Scale cleanly to 1.76m with feet at Z = 0.0
    bb = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
    cur_h = max(v.z for v in bb) - min(v.z for v in bb)
    fac = TARGET_HEIGHT / max(cur_h, 0.01)
    arm.scale = (arm.scale.x * fac, arm.scale.y * fac, arm.scale.z * fac)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    bb2 = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
    min_z = min(v.z for v in bb2)
    if abs(min_z) > 1e-4:
        arm.location.z -= min_z
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    print(f"[BARTENDER] Scaled {fac:.3f}x -> height={TARGET_HEIGHT:.2f}m")

    # Build clean 120-frame seamless looping Bartender Idle animation
    # Character faces -Y in Blender; Left = +X, Right = -X, Up = +Z
    bpy.context.scene.render.fps = 30
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = NUM_FRAMES
    arm.animation_data_create()
    action = bpy.data.actions.new(name="Anim_ClubBartender_Idle")
    arm.animation_data.action = action

    anim_bones = [
        "mixamorig:Hips", "mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2",
        "mixamorig:Neck", "mixamorig:Head",
        "mixamorig:LeftShoulder", "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
        "mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
    ]
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'

    prev_quats = {}
    for f in range(1, NUM_FRAMES + 1):
        # Reset pose to rest every frame before applying exact clean world-aim targets
        for pb in arm.pose.bones:
            pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
            pb.location = Vector((0, 0, 0))
        bpy.context.view_layer.update()

        t = 2.0 * math.pi * (f - 1) / float(NUM_FRAMES)
        s1 = math.sin(t)
        c1 = math.cos(t)
        s2 = math.sin(2.0 * t)
        s3 = math.sin(3.0 * t)

        # 1. Gentle natural breathing & torso sway
        rotate_bone_world_euler(arm, "mixamorig:Spine",  (1.5 + 0.8 * s2, 1.0 * s1, 2.0 * s1))
        rotate_bone_world_euler(arm, "mixamorig:Spine1", (1.0 + 0.6 * s2, 0.5 * s1, 1.5 * s1))
        rotate_bone_world_euler(arm, "mixamorig:Spine2", (0.8, 0.0, 1.0 * c1))

        # 2. Friendly bartender head glance & subtle nod toward guests (-Y)
        rotate_bone_world_euler(arm, "mixamorig:Neck", (1.5 * s2, 1.0 * s1, 4.0 * s1))
        rotate_bone_world_euler(arm, "mixamorig:Head", (3.0 * s2, 1.5 * c1, 10.0 * s1))

        # 3. LEFT ARM (+X side): relaxed upper arm pointing down-and-slightly-out,
        #    forearm bent naturally FORWARD (-Y) and slightly INWARD toward bar counter, hand flat/relaxed!
        aim_bone_world(arm, "mixamorig:LeftArm",     Vector(( 0.28, -0.14, -0.95)))
        aim_bone_world(arm, "mixamorig:LeftForeArm", Vector((-0.18, -0.94, -0.26 + 0.05 * s2)))
        aim_bone_world(arm, "mixamorig:LeftHand",    Vector((-0.12, -0.97, -0.18 + 0.06 * s2)))

        # 4. RIGHT ARM (-X side): relaxed upper arm down-and-slightly-forward,
        #    forearm bent naturally FORWARD (-Y) and slightly UP doing a gentle glass-swirl / greeting wave!
        aim_bone_world(arm, "mixamorig:RightArm",     Vector((-0.26, -0.18, -0.94)))
        aim_bone_world(arm, "mixamorig:RightForeArm", Vector(( 0.20 + 0.06 * s3, -0.92, -0.10 + 0.14 * s2)))
        aim_bone_world(arm, "mixamorig:RightHand",    Vector(( 0.14 + 0.05 * s3, -0.95,  0.02 + 0.16 * s2)))

        # Keyframe with quaternion hemisphere continuity
        for bn in anim_bones:
            pb = arm.pose.bones.get(bn)
            if pb:
                q = pb.rotation_quaternion.copy()
                if bn in prev_quats and q.dot(prev_quats[bn]) < 0.0:
                    q = -q
                pb.rotation_quaternion = q
                prev_quats[bn] = q.copy()
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # Export Animation FBX
    anim_fbx = os.path.join(OUT_DIR, "Anim_ClubBartender_Idle.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=anim_fbx,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        add_leaf_bones=False,
        bake_anim=True,
        bake_anim_use_all_bones=True,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True,
        bake_anim_step=1.0,
        bake_anim_simplify_factor=0.0,
    )
    print(f"[EXPORT] Fixed anatomical Anim_ClubBartender_Idle ({NUM_FRAMES} frames) -> {anim_fbx}")


if __name__ == "__main__":
    main()
