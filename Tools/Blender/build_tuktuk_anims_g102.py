"""G-102: how the four sit in the tuktuk, on the 65-bone prisoner skeleton. 8 s loops, 30 fps.

Anim_Prisoner_V3_Sit_Drive      both hands on the steering wheel (just above 9 and 3), the right foot on the gas; now and then a look at the mirror,
                                the left hand opens and grips again, a finger taps the rim
Anim_Prisoner_V3_Sit_RideFront  the right hand on the handle behind the front post, the left one on the knee; he looks out at the side
Anim_Prisoner_V3_Sit_RideBack   both hands on the rail behind the front seats, leaning forward a little; he looks past the one in front of him

The origin is the seat point of TuktukShape::SeatAt (on the floor of the cab), he faces Blender -Y, his left is +X. Below everything is written
the way TuktukShape.h does it: cm, (forward, right, up) from the seat point. The clip has the wheel straight; the game keeps the hands on the
rim while it turns (FAnimNode_RYCharacter::ApplyGrips does the same as Sitter.steered here).

  blender -b --factory-startup -P Tools/Blender/build_tuktuk_anims_g102.py -- [clip=drive|front|back] [export=0] [out=<folder: sheets>]
          [who=Prisoner_G50_1|Zargana] [steer=-75,0,75] [frames=0,60,..] [px=360]
"""
import math
import os
import sys
import types

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_push_anims_g73 as P73  # noqa: E402
import build_vacuum_anims_g83 as V83  # noqa: E402
import hand_g55 as H  # noqa: E402
from build_push_anims_g73 import A, SIDES, TAU, X, Y, Z, Body, Pose, curve, cyc, euler, rot, smooth, unit  # noqa: E402
from build_vacuum_anims_g83 import Fist, G50, bump, lags, squeezed  # noqa: E402

O, RC, base = P73.O, P73.RC, P73.base
N = types.SimpleNamespace
HELM, TILT, HELM_R, RIM = A(25, 0, 78), math.radians(38), 17.0, .015
AT = {1: -66., -1: 66.}                                                                             # degrees from 12 o'clock, clockwise for the driver
HANDLE, RAIL = A(26, 35, 76), A(16, 0, 66)
KNEE = {}


def m(v):
    return A(-v[1], -v[0], v[2]) / 100


def cm(v):
    return A(-v[..., 1], -v[..., 0], v[..., 2]) * 100 if v.ndim == 1 else np.stack([-v[:, 1], -v[:, 0], v[:, 2]], 1) * 100


def rim(s, steer):
    """Place on the rim under a hand and the way its thumb points (cm)"""
    a = math.radians(AT[s] + steer)
    U, R = A(math.sin(TILT), 0, math.cos(TILT)), A(0, 1, 0)
    return HELM + HELM_R * (math.cos(a) * U + math.sin(a) * R), s * (-math.sin(a) * U + math.cos(a) * R)


