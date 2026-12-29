"""
G-273: the dancer of the club ship: a tall grown woman with the proportions of a fashion model. An invented face, nobody's likeness.
G-284: dressed as a night club's show dancer: a sequinned halter top cut like a bikini, with a V neck, a high-waisted flared mini skirt over shorts, high-heeled shoes with an ankle strap, hoops and bracelets.

  blender -b --factory-startup -P Tools/Blender/build_dancer_g273.py -- [clay] [mesh] [look=<png>] [views=0,40,90,180] [at=<middle>,<height>]
    mesh   shape, weights, UVs -> Saved/G273/dancer.blend and SourceArt/Art/Characters/G50/SK_Club_Dancer.fbx         clay   the shape only, a picture in flat colours

The naked shape under it (Base/Club_Dancer_Base.fbx, head and body in one, with its skin weights) comes from Unreal's MetaHuman body model with the measurements in
Tools/UE5/make_dancer_base_g273.py. What the clothes hide is cut away. She has a skeleton of her own (SK_Club_Dancer_Skeleton): Mixamo names, clean axes, twist bones,
twelve chains for the skirt and five for the hair, which paint_dancer_g273.py and dancer_clips_g273.py also use.
Metres, z up, she looks to -y, her left is +x. Everything is built barefoot on z = 0; stand() puts her on her heels at the very end: the body rises by SOLE.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
G50 = os.path.join(ROOT, "SourceArt", "Art", "Characters", "G50")
SAVE = os.path.join(ROOT, "Saved", "G273")
os.makedirs(SAVE, exist_ok=True)
F = np.float64
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OPT = dict(a.split("=", 1) for a in ARGS if "=" in a)
INV = False
MATS = ("Head", "Body", "Outfit", "Hair", "Eyes")
step = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((np.asarray(x, F) - a) / (b - a), 0, 1))
bell = lambda x, c, w: np.exp(-((np.asarray(x, F) - c) / w) ** 2)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
rng = np.random.default_rng(273)

# ================================================================================================ the skeleton
SIDES = (("Left", "l", 1), ("Right", "r", -1))
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")
NSK, NHAIR, SEG = 12, 5, 4
SOLE, PLAT = .078, .016                                                                             # how far the heels lift her; the sole under her toes
TOP, HEM = 1.050, .738                                                                              # of the skirt
SKZ = (.985, .925, .865, .805, .745)                                                                   # joints of a skirt chain
HAIRA = (180, 142, -142, 62, -62)                                                                   # degrees round the head, 0 = front, + = her left


def skeleton(J):
    """J: joints of the MetaHuman body. -> {name: (parent, head, tail)} in order, parents first."""
    B = {}
    add = lambda n, p, h, t: B.__setitem__(n, (p, np.array(h, F), np.array(t, F)))
    add("Hips", None, J["pelvis"], J["spine_02"])
    add("Spine", "Hips", J["spine_01"], J["spine_03"])
    add("Spine1", "Spine", J["spine_03"], J["spine_04"])
    add("Spine2", "Spine1", J["spine_04"], J["spine_05"])
    add("Chest", "Spine2", J["spine_05"], J["neck_01"])
    add("Neck", "Chest", J["neck_01"], J["neck_02"])
    add("Neck1", "Neck", J["neck_02"], J["head"])
    add("Head", "Neck1", J["head"], J["head"] + (0, 0, .15))
    for L, s, _ in SIDES:
        j = lambda n: J["%s_%s" % (n, s)]
        add(L + "Shoulder", "Chest", j("clavicle"), j("upperarm"))
        add(L + "Arm", L + "Shoulder", j("upperarm"), j("lowerarm"))
        add(L + "ArmTwist", L + "Arm", j("upperarm_twist_01"), j("upperarm_twist_02"))
        add(L + "ForeArm", L + "Arm", j("lowerarm"), j("hand"))
        add(L + "ForeTwist1", L + "ForeArm", j("lowerarm_twist_02"), j("lowerarm_twist_01"))
        add(L + "ForeTwist2", L + "ForeArm", j("lowerarm_twist_01"), j("hand"))
        add(L + "Hand", L + "ForeArm", j("hand"), j("middle_01"))
        for f in FINGERS:
            p = [j("%s_0%d" % (f.lower(), k)) for k in (1, 2, 3)]
            p.append(p[2] + .8 * (p[2] - p[1]))
            for k in range(3):
                add("%sHand%s%d" % (L, f, k + 1), L + "Hand" if k == 0 else "%sHand%s%d" % (L, f, k), p[k], p[k + 1])
        add(L + "UpLeg", "Hips", j("thigh"), j("calf"))
        add(L + "UpLegTwist", L + "UpLeg", j("thigh_twist_01"), j("thigh_twist_02"))
        add(L + "Leg", L + "UpLeg", j("calf"), j("foot"))
        add(L + "Foot", L + "Leg", j("foot"), j("ball"))
        add(L + "ToeBase", L + "Foot", j("ball"), j("ball") + (0, -.07, 0))
        e = EYES[s]
        add(L + "Lid", "Head", e, e + (0, -.03, 0))
    for i in range(NSK):
        p = [skirt_axis(2 * math.pi * i / NSK, z) for z in SKZ]
        for k in range(SEG):
            add("Skirt%02d_%d" % (i, k + 1), "Hips" if k == 0 else "Skirt%02d_%d" % (i, k), p[k], p[k + 1])
    for i, a in enumerate(HAIRA):
        p = hair_axis(i)
        for k in range(SEG):
            add("Hair%d_%d" % (i, k + 1), "Head" if k == 0 else "Hair%d_%d" % (i, k), p[k], p[k + 1])
    return B


def mh_bone(n):
    """{our bone: share} for a skin weight group of the MetaHuman body."""
    s = n[-1] if n[-2:] in ("_l", "_r") else None
    L = {"l": "Left", "r": "Right", None: ""}[s]
    q = n[:-2] if s else n
    for f in FINGERS:
        if q.startswith(f.lower() + "_"):
            return {L + "Hand": 1} if "metacarpal" in q else {"%sHand%s%s" % (L, f, q.split("_0")[1][0]): 1}
    if "toe_" in q or q == "ball":
        return {L + "ToeBase": 1}
    half = lambda a, b: {a: .5, b: .5}
    table = dict(pelvis={"Hips": 1}, spine_01={"Spine": 1}, spine_02={"Spine": 1}, spine_03={"Spine1": 1}, spine_04={"Spine2": 1}, spine_05={"Chest": 1}, neck_01={"Neck": 1}, neck_02={"Neck1": 1},
                 head={"Head": 1}, hand={L + "Hand": 1}, foot={L + "Foot": 1})
    if q in table:
        return table[q]
    if q.startswith("spine_04_lat") or q == "clavicle_pec":
        return {"Chest": .75, L + "Arm": .25}
    if q.startswith("clavicle"):
        return {L + "Shoulder": 1}
    if q in ("upperarm_bck", "upperarm_fwd", "upperarm_in", "upperarm_out"):
        return half(L + "Shoulder", L + "ArmTwist")
    if q.startswith("upperarm_twist") and "_01" in q:
        return {L + "ArmTwist": 1}
    if q.startswith("upperarm"):
        return {L + "Arm": 1}
    if q.startswith("wrist"):
        return half(L + "Hand", L + "ForeTwist2")
    if q == "lowerarm_twist_02":
        return {L + "ForeTwist1": 1}
    if q == "lowerarm_twist_01":
        return {L + "ForeTwist2": 1}
    if q.startswith("lowerarm_"):
        return half(L + "Arm", L + "ForeArm")
    if q in ("thigh_bck", "thigh_fwd", "thigh_out", "thigh_in", "thigh_bck_lwr", "thigh_fwd_lwr"):
        return half("Hips", L + "UpLegTwist")
    if q.startswith("thigh_twist") and "_01" in q:
        return {L + "UpLegTwist": 1}
    if q.startswith("thigh"):
        return {L + "UpLeg": 1}
    if q.startswith("calf_knee"):
        return half(L + "UpLeg", L + "Leg")
    if q.startswith("calf"):
        return {L + "Leg": 1}
    if q.startswith("ankle"):
        return half(L + "Leg", L + "Foot")
    raise KeyError(n)


# ================================================================================================ a piece of the model
class Mesh:
    """Corners, triangles, UV per triangle corner, weights and the material of every triangle."""
    def __init__(self, V, T, U, W, mat, part=""):
        self.V, self.T, self.U = np.asarray(V, F).reshape(-1, 3), np.asarray(T, np.int64).reshape(-1, 3), np.asarray(U, F).reshape(-1, 3, 2)
        self.W = np.asarray(W, F) if W is not None else np.zeros((len(self.V), len(NAMES)))
        self.mat = np.full(len(self.T), MATS.index(mat)) if isinstance(mat, str) else np.asarray(mat)
        self.part = part

    def keep(self, face):
        T = self.T[face]
        used = np.unique(T)
        new = np.full(len(self.V), -1)
        new[used] = np.arange(len(used))
        return Mesh(self.V[used], new[T], self.U[face], self.W[used], self.mat[face], self.part)

    def normals(self):
        a, b, c = (self.V[self.T[:, i]] for i in range(3))
        n, N = np.cross(b - a, c - a), np.zeros_like(self.V)
        key = np.unique(np.round(self.V / 1e-5).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
        S = np.zeros((key.max() + 1, 3))
        for i in range(3):
            np.add.at(S, key[self.T[:, i]], n)
        return unit(S[key])

    def clip(self, f):
        """What lies where f > 0 (one number per corner); edges that cross are cut at 0."""
        T, U, mat = self.T, self.U, self.mat
        pos = f > 0
        k = pos[T].sum(1)
        out_T, out_U, out_m = [T[k == 3]], [U[k == 3]], [mat[k == 3]]
        V, W, cut = [self.V], [self.W], {}
        n = len(self.V)
        nv, nw = [], []

        def mid(a, b):
            nonlocal n
            key = (min(a, b), max(a, b))
            if key not in cut:
                t = f[a] / (f[a] - f[b])
                nv.append(self.V[a] + (self.V[b] - self.V[a]) * t)
                nw.append(self.W[a] + (self.W[b] - self.W[a]) * t)
                cut[key] = n
                n += 1
            return cut[key]
        tt, uu, mm = [], [], []
        for i in np.where((k == 1) | (k == 2))[0]:
            t, u = T[i], U[i]
            one = int(np.where(pos[t] == (k[i] == 1))[0][0])
            a, b, c = t[one], t[(one + 1) % 3], t[(one + 2) % 3]
            ua, ub, uc = u[one], u[(one + 1) % 3], u[(one + 2) % 3]
            tb, tc = f[a] / (f[a] - f[b]), f[a] / (f[a] - f[c])
            ab, ac, uab, uac = mid(a, b), mid(a, c), ua + (ub - ua) * tb, ua + (uc - ua) * tc
            if k[i] == 1:
                tt.append((a, ab, ac)), uu.append((ua, uab, uac)), mm.append(mat[i])
            else:
                tt += [(ab, b, c), (ab, c, ac)]
                uu += [(uab, ub, uc), (uab, uc, uac)]
                mm += [mat[i]] * 2
        if tt:
            out_T.append(np.array(tt)), out_U.append(np.array(uu)), out_m.append(np.array(mm))
            V.append(np.array(nv)), W.append(np.array(nw))
        m = Mesh(np.concatenate(V), np.concatenate(out_T), np.concatenate(out_U), np.concatenate(W), np.concatenate(out_m), self.part)
        return m.keep(np.ones(len(m.T), bool))


def join(ms):
    o, V, T, U, W, M = 0, [], [], [], [], []
    for m in ms:
        V.append(m.V), T.append(m.T + o), U.append(m.U), W.append(m.W), M.append(m.mat)
        o += len(m.V)
    return Mesh(*[np.concatenate(q) for q in (V, T, U, W, M)])


def grid(P, uv, W, mat, part, closed=False, flip=False):
    """P (rows, columns, 3) with uv (rows, columns, 2); closed: the last column is the first again (give it twice, it gets welded by the normals)."""
    r, c = P.shape[:2]
    i = np.arange(r * c).reshape(r, c)
    a, b, d, e = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel()
    T = np.concatenate([np.stack([a, d, b], 1), np.stack([b, d, e], 1)])
    if flip:
        T = T[:, ::-1]
    U = uv.reshape(-1, 2)[T]
    return Mesh(P.reshape(-1, 3), T, U, W.reshape(r * c, -1), mat, part)


# ================================================================================================ the body
def load():
    global NAMES, EYES, LM
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(G50, "Base", "Club_Dancer_Base.fbx"))
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    me, M = ob.data, np.array(ob.matrix_world, F)
    me.calc_loop_triangles()
    n = len(me.vertices)
    co = np.empty(n * 3)
    me.vertices.foreach_get("co", co)
    V = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    T, L = np.empty(len(me.loop_triangles) * 3, int), np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get("vertices", T)
    me.loop_triangles.foreach_get("loops", L)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers[0].data.foreach_get("uv", uv)
    U = uv.reshape(-1, 2)[L].reshape(-1, 3, 2)
    T = T.reshape(-1, 3)
    for sg in (1, -1):                                                                              # the beginning of a smile
        w = np.exp(-(np.linalg.norm((V - (sg * .0245, -.092, 1.5988)) / (.0115, .014, .0100), axis=1)) ** 2)
        V += w[:, None] * (sg * .0012, .0006, .0030)
        w = np.exp(-(np.linalg.norm((V - (sg * .042, -.085, 1.630)) / (.016, .018, .012), axis=1)) ** 2)
        V += w[:, None] * (sg * .0006, -.0014, .0012)
    J = {b.name: np.array(arm.matrix_world @ b.head_local, F) for b in arm.data.bones}
    # pieces of the head: the skin, two eyeballs, teeth and tongue (never seen: her mouth stays closed), lashes
    key = np.unique(np.round(V / 1e-5).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
    up = np.arange(key.max() + 1)

    def root(i):
        while up[i] != i:
            up[i] = up[up[i]]
            i = up[i]
        return i
    for a, b, c in key[T]:
        a = root(a)
        up[root(b)] = a
        up[root(c)] = a
    piece = np.array([root(i) for i in key])
    ids, count = np.unique(piece, return_counts=True)
    skin = ids[count.argmax()]
    kind = np.zeros(n, int)                                                                         # 0 skin, 1 eyeball, 2 lash, 9 away
    for i, c in zip(ids, count):
        if i == skin:
            continue
        v = V[piece == i]
        size = np.ptp(v, 0).max()
        ball = c > 250 and .020 < size < .032 and abs(np.abs(v.mean(0)[0]) - .030) < .008
        kind[piece == i] = 1 if ball else 2 if size < .014 and v.mean(0)[1] < -.06 else 9
    # wet layers in front of the eyes and inside the mouth touch the skin but are pieces of their own
    own = np.arange(n)

    def top(i):
        while own[i] != i:
            own[i] = own[own[i]]
            i = own[i]
        return i
    for a, b, c in T:
        a = top(a)
        own[top(b)] = a
        own[top(c)] = a
    own = np.array([top(i) for i in range(n)])
    i, c = np.unique(own, return_counts=True)
    kind[(kind == 0) & np.isin(own, i[c < 400])] = 9
    EYES = {}
    for s, sg in (("l", 1), ("r", -1)):
        v = V[(kind == 1) & (V[:, 0] * sg > 0)]
        EYES[s] = (v.min(0) + v.max(0)) / 2
    lm = np.array(json.load(open(os.path.join(G50, "Base", "Club_Dancer_Landmarks.json"))), F) / 100
    LM = np.stack([-lm[:, 0], -lm[:, 1], lm[:, 2]], 1)                                              # landmarks: x to her right in Unreal's preview
    B = None
    globals()["BODY"] = BVHTree.FromPolygons([Vector(p) for p in V], [tuple(int(q) for q in t) for t in T[(kind[T] == 0).all(1)]])
    ga = {g.index for g in ob.vertex_groups if any(q in g.name for q in ("arm", "hand", "wrist", "thumb", "index", "middle", "ring", "pinky"))}
    far_ = np.array([sum(g.weight for g in v.groups if g.group in ga) > .5 for v in me.vertices])
    globals()["TRUNK"] = BVHTree.FromPolygons([Vector(p) for p in V], [tuple(int(q) for q in t) for t in T[(kind[T] == 0).all(1) & ~far_[T].any(1)]])
    B = skeleton(J)
    NAMES = list(B)
    ix = {k: i for i, k in enumerate(NAMES)}
    W = np.zeros((n, len(NAMES)))
    share = [[(ix[k], f) for k, f in mh_bone(g.name).items()] for g in ob.vertex_groups]
    for v in me.vertices:
        for g in v.groups:
            for k, f in share[g.group]:
                W[v.index, k] += g.weight * f
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    # the upper lids close about the eyeball
    for (Ls, s, sg) in SIDES:
        d = V - EYES[s]
        up_ = np.degrees(np.arctan2(d[:, 2], -d[:, 1]))
        r = np.linalg.norm(d, axis=1)
        w = step(.0205, .0145, r) * step(1., 7., up_) * step(58, 34, up_) * (kind == 0) + (kind == 2) * (up_ > 0) * (np.abs(d[:, 0]) < .03)
        w = np.clip(w, 0, 1)
        W *= (1 - w)[:, None]
        W[:, ix[Ls + "Lid"]] += w
    head = U[:, :, 0].mean(1) < 1
    mat = np.where((kind[T[:, 0]] == 1), MATS.index("Eyes"), np.where(head, MATS.index("Head"), MATS.index("Body")))
    U = U - np.floor(U.mean(1, keepdims=True) * [1, 0])
    body = Mesh(V, T, U, W, mat, "body")
    for o in (ob, arm):
        bpy.data.objects.remove(o)
    return body, kind, B, J


def surf(o, d, far=.7):
    """From outside towards the axis: how far from it the body's surface is (nan: nothing there). o: point on the axis, d: outward."""
    h = globals().get("TRUNK", BODY).ray_cast(Vector(o + d * far), Vector(-d), far)
    return far - h[3] if h[0] else np.nan


