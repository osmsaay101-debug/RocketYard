"""
G-284: the clips of the club's belly dancer on her own skeleton: Dance (16 s, 120 beats a minute), Bored (4 s), Walk (1.5 s, 110 cm/s), Thanks (2 s), Huff (1.6 s).
G-363: Card (2 s) and CardWalk (Walk with the same arms): she holds the round card of the ring, 54 x 44 cm, over her head; CARD says where it is.

  blender -b --factory-startup -P Tools/Blender/dancer_clips_g284.py -- [Dance Bored Walk Thanks Huff Card CardWalk] [sheet=<folder>] [views=0,90] [frames=0,20,...]
    without sheet=: SourceArt/Art/Characters/G50/Anim_Club_Dancer_<clip>.fbx         with it: a sheet of pictures per clip, nothing exported

Needs Saved/G284/dancer.blend (build_dancer_g284.py mesh). Poses are written as turns away from the rest pose in stage space. The hips speak, the ribs stay quiet over them;
skirt, hair, the belt's fringe and the cords at her hips follow by a small simulation. Lengths, the beat and the first/last pose fit Source/RocketYard/Activities/ClubStage.cpp and the music.
"""
import math
import os
import sys
import time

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
    card=((.266, -.030, 1.765), (1, .35, -.1), (-.26, -.04, .96), (-.22, -.97, -.05), (16, 5, 5, 6, 8)),           # behind the lower corner of the card, the thumb before it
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
        self.turn, self.shrug, self.lid, self.push = z(1), z(1), z(1), z(1)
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
        for k in ("pel", "chest", "head", "shrug", "slide", "push"):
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
    sl, pu = float(m.slide[i, 0]), float(m.push[i, 0])                                                                        # ribs to one side: bends below, straight above
    for n, f, k in (("Spine", .22, 1.), ("Spine1", .50, 1.), ("Spine2", .80, -.35)):
        put(n, T @ pel @ part(rel, f) @ rot((0, 1, 0), sl * k) @ rot((1, 0, 0), pu * k))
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


