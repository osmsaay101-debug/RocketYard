"""
G-273: the dancer's five sheets (skin of the head, skin of the body, costume, hair, eyes), painted from her shape in Saved/G273/dancer.blend.

  blender -b --factory-startup -P Tools/Blender/paint_dancer_g273.py -- [head] [body] [outfit] [hair] [eyes] [look=<png>] [views=..] [at=<middle>,<height>] [gap=..]

-> SourceArt/Art/Characters/G50/Textures/T_Club_Dancer_<sheet>_{BC,N,ORM}.png     ORM alpha = bare skin (M_Character_G50)
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import build_dancer_g273 as D
from character_kit_g50 import fbm, hexc, pad, save_png, vnoise

TEX = os.path.join(D.G50, "Textures")
step, bell, unit = D.step, D.bell, D.unit
F = np.float32
mix = lambda a, b, t: a + (b - a) * np.asarray(t)[..., None]
SKIN, GOLD, GOLD_D, GOLD_L = hexc("#DDA47F"), hexc("#D9A23A"), hexc("#7A4A12"), hexc("#FFE08A")
RUBY, RUBY_D, RUBY_L = hexc("#A3102F"), hexc("#4C0618"), hexc("#D0304C")


def normal_of(h):
    """Height in texels, row 0 at the bottom -> normal picture (green down, as Unreal wants it)."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    n = np.stack([-dx, dy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5


def write(name, col, h, ao, ro, me, skin=None, known=None):
    os.makedirs(TEX, exist_ok=True)
    n = normal_of(h)
    orm = np.stack([ao, ro, me, np.zeros_like(ro) if skin is None else skin], -1)
    if known is not None:
        n = np.where(known[..., None], n, [.5, .5, 1])
        col, orm = pad(col.astype(F), known), pad(orm.astype(F), known)
    for k, a in (("BC", col), ("N", n), ("ORM", orm)):
        save_png(a.astype(F), os.path.join(TEX, "T_Club_Dancer_%s_%s.png" % (name, k)))
    print("[G273] painted", name, col.shape, flush=True)


# ------------------------------------------------------------------------------------------------ skin: from the shape
def shape():
    me = bpy.data.objects["SK_Club_Dancer"].data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    V, N = np.empty(len(me.vertices) * 3), np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V), me.vertices.foreach_get("normal", N)
    T, L, m = np.empty(n * 3, int), np.empty(n * 3, int), np.empty(n, int)
    me.loop_triangles.foreach_get("vertices", T), me.loop_triangles.foreach_get("loops", L), me.loop_triangles.foreach_get("material_index", m)
    uv = np.empty(len(me.loops) * 2)
    me.uv_layers[0].data.foreach_get("uv", uv)
    return V.reshape(-1, 3), N.reshape(-1, 3), T.reshape(-1, 3), uv.reshape(-1, 2)[L].reshape(-1, 3, 2), m


def occlusion(V, N, T, use, use_f):
    tree = BVHTree.FromPolygons([Vector(p) for p in V], [tuple(int(q) for q in t) for t in T[use_f]])
    r = np.random.default_rng(1)
    d = unit(r.normal(size=(40, 3)))
    ao = np.ones(len(V))
    for i in use:
        q = d + N[i] * 1.02
        hit = sum(tree.ray_cast(Vector(V[i] + N[i] * .0015), Vector(w), .09)[0] is not None for w in q)
        ao[i] = 1 - hit / 40
    for _ in range(3):                                                                               # evened out over the neighbours
        s, c = ao.copy(), np.ones(len(V))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            np.add.at(s, T[:, a], ao[T[:, b]]), np.add.at(s, T[:, b], ao[T[:, a]])
            np.add.at(c, T[:, a], 1), np.add.at(c, T[:, b], 1)
        ao = s / c
    return ao


def raster(S, U, att):
    """att (triangles, 3, k) spread over an S x S sheet. -> picture (S, S, k), known"""
    out, known, near = np.zeros((S, S, att.shape[2]), F), np.zeros((S, S), bool), np.full((S, S), 9., F)
    U = U * S
    for t, a in zip(U, att):
        x0, y0 = np.maximum(np.floor(t.min(0)).astype(int) - 1, 0)
        x1, y1 = np.minimum(np.ceil(t.max(0)).astype(int) + 1, S)
        d = (t[1, 1] - t[2, 1]) * (t[0, 0] - t[2, 0]) + (t[2, 0] - t[1, 0]) * (t[0, 1] - t[2, 1])
        if abs(d) < 1e-7 or x1 <= x0 or y1 <= y0:
            continue
        X, Y = np.arange(x0, x1) + .5 - t[2, 0], (np.arange(y0, y1) + .5 - t[2, 1])[:, None]
        b0 = ((t[1, 1] - t[2, 1]) * X + (t[2, 0] - t[1, 0]) * Y) / d
        b1 = ((t[2, 1] - t[0, 1]) * X + (t[0, 0] - t[2, 0]) * Y) / d
        B = np.stack([b0, b1, 1 - b0 - b1], -1)
        o = np.maximum(-B.min(-1), 0) * math.sqrt(abs(d))
        w = near[y0:y1, x0:x1]
        m = (o < .9) & (o < w)
        if m.any():
            w[m] = o[m]
            out[y0:y1, x0:x1][m] = B[m] @ a
            known[y0:y1, x0:x1] |= m
    return out, known


