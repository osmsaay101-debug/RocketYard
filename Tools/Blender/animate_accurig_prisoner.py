"""Custom Hurda-Pop stylized Idle, Walk & Run animations directly on AccuRIG's 118-bone UE5 skeleton."""

import math
import os
import bpy
from mathutils import Matrix, Vector

ACCURIG_FBX = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\accurig_prisoner\Actor\SK_Prisoner_V2\autorig_actor.fbx"
_RY_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))  # F7-04: repo root
OUT_DIR = os.path.join(_RY_ROOT, "SourceArt", r"Art\Characters\AccuRIG")
PREVIEW_PATH = r"C:\Users\Taha\.gemini\antigravity\brain\ce4b159d-4f6d-4808-b36d-8204120e5311\scratch\accurig_custom_anims.png"
FPS = 30

os.makedirs(OUT_DIR, exist_ok=True)


def set_world_delta_rot(arm_obj, bone_name, rx_deg=0.0, ry_deg=0.0, rz_deg=0.0, rest_cache=None):
    """Apply an intuitive world-space rotation delta (X=pitch forward/back, Y=roll side-to-side, Z=yaw twist)
    relative to the bone's rest pose! Zero gimbal confusion across AccuRIG's bone rolls."""
    pb = arm_obj.pose.bones.get(bone_name)
    if not pb:
        return
    pb.rotation_mode = "QUATERNION"
    dst_rest = rest_cache[bone_name]
    delta_w = (
        Matrix.Rotation(math.radians(rz_deg), 3, "Z")
        @ Matrix.Rotation(math.radians(ry_deg), 3, "Y")
        @ Matrix.Rotation(math.radians(rx_deg), 3, "X")
    )
    target_w = delta_w @ dst_rest

    if pb.parent:
        parent_cur_w = (arm_obj.matrix_world @ pb.parent.matrix).to_3x3().normalized()
        parent_rest_w = (arm_obj.matrix_world @ pb.parent.bone.matrix_local).to_3x3().normalized()
        rest_rel = parent_rest_w.inverted() @ dst_rest
        local_rot = (parent_cur_w @ rest_rel).inverted() @ target_w
    else:
        local_rot = dst_rest.inverted() @ target_w

    pb.rotation_quaternion = local_rot.to_quaternion()


def set_pelvis_z(arm_obj, dz_meters):
    pb = arm_obj.pose.bones.get("pelvis")
    if not pb:
        return
    rest_w = (arm_obj.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
    pb.location = rest_w.inverted() @ Vector((0.0, 0.0, dz_meters))


def curl_fists(arm_obj, amount_deg=35.0):
    """Curl AccuRIG's 5-finger joints slightly into expressive grumpy cartoon fists."""
    for side in ("l", "r"):
        sign = 1.0 if side == "l" else -1.0
        for finger in ("index", "middle", "ring", "pinky"):
            for seg in ("01", "02", "03"):
                pb = arm_obj.pose.bones.get(f"{finger}_{seg}_{side}")
                if pb:
                    pb.rotation_mode = "XYZ"
                    pb.rotation_euler = (0.0, 0.0, math.radians(amount_deg * sign))


def reset_all(arm_obj):
    for pb in arm_obj.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.location = (0.0, 0.0, 0.0)
        pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)


def key_used_bones(arm_obj, frame):
    for pb in arm_obj.pose.bones:
        pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
        if pb.name == "pelvis":
            pb.keyframe_insert(data_path="location", frame=frame)


def build_rest_cache(arm_obj):
    cache = {}
    for b in arm_obj.data.bones:
        cache[b.name] = (arm_obj.matrix_world @ b.matrix_local).to_3x3().normalized()
    return cache


