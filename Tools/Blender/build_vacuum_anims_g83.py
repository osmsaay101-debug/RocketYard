"""G-83: how the others see a prisoner with the soil vacuum: two body clips on the 65-bone prisoner skeleton.

Anim_Prisoner_V3_Vacuum_Hold  4 s loop, motor off: the machine hangs heavy at his right side; one breath; the left hand lets go for a moment,
                              the mouth sinks, he takes it up again
Anim_Prisoner_V3_Vacuum_Suck  2 s loop, motor on: pushed forward, elbows in, shoulders up; an uneven tremble and three tugs towards the wall

The game lays only the arms (from the shoulder bones down) over the clip of the legs, so the machine is laid out against the chest, and the chest
stays close to the one of Idle. Machine's space as in the game: +X mouth, +Y right, +Z up, cm; its origin is the middle of the right fist, in the
frame of FRYHandRig::BodyGrip (+Z thumb, +X where the knuckles point). The left fist closes round the side handle HANDLE.
World space as in build_push_anims_g73.py: he faces -Y, his left is +X, floor z = 0, metres, arm lengths of the bodies in the game.

  blender -b --factory-startup -P Tools/Blender/build_vacuum_anims_g83.py -- [clip=hold|suck] [export=0] [out=<folder: sheets and numbers>] [who=Zargana] [px=300]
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
from build_push_anims_g73 import A, FWD, SIDES, TAU, UP, X, Y, Z, H, RC, Body, Pose, base, curve, cyc, euler, material, rot, smooth, unit  # noqa: E402

O, PRE, CX = RC.O, base.PRE, RC.CX
G50 = os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "G50")
MESH = os.path.join(base.ROOT, "SourceArt", "Art", "Tools", "SoilVacuum", "SM_SoilVacuum.fbx")
THUMB = {-1: (10, 11, -8, 31, 64), 1: (18, 13, -20, 29, 50)}                                      # over the first two fingers, not along the bar: the drum is there
HANDLE = A(25, -15.5, 3)                                                                           # middle of the left fist, machine's space


# ------------------------------------------------------------------------------------------------ the machine
class Machine:
    """Where it is: o = middle of the right fist (m, world), down / left / roll in degrees (roll > 0: its left side lower)"""

    def __init__(self, o, down, left, roll=0.):
        self.o = np.array(o, np.float64)
        R = rot(Z, left) @ rot(X, down) @ rot(Y, roll)
        self.f, self.u = R @ FWD, R @ UP
        self.r = np.cross(self.f, self.u)
        self.M = np.stack([self.f, self.r, self.u], 1)

    def at(self, q):
        return self.o + np.asarray(q, np.float64) @ self.M.T * .01

    def local(self, p):
        return (np.asarray(p) - self.o) @ self.M * 100


def capsule(p, a, b, r):
    a, b = A(*a), A(*b)
    t = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
    return np.linalg.norm(p - a - t[..., None] * (b - a), axis=-1) - r


def rod(p, axis, c, lo, hi, r):
    """Cylinder with flat ends along an axis of the machine"""
    o = [i for i in range(3) if i != axis]
    a = np.hypot(p[..., o[0]] - c[0], p[..., o[1]] - c[1]) - r
    b = np.maximum(lo - p[..., axis], p[..., axis] - hi)
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0)


def machine_dist(p, grips=True):
    """Distance (cm) of points in the machine's space to its big parts, measures of the G-83 sheet"""
    d = [rod(p, 0, (0, 3), 7, 27, 9), rod(p, 2, (18.5, 1), 12, 27.5, 6.4), rod(p, 0, (0, 3), 27, 44, 5)]
    t = np.clip((p[..., 0] - 40) / 26, 0, 1)
    q = np.abs(p - A(55, 0, 3)) - np.stack([np.full(t.shape, 11.), 5 + 9 * t, 5 + 0 * t], -1)
    d.append(np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0))
    if grips:
        d += [capsule(p, (0, 0, -5.5), (0, 0, 5.5), 1.65), capsule(p, (0, 0, 5.5), (7, 0, 7.5), 1.3), capsule(p, (0, 0, -5.5), (7, 0, -7), 1.3), capsule(p, (25, -9, 3), (25, -21.5, 3), 1.5)]
    return np.minimum.reduce(d)


