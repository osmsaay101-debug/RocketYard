"""G-55: every clip of the prisoner with the hands of hand_g55.py, living bodies in the stiff ones, and the new interaction clips.

Reads the clips as they were in commit SOURCE (so running it twice changes nothing twice), writes SourceArt/Art/Characters/Rigged.
  1 the fingers of every frame come from the pose curves in CLIPS, every finger a little later than the one before
  2 LIFE: small world-space motions on top (breathing, weight on one leg, a look round), feet stay where they were
  3 NEW: Reach, PickUp, Press, Pull, Give: what other players see when someone uses something (right hand, start and end in Idle)

  blender -b --factory-startup -P Tools/Blender/refresh_clips_g55.py -- [part=0/3] [only=Run,Walk]
"""
import math
import os
import subprocess
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
import build_reaction_anims as rx  # noqa: E402
import hand_g55 as H  # noqa: E402

O = dict(a.split("=", 1) for a in sys.argv[sys.argv.index("--") + 1:]) if "--" in sys.argv else {}
rx.PREVIEW = None
NEWER = {"Anim_Prisoner_V3_Sit_Rocket": "9c5dfbf0"}                                                 # G-53's own chairs (build_chair_anim_g53.py)
SOURCE, PRE, TAU, CX = "667b2c6", base.PRE, 2 * math.pi, .0325
SRC = os.path.join(base.ROOT, "Saved", "G55", "src")

