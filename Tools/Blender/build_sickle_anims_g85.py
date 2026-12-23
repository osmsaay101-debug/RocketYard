"""G-85: how the others see a prisoner with the sickle: three body clips on the 65-bone prisoner skeleton.

Anim_Prisoner_V3_Sickle_Hold     2.6 s loop: the sickle hangs ready beside his right thigh, the left hand holds the shoulder strap of the basket on his
                                 back; one breath, the weight goes over, the thumb rubs along the handle, once he turns the blade in his hand and back
Anim_Prisoner_V3_Sickle_Swing    0.80 s: wound up low on his right, a level forehand cut to his left, the left hand sweeps the falling stalks aside
Anim_Prisoner_V3_Sickle_Swing_B  0.80 s: deeper, wider; the left hand reaches out first, holds a bunch, the blade goes through below it, he throws it off

Both swings start and end in the pose of Hold at time 0 and pass through it with the same speed (GLIDE), so that they can follow each other in any order.
The blade meets the corn 0.30 s after the start. In the game all three lie over the clip of the legs from the bone Spine up, so the hips hardly move here.
Sickle's space as in the game (cm): origin middle of the right fist, handle along +Z (thumb), the edge looks to +X (where the knuckles point): the
frame of FRYHandRig::BodyGrip. World space as in build_push_anims_g73.py: he faces -Y, his left is +X, floor z = 0, metres.

  blender -b --factory-startup -P Tools/Blender/build_sickle_anims_g85.py -- [clip=hold|a|b] [export=0] [out=<folder: sheets and numbers>] [who=Zargana] [px=300]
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
import build_saw_anims_g84 as S84  # noqa: E402
import build_vacuum_anims_g83 as V83  # noqa: E402
from build_push_anims_g73 import A, SIDES, TAU, X, Z, H, RC, Body, Pose, base, curve, cyc, euler, material, rot, smooth, unit  # noqa: E402
from build_vacuum_anims_g83 import G50, Fist, Machine, bump, clip_locals, machine_of, mixed, squeezed, world_of, wrist_bend  # noqa: E402

O, PRE, CX = RC.O, base.PRE, RC.CX
N = types.SimpleNamespace
MESH = os.path.join(base.ROOT, "SourceArt", "Art", "Tools", "Sickle", "SM_Tool_Sickle.fbx")
FPS, HOLD_N, SWING_N, HIT = 30, 78, 24, .30
ORDER = ("Pinky", "Ring", "Middle", "Index", "Thumb")
# the crescent, (x, z) in the sickle's space: its back and its edge, from the handle to the tip
BACK = A((-1.2, 8), (-4.8, 14), (-7.6, 21), (-7.4, 29), (-3.2, 36.5), (4, 41), (12.5, 41.6), (21, 38), (30, 30))
EDGE = A((1.2, 9), (-1.2, 14), (-3.4, 21), (-3.2, 28), (.2, 33.6), (6, 37), (13, 37.8), (21, 35.6), (30, 30))
TIP, BELLY = A(30, 0, 30), A(9.5, 0, 37.6)                                                          # of the edge


# ------------------------------------------------------------------------------------------------ small maths
def spline(t, y, v0, v1):
    """Cubic spline through the keys with given speeds at both ends: no jumps in the acceleration. -> function"""
    t, y = np.array(t, np.float64), np.array(y, np.float64)
    h, n = np.diff(t), len(t)
    M, r = np.zeros((n, n)), np.zeros(n)
    M[0, 0] = M[-1, -1] = 1
    r[0], r[-1] = v0, v1
    for i in range(1, n - 1):
        a, b = 1 / h[i - 1], 1 / h[i]
        M[i, i - 1:i + 2] = a, 2 * (a + b), b
        r[i] = 3 * (a * a * (y[i] - y[i - 1]) + b * b * (y[i + 1] - y[i]))
    m = np.linalg.solve(M, r)

    def at(q):
        q = min(max(q, t[0]), t[-1])
        i = min(int(np.searchsorted(t, q, "right")) - 1, n - 2)
        s = (q - t[i]) / h[i]
        return float((2 * s**3 - 3 * s**2 + 1) * y[i] + (s**3 - 2 * s**2 + s) * h[i] * m[i] + (-2 * s**3 + 3 * s**2) * y[i + 1] + (s**3 - s**2) * h[i] * m[i + 1])
    return at


def catch(t, at, rise, fade):
    """0 before at, 1 after rise, gone after fade, without a kink"""
    s = t - at
    return smooth(s / rise) * (1 - smooth((s - rise) / fade)) if s > 0 else 0.


def sickle_frame(az, up, turn):
    """Handle to az degrees left of forward and up degrees over level; turn: 0 = edge to his left and level (palm up), 90 = edge down (thumb forward)"""
    u = rot(Z, az) @ rot(X, -up) @ A(0, -1, 0)
    l = rot(Z, az) @ X
    f = math.cos(math.radians(turn)) * l + math.sin(math.radians(turn)) * np.cross(u, l) * -1
    if f @ A(0, 0, 1) > 0 and 45 < turn < 135:
        raise ValueError("edge up")
    return f, u


def frame_angles(f, u):
    az, up = math.degrees(math.atan2(u[0], -u[1])), math.degrees(math.asin(u[2]))
    l = rot(Z, az) @ X
    return az, up, math.degrees(math.atan2(f @ -np.cross(u, l), f @ l))


# ------------------------------------------------------------------------------------------------ one body from its numbers
class Holder:
    def __init__(self, body):
        self.b = body
        self.right, self.left = Fist(body, -1, (.017, .017), "right"), Fist(body, 1, (.020, .0125), "left")
        self.grip = self.right.close()
        self.strap = self.left.close()
        self.strap["Thumb"] = (6, 14, -6, 18, 26)                                                  # hooked in behind the strap
        self.strap["Index"] = tuple(a + b for a, b in zip(self.strap["Index"], (-6, -8, -5, 0)))
        o = H.POSES
        self.open = {f: tuple(o["open"][f]) for f in o["open"]}
        self.soft = mixed(o["open"], o["cup"], .55)
        self.bunch = self.left.close(more={f: .009 for f in H.FING})

    def torso(self, c):
        b, r = self.b, self.b.joint
        P = Pose(b)
        P.move(A(*c.hips) - r("Hips"))
        for n in ("pelvis", "spine", "waist", "chest", "neck", "head"):
            P.face(dict(pelvis="Hips", spine="Spine", waist="Spine1", chest="Spine2", neck="Neck", head="Head")[n], euler(*getattr(c, n)))
        C = euler(*c.chest)
        for side, s in SIDES:
            f, u = (c.bl, c.br)[s < 0]
            P.turn(side + "Shoulder", C @ rot(Z, -s * f) @ rot(rot(Z, -s * f) @ A(0, 1, 0), -s * u) @ C.T)
        return P

    def pose(self, c):
        """c: hips (x, y, z); pelvis, spine, waist, chest, neck, head (pitch, yaw, roll); bl, br: blades (forward, up); o, ang: right fist and the way the
        sickle lies; tie: 1 = the left fist is on the strap (S: place, thumb, knuckles in the axes of the chest at rest), 0 = at lo with lt, lk;
        el, er: where the elbows go; right, left: fingers"""
        P = self.torso(c)
        f, u = sickle_frame(*c.ang)
        RR = self.right.turn(u, f)
        i = self.b.ix["Spine2"]
        D = P.G[i] @ self.b.inv[i]
        at, th, kn = D[:3, :3] @ STRAP[0] + D[:3, 3], D[:3, :3] @ STRAP[1], D[:3, :3] @ STRAP[2]
        k = min(max(c.tie, 0), 1)
        at = c.lo + (at - c.lo) * k
        RL0, RL1 = self.left.turn(unit(A(*c.lt)), unit(A(*c.lk))), self.left.turn(unit(th), unit(kn))
        q = Matrix(RL0.tolist()).to_quaternion().slerp(Matrix(RL1.tolist()).to_quaternion(), k)
        RL = np.array(q.to_matrix())
        full = (P.arm("Right", A(*c.o) - RR @ self.right.centre, RR, A(*c.er)), P.arm("Left", at - RL @ self.left.centre, RL, A(*c.el)))
        P.fingers("Right", c.right)
        P.fingers("Left", c.left)
        me = N(b=self.b)
        for side, s in SIDES:
            ball, pitch, toe, out, knee = c.feet[s]
            P73.Pusher.foot(me, P, side, s, A(*ball), pitch, toe, out, knee=knee)
        return P, full


# ------------------------------------------------------------------------------------------------ motion
FEET = {1: ((.185, -.150, 0), 0, 0, 11, .02), -1: ((-.185, -.055, 0), 0, 0, 17, 0)}
STRAP = A(.112, -.172, 1.046), unit(A(.32, -.10, .94)), unit(A(-.84, -.30, .26))                   # left fist round the strap, chest at rest
READY = dict(hips=(0, .070, .718), pelvis=(0, 0, 0), spine=(1.5, -1.5, -.5), waist=(3, -4, -1.5), chest=(5, -6, -2.5), neck=(4, -3.5, -1.5), head=(3, -1, 0),
             bl=(20, 5), br=(-2, -2), o=(-.385, -.040, .575), ang=(-16, 20, 92), tie=(1,), lo=(.112, -.24, 1.07), lt=(.32, -.10, .94), lk=(-.84, -.30, .26), el=(1.1, -.05, -.85), er=(-.70, .70, -.25))


def ready(p):
    """Numbers of Hold at the phase p"""
    k = {n: np.array(v, np.float64) for n, v in READY.items()}
    b = curve([(0, .10), (.16, .60), (.38, 1), (.46, .96), (.70, .15), (.86, 0), (.95, .03)], p)                 # the breath
    late = curve([(0, .10), (.16, .60), (.38, 1), (.46, .96), (.70, .15), (.86, 0), (.95, .03)], p - .045)
    over = curve([(0, -.55), (.20, -.95), (.40, -.30), (.62, .85), (.80, 1), (.93, 0)], p)                       # the weight goes to his left foot and back
    turn = curve([(0, 0), (.47, 0), (.565, .92), (.62, 1), (.68, .90), (.79, -.07), (.86, 0), (.96, 0)], p)      # the blade turns in his hand
    k["hips"] += (.011 * over, .002 * cyc(p, .4), -.0025 * abs(over) + .0012 * b)
    k["pelvis"] += (0, .8 * over, .9 * over)
    k["spine"] += (-.4 * b, .5 * over, .2 * over)
    k["waist"] += (-.8 * b, .4 * over, -.5 * over)
    k["chest"] += (-2.2 * b, -.5 * over, -1.1 * over - .5 * turn)
    look = bump(p, .44, .56, .66, .80)
    k["neck"] += (-1.0 * late + 3.5 * look, -4 * look + 1.0 * cyc(p, .15), .4 * over)
    k["head"] += (-1.0 * late + 9.0 * look, -11 * look + 2.4 * cyc(p, .15) * (1 - look), .7 * over - 1.5 * look)     # down at the blade, once
    k["bl"] += (-.8 * b, 2.6 * late)
    k["br"] += (-1.0 * b + .8 * turn, 2.6 * late + 1.2 * turn)
    swing = cyc(p, .30) * .6 + cyc(p, .72, 2) * .25
    k["o"] += (.007 * over - .003 * late, -.006 * swing - .004 * turn, .0085 * late + .006 * turn + .0012 * cyc(p, .2, 3))
    k["ang"] += (1.6 * swing - 27 * turn, 2.2 * cyc(p, .38) + .6 * cyc(p, .1, 3) + 4 * turn, 1.5 * cyc(p, .55) - 9 * turn)
    k["el"] += (0, 0, .05 * late)
    k["er"] += (-.03 * late, 0, -.05 * turn)
    return k


GLIDE = dict(chest=(8, -190, -10), waist=(6, -105, -7), spine=(2, -45, -3), neck=(5, -75, -4), head=(3, -14, 0), o=(-1.5, 1.8, 0), ang=(-420, -40, 0), br=(-70, 10), bl=(30, 0), er=(4.5, 4.5, 0))


def swing(keys, hands):
    """keys: {channel: [(time, value or None ...)]}: the numbers of a swing between Hold and Hold. hands(h, t, c) gives the fingers"""
    first, tracks = ready(0.), {}
    for n, v in first.items():
        for i, y in enumerate(v):
            k = [(q[0], q[1 + i]) for q in keys.get(n, []) if q[1 + i] is not None]
            g = GLIDE.get(n, (0,) * len(v))[i] if k else 0.
            tracks[n, i] = spline([0.] + [a for a, _ in k] + [SWING_N / FPS], [y] + [b for _, b in k] + [y], g, g) if k else (lambda t, y=y: y)

    def at(h, p):
        t = p * SWING_N / FPS
        c = N(**{n: A(*[tracks[n, i](t) for i in range(len(v))]) for n, v in first.items()})
        c.tie = c.tie[0]
        hands(h, t, c)
        c.feet = FEET
        return c
    return at


def lagged(fn, t, lag=.011):
    return {f: fn(t - i * lag) for i, f in enumerate(ORDER)}


def hold(h, p):
    k = ready(p)
    c = N(**k)
    c.tie = 1.
    turn = lambda q: curve([(0, 0), (.45, 0), (.53, 1), (.60, .55), (.67, .9), (.78, 0), (.9, 0)], q)            # the fingers give way while the handle turns
    rub = .5 - .5 * math.cos(TAU * 2 * (p - .07) / .30) if .07 < p < .37 else 0.                                   # the thumb goes up and down the handle twice
    a = squeezed(h.grip, 1.5 * cyc(p, .85), {f: .42 * turn(p - i * .02) for i, f in enumerate(ORDER[:4])})
    t = a["Thumb"]
    a["Thumb"] = (t[0] - 9 * rub, t[1] + 11 * rub, t[2], t[3] - 11 * rub, t[4] - 24 * rub)
    c.right = a
    tug = curve([(0, .1), (.30, 0), (.40, 1), (.52, .3), (.8, 0)], p)                                              # he pulls at the strap once
    c.left = squeezed(h.strap, 3.5 * tug, {f: .55 * bump(p - i * .018, .80, .85, .87, .95) for i, f in enumerate(ORDER[:4])})
    c.feet = FEET
    return c


def grips(h, t, c, hard):
    """The right hand: firm through the cut, a jerk at the hit, loose on the way back"""
    g = 7 * smooth((t - .10) / .12) * (1 - smooth((t - .50) / .16)) + 5 * catch(t, HIT - .01, .05, .10)
    c.right = squeezed(h.grip, g * hard, {f: .16 * bump(t - i * .012, .60, .67, .70, .79) for i, f in enumerate(ORDER[:4])})


def hit(c, t, k):
    """The corn holds the blade back for a moment: the wrist gives, then the shoulder; then it goes on"""
    a, b = catch(t, HIT, .036, .070), catch(t, HIT + .020, .045, .10)
    c.ang += A(-5.5 * k * a, .8 * k * a, 1.6 * k * a)
    c.o += A(-.016 * k * a, .008 * k * a, .002 * k * a)
    c.br += A(-3.5 * k * b, 1.5 * k * b)
    c.chest += A(1.2 * k * b, -1.6 * k * b, 0)


def hands_a(h, t, c):
    hit(c, t, 1.)
    grips(h, t, c, 1.)
    free = lambda q: smooth((q - .30) / .09) * (1 - smooth((q - .68) / .10))
    brush = lambda q: bump(q, .40, .48, .56, .66)
    w, b = lagged(free, t), lagged(brush, t)
    c.left = mixed(mixed(h.strap, h.open, w), h.soft, {f: .8 * b[f] * w[f] for f in b})


def hands_b(h, t, c):
    hit(c, t, 1.25)
    grips(h, t, c, 1.15)
    free = lambda q: smooth((q - .02) / .08) * (1 - smooth((q - .69) / .10))
    fist = lambda q: bump(q, .19, .27, .49, .56)
    w, b = lagged(free, t), lagged(fist, t, .008)
    c.left = mixed(mixed(h.strap, h.open, w), h.bunch, {f: b[f] * w[f] for f in b})


T_A = dict(
    spine=[(.15, 6, -11, -2), (.23, 11, -5, -1.5), (.30, 13, 4, -1), (.37, 13, 9.5, 0), (.44, 12, 12.5, .6), (.52, 10, 13.5, 1), (.63, 7, 7, .5)],
    waist=[(.15, 12, -25, -4), (.23, 22, -10, -3), (.30, 26, 9, -2), (.37, 26, 21, -.5), (.44, 24, 27, 1), (.52, 20, 29, 2), (.63, 13, 15, 1)],
    chest=[(.15, 17, -39, -7), (.23, 32, -14, -6), (.30, 38, 14, -4), (.37, 38, 33, -1), (.44, 35, 43, 1.5), (.52, 29, 47, 3), (.63, 18, 24, 2)],
    neck=[(.15, 11, -20, -3), (.23, 20, -8, -3), (.30, 23, 7, -2), (.40, 22, 19, 0), (.51, 18, 24, 2), (.63, 11, 13, 1)],
    head=[(.15, 8, -4, 0), (.30, 12, 0, -1), (.44, 11, 5, 0), (.55, 8, 7, 1), (.66, 6, 4, 0)],
    br=[(.15, -14, 3), (.23, 4, 0), (.30, 24, -2), (.40, 31, 0), (.51, 32, 3), (.64, 14, 4)],
    bl=[(.15, 26, 4), (.30, 12, 5), (.44, -4, 8), (.55, -8, 9), (.68, 12, 6)],
    o=[(.08, -.470, .040, .620), (.155, -.507, .032, .655), (.23, -.405, -.275, .668), (.30, -.095, -.530, .700), (.37, .125, -.505, .715), (.44, .235, -.440, .750), (.53, .235, -.395, .790), (.62, .080, -.410, .785), (.70, -.180, -.372, .665), (.755, -.325, -.205, .600)],
    ang=[(.08, -65, 6, 55), (.155, -106, -2, 21), (.23, -84, -8, 14), (.30, -29, -8, 16), (.37, -2, -7, 15), (.44, 11, -4, 14), (.53, 22, 3, 20), (.62, 17, 8, 38), (.70, 6, 13, 63), (.755, -3, 17, 82)],
    er=[(.08, -.12, .99, -.10), (.155, .40, .76, -.45), (.23, -.20, .80, -.56), (.30, -.60, .50, -.62), (.37, -.72, .37, -.58), (.44, -.78, .12, -.60), (.53, -.89, -.20, -.42), (.62, -.92, -.14, -.37), (.71, -.98, .14, .03)],
    tie=[(.28, 1), (.37, .15), (.44, 0), (.61, 0), (.72, .82)],
    lo=[(.28, .165, -.320, .975), (.36, .230, -.350, .970), (.44, .430, -.270, .950), (.52, .560, -.080, .920), (.60, .540, -.020, .915), (.70, .290, -.165, .985)],
    lt=[(.38, .10, -.25, .95), (.46, .10, -.35, .92), (.56, .20, -.62, .75), (.70, .30, -.20, .93)],
    lk=[(.38, -.20, -.95, .05), (.46, .60, -.80, -.05), (.56, .92, -.35, -.10), (.70, -.35, -.85, .15)],
    el=[(.40, .85, .35, -.80), (.55, .45, .85, -.80), (.70, .75, .45, -.90)],
)
T_B = dict(
    spine=[(.13, 9, -12, 1), (.23, 16, -7, 0), (.30, 20, 3, -.5), (.37, 20, 9.5, -1), (.44, 18, 13.5, -1.2), (.52, 14, 15, -1.5), (.64, 8, 8, -.5)],
    waist=[(.13, 18, -28, 2), (.23, 32, -14, 0), (.30, 39, 7, -1), (.37, 39, 20.5, -1.6), (.44, 34, 29, -2.4), (.52, 27, 32.5, -3), (.64, 15, 17, -1)],
    chest=[(.13, 26, -42, 3), (.23, 46, -21, 0), (.30, 56, 12, -2), (.37, 55, 33, -3.4), (.44, 48, 46, -5), (.52, 38, 51, -6), (.64, 21, 27, -3)],
    neck=[(.13, 16, -21, 1), (.23, 28, -11, 0), (.30, 33, 6, -1), (.40, 31, 20, -2), (.52, 23, 26, -3), (.64, 13, 14, -1)],
    head=[(.13, 11, -5, 0), (.30, 16, 0, 0), (.44, 15, 6, -1), (.56, 10, 9, -2), (.68, 6, 5, 0)],
    br=[(.13, -16, 5), (.23, 2, 1), (.30, 27, -4), (.40, 34, -2), (.52, 35, 4), (.65, 15, 5)],
    bl=[(.10, 30, 5), (.22, 34, 4), (.34, 14, 8), (.46, -8, 12), (.56, -14, 10), (.70, 10, 6)],
    o=[(.08, -.472, .045, .620), (.155, -.495, .030, .672), (.23, -.420, -.275, .668), (.30, -.115, -.495, .635), (.37, .120, -.508, .640), (.44, .232, -.465, .675), (.53, .255, -.405, .742), (.62, .110, -.420, .760), (.70, -.170, -.378, .660), (.755, -.320, -.210, .598)],
    ang=[(.08, -71, 6, 56), (.155, -110, -2, 24), (.23, -80, -13, 20), (.30, -29, -14, 17), (.37, -3, -13, 15), (.44, 9, -4, 13), (.53, 24, 7, 15), (.62, 18, 12, 34), (.70, 7, 14, 62), (.755, -3, 17, 82)],
    er=[(.08, -.05, .99, -.10), (.155, .40, .80, -.42), (.23, -.15, .82, -.56), (.30, -.60, .58, -.54), (.37, -.73, .42, -.54), (.44, -.82, .16, -.54), (.53, -.86, -.20, -.46), (.62, -.89, -.15, -.43), (.71, -.98, .14, .03)],
    tie=[(.035, .80), (.11, .10), (.18, 0), (.60, 0), (.72, .82)],
    lo=[(.10, .200, -.430, .980), (.20, .190, -.580, .870), (.28, .200, -.560, .830), (.36, .340, -.460, .870), (.44, .490, -.280, .950), (.53, .590, -.030, 1.020), (.61, .500, -.010, 1.020), (.70, .290, -.160, 1.030)],
    lt=[(.12, .20, -.25, .95), (.28, .05, -.30, .95), (.40, .10, -.30, .92), (.50, .20, -.45, .85), (.60, .35, -.35, .85), (.70, .30, -.20, .93)],
    lk=[(.12, -.30, -.95, .10), (.28, -.25, -.95, .05), (.40, .45, -.88, .05), (.50, .90, -.40, .10), (.60, .75, -.62, .15), (.70, -.35, -.85, .15)],
    el=[(.20, .95, .05, -.60), (.40, .80, .60, -.75), (.55, .45, .95, -.60), (.70, .75, .45, -.90)],
)
CLIPS = {"hold": ("Anim_Prisoner_V3_Sickle_Hold", hold, HOLD_N), "a": ("Anim_Prisoner_V3_Sickle_Swing", swing(T_A, hands_a), SWING_N), "b": ("Anim_Prisoner_V3_Sickle_Swing_B", swing(T_B, hands_b), SWING_N)}


def build(h, key):
    name, fn, n = CLIPS[key]
    G, full = [], []
    for i in range(n):
        P, f = h.pose(fn(h, i / n))
        G.append(P.G)
        full.append(f)
    G.append((G[0] if key == "hold" else h.pose(hold(h, 0.))[0].G).copy())
    full = np.array(full)
    if O.get("v"):
        print("REACH", key, " ".join("%.2f/%.2f" % tuple(x) for x in full))
    print("%s: arms straight right %.3f..%.3f left %.3f..%.3f" % (name, full[:, 0].min(), full[:, 0].max(), full[:, 1].min(), full[:, 1].max()))
    return np.array(G)


# ------------------------------------------------------------------------------------------------ looking and measuring
def fine(L, times):
    """The clip between its frames as the engine shows it: every bone turned straight on from key to key"""
    n, out = len(L) - 1, []
    Q = [[Matrix(m[:3, :3].tolist()).to_quaternion() for m in f] for f in L]
    for t in times:
        i = min(int(t * FPS), n - 1)
        a = t * FPS - i
        F_ = L[i] * (1 - a) + L[i + 1] * a
        for b in range(L.shape[1]):
            F_[b, :3, :3] = np.array(Q[i][b].slerp(Q[i + 1][b], a).to_matrix())
        out.append(F_)
    return np.array(out)


def twist(body, g, bone, child):
    """Degrees a bone is turned about its own length against the one it hangs on, from the rest pose"""
    i, j, k = body.ix[bone], body.par[body.ix[bone]], body.ix[child]
    R = g[i, :3, :3] @ body.rest[i, :3, :3].T
    Rp = g[j, :3, :3] @ body.rest[j, :3, :3].T
    q = Matrix((Rp.T @ R).tolist()).to_quaternion()
    ax = unit(body.rest[k, :3, 3] - body.rest[i, :3, 3])
    t = 2 * math.degrees(math.atan2(A(q.x, q.y, q.z) @ ax, q.w))
    return (t + 180) % 360 - 180


def elbow(body, g, side):
    a, b, c = (g[body.ix[side + n], :3, 3] for n in ("Arm", "ForeArm", "Hand"))
    return 180 - math.degrees(math.acos(np.clip(unit(a - b) @ unit(c - b), -1, 1)))


def crescent():
    """The blade and the handle as a mesh in the sickle's space, cm: (points, faces)"""
    V, F_ = [], []
    n = 33
    s = np.linspace(0, len(BACK) - 1, n)
    f = lambda K: np.stack([[spline(range(len(K)), K[:, a], K[1, a] - K[0, a], K[-1, a] - K[-2, a])(q) for q in s] for a in (0, 1)], 1)
    b, e = f(BACK), f(EDGE)
    for i in range(n):
        w = .32 * (1 - .6 * i / (n - 1))
        m = b[i] * .6 + e[i] * .4
        V += [(b[i][0], 0, b[i][1]), (m[0], w, m[1]), (e[i][0], 0, e[i][1]), (m[0], -w, m[1])]
        if i:
            k = 4 * i
            F_ += [(k - 4 + a, k - 4 + (a + 1) % 4, k + (a + 1) % 4, k + a) for a in range(4)]
    k, seg = len(V), 14
    for z, r in ((-9, 1.5), (-8.4, 2.0), (-6, 1.75), (0, 1.65), (5, 1.7), (7.6, 1.75), (8.6, 1.3)):
        V += [(r * math.cos(a * TAU / seg), r * math.sin(a * TAU / seg), z) for a in range(seg)]
    F_ += [(k + i * seg + a, k + i * seg + (a + 1) % seg, k + (i + 1) * seg + (a + 1) % seg, k + (i + 1) * seg + a) for i in range(6) for a in range(seg)]
    F_ += [tuple(range(k, k + seg))[::-1], tuple(range(k + 6 * seg, k + 7 * seg))]
    return np.array(V, np.float64), F_


