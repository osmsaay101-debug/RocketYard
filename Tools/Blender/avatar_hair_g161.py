"""
G-161: brows, hair, beards and moustaches. Kit and rules: avatar_kit_g161.py (read its head first). Everything is tinted: TintA = hair colour, all parts equally bright.
  blender -b --factory-startup -P Tools/Blender/avatar_hair_g161.py -- <names, Brows_ (a whole group) or all> [clay] [paint] [tex=512]

How a haircut is made: roots() spreads points over the scalp, comb() lets a lock grow from each one along a flow field over a mass (the skull or a bigger volume),
Mane (build_guards_g54.py) turns them into volumes that know their own direction. hairline() cuts the thin layer under them.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_kit_g161 import *  # noqa: E402,F403
from build_guards_g54 import Mane, scalp, tash  # noqa: E402
from build_traders_b_g50 import cells  # noqa: E402
from character_kit_g50 import _RND  # noqa: E402

WARM = A(1.0, .985, .962)                                                                          # hair is a hair warmer than grey
BROWN = "#5B3A25"
AX = A(0, .04, 1.46)                                                                               # the middle of the head
RU = .235                                                                                          # metres round the head per radian


# ================================================================================================ paint
def shade(c, s, tone=.5, tip=0., deep=0., rough=.62):
    """Tinted hair. s: strands 0..1, tone: the lock's own 0..1, tip: 0..1 toward the light ends, deep: 0..1 in the grooves."""
    g = (.44 + .16 * tone + .30 * s + .12 * tip * (.4 + .6 * s)) * (1 - .50 * deep) + .10 * np.clip(c.edge, -.5, 1)
    n = len(c.P)
    g = np.broadcast_to(np.clip(g, .16, 1), (n,)).astype(F)
    return tinted(g[:, None] * WARM, 1., rough=np.clip(rough + .10 - .16 * s, .3, 1))


def shorn(c, dens, seed=3, ch=0):
    """Shaved skin with stubble of density 0..1 in it: the skin keeps the player's skin colour (skin mask), the stubble the hair's.
    The masks are smooth and add up to 1; the single hairs are only in the colour (the mask texture has half the size)."""
    P = c.P
    n = .55 * vnoise(P, 430, seed) + .45 * vnoise(P, 610, seed + 1)
    d = np.clip(dens + .8 * dens * (1 - dens) * (vnoise(P, 40, seed + 2) - .5), 0, 1).astype(F)
    sk = T.skin(c, SK, 7, 0 * P[:, 0])
    c.skin = c.skin * (1 - d)
    mid = 4 * d * (1 - d)
    col = mix(sk, F(.54) * WARM, d) * ((1 - .12 * mid) * (1 - .42 * np.minimum(mid + .15 * d, 1) * step(.46, .60, n)) * (1 + .30 * d * (vnoise(P, (260, 260, 90), seed + 3) - .5)))[:, None]
    return dict(col=col, rough=mix(F(.55), F(.8), d), metal=0., M=np.stack([d * (ch == 0), d * (ch == 1), 0 * d], 1).astype(F))


def fade(c, a, b, on):
    """Two paints in one: b where on is 1."""
    f = lambda v: np.broadcast_to(np.asarray(v, F), (len(on),))
    return dict(col=mix(a["col"], b["col"], on), rough=mix(f(a["rough"]), f(b["rough"]), on), metal=0., M=mix(np.broadcast_to(a["M"], (len(on), 3)), np.broadcast_to(b["M"], (len(on), 3)), on))


class Tress(Mane):
    """Mane, several times faster: looks only close to each lock, and remembers nothing twice. pad: how far around a lock its distance is known."""
    def __init__(self, items, flat=1.5, hairs=330, seed=1, melt=.0022, steps=2, pad=.013, rope=False):
        self.flat, self.hairs, self.seed, self.melt, self.it, self.pad = F(flat), hairs, seed, melt, [], F(pad)
        for pts, r, out in items:
            C = curve(pts, steps)
            g = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(C, axis=0) ** 2).sum(1)))]).astype(F)
            t = g / g[-1]
            rad = (r * ((1 - .38 * t ** 3) if rope else (np.minimum(1, .55 + 1.6 * t) * (1 - t ** 1.9) * .95 + .05))).astype(F)
            ba = C[1:] - C[:-1]
            tn = ba / norm(ba)[:, None]
            u = np.array(out, F).reshape(-1, 3)                                                      # outward: one direction, or one per point
            u = np.stack([np.interp((t[1:] + t[:-1]) / 2, np.linspace(0, 1, len(u)), u[:, a]) for a in range(3)], 1).astype(F)
            o = u - (tn * u).sum(1)[:, None] * tn
            o = o / norm(o)[:, None]
            self.it.append((C[:-1].astype(F), ba.astype(F), o.astype(F), np.cross(tn, o).astype(F), rad, g, C.min(0) - r, C.max(0) + r))
        self.lo, self.hi = np.array([i[6] for i in self.it], F) - self.pad, np.array([i[7] for i in self.it], F) + self.pad

    def near(self, P):
        n = len(P)
        d, best = np.full(n, 9, F), np.full(n, 9, F)
        k, t, al, w = np.full(n, -1, np.int32), np.zeros(n, F), np.zeros(n, F), np.zeros(n, F)
        if not n:
            return d, k, t, al, w
        o_ = np.argsort(P[:, 2])                                                                    # sorted by height, so each lock looks at a slice only
        S, z = P[o_], P[o_, 2]
        i0, i1 = np.searchsorted(z, self.lo[:, 2]), np.searchsorted(z, self.hi[:, 2])
        for i, (C, ba, o, e, rad, g, _, _) in enumerate(self.it):
            if i0[i] >= i1[i]:
                continue
            q = S[i0[i]:i1[i]]
            m = np.where((q[:, 0] > self.lo[i, 0]) & (q[:, 0] < self.hi[i, 0]) & (q[:, 1] > self.lo[i, 1]) & (q[:, 1] < self.hi[i, 1]))[0]
            if not len(m):
                continue
            q = q[m][:, None] - C[None]
            m = m + i0[i]
            h = np.clip(np.einsum("ijk,jk->ij", q, ba) / (ba * ba).sum(1), 0, 1)
            v = q - h[..., None] * ba
            b = np.einsum("ijk,jk->ij", v, o)
            r = rad[:-1] + h * (rad[1:] - rad[:-1])
            x = np.sqrt(np.einsum("ijk,ijk->ij", v, v) + (self.flat ** 2 - 1) * b * b) - r
            j = x.argmin(1)
            c = np.arange(len(m))
            x = x[c, j]
            d[m] = smin(d[m], x, self.melt)
            u = x < best[m]
            mu, c, j = m[u], c[u], j[u]
            best[mu], k[mu], w[mu] = x[u], i, np.einsum("ij,ij->i", v[c, j], e[j]) / r[c, j]
            al[mu] = g[j] + h[c, j] * (g[j + 1] - g[j])
            t[mu] = al[mu] / g[-1]
        back = np.empty(n, np.int64)
        back[o_] = np.arange(n)
        return d[back], k[back], t[back], al[back], w[back]

    def comb(self, P):
        """(distance, lock, 0..1 along it, strands 0..1, 0..1 across it)"""
        d, k, t, al, w = self.near(P)
        ph, x = (k * 2.399).astype(F), np.clip(w, -1.4, 1.4)
        wob = vnoise(np.stack([al * 34, ph * 5, x * .6], 1).astype(F), 1., self.seed) - .5
        s = .50 * (.5 + .5 * np.sin(x * 5.5 + ph + 1.6 * wob)) + .34 * (.5 + .5 * np.sin(x * 12.5 + ph * 1.7 + 2.4 * wob)) + .16 * (.5 + .5 * np.sin(x * 23 + ph * 2.3 + 3 * wob))
        return d, k, t, s.astype(F), np.abs(x)

    def relief(self, P):
        d, _, t, s, _ = self.comb(P)
        return .0017 * s * step(1.0, .8, t) * (d < 1)

    def tones(self, k):
        return _RND[(k * 7919 + self.seed * 31) & 0xffff]


def mane_paint(M, rough=.62):
    def f(c):
        d, k, t, s, x = M.comb(c.P)
        bare = step(.0015, .0045, d)                                                                # the layer under the locks: fine short hair, a little darker
        s = mix(s, vnoise(c.P, (330, 330, 48), 7), bare)
        return shade(c, s, mix(M.tones(k), F(.45), bare), step(.35, 1., t) * (1 - bare), np.maximum(step(.60, 1.10, x) * (1 - bare), .52 * bare), rough)
    return f


