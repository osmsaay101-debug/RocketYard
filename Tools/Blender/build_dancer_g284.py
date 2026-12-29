"""
G-284: the dancer of the club ship, a grown-up belly dancer in the game's own style: sequinned top, hip belt with coins, a long skirt open over one knee, gold heels, big auburn curls.
Chosen from sketch_dancer_g284.py ("mor"); the same shapes, standing straight, with a light mesh, weights and baked sheets.

  blender -b --factory-startup -P Tools/Blender/build_dancer_g284.py -- [mesh] [bake] [look=<png>] [views=0,40,90,180] [at=<middle>,<height>] [who=mor|kirmizi|turkuaz]
    mesh   shapes, light mesh, weights, UVs -> Saved/G284/stage.blend, Saved/G284/dancer.blend and SourceArt/Art/Characters/G50/SK_Club_Dancer.fbx
    bake   colour, normals, shade/roughness/metal from the heavy shapes -> SourceArt/Art/Characters/G50/Textures/T_Club_Dancer_*
    look   a picture with the baked sheets

A skeleton of her own (Mixamo names, clean axes, twist bones) with twelve chains for the skirt, seven for the hair, eight for the fringe of the belt and two for the cords at her hips.
dancer_clips_g284.py moves it. Metres, z up, she looks to -y, her left is +x. Three spaces while building: "fin" = as she stands; "pre" = .16 lower; "head" = pre, before the head is made smaller.
"""
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.kdtree import KDTree

import character_kit_g50 as K
import sketch_dancer_g284 as S
from character_kit_g50 import A, bell, chain, cone, curve, ell, loft, smax, smin, sphere, step, torus

ROOT = K.ROOT
G50 = os.path.join(ROOT, "SourceArt", "Art", "Characters", "G50")
SAVE = os.path.join(ROOT, "Saved", "G284")
os.makedirs(SAVE, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OPT = dict(a.split("=", 1) for a in ARGS if "=" in a)
F, PI = K.F, math.pi
MATS = ("Head", "Body", "Outfit", "Hair", "Eyes")
SIZE = dict(Head=2048, Body=2048, Outfit=4096, Hair=2048, Eyes=512)
if "quick" in OPT:                                                                                   # a coarse try
    SIZE = {k: v // 2 for k, v in SIZE.items()}
SIDES = (("Left", 1), ("Right", -1))
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Pinky")
rng = np.random.default_rng(5)
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-12)

# ================================================================================================ the three spaces
HK, HC, RISE = S.HEAD_K, np.array([0, 0, 1.190]), .16
UP = np.array([0, 0, RISE])
FIN = dict(pre=lambda V: V + UP, head=lambda V: HC + (V - HC) * HK + UP, fin=lambda V: V)
hw = lambda P: (HC.astype(F) + (P - HC.astype(F)) / F(HK)).astype(F)                                 # pre -> head


def space(s):
    S.FLAG[0] = s


# ================================================================================================ the skirt's shape, used by mesh, bones and simulation
NSK, SEG = 20, 6
LINING, SHEER = (.600, .535), (.36, .85)                                                             # the lining ends between these heights; how dense the chiffon is, seen flat and seen edge on (the engine has its own numbers in import_dancer_g284.py)
SLIT = .46                                                                                           # opens over her left leg, from a little above the knee
TOPZ, HEMZ = .966, .100
SKT = tuple(k / 30 for k in (1, 5, 10, 15, 20, 25, 30))                                                                 # joints of a chain along the cloth
SKA = [SLIT + 2 * PI * (i + .5) / NSK for i in range(NSK)]                                         # the slit lies between the last and the first chain
_t, _r, _k = (0, .06, .12, .30, .55, 1), (.176, .188, .197, .214, .246, .335), (.79, .82, .845, .87, .90, .93)


def skirt_at(a, t, off=0.):
    """Point of the cloth without its folds; a = 0 in front, + to her left."""
    a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
    r, k = np.interp(t, _t, _r) + off, np.interp(t, _t, _k)
    return np.stack([np.sin(a) * r, .012 - np.cos(a) * r * k, TOPZ - (TOPZ - HEMZ) * t], -1)


# ================================================================================================ hair chains
NHAIR, HSEG = 7, 4
HAIRA = (180, 138, -138, 96, -96, 56, -56)                                                           # degrees round the head, 0 = front, + = her left
HAIRZ = (1.41, 1.28, 1.15, 1.02, .90)


def hair_at(i):
    a = math.radians(HAIRA[i])
    z = np.array(HAIRZ)
    r = .185 + .050 * np.asarray(step(1.44, 1.24, z), float) - .045 * np.asarray(step(1.16, .98, z), float)
    y = -np.cos(a) * r * (1. if abs(HAIRA[i]) > 90 else .75)
    return FIN["head"](np.stack([np.sin(a) * r, .022 + y, z], 1))


# ================================================================================================ the skeleton
SH = {s: np.array([s * .138, .012, 1.092]) for s in (1, -1)}
ADIR, FDIR = unit((.766, .05, -.643)), unit((.766, -.10, -.643))
EL = {s: SH[s] + .275 * ADIR * (s, 1, 1) for s in (1, -1)}
WR = {s: EL[s] + .285 * FDIR * (s, 1, 1) for s in (1, -1)}


def hand_rest(s):
    """Palm, frame and the bones of five fingers of a hand at rest, pre space."""
    d = FDIR * (s, 1, 1)
    inn = unit(np.array([0, -1., 0]) - d * (d @ (0, -1., 0)))                                        # to the thumb: forward
    n = np.cross(d, inn)
    n = n if n[2] < 0 else -n                                                                        # out of the palm
    palm = WR[s] + d * .042
    out = []
    for o, sp, ln, cu in ((.022, .16, .072, .10), (.008, .03, .080, .14), (-.008, -.09, .076, .18), (-.021, -.24, .062, .20)):
        a = palm + d * .026 + inn * o
        b = a + unit(d + inn * sp + n * cu * .5) * ln * .45
        c = b + unit(d + inn * sp + n * cu * 1.3) * ln * .30
        e = c + unit(d + inn * sp + n * cu * 2.0) * ln * .25
        out.append(([a, b, c, e], (.0128, .0120, .0110, .0090)))
    a = WR[s] + d * .022 + inn * .018
    b = a + unit(inn * .75 + d * .75 + n * .25) * .034
    c = b + unit(inn * .45 + d * .90 + n * .25) * .022
    e = c + unit(inn * .30 + d * .95 + n * .25) * .018
    return palm, np.stack([inn, d, n], 1), [([a, b, c, e], (.0150, .0135, .0122, .0100))] + out      # thumb first


HANDS = {s: hand_rest(s) for s in (1, -1)}
LEG = lambda s: dict(hip=(s * .082, .012, .885), knee=(s * .090, .000, .510), ankle=(s * .094, .030, .165), ball=(s * .099, -.085, .045), toe=(s * .101, -.150, .030))
NFR, FRA = 8, [math.radians(22.5 + 45 * i) for i in range(8)]
FRZ = (.888, .820)
CORDA = 1.18                                                                                         # where the cords hang, radians from the front
CORDZ = (.905, .800, .695, .590)
cord_at = lambda s, z: np.stack([s * np.sin(CORDA) * (np.interp(z, (.59, .905), (.262, .218))), .012 - math.cos(CORDA) * np.interp(z, (.59, .905), (.240, .195)), z], -1)
EY, ER = (.061, -.100, 1.392), .0465                                                                 # the eyes, head space


def skeleton():
    """{name: (parent, head, tail)} as she stands, parents first."""
    B = {}
    add = lambda n, p, h, t: B.__setitem__(n, (p, np.array(h, float), np.array(t, float)))
    pre = lambda *v: np.array(v, float) + UP
    z = [pre(0, .008, .770), pre(0, .010, .835), pre(0, .008, .890), pre(0, .006, .942), pre(0, .008, .996), pre(0, .010, 1.135), pre(0, .008, 1.180), pre(0, .010, 1.222)]
    for (n, p), h, t in zip((("Hips", None), ("Spine", "Hips"), ("Spine1", "Spine"), ("Spine2", "Spine1"), ("Chest", "Spine2"), ("Neck", "Chest"), ("Neck1", "Neck"), ("Head", "Neck1")), z, z[1:] + [z[-1] + (0, 0, .15)]):
        add(n, p, h, t)
    for side, s in SIDES:
        sh, el, wr = SH[s] + UP, EL[s] + UP, WR[s] + UP
        add(side + "Shoulder", "Chest", pre(s * .028, .000, 1.098), sh)
        add(side + "Arm", side + "Shoulder", sh, el)
        add(side + "ArmTwist", side + "Arm", sh * .98 + el * .02, sh * .5 + el * .5)
        add(side + "ForeArm", side + "Arm", el, wr)
        add(side + "ForeTwist1", side + "ForeArm", el * .67 + wr * .33, el * .34 + wr * .66)
        add(side + "ForeTwist2", side + "ForeArm", el * .28 + wr * .72, wr)
        add(side + "Hand", side + "ForeArm", wr, HANDS[s][2][2][0][0] + UP)
        for f, (p, _) in zip(FINGERS, HANDS[s][2]):
            for k in range(3):
                add("%sHand%s%d" % (side, f, k + 1), side + "Hand" if k == 0 else "%sHand%s%d" % (side, f, k), p[k] + UP, p[k + 1] + UP)
        g = LEG(s)
        add(side + "UpLeg", "Hips", g["hip"], g["knee"])
        add(side + "UpLegTwist", side + "UpLeg", np.array(g["hip"]) * .98 + np.array(g["knee"]) * .02, np.array(g["hip"]) * .5 + np.array(g["knee"]) * .5)
        add(side + "Leg", side + "UpLeg", g["knee"], g["ankle"])
        add(side + "Foot", side + "Leg", g["ankle"], g["ball"])
        add(side + "ToeBase", side + "Foot", g["ball"], g["toe"])
        e = FIN["head"](np.array([s * EY[0], EY[1], EY[2]]))
        add(side + "Lid", "Head", e, e + (0, -.03, 0))
    for i in range(NSK):
        p = skirt_at(SKA[i], np.array(SKT))
        for k in range(SEG):
            add("Skirt%02d_%d" % (i, k + 1), "Hips" if k == 0 else "Skirt%02d_%d" % (i, k), p[k], p[k + 1])
    for i in range(NHAIR):
        p = hair_at(i)
        for k in range(HSEG):
            add("Hair%d_%d" % (i, k + 1), "Head" if k == 0 else "Hair%d_%d" % (i, k), p[k], p[k + 1])
    for i in range(NFR):
        q = [np.array([math.sin(FRA[i]) * r, .012 - math.cos(FRA[i]) * r * .85, zz]) for zz, r in zip(FRZ, (.212, .222))]
        add("Fringe%d" % i, "Hips", *q)
    for side, s in SIDES:
        p = cord_at(s, np.array(CORDZ))
        for k in range(3):
            add("%sCord%d" % (side, k + 1), "Hips" if k == 0 else "%sCord%d" % (side, k), p[k], p[k + 1])
    return B


BONES = skeleton()
NAMES = list(BONES)
IX = {n: i for i, n in enumerate(NAMES)}
only = lambda n, d: (lambda W: (W.__setitem__((slice(None), [IX[k] for k in d]), np.array(list(d.values()))), W)[1])(np.zeros((n, len(NAMES))))


# ================================================================================================ weights, all from places as she stands
def trunk_w(P):
    nodes = np.array([.805, .8625, .915, .9675, 1.025]) + RISE
    u = np.interp(P[:, 2], nodes, range(5))
    W = np.zeros((len(P), len(NAMES)))
    for i, n in enumerate(("Hips", "Spine", "Spine1", "Spine2", "Chest")):
        W[:, IX[n]] = np.clip(1 - np.abs(u - i), 0, 1)
    return W


def skirt_w(a, t):
    a, t = np.ravel(a), np.ravel(t)
    W = np.zeros((len(a), len(NAMES)))
    u = ((a - SLIT) % (2 * PI)) / (2 * PI) * NSK - .5                                                # chain 0 lies half a step behind the slit
    i0 = np.floor(u).astype(int)
    fa = np.asarray(step(0, 1, u - np.floor(u)), float)
    cut = np.asarray(step(.30, .44, t), float)                                                       # below the slit's top the two edges know nothing of each other
    fa = np.where(i0 == -1, fa * (1 - cut) + cut, np.where(i0 == NSK - 1, fa * (1 - cut), fa))
    mids = [(p + q) / 2 for p, q in zip(SKT, SKT[1:])]
    k = np.clip(np.interp(t, mids, range(SEG)), 0, SEG - 1.0001)
    k0 = np.floor(k).astype(int)
    fk = k - k0
    hold = np.asarray(step(.13, .03, t), float)
    r = np.arange(len(a))
    for i, wi in ((i0 % NSK, 1 - fa), ((i0 + 1) % NSK, fa)):
        for q, wq in ((k0, 1 - fk), (k0 + 1, fk)):
            np.add.at(W, (r, np.array([[IX["Skirt%02d_%d" % (x, y + 1)] for y in range(SEG)] for x in range(NSK)])[i, q]), wi * wq * (1 - hold))
    W[:, IX["Hips"]] += hold
    return W


def ring_w(ang, at, names):
    """Two neighbours of a ring of bones at the angles `at` (sorted, closed)."""
    at = np.asarray(at)
    W = np.zeros((len(ang), len(NAMES)))
    o = np.argsort(at % (2 * PI))
    s = (at % (2 * PI))[o]
    x = np.asarray(ang) % (2 * PI)
    j = np.searchsorted(s, x) % len(s)
    i = (j - 1) % len(s)
    f = np.asarray(step(0, 1, ((x - s[i]) % (2 * PI)) / ((s[j] - s[i]) % (2 * PI))), float)
    r = np.arange(len(x))
    W[r, [IX[names[k]] for k in o[i]]] += 1 - f
    W[r, [IX[names[k]] for k in o[j]]] += f
    return W


def hair_w(P):
    """P as she stands."""
    H_ = HC + (P - UP - HC) / HK
    a = np.arctan2(H_[:, 0], -(H_[:, 1] - .022))
    mids = [(p + q) / 2 for p, q in zip(HAIRZ, HAIRZ[1:])]
    k = np.clip(np.interp(-H_[:, 2], [-m for m in mids], range(HSEG)), 0, HSEG - 1.0001)
    k0 = np.floor(k).astype(int)
    fk = k - k0
    hold = np.asarray(step(1.35, 1.44, H_[:, 2]), float)
    W = np.zeros((len(P), len(NAMES)))
    for q, wq in ((0, 1 - fk), (1, fk)):
        for lev in range(HSEG):
            m = k0 + q == lev
            if m.any():
                W[m] += ring_w(a[m], np.radians(HAIRA), ["Hair%d_%d" % (i, lev + 1) for i in range(NHAIR)]) * (wq * (1 - hold))[m, None]
    W[:, IX["Head"]] += hold
    return W


def leg_w(P):
    W = np.zeros((len(P), len(NAMES)))
    z = P[:, 2]
    left = np.asarray(step(-.02, .02, P[:, 0]), float)
    knee, ank = np.asarray(step(.565, .455, z), float), np.asarray(step(.205, .145, z), float)
    toe = np.asarray(step(-.060, -.105, P[:, 1]), float) * (z < .14)
    hold, tw = np.asarray(step(.80, .95, z), float), np.asarray(step(.62, .84, z), float)
    for (side, s), w in zip(SIDES, (left, 1 - left)):
        W[:, IX["Hips"]] += w * hold
        W[:, IX[side + "UpLegTwist"]] += w * (1 - hold) * (1 - knee) * tw
        W[:, IX[side + "UpLeg"]] += w * (1 - hold) * (1 - knee) * (1 - tw)
        W[:, IX[side + "Leg"]] += w * knee * (1 - ank)
        W[:, IX[side + "Foot"]] += w * ank * (1 - toe)
        W[:, IX[side + "ToeBase"]] += w * ank * toe
    return W


# ================================================================================================ heavy shapes with a light one each
PIECES = []


def heavy(fn):
    """Runs fn and gives back the objects it made."""
    was = set(S.ROOT[0].children)
    fn()
    return [o for o in S.ROOT[0].children if o not in was]


def piece(name, slot, highs, low, W, dens=1., ext=.004, far=.012):
    low.name = "low_" + name
    low["space"] = S.FLAG[0]
    PIECES.append(dict(name=name, slot=slot, highs=highs, low=low, W=W, dens=dens, ext=ext, far=far))
    return low


def new_low(V, T, uv=None):
    me = bpy.data.meshes.new("low")
    me.from_pydata(np.asarray(V, float).tolist(), [], [tuple(int(x) for x in t) for t in T])
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    ob = bpy.data.objects.new("low", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def thin(high, tris, keep=None):
    """A light copy of a volume. keep(P) 0..1: where corners are worth more."""
    ob = bpy.data.objects.new("low", high.data.copy())
    ob.data.materials.clear()
    while ob.data.color_attributes:
        ob.data.color_attributes.remove(ob.data.color_attributes[0])
    bpy.context.scene.collection.objects.link(ob)
    n = sum(len(p.vertices) - 2 for p in ob.data.polygons)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio, m.use_collapse_triangulate = min(1., tris / n), True
    if keep is not None:
        P = np.empty(len(ob.data.vertices) * 3, np.float32)
        ob.data.vertices.foreach_get("co", P)
        w = np.clip(np.asarray(keep(P.reshape(-1, 3)), float), 0, 1)
        g = ob.vertex_groups.new(name="_keep")
        for lv in range(11):
            idx = np.nonzero(np.round(w * 10) == lv)[0]
            if len(idx):
                g.add(idx.tolist(), lv / 10, "REPLACE")
        m.vertex_group, m.vertex_group_factor, m.invert_vertex_group = "_keep", 1000., True
    bpy.context.view_layer.objects.active = ob
    with bpy.context.temp_override(object=ob, active_object=ob):
        bpy.ops.object.modifier_apply(modifier="d")
    ob.vertex_groups.clear()
    return ob


def tube(name, pts, rad, m, flat=1., n=12, up=None, groove=0., col=None, rings=8, sides=6, closed=False, high=True):
    """S.tube, and the numbers of its light twin."""
    P = np.asarray(pts, float)
    R = np.broadcast_to(np.asarray(rad, float), len(P))
    if high:
        S.tube(name, P, R, m, flat, n, up, groove, col)
    T = np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1)[:, None] + 1e-9
    U = np.zeros_like(P)
    u = np.array(up if up is not None else (0, 0, 1.)) + 1e-3
    for i, t in enumerate(T):
        u = u - t * (u @ t)
        u = u / (np.linalg.norm(u) + 1e-9)
        U[i] = u
    Q = np.cross(T, U)
    ix = np.unique(np.round(np.linspace(0, len(P) - 1, rings)).astype(int))
    a = np.linspace(0, 2 * PI, sides, endpoint=False)
    g = 1 / math.sqrt(math.cos(PI / sides))
    V = P[ix, None] + g * R[ix, None, None] * (np.cos(a)[None, :, None] * Q[ix, None] + flat * np.sin(a)[None, :, None] * U[ix, None])
    return V, float(R.max())


def low_tubes(ts, closed=False):
    """[(V (rings, sides, 3), radius)] -> one object, each tube one strip in the UV sheet."""
    VV, TT, UU, b, off = [], [], [], 0, 0.
    for V, r in ts:
        k, n = V.shape[:2]
        c = V.mean(1)
        v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]) + r
        per = 2 * PI * r * .85
        vid = lambda i, j: b + (i % k if closed else i) * n + j % n
        for i in range(k - 1):
            for j in range(n):
                q = [(i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)]
                TT.append([vid(*x) for x in q])
                UU += [(off + x[1] / n * per, v[x[0]]) for x in q]
        VV.append(V.reshape(-1, 3))
        b += k * n
        if not closed:
            VV.append(np.stack([c[0], c[-1]]))
            for j in range(n):
                TT.append([b, vid(0, j + 1) if False else b - k * n + (j + 1) % n, b - k * n + j])
                UU += [(off + (j + .5) / n * per, v[0] - r * .8), (off + (j + 1) / n * per, v[0]), (off + j / n * per, v[0])]
                TT.append([b + 1, b - n + j, b - n + (j + 1) % n])
                UU += [(off + (j + .5) / n * per, v[-1] + r * .8), (off + j / n * per, v[-1]), (off + (j + 1) / n * per, v[-1])]
            b += 2
        off += per * 1.4
    return new_low(np.concatenate(VV), TT, UU)


