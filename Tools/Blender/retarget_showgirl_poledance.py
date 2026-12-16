"""
Retarget DeepMotion 'dance2' (52-bone *_JNT) onto Tripo Showgirl (65-bone mixamorig:*)
with:
  - Exact world-space rest-pose quaternion retargeting (zero bone-roll twist!)
  - Uniform real-world scaling (Showgirl height = 1.68m)
  - Hip XY drift removal + minimum pole clearance (r_min = 0.24m) so body hugs the pole without clipping
  - Per-frame floor grounding so high heels stay cleanly on stage Z=0
  - Smooth 18-frame loop-end blend back into frame 1 for seamless infinite looping in UE5
Outputs:
  - Content/Art/Characters/ClubDancer/Textures/T_ClubDancer_*.jpg
  - SourceArt/Art/Characters/ClubDancer/SK_ClubDancer.fbx
  - SourceArt/Art/Characters/ClubDancer/Anim_ClubDancer_PoleDance.fbx
"""
import math
import os
import shutil
import bpy
from mathutils import Vector, Matrix, Quaternion

DANCE_FBX = r"C:\Users\Taha\Downloads\Compressed\dance2_customModel_hXBrhdpmbtpo6dwf3zVGyw\dance2_hXBrhdpmbtpo6dwf3zVGyw.fbx"
SHOWGIRL_FBX = r"C:\Users\Taha\Downloads\Compressed\showgirl character 3d model\tripo_convert_79a59e3d-c159-4469-acdf-8e4eb3ce09d1.fbx"
SHOWGIRL_FBM = r"C:\Users\Taha\Downloads\Compressed\showgirl character 3d model\tripo_convert_79a59e3d-c159-4469-acdf-8e4eb3ce09d1.fbm"

_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\ClubDancer")
TEX_DIR = os.path.join(OUT_DIR, "Textures")
os.makedirs(TEX_DIR, exist_ok=True)

TARGET_HEIGHT = 1.68     # Real-world height in meters (168cm)
POLE_MIN_RADIUS = 0.24   # Minimum hip XY distance from pole center (0,0) -> hugs pole without clipping!
POLE_MAX_RADIUS = 0.72   # Keep dancer cleanly on the 1.52m radius circular stage
LOOP_BLEND_FRAMES = 18   # Smoothly blend last 18 frames back to frame 1

# Exact 1-to-1 bone mapping (DeepMotion *_JNT -> Mixamo mixamorig:*) in hierarchy order
BONE_MAP = [
    ("hips_JNT", "mixamorig:Hips"),
    ("spine_JNT", "mixamorig:Spine"),
    ("spine1_JNT", "mixamorig:Spine1"),
    ("spine2_JNT", "mixamorig:Spine2"),
    ("neck_JNT", "mixamorig:Neck"),
    ("head_JNT", "mixamorig:Head"),
    ("l_shoulder_JNT", "mixamorig:LeftShoulder"),
    ("l_arm_JNT", "mixamorig:LeftArm"),
    ("l_forearm_JNT", "mixamorig:LeftForeArm"),
    ("l_hand_JNT", "mixamorig:LeftHand"),
    ("r_shoulder_JNT", "mixamorig:RightShoulder"),
    ("r_arm_JNT", "mixamorig:RightArm"),
    ("r_forearm_JNT", "mixamorig:RightForeArm"),
    ("r_hand_JNT", "mixamorig:RightHand"),
    ("l_upleg_JNT", "mixamorig:LeftUpLeg"),
    ("l_leg_JNT", "mixamorig:LeftLeg"),
    ("l_foot_JNT", "mixamorig:LeftFoot"),
    ("l_toebase_JNT", "mixamorig:LeftToeBase"),
    ("r_upleg_JNT", "mixamorig:RightUpLeg"),
    ("r_leg_JNT", "mixamorig:RightLeg"),
    ("r_foot_JNT", "mixamorig:RightFoot"),
    ("r_toebase_JNT", "mixamorig:RightToeBase"),
]
# Add all 30 finger bones
for side_s, side_d in [("l_", "Left"), ("r_", "Right")]:
    for finger in ["Thumb", "Index", "Middle", "Ring", "Pinky"]:
        for idx in (1, 2, 3):
            BONE_MAP.append((f"{side_s}hand{finger}{idx}_JNT", f"mixamorig:{side_d}Hand{finger}{idx}"))