def cloth(poses, order):
    """The skirt as real cloth: a wide silk circle, held by the belt, falling over her legs. -> (frames, chains, joints, 3) for the frames of `order`"""
    sc = bpy.context.scene
    ob = bpy.data.objects["SK_Club_Dancer"]
    import bmesh
    import json
    names = [q["name"] for q in json.loads(ob["pieces"])]
    # her hips, legs and shoes, light, on the skeleton
    leg = ob.copy()
    leg.data = ob.data.copy()
    sc.collection.objects.link(leg)
    bm = bmesh.new()
    bm.from_mesh(leg.data)
    pc = bm.faces.layers.int["piece"]
    keep = {i for i, n in enumerate(names) if n in ("body", "legs", "shorts", "shoes")}
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[pc] not in keep or max(v.co.z for v in f.verts) > 1.02 or max(abs(v.co.x) for v in f.verts) > .24], context="FACES")
    bm.to_mesh(leg.data)
    bm.free()
    d = leg.modifiers.new("d", "DECIMATE")
    d.ratio = min(1., 1400 / max(len(leg.data.polygons), 1))
    leg.modifiers.move(len(leg.modifiers) - 1, 0)
    leg.modifiers.new("c", "COLLISION")
    leg.collision.thickness_outer, leg.collision.thickness_inner, leg.collision.cloth_friction, leg.collision.damping = .026, .05, 2., .2
    # the cloth: 80 fields round, 30 down, open below the slit's top
    C_, R_ = D.NSK * 4, 30
    ang = D.SLIT + TAU * np.arange(C_ + 1) / C_
    t = np.arange(R_ + 1) / R_
    P = np.stack([D.skirt_at(a, t) for a in ang])                                                    # (columns, rows, 3)
    idx = np.arange((C_ + 1) * (R_ + 1)).reshape(C_ + 1, R_ + 1)
    shut = t < .40
    idx[C_, shut] = idx[0, shut]
    used, inv = np.unique(idx, return_inverse=True)
    inv = inv.reshape(idx.shape)
    V = P.reshape(-1, 3)[used]
    me = bpy.data.meshes.new("cloth")
    me.from_pydata(V.tolist(), [], [(int(inv[i, j]), int(inv[i + 1, j]), int(inv[i + 1, j + 1]), int(inv[i, j + 1])) for i in range(C_) for j in range(R_)])
    sk = bpy.data.objects.new("cloth", me)
    sc.collection.objects.link(sk)
    mid = np.array([0, .012])                                                                        # cut much wider than it hangs: that is where folds and flight come from
    W_ = P.copy()
    wide = 1 + .75 * np.asarray(step(.10, 1, t)) ** .9
    W_[..., :2] = mid + (P[..., :2] - mid) * wide[None, :, None]
    L = np.linalg.norm(np.diff(P, axis=1), axis=2)
    out = np.linalg.norm(np.diff(W_[..., :2], axis=1), axis=2)
    W_[:, 1:, 2] = W_[:, :1, 2] - np.cumsum(np.sqrt(np.maximum(L ** 2 - out ** 2, (.15 * L) ** 2)), 1)
    sk.shape_key_add(name="Basis")
    kb = sk.shape_key_add(name="cut")
    kb.data.foreach_set("co", W_.reshape(-1, 3)[used].astype(np.float32).ravel())
    hip, pin = sk.vertex_groups.new(name="Hips"), sk.vertex_groups.new(name="pin")
    hip.add(list(range(len(V))), 1., "REPLACE")
    hold = np.asarray(step(.24, .10, np.broadcast_to(t, idx.shape)))
    for (i, j), v in np.ndenumerate(inv):
        if hold[i, j] > .01:
            pin.add([int(v)], float(hold[i, j]), "REPLACE")
    sk.modifiers.new("a", "ARMATURE").object = ARM
    c = sk.modifiers.new("cloth", "CLOTH")
    q = c.settings
    q.rest_shape_key = kb
    q.vertex_group_mass, q.pin_stiffness = "pin", 1.
    q.quality, q.mass, q.air_damping = 7, .12, .9
    q.tension_stiffness = q.compression_stiffness = 14
    q.shear_stiffness, q.bending_stiffness = 4, .35
    q.tension_damping = q.compression_damping = 4
    q.shear_damping, q.bending_damping = 3, .4
    c.collision_settings.use_collision, c.collision_settings.collision_quality, c.collision_settings.distance_min = True, 2, .010
    c.collision_settings.use_self_collision = False
    c.point_cache.frame_start, c.point_cache.frame_end = 1, len(order) + 1
    sc.render.fps, sc.frame_start, sc.frame_end = FPS, 1, len(order) + 1

    def pose(scene, *_):
        k = min(max(scene.frame_current - 1, 0), len(order) - 1)
        for b, m in BASE[order[k]].items():
            ARM.pose.bones[b].matrix_basis = m
    move = [b for b in ORDER if b in poses[0]]
    BASE = {f: {b: Matrix(m.tolist()) for b, m in basis(poses[f], move).items()} for f in set(order)}
    bpy.app.handlers.frame_change_pre.append(pose)
    ob.hide_viewport = True                                                                          # her heavy self need not follow
    t0 = time.time()
    got = []
    col, row = np.arange(D.NSK) * 4 + 2, np.round(np.array(D.SKT) * R_).astype(int)
    pick = inv[col][:, row]
    for f in range(1, len(order) + 1):
        sc.frame_set(f)
        e = sk.evaluated_get(bpy.context.evaluated_depsgraph_get())
        x = np.empty(len(V) * 3, np.float32)
        e.data.vertices.foreach_get("co", x)
        got.append(x.reshape(-1, 3)[pick].astype(float))
        if f % 60 == 0:
            print("[G284]   cloth %d of %d, %.0f s" % (f, len(order), time.time() - t0), flush=True)
    bpy.app.handlers.frame_change_pre.remove(pose)
    bpy.data.objects.remove(sk), bpy.data.objects.remove(leg)
    ob.hide_viewport = False
    return np.array(got)


