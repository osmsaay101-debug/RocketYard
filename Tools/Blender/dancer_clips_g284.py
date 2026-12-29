"""
G-284: the clips of the club's belly dancer on her own skeleton: Dance (16 s, 120 beats a minute), Bored (4 s), Walk (1.5 s, 110 cm/s), Thanks (2 s), Huff (1.6 s).

  blender -b --factory-startup -P Tools/Blender/dancer_clips_g284.py -- [Dance Bored Walk Thanks Huff] [sheet=<folder>] [views=0,90] [frames=0,20,...]
    without sheet=: SourceArt/Art/Characters/G50/Anim_Club_Dancer_<clip>.fbx         with it: a sheet of pictures per clip, nothing exported

Needs Saved/G284/dancer.blend (build_dancer_g284.py mesh). Poses are written as turns away from the rest pose in stage space. The hips speak, the ribs stay quiet over them;
skirt, hair, the belt's fringe and the cords at her hips follow by a small simulation. Lengths, the beat and the first/last pose fit Source/RocketYard/Activities/ClubStage.cpp and the music.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector

import build_dancer_g284 as D

FPS, BEAT, TAU = 30, 15, 2 * math.pi
step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, float) - a) / (b - a), 0, 1))
smooth = lambda t: (lambda q: q * q * (3 - 2 * q))(np.clip(t, 0, 1))
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-9)
SIDES = (("Left", 1), ("Right", -1))


def rot(axis, deg):
    x, y, z = unit(axis)
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    C = 1 - c
    return np.array([[c + x * x * C, x * y * C - z * s, x * z * C + y * s], [y * x * C + z * s, c + y * y * C, y * z * C - x * s], [z * x * C - y * s, z * y * C + x * s, c + z * z * C]])


euler = lambda p, y, r: rot((0, 0, 1), y) @ rot((0, 1, 0), r) @ rot((1, 0, 0), p)          # pitch + = forward, yaw + = to her left, roll + = to her left


def part(R, f):
    """The f-th part of a turn."""
    a = math.degrees(math.acos(np.clip((np.trace(R) - 1) / 2, -1, 1)))
    if a < 1e-5:
        return np.eye(3)
    return rot((R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]), a * f)


def twist(R, axis):
    """How far R turns about axis, degrees."""
    ax = unit(axis)
    o = unit(np.cross(ax, (.3, .5, .8)))
    q = R @ o
    d = R @ ax
    v = np.cross(d, ax)                                                                             # swing it back first
    s = np.linalg.norm(v)
    if s > 1e-7:
        q = rot(v, math.degrees(math.atan2(s, d @ ax))) @ q
    return math.degrees(math.atan2(np.cross(o, q) @ ax, o @ q))


def frame(a, b):
    a = unit(a)
    b = unit(np.asarray(b, float) - a * (np.asarray(b, float) @ a))
    return np.stack([a, b, np.cross(a, b)], 1)


# ------------------------------------------------------------------------------------------------ the skeleton at rest
def load():
    global H, PAR, ORDER, RESTM, ARM
    bpy.ops.wm.open_mainfile(filepath=os.path.join(D.SAVE, "dancer.blend"))
    ARM = bpy.data.objects["Armature"]
    b = ARM.data.bones
    BALL[1], HEEL[1] = ARM["ball_y"], ARM["heel_y"]                                                 # where her shoes touch the floor
    ORDER = []
    todo = [q for q in b if not q.parent]
    while todo:
        q = todo.pop(0)
        ORDER.append(q.name)
        todo += list(q.children)
    H = {q.name: np.array(q.head_local, float) for q in b}
    globals()["TAIL"] = {q.name: np.array(q.tail_local, float) for q in b}
    PAR = {q.name: q.parent.name if q.parent else None for q in b}
    RESTM = {q.name: np.array(q.matrix_local, float) for q in b}
    for pb in ARM.pose.bones:
        pb.rotation_mode = "QUATERNION"


# ------------------------------------------------------------------------------------------------ tables
def keyed(keys, n, unit_=BEAT):
    """keys [(time, number or tuple)] in order -> (n + 1, d), eased from key to key, held outside."""
    out = np.zeros((n + 1, np.atleast_1d(np.array(keys[0][1], float)).size))
    ks = [(k[0] * unit_, np.atleast_1d(np.array(k[1], float))) for k in keys]
    for f in range(n + 1):
        i = sum(1 for k in ks if k[0] <= f + 1e-6) - 1
        if i < 0 or i == len(ks) - 1:
            out[f] = ks[max(i, 0)][1]
        else:
            (t0, a), (t1, b) = ks[i], ks[i + 1]
            out[f] = a + (b - a) * smooth((f - t0) / (t1 - t0))
    return out


def soften(a, s, loop=True):
    k = np.arange(-int(4 * s), int(4 * s) + 1)
    w = np.exp(-.5 * (k / s) ** 2)
    w /= w.sum()
    n = len(a) - 1
    if loop:
        out = sum(w[i] * a[(np.arange(n) + d) % n] for i, d in enumerate(k))
        return np.concatenate([out, out[:1]])
    ext = lambda j: np.where((j < 0)[:, None], 2 * a[0] - a[np.clip(-j, 0, n)], np.where((j > n)[:, None], 2 * a[n] - a[np.clip(2 * n - j, 0, n)], a[np.clip(j, 0, n)]))
    return sum(w[i] * ext(np.arange(n + 1) + d) for i, d in enumerate(k))


def pulses(n, at, w=2.2, unit_=BEAT, loop=True):
    f = np.arange(n + 1)[:, None] - np.array(at, float)[None] * unit_
    if loop:
        f = (f + n / 2) % n - n / 2
    return np.exp(-.5 * (f / w) ** 2).max(1)


# hands, left side, in the chest's rest space: wrist, elbow hint, fingers, palm, curls (thumb, index, middle, ring, little finger)
SOFT = (8, -4, 12, 8, -4)
FIST = (22, 34, 36, 36, 36)
HAND = dict(                                                                                         # she stands on her heels already
    crown=((.018, -.060, 1.775), (1, .20, -.1), (-.50, -.12, .85), (-.10, -1, -.10), (6, -2, 9, 3, -5)),             # wrists crossed over her head
    crown2=((.022, .010, 1.790), (1, .30, -.1), (-.50, .05, .85), (.05, -1, .05), (6, -4, 8, 2, -5)),
    high=((.215, -.070, 1.765), (1, .25, -.1), (-.22, -.10, .95), (-.55, -.80, .05), (6, -4, 9, 2, -6)),
    side=((.630, -.090, 1.275), (.1, .55, -1), (.92, -.25, .22), (-.05, -.55, -.85), (6, -4, 9, 2, -6)),
    low=((.500, -.090, .985), (.5, .8, -.2), (.70, -.35, -.35), (-.45, -.25, -.85), (6, -4, 8, 2, -5)),
    temple=((.265, -.075, 1.610), (1, .25, -.2), (-.55, .10, .80), (-.55, -.80, -.10), (6, -2, 9, 4, -3)),
    chestl=((.150, -.300, 1.330), (1, .1, -.45), (-.70, -.35, .55), (-.25, -.80, -.50), (6, -4, 8, 2, -5)),
    hip=((.300, -.020, 1.015), (1, .75, .1), (-.42, -.55, -.62), (-.90, .25, .10), (10, 8, 12, 14, 16)),
    down=((.375, -.040, .905), (.6, .8, 0), (.35, -.30, -1), (-1, -.15, -.2), (6, 4, 12, 14, 14)),
    front=((.300, -.320, 1.250), (1, .1, -.55), (-.35, -.80, .45), (-.80, .25, -.5), (4, 2, 6, 8, 8)),
    wave=((.390, -.170, 1.580), (.9, .3, -.9), (.10, -.10, 1), (-.10, -1, .05), (0, 0, 0, 2, 4)),
    offer=((.500, -.210, 1.200), (.4, .6, -1), (.80, -.55, .10), (-.10, -.25, 1), (8, 0, 8, 10, 8)),
    heart=((.090, -.235, 1.215), (.9, -.1, -.7), (-1, .10, .25), (.10, .95, -.20), (6, 6, 8, 10, 10)),
    watch=((.040, -.330, 1.270), (1, -.1, -.5), (-1, -.10, .05), (-.05, -.35, -.95), (8, 14, 18, 20, 20)),
    shrug=((.440, -.210, 1.200), (.5, .8, -.8), (.85, -.50, .15), (-.10, -.05, 1), (4, 2, 10, 14, 14)),
    enough=((.300, -.380, 1.340), (1, .1, -.8), (.15, -.45, .90), (-.05, -.90, -.42), (0, 0, 0, 0, 0)),
)


def hand(name, **k):
    v = np.concatenate([np.array(k.get(p, v), float) for p, v in zip(("w", "e", "f", "p", "g"), HAND[name])])
    return v


BALL, HEEL, PIV = np.array([0, -.139, .0]), np.array([0, .046, .0]), np.array([0, -.02, 0])


def ankle(f, s):
    """Ankle in stage space for a foot row (x, y, lift, yaw, pitch) of the left (s = 1) or right foot; it turns about ball or heel."""
    x, y, z, yaw, p = f
    piv = BALL if p > 0 else HEEL
    r = H[("Left" if s > 0 else "Right") + "Foot"]
    v = piv + rot((1, 0, 0), p) @ (np.array([0, 0, r[2]]) - piv)
    return np.array([r[0] + x, r[1] + y, z]) + rot((0, 0, 1), yaw) @ v


class Moves:
    def __init__(self, n, loop=True):
        self.n, self.loop = n, loop
        z = lambda d: np.zeros((n + 1, d))
        self.hips, self.pel, self.chest, self.head, self.slide = z(3), z(3), z(3), z(3), z(1)
        self.turn, self.shrug, self.lid = z(1), z(1), z(1)
        self.quick = z(3)                                                                            # shimmy: on top of pel, never softened
        self.L, self.R = z(5), z(5)
        self.HL, self.HR = np.tile(hand("down"), (n + 1, 1)), np.tile(hand("down"), (n + 1, 1))

    def settle(self, follow=.62, soft=5., arms=1.8, bend=-.022):
        """Hips over the foot that carries, low enough for both legs; everything gets its softness."""
        for f in (self.L, self.R):                                                                   # on heels the foot has less way left to stretch
            f[:, 4] = np.where(f[:, 4] > 0, f[:, 4] * .55, f[:, 4] * .8)
        l, r = self.L, self.R
        up = lambda f: np.clip(1 - f[:, 2] / .030 - np.abs(f[:, 4]) / 60, .06, 1)
        wl, wr = up(l), up(r)
        R = [rot((0, 0, 1), t) for t in self.turn[:, 0]]
        ank = {s: np.stack([ankle(f[i], s) for i in range(self.n + 1)]) for f, s in ((l, 1), (r, -1))}
        flat_ = {s: np.stack([ankle((*f[i, :2], 0, f[i, 3], 0), s) for i in range(self.n + 1)]) for f, s in ((l, 1), (r, -1))}
        mid = (H["LeftFoot"] + H["RightFoot"]) / 2 - PIV
        c = (flat_[1] * wl[:, None] + flat_[-1] * wr[:, None]) / (wl + wr)[:, None] - PIV - np.stack([q @ mid for q in R])
        self.hips[:, :2] += soften(c[:, :2] * follow, soft, self.loop)
        for k in ("pel", "chest", "head", "shrug", "slide"):
            setattr(self, k, soften(getattr(self, k), 1.4, self.loop))
        self.pel = self.pel + self.quick
        dz = np.full(self.n + 1, 9.)
        for s, side in ((1, "Left"), (-1, "Right")):
            L1, L2 = np.linalg.norm(H[side + "Leg"] - H[side + "UpLeg"]), np.linalg.norm(H[side + "Foot"] - H[side + "Leg"])
            for i in range(self.n + 1):
                o = R[i] @ (H["Hips"] - PIV + euler(*self.pel[i]) @ (H[side + "UpLeg"] - H["Hips"])) + PIV + np.append(self.hips[i, :2], 0)
                q = ((ank[s][i, :2] - o[:2]) ** 2).sum()
                dz[i] = min(dz[i], math.sqrt(max(((L1 + L2) * .9965) ** 2 - q, .3)) + ank[s][i, 2] - o[2])
        want = np.minimum(self.hips[:, 2] + bend, dz)
        self.hips[:, 2] = np.minimum(soften(want[:, None], 1.6, self.loop)[:, 0], dz)
        self.HL, self.HR = soften(self.HL, arms, self.loop), soften(self.HR, arms, self.loop)
        return self


# ------------------------------------------------------------------------------------------------ one frame
def limb(o, L1, L2, target, pole):
    """-> middle joint"""
    d = target - o
    D_ = min(np.linalg.norm(d), (L1 + L2) * .9985)
    d = unit(d)
    a = (L1 * L1 - L2 * L2 + D_ * D_) / (2 * D_)
    h = math.sqrt(max(L1 * L1 - a * a, 0))
    p = unit(np.asarray(pole, float) - d * (np.asarray(pole, float) @ d))
    return o + d * a + p * h, o + d * D_


def solve(m, i):
    """-> {bone: (turn away from rest, place of its head)} for everything but skirt and hair."""
    P = {}
    T = rot((0, 0, 1), m.turn[i, 0])
    pel, ch, hd = euler(*m.pel[i]), euler(*m.chest[i]), euler(*m.head[i])

    def put(n, R):
        p = PAR[n]
        P[n] = (R, P[p][1] + P[p][0] @ (H[n] - H[p]))
    P["Hips"] = (T @ pel, T @ (H["Hips"] - PIV) + PIV + m.hips[i])
    rel = pel.T @ ch
    sl = float(m.slide[i, 0])                                                                        # ribs to one side: bends below, straight above
    for n, f, k in (("Spine", .22, 1.), ("Spine1", .50, 1.), ("Spine2", .80, -.35)):
        put(n, T @ pel @ part(rel, f) @ rot((0, 1, 0), sl * k))
    put("Chest", T @ ch)
    reh = ch.T @ hd
    put("Neck", T @ ch @ part(reh, .35)), put("Neck1", T @ ch @ part(reh, .68)), put("Head", T @ hd)
    for side, s in SIDES:
        put(side + "Lid", P["Head"][0] @ rot((1, 0, 0), float(m.lid[i, 0])))
    # legs
    for (side, s), f in zip(SIDES, (m.L[i], m.R[i])):
        up_, lo, ft, to = (side + q for q in ("UpLeg", "Leg", "Foot", "ToeBase"))
        put(up_, np.eye(3))
        o = P[up_][1]
        yaw = float(f[3])
        k, a = limb(o, np.linalg.norm(H[lo] - H[up_]), np.linalg.norm(H[ft] - H[lo]), ankle(f, s), rot((0, 0, 1), m.turn[i, 0] + ((yaw - m.turn[i, 0] + 180) % 360 - 180) * .7 + s * 8) @ (0, -1, 0))
        fw = rot((0, 0, 1), m.turn[i, 0] + ((yaw - m.turn[i, 0] + 180) % 360 - 180) * .7 + s * 8) @ (0, -1, 0)
        f0 = rot((0, 0, 1), s * 8) @ (0, -1, 0)
        A = frame(k - o, np.cross(fw, k - o)) @ frame(H[lo] - H[up_], np.cross(f0, H[lo] - H[up_])).T
        put(up_, A)
        B = frame(a - k, np.cross(fw, a - k)) @ frame(H[ft] - H[lo], np.cross(f0, H[ft] - H[lo])).T
        put(lo, B)
        put(side + "UpLegTwist", A @ rot(H[lo] - H[up_], -.6 * twist(P["Hips"][0].T @ A, H[lo] - H[up_])))
        Fr = rot((0, 0, 1), yaw) @ rot((1, 0, 0), f[4])
        put(ft, Fr)
        put(to, rot((0, 0, 1), yaw) @ rot((1, 0, 0), float(f[4]) * min(1, float(f[2]) / .06)) if f[4] > 0 else Fr)
    # arms
    C, c0 = P["Chest"]
    for (side, s), hv in zip(SIDES, (m.HL[i], m.HR[i])):
        fl = lambda v: np.array([v[0] * s, v[1], v[2]], float)
        w = c0 + C @ (fl(hv[:3]) - H["Chest"])
        sh, ua, fa, ha = (side + q for q in ("Shoulder", "Arm", "ForeArm", "Hand"))
        L1, L2 = np.linalg.norm(H[fa] - H[ua]), np.linalg.norm(H[ha] - H[fa])
        pole = C @ fl(hv[3:6])
        put(sh, C), put(ua, C)
        k, _ = limb(P[ua][1], L1, L2, w, pole)
        lift = 27 * float(step(-.35, .95, (C.T @ unit(k - P[ua][1]))[2])) + float(m.shrug[i, 0])
        put(sh, C @ rot((0, 1, 0), -s * lift))
        put(ua, C)
        o = P[ua][1]
        k, a = limb(o, L1, L2, w, pole)
        nrm = np.cross(k - o, a - k)
        n0 = np.cross(H[fa] - H[ua], H[ha] - H[fa])
        if np.linalg.norm(nrm) < 1e-4:
            nrm = C @ n0
        A = frame(k - o, nrm) @ frame(H[fa] - H[ua], n0).T
        B = frame(a - k, nrm) @ frame(H[ha] - H[fa], n0).T
        put(ua, A), put(fa, B)
        put(side + "ArmTwist", A @ rot(H[fa] - H[ua], -.6 * twist(P[sh][0].T @ A, H[fa] - H[ua])))
        f0, ac = unit(H[side + "HandMiddle1"] - H[ha]), H[side + "HandIndex1"] - H[side + "HandPinky1"]
        p0 = np.cross(f0, ac)
        p0 = unit(p0 if p0[2] < 0 else -p0)
        G = frame(C @ fl(hv[6:9]), C @ fl(hv[9:12])) @ frame(f0, p0).T
        put(ha, G)
        tw = twist(B.T @ G, H[ha] - H[fa])
        put(side + "ForeTwist1", B @ rot(H[ha] - H[fa], .33 * tw)), put(side + "ForeTwist2", B @ rot(H[ha] - H[fa], .72 * tw))
        for g, c in zip(D.FINGERS, hv[12:]):
            ax = np.cross(f0, p0)
            if g == "Thumb":
                ax = np.cross(unit(H[side + "HandThumb3"] - H[side + "HandThumb1"]), unit(p0 * .5 + unit(-ac) * .8))
            for q, f in ((1, .7), (2, 1.6), (3, 2.3)):
                put("%sHand%s%d" % (side, g, q), G @ rot(ax, float(c) * f))
    return P


# ------------------------------------------------------------------------------------------------ skirt, hair, fringe, cords
CH = lambda: ([["Skirt%02d_%d" % (i, k + 1) for k in range(D.SEG)] for i in range(D.NSK)], [["Hair%d_%d" % (i, k + 1) for k in range(D.HSEG)] for i in range(D.NHAIR)],
              [["Fringe%d" % i] for i in range(D.NFR)] + [["%sCord%d" % (s, k + 1) for k in range(3)] for s, _ in SIDES])


def swing(poses, loop, turn):
    """Chains of points that follow with inertia. -> per frame {bone: turn away from rest}"""
    sk, ha, fr = CH()
    n = len(poses)
    out = [{} for _ in poses]
    rest = {c[0]: np.array([H[b] for b in c] + [TAIL[c[-1]]]) for c in sk + ha + fr}
    R0, h0 = poses[0]["Hips"]
    X = {k: h0 + (v - H["Hips"]) @ R0.T for k, v in rest.items()}
    old = {k: v.copy() for k, v in X.items()}
    SUB = 6
    dt = 1 / FPS / SUB
    order = (list(range(n - 1)) * 2 if loop else [0] * 40 + list(range(n)))
    write = len(order) - (n - 1 if loop else n)
    lerp = lambda a, b, u: a + (b - a) * u
    prev = poses[order[0]]
    Z = np.array([rest[c[0]] for c in sk])
    seg = np.linalg.norm(np.diff(Z, axis=1), axis=2)
    hoop = np.linalg.norm(Z - np.roll(Z, 1, 0), axis=2)
    ks = np.array([0, .060, .026, .014, .0085, .0065])[None, :, None]                                # how strongly the cloth wants back to its fall
    joined = np.ones((D.NSK, D.SEG + 1))
    joined[0, 3:] = 0                                                                                # the slit: chain 0 and the last one part below it
    zs = np.array(D.SKT)

    def seat(q):
        """Which cloth lies behind a hanging thing: two chains, their shares, the two joints, their shares."""
        t = np.clip((D.TOPZ - q[2]) / (D.TOPZ - D.HEMZ), zs[0], zs[-1])
        u = ((math.atan2(q[0], -(q[1] - .012)) - D.SLIT) % TAU) / TAU * D.NSK - .5
        i = math.floor(u)
        k = min(int(np.searchsorted(zs, t, "right")) - 1, D.SEG - 1)
        return i % D.NSK, (i + 1) % D.NSK, u - i, k, (t - zs[k]) / (zs[k + 1] - zs[k])
    tape = []
    seats = {c[0]: [seat(q) for q in rest[c[0]]] for c in fr}
    for t, f in enumerate(order):
        now = poses[f]
        w_ = math.radians(((turn[f] - turn[order[t - 1] if t else f] + 180) % 360) - 180) * FPS       # how fast she spins
        for q in range(SUB):
            u = (q + 1) / SUB
            at = lambda b: (lerp(prev[b][0], now[b][0], u), lerp(prev[b][1], now[b][1], u))
            Rh, ph = at("Hips")
            caps = []
            for side, _ in SIDES:
                a, b, c = at(side + "UpLeg")[1], at(side + "Leg")[1], at(side + "Foot")[1]
                Rf = at(side + "Foot")[0]
                caps += [(a, b, .084, .058), (b, c, .058, .040), (c, c + Rf @ (H[side + "ToeBase"] - H[side + "Foot"]), .045, .038)]
            S_ = np.array([X[c[0]] for c in sk])                                                     # (chains, joints, 3)
            O_ = np.array([old[c[0]] for c in sk])
            want = ph + (Z - H["Hips"]) @ Rh.T
            O2 = S_.copy()
            away = (S_ - ph) * [1, 1, 0]
            S_ = S_ + (S_ - O_) * .976 + away * (2.6 * w_ * w_ * dt * dt) + (want - S_) * ks
            S_[:, 0] = want[:, 0]
            for _ in range(4):
                for a, b, r0, r1 in caps:
                    ab = b - a

                    def out_of(Q):
                        w = np.clip(((Q - a) @ ab) / (ab @ ab), 0, 1)
                        d = Q - a - w[..., None] * ab
                        L0 = np.linalg.norm(d, axis=2)
                        d[..., 2] *= .2
                        d += (Q - ph) * [.12, .12, 0]                                                # never to the inside
                        L = np.linalg.norm(d, axis=2)
                        return d / (L[..., None] + 1e-9) * np.maximum(r0 + (r1 - r0) * w + .030 - L0, 0)[..., None]
                    p = out_of(S_)
                    S_[:, 1:] += p[:, 1:]
                    for u_ in (.33, .67):                                                            # and between the points of a chain
                        p = out_of(S_[:, :-1] * (1 - u_) + S_[:, 1:] * u_)
                        S_[:, 1:-1] += p[:, 1:] * (1 - u_)
                        S_[:, 1:] += p * u_
                    p = out_of((S_ + np.roll(S_, 1, 0)) / 2) * joined[..., None]                     # and between two chains
                    S_[:, 1:] += p[:, 1:] * .7
                    S_[:, 1:] += np.roll(p, -1, 0)[:, 1:] * .7
                e = S_ - np.roll(S_, 1, 0)                                                           # neighbours: cloth stretches a little, then holds
                L = np.linalg.norm(e, axis=2)
                c = (e / (L[..., None] + 1e-9)) * (np.maximum(L - hoop * 1.18, 0) * .5 * joined)[..., None]
                S_ -= c
                S_ += np.roll(c, -1, 0)
                S_[:, 0] = want[:, 0]
                for k in range(D.SEG):
                    e = S_[:, k + 1] - S_[:, k]
                    S_[:, k + 1] = S_[:, k] + e / np.linalg.norm(e, axis=1, keepdims=True) * seg[:, k, None]
                S_[:, 1:, 2] = np.maximum(S_[:, 1:, 2], .012)
            for i, c in enumerate(sk):
                X[c[0]], old[c[0]] = S_[i], O2[i]
            # fringe and cords hang straight down from the belt, outside the cloth
            for c in fr:
                k0 = c[0]
                x, o, z = X[k0], old[k0], rest[k0]
                top = ph + Rh @ (z[0] - H["Hips"])
                m = len(z)
                hang = top + (z - z[0]) @ rot((0, 0, 1), math.degrees(math.atan2(Rh[1, 0], Rh[0, 0]))).T
                o2 = x.copy()
                x = x + (x - o) * (.984 if m > 2 else .978) + (hang - x) * (np.array([0, .016, .009, .007])[:m, None] if m > 2 else .020)
                x[0] = top
                sg = np.linalg.norm(np.diff(z, axis=0), axis=1)
                for _ in range(2):
                    for k in range(1, m):
                        i0, i1, fa, j, fk = seats[k0][k]
                        b_ = lerp(lerp(S_[i0, j], S_[i0, j + 1], fk), lerp(S_[i1, j], S_[i1, j + 1], fk), fa)
                        d = (b_ - ph) * [1, 1, 0]
                        d = d / (np.linalg.norm(d) + 1e-9)
                        x[k] = x[k] + d * max(0., (.017 if m == 2 else .024) - (x[k] - b_) @ d)
                        e = x[k] - x[k - 1]
                        x[k] = x[k - 1] + e / np.linalg.norm(e) * sg[k - 1]
                X[k0], old[k0] = x, o2
            Rd, pd = at("Head")
            Rc, pc = at("Chest")
            for i, c in enumerate(ha):
                k0 = c[0]
                x, o, z = X[k0], old[k0], rest[k0]
                a, b = pd + (z - H["Head"]) @ Rd.T, pc + (z - H["Chest"]) @ Rc.T
                f_ = np.array([0, .25, .6, .85, 1.])[:, None]
                w2 = a * (1 - f_) + b * f_
                o2 = x.copy()
                x = x + (x - o) * .970 + away_of(x, ph, w_, dt) + (w2 - x) * np.array([0, .080, .036, .020, .013])[:, None]
                x[0] = a[0]
                sg = np.linalg.norm(np.diff(z, axis=0), axis=1)
                for _ in range(3):
                    loc = (x - pc) @ Rc + H["Chest"]                                                 # stays outside back, breast and shoulders
                    r = np.linalg.norm(loc[1:, :2], axis=1)
                    r0 = np.linalg.norm(z[1:, :2], axis=1) * .96
                    loc[1:, :2] *= np.maximum(1, r0 / np.maximum(r, 1e-6))[:, None]
                    if abs(D.HAIRA[i]) > 90:
                        loc[1:, 1] = np.maximum(loc[1:, 1], z[1:, 1] - .030)
                    y = pc + (loc - H["Chest"]) @ Rc.T
                    x[1:] = y[1:]
                    for k in range(D.HSEG):
                        e = x[k + 1] - x[k]
                        x[k + 1] = x[k] + e / np.linalg.norm(e) * sg[k]
                X[k0], old[k0] = x, o2
        prev = now
        if t >= write:
            tape.append({k: v.copy() for k, v in X.items()})
    # the tape, seen from the hips (hair: from the ribs), loses its jitter; then points become turns
    for c, base, s_ in [(c, "Hips", 1.5) for c in sk] + [(c, "Hips", .9) for c in fr] + [(c, "Chest", 1.1) for c in ha]:
        q = np.array([(x[c[0]] - P[base][1]) @ P[base][0] for x, P in zip(tape, poses)])
        if loop:
            q = np.concatenate([q, q[:1]])
        q = soften(q.reshape(len(q), -1), s_, loop).reshape(q.shape)
        root = "Head" if c in ha else "Hips"
        z = rest[c[0]]
        for g in range(len(tape)):
            now = poses[g]
            x = now[base][1] + q[g] @ now[base][0].T
            R = now[root][0]
            for k, b in enumerate(c):
                d0, d1 = R @ unit(z[k + 1] - z[k]), unit(x[k + 1] - x[k])
                v = np.cross(d0, d1)
                s = np.linalg.norm(v)
                if s > 1e-7:
                    R = rot(v, math.degrees(math.atan2(s, d0 @ d1))) @ R
                out[g][b] = R
    return out


away_of = lambda x, ph, w, dt: (x - ph) * [1, 1, 0] * (1.2 * w * w * dt * dt)


def run(m):
    """The whole clip as rest-relative turns: [{bone: (turn, place)}]."""
    poses = [solve(m, i) for i in range(m.n + 1)]
    if m.loop:
        poses[-1] = poses[0]
    sw = swing(poses, m.loop, m.turn[:, 0])
    if m.loop:                                                                                       # close what is left between the end and the beginning
        sw[-1] = sw[0]
        for k in range(1, 13):
            for b in sw[0]:
                last = sw[-1 - k][b]
                sw[-1 - k][b] = last @ part(last.T @ sw[0][b], .5 * (1 - k / 13) ** 2)
    for P, s in zip(poses, sw):
        for b in ORDER:
            if b in s:
                p = PAR[b]
                P[b] = (s[b], P[p][1] + P[p][0] @ (H[b] - H[p]))
    return poses


def basis(P):
    """Blender's own numbers for one frame."""
    out = {}
    M = {}
    for b in ORDER:
        q = np.eye(4)
        q[:3, :3], q[:3, 3] = P[b][0] @ RESTM[b][:3, :3], P[b][1]
        M[b] = q
        p = PAR[b]
        loc = np.linalg.inv(M[p]) @ q if p else q
        r0 = np.linalg.inv(RESTM[p]) @ RESTM[b] if p else RESTM[b]
        out[b] = np.linalg.inv(r0) @ loc
    return out


