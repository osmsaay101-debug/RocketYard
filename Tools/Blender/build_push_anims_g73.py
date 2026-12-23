"""G-73: the two body clips of somebody who pushes the mine cart, on the 65-bone prisoner skeleton.

Anim_Prisoner_V3_Push_Walk   1 s loop, one left and one right step, in place; a planted foot slides back at 110 cm/s
Anim_Prisoner_V3_Push_Brace  4 s loop, the cart does not move: braced, one heave, heavy breathing, the rear foot plants anew

Everything is laid out in world space (faces Blender -Y, his left is +X, floor z = 0, centred on x = 0) with the arm lengths of the bodies in
the game (SK_Prisoner_G50_1, SK_Zargana: the clip only turns the bones, the mesh says how long the arms are). On the old SK_Prisoner_V3_Clean the
same clip leaves the hands short of the edge until the game moves them.
Contract with FAnimNode_RYCharacter::PushReference and ABrakeCart::GetPushHold: the point REF lies on the cart at x -77 cm, 58 cm above the tub's
underside (top of the edge iron, middle of its width; the iron is 4.2 cm wide and 4.7 cm high).

  blender -b --factory-startup -P Tools/Blender/build_push_anims_g73.py -- [clip=walk|brace] [export=0] [out=<folder: sheets and numbers>] [body=<fbx>] [px=300]
"""
import glob
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_prisoner_v3_carry_shove as base  # noqa: E402
import hand_g55 as H  # noqa: E402
import refresh_clips_g55 as RC  # noqa: E402

O, PRE, TAU, CX = RC.O, base.PRE, 2 * math.pi, RC.CX
ART = os.path.join(base.ROOT, "SourceArt", "Art")
BODY = O.get("body", os.path.join(ART, "Characters", "G50", "SK_Prisoner_G50_1.fbx"))
A = lambda *v: np.array(v, np.float64)
X, Y, Z, FWD, UP = A(1, 0, 0), A(0, 1, 0), A(0, 0, 1), A(0, -1, 0), A(0, 0, 1)
REF = {1: A(.21, -.53, 1.12), -1: A(-.21, -.53, 1.12)}
SPEED = 1.10                                                                                       # planted foot, m/s
SIDES = (("Left", 1), ("Right", -1))


# ------------------------------------------------------------------------------------------------ small maths
def unit(v):
    return v / np.linalg.norm(v)


def rot(axis, deg):
    return np.array(Matrix.Rotation(math.radians(deg), 3, Vector(axis)))


def euler(pitch=0., yaw=0., roll=0.):
    """World axes; pitch > 0 leans forward, yaw > 0 turns to his left, roll > 0 lowers his left side."""
    return rot(Z, yaw) @ rot(X, pitch) @ rot(Y, roll)


def smooth(t):
    t = min(max(t, 0.), 1.)
    return t * t * (3 - 2 * t)


def cyc(p, peak, n=1):
    """n waves in the loop, 1 at the phase peak"""
    return math.cos(TAU * n * (p - peak))


def curve(keys, p):
    """Closed curve through (phase, value) without overshoot and without a kink (monotone cubic)."""
    k = sorted(keys)
    x = np.array([k[-2][0] - 1, k[-1][0] - 1] + [a for a, _ in k] + [k[0][0] + 1, k[1][0] + 1])
    y = np.array([k[-2][1], k[-1][1]] + [b for _, b in k] + [k[0][1], k[1][1]], np.float64)
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])
    p = p % 1.0
    i = min(max(int(np.searchsorted(x, p, "right")) - 1, 1), len(x) - 3)
    t = (p - x[i]) / h[i]
    return float((2 * t**3 - 3 * t**2 + 1) * y[i] + (t**3 - 2 * t**2 + t) * h[i] * m[i] + (-2 * t**3 + 3 * t**2) * y[i + 1] + (t**3 - t**2) * h[i] * m[i + 1])


def frame(d, side):
    y = unit(d)
    x = unit(side - y * (side @ y))
    return np.stack([x, y, np.cross(x, y)], 1)


