"""G-84: how the others see a prisoner with the chainsaw: two body clips on the 65-bone prisoner skeleton.

Anim_Prisoner_V3_Saw_Hold  2.4 s loop, motor off: the saw stands upright in front of his right hip, nose up; one breath, the weight sinks into the
                           shoulders, the left hand takes a new grip finger by finger
Anim_Prisoner_V3_Saw_Cut   1 s loop, motor on: the saw lies on its side, bar level, nose forward and to his left; he leans into it from the spine; a fine
                           uneven tremble, and two times the teeth catch and the arms give

In the game Hold lies over the clip of the legs from the bone Spine1 up (Spine keeps the lean of walking and crouching), Cut from the bone Spine up.
Saw's space as in the game: +X nose, +Y right, +Z up, cm; its origin is the middle of the right fist, in the frame of FRYHandRig::BodyGrip (+Z thumb,
+X where the knuckles point). The left fist closes round the front handle at HANDLE, its thumb to the saw's right.
World space as in build_push_anims_g73.py: he faces -Y, his left is +X, floor z = 0, metres, arm lengths of the bodies in the game.

  blender -b --factory-startup -P Tools/Blender/build_saw_anims_g84.py -- [clip=hold|cut] [export=0] [out=<folder: sheets and numbers>] [who=Zargana] [px=300]
"""
import glob
import math
import os
import sys
import types

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_push_anims_g73 as P73  # noqa: E402
import build_vacuum_anims_g83 as V83  # noqa: E402
from build_push_anims_g73 import A, SIDES, TAU, Y, Z, RC, Body, Pose, base, curve, cyc, euler, material, rot, smooth  # noqa: E402
from build_vacuum_anims_g83 import G50, Fist, Machine, bump, capsule, clip_locals, left_of, machine_of, rod, squeezed, world_of, wrist_bend  # noqa: E402

O, PRE, CX = RC.O, base.PRE, RC.CX
MESH = os.path.join(base.ROOT, "SourceArt", "Art", "Tools", "ChainSaw", "SM_ChainSaw")
HANDLE = A(22, -1, 16)                                                                             # middle of the left fist, saw's space
LINKS, PATH_R, WHEEL, NOSE = 26, 3.95, 24., 72.4                                                   # the chain's way round the bar


# ------------------------------------------------------------------------------------------------ the saw
def box(p, lo, hi, r=0.):
    lo, hi = np.array(lo, np.float64), np.array(hi, np.float64)
    q = np.abs(p - (lo + hi) / 2) - (hi - lo) / 2 + r
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0) - r


FRONT = ((22, 7, 8), (22, 7, 13.5), (22, 4.5, 16), (22, -6.5, 16), (22, -9, 13.5), (22, -9, -5))   # the front handle


def saw_dist(p, grips=True):
    """Distance (cm) of points in the saw's space to its big parts, measures of the G-84 sheet"""
    d = [box(p, (7, -6, -7), (31, 7, 9), 2.), box(p, (7, -5, -14), (20, 5, -6), 1.), box(p, (31, -4, -6), (33, 4, 5)), box(p, (31, -.7, -4.6), (76.4, .7, 4.6)), box(p, (28, -7, 10), (30, 7, 21), .8)]
    if grips:
        d += [capsule(p, (0, 0, -5.5), (0, 0, 5.5), 1.65), capsule(p, (0, 0, 5.5), (7, 0, 7), 1.3), capsule(p, (0, 0, -5.5), (7, 0, -6.5), 1.3)]
        d += [capsule(p, a, b, 1.4) for a, b in zip(FRONT, FRONT[1:])]
    return np.minimum.reduce(d)


def chain_place(s):
    """s cm along the path from the wheel, over the top to the nose and back below -> (point, direction) in the saw's space"""
    L, B = NOSE - WHEEL, math.pi * PATH_R
    s %= 2 * (L + B)
    if s < L:
        return A(WHEEL + s, 0, PATH_R), A(1, 0, 0)
    if s < L + B:
        t = (s - L) / PATH_R
        return A(NOSE + PATH_R * math.sin(t), 0, PATH_R * math.cos(t)), A(math.cos(t), 0, -math.sin(t))
    if s < 2 * L + B:
        return A(NOSE - (s - L - B), 0, -PATH_R), A(-1, 0, 0)
    t = (s - 2 * L - B) / PATH_R
    return A(WHEEL - PATH_R * math.sin(t), 0, -PATH_R * math.cos(t)), A(-math.cos(t), 0, math.sin(t))