def swing(poses, loop, turn):
    """The skirt from the cloth, hair, fringe and cords as chains that follow with inertia. -> per frame {bone: turn away from rest}"""
    sk, ha, fr = CH()
    n = len(poses)
    out = [{} for _ in poses]
    rest = {c[0]: np.array([H[b] for b in c] + [TAIL[c[-1]]]) for c in sk + ha + fr}
    R0, h0 = poses[0]["Hips"]
    X = {k: h0 + (v - H["Hips"]) @ R0.T for k, v in rest.items()}
    old = {k: v.copy() for k, v in X.items()}
    SUB = 6
    dt = 1 / FPS / SUB
    order = (list(range(n - 1)) * max(2, math.ceil(150 / (n - 1))) if loop else [0] * 40 + list(range(n)))
    write = len(order) - (n - 1 if loop else n)
    lerp = lambda a, b, u: a + (b - a) * u
    prev = poses[order[0]]
    SK = cloth(poses, order)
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
            S_ = lerp(SK[max(t - 1, 0)], SK[t], u)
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
                x = x + (x - o) * .978 + away_of(x, ph, w_, dt) + (w2 - x) * np.array([0, .060, .022, .0105, .0068])[:, None]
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
        tape.append({**{k: v.copy() for k, v in X.items()}, **{c[0]: SK[t][i] for i, c in enumerate(sk)}})
    # seen from the hips (hair: from the ribs); a loop's last frames glide into those that came before its first; then points become turns
    first, tape = tape[2 * write - len(tape):write] if loop else [], tape[write:]
    for c, base, s_ in [(c, "Hips", 1.1) for c in sk] + [(c, "Hips", 1.1) for c in fr] + [(c, "Chest", 1.1) for c in ha]:
        q = np.array([(x[c[0]] - P[base][1]) @ P[base][0] for x, P in zip(tape, poses)])
        if loop:
            o = np.array([(x[c[0]] - P[base][1]) @ P[base][0] for x, P in zip(first, poses)])
            g = smooth((np.arange(len(q)) - (len(q) - 24)) / 23)[:, None, None]
            q = q * (1 - g) + o * g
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
                if k:                                                                                # a fold never bends right back: the bone would flip over
                    d1 = unit(d1 + d0 * (.45 + .9 * float(step(.2, -.8, d0 @ d1))))
                v = np.cross(d0, d1)
                s = np.linalg.norm(v)
                if s > 1e-7:
                    R = rot(v, math.degrees(math.atan2(s, d0 @ d1))) @ R
                out[g][b] = R
        for b in c:                                                                                  # and no bone turns over within one frame
            r = np.array([poses[g][root][0].T @ out[g][b] for g in range(len(tape))])
            if loop:
                r[-1] = r[0]
            u, _, v = np.linalg.svd(soften(r.reshape(len(r), -1), 1.3, loop).reshape(-1, 3, 3))
            u[:, :, 2] *= np.sign(np.linalg.det(u @ v))[:, None]
            for g, q_ in enumerate(u @ v):
                out[g][b] = poses[g][root][0] @ q_
    return out


away_of = lambda x, ph, w, dt: (x - ph) * [1, 1, 0] * (1.2 * w * w * dt * dt)


def run(m):
    """The whole clip as rest-relative turns: [{bone: (turn, place)}]."""
    poses = [solve(m, i) for i in range(m.n + 1)]
    if m.loop:
        poses[-1] = poses[0]
    sw = swing(poses, m.loop, m.turn[:, 0])
    if m.loop:
        sw[-1] = sw[0]
    for P, s in zip(poses, sw):
        for b in ORDER:
            if b in s:
                p = PAR[b]
                P[b] = (s[b], P[p][1] + P[p][0] @ (H[b] - H[p]))
    return poses