class Sitter:
    def __init__(self, body):
        self.b = body
        self.fist = {s: Fist(body, s, (RIM, RIM), "") for _, s in SIDES}
        self.grip = {s: f.close() for s, f in self.fist.items()}

    def trunk(self, c, steer=0.):
        """steer: -1 .. 1, the shoulders go along with the wheel"""
        b, P = self.b, Pose(self.b)
        P.move(m(c.hips) - b.joint("Hips"))
        add = lambda v, y, r=0: (v[0], v[1] - y * steer, v[2] + r * steer)
        pel, wa, ch, he = c.pelvis, add(c.waist, 10), add(c.chest, 14), add(c.head, 7)
        P.face("Hips", euler(*pel))
        P.face("Spine", euler(*[(p + q) / 2 for p, q in zip(pel, wa)]))
        P.face("Spine1", euler(*wa))
        P.face("Spine2", euler(*ch))
        P.face("Neck", euler(*[p + (q - p) * .55 for p, q in zip(ch, he)]))
        P.face("Head", euler(*he))
        C = euler(*ch)
        for side, s in SIDES:
            f, u = c.blades[s]
            P.turn(side + "Shoulder", C @ rot(Z, -s * (f + 18 * s * steer)) @ rot(Y, -s * u) @ C.T)
        return P

    def hold(self, P, s, at, thumb, hint, bend=0.):
        """The fist round a bar: the knuckles go on from the forearm as far as the bar allows; bend: degrees the hand turns on round the bar"""
        side = "Left" if s > 0 else "Right"
        at, thumb, f, r = m(at), unit(m(thumb)), self.fist[s], self.b.joint
        root, a, b = P.at(side + "Arm"), np.linalg.norm(r(side + "ForeArm") - r(side + "Arm")), np.linalg.norm(r(side + "Hand") - r(side + "ForeArm"))
        elbow = root
        for _ in range(4):
            R = f.turn(thumb, rot(thumb, bend) @ unit(at - elbow))
            w = at - R @ f.centre
            d = w - root
            l = min(np.linalg.norm(d), (a + b) * .999)
            line = unit(d)
            along = (a * a - b * b + l * l) / (2 * l)
            sd = unit(hint - line * (hint @ line))
            elbow = root + line * along + sd * math.sqrt(max(a * a - along * along, 0))
        return P.arm(side, w, R, hint)

    def flat(self, P, s, at, fingers, up, hint):
        """The open hand lies on something: at = under the middle of the palm (cm)"""
        side, sd = "Left" if s > 0 else "Right", self.b.hands[s]
        W, U = unit(m(up)), m(fingers)
        U = unit(U - W * (U @ W))
        V = np.cross(W, U) if s < 0 else np.cross(U, W)
        M = np.stack([U, V, W], 1)
        if np.linalg.det(M @ sd.B.T) < 0:
            M[:, 1] *= -1
        o = m(at) - M @ (A(.072, 0, -.023) * sd.k)
        return P.arm(side, o + M @ sd.B.T @ (self.b.joint(side + "Hand") - sd.o), M @ sd.B.T, hint)

    def feet(self, P, c):
        me = N(b=self.b)
        for side, s in SIDES:
            ball, pitch, toe, out, knee = c.feet[s]
            P73.Pusher.foot(me, P, side, s, m(ball), pitch, toe, out, knee=knee)

    def pose(self, c, steer=0.):
        """steer: degrees of the wheel, clockwise"""
        P = self.trunk(c, steer / 75)
        self.feet(P, c)
        full = {}
        for side, s in SIDES:
            kind = c.hands[s]
            e = m(c.elbow[s])
            if kind[0] == "rim":
                at, th = rim(s, steer)
                full[s] = self.hold(P, s, at, th, e, kind[1])
            elif kind[0] == "bar":
                full[s] = self.hold(P, s, kind[1], kind[2], e, kind[3])
            else:
                full[s] = self.flat(P, s, kind[1](P), kind[2], kind[3], e)
            P.fingers(side, c.fingers[s])
        return P, full


# ------------------------------------------------------------------------------------------------ motion
BREATH = [(0, 0), (.18, .60), (.40, 1), (.48, .95), (.72, .12), (.86, 0), (.95, 0)]
FLAT = dict(H.POSES["relaxed"])


def breath(p, late=0.):
    return curve(BREATH, 2 * p - late)


def seated(p, hips, pelvis, waist, chest, head):
    """What all four do: breathing twice, the weight wanders from one side to the other, the ride rocks them a little"""
    b, b2 = breath(p), breath(p, .05)
    shift, rock, rock2 = cyc(p, .30), cyc(p, .12, 3), cyc(p, .47, 5)
    c = N(p=p, b=b, b2=b2, shift=shift, rock=rock)
    c.hips = A(*hips) + A(.25 * rock2, .7 * shift + .15 * rock, .10 * rock2 + .12 * b)
    c.pelvis = (pelvis[0] - .5 * b, pelvis[1] + .6 * shift, pelvis[2] - 1.1 * shift - .35 * rock)
    c.waist = (waist[0] - 1.0 * b + .3 * rock2, waist[1] + .4 * shift, waist[2] - .2 * shift - .2 * rock)
    c.chest = (chest[0] - 2.2 * b2 + .4 * rock2, chest[1], chest[2] + .7 * shift + .3 * rock)
    c.head = (head[0] + .8 * b2 - .5 * rock2, head[1] + 1.2 * cyc(p, .8), head[2] + .4 * shift - .5 * rock)
    return c