AY = lambda z: np.interp(z, [.0, .60, .95, 1.10, 1.25, 1.40], [-.01, -.02, -.012, -.035, -.022, .0])       # the axis of the trunk
direc = lambda a: np.array([math.sin(a), -math.cos(a), 0.])


def girth(z, n=96):
    """Distance of the trunk's outline from its axis round the clock (0 = front, on to her left)."""
    r = np.array([surf(np.array([0, AY(z), z]), direc(2 * math.pi * i / n)) for i in range(n)])
    k = np.arange(n)
    ok = np.isfinite(r)
    return np.interp(k, k[ok], r[ok], period=n)


_G = {}


def rad(a, z):
    """girth() between its rows and columns."""
    zs = np.arange(.80, 1.46, .02)
    if "g" not in _G:
        _G["g"] = np.array([girth(q) for q in zs])
    g = _G["g"]
    a = np.asarray(a, F) % (2 * math.pi) / (2 * math.pi) * g.shape[1]
    u = np.clip((np.asarray(z, F) - zs[0]) / .02, 0, len(zs) - 1.001)
    i, j = np.floor(u).astype(int), np.floor(a).astype(int) % g.shape[1]
    fu, fa = u - i, a - np.floor(a)
    j1 = (j + 1) % g.shape[1]
    return (g[i, j] * (1 - fa) + g[i, j1] * fa) * (1 - fu) + (g[i + 1, j] * (1 - fa) + g[i + 1, j1] * fa) * fu