# ------------------------------------------------------------------------------------------------ one body from its numbers
class Holder:
    def __init__(self, body):
        self.b = body
        self.right, self.left = Fist(body, -1, (.018, .015), "right"), Fist(body, 1, (.0155, .0155), "left")
        self.rest_r = self.right.close(more=dict(Index=.006))                                      # the finger lies on the trigger
        self.pull_r = self.right.close(more=dict(Index=.002))
        self.pose_l = self.left.close()

    def torso(self, c):
        b, r = self.b, self.b.joint
        P = Pose(b)
        P.move(A(*c.hips) - r("Hips"))
        P.face("Hips", euler(*c.pelvis))
        P.face("Spine", euler(*(c.spine if hasattr(c, "spine") else [a + (q - a) * .5 for a, q in zip(c.pelvis, c.waist)])))
        P.face("Spine1", euler(*c.waist))
        P.face("Spine2", euler(*c.chest))
        return P

    def pose(self, c):
        """c: hips (x, y, z); pelvis, (spine), waist, chest, head (pitch, yaw, roll); blades {s: (forward, up)}; m: Machine; roll, slide of the left hand on
        the handle (degrees up from level, m); elbow {s: hint}; right, left: fingers; feet {s: (ball, heel pitch, toes, out, knee)}"""
        P = self.torso(c)
        P.face("Neck", euler(*[a + (q - a) * .55 for a, q in zip(c.chest, c.head)]))
        P.face("Head", euler(*c.head))
        C = euler(*c.chest)
        for side, s in SIDES:
            f, u = c.blades[s]
            P.turn(side + "Shoulder", C @ rot(Z, -s * f) @ rot(Y, -s * u) @ C.T)
        m = c.m
        RR = self.right.turn(m.u, m.f)
        t = math.radians(c.roll)
        RL = self.left.turn(m.r, m.f * math.cos(t) + m.u * math.sin(t))
        wr = m.o - RR @ self.right.centre
        wl = m.at(HANDLE) + m.r * c.slide - RL @ self.left.centre
        full = {-1: P.arm("Right", wr, RR, A(*c.elbow[-1])), 1: P.arm("Left", wl, RL, A(*c.elbow[1]))}
        P.fingers("Right", c.right)
        P.fingers("Left", c.left)
        me = types.SimpleNamespace(b=self.b)
        for side, s in SIDES:
            ball, pitch, toe, out, knee = c.feet[s]
            P73.Pusher.foot(me, P, side, s, A(*ball), pitch, toe, out, knee=knee)
        return P, full


# ------------------------------------------------------------------------------------------------ motion
N = types.SimpleNamespace
FEET = {1: ((.185, -.150, 0), 0, 0, 11, .02), -1: ((-.185, -.055, 0), 0, 0, 17, 0)}
FPS, HOLD_N, CUT_N = 30, 72, 30
ORDER = ("Pinky", "Ring", "Middle", "Index", "Thumb")
HOLD = N(o=A(-.212, -.289, .962), up=12., left=8., roll=5., hand=0., blade={1: (34, 4), -1: (1, 2)}, elbow={1: A(-.5, -.6, -1.35), -1: A(-.8, .3, .05)}, waist=(2, -9, -1), chest=(4, -19, -2), head=(3, -5, 0))
CUT = N(o=A(-.275, -.435, .920), left=43., roll=82., hand=-68., blade={1: (27, 3), -1: (29, 7)}, elbow={1: A(1.2, .1, -.75), -1: A(-1.4, 1.0, .1)}, waist=(24, 1, 0), chest=(33, 2, -1), head=(24, 6, 0))


def carried(h, c, rel, k):
    """The saw is laid out against the chest of the pose k; here it goes along with the chest of this frame."""
    i = h.b.ix["Spine2"]
    still = N(hips=(0, .070, .720), pelvis=(0, 0, 0), spine=(0, 0, 0), waist=k.waist, chest=k.chest)
    D = h.torso(c).G[i] @ np.linalg.inv(h.torso(still).G[i])
    m = Machine(D[:3, :3] @ rel.o + D[:3, 3], 0, 0)
    m.M = D[:3, :3] @ rel.M
    m.f, m.r, m.u = m.M.T
    return m