# ------------------------------------------------------------------------------------------------ the body
class Body:
    """Rest pose of the body in the game, bones as world matrices."""

    def __init__(self, path):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=path)
        new = [o for o in bpy.data.objects if o not in old]
        arm = next(o for o in new if o.type == "ARMATURE")
        mesh = max((o for o in new if o.type == "MESH"), key=lambda o: len(o.data.vertices))
        self.names = [b.name for b in arm.data.bones]
        self.ix = {n[len(PRE):]: i for i, n in enumerate(self.names)}
        self.par = [self.names.index(b.parent.name) if b.parent else -1 for b in arm.data.bones]
        self.rest = np.array([RC.unscaled(arm.matrix_world @ b.matrix_local) for b in arm.data.bones])
        self.rest[:, 0, 3] -= CX
        self.inv = np.linalg.inv(self.rest)
        n = len(self.names)
        self.kids = []
        for i in range(n):
            k = []
            for j in range(n):
                q = j
                while q >= 0 and q != i:
                    q = self.par[q]
                if q == i:
                    k.append(j)
            self.kids.append(np.array(k))
        me = mesh.data
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", co)
        self.co = np.c_[co.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(mesh.matrix_world).T
        self.co[:, 0] -= CX
        self.W = np.zeros((len(self.co), n), np.float32)
        gi = {g.index: self.names.index(g.name) for g in mesh.vertex_groups if g.name in self.names}
        for v in me.vertices:
            for g in v.groups:
                if g.group in gi:
                    self.W[v.index, gi[g.group]] = g.weight
        self.W /= np.maximum(self.W.sum(1, keepdims=True), 1e-6)
        self.owner = self.W.argmax(1)
        self.mesh = me.copy()
        self.sole = {s: np.where((self.W[:, self.ix[s + "Foot"]] + self.W[:, self.ix[s + "ToeBase"]] > .6) & (self.co[:, 2] < .11))[0] for s, _ in SIDES}
        self.joint = lambda b: self.rest[self.ix[b], :3, 3]
        self.hands = {sd.s: sd for sd in H.sides({k: self.joint(k).copy() for k in ("LeftHand", "RightHand")})}
        for o in new:
            bpy.data.objects.remove(o)

    def skin(self, G, sel=slice(None)):
        return np.einsum("vb,bij,vj->vi", self.W[sel], G @ self.inv, self.co[sel], optimize=True)[:, :3]


class Pose:
    def __init__(self, body):
        self.b, self.G = body, body.rest.copy()

    def at(self, n):
        return self.G[self.b.ix[n], :3, 3].copy()

    def turned(self, n):
        """How far a bone is turned from its rest pose"""
        i = self.b.ix[n]
        return self.G[i, :3, :3] @ self.b.rest[i, :3, :3].T

    def move(self, d):
        self.G[:, :3, 3] += d

    def turn(self, n, R):
        k, p = self.b.kids[self.b.ix[n]], self.at(n)
        T = np.eye(4)
        T[:3, :3], T[:3, 3] = R, p - R @ p
        self.G[k] = T @ self.G[k]

    def face(self, n, R):
        """World rotation from the rest pose"""
        self.turn(n, R @ self.turned(n).T)

    def aim(self, n, rest_dir, rest_side, d, side):
        self.face(n, frame(d, side) @ frame(rest_dir, rest_side).T)

    def limb(self, up, lo, en, target, hint, bend):
        """Two bones to a point; hint = where the middle joint goes. -> how straight (0..1)"""
        r = self.b.joint
        ru, rl = r(lo) - r(up), r(en) - r(lo)
        a, b, root = np.linalg.norm(ru), np.linalg.norm(rl), self.at(up)
        to = target - root
        full = np.linalg.norm(to) / (a + b)
        d = min(np.linalg.norm(to), (a + b) * .999)
        line = unit(to)
        along = (a * a - b * b + d * d) / (2 * d)
        side = unit(hint - line * (hint @ line))
        j = root + line * along + side * math.sqrt(max(a * a - along * along, 0))
        du, dl = unit(j - root), unit(root + line * d - j)
        hinge = unit(np.cross(side, line)) * 1.0
        hinge = unit(np.cross(du, dl)) if np.linalg.norm(np.cross(du, dl)) > 1e-3 else hinge
        self.aim(up, ru, np.cross(ru, bend), du, hinge)
        self.aim(lo, rl, np.cross(rl, bend), dl, hinge)
        return full

    def arm(self, side, wrist, R, hint):
        """R: turn of the hand from its rest pose. Half of the wrist's twist goes to the forearm."""
        f = self.limb(side + "Arm", side + "ForeArm", side + "Hand", wrist, hint, FWD)
        q = Matrix((R @ self.turned(side + "Hand").T).tolist()).to_quaternion()
        ax = unit(self.at(side + "Hand") - self.at(side + "ForeArm"))
        tw = 2 * math.atan2(A(q.x, q.y, q.z) @ ax, q.w)
        tw = (tw + math.pi) % TAU - math.pi
        self.turn(side + "ForeArm", np.array(Quaternion(Vector(ax), tw * .55).to_matrix()))
        self.face(side + "Hand", R)
        return f

    def fingers(self, side, angles):
        sd = self.b.hands[1 if side == "Left" else -1]
        i = self.b.ix[side + "Hand"]
        hand, D = self.G[i] @ self.b.inv[i], H.deltas(angles)
        for j, nm in enumerate(H.NAMES[1:], 1):
            m = hand @ sd.matrix(D[j])
            for k in (nm, nm[:-1] + "4") if nm.endswith("3") else (nm,):
                self.G[self.b.ix[side + k]] = m @ self.b.rest[self.b.ix[side + k]]


# ------------------------------------------------------------------------------------------------ the hands on the edge
def edge_dist(o, z):
    """Distance to the wall's profile. o = towards him, z = up, both from REF: edge iron, wall under it leaning 16 degrees."""
    def box(x, y, hx, hy, r):
        a, b = np.abs(x) - (hx - r), np.abs(y) - (hy - r)
        return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0) - r
    iron = box(o, z + .0235, .021, .0235, .005)
    t = math.radians(16)
    a, b = o * math.cos(t) - (z + .02) * math.sin(t) + .0, o * math.sin(t) + (z + .02) * math.cos(t)
    return np.minimum(iron, box(a, b + .20, .008, .20, .002))


