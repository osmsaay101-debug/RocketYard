"""F3-04: the prisoner clips the animation graph was still missing, built on the 65-bone Mixamo V3 skeleton.

Falling loop and landing, crouch idle and walk, walking while carrying, faint, death, hit react, sitting (boat and
rocket seat), digging, fishing (cast, wait, reel), lock picking, arm wrestling, dice throw and swimming.
Uses the world-space IK helpers of build_prisoner_v3_carry_shove.py / build_reaction_anims.py
(character faces -Y, left is +X, floor at z = 0). Walking clips reuse the legs of Anim_Prisoner_V3_Walk, so their
stride matches the walk and the animation graph can stride-match them the same way.

Run:     blender -b -P Tools/Blender/build_missing_anims.py [-- clip ...]
Preview: blender -b -P Tools/Blender/build_missing_anims.py -- --preview <folder> [clip ...]
"""

import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
from build_prisoner_v3_carry_shove import (  # noqa: E402
    FWD, bone, idle_pose, key_pose, lean, load_armature, move_hips, plant_feet, reset, set_world_rot, snapshot, solve_limb,
)
import build_prisoner_v3_tool_hold as hold  # noqa: E402
import build_reaction_anims as rx  # noqa: E402
from build_reaction_anims import limb_arm, limb_leg, play  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
if ARGS[:1] == ["--preview"]:
    rx.PREVIEW = ARGS[1]
    ONLY = ARGS[2:]
else:
    rx.PREVIEW = None
    ONLY = ARGS

TAU = 2.0 * math.pi
CX = 0.033  # body centre line (x) of the rest pose


def loop(arm, name, last, pose_at, step=1, ground=False):
    """Keys pose_at(phase 0..1) every `step` frames; the last frame repeats the first so the clip loops."""
    reset(arm)
    first = None
    for f in range(0, last + 1, step):
        p = pose_at(f / last) if f < last else first
        first = first or p
        key_pose(arm, p, f)
    if last % step:
        key_pose(arm, first, last)
    if ground:
        rx.keep_above_floor(arm, last)
    rx.finish(arm, name, last)


def arm_pair(arm, wrist_l, wrist_r, elbow_l, elbow_r, fingers_l, fingers_r, palm_l, palm_r, curl_l=12.0, curl_r=12.0):
    limb_arm(arm, "Left", wrist_l, elbow_l, fingers_l, palm_l, curl_l)
    limb_arm(arm, "Right", wrist_r, elbow_r, fingers_r, palm_r, curl_r)


def chest_offset(arm):
    """How far the chest moved from the rest pose (world), to carry hand targets along with it."""
    return bone(arm, "Spine2").head - bone(arm, "Spine2").bone.head_local


def second_grip(arm, along=-0.17):
    """World point on the held shaft, `along` metres from the right-hand grip (negative = toward the butt)."""
    m = hold.tool_matrix(arm)
    return m.translation + m.to_3x3().col[2].normalized() * along, m.to_3x3().col[2].normalized()


def left_on_shaft(arm, along=-0.17, elbow=(0.7, 0.6, -0.6)):
    p, shaft = second_grip(arm, along)
    palm = Vector((-1.0, 0.0, 0.0))
    palm = (palm - shaft * palm.dot(shaft)).normalized()
    limb_arm(arm, "Left", p, elbow, shaft.cross(palm), palm, 38.0)


# --- falling and landing -------------------------------------------------------------------------