def hold(h, p):
    """0 .. .40 he breathes in, .45 .. .85 out and the weight sinks into the shoulders. .52 .. .74 the left hand opens finger by finger, turns a
    little on the handle and closes again: for that moment the right arm has all the weight, the nose sinks, he takes it up and it settles."""
    k = HOLD
    b = curve([(0, .04), (.16, .55), (.38, 1), (.45, .97), (.68, .16), (.84, .01), (.94, 0)], p)
    late = curve([(0, .04), (.16, .55), (.38, 1), (.45, .97), (.68, .16), (.84, .01), (.94, 0)], p - .04)
    open_ = lambda q: bump(q % 1.0, .500, .565, .610, .690)
    sink = curve([(0, 0), (.51, 0), (.615, 1), (.725, -.45), (.80, .18), (.875, -.05), (.94, 0)], p)           # the nose without the left hand
    settle = curve([(0, .22), (.10, 0), (.46, 0), (.77, 1), (.83, .60), (.90, .82), (.97, .40)], p)            # the weight after the breath
    creep = curve([(0, .35), (.49, 1), (.625, 0), (.72, .03)], p)                                              # the hand slips slowly under the weight
    clutch = curve([(0, .15), (.49, 0), (.61, 0), (.700, 1), (.79, .32), (.9, .25)], p)
    sway, sway2 = cyc(p, .20), cyc(p, .47, 2)
    drag = max(sink, 0)
    o = k.o + A(.0028 * sway + .0010 * sway2 - .0030 * drag, .0024 * cyc(p, .62) - .0040 * drag, .0080 * late - .0060 * settle - .0060 * sink + .0009 * cyc(p, .1, 3))
    m = Machine(o, -k.up + .8 * cyc(p, .55) + .45 * sway2 + 3.0 * sink + 1.0 * settle - .7 * late, k.left + .9 * cyc(p, .30) + .35 * cyc(p, .8, 2) - .9 * sink,
                k.roll + .9 * cyc(p, .72) - 1.6 * sink + .3 * cyc(p, .2, 3))
    c = N(hips=(.006 * cyc(p, .33), .070 + .002 * sway2, .718 - .003 * (.5 - .5 * cyc(p, .33, 2)) + .0015 * b))
    w, t, d = k.waist, k.chest, k.head
    c.pelvis = c.spine = (0, 0, 0)                                                                             # the legs' clip has them in the game
    c.waist = (w[0] - .9 * b + .5 * sink + .4 * settle, w[1] + .7 * sway, w[2] - .6 * cyc(p, .36))
    c.chest = (t[0] - 2.4 * b + .9 * sink + .7 * settle, t[1] - .8 * sway - .8 * drag, t[2] - .7 * cyc(p, .38) - .9 * sink)
    look = bump(p, .46, .57, .69, .84)                                                                         # a glance at the hand
    c.head = (d[0] - 1.2 * late + 11 * look, d[1] + 2.2 * cyc(p, .12) * (1 - look) - 5 * look, d[2] + .6 * sway - 1.5 * look)
    c.blades = {1: (k.blade[1][0] - .8 * b + 2.6 * open_(p) + 1.4 * clutch, k.blade[1][1] + 2.8 * late - 2.0 * settle + 1.6 * clutch),
                -1: (k.blade[-1][0] - 1.0 * b - 1.5 * sink, k.blade[-1][1] + 3.0 * late - 2.6 * settle + 3.4 * drag - .8 * sink)}
    c.m = carried(h, c, m, k)
    c.roll = k.hand - 7 * creep + 3.0 * open_(p)
    c.slide = -.0020 - .0040 * (1 - creep)
    c.elbow = {1: k.elbow[1] + A(.05 * late, 0, .04 * sway - .06 * settle + .12 * open_(p)), -1: k.elbow[-1] + A(-.05 * late, 0, -.05 * settle + .10 * sink)}
    tap = bump(p, .13, .19, .24, .33)                                                                          # the trigger finger stretches once
    c.right = squeezed(h.rest_r, 1.6 * settle + 4.5 * drag + .8 * sway2, dict(Index=.60 * tap, Middle=.05 * tap))
    c.left = squeezed(h.pose_l, 1.2 * settle + 4.5 * clutch - 1.5 * creep + .6 * sway2, {f: .85 * open_(p - i * .016) for i, f in enumerate(ORDER)})
    c.feet = FEET
    return c


