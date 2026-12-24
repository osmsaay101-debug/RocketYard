"""G-109: the two body clips of the okey table, on the 65-bone prisoner skeleton. 30 fps.

Anim_Prisoner_V3_Sit_Okey       4 s loop: on the low stool, a hand at each end of the rack; he breathes twice, goes along his tiles with his eyes from
                                left to right, looks up at the table and once to the side, a finger taps on the end of the rack
Anim_Prisoner_V3_Sit_Okey_Play  0.8 s, played over the loop on the upper body only: the right hand takes a tile from the back step (frame 6..8), puts it
                                down on the cloth to the right of his rack (frame 14..16) and comes back; starts and ends as the loop at 0

Origin: the stool's middle on the floor (seat 32 cm high), he faces Blender -Y (Unreal +X of the seat point), his left is +X. The numbers below are cm,
(forward, right, up) from there, as in build_tuktuk_anims_g102.py. AOkeyTable: the table's edge 23 in front of him, its top 58 high, the rack's middle at
30, his thrown tiles lie at 25..34, right of 26. The arms are as long as those of the bodies in the game (SK_Prisoner_G50_1, SK_Zargana).

  blender -b --factory-startup -P Tools/Blender/build_okey_anims_g109.py -- [clip=sit|play] [export=0] [out=<folder: sheets and numbers>]
          [who=Prisoner_G50_1|Zargana] [frames=0,30,..] [px=360] [close=1]
"""
import math
import os
import random
import sys
import types

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_push_anims_g73 as P73  # noqa: E402
import build_tuktuk_anims_g102 as T102  # noqa: E402
import hand_g55 as H  # noqa: E402
from build_push_anims_g73 import A, SIDES, Body, curve, cyc, smooth, unit  # noqa: E402
from build_tuktuk_anims_g102 import cm, m  # noqa: E402
from build_vacuum_anims_g83 import G50, bump, mixed  # noqa: E402

O, RC, base = P73.O, P73.RC, P73.base
N = types.SimpleNamespace
SEAT, EDGE, TOP, RACK, HALF = 32., 23., 58., 30., 23.5
TABLE = A(EDGE + 48, 0, 0)
UP_, FACE = A(.6428, 0, .7660), A(-.7660, 0, .6428)                                                 # how a tile leans, SM_Okey_Rack
STEPS = (A(-3.6, 0, 1.0), A(.9, 0, 4.0))
CHEEK = [(-5.0, 0), (-5.0, 1.6), (-4.62, 2.46), (-4.22, 2.52), (-3.82, 2.34), (-1.0, 5.10), (-.16, 5.54), (.76, 5.24), (2.66, 7.12), (3.02, 7.34), (3.72, 6.94), (4.06, 5.0), (4.2, 2.0), (4.2, 0)]
THROWN = A(EDGE + 48 - 41.5, 27.6, TOP)
SIT_N, PLAY_N = 120, 24
SPREAD = dict(Index=-3, Middle=0, Ring=2, Pinky=6)                                                 # the fingers of a resting hand lie closer than in the open one


# ------------------------------------------------------------------------------------------------ what is round him: distances in cm
def box(p, lo, hi):
    q = np.abs(p - (A(*lo) + A(*hi)) / 2) - (A(*hi) - A(*lo)) / 2
    return np.linalg.norm(np.maximum(q, 0), axis=-1) + np.minimum(q.max(-1), 0)


def polygon(x, z, pts):
    """Signed distance to a closed outline"""
    d, inside = np.full(x.shape, 1e9), np.zeros(x.shape, bool)
    for (ax, az), (bx, bz) in zip(pts, pts[1:] + pts[:1]):
        ex, ez = bx - ax, bz - az
        t = np.clip(((x - ax) * ex + (z - az) * ez) / (ex * ex + ez * ez), 0, 1)
        d = np.minimum(d, np.hypot(x - ax - t * ex, z - az - t * ez))
        cross = (az > z) != (bz > z)
        with np.errstate(divide="ignore", invalid="ignore"):
            inside ^= cross & (x < (bx - ax) * (z - az) / (bz - az) + ax)
    return np.where(inside, -d, d)