def low_many(spots, r, thick=.18, ball=False, n=8):
    """Light coins or beads for S.many."""
    a = np.linspace(0, 2 * PI, 6 if ball else n, endpoint=False)
    V, T = [], []
    prof = [(.0, -1.), (.90, -.45), (.90, .45), (0, 1.)] if ball else [(0, -thick), (1., -thick), (1., thick), (0, thick)]
    for s in spots:
        p, nn = np.asarray(s[0], float), unit(s[1])
        rr = r * (s[2] if len(s) > 2 else 1.)
        u = unit(np.cross(nn, (0, 0, 1.) if abs(nn[2]) < .9 else (1., 0, 0)))
        w = np.cross(nn, u)
        b, k = len(V), len(a)
        V.append(p + rr * prof[0][1] * nn)
        for q, h in prof[1:3]:
            V += [p + rr * (q * (math.cos(t) * u + math.sin(t) * w) + h * nn) for t in a]
        V.append(p + rr * prof[3][1] * nn)
        for j in range(k):
            x, y = b + 1 + j, b + 1 + (j + 1) % k
            T += [(b, y, x), (x, y, y + k, x + k), (b + 1 + 2 * k, x + k, y + k)]
    return new_low(V, T)


def low_grid(P):
    """(rows, columns, 3) -> object with its own sheet, measured along the cloth."""
    h, w = P.shape[:2]
    u = np.concatenate([np.zeros((h, 1)), np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2), 1)], 1)
    u = u - u[:, -1:] / 2
    v = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1))])
    T = [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j) for i in range(h - 1) for j in range(w - 1)]
    uv = np.stack([u, np.broadcast_to(-v[:, None], u.shape)], -1).reshape(-1, 2)
    return new_low(P.reshape(-1, 3), T, uv[np.array(T)].reshape(-1, 2))