class Grip:
    """One hand: where its wrist is, how it is turned, how far each finger goes round the iron."""

    def __init__(self, body, s, rise, inward, tilt, along, give):
        sd = body.hands[s]
        U = rot(Z, -s * inward) @ A(0, -math.cos(math.radians(rise)), math.sin(math.radians(rise)))  # along the fingers: over the edge and up
        V = rot(U, s * tilt) @ unit(rot(Z, -s * inward) @ A(-s, 0, 0))                                # towards the thumb: to the middle
        V = unit(V - U * (V @ U))
        W = np.cross(U, V) * s * -1
        if W @ A(0, 1, .3) < 0:                                                                    # back of the hand: towards him
            W = -W
        self.M = np.stack([U, V, W], 1)
        self.R = self.M @ sd.B.T
        assert np.linalg.det(self.R) > .99, np.linalg.det(self.R)
        self.s, self.k = s, sd.k
        # the skin of the palm on the iron: slide out of the palm until it just presses in
        g = np.linspace(-.05, .05, 21)
        pts = np.array([(x, o, z) for x in g for o, z in [(.021, -.045), (.021, -.03), (.021, -.015), (.020, -.004), (.016, 0), (.008, 0), (0, 0)]])
        P = REF[s] + pts * A(1, 1, 1)
        lo, hi = -.02, .12
        for _ in range(30):
            c = (lo + hi) / 2
            self.o = REF[s] + A(0, .021, 0) - self.M @ A(along * self.k, 0, 0) + W * c
            d = H.hand_local(((P - self.o) @ self.M / self.k).astype(np.float32), False)
            lo, hi = (c, hi) if d.min() * self.k < -give else (lo, c)
        self.pose = self.close()

    def world(self, q):
        return self.o + self.M @ (np.asarray(q) * self.k)

    def close(self):
        """Each finger bends joint by joint until it lies on the iron"""
        out = {}
        for f in H.FING:
            sp = {"Index": 3, "Middle": 0, "Ring": -1, "Pinky": -3}[f]
            a = [0., 0., 0.]
            top = {"Index": (74, 88, 48), "Middle": (78, 92, 52), "Ring": (80, 94, 54), "Pinky": (80, 88, 50)}[f]
            for i in range(3):
                while a[i] < top[i]:
                    a[i] += 1
                    if i < 2:
                        a[2] = min(a[1] * .4, top[2])
                    q = H.fk({f: (*a, sp)})
                    gap = 9
                    for j in range(i, 3 if i else 1):
                        p, e, r = q[f, j][1], q[f, j + 1][1], H.RAD[f]
                        for t in np.linspace(.25, 1, 7):
                            w = self.world(p + (e - p) * t) - REF[self.s]
                            gap = min(gap, float(edge_dist(w[1], w[2])) - (r[j] + (r[j + 1] - r[j]) * t) * self.k)
                    if gap < -.0015:
                        a[i] -= 1
                        break
            out[f] = a + [sp]
        # no two fingers alike
        for f, d in dict(Index=(-7, -5, -3), Middle=(0, 0, 0), Ring=(1, -3, 2), Pinky=(-5, 4, 3)).items():
            k = 1 if self.s > 0 else .6
            out[f] = tuple(x + k * y for x, y in zip(out[f][:3], d)) + (out[f][3] + (0 if self.s > 0 else .8),)
        out["Thumb"] = self.thumb()
        return out

    def thumb(self):
        """The thumb lies against the outer face or on the top of the iron, wherever it gets with the least bending"""
        best = (9, None)
        for fl in range(-30, 41, 5):
            for ab in range(-30, 31, 5):
                for tw in (0, 12, 24):
                    for m in (8, 24, 40):
                        a = (fl, ab, tw, m, m * .8)
                        q, gap = H.fk({"Thumb": a}), []
                        for j in (0, 1, 2):
                            p, e = q["Thumb", j][1], q["Thumb", j + 1][1]
                            for t in np.linspace(.3 if j == 0 else 0, 1, 6):
                                w = self.world(p + (e - p) * t) - REF[self.s]
                                gap.append(float(edge_dist(w[1], w[2])) - (H.TH_R[j] + (H.TH_R[j + 1] - H.TH_R[j]) * t) * self.k)
                        tip = min(gap[6:])
                        bad = max(0, -.002 - min(gap)) * 60 + abs(tip) * 12 + abs(gap[-1]) * 5 + (abs(fl) + abs(ab)) * .0022 + abs(m - 24) * .001 + tw * .001
                        if bad < best[0]:
                            best = (bad, a, min(gap))
        print("THUMB", self.s, best)
        return best[1]

    def now(self, press):
        """press in degrees: the fingers clutch a little"""
        o = {}
        for i, f in enumerate(H.FING):
            a = self.pose[f]
            w = press * (1 - .15 * i)
            o[f] = (a[0] + .5 * w, a[1] + w, a[2] + .8 * w, a[3])
        t = self.pose["Thumb"]
        o["Thumb"] = (t[0] + .5 * press, t[1], t[2], t[3] + press, t[4] + press)
        return o