def basis(P, names=None):
    """Blender's own numbers for one frame."""
    out = {}
    M = {}
    for b in names or ORDER:
        q = np.eye(4)
        q[:3, :3], q[:3, 3] = P[b][0] @ RESTM[b][:3, :3], P[b][1]
        M[b] = q
        p = PAR[b]
        loc = np.linalg.inv(M[p]) @ q if p else q
        r0 = np.linalg.inv(RESTM[p]) @ RESTM[b] if p else RESTM[b]
        out[b] = np.linalg.inv(r0) @ loc
    return out


# ------------------------------------------------------------------------------------------------ the five clips
def steps(keys, n, unit_=BEAT, yaw0=0.):
    """keys [(leaves, lands, x, y, yaw, height, pitch at the end)] from a foot at rest: planted in between, no sliding."""
    out = np.zeros((n + 1, 5))
    for f in range(n + 1):
        t, cur = f / unit_, np.array([0, 0, 0, yaw0, 0.])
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
    """8 bars of belly dance over club music, everything flows into the next thing: slow tall figures of eight with snake arms | body waves, half turned, an arm overhead |
    a spin, the skirt opens | hip locks right right left left under crossed wrists | big hip circles, down and up again, the hair follows | a spin back | shimmy into the last accents."""
    n = 480
    m = Moves(n)
    b = np.arange(n + 1) / BEAT
    w = lambda a, c, e=.9: smooth(np.minimum((b - a) / e + .5, (c - b) / e + .5))                    # neighbours overlap: no stop between two moves
    th1, L4, R4 = turning(12, 1, 0)
    th2, L7, R7 = turning(24, -1, 360)
    m.L, m.R = steps(sorted(L4 + [(16.1, 16.5, 0, 0, 360, .02, 0)]), n), steps(sorted(R4 + [(16.4, 16.8, 0, 0, 360, .02, 0)]), n)
    late = b >= 24
    m.L[late], m.R[late] = steps(sorted(L7), n, yaw0=360.)[late], steps(sorted(R7), n, yaw0=360.)[late]
    m.turn[:, 0] = [th1(t) if t < 20 else th2(t) for t in b]
    A, B, C, D_, E, F, G = w(0, 8) + w(32, 40), w(8, 12), w(12, 16), w(16, 20), w(20, 24), w(24, 28), w(28, 32)
    s_ = lambda per, lag=0., at=0.: np.sin(TAU * (b - at - lag) / per)
    on = lambda at, wd=2.2: pulses(n, at, wd)

    def sway(x, W):
        """Her weight goes to one side: hips out, that hip up, the free heel off the floor, ribs the other way, the head a little later."""
        m.hips[:, 0] += .125 * x * W
        for f, side in ((m.L, 1), (m.R, -1)):
            f[:, 4] += 46 * smooth((-side * x - .15) / .75) * W
    # tall figures of eight: out, up, in, down; the ribs answer
    a = s_(4)
    sway(a, A)
    m.pel[:, 2] += 23 * s_(4, .5) * A
    m.pel[:, 1] += 18 * s_(4, 1.) * A
    m.slide[:, 0] += -12 * s_(4, .35) * A
    m.chest[:, 2] += -7 * s_(4, .3) * A
    m.chest[:, 1] += -6 * s_(4, .9) * A
    m.head[:, 2] += 9 * s_(4, .8) * A
    m.head[:, 1] += -12 * s_(8, .5) * A
    beat = on([q + .02 for q in range(32)], 2.4)
    m.pel[:, 0] += 5 * beat * (A + E)                                                                # the kick lands low in the body, small
    # body waves, half turned to the side: ribs forward, up, back, then the belly, then the hips
    m.pel[:, 1] += 34 * B
    m.chest[:, 1] += 30 * B
    m.head[:, 1] += 2 * B
    q = lambda lag: np.sin(TAU * (b - 8 - lag) / 2)
    m.push[:, 0] += 15 * q(.0) * B
    m.chest[:, 0] += (-6 - 13 * q(.28)) * B
    m.pel[:, 0] += 15 * q(.85) * B
    m.hips[:, 1] += -.045 * q(.75) * B
    m.hips[:, 2] += -.030 * (.5 + .5 * q(.5)) * B
    m.head[:, 0] += (-6 + 9 * q(.45)) * B
    m.L[:, 4] += 30 * B * smooth(.5 + .8 * q(.7))
    # spins: tall, ribs lifted, she leans into the turn and looks where she goes
    for W, sg in ((C, 1), (F, -1)):
        m.chest[:, 0] += -9 * W
        m.chest[:, 2] += -8 * sg * W
        m.pel[:, 2] += 9 * sg * W + 5 * s_(1) * W
        m.head[:, 1] += 30 * sg * W
        m.head[:, 0] += -5 * W
    # hip locks: right right left left, each one stands still for a blink
    at = lambda xs: [16 + x + 2 * k for k in range(2) for x in xs]
    side = np.interp(b, [15.6, 16, 16.8, 17, 17.8, 18, 18.8, 19, 19.8, 20.2], [0, -1, -1, 1, 1, -1, -1, 1, 1, 0])
    side = soften(side[:, None], 1.6)[:, 0]
    hit = on(at((.0, .5, 1., 1.5)), 2.6)
    sway(side * (.45 + .55 * hit), D_)
    m.pel[:, 2] += 25 * side * (.12 + .88 * hit) * D_
    m.pel[:, 1] += 12 * side * hit * D_
    m.slide[:, 0] += -7 * side * D_
    m.head[:, 2] += 8 * side * D_
    # wide circles with the hips, sinking for four beats and rising; ribs circle against them, the head and the hair last
    m.hips[:, 0] += .125 * s_(2, 0, 20) * E
    m.hips[:, 1] += .090 * s_(2, -.5, 20) * E
    m.pel[:, 2] += 15 * s_(2, .1, 20) * E
    m.pel[:, 0] += -15 * s_(2, -.45, 20) * E
    m.slide[:, 0] += -9 * s_(2, .1, 20) * E
    m.push[:, 0] += 8 * s_(2, -.45, 20) * E
    m.head[:, 2] += 15 * s_(2, .45, 20) * E
    m.head[:, 0] += (-3 + 12 * s_(2, -.05, 20)) * E
    m.hips[:, 2] += -.085 * (.5 - .5 * np.cos(TAU * (b - 20) / 4)) * E
    # shimmy that rides on a slow sway, then three accents and up
    x = s_(4, 0, 28)
    sway(.8 * x * (b < 30.6) + 0 * x, G)
    m.slide[:, 0] += -6 * x * G
    m.head[:, 2] += 7 * s_(4, .5, 28) * G
    lvl = w(28, 30.6, .5) + .55 * w(18.9, 20, .4) + .5 * w(6.4, 8, .5)
    m.quick[:, 2] += 5.5 * np.sin(TAU * b * 3) * lvl
    m.quick[:, 1] += 8.5 * np.sin(TAU * b * 3 + .9) * lvl
    acc = on([30.5, 31.25], 2.4) - on([31.], 2.4)
    m.pel[:, 2] += 21 * acc * G
    m.hips[:, 0] += .070 * acc * G
    m.head[:, 0] += -14 * on([31.], 4.) * G
    m.chest[:, 0] += -4
    m.head[:, 0] += -2
    # arms: long soft paths; whatever the wrist does the hand does a moment later
    cr, cr2, hi, sd, lo, tp = (hand(k) for k in ("crown", "crown2", "high", "side", "low", "temple"))
    up = hand("high", w=(.150, -.050, 1.800), f=(-.45, -.10, .88))
    fr = hand("offer", w=(.400, -.330, 1.330), f=(.30, -.90, .35), p=(-.20, -.35, -.90))
    LK = [(0, hi), (2, sd), (4, lo), (6, sd), (8, up), (10, up), (12, sd), (13.2, hi), (15, sd), (16.4, cr), (19.6, cr), (21.2, sd), (22.2, lo), (23.6, sd), (25, sd), (26.6, hi), (28, sd), (29.4, fr), (30.6, sd), (31.2, up), (32, hi)]
    RK = [(0, sd), (2, hi), (4, up), (6, sd), (7.6, lo), (9, tp), (11.2, tp), (12.6, sd), (15, sd), (16.4, cr2), (19.6, cr2), (21.2, sd), (22.2, lo), (23.6, sd), (25, hi), (26.6, sd), (28, tp), (29.6, tp), (30.8, sd), (32, sd)]
    m.HL, m.HR = keyed(LK, n), keyed(RK, n)
    for h, s in ((m.HL, 1), (m.HR, -1)):
        ph = TAU * b / 4 + (0 if s > 0 else math.pi)                                                 # the wave that runs from shoulder to fingertips
        sn = .75 * A + .35 * B + .45 * (C + F) + .7 * E + .6 * G
        h[:, 2] += .130 * sn * np.sin(ph)
        h[:, 5] += 1.5 * sn * np.cos(ph + .3)                                                        # the elbow goes first
        h[:, 8] += -.55 * sn * np.cos(ph - .7)
        for k in range(4):
            h[:, 13 + k] += (10 + 3 * k) * sn * np.cos(ph - 1.3 - .35 * k)
        q_ = TAU * b / 2 + (0 if s > 0 else 1.8)
        h[:, 6] += .34 * (D_ + .5 * A) * np.cos(q_)
        h[:, 7] += .34 * (D_ + .5 * A) * np.sin(q_)
        v = soften(np.gradient(soften(h[:, :3], 2.5), axis=0) * FPS, 2.5)                            # and the hand trails behind the wrist like in water
        v = np.concatenate([v[-1 - 3:-1], v[:-3]])[: n + 1]
        h[:, 6:9] -= np.clip(v * .55, -.8, .8)
    m.lid[:] = blinks(n, [58, 131, 236, 330, 412, 455])
    m.lid[:, 0] += -5 + 9 * B + 6 * D_
    return m.settle(follow=.30, soft=5., arms=2.6, bend=-.034)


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


