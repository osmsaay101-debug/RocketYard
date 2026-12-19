"""G-31: football kick and basketball throw clips for the prisoner (65-bone Mixamo V3 skeleton).

Anim_Prisoner_V3_Kick       23 frames, full body, in place. Right instep kick, the boot meets the ball at KICK_CONTACT.
Anim_Prisoner_V3_BallThrow  21 frames, made for the UpperBody slot (Spine and up; hips and legs stay in the rest stance).
                            Starts on the arms of Anim_Prisoner_V3_Carry, the ball leaves the hands at THROW_RELEASE.

Same rig, axes (character faces -Y, left is +X, floor z = 0) and FBX export as build_prisoner_v3_carry_shove.py.
Unlike the older clips the key poses sit at free times and every bone runs through them on its own smooth curve
(forearms and hands a little later than the upper arms); the planted foot is then pinned to the floor with IK.

Run:     blender -b --factory-startup -P Tools/Blender/build_ball_anims_g31.py [-- clip ...]
Preview: blender -b --factory-startup -P Tools/Blender/build_ball_anims_g31.py -- --preview <folder> [clip ...]
         (contact sheets only, no FBX; top row from the character's right side, bottom row from the front)
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_tool_hold as hold  # noqa: E402
from build_prisoner_v3_carry_shove import (  # noqa: E402
    FWD, PRE, bone, curl, export, hand_up, idle_pose, key_pose, load_armature, move_hips, pose_hand, set_world_rot, snapshot, solve_limb,
)
from build_reaction_anims import apply_pose  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = ARGS[1] if ARGS[:1] == ["--preview"] else None
ONLY = ARGS[2:] if PREVIEW else ARGS

FPS = 30
CX = 0.033  # body centre line (x) of the rest pose
KICK_LAST, KICK_CONTACT = 23, 0.20
THROW_LAST, THROW_RELEASE = 21, 0.18
KICK_LAND = 0.57  # the kicking foot is back on its spot
FOOTBALL_R, BASKETBALL_R = 0.11, 0.12

# seconds a bone trails the key poses, so limbs do not all stop on the same frame
LAG = {"ForeArm": 0.012, "Hand": 0.022, "Head": 0.012, "Neck": 0.006}


# --- pose building -------------------------------------------------------------------------------

def rest_rot(pb):
    return pb.bone.matrix_local.to_3x3().normalized()


def rotation(pitch, yaw, roll):
    """Pitch leans forward, yaw turns to the character's left, roll tips to the character's left."""
    return Euler((math.radians(pitch), math.radians(roll), math.radians(yaw)), "XYZ").to_matrix()


def body(arm, offset=(0, 0, 0), hips=(0, 0, 0), chest=(0, 0, 0), head=(0, 0, 0)):
    """Absolute (pitch, yaw, roll) of hips, chest and head; the spine and neck spread the difference."""
    move_hips(arm, offset)
    hips, chest, head = Vector(hips), Vector(chest), Vector(head)
    for name, r in (("Hips", hips), ("Spine", hips.lerp(chest, 0.35)), ("Spine1", hips.lerp(chest, 0.7)), ("Spine2", chest),
                    ("Neck", chest.lerp(head, 0.45)), ("Head", head)):
        pb = bone(arm, name)
        set_world_rot(arm, pb, rotation(*r) @ rest_rot(pb))


def shrug(arm, side, up, forward=0.0):
    """Raise and push forward one shoulder blade, in degrees."""
    s = 1.0 if side == "Left" else -1.0
    pb = bone(arm, side + "Shoulder")
    rot = Euler((0.0, math.radians(-up * s), math.radians(-forward * s)), "XYZ").to_matrix()
    set_world_rot(arm, pb, rot @ pb.matrix.to_3x3().normalized())


def arm_to(arm, side, wrist, elbow, palm, fingers=None, bend=0.0, finger_curl=14.0, relative=True):
    """Arm by IK. wrist is measured from the shoulder joint; without `fingers` the hand follows the forearm, bent by `bend`."""
    target = Vector(wrist) + (bone(arm, side + "Arm").head if relative else Vector())
    line = solve_limb(arm, side + "Arm", side + "ForeArm", side + "Hand", target, Vector(elbow), FWD)
    palm = Vector(palm).normalized()
    if fingers is None:
        palm = (palm - line * palm.dot(line)).normalized()
        a = math.radians(bend)
        fingers, palm = line * math.cos(a) + palm * math.sin(a), palm * math.cos(a) - line * math.sin(a)
    pose_hand(arm, side, Vector(fingers), palm)
    curl(arm, side, finger_curl)


def leg_to(arm, side, thigh, knee, out=0.0, point=0.0, toes=0.0):
    """Leg by angles: thigh forward, knee flexion, thigh outward (from vertical), foot pointed, toes curled down."""
    up, lo, en = (bone(arm, side + n) for n in ("UpLeg", "Leg", "Foot"))
    a = (lo.bone.head_local - up.bone.head_local).length
    b = (en.bone.head_local - lo.bone.head_local).length
    s = 1.0 if side == "Left" else -1.0
    tilt = Euler((0.0, math.radians(-out * s), 0.0), "XYZ").to_matrix()

    def line(deg):
        r = math.radians(deg)
        return tilt @ Vector((0.0, -math.sin(r), -math.cos(r)))

    joint = up.head + line(thigh) * a
    ankle = joint + line(thigh - knee) * b
    hint = joint - (up.head + ankle) * 0.5 + line(thigh + 90.0) * 0.02
    solve_limb(arm, side + "UpLeg", side + "Leg", side + "Foot", ankle, hint, -FWD)
    for child, deg in ((en, point), (bone(arm, side + "ToeBase"), toes)):
        shank = child.parent
        carried = shank.matrix.to_3x3().normalized() @ rest_rot(shank).transposed()
        hinge = carried @ Vector((1.0, 0.0, 0.0))
        set_world_rot(arm, child, Quaternion(hinge, math.radians(deg)).to_matrix() @ carried @ rest_rot(child))


def pin_foot(arm, side):
    """Put a foot back on its rest spot on the floor, knee over the toes."""
    foot = bone(arm, side + "Foot")
    turn = (bone(arm, "Hips").matrix.to_3x3() @ rest_rot(bone(arm, "Hips")).transposed()) @ FWD
    solve_limb(arm, side + "UpLeg", side + "Leg", side + "Foot", foot.bone.head_local.copy(), FWD + turn * 0.4, -FWD)
    set_world_rot(arm, foot, rest_rot(foot))
    toe = bone(arm, side + "ToeBase")
    set_world_rot(arm, toe, rest_rot(toe))


# --- curves --------------------------------------------------------------------------------------

def monotone(times, values, t):
    """Monotone cubic through the keys (n x d): passes moving keys at speed, rests at turning points, never overshoots."""
    h = np.diff(times)
    d = np.diff(values, axis=0) / h[:, None]
    m = np.zeros_like(values)
    for i in range(1, len(times) - 1):
        w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
        same = d[i - 1] * d[i] > 0
        with np.errstate(divide="ignore", invalid="ignore"):
            m[i] = np.where(same, (w1 + w2) / (w1 / d[i - 1] + w2 / d[i]), 0.0)
    i = int(np.clip(np.searchsorted(times, t, side="right") - 1, 0, len(h) - 1))
    u = min(max((t - times[i]) / h[i], 0.0), 1.0)
    return ((1 + 2 * u) * (1 - u) ** 2 * values[i] + u * (1 - u) ** 2 * h[i] * m[i]
            + u * u * (3 - 2 * u) * values[i + 1] + u * u * (u - 1) * h[i] * m[i + 1])


class Track:
    """Samples a list of (time, pose) keys bone by bone."""

    def __init__(self, keys):
        self.times = np.array([t for t, _ in keys], float)
        self.rot, self.loc = {}, {}
        for name in keys[0][1]:
            qs = []
            for _, pose in keys:
                q = pose[name][0].copy()
                if qs and qs[-1].dot(q) < 0.0:
                    q.negate()
                qs.append(q)
            self.rot[name] = np.array([tuple(q) for q in qs])
            self.loc[name] = np.array([tuple(pose[name][1]) for _, pose in keys])

    def at(self, t):
        end = self.times[-1]
        room = min(1.0, t / 0.06, (end - t) / 0.06)
        pose = {}
        for name in self.rot:
            short = name[len(PRE):].replace("Left", "").replace("Right", "")
            lag = LAG.get(short, LAG["Hand"] if short.startswith("Hand") else 0.0) * room
            q = Quaternion(monotone(self.times, self.rot[name], t - lag)).normalized()
            pose[name] = (q, Vector(monotone(self.times, self.loc[name], t)))
        return pose


def bake(arm, keys, last, fix=None):
    """Key every frame. `fix(t)` runs on the sampled pose (foot pinning)."""
    track = Track(keys)
    poses = []
    for f in range(last + 1):
        t = f / FPS
        pose = keys[0][1] if f == 0 else keys[-1][1] if f == last else track.at(t)
        apply_pose(arm, pose)
        if fix and 0 < f < last:
            fix(t)
        poses.append(snapshot(arm))
    for f, pose in enumerate(poses):
        key_pose(arm, pose, f)


# --- clips ---------------------------------------------------------------------------------------

def build_kick():
    arm = load_armature()
    idle = idle_pose(arm)

    def key(pose_body, thigh, left, right, blades=((0, 0), (0, 0))):
        apply_pose(arm, idle)
        body(arm, **pose_body)
        shrug(arm, "Left", *blades[0])
        shrug(arm, "Right", *blades[1])
        pin_foot(arm, "Left")
        if thigh:
            leg_to(arm, "Right", **thigh)
        else:
            pin_foot(arm, "Right")
        if left:
            arm_to(arm, "Left", **left)
            arm_to(arm, "Right", **right)
        return snapshot(arm)

    peel = key(  # weight goes left, right heel comes off the floor first
        dict(offset=(0.035, -0.006, -0.018), hips=(2, -6, 3), chest=(0, 3, 2), head=(4, 1, 0)),
        dict(thigh=4, knee=34, out=3, point=-16, toes=-16), None, None)
    windup = key(  # weight over the left foot, right heel up behind the seat, chest open
        dict(offset=(0.075, -0.015, -0.045), hips=(6, -16, 5), chest=(-5, 8, 4), head=(12, 2, 0)),
        dict(thigh=-30, knee=98, out=6, point=28),
        dict(wrist=(0.27, -0.16, 0.01), elbow=(0.3, 0.5, -0.8), palm=(0, -0.2, -1), bend=-8, finger_curl=10),
        dict(wrist=(-0.17, 0.20, -0.25), elbow=(-0.6, 0.6, 0.2), palm=(0.9, 0.1, -0.4), bend=8, finger_curl=18),
        ((6, 0), (0, -8)))
    for pb in arm.pose.bones:  # the arms only start to lift while the heel peels
        if any(p.name.endswith("Shoulder") for p in pb.parent_recursive):
            peel[pb.name] = (idle[pb.name][0].slerp(windup[pb.name][0], 0.2), idle[pb.name][1])
    whip = key(  # thigh leads, the folded shin swings round the outside with the toes lifted to clear the floor
        dict(offset=(0.085, -0.035, -0.030), hips=(2, -6, 11), chest=(5, 0, 5), head=(18, 0, 1)),
        dict(thigh=12, knee=86, out=26, point=-8, toes=-18),
        dict(wrist=(0.25, -0.23, -0.01), elbow=(0.4, 0.4, -0.8), palm=(-0.2, -0.2, -1), bend=-10, finger_curl=10),
        dict(wrist=(-0.21, 0.24, -0.19), elbow=(-0.5, 0.5, 0.4), palm=(0.7, 0.1, -0.7), bend=8, finger_curl=16),
        ((5, 5), (2, -10)))
    contact = key(  # over the ball, leg whipping straight, instep locked
        dict(offset=(0.085, -0.055, -0.025), hips=(-4, 6, 10), chest=(13, -8, 3), head=(20, -2, 0)),
        dict(thigh=45, knee=27, out=8, point=34, toes=4),
        dict(wrist=(0.20, -0.29, -0.03), elbow=(0.6, 0.2, -0.7), palm=(-0.5, -0.1, -1), bend=-4, finger_curl=12),
        dict(wrist=(-0.24, 0.25, -0.12), elbow=(-0.4, 0.4, 0.6), palm=(0.4, 0.1, -1), bend=4, finger_curl=14),
        ((4, 10), (4, -12)))
    follow = key(  # leg carried up to the waist, left arm across, up on a straighter left leg
        dict(offset=(0.075, -0.045, 0.005), hips=(-14, 20, 7), chest=(10, -14, 1), head=(8, -2, 0)),
        dict(thigh=93, knee=10, out=-4, point=30, toes=5),
        dict(wrist=(0.03, -0.33, 0.00), elbow=(0.7, 0.1, -0.7), palm=(-0.6, 0.1, -0.8), bend=4, finger_curl=16),
        dict(wrist=(-0.29, 0.20, -0.02), elbow=(-0.2, 0.3, 0.8), palm=(0.1, -0.1, -1), bend=-6, finger_curl=10),
        ((3, 12), (7, -10)))
    recover = key(  # knee folds, leg drops under the body
        dict(offset=(0.055, -0.035, -0.030), hips=(-3, 9, 4), chest=(9, -5, 1), head=(6, 0, 0)),
        dict(thigh=50, knee=66, out=4, point=4),
        dict(wrist=(0.14, -0.20, -0.25), elbow=(0.6, 0.6, -0.4), palm=(-0.6, 0.2, -0.8), bend=10, finger_curl=18),
        dict(wrist=(-0.24, 0.10, -0.25), elbow=(-0.5, 0.6, 0.2), palm=(0.8, -0.1, -0.5), bend=4, finger_curl=16),
        ((1, 4), (2, -4)))
    hover = key(  # boot carried back over its spot before it is set down
        dict(offset=(0.035, -0.015, -0.028), hips=(1, 4, 5), chest=(7, -1, 0), head=(4, 0, 0)),
        dict(thigh=22, knee=52, out=5, point=-16, toes=-6),
        dict(wrist=(0.15, -0.14, -0.30), elbow=(0.5, 0.7, -0.3), palm=(-0.9, 0.2, -0.3), bend=10, finger_curl=16),
        dict(wrist=(-0.21, 0.03, -0.31), elbow=(-0.5, 0.7, 0.1), palm=(1, 0, -0.2), bend=5, finger_curl=15),
        ((0, 2), (1, -2)))
    land = key(  # foot down, knees give
        dict(offset=(0.015, -0.005, -0.032), hips=(2, 2, 1), chest=(6, 0, 0), head=(3, 0, 0)),
        None,
        dict(wrist=(0.15, -0.07, -0.335), elbow=(0.5, 0.8, -0.2), palm=(-1, 0, 0), bend=6, finger_curl=14),
        dict(wrist=(-0.19, -0.04, -0.345), elbow=(-0.5, 0.8, 0), palm=(1, 0, 0), bend=6, finger_curl=14))

    def fix(t):
        pin_foot(arm, "Left")
        if t >= KICK_LAND:
            pin_foot(arm, "Right")

    end = KICK_LAST / FPS
    bake(arm, [(0.0, idle), (0.037, peel), (0.10, windup), (0.155, whip), (KICK_CONTACT, contact), (0.315, follow), (0.42, recover), (0.50, hover), (KICK_LAND, land), (end, idle)],
         KICK_LAST, fix)

    def ball(t):
        p = Vector((-0.06, -0.52, FOOTBALL_R))
        dt = t - KICK_CONTACT
        return (p + Vector((0, -14.0, 4.0)) * dt if dt > 0 else p), FOOTBALL_R

    finish(arm, "Anim_Prisoner_V3_Kick", KICK_LAST, ball)


def build_throw():
    arm, carry = hold.load_with_clip("Carry")
    bpy.context.scene.render.fps = FPS
    hold.apply_pose(arm, carry[0])
    carry_arms = snapshot(arm)
    idle = idle_pose(arm)
    # In the game the Carry clip only drives the shoulders and down, so this is exactly what the throw starts from
    start = dict(idle)
    for pb in arm.pose.bones:
        if any(p.name in (PRE + "LeftShoulder", PRE + "RightShoulder") for p in (pb, *pb.parent_recursive)):
            start[pb.name] = carry_arms[pb.name]

    def key(chest, head, right, left, blades=((0, 0), (0, 0)), relative=False):
        apply_pose(arm, idle)
        body(arm, chest=chest, head=head)
        shrug(arm, "Left", *blades[0])
        shrug(arm, "Right", *blades[1])
        arm_to(arm, "Right", relative=relative, **right)
        arm_to(arm, "Left", relative=relative, **left)
        return snapshot(arm)

    dip = key(  # ball gathered and pulled down a little, right hand behind and under it
        (14, 4, 0), (1, 0, 0),
        dict(wrist=(CX - 0.14, -0.19, 0.89), elbow=(-0.7, 0.6, -0.6), fingers=(0.10, -0.85, -0.1), palm=(0.55, -0.1, 0.8), finger_curl=16),
        dict(wrist=(CX + 0.17, -0.22, 0.93), elbow=(0.8, 0.5, -0.6), fingers=(-0.05, -0.95, 0.2), palm=(-0.95, 0.2, 0.2), finger_curl=16))
    rise = key(  # ball past the chin, hands kept on its sides so they do not swing through it
        (6, 5, 0), (-3, 0, 0),
        dict(wrist=(CX - 0.16, -0.27, 1.05), elbow=(-0.6, 0.0, -0.9), fingers=(0.12, -0.6, 0.8), palm=(0.75, -0.35, 0.45), finger_curl=15),
        dict(wrist=(CX + 0.18, -0.28, 1.08), elbow=(0.8, 0.1, -0.7), fingers=(0.02, -0.65, 0.75), palm=(-1, 0.0, 0.1), finger_curl=15),
        ((4, 2), (5, 3)))
    lift = key(  # ball in front of the forehead on the cocked right hand, elbow under it
        (-4, 6, 0), (-7, 0, 0),
        dict(wrist=(CX - 0.11, -0.27, 1.22), elbow=(-0.35, -0.5, -1), fingers=(0.05, 0.1, 1), palm=(0.1, -0.9, 0.45), finger_curl=12),
        dict(wrist=(CX + 0.17, -0.29, 1.25), elbow=(0.7, -0.3, -0.8), fingers=(-0.1, -0.25, 1), palm=(-1, -0.1, 0), finger_curl=12),
        ((10, 4), (12, 6)))
    release = key(  # arms long, ball rolling off the fingertips
        (-9, 9, -3), (-13, 0, 0),
        dict(wrist=(CX - 0.10, -0.24, 1.42), elbow=(-0.5, -0.5, -0.6), fingers=(0.05, -0.45, 0.9), palm=(0.05, -0.9, -0.4), finger_curl=5),
        dict(wrist=(CX + 0.16, -0.22, 1.39), elbow=(0.7, -0.4, -0.6), fingers=(0.0, -0.3, 1), palm=(-1, -0.15, 0), finger_curl=6),
        ((16, 6), (22, 10)))
    snap = key(  # wrist snapped over, fingers down toward the target
        (-2, 12, -4), (-10, 0, 0),
        dict(wrist=(CX - 0.10, -0.27, 1.43), elbow=(-0.5, -0.5, -0.6), fingers=(0.08, -1.0, -0.22), palm=(0.05, 0.22, -1.0), finger_curl=10),
        dict(wrist=(CX + 0.18, -0.23, 1.37), elbow=(0.7, -0.4, -0.6), fingers=(0.1, -0.35, 0.95), palm=(-0.95, -0.3, 0), finger_curl=9),
        ((14, 6), (22, 12)))
    held = key(  # follow-through, sinking a little
        (5, 9, -3), (-6, 0, 0),
        dict(wrist=(CX - 0.11, -0.28, 1.39), elbow=(-0.5, -0.4, -0.7), fingers=(0.08, -0.9, -0.42), palm=(0.05, 0.42, -0.9), finger_curl=15),
        dict(wrist=(CX + 0.21, -0.23, 1.30), elbow=(0.7, -0.3, -0.7), fingers=(0.1, -0.5, 0.85), palm=(-0.9, -0.4, 0), finger_curl=13),
        ((9, 4), (17, 9)))
    lower = key(  # hands falling in front of the belly, right one last
        (3, 2, 0), (-1, 0, 0),
        dict(wrist=(-0.12, -0.25, -0.25), elbow=(-0.6, 0.6, -0.5), palm=(0.6, 0.2, -0.8), bend=8, finger_curl=17),
        dict(wrist=(0.14, -0.17, -0.30), elbow=(0.6, 0.6, -0.4), palm=(-0.8, 0.2, -0.5), bend=10, finger_curl=17),
        ((2, 1), (3, 2)), relative=True)

    bake(arm, [(0.0, start), (0.055, dip), (0.095, rise), (0.133, lift), (THROW_RELEASE, release), (0.235, snap), (0.40, held), (0.55, lower),
               (THROW_LAST / FPS, idle)], THROW_LAST)

    def palms():
        return sum((bone(arm, s + "HandMiddle1").head - hand_up(arm, s) * (BASKETBALL_R + 0.02) for s in ("Left", "Right")), Vector()) * 0.5

    def ball(t):
        if t <= THROW_RELEASE:
            return palms(), BASKETBALL_R
        f = bpy.context.scene.frame_current
        bpy.context.scene.frame_set(int(THROW_RELEASE * FPS))
        p = palms()
        bpy.context.scene.frame_set(f)
        dt = t - THROW_RELEASE
        return p + Vector((0, -5.0, 5.5)) * dt, BASKETBALL_R

    finish(arm, "Anim_Prisoner_V3_BallThrow", THROW_LAST, ball)


# --- output --------------------------------------------------------------------------------------

def check(arm, name, last):
    """Prints how far the left foot moves, the lowest skin point and the largest per-frame bone turn."""
    scene = bpy.context.scene
    mesh = next(o for o in scene.objects if o.type == "MESH")
    foot = {"Left": [], "Right": []}
    low, prev, turn = [], None, (0.0, "", 0)
    for f in range(last + 1):
        scene.frame_set(f)
        for s in foot:
            foot[s].append(bone(arm, s + "Foot").head.copy())
        ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = ev.to_mesh()
        co = np.empty(len(m.vertices) * 3, np.float32)
        m.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        z = (co.reshape(-1, 3) @ np.array(mesh.matrix_world)[:3, :3].T)[:, 2] + mesh.matrix_world.translation.z
        low.append(float(z.min()))
        cur = {pb.name: pb.matrix_basis.to_quaternion() for pb in arm.pose.bones}
        if prev:
            for n, q in cur.items():
                a = q.rotation_difference(prev[n]).angle
                turn = max(turn, (math.degrees(min(a, 2 * math.pi - a)), n[len(PRE):], f))
        prev = cur
    slide = max((p - foot["Left"][0]).length for p in foot["Left"])
    print(f"[CHECK] {name}: {last + 1} keys, {last / FPS:.3f} s, left foot drift {slide * 100:.2f} cm, "
          f"lowest skin {min(low) * 100:.1f} cm at frame {low.index(min(low))}, fastest bone {turn[1]} {turn[0]:.0f} deg at frame {turn[2]}")
    print("[CHECK] lowest skin cm:", " ".join(f"{v * 100:.1f}" for v in low))
    print("[CHECK] right ankle (y, z) cm:", " ".join(f"{f}:({p.y * 100:.0f},{p.z * 100:.0f})" for f, p in enumerate(foot["Right"])))


def finish(arm, name, last, ball):
    check(arm, name, last)
    if not PREVIEW:
        export(arm, name, last)
        return
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x, scene.render.resolution_y = 300, 360
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "TEXTURE"
    scene.display.shading.show_cavity = True
    scene.display.render_aa = "5"
    scene.view_settings.view_transform = "Standard"
    skin = bpy.data.images.get("T_SK_Prisoner_V3_BaseColor")
    if skin:
        skin.filepath = os.path.join(hold.RIG_DIR, "..", "Textures", "T_SK_Prisoner_V3_BaseColor.png")
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.ortho_scale = "ORTHO", 2.1
    scene.collection.objects.link(cam)
    scene.camera = cam
    bpy.ops.mesh.primitive_plane_add(size=1.4, location=(CX, 0, 0))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1.0)
    sphere = bpy.context.object
    frames = [int(v) for v in os.environ["FRAMES"].split(",")] if "FRAMES" in os.environ else [round(last * k / 7) for k in range(8)]
    sheets = []
    for d in (Vector((-4, -0.5, 0.3)), Vector((0.5, -4, 0.3))):
        row = []
        for f in frames:
            scene.frame_set(f)
            p, r = ball(f / FPS)
            sphere.matrix_world = Matrix.Translation(p) @ Matrix.Scale(r, 4)
            cam.location = Vector((CX, -0.05, 0.92)) + d
            cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = os.path.join(PREVIEW, "_tile.png")
            bpy.ops.render.render(write_still=True)
            img = bpy.data.images.load(scene.render.filepath, check_existing=False)
            row.append(np.array(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4))
            bpy.data.images.remove(img)
        sheets.append(np.concatenate(row, axis=1))
    os.remove(scene.render.filepath)
    sheet = np.concatenate(sheets[::-1], axis=0)
    out = bpy.data.images.new("sheet", sheet.shape[1], sheet.shape[0], alpha=True)
    out.pixels = sheet.ravel()
    out.filepath_raw, out.file_format = os.path.join(PREVIEW, name + ".png"), "PNG"
    out.save()
    print("[SHEET]", out.filepath_raw, "frames", frames)


BUILDS = {"Kick": build_kick, "BallThrow": build_throw}

if __name__ == "__main__":
    for clip, build in BUILDS.items():
        if not ONLY or clip in ONLY:
            build()