# ================================================================================================ growing locks
def unroll(P):
    """(round the head from the nose, height) in metres; both sides alike."""
    return np.stack([np.arctan2(X(P), -(P[:, 1] - AX[1])) * F(RU), P[:, 2]], 1)


def hairline(pts, wob=.006, seed=2):
    """Signed distance (< 0: hair) to a line round the head: (degrees from the nose, height) down to the nape; hair grows above it."""
    pg = [(math.radians(a) * RU, z) for a, z in pts]
    pg = [(-.3, pts[0][1])] + pg + [(1.2, pts[-1][1]), (1.2, 2.4), (-.3, 2.4)]

    def f(P):
        n = wob * (vnoise(P, (60, 60, 40), seed) - .5) + .4 * wob * (vnoise(P, (170, 170, 70), seed + 1) - .5) if wob else 0
        d = polygon(unroll(P), pg)
        return np.where(P[:, 2] > 1.66, -.05, d + n).astype(F)
    return f


# forehead, temple, sideburn, round the ear, nape
LINE = [(0, 1.598), (12, 1.602), (24, 1.607), (35, 1.601), (46, 1.583), (57, 1.553), (67, 1.515), (74, 1.470), (77, 1.424), (92, 1.420), (95, 1.462), (106, 1.470), (114, 1.440), (120, 1.372), (130, 1.330), (145, 1.312), (180, 1.306)]


def roots(on, region, gap, seed=1, n=9000, low=-.75):
    """Points on a volume where region(P) < 0, at least gap apart."""
    r = np.random.default_rng(seed)
    v = r.normal(size=(n, 3)).astype(F)
    v = v / norm(v)[:, None]
    v = v[v[:, 2] > low]
    t = np.full(len(v), .45, F)
    for _ in range(40):
        t = t - np.clip(on(AX + v * t[:, None]), -.03, .03)
    Q = (AX + v * t[:, None]).astype(F)
    Q = Q[region(Q) < 0]
    out = []
    for q in Q:
        if not out or norm(np.array(out, F) - q).min() > gap:
            out.append(q)
    return np.array(out, F)


def seat(on, Q, it=3):
    for _ in range(it):
        Q = Q - on(Q)[:, None] * grad(on, Q, .004)
    return Q


def comb(on, R, flow, L, r, lift=lambda t: 0 * t, seed=1, n=6, vary=.18, wave=0., tuck=0., over=.16):
    """Locks from the roots R along flow(P, t) (any vectors; they are laid flat on the volume). L, r, lift(t): numbers or functions of the roots.
    tuck: how deep the root starts inside the mass, over: how far along it comes out. -> items for Mane"""
    rnd = np.random.default_rng(seed)
    m = len(R)
    f = lambda v: np.broadcast_to(np.asarray(v(R) if callable(v) else v, F), (m,))
    L, r = f(L) * (1 + vary * (rnd.random(m) * 2 - 1)).astype(F), f(r) * (1 + vary * (rnd.random(m) * 2 - 1)).astype(F)
    up, ph = rnd.random(m).astype(F), (rnd.random(m) * TAU).astype(F)
    Q, pts, nr = seat(on, R.copy()), [], []
    for i in range(n + 1):
        t = i / n
        N, C = grad(on, Q, .004), Q - AX                                                            # base.skull's own direction is unreliable on the crown: the way from the middle helps there
        C = C / norm(C)[:, None]
        N = N + C * (2 * step(1.66, 1.73, Q[:, 2]))[:, None]
        N = N / norm(N)[:, None]
        h = lift(np.full(m, t, F)) * (.55 + .9 * up)
        pts.append(Q + N * h[:, None] - C * F(tuck * max(0, 1 - t / over)))
        nr.append(N)
        d = flow(Q, t)
        d = d - (d * N).sum(1)[:, None] * N
        d = d / (norm(d)[:, None] + F(1e-6))
        if wave:
            d = d + np.cross(N, d) * (wave * np.sin(ph + TAU * 1.1 * t))[:, None]
        Q = seat(on, Q + d * (L / n)[:, None], 2)
    pts, nr = np.array(pts), np.array(nr)
    return [([tuple(map(float, p)) for p in pts[:, j]], float(r[j]), nr[:, j]) for j in range(m)]


def reach(on, R, flow, floor, most=.75, ds=.012):
    """How long each lock may grow before it passes the height floor(P)."""
    Q, L, on_ = seat(on, R.copy()), np.zeros(len(R), F), np.ones(len(R), bool)
    for i in range(int(most / ds)):
        N = grad(on, Q, .004)
        d = flow(Q, .5)
        d = d - (d * N).sum(1)[:, None] * N
        Q = seat(on, Q + d / (norm(d)[:, None] + F(1e-6)) * F(ds), 1)
        on_ &= Q[:, 2] > floor(Q)
        L += ds * on_
    return np.maximum(L, .03)


def haircut(name, title, colour, M, cap, tris=3400, vox=.0038, box_=None, cut=None, paint=None, rel=None, tex=1024, **kw):
    """A Hair_ part: the locks M over the thin layer `cap`, cut by cut(P) < 0."""
    av = Avatar("Hair_" + name, tex)
    av.title, av.colours = title, (colour,) if isinstance(colour, str) else colour

    def sdf(P):
        d = np.minimum(M.sdf(P), cap(P))
        if cut:
            d = smax(d, cut(P), .004)
        return smax(d, -base.skull(P) - F(.007), .002)                                              # hollow: the skull fills it
    if box_ is None:
        lo, hi = np.min([i[6] for i in M.it], 0) - .02, np.max([i[7] for i in M.it], 0) + .02
        box_ = (tuple(np.minimum(lo, (-.26, -.20, 1.29))), tuple(np.maximum(hi, (.26, .30, 1.77))))
    av.add(Part("hair", sdf, box_, paint or mane_paint(M), tris, rel or M.relief, "Head", vox, uv=1., shade=.75, **kw))
    return av


def lined(av, line, tris=400, h=.0045):
    """A thin layer of hair on the scalp inside a big haircut. Nobody sees it until a hat presses the hair flat: then the big triangles outside cut into the round
    head, and without it an open hat (the visor) would show bare skin."""
    sdf = lambda P: smax(smax(base.skull(P) - F(h), -base.skull(P) - F(.024), .001), np.maximum(line(P) + .016, -.010 - base.hat(P)[:, 2]), .003)
    paint = lambda c: shade(c, vnoise(c.P, (330, 330, 48), 7), .45, 0., .52, .75)
    av.add(Part("lining", sdf, ((-.26, -.21, 1.54), (.26, .30, 1.77)), paint, tris, None, "Head", .0055, uv=.35, shade=.3, cast=False, hide=False))
    return av


def under(line, thick=.0075, k=.006):
    return lambda P: smax(base.skull(P) - F(thick), line(P), k)


def skull_d(P, e=.002):
    """Metres to the scalp and the way out. base.skull grows up to 2x too fast near the crown, so it is divided by its own slope."""
    g = np.stack([base.skull(P + d) - base.skull(P - d) for d in np.eye(3, dtype=F) * F(e)], 1) / F(2 * e)
    m = norm(g)
    return base.skull(P) / np.maximum(m, F(.7)), g / (m[:, None] + F(1e-6))


def w_pressed(P):
    """UnderHat for all hair: over the hat's plane every lock ends within 1 cm of the scalp, just under it within 1.4 cm; lower down only what stands far out is pressed in."""
    z, h = base.hat(P)[:, 2], skull_d(P)[0]
    pos = np.maximum(h, 0)
    top = np.minimum(h, .0050 + .0055 * (1 - np.exp(-pos / F(.05))))
    rim = np.minimum(h, .0015 + .0120 * (1 - np.exp(-pos / F(.03))))
    low = np.minimum(h, .014 + .5 * np.maximum(h - .014, 0))
    go = mix(mix(mix(h, low, step(-.120, -.060, z)), rim, step(-.060, -.030, z)), top, step(-.012, .004, z))
    on, Q = h > go + F(1e-4), P.copy()
    for _ in range(26):
        d, n = skull_d(Q[on])
        Q[on] = Q[on] - np.clip(d - go[on], -.02, .02)[:, None] * n * F(.8)
    return (Q - P).astype(F)


WARPS["UnderHat"] = (w_pressed, ("Hair",))                                                          # this file builds all the hair


