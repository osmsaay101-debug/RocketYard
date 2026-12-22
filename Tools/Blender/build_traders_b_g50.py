"""
G-50: the traders of Casino, Club and GuardShip. Tools and method: build_traders_g50.py and character_kit_g50.py (both only imported).

  blender -b --factory-startup -P Tools/Blender/build_traders_b_g50.py -- casino|club|guardship [clay|paint|anim] [nosheet] [tex=1024] [tile=400]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
from build_traders_g50 import *  # noqa: E402,F403
from build_guards_g54 import Frame, Mane, bracelet, brow_locks, key_items, lid_corners, rumple, scalp, slim, stitched_leather, stubble, tash, tint, unfold  # noqa: E402
from character_kit_g50 import _RND  # noqa: E402


# ================================================================================================ shared by the three (G-54)
def cells(P, f, seed=0):
    """Nearest-point noise: distance (0..1), a number per cell (0..1), vector to the middle of the cell."""
    q = P * F(f) + F(seed * 7.7 + 60)
    i = np.floor(q).astype(np.int64)
    best, idn, off = np.full(len(P), 9, F), np.zeros(len(P), F), np.zeros_like(P)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                n = i + np.array([a, b, c])
                h = (n[:, 0] * 73856093) ^ (n[:, 1] * 19349663) ^ (n[:, 2] * 83492791)
                o = n + np.stack([_RND[(h >> k) & 0xffff] for k in (3, 5, 7)], 1) - q
                d = norm(o)
                m = d < best
                best[m], idn[m], off[m] = d[m], _RND[(h[m] >> 9) & 0xffff], o[m]
    return best, idn, off


def slacks(b, C, puff=.010, hem=.140, waist=.76, crease=.004, seed=0, side=None, knee=1., rough=.84, w=.0):
    """Trousers with folds where they gather: over the shoe, behind the knee, from the crotch over the thigh. C: colour, light, dark, thread.
    side(c, d): paints the outer seam, d = metres from it. -> sdf, relief, paint"""
    B, LT, DK, TH = C
    ang = lambda q: np.arctan2(q[:, 0] - .158, -(q[:, 1] - .080))

    def f(P):
        q, z = mx(P), P[:, 2]
        a, s_ = ang(q), (P[:, 0] > 0) * 7.
        lo = step(.315, .200, z) * step(hem - .02, hem + .02, z)
        r = .0125 * lo * (.5 + .5 * np.sin(TAU * (z / .064 + .5 * np.sin(a + .8 + s_) + 1.3 * vnoise(P, 9, 3 + seed) + s_))) ** 1.3 * (.3 + .95 * vnoise(P, 14, 8 + seed))
        r = r + .0085 * lo * rumple(q, (9, 9, 19), 27 + seed, 2.)
        r = r + knee * .0095 * rumple(q @ rotm(0, 14, 0), (6, 6, 19), 14 + seed) * bell(z, .415, .060) * step(-.05, .06, q[:, 1])
        r = r + .0060 * rumple(q @ rotm(0, 38, 0), (24, 8, 7), 4 + seed) * bell(q[:, 0], .130, .050) * bell(z, .600, .060) * step(.02, -.05, q[:, 1])
        r = r + .0050 * rumple(q, (5, 5, 12), 31 + seed) * step(.10, .16, q[:, 1]) * step(.45, .55, z)
        cr = crease * bell(q[:, 0], .155 + .008 * step(.4, .2, z), .0065) * step(.60, .52, z) * step(.06, -.0, q[:, 1]) * step(hem + .05, hem + .11, z)
        d = smin(b.torso(P), b.legs(P), .055) - F(puff) - r - cr - w * bell(z, hem, .06)
        h = hem - .016 * step(.06, .15, q[:, 1]) + .004 * np.sin(a * 2 + s_)
        return smax(smax(d, h - z, .006), z - waist, .006)

    def seams(P):
        q, z = mx(P), P[:, 2]
        yield np.where((z < waist - .05) & (q[:, 0] > .12), P[:, 1] - .080, 9), z
        yield np.where((P[:, 1] < .06) & (z > .575) & (q[:, 0] < .06), P[:, 0] - .032 * step(.585, .635, z), 9), z          # fly
        yield np.where((P[:, 1] < .06) & (z > .60) & (q[:, 0] > .09), (z - .675) + 1.5 * (q[:, 0] - .155), 9), z            # slanted pockets
        yield np.where((P[:, 1] > .12) & (z > .58), np.maximum(np.abs(q[:, 0] - .098) - .038, np.abs(z - .668) - .0045), 9), P[:, 0]
        yield np.where((P[:, 1] > .10) & (q[:, 0] < .05), P[:, 0], 9), z

    def d_(P):
        h = .0004 * cloth_weave(P, 1300) + .0011 * (fbm(P, 26, 3, 5) - .5) + .0011 * rumple(P, (9, 9, 28), 34 + seed, 4)
        for d, al in seams(P):
            h = h - .0014 * step(.0042, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .0065, al, .0095)
        q = mx(P)
        return h + .0009 * stitches(P[:, 2] - hem - .022 - .004 * np.sin(ang(q) * 2 + (P[:, 0] > 0) * 7.), ang(q) * .09, .0095)

    def paint(c):
        P, z, q = c.P, c.P[:, 2], mx(c.P)
        col = cloth(c, B, LT, DK, 4 + seed, 1.2)
        for d, al in seams(P):
            col = mix(col, DK, step(.0055, .001, np.abs(d)) * .8)
            col = mix(col, TH, stitches(np.abs(d) - .0065, al, .0095, .0011) * .6)
        col = mix(col, TH, stitches(z - hem - .022 - .004 * np.sin(ang(q) * 2 + (P[:, 0] > 0) * 7.), ang(q) * .09, .0095, .0011) * .5)
        col = mix(col, LT, bell(np.hypot(q[:, 0] - .155, (z - .405) * .8), 0, .045) * step(.06, .0, P[:, 1]) * step(.3, .6, vnoise(P, 60, 3)) * .30)
        r = dict(col=col, rough=rough)
        if side:
            sd = np.where((q[:, 0] > .13) & (z < waist - .055), np.abs(P[:, 1] - .080), 9)
            r = side(c, sd, r)
        r["col"] = grime(r["col"], c, .04 + .30 * step(hem + .12, hem, z), hexc("#6E6252"))
        return r
    return f, d_, paint


def pads(cols, d_, off=.0070):
    """Paint of sewn-on pieces: a stitch line inside the edge, dirt in the edge. d_(P): signed distance to the outline."""
    B, LT, DK, TH = cols

    def f(c):
        P, d = c.P, d_(c.P)
        col = cloth(c, B * 1.03, LT, DK, 5, 1.6)
        col = mix(col, TH, stitches(d + off, P[:, 0] + P[:, 2], .0092, .0011) * .85)
        return dict(col=grime(mix(col, DK, step(-.0026, -.0004, d) * .45), c, np.full(len(P), .05, F)), rough=.84)
    return f


def shoes2(ch, paint, det=None, **kw):
    """shoes() with walking creases over the toes and more texels."""
    kw = dict(dict(c=(.163, .018), w=.070, l=.165, shaft=.088, top=.150), **kw)
    y0 = kw["c"][1] - kw["l"] * .42

    def d(P):
        w = (P[:, 1] - y0 + .02 * vnoise(P, 30, 2)) / .012
        h = .0006 * fbm(P, 70, 3, 1) - .0013 * bell(w % 1, .5, .14) * bell(P[:, 1], y0, .022) * step(.045, .055, P[:, 2])
        return h + (det(P) if det else 0)
    ch.add(Part("shoes", lambda P: boot(mx(P), 1, **kw)[0], ((-.27, -.20, -.01), (.27, .23, kw["top"] + .03)), paint, 1500, d, None, .0042, smooth=2, carry=False, uv=1.0))


def coiled(ch, name, path, R, r, turns, paint, tris=900, bone=None, n=260):
    """Spiral telephone cord along a path."""
    W = curve(path, 14)
    al = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(W, axis=0) ** 2).sum(1)))])
    W = np.stack([np.interp(np.linspace(0, al[-1], n), al, W[:, i]) for i in range(3)], 1).astype(F)
    t = np.gradient(W, axis=0)
    t /= np.sqrt((t ** 2).sum(1, keepdims=True))
    e1 = np.cross(t, A(.3, 1, .1))
    e1 /= np.sqrt((e1 ** 2).sum(1, keepdims=True))
    th = np.linspace(0, TAU * turns, n)
    fade = np.clip(np.minimum(np.arange(n), n - 1 - np.arange(n)) / (n * .1), 0, 1)
    K = (W + R * fade[:, None] * (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * np.cross(t, e1))).astype(F)

    def f(P):
        c = chain(P, W[::5], [R * 1.9] * len(W[::5]))
        m = c < R * 3
        d = c + R
        if m.any():
            d[m] = chain(P[m], K, [r] * n)
        return d
    ch.add(Part(name, f, (tuple(K.min(0) - .01), tuple(K.max(0) + .01)), paint, tris, None, bone, .0021, uv=.6, shade=.5, cast=False, hide=False))


def wisps(P, hairs, r=.0026):
    """Single hairs. hairs: lists of points."""
    d = np.full(len(P), 9, F)
    for h in hairs:
        C = curve(h, 4)
        d = np.minimum(d, chain(P, C, np.linspace(r, r * .28, len(C))))
    return d


def front_hit_r(sdf, ds, z):
    """How far out sdf's surface is from the axis (0, 0, z) along ds."""
    t = np.linspace(.40, .05, 351)
    d = sdf((ds[None] * t[:, None] + A(0, 0, z)).astype(F))
    return t[np.argmax(d < 0)]


_H = [(16 * math.sin(t) ** 3 / 17, (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)) / 17) for t in np.linspace(0, TAU, 25)[:-1]]


def suit(U, k):
    """Card suits, about -1..1 high; < 0 inside. k: heart, spade, diamond, club."""
    if k == "heart":
        return polygon(U, _H)
    if k == "diamond":
        return (np.abs(U[:, 0]) / .72 + np.abs(U[:, 1]) - 1) * .58
    stem = np.maximum(np.maximum(np.abs(U[:, 0]) - .10 - .28 * np.clip(-.35 - U[:, 1], 0, 1), U[:, 1] - .1), -1.0 - U[:, 1])
    if k == "spade":
        return np.minimum(polygon(U * A(1, -1) - A(0, -.10), _H) , stem)
    return np.minimum(stem, np.minimum(np.hypot(U[:, 0], U[:, 1] - .48) - .44, np.hypot(np.abs(U[:, 0]) - .46, U[:, 1] + .18) - .44))


def card_back(u, v, a, b, col=hexc("#B01C2E"), pale=hexc("#FBF7EC")):
    """u, v: metres from the middle; a, b: half size."""
    bd = np.maximum(np.abs(u) - a, np.abs(v) - b)
    s, t = u / .0066, v / .0066
    l = np.minimum(np.abs((s + t) % 1 - .5), np.abs((s - t) % 1 - .5))
    dot = np.maximum(np.abs((s + t + .5) % 1 - .5), np.abs((s - t + .5) % 1 - .5))
    r, th = np.hypot(u, v), np.arctan2(v, u)
    k = np.maximum(step(.10, .04, l) * .75, step(.17, .11, dot))
    med = r - .0215 - .0022 * np.cos(th * 8)
    k = np.where(med < 0, np.maximum(step(.0011, .0005, np.abs(med + .0022)), np.maximum(step(.0004, -.0004, suit(np.stack([v, u], 1) / F(.0085), "spade") * .0085), step(.0010, .0005, np.abs(r - .0150 - .0012 * np.cos(th * 16))))), k)
    o = mix(np.broadcast_to(col, (len(u), 3)), pale, np.clip(k, 0, 1) * .92)
    o = mix(o, pale, step(.0013, .0007, np.abs(bd + .0082)))
    return mix(o, pale, step(-.0062, -.0056, bd))


def card_face(u, v, a, b, k="heart", n=1, pale=hexc("#FBF7EC")):
    """n pips; small marks in two corners."""
    ink = hexc("#C01C2C") if k in ("heart", "diamond") else hexc("#1C1A22")
    at = {1: ((0, 0),), 3: ((-.5, 0), (0, 0), (.5, 0)), 7: ((-.55, -.38), (-.55, .38), (0, -.38), (0, .38), (.55, -.38), (.55, .38), (-.27, 0))}[n]
    z = .0170 if n == 1 else .0075
    m = np.full(len(u), 9, F)
    for x, y in at:
        g = 1 if x <= 0 else -1
        m = np.minimum(m, suit(np.stack([(v - y * b), (x * a * -1 - u) * -1 * g], 1) / F(z), k) * z)
    for g in (1, -1):
        m = np.minimum(m, suit(np.stack([g * v + b - .0088, g * u - a + .0150], 1) / F(.0042), k) * .0042)
        m = np.minimum(m, polyline(np.stack([g * v + b - .0088, g * u - a + .0070], 1), [(-.0026, -.0034), (0, .0034), (.0026, -.0034)])[0] - .0007)
    return mix(np.broadcast_to(pale, (len(u), 3)), ink, step(.0004, -.0004, m))