def air_pose(arm, t):
    w = TAU * t
    reset(arm)
    lean(arm, "Spine", -6.0 + 2.0 * math.sin(w))
    lean(arm, "Spine2", -4.0)
    lean(arm, "Head", -10.0)
    limb_leg(arm, "Left", (0.20, -0.10 + 0.07 * math.sin(w), 0.20 + 0.05 * math.cos(w)), (0.2, -1, 0.3), (0.1, -1, -0.2))
    limb_leg(arm, "Right", (-0.13, 0.02 - 0.07 * math.sin(w), 0.16 - 0.05 * math.cos(w)), (-0.2, -1, 0.3), (-0.1, -1, -0.2))
    arm_pair(arm,
             (0.58 + 0.04 * math.sin(w), -0.02, 1.30 + 0.07 * math.sin(2 * w)), (-0.52 - 0.04 * math.sin(w + 1.6), -0.04, 1.28 + 0.07 * math.sin(2 * w + 1.6)),
             (0.5, 0.5, -0.6), (-0.5, 0.5, -0.6), (0.6, -0.2, 0.8), (-0.6, -0.2, 0.8), (0, -1, 0.2), (0, -1, 0.2), 8.0, 8.0)
    return snapshot(arm)


def build_fall_loop():
    arm = load_armature()
    loop(arm, "Anim_Prisoner_V3_FallLoop", 30, lambda t: air_pose(arm, t), step=2)


def build_land():
    arm = load_armature()
    idle = idle_pose(arm)
    air = air_pose(arm, 0.0)

    def squat(depth, lean_deg):
        reset(arm)
        move_hips(arm, (0, 0.05, -depth))
        lean(arm, "Spine", lean_deg)
        lean(arm, "Spine2", lean_deg * 0.4)
        lean(arm, "Head", -lean_deg * 0.8)
        plant_feet(arm, left=(0.04, -0.04, 0), right=(-0.04, 0.04, 0))
        arm_pair(arm, (0.42, -0.22, 0.62 + depth * 0.4), (-0.36, -0.24, 0.62 + depth * 0.4), (0.6, 0.5, -0.4), (-0.6, 0.5, -0.4),
                 (0.3, -0.7, -0.6), (-0.3, -0.7, -0.6), (0, -0.3, -1), (0, -0.3, -1), 16.0, 16.0)
        return snapshot(arm)

    play(arm, "Anim_Prisoner_V3_Land", [(0, air), (3, squat(0.20, 24.0)), (7, squat(0.17, 20.0)), (20, idle)], 20, ground=True)


# --- crouching -----------------------------------------------------------------------------------

def crouch_body(arm, breath=0.0):
    move_hips(arm, (0, 0.03, -0.24 - 0.006 * breath))
    lean(arm, "Spine", 22.0)
    lean(arm, "Spine2", 6.0 + 1.0 * breath)
    lean(arm, "Head", -20.0)


def build_crouch_idle():
    arm = load_armature()

    def pose(t):
        b = math.sin(TAU * t)
        reset(arm)
        crouch_body(arm, b)
        plant_feet(arm, left=(0.04, -0.07, 0), right=(-0.04, 0.07, 0))
        c = chest_offset(arm)
        arm_pair(arm, (0.30, -0.18 + c.y, 0.62 + c.z * 0.6), (-0.24, -0.20 + c.y, 0.60 + c.z * 0.6), (0.6, 0.4, -0.6), (-0.6, 0.4, -0.6),
                 (0.2, -0.8, -0.5), (-0.2, -0.8, -0.5), (-0.3, -0.2, -1), (0.3, -0.2, -1), 22.0, 22.0)
        return snapshot(arm)

    loop(arm, "Anim_Prisoner_V3_Crouch_Idle", 60, pose, step=2)


def from_walk(name, adjust):
    """Every frame of the Walk clip, with `adjust(arm, frame_phase, feet)` run on top; feet keep their world spots."""
    arm, poses = hold.load_with_clip("Walk")
    n = len(poses)
    out = []
    for i in range(n):
        hold.apply_pose(arm, poses[i])
        feet = {s: (bone(arm, s + "Foot").head.copy(), bone(arm, s + "Foot").matrix.to_3x3().normalized(),
                    bone(arm, s + "Leg").head - (bone(arm, s + "UpLeg").head + bone(arm, s + "Foot").head) * 0.5) for s in ("Left", "Right")}
        adjust(arm, i / n, feet)
        out.append(snapshot(arm))
    reset(arm)
    for f, p in enumerate(out):
        key_pose(arm, p, f)
    key_pose(arm, out[0], n)
    rx.finish(arm, name, n)


