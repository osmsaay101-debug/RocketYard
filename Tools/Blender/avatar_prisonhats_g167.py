"""
G-167: hats a prisoner makes or mends with what a prison has: wool, suit cloth, bed sheet, towel, gauze, cardboard, a mess bowl.
Kit and rules: avatar_kit_g161.py (read its head first); helpers and the hats that stay: avatar_headgear_g161.py.
  blender -b --factory-startup -P Tools/Blender/avatar_prisonhats_g167.py -- <names, Hat_ (all of them) or all> [clay] [paint] [tex=512]
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_headgear_g161 import *  # noqa: E402,F403
from avatar_headgear_g161 import _lin  # noqa: E402,F401

SUIT_, SHEET_, BLUE_, BLANKET_, DENIM_, KHAKI_ = "#C2601F", "#DAD3C2", "#6F87A3", "#7E8180", "#47586B", "#8C8260"
INK_ = hexc("#2A2622")
FRONT = lambda q: (q[:, 1] < 0).astype(F)


# ================================================================================================ sewing
def whips(d, al, p=.016, w=.0017, h=.0072, lean=.45):
    """Mask of slanted single stitches over an edge: d across it, al along it (metres)."""
    s = ((al / p) % 1 - .5) * p
    return step(w, w * .55, np.abs(s - d * lean) * .92) * step(h, h - .0014, np.abs(d))


def crosses(d, al, p=.024, w=.0016, h=.0072):
    """Mask of big X stitches over a seam."""
    s = ((al / p) % 1 - .5) * p
    return step(w, w * .55, np.minimum(np.abs(s - d * .75), np.abs(s + d * .75)) * .80) * step(h, h - .0014, np.abs(d))


def spread(q, z0=-.02, k=.19):
    """A cloth laid over the head: metres from the top (to his left, to the back), so that stripes run over it in straight lines."""
    r = np.maximum(rad(q), 1e-5)
    t = np.arctan2(r, q[:, 2] - F(z0)) * F(k)
    return np.stack([t * q[:, 0] / r, t * q[:, 1] / r], 1).astype(F)


def turned(U, deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return U @ np.array([[c, -s], [s, c]], F)


def sheet_stripes(u, k=.062):
    """0..1: the woven stripes of a prison bed sheet, one broad and a thin one on both sides."""
    x = np.abs((u / F(k)) % 1 - .5) * F(k)
    return np.maximum(step(.0094, .0080, x), step(.0024, .0014, np.abs(x - .0165)))


def strings(items, n=4):
    """sdf of loose threads and cords: [(points, radius)]."""
    C = [(curve([tuple(p) for p in pts], n).astype(F), r) for pts, r in items]
    B = [(c.min(0) - r - .02, c.max(0) + r + .02) for c, r in C]

    def f(P):
        d = np.full(len(P), 9, F)
        for (c, r), (lo, hi) in zip(C, B):
            m = ((P > lo) & (P < hi)).all(1)
            if m.any():
                d[m] = np.minimum(d[m], chain(P[m], c, [r] * len(c)))
        return d
    return f


def hit(sdf, p, d, n=60, k=.8):
    """Where a ray from p along d meets the surface."""
    p, d = np.array([p], F), np.array([d], F) / np.linalg.norm(d)
    for _ in range(n):
        p = p + d * np.clip(sdf(p), -.02, .05)[:, None].astype(F) * F(k)
    return p[0]


def yarn_p(col, seed=0, light=None):
    """Paint of a loose thread or string."""
    b = hexc(col) if isinstance(col, str) else col
    return lambda c: dict(col=mix(b[None].repeat(len(c.P), 0) * (.72 + .5 * vnoise(c.P, 320, seed))[:, None], b * 1.45 if light is None else light, np.clip(c.edge, 0, 1) * .4), rough=.92)


def leaf(q, L, w, bend=0., th=.0032, curl=0., rag=.0):
    """A corner of cloth: from the origin along +z, broad at first, pointed at its end. bend: out (+y) towards the tip."""
    t = np.clip(q[:, 2] / F(L), 0, 1)
    half = F(w) * (1 - t) ** .75 * (.70 + .30 * step(0, .30, t)) + .0012 + rag * (vnoise(q, 160, 5) - .5)
    n = q[:, 1] - F(bend) * t * t - F(curl) * np.cos(q[:, 0] / F(w) * 2.2) * step(0, .3, t)
    return smax(np.abs(n) - F(th), np.maximum(np.abs(q[:, 0]) - half, np.maximum(-.004 - q[:, 2], q[:, 2] - L)), .0025)


def now(P, it=3):
    """The hat's space to the old base's: where the skin that is here in the new look was. The hats get only the crown's bend, the face gets everything."""
    Q = P
    for _ in range(it):
        Q = P - (LOOK.rest(Q, "Body") - LOOK.crown(Q))
    return Q


# how far the new face stands over the bare egg (metres), by height and by direction from the front; measured on the finished body, for cords and cloths that lie on it
OVER_Z, OVER_A = (1.18, 1.21, 1.24, 1.27, 1.30, 1.33, 1.36, 1.39, 1.42, 1.45, 1.48, 1.51, 1.54, 1.57), (0, 15, 30, 45, 60, 75, 90, 105)
OVER = np.array([[35, 26, 10, 7, 4, 3, 2, 2], [49, 35, 10, 8, 9, 9, 7, 8], [33, 27, 9, 16, 19, 21, 21, 18], [13, 11, 9, 18, 20, 22, 22, 19], [8, 9, 15, 23, 13, 12, 11, 8], [0, 5, 20, 29, 20, 2, 2, 1], [70, 36, 28, 29, 19, 0, 1, 20], [74, 54, 35, 25, 10, 0, 5, 30],
                 [70, 47, 37, 29, 0, 0, 5, 30], [43, 26, 39, 28, 0, 0, 5, 30], [32, 20, 36, 17, 0, 0, 2, 20], [24, 10, 15, 6, 0, 0, 0, 0], [8, 6, 5, 2, 0, 0, 0, 0], [0] * 8], np.float64) / 1000


def on_face(z, a, lift=0.):
    """The point of the new face at a height, a degrees from the front (+ his left), lift metres over the skin."""
    row = [np.interp(abs(a), OVER_A, r) for r in OVER]
    want = float(np.interp(z, OVER_Z, row)) + lift
    r = np.linspace(.02, .36, 1400)
    P = np.stack([r * math.sin(math.radians(a)), .037 - r * math.cos(math.radians(a)), np.full(len(r), z)], 1).astype(F)
    d = base.skull(P)
    return P[int(np.where(d < want)[0].max())]


EAR_AT = A(.240, .090, 1.420)                                                                       # the new ear in the hats' space (his left; mirrored for the right)
ear_hull = lambda P, k=1.: ell((P - EAR_AT) @ ER_, (0, 0, 0), (.034 * k, .052 * k, .066 * k))


class Cap(Gear):
    """A hat whose solid parts are hollowed out where the head is; else a flat lid under it, which nobody sees, takes a third of the texture."""
    SOLID = ("cap", "cloth", "bowl", "straw", "crown", "wrap", "hat")

    def _mesh_part(self, p):
        f = p.sdf
        if p.name in self.SOLID:
            p.sdf = lambda P: np.maximum(f(P), -(base.skull(P) + F(.014)))
            p.tris *= 1.22                                                                          # the hollow's own triangles are dropped again
        V, T_ = super()._mesh_part(p)
        p.sdf = f
        return V, T_


# ================================================================================================ the hats
def hat_knitcap():
    """A worn wool cap: rolled edge, two darns in other wool, a sewn-up tear, a ladder, loose threads. A: cap. B: rolled edge."""
    av = Cap("Hat_KnitCap", "Yamalı Bere", (dye("#5F6A6E"), dye("#40474A")))
    S = Seat((-3, 3, 0))
    KN, KB, R0 = .0190, .0165, .2185
    zr = lambda a: .009 + .004 * np.sin(a * 2 + .6) + .0025 * np.sin(a * 5)
    rr = lambda a: .0200 + .0026 * np.sin(a * 3 + 1) + .0014 * np.sin(a * 7 + 2)
    DARN = [(.60, .090, .036, .027, "#B9883C"), (-2.15, .100, .034, .030, "#9C4E3C")]                # angle, height, half width, half height, wool
    TEAR = [(-.205, .058), (-.178, .078), (-.160, .096), (-.128, .112)]                               # (metres round the head, height)
    HOLES = [(-.55, .128, .0062), (1.62, .058, .0072), (2.72, .070, .0085), (-1.45, .060, .0060)]
    LAD = .115                                                                                      # a run of dropped stitches, metres to his left

    def crown(q):
        d = smin(dome(q, .2125, .176, 1.12, .05), ell(q, (-.022, .062, .112), (.150, .150, .098)), .06)
        d = smin(d, ell(q, (-.046, .128, .108), (.108, .104, .078)), .070)                           # it has gone slack and hangs back, to his right
        d = d - crumple(q, .0085, bell(q[:, 2], .078, .036), (7, 7, 18), 12)
        d = d + .0070 * bell(q[:, 2] - .20 * q[:, 1] + .12 * q[:, 0] + .008 * np.sin(q[:, 0] * 26), .120, .009) * step(-.10, .06, q[:, 1])
        d = d + .0050 * bell(q[:, 2] + .24 * q[:, 1] - .10 * q[:, 0], .108, .008) * step(.02, -.10, q[:, 1])
        return smax(d, -.010 - q[:, 2], .006)

    def tube(q):
        a = ang(q)
        return a, rad(q) - F(R0), q[:, 2] - zr(a).astype(F), rr(a).astype(F)

    def roll(q):
        a, x, z, r = tube(q)
        return (np.hypot(x / .94, z / 1.20) - r).astype(F) - .0012 * np.abs(np.sin(a * F(R0 * math.pi / KB)))
    fits(av.short, S.sdf(crown))

    def darns(q):
        """(threads 0..1, mask, which one)"""
        a, z = ang(q), q[:, 2]
        t, on, k = np.zeros(len(q), F), np.zeros(len(q), F), np.zeros(len(q), int)
        for i, (a0, z0, w, h, _) in enumerate(DARN):
            u, v = (a - a0) * F(.20), z - F(z0)
            e = np.hypot(u / w, v / h) + .30 * (vnoise(q, 55, 3 + i) - .5)
            m = step(1.05, .96, e)
            b = np.maximum(np.abs(np.sin(u * 560)) ** .7 * (np.sin(v * 560) > 0), np.abs(np.sin(v * 560)) ** .7 * (np.sin(u * 560) > 0))
            tail = step(.0020, .0010, np.abs(((np.abs(v) / .0078) % 1 - .5) * .0078)) * step(1.42, 1.30, e) * step(.98, 1.02, e) * (np.abs(u) > w * .4)           # the wool runs on into the good stitches
            m = np.maximum(m, tail)
            t, k, on = np.where(m > on, np.maximum(b, tail), t), np.where(m > on, i, k), np.maximum(on, m)
        return t, on, k

    def tear(q):
        U = np.stack([ang(q) * F(.205), q[:, 2]], 1)
        d, al = polyline(U, [A(*p) for p in curve(TEAR, 4)])
        side = np.where(U[:, 1] > np.interp(U[:, 0], [p[0] for p in TEAR], [p[1] for p in TEAR]), 1, -1)
        return (d * side).astype(F), al

    def holes(q):
        a, z, d = ang(q), q[:, 2], np.full(len(q), 9, F)
        for a0, z0, r in HOLES:
            d = np.minimum(d, np.hypot((a - a0) * .205, z - z0) - r * (1 + .5 * (vnoise(q, 90, 7) - .5)))
        return d
    ladder = lambda q: step(.0085, .0065, np.abs(ang(q) * F(.205) - F(LAD))) * step(.040, .046, q[:, 2]) * step(.150, .138, q[:, 2])

    def cap_h(P):
        q = S(P)
        u, v = knit_uv(q)
        h = .0044 * T.yarn(P, u, v, KN)
        h = mix(h, .0022 * np.abs(np.sin(v * F(math.pi / .0070))) ** 1.5, ladder(q))
        t, on, _ = darns(q)
        h = mix(h, .0010 + .0030 * t, on)
        d, al = tear(q)
        h = h - .0030 * bell(d, 0, .0035) + .0036 * whips(d, al, .0150, .0021, .0110, .35)
        return h + .0024 * bell(holes(q), .001, .0028) - .0030 * step(.0, -.002, holes(q)) + .0005 * vnoise(P, 480, 3)

    def cap_p(c):
        q = S(c.P)
        col = mix(GREY * .92, LT, step(.35, .75, fbm(c.P, 9, 3, 4)) * .45)
        col = mix(col * .34, col * 1.10, step(.0002, .0034, c.h)) * (.84 + .30 * vnoise(c.P, 480, 4))[:, None]
        fuzz = step(.90, .97, vnoise(c.P @ rotm(30, 20, 40), (400, 400, 110), 8))
        col = mix(col, LT, fuzz * .40 + .35 * step(.50, .78, fbm(c.P, 14, 3, 21)) * step(-.1, .6, c.up))                     # felted and bleached on top
        col = mix(col, hexc("#8A7A60"), bell(q[:, 2] + .006 * (vnoise(c.P, 16, 3) - .5), .046, .0060) * step(.3, .7, vnoise(c.P, 24, 5)) * .35)        # dried sweat over the roll
        r = tinted(col, 1, rough=.95)
        r = over(r, dict(col=hexc("#17120F"), rough=1.), step(.0008, -.0008, holes(q)))
        r = over(r, tinted(GREY * .36 * (.7 + .6 * vnoise(c.P, 300, 6))[:, None], 1, rough=1.), ladder(q) * step(.0012, .0004, c.h) * .8)
        t, on, k = darns(q)
        w = np.stack([hexc(x[4]) for x in DARN])[k]
        r = over(r, dict(col=w * (.50 + .62 * t + .12 * vnoise(c.P, 420, 5))[:, None], rough=.92), on)
        d, al = tear(q)
        r = over(r, dict(col=hexc("#1D1713"), rough=1.), bell(d, 0, .0016) * .9)
        return over(r, dict(col=hexc("#B4AA94") * (.8 + .35 * vnoise(c.P, 380, 5))[:, None], rough=.9), whips(d, al, .0150, .0021, .0110, .35))

    def roll_uv(q):
        a, x, z, r = tube(q)
        return a * F(R0), np.arctan2(z, x) * F(.0215)

    def roll_h(P):
        q = S(P)
        u, v = roll_uv(q)
        n = np.floor(v / F(.0078))                                                                  # the wrong side of the knitting: rows of half moons
        return (.0034 * np.abs(np.sin(v * F(math.pi / .0078))) ** .7 * (.45 + .55 * np.abs(np.sin((u / F(KB) + .5 * (n % 2)) * math.pi)) ** .6) + .0005 * vnoise(P, 480, 3)).astype(F)

    def roll_p(c):
        col = mix(GREY * .92, LT, step(.35, .75, fbm(c.P, 9, 3, 6)) * .45)
        col = mix(col * .32, col * 1.08, step(.0004, .0030, c.h)) * (.84 + .30 * vnoise(c.P, 480, 4))[:, None]
        return tinted(T.grime(col, c, np.full(len(c.P), .05, F), hexc("#8A7A66")), 0, 1, rough=.95)
    at = lambda a, r, z: S.at((math.sin(a) * r, -math.cos(a) * r, z))
    LOOSE = [([at(1.32, .224, -.014), at(1.35, .230, -.030), at(1.31, .227, -.050), at(1.36, .229, -.068)], .0015), ([at(1.55, .226, -.014), at(1.59, .232, -.026), at(1.64, .229, -.042)], .0015),
             ([at(-1.72, .224, -.014), at(-1.76, .231, -.028), at(-1.71, .230, -.048), at(-1.76, .228, -.060)], .0015), ([at(2.62, .224, -.012), at(2.67, .231, -.028), at(2.61, .229, -.044)], .0015)]
    for a, z, dx, dz in ((.80, .070, .030, -.026), (-.70, .112, .022, .012), (2.9, .120, -.026, -.018)):             # loops pulled out of the knitting
        n = S.dir((math.sin(a), -math.cos(a), .25))
        t = S.dir((math.cos(a), math.sin(a), 0))
        p0, p1 = (hit(S.sdf(crown), at(a + s * dx / .4, .32, z + s * dz / 2), -n) for s in (0, 1))
        LOOSE.append(([p0 - n * F(.002), (p0 * F(.75) + p1 * F(.25)) + n * F(.0085), (p0 * F(.3) + p1 * F(.7)) + n * F(.0100) + t * F(.004), p1 + n * F(.0030)], .0015))
    grey_t, ochre_t = yarn_p("#6B7478", 3), yarn_p("#B9883C", 4)
    av.add(Part("cap", S.sdf(crown), around(.28, 1.56, 1.85, .03), cap_p, 1700, cap_h, "Head", .0044, uv=1.05))
    av.add(Part("roll", S.sdf(roll), around(.27, 1.55, 1.68), roll_p, 1250, roll_h, "Head", .0036, uv=1.1))
    T.many(av, "threads", [(strings(LOOSE[:4]), grey_t), (strings(LOOSE[4:5]), ochre_t), (strings(LOOSE[5:]), grey_t)], around(.30, 1.50, 1.89, .02), 330, "Head", .0020, cast=False, hide=False, uv=.6)
    return av