def skin_col(P, blush):
    v, f = fbm(P, 16, 3, 28), vnoise(P, 700, 40)
    b = SKIN * (1 + .05 * (vnoise(P, 95, 38) - .5) + .05 * (f - .5))[:, None]
    c = mix(b, b * [1.05, 1.03, 1.0], step(.5, .75, v) * .7)
    c = mix(c, b * [.95, .87, .82], step(.48, .25, v) * .4)
    return mix(c, hexc("#C4503C"), np.clip(blush, 0, 1))


def seg(P, a, b):
    """Distance to the piece a-b in the face's front view (x, z), and how far along it."""
    p, a, b = P[:, [0, 2]], np.asarray(a), np.asarray(b)
    t = np.clip((p - a) @ (b - a) / ((b - a) ** 2).sum(), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * (b - a), axis=1), t


def curve(P, pts):
    """Signed distance above a polyline over |x| (front view), the way along it 0..1."""
    pts = np.asarray(pts, float)
    x = np.abs(P[:, 0])
    z = np.interp(x, pts[:, 0], pts[:, 1])
    sl = np.gradient(pts[:, 1], pts[:, 0])
    return (P[:, 2] - z) / np.sqrt(1 + np.interp(x, pts[:, 0], sl) ** 2), (x - pts[0, 0]) / (pts[-1, 0] - pts[0, 0])


def smooth_pts(p, n=40):
    q = D.spline([(a, b, 0) for a, b in p], n)
    return q[np.argsort(q[:, 0]), :2]