CATCH = ((.13, 1.0, 1.), (.60, .62, -.7))                                                          # phase, strength, which way the nose is turned


def bite(p, wait=0.):
    """The teeth catch: pulled along the bar within 60 ms, held back, let go a little too far -> (along, sideways)"""
    f = s = 0.
    for at, k, side in CATCH:
        t = ((p - at - wait * FPS / CUT_N) % 1.0) * CUT_N / FPS
        g = smooth(t / .060) if t < .060 else math.exp(-(t - .060) / .095) * math.cos(TAU * 2.6 * (t - .060)) * (1 - smooth((t - .30) / .15))
        f, s = f + k * g, s + k * side * g
    return f, s


WAVES = (((9, .0, .50), (11, .31, .45), (12, .73, .34), (13, .17, .20)), ((10, .42, .52), (11, .87, .40), (12, .11, .36), (13, .60, .20)), ((9, .66, .42), (11, .05, .52), (12, .48, .32), (13, .93, .20)),
         ((10, .15, .50), (11, .77, .45), (13, .52, .28), (12, .29, .22)), ((10, .35, .52), (11, .62, .38), (13, .09, .28), (9, .81, .24)), ((11, .58, .50), (10, .21, .42), (13, .94, .25), (12, .39, .26)))


def tremble(p, i):
    """Uneven: four quick waves (9 .. 13 Hz) whose strength changes; every axis its own. About -1 .. 1"""
    return sum(a * math.sin(TAU * (n * p + ph)) for n, ph, a in WAVES[i % 6]) * (.72 + .20 * math.sin(TAU * (p + .13 * i)) + .16 * math.sin(TAU * (2 * p + .29 * i)))


def cut(h, p):
    """The bar is in the wood and stays level; the body works round it: he pushes, the motor shakes him, twice the teeth catch, draw the saw along the
    bar and his shoulders after it, and he leans back into it."""
    k = CUT
    f, side = bite(p)
    f1, side1 = bite(p, .035)
    f2, side2 = bite(p, .080)
    push = curve([(0, .55), (.11, 1), (.24, .10), (.42, .35), (.58, .9), (.72, .05), (.88, .30)], p)            # his weight before each catch
    q = [tremble(p, i) for i in range(6)]
    q1 = [tremble(p - .8 / CUT_N, i) for i in range(6)]                                                        # what gets to the shoulders, a little later
    a = math.radians(k.left)
    along = A(math.sin(a), -math.cos(a), 0)
    o = k.o + along * (.0125 * f - .0030 * push) + A(.0014 * q[0], .0014 * q[1] - .0025 * push, .0013 * q[2] - .0020 * f)
    m = Machine(o, .30 * q[3] + .5 * f, k.left + .30 * q[4] + 1.0 * side, k.roll + .8 * q[5] + 2.0 * side1)
    c = N(hips=(0, .070, .720 + .0004 * q1[2]))
    c.pelvis = (0, 0, 0)
    c.waist = (k.waist[0] + 1.2 * f2 + .9 * push + .15 * q1[3], k.waist[1] + .7 * side2, k.waist[2] + .12 * q1[0])
    c.chest = (k.chest[0] + 2.2 * f1 + 1.6 * push + .30 * q1[3], k.chest[1] + 1.5 * side1 + 1.2 * f1 + .25 * q1[4], k.chest[2] + .9 * side1 + .30 * q1[5])
    c.head = (k.head[0] - 1.8 * f2 + .8 * push + .45 * q1[1], k.head[1] + .8 * side2 + .35 * q1[4], k.head[2] + 1.0 * side2 + .45 * q1[0])
    c.blades = {1: (k.blade[1][0] + 4.5 * f + 1.5 * push + .7 * q1[1], k.blade[1][1] + 2.0 * f1 + .9 * q1[2]),
                -1: (k.blade[-1][0] + 5.5 * f + 2.0 * push + .8 * q1[0], k.blade[-1][1] + 2.4 * f1 + 1.0 * q1[5])}
    c.m = m
    c.roll, c.slide = k.hand + 1.0 * f, -.0010
    c.elbow = {1: k.elbow[1] + A(.020 * q1[0], 0, .025 * q1[2] - .05 * f1), -1: k.elbow[-1] + A(.02 * q1[1], 0, .035 * q1[4] + .10 * f1 - .04 * push)}
    grab = 2.5 + 4.0 * max(f1, 0) + 1.2 * push + .5 * q1[5]
    c.right, c.left = squeezed(h.pull_r, grab), squeezed(h.pose_l, grab)
    c.feet = FEET
    return c