def load_sickle():
    """The real one if it is there, else the crescent of the sheet. Objects in (forward, left, up) metres"""
    if os.path.exists(MESH) and O.get("real", "1") == "1":
        old, obs = set(bpy.data.objects), []
        bpy.ops.import_scene.fbx(filepath=MESH)
        bc = sorted(glob.glob(os.path.join(os.path.dirname(MESH), "**", "*BC*.png"), recursive=True))
        for o in [o for o in bpy.data.objects if o not in old]:
            if o.type != "MESH" or o.name.startswith("UCX") or "LOD1" in o.name or "LOD2" in o.name:
                bpy.data.objects.remove(o)
                continue
            o.data.transform(o.matrix_world)
            o.parent, o.matrix_world = None, Matrix()
            for s in o.material_slots:
                s.material = material(bc[0] if bc else None, (.6, .62, .65, 1))
            q = np.array([v.co for v in o.data.vertices]) * 100
            print("SICKLE", o.name, len(q), "x %.1f..%.1f left %.1f..%.1f z %.1f..%.1f; tip" % tuple(v for a in range(3) for v in (q[:, a].min(), q[:, a].max())), q[q[:, 0].argmax()].round(1))
            obs.append(o)
        return obs, True
    V, F_ = crescent()
    me = bpy.data.meshes.new("sickle")
    me.from_pydata((V * A(1, -1, 1) * .01).tolist(), [], [f[::-1] for f in F_])
    me.materials.append(material(None, (.62, .66, .70, 1)))
    me.materials.append(material(None, (.42, .24, .10, 1)))
    for p in me.polygons:
        p.material_index = int(min(p.vertices) >= 132)
    o = bpy.data.objects.new("sickle", me)
    bpy.context.scene.collection.objects.link(o)
    return [o], False