def replant(arm, feet, lift=0.0):
    for s, (pos, rot, knee) in feet.items():
        solve_limb(arm, s + "UpLeg", s + "Leg", s + "Foot", pos + Vector((0, 0, lift)), knee + FWD * 0.2, -FWD)
        set_world_rot(arm, bone(arm, s + "Foot"), rot)


def build_crouch_walk():
    def adjust(arm, t, feet):
        crouch_body(arm)
        replant(arm, feet)
        lean(arm, "LeftArm", 0.0)
    from_walk("Anim_Prisoner_V3_Crouch_Walk", adjust)


def build_carry_walk():
    def adjust(arm, t, feet):
        lean(arm, "Spine", -5.0)
        lean(arm, "Spine2", -3.0)
        replant(arm, feet)
        c = chest_offset(arm)
        base.arms(arm, wrist=(0.235, -0.205 + c.y, 0.90 + c.z), elbow=(0.55, 0.35, -1.0),
                  fingers=(-0.25, -1.0, 0.12), palm=(-0.75, 0.1, 0.65), finger_curl=14.0)
    from_walk("Anim_Prisoner_V3_Carry_Walk", adjust)


# --- going down ----------------------------------------------------------------------------------

def kneel(arm, slump=0.0):
    """Both knees on the floor, sitting back on the heels."""
    reset(arm)
    move_hips(arm, (0, 0.10, -0.40))
    lean(arm, "Spine", 10.0 + slump)
    lean(arm, "Spine2", 6.0 + slump * 0.5)
    lean(arm, "Head", 10.0 + slump)
    limb_leg(arm, "Left", (0.21, 0.32, 0.09), (0.1, -1, -0.6), (0.05, 0.4, -1))
    limb_leg(arm, "Right", (-0.15, 0.32, 0.09), (-0.1, -1, -0.6), (-0.05, 0.4, -1))
    arm_pair(arm, (0.36, -0.02, 0.42), (-0.30, -0.02, 0.42), (0.6, 0.3, 0.3), (-0.6, 0.3, 0.3),
             (0.1, -0.2, -1), (-0.1, -0.2, -1), (-1, 0, 0), (1, 0, 0), 20.0, 20.0)
    return snapshot(arm)


def prone(arm):
    """Face down, arms out on the floor, head turned to the side."""
    reset(arm)
    move_hips(arm, (0.0, -0.30, -0.58))
    lean(arm, "Hips", 88.0)
    lean(arm, "Spine", -4.0)
    lean(arm, "Head", -30.0, 50.0)
    limb_leg(arm, "Left", (0.26, 0.40, 0.09), (0, 0, -1), (0.1, 0.2, -1))
    limb_leg(arm, "Right", (-0.18, 0.44, 0.09), (0, 0, -1), (-0.1, 0.2, -1))
    arm_pair(arm, (0.60, -0.78, 0.08), (-0.52, -0.60, 0.08), (0.5, 0, 1), (-0.5, 0, 1),
             (0.4, -0.8, 0), (-0.6, -0.6, 0), (0, 0, -1), (0, 0, -1), 20.0, 20.0)
    return snapshot(arm)


def build_faint():
    arm = load_armature()
    idle = idle_pose(arm)
    reset(arm)  # woozy: head rolls, knees soften
    move_hips(arm, (0.01, 0.0, -0.04))
    lean(arm, "Spine", 6.0, 6.0)
    lean(arm, "Spine2", 4.0)
    lean(arm, "Head", 28.0, -12.0)
    plant_feet(arm, left=(0.02, -0.02, 0), right=(-0.02, 0.02, 0))
    arm_pair(arm, (0.38, 0.12, 0.66), (-0.33, 0.14, 0.66), (0.6, 0.3, 0.4), (-0.6, 0.3, 0.4), (0, 0.1, -1), (0, 0.1, -1), (-1, 0, 0), (1, 0, 0), 25.0, 25.0)
    woozy = snapshot(arm)
    down = rx.lying(arm)
    play(arm, "Anim_Prisoner_V3_Faint", [(0, idle), (14, woozy), (20, woozy), (30, kneel(arm, 20.0)), (40, rx.toppling(arm)), (52, down)], 52,
         ground=True)