# ------------------------------------------------------------------------------------------------ one body from its numbers
class Pusher:
    def __init__(self, body):
        self.b = body
        self.grip = {1: Grip(body, 1, 43, 7, 0, .060, .004), -1: Grip(body, -1, 40, 9, 0, .058, .004)}
        self.lift = {}
        for s, g in self.grip.items():
            print("HAND", s, "wrist", g.o.round(3), {f: tuple(round(x) for x in a) for f, a in g.pose.items()})

    def foot(self, P, side, s, ball, pitch, toe, out, press=None, knee=0.):
        """ball: joint of the toes; pitch: heel up; toe: pitch of the toes in the world. press: sole on the floor (1) or free (0)"""
        b, r = self.b, self.b.joint
        F_, T_ = rot(Z, s * out) @ rot(X, pitch), rot(Z, s * out) @ rot(X, toe)
        off = F_ @ (r(side + "Foot") - r(side + "ToeBase"))
        # what the skin of this foot does over the floor, without the leg
        i, j = b.ix[side + "Foot"], b.ix[side + "ToeBase"]
        c = b.co[b.sole[side]][:, :3]
        wt = b.W[b.sole[side], j] / (b.W[b.sole[side], i] + b.W[b.sole[side], j])
        low = ((c - r(side + "ToeBase")) @ F_.T)[:, 2] * (1 - wt) + ((c - r(side + "ToeBase")) @ T_.T)[:, 2] * wt
        floor, ball = ball[2], ball + A(0, 0, -low.min() - .001)
        for _ in range(3):                                                                         # the shin pulls a little at the skin of the heel
            full = P.limb(side + "UpLeg", side + "Leg", side + "Foot", ball + off, A(s * (.16 + knee), -1, .1), -FWD)
            P.face(side + "Foot", F_)
            P.face(side + "ToeBase", T_)
            ball = ball + A(0, 0, floor - .001 - b.skin(P.G, b.sole[side])[:, 2].min())
        return full

    def body_at(self, hips, pelvis, waist, chest, head, blades, reach):
        """hips: (x, z); pelvis, waist, chest, head: (pitch, yaw, roll) in the world; blades: {s: (forward, up)}; reach: how straight the arms are.
        The body stands where the arms are that long."""
        r = self.b.joint
        y = .2
        for _ in range(12):
            P = Pose(self.b)
            P.move(A(hips[0], y, hips[1]) - r("Hips"))
            P.face("Hips", euler(*pelvis))
            mid = [a + (b - a) * .5 for a, b in zip(pelvis, waist)]
            P.face("Spine", euler(*mid))
            P.face("Spine1", euler(*waist))
            P.face("Spine2", euler(*chest))
            P.face("Neck", euler(*[a + (b - a) * .88 for a, b in zip(chest, head)]))
            P.face("Head", euler(*head))
            C = euler(*chest)
            for side, s in SIDES:
                f, u = blades[s]
                P.turn(side + "Shoulder", C @ rot(Z, -s * f) @ rot(Y, -s * u) @ C.T)
            L = np.mean([np.linalg.norm(P.at(side + "Arm") - self.grip[s].o) for side, s in SIDES])
            full = np.linalg.norm(r("LeftForeArm") - r("LeftArm")) + np.linalg.norm(r("LeftHand") - r("LeftForeArm"))
            err = L - reach * full
            if abs(err) < 1e-5:
                break
            y -= err
        self.y = y
        return P

    def arms(self, P, press, elbow):
        out = []
        for side, s in SIDES:
            g = self.grip[s]
            o, d = elbow[s]
            out.append(P.arm(side, g.o, g.R, A(s * o, .25, -d)))
            P.fingers(side, g.now(press))
        return out


# ------------------------------------------------------------------------------------------------ walking
WALK_N, STANCE = 30, .57
STEP = {1: dict(start=0., x=.112, out=7., push=47., high=.075, land=-.280), -1: dict(start=.5, x=-.120, out=12., push=51., high=.062, land=-.273)}


def walk_foot(s, p, hip_y):
    """-> ball of the foot, pitch of the foot, pitch of the toes"""
    k = STEP[s]
    p = (p - k["start"]) % 1.0
    T = WALK_N / 30.
    y0, travel = hip_y + k["land"], SPEED * T
    y1 = y0 + travel * STANCE
    up = k["push"]
    pitch = curve([(0, 7), (.05, .6), (.09, 0), (.26, 0), (.33, 3), (.45, up * .50), (STANCE, up), (.67, up + 15), (.82, up * .45), (.93, 4)], p)
    toe = curve([(0, 1), (.05, 0), (.10, 0), (.40, 0), (.50, 0.5), (STANCE, 13), (.66, up + 4), (.82, up * .30), (.93, -4)], p)
    if p <= STANCE:
        y, z = y0 + travel * p, 0.
    else:
        q = (p - STANCE) / (1 - STANCE)
        m0, m1 = travel * (1 - STANCE), travel * (1 - STANCE) * .72
        y = (2 * q**3 - 3 * q**2 + 1) * y1 + (q**3 - 2 * q**2 + q) * m0 + (-2 * q**3 + 3 * q**2) * y0 + (q**3 - q**2) * m1
        z = k["high"] * 16 * (q * (1 - q)) ** 2 * (1.25 - .5 * q)
    x = k["x"] + s * .018 * (math.sin(math.pi * (p - STANCE) / (1 - STANCE)) ** 2 if p > STANCE else 0)
    return A(x, y, z), pitch, toe