def head(sh):
    V, N, T, U, m = sh
    f = m == 0
    S = 2048
    ao = occlusion(V, N, T, np.unique(T[f]), m < 2)
    img, kn = raster(S, U[f] - [0, 0], np.concatenate([V, N, ao[:, None]], 1)[T[f]])
    P, O = img[kn][:, :3].astype(float), img[kn][:, 6]
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]
    front = step(-.045, -.065, y)
    blush = .30 * bell(np.linalg.norm((np.stack([x, z], 1) - (.047, 1.632)) / (.021, .015), axis=1), 0, 1) * front + .16 * bell(np.linalg.norm((P - (0, -.121, 1.634)) / .012, axis=1), 0, 1) + .25 * step(.066, .080, x) * step(-.03, 0, y) * step(1.60, 1.62, z)
    col = skin_col(P, blush)
    # light and shade of make-up: under the cheekbone, along the nose, on the ridge
    col = mix(col, col * [.72, .60, .54], .42 * bell(np.linalg.norm((np.stack([x, z], 1) - (.057, 1.612)) @ np.array([[.8, .6], [-.6, .8]]) / (.007, .022), axis=1), 0, 1) * front)
    col = mix(col, np.minimum(col * [1.12, 1.12, 1.10], 1), .55 * bell(x, 0, .0045) * step(1.632, 1.64, z) * step(1.672, 1.662, z) * front + .45 * bell(np.linalg.norm((np.stack([x, z], 1) - (.050, 1.648)) / (.012, .006), axis=1), 0, 1) * front)
    ro = .50 + .05 * (vnoise(P, 400, 3) - .5)
    ro -= .08 * bell(np.linalg.norm((np.stack([x, z], 1) - (.050, 1.648)) / (.014, .008), axis=1), 0, 1) * front
    h = .25 * (vnoise(P, 1500, 9) - .5) + .10 * (vnoise(P, 700, 8) - .5)
    # eye shadow, liner: from the opening's own edges
    upl = smooth_pts([(.0135, 1.6640), (.0190, 1.6735), (.0265, 1.6778), (.0345, 1.6770), (.0415, 1.6720), (.0462, 1.6672)])
    low = smooth_pts([(.0135, 1.6640), (.0200, 1.6618), (.0290, 1.6608), (.0380, 1.6625), (.0462, 1.6672)])
    du, tu = curve(P, upl)
    dl, tl = curve(P, low)
    in_ = step(.0125, .0150, x) * step(.0560, .0480, x) * front
    lid = in_ * step(-.004, .0, du) * step(.0125, .001, du)
    col = mix(col, hexc("#6A2C2E"), .62 * lid * (.55 + .45 * tu.clip(0, 1)))
    col = mix(col, hexc("#E0A860"), .45 * in_ * bell(du, .0035, .003) * bell(x, .026, .007))
    ro = ro - .10 * lid
    col = mix(col, hexc("#7A3B34"), .38 * in_ * bell(dl, -.0022, .0024) * step(.2, .8, tl))
    line = in_ * step(.0480, .0462, x) * np.maximum(step(.0022, .0010, du) * step(-.0050, -.0034, du) * step(.02, .25, tu), .28 * step(-.0014, -.0004, dl) * step(.0030, .0012, dl) * step(.45, .85, tl))
    wd, wt = seg(np.stack([x, y, z], 1), (.0445, 1.6695), (.0510, 1.6742))
    line = np.maximum(line, .8 * step(.0011, .0004, wd - .0006 * (1 - wt)) * front)
    col = mix(col, hexc("#150C0C"), .94 * line)
    # brows: an arch of single hairs
    bp = smooth_pts([(.0110, 1.6845), (.0200, 1.6882), (.0320, 1.6915), (.0430, 1.6902), (.0555, 1.6840)])
    db, tb = curve(P, bp)
    half = np.interp(tb, [0, .12, .5, .8, 1], [.0024, .0040, .0038, .0026, .0006])
    area = step(1.0, .55, np.abs(db) / half) * step(-.03, .04, tb) * step(1.02, .95, tb) * front
    k = np.interp(tb, [0, .3, 1], [1.2, .45, .15])
    hairs = vnoise(np.stack([(x - db * k) * 1900, db * 160, 0 * x], 1), 1, 77)
    col = mix(col, hexc("#2A1510"), area * (.66 + .28 * step(.30, .62, hairs)))
    h += .8 * area * (hairs - .5)
    # lips
    lu = smooth_pts([(0, 1.6072), (.0060, 1.6096), (.0110, 1.6082), (.0180, 1.6040), (.0258, 1.6014)])
    lo = smooth_pts([(0, 1.5890), (.0080, 1.5895), (.0150, 1.5928), (.0210, 1.5974), (.0258, 1.6014)])
    a, _ = curve(P, lu)
    b, _ = curve(P, lo)
    lips = step(.0006, -.0006, a) * step(-.0006, .0006, b) * step(.0266, .0252, x) * step(-.080, -.086, y)
    lt = mix(np.broadcast_to(hexc("#B5283A"), col.shape), hexc("#7E1526"), np.maximum(step(-.0030, 0, a), step(.0030, 0, b)) * .55)
    lt = mix(lt, hexc("#4C0C16"), .8 * bell(z, 1.5995 + 3.0 * np.maximum(x - .008, 0) ** 2 * 2 + .0006 * np.cos(x * 200), .0009))
    lt = mix(lt, hexc("#D8606A"), .30 * bell(z, 1.5945, .0022) * bell(x, 0, .010))
    col = mix(col, lt, lips * .92)
    ro = ro + (.30 - ro) * lips
    h += lips * .7 * (vnoise(np.stack([x * 1500, z * 120, 0 * x], 1), 1, 5) - .5)
    nostril = bell(np.linalg.norm((P - np.stack([np.sign(P[:, 0]) * .0065, 0 * x - .107, 0 * x + 1.6235], 1)) / (.0040, .006, .0026), axis=1), 0, .9)
    col = mix(col, hexc("#4A1E18"), .75 * nostril)
    col = col * (.62 + .38 * step(.15, .85, O))[:, None] ** [.7, 1., 1.05]
    put = lambda v, d=0.: (lambda q: (q.__setitem__(kn, v), q)[1])(np.full((S, S) + np.shape(v)[1:], d, F))
    write("Head", put(col), put(h), put(np.clip(.25 + .85 * O, 0, 1), 1.), put(ro, .5), put(0 * x), put(1 - np.maximum(lips * .7, line)), kn)