# name: (right hand keys, left hand keys, finger motion in degrees, its cycles in the clip). key: (time 0..1, pose); "a*.7+b" mixes two poses
R_, LOOSE, FISTY = "relaxed", "fist*.22+relaxed", "fist*.72+relaxed"
CLIPS = {
    "Idle": (R_, R_, 3.5, 3), "Idle_Hold": ("grip", R_, 1.2, 1), "Idle_Flash": ("grip", R_, 1.2, 1),
    "Walk": (LOOSE, LOOSE, 4, 1), "Walk_Hold": ("grip", LOOSE, 1.5, 1), "Walk_Flash": ("grip", LOOSE, 1.5, 1),
    "Run": (FISTY, FISTY, 4, 1), "Run_Hold": ("grip", FISTY, 1.5, 1), "Run_Flash": ("grip", FISTY, 1.5, 1),
    "Jump": ([(0, LOOSE), (.35, "open*.7+relaxed"), (1, R_)],) * 2 + (0, 1),
    "Jump_Hold": ("grip", [(0, LOOSE), (.35, "open*.7+relaxed"), (1, R_)], 0, 1), "Jump_Flash": ("grip", [(0, LOOSE), (.35, "open*.7+relaxed"), (1, R_)], 0, 1),
    "FallLoop": ("open*.6+claw", "open*.6+claw", 7, 2), "Land": ([(0, "open"), (.35, "flat"), (.8, R_)],) * 2 + (0, 1),
    "Crouch_Idle": (R_, R_, 3, 1), "Crouch_Walk": (LOOSE, LOOSE, 3, 1),
    "Carry": ("cup", "cup", 1.5, 1), "Carry_Walk": ("cup", "cup", 1.5, 1),
    "Faint": ([(0, R_), (.5, LOOSE), (.8, "open*.5+relaxed"), (1, R_)],) * 2 + (0, 1), "Death": ([(0, "claw"), (.5, LOOSE), (1, R_)],) * 2 + (0, 1),
    "HitReact": ([(0, R_), (.25, "open"), (.55, "claw"), (1, R_)],) * 2 + (0, 1),
    "Tased_Fall": ([(0, "claw"), (.6, "claw"), (1, "claw*.5+relaxed")],) * 2 + (6, 8), "Tased_Loop": ("claw*.6+relaxed", "claw*.6+relaxed", 6, 7),
    "Tased_GetUp": ([(0, "claw*.5+relaxed"), (.25, "flat"), (.65, "flat"), (1, R_)],) * 2 + (0, 1),
    "Sit_Boat": ("flat*.45+relaxed", "flat*.45+relaxed", 2.5, 1), "Sit_Rocket": ("flat*.35+relaxed", "flat*.35+relaxed", 2.5, 1),
    "Sit_Toilet": ([(0, R_), (.4, R_), (.55, "fist*.85+relaxed"), (.8, "fist*.85+relaxed"), (.95, R_), (1, R_)],) * 2 + (2, 2),
    "Sit_ArmWrestle": ("grip", "cup", 1.5, 2), "ArmWrestle": ("grip", "flat*.5+relaxed", 1.5, 6), "Lie_Bed": (R_, "flat*.45+relaxed", 3, 1),
    "Swim": ("flat", "flat", 3, 1), "HandsUp": ("open", "open", 4, 2),
    "Dig": ("grip", "grip", 1, 1), "ToolSwing": ("grip", LOOSE, 1.5, 1),
    "Fish_Cast": ("grip", "grip", 1, 1), "Fish_Wait": ("grip", "grip*.6+relaxed", 3, 2), "Fish_Reel": ("grip", "pinch", 1.5, 2),
    "Lockpick": ("pinch", "pinch*.8+hook", 6, 3), "DiceThrow": ([(0, R_), (.12, "fist*.9+cup"), (.46, "fist*.9+cup"), (.58, "open"), (.72, "open"), (1, R_)], R_, 0, 1),
    "Shove": ([(0, R_), (.22, "claw"), (.42, "flat*.6+open"), (.65, "open"), (1, R_)],) * 2 + (0, 1), "Kick": (LOOSE, "open*.5+relaxed", 3, 1),
    "BallThrow": ([(0, "cup"), (.30, "cup"), (.48, "open"), (.7, "open*.4+relaxed"), (1, R_)],) * 2 + (0, 1),
    "Reach": ([(0, R_), (.28, "claw"), (.40, "claw"), (.52, "fist*.8+claw"), (.80, "fist*.6+relaxed"), (1, R_)], R_, 0, 1),
    "PickUp": ([(0, R_), (.35, "claw"), (.45, "claw"), (.55, "fist*.8+claw"), (.85, "fist*.6+relaxed"), (1, R_)], R_, 0, 1),
    "Press": ([(0, R_), (.35, "press"), (.65, "press"), (1, R_)], R_, 0, 1),
    "Pull": ([(0, R_), (.25, "hook*.4+open"), (.36, "hook"), (.68, "hook"), (1, R_)], R_, 0, 1),
    "Give": ([(0, R_), (.33, "cup"), (.60, "cup*.6+open"), (1, R_)], LOOSE, 0, 1),
}
# clip: list of (bone, axis, degrees, cycles, phase); axis x leans forward, y tips to a side, z turns; "hips": (sideways cm, down cm, cycles)
BREATH = lambda n, k=1.: [("Spine1", "x", -.8 * k, n, 0), ("Spine2", "x", -1.1 * k, n, .04), ("LeftShoulder", "y", .9 * k, n, .06), ("RightShoulder", "y", -.9 * k, n, .06), ("Head", "x", 1.3 * k, n, .1)]
HANG = [("LeftArm", "y", .9, 1, .15), ("RightArm", "y", .9, 1, .2), ("LeftForeArm", "x", -2.2, 2, .1), ("RightForeArm", "x", -2.2, 2, .55), ("LeftHand", "x", 2.5, 3, .2), ("RightHand", "x", 2.5, 3, .7)]
LIFE = {
    "Idle": dict(repeat=3, hips=(1.7, .5, 1), look=[(.12, .36, 15, -2), (.50, .62, 0, 7), (.68, .90, -17, 1)],
                 sway=BREATH(3) + HANG + [("Hips", "y", 1.3, 1, 0), ("Spine", "y", -1.6, 1, .02), ("Spine2", "y", -.9, 1, .05), ("Spine1", "z", 1.6, 1, .1)]),
    "Idle_Hold": dict(sway=BREATH(1)), "Idle_Flash": dict(sway=BREATH(1)),
    "Crouch_Idle": dict(sway=BREATH(1, 1.4) + [("Spine1", "z", 2., 1, .1), ("Head", "z", -3, 1, .2)]),
    "Fish_Wait": dict(repeat=3, hips=(1.3, .4, 1), look=[(.10, .30, -7, 5), (.45, .70, 14, -3)],
                      sway=BREATH(3) + [("Spine1", "z", 1.6, 1, .1), ("RightForeArm", "x", -1.8, 6, 0), ("Spine", "y", -1.2, 1, 0)]),
    "Fish_Reel": dict(hips=(.8, .8, 1), sway=[("Spine", "x", -3., 1, 0), ("Spine2", "z", 2.4, 2, .1), ("Head", "x", 2.4, 1, 0), ("Head", "y", 1.6, 2, .2)]),
    "Fish_Cast": dict(once=[("Spine1", "z", (0, -13, 12, 4, 0)), ("Spine", "x", (0, -5, 7, 2, 0)), ("Head", "z", (0, 9, -9, -3, 0)), ("Head", "x", (0, 3, -4, -2, 0))]),
    "Lockpick": dict(hips=(.6, .3, 1), sway=[("RightHand", "y", 9, 3, 0), ("LeftHand", "y", 3, 2, .3), ("Head", "y", 5, 1, .1), ("Head", "x", 1.5, 2, 0), ("Spine2", "z", 1.6, 1, .2)]),
    "ArmWrestle": dict(hips=(.8, .5, 1), sway=[("Spine2", "z", 3, 1, 0), ("Spine1", "y", 2.4, 1, .05), ("Head", "y", 3.4, 1, .1), ("Head", "x", .8, 8, 0), ("RightForeArm", "y", .8, 9, 0)]),
    "Sit_ArmWrestle": dict(sway=BREATH(2) + [("Head", "z", 4, 1, 0), ("Spine2", "z", 1.4, 1, .1)]),
    "DiceThrow": dict(once=[("Spine1", "z", (0, 9, 7, -12, -3, 0)), ("Head", "z", (0, -6, -4, 7, 2, 0)), ("Spine", "x", (0, 1, 2, 5, 2, 0)), ("Head", "x", (0, 3, 1, 4, 5, 0))]),
    "ToolSwing": dict(once=[("Spine1", "z", (0, -12, 11, 5, 0)), ("Spine", "x", (0, -4, 6, 3, 0)), ("Head", "z", (0, 8, -8, -3, 0)), ("LeftArm", "x", (0, -9, 10, 5, 0))]),
    "HandsUp": dict(hips=(.9, .4, 1), sway=BREATH(2, 1.3) + [("Head", "z", 6, 1, 0), ("LeftForeArm", "y", 1.8, 2, .1), ("RightForeArm", "y", 1.8, 2, .4)]),
    "Carry": dict(sway=BREATH(1, 1.2) + [("Spine1", "y", 1., 1, .1)]),
    "Sit_Boat": dict(sway=BREATH(1) + [("Spine1", "y", 1.8, 1, 0), ("Head", "y", -1.6, 1, .05), ("Head", "z", 5, 1, .2)]),
    "Sit_Rocket": dict(sway=BREATH(1) + [("Head", "z", 4, 1, .2)]),
}
AX = dict(x=np.array([1., 0, 0]), y=np.array([0, 1., 0]), z=np.array([0, 0, 1.]))
LAG = dict(Index=0., Middle=.012, Ring=.028, Pinky=.046, Thumb=.010)