def rack_dist(p):
    a, b = polygon(p[..., 0] - RACK, p[..., 2] - TOP, CHEEK), np.abs(p[..., 1]) - HALF
    return np.hypot(np.maximum(a, 0), np.maximum(b, 0)) + np.minimum(np.maximum(a, b), 0)


def tiles_dist(p):
    """The tiles on both steps as two boards, and those he has thrown away"""
    d = [box(p, (THROWN[0] - 2, 26.15, TOP), (THROWN[0] + 2, 29.05, TOP + 1.1)), box(p, (25.4, 30.75, TOP), (33.7, 45, TOP + 1.1))]
    for f in STEPS:
        q = p - A(RACK, 0, TOP) - f
        l = np.stack([q @ UP_, q[..., 1], q @ FACE], -1)
        d.append(box(l, (0, -22.4, 0), (4, 22.4, 1.1)))
    return np.minimum.reduce(d)


def table_dist(p):
    q = np.abs(p - TABLE)
    q[..., 2] = p[..., 2]
    top = box(q, (-48, -48, 54.65), (48, 48, 58.3))
    top = np.where((q[..., 0] < 46.2) & (q[..., 1] < 46.2) & (q[..., 2] > 56), q[..., 2] - TOP, top)
    apron = np.minimum(box(q, (39.9, 0, 47.08), (41.85, 41.85, 55)), box(q, (0, 39.9, 47.08), (41.85, 41.85, 55)))
    return np.minimum.reduce([top, apron, box(q, (37.3, 37.3, 0), (42.7, 42.7, 55))])


def stool_dist(p):
    return box(p, (-17, -17, SEAT - 3), (17, 17, SEAT))


def around(p):
    return np.minimum.reduce([rack_dist(p), tiles_dist(p), table_dist(p)])