def body(sh):
    V, N, T, U, m = sh
    f = m == 1
    S = 2048
    ao = occlusion(V, N, T, np.unique(T[f]), m < 2)
    U = U[f] - np.floor(U[f].mean(1, keepdims=True))
    img, kn = raster(S, U, np.concatenate([V, N, ao[:, None]], 1)[T[f]])
    P, Nn, O = img[kn][:, :3].astype(float), unit(img[kn][:, 3:6].astype(float)), img[kn][:, 6]
    arm = bpy.data.objects["Armature"].data.bones
    J = {b.name: (np.array(b.head_local), np.array(b.tail_local)) for b in arm}
    blush = np.zeros(len(P))
    for s in ("Left", "Right"):
        for n, r, q in (("ForeArm", .030, .16), ("Leg", .05, .14)):
            blush += q * bell(np.linalg.norm(P - J[s + n][0], axis=1), 0, r)
        for g in D.FINGERS:
            for k in (1, 2, 3):
                blush += .10 * bell(np.linalg.norm(P - J["%sHand%s%d" % (s, g, k)][0], axis=1), 0, .010)
            blush += .22 * bell(np.linalg.norm(P - J["%sHand%s3" % (s, g)][1], axis=1), 0, .012)
        blush += .16 * bell(np.linalg.norm(P - J[s + "ToeBase"][1], axis=1), 0, .035)
    col = skin_col(P, blush)
    ro = .50 + .05 * (vnoise(P, 400, 3) - .5)
    h = .22 * (vnoise(P, 1300, 9) - .5)
    skin = np.ones(len(P))
    # nails: polished in the colour of the costume
    nails = np.zeros(len(P))
    for s in ("Left", "Right"):
        w0 = J[s + "Hand"][0]
        for g in D.FINGERS:
            a, b = J["%sHand%s3" % (s, g)]
            d = b - a
            L = np.linalg.norm(d)
            d = d / L
            across = J[s + "HandIndex1"][0] - J[s + "HandPinky1"][0]
            up = unit(np.cross(across, d)[None])[0]
            if up[2] < 0 and g != "Thumb":
                up = -up
            if g == "Thumb":
                up = unit((np.cross(d, np.cross(up if up[2] > 0 else -up, d)) + unit(across[None])[0] * .9)[None])[0]
                up = unit((up - d * (up @ d))[None])[0]
            r = P - a
            t, side = r @ d / L, r @ np.cross(d, up)
            wide = .0052 if g == "Thumb" else .0044
            e = np.sqrt(((t - .78) / .34) ** 4 + (side / wide) ** 4)
            nails = np.maximum(nails, step(1.05, .92, e) * step(.35, .6, Nn @ up) * (np.linalg.norm(r, axis=1) < .04))
        # toe nails: on top of the front of each toe
        toe = (P[:, 2] > .004) & (P[:, 2] < .032) & (P[:, 0] * (1 if s == "Left" else -1) > 0) & (P[:, 1] < -.14)
        if toe.any():
            q = P[toe]
            nails[toe] = np.maximum(nails[toe], 0 * q[:, 0])
    col = mix(col, RUBY * .9, nails)
    ro = ro + (.18 - ro) * nails
    h += 1.6 * nails
    skin = skin * (1 - nails)
    col = col * (.62 + .38 * step(.15, .85, O))[:, None] ** [.7, 1., 1.05]
    put = lambda v, d=0.: (lambda q: (q.__setitem__(kn, v), q)[1])(np.full((S, S) + np.shape(v)[1:], d, F))
    write("Body", put(col), put(h), put(np.clip(.25 + .85 * O, 0, 1), 1.), put(ro, .5), put(0 * ro), put(skin), kn)


# ------------------------------------------------------------------------------------------------ the costume: drawn flat
class Cloth:
    """A field of the costume's sheet with its own ground, gold work and stones. X, Y in metres."""
    def __init__(self, X, Y, px, shade=1.):
        self.X, self.Y, self.px = X, Y, px
        P = np.stack([X, Y, 0 * X], -1).reshape(-1, 3)
        n = fbm(P, 9, 3, 4).reshape(X.shape)
        w = np.sin(X * 2 * np.pi / .0011) * np.sin(Y * 2 * np.pi / .0011)
        self.col = mix(np.broadcast_to(RUBY, X.shape + (3,)), RUBY_D, .30 * step(.55, .30, n)) * np.asarray(shade * (1 + .04 * w))[..., None]
        self.h, self.ro, self.me = .25 * w, np.full(X.shape, .40) + .06 * (n - .5), np.zeros(X.shape)

    def gold(self, d, r, high=2.2, tint=None, me=1.):
        """Gold where the distance d stays under r: round, with darker edges."""
        t = np.clip(1 - d / r, 0, 1)
        m = np.clip((r - d) / self.px + .5, 0, 1)
        dome = np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))
        edge = np.clip(1 - (d - r) / (3.5 * self.px), 0, 1) * (d > r)
        self.col = self.col * (1 - .45 * edge)[..., None]
        c = mix(np.broadcast_to(GOLD_D if tint is None else tint * .35, self.X.shape + (3,)), GOLD if tint is None else tint, step(0, .55, dome))
        c = mix(c, GOLD_L if tint is None else np.minimum(tint * 1.7 + .12, 1), .55 * step(.75, 1, dome))
        self.col = mix(self.col, c, m)
        self.h = self.h + (high * dome + .4) * m
        self.ro = self.ro + ((.26 if me else .10) - self.ro) * m
        self.me = self.me + (me - self.me) * m

    def gem(self, d, r, tint=hexc("#0E8F86")):
        self.gold(np.abs(d - r) - .0004, r * .22 + .0006, 2.0)
        self.gold(d, r * .84, 3.5, tint, 0.)