def source(name):
    os.makedirs(SRC, exist_ok=True)
    out = os.path.join(SRC, name + ".fbx")
    if not os.path.exists(out):
        ptr = subprocess.run(["git", "show", "%s:SourceArt/Art/Characters/Rigged/%s.fbx" % (NEWER.get(name, SOURCE), name)], cwd=base.ROOT, capture_output=True, check=True).stdout
        data = subprocess.run(["git", "lfs", "smudge"], cwd=base.ROOT, input=ptr, capture_output=True, check=True).stdout
        with open(out, "wb") as f:
            f.write(data)
    return out


def unscaled(m):
    m = np.array(m, np.float64)
    m[:3, :3] /= np.linalg.norm(m[:3, :3], axis=0)
    return m


def read_clip(path, names):
    """(frames, bones, 4, 4) in world space at 30 frames a second."""
    sc, old = bpy.context.scene, set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in old]
    a = next(o for o in new if o.type == "ARMATURE")
    f0, f1 = a.animation_data.action.frame_range
    out, fps = [], sc.render.fps / sc.render.fps_base                                              # some clips were written at 24: same length, new frames
    n = int(round((f1 - f0) / fps * 30))
    print("SPEED %s %g fps, %.3f s" % (os.path.basename(path), fps, (f1 - f0) / fps))
    for i in range(n + 1):
        f = f0 + (f1 - f0) * i / n
        sc.frame_set(int(math.floor(f + 1e-4)), subframe=float(min(max(f - math.floor(f + 1e-4), 0), .999)))
        out.append([unscaled(a.matrix_world @ a.pose.bones[n].matrix) for n in names])
    for o in new:
        bpy.data.objects.remove(o)
    sc.render.fps, sc.render.fps_base = 30, 1.0
    return np.array(out)


