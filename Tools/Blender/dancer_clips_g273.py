"""
G-273: the dancer's five clips on her own skeleton: Dance (16 s, 120 beats a minute), Bored, Walk (110 cm/s), Thanks, Huff.

  blender -b --factory-startup -P Tools/Blender/dancer_clips_g273.py -- [Dance Bored Walk Thanks Huff] [sheet=<folder>] [views=0,90]
    without sheet=: SourceArt/Art/Characters/G50/Anim_Club_Dancer_<clip>.fbx         with it: a sheet of pictures per clip, nothing exported

Needs Saved/G273/dancer.blend (build_dancer_g273.py mesh). Poses are written as turns away from the rest pose in stage space; the skirt and the hair are swung by a small simulation.
Lengths, the beat and the first/last pose fit Source/RocketYard/Activities/ClubStage.cpp and the music.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector

import build_dancer_g273 as D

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
HAND = dict(
    over=((.150, -.115, 1.835), (1, .15, .25), (-.72, -.12, .68), (-.55, -.35, -.75), SOFT),
    side=((.610, -.075, 1.440), (.1, .45, -1), (1, -.15, .22), (.05, -.50, -.85), SOFT),
    high=((.430, -.110, 1.790), (.8, .4, -.5), (.45, -.10, .88), (-.45, -.85, .15), SOFT),
    front=((.330, -.330, 1.420), (1, .1, -.55), (-.55, -.60, .58), (-.75, .25, -.6), SOFT),
    low=((.470, -.140, 1.130), (.5, .6, -.7), (.80, -.35, -.10), (-.05, -.45, -.9), SOFT),
    hip=((.262, .010, 1.105), (1, .65, 0), (-.18, -.80, -.55), (-.95, .10, -.10), (10, 8, 12, 14, 16)),
    down=((.315, -.030, .960), (.6, .8, 0), (.25, -.25, -1), (-1, -.15, -.1), (6, 4, 12, 16, 16)),
    clap=((.024, -.290, 1.350), (1, .1, -.8), (0, -.62, .78), (-1, 0, 0), (0, 0, 0, 0, 0)),
    ready=((.135, -.285, 1.340), (1, .1, -.8), (-.10, -.65, .75), (-1, -.05, 0), (2, 0, 4, 4, 2)),
    heart=((.118, -.158, 1.345), (1, .2, -.6), (-.93, .02, .30), (-.02, 1, .12), (4, 2, 4, 6, 6)),
    fold_top=((-.030, -.205, 1.165), (.9, -.1, -.7), (-1, .30, .06), (.15, .95, -.25), (6, 8, 10, 12, 12)),
    fold_low=((.030, -.215, 1.120), (.9, -.1, -.7), (-1, .34, .10), (.15, .95, .1), (6, 10, 12, 14, 14)),
    nails=((.110, -.330, 1.440), (1, .1, -.6), (-.30, -.15, .94), (.12, .97, .2), (10, 24, 28, 30, 30)),
    yawn=((.090, -.225, 1.505), (1, -.05, -.8), (-.55, .12, .80), (-.12, 1, .10), (6, 6, 8, 10, 12)),
    wave=((.370, -.170, 1.640), (.9, .3, -.9), (.10, -.10, 1), (-.10, -1, .05), (0, 0, 0, 2, 4)),
    offer=((.500, -.210, 1.260), (.4, .6, -1), (.80, -.55, .10), (-.10, -.25, 1), SOFT),
    fling=((.430, -.170, 1.640), (.9, .35, -.8), (.35, -.10, 1), (-.25, -1, .25), (0, 0, 2, 4, 4)),
    shrug=((.430, -.210, 1.260), (.5, .8, -.8), (.85, -.50, .15), (-.10, -.05, 1), (4, 2, 10, 14, 14)),
)
hand = lambda name, **k: np.concatenate([np.array(k.get(p, v), float) for p, v in zip(("w", "e", "f", "p", "g"), HAND[name])])

BALL, HEEL, PIV = np.array([0, -.139, .012]), np.array([0, .046, .0]), np.array([0, -.02, 0])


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
        self.L, self.R = z(5), z(5)
        self.HL, self.HR = np.tile(hand("down"), (n + 1, 1)), np.tile(hand("down"), (n + 1, 1))

    def settle(self, follow=.62, soft=5., arms=1.8, bend=-.022):
        """Hips over the foot that carries, low enough for both legs; everything gets its softness."""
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


# ------------------------------------------------------------------------------------------------ skirt and hair
def swing(poses, loop):
    """Chains of points that follow with inertia. -> per frame {bone: turn away from rest}"""
    sk = [["Skirt%02d_%d" % (i, k + 1) for k in range(4)] for i in range(D.NSK)]
    ha = [["Hair%d_%d" % (i, k + 1) for k in range(4)] for i in range(D.NHAIR)]
    n = len(poses)
    out = [{} for _ in poses]
    rest = {c[0]: np.array([H[b] for b in c] + [TAIL[c[-1]]]) for c in sk + ha}
    X = {k: v.copy() for k, v in rest.items()}
    R0, h0 = poses[0]["Hips"]
    for k in X:
        X[k] = h0 + (X[k] - H["Hips"]) @ R0.T
    old = {k: v.copy() for k, v in X.items()}
    SUB = 6
    dt = 1 / FPS / SUB
    order = (list(range(n - 1)) * 2 if loop else [0] * 40 + list(range(n)))
    write = len(order) - (n - 1 if loop else n)
    lerp = lambda a, b, u: a + (b - a) * u
    prev = poses[order[0]]
    for t, f in enumerate(order):
        now = poses[f]
        for q in range(SUB):
            u = (q + 1) / SUB
            at = lambda b: (lerp(prev[b][0], now[b][0], u), lerp(prev[b][1], now[b][1], u))
            Rh, ph = at("Hips")
            caps = []
            for side, _ in SIDES:
                a, b, c = at(side + "UpLeg")[1], at(side + "Leg")[1], at(side + "Foot")[1]
                Rf = at(side + "Foot")[0]
                caps += [(a, b, .072, .066), (b, c, .070, .052), (c, c + Rf @ (H[side + "ToeBase"] - H[side + "Foot"]), .050, .035)]
            level = np.array([0, 0, 0.])
            S_ = np.array([X[c[0]] for c in sk])                                                     # (12, 5, 3)
            O_ = np.array([old[c[0]] for c in sk])
            Z = np.array([rest[c[0]] for c in sk])
            want = ph + (Z - H["Hips"]) @ Rh.T
            v = (S_ - O_) * .985
            O2 = S_.copy()
            S_ = S_ + v + np.array([0, 0, -5.0]) * dt * dt + (want - S_) * np.array([0, .050, .022, .013, .010])[None, :, None]
            S_[:, 0] = want[:, 0]
            seg = np.linalg.norm(np.diff(Z, axis=1), axis=2)
            hoop = np.linalg.norm(Z - np.roll(Z, 1, 0), axis=2)
            for _ in range(4):
                for a, b, r0, r1 in caps:
                    ab = b - a

                    def out_of(Q):
                        w = np.clip(((Q - a) @ ab) / (ab @ ab), 0, 1)
                        d = Q - a - w[..., None] * ab
                        d[..., 2] *= .2
                        d += (Q - ph) * [.12, .12, 0]                                                # never to the inside
                        L = np.linalg.norm(d, axis=2)
                        return d / (L[..., None] + 1e-9) * np.maximum(r0 + (r1 - r0) * w + .024 - np.linalg.norm(Q - a - w[..., None] * ab, axis=2), 0)[..., None]
                    p = out_of(S_)
                    S_[:, 1:] += p[:, 1:]
                    for u_ in (.33, .67):                                                            # and between the points of a chain
                        p = out_of(S_[:, :-1] * (1 - u_) + S_[:, 1:] * u_)
                        S_[:, 1:-1] += p[:, 1:] * (1 - u_)
                        S_[:, 1:] += p * u_
                    p = out_of((S_ + np.roll(S_, -1, 0)) / 2)                                        # and between two chains
                    S_[:, 1:] += p[:, 1:] * .7
                    S_[:, 1:] += np.roll(p, 1, 0)[:, 1:] * .7
                e = S_ - np.roll(S_, 1, 0)                                                           # neighbours: cloth stretches a little, then holds
                L = np.linalg.norm(e, axis=2)
                c = (e / (L[..., None] + 1e-9)) * (np.maximum(L - hoop * 1.22, 0) * .5)[..., None]
                S_ -= c
                S_ += np.roll(c, -1, 0)
                S_[:, 0] = want[:, 0]
                for k in range(4):
                    e = S_[:, k + 1] - S_[:, k]
                    S_[:, k + 1] = S_[:, k] + e / np.linalg.norm(e, axis=1, keepdims=True) * seg[:, k, None]
                S_[:, 1:, 2] = np.maximum(S_[:, 1:, 2], .045)
            for i, c in enumerate(sk):
                X[c[0]], old[c[0]] = S_[i], O2[i]
            Rd, pd = at("Head")
            Rc, pc = at("Chest")
            for i, c in enumerate(ha):
                k0 = c[0]
                x, o, z = X[k0], old[k0], rest[k0]
                a, b = pd + (z - H["Head"]) @ Rd.T, pc + (z - H["Chest"]) @ Rc.T
                f_ = np.array([0, .25, .6, .85, 1.])[:, None]
                w_ = a * (1 - f_) + b * f_
                v = (x - o) * .965
                o2 = x.copy()
                x = x + v + np.array([0, 0, -7.]) * dt * dt + (w_ - x) * np.array([0, .10, .055, .035, .025])[:, None]
                x[0] = a[0]
                sg = np.linalg.norm(np.diff(z, axis=0), axis=1)
                for _ in range(3):
                    loc = (x - pc) @ Rc + H["Chest"]                                                 # stays outside back, breast and shoulders
                    if abs(D.HAIRA[i]) > 90:
                        loc[1:, 1] = np.maximum(loc[1:, 1], z[1:, 1] - .004)
                    else:
                        loc[2:, 1] = np.minimum(loc[2:, 1], z[2:, 1] + .004)
                        loc[2:, 0] = np.sign(z[0, 0]) * np.clip(np.sign(z[0, 0]) * loc[2:, 0], .045, .135)
                    y = pc + (loc - H["Chest"]) @ Rc.T
                    x[1:] = y[1:]
                    for k in range(4):
                        e = x[k + 1] - x[k]
                        x[k + 1] = x[k] + e / np.linalg.norm(e) * sg[k]
                X[k0], old[k0] = x, o2
        prev = now
        if t >= write:
            g = t - write
            for c, base in [(c, "Hips") for c in sk] + [(c, "Head") for c in ha]:
                x, z = X[c[0]], rest[c[0]]
                R = now[base][0]
                for k, b in enumerate(c):
                    d0, d1 = R @ unit(z[k + 1] - z[k]), unit(x[k + 1] - x[k])
                    v = np.cross(d0, d1)
                    s = np.linalg.norm(v)
                    if s > 1e-7:
                        R = rot(v, math.degrees(math.atan2(s, d0 @ d1))) @ R
                    out[g][b] = R
    return out


def run(m):
    """The whole clip as rest-relative turns: [{bone: (turn, place)}]."""
    poses = [solve(m, i) for i in range(m.n + 1)]
    if m.loop:
        poses[-1] = poses[0]
    sw = swing(poses, m.loop)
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
    """8 bars: hip accents | the same to the other side | snake arms | turn | claps with the heel | slow figure of eight, arms overhead | turn back | a wide flourish."""
    n = 480
    m = Moves(n)
    b = np.arange(n + 1) / BEAT
    w = lambda a, c, e=.6: smooth(np.minimum((b - a) / e, (c - b) / e))
    th1, L4, R4 = turning(12, 1, 0)
    th2, L7, R7 = turning(24, -1, 360)
    F0 = 360
    NAR = .045                                                                                       # feet closer than at rest
    Lk, Rk = [(.02, .45, -NAR, 0, 0, .02, 0)], [(.5, .95, NAR, -.045, 0, .02, 30)]                    # right foot on its ball: that hip is free
    Rk += [(3.5, 4., NAR, 0, 0, .025, 0)]
    Lk += [(4.05, 4.5, -NAR, -.045, 0, .025, 30), (7.5, 8., -NAR, 0, 0, .025, 0)]
    Lk, Rk = Lk + L4, Rk + R4
    Rk += [(16.05, 16.55, .015, -.200, F0 - 8, .045, -20), (17.10, 17.60, 0, 0, F0, .04, 0)]
    Lk += [(18.05, 18.55, -.015, -.200, F0 + 8, .045, -20), (19.10, 19.60, 0, 0, F0, .04, 0)]
    Lk, Rk = Lk + L7, Rk + R7
    Lk += [(28.05, 28.60, .120, -.080, 14, .035, 0), (30.55, 31.0, 0, 0, 0, .035, 0)]
    Rk += [(29.45, 29.95, -.120, -.080, -14, .035, 0), (31.1, 31.6, 0, 0, 0, .03, 0)]
    m.L, m.R = steps(sorted(Lk), n), steps(sorted(Rk), n)
    m.turn[:, 0] = [th1(t) if t < 20 else th2(t) for t in b]
    bounce = np.cos(TAU * b)
    A1, A2, A3, A4, A5, A6, A7, A8 = w(.0, 4), w(4, 8), w(8, 12), w(12, 16), w(16, 20), w(20, 24), w(24, 28), w(28, 32)
    # hips: one lifts on every beat, then the other; the ribs stay quiet over them
    acc = .5 + .5 * np.cos(TAU * b)
    acc = acc ** 1.6
    m.pel[:, 2] += (9 * acc - 3) * A1 - (9 * acc - 3) * A2
    m.pel[:, 1] += 7 * (acc - .4) * A1 - 7 * (acc - .4) * A2
    m.hips[:, 0] += .018 * A1 * (acc - .4) - .018 * A2 * (acc - .4)
    sw = np.sin(TAU * b / 4)
    m.chest[:, 2] += -2.5 * A1 + 2.5 * A2
    m.head[:, 2] += 5 * A1 - 5 * A2
    m.head[:, 1] += -12 * A1 + 12 * A2
    m.hips[:, 2] += -.004 * bounce * (A5 + .4 * A3)
    # snake arms: a wave through one arm while the other sinks, the ribs glide
    m.slide[:, 0] += 5.5 * np.sin(TAU * (b - 8) / 4) * A3
    m.head[:, 1] += 16 * np.sin(TAU * (b - 8) / 4) * A3
    m.pel[:, 2] += -2 * np.sin(TAU * (b - 8) / 4) * A3
    # turns: looks ahead of the turn
    m.head[:, 1] += 14 * A4 - 14 * A7
    m.head[:, 0] += -3 * (A4 + A7)
    m.chest[:, 0] += -4 * (A4 + A7)
    # claps
    m.chest[:, 1] += (8 * np.sin(TAU * (b - 16) / 4)) * A5
    m.head[:, 2] += 6 * np.sin(TAU * (b - 16) / 4) * A5
    m.chest[:, 0] += 2 * A5
    # figure of eight: the hips draw it flat, slowly
    e = TAU * (b - 20) / 2
    m.hips[:, 0] += .032 * np.sin(e) * A6
    m.hips[:, 1] += .012 * np.sin(2 * e) * A6
    m.pel[:, 1] += 10 * np.cos(e) * A6
    m.pel[:, 2] += 3.5 * np.sin(e) * A6
    m.head[:, 2] += -4 * np.sin(e / 2) * A6
    # the end: opens to one side, to the other, bows a little
    fl = keyed([(28, (0, 0, 0)), (28.8, (3, 16, 5)), (29.4, (2, 14, 4)), (30.2, (4, -16, -5)), (30.8, (3, -14, -4)), (31.7, (0, 0, 0))], n)
    m.chest += fl
    m.head += fl * [1.0, 1.1, .8]
    m.pel += fl * [0, .4, -.5]
    m.chest[:, 0] += -2.5 + .6 * bounce
    # arms
    ov, sd, hi, lo, fr, hp = (hand(k) for k in ("over", "side", "high", "low", "front", "hip"))
    cl, rd, off = hand("clap"), hand("ready"), hand("offer")
    LK = [(0, sd), (3.4, sd), (4.6, ov), (7.2, ov), (8.4, sd), (12, sd), (13, hi), (14.6, hi), (15.8, rd)]
    RK = [(0, ov), (3.4, ov), (4.6, sd), (7.2, sd), (8.4, sd), (12, sd), (13, sd), (14.6, sd), (15.8, rd)]
    for t in (17, 18, 19, 19.5):
        LK += [(t - .22, rd), (t, cl), (t + .10, cl), (t + .25, rd)] if t != 19.5 else [(t, cl), (t + .10, cl), (t + .3, rd)]
        RK += [(t - .22, rd), (t, cl), (t + .10, cl), (t + .25, rd)] if t != 19.5 else [(t, cl), (t + .10, cl), (t + .3, rd)]
    LK += [(20.8, hand("over", w=(.165, -.100, 1.830))), (23.6, hand("over", w=(.165, -.100, 1.830))), (24.8, sd), (27.2, sd), (28.0, fr), (28.8, off), (29.4, off), (30.2, fr), (30.8, fr), (32, sd)]
    RK += [(20.8, hand("over", w=(.165, -.100, 1.830))), (23.6, hand("over", w=(.165, -.100, 1.830))), (24.8, hi), (27.2, hi), (28.0, fr), (28.8, fr), (29.4, fr), (30.2, off), (30.8, off), (32, ov)]
    m.HL, m.HR = keyed(LK, n), keyed(RK, n)
    for h, s in ((m.HL, 1), (m.HR, -1)):
        ph = TAU * (b - 8) / 4 + (0 if s > 0 else math.pi)
        h[:, 2] += .150 * A3 * np.sin(ph)
        h[:, 0] -= .050 * A3 * np.abs(np.sin(ph))
        h[:, 5] += 1.6 * A3 * np.cos(ph - .5)
        h[:, 8] += -.75 * A3 * np.cos(ph - .9)
        for k in range(4):
            h[:, 13 + k] += (10 + 2 * k) * A3 * np.cos(ph - 1.5 - .2 * k)
        turnw = A1 + A2 + .7 * A6                                                                     # wrists circle, one round a bar
        q = TAU * b / 4 + (0 if s > 0 else 1.6)
        h[:, 6] += .32 * turnw * np.cos(q)
        h[:, 7] += .32 * turnw * np.sin(q)
        h[:, 8] += .18 * (A4 + A7) * np.sin(TAU * b / 2 + s)
        h[:, 2] += .012 * bounce * (A1 + A2)
        for k in range(4):
            h[:, 13 + k] += 5 * turnw * np.sin(q - .5 * k)
    m.lid[:] = blinks(n, [52, 121, 190, 236, 300, 352, 431, 455])
    m.lid[:, 0] += 8 * (A6 + .6 * A3)
    return m.settle()


def bored():
    """4 s: arms folded and a tapping foot, a look at her nails, a yawn behind the hand."""
    n = 120
    m = Moves(n)
    t = np.arange(n + 1) / n
    k = lambda keys: keyed([(a * 30, v) for a, v in keys], n, 1)
    top, low, nails, yawn, hip = (hand(q) for q in ("fold_top", "fold_low", "nails", "yawn", "hip"))
    pre = hand("ready", w=(.20, -.30, 1.25))
    m.HL = k([(0, top), (.7, top), (.95, pre), (1.25, nails), (2.05, nails), (2.35, pre), (2.7, hip), (3.3, hip), (3.6, pre), (3.95, top), (4, top)])
    m.HR = k([(0, low), (.7, low), (.95, pre), (1.3, hip), (2.1, hip), (2.6, yawn), (3.2, yawn), (3.5, pre), (3.9, low), (4, low)])
    m.head = k([(0, (0, -16, -5)), (.7, (0, -16, -5)), (1.2, (14, 8, 5)), (2.0, (15, 10, 6)), (2.6, (-6, 0, 0)), (2.9, (-9, 2, -3)), (3.2, (-6, 0, 0)), (3.7, (0, -16, -5)), (4, (0, -16, -5))])
    m.chest = k([(0, (0, 0, 0)), (.8, (0, 0, 0)), (1.2, (3, 0, 0)), (2.0, (3, 0, 0)), (2.6, (-4, 0, 0)), (2.9, (-6, 0, 0)), (3.4, (2, 0, 0)), (4, (0, 0, 0))])
    m.shrug = k([(0, 0.), (2.2, 0.), (2.8, 7.), (3.3, -2.), (3.8, 0.), (4, 0.)])
    m.pel[:] = [0, 4, 5]
    m.hips = np.tile([.028, .0, 0.], (n + 1, 1)) + np.stack([0 * t, 0 * t, -.004 + .003 * np.sin(TAU * t * 2)], 1)
    m.R[:] = [.010, -.070, 0, -16, 0]
    tap = pulses(n, [.0, .5, 1., 1.5, 2., 3., 3.5], 2.6, 30)
    m.R[:, 4] = -13 * (1 - tap) * np.interp(t * 4, [0, 1.95, 2.3, 2.75, 3.0, 4], [1, 1, .3, .3, 1, 1])
    m.L[:] = [-.030, .010, 0, 6, 0]
    m.lid[:] = blinks(n, [14, 66]) + k([(0, 10.), (1.1, 10.), (1.4, 16.), (2.1, 14.), (2.7, 52.), (3.1, 52.), (3.4, 10.), (4, 10.)])
    return m.settle(follow=.35)


def walk():
    """1 s, two steps of 55 cm: 110 cm/s. The foot on the floor runs back at exactly that speed."""
    n = 30
    m = Moves(n)
    t = np.arange(n + 1) / n
    SPEED, DUTY, Y0 = 1.10, .54, -.310
    for f, ph, s in ((m.L, 0., 1), (m.R, .5, -1)):
        u = (t + ph) % 1
        q = (u - DUTY) / (1 - DUTY)
        y1, c = Y0 + SPEED * DUTY, SPEED * (1 - DUTY)
        herm = (2 * q ** 3 - 3 * q ** 2 + 1) * y1 + (q ** 3 - 2 * q ** 2 + q) * c * .6 + (-2 * q ** 3 + 3 * q ** 2) * Y0 + (q ** 3 - q ** 2) * c * .6
        st = u < DUTY
        f[:, 1] = np.where(st, Y0 + SPEED * u, herm)
        f[:, 0] = -s * .085                                                                          # one foot before the other, as on a catwalk
        f[:, 2] = np.where(st, 0, .045 * np.sin(math.pi * np.clip(q, 0, 1)) ** 1.2)
        f[:, 3] = s * 5
        f[:, 4] = np.interp(u, [0, .07, .27, .40, DUTY, .64, .80, .93, 1], [-14, 0, 0, 12, 42, 34, 4, -12, -14])
    a = TAU * t
    m.pel[:, 1] = -8 * np.cos(a - .15)
    m.pel[:, 2] = 4.5 * np.sin(a)
    m.chest[:, 1], m.chest[:, 2] = 6 * np.cos(a - .30), -1.5 * np.sin(a)
    m.chest[:, 0], m.head[:, 0] = -3 + .8 * np.cos(2 * a), -1 - .8 * np.cos(2 * a - .6)
    m.hips[:, 0] = .014 * np.sin(a)
    dn = hand("down", w=(.292, -.030, .955), e=(.35, 1, 0))
    for h, s in ((m.HL, 1), (m.HR, -1)):
        h[:] = dn
        g = -s * np.cos(a - .25)
        h[:, 1] -= .125 * g
        h[:, 2] += .030 * np.clip(g, 0, 1) ** 1.5 + .010 * np.clip(-g, 0, 1)
        h[:, 7] -= .35 * (-s * np.cos(a - .85))
    return m.settle(follow=0., arms=.8, bend=-.012)


def join(m, w=9):
    """First and last frame become exactly the first frame of the dance; the difference fades within w frames."""
    d = dance()
    f = np.arange(m.n + 1)
    a, z = smooth(np.clip(1 - f / w, 0, 1))[:, None], smooth(np.clip(1 - (m.n - f) / w, 0, 1))[:, None]
    for k in ("hips", "pel", "chest", "head", "slide", "shrug", "L", "R", "HL", "HR"):
        t = getattr(m, k)
        setattr(m, k, t + (getattr(d, k)[0] - t[0]) * a + (getattr(d, k)[0] - t[-1]) * z)
    return m


def thanks():
    """2 s: the hand on the heart, a curtsy, a friendly wave."""
    n = 60
    m = Moves(n, False)
    k = lambda keys: keyed(keys, n, 1)
    sd, ov, fr = hand("side"), hand("over"), hand("front")
    m.HR = k([(0, ov), (6, fr), (12, hand("heart")), (30, hand("heart")), (34, hand("ready", w=(.240, -.260, 1.480), f=(.05, -.25, 1), p=(-1, .1, 0))), (39, hand("wave")), (51, hand("wave")), (60, ov)])
    m.HL = k([(0, sd), (12, hand("offer")), (32, hand("offer")), (42, hand("hip")), (50, hand("hip")), (60, sd)])
    f = np.arange(n + 1)
    wv = np.sin(TAU * (f - 38) / 7.0) * np.interp(f, [37, 41, 49, 53], [0, 1, 1, 0])
    m.HR[:, 6] += .50 * wv
    m.HR[:, 0] += .025 * wv
    bow = k([(0, 0.), (9, .05), (20, 1.), (25, 1.), (35, 0.)])[:, 0]
    m.pel[:, 0], m.chest[:, 0], m.head[:, 0] = 9 * bow, 24 * bow, 32 * bow
    m.hips[:, 1], m.hips[:, 2] = .035 * bow, -.055 * bow
    m.head[:, 2] = k([(0, 0.), (34, 0.), (42, 7.), (50, 5.), (60, 0.)])[:, 0]
    m.head[:, 1] = k([(0, 0.), (34, 0.), (42, -8.), (50, -6.), (60, 0.)])[:, 0]
    m.R = steps([(2, 10, .060, .150, -12, .030, 24), (36, 45, 0, 0, 0, .030, 0)], n, 1)
    m.lid[:] = blinks(n, [18, 47], False)
    return join(m.settle(arms=1.4))


def huff():
    """1.6 s: throws up the hands, an offended shrug, the nose in the air."""
    n = 48
    m = Moves(n, False)
    k = lambda keys: keyed(keys, n, 1)
    drop = hand("low", w=(.42, -.10, 1.06))
    mid, mid2 = hand("low", w=(.42, -.17, 1.14), p=(-.35, -1, .05)), hand("shrug", w=(.45, -.20, 1.38), p=(-.35, -1, .05))
    m.HL = k([(0, hand("side")), (6, hand("fling")), (12, hand("fling")), (18, drop), (22, mid), (26, hand("shrug")), (33, hand("shrug")), (39, mid2), (48, hand("side"))])
    m.HR = k([(0, hand("over")), (7, hand("fling")), (12, hand("fling")), (18, drop), (22, mid), (26, hand("shrug")), (33, hand("shrug")), (39, mid2), (48, hand("over"))])
    m.shrug = k([(0, 0.), (8, 5.), (13, 4.), (19, -3.), (25, 12.), (33, 10.), (39, 0.), (48, 0.)])
    m.head = k([(0, (0, 0, 0)), (4, (5, 0, 0)), (9, (-9, 0, 4)), (18, (5, 4, 0)), (26, (-9, 38, -6)), (36, (-10, 42, -7)), (48, (0, 0, 0))])
    m.chest = k([(0, (0, 0, 0)), (4, (4, 0, 0)), (9, (-8, 0, 0)), (18, (7, 0, 0)), (26, (-3, 10, 0)), (36, (-4, 11, 0)), (48, (0, 0, 0))])
    m.pel = k([(0, (0, 0, 0)), (24, (0, 4, 4)), (36, (0, 4, 4)), (48, (0, 0, 0))])
    m.L = steps([(12, 19, -.030, -.040, 6, .065, 0), (38, 45, 0, 0, 0, .030, 0)], n, 1)
    m.hips[:, 2] = k([(0, 0.), (4, -.015), (9, .0), (18, -.025), (25, -.004), (48, 0.)])[:, 0]
    m.lid[:] = k([(0, 0.), (10, 0.), (24, 0.), (27, 60.), (38, 60.), (42, 0.), (48, 0.)])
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
    col = dict(Head=(.80, .52, .38, 1), Body=(.80, .52, .38, 1), Outfit=(.45, .03, .08, 1), Hair=(.13, .05, .03, 1), Eyes=(.05, .03, .02, 1))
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
                print("[G273]   %s: %s turns %.0f degrees at frame %d" % (name, b, a, i), flush=True)
    print("[G273] %-7s %3d frames, wrist misses its place by %.1f cm at most, ankle %.1f cm, fastest bone %.0f degrees a frame" % (name, m.n, miss * 100, foot * 100, jump), flush=True)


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