def plus(v, *d):
    return tuple(a + b for a, b in zip(v, d))


def drive(h, p):
    c = seated(p, (-25, 0, 48), (-5, 0, 0), (3, 0, 0), (5, 0, 0), (2, 0, 0))
    mirror, dial = bump(p, .500, .560, .660, .735), bump(p, .115, .165, .215, .280)                 # left mirror; the dial over the wheel
    mirror2 = bump(p - .018, .500, .560, .660, .735)
    regrip = lambda q: bump(q % 1.0, .300, .350, .385, .445)
    tap = lambda q: bump(q, .800, .822, .826, .842) + bump(q, .852, .874, .878, .896) + bump(q, .910, .932, .938, .965)
    c.head = plus(c.head, 5.5 * dial + 1.5 * mirror, 27 * mirror - 2 * dial, 3.0 * mirror)
    c.chest = plus(c.chest, 0, 3.0 * mirror2, -.6 * mirror2)
    c.waist = plus(c.waist, 0, 1.2 * mirror2, 0)
    o = regrip(p)
    c.blades = {1: (11 + .8 * c.shift + 1.5 * o, 2 + 2.6 * c.b2 + 1.6 * o), -1: (11 - .8 * c.shift, 2 + 2.6 * c.b2 + .6 * tap(p))}
    c.hands = {1: ("rim", 3 * c.rock + 7 * o), -1: ("rim", -2.5 * c.rock + 1.5 * c.shift)}
    c.elbow = {1: A(-10, -40 - 3 * c.b2 - 8 * o, -60), -1: A(-10, 30 + 3 * c.b2, -60)}
    c.fingers = {1: squeezed(h.grip[1], 1.5 * c.rock + 2.0 * bump(p, .43, .47, .50, .60), lags(regrip, p, .010)),
                 -1: squeezed(h.grip[-1], 1.2 * c.shift, dict(Index=.62 * tap(p), Middle=.14 * tap(p - .006)))}
    gas = curve([(0, 0), (.10, .2), (.24, 1), (.40, .75), (.52, .1), (.70, .9), (.88, .15)], p)
    c.feet = {1: ((21 + .1 * c.rock, -15, 0), 0, 0, 9, .10 + .012 * c.shift), -1: ((23, 13.5, 0), -17 + 5.0 * gas, -17 + 6.5 * gas, 4, .02 + .008 * c.shift)}
    return c


def front(h, p):
    c = seated(p, (-25, 0, 48), (-6, 1, 0), (1, 4, 0), (4, 7, 0), (0, 0, 0))
    out, back, wave = bump(p, .16, .25, .40, .50), bump(p, .62, .69, .78, .86), cyc(p, .55, 2)      # out at the side; over to the driver
    out2 = bump(p - .02, .16, .25, .40, .50)
    regrip = lambda q: bump(q % 1.0, .520, .560, .585, .635)
    c.head = plus(c.head, 2.0 * out - 1.0 * back, -38 * out + 24 * back, -3 * out + 2.5 * back)
    c.chest = plus(c.chest, .5 * out2, -2.5 * out2 + 2.0 * back, .8 * out2)
    c.waist = plus(c.waist, 0, -1.0 * out2 + 1.0 * back, 0)
    o = regrip(p)
    c.blades = {1: (3 - 1.0 * c.shift, 1 + 2.4 * c.b2), -1: (17 + 1.2 * c.shift + 1.5 * o, 4 + 2.6 * c.b2 + 1.5 * o)}
    c.hands = {-1: ("bar", HANDLE + A(0, 0, -.6 * c.rock + 1.6 * o), A(.10, 0, 1), 3 * c.rock + 5 * o),
               1: ("flat", lambda P: cm(P.at("LeftUpLeg") * .16 + P.at("LeftLeg") * .84) + A(0, 1.0, KNEE["up"] + .12 * c.b), A(1, .22, -.25), A(.30, .10, 1))}
    c.elbow = {-1: A(-14, 40 + 4 * c.b2 + 8 * o, -52), 1: A(-46, -22 - 2 * c.b2, -6)}
    c.fingers = {-1: squeezed(h.grip[-1], 1.8 * c.rock + 2.2 * bump(p, .62, .66, .70, .80), lags(regrip, p, .010)), 1: drum(p)}
    c.feet = {1: ((20, -14 + .3 * c.shift, 0), 0, 0, 10, .10 + .014 * c.shift), -1: ((25, 16, 0), 0, 0, 13, .10 + .014 * c.shift)}
    return c