# ------------------------------------------------------------------------------------------------ a hand on something
class Hand:
    """fingers, back: the way the fingers and the back of the hand point (forward, right, up); its skin is measured, not guessed"""

    def __init__(self, body, s):
        self.b, self.s, self.sd = body, s, body.hands[s]
        self.side = "Left" if s > 0 else "Right"
        own = np.array([n[len(P73.PRE):] for n in body.names])
        i = [k for k, n in enumerate(own) if n.startswith(self.side + "Hand")]
        w = body.W[:, i].sum(1)
        self.sel = np.where(w > .97)[0]
        self.palm = np.isin(own[body.owner[self.sel]], [self.side + x for x in ("Hand", "HandThumb1", "HandIndex1", "HandMiddle1", "HandRing1", "HandPinky1")])

    def axes(self, fingers, back):
        W, U = unit(m(A(*back))), m(A(*fingers))
        U = unit(U - W * (U @ W))
        M = np.stack([U, np.cross(U, W), W], 1)
        if np.linalg.det(M @ self.sd.B.T) < 0:
            M[:, 1] *= -1
        return M

    def local(self, angles):
        """Skin of the hand with these fingers, in the hand's own frame"""
        P = P73.Pose(self.b)
        P.fingers(self.side, angles)
        return ((self.b.skin(P.G, self.sel) - self.sd.o) @ self.sd.B) / self.sd.k

    def world(self, q, M, o):
        """-> cm, forward right up"""
        return cm(o + (np.asarray(q) * self.sd.k) @ M.T)

    def rest(self, fingers, back, reach, floor, give, top, thumb):
        """Beside the end of the rack: the lowest skin at `floor`, slid inwards until the palm presses `give` into it, then the fingers close"""
        M = self.axes(fingers, back)
        q = self.local({**{f: (0, 4, 3, SPREAD[f]) for f in H.FING}, "Thumb": thumb})
        o = A(0, 0, 0)
        w = self.world(q, M, o)
        z = floor - w[self.palm][:, 2].min()
        k = self.world(np.array([H.HAND["Middle"][0]]), M, o)[0]
        lo, hi = 0., 40.
        for _ in range(26):                                                                        # hi: free
            c = (lo + hi) / 2
            p = w + A(reach - k[0], -self.s * c, z)
            if rack_dist(p[self.palm]).min() < -give:
                lo = c
            else:
                hi = c
        o = m(A(reach - k[0], -self.s * hi, z))
        a = self.close(M, o, top, thumb)
        return N(M=M, o=o, a=a)

    def close(self, M, o, top, thumb, sink=.12):
        out = {"Thumb": thumb}
        for f in H.FING:
            sp, r, a = SPREAD[f], H.RAD[f], [0., 0., 0.]
            for i in range(3):
                while a[i] < top[f][i]:
                    a[i] += 1
                    q, g = H.fk({f: (*a, sp)}), []
                    for j in range(i, 3 if i else 1):
                        p, e = q[f, j][1], q[f, j + 1][1]
                        for t in np.linspace(.35 if j == i else 0, 1, 7):
                            g.append(float(around(self.world(p + (e - p) * t, M, o))) - (r[j] + (r[j + 1] - r[j]) * t) * self.sd.k * 100 * .95)
                    if min(g) < -sink:
                        a[i] -= 1
                        break
            out[f] = (*a, sp)
        return out

    def pinch(self, fingers, back, at, angles):
        """The tips of thumb and first finger at a place"""
        M = self.axes(fingers, back)
        q = H.fk(angles)
        (A0, a), (B0, b) = q["Index", 3], q["Thumb", 3]
        c = (a - A0[:, 2] * H.RAD["Index"][3] - A0[:, 0] * .004 + b - B0[:, 2] * H.TH_R[3] - B0[:, 0] * .004) / 2
        return N(M=M, o=m(A(*at)) - M @ (c * self.sd.k), a=angles)

    def tips(self, fingers, back, at, angles):
        """The pads of first and middle finger on a place"""
        M = self.axes(fingers, back)
        q = H.fk(angles)
        c = np.mean([q[f, 3][1] - q[f, 3][0][:, 2] * H.RAD[f][3] * .9 for f in ("Index", "Middle")], 0)
        return N(M=M, o=m(A(*at)) - M @ (c * self.sd.k), a=angles)


def between(a, b, w, lift=0.):
    """One hold to the next"""
    qa, qb = Matrix(a.M.tolist() if np.linalg.det(a.M) > 0 else (a.M * A(1, -1, 1)).tolist()).to_quaternion(), Matrix(b.M.tolist() if np.linalg.det(b.M) > 0 else (b.M * A(1, -1, 1)).tolist()).to_quaternion()
    M = np.array(qa.slerp(qb, w).to_matrix()) * (A(1, 1, 1) if np.linalg.det(a.M) > 0 else A(1, -1, 1))
    return N(M=M, o=a.o + (b.o - a.o) * w + A(0, 0, .01 * lift), a=mixed(a.a, b.a, w))