# ================================================================================================ brows
def brows(name, title, pts, thick=.0245, rise=.12, width=.0160, colour=BROWN, tris=1000, seed=3, k=.012, rnd_=.0060, deep=.0036, locks_=None):
    """pts: outline of his left brow seen from the front (x, z), from the nose outward; one that reaches x < 0 joins the other. rise: slope of the hairs."""
    av = Avatar("Brows_" + name)
    av.title, av.colours = title, (colour,)
    uv = lambda P: (P[:, 2] - rise * X(P), X(P))

    def low(P):
        u, v = uv(P)
        lk = locks(u, v, width, seed)
        reg = polygon(np.stack([X(P), P[:, 2]], 1), pts) - F(rnd_) - .0014 * lk
        return smax(np.maximum(smax(base.skull(P) - F(thick) - F(deep) * (lk - .3), reg, k), P[:, 1] + .03), -.014 - base.skull(P), .002)
    M = Tress(locks_, 1.35, 330, seed) if locks_ else None

    def rel(P):
        s = .0020 * strands(*uv(P), 6, 200, .07)
        return np.where(M.sdf(P) < low(P) + .0008, M.relief(P), s) if M else s

    def paint(c):
        u, v = uv(c.P)
        a = shade(c, np.clip(c.h / .0019, 0, 1), vnoise(np.stack([u / width, v * 0, v * 0], 1), 1., seed), step(.10, .16, v), step(.45, .05, locks(u, v, width, seed)))
        if M:
            b, on = mane_paint(M)(c), (M.sdf(c.P) < low(c.P) + .0008)
            a = dict(a, col=np.where(on[:, None], b["col"], a["col"]), rough=np.where(on, b["rough"], a["rough"]).astype(F))
        a["col"] = a["col"] * F(.93 if M else .80)                                                  # as bright as the hair and the beard
        return a
    sdf = (lambda P: np.minimum(M.sdf(P), low(P))) if M else low
    Z = [p[1] for p in pts]
    av.add(Part("brows", sdf, ((-.215, -.26, min(Z) - .035), (.215, -.02, max(Z) + .045)), paint, tris, rel, "Head", .0028, uv=1., shade=.45, cast=False))
    return av


def outline(C):
    """Outline of a brow from its middle line (x, z, half height)."""
    C = curve(C, 5)
    return [(float(x), float(z - h)) for x, z, h in C] + [(float(x), float(z + h)) for x, z, h in C[::-1]]


def bushy():
    """Big wild brows (guard 2): separate locks combed up and outward."""
    C, rnd, out = curve([(.032, 1.522, .0155), (.070, 1.533, .0200), (.115, 1.536, .0200), (.160, 1.520, .0135)], 6), random.Random(5), []
    ln = np.linspace(0, 1, len(C))
    for sd in (1, -1):
        for i in range(15):
            s0 = .88 * i / 14 + rnd.uniform(-.03, .03)
            a0, a1 = max(0, s0 - .06), s0 + rnd.uniform(.26, .40)
            v0, v1 = rnd.uniform(-.8, .05), rnd.uniform(.5, 1.5) if i % 3 else rnd.uniform(-.6, .2)
            q = []
            for p in np.linspace(0, 1, 5):
                x, z, h = [float(np.interp(a0 + (a1 - a0) * p, ln, C[:, j])) for j in range(3)]
                x, z = x + max(0, a0 + (a1 - a0) * p - 1) * .10, z + h * (v0 + (v1 - v0) * p)
                y = float(front(base.skull, x, z)[0][1])
                q.append((sd * x, y - (.018 + .009 * math.sin(math.pi * p) + .008 * p * (i % 2)), z))
            out.append((q, max(.006, .66 * float(np.interp(s0 + .1, ln, C[:, 2]))) * rnd.uniform(.85, 1.15), (sd * .3, -1, .25)))
    return brows("Bushy", "Gür Kaş", outline([(.034, 1.521, .0110), (.075, 1.532, .0140), (.115, 1.533, .0130), (.150, 1.521, .0060)]), .0240, .25, locks_=out, tris=1026, seed=5)


# ================================================================================================ hair
down = lambda P: np.stack([0 * P[:, 0], 0 * P[:, 0], np.full(len(P), -1, F)], 1)
away = lambda P, c: P - A(*c)                                                                       # from a point, e.g. the crown
CROWN = (0, .125, 1.76)


def cropped():
    """Zargana's close-cropped hair: from the crown forward and down, combed flat."""
    ln = hairline(LINE)
    flow = lambda P, t: away(P, CROWN) * A(1, 1, .8) + F(.05) * down(P) * step(.10, .2, X(P))[:, None]
    R = roots(base.skull, lambda P: ln(P) + .012, .0205, 4)
    M = Tress(comb(base.skull, R, flow, .078, .0150, lambda t: .0010 + .0030 * t, 2, vary=.15), 1.9, 330, 3, .0016)
    return haircut("Cropped", "Kısa Kesim", BROWN, M, under(ln), 3000, cut=ln)


def slick():
    """Combed back, wet (the mafia trader)."""
    ln = hairline([(0, 1.612), (12, 1.616), (24, 1.628), (35, 1.628), (46, 1.604), (57, 1.564), (67, 1.522), (74, 1.476), (77, 1.440), (92, 1.434), (95, 1.462), (106, 1.470), (114, 1.440), (120, 1.372), (130, 1.326), (145, 1.300), (180, 1.280)], .008)
    env = lambda P: smin(base.skull(P), ell(P, (0, .20, 1.33), (.13, .055, .055)), .06) - F(.004)

    def flow(P, t):
        s = step(1.62, 1.48, P[:, 2])                                                               # over the top straight back, at the sides back and down, together in the neck
        return np.stack([-P[:, 0] * (.2 + 2.2 * step(.10, .25, P[:, 1]) * s), np.full(len(P), 1, F), -.10 - .55 * s - 1.4 * step(.12, .26, P[:, 1])], 1).astype(F)
    R = roots(env, lambda P: ln(P) + .010, .029, 7)
    M = Tress(comb(env, R, flow, .165, .0205, lambda t: .002 + .009 * np.sin(math.pi * np.minimum(t * 1.1, 1)), 3), 1.7, 330, 5, .0014)
    return haircut("Slick", "Geriye Taranmış", "#2A2220", M, under(ln, .010), 3400, paint=mane_paint(M, .42), cut=lambda P: ln(P) - .004)


def messy():
    """Bed hair: thick locks in all directions, some on the forehead."""
    ln = hairline(LINE)
    env = lambda P: base.skull(P) - F(.016) * step(1.45, 1.62, P[:, 2])

    def flow(P, t):
        sw = A(1.1, 1.0, .4) * (np.stack([vnoise(P, 8, 3), vnoise(P, 8, 4), vnoise(P, 8, 5)], 1) - F(.5))
        d = away(P, (.04, .10, 1.72))
        return d / (norm(d)[:, None] + F(.02)) + F(2.2) * sw + F(.15) * down(P) + A(-.5, 0, 0) * step(-.05, -.15, P[:, 1])[:, None]
    R = roots(env, lambda P: ln(P) + .020, .0420, 11)
    top = lambda P: step(1.46, 1.62, P[:, 2])
    M = Tress(comb(env, R, flow, lambda P: (.088 + .034 * top(P)) * (1 - .30 * step(-.06, -.14, P[:, 1])), lambda P: .0235 + .0085 * top(P), lambda t: .003 + .026 * t ** 1.5, 5, wave=.45), 1.35, 300, 7, .0016)
    return lined(haircut("Messy", "Dağınık", "#4A2F1F", M, under(ln, .015, .010), 3600), ln)


def sidepart():
    """Parting on his left, the top swept over to his right."""
    ln = hairline(LINE)
    PX = .085

    def env(P):
        top = ell(P, (-.012, .022, 1.655), (.194, .202, .116))
        return smin(base.skull(P) - F(.006), top, .05)

    def flow(P, t):
        x = P[:, 0]
        over = step(PX + .004, PX - .004, x) * step(1.48, 1.60, P[:, 2])
        a = np.stack([np.full(len(P), -1, F), .50 + 1.2 * step(-.02, .12, P[:, 1]), -.2 - 0 * x], 1)
        s_ = np.stack([.4 + 0 * x, .42 + 0 * x, -1 + 0 * x], 1)
        return (a * over[:, None] + s_ * (1 - over)[:, None]).astype(F)
    y = np.linspace(-.135, .085, 11, dtype=F)
    row = seat(env, np.concatenate([np.stack([np.full(11, PX + s_ * .007, F), y + s_ * .005, np.full(11, 1.70, F)], 1) for s_ in (-1, 1)]))
    R = roots(env, lambda P: ln(P) + .012, .0290, 5)
    R = np.concatenate([row, R[np.linalg.norm(R[:, None] - row[None], axis=2).min(1) > .020]])
    top = lambda P: step(1.56, 1.66, P[:, 2]) * (P[:, 0] < PX)
    M = Tress(comb(env, R, flow, lambda P: .105 + .065 * top(P), lambda P: .0205 + .0040 * top(P), lambda t: .001 + .006 * t, 8), 1.7, 330, 9, .0016)
    return lined(haircut("SidePart", "Yandan Ayrık", "#6B4428", M, lambda P: smax(env(P) - F(.003), ln(P), .006), 3600), ln)