def copy_textures():
    mapping = {
        "showgirl_character_3d_model_basecolor.jpg": "T_ClubDancer_BC.jpg",
        "showgirl_character_3d_model_normal.jpg": "T_ClubDancer_N.jpg",
        "showgirl_character_3d_model_metallic.jpg": "T_ClubDancer_M.jpg",
        "showgirl_character_3d_model_roughness.jpg": "T_ClubDancer_R.jpg",
    }
    for src_name, dst_name in mapping.items():
        sp = os.path.join(SHOWGIRL_FBM, src_name)
        dp = os.path.join(TEX_DIR, dst_name)
        if os.path.exists(sp):
            shutil.copy2(sp, dp)
            print(f"[TEX] Copied {dst_name}")


def main():
    copy_textures()
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # 1. Import Dance2 source armature + animation
    bpy.ops.import_scene.fbx(filepath=DANCE_FBX)
    src_arm = [o for o in bpy.context.scene.objects if o.type == 'ARMATURE'][0]
    src_arm.name = "SRC_DanceArmature"
    # Remove mannequin mesh so only src_arm remains
    for o in list(bpy.context.scene.objects):
        if o.type == 'MESH':
            bpy.data.objects.remove(o, do_unlink=True)

    src_action = src_arm.animation_data.action
    frame_start = int(round(src_action.frame_range[0]))
    frame_end = int(round(src_action.frame_range[1]))
    bpy.context.scene.render.fps = 30
    print(f"[SRC] Dance2 action '{src_action.name}' frames={frame_start}..{frame_end} @ 30fps")

    # 2. Import Showgirl target armature + mesh
    before_objs = set(bpy.context.scene.objects)
    bpy.ops.import_scene.fbx(filepath=SHOWGIRL_FBX)
    new_objs = [o for o in bpy.context.scene.objects if o not in before_objs]
    dst_arm = [o for o in new_objs if o.type == 'ARMATURE'][0]
    dst_mesh = [o for o in new_objs if o.type == 'MESH'][0]
    dst_arm.name = "Armature"
    dst_mesh.name = "SK_ClubDancer"

    # Scale Showgirl cleanly to TARGET_HEIGHT (1.68m)
    bb = [dst_mesh.matrix_world @ Vector(c) for c in dst_mesh.bound_box]
    cur_h = max(v.z for v in bb) - min(v.z for v in bb)
    scale_fac = TARGET_HEIGHT / max(cur_h, 0.01)
    dst_arm.scale = (dst_arm.scale.x * scale_fac, dst_arm.scale.y * scale_fac, dst_arm.scale.z * scale_fac)
    bpy.context.view_layer.update()
    # Apply scale to dst_arm and dst_mesh cleanly
    bpy.ops.object.select_all(action='DESELECT')
    dst_arm.select_set(True)
    dst_mesh.select_set(True)
    bpy.context.view_layer.objects.active = dst_arm
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    # Shift Z so feet rest exactly at Z = 0.0
    bb2 = [dst_mesh.matrix_world @ Vector(c) for c in dst_mesh.bound_box]
    min_z = min(v.z for v in bb2)
    max_z = max(v.z for v in bb2)
    if abs(min_z) > 1e-4:
        dst_arm.location.z -= min_z
        bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)
    print(f"[DST] Showgirl scaled {scale_fac:.3f}x -> height={max_z - min_z:.3f}m, verts={len(dst_mesh.data.vertices)}")

    # Export clean Rest-Pose SkeletalMesh FBX first (before adding animation!)
    sk_fbx = os.path.join(OUT_DIR, "SK_ClubDancer.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    dst_arm.select_set(True)
    dst_mesh.select_set(True)
    bpy.context.view_layer.objects.active = dst_arm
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

    # 3. Precompute rest-pose world rotation matrices for all mapped bones
    src_mw_rot = src_arm.matrix_world.to_3x3().normalized()
    dst_mw_rot = dst_arm.matrix_world.to_3x3().normalized()

    src_rest_w = {}
    dst_rest_w = {}
    valid_pairs = []
    for sb_name, db_name in BONE_MAP:
        sb = src_arm.data.bones.get(sb_name)
        db = dst_arm.data.bones.get(db_name)
        if sb and db:
            src_rest_w[sb_name] = src_mw_rot @ sb.matrix_local.to_3x3()
            dst_rest_w[db_name] = dst_mw_rot @ db.matrix_local.to_3x3()
            valid_pairs.append((sb_name, db_name))
    print(f"[RETARGET] Mapped {len(valid_pairs)} bone pairs")

    # Compute rest hip heights for vertical leg-length ratio
    src_hips_rest_z = (src_arm.matrix_world @ src_arm.data.bones["hips_JNT"].head_local).z
    dst_hips_rest_z = (dst_arm.matrix_world @ dst_arm.data.bones["mixamorig:Hips"].head_local).z
    hip_ratio = dst_hips_rest_z / max(src_hips_rest_z, 0.1)
    print(f"[RETARGET] Hip rest Z: src={src_hips_rest_z:.3f}m, dst={dst_hips_rest_z:.3f}m, ratio={hip_ratio:.3f}")

    # 4. Pre-pass: sample raw Hips + LeftHand + RightHand world positions to track the TRUE pole center!
    # In pole dancing, the HANDS hold the pole while the HIPS orbit OUTSIDE the pole!
    raw_hip_xyz = []
    raw_pole_xy = []
    for f in range(frame_start, frame_end + 1):
        bpy.context.scene.frame_set(f)
        hp = src_arm.matrix_world @ src_arm.pose.bones["hips_JNT"].head
        lh = src_arm.matrix_world @ src_arm.pose.bones["l_hand_JNT"].head
        rh = src_arm.matrix_world @ src_arm.pose.bones["r_hand_JNT"].head
        raw_hip_xyz.append((hp.x, hp.y, hp.z))
        # Hand midpoint tracks the pole axis (NOT the hips!)
        raw_pole_xy.append(((lh.x + rh.x) * 0.5, (lh.y + rh.y) * 0.5))

    # Very slow moving window (window=201 frames ~6.7s) removes only DeepMotion's slow global drift
    # while keeping 100% of the dancer's true circular orbit, leans, and spins around the pole!
    n_frames = len(raw_hip_xyz)
    half_win = 100
    centered_xy = []
    for i in range(n_frames):
        i0 = max(0, i - half_win)
        i1 = min(n_frames, i + half_win + 1)
        px = sum(raw_pole_xy[k][0] for k in range(i0, i1)) / (i1 - i0)
        py = sum(raw_pole_xy[k][1] for k in range(i0, i1)) / (i1 - i0)
        rx = (raw_hip_xyz[i][0] - px) * hip_ratio
        ry = (raw_hip_xyz[i][1] - py) * hip_ratio
        # Keep dancer cleanly on the 1.52m stage radius
        dist = math.hypot(rx, ry)
        if dist > 0.95:
            rx = rx / dist * 0.95
            ry = ry / dist * 0.95
        centered_xy.append([rx, ry])

    # 5. Retarget every frame onto dst_arm pose bones + FULL-BODY MULTI-BONE POLE ANTI-CLIPPING!
    dst_arm.animation_data_create()
    dst_action = bpy.data.actions.new(name="Anim_ClubDancer_PoleDance")
    dst_arm.animation_data.action = dst_action

    for db_name in [p[1] for p in valid_pairs]:
        pb = dst_arm.pose.bones[db_name]
        pb.rotation_mode = 'QUATERNION'

    foot_bones = ["mixamorig:LeftFoot", "mixamorig:RightFoot", "mixamorig:LeftToeBase", "mixamorig:RightToeBase"]
    # Clearance radii (in meters) around pole center (0,0) for every torso/head/leg bone
    # Pole radius is 0.034m; Showgirl's stylized head is ~0.22m radius, torso ~0.16m radius
    body_clear_radii = [
        ("mixamorig:Hips",       0.26),
        ("mixamorig:Spine",      0.25),
        ("mixamorig:Spine1",     0.25),
        ("mixamorig:Spine2",     0.26),
        ("mixamorig:Neck",       0.24),
        ("mixamorig:Head",       0.31),
        ("mixamorig:LeftUpLeg",  0.22),
        ("mixamorig:RightUpLeg", 0.22),
    ]
    hips_pb = dst_arm.pose.bones["mixamorig:Hips"]
    hips_rest_inv = dst_arm.data.bones["mixamorig:Hips"].matrix_local.inverted()

    # Pass 5A: compute exact bone rotations + initial world hip position + required pole push per frame
    frame_quats_list = []
    world_hip_list = []   # [rx, ry, rz]
    prev_out_dir = Vector((0.0, -1.0))

    for idx, f in enumerate(range(frame_start, frame_end + 1)):
        bpy.context.scene.frame_set(f)

        frame_quats = {}
        dst_cur_w = {}
        for sb_name, db_name in valid_pairs:
            src_pb = src_arm.pose.bones[sb_name]
            dst_pb = dst_arm.pose.bones[db_name]
            src_pose_w = src_mw_rot @ src_pb.matrix.to_3x3()
            delta_w = src_pose_w @ src_rest_w[sb_name].inverted()
            target_w = delta_w @ dst_rest_w[db_name]
            dst_cur_w[db_name] = target_w

            db = dst_arm.data.bones[db_name]
            if db.parent and db.parent.name in dst_cur_w:
                parent_pose_w = dst_cur_w[db.parent.name]
                parent_rest_w = dst_rest_w[db.parent.name]
                local_rest = parent_rest_w.inverted() @ dst_rest_w[db_name]
                local_pose = parent_pose_w.inverted() @ target_w
                q = (local_rest.inverted() @ local_pose).to_quaternion()
            else:
                q = (dst_rest_w[db_name].inverted() @ target_w).to_quaternion()

            if idx > 0 and db_name in frame_quats_list[-1]:
                prev_q = frame_quats_list[-1][db_name]
                if q.dot(prev_q) < 0.0:
                    q = -q
            dst_pb.rotation_quaternion = q
            frame_quats[db_name] = q.copy()

        rx, ry = centered_xy[idx]
        rz = raw_hip_xyz[idx][2] * hip_ratio
        hips_pb.location = (hips_rest_inv @ Vector((rx, ry, rz)))
        bpy.context.view_layer.update()

        # Multi-bone pole anti-clipping: iteratively push body radially outside the pole (0,0)
        # along the dancer's current side of the pole (using smooth prev_out_dir when very close to 0,0)
        for _iter in range(3):
            worst_pen = 0.0
            worst_dir = prev_out_dir
            for bname, min_r in body_clear_radii:
                bp = dst_arm.matrix_world @ dst_arm.pose.bones[bname].head
                d = math.hypot(bp.x, bp.y)
                pen = min_r - d
                if pen > worst_pen:
                    worst_pen = pen
                    if d > 0.04:
                        worst_dir = Vector((bp.x / d, bp.y / d))
                    else:
                        worst_dir = prev_out_dir
            if worst_pen <= 0.001:
                break
            rx += worst_dir.x * (worst_pen + 0.01)
            ry += worst_dir.y * (worst_pen + 0.01)
            prev_out_dir = worst_dir
            hips_pb.location = (hips_rest_inv @ Vector((rx, ry, rz)))
            bpy.context.view_layer.update()

        # Update stable outward direction if hips are clearly outside pole
        hd = math.hypot(rx, ry)
        if hd > 0.12:
            prev_out_dir = Vector((rx / hd, ry / hd))

        # Floor grounding: keep lowest foot/toe cleanly on stage floor Z >= 0.055m
        min_foot_z = min((dst_arm.matrix_world @ dst_arm.pose.bones[fb].head).z for fb in foot_bones)
        if min_foot_z < 0.055:
            rz += (0.055 - min_foot_z)

        frame_quats_list.append(frame_quats)
        world_hip_list.append([rx, ry, rz])

    # Pass 5B: gentle 5-frame smoothing on world hip XY so radial pole pushes are silky smooth!
    smooth_hip = []
    for i in range(n_frames):
        s_x, s_y, s_z, w_sum = 0.0, 0.0, 0.0, 0.0
        for k in (-2, -1, 0, 1, 2):
            j = max(0, min(n_frames - 1, i + k))
            w = 3.0 - abs(k)
            s_x += world_hip_list[j][0] * w
            s_y += world_hip_list[j][1] * w
            s_z += world_hip_list[j][2] * w
            w_sum += w
        smooth_hip.append([s_x / w_sum, s_y / w_sum, s_z / w_sum])

    # Re-verify pole clearance after smoothing and build pose_cache
    pose_cache = []
    min_head_d = 999.0
    min_hips_d = 999.0
    for idx in range(n_frames):
        rx, ry, rz = smooth_hip[idx]
        frame_quats = frame_quats_list[idx]
        for db_name, q in frame_quats.items():
            dst_arm.pose.bones[db_name].rotation_quaternion = q
        hips_pb.location = (hips_rest_inv @ Vector((rx, ry, rz)))
        bpy.context.view_layer.update()
        # Final micro-check so smoothing never dips back inside pole
        for bname, min_r in body_clear_radii:
            bp = dst_arm.matrix_world @ dst_arm.pose.bones[bname].head
            d = math.hypot(bp.x, bp.y)
            if d < min_r - 0.01:
                dx = (bp.x / d) if d > 0.02 else (rx / max(math.hypot(rx, ry), 0.01))
                dy = (bp.y / d) if d > 0.02 else (ry / max(math.hypot(rx, ry), 0.01))
                push = (min_r - d)
                rx += dx * push
                ry += dy * push
                hips_pb.location = (hips_rest_inv @ Vector((rx, ry, rz)))
                bpy.context.view_layer.update()
        hp_w = dst_arm.matrix_world @ dst_arm.pose.bones["mixamorig:Hips"].head
        hd_w = dst_arm.matrix_world @ dst_arm.pose.bones["mixamorig:Head"].head
        min_hips_d = min(min_hips_d, math.hypot(hp_w.x, hp_w.y))
        min_head_d = min(min_head_d, math.hypot(hd_w.x, hd_w.y))
        pose_cache.append((hips_pb.location.copy(), frame_quats))

    print(f"[VERIFY] Min pole clearance across all {n_frames} frames: Hips={min_hips_d*100:.1f}cm, Head={min_head_d*100:.1f}cm (pole radius=3.4cm)")

    # 6. Smoothly blend last LOOP_BLEND_FRAMES back into frame 0 for a 100% seamless loop!
    first_loc, first_quats = pose_cache[0]
    for b in range(LOOP_BLEND_FRAMES):
        ci = n_frames - LOOP_BLEND_FRAMES + b
        alpha = (b + 1) / float(LOOP_BLEND_FRAMES)
        # Smoothstep easing
        alpha = alpha * alpha * (3.0 - 2.0 * alpha)
        loc_c, quats_c = pose_cache[ci]
        blended_loc = loc_c.lerp(first_loc, alpha)
        blended_quats = {}
        for db_name, q in quats_c.items():
            q_tgt = first_quats[db_name]
            if q.dot(q_tgt) < 0.0:
                q_tgt = -q_tgt
            blended_quats[db_name] = q.slerp(q_tgt, alpha)
        pose_cache[ci] = (blended_loc, blended_quats)

    # 7. Write keyframes to dst_arm
    bpy.context.scene.frame_start = frame_start
    bpy.context.scene.frame_end = frame_end
    for idx, f in enumerate(range(frame_start, frame_end + 1)):
        loc_c, quats_c = pose_cache[idx]
        hips_pb.location = loc_c
        hips_pb.keyframe_insert(data_path="location", frame=f)
        for db_name, q in quats_c.items():
            pb = dst_arm.pose.bones[db_name]
            pb.rotation_quaternion = q
            pb.keyframe_insert(data_path="rotation_quaternion", frame=f)

    print(f"[BAKE] Keyframed {n_frames} seamless loop frames onto SK_ClubDancer!")

    # 8. Export Animation-only FBX (same skeleton hierarchy as SK_ClubDancer!)
    anim_fbx = os.path.join(OUT_DIR, "Anim_ClubDancer_PoleDance.fbx")
    bpy.ops.object.select_all(action='DESELECT')
    dst_arm.select_set(True)
    bpy.context.view_layer.objects.active = dst_arm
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
    print(f"[EXPORT] Animation -> {anim_fbx}")
    print("[DONE] Retargeting complete!")


if __name__ == "__main__":
    main()