def taut(a, z):
    """rad() spanned like cloth: the convex outline."""
    if "h" not in _G:
        rad(0., 1.)
        n = _G["g"].shape[1]
        c = 2 * np.pi * np.arange(n) / n
        D_ = c[:, None] - c[None]                                                                    # outline = what the furthest tangents leave: support function and back
        out = []
        for g in _G["g"]:
            sup = (g[None] * np.cos(D_)).max(1)
            q = np.where(np.cos(D_) > .05, sup[None] / np.maximum(np.cos(D_), .05), 9).min(1)
            out.append(q)
        _G["h"] = np.array(out)
    keep = _G["g"]
    _G["g"] = _G["h"]
    out = rad(a, z)
    _G["g"] = keep
    return out


def skirt_r(a, t):
    """The skirt's radius: t 0 at the waist .. 1 at the hem, without folds: close over the hips, then flared."""
    a, t = np.broadcast_arrays(np.asarray(a, F), np.clip(np.asarray(t, F), 0, 1))
    z = TOP + (HEM - TOP) * t
    hip = np.maximum(taut(a, np.maximum(z, .94)), taut(a, .94) * step(1.04, .97, z)) + .009
    hem = .232 - .012 * np.cos(2 * a)
    e = step(.30, 1.25, t) * 1.12
    return hip * (1 - e) + np.maximum(hem, hip) * e


skirt_z = lambda t: TOP + (HEM - TOP) * t


def skirt_axis(a, z):
    t = (TOP - z) / (TOP - HEM)
    return np.array([0, AY(1.0) * (1 - t) - .012 * t, z]) + direc(a) * float(skirt_r(a, t))


# ================================================================================================ the hair
HC = np.array([0., .008, 1.665])                                                                    # middle of the skull


def scalp(P, lift):
    """Pushes points out until they lie at least lift over head, neck and shoulders."""
    out = P.copy()
    for i, p in enumerate(P):
        h = BODY.find_nearest(Vector(p))
        if h[0] is None:
            continue
        d = (Vector(p) - h[0]).dot(h[1])
        l = lift if np.isscalar(lift) else lift[i]
        if d < l:
            out[i] = np.array(h[0] + h[1] * l)
    return out


def hair_axis(i):
    a = math.radians(HAIRA[i])
    front = abs(HAIRA[i]) < 90
    x, y = direc(a)[:2]
    if front:
        return [np.array(p, F) for p in ((x * .088, -.030, 1.600), (x * .108, -.070, 1.480), (x * .108, -.128, 1.370), (x * .104, -.150, 1.270), (x * .098, -.148, 1.180))]
    return [np.array(p, F) for p in ((x * .070, .008 + y * .092, 1.600), (x * .115, .010 + y * .118, 1.480), (x * .135, .010 + y * .128, 1.360), (x * .130, .004 + y * .122, 1.235), (x * .115, y * .112, 1.110))]


def spline(P, n):
    """n points along a smooth curve through P, evenly spaced."""
    P = np.asarray(P, F)
    Q = np.concatenate([[2 * P[0] - P[1]], P, [2 * P[-1] - P[-2]]])
    t = np.linspace(0, 1, 13)[:-1, None]
    C = np.concatenate([.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(Q, Q[1:], Q[2:], Q[3:])] + [P[-1:]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))])
    u = np.linspace(0, s[-1], n)
    return np.stack([np.interp(u, s, C[:, k]) for k in range(3)], 1)


def hair_w(P):
    ix = {k: i for i, k in enumerate(NAMES)}
    W = np.zeros((len(P), len(NAMES)))
    A5 = np.array([hair_axis(i) for i in range(NHAIR)])                                            # (5, 5, 3)
    for n, p in enumerate(P):
        d = np.array([min(np.linalg.norm(p - (q[k] + (q[k + 1] - q[k]) * np.clip((p - q[k]) @ (q[k + 1] - q[k]) / ((q[k + 1] - q[k]) ** 2).sum(), 0, 1))) for k in range(SEG)) for q in A5])
        w = 1 / (d + .012) ** 3
        w[w < np.sort(w)[-2]] = 0
        w /= w.sum()
        free = float(step(1.615, 1.545, p[2]))
        W[n, ix["Head"]] += 1 - free
        for i in np.nonzero(w)[0]:
            z = A5[i][:, 2]
            k = np.clip(np.interp(-p[2], -(z[:-1] + z[1:]) / 2, np.arange(SEG)), 0, SEG - 1.0001)
            a, f = int(k), k - int(k)
            W[n, ix["Hair%d_%d" % (i, a + 1)]] += free * w[i] * (1 - f)
            W[n, ix["Hair%d_%d" % (i, min(a + 2, SEG))]] += free * w[i] * f
    return W