def apply_pose(arm_obj, rest_cache, pelvis_dz, rot_dict, fist_deg=35.0):
    """Apply rotations in parent-to-child order with view_layer updates."""
    reset_all(arm_obj)
    set_pelvis_z(arm_obj, pelvis_dz)

    order = [
        "pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head",
        "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l",
        "clavicle_r", "upperarm_r", "lowerarm_r", "hand_r",
        "thigh_l", "calf_l", "foot_l", "ball_l",
        "thigh_r", "calf_r", "foot_r", "ball_r",
    ]
    for bname in order:
        if bname in rot_dict:
            rx, ry, rz = rot_dict[bname]
            set_world_delta_rot(arm_obj, bname, rx, ry, rz, rest_cache)
            bpy.context.view_layer.update()

    # Keep AccuRIG's naturally relaxed clean hands (no finger twist!)
    bpy.context.view_layer.update()


def build_idle(arm_obj, rc):
    """Natural upright grumpy breathing + subtle look around (0..60 @ 30fps = 2.0s)."""
    arm_obj.animation_data_clear()
    for f in (0, 15, 30, 45, 60):
        t = (f / 60.0) * 2.0 * math.pi
        breath = math.sin(t * 2.0)
        glance = math.sin(t) * 10.0
        pose = {
            "pelvis":     (0.0, 0.0, math.sin(t) * 1.5),
            "spine_01":   (1.5 - breath * 1.0, 0.0, 0.0),
            "spine_03":   (1.0 - breath * 1.0, 0.0, 0.0),
            "head":       (-1.5 + breath * 1.0, 0.0, glance),
            # Arms hang naturally at sides; elbows bend slightly FORWARD (-X)
            "upperarm_l": (2.0,   36.0 - breath * 1.5,  0.0),
            "lowerarm_l": (-10.0, 34.0,  0.0),
            "hand_l":     (-10.0, 32.0,  0.0),
            "upperarm_r": (2.0,  -36.0 + breath * 1.5,  0.0),
            "lowerarm_r": (-10.0, -34.0, 0.0),
            "hand_r":     (-10.0, -32.0, 0.0),
        }
        apply_pose(arm_obj, rc, breath * 0.006, pose, fist_deg=32.0)
        key_used_bones(arm_obj, f)
    return 0, 60


def build_walk(arm_obj, rc):
    """Clean, natural human-biomechanics walk cycle (0..28 @ 30fps = 0.93s loop).
    Right-hand rule (-Y forward, +X left):
      - Negative rx swings leg/arm FORWARD (-Y), Positive rx swings BACKWARD (+Y)
      - Positive knee bend bends calf BACKWARD (+Y)
      - Negative elbow bend bends forearm FORWARD (-Y)
    """
    arm_obj.animation_data_clear()
    N = 28
    for f in range(0, N + 1, 2):
        phase = (f / float(N)) * 2.0 * math.pi
        s = math.sin(phase)   # +1: Left leg FORWARD (-X), Right leg BACK (+X), Right arm FORWARD (-X)
        c = math.cos(phase)
        bounce = abs(math.cos(phase)) * 0.022 - 0.008

        # Legs: negative = forward, positive = backward; knee bend is POSITIVE (+X)
        l_thigh = -s * 24.0
        r_thigh =  s * 24.0
        l_knee  =  max(0.0, -c) * 30.0 + 6.0
        r_knee  =  max(0.0,  c) * 30.0 + 6.0

        # Arms: opposite to legs! Left arm BACK (+X) when Left leg FORWARD (-X)
        l_arm =  s * 20.0
        r_arm = -s * 20.0
        l_elb =  12.0 + max(0.0, -s) * 14.0  # Elbow bends FORWARD (-X) more on forward swing
        r_elb =  12.0 + max(0.0,  s) * 14.0

        pose = {
            "pelvis":     (2.0,  s * 2.5,  -s * 4.5),
            "spine_01":   (2.0, -s * 1.5,   s * 3.5),
            "spine_03":   (1.5, -s * 1.0,   s * 3.5),
            "head":       (-2.0, s * 1.0,  -s * 2.5),
            "upperarm_l": (l_arm,          36.0, 0.0),
            "lowerarm_l": (l_arm - l_elb,  34.0, 0.0),
            "hand_l":     (l_arm - l_elb,  32.0, 0.0),
            "upperarm_r": (r_arm,         -36.0, 0.0),
            "lowerarm_r": (r_arm - r_elb, -34.0, 0.0),
            "hand_r":     (r_arm - r_elb, -32.0, 0.0),
            "thigh_l":    (l_thigh,          0.0, 0.0),
            "calf_l":     (l_thigh + l_knee, 0.0, 0.0),
            "foot_l":     (s * 10.0,         0.0, 0.0),
            "thigh_r":    (r_thigh,          0.0, 0.0),
            "calf_r":     (r_thigh + r_knee, 0.0, 0.0),
            "foot_r":     (-s * 10.0,        0.0, 0.0),
        }
        apply_pose(arm_obj, rc, bounce, pose, fist_deg=35.0)
        key_used_bones(arm_obj, f)
    return 0, N