# ================================================================================================ the dancer
def shapes(key):
    L = S.LOOKS[key]
    lin, mat = S.lin, S.mat
    S.ROOT[0] = bpy.data.objects.new(key, None)
    bpy.context.scene.collection.objects.link(S.ROOT[0])
    SKIN, SHADE = lin(L["skin"]), lin(L["shade"])
    skin_m = mat("skin", L["skin"], .46, sss=.12, tint=True)
    gold = mat("gold", L["metal"], .26, 1.)
    seq, seq2 = mat("seq", L["cloth"], .27, .72, glitter=230), mat("seq2", L["cloth2"], .25, .75, glitter=230)
    silk = mat("silk", L["cloth"], .36, tint=True, coat=.2)
    lace, hair_m, gem = mat("lace", L["lace"], .24, .85), mat("hair", L["hair"], .38, tint=True, coat=.25), mat("gem", L["gem"], .08, .2, coat=1.)

    # ---------------- trunk, arms, hands: pre space
    Z = [.52, .62, .70, .76, .82, .88, .93, .98, 1.03, 1.08, 1.12, 1.15]
    RX = [.150, .176, .186, .180, .154, .122, .112, .122, .140, .146, .118, .066]
    RY = [.128, .142, .146, .138, .118, .098, .090, .096, .106, .104, .086, .062]
    CY = [.020, .020, .020, .016, .006, -.004, -.006, -.002, .002, .008, .012, .012]

    def trunk(P):
        d = loft(P, Z, RX, RY, CY) * F(.85)
        d = smax(d, P[:, 2] - F(1.135), .05)
        d = smin(d, cone(P, (0, .016, 1.10), (0, .006, 1.23), .048, .046), .045)
        for s in (-1, 1):
            d = smin(d, ell(P, (s * .056, -.074, 1.030), (.066, .056, .062)), .045)
        return smax(d, F(.70) - P[:, 2], .02)

    def arm(P, s):
        q = curve([SH[s], (SH[s] + EL[s]) / 2, EL[s], (EL[s] + WR[s]) / 2, WR[s]], 14)
        return chain(P, q, curve([[.047], [.043], [.036], [.037], [.0245]], 14)[:, 0])

    def hand(P, s):
        palm, R, fs = HANDS[s]
        d = ell(P, palm, (.031, .040, .017), R.astype(F))
        d = smin(d, cone(P, WR[s], palm, .0235, .022), .02)
        for q, r in fs:
            d = smin(d, chain(P, curve(q, 4), np.interp(np.linspace(0, 1, 13), np.linspace(0, 1, 4), r), .004), .008)
        return d

    # ---------------- face: head space
    mx = K.mx

    def skull(P):
        M = mx(P)
        d = ell(P, (0, .004, 1.420), (.152, .164, .174))
        d = smin(d, ell(P, (0, -.052, 1.290), (.092, .100, .100)), .085)
        d = smin(d, ell(M, (.080, -.088, 1.336), (.044, .046, .034)), .035)                          # apple cheeks
        d = smin(d, ell(P, (0, -.122, 1.218), (.032, .032, .028)), .040)                             # chin
        d = smax(d, -ell(M, (EY[0], -.158, EY[2] + .002), (.050, .030, .036)), .030)                 # eye sockets
        d = smin(d, ell(M, (.060, -.128, 1.446), (.050, .026, .015)), .030)                          # brow bone
        d = smin(d, chain(P, [(0, -.142, 1.410), (0, -.164, 1.368), (0, -.186, 1.342)], (.012, .013, .0165), .01), .018)
        d = smin(d, ell(M, (.0155, -.170, 1.334), (.0115, .013, .0095)), .010)
        d = smax(d, -ell(M, (.0085, -.180, 1.3235), (.0050, .007, .0035)), .003)
        return smin(d, ell(M, (.153, .010, 1.360), (.016, .030, .040)), .012)

    def lids(P):
        q = mx(P) - A(*EY)
        shell = np.abs(K.norm(q) - F(ER + .0035)) - F(.0042)
        tilt = q[:, 2] - F(.16) * q[:, 0]                                                            # outer corners up
        up = smax(shell, F(.0145) - tilt - F(.006) * bell(q[:, 0], 0, .03), .004)
        lo = smax(shell, tilt + F(.0290) - F(.012) * bell(q[:, 0], .045, .02), .004)
        return smax(smin(up, lo, .003), q[:, 1] - F(.012), .006)
    face = lambda P: smin(skull(P), lids(P), .010)

    def body(P):
        d = smin(trunk(P), face(hw(P)) * F(HK), .020)
        for s in (-1, 1):
            d = np.minimum(d, smin(smin(trunk(P), arm(P, s), .042), hand(P, s), .012))
        return d
    NAV = S.cast(trunk, (0, 0, .875), (0, -1, 0))[0][0]
    body_n = lambda P: smax(body(P), -ell(P, NAV, (.0065, .012, .010)), .006)

    def body_c(P):
        H_ = hw(P)
        q = mx(H_) - A(*EY)
        r = K.norm(q)
        c = np.broadcast_to(SKIN, (len(P), 3)).copy()
        h = H_[:, 2] > 1.2
        fr = (H_[:, 1] < -.05) & h & (np.abs(H_[:, 0]) < .16)

        def k(m, col, a):
            c[:] = c * (1 - np.asarray(m)[:, None] * a) + np.asarray(col) * np.asarray(m)[:, None] * a
        k(np.exp(-((mx(H_) - A(.086, -.125, 1.328)) ** 2 / A(.030, .05, .020) ** 2).sum(1)) * h, lin("#D9553F"), .42)
        k(np.exp(-((mx(H_) - A(0, -.19, 1.340)) ** 2 / A(.02, .03, .014) ** 2).sum(1)) * h, lin("#D0604A"), .22)
        lid = step(.072, .056, r) * step(.002, .012, q[:, 2]) * fr
        k(lid, SHADE, .85)
        k(step(.080, .060, r) * step(.018, .034, q[:, 2]) * fr * (1 - lid), lin(L["metal"]), .35)
        k(step(.060, .052, r) * step(-.018, -.026, q[:, 2]) * fr, SHADE, .35)
        k(np.exp(-((P - NAV) ** 2).sum(1) / .009 ** 2), SKIN * .35, .9)
        return c
    space("pre")
    hs = heavy(lambda: S.solid("body", body_n, (-.80, -.24, .58), (.80, .25, 1.56), skin_m, .0040, body_c))

    def worth(P):
        H_ = hw(P.astype(F))
        f = bell(np.linalg.norm((H_ - (0, -.14, 1.36)) / (.14, .10, .13), axis=1), 0, 1.) * (H_[:, 2] > 1.19)
        return np.clip(f * 1.3 + .55 * (np.abs(P[:, 0]) > .52) + .12, 0, 1)
    low = thin(hs[0], 15500, worth)
    piece("body", "Body", hs, low, "skin", 1., .004, .012)

    space("head")
    for s in (-1, 1):                                                                                # eyes: iris and pupil by direction
        c0 = np.array([s * EY[0], EY[1], EY[2]])
        look = unit((0., -1., .02))
        IR = lin(L["iris"])

        def eye_c(P):
            d = (P - c0) / ER
            a = np.arccos(np.clip(d @ look, -1, 1))
            c = np.broadcast_to(np.array([.80, .78, .74]), (len(P), 3)).copy()
            ang = np.arctan2(d[:, 2], d[:, 0])
            ir = IR * (1.1 + .25 * np.cos(ang * 17)[:, None]) * (1.7 - .9 * (a / .52))[:, None]
            c = np.where((a < .52)[:, None], ir, c)
            c = np.where(((a > .46) & (a < .54))[:, None], IR * .18, c)
            c = np.where((a < .24)[:, None], .004, c)
            g = np.linalg.norm(d - np.array([-.20, -.93, .30]), axis=1) < .13
            return np.where(g[:, None], 1., c)
        hs = heavy(lambda: S.solid("eye", lambda P: sphere(P, c0, ER), c0 - .056, c0 + .056, mat("eye", "#FFFFFF", .10, tint=True, coat=1.), .0014, eye_c))
        th, ph = np.linspace(0, 1.75, 9), np.linspace(0, 2 * PI, 18, endpoint=False)
        V = [c0 + (0, -ER, 0)] + [c0 + ER * np.array([math.sin(t) * math.sin(p), -math.cos(t), math.sin(t) * math.cos(p)]) for t in th[1:] for p in ph]
        uv = [(0, 0)] + [(t * ER * math.sin(p), t * ER * math.cos(p)) for t in th[1:] for p in ph]
        n = len(ph)
        T = [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)] + [(1 + i * n + j, 1 + (i + 1) * n + j, 1 + (i + 1) * n + (j + 1) % n, 1 + i * n + (j + 1) % n) for i in range(len(th) - 2) for j in range(n)]
        piece("eye%d" % s, "Eyes", hs, new_low(V, T, [uv[i] for t in T for i in t]), {"Head": 1})
        # lashes: a wing along the upper lid, long tips outwards
        E = lambda x, z, o=.0085: c0 + np.array([s * x, -math.sqrt(max((ER + o) ** 2 - x * x - z * z, 1e-5)), z])
        lz = lambda x: .0085 + .16 * x + .006 * math.exp(-(x / .03) ** 2) * -1 + .004
        ln = [E(x, lz(x)) for x in np.linspace(-.036, .046, 14)] + [E(.046, lz(.046), .014) + np.array([s * .012, .012, .008]), E(.046, lz(.046), .014) + np.array([s * .024, .022, .020])]
        black, lows = mat("lash", "#0C0808", .45), []

        def lashes():
            lows.append(tube("liner", curve(ln, 3), np.interp(np.linspace(0, 1, 46), [0, .3, .8, 1], [.0012, .0032, .0046, .0008]), black, .8, rings=14, sides=4))
            for x in np.linspace(-.022, .046, 9):
                b, f = E(x, lz(x) - .001), (x + .03) / .076
                o = np.array([s * (.004 + .016 * f), -.013 + .008 * f, .010 + .006 * f])
                lows.append(tube("lash", curve([b, b + o * .55 + (0, -.002, -.001), b + o * (1.1 + .2 * f)], 5), np.linspace(.0026, .0004, 11), black, rings=4, sides=3))
        hs = heavy(lashes)
        piece("lash%d" % s, "Head", hs, low_tubes(lows), {("Left" if s > 0 else "Right") + "Lid": 1}, 1., .002, .006)
        up = .008 if s > 0 else 0.                                                                   # one brow asks a question
        pt = [S.cast(face, (s * x, 0, z), (0, -1, 0), .4)[0][0] + (0, -.002, 0) for x, z in ((.022, 1.452), (.048, 1.468 + up), (.078, 1.472 + up), (.104, 1.458 + up * .6), (.120, 1.438 + up * .3))]
        lows = []
        hs = heavy(lambda: lows.append(tube("brow", curve(pt, 6), np.interp(np.linspace(0, 1, 25), [0, .25, .7, 1], [.0060, .0078, .0060, .0012]), mat("brow", L["hair"], .6), .55, groove=.12, rings=9, sides=5)))
        piece("brow%d" % s, "Head", hs, low_tubes(lows), {"Head": 1}, 1.2)

    lip = mat("lip", L["lip"], .24, coat=.6)
    on = lambda x, z, o=0.: S.cast(skull, (x, 0, z), (0, -1, 0), .4)[0][0] + (0, o, 0)
    m1 = curve([on(x, z, .001) for x, z in ((-.050, 1.2875), (-.030, 1.2795), (-.010, 1.2810), (0, 1.2775), (.010, 1.2815), (.030, 1.2810), (.052, 1.2920))], 5)
    m2 = curve([on(x, z, .0) for x, z in ((-.047, 1.2855), (-.028, 1.2705), (-.010, 1.2620), (0, 1.2610), (.012, 1.2625), (.030, 1.2718), (.049, 1.2895))], 5)
    r1 = np.interp(np.linspace(0, 1, len(m1)), [0, .2, .42, .5, .58, .8, 1], [.0025, .0078, .0098, .0076, .0098, .0078, .0025])
    r2 = np.interp(np.linspace(0, 1, len(m2)), [0, .2, .5, .8, 1], [.0025, .0085, .0118, .0085, .0025])
    hs = heavy(lambda: S.solid("lips", lambda P: np.minimum(chain(P, m1, r1), chain(P, m2, r2)), (-.07, -.21, 1.235), (.07, -.10, 1.315), lip, .0014))
    low = thin(hs[0], 700)
    hs += heavy(lambda: S.tube("smile", curve([on(x, z, -.0085) for x, z in ((-.044, 1.2845), (-.022, 1.2740), (0, 1.2705), (.022, 1.2748), (.046, 1.2892))], 5), .0011, mat("mouth", "#2A0508", .7)))
    piece("lips", "Head", hs, low, {"Head": 1}, 1.6)
    hs = heavy(lambda: S.many("mole", [(on(-.062, 1.302, 0), (0, -1, 0))], mat("mole", "#2A120C", .6), .0030, ball=True))
    piece("mole", "Head", hs, low_many([(on(-.062, 1.302, 0), (0, -1, 0))], .0030, ball=True), {"Head": 1})

    # ---------------- hair: a cap and big sculpted curls
    H1, H2 = lin(L["hair"]), lin(L["hair2"])
    hcol = lambda t, r: (H1 * (.55 + .9 * r[:, None])) * (1 - .55 * t[:, None] * r[:, None]) + H2 * (.55 * t * (.3 + .7 * r))[:, None]
    pr, SD = L["part"], L["side"]

    def cap(P):
        d = ell(P, (0, .020, 1.440), (.172, .178, .190))
        line = 1.505 - .85 * np.maximum(np.abs(P[:, 0] - pr) - .02, 0) ** 1.25 - 1.6 * np.maximum(P[:, 1] + .075, 0)
        return smax(d + F(.0018) * np.cos(np.arctan2(P[:, 0] - pr, P[:, 1] - .02) * 34), (line - P[:, 2]) * F(.55), .012)
    hs = heavy(lambda: S.solid("cap", cap, (-.22, -.20, 1.16), (.22, .24, 1.64), hair_m, .0036, lambda P: hcol(np.zeros(len(P)), .5 + .5 * np.cos(np.arctan2(P[:, 0] - pr, P[:, 1] - .02) * 34))))
    piece("cap", "Hair", hs, thin(hs[0], 1700), {"Head": 1})
    n, lows = 40, []
    sk = lambda z: .174 * np.sqrt(np.clip(1 - ((z - 1.440) / .194) ** 2, 0, 1))

    def locks():
        for i in range(n):
            f = i / (n - 1)
            a, lay = -2.25 + 4.50 * f, i % 3
            front = float(step(1.5, 2.1, abs(a)))
            ln = .72 + .08 * math.cos(a) + .03 * rng.uniform(-1, 1) - .05 * lay - .30 * front * (0 if a * SD > 0 else 1)
            t = np.linspace(0, 1, 84)
            z = 1.626 - .006 * lay - ln * t ** 1.12
            low_ = np.asarray(step(1.44, 1.24, z), float)
            r_ = np.where(z > 1.436, sk(z), .172) + .010 + .010 * lay + low_ * (.052 + .016 * lay) - .060 * np.asarray(step(1.16, .98, z), float)
            amp = (.010 + .017 * np.asarray(step(.25, .7, t), float)) * np.asarray(step(.10, .35, t), float)
            turn = rng.uniform(0, 6.28) + t * (15 + 3 * rng.uniform(-1, 1))
            r_ = r_ + amp * np.cos(turn)
            ab = a + amp * np.sin(turn) / np.maximum(r_, .05) - .20 * np.sign(a) * front * np.asarray(step(.3, .8, t), float)
            x, y = pr * .6 * np.asarray(step(.25, 0, t), float) + np.sin(ab) * r_, .022 + np.cos(ab) * r_ * np.where(np.cos(ab) > 0, 1., .70)
            y = y - .035 * front * low_
            lows.append(tube("lock", np.stack([x, y, z], 1), np.interp(t, [0, .10, .45, .85, 1], [.014, .024, .027, .021, .002]), hair_m, .62, 16, (math.sin(a), math.cos(a), 0), .10, hcol, 19, 5))
        for s in (-1, 1):                                                                            # swept from the parting, beside the face
            q = ((pr, -.128, 1.566), (s * .066 + pr * .6, -.156, 1.545), (s * .140, -.100, 1.500), (s * .172, -.040, 1.400), (s * .182, -.040, 1.290), (s * .186, -.030, 1.200))
            for o in (0, 1, 2):
                c = curve([np.array(p) + (0, .012 * o, .020 * o * (1 - .5 * i / len(q))) for i, p in enumerate(q)], 8)
                t = np.linspace(0, 1, len(c))
                c[:, 0] += s * .014 * np.sin(t * 17 + o) * np.asarray(step(.4, .7, t), float)
                c[:, 1] += .012 * np.cos(t * 17 + o) * np.asarray(step(.4, .7, t), float)
                lows.append(tube("fringe", c, np.interp(t, [0, .2, .7, 1], [.010, .026, .024, .003]), hair_m, .50, 20, (s * .5, -1, .3), .11, hcol, 15, 6))
    piece("locks", "Hair", heavy(locks), low_tubes(lows), "hair", 1., .006, .024)
    if L["arms"] != "veil":                                                                          # a flower beside her face
        SG = -SD
        c = np.array([SG * .168, -.088, 1.462])
        v = unit((SG * .62, -.76, .16))
        u = unit(np.cross(v, (0, 0, 1.)))
        x_, petal, lows = np.cross(v, u), mat("petal", "#F4E3DA" if key == "mor" else "#D01530", .5), []

        def flower():
            for lay, (nq, ln_, wd_) in enumerate(((6, .050, .021), (5, .030, .015))):
                for i in range(nq):
                    g = (i + .5 * lay) / nq * 2 * PI
                    o = u * math.cos(g) + x_ * math.sin(g)
                    lows.append(tube("petal", curve([c + v * .008 * lay, c + o * ln_ * .5 + v * (.012 + .010 * lay), c + o * ln_ + v * (.004 + .014 * lay)], 6), np.interp(np.linspace(0, 1, 13), [0, .6, 1], [wd_ * .4, wd_, wd_ * .35]), petal, .28, 14, v, rings=5, sides=6))
        piece("petals", "Outfit", heavy(flower), low_tubes(lows), {"Head": 1})
        bud = [(c + v * .018, v)]
        piece("bud", "Outfit", heavy(lambda: S.many("bud", bud, gold, .010, ball=True)), low_many(bud, .010, ball=True), {"Head": 1})
    lows, drops = [], []

    def hoops():
        for s in (-1, 1):
            ear = np.array([s * .166, -.040, 1.318])
            t = np.linspace(0, 2 * PI, 40)
            lows.append(tube("hoop", np.stack([0 * t + ear[0], ear[1] + .027 * np.sin(t), ear[2] - .030 + .029 * np.cos(t)], 1), np.interp(np.abs(t - PI), [0, PI], [.0068, .0030]), gold, rings=15, sides=4))
            drops.extend((ear + (0, .018 * k, -.068 + abs(k) * .008), (s, -.4, 0)) for k in (-1, 0, 1))
        S.many("eardrop", drops, gold, .0085)
    hs = heavy(hoops)
    piece("hoops", "Outfit", hs, low_tubes(lows), {"Head": 1})
    piece("eardrops", "Outfit", hs, low_many(drops, .0085), {"Head": 1})

    # ---------------- nails, bracelets
    space("pre")
    for s in (-1, 1):
        nails = [(q[3], q[3] - q[2], r[3], HANDS[s][1][:, 2]) for q, r in HANDS[s][2]]
        nl = lambda P: np.min([ell(P, p + unit(v) * r * .5 - nn * r * .35, (r * .90, r * .90, r * .95)) for p, v, r, nn in nails], 0)
        c0 = WR[s] + FDIR * (s, 1, 1) * .09
        hs = heavy(lambda: S.solid("nails", nl, c0 - .10, c0 + .10, lip, .0016))
        side = "Left" if s > 0 else "Right"
        piece("nails%d" % s, "Outfit", hs, thin(hs[0], 200), ("near", ["%sHand%s3" % (side, f) for f in FINGERS]))
        ax, lows = FDIR * (s, 1, 1), []
        u = unit(np.cross(ax, (0, 1., 0)))
        v = np.cross(ax, u)

        def bangles():
            for f in (.72, .79, .86, .93):
                c = EL[s] * (1 - f) + WR[s] * f
                q = np.stack([S.cast(lambda P: arm(P, s), c, u * math.cos(t) + v * math.sin(t), .09)[0][0] for t in np.linspace(0, 2 * PI, 40)])
                lows.append(tube("bangle", q + (q - c) * .16, .0046, gold if f != .79 else lace, rings=15, sides=4))
        piece("bangles%d" % s, "Outfit", heavy(bangles), low_tubes(lows), {side + "ForeTwist2": 1})
        b, x, lows = SH[s] * .50 + EL[s] * .50, ADIR * (s, 1, 1), []
        u2 = unit(np.cross(x, (0, 1., 0)))
        v2 = np.cross(x, u2)
        hs = heavy(lambda: lows.append(tube("armlet", np.stack([b + (u2 * math.cos(t) + v2 * math.sin(t)) * .0462 for t in np.linspace(0, 2 * PI, 40)]), .0070, gold, 1.5, rings=17, sides=5)))
        piece("armlet%d" % s, "Outfit", hs, low_tubes(lows), {side + "Arm": .5, side + "ArmTwist": .5})

    # ---------------- the top
    HEM = .972
    ang = lambda P: np.arctan2(P[:, 0], -P[:, 1])
    neck_z = lambda a: np.interp(np.abs(a), [0, .30, .75, 1.35, 2.0, PI], [1.064, 1.078, 1.092, 1.062, 1.040, 1.034])
    top = lambda P: smax(smax(trunk(P) - F(.0085), P[:, 2] - neck_z(ang(P)).astype(F), .006), F(HEM) - P[:, 2], .006)
    hs = heavy(lambda: S.solid("top", top, (-.24, -.22, .95), (.24, .18, 1.12), seq, .0032))
    low = thin(hs[0], 2200)

    def ring(sdf, zf, n=120, c=(0, 0)):
        a = np.linspace(-PI, PI, n, endpoint=False)
        d = np.stack([np.sin(a), -np.cos(a), 0 * a], 1)
        z = zf(a) if callable(zf) else np.full(n, zf)
        p, nn = S.cast(sdf, np.stack([0 * a + c[0], 0 * a + c[1], z], 1), d, .6)
        ok = np.abs(sdf(p.astype(F))) < .004
        return p[ok], (nn * (1, 1, .15))[ok], a[ok]
    shut = lambda p: np.concatenate([p, p[:1]])

    def swirl(sdf, at, R0, turns, sg, w_=.0036, c=0.):
        """A curl of beaded cord laid on the cloth."""
        t = np.linspace(0, 1, 26)
        g = sg * (t * turns * 2 * PI) + PI / 2
        p, nn = S.cast(sdf, np.stack([at[0] + sg * R0 * (1 - .82 * t) * np.cos(g), 0 * t + c, at[1] + R0 * (1 - .82 * t) * np.sin(g)], 1), (0, -1, 0), .5)
        ok = np.abs(sdf(p)) < .004
        if ok.sum() > 5:
            S.tube("lace", p[ok] + nn[ok] * .0015, np.linspace(w_, w_ * .6, ok.sum()), lace, 1., 8)
            S.many("pearl", [(p[ok][-1] + nn[ok][-1] * .003, nn[ok][-1])], gem, w_ * 1.7, ball=True)

    def lace_top():
        for s in (-1, 1):
            for x, z, R0, tn in ((.022, 1.058, .015, 1.1), (.052, 1.070, .014, 1.2), (.082, 1.066, .014, 1.2), (.108, 1.052, .012, 1.1), (.030, 1.022, .013, 1.1), (.060, 1.000, .012, 1.1), (.092, 1.002, .012, 1.1)):
                swirl(top, (s * x, z), R0, tn, s)
    piece("top", "Outfit", hs + heavy(lace_top), low, "trunk", 1.5, .010, .022)
    lows = []

    def trims():
        for zf in (lambda a: neck_z(a) - .006, HEM + .007):
            p, _, _ = ring(top, zf)
            lows.append(tube("trim", shut(p), .0060, gold, rings=49, sides=4))
        for s in (-1, 1):
            q = [S.cast(trunk, (s * .072, 0, z), (0, -1, 0))[0][0] for z in (1.080, 1.105)] + [np.array([s * .080, .012, 1.152])] + [S.cast(trunk, (s * .074, 0, z), (0, 1, 0))[0][0] for z in (1.100, 1.040)]
            lows.append(tube("strap", curve(q, 6), .0145, seq, .42, 14, (0, -1, .3), rings=11, sides=6))
        a = np.linspace(-PI, PI, 40)
        p, nn = S.cast(trunk, np.stack([0 * a, 0 * a + .010, 1.128 - .036 * np.cos(a * .82)], 1), np.stack([np.sin(a), -np.cos(a), .45 + 0 * a], 1), .4)
        lows.append(tube("necklace", p + nn * .003, .0042, gold, rings=24, sides=4))
        return p, nn
    got = []
    hs = heavy(lambda: got.append(trims()))
    piece("trims", "Outfit", hs, low_tubes(lows[:2]), "trunk")
    piece("straps", "Outfit", hs, low_tubes(lows[2:]), "copy")
    p, nn = got[0]
    coins = [(q + n_ * .005 - (0, 0, .010), n_) for q, n_ in zip(p[13:-13:2], nn[13:-13:2])]
    piece("neckcoins", "Outfit", heavy(lambda: S.many("drops", coins, gold, .0085)), low_many(coins, .0085), "copy")
    c0, n0 = (v[0] for v in S.cast(top, (0, 0, 1.040), (0, -1, 0)))
    big = [(c0 + n0 * .004, n0)]
    piece("brooch", "Outfit", heavy(lambda: (S.many("brooch", big, lace, .019), S.many("stone", [(c0 + n0 * .008, n0)], gem, .011, ball=True))), low_many(big, .0195, .30, n=12), "copy", 1.5, .008, .02)

    def strands(roots, bead, m, r_low, tip=None):
        """Beads on strings: [(root, outward, length)]. Heavy beads, light strings, light coins at their ends."""
        bd, sp, lows = [], [], []
        for q0, o, ln in roots:
            k = max(int(ln / (bead * 2.35)), 1)
            q0 = q0 + o * .007
            bd += [(q0 - (0, 0, bead * 2.35 * (j + 1)), (0, 0, 1)) for j in range(k)]
            if tip:
                sp.append((q0 + o * .001 - (0, 0, bead * 2.35 * k + tip * 1.2), o + rng.normal(0, .10, 3)))
            lows.append(tube("s", [q0 - (0, 0, bead), q0 - (0, 0, bead + ln / 2), q0 - (0, 0, bead + ln)], r_low, m, rings=2 + (ln > .12), sides=4, high=False))
        hs = heavy(lambda: (S.many("beads", bd, m, bead, ball=True), S.many("coins", sp, gold, tip) if tip else None))
        return hs, low_tubes(lows), low_many(sp, tip) if tip else None
    p, nn, a = ring(top, HEM + .004, 72)
    h_, l_, c_ = strands([(q, n_, .020 + .016 * (.5 + .5 * math.cos(x * 6))) for q, n_, x in zip(p, nn, a)], .0036, gold, .0036, .0098)
    piece("fringe", "Outfit", h_, l_, "trunk", 1., .003, .008)
    piece("fringecoins", "Outfit", h_, c_, "trunk", 1., .002, .006)
    h_, l_, _ = strands([(c0 + n0 * .006 + (k * .0066, 0, -.014), n0 * (1, 1, 0), .105 - .012 * abs(k)) for k in range(-3, 4)], .0034, lace, .0036)
    piece("tassel", "Outfit", h_, l_, {"Chest": 1}, 1.2, .003, .008)
    lows = []

    def drapes():
        for s in (-1, 1):
            for k, dz in enumerate((.050, .078)):                                                    # fine chains swing from the middle to the side
                u = np.linspace(0, 1, 26)
                x, z = s * (.012 + (.128 - .004 * k) * u), HEM + .004 - dz * 4 * u * (1 - u) * (1 - .35 * u)
                p, nn = S.cast(lambda P: np.minimum(trunk(P), top(P)), np.stack([x * .55, 0 * u + .01, z], 1), np.stack([x * 7.5, 0 * u - 1, 0 * u], 1), .4)
                q = curve(p, 2) + curve(nn, 2) * .004
                S.many("drape", [(a_, b_) for a_, b_ in zip(q, curve(nn, 2))], gold, .0036, ball=True)
                lows.append(tube("drape", q, .0036, gold, rings=14, sides=4, high=False))
    hs = heavy(drapes)
    piece("drapes", "Outfit", hs, low_tubes(lows), "trunk", 1., .003, .008)

    # ---------------- skirt: as she stands
    space("fin")
    C1, C2 = lin(L["cloth"]), lin(L["cloth2"])
    gap = lambda t: np.interp(t, [0, .40, .52, 1], [0, .0, .17, .40])
    AT = {}

    def cloth(lo, hi, off, amp_k, na, ts):
        """Points, angle, height and light of the folds."""
        t = np.asarray(ts, float)[:, None]
        a = lo(t) * (1 - np.linspace(0, 1, na)[None]) + hi(t) * np.linspace(0, 1, na)[None]
        t = np.broadcast_to(t, a.shape)
        ph = a * 15 + .7 * np.sin(a * 3) + 1.8 * t
        P = skirt_at(a, t, off + np.interp(t, [0, .12, .5, 1], [0, .0025, .012, .030]) * amp_k * (np.cos(ph) + .35 * np.cos(a * 27 + 2 + t)))
        P[..., 2] += .008 * np.cos(a * 5) * t
        return P, a, t, .5 + .5 * np.cos(ph)

    def sheet(name, m, lo, hi, off, amp_k, na, low_na, low_nt, dens):
        P, a, t, f = cloth(lo, hi, off, amp_k, na, np.linspace(.005, 1, 90))
        g = (np.asarray(step(.45, 1., t), float) * (.25 + .75 * f))[..., None]
        c = C1 * (.40 + .85 * f)[..., None] * (1 - .6 * g) + C2 * .6 * g
        c = np.where((t > .945)[..., None], lin(L["metal"]) * (.55 + .5 * f)[..., None], c)
        me = bpy.data.meshes.new(name)
        me.from_pydata(P.reshape(-1, 3).tolist(), [], [(i * na + j, i * na + j + 1, (i + 1) * na + j + 1, (i + 1) * na + j) for i in range(89) for j in range(na - 1)])
        hs = heavy(lambda: S.link(me, m, c.reshape(-1, 3)))
        Q, a, t, _ = cloth(lo, hi, off, amp_k, low_na, np.concatenate([np.linspace(.005, .945, low_nt - 1), [1.]]))
        AT[name] = (a, t)
        return P, hs, piece(name, "Outfit", hs, low_grid(Q), ("cloth", a, t), dens, .006, .016)
    sheet("satin", silk, lambda t: SLIT + gap(t), lambda t: SLIT - gap(t) + 2 * PI, 0., 1., 420, 118, 14, .62)
    G, hp, _ = sheet("panel", seq2, lambda t: -.62 - .10 * t, lambda t: np.minimum(SLIT - .02 - gap(t), .40), .011, .45, 90, 22, 14, 1.25)
    edges, lows, wt = [(G[2:, 0], .0042), (G[2:, -1], .0042), (G[-1], .0060), (G[-6], .0045)], [], []

    def panel_edge():
        for q, r in edges:
            lows.append(tube("paneledge", q + (0, -.004, 0), r, gold, rings=15, sides=4))
    hs = heavy(panel_edge)
    piece("paneledge", "Outfit", hs, low_tubes(lows), "skirt")

    # ---------------- legs, shorts, shoes: as she stands
    def leg(P, s):
        g = LEG(s)
        q = curve([g["hip"], (s * .086, .006, .70), g["knee"], (s * .092, .018, .36), (s * .094, .030, .175)], 8)
        d = chain(P, q, curve([[.086], [.076], [.052], [.050], [.030]], 8)[:, 0])
        return smin(d, ell(P, (s * .093, .030, .37), (.044, .045, .090)), .03)

    def foot(P, s):
        d = chain(P, [(s * .094, .030, .165), (s * .096, -.020, .105), (s * .099, -.085, .045), (s * .101, -.138, .031)], (.030, .030, .031, .021), .02)
        return smin(d, ell(P, (s * .094, .046, .128), (.028, .030, .034)), .02)
    throat = lambda P: np.interp(P[:, 1], [-.112, -.098, -.05, .00, .04, .07], [.20, .058, .064, .092, .128, .150]).astype(F)
    both = lambda f: (lambda P: np.minimum(f(P, 1), f(P, -1)))
    legs = lambda P: smax(smax(smin(both(leg)(P), both(foot)(P), .015), P[:, 2] - F(.68), .004), throat(P) - F(.010) - P[:, 2], .003)
    hs = heavy(lambda: S.solid("legs", legs, (-.20, -.20, .0), (.20, .14, .70), skin_m, .0038, lambda P: np.broadcast_to(SKIN, (len(P), 3))))
    piece("legs", "Body", hs, thin(hs[0], 2200), "leg", .7)
    tr = lambda P: trunk(P - UP.astype(F))
    shorts = lambda P: smax(smax(smin(both(leg)(P), smax(tr(P), P[:, 2] - F(.95), .01), .05) - F(.0045), F(.640) - P[:, 2], .004), P[:, 2] - F(.93), .004)
    hs = heavy(lambda: S.solid("shorts", shorts, (-.22, -.18, .62), (.22, .20, .95), silk, .005, lambda P: np.broadcast_to(C1 * .6, (len(P), 3))))
    piece("shorts", "Outfit", hs, thin(hs[0], 900), "leg", .4)

    def shoe(P, s):
        d = smax(smin(leg(P, s), foot(P, s), .015) - F(.0055), P[:, 2] - throat(P), .003)
        sole = chain(P * A(1, 1, 1), [(s * .094, .050, .098), (s * .096, -.020, .071), (s * .099, -.085, .012), (s * .101, -.142, .009)], (.022, .018, .027, .018), .012)
        sole = smax(sole, P[:, 2] - np.interp(P[:, 1], [-.16, -.085, -.02, .05, .08], [.022, .024, .084, .110, .116]).astype(F), .003)
        d = smin(d, sole, .006)
        d = np.minimum(d, cone(P, (s * .094, .054, .100), (s * .094, .050, .004), .0185, .0085))
        d = np.minimum(d, torus(P, (s * .094, .029, .176), .0325, .0045))
        return smax(d, F(.0005) - P[:, 2], .002)
    hs = heavy(lambda: S.solid("shoes", both(shoe), (-.20, -.20, -.004), (.20, .12, .20), gold, .0028))
    piece("shoes", "Outfit", hs, thin(hs[0], 2600), "leg", 1.)

    # ---------------- hip belt
    BT = .968
    BB = lambda a: .900 - .040 * np.exp(-(a / .55) ** 2) - .024 * np.exp(-((np.abs(a) - PI) / .7) ** 2) + .010 * np.cos(a * 8)

    def cone_r(P):
        t = np.clip((F(TOPZ) - P[:, 2]) / F(TOPZ - HEMZ), 0, 1)
        r, k = np.interp(t, _t, _r).astype(F), np.interp(t, _t, _k).astype(F)
        return np.sqrt(P[:, 0] ** 2 + ((P[:, 1] - F(.012)) / k) ** 2) - r
    angb = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - F(.012)))

    def belt(P):
        d = smin(cone_r(P) * F(.8), tr(P), .02) - F(.013)
        return smax(smax(d, P[:, 2] - F(BT), .008), BB(angb(P)).astype(F) - P[:, 2], .006)
    hs = heavy(lambda: S.solid("belt", belt, (-.28, -.26, .80), (.28, .28, .99), seq, .0034))
    low = thin(hs[0], 3200)
    hipc = (0, .012)

    def lace_belt():
        for s in (-1, 1):
            for x, z, R0, tn in ((.028, .922, .023, 1.2), (.066, .934, .021, 1.2), (.034, .886, .016, 1.1), (.104, .934, .020, 1.2), (.138, .936, .017, 1.1), (.080, .900, .013, 1.1), (.120, .902, .012, 1.1)):
                swirl(belt, (s * x, z), R0, tn, s, .0044, hipc[1])
    piece("belt", "Outfit", hs + heavy(lace_belt), low, "hips", 1.4, .010, .022)
    lows = []

    def belt_trims():
        for zf, r, n in ((lambda a: 0 * a + BT - .008, .0068, 49), (lambda a: BB(a) + .007, .0062, 81)):
            p, _, _ = ring(belt, zf, 240, hipc)
            lows.append(tube("trim", shut(p), r, gold, rings=n, sides=4))
    piece("belttrims", "Outfit", heavy(belt_trims), low_tubes(lows), {"Hips": 1})
    c1, n1 = (v[0] for v in S.cast(belt, (0, .012, .926), (0, -1, 0), .5))
    big = [(c1 + n1 * .005, n1)]
    piece("beltbrooch", "Outfit", heavy(lambda: (S.many("brooch", big, lace, .024), S.many("stone", [(c1 + n1 * .010, n1)], gem, .0145, ball=True))), low_many(big, .0245, .30, n=12), {"Hips": 1}, 1.5, .008, .02)
    p, nn, a = ring(belt, lambda a: BB(a) + .004, 108, hipc)
    h_, l_, c_ = strands([(q, n_, .042 + .024 * (.5 + .5 * math.cos(x * 8 + PI))) for q, n_, x in zip(p, nn, a)], .0038, gold, .0040, .0102)
    piece("beltfringe", "Outfit", h_, l_, "fringe", 1., .003, .008)
    piece("beltcoins", "Outfit", h_, c_, "fringe", 1., .002, .006)
    for side, s in SIDES:                                                                            # long golden cords at both hips
        roots, ends = [], []
        for k in range(6):
            aa = s * (CORDA - .15 + .060 * k)
            o = np.array([math.sin(aa), -math.cos(aa), 0])
            q0 = S.cast(belt, (0, .012, .916), o, .6)[0][0]
            ln = .26 + .10 * math.sin(k / 5 * PI)
            roots.append((q0, o, ln))
        bd, lows = [], []
        for q0, o, ln in roots:
            f = lambda t: q0 + o * (.008 + .072 * t * ln / .34) - (0, 0, ln * t)
            m_ = int(ln / .0105)
            bd += [(f(j / m_), (0, 0, 1)) for j in range(m_)]
            ends.append((f(1.) - (0, 0, .010), (0, 0, 1)))
            lows.append(tube("cord", [f(t) for t in np.linspace(0, 1, 9)], .0046, gold, rings=7, sides=4, high=False))
        hs = heavy(lambda: (S.many("cord", bd, gold, .0048, ball=True), S.many("cordend", ends, gold, .0105, ball=True)))
        piece("cords" + side, "Outfit", hs, low_tubes(lows), "cord", 1., .003, .008)
        piece("cordends" + side, "Outfit", hs, low_many(ends, .0110, ball=True), "cord", 1., .003, .008)