def cell(x, w):
    return (x / w + .5) % 1 * w - w / 2


def flower(X, Y, r, n=6, turn=0.):
    """Distance-like field of a flower with n petals of length r (below 0 inside the petals)."""
    a, q = np.arctan2(Y, X) + turn, np.hypot(X, Y)
    return q - r * (.62 + .38 * np.cos(n * a))


def vine(c, X, Y, wave, amp, leaf):
    """A running tendril with leaves on both sides."""
    ph = X / wave * 2 * np.pi
    slope = amp * 2 * np.pi / wave
    c.gold(np.abs(Y - amp * np.sin(ph)) / np.sqrt(1 + (slope * np.cos(ph)) ** 2), .0011, 1.4)
    for s in (1, -1):
        for off in (.10, .32):
            x0 = cell(X - (.25 * s + (off - .21) * .9) * wave, wave)
            y0 = Y - s * amp * .25
            ang = s * (.9 if off < .2 else 2.2)
            u, v = x0 * math.cos(ang) + y0 * math.sin(ang), -x0 * math.sin(ang) + y0 * math.cos(ang)
            e = np.hypot((u) / leaf, v / (leaf * .40)) - 1
            c.gold(np.maximum(e, 0) * leaf * .4 + np.minimum(e, 0) * 0 + (e < 0) * (1 + e) * leaf * .30, leaf * .36, 1.6)