def hat_workcap():
    """A soft cap sewn from suit cloth: eight crooked panels, a short bent peak, a button on top, big stitches, a strip with a number. A: cloth. B: peak and button."""
    av = Cap("Hat_WorkCap", "İş Kepi", (dye(SUIT_), dye("#4A4F55")))
    S = Seat((-4, 4, 6), 1.015, (0, .009, .002))
    C0, TIP = A(.010, .008, .078), rotm(4, 5, 0)
    N0, SZ = -.10, (.0455, .0165)                                                                   # the number strip: metres round the band, half size
    PQ = lambda q: (q - A(0, -.10, 0)) @ rotm(0, 0, 7)                                               # the peak sits askew
    PK = lambda q: (lambda p: ((np.abs(p[:, 0] / .163) ** 2.5 + np.abs((p[:, 1] + .030) / .156) ** 2.5) ** .4 - 1) * F(.15))(PQ(q))
    pz = lambda q: .003 - .36 * np.clip(-q[:, 1] - .19, -.05, 1) - 1.25 * q[:, 0] ** 2 - .016 * step(.02, .13, q[:, 0]) * step(-.17, -.26, q[:, 1]) + .0040 * np.sin(q[:, 0] * 34 + 1) * step(-.20, -.26, q[:, 1]) - .0070 * bell(q[:, 0] - .028 - .1 * (q[:, 1] + .2), 0, .012) * step(-.19, -.25, q[:, 1])

    TT = np.linspace(0, 2.6, 120)
    AL = np.concatenate([[0], np.cumsum(np.hypot(.238 * np.cos(TT[1:]), .078 * np.sin(TT[1:])) * np.diff(TT))])
    along = lambda p: np.interp(np.arctan2(np.hypot(p[:, 0], p[:, 1]) / .238, p[:, 2] / .078), TT, AL).astype(F)          # metres down a seam, from the button
    is_bag = lambda q: (q[:, 2] > .034) | ((rad(q) > .2265) & (q[:, 2] > .012))                      # bag, not band

    def panels(q):
        p = (q - C0) @ TIP
        a = np.arctan2(p[:, 0], -p[:, 1])
        a = a + .05 * np.sin(p[:, 2] * 30 + 2 * a)                                                  # cut and sewn by hand: no seam is straight
        w = a / TAU * 8 - .30
        i = np.round(w)
        return ((w - i) * np.hypot(p[:, 0], p[:, 1]) * TAU / 8).astype(F), p, i.astype(int) % 8

    def crown(q):
        g, p, _ = panels(q)
        d = ell(p, (0, 0, 0), (.238, .242, .078))
        d = d + .0085 * bell(g, 0, .010) * step(.05, .10, np.hypot(p[:, 0], p[:, 1])) - .0035
        d = d - crumple(q, .0110, bell(p[:, 2], -.020, .045), (8, 8, 13), 5) - .0040 * vnoise(q, 15, 6)
        d = d + .010 * bell(norm(p - A(-.075, -.080, .080)), 0, .045)                                 # sunk in on one side
        d = smin(d, dome(q, .2090, .122, 1.10, .04), .012)
        return smin(d, band(q), .010)

    def strip(q):
        """The number's cloth: (its own coordinates, signed distance)."""
        U = turned(np.stack([ang(q) * F(.2170) - F(N0), q[:, 2] - F(.0125)], 1), 3.5)
        return U, (np.maximum(np.abs(U[:, 0]) - SZ[0], np.abs(U[:, 1]) - SZ[1]) - .0018 * (vnoise(q, 150, 3) - .5)).astype(F)

    def band(q):
        d = smax(np.abs(rad(q) - .2155) - .0066, np.abs(q[:, 2] - .011) - .0235, .004)
        return np.where(q[:, 1] < 0, d - .0026 * step(.0015, -.0015, strip(q)[1]), d)

    def peak(q):
        d = smax(np.maximum(np.abs(q[:, 2] - pz(q)) - .0058, q[:, 1] + .10), PK(q), .005)
        return np.maximum(d, .199 - rad(q))
    top = C0 + TIP @ A(0, 0, .0745)
    knob = lambda q: ell((q - top) @ TIP, (0, 0, .004), (.0175, .0175, .0095))
    cap = S.sdf(crown)
    fits(av.short, cap)

    def patch_uv(q):
        g, p, _ = panels(q)
        return np.stack([np.arctan2(p[:, 0], -p[:, 1]) * F(.20), p[:, 2]], 1).astype(F)
    PT = [((.300, .010), [(-.034, -.026), (.030, -.030), (.034, .022), (-.028, .028)], "#D8D0BE", "#4A4A4E", "stripe"), ((-.215, .008), [(-.024, -.022), (.026, -.020), (.022, .024), (-.027, .020)], "#5C6B78", "#5C6B78", "plain")]

    def cap_p(c):
        q = S(c.P)
        g, p, i = panels(q)
        r = np.hypot(p[:, 0], p[:, 1])
        on = is_bag(q)
        tone = np.array([1.02, .93, 1.0, .90, 1.05, .96, .91, 1.0], F)[i]                              # panels from different suits
        col = weft(c, 3, .12)[0] * np.where(on, tone, .97)[:, None]
        g = np.where(on, g, 9)
        col = mix(col, col * F(.40), step(.0034, .0008, np.abs(g)) * .9)
        big = whips(g, along(p), .0170, .0018, .0080, .35)
        col = mix(col, THR, big)
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .35)
        b = q[:, 2] - .011
        col = mix(col, col * .5, bell(b, .0215, .0016) * ~on * .7)
        col = mix(col, THR, stitches(np.abs(b) - .0165, ang(q) * .21, .0125, .0014) * ~on * .85)
        col = mix(stains(col, c, 5, .16, hexc("#7A5A38")), hexc("#D9C7A6"), bell(b + .006 * (vnoise(c.P, 16, 3) - .5), .0, .0075) * step(.4, .7, vnoise(c.P, 24, 5)) * ~on * .35)
        w = np.maximum(big, 0) * on
        r_ = tinted(col, 1 - w, rough=.90)
        U = patch_uv(q)
        d = np.where(on, T.patch_at(U, PT)[0], 9)
        r_ = over(r_, dict(col=T.patch_over(c.P, r_["col"], U, PT, hexc("#E9DFC8"), hexc("#4A2A14")), rough=.9), step(.0075, .0068, d))
        V, sd = strip(q)
        sd = np.where((q[:, 1] < 0) & ~on, sd, 9)
        cl = hexc("#DDD3BC") * (.84 + .24 * fbm(c.P, 40, 3, 8) + .05 * np.sin(V[:, 0] * 1900) * np.sin(V[:, 1] * 1900))[:, None]
        n = digits(V, "317", .0225, .0046)
        cl = mix(cl, INK_, step(.0004, -.0006, n) * (.60 + .4 * step(.26, .5, vnoise(c.P, 240, 6))))
        cl = mix(cl, hexc("#8E5228"), stitches(sd + .0036, V[:, 0] + V[:, 1], .0085, .0011) * .9)
        r_ = over(r_, dict(col=hexc("#5A3214"), rough=.9), bell(sd, .0016, .0022) * .7)
        return over(r_, dict(col=cl, rough=.88), step(.0008, -.0008, sd))

    def cap_d(P):
        q = S(P)
        g, p, _ = panels(q)
        on = is_bag(q)
        g = np.where(on, g, 9)
        d = np.where(on, T.patch_at(patch_uv(q), PT)[0], 9)
        return .8 * twill(P) - .0012 * step(.0040, .001, np.abs(g)) + .0014 * whips(g, along(p), .0170, .0018, .0080, .35) + np.where(d < .01, T.patch_h(patch_uv(q), PT, .0018), 0)

    def peak_p(c):
        q = S(c.P)
        col = weft(c, 6, .12)[0]
        up = q[:, 2] > pz(q)
        al = np.arctan2(q[:, 0], -q[:, 1] - .05) * .19
        for o in (.013, .030):
            col = mix(col, THR, stitches(PK(q) + o + .0015 * np.sin(al * 60), al, .0125, .0014) * .85)
            col = mix(col, col * .72, bell(PK(q) + o, 0, .0026) * .5)
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .8 * step(.25, .7, fbm(c.P, 34, 3, 4)))            # rubbed edge
        col = mix(col, col * .70, (1 - up) * .8)
        return tinted(stains(col, c, 8, .20, hexc("#9A8468")), 0, 1, rough=.88)
    av.add(Part("cap", cap, around(.29, 1.56, 1.83, -.01), cap_p, 2250, cap_d, "Head", .0044, uv=1.1))
    av.add(Part("peak", S.sdf(lambda q: np.minimum(peak(q), knob(q))), ((-.23, -.34, 1.50), (.23, .10, 1.83)), peak_p, 1000, lambda P: .8 * twill(P) - .0009 * sum(bell(PK(S(P)) + o, 0, .0024) for o in (.013, .030)), "Head", .0036, uv=1.1, cast=False))
    return av