# ================================================================================================ light meshes -> one body
def armature():
    ad = bpy.data.armatures.new("SK_Club_Dancer")
    arm = bpy.data.objects.new("Armature", ad)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, (p, h, t) in BONES.items():
        e = ad.edit_bones.new(n)
        e.head, e.tail = h, t
        e.align_roll(Vector((0, -1, 0)) if abs((t - h)[1]) < .8 * np.linalg.norm(t - h) else Vector((0, 0, 1)))
        if p:
            e.parent = ad.edit_bones[p]
    bpy.ops.object.mode_set(mode="OBJECT")
    g = LEG(1)
    arm["ball_y"], arm["heel_y"] = g["ball"][1] - g["ankle"][1], .022
    return arm


def skin_w(P):
    """The body: trunk by height, arms along their axis, fingers by the nearest one, then the skull and the lids."""
    q = P - UP
    f_ = lambda a, b, x: np.asarray(step(a, b, x), float)
    W = trunk_w(P)
    mid = f_(.115, .070, np.linalg.norm(q[:, :2] - (0, .008), axis=1))                               # the neck and what is above the collar bones
    u = np.interp(q[:, 2], [1.085, 1.148, 1.192, 1.225], range(4)) * mid
    W *= np.clip(1 - u, 0, 1)[:, None]
    for i, n in enumerate(("Neck", "Neck1", "Head")):
        W[:, IX[n]] += np.clip(1 - np.abs(u - i - 1), 0, 1)
    for side, s in SIDES:
        d = ADIR * (s, 1, 1)
        x = (q - SH[s]) @ d
        way = [SH[s], EL[s], WR[s], WR[s] + FDIR * (s, 1, 1) * .16]
        off = np.min([np.linalg.norm(q - i - np.clip(((q - i) @ (j - i)) / ((j - i) @ (j - i)), 0, 1)[:, None] * (j - i), axis=1) for i, j in zip(way, way[1:])], 0)
        mine = q[:, 0] * s > 0
        a = f_(-.040, .050, x) * np.maximum(f_(.092, .058, off), f_(.12, .20, x) * f_(.120, .095, off)) * mine
        c = f_(.040, .125, q[:, 0] * s) * f_(.985, 1.075, q[:, 2]) * (1 - a) * .85
        e = FDIR * (s, 1, 1)
        fore = f_(-.034, .034, (q - EL[s]) @ unit(d + e)) * a
        hand = f_(-.020, .018, (q - WR[s]) @ e) * a
        W *= (1 - np.maximum(a, c))[:, None]
        W[:, IX[side + "Shoulder"]] += c
        up = a * (1 - fore)
        k = f_(.215, .030, x)
        W[:, IX[side + "ArmTwist"]] += up * k
        W[:, IX[side + "Arm"]] += up * (1 - k)
        k = np.interp((q - EL[s]) @ e / .285, [.10, .45, .85], [0, 1, 2])
        for i, n in enumerate(("ForeArm", "ForeTwist1", "ForeTwist2")):
            W[:, IX[side + n]] += fore * (1 - hand) * np.clip(1 - np.abs(k - i), 0, 1)
        fs = HANDS[s][2]
        best, D_ = np.zeros(len(q), int), np.full(len(q), 9.)
        for i, (j, r) in enumerate(fs):
            dist = np.min([np.linalg.norm(q - j[m] - np.clip(((q - j[m]) @ (j[m + 1] - j[m])) / ((j[m + 1] - j[m]) @ (j[m + 1] - j[m])), 0, 1)[:, None] * (j[m + 1] - j[m]), axis=1) for m in range(3)], 0)
            best, D_ = np.where(dist < D_, i, best), np.minimum(dist, D_)
        left = hand.copy()
        for i, (j, r) in enumerate(fs):
            m_ = best == i
            sh = [f_(-.006, .010, (q - j[0]) @ unit(j[1] - j[0])), f_(-.007, .007, (q - j[1]) @ unit(j[2] - j[0])), f_(-.006, .006, (q - j[2]) @ unit(j[3] - j[1]))]
            on = [sh[0] * (1 - sh[1]), sh[0] * sh[1] * (1 - sh[2]), sh[0] * sh[1] * sh[2]]
            for k in range(3):
                w = hand * on[k] * m_ * f_(.026, .018, D_)
                W[:, IX["%sHand%s%d" % (side, FINGERS[i], k + 1)]] += w
                left -= w
        W[:, IX[side + "Hand"]] += left
    h = HC + (q - HC) / HK
    sk = np.asarray(step(1.200, 1.245, h[:, 2]), float) * (np.abs(h[:, 0]) < .20)                    # the skull does not bend
    out_ = np.linalg.norm(q[:, :2] - (0, .008), axis=1)                                              # nor does the jaw: what stands out from the neck goes with the head, low as it lies
    sk = np.maximum(sk, f_(.050, .078, out_) * f_(1.150, 1.166, h[:, 2]) * f_(.03, -.02, q[:, 1]) * (np.abs(h[:, 0]) < .20))
    W *= (1 - sk)[:, None]
    W[:, IX["Head"]] += sk
    for side, s in SIDES:
        d = h * (s, 1, 1) - EY
        r = np.linalg.norm(d, axis=1)
        w = np.asarray(step(.066, .0555, r), float) * np.asarray(step(-.004, .004, d[:, 2]), float) * np.asarray(step(.018, -.006, d[:, 1]), float) * (d[:, 0] > -.055)
        W *= (1 - w)[:, None]
        W[:, IX[side + "Lid"]] += w
    return W