def walk(card=False):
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
        if card:
            h[:] = hand("card")
    if card:
        m.chest *= .35                                                                               # the card stays quiet over the hips
        m.head[:, 2] *= .4
    return m.settle(follow=0., arms=.8, bend=-.022)


def card():
    """2 s: stands with the card over her head, the hips sway from foot to foot, she looks to both sides."""
    n = 60
    m = Moves(n)
    a = TAU * np.arange(n + 1) / n
    m.HL[:], m.HR[:] = hand("card"), hand("card")
    m.pel[:, 2], m.pel[:, 1], m.pel[:, 0] = 8 * np.sin(a), 6 * np.sin(a - .7), 1.5 * np.cos(2 * a)
    m.hips[:, 0], m.hips[:, 2] = .030 * np.sin(a - .15), -.006 - .005 * np.cos(2 * a)
    m.slide[:, 0] = -2.5 * np.sin(a)
    m.chest[:, 2], m.chest[:, 0] = -1.5 * np.sin(a), -2
    m.head[:, 1], m.head[:, 0] = 15 * np.sin(a - .4), -1
    m.L[:], m.R[:] = [.012, -.020, 0, 8, 0], [-.012, .010, 0, -8, 0]
    m.L[:, 4], m.R[:, 4] = 14 * np.clip(-np.sin(a), 0, 1) ** 1.5, 14 * np.clip(np.sin(a), 0, 1) ** 1.5       # the heel of the free foot comes up
    m.lid[:] = blinks(n, [22, 50])
    return m.settle(follow=.3, bend=-.018)