# ------------------------------------------------------------------------------------------------ the one who sits
class Player(T102.Sitter):
    def __init__(self, body):
        self.b = body
        self.h = {s: Hand(body, s) for _, s in SIDES}
        # ring and little finger go round the far edge of the rack's end, the two above it only hang over it
        ends = {1: dict(Index=(8, 20, 12), Middle=(9, 30, 18), Ring=(30, 84, 40), Pinky=(34, 84, 38)), -1: dict(Index=(12, 26, 14), Middle=(12, 36, 20), Ring=(30, 84, 40), Pinky=(34, 84, 38))}
        self.hold = {1: self.h[1].rest((1, .02, .02), (.06, -1, .16), 31.0, TOP + .5, .15, ends[1], (10, 6, 2, 16, 18)),
                     -1: self.h[-1].rest((1, 0, .05), (.06, 1, .12), 30.4, TOP + 1.35, .15, ends[-1], (8, 8, 0, 12, 14))}
        for s, g in self.hold.items():
            print("HAND", s, "wrist", cm(g.o).round(1), {f: tuple(round(x) for x in a) for f, a in g.a.items()})
        r = self.h[-1]
        slot = A(RACK, 13.5, TOP) + STEPS[1] + UP_ * 3.1
        self.take = r.pinch((.66, -.22, -.72), (.72, .10, .68), slot + FACE * .55, H.POSES["pinch"])
        self.lay = r.tips((.92, .10, -.30), (.26, .06, .96), THROWN + A(.4, 0, 1.12), dict(H.POSES["relaxed"], Index=(18, 20, 9, -2), Middle=(20, 21, 10, 0), Ring=(17, 19, 9, 2), Pinky=(12, 16, 8, 6), Thumb=(16, -8, 16, 18, 16)))
        for g, fn in ((self.take, rack_dist), (self.lay, around)):                                 # up until no finger is in the wood, the cloth or a tile
            q, n = r.local(g.a), 0
            while fn(r.world(q, g.M, g.o)).min() < -.12 and n < 60:
                g.o, n = g.o + A(0, 0, .001), n + 1
            print("HAND lifted by %.1f cm, wrist %s" % (n / 10, cm(g.o).round(1)))

    def put(self, P, s, g, hint):
        side, sd = "Left" if s > 0 else "Right", self.b.hands[s]
        f = P.arm(side, g.o + g.M @ sd.B.T @ (self.b.joint(side + "Hand") - sd.o), g.M @ sd.B.T, m(A(*hint)))
        P.fingers(side, g.a)
        return f

    def pose(self, c, steer=0.):
        P = self.trunk(c)
        self.feet(P, c)
        return P, {s: self.put(P, s, c.hold[s], c.elbow[s]) for _, s in SIDES}


def lifted(g, w, tap=None):
    """The hand gives a little: the fingers loosen by w (0..1)"""
    a = {}
    for i, f in enumerate(H.FING):
        l = w * (.6 + .15 * i) + (tap or {}).get(f, 0.)
        x = g.a[f]
        a[f] = (x[0] - 7 * l, x[1] - 14 * l, x[2] - 8 * l, x[3])
    t = g.a["Thumb"]
    a["Thumb"] = (t[0] - 3 * w, t[1], t[2], t[3] - 5 * w, t[4] - 5 * w)
    return N(M=g.M, o=g.o, a=a)


HIPS = {"up": SEAT + 19.8}


def seated(p):
    """What both clips share; p 0..1 through the loop"""
    b, b2, shift = T102.breath(p), T102.breath(p, .05), cyc(p, .30)
    c = N(p=p, b=b, b2=b2, shift=shift)
    c.hips = A(-8.4 + .15 * cyc(p, .1), .5 * shift, HIPS["up"] + .10 * b)
    c.pelvis = (2 - .4 * b, .5 * shift, -.9 * shift)
    c.waist = (9 - .8 * b, .4 * shift, -.2 * shift)
    c.chest = (15 - 1.9 * b2, 0, .6 * shift)
    c.head = (24 + .7 * b2, 0, .3 * shift)
    c.blades = {1: (13 + .6 * shift, 1 + 2.3 * b2), -1: (13 - .6 * shift, 1 + 2.3 * b2)}
    c.elbow = {1: (-26, -46 - 2 * b2, -44), -1: (-28, 44 + 2 * b2, -46)}
    c.feet = {1: ((26, -19, 0), 0, 0, 15, .16 + .012 * shift), -1: ((21, 20.5, 0), 0, 0, 19, .19 + .012 * shift)}
    return c