def outward(me, name):
    """All faces look out of their shape."""
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    V, T = np.empty(len(me.vertices) * 3), np.empty(n * 3, int)
    me.vertices.foreach_get("co", V), me.loop_triangles.foreach_get("vertices", T)
    V = V.reshape(-1, 3)
    c = V[T.reshape(-1, 3)] - (np.array([0, .012, V[:, 2].mean()]) if "satin" in name or "panel" in name else V.mean(0))
    if np.einsum("ij,ij->i", c[:, 0], np.cross(c[:, 1], c[:, 2])).sum() < 0:
        me.flip_normals()
        return name


def arrays(ob):
    me = ob.data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    V, T, L_, M_ = np.empty(len(me.vertices) * 3), np.empty(n * 3, int), np.empty(n * 3, int), np.empty(n, int)
    me.vertices.foreach_get("co", V)
    me.loop_triangles.foreach_get("vertices", T), me.loop_triangles.foreach_get("loops", L_), me.loop_triangles.foreach_get("material_index", M_)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers[0].data.foreach_get("uv", uv)
    return V.reshape(-1, 3), T.reshape(-1, 3), uv.reshape(-1, 2)[L_].reshape(-1, 3, 2), M_


def edit(ob, fn, faces=None):
    """fn in edit mode with only those faces selected."""
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.select_all(action="SELECT" if faces is None else "DESELECT")
    if faces is not None:
        bpy.ops.object.mode_set(mode="OBJECT")
        ob.data.polygons.foreach_set("select", faces)
        ob.data.update()
        bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    fn()
    bpy.ops.object.mode_set(mode="OBJECT")