def hat_sheetrag():
    """A piece of striped bed sheet with a knot in each corner. A: cloth. B: stripes."""
    av = Cap("Hat_SheetRag", "Düğümlü Çarşaf", (dye(SHEET_, 1.12), dye(BLUE_)))
    S = Seat((-5, 2, 10))
    KA, KZ = (.80, 2.36, -2.30, -.74), (-.004, .004, .000, .002)                                      # the four knots: angle, height
    HEM = lambda a: -.011 + .0045 * np.sin(a * 3 + 1.2) + .010 * sum(bell(np.abs((a - m + math.pi) % TAU - math.pi), 0, .30) for m in (.03, 1.58, -1.52, 3.12))

    def polar(q, i):
        """Round knot i on the unrolled cloth: (distance, angle; 0 = up)."""
        u = ((ang(q) - KA[i] + math.pi) % TAU - math.pi) * F(.205)
        v = q[:, 2] - F(KZ[i])
        return np.hypot(u, v), np.arctan2(u, v)

    def cloth_(P):
        q = S(P)
        a, z = ang(q), q[:, 2]
        d = smin(base.skull(P) - F(.0150), dome(q, .2075, .152, 1.08, .06), .03) - .0030 * vnoise(q, 15, 5)
        for i in range(4):
            h, t = polar(q, i)
            for j, t0 in enumerate((-1.45, -.86, -.30, .28, .84, 1.42)):                             # folds that run out of the knot
                w = .0042 + .045 * h
                d = d - (.0112 - .0016 * (j % 2)) * T.fold((t - t0 - .05 * math.sin(i * 3 + j)) * h, w) * step(.010, .030, h) * step(.150, .045, h)
        hem = z - HEM(a)
        d = d - .0040 * bell(hem, .0065, .0060)                                                      # rolled hem, drawn tight between the knots
        return smax(d, -hem, .005)
    fits(av.short, cloth_)
    KP = [S.at((math.sin(a) * .2205, -math.cos(a) * .2205, z)) for a, z in zip(KA, KZ)]
    KB_ = [basis(S.dir((math.sin(a), -math.cos(a), .10))) for a in KA]
    LEAN = ((38, 24, 1.14), (-52, 14, 1.24), (30, 34, 1.18), (-40, 30, 1.10))                             # each corner stands off its own way: turn, outwards, size

    def knot(P):
        d = np.full(len(P), 9, F)
        for c0, B, (tn, _, k) in zip(KP, KB_, LEAN):
            q = (P - c0) @ B / F(k)
            m = norm(q) < .06
            if m.any():
                p = q[m]
                e = ell(p, (0, .006, 0), (.0205, .0175, .0185))
                e = smin(e, ell(p @ rotm(0, tn, 0), (0, .004, -.012), (.0150, .0140, .0120)), .007)
                e = e + .0042 * bell(p[:, 0] * .8 + p[:, 2] * .7 * math.copysign(1, tn) - .004, 0, .0030) * (p[:, 1] > .004) - .0016 * np.abs(np.sin(p[:, 0] * 260 + p[:, 2] * 190))
                d[m] = e * k
        return d

    def corner(P):
        d = np.full(len(P), 9, F)
        for i, (c0, B, (tn, out, k)) in enumerate(zip(KP, KB_, LEAN)):
            q = ((P - c0) @ B - A(0, .010, 0)) @ rotm(0, tn, 0) @ rotm(-out, 0, 0) / F(k)
            m = norm(q) < .085
            if m.any():
                p = q[m]
                e = np.minimum(leaf(p - A(0, 0, .010), .062, .023, .014, .0034, .005, .003), leaf((p @ rotm(0, 38, 0)) - A(0, .004, .008), .044, .017, .014, .0032, .004, .003))
                d[m] = e * k
        return d
    weave = lambda P: .0004 * cloth_weave(P, 1300) + .0011 * (fbm(P, 50, 2, 4) - .5)

    def colours(c, U):
        s = sheet_stripes(U[:, 0] + .0030 * (vnoise(c.P, 14, 8) - .5) * 2)
        wv = np.sin(U[:, 0] * F(TAU / .0042)) * np.sin(U[:, 1] * F(TAU / .0042))
        a, b = weft(c, 2, .10, 1.12)[0] * (1 + .08 * wv)[:, None], weft(c, 5, .06)[0] * (1 + .10 * wv)[:, None]
        return mix(a, b, s), s

    def cloth_p(c):
        q = S(c.P)
        a, hem = ang(q), q[:, 2] - HEM(ang(q))
        U = turned(spread(q), 24)
        col, s = colours(c, U)
        col = stains(col, c, 9, .24, hexc("#A58A5C"))
        col = mix(col, hexc("#A58A5C"), bell(hem + .010 * (vnoise(c.P, 14, 3) - .5), .034, .006) * step(.35, .7, vnoise(c.P, 22, 5)) * .40)                 # sweat
        col = mix(col, col * .60, bell(hem, .0145, .0014) * .8)
        col = mix(col, THR, stitches(hem - .0118, a * .205, .0100, .0012) * .8)
        U2 = np.stack([U[:, 0] - .055, U[:, 1] + .080], 1)                                            # a square sewn over a hole
        pd = polygon(U2, [(-.026, -.023), (.024, -.026), (.027, .022), (-.022, .025)])
        pa = polyline(U2, [(-.026, -.023), (.024, -.026), (.027, .022), (-.022, .025)], True)[1]
        r = tinted(T.grime(col, c, np.full(len(a), .06, F), hexc("#8A7658")), 1 - s, s, rough=.9)
        pc = hexc("#C7773E") * (.80 + .30 * fbm(c.P, 26, 3, 7) + .10 * np.sin(U2[:, 0] * 1500) * np.sin(U2[:, 1] * 1500))[:, None]
        r = over(r, dict(col=pc, rough=.9), step(.0010, -.0010, pd))
        r = over(r, dict(col=hexc("#5E4A34"), rough=.9), bell(pd, .0018, .0018) * .6)
        return over(r, dict(col=hexc("#3A3A40"), rough=.9), whips(pd, pa, .0120, .0014, .0055, .2))

    def cloth_d(P):
        U = turned(spread(S(P)), 24)
        U2 = np.stack([U[:, 0] - .055, U[:, 1] + .080], 1)
        pd = polygon(U2, [(-.026, -.023), (.024, -.026), (.027, .022), (-.022, .025)])
        return weave(P) + .0017 * step(.0012, -.0012, pd)

    def corner_p(c):
        col, s = colours(c, c.P[:, [0, 2]] @ np.array([[.8, -.6], [.6, .8]], F))
        return tinted(mix(T.grime(col, c, np.full(len(s), .10, F), hexc("#8A7658")), LT, np.clip(c.edge, 0, 1) * .5), 1 - s, s, rough=.9)
    fr = threads(lambda t: (lambda a: (S.at((math.sin(a) * .214, -math.cos(a) * .214, float(HEM(np.array([a]))[0]) + .001)), S.dir((math.sin(a), -math.cos(a), 0))))(t * TAU - math.pi), 26, 4, (.007, .018), .0010, .8)
    av.add(Part("cloth", cloth_, around(.255, 1.54, 1.81), cloth_p, 1900, cloth_d, "Head", .0042, uv=1.1))
    T.many(av, "knots", [(knot, corner_p), (corner, corner_p)], around(.33, 1.50, 1.72), 1150, "Head", .0030, detail=weave, uv=1.05, hide=False)
    T.many(av, "fray", [(fr, yarn_p("#D9D0BC", 2))], around(.26, 1.54, 1.66), 200, "Head", .0018, cast=False, hide=False, uv=.5)
    return av



def hat_messbowl():
    """A dented enamel mess bowl worn upside down: chipped rim, two handles, a string under the chin, a rag inside. A: enamel. B: rim."""
    av = Cap("Hat_MessBowl", "Karavana Tası", (dye("#D3D4CC", 1.16), dye("#2F4C70")), follow=("Cheeks", "MouthOpen"))
    S = Seat((-5, 5, 0), 1., (0, 0, .006))
    PROF = curve([(-.030, .2330), (-.008, .2300), (.030, .2235), (.070, .2090), (.106, .1830), (.134, .1480), (.150, .1120), (.156, .0500)], 6)      # height, radius
    DENTS = [((-.128, -.150, .092), .058, .0190), ((.170, .098, .070), .046, .0130), ((.052, -.020, .160), .040, .0095)]

    def bowl(q):
        r, z = rad(q), q[:, 2]
        d = (r - np.interp(z, PROF[:, 0], PROF[:, 1])).astype(F) * F(.88)
        d = smax(d, z - .1535, .014)
        foot = smax(np.abs(r - .104) - .0062, np.abs(z - .1570) - .0085, .004)                          # the ring it stands on
        d = smin(d, foot, .005)
        d = np.maximum(d, -smax(r - .097, .1470 - z, .004))
        for c0, w, h in DENTS:
            e = norm(q - A(*c0))
            d = d + F(h) * step(w, w * .12, e) - F(h * .16) * bell(e, w * 1.05, w * .16)
        d = np.maximum(d, -.028 - z)
        return smin(d, np.hypot(r - .2350, z + .0275) - .0072, .0025)                                   # rolled rim
    f = S.sdf(bowl)
    fits(av.short, f)
    HP = [S.at((s * .2270, 0, .022)) for s in (1, -1)]
    HB = [basis(S.dir((s, 0, .13))) for s in (1, -1)]

    def handles(P):
        """Two bent wires on riveted plates."""
        d = np.full(len(P), 9, F)
        C = curve([(-.041, .000, .006), (-.043, .013, .000), (-.036, .026, -.022), (0, .031, -.033), (.036, .026, -.022), (.043, .013, .000), (.041, .000, .006)], 4)
        for c0, B in zip(HP, HB):
            q = (P - c0) @ B
            m = norm(q) < .09
            if m.any():
                p = q[m]
                e = chain(p, C, [.0062] * len(C))
                k = mx(p)
                e = smin(e, ell(k, (.040, -.0005, .004), (.0165, .0060, .0190)), .003)
                d[m] = np.minimum(e, ell(k, (.040, .0050, .004), (.0066, .0044, .0066)))
        return d
    fe = lambda q, a: -.036 + .0035 * np.sin(a * 5 + 1) + .0025 * np.sin(a * 9)

    def rag(q):
        """A folded rag between bowl and head."""
        a = ang(q)
        zc = fe(q, a)
        d = np.hypot((rad(q) - .2130) / 1.0, (q[:, 2] - zc) / 1.10) - .0145 - .0016 * np.sin(a * 3)
        w = q[:, 2] - zc + .010 * np.sin(a * 2.5)
        return (d - .0030 * np.abs(np.sin(w * 210 + a * 5)) - .0022 * vnoise(q, 34, 3)).astype(F)
    # the string: from handle to handle, slack under the chin
    side = lambda s: [tuple(HP[0 if s > 0 else 1] + HB[0 if s > 0 else 1] @ A(.004 * s, .031, -.042))] + [tuple(on_face(z, s * a, l)) for z, a, l in ((1.560, 82, .022), (1.500, 80, .0145), (1.430, 78, .0115), (1.360, 75, .0075), (1.300, 69, .0065), (1.250, 60, .0065), (1.212, 47, .0085))]
    L, R = side(1), side(-1)
    CO = curve(L + [(.040, -.082, 1.163), (0, -.092, 1.157), (-.040, -.082, 1.163)] + R[::-1], 4).astype(F)
    TIES = [HP[i] + HB[i] @ A(0, .0310, -.0330) for i in (0, 1)]
    KN_ = A(-.012, -.092, 1.158)
    TAIL = [([tuple(KN_), tuple(KN_ + A(-.010, -.010, -.012)), tuple(KN_ + A(-.006, -.012, -.030)), tuple(KN_ + A(-.014, -.010, -.046))], .0026), ([tuple(KN_), tuple(KN_ + A(.006, -.012, -.010)), tuple(KN_ + A(.012, -.012, -.026))], .0026)]

    def string_(P):
        d = np.full(len(P), 9, F)
        m = (P[:, 2] < 1.70)
        d[m] = T.cord(P[m], CO, .0036, .0110, 2)
        for i, c0 in enumerate(TIES):                                                               # wound twice round the handle
            q = (P - c0) @ HB[i]
            d = np.minimum(d, np.minimum(torus(q @ rotm(0, 0, 90), (0, .0035, 0), .0086, .0030, rotm(90, 0, 0)), torus(q @ rotm(0, 0, 90), (0, -.0035, 0), .0086, .0030, rotm(90, 0, 8))))
        d = np.minimum(d, ell(P, KN_, (.0072, .0062, .0066)))
        return np.minimum(d, strings(TAIL)(P))
    CHIPS = [(-.62, -.018, .020), (.38, -.020, .013), (1.10, .020, .012), (-1.65, -.016, .022), (2.35, .000, .017), (-2.75, -.019, .015), (.12, .062, .010)]

    def chips(q):
        """< 0 where the enamel has sprung off."""
        a, z = ang(q), q[:, 2]
        d = np.full(len(q), 9, F)
        for a0, z0, r in CHIPS:
            d = np.minimum(d, np.hypot(((a - a0 + math.pi) % TAU - math.pi) * .225, (z - z0) * 1.15) - r)
        c0, w, _ = DENTS[0]
        d = np.minimum(d, norm(q - A(*c0)) - .017)                                                    # in the middle of the big dent
        d = np.minimum(d, np.abs(rad(q) - .104) + .5 * np.abs(z - .1655) - .004 + .012 * step(.35, .62, vnoise(q, 26, 9)))           # and worn off the foot ring
        return (d + .012 * (fbm(q, 55, 3, 4) - .5) + .004 * (vnoise(q, 210, 6) - .5)).astype(F)

    def bowl_p(c):
        q = S(c.P)
        r, z, a = rad(q), q[:, 2], ang(q)
        en = GREY * 1.16 * (.965 + .07 * fbm(c.P, 9, 3, 3))[:, None]
        en = mix(en, hexc("#A79B82"), step(.52, .80, fbm(c.P, (26, 26, 5), 3, 8)) * .28 + .26 * bell(z, -.020, .012))                  # tea and rust in streaks
        speck = step(.90, .94, vnoise(c.P, 150, 12)) * .5
        en = mix(en, hexc("#4B4E52"), speck)
        rim_ = step(-.0165, -.0185, z + .0015 * np.sin(a * 7)) * (r > .20)
        line = step(.0030, .0018, np.abs(z - .020 - .0012 * np.sin(a * 5 + 1)))
        b = np.maximum(rim_, line * .85)
        blue = GREY * (1.0 + .10 * (fbm(c.P, 20, 2, 5) - .5))[:, None]
        o = over(tinted(en, 1, rough=.20 + .20 * step(.4, .7, fbm(c.P, 18, 3, 6))), tinted(blue, 0, 1, rough=.24), b)
        d = chips(q)
        o = over(o, dict(col=hexc("#8E8B84"), rough=.45), bell(d, .0010, .0014) * .8)                 # the white ground coat at the edge of a chip
        ru = mix(hexc("#2E2A29"), hexc("#7A4524"), step(.42, .70, fbm(c.P, 60, 3, 2)))
        o = over(o, dict(col=ru, rough=.72, metal=.25), step(.0006, -.0010, d))
        o = over(o, dict(col=hexc("#8A5A34"), rough=.7), step(.030, .0, d) * step(.55, .8, vnoise(c.P * A(1, 1, .18), 70, 5)) * step(-.0, .004, d) * .40)       # rust running down
        ck = np.minimum.reduce([np.abs(norm(q - A(*c0)) - w * (.62 + .1 * np.sin(np.arctan2(q[:, 2] - c0[2], ang(q) - math.atan2(c0[0], -c0[1])) * 5))) for c0, w, _ in DENTS[:2]])       # hair cracks round the dents
        o = over(o, dict(col=hexc("#4A4038"), rough=.6), step(.0011, .0004, ck) * step(.45, .55, vnoise(c.P, 40, 9)) * .7)
        return over(o, dict(col=hexc("#5A4E40"), rough=.8), np.clip(.45 * (1 - c.ao), 0, .5))
    bowl_d = lambda P: -.0011 * step(.0010, -.0012, chips(S(P))) + .0003 * vnoise(P, 60, 4)

    def rag_p(c):
        q = S(c.P)
        s = step(.35, .45, np.abs(((ang(q) * .213 + .35 * q[:, 2]) / .030) % 1 - .5) * 2)
        col = mix(hexc("#5D5A5B"), hexc("#CFC6B2"), s) * (.78 + .34 * fbm(c.P, 24, 3, 7))[:, None]
        return dict(col=T.grime(col, c, np.full(len(s), .18, F), hexc("#7A6448")), rough=.95)

    def wire_p(c):
        m = T.metal(c, hexc("#8C8880"), hexc("#3C3630"), hexc("#D9D4C8"), 4, .42)
        ru = step(.50, .72, fbm(c.P, 60, 3, 9)) * .7
        return dict(m, col=mix(m["col"], hexc("#7A4A2A"), ru), rough=m["rough"] + .3 * ru, metal=.8 * (1 - ru))
    str_p = lambda c: dict(col=mix(hexc("#B7A27C"), hexc("#6E5A3E"), step(.60, .25, c.ao) * .6 + .5 * (1 - vnoise(c.P, 260, 3)) * .6) * (.82 + .30 * vnoise(c.P, 420, 5))[:, None], rough=.9)
    av.add(Part("bowl", f, around(.26, 1.55, 1.81, -.002), bowl_p, 1550, bowl_d, "Head", .0044, uv=1.1))
    av.add(Part("rag", S.sdf(rag), around(.26, 1.53, 1.63), rag_p, 640, lambda P: .0005 * cloth_weave(P, 1100) + .0016 * (fbm(P, 45, 2, 6) - .5), "Head", .0040, uv=.8, cast=False))
    T.many(av, "bits", [(handles, wire_p), (string_, str_p)], ((-.31, -.24, 1.08), (.31, .11, 1.69)), 1000, "Head", .0030, cast=False, hide=False, uv=.9, keep=lambda P: np.ones(len(P), bool))
    return av