def tree_of(obs):
    V, F_ = [], []
    for o in obs:
        k = len(V)
        V += [Vector((v.co.x * 100, -v.co.y * 100, v.co.z * 100)) for v in o.data.vertices]
        F_ += [tuple(i + k for i in p.vertices) for p in o.data.polygons if min(V[i + k][2] for i in p.vertices) > -10]      # without the leather loop
    q = np.array(V)
    return BVHTree.FromPolygons(V, F_), q


def measure(h, L, title, tree, pts, swinging):
    body, lines = h.b, []
    say = lambda t: (lines.append(t), print("NUM", t))
    G = world_of(body, L)
    n = len(G) - 1
    own = np.array([x[len(PRE):] for x in body.names])[body.owner]
    arm = np.array(["Arm" in o or "Hand" in o for o in own])
    rh = np.array([o.startswith("RightHand") or o == "RightForeArm" for o in own])
    if swinging:
        T = np.arange(0, n / FPS + 1e-6, 1 / 240)
        ms = [machine_of(h, g) for g in world_of(body, fine(L, T))]
        mid = G[:, body.ix["Hips"], :3, 3].mean(0)
        tip, belly = np.array([m.at(TIP) for m in ms]), np.array([m.at(BELLY) for m in ms])
        E = np.array([[m.at((x, 0, z)) for x, z in EDGE] for m in ms])
        def cross(q):
            i = [i for i in range(len(T) - 1) if q[i, 0] < mid[0] <= q[i + 1, 0] and q[i, 1] < mid[1]]
            return T[i[0]] + (mid[0] - q[i[0], 0]) / (q[i[0] + 1, 0] - q[i[0], 0]) / 240 if i else float("nan")
        sp = np.linalg.norm(np.diff(tip, axis=0), axis=1) * 240
        c = [cross(E[:, i]) for i in range(2, len(EDGE))]
        k = int(round(.30 * 240))
        cut = (T >= .20) & (T <= .42)
        lo = np.array([[(m.o + p @ m.M.T * .01)[2] for p in (A(0, 0, 0), BELLY, TIP)] for m in ms]) * 100
        al = np.array([math.degrees(math.asin(np.clip(m.r[2], -1, 1))) for m in ms])
        v = np.gradient(belly, 1 / 240, axis=0)
        lead = [math.degrees(math.acos(np.clip(unit(v[i]) @ ms[i].f, -1, 1))) for i in np.where(cut)[0]]
        say("%s: the edge passes his middle: tip %.3f s, then towards the handle %s; at 0.30 s the tip is %.0f cm before his middle, %.0f to his left, the belly of the edge %.0f and %.0f" % (
            title, c[-1], " ".join("%.3f" % x for x in c[-2::-1]), (mid[1] - tip[k, 1]) * 100, (tip[k, 0] - mid[0]) * 100, (mid[1] - belly[k, 1]) * 100, (belly[k, 0] - mid[0]) * 100))
        say("  tip: fastest %.1f m/s at %.2f s, at the hit %.1f, slowest after it %.1f (0.30..0.37); farthest before him %.0f cm; from %.0f right to %.0f left; edge against its way %.0f..%.0f degrees" % (
            sp.max(), T[sp.argmax()], sp[k - 1], sp[k:k + 17].min(), (mid[1] - tip[:, 1].min()) * 100, -(tip[:, 0].min() - mid[0]) * 100, (tip[:, 0].max() - mid[0]) * 100, min(lead), max(lead)))
        say("  height in the cut (0.20..0.42 s) fist %.0f..%.0f belly %.0f..%.0f tip %.0f..%.0f cm; the whole clip: lowest point of the edge %.0f; blade off level %.0f..%.0f degrees" % (
            tuple(f(lo[cut, i]) for i in range(3) for f in (np.min, np.max)) + (E[..., 2].min() * 100, 90 - np.abs(al[cut]).max(), 90 - np.abs(al[cut]).min())))
        say("  tip speed every 1/60 s: " + " ".join("%.1f" % x for x in sp[::4]))
        acc = np.linalg.norm(np.diff(np.array([m.o for m in [machine_of(h, g) for g in G]]), 2, axis=0), axis=1) * FPS * FPS
        say("  fist: acceleration a frame, m/s2: %s" % " ".join("%.0f" % x for x in acc))
    W = {s: np.array([wrist_bend(body, g, s) for g in G]) for s in ("Right", "Left")}
    r = lambda v: "%.0f..%.0f" % (min(v), max(v))
    say("  %s: " % title + "; ".join("%s wrist up/down %s, to the thumb %s, forearm twist %s, hand twist %s, elbow %s, upper arm twist %s" % (
        s, r(W[s][:, 0]), r(W[s][:, 1]), r([twist(body, g, s + "ForeArm", s + "Hand") for g in G]), r([twist(body, g, s + "Hand", s + "HandMiddle1") for g in G]), r([elbow(body, g, s) for g in G]), r([twist(body, g, s + "Arm", s + "ForeArm") for g in G])) for s in ("Right", "Left")))
    if swinging and "over" not in title:
        for s in ("Right", "Left"):
            say("    %s frame: wrist %s | twist arm/fore/hand %s | elbow %s" % (s, " ".join("%d/%d" % tuple(np.round(x)) for x in W[s]), " ".join("%d/%d/%d" % (twist(body, g, s + "Arm", s + "ForeArm"), twist(body, g, s + "ForeArm", s + "Hand"), twist(body, g, s + "Hand", s + "HandMiddle1")) for g in G), " ".join("%d" % elbow(body, g, s) for g in G)))
    near, floor = {}, 99
    for f in range(0, n, 1 if swinging else 6):
        S, m = body.skin(G[f]), machine_of(h, G[f])
        q = m.local(S)
        close = (np.abs(q - A(10, 0, 18)) < A(60, 40, 60)).all(1) & ~rh
        for k, sel in (("trunk", ~arm & np.char.startswith(own.astype(str), "Spine") | (own == "Hips")), ("legs", np.char.find(own.astype(str), "Leg") >= 0), ("head", (own == "Head") | (own == "Neck")), ("left arm", arm & np.char.startswith(own.astype(str), "Left")), ("right upper arm", own == "RightArm")):
            for v in q[close & sel][::3]:
                d = tree.find_nearest(Vector(v), 60)[3]
                if d is not None and d < near.get(k, (99, 0))[0]:
                    near[k] = (d, f)
        floor = min(floor, (m.o + pts @ m.M.T * .01)[:, 2].min() * 100)
    say("  sickle to the skin, cm (frame): %s; to the floor %.0f" % (", ".join("%s %.1f (%d)" % (k, *v) for k, v in near.items()), floor))
    trunk = TRI[~arm[TRI].any(1) & ~np.isin(own[TRI], ("LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase")).any(1)]
    worst = {}
    for f in range(0, n, 2 if swinging else 13):
        S = body.skin(G[f])
        bv = BVHTree.FromPolygons([Vector(v) for v in S], trunk.tolist())
        for k in ("LeftForeArm", "LeftHand", "RightForeArm", "RightHand"):
            sel = np.where(np.char.startswith(own.astype(str), k))[0][::6]
            w = S84.inside(S[sel], S[trunk].astype(np.float32))
            for q in S[sel][w > .5]:
                d = bv.find_nearest(Vector(q))[3] * 100
                if d > worst.get(k, (0, 0))[0]:
                    worst[k] = (d, f, int((w > .5).sum()))
    say("  arms in the trunk, head or legs, cm (frame, points): %s" % (", ".join("%s %.1f (%d, %d)" % (k, *v) for k, v in worst.items()) or "none"))
    return lines