def walk(P_, p):
    # each drive: the rear leg straightens at .45 (left) and .95 (right); the right one is his stronger leg
    late = lambda d: .5 + .5 * cyc(p - d, .455, 2) + .16 * cyc(p - d, .95, 1)
    drive, soon, nod = late(0) - .5, late(.05) - .5, late(.085) - .5
    hips = (.004 + .017 * cyc(p, .27), .632 - .010 * cyc(p, .075, 2) - .003 * cyc(p, .60) )
    twist, tip = 8.5 * cyc(p, .50) - .8, -3.4 * cyc(p, .24)
    pelvis = (29 + 2.0 * drive, twist, tip)
    waist = (37 + 1.8 * soon, twist * .15 + .4, tip * .15)
    chest = (42 + 2.4 * soon, -2.6 * cyc(p, .52) + .8, 1.5 * cyc(p, .26))
    head = (9 + 5.0 * nod, 1.0 * cyc(p, .40) - 1.2, 1.4 * cyc(p, .30) - .8)
    blades = {s: (20 - 6.0 * soon + s * 2.2 * cyc(p, .50), 10 + 2.5 * soon + s * 1.2 * cyc(p, .20)) for s in (1, -1)}
    P = P_.body_at(hips, pelvis, waist, chest, head, blades, .958 - .030 * drive)
    arms = P_.arms(P, 1.6 * drive, {1: (1., .45), -1: (1., .38)})
    hip_y = P_.stand
    legs = []
    for side, s in SIDES:
        ball, pitch, toe = walk_foot(s, p, hip_y)
        legs.append(P_.foot(P, side, s, ball, pitch, toe, STEP[s]["out"]))
    return P, arms, legs


# ------------------------------------------------------------------------------------------------ braced
BRACE_N = 120


def brace(P_, p):
    # 0..32 breathing, 32..44 he sinks back over his rear leg, 44..76 the heave: that leg drives the hips forward and up, the elbows give
    # first and then straighten; 76..88 he lets go, 88..100 the rear foot plants anew
    gather = curve([(0, 0), (.25, 0), (.36, 1), (.44, .10), (.55, 0), (.9, 0)], p)
    heave = curve([(0, 0), (.34, 0), (.45, .82), (.54, 1), (.62, .93), (.72, 0), (.9, 0)], p)
    give = curve([(0, 0), (.36, 0), (.45, 1), (.60, .12), (.66, 0), (.9, 0)], p)
    slack = curve([(0, 0), (.25, 0), (.60, 0), (.735, 1), (.83, .55), (.97, 0)], p)
    shake = heave * (math.sin(TAU * 34 * p) + .5 * math.sin(TAU * 41 * p + 1))
    shake2 = heave * (math.sin(TAU * 37 * p + 2) + .4 * math.sin(TAU * 29 * p))
    calm = 1 - smooth(gather + heave)
    breath = calm * math.sin(TAU * 5 * p) * (1 + .5 * slack)                                       # in on +
    breath2 = calm * math.sin(TAU * (5 * p - .09)) * (1 + .5 * slack)
    step = curve([(0, 0), (.745, 0), (.79, 1), (.835, 0), (.9, 0)], p)
    hips = (.010 + .016 * step + .005 * cyc(p, .1) + .0010 * shake2, .607 - .038 * gather + .026 * heave - .012 * slack + .003 * breath + .0008 * shake)
    pelvis = (35 + 4 * gather - 9 * heave - 2.5 * slack, 7 - 2 * heave + .3 * shake2, 2 - 3.5 * step)
    waist = (41 + 3 * gather - 7 * heave - 3 * slack - .8 * breath + .25 * shake, 3 + 1 * heave, .5 - 1. * step)
    chest = (44 + 1 * gather - 3 * heave - 4 * slack - 2.2 * breath + .45 * shake, -1.5 + 2.5 * heave + .35 * shake2, -.5 + 1.0 * heave)
    head = (5 - 5 * gather + 27 * heave + 5 * slack - 3.0 * breath2 + .9 * shake2, -3 + 5 * heave + 3 * cyc(p, .05) * calm, 1.5 - 4 * heave + .7 * shake)
    blades = {s: (24 + 4 * gather - 9 * give + 6 * heave - 3 * slack, 12 + 5 * gather + 4 * heave + 3.2 * breath2 + .5 * shake) for s in (1, -1)}
    P = P_.body_at(hips, pelvis, waist, chest, head, blades, .960 + .012 * gather - .052 * give + .012 * heave + .002 * slack - .007 * breath + .0012 * shake)
    arms = P_.arms(P, 3 * gather + 6 * heave + .5 * shake - 2 * slack, {1: (1., .45), -1: (1., .38)})
    hip_y = P_.stand
    dig = 30 - 2 * gather + 6 * heave - 3 * slack + .5 * shake
    legs = [P_.foot(P, "Left", 1, A(.125, hip_y - .275, 0), 0 + 2.0 * heave, 0, 9, knee=.05),
            P_.foot(P, "Right", -1, A(-.130, hip_y + .241 - .052 * step, .055 * step), dig + 9 * step, 4 * step, 13)]
    return P, arms, legs


CLIPS = {"walk": ("Anim_Prisoner_V3_Push_Walk", walk, WALK_N), "brace": ("Anim_Prisoner_V3_Push_Brace", brace, BRACE_N)}