def sit(h, p):
    # .04 .. .46 along his tiles from left to right, .50 .. .70 the table, .72 .. .86 the one on his left, then his tiles again
    c = seated(p)
    along = curve([(0, .05), (.07, .85), (.13, .95), (.24, .35), (.30, .20), (.42, -.85), (.48, -.80), (.56, .0), (.68, .10), (.76, 1.35), (.84, 1.30), (.94, .15)], p)
    up = curve([(0, .06), (.08, 0), (.46, 0), (.54, .85), (.68, .92), (.75, 1.12), (.84, 1.05), (.94, .15)], p)
    late = curve([(0, .06), (.10, 0), (.49, 0), (.58, .85), (.70, .92), (.78, 1.1), (.87, 1.0), (.97, .12)], p)
    c.head = T102.plus(c.head, -21 * up, 15 * along, 2.2 * along)
    c.chest = T102.plus(c.chest, -3.5 * late, 2.0 * along, .5 * along)
    c.waist = T102.plus(c.waist, -1.5 * late, .8 * along, 0)
    give = {1: .10 + .10 * cyc(p, .62) + .35 * bump(p, .52, .58, .64, .74), -1: .10 + .10 * cyc(p, .2)}
    t = lambda q: bump(q, .555, .575, .580, .600) + bump(q, .612, .632, .637, .660) + .8 * bump(q, .672, .692, .697, .725)
    c.hold = {1: lifted(h.hold[1], give[1]), -1: lifted(h.hold[-1], give[-1], dict(Index=1.5 * t(p), Middle=.45 * t(p - .006)))}
    return c


def play(h, p):
    c = seated(0.)
    f = p * PLAY_N
    s0 = sit(h, 0.)
    c.hold, c.head, c.chest, c.waist = s0.hold, s0.head, s0.chest, s0.waist
    go, lay, back = smooth(f / 6.5), smooth((f - 8) / 6), smooth((f - 16) / 8)
    w = go * (1 - back)
    at = lay * (1 - back)
    c.waist = T102.plus(c.waist, 2.5 * w + 1.0 * at, 2.5 * go * (1 - lay) - 3.5 * at, 1.2 * at)
    c.chest = T102.plus(c.chest, 3.0 * w + 1.5 * at, 4.0 * go * (1 - lay) - 5.0 * at, -2.0 * at)
    c.head = T102.plus(c.head, 1.0 * w - 1.0 * at, -5 * go * (1 - lay) - 21 * at, -2.0 * at)
    c.blades = {1: c.blades[1], -1: (c.blades[-1][0] + 5 * w, c.blades[-1][1] + 4 * w + 3 * math.sin(math.pi * lay) * (1 - back))}
    c.elbow = {1: c.elbow[1], -1: tuple(a + (b - a) * w for a, b in zip(c.elbow[-1], (-26, 58, -30)))}
    r = c.hold[-1]
    arc = lambda x: 4 * x * (1 - x)
    if f <= 8:
        g = between(r, h.take, go, 8.0 * arc(go) ** .9)
        openness = bump(f, 1, 4, 5, 7.5)
        g.a = mixed(g.a, H.POSES["claw"], .55 * openness)
    elif f <= 16:
        g = between(h.take, h.lay, lay, 10.0 * arc(lay) ** .8)
    else:
        g = between(h.lay, r, back, 7.0 * arc(back) ** .8)
    c.hold = {1: c.hold[1], -1: g}
    return c


CLIPS = {"sit": ("Anim_Prisoner_V3_Sit_Okey", sit, SIT_N), "play": ("Anim_Prisoner_V3_Sit_Okey_Play", play, PLAY_N)}


def frames_of(h, key, frames=None):
    name, fn, n = CLIPS[key]
    G, full = [], []
    for i in frames if frames is not None else range(n + (key == "play")):
        P, f = h.pose(fn(h, i / n))
        G.append(P.G)
        full.append((f[1], f[-1]))
    if frames is None and key == "sit":
        G.append(G[0].copy())
    full = np.array(full)
    print("NUM %s: arms straight left %.3f..%.3f right %.3f..%.3f" % (name, full[:, 0].min(), full[:, 0].max(), full[:, 1].min(), full[:, 1].max()))
    return np.array(G)