# ------------------------------------------------------------------------------------------------ the five clips
def steps(keys, n, unit_=BEAT):
    """keys [(leaves, lands, x, y, yaw, height, pitch at the end)] from a foot at rest: planted in between, no sliding."""
    out = np.zeros((n + 1, 5))
    for f in range(n + 1):
        t, cur = f / unit_, np.zeros(5)
        for t0, t1, x, y, yaw, hgt, pit in keys:
            new = np.array([x, y, 0, yaw, pit], float)
            if t >= t1:
                cur = new
            elif t > t0:
                u = (t - t0) / (t1 - t0)
                cur = cur + (new - cur) * smooth(u)
                cur[2] += hgt * math.sin(math.pi * u)
                cur[4] += 16 * math.sin(math.pi * min(1, u * 1.6)) * (hgt > .02)
                break
            else:
                break
        out[f] = cur
    return out


def turning(b, sgn, y0):
    """A whole turn on the spot in the 4 beats from b, eight small steps."""
    th = lambda t: y0 + sgn * 360 * (lambda u: .45 * u + .55 * smooth(u))(min(max((t - b) / 4, 0), 1))
    L, R = [], []
    rx, ry = H["LeftFoot"][0], H["LeftFoot"][1]
    for k in range(8):
        t0, t1 = b + k * .5, b + k * .5 + .5
        yaw = th(t1 + .25) if k < 6 else y0 + sgn * 360
        left = (k % 2 == 0) == (sgn > 0)
        s = 1 if left else -1
        a = math.radians(yaw)
        st = .085 if k < 6 else rx
        x, y = s * st * math.cos(a) - (ry - PIV[1]) * math.sin(a) - s * rx, PIV[1] + s * st * math.sin(a) + (ry - PIV[1]) * math.cos(a) - ry
        (L if left else R).append((t0 + .04, t1 - .02, x, y, yaw, .030, 0))
    return th, L, R