def outfit(_):
    S = 4096
    sheet = dict(col=np.tile(RUBY_D.astype(F), (S, S, 1)), h=np.zeros((S, S), F), ro=np.full((S, S), .5, F), me=np.zeros((S, S), F), ao=np.ones((S, S), F))

    def field(name, wide, high, u0=0.):
        x, y, w, h = D.SHEET[name]
        x0, x1, y0, y1 = (int(round(q * S)) for q in (x, x + w, y, y + h))
        u, v = np.meshgrid((np.arange(x1 - x0) + .5) / (x1 - x0), (np.arange(y1 - y0) + .5) / (y1 - y0))
        return (slice(y0, y1), slice(x0, x1)), u, v

    def done(at, c, ao=1.):
        sheet["col"][at], sheet["h"][at], sheet["ro"][at], sheet["me"][at], sheet["ao"][at] = np.clip(c.col, 0, 1), c.h, np.clip(c.ro, .05, 1), c.me, ao

    # --- skirt: 36 repeats round the hem, u = way round, v = 0 at the hem
    at, u, v = field("skirt", 0, 0)
    a, t = u * 2 * np.pi, 1 - v
    fold = np.cos(18 * a + .55 * np.sin(3 * a + 1)) * .75 + .25 * np.cos(36 * a + 1)
    deep = step(.05, .8, t)
    c = Cloth(u * 2.10, v * .95, .95 / u.shape[0], 1 - deep * .34 * step(.25, -.9, fold))
    c.col = mix(c.col, RUBY_L, .22 * deep * step(.35, .95, fold))
    c.col = c.col * (1 - .18 * step(.25, 0, t))[..., None]
    W = 2.10 / 36
    X, Y = cell(c.X - W / 2, W), c.Y
    for y0, r in ((.010, .0028), (.0165, .0011), (.099, .0011)):
        c.gold(np.abs(Y - y0), r, 1.8)
    c.gold(np.hypot(cell(c.X, W / 8), Y - .0235), .0021, 2.2)
    c.gold(np.hypot(cell(c.X, W / 8), Y - .0925), .0021, 2.2)
    vine(c, c.X, Y - .058, W * 2, .0165, .0105)
    X2 = cell(c.X - W * .5, W * 2)                                                                   # rosettes in the bends
    for s in (1, -1):
        X2 = cell(c.X - s * W * .5, W * 2)
        yy = Y - .058 - s * -.004
        c.gold(np.maximum(flower(X2, yy, .0118, 8), 0) + .0001 + np.clip(np.hypot(X2, yy) / .0118, 0, 1) * .0009, .0010, 2.0)
        c.gem(np.hypot(X2, yy), .0042)
    arch = .099 + .030 * np.abs(np.cos(np.pi * c.X / W)) ** .7                                         # scallops above the band
    c.gold(np.abs(Y - arch) * .75, .0010, 1.4)
    c.gold(np.hypot(X, Y - .139), .0030, 2.4)
    c.gold(np.hypot(X, Y - .148), .0019, 2.0)
    c.gold(np.hypot(X, Y - .155), .0012, 1.8)
    for row in range(9):                                                                             # scattered sequins, thinner towards the hips
        y0 = .205 + .075 * row
        Xr = cell(c.X - (row % 2) * W, W * 2)
        yr = Y - y0
        c.gold(np.maximum(flower(Xr, yr, .0062, 4, .785), 0) + np.clip(np.hypot(Xr, yr) / .0062, 0, 1) * .0006, .0008, 1.6)
        c.gold(np.hypot(cell(c.X - (1 - row % 2) * W, W * 2), yr), .0017, 1.8)
    done(at, c, 1 - .45 * deep * step(.1, -1, fold))
    # --- bodice: mirrored about the front
    at, u, v = field("bodice", 0, 0)
    X = (((u + .5) % 1) - .5) * .86
    c = Cloth(X, v * .155, .155 / u.shape[0] * 2)
    Y = c.Y
    A_ = np.abs(X)
    for y0, r in ((.0045, .0026), (.0108, .0010), (.1505, .0026), (.1442, .0010)):
        c.gold(np.abs(Y - y0), r, 2.4)
    for y0 in (.0165, .1385):
        c.gold(np.hypot(cell(X, .0066), Y - y0), .0021, 2.6)
    g = .043                                                                                         # an even lattice of flowers all over
    for k in (0, 1):
        for q in range(4):
            y0 = .035 + q * .0287
            if q % 2 != k:
                continue
            Xc = cell(X - k * g / 2, g)
            c.gold(np.maximum(flower(Xc, Y - y0, .0105, 6), 0) + np.clip(np.hypot(Xc, Y - y0) / .0105, 0, 1) * .0009, .0010, 2.0)
            c.gem(np.hypot(Xc, Y - y0), .0034)
            for s in (1, -1):
                d = np.hypot(cell(X - k * g / 2 - s * g / 4, g), Y - y0)
                c.gold(d, .0017, 2.0)
    for s in (1, -1):                                                                                # the lattice's own lines
        d = np.abs(((X * s * .0287 / (g / 2) + Y - .035 + .0287 / 2) / .0287 + .5) % 1 - .5) * .0287 * .8
        c.gold(d + .02 * (step(.024, .020, Y) + step(.131, .135, Y)), .0007, 1.1)
    c.gold(np.hypot(X, Y - .121) - .004, .0055, 2.5)
    c.gem(np.hypot(X, Y - .121), .0070, hexc("#1FA79C"))
    done(at, c)
    # --- belt
    at, u, v = field("belt", 0, 0)
    X, Y = (((u + .5) % 1) - .5) * 1.12, v / .72 * .100
    c = Cloth(X, Y, 1.12 / u.shape[1] * .8)
    for y0, r in ((.004, .0028), (.0105, .0010), (.0960, .0028), (.0895, .0010)):
        c.gold(np.abs(Y - y0), r, 2.4)
    for y0 in (.0165, .0835):
        c.gold(np.hypot(cell(X, .0070), Y - y0), .0023, 2.6)
    g = 1.12 / 16
    vine(c, X - g / 2, Y - .050, g, .017, .0085)
    Xc = cell(X, g)
    c.gold(np.maximum(flower(Xc, Y - .050, .0185, 8), 0) + np.clip(np.hypot(Xc, Y - .050) / .0185, 0, 1) * .0010, .0012, 2.2)
    c.gem(np.hypot(Xc, Y - .050), .0072)
    top = v > .74                                                                                    # the straps share this field: u along, v across
    c2 = Cloth(u * .36, (v - .80) / .15 * .033, .36 / u.shape[1])
    c2.gold(np.abs(np.abs(c2.Y - .0165) - .0135), .0018, 2.2)
    c2.gold(np.hypot(cell(c2.X, .012), c2.Y - .0165), .0030, 2.4)
    c2.gold(np.hypot(cell(c2.X - .006, .012), c2.Y - .0165), .0014, 2.0)
    for k in ("col", "h", "ro", "me"):
        p, q = getattr(c, k), getattr(c2, k)
        setattr(c, k, np.where(top[..., None] if p.ndim == 3 else top, q, p))
    done(at, c)
    # --- metal: a fine twisted cord; coin; stone; the slip under the skirt
    at, u, v = field("gold", 0, 0)
    c = Cloth(u, v, 1 / 800)
    tw = .5 + .5 * np.sin(2 * np.pi * (v * 60 + u * 2))
    c.col, c.h, c.ro, c.me = mix(np.broadcast_to(GOLD, u.shape + (3,)), GOLD_D, .45 * step(.35, 0, tw)), 1.6 * tw, np.full(u.shape, .24), np.ones(u.shape)
    c.col = mix(c.col, GOLD_L, .4 * step(.8, 1, tw))
    done(at, c)
    at, u, v = field("coin", 0, 0)
    x, y = u - .5, v - .5
    q = np.hypot(x, y)
    rim, dots = bell(q, .455, .030), bell(np.hypot(((np.arctan2(y, x) / (2 * np.pi) * 28 + .5) % 1 - .5) * .085, q - .375), 0, .018)
    fl = step(.02, -.02, flower(x, y, .27, 8)) - .8 * step(.045, .03, q) + .9 * bell(q, 0, .03)
    hh = np.clip(rim + .8 * dots + .7 * fl, 0, 1.2)
    c.X = u
    c.col = mix(mix(np.broadcast_to(GOLD, u.shape + (3,)), GOLD_D, .55 * step(.45, .05, hh)), GOLD_L, .5 * step(.6, 1, hh))
    c.h, c.ro, c.me = 5 * hh, .26 + .10 * step(.4, .1, hh), np.ones(u.shape)
    done(at, c)
    at, u, v = field("gem", 0, 0)
    c.col, c.h, c.ro, c.me = np.broadcast_to(hexc("#0E8F86"), u.shape + (3,)), 0 * u, 0 * u + .1, 0 * u
    done(at, c)
    at, u, v = field("slip", 0, 0)
    c.col, c.h, c.ro, c.me = np.broadcast_to(RUBY_D * .8, u.shape + (3,)), 0 * u, 0 * u + .7, 0 * u
    done(at, c, .5)
    write("Outfit", sheet["col"], sheet["h"], sheet["ao"], sheet["ro"], sheet["me"])