# ------------------------------------------------------------------------------------------------ the fists
class Fist:
    """A hand closed round a bar: the frame of FRYHandRig::BodyGrip, the fingers bent until they lie on the bar"""

    def __init__(self, body, s, half, name):
        self.s, sd = s, body.hands[s]
        side = "Left" if s > 0 else "Right"
        c, a, _ = H.hold("grip")
        self.c, self.a, self.k = c, a, sd.k                                                        # hand's own frame: middle and direction of the bar
        self.centre, axis = sd.world(c) - sd.o, sd.B @ a
        fing = unit(body.joint(side + "HandMiddle1") - body.joint(side + "Hand"))
        self.rest = np.stack([unit(fing - axis * (fing @ axis)), axis], 1)
        self.rest = np.c_[self.rest, np.cross(self.rest[:, 0], self.rest[:, 1])]
        x = unit((np.array([1., 0, 0])) - a * a[0])                                                # along the knuckles, across: the two half axes of the bar
        self.x, self.y, self.half = x, np.cross(a, x), half
        self.name = name

    def turn(self, thumb, knuckles):
        x = unit(knuckles - thumb * (knuckles @ thumb))
        return np.stack([x, thumb, np.cross(x, thumb)], 1) @ self.rest.T

    def gap(self, q, more=0.):
        """Distance (m) of a point of the hand's own frame to the bar"""
        w = np.asarray(q) - self.c
        e = np.hypot(w @ self.x / self.half[0], w @ self.y / self.half[1]) * self.k
        return np.hypot(w @ self.x, w @ self.y) * self.k * (1 - 1 / max(e, 1e-6)) - more

    def close(self, sink=.0012, more={}):
        out = {}
        for f in H.FING:
            sp = H.POSES["grip"][f][3]
            top, a = {"Index": (80, 96, 56), "Middle": (84, 98, 58), "Ring": (86, 100, 58), "Pinky": (88, 96, 54)}[f], [0., 0., 0.]
            r = H.RAD[f]
            for i in range(3):
                while a[i] < top[i]:
                    a[i] += 1
                    q = H.fk({f: (*a, sp)})
                    g = []
                    for j in range(i, 3 if i else 1):
                        p, e = q[f, j][1], q[f, j + 1][1]
                        for t in np.linspace(.35 if j == 0 else 0, 1, 7):
                            g.append(self.gap(p + (e - p) * t, more.get(f, 0)) - (r[j] + (r[j + 1] - r[j]) * t) * self.k * .93)
                    if min(g) < -sink:
                        a[i] -= 1
                        break
            out[f] = (*a, sp)
        out["Thumb"] = THUMB[self.s]
        return out


def mixed(a, b, w):
    return {f: tuple(x + (y - x) * (w[f] if isinstance(w, dict) else w) for x, y in zip(a[f], b[f])) for f in a}


def squeezed(p, press, loose={}):
    """press: degrees more; loose: {finger: 0..1} how far it lifts off the bar"""
    o = {}
    for i, f in enumerate(H.FING):
        a, l = p[f], loose.get(f, 0.)
        w = press * (1 - .12 * i)
        o[f] = (a[0] + .4 * w - 9 * l, a[1] + w - 24 * l, a[2] + .7 * w - 15 * l, a[3])
    a, l = p["Thumb"], loose.get("Thumb", 0.)
    o["Thumb"] = (a[0] + .4 * press - 5 * l, a[1], a[2], a[3] + .6 * press, a[4] + .8 * press)
    return o


# ------------------------------------------------------------------------------------------------ one body from its numbers
class Holder:
    def __init__(self, body):
        self.b = body
        self.right, self.left = Fist(body, -1, (.018, .015), "right"), Fist(body, 1, (.015, .015), "left")
        self.rest_r = self.right.close(more=dict(Index=.006))                                      # the finger lies on the trigger
        self.pull_r = self.right.close(more=dict(Index=.002))
        self.pose_l = self.left.close()
        for n, p in (("right, trigger free", self.rest_r), ("right, trigger pulled", self.pull_r), ("left", self.pose_l)):
            print("FIST", n, {f: tuple(round(v) for v in a) for f, a in p.items()})

    def pose(self, c):
        """c: hips (x, y, z); pelvis, waist, chest, head (pitch, yaw, roll); blades {s: (forward, up)}; m: Machine; roll, slide of the left hand on
        the bar (degrees up from level, m); elbow {s: hint}; right, left: fingers; feet {s: (ball, heel pitch, toes, out, knee)}"""
        b, r = self.b, self.b.joint
        P = Pose(b)
        P.move(A(*c.hips) - r("Hips"))
        P.face("Hips", euler(*c.pelvis))
        P.face("Spine", euler(*[a + (q - a) * .5 for a, q in zip(c.pelvis, c.waist)]))
        P.face("Spine1", euler(*c.waist))
        P.face("Spine2", euler(*c.chest))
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
        me = types.SimpleNamespace(b=b)
        for side, s in SIDES:
            ball, pitch, toe, out, knee = c.feet[s]
            P73.Pusher.foot(me, P, side, s, A(*ball), pitch, toe, out, knee=knee)
        return P, full


