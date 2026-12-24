"""G-126: the prisoners' smoking clips, on the 65-bone V3 skeleton with the fingers of hand_g55.py (its poses smoke, lighter, packHold).

Anim_Prisoner_V3_Smoke_Hold     3 s loop, only the right arm counts (from RightShoulder down): the cigarette low in front of the hip
Anim_Prisoner_V3_Smoke_Draw     2 s loop, only the right arm counts: the filter between the lips
Anim_Prisoner_V3_Smoke_TakeOut  1.0 s, upper body: the left hand holds the pack before the chest, the right one pulls one out; ends as Smoke_Hold at 0
Anim_Prisoner_V3_Smoke_Light    1.5 s, upper body, from Smoke_Hold at 0 and back to it: the lighter in the left hand
Anim_Prisoner_V3_Smoke_Blow     1.2 s, upper body, from Smoke_Draw at 0 to Smoke_Hold at 0
Anim_Prisoner_V3_Smoke_Cough    1.4 s, upper body, from Smoke_Draw at 0 to Smoke_Hold at 0
Anim_Prisoner_V3_Smoke_Flick    0.7 s, upper body, from Smoke_Hold at 0 to his arms as they hang in Idle

Zargana's mouth is 6 cm lower than Koca's on the same bones: Draw, Light, Blow and Cough exist a second time with _Zargana behind the name.
The spine and the head of every clip start and end as Idle holds them on average, so nothing jumps when a clip comes in over Idle.

Run:     blender -b --factory-startup -P Tools/Blender/build_smoking_anims_g126.py [-- only=Smoke_Hold,Smoke_Draw]
Preview: ... -- out=<folder> [sheet=ilk,moments,near]     (poses straight from here, nothing is written)
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
base.SK_FBX = os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "G50", "SK_Prisoner_G50_1.fbx")  # his arms are longer than V3's
import build_reaction_anims as rx  # noqa: E402
import hand_g55 as H  # noqa: E402
import refresh_clips_g55 as R  # noqa: E402

O, TAU, CX, PRE = R.O, 2 * math.pi, .0325, base.PRE
rx.PREVIEW = None
bone, lean, smooth = base.bone, base.lean, rx.smooth
RIGGED = os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "Rigged")

# the props, metres (build_smoking_g126.py): where each sits in the frame of its pose (H.HOLDS: up = axis, front = out)
CIG_L, CIG_R, CIG_GRIP = .112, .0057, .030                                                         # the fingers close 3 cm above the filter's end
PACK_H = .114                                                                                      # PackHold holds it at the middle of its bottom
WICK = Vector((0, .003, .0465))                                                                    # where the flame stands on the lighter
# between the lips of each body on the bones at rest: how far in the filter's end goes, x to his left, -y in front of him
MOUTH = {"Koca": Vector((CX - .004, -.1760, 1.3560)), "Zargana": Vector((CX - .004, -.1680, 1.2950))}
# how the cigarette and the fingers point then, on the head at rest: Koca's hand has to stay out of his beard, so it comes from further in front
AT_MOUTH = {"Koca": (Vector((.52, -.85, -.06)), Vector((.74, .46, .42))), "Zargana": (Vector((.10, -1.0, -.10)), Vector((.82, .10, .56)))}

T = "smoke"
R.CLIPS.update({
    "Smoke_Hold": (T, "relaxed", .8, 1), "Smoke_Draw": (T, "relaxed", .35, 1),
    "Smoke_TakeOut": ([(0, "relaxed"), (.25, "open*.35+smoke"), (.42, T), (1, T)], [(0, "relaxed"), (.14, "packHold"), (.80, "packHold"), (1, "relaxed")], 0, 1),
    "Smoke_Light": (T, [(0, "relaxed"), (.13, "lighter"), (.86, "lighter"), (1, "relaxed")], 0, 1),
    "Smoke_Blow": (T, "relaxed", .6, 1),
    "Smoke_Cough": (T, [(0, "relaxed"), (.12, "fist"), (.80, "fist"), (1, "relaxed")], 0, 1),
    "Smoke_Flick": ([(0, T), (.18, T), (.36, "pinch*.45+smoke"), (.42, "pinch*.45+smoke"), (.52, "open*.8+point"), (.68, "open*.4+relaxed"), (1, "relaxed")], "relaxed", 0, 1),
})
RIGHT = "Right"


def frame2(a, b):
    """Columns: a, b made square to it, and the third"""
    a = Vector(a).normalized()
    b = Vector(b)
    b = (b - a * b.dot(a)).normalized()
    return Matrix((a, b, a.cross(b))).transposed()


def hand_to(arm, side, pose, at, up, front, elbow, along=0.0):
    """The hand with that finger pose so that what it holds stands at `at` (the point `along` metres up its axis from the middle of the hold),
    its up along `up`, its front as much as possible along `front`"""
    c, a, o = H.hold(pose)
    sd = SIDES[side]
    B = Matrix([[float(v) for v in r] for r in sd.B])
    D = frame2(up, front) @ frame2(B @ Vector(a), B @ Vector(o)).transposed()                      # rest hand -> this hand, both in the world
    wrist = Vector(at) - D @ (B @ Vector(c * sd.k + a * along))
    pb = bone(arm, side + "Hand")
    rest = (bone(arm, side + "HandMiddle1").bone.head_local - pb.bone.head_local).normalized()
    base.solve_limb(arm, side + "Arm", side + "ForeArm", side + "Hand", wrist, Vector(elbow), base.FWD)
    base.pose_hand(arm, side, D @ rest, D @ Vector((0, 0, -1)))
    return (pb.head - wrist).length


def on_head(arm, p):
    pb = bone(arm, "Head")
    return pb.matrix @ pb.bone.matrix_local.inverted() @ p


def way_on_head(arm, v):
    pb = bone(arm, "Head")
    return (pb.matrix.to_3x3().normalized() @ pb.bone.matrix_local.to_3x3().normalized().transposed()) @ Vector(v)


# ---- the ways the right hand holds the cigarette: (where its hold is, from the filter to the tip, fingers, elbow)
def held(arm, breath=0.0):
    return Vector((CX - .245, -.325, .775 + .0035 * breath)), Vector((-.42, -.52, .74)), Vector((.42, -.86, -.28)), Vector((-.62, .55, -.55))


def drawn(arm, who):
    axis, fingers = (way_on_head(arm, v.normalized()) for v in AT_MOUTH[who])
    return on_head(arm, MOUTH[who]) + axis * CIG_GRIP, axis, fingers, Vector((-.70, .10, -.72))


def between(a, b, k, bulge=(0, 0, 0)):
    """From one way to the other: the directions turn, the place goes in a bow"""
    p = a[0].lerp(b[0], k) + Vector(bulge) * 4 * k * (1 - k)
    q = [x.normalized().slerp(y.normalized(), k) if 0 < k < 1 else (x if k <= 0 else y) for x, y in zip(a[1:], b[1:])]
    return (p, *q)


def right(arm, way):
    miss = hand_to(arm, RIGHT, "smoke", way[0], way[1], way[2], way[3])
    if miss > .004:
        print("[REACH] right hand %.1f cm short" % (miss * 100))


def keyed(keys, f):
    """keys: (frame, tuple of numbers); smooth in between"""
    i = max(j for j, k in enumerate(keys) if k[0] <= f)
    if i == len(keys) - 1:
        return np.array(keys[-1][1], float)
    (f0, a), (f1, b) = keys[i], keys[i + 1]
    return np.array(a, float) + (np.array(b, float) - np.array(a, float)) * smooth((f - f0) / (f1 - f0))


def hump(f, a, b, c, d):
    return smooth(min(max((f - a) / (b - a), 0), 1)) * smooth(min(max((d - f) / (d - c), 0), 1))


def stand(arm):
    rx.apply_pose(arm, START)


def blend_arm(arm, side, k):
    """k = 1: that arm as Idle has it, 0: as it is posed"""
    if k <= 0:
        return
    for pb in arm.pose.bones:
        if pb.name.startswith(PRE + side) and not any(x in pb.name for x in ("Leg", "Foot", "Toe")):
            q, loc = START[pb.name]
            pb.matrix_basis = (Matrix.Translation(pb.matrix_basis.to_translation().lerp(loc, k)) @ pb.matrix_basis.to_quaternion().slerp(q, k).to_matrix().to_4x4())
    bpy.context.view_layer.update()


# ---- the clips
def hold_pose(arm, f, who=None):
    stand(arm)
    right(arm, held(arm, math.sin(TAU * f / HOLD)))


def draw_pose(arm, f, who):
    stand(arm)
    right(arm, drawn(arm, who))


PACK_UP, PACK_FRONT = Vector((-.10, .50, .86)), Vector((.28, .84, -.45))


def takeout_pose(arm, f, who=None):
    pack = hump(f, 0, 8, 21, 30)
    look = hump(f, 1, 8, 15, 27)
    stand(arm)
    lean(arm, "Spine2", 3.0 * look)
    lean(arm, "Head", 11.0 * look, 4.0 * look)
    # the pack
    tug = math.exp(-((f - 14.5) / 1.6) ** 2)
    mid = Vector((CX + .015, -.375, 1.035)) - PACK_UP.normalized() * .010 * tug
    hand_to(arm, "Left", "packHold", mid, PACK_UP, PACK_FRONT, Vector((.85, .25, -.75)), PACK_H / 2)
    blend_arm(arm, "Left", 1 - pack)
    # the cigarette: its tip still in the pack, then out along the pack's own up, then down to the hip
    up = PACK_UP.normalized()
    top = mid + up * (.137 - PACK_H / 2) + frame2(up, PACK_FRONT) @ Vector((0, .0086, 0))                 # one that stands out; the gap in the front row
    grab = (top - up * CIG_GRIP, -up, Vector((.86, -.42, .10)), Vector((-.85, .20, -.45)))
    out = (grab[0] + up * .100 + Vector((-.030, .0, .0)), Vector((-.12, -.75, -.60)), Vector((.80, -.50, .22)), Vector((-.85, .20, -.45)))
    way = between(grab, out, smooth(min(max((f - 13) / 6, 0), 1)))
    if f > 19:
        way = between(out, held(arm), smooth((f - 19) / 11), (-.030, -.030, 0))
    right(arm, way)
    blend_arm(arm, RIGHT, 1 - smooth(min(f / 10, 1)))


FLAME = (13.5, 34.5)                                                                               # 0.45 .. 1.15 s


def lighter_at(arm, who, f):
    """Its place while the flame licks at the tip: (hold, up, front)"""
    way = drawn(arm, who)
    tip = way[0] + way[1] * (CIG_L - CIG_GRIP)
    up = Vector((-.10, .10, 1)).normalized()
    front = Vector((-.62, .78, 0))
    M = frame2(front, up)                                                                          # x front, z up of the lighter
    M = Matrix((M.col[0], -M.col[2], M.col[1])).transposed()
    lick = .0015 * math.sin(f * 1.1)
    return tip + way[1] * (-.004) - Vector((0, 0, .013 + lick)) - M @ WICK, up, front


def light_pose(arm, f, who):
    mouth = hump(f, 1, 11, 35, 45)
    bow = hump(f, 5, 13, 32, 43)
    stand(arm)
    lean(arm, "Spine2", 3.0 * bow)
    lean(arm, "Head", 10.0 * bow, 3.0 * bow)
    right(arm, between(held(arm), drawn(arm, who), mouth, (-.045, -.050, 0)))
    at, up, front = lighter_at(arm, who, f)
    near = hump(f, 3, 13, 35, 41)
    hand_to(arm, "Left", "lighter", at + Vector((.055, -.030, -.115)) * (1 - near), up, front, Vector((.85, .10, -.80)))
    blend_arm(arm, "Left", 1 - hump(f, 0, 8, 36, 45))


def blow_pose(arm, f, who):
    chin = hump(f, 2, 10, 24, 36)
    stand(arm)
    lean(arm, "Spine2", -4.0 * chin)
    lean(arm, "Head", -13.0 * chin, -3.0 * chin)
    down = smooth(min(max((f - 1) / 15, 0), 1))
    a = drawn(arm, who) if down < 1 else None
    if f == 0:
        stand(arm)
        a = drawn(arm, who)
    right(arm, between(a, held(arm), down, (-.060, -.060, 0)) if a else held(arm))


COUGHS = ((5, .8), (15, .9), (26, 1.3))                                                            # 0.17, 0.5 and 0.87 s


def cough_pose(arm, f, who):
    bent = hump(f, 0, 6, 29, 42)
    kick = sum(k * (math.exp(-((f - c) / 1.5) ** 2) - .45 * math.exp(-((f - c + 3.2) / 1.7) ** 2)) for c, k in COUGHS)  # a breath in, then out with it
    stand(arm)
    lean(arm, "Spine", 9.0 * bent + 4.0 * kick)
    lean(arm, "Spine1", 7.0 * bent + 3.0 * kick, 5.0 * bent)
    lean(arm, "Spine2", 5.0 * bent + 3.0 * kick, 5.0 * bent)
    lean(arm, "Head", 5.0 * bent + 7.0 * kick, 4.0 * bent)
    # the cigarette is held away from the fit
    away = held(arm)
    side = (Vector((CX - .335, -.330, .900 + .012 * kick)), Vector((-.62, -.40, .68)), Vector((.12, -.98, .05)), away[3])
    if f <= 7:
        stand_way = drawn(arm, who)
        way = between(stand_way, side, smooth(f / 7), (-.060, -.080, 0))
    else:
        way = between(side, away, smooth(min(max((f - 29) / 13, 0), 1)))
    right(arm, way)
    # the left fist before the mouth
    lips = on_head(arm, MOUTH[who]) + way_on_head(arm, (0, -1, 0)) * (.085 - .010 * kick)
    hand_to(arm, "Left", "fist", lips + Vector((.020, 0, -.018)), way_on_head(arm, (-.25, .45, .86)), way_on_head(arm, (-.35, .90, -.20)), Vector((.90, .05, -.62)))
    blend_arm(arm, "Left", 1 - hump(f, 0, 7, 31, 42))


LEAVES = 9


def flick_pose(arm, f, who=None):
    stand(arm)
    turn = keyed([(0, (0,)), (6, (4,)), (10, (-7,)), (14, (-5,)), (21, (0,))], f)[0]
    lean(arm, "Spine2", 2.0 * hump(f, 2, 9, 11, 21), turn)
    lean(arm, "Head", 5.0 * hump(f, 2, 8, 13, 21), -turn * .6)
    a = held(arm)
    back = (a[0] + Vector((.020, .055, .085)), Vector((-.30, -.20, .93)), Vector((.55, -.78, .05)), a[3])
    out = (a[0] + Vector((-.070, -.110, .060)), Vector((-.45, -.62, .55)), Vector((-.10, -.95, -.28)), a[3])
    if f <= 6:
        way = between(a, back, smooth(f / 6))
    elif f <= 10:
        way = between(back, out, ((f - 6) / 4) ** 1.4)
    else:
        way = out
    right(arm, way)
    blend_arm(arm, RIGHT, smooth(min(max((f - 11) / 10, 0), 1)))


HOLD, DRAW = 90, 60
CLIPS = {"Smoke_Hold": (HOLD, hold_pose), "Smoke_Draw": (DRAW, draw_pose), "Smoke_TakeOut": (30, takeout_pose), "Smoke_Light": (45, light_pose),
         "Smoke_Blow": (36, blow_pose), "Smoke_Cough": (42, cough_pose), "Smoke_Flick": (21, flick_pose)}
OWN = ("Smoke_Draw", "Smoke_Light", "Smoke_Blow", "Smoke_Cough")                                   # these touch the mouth: once for each body


def unscaled(arm):
    return [R.unscaled(arm.matrix_world @ pb.matrix) for pb in arm.pose.bones]


def idle_start(rig):
    """What Idle does with him on average, as a pose of the armature"""
    arm = rig.arm
    G = R.read_clip(os.path.join(RIGGED, "Anim_Prisoner_V3_Idle.fbx"), rig.names).mean(0)
    rx.reset(arm) if hasattr(rx, "reset") else base.reset(arm)
    mw = np.linalg.inv(np.array(arm.matrix_world, np.float64))
    for i, n in enumerate(rig.names):                                                              # parents come first
        m = mw @ G[i]
        u, _, v = np.linalg.svd(m[:3, :3])
        m[:3, :3] = u @ v
        arm.pose.bones[n].matrix = Matrix(m)
        bpy.context.view_layer.update()
    return base.snapshot(arm)


def make(rig, name, who):
    """(frames, bones, 4, 4) in the world, with the fingers"""
    last, pose = CLIPS[name]
    G = []
    for f in range(last + 1):
        pose(rig.arm, f, who)
        G.append(unscaled(rig.arm))
    G = np.array(G)
    rig.fingers(G, name)
    return G


def prop(rig, g, pose, side, along=0.0):
    """What the hand holds: 4x4 with x = its front, z = its up; along: its own origin above the middle of the hold"""
    c, a, o = H.hold(pose)
    sd = SIDES[side]
    D = g[rig.b(side + "Hand")] @ np.linalg.inv(rig.rest[rig.b(side + "Hand")])
    M = np.eye(4)
    z, x = D[:3, :3] @ (sd.B @ a), D[:3, :3] @ (sd.B @ o)
    M[:3, 0], M[:3, 1], M[:3, 2] = x, np.cross(z, x), z
    M[:3, 3] = (D @ np.append(sd.world(c) + np.array([CX, 0, 0]), 1))[:3] + z * along
    return M


def setup():
    global SIDES, START
    rig = R.Rig()
    SIDES = {"Left" if s.s > 0 else "Right": s for s in rig.sides}
    START = idle_start(rig)
    return rig


def build():
    rig = setup()
    for name in O["only"].split(",") if "only" in O else CLIPS:
        for who in ("Koca", "Zargana") if name in OWN else ("Koca",):
            rig.arm.animation_data_clear()
            G = make(rig, name, who)
            full = "Anim_Prisoner_V3_" + name + ("_Zargana" if who == "Zargana" else "")
            rig.write(G, full)
            print("[CLIP] %s %.2f s, ends %.3f cm apart" % (full, (len(G) - 1) / 30, np.abs(G[0, :, :3, 3] - G[-1, :, :3, 3]).max() * 100))


if __name__ == "__main__":
    if "out" in O:
        import preview_smoking_g126
        preview_smoking_g126.run(sys.modules[__name__], os.path.abspath(O["out"]))
    else:
        build()