def lock(path, width, thick, turn, tile, seed, ring=6):
    """A lens-shaped strand along path (n, 3); turn (n, 3): where its broad side looks."""
    n = len(path)
    t = np.linspace(0, 1, n)
    tan = unit(np.gradient(path, axis=0))
    out = unit(turn - (turn * tan).sum(1, keepdims=True) * tan)
    side = np.cross(tan, out)
    prof = np.interp(t, [0, .10, .60, .82, 1], [.55, 1, 1.0, .66, .04])
    rows, uvs = [], []
    ang = np.linspace(0, 2 * np.pi, ring + 1)
    for c in ang:
        w, h = math.cos(c), math.sin(c)
        rows.append(path + side * (w * width * prof)[:, None] + out * (h * thick * (np.maximum(prof, .3) if h > 0 else prof))[:, None])
        u = (1 - w) / 2                                                                             # both sides show the same strip
        uvs.append(np.stack([(tile + .04 + .92 * u) / 4 * np.ones(n), 1 - (.02 + .96 * t)], 1))
    P, uv = np.stack(rows, 1), np.stack(uvs, 1)
    return P, uv


def hair():
    """A shell over the skull and three layers of long waved strands, parted a little to her left."""
    ms = []
    PART = .016
    ztop = lambda y: 1.775 - 0.
    # shell: runs from the parting down both sides
    for sg in (1, -1):
        rows = []
        for y0 in np.linspace(-.080, .155, 28):
            a = np.linspace(0, 1, 16)
            q = np.stack([PART + sg * a * .16, y0 * (1 - .25 * a) + .035 * a ** 2, 1.80 - .30 * a ** 1.35], 1)
            q = HC + unit(q - HC) * .16
            hit = np.array([(lambda h: np.array(h[0]) if h[0] else p)(BODY.ray_cast(Vector(p), Vector(unit(HC - p)), .3)) for p in q])
            rows.append(hit + unit(hit - HC) * .0045)
        P = np.stack(rows)
        a, b = np.meshgrid(np.linspace(0, 1, 16), np.linspace(0, 3, 28))
        uv = np.stack([(b * .98 % 4) / 4, 1 - .6 * a], -1)
        ms.append(grid(P, uv, hair_w(P.reshape(-1, 3)), "Hair", "shell", flip=sg < 0))
    # strands
    count = 0
    for layer, (num, lift, wide, wav) in enumerate(((24, .006, .0230, 1.), (24, .014, .0205, 1.25), (20, .023, .0165, 1.5))):
        for sg in (1, -1):
            for i in range(num):
                u = (i + .5 + rng.uniform(-.3, .3)) / num                                            # 0 at the forehead, 1 at the crown
                y0 = -.083 + .150 * u ** 1.0
                x0 = PART - sg * .0035
                top = np.array(BODY.ray_cast(Vector((x0, y0, 1.95)), Vector((0, 0, -1)))[0] or (x0, y0, 1.76))
                fr = u < (.17, .20, .24)[layer]                                                      # the first ones fall in front of the shoulder
                th = math.radians(np.interp(u, [0, .24, .6, 1], [66, 104, 146, 176]))
                e = direc(th * sg)
                back = (1 - math.cos(th)) / 2
                ear = np.array([sg * (.088 if not fr else .080) * abs(math.sin(max(th, .9))) if th < 2.6 else e[0] * .10, .006 + (-.046 if fr else 0) + (e[1] * .100 if not fr else 0), 1.665])
                neck_ = np.array([e[0] * .100 if not fr else sg * .092, (-.050 if fr else .014 + e[1] * .112), 1.560])
                end_z = (1.165 if fr else 1.075) + rng.uniform(-.035, .055) + .02 * layer
                sh = np.array([e[0] * .122 if not fr else sg * (.112 + .02 * rng.uniform(-1, 1)), (-.108 if fr else max(.075, .012 + e[1] * .138)), 1.420])
                mid = np.array([e[0] * .138 if not fr else sg * (.104 + .025 * rng.uniform(-1, 1)), (-.150 if fr else max(.070, .006 + e[1] * .132)), 1.280])
                end = np.array([e[0] * .120 if not fr else sg * (.088 + .03 * rng.uniform(-1, 1)), (-.150 if fr else max(.060, .002 + e[1] * .120)), end_z])
                hi = np.array([sg * np.interp(u, [0, .5, .8, 1], [.055, .062, .046, .013]) + PART * (1 - u), y0 * .9 + .012 + max(0, u - .5) * .060, 1.750 - .050 * max(0, u - .5)])
                n = 24
                path = spline([top, hi, ear, neck_, sh, mid, end], n)
                t = np.linspace(0, 1, n)
                out = unit(path - np.stack([np.zeros(n), np.full(n, .012), np.maximum(path[:, 2] - .02, 1.0) * 0 + np.minimum(path[:, 2], 1.665)], 1))
                sd = unit(np.cross(unit(np.gradient(path, axis=0)), out))
                ph = rng.uniform(0, 6.28) * .35 + th * 1.4
                amp = wav * .0200 * step(.24, .58, t)
                l = lift * np.interp(t, [0, .12, 1], [.55, 1, 1.25])
                path = scalp(path, l)
                for _ in range(3):                                                                   # no corners where it was pushed out
                    path[1:-1] = path[1:-1] * .5 + (path[:-2] + path[2:]) * .25
                path = path + sd * (amp * np.sin(t * 15.5 + ph))[:, None] + out * (amp * .75 * np.sin(t * 15.5 + ph + 1.4))[:, None]
                path = scalp(path, l * .65)
                w = wide * rng.uniform(.8, 1.2)
                P, uv = lock(path, w, w * .34, out, rng.integers(4), count)
                ms.append(grid(P, uv, hair_w(P.reshape(-1, 3)), "Hair", "lock"))
                count += 1
    print("[G273] hair: %d strands" % count, flush=True)
    return ms


# ================================================================================================ the costume; the outfit's sheet: u right, v up
SHEET = dict(bodice=(.00, .62, .50, .38), belt=(.50, .80, .50, .20), skirt=(.00, .00, 1.0, .36), boot=(.00, .37, .62, .20), sole=(.64, .37, .30, .06), gold=(.52, .58, .20, .20), coin=(.74, .58, .20, .20), gem=(.95, .58, .04, .08), slip=(.64, .45, .30, .11))


def put(uv, name):
    x, y, w, h = SHEET[name]
    return np.stack([x + np.clip(uv[..., 0], 0, 1) * w, y + np.clip(uv[..., 1], 0, 1) * h], -1)


def near_w(P, skin, kd):
    """Weights of the skin next to each point."""
    W = np.zeros((len(P), len(NAMES)))
    for i, p in enumerate(P):
        q = kd.find_n(Vector(p), 4)
        w = np.array([1 / (d + .002) for _, _, d in q])
        W[i] = (skin.W[[j for _, j, _ in q]] * (w / w.sum())[:, None]).sum(0)
    return W


def edge_top(a):
    """Upper edge of the halter top. A V in front, a band across the back."""
    a = np.abs((np.degrees(a) + 180) % 360 - 180)
    return np.interp(a, [0, 12, 26, 36, 62, 92, 125, 180], [1.322, 1.348, 1.378, 1.384, 1.346, 1.290, 1.262, 1.256])