def join(m, w=9):
    """First and last frame become exactly the first frame of the dance; the difference fades within w frames."""
    d = dance()
    f = np.arange(m.n + 1)
    a, z = smooth(np.clip(1 - f / w, 0, 1))[:, None], smooth(np.clip(1 - (m.n - f) / w, 0, 1))[:, None]
    for k in ("hips", "pel", "chest", "head", "slide", "push", "shrug", "lid", "L", "R", "HL", "HR"):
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
    m.HL = k([(0, hi), (12, hand("offer", w=(.560, -.060, 1.260))), (27, hand("offer", w=(.560, -.060, 1.260))), (40, hand("hip")), (47, hand("hip")), (54, sd), (60, hi)])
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
    m.HL = k([(0, hand("high")), (5, hand("side")), (13, hp), (35, hp), (43, hand("side")), (48, hand("high"))])
    m.HR = k([(0, hand("side")), (10, hp), (13, hp), (19, fr), (25, hand("enough")), (34, hand("enough")), (41, fr), (48, hand("side"))])
    m.shrug = k([(0, 0.), (6, 9.), (11, -3.), (18, 0.), (48, 0.)])
    m.head = k([(0, (0, 0, 0)), (5, (-8, 0, 0)), (11, (9, 0, 0)), (16, (3, 24, 0)), (21, (3, -24, 0)), (26, (2, 20, 0)), (31, (-6, 30, -6)), (38, (-8, 34, -7)), (48, (0, 0, 0))])
    m.chest = k([(0, (0, 0, 0)), (5, (-5, 0, 0)), (11, (10, 0, 0)), (18, (4, 0, 0)), (26, (2, 14, 0)), (35, (0, 14, 0)), (48, (0, 0, 0))])
    m.R = steps([(2, 11, 0, 0, -4, .150, 0), (38, 46, 0, 0, 0, .020, 0)], n, 1)
    m.hips[:, 2] = k([(0, 0.), (6, .0), (11, -.030), (18, -.006), (48, 0.)])[:, 0]
    m.lid[:] = k([(0, 0.), (12, 0.), (15, 60.), (22, 60.), (26, 0.), (48, 0.)])
    return join(m.settle(arms=1.0))