def drum(p):
    """The hand on the knee: the four fingers drum on it twice, one after the other"""
    o = {}
    for i, f in enumerate(("Pinky", "Ring", "Middle", "Index")):
        q = p - i * .009
        w = bump(q, .885, .900, .904, .918) + .8 * bump(q, .930, .945, .949, .963) + .5 * bump(q, .33, .37, .39, .44)
        a = FLAT[f]
        o[f] = (a[0] * .55 + 6 - 15 * w + .8 * cyc(p, .3 + .1 * i), a[1] * .55 + 4 + 5 * w, a[2] * .6, a[3])
    o["Thumb"] = FLAT["Thumb"]
    return o


def back(h, p):
    c = seated(p, (-25, 0, 48), (-1, 0, 0), (7, 0, 0), (10, 0, 0), (1, 0, 0))
    peek, other, up = bump(p, .20, .29, .46, .56), bump(p, .66, .73, .82, .92), cyc(p, .45, 2)      # past the one in front, to the middle; out at the side
    peek2 = bump(p - .025, .20, .29, .46, .56)
    regrip = lambda q: bump(q % 1.0, .575, .612, .635, .685)
    c.waist = plus(c.waist, 2.0 * peek2, 0, -3.0 * peek2)
    c.chest = plus(c.chest, 2.5 * peek2, 2 * peek2 - 2.0 * other, -4.0 * peek2)
    c.head = plus(c.head, -2.0 * peek + 1.0 * other, 7 * peek - 30 * other, -8.0 * peek - 2 * other)
    o = regrip(p)
    c.blades = {1: (9 + 1.0 * c.shift, 3 + 2.6 * c.b2), -1: (9 - 1.0 * c.shift + 1.5 * o, 3 + 2.6 * c.b2 + 1.8 * o)}
    c.hands = {1: ("bar", RAIL + A(0, -16.5 + .3 * c.rock, 0), A(0, 1, 0), 3.0 * c.rock - 2 * peek), -1: ("bar", RAIL + A(0, 16.0 + 1.2 * o, 0), A(0, -1, 0), 2.5 * c.rock + 7 * o)}
    c.elbow = {1: A(-30, -10 - 3 * c.b2, -60), -1: A(-30, 11 + 3 * c.b2 + 8 * o, -60)}
    c.fingers = {1: squeezed(h.grip[1], 1.5 * c.rock + 2.5 * peek), -1: squeezed(h.grip[-1], 1.5 * c.shift, lags(regrip, p, .010))}
    c.feet = {1: ((14, -15, 0), 0, 0, 10, .10 + .014 * c.shift), -1: ((11.5, 16.5, 0), 5 + 2.5 * smooth(up), 0, 14, .10 + .014 * c.shift)}
    return c


CLIPS = {"drive": ("Anim_Prisoner_V3_Sit_Drive", drive, 240), "front": ("Anim_Prisoner_V3_Sit_RideFront", front, 240), "back": ("Anim_Prisoner_V3_Sit_RideBack", back, 240)}


