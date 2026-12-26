"""G-32: arm wrestling on the cable-drum table, the sitting clip and the three drawn arms.

Anim_Prisoner_V3_Sit_ArmWrestle  full-body seated loop, 90 frames / 3 s, 65-bone Prisoner V3 skeleton.
SK_ArmW_Clasp                    right arm, hand in an arm wrestling grip (interlocks with its own copy turned 180 deg).
SK_ArmW_Open                     right arm, open hand waiting to be taken.
SK_ArmW_Grip                     left arm, fist closed round the peg.

TABLE SPACE. The brief's table space is Unreal (cm, left-handed, A sits at -X and faces +X, his right is +Y), origin at the
table's centre on the ground. This script works in "T space": centimetres, Blender's right-handed axes, so
    unreal (x, y, z) = T (x, -y, z)          blender metres = T / 100
which is exactly what the project's FBX export/import does (Blender (x,y,z) m -> Unreal (100x,-100y,100z)).
The character faces -Y in his own file; player A is that body turned +90 deg about Z with his origin at T (-50, 0, 0).

The prisoner's own hand has webbed stumps without knuckles or nails, so the skin (elbow to fingertips) is sculpted here as an
implicit surface round a posed hand skeleton (tapered bones, muscles, tendons, creases, nails) and only the sleeve is cut from
the prisoner mesh. The skin's UVs point at a small skin gradient of the same texture: crease dark to nail light.
The grip is solved: two copies of the hand are pulled together and kept from running through each other, then the flesh is
pressed flat along the surface halfway between the two hands, so they touch without a gap and without cutting in.

Run:     blender -b --factory-startup -P Tools/Blender/build_arm_wrestle_arms_g32.py [-- clip|arms]
Preview: blender -b --factory-startup -P Tools/Blender/build_arm_wrestle_arms_g32.py -- preview <folder> [view ...]
"""

import math
import os
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_prisoner_v3_carry_shove import (  # noqa: E402
    FWD, RIG_DIR, bone, export, key_pose, load_armature, move_hips, pose_hand, set_world_rot, snapshot, solve_limb,
)
from build_prisoner_v3_tool_hold import load_with_clip, apply_pose, make_fist  # noqa: E402