def build_death():
    arm = load_armature()
    idle = idle_pose(arm)
    play(arm, "Anim_Prisoner_V3_Death", [(0, idle), (4, rx.struck(arm)), (16, kneel(arm, 25.0)), (30, prone(arm)), (36, prone(arm))], 36,
         ground=True)


def build_hit_react():
    arm = load_armature()
    idle = idle_pose(arm)
    reset(arm)
    move_hips(arm, (0, 0.04, -0.03))
    lean(arm, "Spine", -10.0, 8.0)
    lean(arm, "Spine2", -8.0)
    lean(arm, "Head", -20.0, 10.0)
    plant_feet(arm, right=(-0.02, 0.06, 0))
    arm_pair(arm, (0.46, -0.06, 0.86), (-0.40, -0.10, 0.92), (0.6, 0.5, -0.4), (-0.6, 0.5, -0.4), (0.3, -0.6, 0.5), (-0.3, -0.6, 0.5), (0, -1, 0), (0, -1, 0), 10.0, 10.0)
    hit = snapshot(arm)
    play(arm, "Anim_Prisoner_V3_HitReact", [(0, idle), (3, hit), (6, hit), (16, idle)], 16)


# --- sitting -------------------------------------------------------------------------------------

def seated(arm, recline=0.0, feet_fwd=0.0, breath=0.0, shake=0.0):
    move_hips(arm, (0, 0.12, -0.27 - 0.004 * breath))
    lean(arm, "Hips", -recline + shake)
    lean(arm, "Spine", 6.0 - recline * 0.2)
    lean(arm, "Spine2", 2.0 + 0.8 * breath)
    lean(arm, "Head", -4.0 + recline * 0.4 + shake * 2.0)
    limb_leg(arm, "Left", (0.22, -0.16 - feet_fwd, 0.085 + feet_fwd * 0.4), (0.1, -1, 0.2), (0.05, -1, 0))
    limb_leg(arm, "Right", (-0.16, -0.16 - feet_fwd, 0.085 + feet_fwd * 0.4), (-0.1, -1, 0.2), (-0.05, -1, 0))


def build_sit_boat():
    arm = load_armature()

    def pose(t):
        b = math.sin(TAU * t)
        reset(arm)
        seated(arm, breath=b)
        arm_pair(arm, (0.25, -0.14, 0.50 + 0.004 * b), (-0.19, -0.14, 0.50 + 0.004 * b), (0.7, 0.4, -0.3), (-0.7, 0.4, -0.3),
                 (0.0, -1, -0.4), (0.0, -1, -0.4), (0, 0, -1), (0, 0, -1), 18.0, 18.0)
        return snapshot(arm)

    loop(arm, "Anim_Prisoner_V3_Sit_Boat", 60, pose, step=2)


def build_sit_rocket():
    arm = load_armature()

    def pose(t):
        b = math.sin(TAU * t)
        s = 0.8 * math.sin(TAU * t * 6.0)  # engine rumble
        reset(arm)
        seated(arm, recline=24.0, feet_fwd=0.10, breath=b, shake=s)
        c = chest_offset(arm)
        arm_pair(arm, (0.17, -0.10 + c.y, 0.98 + c.z), (-0.11, -0.10 + c.y, 0.98 + c.z), (0.5, 0.3, -1), (-0.5, 0.3, -1),
                 (-0.3, 0.1, 1), (0.3, 0.1, 1), (0, 1, 0), (0, 1, 0), 40.0, 40.0)
        return snapshot(arm)

    loop(arm, "Anim_Prisoner_V3_Sit_Rocket", 60, pose, step=1)