def build(P_, key):
    name, fn, n = CLIPS[key]
    P_.stand = .2
    ys = []
    for i in range(n):                                                                             # where he stands on average: the feet are laid out from there
        fn(P_, i / n)
        ys.append(P_.y)
    P_.stand = float(np.mean(ys)) + .03                                                            # middle of the hip joints
    G, info = [], []
    for i in range(n):
        P, arms, legs = fn(P_, i / n)
        G.append(P.G)
        info.append(arms + legs)
    G.append(G[0].copy())
    info = np.array(info)
    print("%s: stands at %.3f, hips move %.1f cm; arms straight %.3f..%.3f / %.3f..%.3f; legs %.3f..%.3f / %.3f..%.3f" % (
        (name, P_.stand, (max(ys) - min(ys)) * 100) + tuple(v for c in info.T for v in (c.min(), c.max()))))
    return np.array(G)


# ------------------------------------------------------------------------------------------------ looking and measuring
def load_cart():
    """The cart as the game puts it under the hands. -> (objects, tree of all its faces)"""
    V, Fc, obs = [], [], []
    T = np.eye(4)
    T[:3, :3] = np.array(Matrix.Rotation(-math.pi / 2, 3, "Z"))                                    # its +x runs away from him
    T[:3, 3] = A(0, REF[1][1] - .77, REF[1][2] - .58 - .42)
    img = {}
    for f, at in (("Chassis", [(0, 0, 0)]), ("Hopper", [(0, 0, .42)]), ("Load", [(0, 0, .42)]), ("Wheels", [(-.52, 0, .23), (.52, 0, .23)]), ("Brake", [(-.78, -.47, .44)])):
        for a in at:
            old = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=os.path.join(ART, "MainIsland", "Mine", "SM_MineCart_%s.fbx" % f))
            for o in [o for o in bpy.data.objects if o not in old]:
                if o.type != "MESH" or o.name.startswith("UCX"):
                    bpy.data.objects.remove(o)
                    continue
                M = Matrix.Translation(a) @ o.matrix_world
                o.data = o.data.copy()
                o.data.transform(Matrix(T.tolist()) @ M)
                o.parent, o.matrix_world = None, Matrix()
                k = len(V)
                V += [v.co.copy() for v in o.data.vertices]
                Fc += [tuple(i + k for i in q.vertices) for q in o.data.polygons]
                for s in o.material_slots:
                    n = (s.material.name if s.material else "").split(".")[0]
                    if n not in img:
                        t = glob.glob(os.path.join(ART, "MainIsland", "Mine", "Textures", n.replace("M_", "T_", 1) + "_BC.png"))
                        img[n] = material(t[0] if t else None, (.42, .34, .27, 1))
                    s.material = img[n]
                obs.append(o)
    return obs, BVHTree.FromPolygons(V, Fc), np.array(V)


def material(path, col=(.5, .5, .5, 1)):
    m = bpy.data.materials.new("m")
    m.use_nodes, m.diffuse_color = True, col
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    if path:
        t.image = bpy.data.images.load(path, check_existing=True)
    else:
        t.image = bpy.data.images.new("c", 4, 4)
        t.image.generated_color = col
    m.node_tree.nodes.active = t
    return m


def played(body, path):
    """The written file on the body as the engine shows it: turns from the clip, lengths of the arms from the mesh."""
    W = RC.read_clip(path, body.names)
    par, out = body.par, []
    for G in W:
        g = np.zeros_like(G)
        for i, n in enumerate(body.names):
            j = par[i]
            if j < 0:
                g[i] = G[i]
                continue
            loc = np.linalg.inv(G[j]) @ G[i]
            if "ForeArm" in n or "Hand" in n:
                loc[:3, 3] = (body.inv[j] @ body.rest[i])[:3, 3]
            g[i] = g[j] @ loc
        out.append(g)
    return np.array(out)