def shorn_cap(ln, thick=.0036):
    """A layer of stubble on the scalp, thinning out to nothing at the hairline."""
    return lambda P: smax(base.skull(P) - F(thick) * step(.002, -.012, ln(P)) - F(.0006), ln(P) - F(.004), .002)


def buzz():
    """Shorn to a few millimetres, a clean edge."""
    ln = hairline(LINE, .003)
    av = Avatar("Hair_Buzz")
    av.title, av.colours = "Sıfıra Yakın", ("#3F2A1E",)
    cap = shorn_cap(ln, .0052)
    av.add(Part("hair", lambda P: smax(cap(P), -base.skull(P) - F(.006), .002), ((-.26, -.20, 1.28), (.26, .30, 1.77)), lambda c: shorn(c, .90 * step(.002, -.010, ln(c.P))), 1900,
                lambda P: .0011 * vnoise(P, 430, 3) + .0006 * vnoise(P, 160, 8), "Head", .0040, uv=1., shade=.6))
    return av


# ---- curls (the club trader)
def curl_at(P, f=33., f2=58., small=.36):
    """Curls of different size -> distance from the middle, id, offset, how small"""
    W = P + F(.011) * np.stack([vnoise(P, 13, 21), vnoise(P, 13, 22), vnoise(P, 13, 23)], 1)
    r, idn, o = cells(W, f)
    r2, id2, o2 = cells(W, f2, 2)
    sm = (idn * 57.31) % 1 < small
    return np.where(sm, r2, r), np.where(sm, id2, idn), np.where(sm[:, None], o2, o), sm


def curls(name, title, env, ln, colour, tips=None, tris=4000, lump=1.45, small=0., f=31., low=None, low_paint=None):
    """A mass of small tight curls on env; ln cuts the edge; tips(P) 0..1: TintB."""
    more = lambda idn, k: (idn * k) % 1

    def sdf(P):
        r, idn, _, sm = curl_at(P, f, small=small)
        dp = more(idn, 211.7)
        d = env(P) - lump * (np.where(sm, .0075, .0130) * (.80 + .40 * dp) * (np.sqrt(np.clip(1 - .95 * r * r, 0, 1)) - .55) + .0050 * (idn - .5))
        d = smax(smax(d, ln(P) - .010 * (dp - .5), .010), -base.skull(P) - F(.007), .002)
        return np.minimum(d, low(P)) if low else d

    def coil(P):
        """A thread wound round each curl's own axis, tight or loose, either way round."""
        r, idn, o, sm = curl_at(P, f, small=small)
        n = grad(env, P, .004) + F(1.5) * (np.stack([more(idn, 97.13), more(idn, 151.9), more(idn, 331.7)], 1) - F(.5))
        n = n / norm(n)[:, None]
        h = (o * n).sum(1)
        t = o - h[:, None] * n
        e = np.cross(n, A(.31, .17, .93)[None])
        e = e / (norm(e)[:, None] + F(1e-6))
        a = np.arctan2((t * np.cross(n, e)).sum(1), (t * e).sum(1))
        w = norm(t) * (9 + 11 * more(idn, 611.3)) + np.where(more(idn, 17.77) < .5, -1, 1) * a + h * (4 + 9 * more(idn, 43.1)) + idn * 6.28 + 1.3 * vnoise(P, 60, 6)
        s_ = np.where(more(idn, 73.9) < .30, .25 + .75 * vnoise(o @ rotm(20, 40, 0) + idn[:, None] * F(9), (3.2, 9., 9.), 9), .5 + .5 * np.sin(w)) * step(1.05, .55, r) * (.45 + .55 * more(idn, 211.7))
        return np.clip(s_ + .35 * vnoise(P, 420, 5), 0, 1), r, idn

    def paint(c):
        v, r, idn = coil(c.P)
        o = shade(c, v, idn, .3 * v, step(.60, 1.0, r), .74)
        if tips:
            w = tips(c.P + curl_at(c.P, f, small=small)[2] / F(f), idn)                      # the middle of the curl
            o["M"] = np.stack([1 - w, w, 0 * w], 1).astype(F)
        if low:
            b, on = low_paint(c), step(-.0008, .0008, ln(c.P) - .012)
            c.skin = c.skin * on
            o = fade(c, o, b, on)
        return o
    av = Avatar("Hair_" + name)
    av.title, av.colours = title, colour
    av.add(Part("hair", sdf, ((-.29, -.24, 1.29), (.29, .34, 1.90)), paint, tris, lambda P: .0026 * coil(P)[0] * (step(.0135, .0105, ln(P)) if low else 1), "Head", .0042, uv=1., shade=.85))
    return av


def curly():
    env = lambda P: smin(base.skull(P) - F(.010) - F(.020) * step(1.42, 1.60, P[:, 2]), ell(P, (0, .040, 1.665), (.196, .206, .130)), .05)
    ln = hairline([(0, 1.606), (24, 1.612), (38, 1.602), (50, 1.574), (62, 1.530), (72, 1.480), (76, 1.440), (92, 1.436), (95, 1.466), (106, 1.474), (115, 1.440), (122, 1.380), (134, 1.345), (180, 1.325)], .004)
    return lined(curls("Curly", "Kıvırcık", env, ln, ("#2E211B",), tris=3600), ln, h=.0028)


def flattop():
    def env(P):
        q = P - A(0, .030, 1.725)
        k = 1 - .30 * np.clip(q[:, 2], -.16, .2)
        d = box(np.stack([q[:, 0] * k, q[:, 1] * k, q[:, 2]], 1), (0, 0, 0), (.176, .184, .118), .044)
        return smin(d, base.skull(P) - F(.004), .03)
    ln = hairline([(0, 1.606), (30, 1.610), (42, 1.600), (52, 1.585), (70, 1.560), (100, 1.545), (180, 1.530)], .004)
    side = hairline(LINE, .003)                                                                     # faded sides
    return lined(curls("FlatTop", "Düz Tepe", env, ln, ("#2A1F1A",), lambda P, idn: step(1.8045, 1.8055, P[:, 2] + .040 * (idn - .5)), 3600, low=shorn_cap(side, .0032),
                 low_paint=lambda c: shorn(c, .85 * step(1.36, 1.56, c.P[:, 2] + .10 * bell(c.P[:, 1], .0, .05)) * step(.002, -.010, side(c.P)))), ln)


def mohawk():
    """A crest of standing locks over shorn sides."""
    rnd, it = random.Random(4), []
    H = lambda a: float(np.interp(a, [-52, -35, 0, 40, 80, 118], [.060, .098, .118, .112, .088, .045]))
    for sd, x0, off, r in ((-1, .021, 0., .0195), (1, .021, 2.6, .0195), (0, 0., 1.3, .0210)):
        for i in range(33):
            a = -52 + 5.25 * i + off + rnd.uniform(-1, 1)
            h, lean, w = H(a) * rnd.uniform(.90, 1.10), rnd.uniform(10, 20), rnd.uniform(-.006, .006)
            pts = []
            for t in np.linspace(0, 1, 6):
                b = math.radians(a + lean * t ** 1.6)
                v = A(0, math.sin(b), math.cos(b))
                k = .30
                for _ in range(20):
                    k -= float(base.skull((AX + v * F(k))[None])[0])
                p = AX + v * F(k - .004 + (h + .004) * t)
                pts.append((float(sd * x0 * (1 - .72 * t) + w * t), float(p[1]), float(p[2])))
            it.append((pts, r * rnd.uniform(.88, 1.12), (sd or .02, .0, .25)))
    M = Tress(it, 1.25, 330, 3, .0016)
    ln = hairline(LINE, .003)
    side = shorn_cap(ln, .0032)
    av = haircut("Mohawk", "Mohikan", ("#B5342A", "#33261F"), M, side, 3800, box_=((-.26, -.23, 1.28), (.26, .40, 1.90)))
    m = mane_paint(M)

    def paint(c):
        on = step(.0, .0015, M.sdf(c.P) - side(c.P))
        a, b = m(c), shorn(c, .55 * step(.002, -.010, ln(c.P)), ch=1)
        c.skin = c.skin * on
        return fade(c, a, b, on)
    av.parts[0].paint = paint
    return lined(av, lambda P: np.maximum(ln(P), X(P) - .040), 200, .0030)                          # only under the crest