# --- tools ---------------------------------------------------------------------------------------

def tool_key(arm, idle0, kind, hips, pitch, yaw=0.0, left_along=-0.17, feet=None):
    hold.apply_pose(arm, idle0)
    move_hips(arm, hips)
    lean(arm, "Spine", pitch, yaw)
    lean(arm, "Spine2", pitch * 0.6, yaw * 0.6)
    lean(arm, "Head", -pitch * 0.7)
    plant_feet(arm, **(feet or {"left": (0.03, -0.12, 0), "right": (-0.03, 0.06, 0)}))
    hold.hold_tool(arm, kind)
    if left_along is not None:
        left_on_shaft(arm, left_along)
    return snapshot(arm)


def build_dig():
    """24 frames: both hands on the pickaxe, lift it high, drive it down into the ground in front, pull it free."""
    hold.HOLDS["DigUp"] = dict(wrist=(-0.26, 0.02, 1.36), elbow=(-1.0, 0.2, -0.2), shaft=(-0.05, 0.85, 0.9), knuckles=(0.0, -1.0, 0.8))
    hold.HOLDS["DigDown"] = dict(wrist=(-0.16, -0.46, 0.62), elbow=(-0.8, 0.5, -0.5), shaft=(0.0, -0.75, -0.65), knuckles=(0.1, -0.6, 0.8))
    arm, idle_poses = hold.load_with_clip("Idle")
    bpy.context.scene.render.fps = 30
    start = tool_key(arm, idle_poses[0], "Hold", (0, 0, 0), 0.0)
    up = tool_key(arm, idle_poses[0], "DigUp", (0, 0.03, -0.02), -8.0, -6.0, -0.20)
    down = tool_key(arm, idle_poses[0], "DigDown", (0, -0.04, -0.14), 30.0, 6.0, -0.20)
    play(arm, "Anim_Prisoner_V3_Dig", [(0, start), (7, up), (11, down), (15, down), (24, start)], 24)


def rod_key(arm, idle0, wrist, shaft, knuckles=(0.1, -0.2, -1.0), elbow=(-0.8, 0.7, -0.4), pitch=4.0, yaw=0.0, left=None):
    hold.HOLDS["Rod"] = dict(wrist=wrist, elbow=elbow, shaft=shaft, knuckles=knuckles)
    hold.apply_pose(arm, idle0)
    lean(arm, "Spine", pitch, yaw)
    lean(arm, "Spine2", pitch * 0.5, yaw * 0.5)
    lean(arm, "Head", -pitch * 0.5)
    plant_feet(arm, left=(0.03, -0.10, 0), right=(-0.03, 0.05, 0))
    hold.hold_tool(arm, "Rod")
    if left is None:
        left_on_shaft(arm, -0.22)
    else:
        limb_arm(arm, "Left", left, (0.6, 0.6, -0.5), (-0.6, -0.6, 0.2), (-0.3, 0.2, -1), 30.0)
    return snapshot(arm)


WAIT = dict(wrist=(-0.24, -0.26, 0.92), shaft=(0.05, -1.0, 0.55))