def rot(axis, deg):
    return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(axis)))


def mixed(p):
    """"fist*.7+relaxed" -> joint angles"""
    if "*" not in p:
        return H.POSES[p]
    a, rest = p.split("*")
    k, b = rest.split("+")
    A, B, k = H.POSES[a], H.POSES[b], float(k)
    return {f: tuple(x * k + y * (1 - k) for x, y in zip(A[f], B[f])) for f in A}


def at(keys, t):
    if isinstance(keys, str):
        return {f: mixed(keys)[f] for f in LAG}
    out = {}
    for f, lag in LAG.items():
        s = min(max(t - lag, 0), 1) if t < 1 else 1
        i = max(j for j, k in enumerate(keys) if k[0] <= s)
        a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
        u = rx.smooth((s - a[0]) / max(b[0] - a[0], 1e-6)) if b is not a else 0
        out[f] = tuple(x + (y - x) * u for x, y in zip(mixed(a[1])[f], mixed(b[1])[f]))
    return out


class Rig:
    def __init__(self):
        self.arm = arm = base.load_armature()
        for o in list(bpy.context.scene.objects):
            if o.type == "MESH":
                bpy.data.objects.remove(o)
        J = {b.name[len(PRE):]: np.array(b.head_local, np.float64) - np.array([CX, 0, 0]) for b in arm.data.bones}
        self.sides = H.sides(J)
        self.names = [b.name for b in arm.data.bones]
        self.old = np.array([unscaled(arm.matrix_world @ b.matrix_local) for b in arm.data.bones])
        for sd in self.sides:
            H.set_bones(arm, sd, CX)
        self.ix = {n: i for i, n in enumerate(self.names)}
        self.par = [self.ix[b.parent.name] if b.parent else -1 for b in arm.data.bones]
        self.rest = np.array([unscaled(arm.matrix_world @ b.matrix_local) for b in arm.data.bones])
        self.kids = [[j for j in range(len(self.names)) if self.under(j, i)] for i in range(len(self.names))]
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def under(self, j, i):
        while j >= 0:
            if j == i:
                return True
            j = self.par[j]
        return False

    def b(self, n):
        return self.ix[PRE + n]

    def turn(self, G, n, Rm):
        i = self.b(n)
        T = np.eye(4)
        T[:3, :3], T[:3, 3] = Rm, G[i, :3, 3] - Rm @ G[i, :3, 3]
        G[self.kids[i]] = T @ G[self.kids[i]]

    def plant(self, G, side, foot):
        """Leg solved again so that the foot is where it was."""
        up, lo, en = (self.b(side + n) for n in ("UpLeg", "Leg", "Foot"))
        A, K, E, T = G[up, :3, 3].copy(), G[lo, :3, 3].copy(), G[en, :3, 3].copy(), foot[0, :3, 3]
        a, b = np.linalg.norm(K - A), np.linalg.norm(E - K)
        d = T - A
        L = min(np.linalg.norm(d), (a + b) * .9995)
        d /= np.linalg.norm(d)
        h = (K - A) - d * ((K - A) @ d)
        h /= np.linalg.norm(h) + 1e-9
        x = (a * a - b * b + L * L) / (2 * L)
        knee = A + d * x + h * math.sqrt(max(a * a - x * x, 0))
        q = lambda u, v: np.array(Vector(u).rotation_difference(Vector(v)).to_matrix())
        self.turn(G, side + "UpLeg", q(K - A, knee - A))
        self.turn(G, side + "Leg", q(G[en, :3, 3] - G[lo, :3, 3], A + d * L - G[lo, :3, 3]))
        G[self.kids[en]] = foot

    def live(self, G, spec):
        n = len(G) - 1
        for f, g in enumerate(G):
            t = f / n
            feet = {s: g[self.kids[self.b(s + "Foot")]].copy() for s in ("Left", "Right")}
            if "hips" in spec:
                x, down, c = spec["hips"]
                g[:, 0, 3] += .01 * x * math.sin(TAU * c * t)
                g[:, 2, 3] -= .01 * down * (.5 - .5 * math.cos(2 * TAU * c * t))
            for bone, ax, deg, c, ph in spec.get("sway", ()):
                self.turn(g, bone, rot(AX[ax], deg * math.sin(TAU * (c * t - ph))))
            for bone, ax, k in spec.get("once", ()):
                u = t * (len(k) - 1)
                i = min(int(u), len(k) - 2)
                self.turn(g, bone, rot(AX[ax], k[i] + (k[i + 1] - k[i]) * rx.smooth(u - i)))
            for a, b, yaw, pitch in spec.get("look", ()):
                w = rx.smooth(min(max((t - a) / .07, 0), 1)) * rx.smooth(min(max((b - t) / .07, 0), 1))
                for bone, k in (("Spine2", .15), ("Neck", .35), ("Head", .5)):
                    self.turn(g, bone, rot(AX["z"], yaw * k * w) @ rot(AX["x"], pitch * k * w))
            if "hips" in spec or any(s[0] == "Hips" for s in spec.get("sway", ())):
                for s, m in feet.items():
                    self.plant(g, s, m)

    def fingers(self, G, clip):
        right, left, wave, cyc = CLIPS[clip]
        n = len(G) - 1
        for f, g in enumerate(G):
            t = f / n
            for sd, keys in zip(self.sides, (left, right)):
                p = at(keys, t)
                for j, k in enumerate(("Thumb", "Index", "Middle", "Ring", "Pinky")):
                    s = wave * math.sin(TAU * (cyc * t - .09 * j - (.3 if sd.s > 0 else 0)))
                    v = list(p[k])
                    if k == "Thumb":
                        v[0], v[3], v[4] = v[0] + .4 * s, v[3] + .5 * s, v[4] + .5 * s
                    else:
                        v[0], v[1], v[2] = v[0] + .7 * s, v[1] + s, v[2] + .5 * s
                    p[k] = tuple(v)
                D = H.deltas(p)
                side = "Left" if sd.s > 0 else "Right"
                hand = g[self.b(side + "Hand")] @ np.linalg.inv(self.rest[self.b(side + "Hand")])
                C = np.eye(4)
                C[0, 3] = CX
                Ci = np.linalg.inv(C)
                for i, nm in enumerate(H.NAMES[1:], 1):
                    m = hand @ C @ sd.matrix(D[i]) @ Ci
                    b = self.b(side + nm)
                    g[b] = m @ self.rest[b]
                    if nm.endswith("3"):                                                          # the tip bone goes along
                        e = self.b(side + nm[:-1] + "4")
                        g[e] = m @ self.rest[e]

    def write(self, G, name):
        arm, n = self.arm, len(G)
        base.reset(arm)                                                                            # unkeyed offsets of the pose before would stay
        mw = np.linalg.inv(np.array(arm.matrix_world, np.float64))
        P = np.einsum("ij,fbjk->fbik", mw, G)
        P[..., :3, :3] /= np.linalg.norm(P[..., :3, :3], axis=-2, keepdims=True)
        R = np.array([np.array(b.matrix_local, np.float64) for b in arm.data.bones])
        act = bpy.data.actions.new(name)
        arm.animation_data_clear()
        arm.animation_data_create().action = act
        fr = np.arange(n, dtype=np.float32)
        for i, bn in enumerate(self.names):
            j = self.par[i]
            rel = np.linalg.inv(R[j]) @ R[i] if j >= 0 else R[i]
            loc = np.linalg.inv(rel) @ (np.linalg.inv(P[:, j]) @ P[:, i] if j >= 0 else P[:, i])
            q = np.array([Matrix(m[:3, :3]).to_quaternion() for m in loc])
            for f in range(1, n):
                if q[f] @ q[f - 1] < 0:
                    q[f] *= -1
            tracks = [("rotation_quaternion", q)] + ([("location", loc[:, :3, 3])] if bn == PRE + "Hips" else [])
            for path, v in tracks:
                for c in range(v.shape[1]):
                    fc = act.fcurve_ensure_for_datablock(arm, 'pose.bones["%s"].%s' % (bn, path), index=c)
                    fc.keyframe_points.add(n)
                    fc.keyframe_points.foreach_set("co", np.stack([fr, v[:, c].astype(np.float32)], 1).ravel())
                    fc.update()
        base.export(arm, name, n - 1)