# ------------------------------------------------------------------------------------------------ looking and measuring
def measure(h, G, key, names):
    """Smallest distances in cm between the skin and what is round it (below 0: inside)"""
    b = h.b
    own = np.array([n[len(P73.PRE):] for n in b.names])[b.owner]
    is_ = lambda *w: np.array([any(x in o for x in w) for o in own])
    hand = {s: np.array([o.startswith(s + "Hand") for o in own]) for s, _ in SIDES}
    part = {"left hand": hand["Left"], "right hand": hand["Right"], "forearms": is_("ForeArm"), "upper arms": np.isin(own, ("LeftArm", "RightArm")), "trunk": is_("Hips", "Spine"), "head": is_("Head", "Neck"),
            "thighs": is_("UpLeg"), "shins and feet": np.isin(own, ("LeftLeg", "RightLeg", "LeftFoot", "RightFoot", "LeftToeBase", "RightToeBase"))}
    out = {}
    for f, g in zip(names, G):
        S = cm(b.skin(g))
        for k, sel in part.items():
            q = S[sel]
            for w, fn in (("rack", rack_dist), ("tiles", tiles_dist), ("table", table_dist)) if "hand" in k or "arm" in k or k == "head" else (("table", table_dist),):
                d = fn(q)
                out.setdefault(k + "-" + w, []).append((d.min(), f, tuple(q[d.argmin()].round(1))))
        seat = np.isin(own, ("Hips", "LeftUpLeg", "RightUpLeg")) & (np.abs(S[:, 1]) < 10) & (np.abs(S[:, 0] + 5) < 9)
        out.setdefault("under the seat's top", []).append((S[seat][:, 2].min() - SEAT, f, tuple(S[seat][S[seat][:, 2].argmin()].round(1))))
        th = S[is_("UpLeg")]
        from mathutils.kdtree import KDTree
        kd = KDTree(len(th))
        for i, q in enumerate(th):
            kd.insert(q, i)
        kd.balance()
        q = S[is_("ForeArm") | hand["Left"] | hand["Right"]][::3]
        d = [kd.find(x)[2] for x in q]
        out.setdefault("forearms and hands-thighs", []).append((min(d), f, tuple(q[int(np.argmin(d))].round(1))))
    for k, v in out.items():
        v = min(v)
        print("NUM  %-28s %5.1f  frame %s at %s" % (k, v[0], v[1], tuple(float(x) for x in v[2])))


def bring(path, M, tex=None, col=(.5, .5, .5, 1)):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    out = []
    for o in [o for o in bpy.data.objects if o not in old]:
        if o.type != "MESH" or o.name.startswith("UCX"):
            bpy.data.objects.remove(o)
            continue
        o.data.transform(Matrix(M.tolist()) @ o.matrix_world)
        o.parent, o.matrix_world = None, Matrix()
        o.data.materials.clear()
        o.data.materials.append(P73.material(tex, col))
        out.append(o)
    return out