def unwrap(ob, groups):
    if not ob.data.uv_layers:
        ob.data.uv_layers.new(name="UVMap")
        for g in groups:
            edit(ob, lambda: bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=.0, scale_to_bounds=False), g)


def put_together(arm):
    """All light meshes in one, with weights, slots and packed sheets."""
    Vs, Ts, Us, Ms, Ps, Ws, b = [], [], [], [], [], [], 0
    skin = None
    todo = sorted(range(len(PIECES)), key=lambda i: PIECES[i]["W"] != "skin")
    for i in todo:
        p = PIECES[i]
        ob = p["low"]
        me = ob.data
        V = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", V)
        V = FIN[ob["space"]](V.reshape(-1, 3))
        me.vertices.foreach_set("co", V.astype(np.float32).ravel())
        me.update()
        groups = [None]
        if p["name"] == "body":                                                                      # one skin, two sheets
            c = np.array([q.center for q in me.polygons])
            top = (HC[2] + (c[:, 2] - RISE - HC[2]) / HK > 1.215) & (np.abs(c[:, 0]) < .20)
            for n in MATS:
                me.materials.append(bpy.data.materials.get(n) or bpy.data.materials.new(n))
            me.polygons.foreach_set("material_index", np.where(top, 0, 1).astype(np.int32))
            groups = [top, ~top]
        outward(me, p["name"])
        unwrap(ob, groups)
        V, T, U, M_ = arrays(ob)
        M_ = M_ if p["name"] == "body" else np.full(len(T), MATS.index(p["slot"]))
        for m in np.unique(M_):                                                                      # the sheet in metres, times what the piece is worth
            f = M_ == m
            e1, e2 = V[T[f, 1]] - V[T[f, 0]], V[T[f, 2]] - V[T[f, 0]]
            u1, u2 = U[f, 1] - U[f, 0], U[f, 2] - U[f, 0]
            k = math.sqrt((np.linalg.norm(np.cross(e1, e2), axis=1).sum()) / max(np.abs(u1[:, 0] * u2[:, 1] - u1[:, 1] * u2[:, 0]).sum(), 1e-12))
            U[f] *= k * p["dens"] * (1.5 if p["name"] == "body" and m == 0 else 1.)
        w = p["W"]
        if isinstance(w, dict):
            W = only(len(V), w)
        elif isinstance(w, tuple) and w[0] == "cloth":
            W = skirt_w(w[1], w[2])
        elif isinstance(w, tuple):                                                                   # rigid on the nearest of some bones
            W = np.zeros((len(V), len(NAMES)))
            d = np.stack([np.linalg.norm(V - BONES[n][2], axis=1) for n in w[1]], 1).argmin(1)
            W[np.arange(len(V)), [IX[w[1][k]] for k in d]] = 1
        elif w == "skin":
            W = skin_w(V)
            under = next(q["low"] for q in PIECES if q["name"] == "top")                             # what the top covers stays with the ribs, however high the arm goes
            Q = np.empty(len(under.data.vertices) * 3)
            under.data.vertices.foreach_get("co", Q)
            Q = FIN[under["space"]](Q.reshape(-1, 3))
            kd = KDTree(len(Q))
            for k, v in enumerate(Q):
                kd.insert(v, k)
            kd.balance()
            pin = np.asarray(step(.052, .022, np.array([kd.find(v)[2] for v in V])), float)[:, None]
            W = W * (1 - pin) + trunk_w(V) * pin
            skin = (V, W)
            kd = KDTree(len(V))
            for k, v in enumerate(V):
                kd.insert(v, k)
            kd.balance()
        elif w == "copy":
            W = np.stack([np.mean([skin[1][k] for _, k, _ in kd.find_n(v, 8)], 0) for v in V])
        elif w == "trunk":
            W = trunk_w(V)
        elif w == "hair":
            W = hair_w(V)
        elif w == "leg":
            W = leg_w(V)
        elif w == "hips":
            W = only(len(V), {"Hips": 1})
        elif w == "skirt":
            t = (TOPZ - V[:, 2]) / (TOPZ - HEMZ)
            W = skirt_w(np.arctan2(V[:, 0], -(V[:, 1] - .012) / np.interp(t, _t, _k)), t)
        elif w == "fringe":
            W = ring_w(np.arctan2(V[:, 0], -(V[:, 1] - .012) / .85), FRA, ["Fringe%d" % k for k in range(NFR)])
        elif w == "cord":
            W = np.zeros((len(V), len(NAMES)))
            side = "Left" if V[:, 0].mean() > 0 else "Right"
            u = np.interp(-V[:, 2], [-(x + y) / 2 for x, y in zip(CORDZ, CORDZ[1:])], range(3))
            for k in range(3):
                W[:, IX["%sCord%d" % (side, k + 1)]] = np.clip(1 - np.abs(u - k), 0, 1)
        Vs.append(V), Ts.append(T + b), Us.append(U), Ms.append(M_), Ps.append(np.full(len(T), i)), Ws.append(W)
        b += len(V)
    for p in PIECES:
        bpy.data.objects.remove(p["low"])
    V, T, U, M_, P_, W = (np.concatenate(x) for x in (Vs, Ts, Us, Ms, Ps, Ws))
    print("[G284] %d triangles, %d corners: %s" % (len(T), len(V), {PIECES[i]["name"]: int((P_ == i).sum()) for i in range(len(PIECES))}), flush=True)
    me = bpy.data.meshes.new("SK_Club_Dancer")
    me.from_pydata(V.tolist(), [], T.tolist())
    for n in MATS:
        me.materials.append(bpy.data.materials.new("MI_Club_Dancer_" + n))
    me.polygons.foreach_set("material_index", M_.astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(T), bool))
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", U.astype(np.float32).ravel())
    me.attributes.new("piece", "INT", "FACE").data.foreach_set("value", P_.astype(np.int32))
    ob = bpy.data.objects.new("SK_Club_Dancer", me)
    bpy.context.scene.collection.objects.link(ob)
    for m, n in enumerate(MATS):
        edit(ob, lambda: bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=6 / SIZE[n] / 2, shape_method="CONCAVE" if n != "Outfit" else "AABB"), M_ == m)
        _, _, u, _ = arrays(ob)
        u = u[M_ == m]
        a = np.abs(np.cross(u[:, 1] - u[:, 0], u[:, 2] - u[:, 0])).sum() / 2
        print("[G284] sheet %s: %.0f%% used, from %s to %s" % (n, a * 100, u.min((0, 1)).round(3), u.max((0, 1)).round(3)), flush=True)
    big = np.sort(W, 1)[:, -8:-7]
    W = np.where((W >= big) & (W > .004), W, 0)
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    for i, n in enumerate(NAMES):
        g = ob.vertex_groups.new(name=n)
        for v in np.nonzero(W[:, i])[0]:
            g.add([int(v)], float(W[v, i]), "REPLACE")
    # the engine turns the normals she stands with; the folded lid takes those of the shut eye, or it is black in every blink
    def normals(P):
        n = np.zeros_like(P)
        f = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
        for k in range(3):
            np.add.at(n, T[:, k], f)
        return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)

    N, shut, back = normals(V), V.copy(), np.repeat(np.eye(3)[None], len(V), 0)
    c, d = math.cos(math.radians(55)), math.sin(math.radians(55))
    R = np.array([[1, 0, 0], [0, c, -d], [0, d, c]])
    for n in ("LeftLid", "RightLid"):
        w = W[:, IX[n]][:, None]
        o = np.asarray(BONES[n][1], float)
        shut += w * ((V - o) @ R.T + o - V)
        back += w[:, :, None] * (R - np.eye(3))
    lid = W[:, IX["LeftLid"]] + W[:, IX["RightLid"]] > .01
    N[lid] = np.einsum("nij,nj->ni", np.linalg.inv(back[lid]), normals(shut)[lid])
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    me.normals_split_custom_set_from_vertices(N.tolist())
    print("[G284] %d corners take the normals of the shut eye" % lid.sum())
    ob.parent = arm
    ob.modifiers.new("Armature", "ARMATURE").object = arm
    return ob