def measure(body, G, key, tree, cart):
    n, lines = len(G) - 1, []
    say = lambda t: (lines.append(t), print("NUM", t))
    ix, at = body.ix, lambda b: G[:, body.ix[b], :3, 3]
    ang = np.array([[math.degrees(Matrix((a[:3, :3].T @ b[:3, :3]).tolist()).to_quaternion().angle) for a, b in zip(G[f], G[f + 1])] for f in range(n)])
    ang = np.minimum(ang, 360 - ang)
    d = np.abs(G[0] - G[-1])
    say("%s: %d frames, %.3f s; first against last frame: %.3f mm, %.4f in the axes" % (CLIPS[key][0], n, n / 30, d[:, :3, 3].max() * 1000, d[:, :3, :3].max()))
    if key == "walk":
        for side, _ in SIDES:                                                                      # the way MeasureStride does it
            q = at(side + "Foot")[:-1]
            t = np.arange(90) / 90 * n
            i = np.floor(t).astype(int)
            q = q[i] + (q[(i + 1) % n] - q[i]) * (t - i)[:, None]
            lo, hi = q[:, 2].min(), q[:, 2].max()
            on = q[:, 2] <= lo + .08 * (hi - lo)
            v = np.linalg.norm(np.roll(q, -1, 0) - q, axis=1)[:, None] * 90 / (n / 30)
            v = v[on & np.roll(on, -1), 0] * 100
            down = [k / 90 for k in range(90) if on[k] and not on[k - 1]]
            b = at(side + "ToeBase")
            say("  %s foot: planted speed as the game measures it %.1f cm/s (%.1f..%.1f over %d of 90 samples), lift %.1f cm, touches down at %s" % (side, np.median(v), v.min(), v.max(), len(v), (hi - lo) * 100, [round(x, 2) for x in down]))
            z = np.array([body.skin(g, body.sole[side])[:, 2].min() for g in G])
            st = [f for f in range(n) if z[f] < .003 and z[f + 1] < .003]
            vb = np.array([(b[f + 1] - b[f])[1] * 30 * 100 for f in st])
            say("  %s ball of the foot while the sole is on the floor (%d of %d frames): %.1f..%.1f cm/s; lowest skin %.1f mm" % (side, len(st), n, vb.min(), vb.max(), z.min() * 1000))
    for side, _ in SIDES:
        u, k, a = at(side + "UpLeg"), at(side + "Leg"), at(side + "Foot")
        bend = 180 - np.degrees(np.arccos(np.clip([(unit(x - y) @ unit(z - y)) for x, y, z in zip(u, k, a)], -1, 1)))
        say("  %s knee bends %.0f..%.0f degrees, fastest %.1f a frame, biggest change of that %.1f" % (side, bend.min(), bend.max(), np.abs(np.diff(bend)).max(), np.abs(np.diff(np.r_[bend, bend[1:2]], 2)).max()))
        u, k, a = at(side + "Arm"), at(side + "ForeArm"), at(side + "Hand")
        bend = 180 - np.degrees(np.arccos(np.clip([(unit(x - y) @ unit(z - y)) for x, y, z in zip(u, k, a)], -1, 1)))
        hr = max(math.degrees(Matrix((g[ix[side + "Hand"], :3, :3].T @ G[0][ix[side + "Hand"], :3, :3]).tolist()).to_quaternion().angle) for g in G)
        say("  %s elbow bends %.0f..%.0f degrees; the wrist drifts %.2f mm, the hand turns %.2f degrees; shoulder joint moves %.1f cm" % (side, bend.min(), bend.max(), np.linalg.norm(a - a[0], axis=1).max() * 1000, min(hr, 360 - hr), (u[:, 1].max() - u[:, 1].min()) * 100))
    v = at("Neck") - at("Hips")
    lean = np.degrees(np.arctan2(-v[:, 1], v[:, 2]))
    say("  back leans %.1f..%.1f degrees; hips %.1f..%.1f cm high (rest pose 72.4)" % (lean.min(), lean.max(), at("Hips")[:, 2].min() * 100, at("Hips")[:, 2].max() * 100))
    big = int(ang.max(0).argmax())
    say("  fastest bone: %s %.0f degrees a frame" % (body.names[big][len(PRE):], ang.max()))
    group = {"feet": ("Foot", "Toe"), "knees and legs": ("Leg",), "hips and trunk": ("Hips", "Spine"), "head": ("Head", "Neck"), "upper arms": ("LeftArm", "RightArm", "Shoulder"), "forearms": ("ForeArm",), "hands": ("Hand",)}
    own = [next((g for g, w in group.items() if any(q in n and not (g == "hands" and "Fore" in n) for q in w)), "x") for n in (x[len(PRE):] for x in body.names)]
    own = np.array(["knees and legs" if n.endswith("Leg") else o for n, o in zip(body.names, own)])
    near = {g: (9, 0) for g in group}
    front = cart[cart[:, 1] > -.40]
    buf = front[(front[:, 2] > .30) & (front[:, 2] < .60)][:, 1].max()
    ahead = {"feet": 9., "knees and legs": 9.}
    for f in range(0, n, 1 if key == "walk" else 6):
        S = body.skin(G[f])
        for g in group:
            sel = np.where(own[body.owner] == g)[0]
            Q = S[sel]
            if g in ahead:
                ahead[g] = min(ahead[g], Q[:, 1].min() - buf)
            Q = Q[Q[:, 1] < -.10][::(1 if g in ("hands", "feet") else 3)]
            for q in Q:
                r = tree.find_nearest(Vector(q), .25)
                if r[0] is not None:
                    if r[3] < near[g][0]:
                        near[g] = (r[3], f)
    say("  smallest distance to any part of the cart (cm, frame): " + ", ".join("%s %s" % (g, "%.1f (%d)" % (v[0] * 100, v[1]) if v[0] < 9 else "> 25") for g, v in near.items()))
    if key != "walk":
        far = []
        for f in range(0, n, 6):
            S, o = body.skin(G[f]), own[body.owner]
            far.append("%d: %.1f/%.1f" % (f, *(100 * min(tree.find_nearest(Vector(q))[3] for q in S[o == g][S[o == g][:, 1] < -.15][::4]) for g in ("head", "forearms"))))
        say("  head / forearms to the cart, frame: cm  " + "  ".join(far))
        k = [[180 - math.degrees(math.acos(max(-1, min(1, unit(at(s + "UpLeg")[f] - at(s + "Leg")[f]) @ unit(at(s + "Foot")[f] - at(s + "Leg")[f]))))) for s, _ in SIDES] for f in range(0, n, 6)]
        say("  front / rear knee, degrees  " + "  ".join("%d: %.0f/%.0f" % (6 * i, *v) for i, v in enumerate(k)))
    from mathutils.kdtree import KDTree
    o, worst = own[body.owner], (9, 0)
    for f in range(0, n, 2 if key == "walk" else 4):
        S = body.skin(G[f])
        a, b_ = S[o == "head"], S[np.isin(o, ("hands", "forearms"))]
        kd = KDTree(len(b_))
        for i, q in enumerate(b_):
            kd.insert(q, i)
        kd.balance()
        worst = min(worst, (min(kd.find(q)[2] for q in a[a[:, 1] < np.median(a[:, 1])][::3]), f))
    say("  face and beard to hands and forearms, smallest gap between points of the skin: %.1f cm (frame %d)" % (worst[0] * 100, worst[1]))
    say("  the buffers end at y %.3f; in front of them (level distance) feet %.1f cm, knees and legs %.1f cm" % (buf, ahead["feet"] * 100, ahead["knees and legs"] * 100))
    S = body.skin(G[0])
    d = edge_dist(S[:, 1] - REF[1][1], S[:, 2] - REF[1][2])
    say("  skin inside the edge iron at frame 0 (deepest, mm): " + ", ".join("%s %.0f" % (body.names[b][len(PRE):], -d[body.owner == b].min() * 1000) for b in range(len(body.names)) if (body.owner == b).any() and d[body.owner == b].min() < -.001))
    return lines