def hat_fieldstraw():
    """A straw hat after years in the field: a piece torn out of the brim, another hanging, the lid burst open, a strip of prison cloth round it. A: cloth. B: straw."""
    av = Cap("Hat_FieldStraw", "Yırtık Hasır Şapka", (dye(SUIT_), dye("#CDA468", 1.05)))
    S = Seat((-6, -4, 0))
    PT, GAP, HANG = .0128, .92, (-2.02, -1.50)                                                         # plait, where the notch is, the piece of brim that hangs down
    wrap_ = lambda a: (a + math.pi) % TAU - math.pi

    def R1(a):
        r = .334 + .006 * np.sin(a * 5 + 1) + .004 * np.sin(a * 11)
        n = np.abs(wrap_(a - GAP)) / (.150 + .030 * np.sin(a * 37))
        r = r - .094 * step(1.0, .55, n)                                                              # torn out down to the crown
        r = r - .030 * bell(wrap_(a - 2.45), 0, .07) - .022 * bell(wrap_(a + 2.05), 0, .05) - .012 * bell(wrap_(a + .30), 0, .035)
        return r

    def bz(q, r):
        a = ang(q)
        k = step(.215, .345, r)
        z = -.016 * k + .026 * k * np.cos(2 * a + math.pi) - .022 * k * np.cos(a) + .008 * np.sin(a * 6 + 1) * step(.26, .34, r)
        h = step(HANG[0] - .10, HANG[0] + .02, a) * step(HANG[1] + .02, HANG[1] - .02, a)               # broken along two stalks: it hangs
        return z - h * 1.05 * np.clip(r - .245, 0, 1)

    def crown(q):
        z = q[:, 2]
        d = smax(rad(q) - (.2140 - .13 * np.clip(z, 0, .2)), z - .172 - .06 * q[:, 1] + .05 * q[:, 0], .038)
        d = smax(d, -ell(q, (.02, .01, .225), (.070, .120, .066)), .035)                                 # pressed in on top
        d = d + .0100 * bell(q[:, 2] - .085 + .45 * q[:, 0] + .10 * q[:, 1], 0, .014) * step(.0, -.10, q[:, 1]) * step(.10, -.05, q[:, 0])        # a crease
        return smax(d - .0040 * vnoise(q, 12, 5), -.010 - z, .004)

    def straw(q):
        r, a = rad(q), ang(q)
        cut = np.minimum(np.abs(wrap_(a - HANG[0])), np.abs(wrap_(a - HANG[1]))) * r
        b = smax(np.maximum(np.abs(q[:, 2] - bz(q, r)) - .0054, .19 - r), r - R1(a), .004)
        b = np.maximum(b, np.where(r > .238, .0022 - cut, -9))
        return smin(b, crown(q), .012)
    f = S.sdf(straw)
    fits(av.short, f)
    rnd = np.random.default_rng(11)
    ST_ = []
    for i in range(64):                                                                             # loose stalks: most of them where it is torn
        k = i % 4
        a = GAP + rnd.uniform(-.17, .17) if k < 2 else rnd.choice(HANG) + rnd.uniform(-.05, .05) if k == 2 else rnd.uniform(-math.pi, math.pi)
        r0 = float(R1(np.array([a]))[0]) - .010 if k != 2 else rnd.uniform(.26, .325)
        ln, tw = rnd.uniform(.016, .046) * (1.25 if k < 2 else .9), rnd.uniform(-.7, .7) + (0 if k != 2 else 1.4 * rnd.choice((-1, 1)))
        p = A(math.sin(a) * r0, -math.cos(a) * r0, 0)
        p[2] = float(bz(p[None], np.array([r0]))[0]) + rnd.uniform(-.003, .003)
        e = p + A(math.sin(a + tw) * ln, -math.cos(a + tw) * ln, rnd.uniform(-.014, .012))
        ST_.append((S.at(p), S.at(e)))
    LID = (-.055, .100)                                                                             # the burst seam of the lid: from this angle on, towards the back
    for i in range(16):
        a = rnd.uniform(1.75, 2.75)
        p = A(math.sin(a) * .178, -math.cos(a) * .178, .158 + .06 * -math.cos(a) * .17 - .05 * math.sin(a) * .17)
        e = p + A(math.sin(a) * rnd.uniform(.010, .030), -math.cos(a) * rnd.uniform(.010, .030), rnd.uniform(.004, .026))
        ST_.append((S.at(p), S.at(e)))

    def stalks(P):
        d = np.full(len(P), 9, F)
        for p, e in ST_:
            m = norm(P - (p + e) / 2) < .042
            if m.any():
                d[m] = np.minimum(d[m], cone(P[m], p, e, .0021, .0014))
        return d

    def plait(P):
        """(relief, number of the plait, leg) of the braids that run round and round."""
        q = S(P)
        r, z, a = rad(q), q[:, 2], ang(q)
        br = (r > .224) & (z < .035)
        v = np.where(br, r, .5 + np.where(r > .150, z + .10 * step(.19, .14, r), .29 - r * .9))
        u = a * np.where(br, .28, np.where(r > .150, .21, .09))
        n, t = np.floor(v / PT), np.abs((v / PT) % 1 - .5) * 2
        leg = np.abs(np.sin(math.pi * (u / .0150 + .60 * t + .5 * (n % 2))))
        return np.sqrt(np.clip(1 - t ** 2.6, 0, 1)) * (.55 + .45 * leg ** .6), n, leg
    SCRAP = [(-.029, -.021), (.024, -.025), (.030, .019), (-.024, .024)]
    scrap = lambda q: np.stack([(ang(q) - .62) * F(.195), q[:, 2] - .098 + .10 * (ang(q) - .62) * F(.195)], 1).astype(F)
    burst = lambda q: np.where((ang(q) > 1.70) & (ang(q) < 2.85) & (rad(q) > .12), np.abs(q[:, 2] - (.150 + .06 * q[:, 1] - .05 * q[:, 0])) - .0045 * np.sin(np.clip((ang(q) - 1.70) / 1.15, 0, 1) * math.pi) + .0012 * np.sin(ang(q) * 60), 9).astype(F)
    # where one plait has come loose from the next, dark gaps
    gapd = lambda q: np.where(rad(q) > .235, np.abs(rad(q) - .2785 - .002 * np.sin(ang(q) * 9)) + 9 * ((ang(q) < 1.25) | (ang(q) > 1.75)), 9).astype(F)

    def paint(c):
        h, n, leg = plait(c.P)
        q = S(c.P)
        v = vnoise(np.stack([n * .37, ang(q) * 9, 0 * n], 1), 1., 3)
        col = mix(GREY * 1.00, LT, step(.3, .8, v) * .7) * (.84 + .26 * vnoise(c.P, 420, 5))[:, None]
        col = mix(col * A(.46, .38, .32), col, step(.25, .72, h))
        col = mix(col, hexc("#8A7350"), step(.58, .84, fbm(c.P, 11, 3, 9)) * .42)                        # rain and sun
        col = mix(col, hexc("#6E5A3C"), step(-.03, -.002, rad(q) - R1(ang(q))) * step(.35, .7, fbm(c.P, 26, 3, 4)) * .55 * (rad(q) > .235))      # dark, brittle edge
        sw = bell(q[:, 2] + .006 * (vnoise(c.P, 15, 2) - .5), .064, .007) * (rad(q) < .222) * .40
        r = tinted(mix(col, hexc("#7A5A34"), sw), 0, 1, rough=.78)
        r = over(r, dict(col=hexc("#1B1510"), rough=1.), np.maximum(step(.0008, -.0012, burst(q)), step(.0024, .0012, gapd(q))))
        U = np.where((q[:, 2] > .055)[:, None], scrap(q), 9)
        pd, pa = polygon(U, SCRAP), polyline(U, SCRAP, True)[1]
        s = sheet_stripes(U[:, 0] * .96 + U[:, 1] * .28 + .012, .034)
        pc = mix(hexc("#D9D1BE"), hexc("#6F86A0"), s) * (.78 + .30 * fbm(c.P, 26, 3, 7) + .10 * np.sin(U[:, 0] * 1500) * np.sin(U[:, 1] * 1500))[:, None]
        r = over(r, dict(col=hexc("#4A3A24"), rough=.9), bell(pd, .0020, .0022) * .6)
        r = over(r, dict(col=pc, rough=.92), step(.0010, -.0010, pd))
        return over(r, dict(col=hexc("#3B2E22"), rough=.9), whips(pd, pa, .0135, .0016, .0068, .25))

    def det(P):
        q = S(P)
        U = np.where((q[:, 2] > .055)[:, None], scrap(q), 9)
        on = step(.0010, -.0012, polygon(U, SCRAP))
        return .0028 * plait(P)[0] * (1 - .8 * on) + .0024 * on - .0045 * np.maximum(step(.0010, -.0015, burst(q)), step(.0026, .0010, gapd(q)))
    BD = lambda q: .034 + .004 * np.sin(ang(q) * 2 + .5)
    rib = lambda q: smax(np.abs(rad(q) - (.2195 - .13 * np.clip(q[:, 2], 0, .2)) - .0018 * np.sin((q[:, 2] - BD(q)) * 260 + ang(q) * 4)) - .0036, np.abs(q[:, 2] - BD(q)) - .0225 - .003 * np.sin(ang(q) * 7) - .0018 * vnoise(q, 90, 3), .003)
    KP = S.at((-.172, -.132, .036))
    KB = basis(S.dir((-.79, -.61, .06)))

    def knot(P):
        q = (P - KP) @ KB
        d = ell(q, (0, .012, 0), (.0195, .0150, .0215)) + .0032 * bell(q[:, 0] * .8 + q[:, 2] * .5, .003, .0030) * (q[:, 1] > .008)
        t1 = leaf((q - A(.004, .010, -.006)) @ rotm(0, 158, 0), .098, .024, .030, .0036, .006, .006)
        t2 = leaf((q - A(-.004, .010, -.004)) @ rotm(0, -128, 0), .080, .022, .024, .0036, .005, .006)
        return np.minimum(d, np.minimum(t1, t2))

    def cloth_p(c):
        q = S(c.P)
        col = weft(c, 5, .16)[0]
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .55)
        col = mix(col, col * .62, bell(np.sin((q[:, 2] - BD(q)) * 260 + ang(q) * 4), -1, .5) * .5)
        return tinted(stains(col, c, 6, .25, hexc("#6E5236")), 1, rough=.9)
    av.add(Part("straw", f, around(.375, 1.40, 1.83), paint, 2080, det, "Head", .0048, uv=1.0))
    T.many(av, "stalks", [(stalks, lambda c: tinted(GREY * (.72 + .5 * vnoise(c.P, 90, 3))[:, None], 0, 1, rough=.8))], around(.41, 1.40, 1.84), 480, "Head", .0023, cast=False, hide=False, uv=.7)
    T.many(av, "band", [(S.sdf(rib), cloth_p), (knot, cloth_p)], around(.33, 1.50, 1.72), 700, "Head", .0032, detail=lambda P: twill(P), cast=False, uv=1.05, hide=False)
    return av