def build_run(arm_obj, rc):
    """Energetic natural sprint cycle (0..18 @ 30fps = 0.60s loop)."""
    arm_obj.animation_data_clear()
    N = 18
    for f in range(0, N + 1, 2):
        phase = (f / float(N)) * 2.0 * math.pi
        s = math.sin(phase)
        c = math.cos(phase)
        bounce = abs(math.cos(phase)) * 0.042 - 0.014

        l_thigh = -s * 40.0
        r_thigh =  s * 40.0
        l_knee  =  max(0.0, -c) * 58.0 + 12.0
        r_knee  =  max(0.0,  c) * 58.0 + 12.0

        # Bent-elbow sprint arms swinging opposite to legs (elbow bends FORWARD = negative X!)
        l_arm =  s * 38.0
        r_arm = -s * 38.0
        l_elb =  62.0
        r_elb =  62.0

        pose = {
            "pelvis":     (8.0,  s * 3.5, -s * 7.0),
            "spine_01":   (8.0, -s * 2.0,  s * 5.5),
            "spine_03":   (6.0, -s * 1.5,  s * 5.5),
            "head":       (-6.0, s * 1.0, -s * 4.0),
            "upperarm_l": (l_arm,          30.0, 0.0),
            "lowerarm_l": (l_arm - l_elb,  26.0, 0.0),
            "hand_l":     (l_arm - l_elb,  24.0, 0.0),
            "upperarm_r": (r_arm,         -30.0, 0.0),
            "lowerarm_r": (r_arm - r_elb, -26.0, 0.0),
            "hand_r":     (r_arm - r_elb, -24.0, 0.0),
            "thigh_l":    (l_thigh,          0.0, 0.0),
            "calf_l":     (l_thigh + l_knee, 0.0, 0.0),
            "foot_l":     (s * 16.0,         0.0, 0.0),
            "thigh_r":    (r_thigh,          0.0, 0.0),
            "calf_r":     (r_thigh + r_knee, 0.0, 0.0),
            "foot_r":     (-s * 16.0,        0.0, 0.0),
        }
        apply_pose(arm_obj, rc, bounce, pose, fist_deg=50.0)
        key_used_bones(arm_obj, f)
    return 0, N