def wrist_bend(b, G, side):
    """How far the hand is bent against the forearm: (up or down in its own frame, to the thumb), degrees"""
    i, j = b.ix[side + "Hand"], b.ix[side + "ForeArm"]
    s = 1 if side == "Left" else -1
    B = b.hands[s].B
    d = unit(G[i, :3, 3] - G[j, :3, 3])
    q = (G[i, :3, :3] @ b.rest[i, :3, :3].T @ B).T @ d                                             # forearm in the hand's frame
    return math.degrees(math.atan2(-q[2], q[0])), math.degrees(math.atan2(-q[1], q[0]))


# ------------------------------------------------------------------------------------------------ motion
N = types.SimpleNamespace
FEET = {1: ((.185, -.150, 0), 0, 0, 11, .02), -1: ((-.185, -.055, 0), 0, 0, 17, 0)}


def carried(h, c, rel):
    """The machine is laid out against the chest at rest; here it goes along with the chest of this frame."""
    b = h.b
    P = Pose(b)
    P.move(A(*c.hips) - b.joint("Hips"))
    P.face("Hips", euler(*c.pelvis))
    P.face("Spine", euler(*[a + (q - a) * .5 for a, q in zip(c.pelvis, c.waist)]))
    P.face("Spine1", euler(*c.waist))
    P.face("Spine2", euler(*c.chest))
    i = b.ix["Spine2"]
    D = P.G[i] @ b.inv[i]
    m = Machine(D[:3, :3] @ rel.o + D[:3, 3], 0, 0)
    m.M = D[:3, :3] @ rel.M
    m.f, m.r, m.u = m.M.T
    return m


def bump(p, a, b, c, d):
    """0 before a, 1 between b and c, 0 after d"""
    return smooth((p - a) / (b - a)) * smooth((d - p) / (d - c))


def lags(fn, p, step=.012, order=("Pinky", "Ring", "Middle", "Index", "Thumb")):
    return {f: fn(p - i * step) for i, f in enumerate(order)}


HOLD_N, SUCK_N = 120, 60
HOLD = N(o=A(-.304, -.158, .965), down=10., left=10., roll=7., hand=-36., blade={1: (31, 6), -1: (-3, 2)}, elbow={1: (.12, .10, .66), -1: (-.7, .7, -.6)})
SUCK = N(o=A(-.250, -.215, .962), down=8., left=11.5, roll=7., hand=-22., blade={1: (29, 9), -1: (6, 8)}, elbow={1: (.12, .05, .66), -1: (-.55, .9, -.6)})