TEX_DIR = os.path.join(RIG_DIR, "..", "Textures")
CLIP = "Anim_Prisoner_V3_Sit_ArmWrestle"
CLIP_LAST = 90
TO_TABLE = Matrix.Translation((-0.5, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z")  # body file (m) -> T space (m)
FROM_TABLE = TO_TABLE.inverted()


def unreal(p):
    return tuple(round(float(v), 2) for v in (p[0], -p[1], p[2]))


# =====================================================================================================================
# 1. The sitting clip
# =====================================================================================================================

def rest_rot(pb):
    return pb.bone.matrix_local.to_3x3().normalized()


def turn(pitch, yaw, roll):
    """Body file axes. Pitch leans forward, yaw turns to his left, roll tips to his left (degrees)."""
    return Euler((math.radians(pitch), math.radians(roll), math.radians(yaw)), "XYZ").to_matrix()


def sit_pose(arm, base, u):
    """The pose at phase u (0..1 of the loop)."""
    w = lambda n, p=0.0: math.sin(2 * math.pi * (n * u + p))  # noqa: E731
    breath = w(2) + 0.18 * w(4, 0.2)               # two heavy breaths in the loop
    push = 0.6 * w(1, 0.15) + 0.4 * w(3, 0.4)      # slow effort, slightly irregular
    shake = 0.5 * w(7, 0.1) + 0.5 * w(11, 0.3)     # strain, well under a degree
    apply_pose(arm, base)
    move_hips(arm, (0.004 * w(1, 0.4), -0.045 - 0.003 * push, 0.0))
    hips = Vector((6.0 + 0.5 * push, 3.0, 0.8 * w(1, 0.4)))
    chest = Vector((25.0 + 1.3 * push - 1.3 * breath, 15.0 + 1.2 * push, -4.0 + 0.7 * w(1, 0.6)))
    head = Vector((4.5 + 1.2 * w(2, 0.12) + 0.35 * shake + 1.0 * push, 1.0 + 0.8 * w(1, 0.3), -5.0 + 0.9 * w(1, 0.8) + 0.4 * shake))
    for name, r in (("Hips", hips), ("Spine", hips.lerp(chest, 0.4)), ("Spine1", hips.lerp(chest, 0.75)), ("Spine2", chest),
                    ("Neck", Vector((2.0, chest.y * 0.4, -3.0)) + 0.4 * (head - Vector((4.5, 1, -5)))), ("Head", head)):
        pb = bone(arm, name)
        set_world_rot(arm, pb, turn(*r) @ rest_rot(pb))
    for side, up, fwd in (("Right", -2.0 + 2.2 * breath + 0.5 * shake, 17.0 + 1.5 * push), ("Left", 3.0 + 2.4 * breath, 5.0 - 1.2 * push)):
        s = 1.0 if side == "Left" else -1.0
        pb = bone(arm, side + "Shoulder")
        rot = Euler((0.0, math.radians(-up * s), math.radians(-fwd * s)), "XYZ").to_matrix()
        set_world_rot(arm, pb, rot @ pb.matrix.to_3x3().normalized())
    for side, ankle in FEET.items():
        s = 1.0 if side == "Left" else -1.0
        foot = bone(arm, side + "Foot")
        out = math.radians(FOOT_OUT * s)
        hint = Vector((0.55 * s, -1.0, 0.55))
        solve_limb(arm, side + "UpLeg", side + "Leg", side + "Foot", FROM_TABLE @ (Vector(ankle) / 100), hint, -FWD)
        flat = Matrix.Rotation(out, 3, "Z") @ rest_rot(foot)
        set_world_rot(arm, foot, flat)
        toe = bone(arm, side + "ToeBase")
        set_world_rot(arm, toe, Matrix.Rotation(out, 3, "Z") @ rest_rot(toe))
    to = lambda p: FROM_TABLE @ (Vector(p) / 100)  # noqa: E731
    vec = lambda v: FROM_TABLE.to_3x3() @ Vector(v)  # noqa: E731
    solve_limb(arm, "RightArm", "RightForeArm", "RightHand", to((-9, -3, 83)), vec((0.2, -0.5, -1)), FWD)
    pose_hand(arm, "Right", vec((0.7, 0, 0.7)), vec((0, 1, 0)))
    make_fist(arm)
    solve_limb(arm, "LeftArm", "LeftForeArm", "LeftHand", to((-32, 30, 66)), vec((-0.5, 1, -0.6)), FWD)
    pose_hand(arm, "Left", vec((1, -0.3, 0)), vec((-0.3, -1, 0)))


# ankles in T space: on the bottom flange (5 cm), beside the drum, toes short of the other player's
FEET = {"Right": (-35.0, -17.0, 13.35), "Left": (-35.0, 20.0, 13.35)}
FOOT_OUT = 10.0


def build_clip(save=True):
    arm, poses = load_with_clip("Sit_Boat")
    joints = {n: [] for n in ("RightArm", "LeftArm", "Head", "Hips")}
    for f in range(CLIP_LAST + 1):
        sit_pose(arm, poses[0], (f % CLIP_LAST) / CLIP_LAST)
        key_pose(arm, snapshot(arm), f)
        for n in joints:
            joints[n].append(unreal(TO_TABLE @ bone(arm, n).head * 100))
    for n, v in joints.items():
        v = np.array(v)
        print(f"[CLIP] {n:9s} mean {v.mean(0).round(2)} min {v.min(0)} max {v.max(0)}")
    if save:
        export(arm, CLIP, CLIP_LAST)
    return arm, joints


# =====================================================================================================================
# 2. The hand skeleton. Hand frame: origin at the wrist, F towards the fingers, T towards the thumb, P out of the palm (cm).
#    A right hand has T = F x P; the left hand is built as a right one and mirrored.
# =====================================================================================================================

SCALE = 1.20            # drawn arm against the body's own arm
HAND = 1.10             # overall size of the sculpted hand (G-167: everybody's new hand: broad, with thick blunt fingers, on a thick forearm)
STOUT = 1.13            # forearm and wrist against G-32's
FOREARM = 24.1 * SCALE  # elbow to wrist
FINGERS = ("index", "middle", "ring", "pinky")
MCP = np.array([(9.3, 4.05, -0.25), (9.8, 1.25, -0.55), (9.3, -1.55, -0.40), (8.3, -4.15, 0.10)]) * HAND
BASE = np.array([(1.6, 1.7, 0.1), (1.6, 0.6, -0.1), (1.6, -0.6, -0.1), (1.6, -1.8, 0.1)]) * HAND
PHAL = np.array([(4.5, 2.9, 1.9), (5.0, 3.3, 2.0), (4.6, 3.0, 1.9), (3.7, 2.4, 1.6)]) * HAND
# radius at knuckle, middle joint, end joint, tip
FRAD = np.array([(1.74, 1.60, 1.50, 1.36), (1.78, 1.64, 1.54, 1.38), (1.70, 1.56, 1.46, 1.32), (1.52, 1.38, 1.28, 1.16)]) * HAND
THUMB_BASE = np.array((2.3, 2.5, 1.3)) * HAND
THUMB_LEN = np.array((5.0, 4.0, 2.9)) * HAND
TRAD = np.array((2.20, 1.92, 1.80, 1.56)) * HAND

# pose vector: 0-2 wrist offset, 3-5 turn, 6-9 knuckle bend, 10-13 middle joint bend, 14-17 spread,
#              18 thumb away from the hand, 19 thumb in front of the palm, 20 bend direction, 21-22 thumb joint bends
NP = 23


def rodrigues(axis, ang):
    """axis (..., 3) unit, ang (...) -> (..., 3, 3)"""
    x, y, z = axis[..., 0], axis[..., 1], axis[..., 2]
    o = np.zeros_like(x)
    k = np.stack([np.stack([o, -z, y], -1), np.stack([z, o, -x], -1), np.stack([-y, x, o], -1)], -2)
    s, c = np.sin(ang)[..., None, None], np.cos(ang)[..., None, None]
    return np.eye(3) + s * k + (1 - c) * (k @ k)


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def hand_joints(p):
    """Batch of pose vectors -> joints in the hand frame: fingers (B,4,4,3), thumb (B,4,3), and the bend directions."""
    B = p.shape[0]
    flex, pip, spread = p[:, 6:10], p[:, 10:14], p[:, 14:18]
    f = np.stack([np.cos(spread), np.sin(spread), np.zeros_like(spread)], -1)  # finger direction when straight
    n = np.broadcast_to(np.array((0.0, 0.0, 1.0)), f.shape)
    a1, a2 = flex, flex + pip
    a3 = a2 + 0.62 * pip
    out = [np.broadcast_to(MCP, (B, 4, 3))]
    dirs = []
    for i, a in enumerate((a1, a2, a3)):
        d = np.cos(a)[..., None] * f + np.sin(a)[..., None] * n
        dirs.append(d)
        out.append(out[-1] + d * PHAL[:, i][None, :, None])
    fj = np.stack(out, 2)
    away, front, roll, t1, t2 = (p[:, i] for i in range(18, 23))
    d0 = np.stack([np.cos(away) * np.cos(front), np.sin(away) * np.cos(front), np.sin(front)], -1)
    g = np.stack([np.zeros(B), -np.cos(roll), np.sin(roll)], -1)
    g = unit(g - d0 * (g * d0).sum(-1, keepdims=True))
    tj = [np.broadcast_to(THUMB_BASE, (B, 3))]
    for a, length in zip((np.zeros(B), t1, t1 + t2), THUMB_LEN):
        tj.append(tj[-1] + (np.cos(a)[:, None] * d0 + np.sin(a)[:, None] * g) * length)
    return fj, np.stack(tj, 1), dirs, g


# the solid parts of the palm and wrist the solver sees: a, b, radius a, radius b
PALM_CAPS = [(BASE[i], MCP[i], 1.85 * HAND, FRAD[i, 0] * 1.06) for i in range(4)] + [
    (np.array((1.8, -2.2, 1.1)) * HAND, np.array((6.8, -3.7, 0.7)) * HAND, 1.75 * HAND, 1.6 * HAND),
    (np.array((2.5, 0.3, 0.6)) * HAND, np.array((7.5, 0.3, 0.1)) * HAND, 2.0 * HAND, 1.9 * HAND),
    (np.array((2.6, 2.6, 0.9)) * HAND, np.array((7.6, 3.6, 0.5)) * HAND, 1.9 * HAND, 1.6 * HAND),
    (np.array((-9.0, 0.9, 0.0)), np.array((0.5, 0.9, 0.0)), 3.5 * STOUT, 2.9 * STOUT),
    (np.array((-9.0, -0.9, 0.0)), np.array((0.5, -0.9, 0.0)), 3.5 * STOUT, 2.9 * STOUT),
]
N_PALM = len(PALM_CAPS)


def hand_caps(p):
    """(B, N, 3) a, b and (N,) ra, rb in the hand frame. Order: palm parts, 4 x 3 finger bones, 3 thumb bones."""
    B = p.shape[0]
    fj, tj, _, _ = hand_joints(p)
    a = [np.broadcast_to(c[0], (B, 3)) for c in PALM_CAPS]
    b = [np.broadcast_to(c[1], (B, 3)) for c in PALM_CAPS]
    ra, rb = [c[2] for c in PALM_CAPS], [c[3] for c in PALM_CAPS]
    for i in range(4):
        for k in range(3):
            a.append(fj[:, i, k]); b.append(fj[:, i, k + 1]); ra.append(FRAD[i, k]); rb.append(FRAD[i, k + 1])
    for k in range(3):
        a.append(tj[:, k]); b.append(tj[:, k + 1]); ra.append(TRAD[k]); rb.append(TRAD[k + 1])
    return np.stack(a, 1), np.stack(b, 1), np.array(ra), np.array(rb)


def point_caps(pts, a, b, ra, rb):
    """Gap from points (B,M,3) to tapered capsules (B,N,3) -> (B,M,N)"""
    ab = (b - a)[:, None]
    ap = pts[:, :, None] - a[:, None]
    t = np.clip((ap * ab).sum(-1) / np.maximum((ab * ab).sum(-1), 1e-9), 0, 1)
    d = np.linalg.norm(ap - t[..., None] * ab, axis=-1)
    return d - (ra + (rb - ra) * t)


def place(p, rot0, at0):
    """Hand frame (B,3,3), origin (B,3) in T space."""
    ang = np.linalg.norm(p[:, 3:6], axis=-1)
    ax = np.where(ang[:, None] > 1e-9, p[:, 3:6] / np.maximum(ang[:, None], 1e-9), np.array((1.0, 0, 0)))
    r = rodrigues(ax, ang) @ rot0
    return r, at0 + p[:, 0:3]


def descend(cost, p, scale, steps, lr=0.02):
    """Adam on finite differences; `scale` is how far each parameter may reasonably move."""
    m = np.zeros(NP); v = np.zeros(NP); best = (1e18, p.copy())
    eps = 1e-3 * np.eye(NP) * scale
    for i in range(1, steps + 1):
        c = cost(np.concatenate([p[None], p + eps, p - eps]))
        if c[0] < best[0]:
            best = (c[0], p.copy())
        g = np.where(scale > 0, (c[1:NP + 1] - c[NP + 1:]) / 2e-3, 0.0)
        m = 0.9 * m + 0.1 * g; v = 0.99 * v + 0.01 * g * g
        step = lr * (0.15 + 0.85 * (1 - i / steps))
        p = p - step * scale * (m / (1 - 0.9 ** i)) / (np.sqrt(v / (1 - 0.99 ** i)) + 1e-9)
    return best


def relu2(x):
    return np.maximum(x, 0.0) ** 2


SAMPLES = np.linspace(0, 1, 5)


def self_cost(a, b, ra, rb):
    """Fingers keep off each other, off the own palm, and the thumb off the fingers."""
    B = a.shape[0]
    tot = np.zeros(B)
    fi = lambda i, k: N_PALM + i * 3 + k  # noqa: E731
    th = [N_PALM + 12, N_PALM + 13, N_PALM + 14]
    def pair(i, js, allow):
        pts = a[:, i][:, None] + (b[:, i] - a[:, i])[:, None] * SAMPLES[None, :, None]
        g = point_caps(pts, a[:, js], b[:, js], ra[js], rb[js]) - (ra[i] + (rb[i] - ra[i]) * SAMPLES)[None, :, None]
        return relu2(-g - allow).sum((1, 2))
    for i in range(3):
        for k in (1, 2):
            tot += pair(fi(i, k), [fi(i + 1, 0), fi(i + 1, 1), fi(i + 1, 2)], 0.35)
    for i in range(4):
        tot += pair(fi(i, 2), list(range(0, 7)), 0.2)
    for k in (1, 2):
        tot += pair(th[k], [fi(i, j) for i in range(4) for j in range(3)], 0.2)
    tot += pair(th[2], [0, 1, 2, 3], 0.2)
    return tot


SPIN = np.diag((-1.0, -1.0, 1.0))  # player A -> player B
CLASP = np.array((0.0, 0.0, 88.0))
ELBOW = np.array((-25.5, -5.0, 66.4))
WEB = np.array((6.4, 4.6, 0.9)) * HAND  # the skin saddle between thumb and index finger


def basis(f, p):
    f = unit(np.array(f, float)); p = np.array(p, float)
    p = unit(p - f * (p @ f))
    return np.stack([f, np.cross(f, p), p], 1)


def solve_clasp(starts=16, rough=220, steps=700):
    e = math.radians(36)
    rot0 = basis((math.cos(e), 0.0, math.sin(e)), (0, 1, 0))
    at0 = np.array((1.6, -2.2, 88.0)) - rot0 @ WEB
    p = np.zeros(NP)
    p[6:10] = np.radians((58, 60, 60, 58)); p[10:14] = np.radians((62, 62, 62, 60)); p[14:18] = np.radians((2, 0, -2, -5))
    p[18:23] = np.radians((64, 28, 75, 42, 42))
    rest = p.copy()
    scale = np.concatenate([np.full(3, 1.0), np.full(3, 0.25), np.full(4, 0.5), np.full(4, 0.5), np.full(4, 0.15), np.full(3, 0.35), np.full(2, 0.4)])
    grip = [N_PALM + i * 3 + k for i in range(4) for k in (1, 2)] + [N_PALM + 13, N_PALM + 14]
    palm = [4, 5, 6]

    def cost(q, report=False):
        r, o = place(q, rot0, at0)
        a, b, ra, rb = hand_caps(q)
        sc = self_cost(a, b, ra, rb)
        A = np.einsum("bij,bnj->bni", r, a) + o[:, None]; Bb = np.einsum("bij,bnj->bni", r, b) + o[:, None]
        C, D = A @ SPIN, Bb @ SPIN  # the other hand
        pts = A[:, :, None] + (Bb - A)[:, :, None] * SAMPLES[None, None, :, None]
        rad = ra[:, None] + (rb - ra)[:, None] * SAMPLES
        n = A.shape[1]
        g = point_caps(pts.reshape(len(q), -1, 3), C, D, ra, rb).reshape(len(q), n, len(SAMPLES), n) - rad[None, :, :, None]
        allow = np.full((n, n), 0.35); allow[:7, :7] = 0.5
        pen = relu2(-g - allow[None, :, None, :]).sum((1, 2, 3))
        near = g.min((2, 3))
        pull = (relu2(near[:, grip] + 0.15) * 1.0).sum(1) + 0.5 * relu2(near[:, palm] + 0.3).sum(1)
        # wrist: forearm length kept, hand close to the forearm's line
        arm = o - ELBOW
        length = np.linalg.norm(arm, axis=-1)
        bend = 1 - (unit(arm) * r[:, :, 0]).sum(-1)
        prior = ((q - rest) / np.where(scale > 0, scale, 1))
        c = 6 * pen + 1.0 * pull + 3 * sc + 4 * (length - FOREARM) ** 2 + 25 * bend + 0.25 * (prior[:, 6:] ** 2).sum(1) + 0.4 * (prior[:, 3:6] ** 2).sum(1)
        web = o + r @ WEB
        c += 1.0 * relu2(np.abs(web[:, 0] - 1.2) - 0.8) + 0.5 * relu2(86.0 - web[:, 2])
        # the thumb comes over the other hand's web, never round below it
        over = (A[:, N_PALM + 13] + Bb[:, N_PALM + 13]) * 0.5
        c += 2.0 * relu2(web[:, 2] + 0.8 - over[:, 2]) + 0.35 * relu2(Bb[:, -1, 2] - web[:, 2] - 1.0)
        c += 2.0 * relu2(np.abs(np.diff(q[:, 6:10] + q[:, 10:14], axis=1)) - 0.35).sum(1) * 10
        c += 20 * (relu2(q[:, 6:14] - 1.75) + relu2(-q[:, 6:14])).sum(1) + 20 * (relu2(q[:, 21:23] - 1.1) + relu2(-q[:, 21:23])).sum(1)
        if report:
            print(f"[GRIP] bones: overlap {max(0, -g.min()):.2f} cm, finger/thumb gaps {near[0, grip].round(2)}, palm {near[0, palm].round(2)}, "
                  f"wrist bend {math.degrees(math.acos(1 - bend[0])):.0f} deg, forearm {length[0]:.2f}")
        return c

    rng = np.random.default_rng(32)
    tries = [descend(cost, p + rng.normal(size=NP) * scale * (0.45 if k else 0.0), scale, rough, 0.04) for k in range(starts)]
    tries.sort(key=lambda t: t[0])
    print("[GRIP] starts:", " ".join(f"{t[0]:.1f}" for t in tries))
    best, p = descend(cost, tries[0][1], scale, steps)
    cost(p[None], True)
    print("[GRIP] cost %.3f" % best, "joints deg", np.degrees(p[3:]).round(0))
    r, o = place(p[None], rot0, at0)
    return p, r[0], o[0]


# =====================================================================================================================
# 3. The flesh: a signed distance field round the skeleton, all in the hand frame (cm)
# =====================================================================================================================

def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def step(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def cone(x, a, b, ra, rb):
    """Tapered capsule; returns the distance and the position along it (0..1)."""
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    ab = b - a
    ap = x - a
    t = np.clip(ap @ ab / max(float(ab @ ab), 1e-9), 0, 1)
    q = ap - t[:, None] * ab
    return np.sqrt((q * q).sum(1)) - (ra + (rb - ra) * t), t


def ball(x, c, r, stretch=None):
    q = x - np.asarray(c, np.float32)
    if stretch is None:
        return np.sqrt((q * q).sum(1)) - r
    s = np.asarray(stretch, np.float32)  # radii per axis of the hand frame, scaled by r
    n = np.sqrt(((q / s) ** 2).sum(1))
    return (n - r) * float(min(s))


class Flesh:
    """Right hand, wrist and forearm with the elbow at `elbow` and the upper arm leaving towards `shoulder` (hand frame)."""
    bare = False

    def __init__(self, p, elbow, shoulder, flex_side, strain=1.0):
        fj, tj, dirs, g = hand_joints(p[None])
        self.p, self.fj, self.tj = p, fj[0], tj[0]
        self.dirs = np.stack([d[0] for d in dirs], 1)  # finger, bone, 3
        self.g = g[0]
        d0, ang = unit(tj[0][1] - tj[0][0]), p[21] + p[22]
        self.thumb_pal = math.cos(ang) * self.g - math.sin(ang) * d0                       # pad side of the thumb's last bone
        self.thumb_pal1 = math.cos(p[21]) * self.g - math.sin(p[21]) * d0
        self.elbow, self.shoulder, self.strain = np.asarray(elbow, float), np.asarray(shoulder, float), strain
        # forearm axes: along the arm, towards the flexing side of the elbow, and the palm side
        self.ax = unit(-self.elbow)
        self.at_elbow_t = unit(np.asarray(flex_side, float) - self.ax * (np.asarray(flex_side, float) @ self.ax))
        tw = np.array((0.0, 1.0, 0.0))
        self.at_wrist_t = unit(tw - self.ax * (tw @ self.ax))
        self.len = float(np.linalg.norm(self.elbow))

    def arm_point(self, f, t, n):
        """Point on the forearm: f from the elbow, t to the thumb side, n to the palm side; the section twists with the wrist."""
        w = float(np.clip(f / self.len, 0, 1))
        tt = unit(self.at_elbow_t * (1 - w) + self.at_wrist_t * w)
        nn = np.cross(self.ax, tt)  # P = F x T for a right hand: F x (F x P) = -P, so flip
        return self.elbow + self.ax * f + tt * t - (-nn) * n

    def palmward(self, i, k):
        ang = self.p[6 + i] + (self.p[10 + i] if k > 0 else 0) + (0.62 * self.p[10 + i] if k > 1 else 0)
        f = np.array((math.cos(self.p[14 + i]), math.sin(self.p[14 + i]), 0.0))
        return -math.sin(ang) * f + math.cos(ang) * np.array((0.0, 0.0, 1.0))

    def finger(self, x, i):
        fj, rad = self.fj[i], FRAD[i]
        flex = (self.p[6 + i], self.p[10 + i], 0.62 * self.p[10 + i])
        d = None
        for k in range(3):
            c, t = cone(x, fj[k], fj[k + 1], rad[k], rad[k + 1])
            c = c + 0.02 * HAND * np.sin(np.pi * t)  # a touch slimmer between the joints
            d = c if d is None else smin(d, c, 0.30)
        pals = [self.palmward(i, k) for k in range(3)]
        for k in range(3):  # pads on the palm side
            r = (rad[k] + rad[k + 1]) * 0.5
            m = fj[k] + self.dirs[i, k] * PHAL[i, k] * (0.50 if k < 2 else 0.66)
            d = smin(d, ball(x, m + pals[k] * r * 0.24, r * 0.92), 0.70)
        for k in (1, 2):  # bony joints on the back, stronger the more the joint is bent
            out = -unit(pals[k - 1] + pals[k])
            d = smin(d, ball(x, fj[k] + out * rad[k] * (0.04 + 0.12 * step(flex[k], 0.2, 1.2)), rad[k] * 0.96), 0.50)
        return d

    def thumb(self, x):
        tj = self.tj
        c0, _ = cone(x, tj[0], tj[1], TRAD[0], TRAD[1])
        c1, t1 = cone(x, tj[1], tj[2], TRAD[1], TRAD[2])
        c2, t2 = cone(x, tj[2], tj[3], TRAD[2] * 0.98, TRAD[3])
        c1 = c1 + 0.05 * HAND * np.sin(np.pi * t1)
        d = smin(smin(c0, c1, 0.5), c2, 0.3)
        a1, a2 = unit(tj[2] - tj[1]), unit(tj[3] - tj[2])
        d = smin(d, ball(x, tj[2] + a2 * THUMB_LEN[2] * 0.62 + self.thumb_pal * 0.30 * HAND, TRAD[3] * 1.05), 0.55)
        d = smin(d, ball(x, tj[1] + a1 * THUMB_LEN[1] * 0.50 + self.thumb_pal1 * 0.40 * HAND, TRAD[2] * 0.92), 0.6)
        for j, out in ((1, -unit(self.g + self.thumb_pal1)), (2, -unit(self.thumb_pal1 + self.thumb_pal))):
            d = smin(d, ball(x, tj[j] + out * TRAD[j] * 0.16, TRAD[j] * 0.93), 0.45)
        return d

    def palm(self, x):
        H = HAND
        d = None
        for i in range(4):
            a = BASE[i] + np.array((0, 0, 0.05)) * H
            c, _ = cone(x, a, MCP[i] + np.array((0, 0, 0.1)) * H, 1.78 * H, FRAD[i, 0] * 1.0)
            d = c if d is None else smin(d, c, 0.9)
        d = smin(d, cone(x, np.array((2.2, 0.2, 0.5)) * H, np.array((7.6, 0.2, 0.15)) * H, 1.9 * H, 1.7 * H)[0], 1.2)
        d = smin(d, cone(x, np.array((1.6, -2.1, 1.0)) * H, np.array((6.6, -3.75, 0.75)) * H, 1.75 * H, 1.5 * H)[0], 0.9)   # little finger side
        d = smin(d, cone(x, np.array((7.8, 2.9, 0.75)) * H, np.array((7.2, -3.0, 0.9)) * H, 1.15 * H, 1.1 * H)[0], 0.8)      # pads under the fingers
        tj = self.tj
        d = smin(d, cone(x, tj[0], tj[0] + (tj[1] - tj[0]) * 0.62, 2.15 * H, 1.75 * H)[0], 1.0)                              # ball of the thumb
        # the skin between thumb and index finger
        a, b = tj[0] + (tj[1] - tj[0]) * 0.72, MCP[0] * 0.74 + BASE[0] * 0.26
        for w in (0.0, 0.33, 0.66):
            lift = (tj[0] * 0.5 + BASE[0] * 0.5 - (a + b) / 2) * w
            d = smin(d, cone(x, a + lift, b + lift, 0.85 * H, 0.95 * H)[0], 0.9)
        # knuckles, and the tendons that run to them over the back of the hand
        for i in range(4):
            bent = step(self.p[6 + i], 0.2, 1.2)
            d = smin(d, ball(x, MCP[i] + np.array((0.05 + 0.15 * bent, 0, -0.22 - 0.10 * bent)) * H, FRAD[i, 0] * 0.93), 0.75)
            a = np.array((0.6, 0.55 - 0.38 * i, -1.62 + 0.10 * abs(i - 1))) * H
            b = MCP[i] + np.array((-0.4, 0, -FRAD[i, 0] / H * 0.86)) * H
            d = smin(d, cone(x, a, b, 0.32 * H, 0.36 * H)[0], 0.45)
        a = np.array((1.2, 2.3, -0.5)) * H                                                                                 # thumb tendon
        out = unit(-self.g)
        d = smin(d, cone(x, a, tj[1] + out * TRAD[1] * 0.78, 0.34 * H, 0.34 * H)[0], 0.45)
        return d

    def forearm(self, x):
        P, L = self.arm_point, self.len
        S = STOUT
        d = cone(x, P(0.0, 0.6, 0), P(L, 1.2 * HAND * S, 0.1), 3.8 * S, 2.6 * HAND * S)[0]
        d = smin(d, cone(x, P(0.0, -0.9, 0), P(L - 0.6, -1.4 * HAND * S, 0.1), 3.9 * S, 2.5 * HAND * S)[0], 1.2)
        k = 0.8
        for pts in (
            ((-3.5, 3.3, -1.1, 2.6), (6.5, 3.1, -1.0, 3.2), (19.5, 1.6, -0.6, 2.1)),    # brachioradialis
            ((0.5, -0.8, 2.2, 2.9), (8.0, -0.7, 2.6, 3.2), (20.0, 0.0, 1.0, 2.2)),      # flexors
            ((0.5, -0.8, -2.1, 2.7), (8.5, -0.6, -2.3, 2.9), (20.5, -0.2, -0.9, 2.1)),   # extensors
        ):
            for (f0, t0, n0, r0), (f1, t1, n1, r1) in zip(pts, pts[1:]):
                d = smin(d, cone(x, P(f0, t0 * S, n0 * S), P(f1, t1 * S, n1 * S), r0 * S, r1 * S)[0], k)
        for t in (0.75, -0.25):                                                        # wrist tendons, palm side
            d = smin(d, cone(x, P(L - 9.0, t * 0.8, 2.0 * S), P(L - 0.2, t, 2.28 * HAND * S), 0.30, 0.32)[0], 0.5)
        d = smin(d, ball(x, P(L - 1.6, -1.9 * HAND, -1.15 * HAND), 1.25 * HAND), 0.9)     # ulna head
        # elbow: point of the ulna behind it and the two bony sides
        up = unit(self.shoulder - self.elbow)
        tip = unit(-self.ax - up * 0.55 + 0 * up)
        d = smin(d, ball(x, self.elbow + tip * 2.3, 2.6), 1.4)
        for s in (1, -1):
            d = smin(d, ball(x, P(0.0, 0.2, 2.3 * s), 2.7), 1.2)
        if self.bare:  # G-167: the whole upper arm, for tops without sleeves
            far, t = float(np.linalg.norm(self.shoulder - self.elbow)), self.at_elbow_t
            for a, b, ra, rb, k in ((up * 1.0, up * 9.0, 4.9, 5.4, 1.8), (up * 6.0 + t * 1.1, up * far * 0.62 + t * 1.5, 4.6, 5.1, 2.0),
                                    (up * 6.0 - t * 0.9, up * far * 0.68 - t * 1.3, 4.7, 5.2, 2.0), (up * far * 0.70, up * far, 5.8, 6.9, 2.5)):
                d = smin(d, cone(x, self.elbow + a, self.elbow + b, ra, rb)[0], k)
            return d
        d = smin(d, cone(x, self.elbow + up * 1.0, self.elbow + up * 13.0, 4.9, 5.4)[0], 1.8)
        h = (x - self.elbow) @ up  # stay inside the sleeve
        rho = np.sqrt(np.maximum(((x - self.elbow) ** 2).sum(1) - h * h, 0))
        return smax(d, rho - 5.3 - 2.0 * np.maximum(6.4 - h, 0) - 4.0 * np.maximum(rho - 7.5, 0), 0.8)

    def creases(self, x):
        """0..1 where the skin folds: the lines of the palm and the joints of the fingers."""
        H = HAND
        out = np.zeros(len(x))
        def line(pts, w, keep):
            for a, b in zip(pts, pts[1:]):
                g = cone(x, a, b, 0.0, 0.0)[0]
                np.maximum(out, np.exp(-(g / w) ** 2) * keep, out=out)
        lines = (
            ((6.9, 4.6, 2.0), (5.6, 2.6, 2.6), (3.8, 1.0, 2.9), (1.6, 0.5, 2.9)),        # round the ball of the thumb
            ((6.9, 4.5, 2.0), (6.0, 1.5, 2.2), (5.0, -1.4, 2.5), (4.2, -3.2, 2.6)),      # across the middle
            ((8.2, 2.0, 2.0), (7.4, 0.0, 2.0), (6.9, -2.2, 2.3), (6.8, -4.9, 2.0)),      # under the fingers
        )
        for pts in lines:
            line([np.array(q) * H for q in pts], 0.42, 0.9 * step(x[:, 2], 0.2, 1.2))
        for i in range(4):
            side = np.array((-math.sin(self.p[14 + i]), math.cos(self.p[14 + i]), 0.0))
            for k in (0, 1, 2):
                r = FRAD[i, k]
                pal = unit(self.palmward(i, max(k - 1, 0)) + self.palmward(i, k))
                c = self.fj[i, k] + pal * r * 0.98 + (self.dirs[i, 0] * 0.9 if k == 0 else 0)
                line([c - side * r * 0.75, c + side * r * 0.75], 0.24, 0.8)
                if k == 1:  # wrinkles over the middle joint, gone when it is bent
                    flat = 1 - step(self.p[10 + i], 0.4, 1.0)
                    for s in (-0.42, 0.0, 0.42):
                        b = self.fj[i, k] - pal * r * 1.02 + self.dirs[i, 0] * s
                        line([b - side * r * 0.5, b + side * r * 0.5], 0.15, 0.6 * flat)
        a1 = unit(self.tj[2] - self.tj[1]); side = np.cross(a1, self.thumb_pal1)
        for j, pal in ((1, self.thumb_pal1), (2, unit(self.thumb_pal1 + self.thumb_pal))):
            c = self.tj[j] + pal * TRAD[j] * 0.98
            line([c - side * TRAD[j] * 0.7, c + side * TRAD[j] * 0.7], 0.24, 0.7)
        return out

    def __call__(self, x):
        x = np.asarray(x, np.float32)
        d = smin(self.palm(x), self.forearm(x), 1.8)
        fing = []
        for i in range(4):
            f = self.finger(x, i)
            away = np.sqrt(((x - self.fj[i, 0].astype(np.float32)) ** 2).sum(1))
            ahead = (x - self.fj[i, 0].astype(np.float32)) @ self.dirs[i, 0].astype(np.float32)
            k = 0.95 + (0.20 - 0.95) * step(np.maximum(ahead, 0.5 * away), 0.6, 2.6)  # grows out of the palm, but does not melt into it further on
            fing.append((f, k))
        for f, k in fing:
            d = smin(d, f, k)
        th = self.thumb(x)
        away = np.sqrt(((x - self.tj[1].astype(np.float32)) ** 2).sum(1))
        ahead = (x - self.tj[1].astype(np.float32)) @ unit(self.tj[2] - self.tj[1]).astype(np.float32)
        d = smin(d, th, 1.1 + (0.10 - 1.1) * step(np.maximum(ahead, 0.5 * away), 0.8, 2.8))
        near = np.nonzero((np.abs(d) < 0.5) & (x[:, 0] > -1.0))[0]
        if len(near):
            d[near] += 0.13 * self.creases(x[near]).astype(d.dtype)
        return d


def surface(field, lo, hi, voxel):
    """Iso-surface of `field` as (vertices, triangles). Only the voxels near the skin are evaluated at full resolution."""
    import openvdb
    lo, hi = np.array(lo, float), np.array(hi, float)
    c = voxel * 4
    n = np.ceil((hi - lo) / c).astype(int) + 1
    ijk = np.stack(np.meshgrid(*[np.arange(v) for v in n], indexing="ij"), -1).reshape(-1, 3)
    near = np.abs(field(lo + ijk * c)) < c * 1.6
    m = n * 4
    grid = np.full(m, voxel * 3, np.float32)
    coarse = np.where(near, 0, 1).reshape(n)
    val = field(lo + ijk * c).reshape(n)
    grid[:] = np.repeat(np.repeat(np.repeat(np.sign(val) * voxel * 3, 4, 0), 4, 1), 4, 2)
    off = np.stack(np.meshgrid(*[np.arange(-2, 2)] * 3, indexing="ij"), -1).reshape(-1, 3)
    fine = (ijk[near][:, None] * 4 + off[None]).reshape(-1, 3)
    fine = fine[((fine >= 0) & (fine < m)).all(1)]
    # blocks are centred on the coarse samples
    grid = np.roll(grid, (-2, -2, -2), (0, 1, 2))
    vals = np.concatenate([field(lo + part * voxel) for part in np.array_split(fine, max(1, len(fine) // 400000))])
    grid[fine[:, 0], fine[:, 1], fine[:, 2]] = np.clip(vals, -voxel * 3, voxel * 3)
    g = openvdb.FloatGrid(voxel * 3)
    g.copyFromArray(grid)
    v, t, q = g.convertToPolygons(0.0, 0.0)
    tri = np.concatenate([t, q[:, [0, 1, 2]], q[:, [0, 2, 3]]]) if len(t) else np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    return lo + v * voxel, tri


def gradient(field, x, eps=0.06):
    g = np.stack([field(x + e) - field(x - e) for e in np.eye(3) * eps], 1)
    return g / (2 * eps)


def to_hand(r, o, pts):
    return (np.asarray(pts, float) - o) @ r


def pressed(flesh, r, o, other=None, plane=None, gap=0.03):
    """The flesh, flattened against the other hand (halfway between both surfaces) and against a floor plane in T space."""
    def f(x):
        x = np.asarray(x, float)
        d = flesh(x)
        if other is not None:
            world = x @ r.T + o
            d = smax(d, (d - other(world)) * 0.5 + gap, 0.10)
        if plane is not None:
            d = smax(d, plane - (x @ r.T + o)[:, 2], 0.5)
        return d
    return f


# =====================================================================================================================
# 4. Peg grip and open hand
# =====================================================================================================================

MIRROR = np.diag((1.0, -1.0, 1.0))
PEG = np.array((-25.0, 26.0, 58.0))                # T space, on A's left
PEG_R, PEG_H = 2.0, 15.0                           # with its tape
SHOULDER_R = np.array((-51.35, -16.98, 78.43))     # mean joints of the body in the clip, T space (see [CLIP] lines)
SHOULDER_L = np.array((-64.37, 23.61, 82.21))
UPPER_L = 26.0


def solve_peg(steps=500):
    """Right hand on the mirrored peg; returned in the mirrored space."""
    peg = MIRROR @ PEG
    shoulder = MIRROR @ SHOULDER_L
    rot0 = basis((0.89, 0.45, 0.0), (-0.45, 0.89, 0.0))
    at0 = peg + np.array((0, 0, 8.1)) - rot0 @ np.array((7.6 * HAND, 0.0, PEG_R + 1.9 * HAND))
    p = np.zeros(NP)
    p[6:10] = np.radians((62, 64, 66, 68)); p[10:14] = np.radians((88, 88, 86, 84)); p[14:18] = np.radians((1, 0, -1, -2))
    p[18:23] = np.radians((38, 62, 5, 38, 38))
    rest = p.copy()
    scale = np.concatenate([np.full(3, 1.0), np.full(3, 0.2), np.full(4, 0.4), np.full(4, 0.4), np.full(4, 0.08), np.full(3, 0.4), np.full(2, 0.4)])
    pa, pb = peg[None, None] - [0, 0, 3], peg[None, None] + [0, 0, PEG_H + 4]
    grip = [N_PALM + i * 3 + k for i in range(4) for k in (0, 1, 2)]
    mid = [N_PALM + 1, N_PALM + 4]

    def cost(q, report=False):
        r, o = place(q, rot0, at0)
        a, b, ra, rb = hand_caps(q)
        sc = self_cost(a, b, ra, rb)
        pts = a[:, :, None] + (b - a)[:, :, None] * SAMPLES[None, None, :, None]
        rad = ra[:, None] + (rb - ra)[:, None] * SAMPLES
        W = np.einsum("bij,bnsj->bnsi", r, pts) + o[:, None, None]
        n = len(q)
        g = point_caps(W.reshape(n, -1, 3), np.broadcast_to(pa, (n, 1, 3)), np.broadcast_to(pb, (n, 1, 3)), np.array([PEG_R]), np.array([PEG_R])).reshape(n, -1, len(SAMPLES)) - rad[None]
        near = g.min(2)
        # the thumb lies over the index and middle finger
        tip = pts[:, N_PALM + 14].reshape(n, -1, 3)
        tg = (point_caps(tip, a[:, mid], b[:, mid], ra[mid], rb[mid]) - rad[N_PALM + 14][None, :, None]).min(2)
        low = (W[..., 2] - rad[None]).min((1, 2))
        pr = (q - rest) / scale
        c = 6 * relu2(-g - 0.25).sum((1, 2)) + relu2(near[:, grip] + 0.15).sum(1) + relu2(near[:, [0, 1, 2, 5]] + 0.2).sum(1) + 4 * sc
        c += 2 * relu2(tg.min(1) + 0.15) + 1.0 * relu2(tg[:, -1] + 0.1) + 2 * relu2(58.5 - low) + 0.3 * (pr[:, 3:] ** 2).sum(1)
        if report:
            print(f"[PEG] gaps fingers {near[0, grip].round(2)} palm {near[0, [0, 1, 2, 5]].round(2)} thumb on fingers {tg[0].round(2)} lowest {low[0]:.1f}")
        return c

    best, p = descend(cost, p, scale, steps, 0.03)
    cost(p[None], True)
    r, o = place(p[None], rot0, at0)
    r, o = r[0], o[0]
    # elbow: two bones from the body's left shoulder, bent out and down
    to = o - shoulder
    dist = float(np.linalg.norm(to)); line = to / dist
    along = (UPPER_L ** 2 - FOREARM ** 2 + dist ** 2) / (2 * dist)
    pole = np.array((-0.35, -0.8, -0.55)); pole = unit(pole - line * (pole @ line))
    elbow = shoulder + line * along + pole * math.sqrt(max(UPPER_L ** 2 - along ** 2, 0.0))
    print(f"[PEG] cost {best:.2f}, wrist bend {math.degrees(math.acos(unit(o - elbow) @ r[:, 0])):.0f} deg")
    return p, r, o, elbow, shoulder


def open_pose(clasp):
    p = clasp.copy()
    p[6:10] = np.radians((10, 13, 17, 22)); p[10:14] = np.radians((14, 18, 22, 26)); p[14:18] = np.radians((10, 2, -6, -15))
    p[18:23] = np.radians((50, 30, 40, 6, 14))
    return p


# =====================================================================================================================
# 5. Meshes
# =====================================================================================================================

# a clean light-to-dark skin gradient inside T_SK_Prisoner_V3 (pixels, origin bottom left), flat in the normal map
RAMP_A, RAMP_B = np.array((1927.0, 1346.0)), np.array((1838.0, 1255.0))
TEX = 2048.0
SKIN_TONE = 0.15
VOXEL = 0.15
SKIN_TRIS = 6300


def ramp_uv(v, wobble):
    d = RAMP_B - RAMP_A
    perp = np.array((-d[1], d[0])) / np.linalg.norm(d)
    return (RAMP_A + np.clip(v, 0, 1)[:, None] * d + perp * np.clip(wobble, -3, 3)[:, None] + 0.5) / TEX


def biggest_part(v, tri):
    """Drop stray islands."""
    parent = np.arange(len(v))
    while True:
        lo = parent[tri].min(1)
        new = parent.copy()
        for k in range(3):
            np.minimum.at(new, tri[:, k], lo)
        new = new[new]
        if (new == parent).all():
            break
        parent = new
    keep = np.bincount(parent[tri[:, 0]]).argmax()
    tri = tri[parent[tri[:, 0]] == keep]
    used = np.unique(tri)
    back = np.full(len(v), -1); back[used] = np.arange(len(used))
    return v[used], back[tri]


def skin_mesh(flesh, field, touch=None):
    """Sculpted skin in the hand frame: vertices, triangles, normals, tone (0 light .. 1 dark), openness (1 free .. 0 hidden), warmth."""
    end = flesh.shoulder if flesh.bare else flesh.elbow + unit(flesh.shoulder - flesh.elbow) * 14
    lo = np.minimum(np.minimum(flesh.elbow, end), (-5, 0, 0)) - 8
    hi = np.maximum(np.maximum(flesh.elbow, end), (16, 8, 7)) + (9 if flesh.bare else 7)
    lo, hi = np.minimum(lo, (-5, -9, -6)), np.maximum(hi, (22, 13, 13))
    v, tri = biggest_part(*surface(field, lo, hi, VOXEL))
    # shrink the arm while decimating, so the triangles go to the hand
    fs = np.linspace(-70, 40, 4000); ss = 0.42 + 0.58 * step(fs, -22.0, -2.0)
    fw = np.concatenate([[0.0], np.cumsum((ss[1:] + ss[:-1]) * 0.5 * np.diff(fs))])
    v = np.concatenate([np.interp(v[:, :1], fs, fw), v[:, 1:] * np.interp(v[:, :1], fs, ss)], 1)
    me = bpy.data.meshes.new("skin"); me.from_pydata(v.tolist(), [], tri.tolist()); me.update()
    ob = bpy.data.objects.new("skin", me); bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("d", "DECIMATE"); m.ratio = (SKIN_TRIS + 1100 * flesh.bare) / len(tri)
    out = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    v = np.array([q.co for q in out.vertices], float)
    v[:, 0] = np.interp(v[:, 0], fw, fs)
    v[:, 1:] /= np.interp(v[:, :1], fs, ss)
    tri = np.array([q.vertices for q in out.polygons if len(q.vertices) == 3])
    bpy.data.objects.remove(ob)
    for _ in range(3):  # back onto the exact surface
        g = gradient(field, v)
        v = v - (field(v) / np.maximum((g * g).sum(1), 0.25))[:, None] * g * 0.9
    n = unit(gradient(field, v, 0.13))
    a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
    if (np.cross(b - a, c - a) * n[tri].sum(1)).sum() < 0:
        tri = tri[:, ::-1]
    solid = field if touch is None else (lambda x: np.minimum(field(x), touch(x)))
    occ = np.zeros(len(v))
    for h, k in ((0.35, 0.40), (0.8, 0.30), (1.6, 0.30)):
        occ += k * np.clip((h - solid(v + n * h)) / h, 0, 1)
    ring = np.concatenate([tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]]); ring = np.concatenate([ring, ring[:, ::-1]])
    many = np.maximum(np.bincount(ring[:, 0], minlength=len(v)), 1)
    soft = lambda q: 0.5 * q + 0.5 * np.bincount(ring[:, 0], q[ring[:, 1]], minlength=len(v)) / many  # noqa: E731
    occ = soft(soft(occ))
    warm = np.zeros(len(v))
    near = lambda c, r: np.exp(-((v - c) ** 2).sum(1) / (r * r))  # noqa: E731
    for i in range(4):
        warm = np.maximum(warm, 0.8 * near(flesh.fj[i, 0] + np.array((0, 0, -1.4)), 1.5))
        warm = np.maximum(warm, 0.7 * near(flesh.fj[i, 1] - flesh.palmward(i, 1) * 1.2, 1.2))
        warm = np.maximum(warm, 0.8 * near(flesh.fj[i, 3], 1.5))
    warm = np.maximum(warm, np.maximum(0.8 * near(flesh.tj[3], 1.6), 0.6 * near(flesh.tj[2] - flesh.thumb_pal1 * 1.3, 1.3)))
    warm = np.maximum(warm, 0.7 * near(flesh.elbow - flesh.ax * 4.0, 4.0))
    tone = SKIN_TONE + 0.30 * flesh.creases(v) * (v[:, 0] > -1) + 0.10 * warm + 0.75 * np.clip(occ - 0.06, 0, 1) ** 1.2
    hand = (v[tri][:, :, 0] > -1).all(1)
    print(f"[SKIN] {len(tri)} triangles, {hand.sum()} of them in the hand")
    return v, tri, n, np.clip(tone, 0, 1), 1 - np.clip(occ, 0, 1), warm


def nails(flesh, touch=None):
    """Nail plates laid on the flesh: (vertices, triangles, normals, shade) per nail."""
    out = []
    specs = [(flesh.fj[i, 2], flesh.fj[i, 3], -flesh.palmward(i, 2), FRAD[i, 3]) for i in range(4)]
    specs.append((flesh.tj[2], flesh.tj[3], -flesh.thumb_pal, TRAD[3]))
    for num, (j2, j3, up, r) in enumerate(specs):
        top = (j3 + up * (r + 0.15))[None]
        others = [flesh.finger(top, q)[0] for q in range(4) if q != num] + ([flesh.thumb(top)[0]] if num < 4 else [])
        if min(others) < 0.7 or (touch is not None and touch(top)[0] < 0.2):
            continue
        a = unit(j3 - j2); length = np.linalg.norm(j3 - j2)
        side = np.cross(a, up)
        half_l, half_w = 0.78 * r + 0.14 * length, 0.80 * r
        centre = j3 + a * (0.64 * r - half_l)
        ang = np.linspace(0, 2 * math.pi, 16, endpoint=False)
        rim = np.stack([np.sign(np.cos(ang)) * np.abs(np.cos(ang)) ** 0.75, np.sign(np.sin(ang)) * np.abs(np.sin(ang)) ** 0.75], 1)
        rings = [(0.0, 0.085), (0.55, 0.08), (0.90, 0.055), (1.0, -0.07)]
        pts, lift = [centre], [rings[0][1]]
        for k, h in rings[1:]:
            for c, s in rim:
                pts.append(centre + a * c * k * half_l + side * s * k * half_w); lift.append(h)
        x, lift = np.array(pts), np.array(lift)
        n = np.broadcast_to(up, x.shape)
        x = x + up * 2.2 * r
        for _ in range(40):  # drop onto the back of the finger
            x = x - np.clip(flesh(x), -0.3, 0.3)[:, None] * up * 0.8
        n = unit(gradient(flesh, x, 0.2) * 0.75 + up * 0.25)
        x = x + n * lift[:, None]
        m = len(rim)
        tri = [(0, 1 + k, 1 + (k + 1) % m) for k in range(m)]
        for q in range(2):
            for k in range(m):
                i0, i1 = 1 + q * m + k, 1 + q * m + (k + 1) % m
                tri += [(i0, i0 + m, i1 + m), (i0, i1 + m, i1)]
        tri = np.array(tri)
        b = x[tri]
        if (np.cross(b[:, 1] - b[:, 0], b[:, 2] - b[:, 0]) @ up).sum() < 0:
            tri = tri[:, ::-1]
        shade = np.concatenate([[0.0], np.zeros(m), np.full(m, 0.02), np.full(m, 0.70)])
        c = x - x.mean(0)
        shade[:1 + m] += 0.04 * step(-(c[:1 + m] @ a), -0.2, 0.6)
        out.append((x, tri, n, shade))
    return out


SLEEVE_AXIS = (0.1125, 1.052)  # y, z of the rest-pose arm's middle line (m)


def sleeve_mesh(elbow, shoulder):
    """The jumpsuit sleeve of the prisoner's right arm, slid up so the elbow is bare. T space (or its mirror), cm."""
    import bmesh
    arm = load_armature()
    src = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    bm = bmesh.new(); bm.from_mesh(src.data)
    uv = bm.loops.layers.uv.active
    ax = Vector((0, SLEEVE_AXIS[0], SLEEVE_AXIS[1]))

    def rad(c):
        return math.hypot(c.y - ax.y, c.z - ax.z)
    # clean cuts: across the arm just inside the cuff's rim, and slanted through shoulder seam and armpit
    for co, no in (((CUFF_CUT, 0, 0), (-1, 0, 0)), (SEAM_AT, SEAM_OUT)):
        bmesh.ops.bisect_plane(bm, geom=list(bm.verts) + list(bm.edges) + list(bm.faces), plane_co=co, plane_no=no,
                               clear_outer=no != SEAM_OUT, clear_inner=no == SEAM_OUT)
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    # keep the arm's own piece (largest x reach near the axis)
    seen, best = set(), []
    for v0 in bm.verts:
        if v0 in seen:
            continue
        part, stack = [], [v0]; seen.add(v0)
        while stack:
            v = stack.pop(); part.append(v)
            for e in v.link_edges:
                w = e.other_vert(v)
                if w not in seen:
                    seen.add(w); stack.append(w)
        inside = sum(1 for v in part if v.co.x < -0.25 and rad(v.co) < 0.13)
        if inside > len(best):
            best = part
        elif inside and not best:
            best = part
    best = set(best)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v not in best], context="VERTS")
    inner = {}
    edges = [e for e in bm.edges if e.is_boundary]

    def sweep(ring_edges, rings):
        """Continue a boundary with rings given by a function of the source vertex; colours run on from the boundary."""
        made = {}
        for e in ring_edges:
            l = e.link_loops[0]
            va, vb = l.vert, l.link_loop_next.vert
            ua, ub = l[uv].uv.copy(), l.link_loop_next[uv].uv.copy()
            pa, pb = va, vb
            for k, fn in enumerate(rings):
                qa, qb = (made.get((k, v)) or made.setdefault((k, v), bm.verts.new(fn(v.co))) for v in (va, vb))
                inner[qa] = inner[qb] = k + 1
                for tri3, uvs3 in (((pb, pa, qa), (ub, ua, ua)), ((pb, qa, qb), (ub, ua, ub))):
                    f = bm.faces.new(tri3)
                    for lo, u in zip(f.loops, uvs3):
                        lo[uv].uv = u
                pa, pb = qa, qb
        return [v for (k, _), v in made.items() if k == len(rings) - 1]

    def hem(dx, k):
        return lambda c: Vector((c.x + dx, ax.y + (c.y - ax.y) * k, ax.z + (c.z - ax.z) * k))
    cuff = [e for e in edges if e.verts[0].co.x < -0.40]
    sweep(cuff, [hem(-0.0055, 0.965), hem(-0.0055, 0.89), hem(0.004, 0.80), hem(0.030, 0.55)])
    seam = [e for e in edges if e.verts[0].co.x > -0.36]
    pts = [v.co.copy() for e in seam for v in e.verts]
    mid = sum(pts, Vector()) / len(pts)
    into = Vector(SEAM_OUT) * -1.0

    def dome(h, k):
        return lambda c: mid + (c - mid) * k + into * h
    last = sweep(seam, [dome(0.022, 0.94), dome(0.045, 0.74), dome(0.060, 0.38)])
    hub = bm.verts.new(mid + into * 0.064); inner[hub] = 4
    for e in [e for e in bm.edges if e.is_boundary and e.verts[0] in set(last) and e.verts[1] in set(last)]:
        l = e.link_loops[0]
        u0, u1 = l[uv].uv.copy(), l.link_loop_next[uv].uv.copy()
        f = bm.faces.new((l.link_loop_next.vert, l.vert, hub))
        for lo, u in zip(f.loops, (u1, u0, u0)):
            lo[uv].uv = u
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.verts.index_update(); bm.normal_update()
    dark = np.array([(0.15 if inner.get(v) == 4 and v.co.x < -0.3 else 0.6 if v in inner and v.co.x < -0.3 else 1.0) for v in bm.verts])
    # rest arm -> drawn upper arm. Rest up stays up.
    axis = unit(elbow - shoulder)
    up = unit(np.array((0, 0, 1.0)) - axis * axis[2])
    fwd = np.cross(axis, up)  # rest: axis -X, up +Z, front -Y:  (-X) x Z = +Y -> back
    co = np.array([v.co for v in bm.verts]); nn = np.array([v.normal for v in bm.verts])
    d = -(co[:, 0] + 0.1805) * 100
    length = float(np.linalg.norm(elbow - shoulder))
    end = length - 5.2
    along = np.interp(d, (-10, 0, 19.0, 28.6, 32), (-10, 0, end - 10.2, end, end + 3.5))
    fat = np.interp(d, (-4, 0, 8, 19, 28), (1.10, 1.10, 1.06, 0.97, 0.89))
    y, z = (co[:, 1] - ax.y) * 100 * fat, (co[:, 2] - ax.z) * 100 * fat
    out = shoulder + along[:, None] * axis + y[:, None] * fwd + z[:, None] * up
    nrm = unit(-nn[:, :1] * axis + nn[:, 1:2] * fwd + nn[:, 2:] * up)
    tri = np.array([[l.vert.index for l in f.loops] for f in bm.faces])
    uvs = np.array([[l[uv].uv[:] for l in f.loops] for f in bm.faces], float)
    bm.free()
    a, b, c = out[tri[:, 0]], out[tri[:, 1]], out[tri[:, 2]]
    if (np.cross(b - a, c - a) * nrm[tri].sum(1)).sum() < 0:
        tri, uvs = tri[:, ::-1], uvs[:, ::-1]
    return out, tri, nrm, uvs, dark


CUFF_CUT = -0.452
SEAM_AT, SEAM_OUT = (-0.168, 0.11, 1.16), tuple(Vector((-0.94, 0.0, 0.34)).normalized())  # plane through the top of the shoulder, leaning out to the armpit


def weights(x, shoulder, elbow, wrist, f_dir):
    """(n,3) weights for Arm, ForeArm, Hand."""
    up, fo = unit(shoulder - elbow), unit(wrist - elbow)
    across = unit(fo - up)
    e = step((x - elbow) @ across, -3.6, 3.6)
    h = step((x - wrist) @ f_dir, -4.5, 0.8) * step(np.linalg.norm(x - shoulder, axis=1), 12, 16)
    h = np.where(np.linalg.norm(x - wrist, axis=1) < 26, h, 0.0)
    return np.stack([(1 - e) * (1 - h), e * (1 - h), h], 1)


def build_arm(name, flesh, r, o, elbow, shoulder, field, touch=None, left=False):
    """Skin + nails + sleeve -> one skinned mesh in T space. Everything is built right-handed; `left` mirrors the result."""
    sv, st, sn, suv, dark = sleeve_mesh(elbow, shoulder)  # resets the scene, so it goes first
    v, t, n, tone, free, warm = skin_mesh(flesh, field, touch)
    # triangles buried in the sleeve are never seen
    up = unit(flesh.shoulder - flesh.elbow)
    far = (v - flesh.elbow) @ up
    off = np.linalg.norm(v - flesh.elbow - far[:, None] * up, axis=1)
    t = t[~((far[t] > 11.0) & (off[t] < 8.0)).all(1)]
    V, T, N, UV, COL = [v @ r.T + o], [t], [n @ r.T], [ramp_uv(tone, (v[:, 1] + v[:, 2]) * 0.5)[t]], [np.stack([np.ones_like(tone), free, warm], 1)]
    T[0], UV[0] = T[0][:, ::-1], UV[0][:, ::-1]  # the hand frame (F, T, P) is left-handed, so the winding turns over
    count = len(v)
    for x, nt, nn, shade in nails(flesh, touch if not left else None):
        nt = nt[:, ::-1]
        V.append(x @ r.T + o); T.append(nt + count); N.append(nn @ r.T); count += len(x)
        UV.append(ramp_uv(shade, np.linspace(-3, 3, len(x)))[nt])
        COL.append(np.stack([np.ones(len(x)), 1 - shade, np.full(len(x), 0.5)], 1))
    V.append(sv); T.append(st + count); N.append(sn); UV.append(suv)
    COL.append(np.stack([np.zeros(len(sv)), dark, np.zeros(len(sv))], 1))
    V, T, N, UV, COL = (np.concatenate(q) for q in (V, T, N, UV, COL))
    W = weights(V, shoulder, elbow, o, r[:, 0])
    joints = [shoulder, elbow, o, o + r[:, 0] * 10]
    if left:
        V, N, T, UV = V * (1, -1, 1), N * (1, -1, 1), T[:, ::-1], UV[:, ::-1]
        joints = [j * (1, -1, 1) for j in joints]
    used = np.unique(T); back = np.full(len(V), -1); back[used] = np.arange(len(used))
    V, N, COL, W, T = V[used], N[used], COL[used], W[used], back[T]
    me = bpy.data.meshes.new(name)
    me.from_pydata((V / 100).tolist(), [], T.tolist())
    layer = me.uv_layers.new(name="UVMap"); layer.data.foreach_set("uv", UV.reshape(-1))
    ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    ca.data.foreach_set("color_srgb", np.concatenate([COL, np.ones((len(COL), 1))], 1)[T.reshape(-1)].reshape(-1))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    me.normals_split_custom_set_from_vertices(N.tolist())
    me.update()
    for ob in list(bpy.context.scene.objects):
        bpy.data.objects.remove(ob)
    ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    me.materials.append(bpy.data.materials.get("M_SK_Prisoner_V3_Clean") or bpy.data.materials.new("M_SK_Prisoner_V3_Clean"))
    rig = bpy.data.objects.new("Armature", bpy.data.armatures.new("Armature")); bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    prev = None
    for bn, a, b in zip(("Arm", "ForeArm", "Hand"), joints, joints[1:]):
        eb = rig.data.edit_bones.new(bn); eb.head, eb.tail = Vector(a) / 100, Vector(b) / 100
        eb.align_roll(Vector((0, 0, 1))); eb.parent = prev; prev = eb
    bpy.ops.object.mode_set(mode="OBJECT")
    for k, bn in enumerate(("Arm", "ForeArm", "Hand")):
        g = ob.vertex_groups.new(name=bn)
        q = W[:, k].round(3)
        for val in np.unique(q[q > 0.004]):
            g.add(np.nonzero(q == val)[0].tolist(), float(val), "REPLACE")
    ob.parent = rig
    ob.modifiers.new("Armature", "ARMATURE").object = rig
    print(f"[ARM] {name}: {len(T)} triangles, {len(V)} vertices; unreal shoulder {unreal(joints[0])} elbow {unreal(joints[1])} wrist {unreal(joints[2])}")
    return rig, ob


OUT_DIR = next((a[4:] for a in sys.argv if a.startswith("out=")), RIG_DIR)                          # out=<folder>: for trying


def export_arm(rig, ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True); ob.select_set(True)
    bpy.context.view_layer.objects.active = rig
    path = os.path.join(OUT_DIR, name + ".fbx")
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, add_leaf_bones=False, bake_anim=False,
        mesh_smooth_type="FACE", colors_type="SRGB", axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL", path_mode="STRIP")
    print("[ARM_OK]", path)


def make_arms(which=("Clasp", "Open", "Grip"), done=None):
    """Builds the arms one after the other; `done(name, rig, ob)` is called while the scene holds that arm."""
    p, r, o = solve_clasp()
    el, sh, side = to_hand(r, o, ELBOW), to_hand(r, o, SHOULDER_R), (SHOULDER_R - ELBOW) @ r
    if "Clasp" in which:
        flesh = Flesh(p, el, sh, side)
        other = lambda w: flesh(to_hand(r, o, w @ SPIN))  # noqa: E731
        field = pressed(flesh, r, o, other, PAD_TOP)
        rig, ob = build_arm("SK_ArmW_Clasp", flesh, r, o, ELBOW, SHOULDER_R, field, lambda x: other(x @ r.T + o))
        done("SK_ArmW_Clasp", rig, ob)
    if "Open" in which:
        flesh = Flesh(open_pose(p), el, sh, side)
        rig, ob = build_arm("SK_ArmW_Open", flesh, r, o, ELBOW, SHOULDER_R, pressed(flesh, r, o, None, PAD_TOP))
        done("SK_ArmW_Open", rig, ob)
    if "Grip" in which:
        p, r, o, elbow, shoulder = solve_peg()
        flesh = Flesh(p, to_hand(r, o, elbow), to_hand(r, o, shoulder), (shoulder - elbow) @ r)
        peg = MIRROR @ PEG

        def rod(x):
            w = x @ r.T + o
            return np.hypot(w[:, 0] - peg[0], w[:, 1] - peg[1]) - PEG_R

        def field(x):
            x = np.asarray(x, float)
            return smax(flesh(x), -rod(x) + 0.01, 0.12)
        rig, ob = build_arm("SK_ArmW_Grip", flesh, r, o, elbow, shoulder, field, rod, left=True)
        done("SK_ArmW_Grip", rig, ob)


PAD_TOP = 60.45


# =====================================================================================================================
# 6. Preview from the exported files, and the checks
# =====================================================================================================================

def preview(folder, only):
    from mathutils.bvhtree import BVHTree
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    os.makedirs(folder, exist_ok=True)

    def mat(color=None):
        m = bpy.data.materials.new("m"); m.use_nodes = True; nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Roughness"].default_value = 0.62
        if color:
            b.inputs["Base Color"].default_value = (*color, 1)
            return m
        for tex, data in (("BaseColor", False), ("Normal", True)):
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(TEX_DIR, f"T_SK_Prisoner_V3_{tex}.png"))
            if data:
                t.image.colorspace_settings.name = "Non-Color"
                n = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t.outputs[0], n.inputs["Color"]); nt.links.new(n.outputs[0], b.inputs["Normal"])
            else:
                nt.links.new(t.outputs[0], b.inputs["Base Color"])
        return m
    skin = mat()
    half = Matrix.Rotation(math.pi, 4, "Z")
    groups = {}

    def freeze(ob, world):
        c = bpy.data.objects.new(ob.name + "_c", bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())))
        c.matrix_world = world; scene.collection.objects.link(c)
        c.data.materials.clear(); c.data.materials.append(skin)
        return c

    def load(name):
        before = set(scene.objects)
        bpy.ops.import_scene.fbx(filepath=os.path.join(OUT_DIR if name.startswith("SK_ArmW") else RIG_DIR, name + ".fbx"))
        new = [o for o in scene.objects if o not in before]
        return next((o for o in new if o.type == "MESH"), None), next(o for o in new if o.type == "ARMATURE")
    for name, key in (("SK_ArmW_Clasp", "clasp"), ("SK_ArmW_Open", "open"), ("SK_ArmW_Grip", "grip")):
        ob, rig = load(name)
        me = ob.data
        red = np.array([c.color_srgb[0] for c in me.color_attributes[0].data])
        size = [unreal(c) for c in (np.min([ob.matrix_world @ v.co for v in me.vertices], 0) * 100, np.max([ob.matrix_world @ v.co for v in me.vertices], 0) * 100)]
        print(f"[CHECK] {name}: {sum(len(q.vertices) - 2 for q in me.polygons)} triangles, bones "
              + ", ".join(f"{b.name} {unreal(rig.matrix_world @ b.head_local * 100)}" for b in rig.data.bones)
              + f", box {size}, red {red.min():.1f}..{red.max():.1f} on {100 * (red > 0.5).mean():.0f}% of corners, "
              + f"worst weight sum {min(sum(g.weight for g in v.groups) for v in me.vertices):.3f}, materials {len(me.materials)}")
        groups[key] = [freeze(ob, ob.matrix_world.copy()), freeze(ob, half @ ob.matrix_world)]
        ob.hide_render = True
        if key == "clasp":
            clasp, clasp_rig = ob, rig
    # how far one hand reaches into the other
    tris = [tuple(q.vertices) for q in clasp.data.polygons]
    pts = [clasp.matrix_world @ v.co for v in clasp.data.vertices]
    tree = BVHTree.FromPolygons([half @ v for v in pts], tris)
    deep, touch = [0.0], 0
    for v in pts:
        if abs(v.x) < 0.16 and v.z > 0.72:
            c, n, _, d = tree.find_nearest(v)
            if (v - c).dot(n) < 0 and d < 0.03:
                deep.append(d * 1000)
            touch += d < 0.003
    print(f"[CHECK] clasp: {len(deep) - 1} vertices inside the other hand, deepest {max(deep):.1f} mm, {touch} vertices within 3 mm of it")

    body, body_rig = load("SK_Prisoner_V3_Clean")
    _, src = load(CLIP)
    for pb in body_rig.pose.bones:
        for kind in ("COPY_ROTATION", "COPY_LOCATION"):
            if kind == "COPY_ROTATION" or pb.name.endswith("Hips"):
                c = pb.constraints.new(kind); c.target, c.subtarget = src, pb.name
        if pb.name.endswith(("RightArm", "LeftArm")):  # Unreal's HideBoneByName
            c = pb.constraints.new("LIMIT_SCALE")
            for a in "xyz":
                setattr(c, "use_max_" + a, True); setattr(c, "max_" + a, 0.0001)
    scene.frame_set(0); bpy.context.view_layer.update()
    place_a = TO_TABLE @ body.matrix_world
    groups["body"] = [freeze(body, place_a), freeze(body, half @ place_a)]
    sheets = {"clip": []}
    for f in (0, 22, 45, 68):
        scene.frame_set(f); sheets["clip"].append(freeze(body, place_a))
    body.hide_render = True

    def rod(r, z0, z1, x=0.0, y=0.0, color=(0.42, 0.28, 0.16)):
        bpy.ops.mesh.primitive_cylinder_add(radius=r / 100, depth=(z1 - z0) / 100, location=(x / 100, y / 100, (z0 + z1) / 200), vertices=64)
        bpy.context.object.data.materials.append(mat(color))
        groups.setdefault("table", []).append(bpy.context.object)
    rod(40, 54, 58); rod(13, 5, 54); rod(40, 0, 5)
    for s in (-1, 1):
        rod(17, 0, 32, 50 * s); rod(1.7, 58, 73, 25 * s, -26 * s, (0.3, 0.3, 0.32)); rod(2.0, 60, 72, 25 * s, -26 * s, (0.06, 0.06, 0.06))
        rod(6.5, 58, 60.5, 27 * s, 5 * s, (0.08, 0.08, 0.09))

    def tilted(deg, pivot_z):
        """Both arms with the hands turned about the X axis line at pivot_z, elbows and shoulders kept."""
        made, low = [], 1e9
        for side, sg in ((0, 1), (1, -1)):
            turn_x = Matrix.Rotation(math.radians(-deg * sg), 3, "X")
            pv = Vector((0, 0, pivot_z / 100))
            b = clasp_rig.data.bones
            s0, e0, w0 = (b[n].head_local.copy() for n in ("Arm", "ForeArm", "Hand"))
            w1 = pv + turn_x @ (w0 - pv)
            aim = (turn_x @ (w0 - e0)).rotation_difference(w1 - e0).to_matrix() @ turn_x
            k = (w1 - e0).length / (w0 - e0).length
            axis = (e0 - s0).normalized()
            n0, n1 = axis.cross(w0 - e0), axis.cross(w1 - e0)
            roll = math.atan2(n0.cross(n1).dot(axis), n0.dot(n1))
            d = (w1 - e0).normalized()
            grow = Matrix([[(i == j) + (k - 1) * d[i] * d[j] for j in range(3)] for i in range(3)])
            about = lambda p0, m, p1: Matrix.Translation(p1) @ m.to_4x4() @ Matrix.Translation(-p0)  # noqa: E731
            for n, m in (("Arm", about(s0, Matrix.Rotation(roll, 3, axis), s0)), ("ForeArm", about(e0, grow @ aim, e0)), ("Hand", about(w0, turn_x, w1))):
                clasp_rig.pose.bones[n].matrix = m @ b[n].matrix_local
                bpy.context.view_layer.update()
            c = freeze(clasp, (half if side else Matrix()) @ clasp.matrix_world)
            made.append(c)
            z = min(((c.matrix_world @ v.co) for v in c.data.vertices if (c.matrix_world @ v.co).y > 0.12), key=lambda p: p.z, default=Vector()).z
            low = min(low, z)
            print(f"[TILT] {deg} deg about z={pivot_z}: player {'AB'[side]} forearm stretched x{k:.2f}, upper arm rolled {math.degrees(roll):.0f} deg, lowest hand point z={z * 100:.1f}")
        for pb in clasp_rig.pose.bones:
            pb.matrix_basis = Matrix()
        bpy.context.view_layer.update()
        return made

    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            scene.render.engine = eng
            break
        except TypeError:
            pass
    scene.eevee.taa_render_samples = 48
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x, scene.render.resolution_y = 1000, 800
    scene.world = bpy.data.worlds.new("w"); scene.world.use_nodes = True
    bg = next(n for n in scene.world.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value, bg.inputs[1].default_value = (0.55, 0.62, 0.72, 1), 0.6
    for rot, energy, color in (((40, 20, 30), 3.0, (1, 0.95, 0.85)), ((60, 0, 200), 0.9, (0.75, 0.82, 1))):
        l = bpy.data.lights.new("s", "SUN"); l.energy, l.color, l.angle = energy, color, 0.05
        o = bpy.data.objects.new("s", l); o.rotation_euler = [math.radians(a) for a in rot]; scene.collection.objects.link(o)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); cam.data.clip_start = 0.01
    scene.collection.objects.link(cam); scene.camera = cam

    def shot(show, eye, at, fov, up=(0, 0, 1)):
        for obs in list(groups.values()) + [sheets["clip"]]:
            for o in obs:
                o.hide_render = True
        for g in show:
            for o in ([g] if not isinstance(g, str) else groups[g[:-1]][int(g[-1]):int(g[-1]) + 1] if g[-1] in "01" else groups[g]):
                o.hide_render = False
        eye, at = Vector(eye), Vector(at)
        z = (eye - at).normalized(); x = Vector(up).cross(z).normalized()
        cam.location, cam.data.angle = eye, math.radians(fov)
        cam.rotation_euler = Matrix((x, z.cross(x), z)).transposed().to_euler()
        scene.render.filepath = os.path.join(folder, "_tile.png")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(scene.render.filepath, check_existing=False)
        a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)
        bpy.data.images.remove(im)
        return a

    def sheet(name, tiles, cols=2):
        if only and name not in only:
            return
        ims = [shot(*t) for t in tiles]
        a = np.concatenate([np.concatenate(ims[k:k + cols], 1) for k in range(0, len(ims), cols)][::-1], 0)
        o = bpy.data.images.new("o", a.shape[1], a.shape[0], alpha=True); o.pixels = a.ravel()
        o.filepath_raw, o.file_format = os.path.join(folder, f"arms_{name}.png"), "PNG"; o.save()
        print("[SHEET]", o.filepath_raw)
    c = Vector((0, 0, 0.865)); see = ("clasp", "grip", "body", "table"); eye_a = (-0.62, 0, 1.18)
    sheet("clasp", [(("clasp",), c + Vector((0, -0.62, 0.05)), c, 28), (("clasp",), c + Vector((0, 0.62, 0.05)), c, 28),
                    (("clasp",), c + Vector((0, 0.001, 0.62)), c, 28, (0, 1, 0)), (("clasp",), eye_a, c, 26),
                    (("clasp",), c + Vector((-0.42, -0.42, 0.22)), c, 28), (("clasp0",), c + Vector((0.28, 0.48, 0.28)), c, 28)])
    sheet("scene", [(see, (0, -2.3, 1.25), (0, 0, 0.8), 36), (see, (-0.9, -1.6, 1.5), (-0.1, 0, 0.8), 36),
                    (see, (-1.3, 1.5, 1.2), (-0.2, 0, 0.8), 36), (("clasp", "grip", "table", "body1"), eye_a, (0.1, 0, 0.8), 85)])
    sheet("open", [(("open0", "table"), (0.75, 0.35, 1.0), (-0.02, 0, 0.85), 30), (("open0", "table"), (-0.2, -0.95, 1.0), (-0.1, 0, 0.8), 34),
                   (("open0", "grip0", "table"), eye_a, (0, 0, 0.8), 60), (("open0", "grip0", "body0", "table"), (0.6, -1.5, 1.2), (-0.3, 0, 0.8), 36)])
    sheet("grip", [(("grip0", "table"), (0.25, -0.1, 1.0), (-0.27, 0.27, 0.66), 28), (("grip0", "table"), eye_a, (-0.25, 0.26, 0.62), 40),
                   (("grip0", "table"), (-0.35, 0.95, 0.95), (-0.35, 0.28, 0.68), 30), (("grip0", "clasp", "body0", "table"), (0.1, 1.2, 1.2), (-0.4, 0.2, 0.75), 36)])
    if not only or "pin" in only:
        tiles = []
        for deg, pz in ((60, 60.5), (78, 60.5), (90, ELBOW[2])):
            groups[f"pin{deg}_"] = tilted(deg, pz)
            g = (f"pin{deg}_", "table")
            tiles += [(g, eye_a, (0, 0.12, 0.68), 60), (g, (0.1, 1.15, 1.1), (0, 0.1, 0.68), 34), (g, (-0.45, 0.8, 0.8), (0, 0.18, 0.65), 32)]
        sheet("pin", tiles, 3)
    sheet("clip", [((o, "table"), (0.9, -1.9, 1.3), (-0.45, 0, 0.8), 36) for o in sheets["clip"]], 4)
    tile = os.path.join(folder, "_tile.png")
    if os.path.exists(tile):
        os.remove(tile)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if args[:1] == ["preview"]:
        preview(args[1], [a for a in args[2:] if not a.startswith("out=")])
        sys.exit()
    if not args or "clip" in args:
        build_clip()
    if not args or "arms" in args:                                                                  # [arms out=<folder>]
        make_arms(done=lambda n, rig, ob: export_arm(rig, ob, n))