def hat_quiltflaps():
    """A padded cap with ear flaps: one tied up over the crown, one hanging, cotton coming out where it is torn. A: cloth. B: lining."""
    av = Cap("Hat_QuiltFlaps", "Pamuklu Kulaklı Başlık", (dye("#6B6A55"), dye("#9A8E7C")), follow=("EarSize", "EarOut"))
    S = Seat((-3, -2, 0))
    NC_, wrap_ = 15, lambda a: (a + math.pi) % TAU - math.pi
    RW = .232

    def chan(q):
        """Distance to the quilting seams that run up the crown."""
        return gores(q, NC_, .5)

    def crown(q):
        z = q[:, 2]
        d = smax(rad(q) - .2130, ell(q, (0, .004, 0), (.248, .250, .186)), .050)
        fade_ = step(.150, .115, z)
        g = np.abs(chan(q))
        d = d - (.0145 * np.sqrt(np.clip(g / (np.maximum(rad(q), .02) * math.pi / NC_), 0, 1)) - .0085) * fade_
        d = d + .0060 * bell(np.hypot(q[:, 0], q[:, 1] - .004) - .108, 0, .0060) * (z > .10)              # the round lid
        d = d - crumple(q, .0050, bell(z, .110, .04), (8, 8, 15), 6)
        return smax(d, -.012 - z, .005)
    # pieces that are folded up lie on the crown: front board and the flap on his right
    front_o = lambda a, z: smax(np.abs(a) * F(RW) - (.182 - .040 * np.clip(z / .09, 0, 1) ** 2), smax(z - .084 + .010 * np.cos(a * 2.2), -.020 - z, .012), .026)
    up_o = lambda a, z: (lambda u: np.maximum(np.abs(u) - np.interp(z, (-.02, .03, .09, .135, .152), (.090, .086, .064, .032, .006)), np.maximum(z - .150, -.020 - z)))((wrap_(a + 1.66)) * F(RW))
    FA = 1.72                                                                                        # where the hanging flap is: over the ear
    low_o = lambda a, z: (lambda u: np.maximum(np.abs(u - .003) - np.interp(-z, (-.03, .02, .10, .17, .225, .262, .275), (.092, .090, .078, .063, .042, .019, .002)), np.maximum(-.276 - z, z - .030)))((wrap_(a - FA)) * F(RW))
    flap_r = lambda q: np.interp(-q[:, 2], (-.03, .00, .04, .08, .12, .18, .28), (.2300, .2380, .2560, .2760, .2890, .2950, .2920)).astype(F) + F(.003) * np.sin(q[:, 2] * 40 + ang(q) * 3)      # it stands off: ear and long hair fit under it
    neck_o = lambda a, z: (lambda b: np.maximum(smax(np.abs(b) * F(RW) - .268, -.052 - z + .034 * step(.55, 1.15, np.abs(b)), .030), z - .030))(wrap_(a - math.pi))
    cover = lambda P: smin(base.skull(P), ear_hull(P, 1.10), .045)

    def quilt(u, v, p=.040):
        """Distance to a lattice of crossing seams."""
        a, b = (u + v) * F(.7071), (u - v) * F(.7071)
        return np.minimum(np.abs(((a / p) % 1 - .5) * p), np.abs(((b / p) % 1 - .5) * p)).astype(F)
    pad_ = lambda s, o, h=.0100: F(h) * (np.sqrt(np.clip(s / .020, 0, 1)) - .50) * step(.002, -.014, o)

    def folded(q, o, lift, t):
        a, z = ang(q), q[:, 2]
        d0 = smax(rad(q) - .2130, ell(q, (0, .004, 0), (.248, .250, .186)), .050)
        s = quilt(a * F(RW), z)
        return smax(np.abs(d0 - F(lift)) - F(t) - pad_(s, o, .0085), o, .010)

    def boards(q):
        a, z = ang(q), q[:, 2]
        return np.minimum(folded(q, front_o(a, z), .0190 + .012 * np.clip(z / .09, 0, 1), .0085), folded(q, up_o(a, z), .0215 + .010 * step(.09, .15, z), .0085))

    def hang(P):
        """The flap over his left ear, and the piece in the neck."""
        q = S(P)
        a, z = ang(q), q[:, 2]
        d0, o1, o2 = cover(P), low_o(a, z), neck_o(a, z)
        s = quilt(a * F(RW), z)
        f1 = smax(np.abs(rad(q) - flap_r(q)) - .0078 - pad_(s, o1), o1, .011)
        f2 = smax(np.abs(d0 - .0225) - .0078 - pad_(s, o2), o2, .011)
        return smin(f1, f2, .006)
    fits(av.short, S.sdf(crown))
    KP = S.at((0, .004, .1845))
    KBT = basis(S.dir((0, 1, .02)), S.dir((0, 0, 1)))
    d_up = lambda z: .232 - .055 * np.clip(z / .15, 0, 1) ** 2
    TP = [S.at((-.186, .012, .146)), S.at((-.158, .010, .172)), S.at((-.100, .006, .190)), S.at((-.045, .004, .1965)), S.at((-.004, .004, .1975))]
    polar_ = lambda a, r, z: S.at((math.sin(a) * r, -math.cos(a) * r, z))
    LP = hit(hang, polar_(FA + .013, .40, -.262), S.dir((-math.sin(FA), math.cos(FA), 0))) - S.dir((math.sin(FA), -math.cos(FA), 0)) * F(.006)
    TL = [tuple(LP + A(0, 0, .012)), tuple(LP + A(.004, -.002, -.014)), tuple(LP + A(.000, -.009, -.040)), tuple(LP + A(.005, -.005, -.064)), tuple(LP + A(.001, -.010, -.084))]
    CT, CL = curve([tuple(p) for p in TP], 5).astype(F), curve(TL, 5).astype(F)

    def tape(P, C, w=.0068, t=.0022):
        """A flat woven tape along a curve."""
        d, al, u, v = T.tube3(P, C)
        return smax(np.abs(u) - w, np.abs(v) - t, .0015) if False else np.maximum(np.hypot(u / (w / .0046), v / (t / .0046)) * F(.62) - .0046 * .62, d - w * 1.15)

    def laces_(P):
        d = np.full(len(P), 9, F)
        m = P[:, 2] > 1.66
        if m.any():
            p = P[m]
            q = (p - KP) @ HAT_TILT @ S.R
            e = T.cord(p, CT, .0050, .0125, 2)
            k = mx(q)
            e = np.minimum(e, ell(q, (0, 0, .0125), (.0120, .0110, .0095)))
            for s, L_, y in ((1, 1., -1), (-1, .85, 1)):                                              # a bow on the button
                c1 = curve([(s * .004, 0, .012), (s * .030 * L_, y * .020, .022), (s * .054 * L_, y * .022, .012), (s * .036 * L_, y * .004, .006), (s * .004, 0, .010)], 4)
                c2 = curve([(s * .004, 0, .012), (s * .022, -y * .022, .010), (s * .040 * L_, -y * .046, .002), (s * .050 * L_, -y * .066, -.010)], 4)
                e = np.minimum(e, np.minimum(chain(q, c1, [.0043] * len(c1)), chain(q, c2, [.0043] * len(c2))))
            d[m] = e
        if (~m).any():
            p = P[~m]
            e = T.cord(p, CL, .0050, .0125, 2)
            e = np.minimum(e, ell(p, CL[-1], (.0082, .0078, .0095)))
            d[~m] = e
        return d


    def puffs(f, rows, up):
        """Small balls of wadding that swell out of a tear in the surface f."""
        return [(hit(f, polar_(a, .40, z), S.dir((-math.sin(a), math.cos(a), 0))) + S.dir((math.sin(a) * (1 - up), -math.cos(a) * (1 - up), up)) * F(.30 * r), r) for a, z, r in rows]
    PUFF = puffs(S.sdf(crown), ((.700, .114, .0125), (.790, .108, .0135), (.880, .113, .0120), (.950, .122, .0100), (.655, .125, .0105), (.745, .127, .0150), (.845, .128, .0145), (.795, .140, .0120), (.885, .138, .0100), (.715, .139, .0095)), .45)
    PUFF += puffs(hang, ((FA - .205, -.192, .0100), (FA - .200, -.208, .0120), (FA - .165, -.222, .0115), (FA - .125, -.234, .0095)), 0.)

    def cotton(P):
        d = np.full(len(P), 9, F)
        for p, r in PUFF:
            d = smin(d, norm(P - p) - F(r), .0035)
        return (d - .0040 * (fbm(P, 95, 3, 3) - .5)).astype(F)

    def rip_d(P):
        """< 0 inside the tears."""
        q = S(P)
        a, z = ang(q), q[:, 2]
        return np.hypot((a - .80) * .205 * .80 + (z - .124) * .5, (z - .124) * 1.0 - (a - .80) * .05) - .024 + .005 * np.sin(a * 60)

    def cloth_p(kind):
        def f(c):
            q = S(c.P)
            a, z = ang(q), q[:, 2]
            col = weft(c, 9 + kind, .16)[0]
            al = rad(q) * 0 + z + rad(q)
            if kind == 0:
                g = np.where(z < .150, chan(q), 9)
                g = np.where((np.hypot(q[:, 0], q[:, 1] - .004) < .108) & (z > .1), 9, g)
                col = mix(col, col * .42, step(.0032, .0008, np.abs(g)) * .85)
                col = mix(col, THR, stitches(g, al, .0115, .0013) * .85)
                rl = np.abs(np.hypot(q[:, 0], q[:, 1] - .004) - .108)
                col = mix(col, col * .45, step(.003, .0008, rl) * (z > .1) * .8)
                e = rip_d(c.P)
                col = mix(col, LT, bell(e, .001, .0035) * .7)                                            # frayed lips of the tear
                r = tinted(stains(col, c, 21, .22, hexc("#6E5A40")), 1, rough=.93)
                return over(r, dict(col=hexc("#D9D2C2") * (.75 + .4 * fbm(c.P, 90, 3, 5))[:, None], rough=1.), step(.0006, -.0010, e))
            hang_ = kind == 2
            s = quilt(a * F(RW), z)
            o = np.minimum(low_o(a, z), neck_o(a, z)) if hang_ else np.minimum(front_o(a, z), up_o(a, z))
            n_out = (c.S @ S.dir((0, 0, 0)) if False else 0)
            col = mix(col, col * .42, step(.0032, .0008, s) * .80 * step(-.004, -.010, o))
            u, v = a * F(RW), z
            col = mix(col, THR, stitches(s, u * 1.4 + v * .3, .0115, .0013) * .8 * step(-.006, -.012, o))
            edge_ = step(-.0095, -.0075, o)                                                             # bound edge
            col = mix(col, col * .78, edge_ * .7)
            col = mix(col, THR, stitches(o + .0105, u + v, .0105, .0012) * .8)
            col = mix(stains(col, c, 23 + kind, .24, hexc("#6E5A40")), LT, np.clip(c.edge, 0, 1) * .45)
            # outside of what hangs is cloth, outside of what is folded up is the lining
            if hang_:
                inside = np.where(low_o(a, z) < neck_o(a, z), step(-.0015, .0015, flap_r(q) - .002 - rad(q)), step(-.0015, .0015, .0205 - cover(c.P)))
                fz = GREY * (.80 + .40 * vnoise(c.P, 300, 6))[:, None]
                return over(tinted(col, 1, rough=.93), tinted(fz, 0, 1, rough=.97), inside)
            wl = GREY * (.90 + .16 * (fbm(c.P, 16, 3, 5) - .5) * 2 + .36 * (vnoise(c.P, 330, 6) - .5))[:, None]       # blanket wool
            chk = step(.30, .36, np.abs((u / .052) % 1 - .5)) + step(.30, .36, np.abs((v / .052 + .3) % 1 - .5))
            wl = wl * (1 - .16 * chk)[:, None]
            wl = mix(wl, wl * .45, step(.0030, .0008, s) * .75 * step(-.004, -.010, o))
            wl = mix(wl, THR, stitches(s, u * 1.4 + v * .3, .0115, .0013) * .75 * step(-.006, -.012, o))
            wl = mix(wl, LT, np.clip(c.edge, 0, 1) * .3)
            return over(tinted(stains(wl, c, 29, .20, hexc("#6E5A40")), 0, 1, rough=.97), tinted(col, 1, rough=.93), edge_)
        return f
    q_h = lambda k: (lambda P: (lambda q: .8 * twill(P) - .0013 * step(.0040, .001, np.abs(chan(q)) if k == 0 else quilt(ang(q) * F(RW), q[:, 2])) + (.0008 * vnoise(P, 330, 6) if k == 1 else 0))(S(P)))
    cot_p = lambda c: dict(col=mix(hexc("#F1ECE0"), hexc("#C6BBA6"), np.clip(step(.60, .25, c.ao) * .6 + .5 * (.55 - fbm(c.P, 80, 3, 5)), 0, 1)) * (.93 + .14 * (ridged(c.P, 260, 5) - .5))[:, None], rough=1.)
    tape_p = lambda c: dict(col=hexc("#A99A7E") * (.70 + .45 * vnoise(c.P, 260, 3))[:, None], rough=.9)
    av.add(Part("crown", S.sdf(crown), around(.25, 1.57, 1.83), cloth_p(0), 880, q_h(0), "Head", .0046, uv=1.0))
    av.add(Part("boards", S.sdf(boards), around(.30, 1.55, 1.80), cloth_p(1), 900, q_h(1), "Head", .0044, uv=1.05))
    av.add(Part("flap", hang, ((-.29, -.12, 1.30), (.345, .37, 1.68)), cloth_p(2), 880, q_h(2), "Head", .0044, uv=1.05, hide=False))
    T.many(av, "bits", [(laces_, tape_p), (cotton, cot_p)], ((-.27, -.24, 1.20), (.345, .16, 1.86)), 580, "Head", .0030, cast=False, hide=False, uv=.9)
    return av


def hat_towelwrap():
    """A worn grey prison towel wound round the head, one end hanging down behind his left ear. A: towel. B: woven stripes."""
    av = Cap("Hat_TowelWrap", "Başa Sarılı Havlu", (dye("#9B9D98", 1.06), dye("#4C6480")))
    S = Seat((-4, 2, 0))
    # one turn each: (tilt x, y), middle, radius, half height, half thickness, number of folds along it
    TURN = [((1, 13), (0, .002, .026), .2110, .054, .0200, 3), ((2, -12), (0, .002, .026), .2160, .052, .0205, 3), ((-9, 4), (0, .010, .090), .1800, .046, .0200, 2)]
    RT = [rotm(x, y, 0) for (x, y), *_ in TURN]

    def turns(q):
        """(distance, which turn, height in it -1..1, angle)"""
        best, k, h_, a_ = np.full(len(q), 9, F), np.zeros(len(q), int), np.zeros(len(q), F), np.zeros(len(q), F)
        for i, ((_, o, R0, hh, th, nf), R) in enumerate(zip(TURN, RT)):
            p = (q - A(*o)) @ R
            a = ang(p)
            w = p[:, 2] + .0045 * np.sin(a * 2 + i * 1.7) + .0025 * np.sin(a * 5 + i)
            hh_ = hh * (1 + .10 * np.sin(a * 3 + i * 2.1))                                           # it is wound by hand: broad here, narrow there
            x = rad(p) - R0 - .0035 * np.sin(a * 2 + i * .9)
            d = (np.sqrt(np.sqrt((np.abs(x) / th) ** 4 + (np.abs(w) / hh_) ** 4)) - 1) * F(th)
            f = np.abs(np.sin((w / hh_ * nf / 2 + .5 + .16 * np.sin(a * 3 + i) + .07 * np.sin(a * 8 + 2 * i)) * math.pi))
            d = d + .0080 * (1 - f) ** 3 * (.35 + .65 * vnoise(q, 11, 7 + i)) - .0036 * vnoise(q, 26, 4 + i)
            m = d < best
            best, k, h_, a_ = np.where(m, d, best), np.where(m, i, k), np.where(m, w / hh_, h_), np.where(m, a, a_)
        return best, k, h_, a_

    def cap(q):
        d = smin(ell(q, (0, .006, .014), (.200, .208, .162)), smax(rad(q) - .2130, np.abs(q[:, 2] - .038) - .066, .02), .02)
        for t, o, b in ((.5, -.085, .10), (.7, -.032, .07), (.62, .026, -.05), (.85, .082, -.12)):         # the cloth is drawn tight over the top
            x = q[:, 0] * math.cos(t) + (q[:, 1] - .01) * math.sin(t) - o
            y = -q[:, 0] * math.sin(t) + (q[:, 1] - .01) * math.cos(t)
            d = d - .0105 * T.fold(x - b * 4 * y * y - .006 * np.sin(y * 30), .0130) * step(.110, .150, q[:, 2])
        return d - crumple(q, .0060, step(.10, .14, q[:, 2]), (9, 9, 9), 4)

    def wrap(q):
        return smax(smin(turns(q)[0], cap(q), .008), -.034 - q[:, 2], .004)
    f = S.sdf(wrap)
    fits(av.short, f)
    # the end: comes out over the upper turn and falls over the others at his left temple
    A0, W0, ZT, ZB = 1.06, .058, .094, -.040

    def hull(q):
        """The turns without their folds."""
        d = np.full(len(q), 9, F)
        for (_, o, R0, hh, th, _), R in zip(TURN, RT):
            p = (q - A(*o)) @ R
            d = smin(d, (np.sqrt(np.sqrt((np.abs(rad(p) - R0) / th) ** 4 + (np.abs(p[:, 2]) / hh) ** 4)) - 1) * F(th), .030)
        return d

    def end_uv(q):
        t = np.clip((ZT - q[:, 2]) / (ZT - ZB), 0, 1)
        u = ((ang(q) - A0 + math.pi) % TAU - math.pi) * F(.238) + .006 * np.sin(t * 3.2) - .014 * t
        return u, t

    off_ = lambda u, t: -.012 + .0215 * step(0, .22, t) + .0050 * np.sin(u * 92 + .9 + t * .8) * step(.1, .8, t)

    def end_(P):
        q = S(P)
        u, t = end_uv(q)
        w = W0 * (.72 + .28 * step(.0, .45, t)) + .0020 * np.sin(q[:, 2] * 90)
        d0 = np.where(q[:, 2] < .012, np.minimum(hull(q), rad(q) - .2350), hull(q))                    # over the lower edge it hangs straight down
        return smax(np.abs(d0 - off_(u, t)) - .0066, np.maximum(np.abs(u) - w, np.maximum(q[:, 2] - ZT, ZB - q[:, 2] + .003 * np.sin(u * 60))), .005)
    frn = random.Random(5)
    FRINGE = []
    for i in range(22):
        u = -.054 + .108 * i / 21
        a = A0 + (u + .014 - .006 * math.sin(3.2)) / .238
        r = .2350 + float(off_(np.array([u]), np.array([1.]))[0])
        p = (math.sin(a) * r, -math.cos(a) * r, ZB + .004)
        k = (frn.uniform(-.003, .003), frn.uniform(-.003, .003))
        if i not in (6, 7, 15):                                                                     # some are gone
            FRINGE.append(([S.at(p), S.at((p[0] + k[0], p[1] + k[1], ZB - .009)), S.at((p[0] + 2 * k[0], p[1] + 2 * k[1], ZB - frn.uniform(.012, .021)))], .0024))
    pile = lambda P: (.0011 * vnoise(P, 430, 3) + .0009 * vnoise(P, 230, 8) + .0016 * (fbm(P, 60, 3, 5) - .5)).astype(F)      # loops of terry

    def terry(c, seed):
        col = mix(GREY * .98, LT, step(.40, .80, fbm(c.P, 8, 3, seed)) * .35)
        col = col * (.74 + .34 * vnoise(c.P, 430, 3) + .22 * (vnoise(c.P, 230, 8) - .5))[:, None]
        bald = step(.60, .78, fbm(c.P, 13, 3, seed + 5))                                                # threadbare places: the weave shows
        g = .5 + .5 * np.sin(c.P[:, 0] * 1500) * np.sin(c.P[:, 2] * 1500)
        col = mix(col, GREY * (.70 + .14 * g)[:, None], bald * .55)
        return T.grime(stains(col, c, seed + 9, .16, hexc("#8A7655")), c, np.full(len(c.P), .05, F), hexc("#7E6C52"))

    def wrap_p(c):
        q = S(c.P)
        d, k, h, a = turns(q)
        col = terry(c, 3)
        st = (k == 1) * (np.maximum(step(.115, .095, np.abs(h - .50)), step(.040, .022, np.maximum(-np.abs(h - .50) + .17, np.abs(h - .50) - .17 + .0)))) * step(.012, .004, d)
        col = mix(col, col * .55, step(.70, .35, c.ao) * .6)
        return tinted(col, 1 - st, st, rough=1.)

    def end_p(c):
        q = S(c.P)
        u, t = end_uv(q)
        z = q[:, 2] - ZB
        st = np.maximum.reduce([step(.0115, .0100, np.abs(z - .046)), step(.0034, .0024, np.abs(z - .0650)), step(.0034, .0024, np.abs(z - .0270))])
        flat_ = step(.0235, .0225, np.abs(z - .046))
        col = mix(terry(c, 4), GREY * (.92 + .10 * np.sin(u * 1700))[:, None], flat_ * .7)
        col = mix(col, THR, stitches(z - .0085, u, .0095, .0012) * .7)
        return tinted(mix(col, LT, np.clip(c.edge, 0, 1) * .4), 1 - st, st, rough=.98)
    end_d = lambda P: pile(P) * (1 - .8 * step(.0235, .0225, np.abs(S(P)[:, 2] - ZB - .046)))
    fr_p = lambda c: tinted(GREY * (.80 + .35 * vnoise(c.P, 200, 3))[:, None], 1, rough=1.)
    av.add(Part("wrap", f, around(.27, 1.55, 1.81, .006), wrap_p, 2400, pile, "Head", .0044, uv=1.05))
    T.many(av, "end", [(end_, end_p), (strings(FRINGE, 2), fr_p)], ((.05, -.24, 1.50), (.29, .10, 1.74)), 900, "Head", .0032, detail=end_d, cast=True, hide=False, uv=1.1)
    return av