def build_jump(arm_obj, rc):
    """Energetic cartoon prison jump arc: crouch -> airborne tuck -> landing brace (0..24 @ 30fps)."""
    arm_obj.animation_data_clear()
    keyframes = [
        # (frame, pelvis_dz, spine_p, l_th, l_kn, r_th, r_kn, arm_p, elb_b, arm_out)
        (0,  -0.06,  14.0, -28.0, 48.0, -28.0, 48.0,  22.0, 28.0, 32.0),  # Anticipation crouch
        (5,   0.04,   6.0, -18.0, 22.0,   8.0, 28.0, -58.0, 34.0, 22.0),  # Explosive takeoff
        (12,  0.07,   4.0, -34.0, 56.0, -20.0, 52.0, -68.0, 44.0, 18.0),  # Mid-air cartoon tuck
        (19, -0.02,  10.0, -22.0, 34.0, -22.0, 34.0, -24.0, 26.0, 28.0),  # Landing descent
        (24, -0.05,  12.0, -24.0, 42.0, -24.0, 42.0,  10.0, 20.0, 34.0),  # Landing absorb
    ]
    for f, dz, sp, lth, lkn, rth, rkn, ap, eb, aout in keyframes:
        pose = {
            "pelvis":     (sp * 0.5, 0.0, 0.0),
            "spine_01":   (sp * 0.5, 0.0, 0.0),
            "spine_03":   (sp * 0.4, 0.0, 0.0),
            "head":       (-sp * 0.4, 0.0, 0.0),
            "upperarm_l": (ap,       aout, 0.0),
            "lowerarm_l": (ap - eb,  aout - 4.0, 0.0),
            "hand_l":     (ap - eb,  aout - 6.0, 0.0),
            "upperarm_r": (ap,      -aout, 0.0),
            "lowerarm_r": (ap - eb, -(aout - 4.0), 0.0),
            "hand_r":     (ap - eb, -(aout - 6.0), 0.0),
            "thigh_l":    (lth,        0.0, 0.0),
            "calf_l":     (lth + lkn,  0.0, 0.0),
            "foot_l":     (14.0,       0.0, 0.0),
            "thigh_r":    (rth,        0.0, 0.0),
            "calf_r":     (rth + rkn,  0.0, 0.0),
            "foot_r":     (14.0,       0.0, 0.0),
        }
        apply_pose(arm_obj, rc, dz, pose)
        key_used_bones(arm_obj, f)
    return 0, 24


def build_carry(arm_obj, rc):
    """Heavy loot carry loop: arms outstretched forward cradling load, torso leaning back (0..28 @ 30fps)."""
    arm_obj.animation_data_clear()
    N = 28
    for f in range(0, N + 1, 2):
        phase = (f / float(N)) * 2.0 * math.pi
        s = math.sin(phase)
        c = math.cos(phase)
        bounce = abs(math.cos(phase)) * 0.018 - 0.012

        l_thigh = -s * 20.0
        r_thigh =  s * 20.0
        l_knee  =  max(0.0, -c) * 26.0 + 10.0
        r_knee  =  max(0.0,  c) * 26.0 + 10.0

        pose = {
            "pelvis":     (-4.0,  s * 3.5, -s * 4.0),
            "spine_01":   (-5.0, -s * 2.0,  s * 2.5),
            "spine_03":   (-4.0, -s * 1.5,  s * 2.5),
            "head":       ( 6.0,  s * 1.0, -s * 2.0),
            # Both arms forward cradling heavy crate/rocket part!
            "upperarm_l": (-52.0 + c * 3.0,  26.0, -14.0),
            "lowerarm_l": (-82.0 + c * 3.0,  16.0, -24.0),
            "hand_l":     (-82.0,            14.0, -24.0),
            "upperarm_r": (-52.0 + c * 3.0, -26.0,  14.0),
            "lowerarm_r": (-82.0 + c * 3.0, -16.0,  24.0),
            "hand_r":     (-82.0,           -14.0,  24.0),
            "thigh_l":    (l_thigh,          0.0, 0.0),
            "calf_l":     (l_thigh + l_knee, 0.0, 0.0),
            "foot_l":     (s * 8.0,          0.0, 0.0),
            "thigh_r":    (r_thigh,          0.0, 0.0),
            "calf_r":     (r_thigh + r_knee, 0.0, 0.0),
            "foot_r":     (-s * 8.0,         0.0, 0.0),
        }
        apply_pose(arm_obj, rc, bounce, pose)
        key_used_bones(arm_obj, f)
    return 0, N


