"""
Scale Tripo VIP Club Bartender (Mixamo 65-bone rig) to 1.76m, export SK_ClubBartender.fbx,
copy 2K PBR textures, and generate a smooth 120-frame (4.0s @ 30fps) seamless looping
bartender idle animation (relaxed arms over bar counter, gentle cocktail-glass polishing/sway,
and friendly head look-around) -> Anim_ClubBartender_Idle.fbx.
"""
import math
import os
import shutil
import bpy
from mathutils import Vector, Euler, Quaternion

SRC_FBX = r"C:\Users\Taha\Downloads\Compressed\barmen\tripo_convert_64d00502-9035-483f-84a7-d52c1189c12d.fbx"
SRC_FBM = r"C:\Users\Taha\Downloads\Compressed\barmen\tripo_convert_64d00502-9035-483f-84a7-d52c1189c12d.fbm"

OUT_DIR = r"C:\Users\Taha\.gemini\antigravity\scratch\RocketYard\Content\Art\Characters\ClubBartender"
TEX_DIR = os.path.join(OUT_DIR, "Textures")
os.makedirs(TEX_DIR, exist_ok=True)

TARGET_HEIGHT = 1.76  # 176 cm tall
NUM_FRAMES = 120      # 4.0 seconds @ 30 fps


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
            print(f"[TEX] Copied {dst_name}")


def set_bone_world_delta(arm, bone_name, euler_xyz_deg, rest_w_cache, cur_w_cache):
    """Apply an intuitive world-space Euler delta (deg) on top of a Mixamo bone's rest orientation."""
    pb = arm.pose.bones.get(bone_name)
    db = arm.data.bones.get(bone_name)
    if not pb or not db:
        return
    delta_m = Euler((math.radians(euler_xyz_deg[0]),
                     math.radians(euler_xyz_deg[1]),
                     math.radians(euler_xyz_deg[2])), 'XYZ').to_matrix()
    parent_delta = Matrix.Identity(3)
    if db.parent and db.parent.name in cur_w_cache:
        parent_pose_w = cur_w_cache[db.parent.name]
        parent_rest_w = rest_w_cache[db.parent.name]
        parent_delta = parent_pose_w @ parent_rest_w.inverted()
    target_w = delta_m @ parent_delta @ rest_w_cache[bone_name]
    cur_w_cache[bone_name] = target_w

    if db.parent and db.parent.name in cur_w_cache:
        local_rest = rest_w_cache[db.parent.name].inverted() @ rest_w_cache[bone_name]
        local_pose = cur_w_cache[db.parent.name].inverted() @ target_w
        q = (local_rest.inverted() @ local_pose).to_quaternion()
    else:
        q = (rest_w_cache[bone_name].inverted() @ target_w).to_quaternion()
    pb.rotation_mode = 'QUATERNION'
    pb.rotation_quaternion = q


from mathutils import Matrix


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
    max_z = max(v.z for v in bb2)
    if abs(min_z) > 1e-4:
        arm.location.z -= min_z
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    print(f"[BARTENDER] Scaled {fac:.3f}x -> height={max_z - min_z:.3f}m, verts={len(mesh.data.vertices)}, bones={len(arm.data.bones)}")

    # 1. Export clean T-pose SkeletalMesh FBX
    sk_fbx = os.path.join(OUT_DIR, "SK_ClubBartender.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    mesh.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=sk_fbx,
        use_selection=True,
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options='FBX_SCALE_ALL',
        axis_forward='-Z',
        axis_up='Y',
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type='FACE',
    )
    print(f"[EXPORT] SkeletalMesh -> {sk_fbx}")

    # 2. Build 120-frame seamless looping Bartender Idle animation (facing -Y in Blender!)
    bpy.context.scene.render.fps = 30
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = NUM_FRAMES
    arm.animation_data_create()
    action = bpy.data.actions.new(name="Anim_ClubBartender_Idle")
    arm.animation_data.action = action

    mw_rot = arm.matrix_world.to_3x3().normalized()
    rest_w = {b.name: mw_rot @ b.matrix_local.to_3x3() for b in arm.data.bones}

    anim_bones = [
        "mixamorig:Hips", "mixamorig:Spine", "mixamorig:Spine1", "mixamorig:Spine2",
        "mixamorig:Neck", "mixamorig:Head",
        "mixamorig:LeftShoulder", "mixamorig:LeftArm", "mixamorig:LeftForeArm", "mixamorig:LeftHand",
        "mixamorig:RightShoulder", "mixamorig:RightArm", "mixamorig:RightForeArm", "mixamorig:RightHand",
    ]
    for bn in anim_bones:
        if bn in arm.pose.bones:
            arm.pose.bones[bn].rotation_mode = 'QUATERNION'

    for f in range(1, NUM_FRAMES + 1):
        # Periodic phase t in [0, 2*pi) -> exact seamless loop!
        t = 2.0 * math.pi * (f - 1) / float(NUM_FRAMES)
        s1 = math.sin(t)
        c1 = math.cos(t)
        s2 = math.sin(2.0 * t)
        s4 = math.sin(4.0 * t)

        cur_w = {}
        # Subtle weight shift & breathing torso sway
        set_bone_world_delta(arm, "mixamorig:Hips",   (0.0, 1.2 * s1, 2.5 * s1), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:Spine",  (2.5 + 1.0 * s2, -0.8 * s1, 1.5 * s1), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:Spine1", (1.5 + 0.8 * s2, 0.0, 1.0 * s1), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:Spine2", (1.0, 0.0, 1.0 * c1), rest_w, cur_w)

        # Charismatic bartender head scan & friendly nod toward guests
        set_bone_world_delta(arm, "mixamorig:Neck",   (2.0 * s2, 1.5 * s1, 5.0 * s1), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:Head",   (3.5 * s2, 2.0 * c1, 12.0 * s1), rest_w, cur_w)

        # Left arm (rest points +X): lower ~65 deg down around Y, swing forward ~22 deg around Z, bend forearm forward!
        set_bone_world_delta(arm, "mixamorig:LeftShoulder", (0.0,  5.0, 0.0), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:LeftArm",      (10.0, 62.0 + 3.0 * s2, -26.0 + 4.0 * s1), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:LeftForeArm",  (42.0 + 4.0 * s2, -25.0, -35.0), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:LeftHand",     (0.0, 0.0, 10.0 * s2), rest_w, cur_w)

        # Right arm (rest points -X): lower ~58 deg down around -Y, bend forearm up in front doing a rhythmic cocktail-shaker / glass-polish motion!
        set_bone_world_delta(arm, "mixamorig:RightShoulder", (0.0, -5.0, 0.0), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:RightArm",      (14.0, -56.0 + 4.0 * s4, 30.0 + 4.0 * s1), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:RightForeArm",  (58.0 + 10.0 * s4, 28.0, 42.0 + 6.0 * s2), rest_w, cur_w)
        set_bone_world_delta(arm, "mixamorig:RightHand",     (8.0 * s4, 0.0, -12.0 * s4), rest_w, cur_w)

        for bn in anim_bones:
            pb = arm.pose.bones.get(bn)
            if pb:
                pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

    # 3. Export Animation FBX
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
    print(f"[EXPORT] Animation ({NUM_FRAMES} frames @ 30fps) -> {anim_fbx}")
    print("[DONE] Bartender build complete!")


if __name__ == "__main__":
    main()