def hold(h, p):
    """0 .. .42 he breathes in, .42 .. .80 out; .54 .. .72 the left hand loosens, turns back up on the bar and closes again: for that moment the
    right arm has all the weight, the mouth sinks, then he takes it up again and it settles"""
    k = HOLD
    b = curve([(0, 0), (.16, .55), (.40, 1), (.46, .97), (.70, .12), (.84, 0), (.95, 0)], p)
    late = curve([(0, 0), (.16, .55), (.40, 1), (.46, .97), (.70, .12), (.84, 0), (.95, 0)], p - .035)
    open_ = lambda q: bump(q % 1.0, .535, .585, .625, .690)
    sink = curve([(0, 0), (.545, 0), (.635, 1), (.735, -.42), (.80, .16), (.865, -.05), (.93, 0)], p)          # the mouth without the left hand
    settle = curve([(0, .15), (.10, 0), (.48, 0), (.77, 1), (.83, .62), (.90, .85), (.98, .30)], p)            # the weight after the breath
    creep = curve([(0, .30), (.52, 1), (.655, 0), (.74, .02)], p)                                              # the hand slips slowly under the weight
    clutch = curve([(0, .12), (.52, 0), (.64, 0), (.715, 1), (.80, .30), (.9, .22)], p)
    sway, sway2 = cyc(p, .20), cyc(p, .47, 2)
    drag = max(sink, 0)                                                                                        # the weight draws it forward, off the belly
    o = k.o + A(.0030 * sway + .0012 * sway2 - .0050 * drag, .0028 * cyc(p, .62) - .0025 * sink - .0085 * drag, .0075 * late - .0045 * settle - .0040 * sink + .0010 * cyc(p, .1, 3))
    m = Machine(o, k.down + .7 * cyc(p, .55) + .45 * sway2 + 2.3 * sink - .5 * late, k.left + .9 * cyc(p, .30) + .35 * cyc(p, .8, 2) - .8 * sink,
                k.roll + .9 * cyc(p, .72) + 1.3 * sink + .3 * cyc(p, .2, 3))
    c = N(hips=(.008 * cyc(p, .33), .07 + .002 * sway2, .716 - .004 * (.5 - .5 * cyc(p, .33, 2)) + .0015 * b))
    c.pelvis = (1.0 - .5 * b, -2.5 + .8 * sway, 1.6 * cyc(p, .33))
    c.waist = (1.5 - .8 * b + .5 * sink, -3 + .5 * sway, .3 - .8 * cyc(p, .36))
    c.chest = (2.4 - 1.9 * b + .8 * sink, -3 - .5 * sway, .8 - .7 * cyc(p, .38) - .6 * sink)
    look = bump(p, .50, .60, .70, .84)                                                                         # he looks down at the hand
    c.head = (3.5 - 1.2 * late + 13 * look, -1.0 + 2.2 * cyc(p, .12) * (1 - look) + 3 * look, .6 * sway - 1.5 * look)
    c.blades = {1: (k.blade[1][0] - .8 * b + 3.5 * open_(p) + 1.6 * clutch, k.blade[1][1] + 2.6 * late - 1.6 * settle + 1.5 * clutch),
                -1: (k.blade[-1][0] - 1.0 * b - 1.5 * sink, k.blade[-1][1] + 2.8 * late - 2.0 * settle + 3.2 * max(sink, 0) - .8 * sink)}
    c.m = carried(h, c, m)
    c.roll = k.hand - 7 * creep + 2.5 * open_(p)
    c.slide = -.0065 + .0035 * creep                                                                            # towards the free end and back
    e = k.elbow
    c.elbow = {1: A(*e[1]) + A(.05 * late, 0, .04 * sway - .08 * settle + .16 * open_(p)), -1: A(*e[-1]) + A(-.05 * late, 0, -.05 * settle + .10 * sink)}
    tap = bump(p, .14, .19, .23, .31)                                                                          # the trigger finger stretches once
    c.right = squeezed(h.rest_r, 1.6 * settle + 4.0 * max(sink, 0) + .8 * sway2, dict(Index=.55 * tap, Middle=.05 * tap))
    c.left = squeezed(h.pose_l, 1.2 * settle + 4.5 * clutch - 1.5 * creep + .6 * sway2, lags(open_, p))
    c.feet = FEET
    return c


TUGS = ((.105, .78, .6), (.430, 1.0, -1.), (.765, .55, .8))                                                    # phase, strength, which way the mouth goes


def tug(p, wait=0.):
    """Pulled forward in 80 ms, caught, brought back a little too far -> (forward, sideways)"""
    f = s = 0.
    for at, k, side in TUGS:
        t = ((p - at) % 1.0) * SUCK_N / 30 - wait
        if t < 0:
            continue
        g = smooth(t / .080) if t < .080 else math.exp(-(t - .080) / .125) * math.cos(TAU * 1.9 * (t - .080)) * (1 - smooth((t - .45) / .20))
        f += k * g
        s += k * side * g
    return f, s


def tremble(p, i):
    """Uneven: four quick waves (9 .. 13.5 Hz) whose strength changes; every axis its own. About -1 .. 1"""
    set_ = ((18, .0, .55), (21, .31, .45), (23, .73, .34), (26, .17, .24)), ((19, .42, .55), (20, .87, .40), (24, .11, .36), (27, .60, .22)), ((18, .66, .42), (22, .05, .55), (25, .48, .32), (23, .93, .22)), \
        ((19, .15, .50), (21, .77, .45), (26, .52, .30), (24, .29, .22)), ((20, .35, .55), (22, .62, .38), (25, .09, .32), (18, .81, .24)), ((21, .58, .50), (19, .21, .42), (27, .94, .28), (23, .39, .26))
    wave = sum(a * math.sin(TAU * (n * p + ph)) for n, ph, a in set_[i % 6])
    return wave * (.72 + .20 * math.sin(TAU * (p + .13 * i)) + .16 * math.sin(TAU * (3 * p + .29 * i)))