def hair(_):
    S = 2048
    u, v = np.meshgrid((np.arange(S) + .5) / S, (np.arange(S) + .5) / S)
    k = np.floor(u * 4)
    x = (u * 4) % 1
    P = lambda fx, fy, s: vnoise(np.stack([(u * 4 + s * .37) * fx, v * fy + k * 7.3, 0 * u + s], -1).reshape(-1, 3), 1, s).reshape(S, S)
    w = .012 * np.sin(v * 9 + k * 2) + .006 * np.sin(v * 23 + k)
    q = u * 4 + w * 2
    N_ = lambda f, fy, s: vnoise(np.stack([q * f, v * fy, 0 * u + s * 3.1], -1).reshape(-1, 3), 1, s).reshape(S, S)
    fine, mid, big = N_(150, 5, 1), N_(48, 3, 2), N_(11, 2, 3)
    st = .5 * fine + .32 * mid + .18 * big
    tip = step(.45, .05, v)                                                                          # v 1 = root
    base = mix(np.broadcast_to(hexc("#4A2214"), (S, S, 3)), hexc("#8E4A22"), .65 * tip)
    col = mix(base, base * .50, step(.50, .28, st))
    col = mix(col, mix(np.broadcast_to(hexc("#7A4526"), (S, S, 3)), hexc("#B8743C"), tip), .62 * step(.54, .74, st))
    edge = bell(x, 0, .10) + bell(x, 1, .10)
    col = col * (1 - .45 * edge * .8 - .22 * step(.90, 1., v))[..., None]
    write("Hair", col, 2.2 * (st - .5) * 2, 1 - .5 * step(.5, .25, st) - .2 * edge, .56 - .10 * step(.5, .7, st), 0 * u)