def build_fishing():
    arm, idle_poses = hold.load_with_clip("Idle")
    bpy.context.scene.render.fps = 30
    i0 = idle_poses[0]
    start = rod_key(arm, i0, **WAIT)
    back = rod_key(arm, i0, (-0.30, 0.04, 1.26), (0.0, 0.55, 1.0), pitch=-6.0, yaw=-12.0)
    flick = rod_key(arm, i0, (-0.24, -0.36, 1.08), (0.03, -1.0, 0.45), pitch=10.0, yaw=8.0)
    follow = rod_key(arm, i0, (-0.22, -0.40, 0.92), (0.04, -1.0, 0.12), pitch=12.0, yaw=6.0)
    play(arm, "Anim_Prisoner_V3_Fish_Cast", [(0, start), (9, back), (13, flick), (17, follow), (30, start)], 30)

    arm, idle_poses = hold.load_with_clip("Idle")
    bpy.context.scene.render.fps = 30
    loop(arm, "Anim_Prisoner_V3_Fish_Wait", 60, lambda t: rod_key(
        arm, idle_poses[0], (-0.24, -0.26, 0.92 + 0.008 * math.sin(TAU * t)), (0.05, -1.0, 0.55 + 0.03 * math.sin(TAU * t))), step=2)

    arm, idle_poses = hold.load_with_clip("Idle")
    bpy.context.scene.render.fps = 30

    def reel(t):
        w = TAU * t
        hold.HOLDS["Rod"] = dict(wrist=(-0.24, -0.26, 0.92), elbow=(-0.8, 0.7, -0.4), shaft=(0.05, -1.0, 0.62 + 0.06 * math.sin(2 * w)),
                                 knuckles=(0.1, -0.2, -1.0))
        p = rod_key(arm, idle_poses[0], hold.HOLDS["Rod"]["wrist"], hold.HOLDS["Rod"]["shaft"], pitch=6.0, left=(0.0, 0.0, 0.0))
        g, shaft = second_grip(arm, -0.06)
        side = Vector((1, 0, 0))
        up = shaft.cross(side).normalized()
        crank = g + side * 0.09 + side * 0.05 * math.cos(w) + up * 0.05 * math.sin(w)
        limb_arm(arm, "Left", crank, (0.6, 0.6, -0.5), (-0.6, -0.6, 0.2), (-0.3, 0.2, -1), 34.0)
        return snapshot(arm) if p else None

    loop(arm, "Anim_Prisoner_V3_Fish_Reel", 30, reel)


# --- hands ---------------------------------------------------------------------------------------

def build_lockpick():
    arm = load_armature()

    def pose(t):
        w = TAU * t
        reset(arm)
        move_hips(arm, (0, 0.04, -0.10))
        lean(arm, "Spine", 16.0)
        lean(arm, "Spine2", 6.0)
        lean(arm, "Head", -2.0, 4.0 * math.sin(w))
        plant_feet(arm, left=(0.04, -0.06, 0), right=(-0.04, 0.05, 0))
        j = 0.012 * math.sin(3 * w)
        arm_pair(arm, (CX + 0.07, -0.36, 0.96), (CX - 0.05 + j, -0.38, 0.92 + 0.008 * math.sin(5 * w)), (0.7, 0.5, -0.4), (-0.7, 0.5, -0.4),
                 (-0.6, -0.6, 0.3), (0.5, -0.7, 0.2 + 0.3 * math.sin(3 * w)), (-0.2, -0.3, -1), (0.2, -0.3, -1), 30.0, 26.0)
        return snapshot(arm)

    loop(arm, "Anim_Prisoner_V3_Lockpick", 40, pose)


def build_arm_wrestle():
    arm = load_armature()

    def pose(t):
        w = TAU * t
        strain = math.sin(w) * 0.6 + math.sin(3 * w) * 0.15
        reset(arm)
        move_hips(arm, (0, 0.06, -0.12))
        lean(arm, "Spine", 28.0, 4.0 * strain)
        lean(arm, "Spine2", 10.0)
        lean(arm, "Head", -26.0)
        plant_feet(arm, left=(0.05, -0.12, 0), right=(-0.04, 0.10, 0))
        arm_pair(arm, (0.30, -0.36, 0.80), (CX - 0.04 + 0.05 * strain, -0.42, 1.02 + 0.02 * strain), (0.5, 0.4, -0.3), (-0.4, 0.7, -0.6),
                 (-0.3, -0.9, 0), (0.1, -0.3, 1), (0, 0, -1), (0.9, -0.3, 0), 10.0, 45.0)
        return snapshot(arm)

    loop(arm, "Anim_Prisoner_V3_ArmWrestle", 40, pose)