def build_shove(arm_obj, rc):
    """Punchy two-handed melee shove: fast wind-up -> explosive push -> settle (0..18 @ 30fps)."""
    arm_obj.animation_data_clear()
    keyframes = [
        # (frame, dz, spine_p, arm_p, elb_b, arm_out, leg_stagger)
        (0,   0.00,   2.0,   4.0, 14.0, 34.0,  0.0),   # Start
        (4,  -0.02,  -8.0,  28.0, 68.0, 28.0,  8.0),   # Wind-up anticipation (elbows pulled back)
        (8,   0.01,  16.0, -82.0, 12.0, 22.0, -16.0),  # Explosive two-handed SHOVE!
        (11,  0.01,  14.0, -76.0, 16.0, 24.0, -14.0),  # Overshoot hold
        (18,  0.00,   2.0,   4.0, 14.0, 34.0,  0.0),   # Settle back to neutral
    ]
    for f, dz, sp, ap, eb, aout, stg in keyframes:
        pose = {
            "pelvis":     (sp * 0.4, 0.0, 0.0),
            "spine_01":   (sp * 0.6, 0.0, 0.0),
            "spine_03":   (sp * 0.5, 0.0, 0.0),
            "head":       (-sp * 0.4, 0.0, 0.0),
            "upperarm_l": (ap,       aout,  0.0),
            "lowerarm_l": (ap - eb,  aout - 6.0, 0.0),
            "hand_l":     (ap - eb,  aout - 8.0, 0.0),
            "upperarm_r": (ap,      -aout,  0.0),
            "lowerarm_r": (ap - eb, -(aout - 6.0), 0.0),
            "hand_r":     (ap - eb, -(aout - 8.0), 0.0),
            "thigh_l":    (stg,         0.0, 0.0),
            "calf_l":     (stg + 14.0,  0.0, 0.0),
            "thigh_r":    (-stg * 0.8,  0.0, 0.0),
            "calf_r":     (-stg * 0.8 + 12.0, 0.0, 0.0),
        }
        apply_pose(arm_obj, rc, dz, pose)
        key_used_bones(arm_obj, f)
    return 0, 18


def export_anim_fbx(arm_obj, out_path, f_start, f_end):
    scene = bpy.context.scene
    scene.frame_start = f_start
    scene.frame_end = f_end
    bpy.ops.object.select_all(action="DESELECT")
    arm_obj.select_set(True)
    bpy.ops.export_scene.fbx(
        filepath=out_path,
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


def run():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.render.fps = FPS

    bpy.ops.import_scene.fbx(filepath=ACCURIG_FBX)
    objs = list(bpy.context.selected_objects)
    arm = next(o for o in objs if o.type == "ARMATURE")
    arm.animation_data_clear()
    rc = build_rest_cache(arm)

    for suffix, fn in (
        ("Idle", build_idle),
        ("Walk", build_walk),
        ("Run",  build_run),
        ("Jump", build_jump),
        ("Carry", build_carry),
        ("Shove", build_shove),
    ):
        f0, f1 = fn(arm, rc)
        out_fbx = os.path.join(OUT_DIR, f"Anim_Prisoner_AccuRIG_{suffix}.fbx")
        export_anim_fbx(arm, out_fbx, f0, f1)
        print(f"[CUSTOM_ANIM_OK] {suffix} ({f0}..{f1}) -> {out_fbx}")

    # Render SIDE-PROFILE Shove peak (frame 8) so we visually verify clean shove pose!
    build_shove(arm, rc)
    scene.frame_set(8)
    bpy.context.view_layer.update()

    cam_d = bpy.data.cameras.new("Cam")
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = 2.1
    cam = bpy.data.objects.new("Cam", cam_d)
    bpy.context.collection.objects.link(cam)
    cam.location = (3.5, -0.6, 0.90)
    cam.rotation_euler = (math.radians(90.0), 0.0, math.radians(80.0))
    scene.camera = cam
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.color_type = "TEXTURE"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 960
    scene.render.filepath = PREVIEW_PATH
    bpy.ops.render.render(write_still=True)
    print(f"[CUSTOM_PREVIEW_OK] {PREVIEW_PATH}")


if __name__ == "__main__":
    run()