def eyes(_):
    S = 1024
    u, v = np.meshgrid((np.arange(S) + .5) / S, (np.arange(S) + .5) / S)
    x = np.where(u < .475, u - .25, u - .70)
    y = v - .5
    r, a = np.hypot(x, y), np.arctan2(y, x)
    R = .0060 / .0135 * .20
    P = np.stack([x, y, 0 * x], -1).reshape(-1, 3)
    white = mix(np.broadcast_to(hexc("#EFE9E2"), (S, S, 3)), hexc("#D9A79A"), .45 * step(.11, .21, np.abs(x)))
    veins = step(.965, .99, 1 - np.abs(fbm(P, 45, 3, 5).reshape(S, S) - .5) * 2) * step(.11, .19, r)
    white = mix(white, hexc("#C4564E"), .25 * veins)
    ray = vnoise(np.stack([a * 26, r * 22, 0 * r], -1).reshape(-1, 3), 1, 6).reshape(S, S)
    iris = mix(np.broadcast_to(hexc("#3F6A3C"), (S, S, 3)), hexc("#9BB25A"), .75 * step(.35, .75, ray))
    iris = mix(iris, hexc("#A8702C"), .75 * step(.62, .38, r / R))
    iris = iris * (1 - .72 * step(.80, 1.0, r / R))[..., None]
    iris = mix(iris, hexc("#F2F2DC"), .22 * bell(np.hypot(x, y + R * .55), 0, R * .35))
    col = mix(white, iris, step(1.06, .96, r / R))
    col = mix(col, hexc("#060404"), step(.40, .34, r / R))
    col = mix(col, np.ones(3), .85 * step(1.1, .8, np.hypot(x - R * .30, y - R * .42) / (R * .17)))
    lash = u > .93
    col = np.where(lash[..., None], hexc("#0D0808"), col)
    write("Eyes", col, 0 * u, np.where(lash, 1, 1 - .5 * step(.02, .12, y) * 1.), np.where(lash, .6, .10), 0 * u)


# ------------------------------------------------------------------------------------------------ a picture
def look(out, views, mid, height):
    sc = bpy.context.scene
    ob = bpy.data.objects["SK_Club_Dancer"]
    for k in D.MATS:
        m = bpy.data.materials["MI_Club_Dancer_" + k]
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        o, b = nt.nodes.new("ShaderNodeOutputMaterial"), nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(b.outputs[0], o.inputs[0])
        im = {q: nt.nodes.new("ShaderNodeTexImage") for q in ("BC", "N", "ORM")}
        for q, i in im.items():
            i.image = bpy.data.images.load(os.path.join(TEX, "T_Club_Dancer_%s_%s.png" % (k, q)))
            i.image.alpha_mode = "CHANNEL_PACKED"
            if q != "BC":
                i.image.colorspace_settings.name = "Non-Color"
        sp, nm, fl, co = (nt.nodes.new("ShaderNode" + q) for q in ("SeparateColor", "NormalMap", "SeparateColor", "CombineColor"))
        inv = nt.nodes.new("ShaderNodeMath")
        inv.operation = "SUBTRACT"
        inv.inputs[0].default_value = 1
        for x, y in ((im["BC"].outputs[0], b.inputs["Base Color"]), (im["ORM"].outputs[0], sp.inputs[0]), (sp.outputs[1], b.inputs["Roughness"]), (sp.outputs[2], b.inputs["Metallic"]), (im["N"].outputs[0], fl.inputs[0]),
                     (fl.outputs[0], co.inputs[0]), (fl.outputs[1], inv.inputs[1]), (inv.outputs[0], co.inputs[1]), (fl.outputs[2], co.inputs[2]), (co.outputs[0], nm.inputs["Color"]), (nm.outputs[0], b.inputs["Normal"])):
            nt.links.new(x, y)
    st = height * float(D.OPT.get("gap", .62))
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
    for loc, e, size in (((-3, -5, 4), 420, 3), ((6, -4, 2.5), 170, 3), ((2, 4, 4), 260, 2)):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size, l.location = e, size, loc
        l.rotation_euler = (Vector((W / 2, 0, 1.2)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(l)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.42, .43, .46, 1)
    sc.world.node_tree.nodes["Background"].inputs[1].default_value = .55
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising = 40, True
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences
        pr.compute_device_type = "OPTIX"
        pr.get_devices()
        for d in pr.devices:
            d.use = True
        sc.cycles.device = "GPU"
    except Exception as e:
        print("cpu", e)
    sc.view_settings.view_transform = "Standard"
    q = 1900 / max(W, height)
    sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath = int(W * q), int(height * q), out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    bpy.ops.wm.open_mainfile(filepath=os.path.join(D.SAVE, "dancer.blend"))
    sh_ = shape()
    for n_, f_ in (("head", head), ("body", body), ("outfit", outfit), ("hair", hair), ("eyes", eyes)):
        if n_ in D.ARGS:
            f_(sh_)
    if "look" in D.OPT:
        m_, h_ = map(float, D.OPT.get("at", ".9,1.9").split(","))
        look(D.OPT["look"], [float(q) for q in D.OPT.get("views", "0,40,90,180").split(",")], m_, h_)