def pictures(body, G, frames, path, cart, px, views, crop=None):
    sc = bpy.context.scene
    bc = sorted(glob.glob(os.path.join(ART, "Characters", "G50", "Textures", "*" + os.path.basename(BODY)[3:-4] + "_BC*")))
    if "V3" in BODY:
        bc = [os.path.join(ART, "Characters", "Textures", "T_SK_Prisoner_V3_BaseColor.png")]
    me = body.mesh
    me.materials.clear()
    me.materials.append(material(bc[0] if bc else None))
    ob = bpy.data.objects.new("body", me)
    sc.collection.objects.link(ob)
    fl = bpy.data.meshes.new("floor")
    fl.from_pydata([(-3, -3, 0), (3, -3, 0), (3, 3, 0), (-3, 3, 0)], [], [(0, 1, 2, 3)])
    fl.materials.append(material(None, (.30, .27, .24, 1)))
    flo = bpy.data.objects.new("floor", fl)
    sc.collection.objects.link(flo)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.type, sc.camera, sc.render.engine = "ORTHO", cam, "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.show_cavity, s.cavity_type, s.show_shadows = "STUDIO", "TEXTURE", True, "BOTH", True
    sc.display.shadow_focus = .5
    sc.view_settings.view_transform = "Standard"
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (.35, .38, .42)
    rows, tmp = [], os.path.join(os.path.dirname(path), "_tile.png")
    for d, at, scale, asp in views:
        row = []
        sc.render.resolution_x, sc.render.resolution_y = px, int(px * asp)
        cam.data.ortho_scale = scale * max(1, asp)
        d = Vector(d).normalized()
        cam.location, cam.rotation_euler = Vector(at) + d * 6, (-d).to_track_quat("-Z", "Y").to_euler()
        for f in frames:
            me.vertices.foreach_set("co", body.skin(G[f]).astype(np.float32).ravel())
            me.update()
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
    bpy.data.objects.remove(ob)
    bpy.data.objects.remove(flo)
    print("SHEET", path)


VIEWS = [((1, -.08, .06), (0, -.20, .84), 2.1, .9), ((1, -1.25, .55), (0, -.10, .82), 2.0, .95), ((-.75, 1, .45), (0, .0, .80), 2.0, .95)]
CLOSE = [((1, .15, .25), (.21, -.50, 1.08), .62, .8), ((.35, 1, .75), (0, -.50, 1.06), .8, .8), ((-.2, -1, .75), (0, -.50, 1.08), .8, .8)]

if __name__ == "__main__":
    keys = [O["clip"]] if "clip" in O else list(CLIPS)
    rig = RC.Rig()                                                                                 # starts an empty file
    body = Body(BODY)
    if O.get("export", "1") == "1":
        P_ = Pusher(body)
        for k in keys:
            rig.write(build(P_, k), CLIPS[k][0])
    if "out" in O:
        bpy.data.objects.remove(rig.arm)
        out = os.path.abspath(O["out"])
        obs, tree, cart = load_cart()
        for k in keys:
            G = played(body, os.path.join(base.RIG_DIR, CLIPS[k][0] + ".fbx"))
            for l in obs:
                l.hide_render = False
            with open(os.path.join(out, "numbers_%s.txt" % k), "w", encoding="utf8") as f:
                f.write("\n".join(measure(body, G, k, tree, cart)) + "\n")
            n = CLIPS[k][2]
            fr = [round(n * i / 8) for i in range(8)] if k == "walk" else [0, 30, 42, 48, 54, 66, 78, 95]
            if "frames" in O:
                fr = [int(x) for x in O["frames"].split(",")]
            pictures(body, G, fr, os.path.join(out, "g73_%s_sheet.png" % k), obs, int(O.get("px", 300)), VIEWS)
            if "close" in O:
                pictures(body, G, fr[:1] + fr[3:4], os.path.join(out, "g73_%s_hands.png" % k), obs, 700, CLOSE)
    print("DONE")
