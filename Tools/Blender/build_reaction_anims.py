"""Build the reaction clips for the prisoner and the guard on their 65-bone Mixamo skeletons.

Prisoner: Tased_Fall, Tased_Loop, Tased_GetUp, HandsUp, ToolSwing
Guard:    Tase, Search, Point, Inspect, Watch
Uses the world-space IK helpers of build_prisoner_v3_carry_shove.py (character faces -Y, left is +X).

Run:     blender -b -P Tools/Blender/build_reaction_anims.py
Preview: blender -b -P Tools/Blender/build_reaction_anims.py -- --preview <folder> [clip ...]
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
from build_prisoner_v3_carry_shove import (  # noqa: E402
    FWD, RIG_DIR, aim, bone, curl, idle_pose, key_pose, lean, load_armature, move_hips, plant_feet, pose_hand, reset,
    set_world_rot, snapshot, solve_limb,
)
import build_prisoner_v3_tool_hold as hold  # noqa: E402

GUARD_FBX = os.path.join(RIG_DIR, "SK_Guard_V3_Clean.fbx")
PRISONER_FBX = os.path.join(RIG_DIR, "SK_Prisoner_V3_Clean.fbx")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = ARGS[1] if ARGS[:1] == ["--preview"] else None
ONLY = ARGS[2:] if PREVIEW else []


def smooth(t):
    return t * t * (3.0 - 2.0 * t)


def blend(p0, p1, t):
    return {n: (p0[n][0].slerp(p1[n][0], t), p0[n][1].lerp(p1[n][1], t)) for n in p0}


def apply_pose(arm, pose):
    for pb in arm.pose.bones:
        q, loc = pose[pb.name]
        pb.matrix_basis = Matrix.Translation(loc) @ q.to_matrix().to_4x4()
    bpy.context.view_layer.update()


def head(arm, name):
    return arm.matrix_world @ bone(arm, name).head


def planted(arm, p0, p1, arms=None, legs=None, t=0.5):
    """The halfway pose between p0 and p1, but with the given wrists / ankles lifted to stay above the floor.
    Blending local rotations swings limbs through the ground (the getup hands went 21 cm under it)."""
    apply_pose(arm, blend(p0, p1, t))
    targets = {}
    for side, (floor, elbow, fingers, palm, finger_curl) in (arms or {}).items():
        apply_pose(arm, p0); a = head(arm, side + "Hand")
        apply_pose(arm, p1); b = head(arm, side + "Hand")
        w = a.lerp(b, t); w.z = max(w.z, floor)
        targets[("arm", side)] = (w, elbow, fingers, palm, finger_curl)
    for side, (floor, knee, toes) in (legs or {}).items():
        apply_pose(arm, p0); a = head(arm, side + "Foot")
        apply_pose(arm, p1); b = head(arm, side + "Foot")
        w = a.lerp(b, t); w.z = max(w.z, floor)
        targets[("leg", side)] = (w, knee, toes)
    apply_pose(arm, blend(p0, p1, t))
    for (kind, side), v in targets.items():
        if kind == "arm":
            limb_arm(arm, side, v[0], v[1], v[2], v[3], v[4])
        else:
            limb_leg(arm, side, v[0], v[1], v[2])
    return snapshot(arm)


LIMBS = {
    "Left arm": ("LeftArm", "LeftForeArm", "LeftHand", FWD), "Right arm": ("RightArm", "RightForeArm", "RightHand", FWD),
    "Left leg": ("LeftUpLeg", "LeftLeg", "LeftFoot", -FWD), "Right leg": ("RightUpLeg", "RightLeg", "RightFoot", -FWD),
}


def keep_above_floor(arm, last, floor=0.0):
    """Goes over every keyed frame and lifts whatever skin dips under the floor: the hips for the body,
    two-bone IK for a hand or foot (planted hands and feet stay where they are when the hips rise)."""
    scene = bpy.context.scene
    mesh = next(o for o in scene.objects if o.type == "MESH")
    names = {g.index: g.name[len(base.PRE):] for g in mesh.vertex_groups}
    owner = []
    for v in mesh.data.vertices:
        n = names[max(v.groups, key=lambda g: g.weight).group]
        part = next((k for k, (u, lo, en, _) in LIMBS.items()
                     if n.startswith(lo) or n.startswith(en) or (k.endswith("leg") and n.startswith(en.replace("Foot", "Toe")))), "body")
        owner.append(part)
    owner = np.array(owner)

    def lowest():
        bpy.context.view_layer.update()
        ev = mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
        m = ev.to_mesh()
        co = np.empty(len(m.vertices) * 3, np.float32)
        m.vertices.foreach_get("co", co)
        ev.to_mesh_clear()
        z = (co.reshape(-1, 3) @ np.array(mesh.matrix_world)[:3, :3].T)[:, 2] + mesh.matrix_world.translation.z
        return {part: float(z[owner == part].min()) for part in ("body", *LIMBS)}

    worst = 0.0
    for f in range(last + 1):
        scene.frame_set(f)
        low = lowest()
        worst = min(worst, *low.values())
        if min(low.values()) >= floor - 0.005:
            continue
        ends = {}
        for k, (u, lo, en, _) in LIMBS.items():
            pu, pl, pe = bone(arm, u), bone(arm, lo), bone(arm, en)
            ends[k] = (pe.head.copy(), pe.matrix.to_3x3().normalized(), pl.head - (pu.head + pe.head) * 0.5)
        if low["body"] < floor:
            move_hips(arm, (0, 0, floor - low["body"]))
        for k, (u, lo, en, bend) in LIMBS.items():
            target, rot, hint = ends[k]
            target = target + Vector((0, 0, max(0.0, floor - low[k])))
            solve_limb(arm, u, lo, en, target, hint, bend)
            set_world_rot(arm, bone(arm, en), rot)
        key_pose(arm, snapshot(arm), f)
    after = 0.0
    for f in range(last + 1):
        scene.frame_set(f)
        after = min(after, *lowest().values())
    print(f"[GROUND] lowest skin under the floor: {worst * 100:.1f} cm before, {after * 100:.1f} cm after")


def play(arm, name, keys, last, ease=smooth, ground=False):
    """Key every frame between the given (frame, pose) pairs."""
    reset(arm)
    poses = {}
    for (f0, p0), (f1, p1) in zip(keys, keys[1:]):
        for f in range(f0, f1 + 1):
            poses[f] = blend(p0, p1, ease((f - f0) / (f1 - f0)))
    for f in range(last + 1):
        key_pose(arm, poses[f], f)
    if ground:
        keep_above_floor(arm, last)
    finish(arm, name, last)


def finish(arm, name, last):
    if not PREVIEW:
        base.export(arm, name, last)
        return
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = scene.render.resolution_y = 300
    scene.display.shading.light = "STUDIO"
    if not scene.camera:
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        scene.collection.objects.link(cam)
        scene.camera = cam
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = 2.5
    for i, f in enumerate(round(last * k / 5) for k in range(6)):
        scene.frame_set(f)
        for j, d in enumerate((Vector((-3, -1.2, 1.2)), Vector((0.3, -3, 1.0)))):
            at = Vector((0, 0.15, 0.65))
            scene.camera.location = at + d
            scene.camera.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = os.path.join(PREVIEW, f"{name}_{j}{i}.png")
            bpy.ops.render.render(write_still=True)


def limb_arm(arm, side, wrist, elbow, fingers, palm, finger_curl=12.0):
    """One arm in absolute world space."""
    solve_limb(arm, side + "Arm", side + "ForeArm", side + "Hand", Vector(wrist), Vector(elbow), FWD)
    pose_hand(arm, side, Vector(fingers), Vector(palm))
    curl(arm, side, finger_curl)


def limb_leg(arm, side, ankle, knee=FWD, toes=(0, -1, 0)):
    """One leg in absolute world space; toes is the direction the foot points."""
    solve_limb(arm, side + "UpLeg", side + "Leg", side + "Foot", Vector(ankle), Vector(knee), -FWD)
    foot = bone(arm, side + "Foot")
    turn = FWD.rotation_difference(Vector(toes).normalized()).to_matrix()
    set_world_rot(arm, foot, turn @ foot.bone.matrix_local.to_3x3().normalized())


# --- Prisoner -----------------------------------------------------------------------------------

def lying(arm, t=0.0, shake=0.0):
    """Flat on the back, head away from the attacker, limbs jerking with the current."""
    s = lambda k, a: math.sin(2.0 * math.pi * (t * k + a)) * shake
    reset(arm)
    move_hips(arm, (0.0, 0.16, -0.50 + 0.035 * abs(s(3, 0.0))))  # -0.575 sank the back 7.5 cm into the floor
    lean(arm, "Hips", -88.0)
    lean(arm, "Spine", 4.0 - 7.0 * s(3, 0.1))
    lean(arm, "Spine2", 6.0 - 5.0 * s(3, 0.3))
    lean(arm, "Head", 10.0 + 12.0 * s(4, 0.2), 9.0 * s(2, 0.6))
    limb_leg(arm, "Left", (0.23 + 0.03 * s(4, 0.1), -0.36, 0.10 + 0.07 * abs(s(3, 0.4))), (0.3, 0, 1), (0.35, -0.25, 1))
    limb_leg(arm, "Right", (-0.12 - 0.03 * s(3, 0.5), -0.22, 0.09 + 0.09 * abs(s(4, 0.2))), (-0.5, 0, 1), (-0.45, -0.3, 1))
    limb_arm(arm, "Left", (0.52 + 0.04 * s(4, 0.7), 0.42, 0.09 + 0.10 * abs(s(4, 0.0))), (0.4, -0.6, 0.3), (0.8, -0.5, 0.1), (0.0, 0.0, 1.0), 26.0)
    limb_arm(arm, "Right", (-0.40, 0.66 + 0.04 * s(3, 0.3), 0.10 + 0.12 * abs(s(3, 0.6))), (-0.8, -0.2, 0.3), (-0.5, 0.8, 0.1), (0.0, 0.0, 1.0), 26.0)
    return snapshot(arm)


def struck(arm):
    """Arched back on stiff legs while the taser hits."""
    reset(arm)
    move_hips(arm, (0, -0.05, -0.04))
    lean(arm, "Hips", -6.0)
    lean(arm, "Spine", -10.0)
    lean(arm, "Spine2", -12.0)
    lean(arm, "Head", -20.0)
    plant_feet(arm, left=(0.04, 0, 0), right=(-0.04, 0.05, 0))
    limb_arm(arm, "Left", (0.48, -0.10, 1.00), (0.5, 0.6, -0.8), (0.3, -0.6, 0.8), (0, -1, -0.2), 30.0)
    limb_arm(arm, "Right", (-0.42, -0.12, 1.02), (-0.5, 0.6, -0.8), (-0.3, -0.6, 0.8), (0, -1, -0.2), 30.0)
    return snapshot(arm)


def toppling(arm):
    """Halfway down, arms flung out."""
    reset(arm)
    move_hips(arm, (0, 0.20, -0.28))
    lean(arm, "Hips", -46.0)
    lean(arm, "Spine2", 8.0)
    lean(arm, "Head", 12.0)
    limb_leg(arm, "Left", (0.17, -0.12, 0.12), (0.2, -1, 0.6), (0.1, -1, 0.5))
    limb_leg(arm, "Right", (-0.12, -0.06, 0.10), (-0.2, -1, 0.6), (-0.1, -1, 0.5))
    limb_arm(arm, "Left", (0.55, -0.02, 0.92), (0.3, 0.8, -0.5), (0.7, -0.6, 0.4), (0, -0.6, -0.8), 10.0)
    limb_arm(arm, "Right", (-0.49, 0.04, 0.98), (-0.3, 0.8, -0.5), (-0.7, -0.6, 0.4), (0, -0.6, -0.8), 10.0)
    return snapshot(arm)


def build_tased():
    arm = load_armature()
    idle = idle_pose(arm)
    hit, top, down = struck(arm), toppling(arm), lying(arm)
    bounce = lying(arm, 0.12, 0.8)
    # Halfway down the feet must stay on the floor (blending struck -> toppling pushed them 7 cm into it)
    legs = {"Left": (0.095, (0.2, -1, 0.6), (0.1, -1, 0.5)), "Right": (0.095, (-0.2, -1, 0.6), (-0.1, -1, 0.5))}
    sag = planted(arm, hit, top, legs=legs)
    play(arm, "Anim_Prisoner_V3_Tased_Fall", [(0, idle), (3, hit), (7, sag), (11, top), (17, down), (20, bounce), (24, down)], 24,
         ground=True)

    arm = load_armature()
    last = 30
    reset(arm)
    poses = [lying(arm, f / last, 1.0) for f in range(last)]
    reset(arm)
    for f in range(last + 1):
        key_pose(arm, poses[f % last], f)
    keep_above_floor(arm, last)
    finish(arm, "Anim_Prisoner_V3_Tased_Loop", last)

    arm = load_armature()
    idle = idle_pose(arm)
    down = lying(arm)
    reset(arm)  # sitting, propped on both hands
    move_hips(arm, (0.0, 0.10, -0.57))
    lean(arm, "Hips", -26.0)
    lean(arm, "Spine", 10.0)
    lean(arm, "Spine2", 8.0)
    lean(arm, "Head", 14.0)
    limb_leg(arm, "Left", (0.20, -0.36, 0.085), (0.25, -0.3, 1), (0.1, -1, 0.25))
    limb_leg(arm, "Right", (-0.12, -0.20, 0.085), (-0.25, -0.3, 1), (-0.1, -1, 0.1))
    limb_arm(arm, "Left", (0.36, 0.44, 0.11), (0.5, 0.8, 0.4), (0.5, 0.8, -0.2), (0, 0.2, -1), 6.0)
    limb_arm(arm, "Right", (-0.30, 0.44, 0.11), (-0.5, 0.8, 0.4), (-0.5, 0.8, -0.2), (0, 0.2, -1), 6.0)
    sit = snapshot(arm)
    hands = {"Left": (0.12, (0.5, 0.8, 0.4), (0.5, 0.8, -0.2), (0, 0.2, -1), 6.0),
             "Right": (0.12, (-0.5, 0.8, 0.4), (-0.5, 0.8, -0.2), (0, 0.2, -1), 6.0)}
    push = planted(arm, down, sit, arms=hands)
    reset(arm)  # crouched over the feet, one hand on the knee
    move_hips(arm, (0.0, 0.10, -0.36))
    lean(arm, "Spine", 26.0)
    lean(arm, "Spine2", 14.0)
    lean(arm, "Head", -14.0)
    plant_feet(arm, left=(0.03, -0.13, 0), right=(-0.03, 0.03, 0))
    limb_arm(arm, "Left", (0.20, -0.24, 0.46), (0.7, 0.3, 0.3), (-0.2, -0.8, -0.5), (-0.2, 0, -1), 14.0)
    limb_arm(arm, "Right", (-0.32, -0.12, 0.30), (-0.6, 0.6, 0.2), (-0.1, -0.5, -0.8), (0.2, 0.6, -0.6), 14.0)
    crouch = snapshot(arm)
    play(arm, "Anim_Prisoner_V3_Tased_GetUp", [(0, down), (6, push), (12, sit), (24, crouch), (36, idle)], 36, ground=True)


def build_hands_up():
    arm = load_armature()
    last = 60
    for f in range(0, last + 1, 2):
        w = f / last * 2.0 * math.pi
        reset(arm)
        move_hips(arm, (0, 0, -0.012 - 0.003 * math.sin(w)))
        lean(arm, "Spine2", -3.0 + 0.8 * math.sin(w))
        lean(arm, "Head", 5.0, 5.0 * math.sin(w))
        plant_feet(arm, left=(0.05, 0, 0), right=(-0.05, 0, 0))
        tremble = 0.006 * math.sin(4.0 * w)
        limb_arm(arm, "Left", (0.46, -0.10, 1.40 + tremble), (1.0, 0.2, -0.5), (0.05, -0.1, 1), (0, -1, 0), 5.0)
        limb_arm(arm, "Right", (-0.40, -0.10, 1.40 - tremble), (-1.0, 0.2, -0.5), (-0.05, -0.1, 1), (0, -1, 0), 5.0)
        key_pose(arm, snapshot(arm), f)
    finish(arm, "Anim_Prisoner_V3_HandsUp", last)


def build_tool_swing():
    """15 frames: lift the tool over the shoulder, chop down in front, recover into the Hold pose."""
    hold.HOLDS["Up"] = dict(wrist=(-0.36, -0.06, 1.30), elbow=(-1.0, 0.1, -0.3), shaft=(-0.10, 0.75, 1.0), knuckles=(0.0, -1.0, 0.75))
    hold.HOLDS["Down"] = dict(wrist=(-0.20, -0.42, 0.86), elbow=(-0.8, 0.5, -0.5), shaft=(0.05, -1.0, 0.10), knuckles=(0.1, -0.1, -1.0))
    arm, idle_poses = hold.load_with_clip("Idle")

    def key(kind, hips, pitch, yaw):
        hold.apply_pose(arm, idle_poses[0])
        move_hips(arm, hips)
        lean(arm, "Spine", pitch, yaw)
        lean(arm, "Spine2", pitch * 0.6, yaw * 0.6)
        lean(arm, "Head", -pitch)
        plant_feet(arm, left=(0.02, -0.06 if kind != "Hold" else 0.0, 0))
        hold.hold_tool(arm, kind)
        return snapshot(arm)

    bpy.context.scene.render.fps = 30
    start, up, down = key("Hold", (0, 0, 0), 0, 0), key("Up", (0, 0.02, -0.01), -7, -10), key("Down", (0, -0.05, -0.05), 15, 10)
    play(arm, "Anim_Prisoner_V3_ToolSwing", [(0, start), (4, up), (7, down), (9, down), (15, start)], 15)


# --- Guard --------------------------------------------------------------------------------------

def load_guard():
    base.SK_FBX = GUARD_FBX
    arm = load_armature()
    base.SK_FBX = PRISONER_FBX
    return arm


def guard_pose(arm, hips=(0, 0, 0), spine=0.0, chest=0.0, head=(0.0, 0.0), right=None, left=None, yaw=0.0):
    """Rest stance (the guard's natural standing pose) with feet planted and optional arm targets."""
    reset(arm)
    move_hips(arm, hips)
    lean(arm, "Spine", spine, yaw)
    lean(arm, "Spine2", chest, yaw * 0.5)
    lean(arm, "Head", head[0], head[1])
    plant_feet(arm)
    if right:
        limb_arm(arm, "Right", *right)
    if left:
        limb_arm(arm, "Left", *left)
    return snapshot(arm)


HIP_R = ((-0.52, -0.16, 0.62), (-1, 0.5, 0.1), (0.8, -0.6, -0.2), (0.6, 0.6, -0.2), 18.0)
HIP_L = ((0.53, -0.16, 0.62), (1, 0.5, 0.1), (-0.8, -0.6, -0.2), (-0.6, 0.6, -0.2), 18.0)


def build_guard():
    arm = load_guard()  # pull the taser up, fire with recoil, lower it
    rest = guard_pose(arm)
    fire = guard_pose(arm, (0, -0.03, -0.02), 4, 4, (-5, 0), ((-0.25, -0.80, 1.02), (-0.8, 0.3, -0.8), (0.05, -1, 0.0), (1, 0, 0), 30.0), yaw=-6)
    kick = guard_pose(arm, (0, 0.0, -0.02), -3, -3, (2, 0), ((-0.27, -0.70, 1.12), (-0.8, 0.3, -0.8), (0.05, -1, 0.25), (1, 0, 0), 30.0), yaw=-6)
    play(arm, "Anim_Guard_V3_Tase", [(0, rest), (5, fire), (8, kick), (12, fire), (24, fire), (33, rest)], 33)

    arm = load_guard()  # pat-down, hands sweeping from chest to hips in turns
    last = 60
    for f in range(0, last + 1, 2):
        w = f / last * 2.0 * math.pi
        a, b = math.sin(w), math.sin(w + math.pi * 0.9)
        pose = guard_pose(arm, (0, -0.03, -0.03 - 0.01 * a), 7, 4, (9, 6 * math.sin(w)),
                          ((-0.24, -0.62 - 0.03 * b, 0.78 + 0.20 * b), (-1, 0.3, -0.5), (0.15, -1, 0.1), (0.8, 0, -0.5), 10.0),
                          ((0.25, -0.62 - 0.03 * a, 0.78 + 0.20 * a), (1, 0.3, -0.5), (-0.15, -1, 0.1), (-0.8, 0, -0.5), 10.0))
        key_pose(arm, pose, f)
    finish(arm, "Anim_Guard_V3_Search", last)

    arm = load_guard()  # "You, stop!": left hand on the belt, right arm jabbing a pointed hand
    rest = guard_pose(arm)
    jab = lambda z, p: guard_pose(arm, (0, -0.03, -0.015), p, p, (-p, 0),
                                  ((-0.20, -0.82, z), (-0.8, 0.3, -0.8), (0.1, -1, 0.05), (0.4, 0, -1), 4.0), HIP_L, yaw=-7)
    low, high = jab(0.98, 5.0), jab(1.12, 2.0)
    play(arm, "Anim_Guard_V3_Point", [(0, rest), (7, low), (12, high), (17, low), (22, high), (27, low), (38, low), (46, rest)], 46)

    arm = load_guard()  # bent over a fuse box or padlock, hands working in front
    for f in range(0, last + 1, 2):
        w = f / last * 2.0 * math.pi
        pose = guard_pose(arm, (0, 0.02, -0.05), 13, 6, (2 + 3 * math.sin(w), 4 * math.sin(2 * w)),
                          ((-0.12, -0.66, 0.92 + 0.03 * math.sin(3 * w)), (-1, 0.2, -0.6), (0.3, -1, 0.2), (0.6, 0, -0.8), 24.0),
                          ((0.13, -0.66 + 0.02 * math.sin(3 * w), 0.88), (1, 0.2, -0.6), (-0.3, -1, 0.2), (-0.6, 0, -0.8), 24.0))
        key_pose(arm, pose, f)
    finish(arm, "Anim_Guard_V3_Inspect", last)

    arm = load_guard()  # standing post: both hands on the belt, looking left and right
    last = 120
    for f in range(0, last + 1, 3):
        w = f / last * 2.0 * math.pi
        look = 34.0 * math.sin(w) * min(1.0, 1.35 * abs(math.sin(w)) + 0.2)
        pose = guard_pose(arm, (0.012 * math.sin(w), 0, -0.012), -2.0 + 0.8 * math.sin(2 * w), -1.5, (2.0, look), HIP_R, HIP_L, yaw=0.12 * look)
        key_pose(arm, pose, f)
    finish(arm, "Anim_Guard_V3_Watch", last)


if __name__ == "__main__":
    for fn in (build_tased, build_hands_up, build_tool_swing, build_guard):
        if not ONLY or fn.__name__ in ONLY:
            fn()