CLIPS = {"hold": ("Anim_Prisoner_V3_Saw_Hold", hold, HOLD_N, ("Spine1",)), "cut": ("Anim_Prisoner_V3_Saw_Cut", cut, CUT_N, ("Spine",))}


def build(h, key):
    name, fn, n, _ = CLIPS[key]
    G, full = [], []
    for i in range(n):
        P, f = h.pose(fn(h, i / n))
        G.append(P.G)
        full.append((f[-1], f[1]))
    G.append(G[0].copy())
    full = np.array(full)
    print("%s: arms straight right %.3f..%.3f left %.3f..%.3f" % (name, full[:, 0].min(), full[:, 0].max(), full[:, 1].min(), full[:, 1].max()))
    return np.array(G)


# ------------------------------------------------------------------------------------------------ looking and measuring
def layered(body, L, under, roots):
    """The game: the bones under the roots from this clip, everything else from another one"""
    n = len(L) - 1
    U = under[np.arange(n + 1) % (len(under) - 1)].copy()
    for s in roots:
        k = body.kids[body.ix[s]]
        U[:, k] = L[:, k]
    return world_of(body, U)


def inside(p, T):
    """Winding number of points in a mesh with every triangle taken as a dipole: > .5 is inside. Quick, and good enough from half a centimetre on"""
    c, n, out = T.mean(1), np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) * .5, np.zeros(len(p))
    for i in range(0, len(p), 200):
        d = c[None] - p[i:i + 200, None].astype(np.float32)
        r = np.maximum((d * d).sum(-1), 1e-5)
        out[i:i + 200] = ((d * n[None]).sum(-1) / (r * np.sqrt(r))).sum(1) / (4 * math.pi)
    return out


def measure(h, G, title, frames):
    body, lines = h.b, []
    say = lambda t: (lines.append(t), print("NUM", t))
    own = np.array([n[len(PRE):] for n in body.names])[body.owner]
    arm = np.array(["Arm" in o or "Hand" in o or "Shoulder" in o for o in own])
    body.mesh.calc_loop_triangles()
    tri = np.array([t.vertices[:] for t in body.mesh.loop_triangles])
    trunk = tri[~arm[tri].any(1) & ~np.isin(own[tri], ("LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase")).any(1)]
    up, left, roll, off, ang, along, at, straight, bend = [], [], [], [], [], [], [], [], []
    ln = {s: sum(np.linalg.norm(body.joint(s + b) - body.joint(s + a)) for a, b in (("Arm", "ForeArm"), ("ForeArm", "Hand"))) for s, _ in SIDES}
    for g in G[:-1]:
        m = machine_of(h, g)
        up.append(math.degrees(math.asin(m.f[2])))
        left.append(math.degrees(math.atan2(m.f[0], -m.f[1])))
        roll.append(math.degrees(math.atan2(m.r[2], m.u[2])))
        p, t = left_of(h, g)
        q = m.local(p) - HANDLE
        off.append(math.hypot(q[0], q[2]))
        along.append(q[1])
        ang.append(math.degrees(math.acos(min(1, t @ m.r))))
        at.append(m.o * 100)
        straight.append([np.linalg.norm(g[body.ix[s + "Hand"], :3, 3] - g[body.ix[s + "Arm"], :3, 3]) / ln[s] for s, _ in SIDES])
        bend.append(wrist_bend(body, g, "Left") + wrist_bend(body, g, "Right"))
    at, straight, bend = np.array(at), np.array(straight), np.array(bend)
    r = lambda v: "%.1f..%.1f (mean %.1f)" % (min(v), max(v), np.mean(v))
    say("%s: right fist forward %.1f right %.1f up %.1f cm; nose up %s, to his left %s, on its side %s" % (title, -at[:, 1].mean(), -at[:, 0].mean(), at[:, 2].mean(), r(up), r(left), r(roll)))
    say("  left fist off the handle's axis %.2f cm at most, %.2f..%.2f along it, %.1f degrees; arms straight left %.2f..%.2f right %.2f..%.2f; wrists left %s right %s" % (
        max(off), min(along), max(along), max(ang), straight[:, 0].min(), straight[:, 0].max(), straight[:, 1].min(), straight[:, 1].max(),
        " / ".join("%.0f..%.0f" % (bend[:, i].min(), bend[:, i].max()) for i in (0, 1)), " / ".join("%.0f..%.0f" % (bend[:, i].min(), bend[:, i].max()) for i in (2, 3))))
    worst = {k: (0, 0, 0, None) for k in ("left forearm", "left hand", "right forearm", "right hand")}
    near, mach = (99, 0, ""), {}
    for f in frames:
        S, m = body.skin(G[f]), machine_of(h, G[f])
        T = S[trunk].astype(np.float32)
        bv = BVHTree.FromPolygons([Vector(v) for v in S], trunk.tolist())
        for k in worst:
            sel = np.where([o.startswith(k.split()[0].capitalize() + ("ForeArm" if "fore" in k else "Hand")) for o in own])[0][::5]
            w = inside(S[sel], T)
            for q in S[sel][w > .5]:
                d = bv.find_nearest(Vector(q))[3] * 100
                if d > worst[k][0]:
                    worst[k] = (d, f, int((w > .5).sum()), tuple(np.round(q, 2).tolist()))
        d = saw_dist(m.local(S[~arm]))
        i = int(d.argmin())
        near = min(near, (float(d[i]), f, own[~arm][i]))
        for k in ("LeftArm", "LeftForeArm", "LeftHand", "RightForeArm", "RightHand"):
            sel = np.array([o.startswith(k) for o in own])
            mach[k] = min(mach.get(k, (99, 0)), (float(saw_dist(m.local(S[sel]), False).min()), f))
    say("  in the body or head, cm (frame, points): " + ", ".join("%s %.1f%s" % (k, v[0], " (%d, %d, %s)" % v[1:] if v[0] else "") for k, v in worst.items()))
    say("  saw to body, head and legs: %.1f cm (frame %d, %s); arms to housing, battery, guard, bar: %s" % (near + (", ".join("%s %.1f (%d)" % (k, *v) for k, v in mach.items()),)))
    return lines