def region(pts, wob=.006, seed=2):
    """Signed distance to a closed outline round the head, (degrees from the nose, height)."""
    pg = [(math.radians(a) * RU, z) for a, z in pts]
    return lambda P: (polygon(unroll(P), pg) + wob * (vnoise(P, (60, 60, 40), seed) - .5)).astype(F)


def horseshoe():
    """Bald on top; what is left stands round the sides and the back."""
    rg = region([(72, 1.500), (75, 1.430), (92, 1.424), (95, 1.462), (106, 1.470), (114, 1.440), (120, 1.368), (130, 1.326), (145, 1.306), (200, 1.300), (200, 1.585), (150, 1.588), (115, 1.576), (90, 1.556), (77, 1.530)])
    env = lambda P: base.skull(P) - F(.0095) * step(.004, -.026, rg(P))

    def flow(P, t):
        x = P[:, 0]
        return np.stack([-1.2 * x * step(.10, .25, P[:, 1]), .75 * step(.20, .05, P[:, 1]), np.full(len(P), -.85, F)], 1).astype(F)
    R = roots(env, lambda P: rg(P) + .004, .0215, 6)
    M = Tress(comb(env, R, flow, .084, .0170, lambda t: .0005 + .0075 * np.sin(math.pi * np.minimum(t * .9, 1)), 4, wave=.22, tuck=.010), 1.6, 330, 4, .0016)
    return haircut("Horseshoe", "Tepesi Açık", "#8C8378", M, lambda P: smax(env(P) - F(.0012), rg(P), .004), 3700, box_=((-.29, -.10, 1.24), (.29, .33, 1.66)))


# ---- long hair
def fall(rows):
    """A volume the long hair hangs on: the head, and below it what the rows (height, half width, front y, back y) say."""
    lo = oval(rows)
    return lambda P: smin(base.skull(P) - F(.008), smax(lo(P), P[:, 2] - rows[-1][0], .06), .05)


def EAR(P, side=False):
    """< 0 on the outer side of the ear, within its outline: hair is cut away there and goes on right behind it, so nothing gapes round the ear.
    The ear is taken where the new look has it, seen from the hair (which does not go with the ears).
    side: the outline as one sees it from the side, for thick hair in front of the ear (cut along the ear's own axis it would be hollow there)."""
    q, d = mx(P), np.full(len(P), 1., F)
    m = norm(q - A(.259, .093, 1.420)) < .14
    if m.any():
        t = q[m] + LOOK.rest(q[m], "Hair")
        b = t.copy()
        for _ in range(4):
            b = t - LOOK.rest(b, "Body")
        p = (b - A(*ES)) @ ER_
        if side:
            p[:, 1:] -= p[:, :1] * (ER_[0, 1:] / ER_[0, 0])[None]
        d[m] = smax((np.hypot(p[:, 1] / F(.0540), (p[:, 2] - .002) / F(.0710)) - 1) * F(.058), -(p[:, 0] + .001), .007)
    return d


def bun():
    """Combed back tight into a bun low at the back, where no hat reaches. B: the band."""
    ln = hairline([(0, 1.606), (12, 1.610), (24, 1.616), (35, 1.611), (46, 1.592), (57, 1.560), (67, 1.520), (74, 1.470), (78, 1.430), (91, 1.428), (95, 1.464), (106, 1.472), (114, 1.440), (120, 1.372), (130, 1.330), (145, 1.305), (180, 1.295)])
    B = A(0, .318, 1.462)
    env = lambda P: smin(base.skull(P) - F(.004), cone(P, (0, .22, 1.470), (0, .285, 1.464), .070, .030), .05)

    def flow(P, t):
        d = B - A(0, .05, 0) - P
        return d / (norm(d)[:, None] + F(1e-6)) + A(0, .55, 0) * step(.12, .0, P[:, 1])[:, None]
    R = roots(env, lambda P: ln(P) + .010, .0275, 9)
    R = R[norm(R - A(0, .27, 1.465)) > .06]
    dist = lambda P: norm(P - A(0, .27, 1.465))
    it = comb(env, R, flow, lambda P: np.minimum(.17, np.maximum(dist(P) * 1.05 - .025, .04)), .0190, lambda t: .001 + .003 * np.sin(math.pi * t), 3, vary=.08)
    rnd = random.Random(2)
    for i in range(13):                                                                             # the bun: locks wound round its middle
        a0, w = TAU * i / 13, rnd.uniform(.85, 1.1)
        pts = []
        for t in np.linspace(0, 1, 7):
            a, th = a0 + 3.4 * t, math.radians(118 - 104 * t ** .85)                                # from the rim to the pole that looks back
            v = A(math.cos(a) * math.sin(th), math.cos(th) * .86, math.sin(a) * math.sin(th))
            pts.append(tuple(float(q) for q in B + v * F(.060 * w)))
        it.append((pts, .0215, (0, 1, .1)))
    M = Tress(it, 1.45, 330, 6, .0016)
    ball = lambda P: ell(P, B, (.055, .048, .055))
    band = lambda P: torus(P, B - A(0, .046, .0), .0400, .0125, rotm(90, 0, 0))
    av = haircut("Bun", "Topuz", ("#6B4428", "#3A4A5A"), M, lambda P: np.minimum(smax(env(P) - F(.003), ln(P), .006), ball(P)), 3500, box_=((-.28, -.21, 1.27), (.28, .40, 1.79)))
    p, h, m = av.parts[0], av.parts[0].sdf, mane_paint(M)
    p.sdf = lambda P: np.minimum(h(P), band(P))

    def paint(c):
        r, on = m(c), step(.0012, -.0008, band(c.P) - h(c.P)) * 1.
        rib = .5 + .5 * np.sin(np.arctan2(c.P[:, 0], c.P[:, 2] - B[2]) * 40)
        r["col"] = mix(r["col"], (.50 + .30 * rib)[:, None] * WARM, on)
        r["M"] = np.stack([1 - on, on, 0 * on], 1).astype(F)
        return r
    p.paint = paint
    return av


def long_():
    """Down to the shoulders, parted in the middle, tucked behind the ears."""
    Z0 = 1.205
    env = fall([(1.10, .225, .02, .262), (1.19, .240, .0, .275), (1.26, .252, -.02, .290), (1.34, .258, -.04, .302), (1.42, .258, -.06, .305), (1.52, .245, -.10, .296), (1.60, .20, -.10, .25)])
    ln = hairline([(0, 1.618), (10, 1.612), (24, 1.603), (35, 1.590), (46, 1.568), (57, 1.538), (67, 1.505), (76, 1.482), (90, 1.474), (104, 1.476), (112, 1.440), (114, 1.330), (112, 1.150), (180, 1.150)], .004)

    def flow(P, t):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        up = step(1.50, 1.66, z)
        s_ = np.sign(x) * step(.0, .02, np.abs(x)) + (x == 0)
        back = 1.5 * step(.135, .06, y) * step(1.38, 1.44, z) * step(1.64, 1.56, z)                 # over and behind the ear
        return np.stack([s_ * (1.1 * up), .30 * up + back, -.25 - .9 * (1 - up)], 1).astype(F)
    R = roots(env, lambda P: np.maximum(ln(P) + .012, 1.30 - P[:, 2]), .0340, 5)
    y = np.linspace(-.13, .17, 11, dtype=F)
    row = seat(env, np.concatenate([np.stack([np.full(11, s_ * .008, F), y + s_ * .006, np.full(11, 1.74, F)], 1) for s_ in (-1, 1)]))
    R = np.concatenate([row, R[np.linalg.norm(R[:, None] - row[None], axis=2).min(1) > .024]])
    it = comb(env, R, flow, lambda P: reach(env, P, flow, lambda Q: 0 * Q[:, 2] + Z0 + .012) + .012, .0245, lambda t: .002 + .008 * t, 4, n=12, vary=.07, wave=.16)
    M = Tress(it, 1.55, 330, 8, .0016)
    cap = lambda P: smax(smax(env(P) - F(.002), -env(P) - F(.030), .010), np.maximum(ln(P), Z0 + .025 + .02 * vnoise(P, 40, 3) - P[:, 2]), .008)
    return haircut("Long", "Uzun Saç", "#6B4428", M, cap, 4000, box_=((-.32, -.22, 1.13), (.32, .36, 1.80)), cut=lambda P: -EAR(P))