def frames_of(h, key, frames=None, steer=0.):
    name, fn, n = CLIPS[key]
    G, full = [], []
    for i in frames if frames is not None else range(n):
        P, f = h.pose(fn(h, i / n), steer)
        G.append(P.G)
        full.append((f[1], f[-1]))
    if frames is None:
        G.append(G[0].copy())
    full = np.array(full)
    print("NUM %s steer %.0f: arms straight left %.3f..%.3f right %.3f..%.3f" % (name, steer, full[:, 0].min(), full[:, 0].max(), full[:, 1].min(), full[:, 1].max()))
    return np.array(G)


# ------------------------------------------------------------------------------------------------ looking and measuring
def solid(name, V, F, col):
    me = bpy.data.meshes.new(name)
    me.from_pydata([m(A(*v)) for v in V], [], F)
    me.materials.append(P73.material(None, col))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def slab(name, lo, hi, col, tip=0.):
    V = [(x, y, z + tip * (x - lo[0])) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return solid(name, V, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], col)


def tube(name, pts, r, col, closed=False, k=10):
    V, F, n = [], [], len(pts)
    for i, p in enumerate(pts):
        a, b = pts[(i - 1) % n if closed else max(i - 1, 0)], pts[(i + 1) % n if closed else min(i + 1, n - 1)]
        t = unit(b - a)
        x = unit(np.cross(t, A(.3, .2, 1) if abs(t[2]) < .9 else A(1, .1, 0)))
        y = np.cross(t, x)
        V += [p + r * (math.cos(TAU * j / k) * x + math.sin(TAU * j / k) * y) for j in range(k)]
    for i in range(n if closed else n - 1):
        for j in range(k):
            F.append((i * k + j, i * k + (j + 1) % k, ((i + 1) % n) * k + (j + 1) % k, ((i + 1) % n) * k + j))
    return solid(name, V, F, col)


def props(key, steer):
    dark, seat, steel = (.10, .10, .11, 1), (.45, .16, .10, 1), (.62, .64, .66, 1)
    o = [slab("cushion", (-46, -30, 20), (0, 30, 28), seat), slab("back", (-55, -30, 28), (-49, 30, 74), seat, 0), slab("roof", (-55, -33, 158), (54, 33, 160), (.3, .4, .25, 1))]
    if key == "drive":
        U, R, Q = A(math.sin(TILT), 0, math.cos(TILT)), A(0, 1, 0), A(-math.cos(TILT), 0, math.sin(TILT))
        o.append(tube("rim", [HELM + HELM_R * (math.cos(TAU * i / 48) * U + math.sin(TAU * i / 48) * R) for i in range(48)], RIM * 100, dark, True))
        for a in (0, 130, 230):
            a = math.radians(a + steer)
            o.append(tube("spoke", [HELM - Q * 2, HELM + (HELM_R - 1) * (math.cos(a) * U + math.sin(a) * R)], .9, steel))
        o.append(tube("column", [HELM - Q * 2, HELM - Q * 45], 2, steel))
        o.append(slab("gas", (21, 10, 1.5), (31, 17, 2.5), steel, .29))
    elif key == "front":
        o.append(tube("handle", [HANDLE + A(12, 0, -16), HANDLE + A(1, 0, -11), HANDLE, HANDLE + A(1, 0, 11), HANDLE + A(12, 0, 16)], 1.5, steel))
    else:
        o.append(tube("rail", [RAIL + A(0, y, 0) for y in (-24, 0, 24)], 1.5, steel))
        o.append(slab("front back", (21, -30, 26), (27, 30, 74), seat))
        o.append(slab("front box", (32, -30, 0), (60, 30, 20), (.3, .4, .25, 1)))
    return o