def load_saw():
    """The real one if it is there, else a stand-in with the measures of the sheet. Objects in (forward, left, up) metres"""
    obs = []
    if os.path.exists(MESH + ".fbx"):
        tex = lambda part: sorted(glob.glob(os.path.join(os.path.dirname(MESH), "Textures", "*%s*BC*" % part)) + glob.glob(os.path.join(os.path.dirname(MESH), "Textures", "*BC*")))
        for part in ("", "_Bar", "_Link"):
            if not os.path.exists(MESH + part + ".fbx"):
                continue
            old = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=MESH + part + ".fbx")
            for o in [o for o in bpy.data.objects if o not in old]:
                if o.type != "MESH" or o.name.startswith("UCX") or "LOD1" in o.name or "LOD2" in o.name:
                    bpy.data.objects.remove(o)
                    continue
                o.data.transform(o.matrix_world)
                o.parent, o.matrix_world = None, Matrix()
                bc = tex(part[1:] or "ChainSaw")
                for s in o.material_slots:
                    s.material = material(bc[0] if bc else None, (.6, .62, .65, 1))
                q = np.array([v.co for v in o.data.vertices]) * 100
                print("SAW", o.name, "x %.1f..%.1f left %.1f..%.1f z %.1f..%.1f" % tuple(v for a in range(3) for v in (q[:, a].min(), q[:, a].max())))
                if part != "_Link":
                    obs.append(o)
                    continue
                for i in range(LINKS):
                    at, d = chain_place((i + .5) * 2 * (NOSE - WHEEL + math.pi * PATH_R) / LINKS)
                    T = np.eye(4)
                    T[:3, 0], T[:3, 1], T[:3, 2], T[:3, 3] = d, (0, 1, 0), np.cross(d, (0, 1, 0)), at * .01
                    n = bpy.data.objects.new("link", o.data.copy())
                    n.data.transform(Matrix(T.tolist()))
                    bpy.context.scene.collection.objects.link(n)
                    obs.append(n)
                bpy.data.objects.remove(o)
        return obs

    def add(V, F, col):
        me = bpy.data.meshes.new("p")
        V = np.array(V, np.float64) * A(1, -1, 1) * .01
        me.from_pydata(V.tolist(), [], [f[::-1] for f in F])
        me.materials.append(material(None, col))
        o = bpy.data.objects.new("p", me)
        bpy.context.scene.collection.objects.link(o)
        obs.append(o)

    def block(lo, hi, col):
        V = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
        add(V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], col)

    def pipe(a, b, r, col, seg=14):
        a, b = A(*a), A(*b)
        d = (b - a) / np.linalg.norm(b - a)
        x = np.cross(d, A(0, 0, 1) if abs(d[2]) < .9 else A(1, 0, 0))
        x /= np.linalg.norm(x)
        y = np.cross(d, x)
        t = np.arange(seg) * TAU / seg
        V = [e + r * (math.cos(w) * x + math.sin(w) * y) for e in (a, b) for w in t]
        add(V, [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)] + [tuple(range(seg))[::-1], tuple(range(seg, 2 * seg))], col)
    yellow, dark, grey = (.75, .45, .08, 1), (.12, .12, .13, 1), (.55, .60, .63, 1)
    block((7, -6, -7), (31, 7, 9), yellow)
    block((7, -5, -14), (20, 5, -7), dark)
    block((31, -4, -6), (33, 4, 5), grey)
    block((28, -7, 10), (30, 7, 21), dark)
    block((31, -.3, -3.6), (74, .3, 3.6), grey)
    for z in (-3.95, 3.95):
        block((31, -.6, z - .6), (74, .6, z + .6), dark)
    block((74, -.6, -3.2), (76.35, .6, 3.2), dark)
    pipe((0, 0, -6.5), (0, 0, 6.5), 1.6, dark)
    pipe((0, 0, 6), (8, 0, 7), 1.2, dark)
    pipe((0, 0, -6), (8, 0, -6), 1.2, dark)
    for a, b in zip(FRONT, FRONT[1:]):
        pipe(a, b, 1.4, dark)
    return obs