def props(key):
    art = os.path.join(base.ROOT, "SourceArt", "Art")
    okey = os.path.join(art, "Props", "Okey")
    turn = np.array([[0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], np.float64)          # its +x runs away from him

    def at(v, R=np.eye(3)):
        T = np.eye(4)
        T[:3, :3], T[:3, 3] = R, m(A(*v))
        return T
    bc = os.path.join(okey, "T_Okey_Table_BC.png")
    stool = [os.path.join(art, "DormIsland", x) for x in ("T_Dorm_CardTable_BC.png", "Textures/T_Dorm_CardTable_BC.png")]
    o = bring(os.path.join(okey, "SM_Okey_Table.fbx"), at(TABLE) @ turn, bc) + bring(os.path.join(okey, "SM_Okey_Rack.fbx"), at((RACK, 0, TOP)) @ turn, bc)
    o += bring(os.path.join(art, "DormIsland", "SM_Dorm_CardStool.fbx"), np.eye(4) @ turn, next((x for x in stool if os.path.exists(x)), None), (.45, .30, .18, 1))
    tile = bring(os.path.join(okey, "SM_OkeyTile.fbx"), np.eye(4), None, (.90, .85, .70, 1))[0]
    rnd = random.Random(5)
    spots = [(A(RACK, (c - 7) * 3, TOP) + STEPS[k] + UP_ * 2, UP_, FACE) for k in (0, 1) for c in range(15) if rnd.random() < .75 and not (key == "play" and k == 1 and 10 <= c <= 12)]
    spots += [(THROWN + A(0, 0, .02), A(1, 0, 0), A(0, 0, 1))] + [(A(31.7 - 4.25 * (i % 2), 32.2 + i // 2 * 3.05, TOP + .02), A(1, 0, 0), A(0, 0, 1)) for i in range(6)]
    for p, u, n in spots:
        x, z = unit(m(u)), unit(m(n))
        T = at(p, np.stack([x, np.cross(z, x), z], 1))
        q = bpy.data.objects.new("tile", tile.data)
        q.matrix_world = Matrix(T.tolist())
        bpy.context.scene.collection.objects.link(q)
        o.append(q)
    bpy.data.objects.remove(tile)
    return o


VIEWS = {"sit": [((1, .02, .10), (0, -.15, .66), 1.55, 1), ((-.55, -1, .55), (0, -.15, .66), 1.55, 1), ((.75, .8, .9), (0, -.2, .66), 1.45, 1)]}
VIEWS["play"] = [((-1, -.25, .25), (0, -.2, .68), 1.5, 1), ((-.35, -1, .75), (0, -.2, .68), 1.35, 1), ((-.9, .7, 1.1), (0, -.25, .68), 1.2, 1)]
CLOSE = {-1: [((-1, -.2, .5), (-.25, -.28, .63), .52, 1), ((-.4, -1, .6), (-.25, -.28, .63), .52, 1), ((-.3, 1, 1.1), (-.22, -.28, .63), .52, 1), ((0, -.01, 1), (-.22, -.28, .63), .52, 1)],
         1: [((1, -.2, .5), (.25, -.28, .63), .52, 1), ((.4, -1, .6), (.25, -.28, .63), .52, 1), ((.3, 1, 1.1), (.22, -.28, .63), .52, 1), ((0, -.01, 1), (.22, -.28, .63), .52, 1)]}

if __name__ == "__main__":
    keys = [O["clip"]] if "clip" in O else list(CLIPS)
    rig = RC.Rig()
    bodies = {n: Body(os.path.join(G50, "SK_%s.fbx" % n)) for n in ("Zargana", "Prisoner_G50_1")}
    if O.get("export", "1") == "1":
        h = Player(bodies["Prisoner_G50_1"])
        for k in keys:
            G = frames_of(h, k)
            for a, b in ((G[0], G[-1]),):
                print("NUM %s: first against last frame %.3f mm" % (CLIPS[k][0], np.abs(a - b)[:, :3, 3].max() * 1000))
            rig.write(G, CLIPS[k][0])
    if "out" in O:
        bpy.data.objects.remove(rig.arm)
        who = O.get("who", "Prisoner_G50_1")
        h = Player(bodies[who])
        P73.BODY = os.path.join(G50, "SK_%s.fbx" % who)
        out = os.path.abspath(O["out"])
        os.makedirs(out, exist_ok=True)
        for k in keys:
            n = CLIPS[k][2]
            every = list(range(0, n + 1, 6 if k == "sit" else 1))
            measure(h, frames_of(h, k, every), k, every)
            fr = [int(x) for x in O["frames"].split(",")] if "frames" in O else [0, 14, 52, 76, 96] if k == "sit" else [0, 4, 7, 11, 15, 20]
            ob = props(k)
            G = frames_of(h, k, fr)
            P73.pictures(h.b, G, range(len(fr)), os.path.join(out, "okey_%s_%s.png" % (k, who)), ob, int(O.get("px", 360)), VIEWS[k])
            if "close" in O:
                for s in (1, -1) if k == "sit" else (-1,):
                    P73.pictures(h.b, G[:1] if k == "sit" else G, range(1 if k == "sit" else len(fr)), os.path.join(out, "okey_%s_%s_hand%+d.png" % (k, who, s)), ob, int(O.get("px", 360)), CLOSE[s])
            for q in ob:
                bpy.data.objects.remove(q)
    print("DONE")