def hat_headbandage():
    """Gauze wound round the forehead and over his left ear, a pad under it, a safety pin; the top of the head stays free. A: gauze."""
    av = Cap("Hat_HeadBandage", "Sargı Bezi", (dye("#E4DDCB", 1.18),), follow=("EarSize", "EarOut"))
    av.notes = dict(under_hat=.92)
    S = Seat((0, 0, 0))
    D = np.degrees
    # (height of the middle by direction in degrees, + his left), half width, lift over the skin
    WR = [([(-180, -.030), (-135, -.022), (-90, .000), (-45, .010), (0, .004), (45, .002), (90, -.004), (135, -.020), (180, -.030)], .0255, .0187),
          ([(-180, .000), (-135, .010), (-90, .022), (-45, .012), (0, -.004), (45, -.016), (90, -.012), (135, -.006), (180, .000)], .0250, .0211),
          ([(-180, -.030), (-150, -.022), (-125, -.012), (-95, .002), (-45, .016), (0, .018), (30, .004), (50, -.028), (68, -.082), (90, -.142), (110, -.166), (126, -.138), (142, -.090), (160, -.050), (180, -.030)], .0290, .0195),
          ([(-180, -.040), (-150, -.034), (-125, -.024), (-95, -.008), (-45, .004), (0, .006), (28, -.010), (47, -.038), (64, -.108), (86, -.196), (106, -.218), (124, -.182), (140, -.122), (158, -.068), (180, -.040)], .0290, .0217),
          ([(-180, -.008), (-150, .000), (-125, .006), (-95, .014), (-45, .024), (0, .026), (34, .020), (55, -.004), (74, -.056), (94, -.106), (110, -.118), (126, -.092), (142, -.050), (160, -.020), (180, -.008)], .0275, .0237)]
    TAB = [(lambda c: (np.radians(c[:, 0]), c[:, 1]))(curve(w[0], 8)) for w in WR]
    PADC = A(.262, .092, 1.420)
    cover = lambda P: smin(smin(base.skull(P), ear_hull(P, 1.10), .095), ell((P - A(.222, .128, 1.440)) @ rotm(0, 0, -30), (0, 0, 0), (.044, .076, .078)), .045)      # the dressing: over the ear and behind it

    def turns(P):
        """(distance, which one, height across it in metres, angle, the lift there)"""
        q = S(P)
        a, z, c0 = ang(q), q[:, 2], cover(P) - F(.0085) * bell(norm((P - PADC) * A(1, 1, .85)), 0, .060)
        best, k, h = np.full(len(P), 9, F), np.zeros(len(P), int), np.zeros(len(P), F)
        more = F(.0076) * step(.50, 1.05, np.abs(a))                                                 # thicker where hair lies under it
        for i, ((_, w, l), (ta, tz)) in enumerate(zip(WR, TAB)):
            x = z - np.interp(a, ta, tz).astype(F)
            slope = np.interp(a, ta, np.gradient(tz, ta)).astype(F) / F(.235)
            x = x / np.sqrt(1 + slope ** 2)                                                          # across the strip, not straight down
            wv = w + .0016 * np.sin(a * 9 + i * 2) + .0010 * (vnoise(q, 90, i) - .5)
            fold = .0026 * T.fold(x - .008 * np.sin(a * 3 + i * 2), .0042) + .0018 * T.fold(x + .012 + .006 * np.sin(a * 5 + i), .0032) + .0016 * T.fold(x - .014 - .004 * np.sin(a * 7 + i), .0026) + .0010 * bell(np.abs(x) - wv + .0030, 0, .0020)
            d = smax(c0 - F(l) - more - fold, np.abs(x) - wv, .0024)
            m = d < best
            best, k, h = np.where(m, d, best), np.where(m, i, k), np.where(m, x, h)
        return best, k, h, a, c0
    gauze = lambda P: turns(P)[0]
    fits(av.short, gauze)
    PP, PN = (lambda p: (p, grad(gauze, p[None], .004)[0]))(snap(gauze, on_face(1.607, -27, .020)[None], 8)[0])
    PB = basis(PN) @ rotm(0, -14, 0)

    def pin(P):
        q = (P - PP) @ PB - A(0, .0045, 0)
        d = np.full(len(P), 9, F)
        m = norm(q) < .06
        if m.any():
            p = q[m]
            e = np.minimum(chain(p, curve([(-.028, 0, .0075), (0, .0030, .0085), (.026, 0, .0075)], 3), [.0021] * 7), chain(p, curve([(-.028, 0, -.0065), (0, -.0060, -.0060), (.026, 0, -.0065)], 3), [.0019] * 7))
            e = np.minimum(e, np.maximum(torus(p, (-.028, 0, .0005), .0068, .0022, rotm(90, 0, 0)), p[:, 0] + .027))
            d[m] = np.minimum(e, ell(p, (.029, 0, .0005), (.0080, .0044, .0108)))
        return d
    # the loose end under the pin
    TA = PP + PB @ A(-.004, -.001, -.004)
    tail = lambda P: (lambda q: leaf(q @ rotm(0, 166, 0), .060, .021, .012, .0030, .004, .004))((P - TA) @ PB)

    def mesh_(u, v, p=.0046):
        """Open weave of gauze: 0 in the holes, 1 on the threads."""
        f = lambda x: step(.62, .30, np.abs((x / p) % 1 - .5) * 2)
        return 1 - (1 - f(u)) * (1 - f(v))

    def gauze_p(c):
        d, k, h, a, c0 = turns(c.P)
        u = a * F(.225)
        w = np.array([x[1] for x in WR], F)[k]
        t = mesh_(u + .0008 * np.sin(h * 300), h + .0008 * np.sin(u * 260))
        col = GREY * 1.18 * (.72 + .30 * t)[:, None] * (.95 + .10 * fbm(c.P, 14, 3, 5))[:, None]
        col = mix(col, GREY * 1.24, step(.0035, .0015, w - np.abs(h)) * .55)                          # selvedge
        col = mix(col, col * .60, step(.80, .45, c.ao) * .55)
        col = T.grime(col, c, np.full(len(u), .07, F), hexc("#8E7E62"), 18)
        e = norm((c.P - A(.272, .070, 1.432)) * A(.6, 1, 1)) + .010 * (fbm(c.P, 38, 3, 6) - .5)           # iodine that has soaked through over the ear: yellow brown, darker rim
        io = step(.034, .020, e) * .52 + bell(e, .0335, .0028) * .30
        col = mix(col, hexc("#B5803A"), io)
        e2 = norm(c.P - PP - A(.060, .02, .012)) + .008 * (fbm(c.P, 60, 3, 9) - .5)
        col = mix(col, hexc("#A88B5C"), step(.017, .008, e2) * .32 + bell(e2, .0165, .002) * .22)
        return tinted(col, 1, rough=1.)

    def gauze_d(P):
        d, k, h, a, c0 = turns(P)
        u = a * F(.225)
        return (.0009 * mesh_(u + .0008 * np.sin(h * 300), h + .0008 * np.sin(u * 260)) + .0010 * (fbm(P, 60, 3, 4) - .5)).astype(F)

    def tail_p(c):
        q = (c.P - TA) @ PB
        t = mesh_(q[:, 0], q[:, 2])
        return tinted(mix(GREY * 1.18 * (.74 + .30 * t)[:, None], LT, np.clip(c.edge, 0, 1) * .4), 1, rough=1.)
    av.add(Part("gauze", gauze, ((-.27, -.21, 1.33), (.33, .33, 1.69)), gauze_p, 2700, gauze_d, "Head", .0040, uv=1.15, smooth=2))
    T.many(av, "bits", [(tail, tail_p), (pin, lambda c: T.metal(c, *STEEL_M, 3, .30))], ((-.20, -.29, 1.50), (.06, -.05, 1.66)), 420, "Head", .0022, cast=False, hide=False, uv=1.0)
    return av