def bodice(skin, kd):
    """The halter top, woven round the trunk: spans the hollows. Its straps meet behind the neck."""
    ms = []
    n, r = 96, 18
    a = np.linspace(0, 2 * np.pi, n + 1)
    zb = np.full(n + 1, 1.194)
    t = np.linspace(0, 1, r)
    Z = zb[None] + (edge_top(a) - zb)[None] * t[:, None]
    R = np.array([rad(a, z) for z in Z])
    k = np.exp(-.5 * (np.arange(-7, 8) / 2.6) ** 2)
    k /= k.sum()
    soft = np.stack([np.convolve(np.concatenate([q[:-1], q[:-1], q[:-1]]), k, "same")[n:2 * n + 1] for q in R])       # taut from side to side
    R = np.maximum(R, soft) + .0050
    P = np.stack([np.sin(a) * R, AY(Z) - np.cos(a) * R, Z], -1)
    P[:, -1] = P[:, 0]
    uv = np.stack(np.broadcast_arrays(a[None] / (2 * np.pi), t[:, None]), -1)
    rim = lambda i, d: P[i] + np.stack([-np.sin(a) * d, np.cos(a) * d, 0 * a], 1)
    P = np.concatenate([[rim(0, .010)], P, [rim(-1, .010)]])                                         # turned in at both edges
    uv = np.concatenate([uv[:1], uv, uv[-1:]])
    ms.append(grid(P, put(uv, "bodice"), near_w(P.reshape(-1, 3), skin, kd), "Outfit", "bodice", flip=True))
    for sg in (1, -1):
        way = spline([(sg * .072, -.130, 1.378), (sg * .070, -.080, 1.425), (sg * .064, -.030, 1.468), (sg * .056, .030, 1.490), (sg * .030, .068, 1.488), (0, .078, 1.484)], 26)
        path = []
        for q in way:                                                                                # up beside the neck, on the skin
            h = BODY.find_nearest(Vector(q))
            path.append(np.array(h[0]) + np.array(h[1]) * .0045)
        path = spline(path, 20)
        tan = unit(np.gradient(path, axis=0))
        nor = np.array([np.array(BODY.find_nearest(Vector(p))[1]) for p in path])
        side = unit(np.cross(tan, nor)) * sg
        w = np.interp(np.linspace(0, 1, 20), [0, .35, 1], [.0240, .0150, .0100])[:, None]
        cols = [path - side * w - nor * .004, path - side * w, path, path + side * w, path + side * w - nor * .004]
        P = np.stack(cols, 1)
        uv = np.stack(np.meshgrid(np.linspace(0, 1, 5), np.linspace(0, 1, 20)), -1) * [.030, 1] + [.47, 0]
        ms.append(grid(P, put(np.stack([uv[..., 1], .80 + .15 * (uv[..., 0] - .47) / .03], -1), "belt"), near_w(P.reshape(-1, 3), skin, kd), "Outfit", "strap", flip=sg < 0))
    return ms


def disc(at, out, r, half=.0010, n=9, tile="coin"):
    """A coin: at its middle, out where its face looks."""
    out = unit(np.asarray(out, F))
    x = unit(np.cross([0, 0, 1.] if abs(out[2]) < .9 else [1., 0, 0], out))
    y = np.cross(out, x)
    c = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.cos(c)[:, None] * x + np.sin(c)[:, None] * y
    V = np.concatenate([[at + out * half * 1.2], at + ring * r + out * half, at + ring * r - out * half])
    uvr = .5 + .49 * np.stack([np.cos(c), np.sin(c)], 1)
    uv = np.concatenate([[[.5, .5]], uvr, .5 + (uvr - .5) * .93])
    T = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        T += [(1 + i, 1 + n + i, 1 + j), (1 + j, 1 + n + i, 1 + n + j)]
    T = np.array(T)
    return V, T, put(uv, tile)[T]


def coins(at, out, r, W, part):
    V, T, U, WW, o = [], [], [], [], 0
    for p, d, q, w in zip(at, out, r, W):
        v, t, u = disc(np.asarray(p, F), d, q)
        V.append(v), T.append(t + o), U.append(u), WW.append(np.tile(w, (len(v), 1)))
        o += len(v)
    return Mesh(np.concatenate(V), np.concatenate(T), np.concatenate(U), np.concatenate(WW), "Outfit", part)


def tube(path, r, W, part="gold", n=6, closed=False, tile="gold", sq=1.):
    path = np.asarray(path, F)
    if closed:
        path = np.concatenate([path, path[:1]])
    tan = unit(np.gradient(path, axis=0))
    if closed:
        tan[0] = tan[-1] = unit((path[1] - path[-2])[None])[0]
    up = np.tile([.03, .02, 1.], (len(path), 1))
    if abs(tan[:, 2]).max() > .9:
        up = np.tile([.02, 1., .03], (len(path), 1))
    s = unit(np.cross(tan, up))
    u = np.cross(s, tan)
    c = np.linspace(0, 2 * np.pi, n + 1)
    r = np.broadcast_to(np.asarray(r, F), (len(path),))
    P = np.stack([path + (s * math.cos(q) + u * math.sin(q) * sq) * r[:, None] for q in c], 1)
    uv = np.stack(np.meshgrid(np.linspace(0, 1, n + 1), np.linspace(0, 1, len(path))), -1)
    W = np.broadcast_to(np.asarray(W, F)[:, None] if np.ndim(W) == 2 else np.asarray(W, F), (len(path), n + 1, len(NAMES))) if np.ndim(W) < 3 else W
    return grid(P, put(uv, tile), W.copy(), "Outfit", part, flip=True)


def belt_edge(a):
    """Lower edge of the coin belt: a point in front, high on the hips' sides."""
    d = np.abs((np.degrees(a) + 180) % 360 - 180)
    return np.interp(d, [0, 45, 90, 135, 180], [.928, .958, .975, .955, .925])


def skirt_w(a, z):
    """Hips at the belt, then the two chains next to it."""
    ix = {k: i for i, k in enumerate(NAMES)}
    a, z = np.broadcast_arrays(np.asarray(a, F), np.asarray(z, F))
    W = np.zeros(a.shape + (len(NAMES),))
    u = (a % (2 * np.pi)) / (2 * np.pi) * NSK
    i0 = np.floor(u).astype(int) % NSK
    fa = step(0, 1, u - np.floor(u))
    mids = [(p + q) / 2 for p, q in zip(SKZ, SKZ[1:])]
    k = np.clip(np.interp(-z, [-m for m in mids], range(SEG)), 0, SEG - 1.0001)
    k0 = np.floor(k).astype(int)
    fk = k - k0
    hold = step(.90, .985, z)
    for idx in np.ndindex(a.shape):
        for i, wi in ((i0[idx], 1 - fa[idx]), ((i0[idx] + 1) % NSK, fa[idx])):
            for q, wq in ((k0[idx], 1 - fk[idx]), (k0[idx] + 1, fk[idx])):
                W[idx + (ix["Skirt%02d_%d" % (i, q + 1)],)] += wi * wq * (1 - hold[idx])
        W[idx + (ix["Hips"],)] += hold[idx]
    return W


def skirt():
    """A full skirt that stays close at the hips and opens in deep pleats."""
    n, r = 168, 18
    a = np.linspace(0, 2 * np.pi, n + 1)
    t = np.linspace(0, 1, r) ** .9
    A_, T_ = np.meshgrid(a, t)
    fold = np.cos(14 * a + .5 * np.sin(3 * a + 1))
    amp = .0165 * step(.30, 1.0, T_)
    R = skirt_r(A_, T_) + fold[None] * amp + amp * .4
    Z = skirt_z(T_) + .005 * np.cos(14 * A_) * T_ ** 4
    P = np.stack([np.sin(A_) * R, AY(np.maximum(Z, .95)) * (1 - T_) + AY(1.0) * 0 - .012 * T_ - np.cos(A_) * R, Z], -1)
    P[:, -1] = P[:, 0]
    uv = put(np.stack([A_ / (2 * np.pi), 1 - T_], -1), "skirt")
    W = skirt_w(A_, Z)
    return [grid(P, uv, W, "Outfit", "skirt")]


def hull(q):
    """Convex outline of points in the plane, against the clock."""
    q = sorted(set(map(tuple, np.round(q, 6))))
    def half(ps):
        o = []
        for p in ps:
            while len(o) > 1 and (o[-1][0] - o[-2][0]) * (p[1] - o[-2][1]) - (o[-1][1] - o[-2][1]) * (p[0] - o[-2][0]) <= 0:
                o.pop()
            o.append(p)
        return o[:-1]
    return np.array(half(q) + half(q[::-1]))


def outline(V, T, z, c, n):
    """The convex outline at height z as distances from c round the clock (0 = front, on to +x)."""
    d = V[:, 2] - z
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    e = e[(d[e[:, 0]] > 0) != (d[e[:, 1]] > 0)]
    f = d[e[:, 0]] / (d[e[:, 0]] - d[e[:, 1]])
    h = hull((V[e[:, 0]] + (V[e[:, 1]] - V[e[:, 0]]) * f[:, None])[:, :2])
    out = np.zeros(n)
    for i in range(n):
        u = direc(2 * np.pi * i / n)[:2]
        for p, q in zip(h, np.roll(h, -1, 0)):
            m = np.array([u, p - q]).T
            if abs(np.linalg.det(m)) > 1e-12:
                k, w = np.linalg.solve(m, p - c)
                if k > 0 and -1e-6 <= w <= 1 + 1e-6:
                    out[i] = max(out[i], k)
    return out


