"""Build the Prisoner V3 Carry and Shove animations on the 65-bone Mixamo skeleton.

Arms and legs are placed with a two-bone IK in world space (character faces -Y, left is +X),
so hands always land in front of the body regardless of each bone's own roll.
Replaces the carry/shove builders in prep_prisoner_v3_mixamo_anims.py, which sent the arms backwards.

Run: blender -b -P Tools/Blender/build_prisoner_v3_carry_shove.py
"""

import math
import os

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
RIG_DIR = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Rigged")
SK_FBX = os.path.join(RIG_DIR, "SK_Prisoner_V3_Clean.fbx")
PRE = "mixamorig:"
FWD = Vector((0.0, -1.0, 0.0))
UP = Vector((0.0, 0.0, 1.0))


def load_armature():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    bpy.ops.import_scene.fbx(filepath=SK_FBX)
    scene.render.fps, scene.render.fps_base = 30, 1.0  # the FBX importer resets this to 24
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    arm.animation_data_clear()
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    return arm


def reset(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()


def bone(arm, name):
    return arm.pose.bones[PRE + name]


def frame(direction, side):
    """Orthonormal basis with Y along direction and X close to side."""
    y = direction.normalized()
    x = (side - y * side.dot(y)).normalized()
    return Matrix((x, y, x.cross(y))).transposed()


def set_world_rot(arm, pb, rot):
    pb.matrix = Matrix.Translation(pb.head) @ rot.to_4x4()
    bpy.context.view_layer.update()


def lean(arm, name, pitch=0.0, yaw=0.0):
    """Rotate a bone about world axes. Positive pitch leans forward."""
    pb = bone(arm, name)
    delta = Euler((math.radians(pitch), 0.0, math.radians(yaw)), "XYZ").to_matrix()
    set_world_rot(arm, pb, delta @ pb.matrix.to_3x3().normalized())


def aim(arm, pb, rest_dir, rest_side, new_dir, new_side):
    rest = pb.bone.matrix_local.to_3x3().normalized()
    set_world_rot(arm, pb, frame(new_dir, new_side) @ frame(rest_dir, rest_side).transposed() @ rest)


def solve_limb(arm, upper, lower, end, target, hint, bend_dir):
    """Two-bone IK. bend_dir is where the lower bone swings from the rest pose."""
    up, lo, en = bone(arm, upper), bone(arm, lower), bone(arm, end)
    rest_up = lo.bone.head_local - up.bone.head_local
    rest_lo = en.bone.head_local - lo.bone.head_local
    a, b = rest_up.length, rest_lo.length
    root = up.head.copy()
    to = target - root
    dist = min(max(to.length, abs(a - b) + 0.01), (a + b) * 0.995)
    line = to.normalized()
    along = (a * a - b * b + dist * dist) / (2.0 * dist)
    height = math.sqrt(max(a * a - along * along, 0.0))
    side = hint - line * hint.dot(line)
    joint = root + line * along + side.normalized() * height
    dir_up = (joint - root).normalized()
    dir_lo = (root + line * dist - joint).normalized()
    hinge = dir_up.cross(dir_lo).normalized()
    aim(arm, up, rest_up, rest_up.cross(bend_dir), dir_up, hinge)
    aim(arm, lo, rest_lo, rest_lo.cross(bend_dir), dir_lo, hinge)
    return dir_lo


def pose_hand(arm, side, fingers, palm):
    """Point the fingers and palm, giving half of the wrist twist to the forearm."""
    hand, fore = bone(arm, side + "Hand"), bone(arm, side + "ForeArm")
    rest_dir = bone(arm, side + "HandMiddle1").bone.head_local - hand.bone.head_local
    before = hand.matrix.to_3x3().normalized()
    aim(arm, hand, rest_dir, -UP, fingers, palm)
    after = hand.matrix.to_3x3().normalized()
    axis = (hand.head - fore.head).normalized()
    q = (after @ before.transposed()).to_quaternion()
    twist = 2.0 * math.atan2(Vector((q.x, q.y, q.z)).dot(axis), q.w)
    twist = (twist + math.pi) % (2.0 * math.pi) - math.pi
    set_world_rot(arm, fore, Quaternion(axis, twist * 0.5).to_matrix() @ fore.matrix.to_3x3().normalized())
    aim(arm, hand, rest_dir, -UP, fingers, palm)


def curl(arm, side, degrees):
    """Curl the four fingers toward the palm."""
    palm = -hand_up(arm, side)
    for finger in ("Index", "Middle", "Ring", "Pinky"):
        for i in (1, 2, 3):
            pb = bone(arm, f"{side}Hand{finger}{i}")
            d = pb.matrix.to_3x3().normalized().col[1]
            axis = d.cross(palm)
            if axis.length > 1e-4:
                rot = Quaternion(axis.normalized(), math.radians(degrees)).to_matrix()
                set_world_rot(arm, pb, rot @ pb.matrix.to_3x3().normalized())


def hand_up(arm, side):
    pb = bone(arm, side + "Hand")
    delta = pb.matrix.to_3x3().normalized() @ pb.bone.matrix_local.to_3x3().normalized().transposed()
    return delta @ UP


def snapshot(arm):
    return {pb.name: (pb.matrix_basis.to_quaternion(), pb.matrix_basis.to_translation()) for pb in arm.pose.bones}


def idle_pose(arm):
    """Same standing pose the Idle clip starts from, so Shove begins and ends without a pop."""
    reset(arm)
    for name, rot in {
        "Spine": (-1.5, 0, 0), "Spine1": (-1.0, 0, 0), "Head": (1.0, 0, 0),
        "LeftArm": (-64, 0, 6), "LeftForeArm": (0, 0, 12),
        "RightArm": (-64, 0, -6), "RightForeArm": (-12, 0, 0),
    }.items():
        bone(arm, name).rotation_quaternion = Euler([math.radians(v) for v in rot], "XYZ").to_quaternion()
    bpy.context.view_layer.update()
    return snapshot(arm)


def move_hips(arm, offset):
    pb = bone(arm, "Hips")
    m = pb.matrix.copy()
    m.translation += Vector(offset)
    pb.matrix = m
    bpy.context.view_layer.update()


def plant_feet(arm, left=(0, 0, 0), right=(0, 0, 0)):
    for side, off in (("Left", left), ("Right", right)):
        foot = bone(arm, side + "Foot")
        rest = foot.bone.matrix_local.to_3x3().normalized()
        target = foot.bone.head_local + Vector(off)
        solve_limb(arm, side + "UpLeg", side + "Leg", side + "Foot", target, FWD, -FWD)
        set_world_rot(arm, foot, rest)


def arms(arm, wrist, elbow, fingers, palm, finger_curl):
    """Mirror one arm description to both sides. x values are outward from the body centre."""
    centre = bone(arm, "Spine2").bone.head_local.x
    for side, s in (("Left", 1.0), ("Right", -1.0)):
        flip = lambda v: Vector((v[0] * s, v[1], v[2]))
        target = Vector((centre + wrist[0] * s, wrist[1], wrist[2]))
        solve_limb(arm, side + "Arm", side + "ForeArm", side + "Hand", target, flip(elbow), FWD)
        pose_hand(arm, side, flip(fingers), flip(palm))
        curl(arm, side, finger_curl)


def key_pose(arm, pose, f):
    for pb in arm.pose.bones:
        q, loc = pose[pb.name]
        prev = pb.rotation_quaternion.copy()
        q = q.copy()
        if prev.dot(q) < 0.0:
            q.negate()
        pb.rotation_quaternion = q
        pb.location = loc
        pb.keyframe_insert("rotation_quaternion", frame=f)
        if pb.name == PRE + "Hips":
            pb.keyframe_insert("location", frame=f)


def export(arm, name, last):
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 0, last
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    path = os.path.join(RIG_DIR, name + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False,
        bake_anim=True, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=False, bake_anim_simplify_factor=0.0,
        axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL",
    )
    print("[ANIM_OK]", path)


def build_carry():
    """50-frame loop: crate hugged in front of the belly, leaning back against its weight."""
    arm = load_armature()
    last = 50
    for f in range(0, last + 1, 2):
        breath = math.sin(f / last * 2.0 * math.pi)
        reset(arm)
        move_hips(arm, (0, 0.0, -0.022 - 0.004 * breath))
        lean(arm, "Spine", -5.0)
        lean(arm, "Spine2", -3.0 - 0.8 * breath)
        lean(arm, "Head", 6.0)
        plant_feet(arm)
        arms(arm, wrist=(0.235, -0.205, 0.90 + 0.008 * breath), elbow=(0.55, 0.35, -1.0),
             fingers=(-0.25, -1.0, 0.12), palm=(-0.75, 0.1, 0.65), finger_curl=14.0)
        key_pose(arm, snapshot(arm), f)
    export(arm, "Anim_Prisoner_V3_Carry", last)


def build_shove():
    """18 frames (0.6 s, same as ShoveAnimTimer): wind up, two-hand push, recover to idle."""
    arm = load_armature()
    idle = idle_pose(arm)

    reset(arm)
    move_hips(arm, (0, 0.035, -0.03))
    lean(arm, "Spine", -7.0)
    lean(arm, "Spine2", -5.0)
    lean(arm, "Head", 8.0)
    plant_feet(arm)
    arms(arm, wrist=(0.215, -0.13, 0.93), elbow=(0.9, 0.35, -0.8),
         fingers=(0.05, -0.15, 1.0), palm=(0.0, -1.0, -0.1), finger_curl=6.0)
    windup = snapshot(arm)

    def push(extra):
        reset(arm)
        move_hips(arm, (0, -0.10 - 0.01 * extra, -0.065))
        lean(arm, "Spine", 11.0 + extra)
        lean(arm, "Spine2", 8.0 + extra)
        lean(arm, "Head", -13.0)
        plant_feet(arm, left=(0, -0.21, 0), right=(0, 0.05, 0))
        arms(arm, wrist=(0.20, -0.62, 0.86), elbow=(0.6, 0.0, -1.0),
             fingers=(0.05, -0.45, 1.0), palm=(0.0, -1.0, -0.4), finger_curl=2.0)
        return snapshot(arm)

    keys = [(0, idle), (4, windup), (7, push(0.0)), (10, push(2.0)), (18, idle)]
    reset(arm)
    for (f0, p0), (f1, p1) in zip(keys, keys[1:]):
        for f in range(f0, f1 + 1):
            t = (f - f0) / (f1 - f0)
            t = 1.0 - (1.0 - t) ** 2 if p0 is windup else t * t * (3.0 - 2.0 * t)
            key_pose(arm, {n: (p0[n][0].slerp(p1[n][0], t), p0[n][1].lerp(p1[n][1], t)) for n in p0}, f)
    export(arm, "Anim_Prisoner_V3_Shove", 18)


if __name__ == "__main__":
    build_carry()
    build_shove()