blinks = lambda n, at, loop=True: 60 * pulses(n, at, 1.5, 1, loop)[:, None]


def dance():
    """8 bars of belly dance to the darbuka's maqsum (D T . T D . T .): hip drops and lifts, one arm up | the same to the other side | big hip circles, arms rise and cross |
    a turn, the skirt opens | figures of eight under snake arms | shimmy with the wrists crossed overhead | a turn back | half turned: hip lifts, a hand at the temple, a last accent."""
    n = 480
    m = Moves(n)
    b = np.arange(n + 1) / BEAT
    w = lambda a, c, e=.6: smooth(np.minimum((b - a) / e, (c - b) / e))
    th1, L4, R4 = turning(12, 1, 0)
    th2, L7, R7 = turning(24, -1, 360)
    F0, NAR = 360, .030
    Lk, Rk = [(.02, .40, -NAR, .010, 4, .015, 0)], [(-.60, -.05, NAR, -.095, -6, .02, 44)]            # the free foot in front, on its ball: that hip can speak
    Rk += [(3.5, 3.95, NAR, .010, -4, .025, 0)]
    Lk += [(3.95, 4.35, -NAR, -.095, 6, .025, 44), (7.5, 7.95, -.010, 0, 4, .02, 0)]
    Rk += [(7.95, 8.35, .010, 0, -4, .015, 0)]
    Lk, Rk = Lk + L4, Rk + R4
    Lk += [(20.05, 20.4, -.035, 0, F0 + 3, .015, 0)]
    Rk += [(20.35, 20.7, .035, 0, F0 - 3, .015, 0)]
    for k in range(6):                                                                               # tiny steps carry the shimmy
        (Lk if k % 2 else Rk).extend([(20.9 + .5 * k, 21.1 + .5 * k, .035 * (-1 if k % 2 else 1), 0, F0 + (3 if k % 2 else -3), .006, 22), (21.15 + .5 * k, 21.35 + .5 * k, .035 * (-1 if k % 2 else 1), 0, F0 + (3 if k % 2 else -3), .004, 0)])
    Lk, Rk = Lk + L7, Rk + R7
    Lk += [(28.05, 28.45, -NAR, -.020, 22, .02, 0), (31.45, 31.95, 0, 0, 0, .02, 0)]
    Rk += [(28.40, 28.80, NAR, -.095, 18, .025, 44), (31.40, 31.95, NAR, -.095, -6, .02, 44)]
    m.L, m.R = steps(sorted(Lk), n), steps(sorted(Rk), n)
    if True:                                                                                         # the first pose already has the free foot in front
        m.R[: int(.05 * BEAT) + 1] = m.R[-1]
    m.turn[:, 0] = [th1(t) if t < 20 else th2(t) for t in b]
    A1, A2, A3, A4, A5, A6, A7, A8 = w(-1, 4), w(4, 8), w(8, 12), w(12, 16), w(16, 20), w(20, 24, .5), w(24, 28), w(28, 32.6)
    # maqsum: the hip falls on the low stroke (D), jumps on the high one (T)
    bars = lambda a, c, at: [q * 4 + x for q in range(int(a // 4), int(c // 4)) for x in at]
    D_, T_ = pulses(n, bars(0, 32, (0, 2)), 2.3), pulses(n, bars(0, 32, (.5, 1.5, 3)), 2.3)
    small = pulses(n, bars(0, 32, (2.5, 3.5)), 1.8)
    acc = 1.15 * T_ + .45 * small - .95 * D_
    for A, s in ((A1, 1), (A2, -1), (A8, 1)):                                                        # s = 1: her right hip
        m.pel[:, 2] += s * (12 * acc + 2) * A
        m.pel[:, 1] += s * (8 * acc) * A
        m.hips[:, 0] += -s * .020 * (1 + acc) * A
        m.slide[:, 0] += s * 2.5 * A                                                                 # ribs lifted off the working hip
        m.chest[:, 2] += -s * 2.5 * A
        m.head[:, 1] += -s * 14 * A
        m.head[:, 2] += -s * 6 * A
    m.chest[:, 1] += -14 * A8
    m.pel[:, 1] += 18 * A8
    m.head[:, 1] += 18 * A8
    # hip circles: a wide slow ring under ribs that stay where they are
    e = TAU * (b - 8) / 2
    m.hips[:, 0] += .068 * np.sin(e) * A3
    m.hips[:, 1] += (.046 * np.cos(e) + .004) * A3
    m.pel[:, 2] += 9 * np.sin(e) * A3
    m.pel[:, 0] += -10 * np.cos(e) * A3
    m.chest[:, 0] += 3 * np.cos(e) * A3
    m.head[:, 2] += 5 * np.sin(e / 2) * A3
    # turns: she looks ahead, ribs high
    m.head[:, 1] += 24 * A4 - 24 * A7
    m.chest[:, 0] += -6 * (A4 + A7)
    m.chest[:, 2] += -5 * A4 + 5 * A7
    m.pel[:, 2] += 4 * np.sin(TAU * b) * (A4 + A7)
    # figures of eight, flat: forward with one hip, back with the other, a ribbon under the snake arms
    e = TAU * (b - 16) / 2
    m.hips[:, 0] += .058 * np.sin(e) * A5
    m.hips[:, 1] += .020 * np.sin(2 * e) * A5
    m.pel[:, 1] += 20 * np.cos(e) * A5
    m.pel[:, 2] += 8 * np.sin(e) * A5
    m.chest[:, 1] += -5 * np.cos(e) * A5
    m.slide[:, 0] += -4 * np.sin(e) * A5
    m.head[:, 1] += 14 * np.sin(TAU * (b - 16) / 4) * A5
    m.head[:, 2] += 4 * np.sin(TAU * (b - 16) / 4) * A5
    # shimmy: small and very fast, while she sinks and rises
    sh = np.sin(TAU * b * 3)
    lvl = A6 + .45 * w(18, 20, .5) + .40 * w(10, 12, .5) + .45 * w(30, 32, .5) + .35 * w(6, 8, .5)
    m.quick[:, 2] += 4.2 * sh * lvl
    m.quick[:, 1] += 6.0 * np.sin(TAU * b * 3 + .9) * lvl
    m.hips[:, 2] += -.034 * (.5 - .5 * np.cos(TAU * (b - 20) / 4)) * A6
    m.hips[:, 0] += .030 * np.sin(TAU * (b - 20) / 4) * A6
    m.chest[:, 2] += 4 * np.sin(TAU * (b - 20) / 4) * A6
    m.head[:, 2] += -9 * np.sin(TAU * (b - 20) / 4) * A6
    m.hips[:, 2] += -.007 * (.5 + .5 * np.cos(TAU * b)) * (1 - A4 - A7)
    m.chest[:, 0] += -3
    m.head[:, 0] += -3 + 2 * np.cos(TAU * b / 2)
    # arms
    cr, cr2, hi, sd, lo, tp, cf = (hand(k) for k in ("crown", "crown2", "high", "side", "low", "temple", "chestl"))
    LK = [(0, hi), (3.3, hi), (4.7, sd), (7.4, sd), (8.4, lo), (9.6, sd), (11.0, cr), (12.0, cr), (13.0, hi), (15.0, hi), (16.2, sd), (19.6, sd), (20.9, cr), (23.7, cr), (24.8, sd), (27.2, sd), (28.6, cf), (29.2, sd), (31.0, sd), (32, hi)]
    RK = [(0, sd), (3.3, sd), (4.7, hi), (7.4, hi), (8.6, lo), (9.6, sd), (11.0, cr2), (12.0, cr2), (13.0, sd), (15.0, sd), (16.2, sd), (19.6, sd), (20.9, cr2), (23.7, cr2), (24.8, hi), (27.2, hi), (28.6, tp), (31.0, tp), (32, sd)]
    m.HL, m.HR = keyed(LK, n), keyed(RK, n)
    for h, s in ((m.HL, 1), (m.HR, -1)):
        ph = TAU * (b - 16) / 4 + (0 if s > 0 else math.pi)                                          # a wave from the shoulder to the fingertips; the other arm sinks
        h[:, 2] += .200 * A5 * np.sin(ph)
        h[:, 0] -= .085 * A5 * np.abs(np.sin(ph))
        h[:, 5] += 2.0 * A5 * np.cos(ph - .4)
        h[:, 8] += -1.05 * A5 * np.cos(ph - .8)
        for k in range(4):
            h[:, 13 + k] += (12 + 2 * k) * A5 * np.cos(ph - 1.4 - .25 * k)
        tw = A1 + A2 + .8 * A6 + A8 + .6 * A3                                                        # wrists draw circles, one round in two beats
        q = TAU * b / 2 + (0 if s > 0 else 1.8)
        h[:, 6] += .38 * tw * np.cos(q)
        h[:, 7] += .38 * tw * np.sin(q)
        h[:, 11] += .25 * tw * np.sin(q + .8)
        h[:, 8] += .30 * (A4 + A7) * np.sin(TAU * b / 2 + s)
        h[:, 2] += .018 * np.sin(TAU * b / 4 + s) * (A1 + A2 + A8)
        for k in range(4):
            h[:, 13 + k] += 9 * (tw + A4 + A7) * np.sin(q - .55 * k)
    m.lid[:] = blinks(n, [52, 121, 190, 236, 300, 352, 431, 455])
    m.lid[:, 0] += -5 + 6 * A6
    return m.settle(follow=.55, soft=3.6, arms=2.4, bend=-.030)


def bored():
    """4 s: a hand on the hip and a tapping foot, a look round the empty house, a look at the wrist, a big sigh, "so what?" with an open hand."""
    n = 120
    m = Moves(n)
    t = np.arange(n + 1) / n
    k = lambda keys: keyed([(a * 30, v) for a, v in keys], n, 1)
    hip, low, watch, shr = (hand(q) for q in ("hip", "down", "watch", "shrug"))
    m.HL = np.tile(hip, (n + 1, 1))
    pre, open_ = hand("front", w=(.270, -.270, 1.090), f=(-.40, -.80, -.30), p=(-.60, .20, -.78)), hand("front", w=(.260, -.330, 1.250), f=(.10, -1, .15), p=(-1, -.05, .10))
    m.HR = k([(0, low), (.7, low), (1.1, pre), (1.5, watch), (2.05, watch), (2.35, open_), (2.8, shr), (3.2, shr), (3.55, hand("front", w=(.38, -.20, 1.06), f=(.30, -.85, -.30), p=(-1, -.25, .15))), (3.95, low), (4, low)])
    m.head = k([(0, (2, 20, 4)), (.25, (2, 26, 5)), (.9, (2, -24, -4)), (1.5, (20, -8, 3)), (2.1, (20, -8, 3)), (2.6, (-9, 6, 8)), (3.2, (-6, 10, 9)), (4, (2, 20, 4))])
    m.chest = k([(0, (1, 3, 3)), (1.5, (4, 0, 3)), (2.1, (4, 0, 3)), (2.5, (-4, 0, 3)), (3.1, (7, 0, 3)), (4, (1, 3, 3))])
    m.shrug = k([(0, 0.), (2.1, 0.), (2.55, 9.), (3.05, -3.), (3.8, 0.), (4, 0.)])
    m.pel[:] = [0, 4, -9]
    m.hips = np.tile([-.035, 0, 0.], (n + 1, 1)) + np.stack([0 * t, 0 * t, -.004 + .003 * np.sin(TAU * t * 2)], 1)
    m.L[:] = [.020, -.090, 0, 18, 0]
    tap = pulses(n, [0., .5, 1., 1.5, 2., 2.5, 3., 3.5], 2.6, 30)
    m.L[:, 4] = -12 * (1 - tap)
    m.R[:] = [.020, .010, 0, -6, 0]
    m.lid[:] = blinks(n, [28, 74]) + k([(0, 8.), (1.2, 8.), (1.5, 18.), (2.1, 18.), (2.5, 28.), (2.8, 10.), (4, 8.)])
    return m.settle(follow=.35, bend=-.016)


def walk():
    """1.5 s, four quick steps of 41 cm: 110 cm/s. Hips first, arms low and open like the edge of the skirt. The foot on the floor runs back at exactly that speed."""
    n = 45
    m = Moves(n)
    t = np.arange(n + 1) / n * 2                                                                     # two rounds
    CYC, DUTY, Y0 = .75 * 1.10, .56, -.235
    for f, ph, s in ((m.L, 0., 1), (m.R, .5, -1)):
        u = (t + ph) % 1
        q = (u - DUTY) / (1 - DUTY)
        y1, c = Y0 + CYC * DUTY, CYC * (1 - DUTY)
        herm = (2 * q ** 3 - 3 * q ** 2 + 1) * y1 + (q ** 3 - 2 * q ** 2 + q) * c * .6 + (-2 * q ** 3 + 3 * q ** 2) * Y0 + (q ** 3 - q ** 2) * c * .6
        st = u < DUTY
        f[:, 1] = np.where(st, Y0 + CYC * u, herm)
        f[:, 0] = -s * .055
        f[:, 2] = np.where(st, 0, .060 * np.sin(math.pi * np.clip(q, 0, 1)) ** 1.2)
        f[:, 3] = s * 6
        f[:, 4] = np.interp(u, [0, .07, .27, .40, DUTY, .66, .82, .94, 1], [-9, 0, 0, 10, 34, 28, 6, -8, -9])
    a = TAU * t
    m.pel[:, 1] = -11 * np.cos(a - .15)
    m.pel[:, 2] = 8 * np.sin(a)
    m.chest[:, 1], m.chest[:, 2] = 6 * np.cos(a - .30), -3 * np.sin(a)
    m.chest[:, 0], m.head[:, 0] = -4 + 1.5 * np.cos(2 * a), -4 + 2 * np.cos(2 * a - .6)
    m.head[:, 2] = 4 * np.sin(a)
    m.hips[:, 0], m.hips[:, 2] = .022 * np.sin(a), -.008 - .008 * np.cos(2 * a - .4)
    for h, s in ((m.HL, 1), (m.HR, -1)):
        h[:] = hand("low")
        h[:, 1] += -.070 * s * np.cos(a - .25)
        h[:, 2] += .035 * np.cos(a - .25 + (0 if s > 0 else math.pi))
        h[:, 8] += .30 * np.sin(a + (0 if s > 0 else math.pi))
        for k in range(4):
            h[:, 13 + k] += 6 * np.sin(a - .5 * k)
    return m.settle(follow=0., arms=.8, bend=-.022)


def join(m, w=9):
    """First and last frame become exactly the first frame of the dance; the difference fades within w frames."""
    d = dance()
    f = np.arange(m.n + 1)
    a, z = smooth(np.clip(1 - f / w, 0, 1))[:, None], smooth(np.clip(1 - (m.n - f) / w, 0, 1))[:, None]
    for k in ("hips", "pel", "chest", "head", "slide", "shrug", "lid", "L", "R", "HL", "HR"):
        t = getattr(m, k)
        setattr(m, k, t + (getattr(d, k)[0] - t[0]) * a + (getattr(d, k)[0] - t[-1]) * z)
    return m


def thanks():
    """2 s: a hand to the heart, a deep bow with the other arm swept out, then up with a hip drop and a wave."""
    n = 60
    m = Moves(n, False)
    k = lambda keys: keyed(keys, n, 1)
    hi, sd, fr = hand("high"), hand("side"), hand("front")
    m.HR = k([(0, sd), (6, fr), (13, hand("heart")), (28, hand("heart")), (34, fr), (40, hand("wave")), (51, hand("wave")), (60, sd)])
    m.HL = k([(0, hi), (12, hand("offer", w=(.560, -.060, 1.260))), (27, hand("offer", w=(.560, -.060, 1.260))), (40, hand("hip")), (50, hand("hip")), (60, hi)])
    f = np.arange(n + 1)
    wv = np.sin(TAU * (f - 38) / 7.0) * np.interp(f, [38, 42, 49, 53], [0, 1, 1, 0])
    m.HR[:, 6] += .50 * wv
    m.HR[:, 0] += .025 * wv
    bow = k([(0, 0.), (7, -.12), (19, 1.), (25, 1.), (36, 0.)])[:, 0]
    m.pel[:, 0], m.chest[:, 0], m.head[:, 0] = 14 * bow, 34 * bow, 40 * bow
    m.pel[:, 2] = k([(0, 0.), (34, 0.), (38, 10.), (42, -7.), (46, 8.), (52, 2.), (60, 0.)])[:, 0]
    m.hips[:, 1], m.hips[:, 2] = .060 * bow, -.030 * bow
    m.head[:, 2] = k([(0, 0.), (34, 0.), (42, 8.), (50, 6.), (60, 0.)])[:, 0]
    m.L = steps([(3, 12, .020, -.110, 6, .040, -14), (32, 42, 0, 0, 0, .030, 0)], n, 1)
    m.lid[:] = blinks(n, [16, 47], False)
    return join(m.settle(arms=1.4))


def huff():
    """1.6 s: stamps her foot, shakes her head, a flat hand: "enough!"."""
    n = 48
    m = Moves(n, False)
    k = lambda keys: keyed(keys, n, 1)
    hp, fr = hand("hip"), hand("front")
    m.HL = np.tile(hp, (n + 1, 1))
    m.HR = k([(0, hp), (12, hp), (19, fr), (25, hand("enough")), (34, hand("enough")), (41, fr), (48, hp)])
    m.shrug = k([(0, 0.), (6, 9.), (11, -3.), (18, 0.), (48, 0.)])
    m.head = k([(0, (0, 0, 0)), (5, (-8, 0, 0)), (11, (9, 0, 0)), (16, (3, 24, 0)), (21, (3, -24, 0)), (26, (2, 20, 0)), (31, (-6, 30, -6)), (38, (-8, 34, -7)), (48, (0, 0, 0))])
    m.chest = k([(0, (0, 0, 0)), (5, (-5, 0, 0)), (11, (10, 0, 0)), (18, (4, 0, 0)), (26, (2, 14, 0)), (35, (0, 14, 0)), (48, (0, 0, 0))])
    m.R = steps([(2, 11, 0, 0, -4, .150, 0), (38, 46, 0, 0, 0, .020, 0)], n, 1)
    m.hips[:, 2] = k([(0, 0.), (6, .0), (11, -.030), (18, -.006), (48, 0.)])[:, 0]
    m.lid[:] = k([(0, 0.), (12, 0.), (15, 60.), (22, 60.), (26, 0.), (48, 0.)])
    return join(m.settle(arms=1.0))


CLIPS = dict(Dance=dance, Bored=bored, Walk=walk, Thanks=thanks, Huff=huff)


# ------------------------------------------------------------------------------------------------ out
def show(P):
    for b, q in basis(P).items():
        ARM.pose.bones[b].matrix_basis = Matrix(q.tolist())
    bpy.context.view_layer.update()


def export(name, poses):
    ARM.animation_data_clear()
    act = bpy.data.actions.new("Anim_Club_Dancer_" + name)
    ARM.animation_data_create().action = act
    last = {}
    for i, P in enumerate(poses):
        for b, q in basis(P).items():
            pb = ARM.pose.bones[b]
            r = Matrix(q.tolist()).to_quaternion()
            if b in last and last[b].dot(r) < 0:
                r.negate()
            last[b] = r
            pb.rotation_quaternion = r
            pb.keyframe_insert("rotation_quaternion", frame=i)
            if b == "Hips":
                pb.location = q[:3, 3].tolist()
                pb.keyframe_insert("location", frame=i)
    sc = bpy.context.scene
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 0, len(poses) - 1
    bpy.ops.object.select_all(action="DESELECT")
    ARM.select_set(True)
    bpy.context.view_layer.objects.active = ARM
    bpy.ops.export_scene.fbx(filepath=os.path.join(D.G50, "Anim_Club_Dancer_%s.fbx" % name), use_selection=True, object_types={"ARMATURE"}, add_leaf_bones=False, bake_anim=True, bake_anim_use_all_bones=True,
                             bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_simplify_factor=0., axis_forward="-Y", axis_up="Z", apply_scale_options="FBX_SCALE_ALL")


def sheet(name, poses, out, views, frames):
    """The clip as a row of pictures per view."""
    sc = bpy.context.scene
    ob = bpy.data.objects["SK_Club_Dancer"]
    col = dict(Head=(.80, .52, .38, 1), Body=(.80, .52, .38, 1), Outfit=(.34, .10, .60, 1), Hair=(.30, .07, .03, 1), Eyes=(.05, .10, .03, 1))
    for k, v in col.items():
        bpy.data.materials["MI_Club_Dancer_" + k].diffuse_color = v
    made = []
    dg = bpy.context.evaluated_depsgraph_get
    for i, f in enumerate(frames):
        show(poses[f])
        me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg()))
        for r, y in enumerate(views):
            o = bpy.data.objects.new("v", me)
            sc.collection.objects.link(o)
            o.matrix_world = Matrix.Translation((i * 1.25, 0, -r * 2.15)) @ Matrix.Rotation(math.radians(y), 4, "Z")
            made.append(o)
    ob.hide_render = True
    W, Hh = 1.25 * len(frames), 2.15 * len(views)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.ortho_scale = "ORTHO", max(W, Hh)
    cam.location, cam.rotation_euler = (W / 2 - .625, -9, 1.02 - (len(views) - 1) * 1.075), (math.radians(90), 0, 0)
    sc.render.engine = "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.show_cavity, s.cavity_type = "STUDIO", "MATERIAL", True, "BOTH"
    q = 2000 / max(W, Hh)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = int(W * q), int(Hh * q), os.path.join(out, "clip_%s.png" % name)
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (.3, .3, .32)
    bpy.ops.render.render(write_still=True)
    for o in made + [cam]:
        bpy.data.objects.remove(o)


def facts(name, m, poses):
    """How far the wrists stay from where they were sent, and how low the feet go."""
    miss = max(np.linalg.norm(P[s + "Hand"][1] - (P["Chest"][1] + P["Chest"][0] @ (np.array([h[i, 0] * g, h[i, 1], h[i, 2]]) - H["Chest"]))) for s, g, h in (("Left", 1, m.HL), ("Right", -1, m.HR)) for i, P in enumerate(poses[:m.n]))
    foot = max(np.linalg.norm(P[s + "Foot"][1] - ankle(f[i], g)) for s, g, f in (("Left", 1, m.L), ("Right", -1, m.R)) for i, P in enumerate(poses[:m.n]))
    jump = max(max(math.degrees(math.acos(np.clip((np.trace(poses[i][b][0].T @ poses[i + 1][b][0]) - 1) / 2, -1, 1))) for b in ORDER if "Lid" not in b) for i in range(m.n))
    for i in range(m.n):
        for b in ORDER:
            a = math.degrees(math.acos(np.clip((np.trace(poses[i][b][0].T @ poses[i + 1][b][0]) - 1) / 2, -1, 1)))
            if a > 32 and "Finger" not in b and not any(q in b for q in D.FINGERS + ("Lid",)):
                print("[G284]   %s: %s turns %.0f degrees at frame %d" % (name, b, a, i), flush=True)
    print("[G284] %-7s %3d frames, wrist misses its place by %.1f cm at most, ankle %.1f cm, fastest bone %.0f degrees a frame" % (name, m.n, miss * 100, foot * 100, jump), flush=True)


if __name__ == "__main__":
    want = [c for c in CLIPS if c in D.ARGS] or list(CLIPS)
    for c in want:
        load()
        mv = CLIPS[c]()
        ps = run(mv)
        facts(c, mv, ps)
        if "sheet" in D.OPT:
            fr = [int(q) for q in D.OPT["frames"].split(",")] if "frames" in D.OPT else [int(round(q)) for q in np.linspace(0, mv.n * (1 - 1 / 10 if mv.loop else 1), 10)]
            sheet(c, ps, D.OPT["sheet"], [float(q) for q in D.OPT.get("views", "0,90").split(",")], fr)
        else:
            export(c, ps)