def shoe_top(a, z=0):
    """Upper edge of the shoe round the clock: low over the toes, lowest at the sides, a cup at the heel."""
    d = np.abs((np.degrees(a) + 180) % 360 - 180)
    return np.interp(d, [0, 14, 30, 60, 110, 150, 180], [.0500, .0480, .0400, .0330, .0400, .0560, .0600])


def shoe_mid(ank, z=None):
    return ank[:2] + (0, -.035)


def shoes(skin, kd, B):
    """Pumps: level outlines of the foot, a little wider, up to the edge; a thin sole, thicker under the toes. Still flat: stand() bends them with the foot."""
    ms = []
    n, r = 44, 13
    a = np.linspace(0, 2 * np.pi, n + 1)
    for Ls, s, sg in SIDES:
        side = (skin.V[:, 0] * sg > 0) & (skin.V[:, 2] < .50)
        T = skin.T[side[skin.T].all(1)]
        ball, c = B[Ls + "ToeBase"][1], shoe_mid(B[Ls + "Leg"][2])
        zs = np.linspace(.004, .066, 22)
        R = np.array([outline(skin.V, T, z, c, n) for z in zs])
        for _ in range(3):
            R = R * .5 + (np.roll(R, 1, 1) + np.roll(R, -1, 1)) * .25
            R[1:-1] = np.maximum(R[1:-1], (R[:-2] + R[2:]) / 2)
        R = np.concatenate([R, R[:, :1]], 1) + .0050
        top = shoe_top(a)
        t = np.linspace(0, 1, r)
        Z = .004 + (top - .004)[None] * t[:, None]
        Q = np.stack([np.interp(Z[:, i], zs, R[:, i]) for i in range(n + 1)], 1)
        ring = lambda q, z: np.stack([c[0] + np.sin(a) * q, c[1] - np.cos(a) * q, 0 * a + z], 1)
        up_ = np.stack([ring(q, z) for q, z in zip(Q, Z)])                                           # an even edge, then off the skin again
        for _ in range(3):
            k = step(.35, .8, t)[:, None, None]
            m_ = up_[:, :-1]
            for _ in range(3):
                m_ = m_ * (1 - .66 * k) + (np.roll(m_, 1, 1) + np.roll(m_, -1, 1)) * .33 * k
            up_ = np.concatenate([m_, m_[:, :1]], 1)
            up_[1:] = scalp(up_[1:].reshape(-1, 3), .0045).reshape(up_[1:].shape)
        Z, Q = up_[..., 2], np.concatenate([Q[:1], np.linalg.norm(up_[1:, :, :2] - c, axis=2)])
        P = np.stack([up_[0]] + list(up_[1:]) + [up_[-1] + (ring(Q[-1] - .0035, 0.) - ring(Q[-1], 0.)) + (0, 0, .0008), up_[-1] + (ring(Q[-1] - .0060, 0.) - ring(Q[-1], 0.)) - (0, 0, .006)])
        v = np.append(t, [1, 1])
        hinge = lambda P: step(ball[1] + .030, ball[1] - .030, P[..., 1])

        def weights(P):
            toe, W = hinge(P), np.zeros(P.shape[:2] + (len(NAMES),))
            W[..., NAMES.index(Ls + "Foot")], W[..., NAMES.index(Ls + "ToeBase")] = 1 - toe, toe
            return W
        uv = np.stack(np.broadcast_arrays(a[None] / (2 * np.pi), v[:, None]), -1)
        ms.append(grid(P, put(uv, "boot"), weights(P), "Outfit", "shoe", flip=True))
        q = Q[0] + (Q[:4].max(0) - Q[0]) * step(.75, .95, np.cos(a))                                 # wider only under the toes
        rows = []
        for down, wide in ((-.006, .0006), (-.005, .0030), (.15, .0034), (.85, .0030), (1., .0012), (1., -.022)):
            P_ = ring(q + wide, 0.)
            deep = .0040 + (PLAT - .0040) * hinge(P_)
            P_[:, 2] = -deep * down if down > 0 else -down
            rows.append(P_)
        P = np.stack(rows + [(rows[-1] + rows[-1][::-1]) / 2])                                       # closed along its middle line
        uv = np.stack(np.broadcast_arrays(a[None] / (2 * np.pi), np.array([1, .95, .85, .15, .08, .04, 0])[:, None]), -1)
        ms.append(grid(P, put(uv, "sole"), weights(P), "Outfit", "sole", flip=True))
    return ms


def stand(V, W, B):
    """Up on the heels: the feet turn about their balls until the ankles lie SOLE higher, the toes stay level; the body only rises. -> corners, skeleton, heels, places of ball and heel seen from the ankle."""
    out, B, heels, spots = V + (0, 0, SOLE), dict(B), [], []
    for Ls, s, sg in SIDES:
        ank, ball = B[Ls + "Foot"][1], B[Ls + "ToeBase"][1]
        d = ank - ball
        L, up_ = math.hypot(d[1], d[2]), d[2] + SOLE - PLAT
        ang = math.asin(min(up_ / L, .98)) - math.atan2(d[2], d[1])
        R = np.array([[1, 0, 0], [0, math.cos(ang), -math.sin(ang)], [0, math.sin(ang), math.cos(ang)]])
        dy = (R @ d + ball - ank)[1]
        foot = lambda P: (P - ball) @ R.T + ball + (0, -dy, PLAT)
        toe = lambda P: P + (0, -dy, PLAT)
        for n, f in ((Ls + "Foot", foot), (Ls + "ToeBase", toe)):
            out += W[:, NAMES.index(n)][:, None] * (f(V) - V - (0, 0, SOLE))
        B[Ls + "Leg"] = (B[Ls + "Leg"][0], B[Ls + "Leg"][1] + (0, 0, SOLE), ank + (0, 0, SOLE))
        # the heel itself: from the seat under her heel bone down to the floor
        n = 16
        a = np.linspace(0, 2 * np.pi, n + 1)
        seat = lambda x, y, z=-.0040: foot(np.array([ank + (x, y, 0)]) * (1, 1, 0) + (0, 0, z))[0]
        c0 = seat(0, .026)
        rows = [np.array([seat(math.sin(q) * .0245, .022 - math.cos(q) * .0265, -.0010) for q in a]), np.array([seat(math.sin(q) * .0240, .022 - math.cos(q) * .0260, -.0060) for q in a])]
        tip = c0 * (1, 1, 0) + (0, .004, 0)
        for t, w, l in ((.22, .0175, .0190), (.42, .0110, .0125), (.62, .0082, .0092), (.82, .0070, .0078), (1., .0074, .0082)):
            c = c0 + (tip - c0) * t + (0, .006 * math.sin(math.pi * min(t * 1.3, 1)), 0)
            rows.append(np.array([c + (math.sin(q) * w, -math.cos(q) * l, 0) for q in a]))
        rows.append(np.tile(tip, (n + 1, 1)))
        P = np.stack(rows)
        uv = np.stack(np.meshgrid(np.linspace(.05, .95, n + 1), np.linspace(.95, .05, len(P))), -1)
        w_ = np.zeros(P.shape[:2] + (len(NAMES),))
        w_[..., NAMES.index(Ls + "Foot")] = 1
        heels.append(grid(P, put(uv, "gold"), w_, "Outfit", "heel"))
        spots.append((float(toe(ball)[1] - ank[1]), float(tip[1] - ank[1]), math.degrees(ang)))
        b2 = toe(ball)
        B[Ls + "Foot"], B[Ls + "ToeBase"] = (B[Ls + "Foot"][0], ank + (0, 0, SOLE), b2), (B[Ls + "ToeBase"][0], b2, b2 + (0, -.07, 0))
    done_ = {q + k for q in ("Left", "Right") for k in ("Leg", "Foot", "ToeBase")}
    B = {k: q if k in done_ else (q[0], q[1] + (0, 0, SOLE), q[2] + (0, 0, SOLE)) for k, q in B.items()}
    return out, B, heels, np.mean(spots, 0)