CLIPS = dict(Dance=dance, Bored=bored, Walk=walk, Thanks=thanks, Huff=huff, Card=card, CardWalk=lambda: walk(True))
CARD = np.array([.54, .022, .44])                                                                    # width, thickness with its frame, height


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


def card_at(P):
    """Middle of the card and its turn (columns: to her left, back, up) from her two hand bones, stage space."""
    l, r_ = P["LeftHand"][1], P["RightHand"][1]
    x = unit(l - r_)
    z = unit(np.array([0, 0, 1]) - x * x[2])                                                         # upright, it only rolls with her hands
    R = np.stack([x, np.cross(z, x), z], 1)
    return (l + r_) / 2 + R @ np.array([0, -.040, .205]), R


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
        if name.startswith("Card"):
            c, R = card_at(poses[f])
            k = bpy.data.meshes.new("card")
            k.from_pydata([(c + R @ (CARD / 2 * [x, y, z])).tolist() for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
        for r, y in enumerate(views):
            if name.startswith("Card"):
                q = bpy.data.objects.new("k", k)
                sc.collection.objects.link(q)
                q.matrix_world = Matrix.Translation((i * 1.25, 0, -r * 2.15)) @ Matrix.Rotation(math.radians(y), 4, "Z")
                made.append(q)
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
    if name.startswith("Card"):
        C = [card_at(P) for P in poses]
        c = np.array([q[0] for q in C]) * 100
        G = [np.append(P["Head"][0] @ (globals()["TAIL"]["Head"] - H["Head"]) + P["Head"][1], 1) for P in poses]
        print("[G363] %s: card's middle, cm (x to her left, y back, z up): mean %s, from %s to %s; hands %s apart; at frame 0 %s, hands' middle %s" % (
            name, c.mean(0).round(1), c.min(0).round(1), c.max(0).round(1), round(100 * float(np.linalg.norm(poses[0]["LeftHand"][1] - poses[0]["RightHand"][1])), 1), c[0].round(1),
            ((poses[0]["LeftHand"][1] + poses[0]["RightHand"][1]) * 50).round(1)), "tilt at most %.1f degrees" % max(math.degrees(math.acos(min(1, q[1][2, 2]))) for q in C), "head bone's end", (G[0][:3] * 100).round(1), flush=True)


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