def bob():
    """The casino trader's bob with a fringe; the ears look out."""
    env = fall([(1.22, .235, -.08, .245), (1.30, .262, -.12, .276), (1.38, .272, -.14, .296), (1.46, .270, -.14, .300), (1.54, .252, -.13, .290), (1.62, .21, -.12, .25)])
    ear_ = lambda P: np.exp(-(((P[:, 1] - .055) / .060) ** 2 + ((P[:, 2] - 1.418) / .078) ** 2)) * step(.12, .18, X(P))      # flat round the ears
    env_ = lambda P: smin(env(P) - F(.010) * step(1.52, 1.64, P[:, 2]), ell(P, (0, .055, 1.655), (.150, .160, .117)), .04) + F(.017) * ear_(P)
    ln = hairline([(0, 1.596), (30, 1.592), (44, 1.574), (53, 1.522), (58, 1.460), (60, 1.380), (62, 1.290), (180, 1.290)], .004)
    W = (0, .070, 1.80)

    def flow(P, t):
        d = away(P, W)
        return d / (norm(d)[:, None] + F(.02)) * A(1, 1, .3) * step(1.60, 1.74, P[:, 2])[:, None] + F(1.0) * down(P) * step(1.76, 1.60, P[:, 2])[:, None]
    low = lambda P: 1.318 + .10 * (P[:, 1] - .05) + .05 * step(.14, .28, P[:, 1])
    fr = lambda P: step(.0, -.06, P[:, 1]) * step(.200, .170, X(P))                                 # the fringe is short
    R = roots(env_, lambda P: np.maximum(ln(P) + .012, np.maximum(low(P) + .10, 1.635 * fr(P)) - P[:, 2]), .0310, 3)
    L = lambda P: reach(env_, P, flow, lambda Q: mix(low(Q), F(1.580) + .35 * np.maximum(X(Q) - .12, 0), fr(Q))) + .010
    M = Tress(comb(env_, R, flow, L, .0235, lambda t: .006 + .003 * np.sin(math.pi * t), 6, n=10, vary=.03, tuck=.026, over=.25), 1.75, 330, 5, .0014)
    cap = lambda P: smax(smax(env_(P) - F(.002), -env_(P) - F(.028), .010), np.maximum(ln(P), low(P) + .014 - P[:, 2]), .008)
    return lined(haircut("Bob", "Küt Kesim", "#7A2F2C", M, cap, 3600, box_=((-.33, -.25, 1.25), (.33, .35, 1.80)), cut=lambda P: -EAR(P, True), paint=mane_paint(M, .52)), ln)


def dreads():
    """Dreadlocks to the shoulders, some with beads (B)."""
    env = fall([(1.10, .225, .02, .262), (1.19, .240, .0, .280), (1.26, .256, -.02, .296), (1.34, .264, -.04, .308), (1.42, .262, -.06, .306), (1.52, .245, -.10, .294), (1.60, .20, -.10, .25)])
    ln = hairline([(0, 1.612), (24, 1.612), (40, 1.594), (55, 1.560), (67, 1.515), (76, 1.482), (90, 1.474), (104, 1.476), (112, 1.440), (120, 1.372), (130, 1.330), (180, 1.306)])

    def flow(P, t):
        x, y, z = P[:, 0], P[:, 1], P[:, 2]
        up = step(1.54, 1.70, z)
        out = np.stack([x + .10 * np.sign(x) * step(.02, -.08, y), .75 * (y - .02) + .08, 0 * x], 1) / F(.12)
        back = 1.6 * step(.140, .06, y) * step(1.36, 1.44, z) * step(1.66, 1.56, z)
        return (out * up[:, None] + np.stack([0 * x, back, -.2 - .9 * (1 - up)], 1)).astype(F)
    R = roots(env, lambda P: np.maximum(ln(P) + .014, np.maximum(1.47 - P[:, 2], .014 - X(P))), .0540, 8)
    Lr = lambda P: reach(env, P, flow, lambda Q: 0 * Q[:, 2] + 1.235) + .015
    it = comb(env, R, flow, Lr, .0205, lambda t: .008 + .006 * t, 4, n=12, vary=.10, wave=.12, tuck=.030)
    for sd in (1, -1):
        it.append(([(sd * .150, -.110, 1.625), (sd * .205, -.080, 1.560), (sd * .246, -.040, 1.480), (sd * .258, -.022, 1.400), (sd * .250, -.030, 1.300)], .0175, (sd, -.3, 0)))
    M = Tress(it, 1.0, 330, 8, .0010, pad=.016, rope=True)
    rnd, BD = random.Random(6), []
    for i, (C, ba, *_r) in enumerate(M.it):
        if i % 3 != 1 and C[-1][2] < 1.36:
            j = rnd.randint(int(len(C) * .62), len(C) - 3)
            u = ba[j] / np.sqrt((ba[j] ** 2).sum())
            BD.append((C[j], C[j] + u * F(rnd.choice((.013, .013, .030))), M.it[i][4][j] + .0050))
    hairy = lambda P: np.minimum(M.sdf(P), under(ln, .009)(P))

    def free(a, b, r):
        """Share of a bead's outside that stands clear of the hair: one buried in the mass would only show as a painted patch."""
        w = (b - a) / norm((b - a)[None])[0]
        u = np.cross(w, A(0, 1, 0) if abs(w[1]) < .9 else A(1, 0, 0))
        u /= norm(u[None])[0]
        v, t = np.cross(w, u), np.linspace(0, TAU, 24, endpoint=False)
        ring = (np.cos(t)[:, None] * u + np.sin(t)[:, None] * v) * F(r)
        return (hairy(np.concatenate([a + (b - a) * F(k) + ring for k in (.1, .5, .9)]).astype(F)) > .0012).mean()
    share = [free(*q) for q in BD]
    print("[hair] beads", len(BD), "free:", " ".join("%.2f" % q for q in sorted(share)), flush=True)
    BD = [(a, b, r + F(.0015)) for (a, b, r), w in zip(BD, share) if w > .66]
    bead = lambda P: np.minimum.reduce([smax(norm(np.cross(P - a, (b - a) / norm((b - a)[None])[0])) - F(r), np.abs((P - (a + b) / 2) @ (b - a) / norm((b - a)[None])[0]) - F(norm((b - a)[None])[0] / 2), .004) for a, b, r in BD])
    fuzz = lambda P: .0045 * (vnoise(P, (60, 60, 46), 3) - .4) + .0022 * (vnoise(P, (150, 150, 120), 5) - .5)

    def rel(P):
        d, k, t, al, w = M.near(P)
        tw = np.abs(np.sin(w * 1.5 + al * F(TAU / .040) + k + 1.6 * vnoise(P, 45, 4)))              # matted hair, twisted
        return (.0026 * tw ** .7 + .0014 * vnoise(np.stack([w * 3.2 + al * 60, al * 38, k * 7.], 1).astype(F), 1., 5)) * (d < 1)

    def paint(c):
        d, k, t, al, w = M.near(c.P)
        s = np.clip((c.h - .0006) / .0034, 0, 1)
        r = shade(c, s, M.tones(k), step(.5, 1, t), .8 * step(.004, .009, d), .82)
        on = step(.0008, -.0004, bead(c.P) - (h(c.P) - fuzz(c.P)))                                  # only where the bead itself is the surface
        r["col"] = mix(r["col"], (.74 + .16 * vnoise(c.P, 160, 3))[:, None] * WARM, on)
        r["rough"] = mix(r["rough"], F(.42), on)
        r["M"] = np.stack([1 - on, on, 0 * on], 1).astype(F)
        return r
    av = haircut("Dreads", "Rasta", ("#5A3B26",), M, under(ln, .009), 3600, vox=.0042, box_=((-.33, -.22, 1.16), (.33, .37, 1.81)), cut=lambda P: -EAR(P), paint=paint, rel=lambda P: rel(P) * step(-.0005, .0010, bead(P)))
    p, h = av.parts[0], av.parts[0].sdf
    p.sdf = lambda P: np.minimum(h(P) - fuzz(P) * (P[:, 2] < 1.80), bead(P))
    return lined(av, ln)


# ================================================================================================ beards
def visage(P):
    """The head with its cheeks: what beards lie on."""
    return smin(base.skull(P), ell(mx(P), (.120, -.112, 1.345), (.070, .040, .044)), .060)


def lips(P, up=1.316, dn=1.266, w=.079):
    """< 0 in the opening for the mouth."""
    x, m = X(P) / F(w), P[:, 2] - MZ(P[:, 0])
    hi, lo = up - 1.293, 1.293 - dn
    return np.maximum((np.sqrt(x ** 2 + np.where(m > 0, m / F(hi), m / F(lo)) ** 2) - 1) * F(.022), P[:, 1] + .06)


# cheek line from the sideburn to the corner of the mouth and the middle under the lip; then below the jaw back to the ear
CHEEK = [(81, 1.476), (75, 1.424), (66, 1.382), (56, 1.352), (45, 1.334), (34, 1.326), (24, 1.322), (19, 1.300), (15, 1.272), (8, 1.264), (0, 1.262)]
JAWLINE = [(-9, 1.262), (-9, 1.05), (40, 1.05), (62, 1.205), (76, 1.250), (87, 1.310), (92, 1.380), (91, 1.436), (86, 1.468)]