def on_trunk(a, z, lift):
    r = rad(a, z) + lift
    return np.stack([np.sin(a) * r, AY(z) - np.cos(a) * r, z], -1)


def costume(body, B):
    from mathutils.kdtree import KDTree
    skin = body
    kd = KDTree(len(skin.V))
    for i, v in enumerate(skin.V):
        kd.insert(Vector(v), i)
    kd.balance()
    ix = {k: i for i, k in enumerate(NAMES)}
    one = lambda n: np.eye(len(NAMES))[ix[n]]
    nw = lambda P: near_w(np.asarray(P, F).reshape(-1, 3), skin, kd)
    ms = bodice(skin, kd) + skirt() + shoes(skin, kd, B)
    # waistband
    n = 96
    a = np.linspace(0, 2 * np.pi, n + 1)
    zt = np.array([1.036, 1.040, 1.058, 1.076, 1.084, 1.085, 1.080])
    lift = np.array([.004, .0145, .0155, .0145, .0120, .0070, -.004])
    P = np.stack([on_trunk(a, np.full(n + 1, z), l) for z, l in zip(zt, lift)])
    P[:, -1] = P[:, 0]
    uv = np.stack(np.broadcast_arrays(a[None] / (2 * np.pi), np.linspace(0, 1, 7)[:, None] * .72), -1)
    ms.append(grid(P, put(uv, "belt"), nw(P).reshape(P.shape[:2] + (-1,)), "Outfit", "belt", flip=True))
    # a fine chain, hoops, bracelets
    nk = []
    for q in np.linspace(0, 2 * np.pi, 48, endpoint=False):
        d = direc(q)
        c_ = math.cos(q)
        p_ = np.array([.082 * math.sin(q), .012 - (.112 if c_ > 0 else .062) * c_, 1.470 - .040 * c_ - .020 * float(bell(math.degrees((q + np.pi) % (2 * np.pi) - np.pi), 0, 40))])
        h = BODY.find_nearest(Vector(p_))
        nk.append(np.array(h[0]) + np.array(h[1]) * .0024)
    ms.append(tube(nk, .0019, nw(nk + nk[:1]), "necklace", closed=True))
    for Ls, s, sg in SIDES:
        ear = body.V[(np.abs(body.V[:, 0]) > .060) & (body.V[:, 0] * sg > 0) & (body.V[:, 2] > 1.60) & (body.V[:, 2] < 1.70)]
        lobe = ear[(ear[:, 2] < ear[:, 2].min() + .30 * np.ptp(ear[:, 2])) & (np.abs(ear[:, 0]) > np.quantile(np.abs(ear[:, 0]), .55))].mean(0) if len(ear) else np.array([sg * .070, .012, 1.625])
        k = np.linspace(0, 2 * np.pi, 20, endpoint=False)
        c0 = lobe + (sg * .006, -.004, -.036)
        ms.append(tube(c0 + np.stack([0 * k, np.sin(k) * .026, np.cos(k) * .029], 1), .0021, np.tile(one("Head"), (21, 1)), "earring", closed=True))

        def bangle(p, q, f, rr, wt, part, n_=22, lift_=.0022, sq=1., stiff=.65):
            """A ring round the limb p-q at f of the way."""
            o = p + (q - p) * f
            ax = unit((q - p)[None])[0]
            x = unit(np.cross(ax, [0, 1, .1])[None])[0]
            y = np.cross(ax, x)
            ps = []
            for k_ in np.linspace(0, 2 * np.pi, n_, endpoint=False):
                d = x * math.cos(k_) + y * math.sin(k_)
                h = BODY.ray_cast(Vector(o), Vector(d), .12)
                ps.append(o + d * ((h[3] if h[0] else .03) + lift_ + rr * .6))
            ps = np.array(ps)
            rad_ = np.linalg.norm(ps - o, axis=1)
            ps = o + (ps - o) * (((1 - stiff) * rad_ + stiff * rad_.max()) / rad_)[:, None]                    # nearly round: it is a stiff ring
            return tube(ps, rr, np.tile(wt, (n_ + 1, 1)), part, closed=True, n=6, sq=sq)
        g = lambda n_: B[Ls + n_][1]
        for f, rr in ((.895, .0045), (.850, .0032)) if s == "l" else ((.890, .0060),):
            ms.append(bangle(g("ForeArm"), g("Hand"), f, rr, one(Ls + "ForeTwist2"), "bangle"))
        ms.append(bangle(g("Leg"), g("Foot"), .905, .0022, one(Ls + "Leg"), "ankle strap", lift_=.0008, sq=2.4, stiff=.0))
    return ms


# ================================================================================================ all of it
def decimate(m, ratio, keep=None):
    """Blender's collapse with UV borders and weights kept."""
    ob = to_object("d", m, None)
    if ratio < 1:
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio, mod.use_collapse_triangulate = ratio, True
        if keep is not None:
            g = ob.vertex_groups.new(name="_keep")
            for i, w in enumerate(keep):
                g.add([i], float(w), "REPLACE")
            mod.vertex_group, mod.vertex_group_factor, mod.invert_vertex_group = "_keep", 1000., INV
        with bpy.context.temp_override(object=ob, active_object=ob):
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier="d")
    out = from_object(ob)
    bpy.data.objects.remove(ob)
    return out