def build_dice_throw():
    arm = load_armature()
    idle = idle_pose(arm)

    def shake(k):
        reset(arm)
        lean(arm, "Spine", 4.0)
        lean(arm, "Head", 6.0)
        plant_feet(arm)
        limb_arm(arm, "Left", (0.38, 0.14, 0.68), (0.6, 0.3, 0.4), (0, 0.1, -1), (-1, 0, 0), 20.0)
        limb_arm(arm, "Right", (-0.24 + 0.03 * k, -0.18, 1.02 + 0.06 * k), (-0.8, 0.5, -0.5), (0.2, -0.3, 0.9), (0.6, -0.5, -0.1), 55.0)
        return snapshot(arm)

    reset(arm)  # throw: arm out and down, fingers open
    move_hips(arm, (0, -0.02, -0.03))
    lean(arm, "Spine", 14.0, 6.0)
    lean(arm, "Head", -8.0)
    plant_feet(arm, left=(0.02, -0.06, 0))
    limb_arm(arm, "Left", (0.38, 0.12, 0.68), (0.6, 0.3, 0.4), (0, 0.1, -1), (-1, 0, 0), 20.0)
    limb_arm(arm, "Right", (-0.18, -0.52, 0.84), (-0.7, 0.4, -0.6), (0.1, -0.9, -0.4), (0, -0.2, -1), 4.0)
    throw = snapshot(arm)
    play(arm, "Anim_Prisoner_V3_DiceThrow", [(0, idle), (4, shake(1)), (7, shake(-1)), (10, shake(1)), (13, shake(-1)), (17, throw),
                                             (20, throw), (30, idle)], 30)


def build_swim():
    """Breaststroke: body pitched forward, arms sweep out and back, frog kick behind."""
    arm = load_armature()

    def pose(t):
        w = TAU * t
        reset(arm)
        move_hips(arm, (0, 0.0, 0.0))
        lean(arm, "Hips", 62.0 + 4.0 * math.sin(w))
        lean(arm, "Spine", -8.0)
        lean(arm, "Head", -40.0)
        sh = bone(arm, "Spine2").head
        reach = 0.5 + 0.5 * math.cos(w)  # 1 = arms forward
        for side, s in (("Left", 1.0), ("Right", -1.0)):
            out = 0.10 + 0.30 * (1.0 - reach)
            wrist = Vector((CX + s * out, sh.y - 0.20 - 0.30 * reach, sh.z - 0.10 - 0.10 * (1 - reach)))
            limb_arm(arm, side, wrist, (s * 0.6, 0.3, -0.7), (s * 0.4 * (1 - reach), -1.0, 0.0), (s * 0.6 * (1 - reach), 0.3, -1.0), 6.0)
            hip = bone(arm, side + "UpLeg").head
            kick = 0.5 + 0.5 * math.cos(w + 1.2)  # 1 = legs drawn up
            ankle = hip + Vector((s * (0.10 + 0.14 * kick), 0.50 - 0.22 * kick, -0.18 + 0.05 * kick))
            limb_leg(arm, side, ankle, (s * 0.8, 0.0, -0.6), (s * 0.3, 0.6, -0.8))
        return snapshot(arm)

    loop(arm, "Anim_Prisoner_V3_Swim", 40, pose)


BUILDS = {
    "FallLoop": build_fall_loop, "Land": build_land, "Crouch_Idle": build_crouch_idle, "Crouch_Walk": build_crouch_walk,
    "Carry_Walk": build_carry_walk, "Faint": build_faint, "Death": build_death, "HitReact": build_hit_react,
    "Sit_Boat": build_sit_boat, "Sit_Rocket": build_sit_rocket, "Dig": build_dig, "Fishing": build_fishing,
    "Lockpick": build_lockpick, "ArmWrestle": build_arm_wrestle, "DiceThrow": build_dice_throw, "Swim": build_swim,
}

if __name__ == "__main__":
    for key, fn in BUILDS.items():
        if not ONLY or key in ONLY:
            fn()
            print("[BUILT]", key)