def suck(h, p):
    """The motor pulls at the wall. The arms keep the machine back; three tugs get away with it, the shoulders go along, the arms catch it."""
    k = SUCK
    f, side = tug(p)
    f1, side1 = tug(p, .045)
    f2, _ = tug(p, .10)
    lean = curve([(0, .1), (.09, .8), (.22, 0), (.41, 1), (.56, 0), (.75, .7), (.90, 0)], p)                    # it sucks itself fast before it slips
    q = [tremble(p, i) for i in range(6)]
    q1 = [tremble(p - .5 / SUCK_N, i) for i in range(6)]
    o = k.o + A(.0021 * q[0] + .0040 * side, -.0030 * q[1] - .0190 * f - .0040 * lean, .0027 * q[2] - .0050 * f + .0020 * cyc(p, .3))
    m = Machine(o, k.down + .55 * q[3] + 1.9 * f + .5 * cyc(p, .6), k.left + .50 * q[4] + 1.5 * side, k.roll + .8 * q[5] + 1.7 * side1 + .5 * cyc(p, .15))
    c = N(hips=(.004 * cyc(p, .4) + .0006 * q1[0], .085 - .006 * f2 - .002 * lean, .690 - .003 * f2 + .0007 * q1[2]))
    c.pelvis = (5 + 1.0 * f2, -5 + .8 * side1, .6 * cyc(p, .4))
    c.waist = (4.5 + 1.5 * f2 + .10 * q1[3], -4 + .5 * side1, -.4 * cyc(p, .4))
    c.chest = (3.5 + 2.2 * f1 + .6 * lean + .20 * q1[3], -2.5 - .8 * side1 + .15 * q1[4], .5 + .7 * side1 + .20 * q1[5])
    c.head = (7.5 - 1.6 * f2 + .35 * q1[1] + 1.0 * cyc(p, .7), 1.0 + .6 * side1 + .25 * q1[4], 2.0 + .35 * q1[0])
    c.blades = {1: (k.blade[1][0] + 7.0 * f + 1.2 * lean + .5 * q1[1], k.blade[1][1] + 1.8 * f1 + .55 * q1[2]),
                -1: (k.blade[-1][0] + 9.0 * f + 1.5 * lean + .6 * q1[1], k.blade[-1][1] + 2.2 * f1 + .60 * q1[2])}
    c.m = carried(h, c, m)
    c.roll, c.slide = k.hand + 1.2 * f, -.0050
    e = k.elbow
    c.elbow = {1: A(*e[1]) + A(.012 * q1[0], 0, .015 * q1[2] - .06 * f1), -1: A(*e[-1]) + A(.020 * q1[0] + .05 * f1, 0, .020 * q1[2])}
    grab = 2.5 + 3.5 * max(f1, 0) + 1.0 * lean + .4 * q1[5]
    c.right, c.left = squeezed(h.pull_r, grab), squeezed(h.pose_l, grab)
    c.feet = {1: ((.175, -.215, 0), 0, 0, 7, .03), -1: ((-.190, .070, 0), 2.0 + 1.5 * f2, 0, 19, .02)}
    return c


CLIPS = {"hold": ("Anim_Prisoner_V3_Vacuum_Hold", hold, HOLD_N), "suck": ("Anim_Prisoner_V3_Vacuum_Suck", suck, SUCK_N)}


def build(h, key):
    name, fn, n = CLIPS[key]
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
def locals_of(body, W):
    """Turns from the clip, lengths of the arms from the mesh, as the engine plays it. (frames, bones, 4, 4)"""
    out = np.array(W)
    for i, n in enumerate(body.names):
        j = body.par[i]
        if j >= 0:
            out[:, i] = np.linalg.inv(W[:, j]) @ W[:, i]
            if "ForeArm" in n or "Hand" in n:
                out[:, i, :3, 3] = (body.inv[j] @ body.rest[i])[:3, 3]
    return out


def world_of(body, L):
    G = np.array(L)
    for i in range(len(body.names)):
        if body.par[i] >= 0:
            G[:, i] = G[:, body.par[i]] @ L[:, i]
    return G


def clip_locals(body, name):
    W = RC.read_clip(os.path.join(base.RIG_DIR, name + ".fbx"), body.names)
    W[:, :, 0, 3] -= CX
    return locals_of(body, W)