def to_object(name, m, arm):
    me = bpy.data.meshes.new(name)
    key, first, inv = np.unique(np.round(m.V / 2e-6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    T = inv[m.T]
    ok = (T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])
    T, U, mat = T[ok], m.U[ok], m.mat[ok]
    me.from_pydata(m.V[first].tolist(), [], T.tolist())
    for k in MATS:
        me.materials.append(bpy.data.materials.get("MI_Club_Dancer_" + k) or bpy.data.materials.new("MI_Club_Dancer_" + k))
    if len(me.polygons) != len(T):
        raise RuntimeError("faces lost")
    me.polygons.foreach_set("material_index", mat.astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", U.astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    W = m.W[first]
    big = np.sort(W, 1)[:, -8:-7] if W.shape[1] > 8 else 0
    W = np.where((W >= big) & (W > .004), W, 0)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for i, n in enumerate(NAMES):
        g = ob.vertex_groups.new(name=n)
        for v in np.nonzero(W[:, i])[0]:
            g.add([int(v)], float(W[v, i]), "REPLACE")
    if arm:
        ob.parent = arm
        ob.modifiers.new("Armature", "ARMATURE").object = arm
    return ob


def from_object(ob):
    me = ob.data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    V, T, L, mt = np.empty(len(me.vertices) * 3), np.empty(n * 3, int), np.empty(n * 3, int), np.empty(n, int)
    me.vertices.foreach_get("co", V)
    me.loop_triangles.foreach_get("vertices", T), me.loop_triangles.foreach_get("loops", L), me.loop_triangles.foreach_get("material_index", mt)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers[0].data.foreach_get("uv", uv)
    W = np.zeros((len(me.vertices), len(NAMES)))
    ix = {g.index: NAMES.index(g.name) for g in ob.vertex_groups if g.name in NAMES}
    for v in me.vertices:
        for g in v.groups:
            if g.group in ix:
                W[v.index, ix[g.group]] = g.weight
    return Mesh(V, T.reshape(-1, 3), uv.reshape(-1, 2)[L].reshape(-1, 3, 2), W, mt)


def armature(B):
    ad = bpy.data.armatures.new("SK_Club_Dancer")
    arm = bpy.data.objects.new("Armature", ad)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (p, h, t) in B.items():
        e = ad.edit_bones.new(n)
        e.head, e.tail = h, t
        e.align_roll(Vector((0, -1, 0)) if abs((t - h)[1]) < .8 * np.linalg.norm(t - h) else Vector((0, 0, 1)))
        if p:
            e.parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def build():
    body, kind, B, J = load()
    fk = kind[body.T].max(1)
    lashes = body.keep(fk == 2)
    e_ = np.where(lashes.V[:, :1] > 0, EYES["l"], EYES["r"])                                         # the upper ones only
    lashes = lashes.keep(((lashes.V - e_)[lashes.T][:, :, 2].mean(1) > .0005))
    lashes.mat[:] = MATS.index("Eyes")
    lashes.U = np.tile(np.array([[.96, .04], [.98, .04], [.97, .06]]), (len(lashes.T), 1, 1))       # one dark spot of the eyes' sheet
    eyes = body.keep(fk == 1)
    c = eyes.V[eyes.T]                                                                               # looked at from the front: the iris in the middle of its half
    side = c[:, :, 0].mean(1) > 0
    E_ = np.where(side[:, None], EYES["l"], EYES["r"])
    d = c - E_[:, None]
    eyes.U = np.stack([np.where(side[:, None], .25, .70) + d[:, :, 0] / .0135 * .20 * np.where(d[:, :, 1] > 0, .98, 1), .5 + d[:, :, 2] / .0135 * .20], -1)
    eyes = eyes.keep(d[:, :, 1].min(1) < .002)                                                      # its back is never seen
    skin = body.keep(fk == 0)
    # inside of the mouth and what the clothes hide
    a = np.arctan2(skin.V[:, 0], -(skin.V[:, 1] - AY(skin.V[:, 2])))
    trunk = np.abs(skin.V[:, 0]) < .175
    arms_ = np.zeros(len(skin.V))
    for i, n in enumerate(NAMES):
        if any(k in n for k in ("Arm", "Hand", "Fore")):
            arms_ += skin.W[:, i]
    f = np.maximum(np.maximum(skin.V[:, 2] - (edge_top(a) - .012), 1.210 - skin.V[:, 2]), (arms_ - .55) * .1)   # bodice
    skin = skin.clip(f)
    arms_ = sum(skin.W[:, i] for i, n in enumerate(NAMES) if any(k in n for k in ("Arm", "Hand", "Fore")))
    SHORT = .782                                                                                     # legs of the shorts end here, well inside the skirt
    shorts = skin.clip(np.minimum(np.minimum(.915 - skin.V[:, 2], skin.V[:, 2] - SHORT), .175 - np.abs(skin.V[:, 0]) + .10 * (skin.V[:, 2] < .92)))
    shorts = shorts.keep(sum(shorts.W[:, i] for i, n in enumerate(NAMES) if any(k in n for k in ("Arm", "Hand", "Fore")))[shorts.T].max(1) < .3)
    arms_ = sum(skin.W[:, i] for i, n in enumerate(NAMES) if any(k in n for k in ("Arm", "Hand", "Fore")))
    clear = np.ones(len(skin.V))                                                                      # what the shoes hide
    for Ls, s, sg in SIDES:
        o = skin.V[:, :2] - shoe_mid(B[Ls + "Leg"][2])
        m = (skin.V[:, 0] * sg > 0) & (skin.V[:, 2] < .12)
        clear[m] = (skin.V[:, 2] - shoe_top(np.arctan2(o[:, 0], -o[:, 1])) + .007)[m]
    skin = skin.clip(np.maximum(np.maximum(skin.V[:, 2] - 1.055, np.minimum(SHORT + .012 - skin.V[:, 2], clear)), (arms_ - .5) * .1))        # under skirt, shorts and shoes
    shorts = decimate(shorts, .30)
    shorts.V = shorts.V + shorts.normals() * (.0045 - .0145 * step(.795, .850, shorts.V[:, 2]))[:, None]                # further up they shrink: the skirt lies close there
    shorts.mat[:] = MATS.index("Outfit")
    shorts.U = put(np.stack([(shorts.V[shorts.T][:, :, 0] * 2.4 + .5), (shorts.V[shorts.T][:, :, 2] - SHORT) / .30], -1), "slip")
    shorts.part = "shorts"
    n_ = skin.normals()
    # keep the lips' and lids' fine rows, thin out the skull under the hair and the slip
    z = skin.V[:, 2]
    face_ = bell(np.linalg.norm((skin.V - (0, -.085, 1.635)) / (.055, .05, .06), axis=1), 0, 1.1)
    hd = skin.keep(skin.mat == 0)
    bd = skin.keep(skin.mat == 1)
    inside = np.array([(lambda h: h[0] is not None and h[3] < .055)(BODY.ray_cast(Vector(p + q * .0015), Vector(q))) for p, q in zip(hd.V, hd.normals())])
    mouth = inside & (np.linalg.norm((hd.V - (0, -.075, 1.598)) / (.034, .034, .024), axis=1) < 1) & (hd.V[:, 1] > -.098)
    hd = hd.keep(~mouth[hd.T].all(1))
    kf = bell(np.linalg.norm((hd.V - (0, -.095, 1.635)) / (.050, .05, .055), axis=1), 0, 1.0)
    v = hd.V                                                                                         # the skull under the hair
    hd = hd.keep(~(((v[:, 1] > -.040) & (v[:, 2] > 1.715)) | ((v[:, 1] > .045) & (v[:, 2] > 1.60)))[hd.T].all(1))
    kf = bell(np.linalg.norm((hd.V - (0, -.095, 1.635)) / (.050, .05, .055), axis=1), 0, 1.0)
    near = lambda m: int((np.linalg.norm((m.V - (0, -.095, 1.635)) / (.050, .05, .055), axis=1) < .8).sum())
    was = near(hd)
    hd = decimate(hd, .62, np.clip(kf * 1.6, 0, 1))
    print("[G273] corners in the face: %d of %d kept" % (near(hd), was), flush=True)
    bd = decimate(bd, .26)
    parts = [hd, bd, eyes, lashes, shorts] + costume(body, B) + hair()
    full = join(parts)
    full.V, B, heels, spots = stand(full.V, full.W / np.maximum(full.W.sum(1, keepdims=True), 1e-9), B)
    full = join([full] + heels)
    arm = armature(B)
    arm["ball_y"], arm["heel_y"] = float(spots[0]), float(spots[1])
    print("[G273] on her heels: feet turned %.0f degrees, ball %.3f, heel %.3f m from the ankle, lowest corner %.4f" % (spots[2], spots[0], spots[1], full.V[:, 2].min()), flush=True)
    ob = to_object("SK_Club_Dancer", full, arm)
    print("[G273] %d triangles: head %d body %d eyes %d lashes %d, rest %s" % (len(ob.data.polygons), len(hd.T), len(bd.T), len(eyes.T), len(lashes.T),
          {q: sum(len(p.T) for p in parts[4:] if p.part == q) for q in dict.fromkeys(p.part for p in parts[4:])}), flush=True)
    return ob, arm


def export(ob, arm, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True), arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z",
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")


def clay(out, views, mid, height):
    sc = bpy.context.scene
    ob = bpy.data.objects["SK_Club_Dancer"]
    col = dict(Head=(.72, .46, .33, 1), Body=(.72, .46, .33, 1), Outfit=(.12, .22, .62, 1), Hair=(.10, .045, .03, 1), Eyes=(.05, .03, .02, 1))
    for k, v in col.items():
        bpy.data.materials["MI_Club_Dancer_" + k].diffuse_color = v
    st = height * float(OPT.get("gap", .62))
    for i, y in enumerate(views):
        o = bpy.data.objects.new("v", ob.data)
        sc.collection.objects.link(o)
        o.matrix_world = Matrix.Translation((i * st, 0, 0)) @ Matrix.Rotation(math.radians(y), 4, "Z")
    ob.hide_render = True
    W = st * len(views)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.ortho_scale = "ORTHO", max(W, height)
    cam.location, cam.rotation_euler = (W / 2 - st / 2, -6, mid), (math.radians(90), 0, 0)
    sc.render.engine = "BLENDER_WORKBENCH"
    s = sc.display.shading
    s.light, s.color_type, s.show_cavity, s.cavity_type = "STUDIO", "MATERIAL", True, "BOTH"
    q = 1900 / max(W, height)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = int(W * q), int(height * q), out
    sc.world = bpy.data.worlds.new("w")
    sc.world.color = (.25, .25, .27)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "mesh" in ARGS or "clay" in ARGS:
        ob_, arm_ = build()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SAVE, "dancer.blend"))
        if "mesh" in ARGS:
            export(ob_, arm_, os.path.join(G50, "SK_Club_Dancer.fbx"))
    else:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(SAVE, "dancer.blend"))
    if "look" in OPT:
        m_, h_ = map(float, OPT.get("at", ".9,1.9").split(","))
        clay(OPT["look"], [float(q) for q in OPT.get("views", "0,40,90,180").split(",")], m_, h_)