def hat_neckflap():
    """A field cap with a piece of an old undershirt buttoned on behind against the sun. A: cap. B: neck cloth."""
    av = Cap("Hat_NeckFlap", "Enselikli Kep", (dye(KHAKI_), dye("#CFC8B6", 1.10)), follow=("EarSize", "EarOut"))
    av.hide_hair = True                                                                             # long hair, a bun or dreads would come through the cloth
    S = Seat((-3, 1, 0))
    wrap_ = lambda a: (a + math.pi) % TAU - math.pi
    PK = lambda q: (np.sqrt((q[:, 0] / .172) ** 2 + ((q[:, 1] + .120) / .196) ** 2) - 1) * F(.17)
    pz = lambda q: -.002 - .34 * np.clip(-q[:, 1] - .19, -.05, 1) - 1.45 * q[:, 0] ** 2 + .004 * np.sin(q[:, 0] * 30 + .5) * step(-.2, -.28, q[:, 1])
    TOP = lambda q: .149 + .05 * q[:, 1] - .012 * bell(np.hypot(q[:, 0] - .03, q[:, 1] + .100), 0, .055) + .006 * bell(rad(q), .165, .012)

    def crown(q):
        r, z = rad(q), q[:, 2]
        side = r - (.2130 - .135 * np.clip(z - .02, 0, .2))
        d = smax(side, z - TOP(q), .020)
        d = d - crumple(q, .0080, bell(z, .072, .036), (7, 7, 19), 14) - .0030 * vnoise(q, 14, 6)
        d = d + .0060 * bell(norm(q - A(-.120, -.140, .100)), 0, .040)
        d = smin(d, np.hypot(side + .0020, z - TOP(q) + .010) - .0050, .003)                           # the piped edge of the lid
        d = smin(d, smax(np.abs(r - .2105) - .0062, np.abs(z - .010) - .0225, .004), .003)             # band
        return smax(d, -.013 - z, .004)

    def peak(q):
        d = smax(np.maximum(np.abs(q[:, 2] - pz(q)) - .0056, q[:, 1] + .09), PK(q), .005)
        return np.maximum(d, .196 - rad(q))
    cap = S.sdf(crown)
    fits(av.short, cap)
    # the cloth: hangs from the band, from behind one ear to behind the other; (angle from the back, metres down)
    HW, ZT, ZB = 1.36, .014, -.352

    def flap_uv(q):
        return wrap_(ang(q) - math.pi), ZT - q[:, 2]

    def flap_r(b, t):
        """How far the cloth stands from the head's axis: over the band, down the back of the head, then straight down with flutes."""
        r = np.interp(t, (0, .03, .10, .20, .30, .38), (.2185, .2265, .2530, .2660, .2640, .2660)).astype(F)
        r = r - .004 * step(.45, 1.36, np.abs(b)) * step(.06, .20, t)
        k = step(.03, .30, t)
        return r + k * (.0110 * np.sin(b * 8.5 + 1.1 + .6 * np.sin(t * 9)) + .0050 * np.sin(b * 17 + 2.3)) + .0030 * np.sin(t * 38 + b * 3) * step(.02, .10, t)
    hem = lambda b: .338 + .012 * np.sin(b * 3 + .4) + .008 * np.sin(b * 7 + 2) - .055 * step(.75, 1.36, np.abs(b)) - .030 * bell(b, .52, .05)      # a tear in the lower edge

    def flap(P):
        q = S(P)
        b, t = flap_uv(q)
        free = -ell(mx(P) - EAR_AT - A(0, -.028, .010), (0, 0, 0), (.090, .082, .096))                  # the ears stay out
        o = np.maximum(np.maximum(np.abs(b) - HW - .02 * np.sin(t * 30), -t - .001), t - hem(b))
        o = smax(o, free, .012)
        return smax(np.abs(rad(q) - flap_r(b, t)) - .0052, o, .004), o
    BT = [(-1.18, .010), (-.44, .009), (.36, .010), (1.12, .009)]
    BP = [(S.at((math.sin(math.pi + b) * .2255, -math.cos(math.pi + b) * .2255, ZT - t)), S.dir((math.sin(math.pi + b), -math.cos(math.pi + b), .05))) for b, t in BT]
    knobs = [lambda P, i=i: T.sewn_button(P, BP[i][0] + BP[i][1] * F(.0035), BP[i][1], (.0125, .0110, .0135, .0115)[i]) for i in range(4)]

    def cap_p(c):
        q = S(c.P)
        r, z, a = rad(q), q[:, 2], ang(q)
        col = weft(c, 12, .15)[0]
        lid = (r < .180) & (z > .105)
        g = np.where((z > .036) & ~lid, np.abs(np.abs(wrap_(a - .10)) - 1.5) * .20, 9)
        col = seam(col, g, z, thread=THR, off=.0065)
        col = np.where(lid[:, None], mix(col, THR, stitches(r - .160, a * .16, .0105, .0012) * .75), col)
        col = mix(col, col * .5, bell(z, .0325, .0014) * (r > .19) * .8)
        for o in (.0265, -.0065):
            col = mix(col, THR, stitches(z - o, a * .21, .0105, .0012) * (r > .19) * .8)
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .45)
        col = mix(col, hexc("#C9BC9A"), bell(z + .008 * (vnoise(c.P, 16, 3) - .5), .044, .0055) * step(.35, .7, vnoise(c.P, 22, 5)) * .5 * ~lid)       # salt
        e = np.hypot((np.abs(np.abs(wrap_(a + .06)) - 1.02) - .075) * .20, z - .078)                    # punched air holes, sewn round
        o_ = tinted(stains(col, c, 21, .22, hexc("#6E5A3A")), 1, rough=.92)
        o_ = over(o_, dict(col=hexc("#D9CFB4") * (.7 + .4 * vnoise(c.P, 300, 5))[:, None], rough=.9), bell(e, .0064, .0018) * ~lid)
        o_ = over(o_, dict(col=hexc("#14100D"), rough=1.), step(.0050, .0038, e) * ~lid)
        U = np.stack([wrap_(a + 1.72) * .205, z - .068], 1).astype(F)
        pts = [(-.024, -.022), (.026, -.018), (.022, .023), (-.027, .020)]
        pd, pa = polygon(U, pts), polyline(U, pts, True)[1]
        pc = hexc("#A65A2A") * (.78 + .34 * fbm(c.P, 26, 3, 7))[:, None]
        o_ = over(o_, dict(col=pc, rough=.9), step(.0010, -.0010, pd) * ~lid)
        return over(o_, dict(col=hexc("#E3D7BC"), rough=.9), whips(pd, pa, .0125, .0015, .0060, .2) * ~lid)

    def cap_d(P):
        q = S(P)
        a, z = ang(q), q[:, 2]
        U = np.stack([wrap_(a + 1.72) * .205, z - .068], 1).astype(F)
        lid = (rad(q) < .180) & (z > .105)
        e = np.hypot((np.abs(np.abs(wrap_(a + .06)) - 1.02) - .075) * .20, z - .078)
        return .8 * twill(P) + (.0018 * step(.0012, -.0012, polygon(U, [(-.024, -.022), (.026, -.018), (.022, .023), (-.027, .020)])) - .0030 * step(.0058, .0040, e)) * ~lid

    def peak_p(c):
        q = S(c.P)
        col = weft(c, 6, .14)[0]
        al = np.arctan2(q[:, 0], -q[:, 1] - .08) * .18
        for o in (.012, .025, .038):
            col = mix(col, THR, stitches(PK(q) + o, al, .0105, .0012) * .7)
            col = mix(col, col * .74, bell(PK(q) + o, 0, .0022) * .5)
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .8 * step(.25, .7, fbm(c.P, 34, 3, 4)))
        return tinted(stains(mix(col, col * .72, (q[:, 2] < pz(q)) * .8), c, 8, .22, hexc("#6E5A3A")), 1, rough=.88)

    def flap_p(c):
        q = S(c.P)
        b, t = flap_uv(q)
        o = flap(c.P)[1]
        u = b * F(.25)
        kn = .5 + .5 * np.sin(u * F(TAU / .0062))                                                    # fine ribs of an undershirt
        col = weft(c, 31, .10, 1.10)[0] * (.90 + .12 * kn)[:, None]
        col = mix(col, col * .62, bell(o, -.0150, .0014) * .6)
        col = mix(col, THR, stitches(o + .0118, u + t, .0105, .0012) * .7)
        col = mix(col, hexc("#A88F63"), step(.10, .0, t) * step(.35, .7, fbm(c.P, 15, 3, 7)) * .30)      # sweat under the band
        col = mix(col, hexc("#8C7350"), step(.10, .0, hem(b) - t) * step(.35, .7, fbm(c.P, 20, 3, 8)) * .38)                                       # dust along the hem
        col = stains(col, c, 13, .18, hexc("#9A8258"))
        wh = whips(t - .024, u, .0210, .0020, .0085, .30)                                              # sewn on with coarse stitches between the buttons
        r = tinted(mix(col, LT, np.clip(c.edge, 0, 1) * .45), 0, 1 - wh, rough=.95)
        return over(r, dict(col=hexc("#5A4630"), rough=.9), wh)
    but_p = [lambda c, k=k: dict(col=mix(hexc(k) * (.85 + .25 * vnoise(c.P, 90, 3))[:, None], hexc(k) * 1.5, np.clip(c.edge, 0, 1) * .5), rough=.4) for k in ("#3E342C", "#C9C2B0", "#6B4A2C", "#4A5560")]
    fr = threads(lambda t: (lambda b: (S.at((math.sin(math.pi + b) * float(flap_r(np.array([b], F), np.array([hem(b)], F))[0]), -math.cos(math.pi + b) * float(flap_r(np.array([b], F), np.array([hem(b)], F))[0]), ZT - hem(b) + .002)), S.dir((0, 0, -1))))(-.95 + 1.9 * t), 22, 6, (.010, .026), .0012, .9)
    av.add(Part("cap", cap, around(.26, 1.56, 1.79), cap_p, 1300, cap_d, "Head", .0044, uv=1.05))
    av.add(Part("peak", S.sdf(peak), ((-.21, -.36, 1.49), (.21, .0, 1.66)), peak_p, 560, lambda P: .8 * twill(P) - .0009 * sum(bell(PK(S(P)) + o, 0, .0022) for o in (.012, .025, .038)), "Head", .0036, uv=1.05, cast=False))
    av.add(Part("cloth", lambda P: flap(P)[0], ((-.32, -.04, 1.20), (.32, .36, 1.66)), flap_p, 1080, lambda P: .8 * twill(P) + .0004 * np.sin(ang(S(P)) * F(.25 * TAU / .0062)), "Head", .0040, uv=1.0, hide=False))
    T.many(av, "buttons", [(k, p) for k, p in zip(knobs, but_p)] + [(fr, yarn_p("#CFC6B2", 2))], ((-.32, .02, 1.17), (.32, .36, 1.66)), 340, "Head", .0022, cast=False, hide=False, uv=1.0)
    return av


def hat_patchwork():
    """A big slouching cap sewn together from every kind of prison cloth there is. A: suit cloth. B: blanket."""
    av = Cap("Hat_Patchwork", "Kırkyama Bere", (dye(SUIT_), dye(BLANKET_)))
    S = Seat((3, 5, 0), 1.055, (0, .002, .010))
    ROWS_ = [(.030, 9, .10, .0), (.088, 8, .62, .4), (.150, 6, .20, .9)]                              # upper edge (metres along the dome), patches in the row, turn, wave
    KIND = [[0, 1, 3, 2, 0, 4, 1, 5, 2], [2, 3, 0, 5, 1, 0, 4, 3], [1, 0, 4, 2, 3, 5], [0]]             # 0 suit, 1 striped suit, 2 blanket, 3 bed sheet, 4 work blue, 5 canvas

    def shape(q):
        d = ell(q, (0, .010, .034), (.209, .217, .130))
        d = smin(d, ell(q, (.020, .074, .040), (.186, .180, .118)), .06)
        d = smax(d, -.026 - q[:, 2], .010)
        d = d - .0070 * bell(np.abs(q[:, 1] * .3 + q[:, 2] - .112 + .02 * np.sin(q[:, 0] * 20)), 0, .02) + .0060 * bell(q[:, 2] - .25 * q[:, 0], .066, .012) * bell(ang(q), 1.0, .5)
        return d - crumple(q, .0060, step(.02, .06, q[:, 2]) * step(.15, .10, q[:, 2]), (9, 9, 9), 17)

    def field(q):
        """(distance to the nearest seam, metres along it, row, patch, across, up) in the cloth's own metres."""
        a = ang(q)
        v = np.arctan2(q[:, 2] + .020, rad(q)).astype(F) * F(.200)                                    # up the dome; .314 at the top
        v = v * F(.60)
        n = len(q)
        row, d, al = np.zeros(n, int), np.full(n, 9, F), np.zeros(n, F)
        up = [z + .0045 * np.sin(a * 3 + w * 5) + .0030 * np.sin(a * 7 + w) for z, _, _, w in ROWS_]
        for i, e in enumerate(up):
            row = np.where(v > e, i + 1, row)
            x = np.abs(v - e) / F(.60)
            m = x < d
            d, al = np.where(m, x, d), np.where(m, a * rad(q), al)
        col_, u = np.zeros(n, int), np.zeros(n, F)
        for i, (_, k, t, w) in enumerate(ROWS_):
            m = row == i
            f = a / TAU * k + t + .16 * np.sin(v * 38 + i * 2 + np.floor(a / TAU * k + t) * 1.7) * .5
            j = np.floor(f)
            r = np.maximum(rad(q), .04) * TAU / k
            x = np.minimum(f - j, j + 1 - f) * r
            s = m & (x < d)
            d, al = np.where(s, x, d), np.where(s, v / F(.60), al)
            col_, u = np.where(m, j.astype(int) % k, col_), np.where(m, (f - j - .5) * r, u)
        kd = np.zeros(n, int)
        for i in range(4):
            K_ = np.array(KIND[i])
            kd = np.where(row == i, K_[col_ % len(K_)], kd)
        return d.astype(F), al.astype(F), kd, row, u.astype(F), (v / F(.60)).astype(F)

    def hat(q):
        d, al, kd, row, u, v = field(q)
        puff = .0098 * (1 - np.exp(-d / F(.013))) - .0060
        cuff = torus(q, (0, .002, -.016), .1955, .0200, None, (1., 1.12))
        core = smax(rad(q) - .2070, np.abs(q[:, 2] - .010) - .026, .008)                              # no gap between bag and cuff
        return smin(smin(shape(q) - puff, core, .008), cuff - .0014 * np.abs(np.sin(ang(q) * 24)), .006)
    f = S.sdf(hat)
    fits(av.short, f)
    is_cuff = lambda q: step(-.0010, -.0040, q[:, 2] + .0015 * np.sin(ang(q) * 5))

    def paint(c):
        q = S(c.P)
        d, al, kd, row, u, v = field(q)
        n = len(d)
        t = (row * 2.7 + kd * 1.3 + np.floor(u * 0)) % 1
        w1, w2 = vnoise(c.P, (760, 760, 130), 1) + vnoise(c.P, (170, 170, 760), 2) - 1, fbm(c.P, 18, 3, 6)
        tw = (.80 + .34 * w2 + .13 * w1).astype(F)
        g = weft(c, 7, .10)[0]
        cols = np.zeros((n, 3), F)
        A_, B_ = np.zeros(n, F), np.zeros(n, F)
        m = kd == 0
        cols[m], A_[m] = g[m], 1
        m = kd == 1
        s = step(.42, .52, np.abs(((u + .15 * v) / .034) % 1 - .5) * 2)
        cols[m] = (mix(hexc("#DDD5C2"), hexc("#34333A"), s) * tw[:, None])[m]
        m = kd == 2
        bl = GREY * (.90 + .22 * (w2 - .5) * 2 + .34 * (vnoise(c.P, 330, 6) - .5))[:, None]
        bl = mix(bl, GREY * .55, step(.0050, .0036, np.abs(np.abs(v - .10) - .012)) * .7)
        cols[m], B_[m] = bl[m], 1
        m = kd == 3
        s = sheet_stripes(u * .9 - .3 * v, .046)
        cols[m] = (mix(hexc("#D9D2C0"), hexc("#7289A4"), s) * tw[:, None])[m]
        m = kd == 4
        dn = hexc("#4A5C70") * (.80 + .34 * w2 + .22 * (vnoise(c.P @ rotm(0, 45, 0), (600, 600, 90), 4) - .5))[:, None]
        cols[m] = mix(dn, hexc("#9FB0BE"), step(.6, .85, fbm(c.P, 24, 3, 9)) * .45)[m]
        m = kd == 5
        chk = .5 * (np.abs((u / .017) % 1 - .5) > .25) + .5 * (np.abs((v / .017) % 1 - .5) > .25)
        cols[m] = (hexc("#7A7350") * (tw * (1.06 - .22 * chk))[:, None])[m]
        cols = mix(cols, cols * F(.36), step(.0036, .0008, d) * .92)
        th = np.where(row % 2 == 0, crosses(d, al, .0220, .0017, .0080), whips(d * np.sign(np.sin(al * 1.) + 1e-3), al, .0150, .0018, .0085, .35)).astype(F)
        cu = is_cuff(q)
        th = th * (1 - cu)
        cols = mix(cols, cols * 1.25 + F(.02), bell(d, .0050, .0022) * .35)                             # edges turned under
        r = tinted(stains(cols, c, 9, .18, hexc("#6E5638")), A_, B_, rough=.93)
        r = over(r, dict(col=hexc("#EBDFC4") * (.85 + .2 * vnoise(c.P, 300, 4))[:, None], rough=.9), th)
        # the cuff: a strip of blanket turned up, overcast along its edge
        cc = GREY * (.80 + .20 * (w2 - .5) * 2 + .34 * (vnoise(c.P, 330, 8) - .5))[:, None]
        cc = T.grime(cc, c, np.full(n, .08, F), hexc("#7E6C52"))
        r = over(r, tinted(cc, 0, 1, rough=.97), cu)
        e = q[:, 2] + .0035 + .0015 * np.sin(ang(q) * 5)
        return over(r, dict(col=hexc("#C9743A") * (.8 + .3 * vnoise(c.P, 300, 4))[:, None], rough=.9), whips(e + .0045, ang(q) * .205, .0165, .0020, .0070, .35))

    def det(P):
        q = S(P)
        d, al, kd, row, u, v = field(q)
        th = np.where(row % 2 == 0, crosses(d, al, .0220, .0017, .0080), whips(d * np.sign(np.sin(al * 1.) + 1e-3), al, .0150, .0018, .0085, .35)).astype(F) * (1 - is_cuff(q))
        return twill(P) - .0018 * step(.0040, .0008, d) + .0014 * th + .0007 * vnoise(P, 330, 6) * (kd == 2)
    top = snap(f, S.at((.028, .070, .190))[None], 10)[0]
    tn = grad(f, top[None], .006)[0]
    BP = snap(f, S.at((-.128, -.150, .068))[None], 10)[0]
    bn = grad(f, BP[None], .006)[0]
    BP2 = snap(f, S.at((.165, -.110, .080))[None], 10)[0]
    bn2 = grad(f, BP2[None], .006)[0]
    TB_ = basis(tn, (0, 1, 0))

    def stub(P):
        """The knot of cloth on top."""
        q = (P - top) @ TB_
        d = ell(q, (0, .006, 0), (.0175, .0150, .0170)) - .0012 * np.abs(np.sin(np.arctan2(q[:, 0], q[:, 2]) * 5))
        return np.minimum(d, tails(P)[0])

    def tails(P):
        """Five strips of cloth, tied in the middle, that fall over: (distance, which one)."""
        q = (P - top) @ TB_
        best, k = np.full(len(P), 9, F), np.zeros(len(P), int)
        for i, (t, L, w) in enumerate(((20, .056, .0165), (95, .050, .0150), (165, .060, .0170), (238, .048, .0160), (305, .054, .0145))):
            p = q @ rotm(0, t, 0)
            s = np.clip(p[:, 2] / F(L), 0, 1)
            y = p[:, 1] - (.0120 + .034 * s - .054 * s * s) - .0030 * np.cos(p[:, 0] / F(w) * 1.6)
            e = smax(np.abs(y) * F(.80) - .0030, np.maximum(np.abs(p[:, 0]) - w * (.55 + .45 * step(0, .4, s)) - .0010 * np.sin(p[:, 2] * 300), np.maximum(-p[:, 2], p[:, 2] - L - .30 * p[:, 0])), .002)
            m = e < best
            best, k = np.where(m, e, best), np.where(m, i, k)
        return best, k

    def stub_p(c):
        q = (c.P - top) @ TB_
        d, k = tails(c.P)
        cols = np.stack([hexc(x) for x in ("#B65A22", "#DDD5C2", "#5B6E84", "#7E8181", "#A9A083")])[k]
        s = step(.42, .52, np.abs((norm(q) / .017) % 1 - .5) * 2) * (k == 1)
        cols = mix(cols, hexc("#34333A"), s)
        knot_ = step(.0195, .0165, norm(q - A(0, .006, 0)))
        cols = mix(cols, hexc("#C9BFA8"), knot_)
        return dict(col=mix(cols * (.76 + .36 * vnoise(c.P, 60, 3))[:, None], LT, np.clip(c.edge, 0, 1) * .45), rough=.92)
    av.add(Part("hat", f, around(.29, 1.54, 1.86, .03), paint, 2700, det, "Head", .0044, uv=1.15))
    T.many(av, "bits", [(stub, stub_p), (lambda P: T.sewn_button(P, BP + bn * F(.003), bn, .0150), plain(hexc("#C9C2AE"), rough=.4)), (lambda P: T.sewn_button(P, BP2 + bn2 * F(.003), bn2, .0125), plain(hexc("#3E342C"), rough=.4))], around(.30, 1.56, 1.92, .03), 560, "Head", .0026, cast=False, hide=False, uv=1.1)
    return av