def measure(h, G, key, steer, names):
    """Distances in cm between the skin and what is round it"""
    b = h.b
    own = np.array([n[len(P73.PRE):] for n in b.names])[b.owner]
    trunk, legs, head = np.isin(own, ("Hips", "Spine", "Spine1", "Spine2")), np.array([o.endswith("Leg") for o in own]), own == "Head"
    seat = np.isin(own, ("Hips", "LeftUpLeg", "RightUpLeg"))
    out = {}
    for f, g in zip(names, G):
        S = cm(b.skin(g))
        r = {"head top": S[head][:, 2].max(), "head front": S[head][:, 0].max(), "back": S[trunk][:, 0].min(), "seat": S[seat][:, 2][S[seat][:, 0] < -6].min(), "left": S[~head][:, 1].min(), "right": S[~head][:, 1].max(), "toes": S[:, 0][S[:, 2] < 12].max()}
        if key == "drive":
            U, R, Q = A(math.sin(TILT), 0, math.cos(TILT)), A(0, 1, 0), A(-math.cos(TILT), 0, math.sin(TILT))
            to = lambda q: np.hypot(np.hypot((q - HELM) @ U, (q - HELM) @ R) - HELM_R, (q - HELM) @ Q) - RIM * 100
            r["rim-belly"], r["rim-legs"], r["rim-head"] = to(S[trunk]).min(), to(S[legs]).min(), to(S[head]).min()
            for side in ("Left", "Right"):
                q = to(S[np.array([o.startswith(side + "Hand") for o in own])])
                r["%s hand in the rim" % side] = q.min()
        for k, v in r.items():
            out.setdefault(k, []).append(v)
    print("NUM  %s steer %.0f %s: " % (key, steer, O.get("who", "Prisoner_G50_1")) + ", ".join("%s %.1f..%.1f" % (k, min(v), max(v)) for k, v in out.items()))


VIEWS = {"drive": [((1, .02, .10), (0, -.02, .80), 1.75, 1), ((-.05, -1, .12), (0, 0, .80), 1.75, 1), ((-.75, .45, .9), (0, -.1, .85), 1.35, 1)],
         "front": [((1, .02, .10), (0, -.02, .80), 1.75, 1), ((-.75, -1, .15), (0, 0, .80), 1.75, 1), ((.5, -.5, .9), (0, -.1, .75), 1.35, 1)],
         "back": [((1, .02, .10), (0, -.02, .80), 1.75, 1), ((.45, 1, .30), (0, 0, .80), 1.75, 1), ((-.75, -.35, 1.0), (0, -.1, .85), 1.35, 1)]}

if __name__ == "__main__":
    keys = [O["clip"]] if "clip" in O else list(CLIPS)
    rig = RC.Rig()
    thin, thick = Body(os.path.join(G50, "SK_Zargana.fbx")), Body(os.path.join(G50, "SK_Prisoner_G50_1.fbx"))
    KNEE.update(up=O.get("knee") and float(O["knee"]) or 12.5)
    if O.get("export", "1") == "1":
        h = Sitter(thick)
        for k in keys:
            rig.write(frames_of(h, k), CLIPS[k][0])
    if "out" in O:
        bpy.data.objects.remove(rig.arm)
        who = O.get("who", "Prisoner_G50_1")
        h = Sitter(thin if who == "Zargana" else thick)
        P73.BODY = os.path.join(G50, "SK_%s.fbx" % who)
        out = os.path.abspath(O["out"])
        os.makedirs(out, exist_ok=True)
        for k in keys:
            fr = [int(x) for x in O["frames"].split(",")] if "frames" in O else [0, 45, 87, 146, 208]
            for st in [float(x) for x in O.get("steer", "0").split(",")] if k == "drive" else [0.]:
                G = frames_of(h, k, fr, st)
                measure(h, G, k, st, fr)
                ob = props(k, st)
                P73.pictures(h.b, G, range(len(fr)), os.path.join(out, "%s_%s_%+03.0f.png" % (k, who, st)), ob, int(O.get("px", 360)), VIEWS[k])
                for q in ob:
                    bpy.data.objects.remove(q)
    print("DONE")