# ================================================================================================ 5 CASINO
def casino():
    ch = Character("Trader_Casino")
    SK = hexc("#C58A62")
    WINE, WINE_LT, WINE_DK = hexc("#7C1730"), hexc("#B8405A"), hexc("#3A0816")
    HAIR, HAIR_LT = hexc("#2A1618"), hexc("#8E443C")
    SAT, SAT_LT, SAT_DK = hexc("#2A2226"), hexc("#6A5A62"), hexc("#141013")
    b = body(ch, belly=((0, .058, .850), (.134, .108, .190)), chest=((0, .088, 1.005), (.160, .118, .165)), hips=((0, .082, .670), (.182, .140, .130)),
             sh=(.062, .056), slope=(.058, .048), neck=.057, leg=(.100, .078, .070), pec=.05)
    SR = (.068, .078, .078, .068, .074, .070, .058)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .04)

    def solid(P):
        z = P[:, 2]
        d = smin(skin_(P) - F(.010), b.arms(P, SR, None, .0045, 2), .045)
        x = np.abs(P[:, 0])
        d = d + .013 * bell(x, .335, .012) * step(.24, .28, x)                          # pulled in by the garter
        a = np.arctan2(P[:, 1] - .1, z - 1.06)
        g = (.5 + .5 * np.sin(a * 13 + 5 * vnoise(P, 9, 2) + (P[:, 0] > 0) * 3)) ** 1.6
        d = d - .0075 * g * (bell(x, .368, .022) + bell(x, .298, .020) + .9 * bell(x, .515, .022)) * step(.24, .28, x)     # gathers at garter and cuff
        return d - .0085 * rumple(P @ rotm(0, 0, 24), (17, 8, 8), 6) * bell(x, .435, .045) - .0060 * rumple(P, (12, 6, 6), 9) * bell(x, .262, .03)

    def shirt(P):
        z = P[:, 2]
        d = smax(solid(P), -cone(P, (0, .09, 1.18), (0, .045, 1.42), .064, .11), .006)
        d = np.maximum(smax(d, np.abs(P[:, 0]) - .540, .006), .72 - z)
        d = np.maximum(d, -skin_(P) - F(.004))
        cl = sheet(lambda p: b.neck(p) - F(.002), CLR, .009, .0050)
        return np.minimum(d, cl(P))
    CLR = lambda p: polygon(np.stack([np.abs(p[:, 0]), p[:, 2]], 1), [(.004, 1.215), (.040, 1.258), (.15, 1.268), (.15, 1.17), (.058, 1.158)])

    VZ = .965
    vedge = lambda z: np.interp(z, [.70, VZ, 1.06, 1.16, 1.22], [-.02, .0, .055, .088, .092]).astype(F)

    def vest_region(P):
        q, z = mx(P), P[:, 2]
        hem = .735 - .040 * bell(q[:, 0], .060, .035) * step(.05, .0, P[:, 1])
        r = np.where(P[:, 1] < .07, vedge(z) - q[:, 0], -.05)
        r = np.maximum(r, np.where(q[:, 0] > .125 + .60 * np.maximum(P[:, 1] - .115, 0), .086 - np.hypot(P[:, 1] - .110, z - 1.075), -.05))
        return np.maximum(np.maximum(r, hem - z), np.maximum(z - 1.180, q[:, 0] - .19))
    vb = lambda P: solid(P) - .0050 * rumple(P, (6, 6, 15), 44) * step(.02, .07, np.abs(P[:, 0])) * step(.95, .85, P[:, 2])
    vest = sheet(vb, vest_region, .0070, .0065)
    piping = lambda P: np.hypot(vb(P) - F(.0105), vest_region(P) + F(.0010)) - F(.0050)

    vu = lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07)) * F(.15)

    def damask(P):
        """0..1: woven flowers, two rows shifted against each other."""
        u, z = vu(P), P[:, 2]
        m = np.zeros(len(P), F)
        for o in (0, .5):
            U = np.stack([((u / .050 + o) % 1 - .5) * .050, ((z / .062 + o) % 1 - .5) * .062], 1)
            r, a = np.hypot(U[:, 0], U[:, 1] * .86), np.arctan2(U[:, 1], U[:, 0])
            m = np.maximum(m, step(.0008, -.0008, r - .0105 * (.52 + .48 * np.abs(np.cos(a * 3)))) * step(.0022, .0032, r))
            m = np.maximum(m, step(.0008, .0002, np.abs(r - .0150 - .0018 * np.cos(a * 6)) - .0007))
            lf = np.stack([np.abs(U[:, 0]) - .0075, np.abs(U[:, 1]) - .0210], 1)                             # curling leaves
            m = np.maximum(m, step(.0006, -.0006, np.maximum(np.hypot(lf[:, 0], lf[:, 1]) - .0062, .0060 - np.hypot(lf[:, 0] - .0040, lf[:, 1] + .0030))))
        return m

    def vest_paint(c):
        P = c.P
        r = vest_region(P)
        dm = damask(P)
        col = mix(cloth(c, WINE, WINE * 1.35, WINE_DK, 3), mix(WINE_LT, hexc("#D88A8E"), step(.4, .8, fbm(P, 12, 2, 6)) * .4), dm * .62)
        back = P[:, 1] > .10
        sb = cloth(c, SAT, SAT_LT, SAT_DK, 5)
        sb = mix(sb, SAT_DK, step(.0045, .001, np.abs(P[:, 0])) * .8)
        sb = mix(sb, SAT_LT, stitches(np.abs(P[:, 0]) - .006, P[:, 2], .009, .0010) * .6)
        col = np.where(back[:, None], sb, col)
        col = mix(col, GOLD_LT, stitches(r + .0125, P[:, 0] + P[:, 2], .0085, .0010) * .55)
        col = mix(col, WINE_DK, step(.0024, .0008, np.abs(P[:, 0] - .002)) * (P[:, 2] < VZ) * (P[:, 1] < .05) * .85)
        dart = np.where((P[:, 1] < .06) & (P[:, 2] > .815) & (P[:, 2] < .96), np.abs(np.abs(P[:, 0]) - .088 - .10 * (P[:, 2] - .88)), 9)
        col = mix(col, WINE_DK, step(.0032, .0008, dart) * .7)
        return dict(col=col, rough=np.where(back, .42, .58 - .22 * dm).astype(F))

    def vest_d(P):
        dart = np.where((P[:, 1] < .06) & (P[:, 2] > .815) & (P[:, 2] < .96), np.abs(np.abs(P[:, 0]) - .088 - .10 * (P[:, 2] - .88)), 9)
        return .0003 * cloth_weave(P, 1300) + .00055 * damask(P) * (P[:, 1] < .10) - .0012 * step(.0036, .001, dart) + .0008 * stitches(vest_region(P) + .0125, P[:, 0] + P[:, 2], .0085) \
            - .0016 * step(.0045, .001, np.abs(P[:, 0])) * ((P[:, 1] > .1) | (P[:, 2] < VZ))

    f = face(skull=((0, .018, 1.565), (.172, .184, .182)), jaw=((0, -.014, 1.420), (.140, .148, .124)), chin=((0, -.134, 1.338), (.036, .036, .032)), cheek=((.092, -.122, 1.442), (.048, .046, .040)),
             eye=(.0670, -.1430, 1.500), er=.0420, lid=(.0210, .12), low=.0190, bag=0, ear=.86, ridge=.018, folds=.12, nose=big_nose(.012, .62, ((0, -.226, 1.452), (.023, .025, .021)), .018, r=(.011, .013, .017)),
             mouth=NS(z=1.370, w=.054, c=1.5, skew=.08, open=.012, up=.0068, lo=.0094))
    E = f.E

    def lashes(P):
        """A line of single lashes along the upper lid."""
        q = mx(P)
        t = np.linspace(-.036, .040, 9)
        z = np.minimum(.0210 + .12 * t - 3.0 * t * t, .034)
        R_ = f.ER + .0085
        c = np.stack([E[0] + t, E[1] - np.sqrt(np.clip(R_ * R_ - t * t - z * z, 1e-6, 1)), E[2] + z], 1)
        d = chain(q, c, [.0014, .0020, .0024, .0026, .0028, .0030, .0030, .0028, .0016])
        for i in range(2, 9):
            k = (i - 2) / 6
            tip = c[i] + A(.004 + .012 * k, -.007 - .002 * k, .009 + .004 * k)
            d = np.minimum(d, chain(q, [tuple(c[i]), tuple((c[i] + tip) / 2 + A(.001, -.002, -.0012)), tuple(tip)], [.0020, .0015, .0005]))
        return d

    # ---- sharp bob with a side parting, longer toward the cheeks
    PX, PY = .050, .060                                                                 # the parting, the whorl at its end

    def flow(P):
        """(across the hair, along it, side of the parting)"""
        x, y = P[:, 0] - PX * step(1.60, 1.70, P[:, 2]), P[:, 1] - PY
        s_ = np.where(x > 0, 1, -1).astype(F)
        u = np.where(y < 0, y, .22 * np.arctan2(y, np.abs(x) + 1e-4)) + .32 * np.abs(x)              # keeps growing round the head, so no lock is smeared
        return u + s_ * .7, np.abs(x) - P[:, 2], s_

    def hair(P):
        q = mx(P)
        u, v, s_ = flow(P)
        d = ell(q, (0, .026, 1.572), (.205, .212, .204))
        d = smin(d, ell(q, (0, .040, 1.450), (.226, .196, .190)), .07)
        l1, l2 = locks(u, v, .046, 4, .55), locks(u, v, .0165, 8, .8)
        lo = step(1.62, 1.45, P[:, 2])
        d = d - (.0060 + .0085 * lo) * (l1 - .7) - (.0030 + .0025 * lo) * (l2 - .7)
        d = d + .011 * bell(P[:, 0] - PX - .004 * np.sin(P[:, 1] * 60), 0, .0075) * step(1.66, 1.72, P[:, 2]) * step(PY + .02, PY - .02, P[:, 1])
        cut = 1.350 + .30 * P[:, 1] + .026 * (vnoise(np.stack([u * 30, u * 0, u * 0], 1), 1., 3) - .5) - .014 * (l1 - .6) + .010 * (l2 < .35)
        d = smax(d, cut - P[:, 2], .005)
        fr = 1.602 - .036 * step(.05, -.11, P[:, 0]) - .016 * step(-.11, -.15, P[:, 0]) + .010 * (l2 - .6)     # swept over the forehead to his right
        face_ = np.maximum(np.maximum(q[:, 0] - .150 + .010 * (l2 - .6), P[:, 1] + .045), P[:, 2] - fr)
        d = smax(d, -face_, .009)
        return smax(d, -(ell(q, (0, .018, 1.40), (.165, .150, .20))), .010)

    def hair_d(P):
        u, v, _ = flow(P)
        return .0019 * strands(u, v, 4, 210, .06) + .0007 * locks(u, v, .0022, 9, 1.4)

    def hair_p(c):
        u, v, _ = flow(c.P)
        r = hair_paint(HAIR, HAIR_LT, 2, .46)(c)
        z = c.P[:, 2]
        tone = vnoise(np.stack([u * 70, v * 3, u * 0], 1), 1., 7)                       # every lock its own tone
        col = r["col"] * (.72 + .62 * tone)[:, None]
        sh = bell(z + .02 * np.cos(np.arctan2(c.P[:, 0], -c.P[:, 1]) * 3) + .012 * (tone - .5), 1.600, .016) + .8 * bell(z + .03 * (tone - .5), 1.455, .014)
        col = mix(col, hexc("#C8705E"), sh * (.25 + .5 * step(.4, .9, np.clip(c.h / .0024, 0, 1))) * .6)
        col = mix(col, HAIR * .45, step(1.40, 1.33, z) * .35)
        part = bell(c.P[:, 0] - PX - .004 * np.sin(c.P[:, 1] * 60), 0, .0030) * step(1.67, 1.72, z) * step(PY + .01, PY - .02, c.P[:, 1])
        return dict(col=mix(col, SK * .80, part * .8), rough=.44 - .10 * sh)
    FLY = []
    for i, (a, z0, L, o) in enumerate(((-150, 1.335, .040, .020), (-118, 1.330, .034, .026), (-88, 1.330, .040, .018), (-64, 1.310, .036, .022), (-50, 1.300, .030, .010), (52, 1.302, .034, .016), (70, 1.315, .040, .026), (96, 1.330, .032, .020),
                                       (128, 1.338, .044, .024), (160, 1.342, .036, .016), (180, 1.345, .040, .024), (-136, 1.50, .10, .030), (112, 1.52, .11, .028), (-75, 1.55, .12, .022))):
        a_ = math.radians(a)
        r0 = .213 if z0 < 1.4 else .222
        ds = A(math.sin(a_), -math.cos(a_), 0)
        sw = A(math.cos(a_), math.sin(a_), 0) * F(.012 * (-1 if i % 2 else 1))
        p0 = ds * F(r0 - .012) * A(1.02, .92, 1) + A(0, .036, z0 + .045)
        FLY.append([tuple(p0), tuple(p0 + ds * F(o * .45 + .006) - A(0, 0, L * .5) + sw * .4), tuple(p0 + ds * F(o + .006) - A(0, 0, L) + sw)])

    # ---- green dealer's visor: see-through plastic, so the rim glows and the middle stays light
    VR = rotm(-8, 0, 0)
    vl = lambda P: (P - A(0, .022, 1.640)) @ VR
    vband = lambda P: smax(np.abs(np.hypot(vl(P)[:, 0] / .965, vl(P)[:, 1]) - .2105) - .0075, np.abs(vl(P)[:, 2]) - .021, .005)
    rim_ = lambda q: (np.sqrt((q[:, 0] / .2035) ** 2 + ((q[:, 1] + .102) / .226) ** 2) - 1) * .21          # curls back into the band, no corner
    b_z = lambda q: -.010 - .34 * np.clip(-q[:, 1] - .19, 0, 1) - 1.5 * q[:, 0] ** 2 * step(.214, .285, np.hypot(q[:, 0] / .965, q[:, 1])) * step(-.045, -.235, q[:, 1])

    def brim(P):
        q = vl(P)
        d = smax(np.maximum(np.abs(q[:, 2] - b_z(q)) - .0036, q[:, 1] + .030), rim_(q), .003)
        return np.minimum(d, np.maximum(np.hypot(rim_(q) + .002, q[:, 2] - b_z(q)) - .0066, q[:, 1] + .032))      # bead round the edge

    def brim_paint(c):
        q = vl(c.P)
        r = rim_(q)
        col = mix(hexc("#1E9A5C"), hexc("#66DC96"), step(-.075, -.030, r) * .55 + .35 * bell(q[:, 0], .03, .07))
        col = mix(col, hexc("#0F5E38"), step(-.050, -.078, r) * .75)                                         # where it goes into the band
        s_ = q[:, 0] + .4 * q[:, 1]
        col = mix(col, hexc("#E4FFEC"), np.clip(bell(s_, -.150, .012) + .5 * bell(s_, -.118, .005) + .45 * bell(s_, .055, .007), 0, 1) * .60 * step(0, .3, c.up))
        col = mix(col, hexc("#A8FFC4"), step(-.0110, -.0070, r) * .75)
        col = mix(col, hexc("#0F5E38"), bell(r, -.0135, .0016) * .7)
        scr = step(.80, .94, vnoise(c.P @ rotm(0, 0, 30), (260, 22, 22), 4)) * step(.5, .7, fbm(c.P, 20, 2, 5))
        return dict(col=mix(col, hexc("#C8FFD8"), scr * .25), rough=.10 + .25 * scr)

    def band_p(c):
        q = vl(c.P)
        z = np.abs(q[:, 2])
        a = np.arctan2(q[:, 0], -q[:, 1]) * .21
        col = cloth(c, hexc("#242026"), hexc("#565058"), hexc("#121014"))
        g = step(.0036, .0026, np.abs(z - .0145))
        col = mix(col, mix(GOLD, GOLD_LT, .5 + .5 * np.sin(a * 1500 + q[:, 2] * 900)), g * .95)
        col = mix(col, GOLD_LT, step(.0004, -.0004, np.maximum(np.abs((a / .024) % 1 - .5) * .024 + np.abs(q[:, 2]) * .8 - .0040, 0) - .0001) * .85)       # row of little diamonds
        return dict(col=col, rough=.6 - .25 * g)

    # ace tucked behind the band
    AC, AR_ = A(-.1480, -.1300, 1.690), rotm(0, 0, -47) @ rotm(0, 16, 0) @ rotm(-5, 0, 0)
    aq = lambda P: (P - AC) @ AR_
    ace = lambda P: box(aq(P), (0, 0, 0), (.030, .0022, .042), .0012)

    def ace_p(c):
        q = aq(c.P)
        col = np.where(((c.S @ AR_)[:, 1] < 0)[:, None], card_face(q[:, 2], -q[:, 0], .042, .030, "heart", 1), card_back(q[:, 2], q[:, 0], .042, .030))
        return dict(col=col, rough=.40)

    # ---- bow tie, dice earrings
    KC, KN = front(lambda P: b.neck(P) - F(.012), 0, 1.198)
    KB = basis(KN)

    def bow(P):
        q = (P - KC - KN * .012) @ KB
        m = mx(q)
        a = np.clip(m[:, 0] / .062, 0, 1)
        fold = np.sin(m[:, 2] * 330 / (1 + 2 * a) + 1.2 * (q[:, 0] > 0))
        w = ell(m, (.038, 0, 0), (.038, .0145, .029)) - .0036 * fold * step(.060, .015, m[:, 0]) - .0015 * np.sin(m[:, 2] * 150)
        w = smax(w, m[:, 0] - .062 - .003 * np.sin(m[:, 2] * 110), .005)
        kn = smax(ell(q, (0, .004, 0), (.0145, .0155, .0170)), np.abs(q[:, 0]) - .0115, .004) - .0010 * np.sin(q[:, 0] * 900)
        return np.minimum(w, kn)
    EC = (.176, -.012, 1.318)
    ERt = rotm(20, 25, 10)
    dice = lambda P: box(mx(P), EC, (.0135, .0135, .0135), .004, ERt)

    def dice_paint(c):
        q = (mx(c.P) - A(*EC)) @ ERt / F(.0135)
        ax = np.abs(q).argmax(1)
        i = np.arange(len(q))
        u, v = q[i, (ax + 1) % 3], q[i, (ax + 2) % 3]
        pip = np.minimum.reduce([np.hypot(u - x, v - y) for x, y in ((0, 0), (.5, .5), (-.5, -.5), (.5, -.5), (-.5, .5))])
        return dict(col=mix(mix(hexc("#C81E30"), hexc("#FF6A70"), c.edge * .5), hexc("#FFF6E8"), step(.24, .16, pip)), rough=.16)
    hook = lambda P: np.minimum(np.minimum(cone(mx(P), (.176, -.012, 1.330), (.186, -.006, 1.392), .0024, .0024), sphere(mx(P), (.176, -.012, 1.336), .0055)), beads(mx(P), [(.178, -.011, 1.346), (.1795, -.010, 1.354)], .0040))

    # ---- cards: the pack in the left hand, a packet in the right
    LD, RD = A(.782, .064, .980), A(-.800, .060, .974)
    LH, RH = (.064, .046, .0150), (.064, .046, .0085)

    def pack(c0, h):
        def f_(P):
            q = P - c0
            n = np.floor(q[:, 2] / .0030)
            q = q - np.stack([.0016 * np.sin(n * 12.9), .0013 * np.sin(n * 7.7 + 1), n * 0], 1) * F(1.)              # nobody squares a pack perfectly
            e = np.maximum(np.abs(q[:, :2]) - (A(h[0], h[1]) - F(.007)), 0)
            return np.maximum(np.sqrt((e ** 2).sum(1)) - F(.007), np.abs(q[:, 2]) - F(h[2])).astype(F)
        return f_

    def cards_paint(c0, h, k, n):
        def f_(c):
            q = c.P - c0
            top = np.abs(c.S[:, 2]) > .7
            back = card_back(q[:, 0], q[:, 1], h[0], h[1])
            fc = card_face(q[:, 0], q[:, 1], h[0], h[1], k, n)
            side = mix(hexc("#F7F2E6"), hexc("#9A907E"), step(.35, .95, np.sin(q[:, 2] * TAU / .0012) * .5 + .5) * .60)
            side = mix(side, hexc("#B01C2E"), step(.93, .97, vnoise(np.stack([q[:, 2] / .0012, q[:, 0] * 0, q[:, 0] * 0], 1), 1., 3)) * .3)
            return dict(col=np.where(top[:, None], np.where((q[:, 2] > 0)[:, None], fc, back), side), rough=np.where(top, .30, .7).astype(F))
        return f_

    ch.carrier(b.solid, ((-.66, -.26, .10), (.66, .36, 1.38)), 8)

    def makeup(c, r):
        P, q = c.P, mx(c.P)
        fr = P[:, 1] < -.05
        e = np.hypot((q[:, 0] - .070) / 1.25, q[:, 2] - 1.508)
        up = step(1.496, 1.512, q[:, 2]) * fr
        r["col"] = mix(r["col"], hexc("#5A3A78"), step(.052, .030, e) * up * .74)
        r["col"] = mix(r["col"], hexc("#C89AD8"), step(.58, .80, vnoise(P, 520, 5)) * step(.050, .030, e) * up * .35)          # glitter
        r["col"] = mix(r["col"], hexc("#1C1216"), bell(e, .0375, .0032) * step(1.500, 1.515, q[:, 2]) * fr * .75)                   # liner
        r["col"] = mix(r["col"], hexc("#3A1C14"), step(.0050, .0036, np.hypot(P[:, 0] - .063, P[:, 2] - 1.398)) * fr)               # beauty spot
        r["col"] = mix(r["col"], hexc("#58B47C"), step(1.560, 1.600, q[:, 2]) * (P[:, 1] < -.08) * .16)                              # green light through the visor
        lp = bell(np.abs(P[:, 0] - .012), 0, .010) * bell(q[:, 2] - f.MZ(P[:, 0]), -.0125, .0028) * (P[:, 1] < -.10)
        r["col"] = mix(r["col"], hexc("#FFD8D4"), lp * .55)                                                                         # wet lip
        r["rough"] = np.where(np.abs(q[:, 2] - f.MZ(P[:, 0])) < .017, np.where(q[:, 0] < .054, .22, r["rough"]), r["rough"]).astype(F)
        return r
    f.parts(ch, f.paint(SK, nred=.12, nc=(0, -.225, 1.452), blush=.36, red=hexc("#D0584A"), lip=hexc("#B81F36"), lid_a=.10, extra=makeup), hexc("#4A7A3E"),
            f.brows([(.028, 1.572, .0048), (.060, 1.588, .0064), (.096, 1.588, .0050), (.128, 1.566, .0015)], .007, .006, lift=.004), hair_paint(HAIR, HAIR_LT, 3), (.02, -1, .0), 4600, veins=.05)
    ch.add(Part("lashes", lashes, ((-.14, -.23, 1.48), (.14, -.09, 1.57)), flat(hexc("#120C0E"), .5), 700, None, "Head", .0016, uv=.7, cast=False, hide=False))
    ch.add(Part("hair", hair, ((-.27, -.24, 1.24), (.27, .28, 1.81)), hair_p, 5600, hair_d, "Head", .0040, uv=1.25, shade=.8))
    ch.add(Part("fly", lambda P: wisps(P, FLY), ((-.30, -.27, 1.24), (.30, .30, 1.82)), hair_paint(HAIR, HAIR_LT, 5), 800, None, "Head", .0019, uv=.7, shade=.3, cast=False, hide=False))
    ch.add(Part("brim", brim, ((-.24, -.36, 1.48), (.24, .02, 1.68)), brim_paint, 1700, None, "Head", .0030, uv=1.2, shade=.45, cast=False, hide=False))
    bkl = lambda P: (lambda q: smax(np.abs(box(q, (0, .2185, 0), (.020, .006, .017), .003)) - .0026, np.abs(q[:, 0]) + np.abs(q[:, 2]) - 9, .001))(vl(P))
    spd = lambda P: (lambda q: smax(suit(q[:, [0, 2]] / F(.0165), "spade") * F(.0165), np.abs(q[:, 1] + .2215) - .0045, .0015))(vl(P))
    many(ch, "visor", [(vband, band_p), (bkl, metal), (spd, metal)], ((-.25, -.26, 1.56), (.25, .27, 1.76)), 1500, "Head", .0028, cast=False, hide=False, uv=1.45)
    ch.add(Part("ace", ace, (tuple(AC - .062), tuple(AC + .062)), ace_p, 140, None, "Head", .0020, uv=2.0, shade=.5, brush=.3, cast=False, hide=False))      # on its own: beside the band its paint is dragged
    many(ch, "earrings", [(dice, dice_paint), (hook, metal)], ((-.24, -.04, 1.29), (.24, .03, 1.40)), 500, "Head", .0020, cast=False, hide=False, uv=1.5)
    neck_part(ch, b, SK, z=(1.12, 1.34))
    WH, WH_LT, WH_DK = hexc("#E9E4DA"), hexc("#FFFDF4"), hexc("#AFA89E")
    white = lambda c: dict(col=grime(cloth(c, WH, WH_LT, WH_DK, 4), c, np.full(len(c.P), .03, F), hexc("#9A8A6A")), rough=.75)

    def shirt_seams(P):
        x, z = np.abs(P[:, 0]), P[:, 2]
        yield np.where(z > .93, x - .222 - .10 * (z - 1.08), 9), P[:, 1] + z
        yield np.where((x > .24) & (z < 1.07), P[:, 1] - .10, 9), x
        yield np.where(z > 1.15, CLR(P) + .006, 9), P[:, 0] + z

    def shirt_p(c):
        r = white(c)
        for d, al in shirt_seams(c.P):
            r["col"] = mix(r["col"], WH_DK * .8, step(.0036, .001, np.abs(d)) * .30)
            r["col"] = mix(r["col"], WH_DK * .8, stitches(np.abs(d) - .0060, al, .0085, .0009) * .28)
        return r

    def pleat(P):
        x = np.abs(P[:, 0])
        h = .0016 * np.abs(np.sin(P[:, 0] / .011 * math.pi)) * (x < .075) * (P[:, 1] < .05) * (P[:, 2] < 1.19) + .0003 * cloth_weave(P, 1500) + .0010 * rumple(P, (24, 9, 9), 34, 4) * (x > .2)
        for d, al in shirt_seams(P):
            h = h - .0012 * step(.004, .001, np.abs(d)) + .0007 * stitches(np.abs(d) - .0060, al, .0085)
        return h
    ch.add(Part("shirt", shirt, ((-.56, -.16, .70), (.56, .32, 1.29)), shirt_p, 4200, pleat, None, .0048, smooth=4))
    ch.add(Part("vest", vest, ((-.20, -.17, .67), (.20, .30, 1.20)), vest_paint, 2300, vest_d, None, .0040, smooth=4, uv=1.25))
    ch.add(Part("piping", piping, ((-.21, -.18, .67), (.21, .31, 1.21)), lambda c: dict(col=mix(GOLD_DK, GOLD_LT, .5 + .5 * np.sin((c.P[:, 0] + c.P[:, 2] + c.P[:, 1]) * 1300)), rough=.40, metal=.5), 2200, None, None, .0030, cast=False, hide=False, uv=.75))
    sat = lambda k: (lambda c: dict(col=cloth(c, k, k * 2.6 + F(.05), k * .4, 3) * (.92 + .16 * np.sin((c.P[:, 0] + c.P[:, 2]) * 1500))[:, None], rough=.30))
    bt = [front(vb, .0, z) for z in (.925, .875, .825, .775)]
    small = [(bow, sat(hexc("#1F1B22")))] + [(lambda P, p=p, n=n: button(P, p + n * .015, n, .0100, .0045), metal) for p, n in bt]
    WLT = [(-.036, -.008), (.036, .003), (.036, .015), (-.036, .004)]
    welt = lambda P: smax(np.abs(vb(P) - F(.0155)) - F(.0040), np.maximum(polygon(np.stack([np.abs(P[:, 0]) - .092, P[:, 2] - .800], 1), WLT), P[:, 1] - .05), .002)
    small.append((welt, lambda c: dict(col=mix(cloth(c, WINE, WINE_LT, WINE_DK, 7, 1.5), GOLD, step(.0035, .0020, np.abs(polygon(np.stack([np.abs(c.P[:, 0]) - .092, c.P[:, 2] - .800], 1), WLT) + .0015)) * .8), rough=.45)))
    many(ch, "bow", small, ((-.14, -.19, .75), (.14, .02, 1.26)), 1200, vox=.0024, cast=False, hide=False, uv=1.35)

    # chips and a pencil stub in the vest's pockets, a name badge with a scribble, the strap on the back
    CHF = Frame(vb, .094, -.10, .812, False, .02, .016)
    chips = []
    for i, (dx, dz, k, k2) in enumerate(((-.016, .010, "#1E1C24", "#F4EFE2"), (.002, .016, "#C81E30", "#FFF4E4"), (.018, .010, "#1C7A4A", "#F4E8B8"))):
        def cs(q, dx=dx, dz=dz, i=i):
            r = q - A(dx, .001 + .0052 * (i - 1), dz)
            return np.maximum(smax(np.hypot(r[:, 0], r[:, 2]) - .0185, np.abs(r[:, 1]) - .0023, .001), -.004 - q[:, 2])

        def cp(c, q, dx=dx, dz=dz, k=hexc(k), k2=hexc(k2)):
            r, a = np.hypot(q[:, 0] - dx, q[:, 2] - dz), np.arctan2(q[:, 2] - dz, q[:, 0] - dx)
            t = step(.0125, .0132, r) * (np.abs((a / TAU * 6) % 1 - .5) < .22)
            t = np.maximum(t, step(.0008, .0003, np.abs(r - .0105) - .0004))
            t = np.maximum(t, step(.0004, -.0004, suit(np.stack([q[:, 0] - dx, q[:, 2] - dz], 1) / F(.0058), "spade") * .0058))
            return dict(col=mix(np.broadcast_to(k, (len(r), 3)), k2, t), rough=.32)
        chips.append((cs, cp))
    CHF.hang(ch, "chips", chips, (-.040, -.012, -.010), (.042, .014, .040), 520, bone=None, vox=.0018, uv=1.6)
    BGF = Frame(vb, .112, -.08, 1.035, False, .02, .012)
    def badge_p(c, q):
        m = metal(c)
        on = np.hypot(q[:, 0] / .0245, q[:, 2] / .0110) < 1
        sc = polyline(np.stack([((q[:, 0] + .018) % .0110) - .0055, q[:, 2]], 1), [(-.0045, -.003), (-.0015, .0038), (.0012, -.0030), (.0040, .0034)])[0]
        col = mix(hexc("#F6F0DE"), hexc("#3A2A6A"), step(.0011, .0005, sc) * (np.abs(q[:, 0]) < .018))
        return dict(col=np.where(on[:, None], col, m["col"]), rough=.3, metal=np.where(on, 0, .85).astype(F))
    BGF.hang(ch, "badge", [(lambda q: smax((np.sqrt((q[:, 0] / .028) ** 2 + (q[:, 2] / .0145) ** 2) - 1) * .0145, np.abs(q[:, 1]) - .0035, .002), badge_p)], (-.034, -.008, -.02), (.034, .010, .02), 200, bone=None, vox=.0019, uv=1.7)
    strap = lambda P: smax(np.abs(vb(P) - F(.0170)) - F(.0030), np.maximum(np.abs(P[:, 2] - .845) - .0105 + .003 * step(.03, .10, np.abs(P[:, 0])), np.maximum(np.abs(P[:, 0]) - .115, .05 - P[:, 1])), .002)
    SF = Frame(vb, .0, .24, .845, True, .02, .018)
    many(ch, "strap", [(strap, sat(hexc("#2A2226"))), (lambda P: (lambda q: np.maximum(box(q, (0, .003, 0), (.018, .0035, .016), .003), -box(q, (0, .003, 0), (.012, .02, .0095), .002)))(SF.loc(P)), lambda c: metal(c, **STEEL)),
                       (lambda P: (lambda q: box(q, (0, .004, 0), (.0022, .0030, .014), .001))(SF.loc(P)), lambda c: metal(c, **STEEL))], ((-.13, .04, .82), (.13, .27, .87)), 320, vox=.0028, cast=False, hide=False)
    band_ = lambda P: np.maximum(smax(solid(P) - F(.0060) - .0014 * np.abs(np.sin(P[:, 0] * 900)), np.abs(np.abs(P[:, 0]) - .335) - .0125, .004), .23 - np.abs(P[:, 0]))
    cuff = lambda P: smax(b.arms(P, tuple(r + .004 for r in SR)), np.abs(np.abs(P[:, 0]) - .553) - .021, .006)
    link = lambda P: np.minimum(beads(P, [(s_ * .556, .025, 1.040) for s_ in (1, -1)], .0090), beads(P, [(s_ * .335, .025, 1.055) for s_ in (1, -1)], .0085))

    def cuff_p(c):
        r = white(c)
        x = np.abs(np.abs(c.P[:, 0]) - .553)
        r["col"] = mix(r["col"], WH_DK * .7, stitches(x - .0155, np.arctan2(c.P[:, 1] - .09, c.P[:, 2] - 1.05) * .065, .0085, .0010) * .6)
        return r
    many(ch, "sleeves", [(band_, sat(hexc("#1F1B22"))), (cuff, cuff_p), (link, metal)], ((-.60, -.02, .94), (.60, .22, 1.18)), 1500, vox=.0040, cast=False, detail=lambda P: .0003 * cloth_weave(P, 1500))
    stripe = lambda c, d, r: dict(r, col=mix(r["col"], mix(hexc("#3A343E"), hexc("#7A7280"), .5 + .5 * np.sin(c.P[:, 2] * 40 + 2 * vnoise(c.P, 20, 3))), step(.0125, .0110, d)), rough=np.where(d < .012, .28, r["rough"]).astype(F))
    trs, trs_d, trs_p = slacks(b, (hexc("#26232A"), hexc("#524E5A"), hexc("#121015"), hexc("#5E5868")), .010, .138, .76, .0050, 1, stripe, .9, .8)
    ch.add(Part("trousers", trs, ((-.28, -.18, .10), (.28, .30, .78)), trs_p, 1900, trs_d, None, .0056, smooth=4, uv=.85))
    shoes2(ch, shoe_paint(hexc("#1E171A"), hexc("#7A686C"), clean=.9), w=.062, l=.150)
    ch.add(Part("deck", pack(LD, LH), (LD - .085, LD + .085), cards_paint(LD, LH, "club", 7), 260, None, "LeftHand", .0026, uv=2.2, shade=.5, brush=.3, cast=False, hide=False))
    ch.add(Part("packet", pack(RD, RH), (RD - .085, RD + .085), cards_paint(RD, RH, "diamond", 3), 260, None, "RightHand", .0026, uv=2.2, shade=.5, brush=.3, cast=False, hide=False))
    w1, w2 = bracelet(ch, "Right", .97, .0035, .0030), bracelet(ch, "Right", 1.02, .0030, .0026)
    rc = ch.J["LeftHandRing2"]
    many(ch, "bangle", [(w1.ring, metal), (w2.ring, lambda c: dict(metal(c, **STEEL), rough=.2))], (tuple(w1.c - .09), tuple(w1.c + .09)), 420, None, .0020, cast=False, hide=False, uv=1.1, carry=False)
    many(ch, "ring", [(lambda P: torus(P, rc, .0190, .0034, rotm(0, 90, 0)), metal), (lambda P: ell(P, rc + A(0, 0, .0225), (.0075, .0075, .0058)), flat(hexc("#C81E30"), .06))], (rc - .035, rc + .035), 220, "LeftHandRing2", .0017, cast=False, hide=False, uv=1.4)
    hands(ch, SK, nail=hexc("#B81F36"), red=.18, puff=-.0030, tris=3400)

    def pose(arm, t):
        br = loop(t, 2)
        sh = bump(t, .04, .50, .05)                                                # overhand shuffle
        dl = bump(t, .56, .94, .06)                                                # deals to both sides
        chop = (.5 - .5 * math.cos(TAU * 16 * t)) * sh
        k = max(0., math.sin(TAU * (t - .56) / .38 * 2)) if dl > 0 else 0.           # two throws
        who = 1 if t < .75 else -1
        stand(arm, (.006 * loop(t), .004, -.004), spine=(-1 + .6 * br, 0, 0), chest=(1 + br, 0, .8 * loop(t)),
              head=(5 * sh - 3 * dl * k + 2, 11 * dl * k * who, 3 * loop(t, 1, .2)))
        d = (.045, -.270, 1.085 + .004 * br + .008 * chop)
        grasp(arm, "Left", d, tuple(LD), point=(-.86, -.42, .05), palm=(-.05, -.42, .90), elbow=(.9, .1, -.9), curl=(16, 30, 26), thumb=(24, 20))
        # the packet stands behind the pack, backs to the customer, and drops into it; the hand stays behind the cards
        up = (d[0] - .012, d[1] + .030, d[2] + .058 + .050 * chop)
        far_ = (-.085 * who - .07, -.355, 1.150)
        w = dl * k
        grasp(arm, "Right", lerp3(up, far_, w), tuple(RD), point=lerp3((.86, -.22, .20), (.45, -.88, .10 + .30 * k), w), palm=lerp3((.10, -.90, .05), (.20, -.30, -.92), w), elbow=(-1, .1, -.45), curl=lerp3((14, 24, 20), (6, 10, 8), w), thumb=(18, 18))
    unfold(ch)
    return ch, pose, 8.0