def chin_all(P, out=.034, down=.012, wide=.062, z0=1.224):
    """LOOK.chin for what hangs from the chin: from its tip down everything goes with it (the face's own bend ends 3 cm lower and leaves the rest behind)."""
    z = P[:, 2]
    w = np.exp(-(P[:, 0] / np.maximum(wide, wide + .35 * (z0 - z))) ** 2) * np.where(z > z0, np.exp(-((z - z0) / .032) ** 2) * step(.02, -.05, P[:, 1]), step(-.05, -.13, P[:, 1]))
    return np.stack([0 * w, -out * w, -down * w], 1).astype(F)


class Tuft(Avatar):
    """A beard on the chin alone: goes along with chin_all()."""
    def build(self, *a, **k):
        old = LOOK.REST
        LOOK.REST = [((f, tuple(s for s in sl if s != "Beard")) if f is LOOK.chin else (f, sl)) for f, sl in old] + [(chin_all, ("Beard",))]
        try:
            return super().build(*a, **k)
        finally:
            LOOK.REST = old


class LongTash(Avatar):
    """A moustache whose ends lie beside the chin: they go down with it when the mouth opens."""
    def _shapes(self, V, pid, parts):
        out = super()._shapes(V, pid, parts)
        if "MouthOpen" in out:
            out["MouthOpen"] = LOOK.m_open(V, "Beard")
        return out


class SkinBeard(Avatar):
    """A short beard that lies on the skin: it goes down with the chin exactly like the skin under it (the shape for hanging beards let the chin come through)."""
    def _shapes(self, V, pid, parts):
        out = super()._shapes(V, pid, parts)
        if "MouthOpen" in out:
            w = np.exp(-(V[:, 0] / F(.08)) ** 2) * step(1.250, 1.215, V[:, 2]) * step(-.02, -.075, V[:, 1])      # the skin under the chin swells forward (measured on the finished body: 14 mm)
            out["MouthOpen"] = (LOOK.m_open(V, "Beard") + np.stack([0 * w, -.016 * w, -.006 * w], 1)).astype(F)
        return out


def beard(name, title, colour, M, cap, tris=2700, vox=.0036, box_=None, mouth=lips, paint=None, k=.006, cls=Avatar):
    av = cls("Beard_" + name)
    av.title, av.colours = title, (colour,) if isinstance(colour, str) else colour

    def sdf(P):
        d = np.minimum(M.sdf(P), cap(P))
        return smax(smax(d, -mouth(P), k), -visage(P) - F(.008), .002)
    if box_ is None:
        lo, hi = np.min([i[6] for i in M.it], 0) - .02, np.max([i[7] for i in M.it], 0) + .02
        box_ = (tuple(np.minimum(lo, (-.26, -.22, 1.17))), tuple(np.maximum(hi, (.26, .10, 1.50))))
    av.add(Part("beard", sdf, box_, paint or mane_paint(M), tris, M.relief, "Head", vox, uv=1., shade=.75))
    return av


def jaw_flow(P, t):
    """Down and forward along the jaw, together under the chin."""
    x, z = P[:, 0], P[:, 2]
    side = step(.10, .20, np.abs(x))
    return np.stack([-.35 * x / F(.2), -.55 * side - .05, np.full(len(P), -1, F)], 1).astype(F)


def short_beard():
    rg = region(CHEEK + JAWLINE, .005)
    env = lambda P: visage(P) - F(.002)
    R = roots(env, lambda P: rg(P) + .010, .0215, 3, low=-.97)
    M = Tress(comb(env, R, jaw_flow, .062, .0155, lambda t: .002 + .004 * t, 4, vary=.15), 1.55, 330, 4, .0016)
    return beard("Short", "Kısa Sakal", BROWN, M, lambda P: smax(visage(P) - F(.0085), rg(P), .009), 2600, cls=SkinBeard)


def big_beard(name, title, colour, cheeks, end, floor, gap, r, wave, seed, mid=1.272, tail=.05, flat=1.3, curl=0., side=1., skin=.005, top=1.50, clear=None):
    """Heavy locks that run from the cheeks to their own tips. cheeks: thickness of the mass along the jaw; end: [ellipsoid] the lower ends hang round;
    floor(P): height of the tips."""
    rg = region(CHEEK + JAWLINE, .006)
    path = [(.226, -.008, 1.455), (.216, -.052, 1.385), (.178, -.106, 1.300), (.090, -.150, 1.240)]

    def mass(P, hang=True):
        q = mx(P)
        d = chain(q, path, cheeks, .05)
        for c, e in end:
            d = smin(d, ell(q, c, e), .05)
        fr = P[:, 1] < -.10
        return smax(d, np.where(fr, .5 * (P[:, 2] - mid - 2.2 * np.maximum(X(P) - .075, 0)), -1).astype(F), .010)
    env = lambda P: smin(visage(P) - F(skin), mass(P), .03)

    def flow(P, t):
        x, low = P[:, 0], step(1.27, 1.12, P[:, 2])
        return np.stack([-side * x / F(.2) * low, -.42 * step(.10, .20, np.abs(x)) * (1 - low) - .06, np.full(len(P), -1, F)], 1).astype(F)
    R = roots(env, lambda P: np.maximum(rg(P) + .012, np.maximum(1.175 - P[:, 2], P[:, 1] - .03)), gap, seed, low=-.95)
    R = R[((R[:, 2] > 1.215) | (R[:, 1] < -.085)) & (R[:, 2] < top)]                                 # none hangs loose at the neck
    row = seat(env, np.stack([np.linspace(-.070, .070, 8), np.full(8, -.20), 1.256 + .010 * (np.arange(8) % 2)], 1).astype(F), 6)       # the row under the lip
    R = np.concatenate([row, R[np.linalg.norm(R[:, None] - row[None], axis=2).min(1) > .8 * gap]])
    thin = lambda R: F(r) * (.44 + .56 * step(1.462, 1.345, R[:, 2]))                                # at the sideburn the locks are fine and come out of the skin
    it = comb(env, R, flow, lambda P: reach(env, P, flow, floor), thin, lambda t: .001 + .010 * np.sin(math.pi * np.minimum(t * 1.2, 1)) + curl * t ** 5, seed + 1, vary=.13, wave=wave, n=9, tuck=.011, over=.13)
    back = lambda Q: clear is not None and bool(((Q[:, 1] > end[-1][0][1] + clear) & (Q[:, 2] < floor(Q) + tail - .004)).any())      # lower than the mass is hairy behind: they would hang there alone
    it = [i for i in it if float(env(np.array(i[0], F)).max()) < .022 + curl and not back(np.array(i[0], F))]
    M = Tress(it, flat, 300, 6, .0016)
    low = lambda P: smax(env(P) + F(.004), np.maximum(np.where(visage(P) < .022, rg(P), -.02).astype(F), floor(P) + tail - P[:, 2]), .012)
    return beard(name, title, colour, M, low, 2820)


def full_beard():
    """Koca's: a big sculpted beard, straight heavy locks."""
    return big_beard("Full", "Gür Sakal", "#2B2422", [.006, .022, .044, .056], [((0, -.150, 1.205), (.130, .080, .085)), ((0, -.142, 1.120), (.112, .070, .125))],
                     lambda P: 1.075 + 2.6 * P[:, 0] ** 2, .0300, .0230, .22, 5, clear=.035)


def long_beard():
    """Falls to the chest and ends in a point."""
    return big_beard("Long", "Uzun Sakal", "#8C8378", [.005, .017, .034, .048], [((0, -.152, 1.200), (.104, .070, .095)), ((0, -.150, 1.080), (.070, .054, .150)), ((0, -.150, .985), (.026, .030, .060))],
                     lambda P: .965 + 6.0 * P[:, 0] ** 2, .0300, .0215, .26, 7, tail=.07, side=1.5, skin=.0085)


def sailor():
    """The drunkard's: round, white, wavy, curled tips, joined to the sideburns."""
    return big_beard("Sailor", "Denizci Sakalı", "#D8D0C2", [.011, .030, .052, .058], [((0, -.150, 1.215), (.142, .080, .075)), ((0, -.145, 1.160), (.140, .072, .080))],
                     lambda P: 1.098 + 1.9 * P[:, 0] ** 2, .0330, .0250, .50, 9, curl=.030, side=.5, top=1.436, skin=.0075, clear=.018)