def layered(body, L, under):
    """The game: the arms from this clip, everything else from another one"""
    n = len(L) - 1
    U = under[np.arange(n + 1) % (len(under) - 1)].copy()
    for s in ("LeftShoulder", "RightShoulder"):
        k = body.kids[body.ix[s]]
        U[:, k] = L[:, k]
    return world_of(body, U)


def machine_of(h, g):
    """Where the machine hangs: only from the bone RightHand, with the frame of BodyGrip"""
    i = h.b.ix["RightHand"]
    R = g[i, :3, :3] @ h.b.rest[i, :3, :3].T
    m = Machine(g[i, :3, 3] + R @ h.right.centre, 0, 0)
    m.u, m.f = R @ h.right.rest[:, 1], R @ h.right.rest[:, 0]
    m.r = np.cross(m.f, m.u)
    m.M = np.stack([m.f, m.r, m.u], 1)
    return m


def left_of(h, g):
    """Middle of the left fist and its direction towards the thumb"""
    i = h.b.ix["LeftHand"]
    R = g[i, :3, :3] @ h.b.rest[i, :3, :3].T
    return g[i, :3, 3] + R @ h.left.centre, R @ h.left.rest[:, 1]


def inside(pts, tri):
    """Winding number of points in a mesh: > .5 is inside, open sleeves do not matter much"""
    out = np.zeros(len(pts))
    for i in range(0, len(pts), 24):
        v = tri[None] - pts[i:i + 24, None, None].astype(np.float32)
        l = np.linalg.norm(v, axis=-1)
        a, b, c = v[..., 0, :], v[..., 1, :], v[..., 2, :]
        det = np.einsum("pti,pti->pt", a, np.cross(b, c))
        den = l[..., 0] * l[..., 1] * l[..., 2] + (a * b).sum(-1) * l[..., 2] + (b * c).sum(-1) * l[..., 0] + (a * c).sum(-1) * l[..., 1]
        out[i:i + 24] = (2 * np.arctan2(det, den)).sum(1) / (4 * math.pi)
    return out