VIEWS = [((.25, -1, .12), (-.05, -.30, .95), 1.85, 1.0), ((-1, -.25, .15), (0, -.35, .95), 1.85, 1.0), ((1, -.45, .20), (0, -.35, .95), 1.85, 1.0), ((-.75, 1, .45), (0, -.15, .95), 1.85, 1.0)]
CLOSE = [((.9, -.7, .65), (-.05, -.40, .97), .70, .9), ((.30, -1, .10), (-.05, -.40, .97), .70, .9), ((-1, .10, .25), (-.30, -.20, .93), .70, .9), ((-.3, -.6, 1), (-.15, -.32, .95), .85, .9)]

if __name__ == "__main__":
    keys = [O["clip"]] if "clip" in O else list(CLIPS)
    rig = RC.Rig()                                                                                 # starts an empty file
    who = O.get("who", "Prisoner_G50_1")
    body = Body(os.path.join(G50, "SK_%s.fbx" % who))
    h = Holder(body)
    if O.get("export", "1") == "1":
        for k in keys:
            G = build(h, k)
            G[:, :, 0, 3] += CX                                                                    # his hips where the other clips have them
            rig.write(G, CLIPS[k][0])
    if "out" in O:
        bpy.data.objects.remove(rig.arm)
        out = os.path.abspath(O["out"])
        obs, lines = load_saw(), []
        under = {n: clip_locals(body, "Anim_Prisoner_V3_" + n) for n in O.get("under", "Idle,Walk,Crouch_Idle").split(",")}
        for k in keys:
            name, _, n, roots = CLIPS[k]
            L = clip_locals(body, name)
            some = [round(n * i / 8) for i in range(8)]
            G = world_of(body, L)
            d = np.abs(G[0] - G[-1])
            lines.append("%s on %s: first against last frame %.3f mm" % (name, who, d[:, :3, 3].max() * 1000))
            lines += measure(h, G, k + ", whole clip", some)
            for u, U in under.items():
                lines += measure(h, layered(body, L, U, roots), "%s over %s" % (k, u), some)
            fr = [int(x) for x in O["frames"].split(",")] if "frames" in O else some
            show = layered(body, L, under[O["on"]], roots) if "on" in O else G
            V83.pictures(h, show, fr, os.path.join(out, "%s_%s.png" % (k, who)), obs, int(O.get("px", 300)), VIEWS, who)
            if "close" in O:
                V83.pictures(h, show, fr[:1] + fr[3:4] + fr[5:6], os.path.join(out, "%s_%s_hands.png" % (k, who)), obs, 620, CLOSE, who)
        with open(os.path.join(out, "numbers_%s.txt" % who), "w", encoding="utf8") as f:
            f.write("\n".join(lines) + "\n")
    print("DONE", flush=True)