def goatee():
    """From under the lip over the chin, together in a point below it."""
    rg0 = region([(-6, 1.273), (0, 1.275), (6, 1.273), (11, 1.254), (15, 1.232), (17, 1.205), (17, 1.05), (-17, 1.05), (-17, 1.205), (-15, 1.232), (-11, 1.254)], .002)
    rg = lambda P: np.maximum(rg0(P), P[:, 1] + .120)
    tip = A(.002, -.176, 1.108)
    core = lambda P: chain(P, [(0, -.158, 1.216), (0, -.166, 1.178), (.001, -.172, 1.145), (.002, -.176, 1.118)], [.036, .029, .017, .005], .02)
    env = lambda P: smin(visage(P) - F(.0045), core(P), .022)

    def flow(P, t):
        d = tip - P + A(0, 0, -.02)
        return (d / norm(d)[:, None]).astype(F)
    R = roots(env, lambda P: np.maximum(rg(P) + .007, 1.200 - P[:, 2]), .0165, 3, low=-.97)
    it = comb(env, R, flow, lambda R: np.clip(norm(tip - R) * 1.02, .05, .17), .0125, lambda t: .0015 + .0045 * np.sin(math.pi * t), 4, vary=.10, tuck=.008, over=.25, n=8)
    M = Tress(it, 1.25, 330, 6, .0016)
    return beard("Goatee", "Keçi Sakalı", BROWN, M, lambda P: smax(env(P) + F(.0015), np.where(visage(P) < .014, rg(P), -.02).astype(F), .010), 1700, vox=.0028, box_=((-.12, -.26, 1.07), (.12, -.06, 1.31)),
                 mouth=lambda P: lips(P, dn=1.2735), cls=Tuft)


def chops():
    """Mutton chops: broad on the cheeks, the chin is bare."""
    rg = region([(75, 1.480), (70, 1.420), (60, 1.376), (47, 1.350), (36, 1.334), (31, 1.300), (34, 1.250), (44, 1.215), (62, 1.212), (77, 1.250), (87, 1.310), (92, 1.380), (92, 1.440), (90, 1.480)], .006)
    env = lambda P: visage(P) - F(.004) - .012 * bell(rg(P), -.045, .035)

    def flow(P, t):
        fw = step(1.44, 1.36, P[:, 2])
        return np.stack([-.2 * np.sign(P[:, 0]), -.15 - .95 * fw, np.full(len(P), -.9, F)], 1).astype(F)
    R = roots(env, lambda P: rg(P) + .010, .0260, 3, low=-.97)
    M = Tress(comb(env, R, flow, .064, .0190, lambda t: .002 + .0065 * np.sin(math.pi * t) - .006 * t ** 3, 4, vary=.2, wave=.25, tuck=.008), 1.55, 320, 4, .0016)
    return beard("Chops", "Favori", "#6B4428", M, lambda P: smax(env(P) - F(.004), rg(P), .010), 2700, box_=((-.29, -.24, 1.16), (.29, .08, 1.52)))


# ================================================================================================ moustaches
def moustache(name, title, colour, pts, rad, rows=None, seed=5, lift=.016, tris=1350, flat=1.15, droop=36, flare=.016, fat=.34, core=.72, vox=.0025, gap=None, extra=(), cls=Avatar):
    """pts: middle line of his left half seen from the front (x, z), rad: its thickness; rows: tash()."""
    av = cls("Moustache_" + name)
    av.title, av.colours = title, (colour,)
    C3 = on_front(visage, [q[:2] for q in pts], lift)
    for i, q in enumerate(pts):
        if len(q) > 2:
            C3[i, 1] += q[2]                                                                       # third number: further out (-) or in
    C = curve(np.concatenate([C3, np.array(rad, F)[:, None]], 1), 4)
    MC, MR = C[:, :3], np.maximum(C[:, 3], .001)
    M = Tress(tash(MC, MR, seed, rows, droop=droop, flare=flare, fat=fat) + list(extra), flat, 340, 4, .0010) if rows else None
    mid = lambda P: chain(mx(P), MC, MR * F(core if M else 1.), .008)
    comb_ = lambda P: locks(X(P) * .75 + P[:, 2], X(P), .0065, seed)

    def sdf(P):
        d = np.minimum(M.sdf(P), mid(P)) if M else mid(P) - .0013 * comb_(P)
        return smax(d, gap - X(P), .003) if gap else d

    def paint(c):
        if M:
            return mane_paint(M)(c)
        return shade(c, np.clip(c.h / .0011, 0, 1), .4, 0., step(.4, .1, comb_(c.P)))
    lo, hi = MC.min(0) - .055, MC.max(0) + .045
    av.add(Part("moustache", sdf, ((-hi[0], lo[1], lo[2]), (hi[0], hi[1] + .03, hi[2])), paint, tris, M.relief if M else lambda P: .0012 * strands(X(P) * .75 + P[:, 2], X(P), 4, 300, .1), "Head", vox, uv=1., shade=.65))
    return av


ITEMS = dict(
    Brows_Straight=lambda: brows("Straight", "Düz Kaş", [(.037, 1.511), (.038, 1.530), (.092, 1.541), (.154, 1.540), (.160, 1.512), (.100, 1.511)], rise=.10),
    Brows_Bushy=bushy,
    Brows_Thin=lambda: brows("Thin", "İnce Kaş", outline([(.042, 1.520, .0038), (.080, 1.533, .0050), (.120, 1.535, .0040), (.158, 1.520, .0010)]), .0150, .12, .0070, rnd_=.0022, k=.006, deep=.0018, tris=800),
    Brows_Arched=lambda: brows("Arched", "Kavisli Kaş", outline([(.036, 1.523, .0070), (.075, 1.541, .0085), (.110, 1.551, .0072), (.138, 1.541, .0046), (.160, 1.519, .0015)]), .0215, .30, .0120, rnd_=.0035, k=.010),
    Brows_Mono=lambda: brows("Mono", "Bitişik Kaş", [(-.02, 1.507), (.022, 1.507), (.060, 1.512), (.105, 1.514), (.155, 1.510), (.159, 1.530), (.110, 1.541), (.060, 1.538), (.022, 1.527), (-.02, 1.524)], .0235, .10, tris=1026),
    Hair_Cropped=cropped, Hair_Buzz=buzz, Hair_SidePart=sidepart, Hair_Slick=slick, Hair_Messy=messy, Hair_Curly=curly, Hair_FlatTop=flattop, Hair_Mohawk=mohawk,
    Hair_Horseshoe=horseshoe, Hair_Bun=bun, Hair_Long=long_, Hair_Bob=bob, Hair_Dreads=dreads,
    Beard_Full=full_beard, Beard_Short=short_beard, Beard_Goatee=goatee, Beard_Chops=chops, Beard_Long=long_beard, Beard_Sailor=sailor,
    Moustache_Walrus=lambda: moustache("Walrus", "Pala Bıyık", "#4A2F1F", [(.005, 1.336), (.050, 1.334), (.096, 1.316), (.130, 1.284), (.146, 1.256)], [.024, .038, .035, .023, .008], ((.0, .70, 7), (.20, .72, 7), (.46, .52, 5)), 11, .018, 1400, droop=44, flare=.020),
    Moustache_Handlebar=lambda: moustache("Handlebar", "Burma Bıyık", "#4A2F1F", [(.004, 1.330), (.040, 1.332), (.082, 1.316), (.118, 1.312), (.146, 1.336), (.144, 1.366), (.126, 1.368)], [.013, .021, .018, .0125, .0090, .0060, .0030], ((.0, .55, 6), (.18, .55, 5), (.40, .58, 3)), 5, .015, 1400, droop=16, flare=.002, fat=.42, core=.80),
    Moustache_Pencil=lambda: moustache("Pencil", "Kalem Bıyık", "#2A2220", [(.004, 1.3215), (.026, 1.3245), (.052, 1.3190), (.072, 1.3050)], [.0052, .0078, .0064, .0018], None, 5, .003, 700, vox=.0018, gap=.0035),
    Moustache_Chevron=lambda: moustache("Chevron", "Kalın Bıyık", BROWN, [(.004, 1.336), (.038, 1.333), (.070, 1.318), (.094, 1.296)], [.018, .0245, .0215, .0095], ((.0, .50, 6), (.20, .50, 6), (.45, .50, 5)), 8, .010, 1300, droop=60, flare=.006),
    Moustache_Horseshoe=lambda: moustache("Horseshoe", "At Nalı Bıyık", BROWN, [(.004, 1.332), (.044, 1.330), (.082, 1.312), (.098, 1.278), (.100, 1.238), (.098, 1.206)], [.0165, .0215, .0205, .0190, .0165, .0080], ((.0, .42, 6), (.22, .42, 6), (.46, .46, 6)), 7, .009, 1400, droop=22, flare=.004, fat=.38, cls=LongTash),
)

if __name__ == "__main__":
    run(ITEMS)