TRI = None
VIEWS = [((.12, -1, .10), (0, -.30, .88), 2.15, .82), ((1, -.12, .10), (0, -.30, .88), 2.15, .82)]
MORE = [((-1, -.25, .15), (0, -.30, .88), 2.15, .82), ((-.55, 1, .45), (0, -.20, .88), 2.15, .82), ((0, -.35, 1), (0, -.35, .80), 2.15, .9)]
CLOSE = [((.30, -1, .15), (-.05, -.30, .92), .95, .9), ((.9, -.6, .4), (.10, -.20, 1.0), .60, .9), ((-1, -.35, .10), (-.36, -.10, .62), .60, .9), ((-.4, -1, .6), (-.36, -.10, .62), .60, .9)]

if __name__ == "__main__":
    keys = O["clip"].split(",") if "clip" in O else list(CLIPS)
    rig = RC.Rig()                                                                                 # starts an empty file
    who = O.get("who", "Prisoner_G50_1").split(",")
    path = lambda w: os.path.join(base.ROOT, "SourceArt", "Art", "Characters", "Rigged", "SK_Prisoner_V3_Clean.fbx") if w == "V3" else os.path.join(G50, "SK_%s.fbx" % w)
    if O.get("export", "1") == "1":
        h = Holder(Body(path("Prisoner_G50_1")))
        for k in keys:
            G = build(h, k)
            G[:, :, 0, 3] += CX                                                                    # his hips where the other clips have them
            rig.write(G, CLIPS[k][0])
    if "out" in O:
        bpy.data.objects.remove(rig.arm)
        out = os.path.abspath(O["out"])
        os.makedirs(out, exist_ok=True)
        obs, real = load_sickle()
        tree, pts = tree_of(obs)
        for w in who:
            body = Body(path(w))
            h, lines = Holder(body), []
            body.mesh.calc_loop_triangles()
            TRI = np.array([t.vertices[:] for t in body.mesh.loop_triangles])
            under = {n: clip_locals(body, "Anim_Prisoner_V3_" + n) for n in O.get("under", "").split(",") if n}
            for k in keys:
                name, _, n = CLIPS[k]
                L = clip_locals(body, name)
                G = world_of(body, L)
                if O.get("num", "1") == "1":
                    d = np.abs(G[0] - G[-1])
                    lines.append("%s on %s (%s sickle): first against last frame %.3f mm; hips move %.1f cm" % (name, w, "real" if real else "drawn", d[:, :3, 3].max() * 1000, np.ptp(G[:, body.ix["Hips"], :3, 3], 0).max() * 100))
                    lines += measure(h, L, k, tree, pts, k != "hold")
                    for u, U in under.items():
                        I = U[np.arange(n + 1) % (len(U) - 1)].copy()
                        s = body.kids[body.ix["Spine"]]
                        I[:, s] = L[:, s]
                        lines += measure(h, I, "%s over %s" % (k, u), tree, pts, k != "hold")
                show = G
                if "on" in O:
                    I = under[O["on"]][np.arange(n + 1) % (len(under[O["on"]]) - 1)].copy()
                    s = body.kids[body.ix["Spine"]]
                    I[:, s] = L[:, s]
                    show = world_of(body, I)
                fr = [int(x) for x in O["frames"].split(",")] if "frames" in O else [round(n * i / 12) for i in range(12)] if k != "hold" else [round(n * i / 8) for i in range(8)]
                if "sheet" in O:
                    V83.pictures(h, show, fr, os.path.join(out, "%s_%s%s.png" % (k, w, "_on" + O["on"] if "on" in O else "")), obs, int(O.get("px", 260)), VIEWS + (MORE if O["sheet"] == "all" else []), w if w != "V3" else "SK_Prisoner_V3")
                if "close" in O:
                    V83.pictures(h, show, [int(x) for x in O["close"].split(",")], os.path.join(out, "%s_%s_close.png" % (k, w)), obs, 520, CLOSE, w)
            if lines:
                with open(os.path.join(out, "numbers_%s.txt" % w), "w", encoding="utf8") as f:
                    f.write("\n".join(lines) + "\n")
    print("DONE", flush=True)