# ---- new clips
def new_clips(rig, idle):
    """Key poses by hand on top of the first frame of Idle; between them the local rotations are blended."""
    arm = rig.arm
    b, lean, move, arm_, leg = base.bone, base.lean, base.move_hips, rx.limb_arm, rx.limb_leg
    arm.animation_data_clear()
    mw = arm.matrix_world.inverted()

    def stand():
        rx.reset(arm)
        for i, n in enumerate(rig.names):                                                          # parents come first
            m = np.array(mw @ Matrix(idle[i]))
            m[:3, :3] /= np.linalg.norm(m[:3, :3], axis=0)
            arm.pose.bones[n].matrix = Matrix(m)
            bpy.context.view_layer.update()
        return base.snapshot(arm)
    start = stand()
    feet = {s: b(arm, s + "Foot").head.copy() for s in ("Left", "Right")}

    def pose(wrist, elbow, fingers, palm, spine=0, turn=0, head=(0, 0), hips=0, back=0):
        rx.apply_pose(arm, start)
        if hips or back:
            b(arm, "Hips").matrix = Matrix.Translation((0, back, -hips)) @ b(arm, "Hips").matrix
            bpy.context.view_layer.update()
            lean(arm, "Hips", spine * .45)
        lean(arm, "Spine", spine * .5, turn * .4)
        lean(arm, "Spine2", spine * .3, turn * .6)
        lean(arm, "Head", head[0], head[1])
        if hips or back:
            for s in feet:
                leg(arm, s, feet[s], (.35 if s == "Left" else -.35, -1, 0), (.18 if s == "Left" else -.18, -1, 0))
        arm_(arm, "Right", wrist, elbow, fingers, palm, 0)
        return base.snapshot(arm)
    EL = (-.75, .35, -.55)
    reach = pose((-.13, -.50, 1.06), EL, (.12, -1, .02), (.45, 0, -.9), 9, 14, (-4, -8))
    take = pose((-.17, -.30, .99), EL, (.25, -.9, .25), (.7, 0, -.6), 3, 5, (4, -3))
    down = pose((-.12, -.47, .36), (-.8, .2, .1), (.1, -.65, -.75), (.35, .45, -.7), 46, 12, (-16, -4), .20, .10)
    lift = pose((-.17, -.32, .82), EL, (.25, -.9, .1), (.7, 0, -.6), 12, 5, (4, -2), .05, .03)
    press0 = pose((-.13, -.44, 1.16), EL, (.05, -1, .06), (.25, 0, -1), 4, 10, (0, -6))
    press1 = pose((-.12, -.52, 1.16), EL, (.05, -1, .0), (.25, 0, -1), 9, 15, (-3, -9))
    hook = pose((-.13, -.50, 1.10), EL, (.1, -1, .10), (.85, 0, -.45), 9, 12, (-4, -7))
    pull = pose((-.24, -.17, .93), (-.6, .8, -.3), (.2, -1, .12), (.85, 0, -.45), -9, -14, (7, 9))
    give0 = pose((-.13, -.44, .98), (-.6, .3, -.8), (.15, -1, .1), (.25, .1, 1), 6, 8, (0, -5))
    give1 = pose((-.12, -.49, 1.00), (-.6, .3, -.8), (.15, -1, .02), (.15, .1, 1), 9, 11, (3, -6))
    for name, keys in dict(
            Reach=[(0, start), (6, reach), (8, reach), (12, take), (19, start)],
            PickUp=[(0, start), (9, down), (13, down), (19, lift), (28, start)],
            Press=[(0, start), (5, press0), (7, press1), (9, press0), (16, start)],
            Pull=[(0, start), (6, hook), (8, hook), (14, pull), (16, pull), (24, start)],
            Give=[(0, start), (8, give0), (11, give1), (15, give0), (24, start)]).items():
        G = []
        for f in range(keys[-1][0] + 1):
            i = max(j for j, k in enumerate(keys[:-1]) if k[0] <= f)
            (f0, a), (f1, c) = keys[i], keys[i + 1]
            rx.apply_pose(arm, rx.blend(a, c, rx.smooth((f - f0) / (f1 - f0))))
            G.append([unscaled(arm.matrix_world @ arm.pose.bones[n].matrix) for n in rig.names])
        yield name, np.array(G)


if __name__ == "__main__":
    rig = Rig()
    todo = list(CLIPS)
    if "only" in O:
        todo = O["only"].split(",")
    if "part" in O:
        k, n = (int(x) for x in O["part"].split("/"))
        todo = todo[k::n]
    NEW = ("Reach", "PickUp", "Press", "Pull", "Give")
    for c in [c for c in todo if c not in NEW]:
        G = read_clip(source("Anim_Prisoner_V3_" + c), rig.names)
        L = LIFE.get(c, {})
        if L.get("repeat"):
            G = np.concatenate([G[:-1]] * L["repeat"] + [G[-1:]])
        rig.live(G, L)
        rig.fingers(G, c)
        rig.write(G, "Anim_Prisoner_V3_" + c)
    if any(c in NEW for c in todo):
        G = read_clip(source("Anim_Prisoner_V3_Idle"), rig.names)
        rig.live(G, dict(LIFE["Idle"], look=[], hips=(0, 0, 1)))
        for c, G in list(new_clips(rig, G[0])):
            if c in todo:
                rig.fingers(G, c)
                rig.write(G, "Anim_Prisoner_V3_" + c)
    print("DONE", todo)