# ================================================================================================ 6 CLUB: the DJ behind the bar
def star(U, r=.03, k=.42, n=5):
    """Signed distance of a five-pointed star round the origin."""
    return polygon(U, [((r if i % 2 == 0 else r * k) * math.sin(math.pi * i / n), (r if i % 2 == 0 else r * k) * math.cos(math.pi * i / n)) for i in range(2 * n)])


def club():
    CORNER = lid_corners((.0680, -.1480, 1.503), .0400, .0125, .06, .0170)
    ch = Character("Trader_Club")
    J = ch.J
    SK = hexc("#7E5034")
    PINK, PINK_LT, PINK_DK = hexc("#E0287C"), hexc("#FF7FB4"), hexc("#7E0F48")
    TEAL, TEAL_LT, TEAL_DK = hexc("#0FA3A8"), hexc("#6CE4DE"), hexc("#07525A")
    YEL, INK = hexc("#FFC72E"), hexc("#17151C")
    HAIR = hexc("#1C1416")
    b = body(ch, belly=((0, .058, .840), (.146, .110, .195)), chest=((0, .092, 1.005), (.190, .128, .175)), hips=((0, .085, .665), (.176, .134, .126)),
             sh=(.078, .070), slope=(.074, .060), neck=.070, leg=(.100, .082, .076))
    SR = (.096, .098, .094, .088, .092, .086, .068)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .04)

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(skin_(P) - F(.026) - F(.014) * bell(z, .82, .07), b.arms(P, SR, None, .0115, 5), .05)
        body_ = step(1.10, 1.0, z) * step(.735, .775, z) * step(.26, .20, q[:, 0])
        d = d - (.0125 * rumple(P, (4, 4, 17), 8) * bell(z, .775, .045) + .0075 * rumple(P @ rotm(0, 24, 0), (6, 6, 12), 21)) * body_      # blouses over the rib
        x = q[:, 0]
        a = np.arctan2(P[:, 1] - .1, z - 1.06)
        g = (.5 + .5 * np.sin(a * 11 + 5 * vnoise(P, 9, 2) + (P[:, 0] > 0) * 3)) ** 1.6
        d = d - .0085 * g * bell(x, .500, .026) * (x > .24)                                                  # gathers into the cuff
        return d - .0100 * rumple(P @ rotm(0, 0, 24), (16, 8, 8), 6) * bell(x, .410, .055) - .0070 * rumple(P, (12, 6, 6), 9) * bell(x, .262, .03)

    edge = lambda z: np.interp(z, [.66, .80, 1.0, 1.12, 1.20], [.042, .062, .088, .108, .110]).astype(F)

    def jacket(P):
        q, z = mx(P), P[:, 2]
        d = smax(solid(P), -np.maximum(q[:, 0] - edge(z), P[:, 1] - .05), .010)
        d = smax(d, -cone(P, (0, .09, 1.16), (0, .04, 1.42), .100, .145), .008)
        d = smax(smax(d, .715 - z, .008), q[:, 0] - .528, .008)
        return np.maximum(d, -skin_(P) - F(.0085))

    BOLT = [(.006, .030), (-.016, -.004), (-.003, -.004), (-.010, -.030), (.016, .006), (.003, .006), (.014, .030)]
    chest_s = lambda P: np.where(P[:, 1] < .05, star(np.stack([P[:, 0] - .152, P[:, 2] - .985], 1), .036), 9)
    arm_u = lambda P: np.stack([np.arctan2(P[:, 1] - .10, P[:, 2] - 1.06) * .092 + .012, np.abs(P[:, 0]) - .388], 1)
    arm_r = lambda P: np.where((np.abs(P[:, 0]) > .30) & (P[:, 2] > .98), np.hypot(*arm_u(P).T), 9)
    back_r = lambda P: np.where(P[:, 1] > .10, np.hypot(P[:, 0], P[:, 2] - .960), 9)
    PKT = [(.118, .770), (.176, .872), (.193, .863), (.136, .760)]                                           # slanted welt pockets
    pkt = lambda P: np.where(P[:, 1] < .10, polygon(np.stack([np.abs(P[:, 0]), P[:, 2]], 1), PKT), 9)
    shs = lambda P: np.where(P[:, 2] > .90, np.abs(P[:, 0]) - .222 - .10 * (P[:, 2] - 1.08), 9)

    def j_seams(P):
        x, z = np.abs(P[:, 0]), P[:, 2]
        yield shs(P), P[:, 1] + z
        yield np.where((x > .24) & (z < 1.07), P[:, 1] - .10, 9), x
        yield np.where((z < .95) & (x > .12) & (P[:, 1] > .02), P[:, 1] - .080, 9), z
        yield np.where((P[:, 1] > .05) & (x < .30), z - 1.108 + .05 * x, 9), P[:, 0]
        yield np.where((P[:, 1] < .05) & (z < 1.13), x - edge(z) - .0165, 9), z

    def jacket_paint(c):
        P, z = c.P, c.P[:, 2]
        x = np.abs(P[:, 0])
        slv = step(-.004, .004, np.where(z > .90, shs(P), -1))
        col = mix(cloth(c, PINK, PINK_LT, PINK_DK, 1, 1.2), cloth(c, TEAL, TEAL_LT, TEAL_DK, 2, 1.2), slv)
        st = np.maximum(step(.0082, .0070, np.abs(x - .300)), step(.0082, .0070, np.abs(x - .330))) * slv
        col = mix(col, hexc("#FFF4DE") * (.88 + .12 * np.sin(np.arctan2(P[:, 1] - .1, z - 1.06) * 160))[:, None], st)
        dk = mix(np.broadcast_to(PINK_DK, (len(P), 3)), TEAL_DK, slv)
        th = mix(np.broadcast_to(PINK_LT, (len(P), 3)), TEAL_LT, slv)
        for d, al in j_seams(P):
            col = mix(col, dk, step(.0050, .001, np.abs(d)) * .8)
            col = mix(col, th, stitches(np.abs(d) - .0065, al, .0090, .0011) * .75)
        fr = P[:, 1] < .05
        zp = x - edge(z)
        teeth = step(.3, .6, np.abs((z / .0075) % 1 - .5) * 2)
        tape = step(.0115, .0100, zp) * fr * (z < 1.13)
        col = mix(col, INK, tape)
        col = mix(col, mix(GOLD_DK, GOLD_LT, teeth), step(.0062, .0050, zp) * tape)
        pc = pkt(P)                                                                                          # leather-edged pocket
        col = mix(col, INK, step(.0010, -.0010, pc))
        col = mix(col, YEL, stitches(pc + .0045, z, .0085, .0011) * .9)
        s_ = chest_s(P)
        thr = .84 + .16 * np.sin((P[:, 0] * .8 + z) * 1500)                                                    # satin stitch
        col = mix(col, INK, step(.0052, .0040, s_))
        col = mix(col, YEL * thr[:, None], step(.0008, -.0008, s_))
        r = arm_r(P)
        col = mix(col, INK * 1.4, step(.046, .0445, r))
        col = mix(col, PINK * (.86 + .14 * np.sin(np.arctan2(*arm_u(P).T) * 90))[:, None], step(.0030, .0022, np.abs(r - .0425)))
        col = mix(col, YEL * thr[:, None], step(.0008, -.0008, np.where(r < .05, polygon(arm_u(P), BOLT), 9)))
        # a record on the back, embroidered: grooves are threads, two light wedges, a star on the label
        r = back_r(P)
        an = np.arctan2(P[:, 0], z - .960)
        rec = mix(INK, hexc("#4A4654"), step(.4, 1, np.abs(np.sin(r * 620))) * .5 + .55 * bell(np.sin(2 * an + .6), 1, .12) * (.6 + .4 * np.sin(an * 260)))
        col = mix(col, YEL * (.84 + .16 * np.sin(an * 180))[:, None], step(.114, .1125, r))
        col = mix(col, rec, step(.1055, .1040, r))
        col = mix(col, TEAL_LT * (.88 + .12 * np.sin(an * 80))[:, None], step(.0400, .0385, r))
        col = mix(col, PINK * thr[:, None], step(.0008, -.0008, np.where(r < .05, star(np.stack([P[:, 0], z - .960], 1), .030), 9)))
        col = mix(col, INK, step(.0050, .0040, r))
        for k, a0 in enumerate((-.9, -.45, 0, .45, .9)):                                                       # five little stars over it
            col = mix(col, YEL, step(.0006, -.0006, np.where(P[:, 1] > .1, star(np.stack([P[:, 0] - .137 * math.sin(a0), z - .960 - .137 * math.cos(a0)], 1), .0105), 9)))
        rb = step(1.186, 1.190, z) * (x < .19)                                          # ribbed stand-up collar
        cl = cloth(c, INK, hexc("#4A4654"), hexc("#08070A"), 3) * (.72 + .4 * np.abs(np.sin(np.arctan2(P[:, 0], -(P[:, 1] - .08)) * 40)))[:, None]
        cl = mix(cl, YEL, np.maximum(step(.0052, .0038, np.abs(z - 1.204)), step(.0052, .0038, np.abs(z - 1.224))))
        col = grime(mix(col, cl, rb), c, np.full(len(P), .04, F), hexc("#4A2A3A"))
        emb = np.clip(step(.115, .113, back_r(P)) + step(.047, .045, arm_r(P)) + step(.006, .004, s_), 0, 1)
        return dict(col=col, rough=np.clip(.53 - .07 * step(.4, .7, fbm(P, 9, 2, 3)) + .35 * rb + .30 * emb + .3 * (pc < 0), 0, 1))

    def jacket_d(P):
        h = .0010 * (fbm(P, 24, 3, 5) - .5) + .0014 * rumple(P, (9, 9, 30), 33, 4) + .0018 * step(.0062, .0050, np.abs(P[:, 0]) - edge(P[:, 2])) * (P[:, 1] < .05) * (.4 + .6 * step(.3, .6, np.abs((P[:, 2] / .0075) % 1 - .5) * 2))
        for d, al in j_seams(P):
            h = h - .0015 * step(.0042, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .0065, al, .0090) - .0008 * bell(np.abs(d), .012, .004) * vnoise(P, 80, 3)      # puckered
        r = back_r(P)
        h = h + .0016 * step(.1150, .1125, r) + .0005 * step(.106, .104, r) * np.abs(np.sin(r * 620)) + .0010 * step(.0400, .0385, r) + .0008 * step(.0008, -.0008, np.where(r < .05, star(np.stack([P[:, 0], P[:, 2] - .960], 1), .030), 9))
        r = arm_r(P)
        h = h + .0018 * step(.0465, .0440, r) + .0008 * step(.0008, -.0008, np.where(r < .05, polygon(arm_u(P), BOLT), 9)) + .0014 * step(.0055, .0040, chest_s(P)) + .0010 * step(.0008, -.0008, chest_s(P))
        return h + .0022 * step(.0015, -.0015, pkt(P)) - .0020 * bell(pkt(P), -.0085, .0014)
    tee = lambda P: np.maximum(np.maximum(skin_(P) - F(.0055), np.maximum(.66 - P[:, 2], P[:, 1] - .10)),
                               np.maximum(np.maximum(np.abs(P[:, 0]) - .155, P[:, 2] - 1.19), .085 - np.hypot(P[:, 0], (P[:, 2] - 1.235) * .75)))

    def tee_paint(c):
        P = c.P
        col = cloth(c, INK, hexc("#3E3A48"), hexc("#08070A"), 4)
        w = .0165
        k = np.floor(P[:, 0] / w)
        top = .860 + .115 * np.abs(np.sin(k * 1.9 + .8)) * bell(k + .5, 0, 5.5) + .012
        on = (np.abs((P[:, 0] / w) % 1 - .5) < .38) & (np.abs((P[:, 2] / .0115) % 1 - .5) < .36) & (P[:, 2] < top) & (P[:, 2] > .845) & (np.abs(k + .5) < 6)
        h = (P[:, 2] - .845) / .125
        lv = np.where((h < .45)[:, None], hexc("#3CF08A"), np.where((h < .75)[:, None], YEL, hexc("#FF3C78")))
        crack = step(.36, .44, fbm(P, 90, 2, 6))                                                                # the print has been washed often
        col = mix(col, lv, on * (.35 + .65 * crack))
        return dict(col=grime(col, c, np.full(len(P), .04, F)), rough=.85 - .25 * on)

    # ---- ribbed collar, cuffs and hem
    hem = lambda P: np.maximum(smax(np.maximum(solid(P) + F(.004), -skin_(P) - F(.007)), np.abs(P[:, 2] - .700) - .028, .010), np.where(P[:, 1] < .05, edge(P[:, 2]) - np.abs(P[:, 0]), -1))
    cuffs = lambda P: smax(b.arms(P, tuple(r - .010 for r in SR)), np.abs(np.abs(P[:, 0]) - .548) - .026, .010)

    def rib(along, k):
        def f_(c):
            a = along(c.P)
            col = cloth(c, INK, hexc("#4A4654"), hexc("#08070A"), 3)
            col = mix(col, YEL, step(.0048, .0034, np.abs(np.abs(a) - .010)))
            return dict(col=col * (.72 + .4 * np.abs(np.sin(k(c.P))))[:, None], rough=.92)
        return f_
    ribs = [(hem, rib(lambda P: P[:, 2] - .700, lambda P: np.arctan2(P[:, 0], -(P[:, 1] - .07)) * 55)),
            (cuffs, rib(lambda P: np.abs(P[:, 0]) - .548, lambda P: np.arctan2(P[:, 1] - .09, P[:, 2] - 1.05) * 18))]

    # ---- head: long, square chin, big grin
    f = face(skull=((0, .020, 1.565), (.166, .184, .188)), jaw=((0, -.012, 1.402), (.146, .150, .134)), chin=((0, -.134, 1.316), (.058, .040, .040)), cheek=((.094, -.122, 1.440), (.050, .046, .040)),
             lid=(.0125, .06), low=.0190, bag=0, extra=lambda P, q, d: CORNER(q, d), ear=1.0, ridge=.028, folds=.6, nose=big_nose(.004, 1.25, ((0, -.226, 1.446), (.036, .032, .030)), .036, r=(.016, .020, .026)),
             mouth=NS(z=1.352, w=.068, c=.95, skew=.10, open=.021, up=.0075, lo=.0115))

    CF = 44.

    more = lambda idn, k: (idn * k) % 1                                                                       # further random numbers of a curl

    def curl_(P):
        """Curls of different size: some big, some broken up into small ones. -> distance from the middle, id, offset, how small"""
        W = P + F(.011) * np.stack([vnoise(P, 13, 21), vnoise(P, 13, 22), vnoise(P, 13, 23)], 1)
        r, idn, o = cells(W, 37.)
        r2, id2, o2 = cells(W, 66., 2)
        sm = more(idn, 57.31) < .38
        return np.where(sm, r2, r), np.where(sm, id2, idn), np.where(sm[:, None], o2, o), sm

    def hair(P):  # flat-top built of small tight curls
        q = P - A(0, .022, 1.700)
        k = 1 - .55 * np.clip(q[:, 2], -.12, .2)
        d = box(np.stack([q[:, 0] * k, q[:, 1] * k, q[:, 2]], 1), (0, 0, 0), (.154, .164, .114), .042)
        r, idn, _, sm = curl_(P)
        dp = more(idn, 211.7)
        d = d - np.where(sm, .0070, .0125) * (.45 + .85 * dp) * (np.sqrt(np.clip(1 - .95 * r * r, 0, 1)) - .55) - .0075 * (idn - .5)
        d = smax(d, -np.maximum(P[:, 2] - 1.622 + .35 * np.clip(np.abs(P[:, 0]) - .09, 0, 1) + .010 * (dp - .5), P[:, 1] + .02), .008)       # brow line
        d = smax(d, 1.585 + .012 * (idn - .5) - P[:, 2], .02)
        return smax(d, -f.base(P) - .008, .002)

    def coil_(P):
        """Relief of the curls: a thread wound round each curl's own axis, tight or loose, either way round."""
        r, idn, o, sm = curl_(P)
        c = P - A(0, .022, 1.690)
        n = c / A(.154, .164, .114)
        n = np.sign(n) * np.abs(n) ** 3
        n = n / (norm(n)[:, None] + F(1e-6))
        n = n + F(1.5) * (np.stack([more(idn, 97.13), more(idn, 151.9), more(idn, 331.7)], 1) - .5)
        n = n / norm(n)[:, None]
        h = (o * n).sum(1)
        t = o - h[:, None] * n
        e = np.cross(n, A(.31, .17, .93)[None])
        e = e / (norm(e)[:, None] + F(1e-6))
        a = np.arctan2((t * np.cross(n, e)).sum(1), (t * e).sum(1))
        way = np.where(more(idn, 17.77) < .5, -1, 1)
        w = (norm(t) * (9 + 11 * more(idn, 611.3)) + way * a + h * (4 + 9 * more(idn, 43.1)) + idn * 6.28 + 1.3 * vnoise(P, 60, 6))
        s_ = np.where(more(idn, 73.9) < .36, .25 + .75 * vnoise(o @ rotm(20, 40, 0) + idn[:, None] * F(9), (3.2, 9., 9.), 9), .5 + .5 * np.sin(w)) * step(1.05, .55, r) * (.45 + .55 * more(idn, 211.7))
        return s_ + .35 * vnoise(P, 420, 5), r, idn

    def hair_p(c):
        z = c.P[:, 2]
        v, r, idn = coil_(c.P)
        v = np.clip(v, 0, 1)
        dk = step(.95, .45, r)
        col = mix(HAIR * .55, HAIR * 2.3 + F(.025), v * dk) * (.75 + .55 * idn)[:, None]
        tip = step(1.742, 1.792, z + .050 * (idn - .5))                                                          # bleached tips, curl by curl
        col = mix(col, mix(hexc("#A8681A"), hexc("#FFDC6A"), v * dk) * (.80 + .30 * idn)[:, None], tip)
        return dict(col=mix(col, col * 1.4, c.edge * .3), rough=.80 - .2 * v)
    curls = lambda P: .0026 * coil_(P)[0]
    FZ = []
    _r = random.Random(3)
    for _k in range(26):                                                                                       # single hairs that stand off
        a, up = _r.uniform(0, TAU), _r.uniform(1.64, 1.80)
        d0 = A(math.sin(a), math.cos(a), 0)
        p0 = A(0, .022, up) + d0 * F(.150 if up < 1.78 else .120)
        FZ.append([tuple(p0), tuple(p0 + d0 * F(.018) + A(_r.uniform(-.01, .01), _r.uniform(-.01, .01), .008)), tuple(p0 + d0 * F(.026) + A(_r.uniform(-.014, .014), _r.uniform(-.014, .014), _r.uniform(-.004, .020)))])

    def fade(c, r):  # shaved sides, a line cut in
        P, z = c.P, c.P[:, 2]
        x = np.abs(P[:, 0])
        side = step(-.105, -.030, P[:, 1] - .10 * (z - 1.55)) * step(1.395, 1.60, z) * step(.40, .60, z - 1.0) * (norm((mx(P) - A(.190, .020, 1.485)) * A(1, 1, .8)) > .050)
        dots = .55 + .45 * step(.35, .65, vnoise(P, 480, 3))
        line = bell(z - 1.565 - .25 * (P[:, 1] + .02), 0, .0035) * step(.12, .15, x)
        line = np.maximum(line, bell(z - 1.545 - .25 * (P[:, 1] + .02), 0, .0028) * (P[:, 0] > .12) * (P[:, 1] > .02))      # a second one on his left
        r["col"] = mix(r["col"], HAIR * .9, side * dots * .92 * (1 - line))
        r["col"] = mix(r["col"], HAIR, bell(np.hypot(P[:, 0], (z - 1.300) * .9), 0, .017) * dots * .85 * (P[:, 1] < -.10))        # soul patch
        r["rough"] = np.where(side > .3, .75, r["rough"]).astype(F)
        return r

    # ---- mirrored sunglasses
    GC, GR = (.066, -.214, 1.500), rotm(-5, 0, 13)
    gl = lambda P: (mx(P) - A(*GC)) @ GR

    def lshape(g):
        U = np.abs(np.stack([g[:, 0], g[:, 2] + .10 * g[:, 0]], 1)) - A(.052 - .020, .036 - .020)
        return np.sqrt((np.maximum(U, 0) ** 2).sum(1)) + np.minimum(U.max(1), 0) - F(.020)

    def frame_(P):
        q, g = mx(P), gl(P)
        d = smax(np.abs(lshape(g)) - .0052, np.abs(g[:, 1]) - .0060, .003)
        d = np.minimum(d, chain(q, [(0, -.228, 1.512), (.014, -.227, 1.511), (.022, -.223, 1.508)], [.0050] * 3))
        return np.minimum(d, chain(q, [(.116, -.200, 1.512), (.160, -.150, 1.516), (.185, -.060, 1.516), (.192, .020, 1.512)], [.0070, .0066, .0058, .0050]))
    lens = lambda P: (lambda g: np.maximum(np.abs(g[:, 1] + .008 * (1 - (g[:, 0] / .055) ** 2)) - .0022, lshape(g)))(gl(P))

    def lens_paint(c):
        g = gl(c.P)
        col = mix(hexc("#FF8A1E"), hexc("#D0207A"), step(-.030, .010, g[:, 2]))
        col = mix(col, hexc("#3A1E8C"), step(.008, .036, g[:, 2]))
        s = g[:, 0] * .75 + g[:, 2] * .65
        return dict(col=mix(col, hexc("#FFF2E0"), (bell(s, .018, .0060) + .6 * bell(s, .032, .0026)) * .85), rough=.05)

    # ---- headphones round the neck
    HP, HN = front(solid, .134, 1.112)
    HB = basis(HN)
    HC = HP + HN * .020

    def cup(P):
        q = (mx(P) - HC) @ HB
        r = np.hypot(q[:, 0], q[:, 2])
        return smax(r - .058 + .012 * step(.0, .022, q[:, 1]), np.abs(q[:, 1] - .004) - .022, .008)

    def cushion_(P):
        q = (mx(P) - HC) @ HB
        return np.sqrt((np.hypot(q[:, 0], q[:, 2]) - .044) ** 2 + (q[:, 1] + .014) ** 2) - .0180
    BAND = curve([tuple(HC + HN * .010), (.176, -.010, 1.205), (.172, .095, 1.256), (.122, .212, 1.252), (0, .256, 1.238)], 5)
    band = lambda P: chain(mx(P), BAND, [.0105] * len(BAND)) + .0
    padb = lambda P: smax(chain(mx(P), BAND, [.0165] * len(BAND)), .165 - P[:, 1], .006)

    def cup_paint(c):
        q = (mx(c.P) - HC) @ HB
        r = np.hypot(q[:, 0], q[:, 2])
        col = mix(hexc("#F4F1EA"), hexc("#B8B2A8"), step(.6, .3, fbm(c.P, 40, 2, 3)) * .4)
        col = mix(col, YEL, step(.0340, .0325, r) * (q[:, 1] > .005))
        col = mix(col, INK, step(.0008, -.0008, star(q[:, [0, 2]], .025)) * (q[:, 1] > .005))
        col = mix(col, PINK, bell(r, .0460, .0026) * (q[:, 1] > 0))
        col = mix(col, hexc("#8A857C"), np.maximum(bell(r, .0350, .0008), bell(q[:, 1], .012, .0008) * (r > .05)) * .8)      # joints of the shell
        a = np.arctan2(q[:, 0], q[:, 2])
        for a0 in (.8, 2.9, 5.0):
            sc = np.hypot(q[:, 0] - .0530 * math.sin(a0) * .97, q[:, 2] - .0530 * math.cos(a0) * .97)
            col = mix(col, hexc("#4A4650"), step(.0032, .0024, sc) * (q[:, 1] > 0))
        scr = step(.84, .95, vnoise(c.P @ rotm(20, 35, 15), (260, 26, 40), 3)) * (q[:, 1] > .005)
        return dict(col=grime(mix(col, hexc("#7A746A"), scr * .5), c, np.full(len(r), .06, F)), rough=.28 + .2 * scr)

    # ---- chain
    lay = lambda P: skin_(P) - F(.0055)
    NK = [(.082, 1.130), (.074, 1.090), (.056, 1.050), (.030, 1.022), (.0, 1.012)]
    B1 = curve(on_front(lay, NK + [(-x, z) for x, z in NK[-2::-1]], .008), 3)
    PC, PN = front(lay, 0, .982)
    PB = basis(PN)
    pend = lambda P: (lambda q: smax(star(q[:, [0, 2]], .027, .45), np.abs(q[:, 1]) - .0050, .003))((P - PC - PN * .010) @ PB)

    # ---- glass in the left hand (open end on the thumb side), towel in the right palm
    M = (float(J["LeftHandMiddle1"][0]) + .016, -.006, .954)
    gq = lambda P: P - A(*M)

    def glass(P):
        q = gq(P)
        r = np.hypot(q[:, 0], q[:, 2])
        a = np.arctan2(q[:, 0], q[:, 2])
        R = .043 - .075 * np.clip(q[:, 1], -.12, .12)
        fac = .0022 * np.abs(np.sin(a * 5)) * step(-.030, -.010, q[:, 1])
        d = smax(r - R + fac, np.abs(q[:, 1]) - .108, .004)
        return np.maximum(d, -np.maximum(r - R + .0062, q[:, 1] - .086))

    def glass_paint(c):
        q = gq(c.P)
        a = np.arctan2(q[:, 0], q[:, 2])
        col = mix(hexc("#A9D4DC"), hexc("#EAFBFC"), step(.2, .8, np.abs(np.sin(a * 5))) * .6 + .4 * c.edge)
        col = mix(col, hexc("#FFFFFF"), bell(np.sin(a * 2 + .5), 1, .05) * .9)
        col = mix(col, hexc("#5E9AA8"), step(.070, .095, q[:, 1]) * .5)
        g = np.maximum(step(.0030, .0022, np.abs(q[:, 1] + .092)), step(.0014, .0008, np.abs(q[:, 1] + .085)))      # gilt lines under the rim
        U = np.stack([((a / TAU * 5) % 1 - .5) * TAU / 5 * .048, q[:, 1] + .058], 1)
        g = np.maximum(g, step(.0006, -.0006, star(U, .0120)))
        g = np.maximum(g, step(.0010, .0005, np.abs(q[:, 1] + .040)))
        bub = step(.36, .28, cells(c.P, 110, 4)[0]) * step(.045, .075, q[:, 1])                                  # bubbles in the thick foot
        col = mix(col, hexc("#F4FFFF"), bub * .7)
        sm = step(.55, .75, fbm(c.P, 34, 2, 8)) * step(.05, .02, np.abs(q[:, 1] - .015)) * (1 - g)                 # finger marks he is after
        return dict(col=mix(mix(col, hexc("#C9D6D4"), sm * .45), GOLD, g * .95), rough=np.clip(.05 + .35 * sm + .2 * g, 0, 1), metal=.7 * g)
    TC = A(-.782, .060, .944)

    def tw(P):
        q = P - TC
        a = np.arctan2(q[:, 1], q[:, 0])
        return q, a, -.105 + .016 * np.sin(a * 3 + 2)                                                          # z of the lower edge

    def towel(P):
        q, a, lo = tw(P)
        w = .012 * np.sin(a * 5 + 1 + 1.2 * np.sin(a * 2)) * np.clip(-q[:, 2] / .05, 0, 1) + .005 * np.sin(a * 11 + 3 * vnoise(P, 12, 2))
        d = ell(q, (0, 0, -.045), (.112, .124, .105)) - 1.5 * w - .0060 * rumple(P, (14, 14, 6), 5) * step(-.02, .01, q[:, 2])
        d = np.maximum(d, -(d + F(.0095)))
        fr = lo - .010 * np.abs(np.sin(a * 38)) ** .7 * step(.0, .010, .010 + 0 * a)                               # fringe
        return smax(d, fr - q[:, 2], .0015)

    def towel_paint(c):
        q, a, lo = tw(c.P)
        col = cloth(c, hexc("#E9E4D4"), hexc("#FFFDF4"), hexc("#B4AC9A"), 3)
        w = np.maximum(np.abs(((a * .115) / .0090) % 1 - .5), np.abs((q[:, 2] / .0090) % 1 - .5)) * 2                  # waffle weave
        col = col * (.78 + .24 * step(.35, .85, w))[:, None]
        t = a * .07
        s_ = np.maximum(step(.0042, .0030, np.abs((t / .030) % 1 - .5) * .030), step(.0014, .0008, np.abs((t / .030 + .24) % 1 - .5) * .030))
        s_ = np.maximum(s_, np.maximum(step(.0040, .0030, np.abs(q[:, 2] - lo - .026)), step(.0014, .0008, np.abs(q[:, 2] - lo - .034))))
        col = mix(col, TEAL, s_ * .85)
        hemz = q[:, 2] - lo
        col = mix(col, hexc("#B4AC9A"), step(.0012, .0006, np.abs(hemz - .010)) * .8)
        wet = step(.52, .66, fbm(c.P, 14, 2, 6))
        col = mix(col, col * .70, wet * .55)
        wine = step(.0, -.006, np.hypot(q[:, 0] - .03, q[:, 1] + .10) - .020 - .010 * vnoise(c.P, 50, 2))
        return dict(col=mix(col, hexc("#B8386A"), wine * .55), rough=.95 - .2 * wet)

    def towel_d(P):
        q, a, lo = tw(P)
        w = np.maximum(np.abs(((a * .115) / .0090) % 1 - .5), np.abs((q[:, 2] / .0090) % 1 - .5)) * 2
        return .0020 * step(.35, .95, w) * step(.008, .012, q[:, 2] - lo) + .0006 * vnoise(P, 420, 2)

    # ---- trainers: rubber cup sole with ribs in the relief (no jagged lugs), padded collar, tongue
    SO, SL, SW = A(.163, .018, 0), .165, .070
    sq = lambda P: mx(P) - SO

    def trainer(P):
        q = sq(P)
        wy = (SW + .008) * (1 - .16 * bell(q[:, 1], .02, .06) - .10 * step(.02, SL, q[:, 1]))
        ry = np.clip(np.abs(q[:, 1]) - (SL + .006 - wy), 0, None)
        out = np.sqrt(q[:, 0] ** 2 + ry * ry) - wy
        z0 = .012 * step(-.09, -.17, q[:, 1]) + .008 * step(.10, .17, q[:, 1])                                   # toe and heel curl up
        sole = smax(out - .003 * bell(q[:, 2], .012, .010), np.abs(q[:, 2] - .026 - z0 * .5) - .026 + z0 * .5, .010)
        up = ell(q, (0, -SL * .52, .048), (SW * 1.00, SL * .50, .066))
        up = smin(up, cone(q, (0, -SL * .35, .058), (0, SL * .52, .062), SW * .80, SW * .90), .04)
        up = smin(up, cone(q, (0, SL * .50, .06), (0, SL * .55, .128), SW * .90, .074), .05)
        up = np.maximum(up, .02 - q[:, 2])
        up = smin(up, torus(q, (0, SL * .55, .132 + .10 * 0), .070, .0145), .010)
        tg = box(q, (0, .012, .148), (.030, .0085, .042), .010, rotm(24, 0, 0))
        up = smin(up, tg, .006)
        up = np.minimum(up, smax(up - .0065, laces(q, SL), .003))
        cap_ = smax(up - .0040, np.maximum(q[:, 1] + .098, .030 - q[:, 2]), .004)                                 # toe cap lies on top
        return np.minimum(np.minimum(up, cap_), sole)

    def t_paint(c):
        P, q, z = c.P, sq(c.P), c.P[:, 2]
        col = leather(c, hexc("#E6E1D6"), hexc("#FFFFFF"), 4)
        toe = step(-.095, -.099, q[:, 1]) * step(.050, .054, z)
        col = mix(col, leather(c, TEAL, TEAL_LT, 5), toe)
        heel = step(.105, .109, q[:, 1]) * step(.050, .054, z) * step(.128, .124, z)
        col = mix(col, leather(c, YEL, hexc("#FFF0B0"), 6), heel)
        U = np.stack([q[:, 1] - .058, z - .088], 1)
        sd = np.where(np.abs(q[:, 0]) > .035, star(U, .026), 9)
        col = mix(col, INK, step(.0036, .0026, sd))
        col = mix(col, PINK, step(.0006, -.0006, sd))
        for d, al in ((q[:, 1] + .103, q[:, 0]), (q[:, 1] - .113, z), (np.where(np.abs(q[:, 0]) > .02, np.abs(q[:, 0]) - .046, 9) + 9 * ((q[:, 1] > .05) | (q[:, 1] < -.085)), q[:, 1])):
            col = mix(col, hexc("#8E877C"), stitches(d, al, .0085, .0011) * step(.054, .058, z) * .8)
        lc = laces(q, SL)
        eye_ = np.hypot(np.abs(q[:, 0]) - .040, ((.72 * q[:, 1] + .69 * q[:, 2] - .30 * np.abs(q[:, 0])) / .0215 % 1 - .5) * .0215)
        col = mix(col, GOLD, step(.0052, .0040, eye_) * (q[:, 1] < .05) * (z > .085) * (lc < .012))
        col = mix(col, mix(PINK_DK, PINK_LT, .5 + .5 * np.sin(q[:, 0] * 1100 + q[:, 2] * 600)), step(.0015, -.0010, lc))
        so = step(.0530, .0515, z)
        s_ = mix(PINK, PINK_LT, c.edge * .7)
        s_ = mix(s_, hexc("#FFF6EA"), step(.0050, .0040, np.abs(z - .040)))
        s_ = mix(s_, PINK_DK, step(.0008, .0003, np.abs(z - .034)) * .8)
        col = mix(col, s_, so)
        g = .06 + .42 * step(.030, .0, z) + .20 * step(-.10, -.16, q[:, 1]) * step(.5, .7, fbm(P, 30, 2, 4))
        return dict(col=grime(col, c, g, hexc("#5E5048"), 26), rough=mix(F(.42), F(.75), so))

    def t_det(P):
        q, z = sq(P), P[:, 2]
        h = .0005 * fbm(P, 70, 3, 1) - .0014 * bell(((q[:, 1] + .062 + .02 * vnoise(P, 30, 2)) / .012) % 1, .5, .14) * bell(q[:, 1], -.066, .02) * step(.055, .065, z)
        h = h - .0016 * step(.35, .15, np.abs((z / .0062) % 1 - .5) * 2) * step(.034, .031, z)                        # ribs round the sole
        herr = np.abs(((q[:, 1] + .35 * np.abs(((q[:, 0] / .030) % 1) - .5) * .06) / .012) % 1 - .5) * 2
        h = h + .0022 * step(.35, .65, herr) * step(.006, .002, z)                                                     # herringbone underneath
        h = h - .0014 * bell(z, .0520, .0012)
        return h + .0008 * stitches(q[:, 1] + .103, q[:, 0], .0085) * step(.054, .058, z) + .0010 * step(.0036, .0026, np.where(np.abs(q[:, 0]) > .035, star(np.stack([q[:, 1] - .058, z - .088], 1), .026), 9))

    # ---- trousers, and what hangs on them
    def t_side(c, d, r):
        col = mix(r["col"], hexc("#EFEBE0"), step(.0125, .0115, d))
        col = mix(col, PINK, step(.0040, .0030, d))
        return dict(r, col=col)
    trs, trs_d, trs_p = slacks(b, (hexc("#2A2833"), hexc("#5A566A"), hexc("#100F15"), hexc("#7A7690")), .016, .108, .72, .0, 3, t_side, 1.1)

    ch.carrier(b.solid, ((-.66, -.26, .10), (.66, .36, 1.38)), 8)
    f.parts(ch, f.paint(SK, nred=.12, nc=(0, -.226, 1.446), blush=.14, red=hexc("#8E3A2A"), lip=hexc("#8E4A40"), lid_a=.3, extra=fade), hexc("#3A2416"),
            f.brows([(.024, 1.572, .0065), (.060, 1.590, .0088), (.102, 1.584, .0070), (.134, 1.558, .0020)], .008, .007, lift=.012), hair_paint(HAIR, hexc("#4A3630"), 3), (.0, -1, 0), veins=.1,
            teeth_p=f.teeth_paint(hexc("#FFF9EA"), gold=(1,)))
    ch.add(Part("hair", hair, ((-.25, -.25, 1.55), (.25, .29, 1.86)), hair_p, 4200, curls, "Head", .0040, uv=1.3))
    ch.add(Part("frizz", lambda P: wisps(P, FZ, .0022), ((-.25, -.22, 1.60), (.25, .26, 1.88)), hair_paint(hexc("#5A3A1C"), hexc("#FFD65C"), 5), 520, None, "Head", .0019, uv=.6, shade=.3, cast=False, hide=False))
    hoop = lambda P: torus(P, (.190, -.006, 1.408), .0135, .0030, rotm(0, 0, 0) @ rotm(0, 90, 0))
    stud_ = lambda P: ell(P, (-.196, -.012, 1.428), (.0062, .0075, .0075))
    many(ch, "earring", [(hoop, metal), (stud_, metal)], ((-.22, -.04, 1.38), (.22, .03, 1.45)), 260, "Head", .0018, cast=False, hide=False, uv=1.3)
    many(ch, "sunglasses", [(frame_, lambda c: dict(col=mix(INK, hexc("#5A5668"), c.edge * .7), rough=np.where(np.abs(c.P[:, 0]) > .118, .60, .26).astype(F))), (lens, lens_paint)], ((-.21, -.25, 1.44), (.21, .04, 1.56)), 1500, "Head", .0026, cast=False, hide=False, uv=1.4)
    neck_part(ch, b, SK, z=(1.08, 1.34))
    ch.add(Part("chest", skin_, ((-.13, -.14, 1.05), (.13, .10, 1.20)), lambda c: dict(col=skin(c, SK, 3), rough=.55), 260, None, None, .0065))
    ch.add(Part("tee", tee, ((-.16, -.16, .65), (.16, .11, 1.20)), tee_paint, 1100, lambda P: .0004 * cloth_weave(P, 1400) + .0024 * rumple(P, (12, 12, 7), 4), None, .0050))
    ch.add(Part("jacket", jacket, ((-.55, -.22, .69), (.55, .34, 1.26)), jacket_paint, 5600, jacket_d, None, .0052, smooth=4, uv=1.15))
    many(ch, "ribs", ribs, ((-.60, -.20, .65), (.60, .34, 1.27)), 2100, vox=.0046, cast=False,
         detail=lambda P: .0016 * np.abs(np.sin(np.where(np.abs(P[:, 0]) > .45, np.arctan2(P[:, 1] - .09, P[:, 2] - 1.05) * 18, np.where(P[:, 2] > 1, np.arctan2(P[:, 0], -(P[:, 1] - .08)) * 40, np.arctan2(P[:, 0], -(P[:, 1] - .07)) * 55)))))
    many(ch, "phones", [(cup, cup_paint), (cushion_, lambda c: dict(col=leather(c, INK, hexc("#5A5664")), rough=.6)), (band, lambda c: metal(c, hexc("#C8C6C2"), hexc("#6A6764"), hexc("#FFFFFF"), 3, .25)),
                        (padb, lambda c: dict(col=leather(c, PINK, PINK_LT), rough=.5))], ((-.24, -.20, 1.04), (.24, .29, 1.29)), 2300, "Spine2", .0032, cast=False, hide=False, uv=1.2)
    many(ch, "chain", [(lambda P: beads(P, B1, .0066), metal), (pend, metal)], ((-.10, -.18, .94), (.10, .06, 1.15)), 900, vox=.0022, cast=False, hide=False)
    ch.add(Part("trousers", trs, ((-.30, -.22, .08), (.30, .32, .74)), trs_p, 2200, trs_d, None, .0056, smooth=4, uv=.85))
    ch.add(Part("shoes", trainer, ((-.27, -.20, -.01), (.27, .23, .20)), t_paint, 2100, t_det, None, .0040, smooth=2, carry=False, uv=1.05))
    # cord of the headphones: from the left cup into the jacket pocket
    o_ = lambda x, z, h: tuple((lambda p, n: p + n * F(h))(*front(solid, x, z)))
    coiled(ch, "cable", [tuple(HC + A(.004, -.012, -.052)), o_(.150, 1.020, .014), o_(.176, .960, .013), o_(.186, .905, .013), o_(.168, .858, .002)], .0062, .0029, 26, flat(INK * 1.3, .35), 1100)
    # breast pocket on his right with a straw, a stirrer and a paper parasol
    BF = Frame(solid, -.156, -.10, .985, False, .03, .006)
    PET = [hexc("#0FA3A8"), hexc("#FFF4DE"), hexc("#FFC72E"), hexc("#FFF4DE")]

    def par(q):
        r = q - A(-.014, .012, .052)
        u = r @ rotm(18, -16, 0)
        h = np.hypot(u[:, 0], u[:, 1])
        a = np.arctan2(u[:, 0], u[:, 1])
        d = np.abs(u[:, 2] + .52 * h) - .0022
        return np.minimum(np.maximum(d * .85, h - .0300 - .0022 * np.abs(np.cos(a * 4))), cone(u, (0, 0, -.075), (0, 0, .006), .0024, .0020))

    def par_p(c, q):
        u = (q - A(-.014, .012, .052)) @ rotm(18, -16, 0)
        h, a = np.hypot(u[:, 0], u[:, 1]), np.arctan2(u[:, 0], u[:, 1])
        k = np.floor((a / TAU + .5) * 8).astype(int) % 4
        col = np.array(PET)[k].astype(F)
        col = mix(col, INK, np.maximum(step(.10, .04, np.abs(((a / TAU + .5) * 8) % 1 - .5) * -2 + 1) * .5, step(.0010, .0004, np.abs(h - .0215)) * .8))
        return dict(col=np.where(((h < .004) & (u[:, 2] < -.006))[:, None], hexc("#D8B07A"), col), rough=.7)
    straw = lambda q: np.minimum(cone(q, (.016, .006, -.040), (.020, .010, .050), .0048, .0048), cone(q, (.020, .010, .050), (.040, .014, .066), .0048, .0048))
    straw_p = lambda c, q: dict(col=np.where((((q[:, 2] + q[:, 0] * .8) / .012) % 1 < .5)[:, None], hexc("#F4EFE2"), PINK_LT), rough=.35)
    wlt = lambda q: box(q, (.0, .004, -.014), (.036, .0050, .0085), .003)
    BF.hang(ch, "pocket", [(wlt, lambda c, q: dict(col=mix(leather(c, INK, hexc("#5A5664")), YEL, stitches(np.abs(q[:, 2] + .014) - .0055, q[:, 0], .0085) * .9), rough=.5)), (par, par_p), (straw, straw_p)],
            (-.060, -.008, -.048), (.060, .046, .092), 900, bone=None, vox=.0020, uv=1.4)
    # zip pullers
    zl, zn = front(solid, float(edge(np.array([.775]))[0]) + .003, .775)
    ZB = basis(zn)
    zq = lambda P: (P - zl - zn * F(.006)) @ ZB
    pull_ = lambda P: np.minimum(box(zq(P), (0, .000, .0), (.0085, .0050, .0110), .003), np.maximum(box(zq(P), (.002, .004, -.026), (.0058, .0020, .0165), .002), -box(zq(P), (.002, .004, -.030), (.0028, .01, .0070), .001)))
    many(ch, "zip", [(pull_, metal)], (tuple(zl - .055), tuple(zl + .045)), 240, None, .0019, cast=False, hide=False, uv=1.4)
    # bottle opener on a carabiner at his right hip, a cloth-covered corkscrew's place taken by a ring of tags
    OF = Frame(trs, -.180, -.045, .640, True, .02, .002)
    op = lambda q: np.maximum(np.maximum(np.minimum(np.minimum(box(q, (0, .012, -.070), (.0125, .0026, .040), .004), smax(np.hypot(q[:, 0], q[:, 2] + .118) - .0205, np.abs(q[:, 1] - .012) - .0026, .002)), torus(q, (0, .012, -.022), .0110, .0028, rotm(90, 0, 0))),
                                         -np.maximum(np.hypot(q[:, 0], q[:, 2] + .120) - .0125, np.abs(q[:, 1] - .012) - .02)), -np.maximum(np.hypot(q[:, 0], q[:, 2] + .040) - .0045, np.abs(q[:, 1] - .012) - .02))
    tab = lambda q: box(q, (0, .006, .002), (.0105, .0045, .022), .003)
    OF.hang(ch, "opener", [(op, lambda c, q: (lambda m: dict(m, col=mix(m["col"], PINK, step(.0085, .0070, np.abs(q[:, 0])) * (np.abs(q[:, 2] + .070) < .022) * .85)))(metal(c, **STEEL))), (tab, stitched_leather(INK, hexc("#5A5664"), YEL))], (-.03, -.008, -.146), (.03, .026, .032), 420, vox=.0021, uv=1.3)
    w1, w2 = bracelet(ch, "Left", .90, .0062, .0032), bracelet(ch, "Left", .975, .0036, .0034)
    wb = lambda c: dict(col=mix(mix(np.broadcast_to(YEL, (len(c.P), 3)), INK, step(.30, .22, np.abs((np.arctan2(w1.loc(c.P)[:, 0], w1.loc(c.P)[:, 1]) * 2.2) % 1 - .5))), hexc("#FFF4DE"), step(.0052, .0058, np.abs(w1.loc(c.P)[:, 2]))), rough=.6)
    many(ch, "bands", [(w1.ring, wb), (w2.ring, flat(TEAL, .5))], (tuple(np.minimum(w1.c, w2.c) - .09), tuple(np.maximum(w1.c, w2.c) + .09)), 420, None, .0021, cast=False, hide=False, uv=1.1, carry=False)
    ch.add(Part("glass", glass, ((M[0] - .07, M[1] - .125, M[2] - .07), (M[0] + .07, M[1] + .125, M[2] + .07)), glass_paint, 900, None, "LeftHand", .0025, uv=1.5, shade=.35, cast=False, hide=False))
    ch.add(Part("towel", towel, (TC - A(.15, .16, .145), TC + A(.15, .16, .085)), towel_paint, 1700, towel_d, "RightHand", .0029, cast=False, hide=False))
    ring_c = J["RightHandRing2"]
    many(ch, "ring", [(lambda P: torus(P, ring_c, .0225, .0048, rotm(0, 90, 0)), metal)], (ring_c - .04, ring_c + .04), 200, "RightHandRing2", .0020, cast=False, hide=False, uv=1.3)
    hands(ch, SK, nail=hexc("#C99A80"), red=.12, puff=.0010, tris=3400)

    slim(ch, .98, .88)
    unfold(ch)
    BEATS = 12

    def pose(arm, t):
        beat = (.5 - .5 * math.cos(TAU * BEATS * t)) ** 1.4                             # down on every beat
        side = loop(t, BEATS // 2, .25)
        look = bump(t, .60, .90, .08)                                                   # holds the glass up to the light
        wipe = 1 - look
        stand(arm, (.016 * side, .004, -.004 - .016 * beat), hips=(0, 4 * side), spine=(1 + 1.5 * beat, -2 * side, 2.0 * side), chest=(1 + 1.5 * beat, 3 * side, -3.0 * side),
              head=(1 + 8 * beat - 11 * look, 7 * loop(t, 1, .1) * wipe + 13 * look, 4 * side + 5 * look))
        rim = (M[0], M[1] - .104, M[2])
        g = lerp3((.035, -.295, 1.140 - .012 * beat), (.165, -.300, 1.400 - .010 * beat), look)
        top = lerp3((-.28, -.18, .94), (-.30, -.12, .94), look)
        grasp(arm, "Left", g, rim, top=top, point=lerp3((-.25, -.95, -.10), (-.10, -.98, 0), look), elbow=(.9, .1, -.9), curl=(16, 20, 14), Index=(8, 14, 10), Middle=(16, 14, 10), Ring=(16, 14, 10), thumb=(24, 44))        # measured: the fingertips lie on the glass
        w = TAU * BEATS * t
        u = Vector(top).normalized()
        at_ = Vector(g) + u * (.004 + .008 * math.sin(w * 2)) + Vector((.014 * math.cos(w), .010 * math.sin(w), 0))
        at_ = lerp3(tuple(at_), (-.150, -.270, 1.110 - .010 * beat), look)
        rest = tuple(TC + A(0, 0, .010))
        ax = lerp3(tuple(-u), (.55, .10, -.75), look)
        grasp(arm, "Right", at_, rest, point=lerp3((.55 + .22 * math.sin(w), -.70, .28), (.55, -.80, .15), look), palm=ax, elbow=(-.95, .1, -.55), curl=(8, 14, 10), thumb=(14, 10))
    return ch, pose, 7.2


# ================================================================================================ 7 GUARD SHIP: the quartermaster
def guardship():
    ch = Character("Trader_GuardShip")
    J = ch.J
    SK = hexc("#E2B090")
    BLUE, BLUE_LT, BLUE_DK = hexc("#8FA6B8"), hexc("#C6D6E0"), hexc("#50667A")
    NAVY, NAVY_LT, NAVY_DK = hexc("#1F2C46"), hexc("#4A5E84"), hexc("#0D1422")
    HAIR, HAIR_LT = hexc("#6E655C"), hexc("#D6CEC2")
    b = body(ch, belly=((0, .002, .805), (.214, .196, .215)), chest=((0, .088, 1.0), (.184, .134, .172)), hips=((0, .085, .665), (.204, .165, .138)),
             sh=(.068, .062), slope=(.074, .060), neck=.082, leg=(.112, .090, .080), seat=.09)
    SR = (.082, .087, .088, .088, .080, .070, .060)
    BARE = (.060, .060, .056, .056, .062, .052, .041)

    def skin_(P):
        return smin(b.torso(P), b.neck(P), .05)

    def solid(P):
        q, z = mx(P), P[:, 2]
        d = smin(skin_(P) - F(.012), b.arms(P, SR, None, .0085, 6), .045)
        x = q[:, 0]
        d = d - .0125 * rumple(P, (4, 4, 18), 8) * bell(z, .775, .035) - .0075 * rumple(P @ rotm(0, 22, 0), (6, 6, 12), 21) * bell(z, .90, .08) * step(.05, .13, x) * (x < .24)      # bloused over the belt
        d = d - .0080 * rumple(P, (12, 6, 6), 9) * bell(x, .262, .034) - .0080 * rumple(P @ rotm(0, 0, 22), (18, 8, 8), 6) * bell(x, .335, .025)
        return d + .0050 * bell(z, .855, .012) * bell(P[:, 0], 0, .05) * (P[:, 1] < 0)                       # tight round the buttons
    END = .392

    def shirt(P):
        z = P[:, 2]
        d = smax(solid(P), -cone(P, (0, .085, 1.17), (0, .035, 1.42), .084, .125), .006)
        d = np.maximum(smax(d, np.abs(P[:, 0]) - END, .008), .722 + .008 * vnoise(P, 14, 3) - z)
        d = np.maximum(d, -skin_(P) - F(.004))
        cl = sheet(lambda p: b.neck(p) - F(.003), lambda p: polygon(np.stack([np.abs(p[:, 0]), p[:, 2]], 1), [(.006, 1.222), (.046, 1.262), (.18, 1.272), (.18, 1.18), (.082, 1.140)]), .010, .0052)
        return np.minimum(d, cl(P))
    roll = lambda P: np.maximum(smax(b.arms(P, tuple(r + .011 for r in SR)) - .006 * vnoise(P, 18, 3), np.abs(np.abs(P[:, 0]) - .376) - .027, .012), -(b.arms(P, BARE) - F(.004)))
    roll2 = lambda P: smax(b.arms(P, tuple(r + .017 for r in SR)), np.abs(np.abs(P[:, 0]) - .366) - .011, .010)

    TIE = [(-.018, 1.215), (.018, 1.215), (.014, 1.180), (.037, .900), (0, .855), (-.037, .900), (-.014, 1.180)]
    tie = sheet(solid, poly_xz(TIE, .05, False), .007, .008, .010)
    kp, kn = front(solid, 0, 1.195)
    knot = lambda P: smin(tie(P), ell(P, kp + kn * .008, (.024, .016, .021)), .006)
    PKT = [(.066, .925), (.152, .930), (.150, 1.015), (.068, 1.010)]                                       # breast pockets
    FLP = [(.064, .985), (.108, .972), (.154, .990), (.152, 1.022), (.066, 1.017)]
    pk, fl = poly_xz(PKT, .05), poly_xz(FLP, .05)

    pocket = sheet(solid, pk, .0060, .0048, .003)
    flap_ = lambda P: smax(np.abs(solid(P) - F(.0115)) - F(.0036), fl(P), .003)
    COLL = [(.006, 1.222), (.046, 1.262), (.18, 1.272), (.18, 1.18), (.082, 1.140)]
    patch_r = lambda P: np.where((P[:, 2] > .95) & (np.abs(P[:, 0]) > .22), np.hypot(np.arctan2(P[:, 1] - .11, P[:, 2] - 1.07) * .085 + .02, np.abs(P[:, 0]) - .292), 9)

    def s_seams(P):
        x, z = np.abs(P[:, 0]), P[:, 2]
        yield np.where(z > .92, x - .232 - .10 * (z - 1.08), 9), P[:, 1] + z
        yield np.where((x > .25) & (z < 1.07), P[:, 1] - .105, 9), x
        yield np.where((z < .96) & (x > .13), P[:, 1] - .070, 9), z
        yield np.where((P[:, 1] > .06) & (x < .24), z - 1.098 + .014 * np.cos(P[:, 0] * 14), 9), P[:, 0]                       # yoke
        yield np.where((P[:, 1] > .10) & (z < 1.085), np.abs(x - .020) , 9), z                                                      # box pleat
        yield np.where((P[:, 1] < .05) & (z < 1.19), x - .020, 9), z

    def shirt_paint(c):
        P, z = c.P, c.P[:, 2]
        x = np.abs(P[:, 0])
        col = cloth(c, BLUE, BLUE_LT, BLUE_DK, 1, 1.1)
        for d, al in s_seams(P):
            col = mix(col, BLUE_DK * .85, step(.0050, .001, np.abs(d)) * .7)
            col = mix(col, BLUE_LT, stitches(np.abs(d) - .0062, al, .0090, .0011) * .8)
        cd = np.where(z > 1.13, polygon(np.stack([x, z], 1), COLL), 9)
        col = mix(col, BLUE_LT, stitches(cd + .0065, P[:, 0] + z, .0085, .0011) * .8)
        fr = (P[:, 1] < .05) & (z < 1.19)
        d = patch_r(P)                                                                                            # round patch on the upper arm
        an = np.arctan2(np.abs(P[:, 0]) - .292, np.arctan2(P[:, 1] - .11, z - 1.07) * .085 + .02)
        sat = (.85 + .15 * np.sin(an * 130))[:, None]
        col = mix(col, hexc("#E2601C") * sat, step(.0360, .0345, d))
        col = mix(col, NAVY, step(.0295, .0280, d))
        U = np.stack([np.arctan2(P[:, 1] - .11, z - 1.07) * .085 + .02, np.abs(P[:, 0]) - .292], 1)
        an_ = np.minimum(np.abs(np.hypot(U[:, 0], U[:, 1] + .001) - .0135) + 9 * (U[:, 1] > .003), np.minimum(np.maximum(np.abs(U[:, 0]) - .0016, np.abs(U[:, 1]) - .015), np.minimum(np.maximum(np.abs(U[:, 1] - .008) - .0014, np.abs(U[:, 0]) - .007), np.abs(np.hypot(U[:, 0], U[:, 1] - .0175) - .0032))))      # an anchor
        col = mix(col, GOLD_LT * sat, step(.0018, .0008, np.where(d < .03, an_, 9)))
        sw = bell(np.hypot(x - .235, z - .985), 0, .045) * .9 + bell(P[:, 0], 0, .065) * bell(z, .95, .12) * (P[:, 1] > .1) * .7
        col = mix(col, BLUE_DK, np.clip(sw * step(.22, .45, fbm(P, 16, 3, 7) + .10), 0, 1) * .45)
        gr = np.hypot((P[:, 0] + .10) * .9, z - .845) - .020 - .010 * vnoise(P, 40, 3)
        col = mix(col, hexc("#6E4620"), np.where(fr, step(.003, -.003, gr) * .52 + bell(gr, 0, .0022) * .35, 0))                       # gravy
        return dict(col=grime(col, c, np.full(len(P), .05, F), hexc("#6E6658")), rough=.82)

    def shirt_d(P):
        h = .0004 * cloth_weave(P, 1300) + .0010 * (fbm(P, 26, 3, 5) - .5) + .0012 * rumple(P, (9, 9, 30), 33, 4)
        for d, al in s_seams(P):
            h = h - .0014 * step(.0042, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .0062, al, .0090) - .0005 * bell(np.abs(d), .011, .003) * vnoise(P, 90, 3)
        return h + .0018 * step(.0370, .0345, patch_r(P)) + .0008 * stitches(np.where(P[:, 2] > 1.13, polygon(np.stack([np.abs(P[:, 0]), P[:, 2]], 1), COLL), 9) + .0065, P[:, 0] + P[:, 2], .0085)
    BLS = (BLUE * .93, BLUE * 1.12, BLUE_DK, BLUE_LT)

    def pock_p(c):
        r = pads(BLS, lambda P: np.minimum(np.maximum(pk(P), -fl(P) - .02), 9))(c)
        ink = step(.0062, .0048, np.hypot(c.P[:, 0] - .108, (c.P[:, 2] - .945) * .8) - .004 * vnoise(c.P, 200, 2)) * (c.P[:, 0] > 0)        # the pen leaked
        r["col"] = mix(r["col"], hexc("#22307A"), ink * .85)
        return r
    tie_paint = lambda c: dict(col=mix(cloth(c, NAVY, NAVY_LT, NAVY_DK, 6), hexc("#C8912E"), step(.10, .06, np.abs(((c.P[:, 2] - .8 * c.P[:, 0]) / .046) % 1 - .5)) * .8), rough=.5)
    epaul = sheet(solid, lambda P: np.maximum(np.maximum(np.abs(P[:, 1] - .112) - .030, 1.05 - P[:, 2]), np.maximum(.098 - np.abs(P[:, 0]), np.abs(P[:, 0]) - .222)), .008, .0065)

    def epaul_paint(c):
        x = np.abs(c.P[:, 0])
        col = cloth(c, NAVY, NAVY_LT, NAVY_DK, 3)
        g = np.maximum(step(.0045, .0032, np.abs(x - .205)), step(.0045, .0032, np.abs(x - .190)))
        g = np.maximum(g, step(.0008, -.0008, star(np.stack([x - .150, c.P[:, 1] - .112], 1), .019)))
        return dict(col=mix(col, GOLD, g), rough=.7 - .35 * g, metal=g * .7)

    # ---- head: long, jug ears, heavy cheeks, hooked nose, eyes over the glasses
    CORNER = lid_corners((.0680, -.1480, 1.503), .0400, .0105, -.10, .0185, .030, False)
    f = face(skull=((0, .018, 1.560), (.164, .182, .184)), jaw=((0, -.010, 1.398), (.160, .152, .134)), chin=((0, -.130, 1.318), (.044, .040, .036)), cheek=((.098, -.120, 1.424), (.056, .052, .052)), jowl=1.2,
             lid=(.0105, -.10), low=.0185, bag=1.7, ear=1.22, ear_out=.010, ridge=.030, folds=1.45,
             nose=big_nose(-.002, .95, ((0, -.246, 1.430), (.033, .042, .042)), .033, top=1.552, r=(.018, .026, .032)),
             mouth=NS(z=1.346, w=.046, c=.2, skew=.0, open=0., up=.006, lo=.0110), extra=lambda P, q, d: CORNER(q, d))

    MC = curve([(.006, -.226, 1.388), (.050, -.226, 1.380), (.094, -.200, 1.358), (.120, -.160, 1.326), (.126, -.130, 1.294)], 4)
    MR = curve([(.023,), (.036,), (.032,), (.022,), (.008,)], 4)[:, 0]
    TM = Mane(tash(MC, MR, 11, ((.0, .74, 7), (.20, .74, 7), (.50, .48, 4)), droop=46, flare=.022), 1.15, 340, 4, .0010)
    moustache = lambda P: np.minimum(TM.sdf(P), chain(mx(P), MC, MR * F(.70), .010))

    MW = [[(.040, -.250, 1.362), (.046, -.262, 1.340), (.040, -.262, 1.322)], [(-.062, -.244, 1.352), (-.074, -.252, 1.330), (-.088, -.250, 1.318)], [(.092, -.214, 1.340), (.106, -.220, 1.318), (.122, -.212, 1.310)],
          [(-.110, -.186, 1.330), (-.128, -.186, 1.312), (-.142, -.176, 1.312)], [(-.028, -.254, 1.366), (-.030, -.264, 1.344), (-.020, -.262, 1.328)], [(.122, -.150, 1.305), (.134, -.146, 1.286), (.146, -.136, 1.284)], [(.012, -.248, 1.400), (.020, -.264, 1.412), (.036, -.268, 1.414)]]

    both = lambda *a: tuple(a) + tuple(-x for x in a)
    HM = Mane(scalp(f.base, ((both(105, 115, 125, 135, 145, 155, 165, 175), 1.500, .115, 6, .0155, .004), (both(100, 111, 122, 133, 144, 155, 166, 177), 1.565, .135, 8, .0175, .007),
                             (both(94, 105, 116, 127, 138, 149, 160, 171), 1.625, .120, 9, .0170, .008), (both(80, 87, 95), 1.630, .080, 7, .0130, .007),
                             (both(70, 75, 80), 1.620, .170, 3, .0115, .004), (both(112, 131, 150, 169), 1.420, .055, 10, .0085, .006)), 8), 1.7, 320, 6)

    def hair(P):
        cap_ = stubble(f, P, .0050, 1.428, 1.515, -.042)
        return smax(np.minimum(HM.sdf(P), cap_), -f.base(P) - .006, .002)
    HF = []
    for i, (a, z0, o) in enumerate(((100, 1.40, .020), (118, 1.375, .016), (136, 1.36, .022), (152, 1.352, .014), (170, 1.35, .020), (188, 1.352, .018), (204, 1.355, .022), (222, 1.36, .014), (240, 1.375, .020), (258, 1.40, .018), (128, 1.46, .024), (232, 1.47, .026))):
        a_ = math.radians(a)
        ds = A(math.sin(a_), -math.cos(a_), 0)
        r0 = float(front_hit_r(f.base, ds, z0 + .02))
        p0 = ds * F(r0 + .004) + A(0, .0, z0 + .02)
        HF.append([tuple(p0), tuple(p0 + ds * F(o * .5) - A(0, 0, .018)), tuple(p0 + ds * F(o) - A(0, 0, .024) + A(.006 * (-1) ** i, 0, .002))])

    # ---- service cap
    HR = rotm(-3, 3, 0)
    hl = lambda P: (P - A(0, .016, 1.640)) @ HR

    def cap_(P):
        q = hl(P)
        r = np.hypot(q[:, 0] / .92, q[:, 1])
        bnd = smax(r - .203, np.abs(q[:, 2] - .016) - .036, .006)
        c0 = .094 - .26 * q[:, 1] * (q[:, 1] < 0) * .8
        top = ell(np.stack([q[:, 0], q[:, 1], q[:, 2] - c0 + .094], 1), (0, .004, .092), (.238, .252, .046)) - .004 * vnoise(P, 18, 3)
        neck__ = smax(r - (.196 + .30 * np.clip(q[:, 2] - .04, 0, .06)), np.abs(q[:, 2] - .07) - .040, .01)
        return smin(smin(bnd, top, .010), neck__, .010)

    def cap_paint(c):
        q = hl(c.P)
        col = cloth(c, NAVY, NAVY_LT, NAVY_DK, 5, 1.2)
        on = step(.054, .050, q[:, 2])
        col = mix(col, hexc("#11131A"), on * .75)
        a = np.arctan2(q[:, 0], -q[:, 1])
        r = np.hypot(q[:, 0], q[:, 1])
        sd = np.where(q[:, 2] > .056, r * TAU / 12 - np.abs((a / TAU * 6) % 1 - .5) * r * TAU / 6, 9)                       # panel seams
        col = mix(col, NAVY_DK, step(.0045, .001, np.abs(sd)) * .8)
        col = mix(col, NAVY_LT, stitches(np.abs(sd) - .006, r + q[:, 2], .0085, .0010) * .8)
        lint = step(.93, .97, vnoise(c.P @ rotm(30, 10, 40), (420, 420, 90), 8))
        col = mix(col, hexc("#A8B0BC"), lint * .35)
        pip = np.maximum(step(.0042, .0030, np.abs(q[:, 2] - .052)), step(.0040, .0028, np.abs(q[:, 2] + .014)))
        col = mix(col, hexc("#E2601C") * (.86 + .14 * np.sin(a * 260))[:, None], pip)
        return dict(col=grime(col, c, np.full(len(c.P), .05, F), hexc("#7A7060")), rough=.85)

    def peak(P):
        q = hl(P)
        x, y = q[:, 0], q[:, 1] + .080
        r = (np.sqrt((x / .186) ** 2 + (y / .205) ** 2) - 1) * .19
        zs = -.016 - .50 * np.clip(-q[:, 1] - .17, -.03, 1) - 1.3 * x ** 2
        d = smax(np.maximum(np.abs(q[:, 2] - zs) - .0050, q[:, 1] + .095), r, .005)
        return np.minimum(d, np.maximum(np.hypot(r + .004, q[:, 2] - zs) - .0082, q[:, 1] + .097))                       # bound edge

    def peak_p(c):
        q = hl(c.P)
        x, y = q[:, 0], q[:, 1] + .080
        r = (np.sqrt((x / .186) ** 2 + (y / .205) ** 2) - 1) * .19
        col = mix(hexc("#14141A"), hexc("#7A7884"), np.clip(c.edge, 0, 1) * .45)
        t = np.abs(np.arctan2(x / .186, -y / .205)) * .190                                                                     # along the edge, from the middle
        v = r + .034
        k = (t / .0150) % 1 - .5
        sg = np.where(np.floor(t / .0150) % 2 > 0, 1, -1)
        lx, ly = k * .0150, v - sg * .0058
        q0, q1 = lx * .80 + sg * ly * .60, -sg * lx * .60 + ly * .80
        leaf = (np.sqrt((q0 / .0088) ** 2 + (q1 / .0040) ** 2) - 1) * .0040                                                    # oak leaves left and right of a stalk
        leaf = np.maximum(leaf, .0006 - np.abs(q1))
        lv = step(.0004, -.0004, np.minimum(leaf, np.abs(v) - .0009)) * (t > .012) * (t < .150) * (c.up > .2)
        col = mix(col, mix(GOLD_DK, GOLD_LT, .5 + .5 * np.sin(x * 1700)), lv)
        scr = step(.0006, .0002, np.abs(((q[:, 0] * .8 + q[:, 1] * .6 + .004 * np.sin(q[:, 1] * 70)) / .043) % 1 - .5) * .043) * step(.55, .75, vnoise(c.P, 22, 6))
        col = mix(col, hexc("#8A8894"), scr * .5)
        return dict(col=col, rough=np.clip(.14 + .35 * lv + .2 * step(.55, .8, fbm(c.P, 26, 2, 5)), 0, 1), metal=.5 * lv)
    BD = (0, -.2045, .032)

    def badge(P):
        q = hl(P) - A(*BD)
        U = q[:, [0, 2]]
        r = np.hypot(U[:, 0], U[:, 1] * .92)
        d = smax(r - .031 - .0022 * np.cos(np.arctan2(U[:, 0], U[:, 1]) * 12), np.abs(q[:, 1]) - .0050, .003)
        d = np.minimum(d, smax(np.abs(r - .020) - .0022, np.abs(q[:, 1]) - .0085, .002))
        return np.minimum(d, smax(star(U, .016, .45), np.abs(q[:, 1]) - .0090, .002))
    cord = lambda P: (lambda q: smax(np.abs(np.hypot(q[:, 0] / .92, q[:, 1]) - .206) + np.abs(q[:, 2] + .002) - .0085, q[:, 1] + .06, .002))(hl(P))

    # ---- half-moon reading glasses low on the nose
    GC, GR = (.068, -.236, 1.446), rotm(-12, 0, 9)
    gl = lambda P: (mx(P) - A(*GC)) @ GR
    hm = lambda g: smax(np.hypot(g[:, 0], g[:, 2] * 1.15) - .0375, g[:, 2] - .013, .008)

    def frame_(P):
        q, g = mx(P), gl(P)
        d = smax(np.abs(hm(g)) - .0038, np.abs(g[:, 1]) - .0048, .002)
        d = np.minimum(d, chain(q, [(.0, -.272, 1.462), (.016, -.268, 1.462), (.034, -.246, 1.456)], [.0040] * 3))
        return np.minimum(d, chain(q, [(.103, -.226, 1.455), (.150, -.176, 1.480), (.186, -.060, 1.505), (.204, .020, 1.518)], [.0050, .0048, .0046, .0046]))
    lens = lambda P: (lambda g: np.maximum(np.abs(g[:, 1]) - .0016, hm(g)))(gl(P))
    string = lambda P: chain(mx(P), curve([(.206, .022, 1.514), (.224, -.010, 1.440), (.226, .020, 1.360), (.186, .100, 1.300), (.110, .165, 1.285), (0, .188, 1.282)], 4), [.0030] * 21)

    def lens_paint(c):
        g = gl(c.P)
        s = g[:, 0] * .7 + g[:, 2] * .7
        col = mix(hexc("#BFD8DA"), hexc("#8FB4BC"), step(.02, -.03, g[:, 2]))
        return dict(col=mix(col, hexc("#FFFFFF"), (bell(s, .004, .0050) + .6 * bell(s, .016, .0022)) * .8), rough=.07)

    # ---- clipboard on the left palm, pencil in the right hand
    BC = A(.812, .062, .9835)
    BH = (.130, .098, .0045)
    board = lambda P: box(P, BC, BH, .004)
    pages = lambda P: box(P, BC - A(.008, 0, .0072), (.116, .089, .0030), .0012) + .0008 * np.sin(P[:, 2] * 3200)
    clip = lambda P: np.minimum(box(P, BC + A(.116, 0, -.0115), (.013, .040, .0065), .003), cone(P, tuple(BC + A(.124, -.026, -.020)), tuple(BC + A(.124, .026, -.020)), .0065, .0065))

    def board_paint(c):
        q = c.P - BC
        col = wood(c, hexc("#8A5A34"), 0, 3)
        s = np.maximum(np.abs(q[:, 0] + .025) - .040, np.abs(q[:, 1]) - .040)                              # sticker on the back
        bk = q[:, 2] > .002
        col = mix(col, hexc("#F0E8D4"), step(.001, -.001, s) * bk)
        U = np.stack([-q[:, 1], q[:, 0] + .025], 1)
        col = mix(col, NAVY, step(.001, -.001, np.abs(np.hypot(U[:, 0], U[:, 1]) - .030) - .003) * bk)
        col = mix(col, hexc("#E2601C"), step(.0008, -.0008, star(U, .021)) * bk)
        return dict(col=col, rough=.6)

    def page_paint(c):
        q = c.P - BC
        u, v = q[:, 0], q[:, 1]                                                                       # u: up the page, v: across
        face_ = c.S[:, 2] < -.6
        col = mix(hexc("#F6F0DE"), hexc("#D9CDB0"), step(.55, .8, fbm(c.P, 30, 3, 4)) * .6)
        k = (u / .0170) % 1
        n = np.floor(u / .0170)
        row = (u < .072) & (u > -.098)
        line = bell(k, .10, .05) * row
        txt = (np.abs(k - .50) < .16) * (v < .050) * (v > -.050 + .03 * vnoise(np.stack([n, n * 0, n * 0], 1), 1.0, 5)) * step(.42, .55, vnoise(np.stack([u * 60, v, v * 0], 1), (1, 330, 1), 6)) * row
        bx = np.maximum(np.abs(v - .062) - .0062, np.abs(k - .50) * .0170 - .0058)
        bxl = step(.0012, .0004, np.abs(bx)) * row
        tk = np.stack([(v - .062), (k - .5) * .0170], 1)
        chk = polyline(tk, [(-.006, .000), (-.001, -.005), (.009, .010)])[0]
        done = n > -1
        col = mix(col, hexc("#6A7A90"), np.clip(line * .5 + txt * .85 + bxl * .8, 0, 1) * face_)
        col = mix(col, hexc("#C8282E"), step(.0022, .0012, chk) * row * done * face_)
        col = mix(col, NAVY, ((np.abs(u - .083) < .006) & (np.abs(v) < .045)) * step(.3, .5, vnoise(c.P, (1, 260, 1), 8)) * face_)
        ringm = np.hypot(u + .060, v - .010)
        col = mix(col, hexc("#9A6A3A"), bell(ringm, .030, .0016) * step(.3, .6, vnoise(c.P, 40, 3)) * face_ * .75)                    # the mug stood here
        stp = np.stack([(u + .050) * .94 + (v + .030) * .34, (v + .030) * .94 - (u + .050) * .34], 1)
        sb = np.maximum(np.abs(stp[:, 0]) - .012, np.abs(stp[:, 1]) - .026)
        col = mix(col, hexc("#C8282E"), np.maximum(step(.0012, .0006, np.abs(sb)), step(.0010, .0004, np.abs(stp[:, 0] + .004 * np.sin(stp[:, 1] * 420))) * (sb < -.004)) * step(.3, .5, vnoise(c.P, 160, 4)) * face_ * .8)      # stamped
        side = np.abs(c.S[:, 2]) < .6
        return dict(col=mix(col, hexc("#B8AE98"), side * (.5 + .5 * np.sin(c.P[:, 2] * 3200)) * .5), rough=.85)
    PA, PZ_ = A(-.866, -.030, .918), A(-.718, -.032, 1.063)          # a short one: a long one reaches the moustache
    pd_ = (PZ_ - PA) / np.sqrt(((PZ_ - PA) ** 2).sum())
    pal = lambda P: (P - PA) @ pd_
    pencil = lambda P: np.minimum(cone(P, PA + pd_ * .026, PZ_, .0074, .0074), cone(P, PA, PA + pd_ * .026, .0008, .0074))

    def pencil_paint(c):
        s = pal(c.P)
        L = float(np.sqrt(((PZ_ - PA) ** 2).sum()))
        col = mix(hexc("#E8A81E"), hexc("#FFD868"), np.clip(c.edge, 0, 1) * .4)
        col = np.where((s < .028)[:, None], hexc("#E6C295"), col)
        col = np.where((s < .008)[:, None], hexc("#26242A"), col)
        col = np.where((s > L - .024)[:, None], hexc("#B9B6B0"), col)
        col = np.where((s > L - .010)[:, None], hexc("#D8706E"), col)
        return dict(col=col, rough=.45)

    ch.carrier(b.solid, ((-.66, -.30, .10), (.66, .36, 1.38)), 10)
    BW, BWP = brow_locks(f, [(.022, 1.556, .0100), (.058, 1.572, .0145), (.100, 1.566, .0125), (.138, 1.540, .0040)], .014, 3, .006)
    f.parts(ch, f.paint(SK, nred=.55, nc=(0, -.250, 1.430), blush=.50, shadow=.30, beard_line=1.42, lid_col=hexc("#B07460"), lid_a=.5), hexc("#5A7F98"),
            BW, BWP(HAIR * 1.25, HAIR_LT, .66, .65), (.05, -1, -.10), veins=.8, pupil=10.5)
    ch.add(Part("moustache", moustache, ((-.19, -.30, 1.25), (.19, -.07, 1.46)), TM.paint(HAIR * 1.28, HAIR_LT, .62, .75), 1900, TM.relief, "Head", .0023, uv=1.35, shade=.7))
    ch.add(Part("wisps", lambda P: wisps(P, MW + HF, .0026), ((-.27, -.29, 1.27), (.27, .27, 1.50)), hair_paint(HAIR, HAIR_LT, 5, .7), 760, None, "Head", .0018, uv=.7, shade=.3, cast=False, hide=False))
    ch.add(Part("hair", hair, ((-.25, -.09, 1.31), (.25, .26, 1.66)), HM.paint(HAIR * 1.22, HAIR_LT, .64, .65), 4300, HM.relief, "Head", .0030, uv=1.2))
    ch.add(Part("cap", cap_, ((-.28, -.30, 1.56), (.28, .30, 1.86)), cap_paint, 1900, lambda P: .0006 * cloth_weave(P, 900) + .0014 * (fbm(P, 22, 3, 5) - .5) - .0014 * step(.0045, .001, np.abs((lambda q: np.where(q[:, 2] > .056, np.hypot(q[:, 0], q[:, 1]) * TAU / 12 - np.abs((np.arctan2(q[:, 0], -q[:, 1]) / TAU * 6) % 1 - .5) * np.hypot(q[:, 0], q[:, 1]) * TAU / 6, 9))(hl(P)))), "Head", .0048, uv=1.15))
    many(ch, "peak", [(peak, peak_p), (badge, metal), (cord, metal)],
         ((-.23, -.32, 1.54), (.23, -.03, 1.74)), 1900, "Head", .0027, cast=False, hide=False, uv=1.25)
    many(ch, "glasses", [(frame_, lambda c: dict(col=mix(hexc("#5A2E1C"), hexc("#B87A3E"), step(.45, .7, vnoise(c.P, 90, 3))), rough=np.where(np.abs(c.P[:, 0]) > .108, .62, .28).astype(F))), (lens, lens_paint), (string, flat(hexc("#2A2428"), .8))],
         ((-.24, -.29, 1.27), (.24, .20, 1.53)), 2100, "Head", .0022, cast=False, hide=False, uv=1.3)
    neck_part(ch, b, SK, z=(1.12, 1.34))
    ch.add(Part("shirt", shirt, ((-.41, -.24, .65), (.41, .34, 1.29)), shirt_paint, 4700, shirt_d, None, .0050, smooth=4, uv=1.1))
    many(ch, "pockets", [(pocket, pock_p), (flap_, pads(BLS, fl))], ((-.17, -.22, .91), (.17, .0, 1.04)), 900, None, .0032, cast=False, uv=1.35, detail=lambda P: .0004 * cloth_weave(P, 1300))
    ch.add(Part("tie", knot, ((-.05, -.24, .84), (.05, .02, 1.24)), tie_paint, 520, lambda P: .0004 * np.sin((P[:, 0] - P[:, 2]) * 1500), None, .0034, cast=False, uv=1.1))
    many(ch, "rolls", [(roll, lambda c: dict(col=mix(cloth(c, BLUE * 1.06, BLUE_LT, BLUE_DK, 2), BLUE_LT, stitches(np.abs(np.abs(c.P[:, 0]) - .376) - .0205, np.arctan2(c.P[:, 1] - .1, c.P[:, 2] - 1.05) * .09, .009, .0011)), rough=.85)), (roll2, lambda c: dict(col=cloth(c, BLUE, BLUE_LT, BLUE_DK, 7), rough=.85)), (epaul, epaul_paint)],
         ((-.42, -.03, .94), (.42, .23, 1.20)), 1700, vox=.0042, cast=False)
    bt = [front(lambda P: solid(P) - F(.0150), s * .109, .985) for s in (1, -1)] + [front(lambda P: solid(P) - F(.001), 0, z) for z in (.835, .785, .745)]
    pins = [(lambda P, p=p, n=n: button(P, p + n * .004, n, .0085, .0040), metal) for p, n in bt]
    np_, nn = front(solid, -.108, 1.048)
    NB = basis(nn)
    plate = lambda P: box(P, np_ + nn * .006, (.036, .0040, .011), .002, NB)
    pins.append((plate, lambda c: (lambda q: dict(col=mix(hexc("#D9D6CE"), NAVY, (np.abs(q[:, 2]) < .0045) * (np.abs(q[:, 0]) < .028) * step(.35, .5, vnoise(q, (330, 1, 1), 4))), rough=.3))((c.P - np_) @ NB)))
    p0, n0 = front(solid, .098, 1.000)
    for i, k in enumerate(("#22307A", "#B8282E", "#2A2A2E")):                                             # pens in the pocket
        pins.append((lambda P, x=.082 + i * .016, i=i: cone(P, front(solid, .082 + i * .016, 1.005)[0] + A(0, -.008, 0), front(solid, .082 + i * .016, 1.045)[0] + A(0, -.012, .004 * (i % 2)), .0056, .0056), flat(hexc(k), .3)))
    many(ch, "pins", [(lambda P, g=g: g(P), p) for g, p in pins], ((-.16, -.20, .96), (.16, -.0, 1.07)), 900, vox=.0024, cast=False, hide=False, uv=1.4)
    def t_side(c, d, r):
        return dict(r, col=mix(r["col"], hexc("#E2601C") * .92, step(.0062, .0052, d)))
    trs, trs_d, trs_p = slacks(b, (NAVY * 1.1, NAVY_LT, NAVY_DK, hexc("#6A80AC")), .016, .138, .748, .0055, 5, t_side)
    ch.add(Part("trousers", trs, ((-.32, -.25, .10), (.32, .35, .76)), trs_p, 2300, trs_d, None, .0054, smooth=4, uv=.9))
    # ---- a real belt, long in service, and what he carries on it
    BZ = .722
    wst = lambda P: smin(b.torso(P), b.legs(P), .055) - F(.016)
    bz = lambda P: P[:, 2] - BZ + .018 * step(.05, -.15, P[:, 1])
    belt = lambda P: np.maximum(smax(wst(P) - F(.0105), np.abs(bz(P)) - .0250, .005), -(wst(P) + F(.004)))
    btail = lambda P: smax(np.abs(wst(P) - F(.0150)) - F(.0040), np.maximum(np.maximum(np.abs(bz(P)) - .0215, np.maximum(-.135 - P[:, 0], P[:, 0] + .036)), P[:, 1]), .004)
    bkeep = lambda P: smax(np.abs(wst(P) - F(.0140)) - F(.0062), np.maximum(np.minimum(np.abs(np.abs(P[:, 0]) - .128), np.abs(P[:, 0] + .070) + 9 * (P[:, 1] > 0)) - .0080, np.abs(bz(P)) - .0300), .003)

    def belt_p(c):
        P = c.P
        h = bz(P)
        an = np.arctan2(P[:, 0], P[:, 1]) * .22
        col = leather(c, hexc("#3A2418"), hexc("#A87A52"), 5)
        col = mix(col, hexc("#8A5E3E"), step(.45, .75, fbm(P, (40, 40, 14), 3, 6)) * .35)                                    # rubbed pale
        col = mix(col, hexc("#D9B981"), stitches(np.abs(h) - .0188, an, .0090, .0012) * .8)
        t = np.hypot(h, ((an / .030) % 1 - .5) * .030)
        fr = P[:, 1] < 0
        col = mix(col, hexc("#0F0B09"), step(.0044, .0032, t) * fr * .9)
        col = mix(col, hexc("#1E120C"), step(.75, .95, ridged(P, (90, 90, 14), 4)) * bell(np.abs(P[:, 0] + .07), 0, .05) * fr * .7)      # cracks where it bends
        return dict(col=col, rough=.44 + .2 * vnoise(P, 40, 3))
    many(ch, "belt", [(belt, belt_p), (btail, belt_p), (bkeep, belt_p)], ((-.30, -.27, .66), (.30, .34, .78)), 1500, None, .0036, cast=False, uv=1.15, detail=lambda P: .0005 * fbm(P, 90, 3, 2) + .0007 * stitches(np.abs(bz(P)) - .0188, np.arctan2(P[:, 0], P[:, 1]) * .22, .0090))
    WS = lambda P: wst(P) - F(.0100)
    KF_ = Frame(WS, 0, -.20, BZ - .018, True)
    KF_.hang(ch, "buckle", [(lambda q: np.maximum(box(q, (0, .005, 0), (.040, .0075, .033), .006), -box(q, (0, .012, 0), (.027, .012, .020), .003)), tint(metal)),
                            (lambda q: np.minimum(box(q, (0, .0125, 0), (.036, .0038, .0048), .002), box(q, (-.034, .0125, 0), (.0055, .006, .0095), .002)), tint(metal, rough=.2))], (-.05, -.02, -.042), (.05, .035, .042), 360, vox=.0024)
    Frame(WS, -.200, -.075, BZ - .010).hang(ch, "keys", key_items(5), (-.075, -.01, -.185), (.075, .045, .030), 1100, vox=.0021, uv=1.05)
    # rubber stamp in a loop at his left, a torch behind it
    def stamp(q):
        return np.minimum(np.minimum(ell(q, (0, .026, .040), (.0165, .0165, .0190)), cone(q, (0, .026, -.030), (0, .026, .030), .0090, .0070)), np.minimum(box(q, (0, .026, -.042), (.0215, .0150, .0100), .003), box(q, (0, .026, -.055), (.0195, .0135, .0045), .001)))
    st_p = lambda c, q: dict(col=np.where((q[:, 2] < -.0505)[:, None], hexc("#B8282E"), np.where((np.abs(q[:, 2] + .032) < .003)[:, None], GOLD, wood(c, hexc("#7A3E22"), 2, 3))), rough=.4)
    lp = lambda q: np.minimum(smax(np.abs(np.hypot(q[:, 0], q[:, 1] - .026) - .0125) - .0028, np.abs(q[:, 2] + .006) - .0090, .002), box(q, (0, .007, -.002), (.012, .006, .022), .003))
    Frame(WS, .185, -.095, BZ - .010).hang(ch, "stamp", [(stamp, st_p), (lp, stitched_leather())], (-.03, -.008, -.066), (.03, .05, .066), 480, vox=.0023, uv=1.4)

    def torch(q):
        r = np.hypot(q[:, 0], q[:, 1] - .028)
        R_ = np.interp(q[:, 2], [-.155, -.150, -.02, .0, .022, .050, .054], [.0135, .0155, .0155, .0165, .0235, .0245, .0225]).astype(F)
        return smax(r - R_, np.maximum(-.155 - q[:, 2], q[:, 2] - .054), .003) * .85

    def torch_p(c, q):
        a = np.arctan2(q[:, 0], q[:, 1] - .028)
        kn = step(.3, .7, np.abs(np.sin(a * 14 + q[:, 2] * 420)) * np.abs(np.sin(a * 14 - q[:, 2] * 420))) * (q[:, 2] < -.035) * (q[:, 2] > -.125)
        col = mix(hexc("#24262C"), hexc("#8A8E98"), c.edge * .8 + kn * .35)
        col = mix(col, hexc("#E2601C"), step(.0030, .0020, np.abs(q[:, 2] + .022)))
        gl_ = (q[:, 2] > .0515) & (np.hypot(q[:, 0], q[:, 1] - .028) < .0195)
        return dict(col=np.where(gl_[:, None], hexc("#FFF0B4"), col), rough=np.where(gl_, .1, .42).astype(F))
    hol = lambda q: np.minimum(smax(np.abs(np.hypot(q[:, 0], q[:, 1] - .028) - .0190) - .0026, np.abs(q[:, 2] + .020) - .0125, .002), box(q, (0, .006, -.010), (.015, .006, .028), .003))
    Frame(WS, .215, .100, BZ).hang(ch, "torch", [(torch, torch_p), (hol, stitched_leather())], (-.035, -.008, -.165), (.035, .06, .064), 620, vox=.0026, uv=1.25)
    shoes2(ch, shoe_paint(hexc("#1C1A20"), hexc("#7A7682"), clean=.80))
    many(ch, "clipboard", [(board, board_paint), (pages, page_paint), (clip, lambda c: metal(c, **STEEL))], (BC - A(.145, .115, .04), BC + A(.145, .115, .02)), 760, "LeftHand", .0026, cast=False, hide=False, uv=1.6)
    ch.add(Part("pencil", pencil, (np.minimum(PA, PZ_) - .012, np.maximum(PA, PZ_) + .012), pencil_paint, 260, None, "RightHand", .0022, uv=1.4, shade=.5, cast=False, hide=False))

    def arm_hair(c, r):
        P, x = c.P, np.abs(c.P[:, 0])
        hr = step(.80, .95, ridged(P + .02 * (vnoise(P, 25, 5)[:, None] - .5), (60, 330, 330), 18)) * step(.66, .60, x)
        r["col"] = mix(r["col"], hexc("#8A7A68"), hr * .40)
        w = step(.0125, .0110, np.abs(P[:, 0] - .585))                                                   # wrist watch
        cc = np.hypot(P[:, 0] - .585, P[:, 1] - .088)
        up = P[:, 2] > 1.05
        r["col"] = mix(r["col"], leather(c, hexc("#4A2E1C")), w)
        r["col"] = mix(r["col"], GOLD, step(.0225, .0212, cc) * up)
        r["col"] = mix(r["col"], hexc("#F6F1E2"), step(.0180, .0168, cc) * up)
        r["col"] = mix(r["col"], INKY, np.maximum(step(.0016, .0009, polyline(np.stack([P[:, 0] - .585, P[:, 1] - .088], 1), [(.002, -.011), (0, 0), (.008, .004)])[0]), 0) * up)
        return r
    INKY = hexc("#1A1820")
    hands(ch, SK, extra=arm_hair, root=.34, red=.34, puff=.0028, tris=4300)
    ch.arms["sdf"] = lambda P: b.arms(P, BARE)

    slim(ch, .94, .82)
    unfold(ch)

    def pose(arm, t):
        br = loop(t, 3)
        tick = bump(t, .02, .48, .05)
        neck = bump(t, .56, .82, .07)                                                                  # scratches his neck
        over = bump(t, .42, .58, .05) + bump(t, .84, 1.0, .06)                                          # looks at the customer over the glasses
        line_ = min(max(t / .45, 0), 1) * 3
        k = min(int(line_), 2)
        u = line_ - k
        go = bump(u, .30, .72, .12) if t < .45 else 0
        down = (k + (u * u * (3 - 2 * u) if u > .7 else 0)) * .017 if t < .45 else .034 * bump(t, .3, .62, .15)
        stand(arm, (.008 * loop(t), .004, -.004), spine=(1 + .6 * br, 1.5 * loop(t), 0), chest=(2 + br, -2 * neck, 1.5 * neck),
              head=(11 - 10 * over + 2 * go * math.sin(TAU * 2 * u) - 6 * neck, 5 - 5 * over - 9 * neck, 2 * loop(t) + 9 * neck))
        c = (.085, -.292 + .006 * neck, 1.066 + .004 * br - .010 * neck)
        P_, N_ = Vector((-.42, -.86, .22)), Vector((-.05, .28, .95))
        grasp(arm, "Left", c, tuple(BC), point=P_, palm=N_, elbow=(.9, .1, -.9), curl=(8, 16, 14), thumb=(30, 16))
        # the board in this frame
        L_ = lambda p: tuple(carried(arm, "LeftHand", tuple(BC + A(*p))))
        tip_ = Vector(L_((.030 - down, .062, -.0105)))
        up_ = (Vector(L_((0, 0, -.05))) - Vector(L_((0, 0, 0)))).normalized()
        sw = math.sin(TAU * 3 * u) * go
        w1 = tip_ + up_ * (.030 * (1 - go)) + Vector((.007 * sw, .003 * sw, 0))
        if neck > 0:
            jig = math.sin(TAU * 26 * t) * .010 * neck
            nk = carried(arm, "Neck", (-.150, -.005, 1.235))
            w1 = w1.lerp(Vector((nk.x - .035, nk.y - .035, nk.z + .075 + jig)), neck)
        pt = lerp3((.42, -.72, -.45), (.38, .42, .82), neck)
        pm = lerp3((.50, .30, -.72), (.80, .30, -.38), neck)
        rest = lerp3(tuple(PA), (-.840, .045, .985), neck)
        grasp(arm, "Right", tuple(w1), rest, point=pt, palm=pm, elbow=lerp3((-.95, .1, -.7), (-1, -.15, -.55), neck), Index=(34, 40, 26), Middle=(40, 48, 34), Ring=(48, 56, 40), Pinky=(52, 58, 42), thumb=(26, 26))
    return ch, pose, 9.0


T.WHO.update(casino=casino, club=club, guardship=guardship)

TIMES = dict(Trader_Club=(.05, .3, .5, .75), Trader_GuardShip=(.05, .27, .52, .69), Trader_Casino=(.05, .3, .55, .8))
_sheet = T.sheet_picture
T.sheet_picture = lambda name, *a, **k: _sheet(name, *a, times=TIMES[name], **k)

if __name__ == "__main__":
    T.main()