def hat_cardvisor():
    """A visor cut out of a cardboard box, taped, tied behind with string; the top of the head stays free. A: cardboard. B: tape."""
    av = Cap("Hat_CardVisor", "Karton Siperlik", (dye("#B58E5F", 1.04), dye("#8C8E8A")))
    av.notes = dict(under_hat=.90)
    S = Seat((-6, 0, 4))
    LIFT, TH = .0222, .0034                                                                         # outside of the strip over the bare head, half its thickness
    EDGE = lambda a: 1.62 + .05 * np.sin(a * 0)

    def strip_o(q):
        """Outline of the strip round the forehead: (signed distance, metres round, height)."""
        a, z = ang(q), q[:, 2]
        u = a * F(.212)
        top = .030 + .006 * np.cos(a * 1.6) - .010 * step(1.05, 1.62, np.abs(a)) + .0016 * np.sin(a * 13)
        low = -.021 + .009 * step(1.0, 1.62, np.abs(a))
        return np.maximum(np.maximum(z - top, low - z), np.abs(u) - .338).astype(F), u, z

    def strip(P):
        q = S(P)
        o, u, z = strip_o(q)
        d = np.abs(base.skull(P) - F(LIFT - TH)) - F(TH)
        d = d + .0016 * bell(np.abs((u + .010) % .118 - .059), 0, .0020)                                # cardboard does not bend round: it breaks every few centimetres
        return smax(d, o, .0015)
    PX = lambda q: q[:, 0] * math.cos(.07) + q[:, 1] * math.sin(.07)
    def rim_(q):
        """Outline of the brim, cut with a blunt knife: straight bits and corners."""
        x, y = q[:, 0], q[:, 1]
        pts = [(-.214, -.062), (-.222, -.140), (-.198, -.214), (-.146, -.282), (-.074, -.322), (.012, -.334), (.088, -.316), (.130, -.300), (.140, -.270), (.196, -.206), (.218, -.130), (.212, -.062)]
        return polygon(np.stack([x, y], 1), pts).astype(F)
    grip = lambda q: (lambda U: np.hypot(np.maximum(np.abs(U[:, 0]) - .0215, 0), U[:, 1]) - .0125)(turned(q[:, :2] - A(-.082, -.236), -19)).astype(F)     # the hole one's hand goes in when carrying the box
    fold = lambda q: np.abs(q[:, 0] + .018 + .06 * (q[:, 1] + .2))

    def b_z(q):
        """Height of the brim: flat along the strip, then down, steeper towards the sides; creased in the middle, one corner bent up."""
        far = np.clip(rad(q) - .2160, 0, 1)
        z = -.012 - far * (.20 + .62 * np.sin(np.clip(ang(q), -1.6, 1.6)) ** 2) - .06 * np.clip(.05 - fold(q), 0, 1) * step(.0, .05, far) * -1
        return z + .66 * np.clip(-q[:, 0] - .098 + (-q[:, 1] - .235) * .75, 0, 1)

    def brim(P):
        q = S(P)
        d = smax(np.abs(q[:, 2] - b_z(q)) * F(.90) - F(TH + .0002), np.maximum(rim_(q), -grip(q)), .0014)
        return np.maximum(d, -(base.skull(P) - F(LIFT - .0075)))
    sheet_ = lambda P: np.minimum(brim(P), strip(P))
    fits(av.short, lambda P: smax(base.skull(P) - F(LIFT), np.abs(S(P)[:, 2]) - .02, .002))
    HO = [snap(lambda P: base.skull(P) - F(LIFT), S.at((s * .2075, .012, .012))[None], 8)[0] for s in (1, -1)]
    BK_ = snap(lambda P: base.skull(P) - F(.0215), S.at((0, .235, -.012))[None], 8)[0]

    def lace_path():
        pts = []
        for a in np.linspace(math.radians(94), math.radians(266), 13):
            z = .010 - .022 * math.sin((a - math.radians(94)) / math.radians(172) * math.pi) + .004 * math.sin(a * 5)
            pts.append(snap(lambda P: base.skull(P) - F(.0210), S.at((math.sin(a) * .22, -math.cos(a) * .22, z))[None], 8)[0])
        return np.array(pts, F)
    LC = curve([tuple(p) for p in np.concatenate([[HO[0] + S.dir((.3, .2, 0)) * F(.004)], lace_path(), [HO[1] + S.dir((-.3, .2, 0)) * F(.004)]])], 3).astype(F)
    KB = basis(S.dir((0, 1, .02)))

    def lace(P):
        d = T.cord(P, LC, .0040, .0115, 2)
        q = (P - BK_) @ KB
        m = norm(q) < .13
        if m.any():
            p = q[m]
            e = ell(p, (0, .004, 0), (.0100, .0085, .0088))
            for s, k in ((1, 1.), (-1, .86)):
                c1 = curve([(0, .004, 0), (s * .028 * k, .012, .014), (s * .052 * k, .012, .004), (s * .032 * k, .010, -.008), (0, .004, 0)], 4)
                c2 = curve([(0, .004, 0), (s * .012, .012, -.022), (s * .024 * k, .010, -.050), (s * .018, .013, -.078 * k)], 4)
                e = np.minimum(e, np.minimum(chain(p, c1, [.0036] * len(c1)), chain(p, c2, [.0036] * len(c2))))
            d[m] = np.minimum(d[m], e)
        return d
    # strips of tape: over the joint in front and round the cracked side of the strip
    TAPE = [((.004, -.196), 81, .060, .0205), ((.104, -.176), 61, .052, .0200)]

    def tape_top(q):
        """< 0 on the tape that runs from the strip down on to the brim: (distance, along, across)."""
        d, u, v = np.full(len(q), 9, F), np.zeros(len(q), F), np.zeros(len(q), F)
        y = np.where(rad(q) > .2190, q[:, 1], -.2100 + np.clip(q[:, 2] + .013, 0, .1))                    # unrolled over the corner
        for (x0, y0), deg, hl, hw in TAPE:
            U = turned(np.stack([q[:, 0] - x0, y - y0 - .012], 1), deg - 90)
            e = np.maximum(np.abs(U[:, 0]) - hw, np.abs(U[:, 1]) - hl - .0022 * np.abs(((U[:, 0] / .0060) % 1) - .5) * 2)
            m = e < d
            d, u, v = np.where(m, e, d), np.where(m, U[:, 1], u), np.where(m, U[:, 0], v)
        return np.where(q[:, 1] < -.10, d, 9).astype(F), u, v

    def tape_side(q):
        U = turned(np.stack([ang(q) * F(.212) - .205, q[:, 2] - .004], 1), 6)
        return np.maximum(np.abs(U[:, 0]) - .0185, np.abs(U[:, 1]) - .040 - .0020 * np.abs(((U[:, 0] / .0060) % 1) - .5) * 2).astype(F), U[:, 1], U[:, 0]

    def flutes(q, br):
        """Cardboard's waves: faint ridges, 7 mm apart, all one way."""
        w = np.where(br, q[:, 0] * .98 + q[:, 1] * .20, ang(q) * F(.212))
        return (.5 + .5 * np.cos(w * F(TAU / .0070))).astype(F)

    def card_p(c):
        q, P = S(c.P), c.P
        br = brim(P) < strip(P)
        o = np.where(br, np.maximum(rim_(q), -grip(q)), strip_o(q)[0])
        fl = flutes(q, br)
        col = GREY * 1.04 * (.90 + .10 * fl + .20 * (fbm(P, 12, 3, 4) - .5) + .10 * (vnoise(P, (420, 420, 60), 3) - .5))[:, None]
        fib = step(.80, .95, vnoise(P @ rotm(0, 0, 20), (320, 40, 60), 6)) * .25
        col = mix(col, GREY * .72, fib)
        # the cut edge: two papers and the wave between them
        x = np.where(br, (q[:, 2] - b_z(q)) / TH, (base.skull(P) - F(LIFT - TH)) / TH)
        w = np.where(br, np.arctan2(q[:, 0], -q[:, 1] - .05) * .23, ang(q) * .212)
        wave = step(.38, .10, np.abs(x - .55 * np.sin(w * TAU / .0082)))
        ed = step(-.0022, -.0012, o)
        col = mix(col, GREY * mix(F(.26), F(.98), np.maximum(wave, step(.60, .80, np.abs(x))))[:, None], ed)
        cr = np.where(br, fold(q), np.abs((strip_o(q)[1] + .010) % .118 - .059))
        col = mix(col, LT, bell(cr, 0, .0030) * .38)
        col = mix(col, GREY * .55, bell(cr, .0040, .0018) * .35)
        col = mix(col, LT, np.clip(c.edge, 0, 1) * .35 * (1 - ed))
        wet = fbm(P, 9, 3, 15) + .10 * step(-.10, .0, o)
        col = mix(col, hexc("#6A4E30"), step(.56, .72, wet) * .26 + bell(wet, .56, .010) * .28)          # it has been rained on
        sw = step(.018, .0, np.abs(strip_o(q)[2] - .012 - .010 * vnoise(P, 14, 3))) * ~br * step(.35, .7, fbm(P, 14, 3, 6)) * .28
        r = tinted(mix(col, hexc("#6A4E30"), sw), 1, rough=.92)
        for h0 in HO:                                                                              # holes, torn a little
            e = norm(P - h0)
            r = over(r, dict(col=hexc("#1A130C"), rough=1.), step(.0072, .0056, e))
            r = over(r, tinted(LT[None].repeat(len(P), 0), 1, rough=1.), bell(e, .0088, .0020) * .6)
        for fn, glos in ((tape_top, .30), (tape_side, .34)):
            d, u, v = fn(q)
            up = (c.up > -.2) if fn is tape_top else (~br & (x > 0))
            d = np.where(up, d, 9)
            tp = GREY * (.96 + .10 * np.sin(v * 1500) * np.sin(u * 1500) + .22 * (vnoise(P, 45, 5) - .5))[:, None]
            cre = step(.70, .95, vnoise(P @ rotm(10, 0, 30), (200, 22, 60), 9))
            tp = mix(mix(tp, LT, cre * .5), hexc("#5E5648"), bell(d, -.0010, .0026) * .6)
            r = over(r, dict(col=GREY * .4, rough=.9), bell(d, .0012, .0016) * .45)
            r = over(r, tinted(tp, 0, 1, rough=glos + .2 * cre), step(.0006, -.0006, d))
        return r

    def card_d(P):
        q = S(P)
        br = brim(P) < strip(P)
        d = np.minimum(np.where(br | (rad(q) > .205), tape_top(q)[0], 9), np.where(br, 9, tape_side(q)[0]))
        on = step(.0010, -.0010, d)
        o = np.where(br, np.maximum(rim_(q), -grip(q)), strip_o(q)[0])
        return (.0006 * flutes(q, br) * (1 - .75 * on) + .0012 * on + .0008 * crumple(P, 1., on, (60, 60, 30), 3) - .0016 * bell(np.where(br, fold(q), np.abs((strip_o(q)[1] + .010) % .118 - .059)), 0, .0022)
                + .0007 * (fbm(P, 40, 3, 4) - .5) - .0010 * step(-.0024, -.0012, o)).astype(F)
    str_p = lambda c: dict(col=mix(hexc("#C2AE88"), hexc("#7A6444"), step(.65, .25, c.ao) * .6) * (.76 + .40 * vnoise(c.P, 420, 5))[:, None], rough=.92)
    av.add(Part("card", sheet_, ((-.27, -.34, 1.47), (.27, .16, 1.70)), card_p, 2150, card_d, "Head", .0034, uv=1.25, shade=.6, smooth=1, hide=False))
    T.many(av, "string", [(lace, str_p)], ((-.26, .02, 1.47), (.26, .34, 1.68)), 850, "Head", .0024, cast=False, hide=False, uv=.8)
    return av


ITEMS = dict(Hat_KnitCap=hat_knitcap, Hat_WorkCap=hat_workcap, Hat_SheetRag=hat_sheetrag, Hat_MessBowl=hat_messbowl, Hat_FieldStraw=hat_fieldstraw, Hat_QuiltFlaps=hat_quiltflaps, Hat_TowelWrap=hat_towelwrap,
             Hat_HeadBandage=hat_headbandage, Hat_NeckFlap=hat_neckflap, Hat_Patchwork=hat_patchwork, Hat_CardVisor=hat_cardvisor)

if __name__ == "__main__":
    run(ITEMS)