def veil(ob):
    """The skirt is chiffon: lined to a little above the knee, sheer below it, the golden hem dense. A material of its own on the outfit's sheet; how dense it is stands in the corners' green."""
    import json
    me = ob.data
    me.materials.append(bpy.data.materials.new("MI_Club_Dancer_Veil"))
    pc, m = np.empty(len(me.polygons), np.int32), np.empty(len(me.polygons), np.int32)
    me.attributes["piece"].data.foreach_get("value", pc), me.polygons.foreach_get("material_index", m)
    m[pc == [p["name"] for p in json.loads(ob["pieces"])].index("satin")] = len(MATS)
    me.polygons.foreach_set("material_index", m)
    z = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", z)
    z = z[2::3]
    d = np.maximum(step(LINING[1], LINING[0], z), step(.158, .150, z)).astype(np.float32)
    me.attributes.new("dense", "FLOAT", "POINT").data.foreach_set("value", d)
    v = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", v)
    me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER").data.foreach_set("color", np.stack([0 * d, d, 0 * d, 0 * d + 1], 1)[v].ravel())      # green: for the engine


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    shapes(OPT.get("who", "mor"))
    for o in S.ROOT[0].children:                                                                     # the heavy ones as she stands
        me = o.data
        V = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", V)
        me.vertices.foreach_set("co", FIN[o["head"]](V.reshape(-1, 3).astype(float)).astype(np.float32).ravel())
        me.update()
        outward(me, o.name)
    for p in PIECES:
        for h in p["highs"]:
            h["pieces"] = (h.get("pieces", "") + "," + p["name"]).strip(",")
    arm = armature()
    names = [dict(name=p["name"], ext=p["ext"], far=p["far"]) for p in PIECES]
    ob = put_together(arm)
    import json
    ob["pieces"] = json.dumps(names)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SAVE, "stage.blend"), compress=True)
    veil(ob)
    export(ob, arm, os.path.join(G50, "SK_Club_Dancer.fbx"))
    for o in list(bpy.data.objects):
        if o not in (ob, arm):
            bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SAVE, "dancer.blend"))