def measure(h, G, title, frames):
    body, lines = h.b, []
    say = lambda t: (lines.append(t), print("NUM", t))
    own = np.array([n[len(PRE):] for n in body.names])[body.owner]
    arm = np.array(["Arm" in o or "Hand" in o or "Shoulder" in o for o in own])
    body.mesh.calc_loop_triangles()
    tri = np.array([t.vertices[:] for t in body.mesh.loop_triangles])
    tri = tri[~arm[tri].any(1) & ~np.isin(own[tri], ("Head", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase")).any(1)]
    down, left, roll, off, ang, along = [], [], [], [], [], []
    for g in G[:-1]:
        m = machine_of(h, g)
        down.append(math.degrees(math.asin(-m.f[2])))
        left.append(math.degrees(math.atan2(m.f[0], -m.f[1])))
        roll.append(math.degrees(math.asin(m.r[2])))
        p, t = left_of(h, g)
        q = m.local(p) - HANDLE
        off.append(math.hypot(q[0], q[2]))
        along.append(q[1])
        ang.append(math.degrees(math.acos(min(1, t @ m.r))))
    say("%s: mouth down %.1f..%.1f (mean %.1f), to his left %.1f..%.1f (%.1f), leans %.1f..%.1f; left fist: %.2f cm off the bar's axis at most, %.2f..%.2f along it, %.1f degrees" % (
        title, min(down), max(down), np.mean(down), min(left), max(left), np.mean(left), min(roll), max(roll), max(off), min(along), max(along), max(ang)))
    worst = {k: (0, 0, 0, None) for k in ("left forearm", "left hand", "right forearm", "right hand")}
    near, mach = (99, 0, ""), {}
    for f in frames:
        S, m = body.skin(G[f]), machine_of(h, G[f])
        T = S[tri].astype(np.float32)
        bv = BVHTree.FromPolygons([Vector(v) for v in S], tri.tolist())
        for k in worst:
            sel = np.where([o.startswith(k.split()[0].capitalize() + ("ForeArm" if "fore" in k else "Hand")) for o in own])[0][::5]
            sel = sel[S[sel][:, 1] < .22]
            w = inside(S[sel], T)
            for q in S[sel][w > .5]:
                d = bv.find_nearest(Vector(q))[3] * 100
                if d > worst[k][0]:
                    worst[k] = (d, f, int((w > .5).sum()), tuple(np.round(q, 2).tolist()))
        d = machine_dist(m.local(S[~arm]))
        i = int(d.argmin())
        near = min(near, (float(d[i]), f, own[~arm][i]))
        for k in ("LeftForeArm", "LeftHand", "RightForeArm", "RightHand"):
            sel = np.array([o.startswith(k) for o in own])
            mach[k] = min(mach.get(k, (99, 0)), (float(machine_dist(m.local(S[sel]), False).min()), f))
    say("  in the body, cm (frame, points): " + ", ".join("%s %.1f%s" % (k, v[0], " (%d, %d, %s)" % v[1:] if v[0] else "") for k, v in worst.items()))
    say("  machine to body, head and legs: %.1f cm (frame %d, %s); arms to drum, jar, hose, mouth: %s" % (near + (", ".join("%s %.1f (%d)" % (k, *v) for k, v in mach.items()),)))
    return lines


def load_machine():
    """The real one if it is there, else a stand-in with the measures of the sheet. Machine's space: (forward, left, up) in cm"""
    obs, col = [], {"Fan": (.35, .36, .38, 1), "Soil": (.25, .16, .10, 1), "Needle": (.8, .1, .05, 1)}
    if os.path.exists(MESH):
        for part, at in (("", (0, 0, 0)), ("_Fan", (10, 0, 3)), ("_Soil", (18.5, -1, 12.6))):
            old = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=MESH[:-4] + part + ".fbx")
            for o in [o for o in bpy.data.objects if o not in old]:
                if o.type != "MESH" or o.name.startswith("UCX"):
                    bpy.data.objects.remove(o)
                    continue
                o.data.transform(Matrix.Translation(Vector(at) / 100) @ o.matrix_world)
                o.parent, o.matrix_world = None, Matrix()
                bc = glob.glob(os.path.join(os.path.dirname(MESH), "Textures", "T_SoilVacuum_BC*.png")) + glob.glob(os.path.join(os.path.dirname(MESH), "Textures", "*BC*.png")) + glob.glob(os.path.join(os.path.dirname(MESH), "Textures", "*BaseColor*.png"))
                for s in o.material_slots:
                    glass = s.material and "lass" in s.material.name
                    s.material = material(None if part or glass or not bc else sorted(bc)[0], col.get(part[1:], (.6, .7, .72, 1)))
                obs.append(o)
                q = np.array([v.co for v in o.data.vertices]) * 100
                print("MACHINE", o.name, "x %.1f..%.1f left %.1f..%.1f z %.1f..%.1f" % tuple(v for a in range(3) for v in (q[:, a].min(), q[:, a].max())))
        return obs
    def add(c, axis, r, r2, l, col, seg=20):
        me = bpy.data.meshes.new("p")
        t = np.arange(seg) * TAU / seg
        ring = lambda s, r: [(s * l / 2, r[0] * math.cos(a), r[1] * math.sin(a)) for a in t]
        V = np.array(ring(-1, r) + ring(1, r2))
        V = V if axis == 0 else V[:, [2, 0, 1]] if axis == 1 else V[:, [1, 2, 0]]
        me.from_pydata(((V + A(*c)) * .01).tolist(), [], [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)] + [tuple(range(seg))[::-1], tuple(range(seg, 2 * seg))])
        me.materials.append(material(None, col))
        o = bpy.data.objects.new("p", me)
        bpy.context.scene.collection.objects.link(o)
        obs.append(o)
    Y_, D_, G_ = (.75, .45, .08, 1), (.12, .12, .13, 1), (.55, .65, .68, 1)
    for a in (((0, 0, 0), 2, (1.8, 1.5), (1.8, 1.5), 14, D_), ((3.5, 0, 7), 0, (1.2, 1.2), (1.2, 1.2), 7, D_), ((3.5, 0, -7), 0, (1.2, 1.2), (1.2, 1.2), 7, D_), ((17, 0, 3), 0, (9, 9), (9, 9), 20, Y_),
              ((18.5, -1, 19), 2, (6, 6), (6, 6), 14, G_), ((25, 15.5, 3), 1, (1.5, 1.5), (1.5, 1.5), 12, D_), ((35.5, 0, 3), 0, (5, 5), (5, 5), 17, D_), ((55, 0, 3), 0, (5, 5), (14, 5), 22, Y_)):
        add(*a)
    return obs


VIEWS = [((.25, -1, .12), (-.05, -.25, .95), 1.75, 1.05), ((-1, -.25, .15), (0, -.30, .95), 1.75, 1.05), ((1, -.45, .20), (0, -.30, .95), 1.75, 1.05), ((-.75, 1, .45), (0, -.10, .95), 1.75, 1.05)]
CLOSE = [((.9, -.7, .65), (-.05, -.36, .97), .62, .9), ((.30, -1, .10), (-.05, -.36, .97), .62, .9), ((-1, .10, .25), (-.30, -.16, .93), .62, .9), ((-.3, -.6, 1), (-.2, -.25, .95), .8, .9)]


def pictures(h, G, frames, path, obs, px, views, who):
    sc, body = bpy.context.scene, h.b
    bc = sorted(glob.glob(os.path.join(G50, "Textures", "*%s_BC*" % who)))
    me = body.mesh
    me.materials.clear()
    me.materials.append(material(bc[0] if bc else None))
    ob = bpy.data.objects.new("body", me)
    fl = bpy.data.meshes.new("floor")
    fl.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
    fl.materials.append(material(None, (.30, .27, .24, 1)))
    flo, cam = bpy.data.objects.new("floor", fl), bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    for o in (ob, flo, cam):
        sc.collection.objects.link(o)
    cam.data.type, sc.camera, sc.render.engine = "ORTHO", cam, "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.show_cavity, s.cavity_type, s.show_shadows = "STUDIO", "TEXTURE", True, "BOTH", True
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (.35, .38, .42)
    rows, tmp = [], os.path.join(os.path.dirname(path), "_tile_%s.png" % os.path.basename(path)[:-4])
    for d, at, scale, asp in views:
        row = []
        sc.render.resolution_x, sc.render.resolution_y = px, int(px * asp)
        cam.data.ortho_scale = scale * max(1, asp)
        d = Vector(d).normalized()
        cam.location, cam.rotation_euler = Vector(at) + d * 6, (-d).to_track_quat("-Z", "Y").to_euler()
        for f in frames:
            me.vertices.foreach_set("co", body.skin(G[f]).astype(np.float32).ravel())
            me.update()
            m = machine_of(h, G[f])
            T = np.eye(4)
            T[:3, :3], T[:3, 3] = np.stack([m.f, -m.r, m.u], 1), m.o
            for o in obs:
                o.matrix_world = Matrix(T.tolist())
            sc.render.filepath = tmp
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(tmp, check_existing=False)
            t = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)
            t[:, -2:] = 1
            row.append(t)
            bpy.data.images.remove(im)
        rows.append(np.concatenate(row, 1))
    a = np.concatenate(rows[::-1], 0)
    a[..., 3] = 1
    o = bpy.data.images.new("o", a.shape[1], a.shape[0])
    o.pixels = a.ravel()
    o.filepath_raw, o.file_format = path, "PNG"
    o.save()
    os.remove(tmp)
    for o in (ob, flo, cam):
        bpy.data.objects.remove(o)
    print("SHEET", path)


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
        obs, lines = load_machine(), []
        under = {n: clip_locals(body, "Anim_Prisoner_V3_" + n) for n in O.get("under", "Idle,Walk,Crouch_Idle").split(",")}
        for k in keys:
            L = clip_locals(body, CLIPS[k][0])
            n = CLIPS[k][2]
            some = [round(n * i / 8) for i in range(8)]
            G = world_of(body, L)
            d = np.abs(G[0] - G[-1])
            lines.append("%s on %s: first against last frame %.3f mm" % (CLIPS[k][0], who, d[:, :3, 3].max() * 1000))
            lines += measure(h, G, k + ", whole clip", some)
            for u, U in under.items():
                lines += measure(h, layered(body, L, U), "%s, arms over %s" % (k, u), some)
            fr = [int(x) for x in O["frames"].split(",")] if "frames" in O else some
            show = layered(body, L, under["Idle"]) if O.get("on") == "idle" else G
            pictures(h, show, fr, os.path.join(out, "%s_%s.png" % (k, who)), obs, int(O.get("px", 300)), VIEWS, who)
            if "close" in O:
                pictures(h, show, fr[:1] + fr[3:4] + fr[5:6], os.path.join(out, "%s_%s_hands.png" % (k, who)), obs, 620, CLOSE, who)
        with open(os.path.join(out, "numbers_%s.txt" % who), "w", encoding="utf8") as f:
            f.write("\n".join(lines) + "\n")
    print("DONE")