def export(ob, arm, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True), arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z",
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", colors_type="LINEAR", path_mode="STRIP")


# ================================================================================================ the sheets
def bake():
    import json
    bpy.ops.wm.open_mainfile(filepath=os.path.join(SAVE, "stage.blend"))
    sc = bpy.context.scene
    ob = bpy.data.objects["SK_Club_Dancer"]
    sc.render.engine = "CYCLES"
    K.gpu(sc)
    sc.render.bake.use_selected_to_active, sc.render.bake.margin, sc.render.bake.use_clear = True, 0, False
    sc.render.bake.normal_g = "NEG_Y"
    V, T, U, M_ = arrays(ob)
    pc = np.empty(len(T), np.int32)
    ob.data.attributes["piece"].data.foreach_get("value", pc)
    info = json.loads(ob["pieces"])
    highs = [o for o in bpy.data.objects if o.get("pieces") and o is not ob]
    # what each heavy material shows: its colour, or (free, roughness, metal)
    emit = {}
    for m in {s.material for h in highs for s in h.material_slots}:
        nt = m.node_tree
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        e1, e2 = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeEmission")
        c = b.inputs["Base Color"]
        if c.is_linked:
            nt.links.new(c.links[0].from_socket, e1.inputs[0])
        else:
            e1.inputs[0].default_value = c.default_value
        e2.inputs[0].default_value = (1, b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, 1)
        emit[m.name] = (nt, out, dict(BC=e1, RM=e2, N=b))
    low_m = {}
    for n in MATS:
        m = bpy.data.materials.new("bake_" + n)
        m.use_nodes = True
        low_m[n] = (m, m.node_tree.nodes.new("ShaderNodeTexImage"))
        m.node_tree.nodes.active = low_m[n][1]
    # pieces that lie well apart are painted together: few runs instead of one per piece
    kds, groups = [], []
    for i in range(len(info)):
        q = V[np.unique(T[pc == i])]
        kd = KDTree(len(q))
        for k, v in enumerate(q):
            kd.insert(v, k)
        kd.balance()
        kds.append((kd, q))
    apart = lambda i, j: min(kds[j][0].find(v)[2] for v in kds[i][1][::max(1, len(kds[i][1]) // 400)]) > .05
    for i, p in enumerate(info):
        own = p["name"] in ("satin", "panel", "paneledge", "locks")
        g = None if own else next((g for g in groups if info[g[1][0]]["name"] not in ("satin", "panel", "paneledge", "locks") and g[0] == (p["ext"], p["far"]) and all(apart(i, j) and apart(j, i) for j in g[1])), None)
        if g:
            g[1].append(i)
        else:
            groups.append(((p["ext"], p["far"]), [i]))
    print("[G284] painted in %d runs: %s" % (len(groups), [[info[i]["name"] for i in g[1]] for g in groups]), flush=True)
    lows = []
    for _, g in groups:
        f = np.isin(pc, g)
        ids, inv = np.unique(T[f], return_inverse=True)
        me = bpy.data.meshes.new("b")
        me.from_pydata(V[ids].tolist(), [], inv.reshape(-1, 3).tolist())
        me.polygons.foreach_set("use_smooth", np.ones(int(f.sum()), bool))
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", U[f].astype(np.float32).ravel())
        used = np.unique(M_[f])
        for n in used:
            me.materials.append(low_m[MATS[n]][0])
        me.polygons.foreach_set("material_index", np.searchsorted(used, M_[f]).astype(np.int32))
        o = bpy.data.objects.new("b", me)
        sc.collection.objects.link(o)
        lows.append(o)
    joined = []                                                                                      # one heavy object per run: rays ask only one
    for _, g in groups:
        want = {info[i]["name"] for i in g}
        hs = [h for h in highs if want & set(h["pieces"].split(","))]
        cp = []
        for h in hs:
            o = bpy.data.objects.new("h", h.data.copy())
            sc.collection.objects.link(o)
            cp.append(o)
        bpy.ops.object.select_all(action="DESELECT")
        for o in cp:
            o.select_set(True)
        bpy.context.view_layer.objects.active = cp[0]
        if len(cp) > 1:
            bpy.ops.object.join()
        joined.append(cp[0])
    for h in highs:
        bpy.data.objects.remove(h)
    highs = joined
    ob.hide_render = True
    done = {}
    for kind in ("BC", "RM", "N", "AO"):
        im = {}
        for n in MATS:
            im[n] = bpy.data.images.new("%s_%s" % (n, kind), SIZE[n], SIZE[n], alpha=True, float_buffer=True)
            im[n].colorspace_settings.name = "Non-Color"
            im[n].pixels.foreach_set(np.zeros(SIZE[n] ** 2 * 4, np.float32))
            low_m[n][1].image = im[n]
        if kind != "AO":
            for nt, out, d in emit.values():
                nt.links.new(d[kind].outputs[0], out.inputs[0])
            sc.cycles.samples = 6
            for (ext, far), g, low, hs in ((*g, o, [h]) for g, o, h in zip(groups, lows, highs)):
                for h in highs:
                    h.hide_render = h not in hs
                for o in lows:
                    o.hide_render = o is not low
                bpy.ops.object.select_all(action="DESELECT")
                for h in hs:
                    h.select_set(True)
                low.select_set(True)
                bpy.context.view_layer.objects.active = low
                sc.render.bake.cage_extrusion, sc.render.bake.max_ray_distance = ext, far
                t0 = time.time()
                bpy.ops.object.bake(type="NORMAL" if kind == "N" else "EMIT")
                if "slow" in ARGS:
                    print("[G284]   %s %s %.0f s" % (kind, info[g[0]]["name"], time.time() - t0), flush=True)
        else:                                                                                        # shade from the light body itself; what moves (skirt, hair) does not darken the skin
            for h in highs:
                h.hide_render = True
            sc.render.bake.use_selected_to_active = False
            sc.cycles.samples = 32
            sc.world = sc.world or bpy.data.worlds.new("w")
            sc.world.light_settings.distance = .22
            moves = {"satin", "panel", "paneledge", "locks"}
            kinds = [{info[i]["name"] for i in g[1]} for g in groups]
            for i, low in enumerate(lows):
                own = bool(kinds[i] & moves)
                for j, o in enumerate(lows):
                    o.hide_render = not (j == i or own or not kinds[j] & moves)
                bpy.ops.object.select_all(action="DESELECT")
                low.select_set(True)
                bpy.context.view_layer.objects.active = low
                bpy.ops.object.bake(type="AO")
        for n in MATS:
            a = np.empty(SIZE[n] ** 2 * 4, np.float32)
            im[n].pixels.foreach_get(a)
            done[n, kind] = a.reshape(SIZE[n], SIZE[n], 4)
        print("[G284] baked", kind, flush=True)
    for n in MATS:
        full = lambda k: K.pad(done[n, k][:, :, :3], done[n, k][:, :, 3] > .5, 6)
        c = np.clip(full("BC"), 0, 1)
        c = np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)
        rm, ao = full("RM"), np.clip(full("AO")[:, :, :1], 0, 1)
        if n == "Head":                                                                              # the lid is baked folded up; its fold must not stay black when it shuts
            ao = np.maximum(ao, .80)
        base = os.path.join(G50, "Textures", "T_Club_Dancer_%s_" % n)
        K.save_png(c, base + "BC.png")
        K.save_png(np.concatenate([.25 + .75 * ao, rm[:, :, 1:3]], 2), base + "ORM.png")
        v = full("N") * 2 - 1
        K.save_png(v / np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-6) * .5 + .5, base + "N.png")
        print("[G284] sheet %s: %.0f%% painted" % (n, (done[n, "BC"][:, :, 3] > .5).mean() * 100), flush=True)


def dress():
    """The baked sheets on the light body, for pictures here."""
    for n in MATS:
        m = bpy.data.materials["MI_Club_Dancer_" + n]
        K.textured(m, {k: os.path.join(G50, "Textures", "T_Club_Dancer_%s_%s.png" % (n, k)) for k in ("BC", "N", "ORM")})
    m = bpy.data.materials["MI_Club_Dancer_Veil"]
    K.textured(m, {k: os.path.join(G50, "Textures", "T_Club_Dancer_Outfit_%s.png" % k) for k in ("BC", "N", "ORM")})
    nt = m.node_tree
    at, lw, r, mx = (nt.nodes.new("ShaderNode" + k) for k in ("Attribute", "LayerWeight", "MapRange", "Math"))
    at.attribute_name, mx.operation = "dense", "MAXIMUM"
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = SHEER
    nt.links.new(lw.outputs["Facing"], r.inputs["Value"]), nt.links.new(r.outputs[0], mx.inputs[0]), nt.links.new(at.outputs["Fac"], mx.inputs[1])
    nt.links.new(mx.outputs[0], next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED").inputs["Alpha"])


def look(out, views, mid, height):
    sc = bpy.context.scene
    ob = bpy.data.objects["SK_Club_Dancer"]
    dress()
    K.studio(sc)
    sc.cycles.samples = 32
    st = height * float(OPT.get("gap", .62))
    for i, y in enumerate(views):
        o = bpy.data.objects.new("v", ob.data)
        sc.collection.objects.link(o)
        o.matrix_world = Matrix.Translation((i * st, 0, 0)) @ Matrix.Rotation(math.radians(y), 4, "Z")
    ob.hide_render = True
    W = st * len(views)
    for o in list(sc.objects):
        if o.type == "LIGHT":
            o.location.x += W / 2 - st / 2
            o.data.energy *= 1.6
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.ortho_scale = "ORTHO", max(W, height)
    cam.location, cam.rotation_euler = (W / 2 - st / 2, -6, mid), (math.radians(90), 0, 0)
    q = 1900 / max(W, height)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = int(W * q), int(height * q), out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "mesh" in ARGS:
        build()
    if "bake" in ARGS:
        bake()
    if "look" in OPT:
        bpy.ops.wm.open_mainfile(filepath=os.path.join(SAVE, "dancer.blend"))
        m_, h_ = map(float, OPT.get("at", ".9,1.9").split(","))
        look(OPT["look"], [float(q) for q in OPT.get("views", "0,40,90,180").split(",")], m_, h_)
    print("[G284] done", flush=True)
