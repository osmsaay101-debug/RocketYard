"""
G-54: the two guards on the guard V3 skeleton, in the style of the ship traders. Method: character_kit_g50.py, helpers: build_traders_g50.py
(both only imported).

  blender -b --factory-startup -P Tools/Blender/build_guards_g54.py -- gardiyan cavus      full build + contact sheets
  ... -- cavus clay        shape only         ... -- cavus tex=1024 tile=400         quick        ... -- cavus paint         paint again

gardiyan -> Guard_G50_2 (row Guard_1), cavus -> Guard_G50_1 (row Guard_2). Writes SourceArt/Art/Characters/G50/SK_*.fbx, Textures/T_*.png,
Saved/G50/char/<name>.png and the rows for looks_g50.json in Saved/G50/guards/looks.json.

This rig stands with its arms hanging, elbows out; its legs are short (hip joint z = .41, knee .23). face() is written in the prisoner's
frame, so every part of a head is built there and then moved() onto this neck.
"""
import copy
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_traders_g50 as T  # noqa: E402
from build_traders_g50 import *  # noqa: E402,F403

ROWS = os.path.join(ROOT, "Saved", "G50", "guards", "looks.json")
from character_kit_g50 import _RND  # noqa: E402

STITCH = hexc("#E6D7A6")


# ================================================================================================ shared: placing things
def moved(p, about, size, off):
    """The same Part scaled round `about` and shifted (points, relief and paint too)."""
    a, o, n = A(*about), A(*off), F(size)
    into = lambda P: ((P - a - o) / n + a).astype(F)
    f, g, h = p.sdf, p.paint, p.detail

    def paint(c):
        k = copy.copy(c)
        k.P = into(c.P)
        r = g(k)
        c.skin = getattr(k, "skin", None)
        return r
    p.sdf, p.paint = (lambda P: f(into(P)) * n), paint
    if h:
        p.detail = lambda P: h(into(P)) * n
    p.box = tuple(tuple((np.array(b) - a) * n + a + o) for b in p.box)
    p.vox *= size
    return p


class Bag:
    """Takes parts like a Character, hands them on moved."""
    def __init__(self, ch, about, size, off):
        self.ch, self.how = ch, (about, size, off)

    def add(self, p):
        return self.ch.add(moved(p, *self.how))


class Frame:
    """A place on a surface: q = (to the side, outward, up)."""
    def __init__(self, sdf, x, y, z, upright=True, soft=.02, lift=0.):
        p = A(x, y, z)
        for _ in range(4):
            p = p - grad(sdf, p[None], soft)[0] * sdf(p[None])[0]
        g = grad(sdf, p[None], soft)[0]
        if upright:
            g = g * A(1, 1, 0)
        self.B = basis(g)
        self.p = p + self.B[:, 1] * F(lift)

    def loc(self, P):
        return (P - self.p) @ self.B

    def out(self, q):
        return self.p + self.B @ A(*q)

    def hang(self, ch, name, items, lo, hi, tris, bone="rigid", vox=.0026, **kw):
        """items: [(sdf(q), paint(c, q))] in this frame."""
        C = np.array([self.out((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        many(ch, name, [((lambda P, f=f: f(self.loc(P))), (lambda c, g=g: g(c, self.loc(c.P)))) for f, g in items], (tuple(C.min(0)), tuple(C.max(0))), tris, bone, vox,
             **dict(dict(cast=False, hide=False, uv=1.3), **kw))


def tint(fn, *a, **k):
    """paint(c) -> paint(c, q)"""
    return lambda c, q: fn(c, *a, **k)


def rumple(P, f, seed=0, sharp=2.5):
    """Cloth folds without a beat: crests of a wandering noise, long across f's small axis."""
    q = P + F(.10) * (vnoise(P, 5, seed + 40)[:, None] - F(.5)) * A(.6, .6, 1)
    return ridged(q, f, seed) ** sharp * (.35 + .9 * vnoise(P, 8, seed + 3))


def fan(P, at, ax, n=7, r=.07, seed=0):
    """Folds that run out from one point (armpit, button). ax: the two axes of the plane they lie in."""
    q = P - A(*at)
    u, v = q[:, ax[0]], q[:, ax[1]]
    a = np.arctan2(v, u)
    d = np.hypot(u, v)
    return (.5 + .5 * np.cos(a * n + 4 * vnoise(P, 11, seed))) ** 2.5 * bell(d, r, r * .75)


# ================================================================================================ shared: arms and hands of this rig
class Arms:
    def __init__(self, ch, rad, xs=(-.02, .30, .65, .95, 1.32)):
        self.J = ch.J
        self.C = {}
        for s, k in ((1, "Left"), (-1, "Right")):
            a, b, c = ch.J[k + "Arm"], ch.J[k + "ForeArm"], ch.J[k + "Hand"]
            pts = [a + (b - a) * t if t <= 1 else b + (c - b) * (t - 1) for t in xs]
            self.C[s] = curve(np.concatenate([np.array(pts), np.array(rad)[:, None]], 1), 3)

    @staticmethod
    def both(P, fn, x0=.02):
        d = np.full(len(P), 9, F)
        for s, k in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > x0
            if m.any():
                d[m] = fn(P[m], s, k)
        return d

    def u(self, q, k):
        """0 at the shoulder, 1 at the elbow, 2 at the wrist."""
        a, b, c = self.J[k + "Arm"], self.J[k + "ForeArm"], self.J[k + "Hand"]
        r = []
        for p0, p1 in ((a, b), (b, c)):
            v = p1 - p0
            t = (q - p0) @ v / F(v @ v)
            r.append((t, norm(q - p0 - np.clip(t, 0, 1)[:, None] * v)))
        return np.where(r[0][1] <= r[1][1], r[0][0], 1 + np.maximum(r[1][0], 0)).astype(F)

    def tube(self, P, add=0.):
        return self.both(P, lambda q, s, k: chain(q, self.C[s][:, :3], self.C[s][:, 3] + F(add)))

    def sleeve(self, P, c0, c1, fold=.010, th=.016, seed=0):
        """Sleeve pushed up to a rolled cuff between c0 and c1 (in u)."""
        def f(q, s, k):
            u = self.u(q, k)
            d = chain(q, self.C[s][:, :3], self.C[s][:, 3])
            if fold:
                a = .5 * vnoise(q, 8, 2 + seed)
                d = d - fold * (.55 * ring_folds(q, u * .34, 1., .052, step(.34, .55, u), 41 + s + seed, a, 2.2) + .9 * rumple(q @ rotm(0, 40 * s, 0), (16, 9, 9), 5 + seed + s) * step(.12, .40, u))
            d = smax(d, (u - c1 + .05) * .30, .006)
            m, h = (c0 + c1) / 2, (c1 - c0) * .15
            t = (u - m) * .30
            sag = .004 * vnoise(q, 22, 5 + s)
            cf = smax(chain(q, self.C[s][:, :3], self.C[s][:, 3] + F(th)) - sag, np.abs(t) - h, .013)
            cf2 = smax(chain(q, self.C[s][:, :3], self.C[s][:, 3] + F(th + .008)) - sag, np.abs(t + h * .35) - h * .5, .009)      # second turn
            return smin(smin(d, cf, .005), cf2, .004)
        return self.both(P, f)


def leg_mix(z0=.36, z1=.47, knee=(.185, .275)):
    """Trousers: below z0 each side hangs on its own leg only and bends at the knee; no foot, no other leg."""
    def f(V, W, ix):
        z = V[:, 2]
        t = step(z1, z0, z)[:, None]
        k = step(knee[0], knee[1], z)
        N = np.zeros_like(W)
        l = V[:, 0] > 0
        for m, s in ((l, "Left"), (~l, "Right")):
            N[m, ix[s + "UpLeg"]], N[m, ix[s + "Leg"]] = k[m], 1 - k[m]
        return W * (1 - t) + N * t
    return f


class Mane:
    """Hair as separate tapered locks lying over each other. locks: (points, radius, outward direction). flat: how much wider than thick.
    Every lock knows its own length and width, so strands follow it, roots are dark and tips are light."""
    def __init__(self, items, flat=1.5, hairs=330, seed=1, melt=.0022):
        self.flat, self.hairs, self.seed, self.melt, self.it = F(flat), hairs, seed, melt, []
        for pts, r, out in items:
            C = curve(pts, 3)
            g = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(C, axis=0) ** 2).sum(1)))]).astype(F)
            t = g / g[-1]
            rad = (r * (np.minimum(1, .55 + 1.6 * t) * (1 - t ** 1.9) * .95 + .05)).astype(F)
            ba = C[1:] - C[:-1]
            tn = ba / norm(ba)[:, None]
            o = A(*out)[None] - (tn @ A(*out))[:, None] * tn
            o = o / norm(o)[:, None]
            self.it.append((C[:-1].astype(F), ba.astype(F), o.astype(F), np.cross(tn, o).astype(F), rad, g, C.min(0) - r, C.max(0) + r))

    def near(self, P):
        """distance, number of the nearest lock, 0..1 along it, metres along it, -1..1 across it"""
        n = len(P)
        d, best = np.full(n, 9, F), np.full(n, 9, F)
        k, t, al, w = np.full(n, -1, np.int32), np.zeros(n, F), np.zeros(n, F), np.zeros(n, F)
        for i, (C, ba, o, e, rad, g, lo, hi) in enumerate(self.it):
            m = np.where(((P > lo - F(.030)) & (P < hi + F(.030))).all(1))[0]
            if not len(m):
                continue
            q = P[m][:, None] - C[None]
            h = np.clip((q * ba).sum(2) / (ba * ba).sum(1), 0, 1)
            v = q - h[..., None] * ba
            a, b = (v * e).sum(2), (v * o).sum(2)
            r = rad[:-1] + h * (rad[1:] - rad[:-1])
            x = np.sqrt((v * v).sum(2) + (self.flat ** 2 - 1) * b * b) - r
            j = x.argmin(1)
            c = np.arange(len(m))
            x = x[c, j]
            d[m] = smin(d[m], x, self.melt)
            u = x < best[m]
            mu, c, j = m[u], c[u], j[u]
            best[mu], k[mu], w[mu] = x[u], i, a[c, j] / r[c, j]
            al[mu] = g[j] + h[c, j] * (g[j + 1] - g[j])
            t[mu] = al[mu] / g[-1]
        return d, k, t, al, w

    def sdf(self, P):
        return self.near(P)[0]

    def _s(self, P):
        """Combed lines: broad and fine ones across each lock, all running together at its tip."""
        _, k, t, al, w = self.near(P)
        ph, x = (k * 2.399).astype(F), np.clip(w, -1.4, 1.4)
        wob = vnoise(np.stack([al * 34, ph * 5, x * .6], 1).astype(F), 1., self.seed) - .5
        s = .50 * (.5 + .5 * np.sin(x * 5.5 + ph + 1.6 * wob)) + .34 * (.5 + .5 * np.sin(x * 12.5 + ph * 1.7 + 2.4 * wob)) + .16 * (.5 + .5 * np.sin(x * 23 + ph * 2.3 + 3 * wob))
        return k, t, s.astype(F), np.abs(x)

    def relief(self, P):
        _, t, s, _ = self._s(P)
        return .0017 * s * step(1.0, .8, t)

    def paint(self, dark, light, rough=.60, tips=.40, grey=None):
        def f(c):
            k, t, s, x = self._s(c.P)
            tone = _RND[(k * 7919 + self.seed * 31) & 0xffff]
            col = mix(dark * .70, dark * 1.30, step(.0, .45, t) * .6 + .4 * tone)
            col = mix(col, light, step(.30, 1.0, t + .30 * (tone - .5)) * tips * (.35 + .65 * s))
            col = col * (.70 + .50 * s)[:, None] * (1 - .42 * step(.55, 1.05, x))[:, None]               # shade where one lock dives under the next
            if grey is not None:
                col = mix(col, hexc("#A9A29A"), grey(c.P) * (.35 + .65 * s) * step(.2, .8, tone))
            under = (k < 0)[:, None]
            return dict(col=np.where(under, dark * .50, mix(col, light, c.edge * .12)).astype(F), rough=np.where(k < 0, .8, rough - .15 * s * step(.1, .4, t)).astype(F))
        return f


def tash(C, R, seed, rows, droop=34, fat=.34, flare=.010):
    """Locks of a moustache. C, R: middle line and thickness of one half (x > 0). rows: (start 0..1, length 0..1, locks round it)."""
    rnd, out = random.Random(seed), []
    ln = np.linspace(0, 1, len(C))
    at = lambda s: A(*[np.interp(s, ln, C[:, i]) for i in range(3)])
    for sd in (1, -1):
        for n_, (s0, L, n) in enumerate(rows):
            for i in range(n):
                f0 = 82 - 160 * (i + .5) / n + rnd.uniform(-8, 8)
                a0, a1 = max(0, s0 + rnd.uniform(-.05, .05)), min(rnd.uniform(.88, 1), s0 + L * rnd.uniform(.80, 1.15))
                dr, r, pts = droop * rnd.uniform(.4, 1.4), 0, []
                for p in np.linspace(0, 1, 5):
                    s = a0 + (a1 - a0) * p
                    c, tg = at(s), at(min(s + .04, 1)) - at(max(s - .04, 0))
                    tg = tg / norm(tg[None])[0]
                    o = (c - A(0, .02, c[2])) / norm((c - A(0, .02, c[2]))[None])[0]
                    o = o - tg * (o @ tg)
                    o = o / norm(o[None])[0]
                    up = np.cross(o, tg)
                    up = up * F(1 if up[2] > 0 else -1)
                    a, rr = math.radians(f0 - dr * p), np.interp(s, ln, R)
                    r = max(r, rr)
                    x = c + (o * F(math.cos(a)) + up * F(math.sin(a))) * F(rr * (.74 + .09 * n_ + .10 * (i % 2))) + (o * F(.5) - up * F(.6 if f0 < 20 else -.2)) * F(flare * p ** 3 * rnd.uniform(.3, 1.3))
                    pts.append((float(x[0]) * sd, float(x[1]), float(x[2])))
                    if p == .5:
                        mid = (float(o[0]) * sd, float(o[1]), float(o[2]) + .6 * math.sin(a))
                out.append((pts, r * fat * rnd.uniform(.82, 1.15), mid))
    return out


def scalp(base_, rows, seed=1, axis=0.):
    """Locks lying on a head. rows: (azimuths in degrees, 0 = nose and 180 = nape, z at the root, length, swing in degrees, radius, lift at the tip)."""
    rnd, out, ts = random.Random(seed), [], np.linspace(.40, .05, 351)
    for az, z0, L, sw, r, lift in rows:
        for a in az:
            a0, l, w = a + rnd.uniform(-3, 3), L * rnd.uniform(.78, 1.22), sw * rnd.uniform(.3, 1.6) * rnd.choice((1, 1, 1, -.7))
            z, pts = z0 + rnd.uniform(-.010, .010), []
            for p in np.linspace(0, 1, 5):
                b = math.radians(a0 + w * p ** 1.5)
                ds = A(math.sin(b), -math.cos(b), 0)
                h = z - l * p
                hit = ts[np.argmax(base_((ds[None] * ts[:, None] + A(0, axis, h)).astype(F)) < 0)]
                x = ds * F(hit + .0015 + lift * p ** 2) + A(0, axis, h)
                pts.append(tuple(float(v) for v in x))
                if p == .5:
                    mid = tuple(float(v) for v in ds)
            out.append((pts, r * rnd.uniform(.80, 1.18), mid))
    return out


def stubble(f, P, thick, back, front, y0=-.046):
    """Short hair between the locks: thins out to nothing at a ragged lower edge."""
    y, z = P[:, 1], P[:, 2]
    a = np.arctan2(P[:, 0], -y)
    rag = .016 * (vnoise(np.stack([a * 7, a * 0, a * 0], 1), 1., 3) - .5) + .012 * (vnoise(np.stack([a * 30, a * 0, a * 0], 1), 1., 5) - .5)
    low = mix(np.full(len(P), front, F), np.full(len(P), back, F), step(.0, .06, y)) + rag
    fr = y0 - y - .30 * np.clip(z - 1.58, 0, 1) + .6 * rag
    return np.maximum(f.base(P) - F(thick) * step(-.001, .030, z - low) * step(.001, -.016, fr), np.maximum(fr, low - z))


def brow_locks(f, pts, thick, seed, lift=0., n=13, flat=1.35, wd=.0085):
    """f.brows() as an under layer with separate locks combed up and outward over it. -> (sdf, relief), paint maker"""
    rnd, C, out = random.Random(seed), curve(pts, 6), []
    ln = np.linspace(0, 1, len(C))
    for sd in (1, -1):
        for i in range(n):
            s0 = .90 * i / (n - 1) + rnd.uniform(-.03, .03)
            a0, a1 = max(0, s0 - .06), min(1.04, s0 + rnd.uniform(.26, .42))
            v0, v1 = rnd.uniform(-.75, .05), rnd.uniform(.35, 1.0) if i % 3 else rnd.uniform(-.5, .2)
            q = []
            for p in np.linspace(0, 1, 5):
                x, z, h = [float(np.interp(a0 + (a1 - a0) * p, ln, C[:, k])) for k in range(3)]
                z += h * (v0 + (v1 - v0) * p) + (lift * min(max((x - .03) / .07, 0), 1) if sd > 0 else 0)
                y = float(on_front(f.base, [(x, z)])[0][1])
                q.append((sd * x, y - thick * (.42 + .22 * math.sin(math.pi * p)), z))
            out.append((q, max(.0045, .62 * float(np.interp(s0 + .1, ln, C[:, 2]))) * rnd.uniform(.85, 1.15), (0, -1, .25)))
    M = Mane(out, flat, 330, seed)
    low = f.brows(pts, thick * .62, wd, lift=lift)[0]
    return (lambda P: np.minimum(M.sdf(P), low(P)), M.relief), M.paint


def lid_corners(E, er, l0, l1, low, te=.027, both=True):
    """Lets the lids meet at both ends of the eye: face() leaves the outer end open, and from the side the eyeball stood there as a pale block."""
    k0 = (l0 + low) / (2 * te * te)

    def f(q, d):
        p = q - A(*E)
        t, z = p[:, 0], p[:, 2]
        k = np.where((t > 0) | both, k0, 3).astype(F)
        gap = np.maximum(np.maximum(z - (l0 + l1 * t - k * t * t), k * t * t - low - .04 * t - z), p[:, 1] + .012)
        return smin(d, smax(np.maximum(sphere(q, E, er + .0066), -sphere(q, E, er - .003)), -gap, .004), .010)
    return f


def stiff(ch, name, to, k):
    """Part `name` follows bone `to` for the share k and the cloth under it for the rest."""
    old = ch._weights

    def f(p, V, T_):
        W = old(p, V, T_)
        if p.name == name:
            W = W * F(1 - k)
            W[:, ch.bones.index(PRE + to)] += F(k)
        return W
    ch._weights = f


def folded(U, lab, G=700):
    """Pairs of faces of one chart that lie on the same texels. Every chart is looked at on its own sheet of G texels."""
    out = []
    order = np.argsort(lab, kind="stable")
    for f in np.split(order, np.where(np.diff(lab[order]))[0] + 1):
        if len(f) < 3:
            continue
        q = U[f] - U[f].reshape(-1, 2).min(0)
        q = q * F(G / max(float(q.max()), 1e-9))
        own = np.full((G + 1, G + 1), -1, np.int32)
        for i, t in zip(f, q):
            a, b = np.floor(t.min(0)).astype(int), np.ceil(t.max(0)).astype(int) + 1
            d = (t[1, 0] - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (t[1, 1] - t[0, 1])
            if abs(d) < 2:
                continue
            x, y = np.arange(a[0], b[0])[None] + .5, np.arange(a[1], b[1])[:, None] + .5
            u = ((x - t[0, 0]) * (t[2, 1] - t[0, 1]) - (t[2, 0] - t[0, 0]) * (y - t[0, 1])) / d
            v = ((t[1, 0] - t[0, 0]) * (y - t[0, 1]) - (x - t[0, 0]) * (t[1, 1] - t[0, 1])) / d
            s = own[a[1]:b[1], a[0]:b[0]]
            m = ((u > .04) & (v > .04) & (u + v < .96))[:s.shape[0], :s.shape[1]]
            out += [(int(k), int(i)) for k in np.unique(s[m]) if k >= 0]
            s[m] = i
    return out


def unfold(ch, rounds=8):
    """The kit's charts can fold over themselves in deep shapes (under a nose, behind a lid); two places then share texels and one shows
    the other's paint as hard-edged splinters. Tries the unwrap, cuts the folded faces out into charts of their own, tries again."""
    seams = ch._seams

    def f(me, nf, pid):
        seams(me, nf, pid)
        fv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", fv)
        T_ = fv.reshape(-1, 3)[:nf]
        co = np.empty(len(me.vertices) * 3, F)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        n = np.cross(co[T_[:, 1]] - co[T_[:, 0]], co[T_[:, 2]] - co[T_[:, 0]])
        fe = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("edge_index", fe)
        fe = fe.reshape(-1, 3)[:nf]
        U0 = np.empty(len(me.loops) * 2, F)
        me.uv_layers["UVMap"].data.foreach_get("uv", U0)
        for r in range(rounds):
            seam = np.zeros(len(me.edges), bool)
            me.edges.foreach_get("use_seam", seam)
            lab = np.arange(nf)                                                                    # charts
            while True:
                m = np.full(len(me.edges), 1 << 30)
                np.minimum.at(m, fe.ravel(), np.repeat(lab, 3))
                new = np.minimum(lab, np.where(seam[fe], 1 << 30, m[fe]).min(1))
                if (new == lab).all():
                    break
                lab = new
            me.uv_layers["UVMap"].data.foreach_set("uv", U0)                                      # a chart that cannot be unwrapped keeps single triangles
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
            bpy.ops.object.mode_set(mode="OBJECT")
            U = np.empty(len(me.loops) * 2, F)
            me.uv_layers["UVMap"].data.foreach_get("uv", U)
            bad = [(a, b) for a, b in folded(U.reshape(-1, 3, 2)[:nf], lab) if lab[a] == lab[b]]          # charts are placed apart later on
            print("[G50] folded pairs, round %d: %d in %d charts" % (r, len(bad), len(np.unique(lab))), flush=True)
            if not bad:
                break
            mean = np.zeros((nf, 3), F)
            np.add.at(mean, lab, n)
            off = (n * mean[lab]).sum(1) / (norm(n) * norm(mean[lab]) + F(1e-20))
            cut = np.zeros(nf, bool)
            for a, b in bad:
                if not (cut[a] or cut[b]):
                    cut[a if off[a] < off[b] else b] = True                                        # the one turned away from its chart
            c0, c1 = np.zeros(len(me.edges), bool), np.zeros(len(me.edges), bool)
            c1[fe[cut].ravel()] = True
            c0[fe[~cut].ravel()] = True
            me.edges.foreach_set("use_seam", seam | (c0 & c1))
        me.uv_layers["UVMap"].data.foreach_set("uv", U0)
    ch._seams = f


def slim(ch, big, small, keys=("head", "brows", "moustache", "cap", "hat", "shirt", "pants", "aviators")):
    """Triangle budget: one factor for the large, seen parts and one for the small things."""
    for p in ch.parts:
        p.tris = int(p.tris * (big if p.name in keys else small))


def guard_hands(ch, SK, seed=5, nail=hexc("#E3B79A"), red=.30, hairy=0., hair=hexc("#3A241A"), extra=None, relief=None, tris=4300, puff=0.):
    """V3's forearms and hands (they hang here, so 'back of the hand' is measured, not +z)."""
    J = ch.J
    fin = ("Thumb",) + FINGERS
    BACK, SIDE, TIP = {}, {}, {}
    unit = lambda v: (v / np.sqrt((v ** 2).sum())).astype(F)
    for s, k in (("Left", 1), ("Right", -1)):
        n = np.cross(J[s + "HandMiddle3"] - J[s + "HandMiddle1"], J[s + "HandIndex1"] - J[s + "HandPinky1"])
        BACK[s], SIDE[s] = unit(n if n[0] * k > 0 else -n), unit(J[s + "HandIndex1"] - J[s + "HandPinky1"])
        for f in fin:
            j = J["%sHand%s3" % (s, f)]
            d = unit(j - J["%sHand%s2" % (s, f)])
            own = [i for i, b in enumerate(ch.bones) if b.startswith(PRE + "%sHand%s" % (s, f))]
            q = ch.v3_co[ch.v3_w[:, own].sum(1) > .6]
            al = (q - j) @ d
            up = BACK[s] if f != "Thumb" else unit(BACK[s] * F(.6) + SIDE[s] * F(.8))
            up = unit(up - d * (up @ d))
            TIP[s, f] = (q[al > al.max() - .010].mean(0) + d * F(.004), d, up, np.cross(d, up))

    def nails(P):
        for (s, f), (t, d, up, sd) in TIP.items():
            i = np.where(norm(P - t) < .035)[0]
            if len(i):
                q = P[i] - (t - d * F(.010))
                yield i, np.hypot((q @ d) / .0100, (q @ sd) / .0088), (q @ up > .002) & (norm(q) < .03), (q @ d) / F(.0100)

    def paint(c):
        P = c.P
        col, gloss = skin(c, SK, seed), np.zeros(len(P), F)
        for s in ("Left", "Right"):
            for f in fin:
                for i in (1, 2, 3):
                    col = mix(col, hexc("#B5583C"), step(.030, .006, norm(P - J["%sHand%s%d" % (s, f, i)])) * red)
                col = mix(col, hexc("#C0634A"), step(.035, .005, norm(P - TIP[s, f][0])) * red * 1.1)
        for i, e, on, al in nails(P):
            nc = mix(nail, nail * F(1.12) + F(.05), np.maximum(bell(al, -.95, .30), step(.72, .84, al)) * .75)
            in_ = step(1.03, .97, e) * on
            col[i] = mix(col[i], nc, in_ * .95)
            gloss[i] = np.maximum(gloss[i], in_)
            col[i] = mix(col[i], SK * .45, bell(e, 1.12, .10) * on * .8)
        if hairy:
            w = P + .02 * (vnoise(P, 25, 5)[:, None] - .5)
            hr = step(.80, .95, ridged(w @ rotm(0, 35, 0), (330, 330, 70), 18)) * step(.50, .56, P[:, 2])
            col = mix(col, hair, hr * hairy)
        r = dict(col=grime(col, c, np.full(len(P), .08, F), SK * .5, 30), rough=.52 - .27 * gloss)
        return extra(c, r) if extra else r

    def detail(P):
        h = .0003 * vnoise(P, 260, 1)
        v = ridged(P + .02 * (vnoise(P, 18, 4)[:, None] - .5), (26, 26, 8), 9)
        h = h + .0012 * step(.90, .99, v) * step(.44, .52, P[:, 2])                                            # veins
        for s in ("Left", "Right"):
            for f in FINGERS:
                for i in (1, 2, 3):
                    j = J["%sHand%s%d" % (s, f, i)]
                    k = np.where(norm(P - j) < .028)[0]
                    if not len(k):
                        continue
                    a, b = (i, i + 1) if i < 3 else (i - 1, i)
                    ax = unit(J["%sHand%s%d" % (s, f, b)] - J["%sHand%s%d" % (s, f, a)])
                    q = P[k] - j
                    al, y = q @ ax, (q @ np.cross(ax, BACK[s])) / F(.013)
                    m = (q @ BACK[s] > 0) * step(1.25, .6, np.abs(y))
                    for o, w in ((0, 1.), (.0042, .7), (-.0042, .7)):
                        h[k] -= m * F(.00042 * w) * bell(al - o * (1 + .5 * y * y) + .0012 * (vnoise(P[k], 170, 7) - .5), 0, .0007)
                w0 = J[s + "Hand"]
                b_ = J["%sHand%s1" % (s, f)]
                a_ = w0 + (b_ - w0) * F(.35)
                ba, pa = b_ - a_, P - a_
                t = np.clip(pa @ ba / F(ba @ ba), 0, 1)
                q = pa - t[:, None] * ba
                h = h + .0011 * bell(q @ np.cross(unit(ba), BACK[s]), 0, .0042) * step(0, .35, t) * step(1., .7, t) * (q @ BACK[s] > 0) * (norm(q) < .05)
        for i, e, on, al in nails(P):
            h[i] += on * (.0007 * step(1.04, .94, e) - .0009 * bell(e, 1.12, .09))
        return h + relief(P) if relief else h
    ch.add_v3_arms(paint, None, detail, wrist=(-2, -1), puff=puff, tris=tris)
    return NS(BACK=BACK, SIDE=SIDE)


def bracelet(ch, side, t, half=.011, th=.0045):
    """A band round the forearm at t (0 elbow, 1 wrist), shaped by V3's arm. -> sdf, frame (across, out of the back of the hand, along)."""
    a, b = ch.J[side + "ForeArm"], ch.J[side + "Hand"]
    v = (b - a) / np.sqrt(((b - a) ** 2).sum())
    c = a + (b - a) * F(t)
    own = ch.v3_w[:, [i for i, n in enumerate(ch.bones) if side in n and ("ForeArm" in n or n.endswith("Hand"))]].sum(1) > .5
    q = ch.v3_co[own] - c
    q = q[(np.abs(q @ v) < .016) & (norm(q) < .12)]
    bk = np.cross(ch.J[side + "HandMiddle3"] - ch.J[side + "HandMiddle1"], ch.J[side + "HandIndex1"] - ch.J[side + "HandPinky1"])
    bk = bk if bk[0] * (1 if side == "Left" else -1) > 0 else -bk
    bk = bk - v * (bk @ v)
    bk = (bk / np.sqrt((bk ** 2).sum())).astype(F)
    sd = np.cross(bk, v).astype(F)
    m = np.array([(q @ sd).min() + (q @ sd).max(), (q @ bk).min() + (q @ bk).max()]) / 2
    qx, qy = q @ sd - F(m[0]), q @ bk - F(m[1])
    ang, rad = np.arctan2(qy, qx), np.hypot(qx, qy)
    grid = np.linspace(-math.pi, math.pi, 25)
    pro = np.array([rad[np.abs((ang - g + math.pi) % TAU - math.pi) < .30].max(initial=0) for g in grid])
    pro = np.where(pro > 0, pro, np.median(rad)) + .0015
    ry = float(np.interp(math.pi / 2, grid, pro))
    B = np.stack([sd, bk, v.astype(F)], 1)
    c = c + sd * F(m[0]) + bk * F(m[1])
    loc = lambda P: (P - c) @ B

    def ring(P):
        e = loc(P)
        r = np.hypot(e[:, 0], e[:, 1]) - np.interp(np.arctan2(e[:, 1], e[:, 0]), grid, pro).astype(F)
        return smax(np.abs(r - th * .4) - th, np.abs(e[:, 2]) - half, .003)
    return NS(ring=ring, loc=loc, c=c, ry=ry, B=B)


def watch(ch, side, t, strap, face_, rim=GOLD, r=.0235):
    w = bracelet(ch, side, t)
    q = lambda P: w.loc(P) - A(0, w.ry + .008, 0)
    dial = lambda P: (lambda e: smax(np.hypot(e[:, 0], e[:, 2]) - r, np.abs(e[:, 1]) - .0065, .003))(q(P))

    def p(c):
        e = q(c.P)
        d = np.hypot(e[:, 0], e[:, 2])
        m = metal(c, rim, rim * .5, np.clip(rim * 1.5, 0, 1))
        on = step(r * .80, r * .76, d) * (e[:, 1] > .003)
        a = np.arctan2(e[:, 0], e[:, 2])
        f = mix(np.broadcast_to(face_, (len(d), 3)), hexc("#1A1820"), step(.35, .25, np.abs((a / TAU * 12) % 1 - .5) * -2 + 1) * bell(d, r * .64, .0014))
        hd = polyline(e[:, [0, 2]], [(.002, r * .55), (0, 0), (r * .36, -.004)])[0]
        f = mix(f, hexc("#1A1820"), step(.0013, .0007, hd))
        f = mix(f, A(1, 1, 1), bell(e[:, 0] + e[:, 2] * .8, .006, .0018) * .45)
        return dict(col=mix(m["col"], f, on), rough=mix(m["rough"], F(.12), on), metal=.85 * (1 - on))
    lo, hi = w.c - .112, w.c + .112
    many(ch, "watch", [(w.ring, strap), (dial, p)], (tuple(lo), tuple(hi)), 420, None, .0024, cast=False, hide=False, uv=1.4, carry=False)


# ================================================================================================ shared: things on a belt (q: side, outward, up)
def radio_items(led=hexc("#FF5A35")):
    def f(q):
        d = box(q, (0, .026, -.020), (.033, .021, .070), .009)
        d = np.minimum(d, box(q, (0, .045, -.004), (.025, .006, .030), .004))
        d = np.minimum(d, cone(q, (.019, .024, .045), (.021, .022, .165), .0085, .0055))
        d = np.minimum(d, np.maximum(cone(q, (-.012, .024, .045), (-.012, .024, .066), .0100, .0092) + .0008 * np.sin(np.arctan2(q[:, 0] + .012, q[:, 1] - .024) * 14), -9))
        return np.minimum(d, box(q, (-.0345, .026, .010), (.004, .009, .018), .003))                              # talk button

    def p(c, q):
        col = mix(hexc("#26282D"), hexc("#74777E"), np.clip(c.edge * .9, 0, 1) * (.4 + .6 * vnoise(c.P, 120, 3)))
        gr = (np.abs(q[:, 0]) < .020) & (q[:, 1] > .047) & (q[:, 2] > -.028) & (q[:, 2] < .006)
        col = mix(col, hexc("#0A0A0B"), step(.30, .20, np.abs((q[:, 2] / .0068) % 1 - .5)) * gr * .95)
        dp = (np.abs(q[:, 0] - .002) < .016) & (np.abs(q[:, 2] - .016) < .0065) & (q[:, 1] > .047)
        col = mix(col, mix(hexc("#8FA64A"), hexc("#26301A"), step(.55, .65, vnoise(q, (330, 1, 140), 3))), dp * 1.)
        col = mix(col, led, step(.0052, .0040, norm(q - A(.006, .030, .050))))
        col = mix(col, hexc("#C8452E"), step(.004, .002, np.abs(q[:, 0] + .0385)) * (np.abs(q[:, 2] - .010) < .015))
        return dict(col=col, rough=.50)
    hol = lambda q: np.maximum(box(q, (0, .020, -.055), (.040, .035, .048), .010), -box(q, (0, .026, -.0), (.034, .0225, .080), .006))
    strap = lambda q: smax(np.abs(box(q, (0, .026, -.02), (.036, .024, .073), .010)) - .0028, np.abs(q[:, 0]) - .0085, .002)
    return [(f, p), (hol, stitched_leather()), (strap, stitched_leather())]


def stitched_leather(b=hexc("#33251D"), light=hexc("#94704E"), th=hexc("#C9A66B"), seed=6):
    def p(c, q):
        col = leather(c, b, light, seed)
        e = np.minimum(np.abs(np.abs(q[:, 0]) - .032), np.abs(q[:, 2] + .094))
        return dict(col=mix(col, th, stitches(e, q[:, 0] + q[:, 2], .009, .0011) * (q[:, 1] > .040) * .8), rough=.52)
    return p


def pouch_items(b=hexc("#33251D")):
    """Holster with the yellow grip of a stun gun in it."""
    hol = lambda q: smin(box(q, (0, .028, -.045), (.040, .028, .062), .014), box(q, (0, .028, -.100), (.026, .020, .022), .012), .03)
    flap = lambda q: smax(np.abs(box(q, (0, .028, -.043), (.043, .0315, .064), .015)) - .0032, np.maximum(-.020 - q[:, 2], np.abs(q[:, 0]) - .015), .003)
    stud = lambda q: smax(np.hypot(q[:, 0], q[:, 2] + .006) - .0085, np.abs(q[:, 1] - .064) - .004, .002)
    grip = lambda q: smin(box(q, (0, .030, .030), (.017, .021, .040), .009, rotm(-16, 0, 0)), box(q, (0, .038, .020), (.021, .024, .014), .006), .006)
    grp = lambda c, q: dict(col=mix(mix(hexc("#D9A21E"), hexc("#FFE07A"), c.edge * .7), hexc("#1E1C1C"), step(.5, .4, np.abs((q[:, 2] / .0105) % 1 - .5) * 2) * (q[:, 2] > .032) * (np.abs(q[:, 0]) > .010)), rough=.45)

    def lp(c, q):
        col = leather(c, b, hexc("#94704E"), 8)
        e = np.abs(np.abs(q[:, 0]) - .031)
        return dict(col=mix(col, hexc("#C9A66B"), stitches(e, q[:, 2], .009, .0011) * (q[:, 1] > .045) * .8), rough=.5)
    return [(hol, lp), (grip, grp), (flap, lp), (stud, tint(metal))]


def key_items(n=5):
    ring = lambda q: np.minimum(torus(q, (0, .016, -.046), .025, .0034, rotm(90, 0, 0)), box(q, (0, .012, -.010), (.010, .006, .026), .004))
    out = [(ring, lambda c, q: dict(leather(c, hexc("#33251D")) * 0 + 0, ) if False else (lambda m, l, t: dict(col=mix(m["col"], l, t), rough=mix(m["rough"], F(.5), t), metal=.85 * (1 - t)))(metal(c, **STEEL), leather(c, hexc("#33251D")), step(.0, .004, q[:, 2] + .024)))]
    kinds = ((-30, .064, STEEL), (-13, .082, {}), (3, .070, STEEL), (17, .092, {}), (33, .060, STEEL))
    for i, (a, l, m) in enumerate(kinds[:n]):
        R = rotm(0, a, 0)

        def f(q, R=R, l=l, i=i):
            r = (q - A(0, .016 + .0052 * (i - 2) * .8, -.068)) @ R
            k = np.maximum(np.maximum(np.hypot(r[:, 0], r[:, 2] + .012) - .0170, .0062 - np.hypot(r[:, 0], r[:, 2] + .008)), np.abs(r[:, 1]) - .0024)
            k = np.minimum(k, box(r, (0, 0, -.012 - l / 2), (.0054, .0024, l / 2), .001))
            k = np.minimum(k, box(r, (.008, 0, -.010 - l), (.0085, .0024, .0042), .001))
            return np.minimum(k, box(r, (.007, 0, .002 - l), (.0068, .0024, .0034), .001))
        out.append((f, tint(metal, **m)))
    return out


def cuff_items():
    """Handcuffs over the belt."""
    f = lambda q: np.minimum(np.minimum(smax(np.abs(np.hypot(q[:, 0] + .012, q[:, 2] + .045) - .031) - .0055, np.abs(q[:, 1] - .014) - .0045, .002),
                                        smax(np.abs(np.hypot(q[:, 0] - .014, q[:, 2] + .060) - .031) - .0055, np.abs(q[:, 1] - .026) - .0045, .002)),
                             np.minimum(box(q, (-.012, .014, -.012), (.013, .007, .010), .003), box(q, (.014, .026, -.027), (.013, .007, .010), .003)))
    loop_ = lambda q: smax(np.abs(box(q, (0, .012, .0), (.012, .014, .030), .006)) - .003, np.abs(q[:, 0]) - .011, .002)
    return [(f, tint(metal, **STEEL)), (loop_, stitched_leather())]


def baton_items(L=.30):
    """Turned wooden stick in a leather ring."""
    def f(q):
        z = q[:, 2]
        r = np.hypot(q[:, 0], q[:, 1] - .030)
        R = .0165 - .0025 * step(.0, .05, z) + .0045 * bell(z, .012, .006) - .0022 * (np.abs(((z - .02) / .013) % 1 - .5) < .22) * (z > .025) * (z < .085)
        return smax(r - R, np.abs(z + L / 2 - .10) - L / 2, .010) * .8
    ring = lambda q: np.minimum(torus(q, (0, .030, -.004), .0225, .0050), box(q, (0, .006, .010), (.014, .005, .026), .004))

    def p(c, q):
        g = vnoise(q, (190, 190, 12), 4)
        col = mix(hexc("#4A2A18"), hexc("#8A5630"), step(.3, .7, g))
        col = mix(col, hexc("#C08A54"), np.clip(c.edge, 0, 1) * .5 + step(.72, .85, vnoise(q, (60, 60, 200), 7)) * .5)
        return dict(col=mix(col, hexc("#241510"), (q[:, 2] > .025) * (q[:, 2] < .085) * .45), rough=.38)
    return [(f, p), (ring, stitched_leather())]


def board_items():
    """Clipboard hanging from the belt by its clamp, with a pencil."""
    bd = lambda q: box(q, (0, .018, -.090), (.066, .0050, .092), .004)
    pg = lambda q: np.minimum(box(q, (.003, .0245, -.096), (.057, .0030, .080), .001), box(q, (.001, .0268, -.090), (.054, .0014, .074), .001, rotm(0, 3, 0)))
    cl = lambda q: np.minimum(box(q, (0, .028, -.008), (.030, .0085, .0130), .004), box(q, (0, .004, .012), (.012, .0170, .0220), .004))
    pc = lambda q: np.minimum(cone(q, (.074, .022, -.118), (.074, .022, -.035), .0052, .0052), cone(q, (.074, .022, -.134), (.074, .022, -.118), .0008, .0052))

    def pp(c, q):
        col = hexc("#F2EBD6") * (1 - .08 * vnoise(c.P, 40, 4))[:, None]
        ln = (q[:, 2] + .040) / .0125
        row = np.floor(ln)
        on = (row < 0) * (row > -11) * (q[:, 1] > .024)
        wob = .0012 * (vnoise(q, (260, 1, 90), 5) - .5) * 2
        ink = step(.0016, .0008, np.abs((ln % 1 - .5) * .0125 + wob)) * (q[:, 0] < .044 - .020 * np.abs(np.sin(row * 2.3))) * (q[:, 0] > -.030) * step(.30, .36, vnoise(q, (210, 1, 1), 8))
        col = mix(col, hexc("#4C5870"), ink * on * .85)
        bx = np.maximum(np.abs(q[:, 0] + .040), np.abs((ln % 1 - .5) * .0125))
        col = mix(col, hexc("#5A3A2E"), step(.0010, .0004, np.abs(bx - .0036)) * on)
        tk = polyline(np.stack([q[:, 0] + .040, (ln % 1 - .5) * .0125], 1), [(-.004, .0), (-.001, -.003), (.005, .005)])[0]
        col = mix(col, hexc("#B8322A"), step(.0014, .0007, tk) * (np.sin(row * 5.1) > -.2) * on)
        d = np.hypot(q[:, 0] - .022, q[:, 2] + .140)
        col = mix(col, hexc("#A87848"), bell(d, .019, .0016) * (q[:, 1] > .024) * (.4 + .6 * vnoise(q, 60, 3)) * .7)      # mug ring
        return dict(col=col, rough=.85)
    pen = lambda c, q: dict(col=np.where((q[:, 2] < -.120)[:, None], np.where((q[:, 2] < -.130)[:, None], hexc("#26242A"), hexc("#E6C295")), np.where((q[:, 2] > -.045)[:, None], hexc("#D8706E"), hexc("#E0A82A"))), rough=.5)
    return [(bd, lambda c, q: dict(col=wood(c, hexc("#8A5A34"), 2, 3), rough=.6)), (pg, pp), (cl, tint(metal, **STEEL)), (pc, pen)]


# ================================================================================================ GUARD 1: fat, short, furious
def gardiyan():
    ch = Character("Guard_G50_2", rig="guard")
    SK, RED = hexc("#D39B7C"), hexc("#C04A36")
    BLUE, BLUE_LT, BLUE_DK, TH = hexc("#34689F"), hexc("#6F9FCC"), hexc("#173558"), hexc("#A9C8E4")
    NAVY, NAVY_LT, NAVY_DK = hexc("#263C60"), hexc("#54719C"), hexc("#111C30")
    TIE_, TIE_LT = hexc("#1E2130"), hexc("#4A4F66")
    HAIR, HAIR_LT = hexc("#4A2A1A"), hexc("#9A6238")
    AR = Arms(ch, (.128, .126, .118, .112, .104))
    CU = (.90, 1.20)
    BZ0 = .512

    # ---- body
    def torso(P):
        q = mx(P)
        d = smin(ell(q, (0, -.035, .715), (.350, .375, .300)), ell(q, (0, .045, .930), (.300, .235, .200)), .10)
        d = smin(d, cone(q, (.09, .062, 1.010), (.385, .082, .980), .128, .124), .07)
        return smin(d, ell(q, (0, .055, 1.080), (.190, .160, .100)), .05)

    def legs(P):
        q = mx(P)
        d = chain(q, [(.140, -.005, .455), (.186, -.006, .285), (.199, .022, .120)], (.158, .130, .112), .05)
        d = smin(d, ell(q, (0, .005, .490), (.285, .262, .150)), .05)
        d = smin(d, ell(q, (.110, .125, .475), (.145, .140, .125)), .05)                                     # seat
        return smax(d, -np.maximum(np.maximum(P[:, 2] - .305, q[:, 0] - .040), -9), .045)

    solid0 = lambda P: smin(torso(P), AR.tube(P), .06)
    BT = [.965, .885, .800, .712, .630, .560]                                                               # buttons
    by = [front(torso, 0, z, -.7)[0] for z in BT]

    def pull(P):
        """How the shirt fights the belly."""
        z = P[:, 2]
        f = 0
        for i, z0 in enumerate(BT[2:]):
            f = f + .0085 * fan(P, by[i + 2], (0, 2), 6, .085, i) * step(.05, -.05, P[:, 1])
        q = mx(P)
        f = f + .0100 * fan(q, (.345, 0, .900), (0, 2), 8, .10, 9) * (np.abs(P[:, 1]) < .30)                  # armpit
        f = f + .0085 * rumple(P, (4, 4, 17), 12) * bell(z, .585, .050)                                       # rolls over the belt
        return f + .0060 * rumple(P, (5, 5, 12), 21) * step(.0, .10, P[:, 1]) * step(.55, .65, z)

    def gap(P):
        """> 0 where the button strip is forced open between two buttons."""
        z = P[:, 2]
        g = np.full(len(P), -1, F)
        for a, b, w in ((BT[2], BT[3], .012), (BT[3], BT[4], .021), (BT[4], BT[5], .013)):
            t = (z - (a + b) / 2) / ((a - b) / 2 * .80)
            g = np.maximum(g, w * np.sqrt(np.clip(1 - t * t, 0, 1)) - np.abs(P[:, 0] - .003) - .0005)
        return np.where(P[:, 1] < 0, g, -1)

    NC = lambda P, r=0.: cone(P, (0, .060, 1.02), (0, .015, 1.26), .172 + r, .205 + r)

    def shirt(P):
        d = smin(torso(P) - F(.010) - pull(P), AR.sleeve(P, *CU, .012, .017, 1), .055)
        d = d + .013 * step(-.0015, .0015, gap(P)) - .0045 * bell(np.abs(P[:, 0] - .003), .020, .012) * step(-.02, .0, gap(P)) * (P[:, 1] < 0)
        d = smax(d, .470 - P[:, 2], .01)
        return smax(d, -NC(P, -.030), .010)
    sh0 = lambda P: smin(torso(P) - F(.012), AR.tube(P, .002), .055)

    # epaulettes, pockets, collar
    EA, EB = A(.165, .055, 1.140), A(.405, .083, 1.100)
    ev = (EB - EA) / np.sqrt(((EB - EA) ** 2).sum())
    eu = lambda P: ((mx(P) - EA) @ ev, P[:, 1] - .056 - .10 * (np.abs(P[:, 0]) - .165))

    def ep_reg(P):
        u, w = eu(P)
        return np.maximum(np.maximum(-u, u - .215), np.maximum(np.abs(w) - .034 + .010 * step(.05, 0, u), 1.03 - P[:, 2]))
    epaul = sheet(sh0, ep_reg, .0095, .0065)
    PKx = .172
    PK = [(-.066, .046), (.066, .046), (.064, -.058), (.044, -.074), (-.044, -.074), (-.064, -.058)]
    FL = [(-.071, .054), (.071, .054), (.071, .020), (0, -.008), (-.071, .020)]
    pku = lambda P: np.stack([np.abs(P[:, 0]) - PKx, P[:, 2] - .862], 1)
    frt = lambda P, d: np.maximum(d, P[:, 1] + .02)
    pocket = sheet(sh0, lambda P: frt(P, polygon(pku(P), PK)), .007, .0060, .004)
    flap = lambda P: smax(np.abs(sh0(P) - F(.0150) - .006 * step(.02, -.01, pku(P)[:, 1])) - F(.0042), frt(P, polygon(pku(P), FL)), .004)
    CP = [(.016, 1.118), (.100, 1.180), (.215, 1.145), (.178, 1.005), (.058, 1.040)]
    cb = lambda P: smin(torso(P) - F(.010), NC(P, -.020), .03)
    collar = lambda P: smax(np.abs(cb(P) - F(.011)) - F(.0068), np.minimum(np.maximum(polygon(mx(P)[:, [0, 2]], CP), P[:, 1] + .01), np.maximum(np.abs(P[:, 2] - 1.150) - .036, .0 - P[:, 1])), .006)

    TW = lambda z: np.interp(z, [.752, .800, .95, 1.055, 1.10], [.003, .056, .046, .024, .032]).astype(F)
    tie = lambda P: smax(sh0(P) - F(.0165) - .005 * bell(P[:, 0], .0, .016) - .003 * bell(P[:, 0], .018, .008) * step(.98, 1.03, P[:, 2]),
                         np.maximum(np.maximum(np.abs(P[:, 0] - .012 * step(1.0, .78, P[:, 2])) - TW(P[:, 2]), np.maximum(P[:, 2] - 1.085, .752 - P[:, 2])), P[:, 1]), .006)
    kp, kn = front(sh0, 0, 1.072, -.7)
    knot = lambda P: smin(tie(P), smax(ell(P, kp + kn * .012, (.036, .025, .033)), np.abs(P[:, 0]) - .010 - .55 * np.clip(P[:, 2] - kp[2] + .034, 0, 1), .008), .005)

    def shirt_paint(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        col = cloth(c, BLUE, BLUE_LT, BLUE_DK, 3, 1.2)
        for d, al in seams(P):
            col = mix(col, BLUE_DK, step(.0055, .001, np.abs(d)) * .7)
            col = mix(col, TH, stitches(np.abs(d) - .007, al, .010, .0012) * .65)
        gp = gap(P)
        col = mix(col, hexc("#EDE7DA") * (.86 + .14 * np.sin(P[:, 0] * 1100))[:, None], step(-.0002, .0010, gp))   # ribbed vest behind the strip
        col = mix(col, BLUE_DK * .7, bell(gp, -.0014, .0014) * .9)
        for u, w in (cuff_uv(P),):
            col = mix(col, BLUE_LT, w * .30)
            col = mix(col, TH, stitches((u - CU[0] - .045) * .30, P[:, 1] + z, .010, .0012) * w * .7)
        # coffee, icing, sweat
        cf = np.hypot((P[:, 0] + .125) * 1.0, (z - .690) * .85) - .046 - .016 * (fbm(P, 28, 3, 3) - .5) * 2
        dr = np.maximum(np.abs(P[:, 0] + .132 + .004 * np.sin(z * 60)) - .0070, np.abs(z - .620) - .040)
        cf = np.where(P[:, 1] < 0, np.minimum(cf, dr), 9)
        col = mix(col, hexc("#5E3A1E"), np.clip(step(.002, -.003, cf) * (.58 + .25 * fbm(P, 30, 2, 8)) + bell(cf, -.001, .0032) * .5, 0, .92))
        ic = np.hypot((P[:, 0] - .085) * .9, z - .735) - .013 - .007 * (vnoise(P, 90, 3) - .5) * 2
        col = mix(col, hexc("#F08CB0"), step(.001, -.001, np.where(P[:, 1] < 0, ic, 9)) * .95)
        sw = bell(norm(q - A(.330, .06, .865)), 0, .075) * .9 + bell(P[:, 0], 0, .10) * bell(z, .95, .11) * (P[:, 1] > .1) * .8
        col = mix(col, BLUE_DK, np.clip(sw * step(.20, .45, fbm(P, 16, 3, 7) + .12), 0, 1) * .55)
        on = step(-.001, .001, gp)
        return dict(col=grime(col, c, .05 + .16 * step(.62, .84, vnoise(P, 7, 31))), rough=np.clip(.84 - .22 * step(.002, -.002, ic) * (P[:, 1] < 0) + .05 * on, 0, 1))

    def seams(P):
        q, z = mx(P), P[:, 2]
        yield np.where((z < .84) & (q[:, 0] > .20), P[:, 1] - .02, 9), z
        yield np.where((P[:, 1] < 0) & (z < 1.06), np.abs(P[:, 0] - .003) - .027, 9), z                       # button strip
        yield np.where((P[:, 1] > .05) & (q[:, 0] < .36), z - 1.005 - .012 * np.cos(P[:, 0] * 9), 9), P[:, 0]  # yoke
        yield np.where((P[:, 1] > .05) & (z < 1.0) & (z > .5), q[:, 0] - .110 - .05 * (z - .7), 9), z
        yield np.where(z > .80, q[:, 0] - .372 + .10 * (z - .98), 9), P[:, 1] + z                              # shoulder seam

    def cuff_uv(P):
        u = np.zeros(len(P), F)
        for s, k in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > .40
            if m.any():
                u[m] = AR.u(P[m], k)
        return u, step(CU[0] - .01, CU[0] + .01, u)

    def shirt_d(P):
        h = .0004 * cloth_weave(P, 1300) + .0014 * (fbm(P, 26, 3, 5) - .5) + .0013 * rumple(P, (9, 9, 30), 33, 4)
        for d, al in seams(P):
            h = h - .0015 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al, .010) - .0006 * bell(np.abs(d), .011, .003) * vnoise(P, 90, 3)
        u, w = cuff_uv(P)
        return h + w * .0009 * stitches((u - CU[0] - .045) * .30, P[:, 1] + P[:, 2], .010)

    def pad_paint(d_, pts=None):
        def f(c):
            P = c.P
            col = cloth(c, BLUE * 1.04, BLUE_LT, BLUE_DK, 5, 1.6)
            d = d_(P)
            col = mix(col, TH, stitches(d + .0075, P[:, 0] + P[:, 2], .0095, .0012) * .8)
            col = mix(col, BLUE_DK * .8, step(-.0028, -.0004, d) * .45)
            return dict(col=grime(col, c, np.full(len(P), .06, F)), rough=.84)
        return f
    pkd, fld = (lambda P: polygon(pku(P), PK)), (lambda P: polygon(pku(P), FL))
    cold = lambda P: np.where(P[:, 1] < 0, polygon(mx(P)[:, [0, 2]], CP), np.abs(P[:, 2] - 1.150) - .036)

    # ---- trousers with turn-ups
    HEM = .128

    def pants(P):
        q, z = mx(P), P[:, 2]
        a = np.arctan2(q[:, 0] - .195, -(q[:, 1]))
        f = .013 * ring_folds(q, z, 1., .046, bell(z, .205, .035), 52, .30 * np.sin(a + 1), 2.0) + .012 * rumple(q, (6, 6, 20), 14) * step(.50, .34, z)
        f = f + .007 * rumple(q @ rotm(0, 38, 0), (22, 8, 7), 4) * bell(q[:, 0], .150, .055) * bell(z, .395, .05) * step(.0, -.08, q[:, 1])      # pulled across the thigh
        d = smax(legs(P) - F(.008) - f, HEM + .01 - z, .008)
        d = smax(d, z - .535, .008)
        cf = smax(chain(q, [(.196, .012, .200), (.200, .024, .100)], (.137, .128), .0) - .005 * vnoise(q, 20, 3), np.abs(z - HEM - .030 - .012 * np.sin(a * 2 + .5)) - .030, .011)
        cf = np.maximum(cf, -(chain(q, [(.196, .012, .200), (.200, .024, .100)], (.112, .104))))
        return smin(d, cf, .005)

    def pants_seams(P):
        q, z = mx(P), P[:, 2]
        yield np.where((z > .33) & (q[:, 0] < .06), P[:, 0], 9), z
        yield np.where((q[:, 1] < .02) & (q[:, 0] > .13) & (z > .38), (z - .455) + 1.3 * (q[:, 0] - .235), 9), z

    def pants_paint(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        col = cloth(c, NAVY, NAVY_LT, NAVY_DK, 6, 1.2)
        for d, al in pants_seams(P):
            col = mix(col, NAVY_DK, step(.006, .001, np.abs(d)) * .75)
            col = mix(col, hexc("#7E9AC4"), stitches(np.abs(d) - .007, al, .010) * .7)
        s = np.where((q[:, 0] > .17) & (z > .19), np.abs(P[:, 1] - .005), 9)
        col = mix(col, hexc("#C99A3A"), step(.0115, .0100, s) * .85)
        col = mix(col, NAVY_DK, bell(s, .0125, .0018) * .8)
        t = step(.196, .190, z)
        col = mix(col, NAVY_LT, t * .30)
        col = mix(col, hexc("#7E9AC4"), stitches(z - HEM - .046 - .012 * np.sin(np.arctan2(q[:, 0] - .195, -q[:, 1]) * 2 + .5), np.arctan2(q[:, 0] - .2, q[:, 1]) * .12, .010) * .7)
        g = step(.24, .13, z) * .42 + .05 + .3 * step(.62, .84, vnoise(P, 8, 31)) * step(.45, .25, z)
        return dict(col=grime(col, c, g), rough=.86)

    def pants_d(P):
        h = .0005 * cloth_weave(P, 1100) + .0012 * (fbm(P, 26, 3, 5) - .5) + .0012 * rumple(P, (9, 9, 28), 34, 4)
        for d, al in pants_seams(P):
            h = h - .0016 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al, .010)
        return h

    # ---- belt
    waist = lambda P: smin(torso(P), legs(P), .03)
    BZ = lambda P: P[:, 2] - BZ0 - .022 * np.clip(-P[:, 1] / .3, -1, 1) * -1

    def belt(P):
        s = waist(P)
        d = smax(s - F(.0215), np.abs(BZ(P)) - .034, .006)
        return np.maximum(d, -(s + F(.004)))
    bk = Frame(lambda P: waist(P) - F(.0215), 0, -.34, BZ0 - .024, True, lift=.004)
    bkl = lambda q: np.maximum(box(q, (0, .004, 0), (.056, .0085, .044), .008), -box(q, (0, .012, 0), (.038, .012, .027), .004))
    prg = lambda q: np.minimum(box(q, (.0, .0125, 0), (.050, .0042, .0058), .003), box(q, (-.047, .0125, 0), (.007, .0065, .012), .003))
    tail = lambda P: smax(np.abs(waist(P) - F(.0265)) - F(.0048), np.maximum(np.maximum(np.abs(BZ(P)) - .029, np.maximum(-.175 - P[:, 0], P[:, 0] + .050)), P[:, 1]), .004)
    keep = lambda P: smax(np.abs(waist(P) - F(.0255)) - F(.0075), np.maximum(np.maximum(np.minimum(np.abs(np.abs(P[:, 0]) - .205), np.abs(P[:, 0] + .100)) - .0110, np.abs(BZ(P)) - .040), P[:, 1] - .2), .004)

    def belt_paint(c):
        P = c.P
        b = BZ(P)
        col = leather(c, hexc("#30231C"), hexc("#8E6A4C"), 5)
        an = np.arctan2(P[:, 0], P[:, 1]) * .30
        col = mix(col, hexc("#C9A66B"), stitches(np.abs(b) - .0265, an, .010, .0013) * .85)
        t = np.hypot(b, ((an / .040) % 1 - .5) * .040)
        col = mix(col, hexc("#0F0B09"), step(.0058, .0044, t) * (P[:, 1] < 0) * .9)
        col = mix(col, hexc("#8E6A4C"), bell(t, .0068, .0012) * (P[:, 1] < 0) * .6)
        return dict(col=col, rough=.46)

    # ---- head, in the prisoners' frame
    CORNER = lid_corners((.0730, -.1530, 1.505), .0420, .0085, .34, .0205, .029, False)
    f = face(skull=((0, .018, 1.555), (.194, .196, .186)), jaw=((0, -.008, 1.415), (.214, .186, .142)), chin=((0, -.140, 1.325), (.070, .046, .040)), nape=((0, .105, 1.370), (.150, .095, .095)),
             cheek=((.112, -.124, 1.432), (.068, .058, .054)), jowl=1.8, eye=(.0730, -.1530, 1.505), er=.0420, lid=(.0085, .34), low=.0205, bag=1.5, ridge=.042, folds=1.5, ear=1.12, ear_out=.022,
             nose=big_nose(0, 1.05, ((0, -.262, 1.452), (.060, .056, .054)), .040, 1.548, (.024, .028, .036)), mouth=NS(z=1.334, w=.054, c=-1.1, skew=.06, open=0., up=.0070, lo=.0130), extra=lambda P, q, d: CORNER(q, d))
    HD = Bag(ch, (0, .02, 1.30), 1.27, (0, -.076, -.100))

    def frown(P):
        return .0045 * (bell(np.abs(P[:, 0] - .002) - .010 - .22 * np.maximum(P[:, 2] - 1.525, 0), 0, .0034) * bell(P[:, 2], 1.545, .020)) * (P[:, 1] < -.05)

    MC = curve([(.004, -.252, 1.398), (.052, -.246, 1.396), (.102, -.214, 1.376), (.138, -.166, 1.342), (.156, -.140, 1.330), (.166, -.128, 1.352)], 4)
    MR = curve([(.028,), (.044,), (.040,), (.026,), (.016,), (.004,)], 4)[:, 0]

    TM = Mane(tash(MC, MR, 5, ((.0, .74, 7), (.22, .74, 7), (.50, .48, 4)), flare=.020), 1.15, 330, 4, .0010)
    tip_ = A(0, 0, .004)

    def moustache(P):
        return np.minimum(TM.sdf(P + tip_ * step(.04, .12, P[:, 0])[:, None]), chain(mx(P), MC, MR * F(.70), .010))

    def wisps(P):  # single hairs that got away from the moustache
        q = P
        d = np.full(len(P), 9, F)
        for s, x, z, dx, dz in ((1, .088, 1.350, .030, -.030), (1, .050, 1.352, .008, -.034), (-1, .070, 1.350, .020, -.036), (-1, .118, 1.340, .034, -.016), (1, .030, 1.360, -.006, -.030), (-1, .150, 1.350, .026, .020), (1, .162, 1.345, .020, .024)):
            y = -.236 + 1.6 * max(x - .06, 0) * .9
            C = curve([(s * x, y, z), (s * (x + dx * .5), y - .004, z + dz * .6), (s * (x + dx), y + .004, z + dz)], 3)
            d = np.minimum(d, chain(q, C, np.linspace(.0034, .0008, len(C))))
        return d

    both = lambda *a: tuple(a) + tuple(-x for x in a)
    HM = Mane(scalp(f.base, ((both(105, 116, 127, 138, 149, 160, 171), 1.530, .135, 5, .0195, .006), (both(100, 112, 124, 136, 148, 160, 172), 1.600, .155, 7, .0215, .010),
                             (both(94, 106, 118, 130, 142, 154, 166, 178), 1.640, .125, 9, .0205, .011), (both(80, 87, 95), 1.640, .085, 7, .0150, .008),
                             (both(68, 73.5, 79), 1.640, .185, 3, .0140, .005), (both(108, 121, 134, 147, 160, 173), 1.462, .062, 9, .0105, .006)), 6), 1.6, 300, 6)

    def hair(P):
        z = P[:, 2]
        cap_ = stubble(f, P, .0065, 1.432, 1.525)
        d = smax(np.minimum(HM.sdf(P), cap_), z - 1.640, .01)                                                             # ends inside the cap band
        return smax(d, -f.base(P) - .006, .002)

    # cap: high front, eight panels, squashed on one side
    CR = rotm(-9, 4, 0)
    cl = lambda P: (P - A(0, .016, 1.652)) @ CR

    ctop = lambda q: .122 - .34 * np.minimum(q[:, 1], .03 + .25 * np.maximum(q[:, 1] - .03, 0)) - .022 * bell(np.hypot(q[:, 0] - .11, q[:, 1] - .11), 0, .08)

    def cap_top(q):
        a = np.arctan2(q[:, 0], -q[:, 1])
        r = np.hypot(q[:, 0] / .98, q[:, 1])
        top = ctop(q) - .012 * bell(q[:, 0], 0, .05) * step(.05, .2, q[:, 1])
        R = .212 + .105 * step(.030, .110, q[:, 2]) - .006 * np.abs(np.sin(a * 4)) - .004 * vnoise(q, 14, 5)
        d = smax(r - R, q[:, 2] - top + .16 * r * r, .035)
        return smax(d, .022 - q[:, 2], .01)
    cap = lambda P: smax(cap_top(cl(P)), -ell(cl(P), (0, .0, -.02), (.19, .19, .08)), .004)
    pipe = lambda P: (lambda q: np.hypot(cap_top(q) + .002, q[:, 2] - ctop(q) + .16 * (q[:, 0] ** 2 + q[:, 1] ** 2) + .020) - .0052)(cl(P))
    band = lambda P: (lambda q: smax(np.hypot(q[:, 0] / .98, q[:, 1]) - .2175, np.abs(q[:, 2] - .008) - .032, .006))(cl(P))
    band_ = lambda P: np.maximum(band(P), -(np.hypot(cl(P)[:, 0] / .98, cl(P)[:, 1]) - .203))

    def peak(P):
        q = cl(P)
        x, y = q[:, 0], q[:, 1] + .080
        r = (np.sqrt((x / .200) ** 2 + (y / .225) ** 2) - 1) * .20
        zs = -.022 - .42 * np.clip(-q[:, 1] - .18, -.03, 1) - 1.5 * x ** 2
        d = smax(np.maximum(np.abs(q[:, 2] - zs) - .0058, q[:, 1] + .080), r, .006)
        return np.minimum(d, np.maximum(np.hypot(r + .004, q[:, 2] - zs) - .0088, q[:, 1] + .085))                  # rolled edge
    cord = lambda P: (lambda q: smax(np.hypot(np.hypot(q[:, 0] / .98, q[:, 1]) - .2205, q[:, 2] + .012) - .0072 + .0016 * np.abs(np.sin(np.arctan2(q[:, 0], q[:, 1]) * 60 + q[:, 2] * 200)), q[:, 1] + .070, .002))(cl(P))
    studs = lambda P: ell(mx(cl(P)), (.208, -.070, -.012), (.010, .012, .012))
    SHL = [(0, .046), (.016, .038), (.034, .040), (.034, .004), (.022, -.024), (0, -.042), (-.022, -.024), (-.034, .004), (-.034, .040), (-.016, .038)]

    def shield(q, k=1.):
        U = q[:, [0, 2]] / F(k)
        g = polygon(U, SHL) * F(k)
        r = np.hypot(U[:, 0], U[:, 1] - .004) * k
        d = smax(g, np.abs(q[:, 1]) - .0055, .003)
        d = np.minimum(d, smax(np.abs(g + .0045 * k) - .0017, np.abs(q[:, 1]) - .0088, .0015))
        d = np.minimum(d, smax(np.abs(r - .0170 * k) - .0018, np.abs(q[:, 1]) - .0088, .0015))
        rays = np.maximum(np.maximum(np.abs(np.sin(np.arctan2(U[:, 0], U[:, 1] - .004) * 8)) * .004 - .0014, r - .031 * k), np.maximum(.019 * k - r, g + .006 * k))
        d = np.minimum(d, np.maximum(rays, np.abs(q[:, 1]) - .0072))
        return np.minimum(d, smax(polygon(U - A(0, .004), [((.0135 if i % 2 == 0 else .0060) * math.sin(math.pi * i / 5), (.0135 if i % 2 == 0 else .0060) * math.cos(math.pi * i / 5)) for i in range(10)]) * k, np.abs(q[:, 1]) - .0095, .0015))
    cbq = lambda P: (cl(P) - A(0, -.2275, .034)) @ rotm(-6, 0, 0)
    cbadge = lambda P: shield(cbq(P), 1.05)

    def cap_paint(c):
        q = cl(c.P)
        col = cloth(c, BLUE, BLUE_LT, BLUE_DK, 5, 1.3)
        a = np.arctan2(q[:, 0], -q[:, 1])
        d = np.abs((a / TAU * 8) % 1 - .5) * np.hypot(q[:, 0], q[:, 1]) * TAU / 8
        d = np.hypot(q[:, 0], q[:, 1]) * TAU / 16 - d                                                                  # panel seams
        col = mix(col, BLUE_DK, step(.0045, .001, np.abs(d)) * .7)
        col = mix(col, TH, stitches(np.abs(d) - .0060, np.hypot(q[:, 0], q[:, 1]) + q[:, 2], .0085, .0010) * .6)
        sw = bell(q[:, 2], .048, .012) * step(.35, .6, fbm(c.P, 16, 3, 9))
        return dict(col=grime(mix(col, BLUE_DK, sw * .6), c, np.full(len(d), .07, F)), rough=.86)

    def cap_d(P):
        q = cl(P)
        a, r = np.arctan2(q[:, 0], -q[:, 1]), np.hypot(q[:, 0], q[:, 1])
        d = r * TAU / 16 - np.abs((a / TAU * 8) % 1 - .5) * r * TAU / 8
        return .0005 * cloth_weave(P, 1100) - .0015 * step(.0045, .001, np.abs(d)) + .0008 * stitches(np.abs(d) - .006, r + q[:, 2], .0085) + .0016 * (fbm(P, 22, 3, 5) - .5)

    def head_extra(c, r):
        P, q = c.P, mx(c.P)
        v = step(.90, .985, ridged(P + .02 * (vnoise(P, 30, 5)[:, None] - .5), 46, 13)) * (bell(norm(P - A(0, -.290, 1.455)), .02, .035) + .7 * bell(norm(q - A(.115, -.17, 1.440)), 0, .035))
        r["col"] = mix(r["col"], hexc("#A02A2A"), np.clip(v, 0, 1) * .55)
        vein, _ = polyline(P[:, [0, 2]], [(.118, 1.592), (.124, 1.572), (.114, 1.560), (.126, 1.540)])
        r["col"] = mix(r["col"], hexc("#8A5A70"), bell(vein, 0, .0035) * (P[:, 1] < 0) * .35)
        r["col"] = mix(r["col"], SK * .45, step(1.600, 1.640, P[:, 2]) * .5)                                          # shade of the cap
        return r
    vein_d = lambda P: .0022 * bell(polyline(P[:, [0, 2]], [(.118, 1.592), (.124, 1.572), (.114, 1.560), (.126, 1.540)])[0], 0, .0040) * (P[:, 1] < 0)
    f_det = f.detail
    BW, BWP = brow_locks(f, [(.018, 1.527, .0130), (.056, 1.547, .0185), (.104, 1.576, .0165), (.146, 1.586, .0050)], .019, 3, .006)
    f.parts(HD, f.paint(SK, nred=.62, nc=(0, -.270, 1.452), blush=.55, shadow=.45, beard_line=1.420, lid_col=hexc("#A85A48"), lid_a=.55, extra=head_extra, red=RED), hexc("#5B3A22"),
            BW, BWP(HAIR, HAIR_LT, .66), (.02, -1, .03), 4300, veins=.9, pupil=9.5)
    for p in ch.parts:
        if p.name == "head":
            old = p.detail
            into = lambda P: ((P - A(0, .02, 1.30) - A(0, -.076, -.100)) / F(1.27) + A(0, .02, 1.30)).astype(F)
            p.detail = lambda P: old(P) + 1.27 * (vein_d(into(P)) - frown(into(P)))
    HD.add(Part("moustache", moustache, ((-.21, -.32, 1.27), (.21, -.06, 1.47)), TM.paint(HAIR, HAIR_LT, .64), 2500, TM.relief, "Head", .0025, uv=1.35, shade=.7))
    HD.add(Part("wisps", wisps, ((-.21, -.30, 1.29), (.21, -.05, 1.40)), hair_paint(HAIR, HAIR_LT, 5), 420, None, "Head", .0016, uv=.8, shade=.3, cast=False, hide=False))
    HD.add(Part("hair", hair, ((-.25, -.10, 1.30), (.25, .27, 1.66)), HM.paint(HAIR, HAIR_LT, .64), 3400, HM.relief, "Head", .0032, uv=1.2))
    HD.add(Part("cap", cap, ((-.36, -.36, 1.60), (.36, .36, 1.90)), cap_paint, 2300, cap_d, "Head", .0050))
    blk = lambda c: dict(col=mix(cloth(c, hexc("#17181E"), hexc("#50525C"), hexc("#0A0A0D"), 3), hexc("#50525C"), step(.7, .9, vnoise(c.P, (30, 30, 260), 3)) * .3), rough=.55)
    lacq = lambda c: dict(col=mix(hexc("#15151A"), hexc("#8A8894"), np.clip(c.edge, 0, 1) * .5 + .30 * step(.72, .9, vnoise(c.P @ rotm(0, 0, 25), (240, 26, 30), 3))), rough=.16 + .3 * step(.5, .8, fbm(c.P, 40, 2, 5)))
    many(HD, "capband", [(band_, blk), (pipe, lambda c: dict(col=cloth(c, NAVY_DK, NAVY, NAVY_DK, 3), rough=.6)), (peak, lacq), (cord, metal), (studs, metal), (cbadge, metal)],
         ((-.36, -.36, 1.50), (.36, .36, 1.90)), 3300, "Head", .0032, cast=False, hide=False, uv=1.15)

    # ---- body parts
    solid = lambda P: smin(smin(solid0(P), legs(P), .05), cone(P, (0, .060, 1.02), (0, .015, 1.24), .165, .165), .05)
    ch.carrier(solid, ((-.80, -.48, .06), (.80, .42, 1.30)), 14, vox=.014, tris=8000, bone_mix=leg_mix(.33, .45))
    ch.add(Part("neck", lambda P: np.maximum(cone(P, (0, .055, 1.04), (0, .010, 1.24), .162, .186), np.abs(P[:, 2] - 1.145) - .095) - .006 * rumple(P, (4, 4, 34), 6), ((-.23, -.23, 1.04), (.23, .28, 1.25)), lambda c: dict(col=skin(c, SK, 3), rough=.55), 260, lambda P: .0004 * vnoise(P, 200, 2), None, .0070, hide=False))
    ch.add(Part("shirt", shirt, ((-.80, -.47, .45), (.80, .41, 1.19)), shirt_paint, 6300, shirt_d, None, .0062))
    many(ch, "pads", [(pocket, pad_paint(pkd)), (flap, pad_paint(fld)), (epaul, pad_paint(ep_reg))], ((-.44, -.44, .77), (.44, .22, 1.24)), 1900, None, .0040, detail=lambda P: .0004 * cloth_weave(P, 1300) + .0009 * stitches(np.minimum(np.minimum(np.abs(pkd(P) + .0075), np.abs(fld(P) + .0075)), np.abs(np.where(P[:, 2] > 1.0, cold(P), 9) + .0075)), P[:, 0] + P[:, 2], .0095), cast=False, uv=1.1)
    many(ch, "collar", [(collar, pad_paint(cold))], ((-.44, -.44, .77), (.44, .22, 1.24)), 1050, None, .0040, detail=lambda P: .0004 * cloth_weave(P, 1300) + .0009 * stitches(np.minimum(np.minimum(np.abs(pkd(P) + .0075), np.abs(fld(P) + .0075)), np.abs(np.where(P[:, 2] > 1.0, cold(P), 9) + .0075)), P[:, 0] + P[:, 2], .0095), cast=False, uv=1.1)
    stiff(ch, "collar", "Spine2", .75)
    ch.add(Part("tie", knot, ((-.08, -.46, .73), (.08, .04, 1.14)), lambda c: dict(col=mix(cloth(c, TIE_, TIE_LT, hexc("#0D0F18"), 6), hexc("#5A6284"), step(.12, .06, np.abs(((c.P[:, 2] + c.P[:, 0] * .8) / .034) % 1 - .5)) * .55), rough=.48),
                700, lambda P: .0005 * np.sin((P[:, 0] - P[:, 2]) * 1500) + .0014 * rumple(P, (30, 30, 10), 3), None, .0036, cast=False, uv=1.2))
    ch.add(Part("pants", pants, ((-.40, -.34, .08), (.40, .36, .56)), pants_paint, 3000, pants_d, None, .0056))
    many(ch, "belt", [(belt, belt_paint), (tail, belt_paint), (keep, belt_paint)], ((-.42, -.46, .43), (.42, .41, .60)), 1700, None, .0042, cast=False, uv=1.05)
    bk.hang(ch, "buckle", [(bkl, tint(metal)), (prg, tint(metal, rough=.2))], (-.07, -.02, -.055), (.07, .04, .055), 460, vox=.0026)

    # ---- small things
    sh1 = lambda P: smin(torso(P) - F(.013) - pull(P), AR.tube(P, .003), .055)
    small = []
    for i, z in enumerate(BT[2:]):
        p, n = front(sh1, .003, z, -.7)
        small.append((lambda P, p=p, n=n, t=(.35 if i == 2 else 0): button(P, p + n * F(.004), n + A(t, 0, -t), .0115, .0042), lambda c: dict(col=mix(hexc("#C9D2DC"), hexc("#7E8A98"), step(.4, .7, vnoise(c.P, 90, 2)) * .5), rough=.3)))
    many(ch, "buttons", small, ((-.03, -.46, .53), (.04, -.25, .83)), 460, None, .0020, cast=False, hide=False, uv=1.5)
    fb = [front(lambda P: sh0(P) - F(.0195), s * PKx, .866, -.7) for s in (1, -1)]
    cbn = [front(lambda P: cb(P) - F(.018), s * .168, 1.052, -.7) for s in (1, -1)]
    pins = [(lambda P, p=p, n=n: button(P, p + n * F(.002), n, .0110, .0050), metal) for p, n in fb + cbn]
    ebq = [(lambda P: (lambda u, w: smax(np.hypot(u - .020, w) - .0100, np.abs(sh0(P) - .014) - .005, .002))(*eu(P)), metal)]
    tc, tn = front(lambda P: tie(P), 0, .905, -.7)
    TB = basis(tn)
    pins += ebq + [(lambda P: np.minimum(box(P, tc + tn * F(.003), (.050, .0045, .0065), .002, TB), sphere(P, tc + tn * F(.008) + TB[:, 0] * F(.030), .0060)), metal)]
    many(ch, "brass", pins, ((-.44, -.46, .84), (.44, .22, 1.16)), 1000, None, .0024, cast=False, hide=False, uv=1.3)
    bf = Frame(sh0, .176, -.25, .985, False, .03, .007)
    bf.hang(ch, "badge", [(lambda q: shield(q, 1.0), tint(metal))], (-.045, -.02, -.055), (.045, .03, .06), 760, vox=.0019, uv=1.5)
    # notebook and pens in his right pocket, a doughnut in the left one
    nf = Frame(sh0, -.172, -.30, .930, False, .03, .006)
    note = [(lambda q: box(q, (.010, .006, .000), (.034, .0070, .046), .003, rotm(0, 5, 0)), lambda c, q: dict(col=mix(hexc("#8E2A26"), hexc("#C85A4A"), c.edge * .8 + .3 * vnoise(c.P, 60, 2)), rough=.6)),
            (lambda q: box(q, (.011, .006, .000), (.0325, .0050, .0475), .001, rotm(0, 5, 0)), lambda c, q: dict(col=mix(hexc("#F2EBD6"), hexc("#A89F8C"), .5 + .5 * np.sin(q[:, 1] * 4200)), rough=.85)),
            (lambda q: beads(q, [(-.020 + i * .010, .006, .0470 + .0009 * (3 - i)) for i in range(7)], .0034), tint(metal, **STEEL)),
            (lambda q: np.minimum(cone(q, (-.038, .008, -.05), (-.036, .008, .040), .0058, .0058), box(q, (-.036, .0150, .026), (.0022, .0016, .018), .001)), lambda c, q: dict(col=np.where((q[:, 2] > .020)[:, None], hexc("#22307A"), hexc("#D8D4CC")), rough=.3)),
            (lambda q: cone(q, (-.050, .007, -.05), (-.052, .007, .030), .0055, .0055), lambda c, q: dict(col=np.where((q[:, 2] > .022)[:, None], hexc("#D8706E"), hexc("#E8A81E")), rough=.5))]
    nf.hang(ch, "note", note, (-.065, -.012, -.055), (.055, .030, .062), 900, bone=None, vox=.0022, uv=1.5)
    df = Frame(sh0, .176, -.30, .915, False, .03, .012)

    def icing(q):
        a = np.arctan2(q[:, 2], q[:, 0])
        return smax(torus(q, (0, .0, 0), .029, .0190, rotm(90, 0, 0)), .001 - q[:, 1] - .005 * np.sin(a * 7), .004)
    dn = [(lambda q: torus(q, (0, .0, 0), .029, .0172, rotm(90, 0, 0)), lambda c, q: dict(col=mix(hexc("#B8743A"), hexc("#E8B06A"), fbm(c.P, 60, 2, 3)), rough=.8)),
          (icing, lambda c, q: dict(col=mix(hexc("#E8709C"), hexc("#FFB4D0"), step(.5, .8, fbm(c.P, 40, 2, 3)) * .5 + c.edge * .3), rough=.22))]
    SPR = [("#FFF4DE", 20), ("#4FC0E8", 75), ("#FFD23A", 120), ("#7AD04A", 165), ("#FFF4DE", 48), ("#FFD23A", 98), ("#4FC0E8", 145)]
    for i, (k, a) in enumerate(SPR):
        a = math.radians(a)
        r = .022 + .013 * ((i * 7) % 3) / 2
        c0 = (r * math.cos(a), .0165, r * math.sin(a))
        dn.append((lambda q, c0=c0, i=i: cone(q, tuple(np.array(c0) - .004 * np.array([math.cos(i * 2), 0, math.sin(i * 2)])), tuple(np.array(c0) + .004 * np.array([math.cos(i * 2), 0, math.sin(i * 2)])), .0018, .0018), (lambda k: lambda c, q: dict(col=hexc(k), rough=.4))(k)))
    df.hang(ch, "doughnut", dn, (-.055, -.026, -.055), (.055, .026, .055), 900, bone=None, vox=.0021, uv=1.4)
    rng = random.Random(4)
    CR_ = []
    for i in range(22):  # crumbs on the shelf of the belly
        x, z = rng.uniform(-.06, .19), rng.uniform(.74, .82)
        if abs(x) < .055:
            continue
        p, n = front(sh1, x, z, -.7)
        CR_.append((p + n * F(.001), rng.uniform(.0022, .0050)))
    many(ch, "crumbs", [(lambda P: np.minimum.reduce([sphere(P, p, r) for p, r in CR_]) - .0012 * vnoise(P, 400, 3), lambda c: dict(col=mix(hexc("#A8662E"), hexc("#F0C080"), vnoise(c.P, 260, 3)), rough=.9))], ((-.10, -.46, .72), (.22, -.25, .84)), 420, None, .0016, cast=False, hide=False, uv=1.2)
    # shoulder microphone and its cord to the radio
    RF = Frame(lambda P: waist(P) - F(.020), -.275, .06, BZ0)
    RF.hang(ch, "radio", radio_items(), (-.055, -.02, -.12), (.055, .075, .185), 1500, vox=.0030, uv=1.15)
    MF = Frame(sh0, -.300, -.14, 1.000, False, .03, .006)
    mic = [(lambda q: smin(box(q, (0, .013, 0), (.023, .0125, .031), .007), box(q, (0, .012, -.036), (.012, .009, .012), .004), .006),
            lambda c, q: dict(col=mix(mix(hexc("#26282D"), hexc("#74777E"), c.edge * .8), hexc("#08080A"), step(.30, .20, np.abs((q[:, 2] / .0062) % 1 - .5)) * (np.abs(q[:, 0]) < .015) * (q[:, 1] > .022) * (q[:, 2] > -.012)), rough=.5))]
    MF.hang(ch, "mic", mic, (-.035, -.01, -.06), (.035, .035, .04), 420, bone=None, vox=.0026)
    path = [tuple(MF.out((0, .014, -.046)))]
    for x, y, z in ((-.315, -.215, .900), (-.350, -.165, .800), (-.365, -.100, .690), (-.350, -.030, .600)):
        q = A(x, y, z)
        for _ in range(4):
            q = q - grad(sh1, q[None], .01)[0] * sh1(q[None])[0]
        path.append(tuple(q + grad(sh1, q[None], .02)[0] * F(.012)))
    path.append(tuple(RF.out((-.012, .026, .058))))
    W = curve(path, 14)
    al = np.concatenate([[0], np.cumsum(np.sqrt((np.diff(W, axis=0) ** 2).sum(1)))])
    W2 = np.stack([np.interp(np.linspace(0, al[-1], 300), al, W[:, i]) for i in range(3)], 1).astype(F)
    tan = np.gradient(W2, axis=0)
    tan /= np.sqrt((tan ** 2).sum(1, keepdims=True))
    e1 = np.cross(tan, A(0, 1, 0))
    e1 /= np.sqrt((e1 ** 2).sum(1, keepdims=True))
    e2 = np.cross(tan, e1)
    th = np.linspace(0, TAU * 34, 300)
    COIL = W2 + F(.0062) * (np.cos(th)[:, None] * e1 + np.sin(th)[:, None] * e2) * np.clip(np.minimum(np.arange(300), 299 - np.arange(300)) / 30, 0, 1)[:, None]

    def coil(P):
        c = chain(P, W[::4], [.012] * len(W[::4]))
        m = c < .02
        d = c + .006
        if m.any():
            d[m] = chain(P[m], COIL, [.0030] * 300)
        return d
    lo, hi = COIL.min(0) - .012, COIL.max(0) + .012
    ch.add(Part("coil", coil, (tuple(lo), tuple(hi)), flat(hexc("#22232A"), .45), 1300, None, None, .0022, uv=.55, shade=.5, cast=False, hide=False))
    PF = Frame(lambda P: waist(P) - F(.020), .262, -.115, BZ0 + .006)
    PF.hang(ch, "pouch", pouch_items(), (-.055, -.02, -.135), (.055, .085, .085), 1000, vox=.0030, uv=1.15)
    KF = Frame(lambda P: waist(P) - F(.022), .300, .045, BZ0)
    KF.hang(ch, "keys", key_items(), (-.075, -.01, -.185), (.075, .040, .030), 1300, vox=.0021, uv=1.0)
    HF = Frame(lambda P: waist(P) - F(.020), -.120, .30, BZ0)
    HF.hang(ch, "handcuffs", cuff_items(), (-.055, -.01, -.105), (.058, .045, .038), 700, vox=.0024)

    FOOT = (.200, -.056)
    bp = shoe_paint(hexc("#2C2522"), hexc("#9A8A78"), toe=hexc("#1E1A19"), clean=.25)
    ch.add(Part("boots", lambda P: boot(mx(P), 1, c=FOOT, w=.082, l=.172, shaft=.092, top=.165, toe=1.10)[0], ((-.32, -.28, -.01), (.32, .16, .21)),
                boots_p(FOOT, .172, hexc("#2A2321"), hexc("#96836E")), 2100, lambda P: .0007 * fbm(P, 70, 3, 1) - .0012 * bell((P[:, 1] + .120 + .02 * vnoise(P, 30, 2)) / .012 % 1, .5, .14) * bell(P[:, 1], -.125, .03) * (P[:, 2] > .05), None, .0042, smooth=2, carry=False, uv=.9))
    slim(ch, .73, .49)
    unfold(ch)
    watch(ch, "Left", .84, lambda c: dict(col=leather(c, hexc("#4A2E1C"), hexc("#A87848")), rough=.5), hexc("#F6F1E2"))
    guard_hands(ch, SK, red=.36, hairy=.30, hair=hexc("#5A3420"))
    return ch, "Guard_1", dict(name="Gardiyan")


def boots_p(foot, l, base_, light, lace=hexc("#B79A72")):
    """For boot(): polished leather gone dull, light scuffs on the toe, clay on the sole."""
    def f(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P) - A(foot[0], foot[1], 0)
        b = leather(c, base_, light, 4)
        b = mix(b, light, step(.60, .80, vnoise(P @ rotm(10, 0, 20), (120, 40, 60), 6)) * step(-l * .45, -l * .95, q[:, 1]) * .65)
        b = mix(b, base_ * .35, bell(q[:, 1], -l * .54, .0025) * step(.045, .055, z))
        b = mix(b, hexc("#C9A66B"), stitches(q[:, 1] + l * .54 - .006, q[:, 0], .009, .0011) * step(.045, .055, z) * .7)
        lc = laces(q, l)
        b = mix(b, base_ * .4, bell(lc, .003, .003) * .7)
        b = mix(b, lace * (.75 + .25 * np.sin(q[:, 0] * 900 + q[:, 2] * 600))[:, None], step(.0015, -.0010, lc) * .95)
        so = step(.047, .042, z)
        col = mix(b, mix(hexc("#1E1A17"), hexc("#5E5144"), c.edge * .8), so)
        col = mix(col, hexc("#C9A66B"), stitches(z - .049, np.arctan2(q[:, 0], q[:, 1]) * .13, .010, .0013) * .75)
        col = grime(col, c, np.clip(step(.10, .0, z) * .75 + .10, 0, 1), hexc("#7A5E40"), 26)
        return dict(col=col, rough=mix(F(.42), F(.88), np.clip(so + step(.08, .02, z), 0, 1)))
    return f


# ================================================================================================ GUARD 2: the lean sergeant
def cavus():
    ch = Character("Guard_G50_1", rig="guard")
    SK, RED = hexc("#C98C66"), hexc("#B5492F")
    KH, KH_LT, KH_DK = hexc("#A88C50"), hexc("#D2B878"), hexc("#5E4A26")
    OL, OL_LT, OL_DK = hexc("#4B5230"), hexc("#7D8656"), hexc("#262A17")
    HATC, HATC_LT, HATC_DK = hexc("#8A7242"), hexc("#BCA468"), hexc("#4A3A1E")
    HAIR, HAIR_LT = hexc("#3A2C24"), hexc("#8E7E70")
    AR = Arms(ch, (.106, .102, .094, .092, .088))
    CU = (.93, 1.24)
    WZ = .668                                                                                                # belt: high, so the legs get longer

    def torso(P):
        q = mx(P)
        d = loft(P, [.44, .54, .62, .70, .78, .87, .96, 1.04, 1.12], [.202, .200, .197, .200, .220, .258, .280, .235, .130], [.150, .146, .134, .130, .146, .172, .176, .148, .100],
                 [-.012, -.014, -.014, -.012, -.008, .002, .018, .038, .052])
        d = smax(smax(d, P[:, 2] - 1.095, .06), .425 - P[:, 2], .06)
        d = smin(d, ell(q, (.105, -.082, .940), (.120, .072, .085)), .08)                                    # chest
        d = smin(d, ell(q, (.140, .130, .930), (.105, .070, .115)), .06)                                     # shoulder blades
        d = smin(d, cone(q, (.08, .055, 1.030), (.385, .080, .990), .098, .106), .07)
        return smin(d, cone(q, (.040, .060, 1.130), (.255, .072, 1.045), .066, .078), .05)                   # slope from the neck to the shoulder

    def legs(P):
        q = mx(P)
        C = curve([(.108, -.012, .520, .110), (.168, -.012, .395, .097), (.194, -.004, .250, .084), (.199, .024, .110, .080)], 4)
        d = chain(q, C[:, :3], C[:, 3])
        d = smin(d, loft(P, [.40, .52, .62, .72], [.176, .198, .188, .184], [.120, .142, .136, .132], [-.008, -.012, -.014, -.012]), .05)
        d = smin(d, ell(q, (.088, .062, .525), (.104, .078, .090)), .05)
        d = smax(d, -np.maximum(P[:, 2] - .402, q[:, 0] - .052 * np.clip((.412 - P[:, 2]) / .13, 0, 1) - .004), .022)                                        # daylight between the legs
        return d

    solid0 = lambda P: smin(torso(P), AR.tube(P), .05)
    sh0 = lambda P: smin(torso(P) - F(.006), AR.tube(P, .002), .05)
    NC = lambda P, r=0.: cone(P, (0, .055, 1.04), (0, .010, 1.26), .128 + r, .150 + r)

    def pull(P):
        q, z = mx(P), P[:, 2]
        f = .0110 * rumple(P, (4, 4, 19), 12) * bell(z, .735, .040)                                           # bloused over the belt
        f = f + .0095 * fan(q, (.300, 0, .880), (0, 2), 8, .10, 9) * step(.98, .92, z)
        f = f + .0060 * rumple(P @ rotm(0, 0, 0), (13, 13, 4), 17) * bell(z, .80, .06)
        return f + .0055 * rumple(P, (5, 5, 11), 21) * step(.0, .10, P[:, 1]) * step(.72, .80, z)

    def shirt(P):
        d = smin(torso(P) - F(.005) - pull(P), AR.sleeve(P, *CU, .013, .016, 5), .05)
        d = d - .0025 * step(.0195, .0175, np.abs(P[:, 0])) * (P[:, 1] < 0)                                    # button strip stands up
        d = smax(d, .640 - P[:, 2], .01)
        return smax(d, -NC(P, -.022), .008)

    EA, EB = A(.140, .050, 1.118), A(.405, .080, 1.090)
    ev = (EB - EA) / np.sqrt(((EB - EA) ** 2).sum())
    eu = lambda P: ((mx(P) - EA) @ ev, P[:, 1] - .051 - .11 * (np.abs(P[:, 0]) - .140))

    def ep_reg(P):
        u, w = eu(P)
        return np.maximum(np.maximum(-u, u - .235), np.maximum(np.abs(w) - .031 + .010 * step(.05, 0, u), 1.02 - P[:, 2]))
    epaul = sheet(sh0, ep_reg, .0090, .0060)
    PKx = .142
    PK = [(-.054, .040), (.054, .040), (.052, -.050), (.036, -.064), (-.036, -.064), (-.052, -.050)]
    FL = [(-.059, .048), (.059, .048), (.059, .018), (0, -.006), (-.059, .018)]
    pku = lambda P: np.stack([np.abs(P[:, 0]) - PKx, P[:, 2] - .895], 1)
    frt = lambda P, d: np.maximum(d, P[:, 1] + .02)
    pocket = sheet(sh0, lambda P: frt(P, np.maximum(polygon(pku(P), PK), -9)), .006, .0055, .004)
    pleat = sheet(sh0, lambda P: frt(P, np.maximum(np.abs(pku(P)[:, 0]) - .012, np.maximum(pku(P)[:, 1] - .03, -.062 - pku(P)[:, 1]))), .0105, .0030, .003)
    flap = lambda P: smax(np.abs(sh0(P) - F(.0135) - .005 * step(.02, -.01, pku(P)[:, 1])) - F(.0040), frt(P, polygon(pku(P), FL)), .004)
    CP = [(.012, 1.118), (.082, 1.176), (.168, 1.130), (.140, 1.010), (.048, 1.046)]
    cb = lambda P: smin(torso(P) - F(.007), NC(P, -.012), .03)
    collar = lambda P: smax(np.abs(cb(P) - F(.0105)) - F(.0062), np.minimum(np.maximum(polygon(mx(P)[:, [0, 2]], CP), P[:, 1] - .02), np.maximum(np.abs(P[:, 2] - 1.142) - .036, .01 - P[:, 1])), .006)
    pkd, fld = (lambda P: polygon(pku(P), PK)), (lambda P: polygon(pku(P), FL))
    cold = lambda P: np.where(P[:, 1] < .02, polygon(mx(P)[:, [0, 2]], CP), np.abs(P[:, 2] - 1.142) - .036)

    TW = lambda z: np.interp(z, [.735, .775, .93, 1.055, 1.10], [.004, .043, .035, .020, .026]).astype(F)
    tie = lambda P: smax(sh0(P) - F(.0160) - .005 * bell(P[:, 0], 0, .014), np.maximum(np.maximum(np.abs(P[:, 0]) - TW(P[:, 2]), np.maximum(P[:, 2] - 1.085, .735 - P[:, 2])), P[:, 1]), .006)
    kp, kn = front(sh0, 0, 1.080, -.7)
    knot = lambda P: smin(tie(P), smax(ell(P, kp + kn * .012, (.030, .021, .029)), np.abs(P[:, 0]) - .009 - .55 * np.clip(P[:, 2] - kp[2] + .030, 0, 1), .008), .005)

    def seams(P):
        q, z = mx(P), P[:, 2]
        yield np.where((z < .88) & (q[:, 0] > .13), P[:, 1] - .004, 9), z
        yield np.where((P[:, 1] < 0) & (z < 1.06), q[:, 0] - .021, 9), z
        yield np.where((P[:, 1] > .05) & (q[:, 0] < .34), z - 1.000 - .012 * np.cos(P[:, 0] * 10), 9), P[:, 0]
        yield np.where((P[:, 1] > .05) & (z < 1.0), q[:, 0] - .085, 9), z                                       # military creases
        yield np.where(z > .82, q[:, 0] - .350 + .10 * (z - .985), 9), P[:, 1] + z

    def cuff_uv(P):
        u = np.zeros(len(P), F)
        for s, k in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > .40
            if m.any():
                u[m] = AR.u(P[m], k)
        return u, step(CU[0] - .01, CU[0] + .01, u)

    def chev(P):
        """< 0 on the three stripes of each upper arm."""
        o = np.full(len(P), 9, F)
        for s, k in ((1, "Left"), (-1, "Right")):
            m = P[:, 0] * s > .30
            if not m.any():
                continue
            a, b = ch.J[k + "Arm"], ch.J[k + "ForeArm"]
            L = float(np.sqrt(((b - a) ** 2).sum()))
            v = (b - a) / F(L)
            fw = A(0, -1, 0) + v * v[1]
            fw = fw / np.sqrt((fw ** 2).sum())
            ou = np.cross(v, fw)
            ou = ou if ou[0] * s > 0 else -ou
            q = P[m] - a
            t = q @ v - .115 - .60 * np.abs(q @ fw)
            st = np.maximum(np.maximum(np.abs((t / .0225) % 1 - .5) * .0225 - .0070, np.maximum(-t, t - .0675)), np.abs(q @ fw) - .044)
            o[m] = np.where(q @ ou > .03, st, 9)
        return o

    def shirt_paint(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        col = cloth(c, KH, KH_LT, KH_DK, 3, 1.2)
        for d, al in seams(P):
            col = mix(col, KH_DK, step(.0055, .001, np.abs(d)) * .75)
            col = mix(col, STITCH, stitches(np.abs(d) - .007, al, .010, .0012) * .75)
        cv = chev(P)
        col = mix(col, OL_DK, step(.0045, .0030, cv))
        col = mix(col, mix(hexc("#D9A62E"), hexc("#F6D469"), step(.3, .7, .5 + .5 * np.sin((P[:, 0] + z) * 1400))), step(.0008, -.0008, cv))
        u, w = cuff_uv(P)
        col = mix(col, KH_LT, w * .30)
        col = mix(col, STITCH, stitches((u - CU[0] - .045) * .30, P[:, 1] + z, .010, .0012) * w * .8)
        sw = bell(norm(q - A(.300, .055, .850)), 0, .065) * .9 + bell(P[:, 0], 0, .060) * bell(z, .92, .12) * (P[:, 1] > .08) * .8
        col = mix(col, KH_DK, np.clip(sw * step(.20, .45, fbm(P, 18, 3, 7) + .12), 0, 1) * .55)
        return dict(col=grime(col, c, .05 + .20 * step(.62, .84, vnoise(P, 7, 31))), rough=.84)

    def shirt_d(P):
        h = .0004 * cloth_weave(P, 1300) + .0014 * (fbm(P, 26, 3, 5) - .5) + .0013 * rumple(P, (9, 9, 30), 33, 4)
        for d, al in seams(P):
            h = h - .0015 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al, .010) - .0006 * bell(np.abs(d), .011, .003) * vnoise(P, 90, 3)
        u, w = cuff_uv(P)
        cv = chev(P)
        return h + w * .0009 * stitches((u - CU[0] - .045) * .30, P[:, 1] + P[:, 2], .010) + .0012 * step(.0045, .0030, cv) + .0012 * step(.0008, -.0008, cv)

    def pad_paint(d_):
        def f(c):
            P = c.P
            col = cloth(c, KH * 1.03, KH_LT, KH_DK, 5, 1.6)
            d = d_(P)
            col = mix(col, STITCH, stitches(d + .0070, P[:, 0] + P[:, 2], .0095, .0012) * .85)
            col = mix(col, KH_DK * .9, step(-.0026, -.0004, d) * .45)
            return dict(col=grime(col, c, np.full(len(P), .06, F)), rough=.84)
        return f

    # ---- long trousers, too long: they stack up on the boots
    def pants(P):
        q, z = mx(P), P[:, 2]
        a = np.arctan2(q[:, 0] - .197, -(q[:, 1] - .01))
        jag = .35 * np.sin(a + .6) + .5 * vnoise(P, 7, 3)
        lo_ = step(.235, .170, z) * step(.050, .080, z)
        side_ = (P[:, 0] > 0) * 7.
        f = .0135 * lo_ * (.5 + .5 * np.sin(TAU * (z / .056 + .55 * np.sin(a + .8 + side_) + 1.3 * vnoise(P, 9, 3) + side_))) ** 1.3 * (.35 + .9 * vnoise(P, 14, 8))
        f = f + .0100 * lo_ * rumple(q, (9, 9, 19), 27, 2.)
        f = f + .010 * ring_folds(q, z, 1., .052, bell(z, .275, .035) * step(-.04, .06, q[:, 1]), 55, .3 * np.sin(a), 2.0)     # behind the knee
        f = f + .0100 * rumple(q @ rotm(0, 38, 0), (22, 8, 7), 4) * bell(q[:, 0], .120, .055) * bell(z, .465, .05) * step(.0, -.08, q[:, 1]) + .0085 * rumple(q @ rotm(0, 20, 0), (7, 7, 15), 14) * step(.60, .50, z) + .0110 * rumple(q @ rotm(0, -16, 0), (7, 7, 17), 61) * bell(z, .285, .055) + .0075 * rumple(q, (22, 9, 6), 71) * bell(z, .610, .035)
        cr = .0055 * bell(q[:, 0], .158 + .04 * step(.42, .20, z), .0065) * step(.0, -.05, q[:, 1]) * step(.56, .50, z) * step(.16, .24, z)            # pressed front crease
        d = legs(P) - F(.007) - f - cr
        hem = .052 + .030 * step(-.01, -.09, q[:, 1]) + .008 * np.sin(a * 2 + P[:, 0] * 5)
        d = smax(d - .010 * bell(z, .070, .03), hem - z, .008)
        return smax(d, z - .690, .008)

    def pants_seams(P):
        q, z = mx(P), P[:, 2]
        yield np.where((z > .39) & (q[:, 0] < .05), P[:, 0], 9), z
        yield np.where((q[:, 1] < 0) & (q[:, 0] > .09) & (z > .48), (z - .600) + 1.6 * (q[:, 0] - .150), 9), z       # side pockets
        yield np.where((q[:, 1] > .05) & (z > .5), np.maximum(np.abs(q[:, 0] - .098) - .040, np.abs(z - .575) - .004), 9), q[:, 0]

    def pants_paint(c):
        P, z = c.P, c.P[:, 2]
        q = mx(P)
        col = cloth(c, OL, OL_LT, OL_DK, 6, 1.2)
        for d, al in pants_seams(P):
            col = mix(col, OL_DK, step(.006, .001, np.abs(d)) * .75)
            col = mix(col, hexc("#A9AA74"), stitches(np.abs(d) - .007, al, .010) * .75)
        s = np.where((q[:, 0] > .13) & (z < .64), np.abs(P[:, 1] + .004), 9)
        col = mix(col, hexc("#22261A"), step(.0145, .0130, s) * .9)
        col = mix(col, hexc("#8E9462"), bell(s, .0150, .0012) * .7)
        col = mix(col, OL_LT, bell(q[:, 0], .158 + .04 * step(.42, .20, z), .0040) * step(.0, -.05, q[:, 1]) * step(.56, .50, z) * step(.16, .24, z) * .45)
        kn = bell(np.hypot(q[:, 0] - .190, (z - .270) * .8), 0, .045) * step(.0, -.05, q[:, 1])
        col = mix(col, hexc("#9A8E68"), kn * step(.3, .6, vnoise(P, 60, 3)) * .40)                             # knees gone pale
        g = step(.24, .06, z) * .50 + .05 + .25 * step(.62, .84, vnoise(P, 8, 31)) * step(.55, .30, z)
        return dict(col=grime(col, c, g, hexc("#7A6038")), rough=.86)

    def pants_d(P):
        h = .0005 * cloth_weave(P, 1100) + .0012 * (fbm(P, 26, 3, 5) - .5) + .0013 * rumple(P, (9, 9, 28), 34, 4)
        for d, al in pants_seams(P):
            h = h - .0016 * step(.0045, .001, np.abs(d)) + .0009 * stitches(np.abs(d) - .007, al, .010)
        return h

    waist = lambda P: smin(torso(P), legs(P), .03)
    BZ = lambda P: P[:, 2] - WZ

    def belt(P):
        s = waist(P)
        return np.maximum(smax(s - F(.0200), np.abs(BZ(P)) - .0275, .005), -(s + F(.004)))
    tail = lambda P: smax(np.abs(waist(P) - F(.0245)) - F(.0042), np.maximum(np.maximum(np.abs(BZ(P)) - .0235, np.maximum(-.120 - P[:, 0], P[:, 0] + .040)), P[:, 1]), .004)
    keep = lambda P: smax(np.abs(waist(P) - F(.0235)) - F(.0065), np.maximum(np.minimum(np.abs(np.abs(P[:, 0]) - .118), np.abs(P[:, 0] + .066) + 9 * (P[:, 1] > 0)) - .0085, np.abs(BZ(P)) - .033), .003)
    bk = Frame(lambda P: waist(P) - F(.0200), 0, -.16, WZ, True)
    bkl = lambda q: np.maximum(box(q, (0, .004, 0), (.044, .0080, .036), .006), -box(q, (0, .012, 0), (.030, .012, .022), .003))
    prg = lambda q: np.minimum(box(q, (.0, .0120, 0), (.040, .0038, .0050), .002), box(q, (-.037, .0120, 0), (.006, .0060, .010), .002))

    def belt_paint(c):
        P = c.P
        b = BZ(P)
        col = leather(c, hexc("#33241B"), hexc("#94704E"), 5)
        an = np.arctan2(P[:, 0], P[:, 1]) * .17
        col = mix(col, hexc("#C9A66B"), stitches(np.abs(b) - .0210, an, .009, .0012) * .85)
        t = np.hypot(b, ((an / .030) % 1 - .5) * .030)
        col = mix(col, hexc("#0F0B09"), step(.0046, .0034, t) * (P[:, 1] < 0) * .9)
        return dict(col=mix(col, hexc("#94704E"), bell(t, .0056, .0010) * (P[:, 1] < 0) * .6), rough=.46)

    # ---- head: square jaw, broken nose, thin mouth
    CORNER = lid_corners((.0680, -.1480, 1.500), .0390, .0080, .10, .0110)
    f = face(skull=((0, .018, 1.555), (.166, .182, .176)), jaw=((0, -.016, 1.402), (.152, .148, .118)), chin=((0, -.128, 1.332), (.082, .044, .050)), nape=((0, .105, 1.395), (.120, .080, .095)),
             cheek=((.098, -.112, 1.450), (.050, .048, .036)), eye=(.0680, -.1480, 1.500), er=.0390, lid=(.0080, .10), low=.0110, bag=.8, ridge=.036, folds=1.35, ear=.98, ear_out=-.014,
             nose=big_nose(0, .90, ((.004, -.226, 1.444), (.030, .036, .030)), .029, 1.548, (.020, .026, .026)), mouth=NS(z=1.362, w=.054, c=-.55, skew=.12, open=0., up=.0042, lo=.0085),
             extra=lambda P, q, d: CORNER(q, smin(smax(smax(d, -ell(q, (.158, -.100, 1.388), (.022, .055, .036)), .05), .0050 * 0 + d, .01),
                                        box(q, (.082, -.058, 1.352), (.052, .060, .030), .026), .035) + .0055 * bell(P[:, 0], .0, .0050) * bell(P[:, 2], 1.318, .022) * step(-.08, -.12, P[:, 1])))
    HD = Bag(ch, (0, .02, 1.30), 1.22, (0, -.058, -.072))
    SCAR = [(.088, 1.462), (.104, 1.430), (.100, 1.396), (.112, 1.372)]

    def buzz(P):
        a, z = P[:, 1], P[:, 2]
        jag = .006 * (vnoise(P, 120, 3) - .5)
        top = step(-.008, .012, z + jag - 1.440 - 1.2 * np.maximum(.050 - a, 0))
        neckl = step(1.372, 1.392, z + jag) * step(.035, .055, a)
        burn = step(.024, .018, np.abs(a + .036) + jag) * step(1.425, 1.437, z + .2 * a + jag)
        return np.clip(np.maximum(np.maximum(top * (a > -.05), neckl), burn) * (np.abs(P[:, 0]) + 3 * np.maximum(a, 0) > .10), 0, 1)

    def head_extra(c, r):
        P, q, z = c.P, mx(c.P), c.P[:, 2]
        ht = mix(HAIR, HAIR_LT, vnoise(P, (420, 420, 150), 5))
        earm = norm((q - A(.176, .020, 1.485)) * A(1, 1, .8)) > .047
        r["col"] = mix(r["col"], ht, buzz(P) * earm * .90)
        s, _ = polyline(P[:, [0, 2]], SCAR)
        fr = P[:, 1] < 0
        r["col"] = mix(r["col"], hexc("#E8B498"), bell(s, 0, .0030) * fr * .85)
        r["col"] = mix(r["col"], hexc("#9A4A38"), bell(s, .0050, .0018) * fr * .45)
        r["col"] = mix(r["col"], SK * .45, step(1.580, 1.612, z) * .5)
        r["col"] = mix(r["col"], hexc("#7A3E2A"), bell(np.hypot(q[:, 0] - .070, (z - 1.500) * 1.2), 0, .040) * fr * .30)
        return r
    f.parts(HD, f.paint(SK, nred=.42, nc=(.004, -.236, 1.444), blush=.30, shadow=.62, beard_line=1.432, lid_a=.5, extra=head_extra, red=RED, lip=SK * A(.88, .70, .63)), hexc("#5A6A70"),
            f.brows([(.020, 1.543, .0095), (.056, 1.556, .0135), (.100, 1.567, .0110), (.134, 1.556, .0035)], .015, .009, lift=.004), hair_paint(HAIR, HAIR_LT, 3), (.0, -1, .0), 4300, veins=.2)
    into = lambda P: ((P - A(0, .02, 1.30) - A(0, -.058, -.072)) / F(1.22) + A(0, .02, 1.30)).astype(F)
    for p in ch.parts:
        if p.name == "head":
            old = p.detail

            def hd(P):
                I = into(P)
                s, _ = polyline(I[:, [0, 2]], SCAR)
                fr = .0045 * bell(np.abs(I[:, 0] - .002) - .010 - .22 * np.maximum(I[:, 2] - 1.525, 0), 0, .0032) * bell(I[:, 2], 1.545, .018) * (I[:, 1] < -.05)
                return old(P) + buzz(I) * (.0010 + .0010 * vnoise(I, (420, 420, 150), 5)) + .0018 * bell(s, 0, .0026) * (I[:, 1] < 0) - fr
            p.detail = hd

    # mirrored aviators
    GC, GR = (.0690, -.2230, 1.4960), rotm(-6, 0, 14)
    gl = lambda P: (mx(P) - A(*GC)) @ GR

    def lshape(g):
        x, z = g[:, 0], g[:, 2]
        w = np.where(x > 0, .0530, .0480) * (1 - .16 * np.clip(-z / .04, 0, 1) * np.where(x > 0, 1, -.35))
        h = np.where(z > 0, .0300, .0460)
        r = (np.abs(x / w) ** 2.6 + np.abs((z + .08 * np.abs(x)) / h) ** 2.6) ** (1 / 2.6)
        return (r - 1) * .038
    bend = lambda g: g[:, 1] + 1.6 * -g[:, 0] ** 2 * 0 - .010 * (1 - (g[:, 0] / .055) ** 2) * -1

    def rims(P):
        q, g = mx(P), gl(P)
        d = smax(np.abs(lshape(g)) - .0044, np.abs(bend(g)) - .0050, .002)
        for z, r in ((1.5240, .0042), (1.5050, .0038)):
            d = np.minimum(d, chain(q, [(0, -.243, z + .001), (.018, -.240, z), (.030, -.233, z - .002)], [r] * 3))
        d = np.minimum(d, sphere(q, (.118, -.208, 1.508), .0072))                                                # hinge
        return np.minimum(d, chain(q, [(.118, -.208, 1.508), (.158, -.150, 1.510), (.172, -.050, 1.516), (.168, .000, 1.518), (.150, .030, 1.516)], [.0044, .0044, .0042, .0042, .0044]))
    lens = lambda P: (lambda g: np.maximum(np.abs(bend(g)) - .0020, lshape(g)))(gl(P))

    def lens_paint(c):
        g = gl(c.P)
        t = g[:, 2] / .036 + .22 * g[:, 0] / .05
        l = mix(hexc("#D88A34"), hexc("#6A3018"), step(-.10, -.95, t))
        l = mix(l, mix(hexc("#F5DCA4"), hexc("#2E6EA8"), step(-.05, .75, t)), step(-.12, -.06, t))
        l = mix(l, hexc("#1E3A5C"), step(-.02, -.10, t + .06 * np.sin(g[:, 0] * 190)) * step(-.20, -.12, t) * .85)       # skyline
        s = g[:, 0] * .75 + g[:, 2] * .65
        l = mix(l, A(1, 1, 1), np.clip(bell(s, -.012, .0055) + .6 * bell(s, .004, .0024), 0, 1) * .75)
        scr = step(.0007, .0002, np.abs(g[:, 0] + .4 * g[:, 2] - .020 - .004 * np.sin(g[:, 2] * 90))) * (np.abs(g[:, 2] + .012) < .010)
        return dict(col=mix(l, hexc("#F4E9D0"), scr * .7), rough=.07, metal=.55)

    match = lambda P: np.minimum(cone(P, (-.040, -.172, 1.358), (-.076, -.238, 1.346), .0032, .0032), ell(P, (-.078, -.242, 1.345), (.0052, .0062, .0052)))
    match_p = lambda c: dict(col=np.where((norm(c.P - A(-.078, -.242, 1.345)) < .0085)[:, None], hexc("#B8322A"), hexc("#E6C894")), rough=.8)

    # campaign hat with four dents
    HR = rotm(4, -3, 0)
    hq = lambda P: (P - A(0, .010, 1.618)) @ HR

    def crown(q):
        z = q[:, 2]
        d = loft(q, [-.02, .03, .10, .165, .21], [.1865, .1830, .1660, .1340, .0920], [.2020, .1980, .1790, .1410, .0940], [.004] * 5)
        d = smax(smax(d, z - .198 - .012 * vnoise(q, 14, 3), .045), -.010 - z, .004)
        for sx in (1, -1):
            for sy in (1, -1):
                d = smax(d, -ell(q, (sx * .128, .004 + sy * .132, .176), (.074, .078, .092)), .022)
        return d
    bz = lambda q: .034 * (np.abs(q[:, 0]) / .32) ** 2.2 - .016 * step(0, -.32, q[:, 1]) + .010 * (vnoise(q, 7, 5) - .5) * step(.20, .32, np.hypot(q[:, 0], q[:, 1]))

    def hat(P):
        q = hq(P)
        r = np.hypot(q[:, 0], (q[:, 1] - .002) / 1.02)
        b = smax(np.abs(q[:, 2] - bz(q)) - .0058, r - .325, .006)
        b = np.minimum(b, np.hypot(q[:, 2] - bz(q), r - .323) - .0092)
        d = smin(b, crown(q), .016)
        return np.maximum(d, -np.maximum(ell(q, (0, .004, -.03), (.174, .190, .110)), q[:, 2] - .06))

    def hband(P):
        q = hq(P)
        d = smax(np.abs(crown(q) - F(.0050)) - F(.0040), np.abs(q[:, 2] - .030) - .0185, .003)
        a = np.arctan2(q[:, 0], q[:, 1])
        return np.minimum(d, smax(np.abs(crown(q) - F(.0110)) - F(.0036), np.maximum(np.abs(a - 1.15) - .055, np.abs(q[:, 2] - .030) - .0235), .003))      # keeper

    def hpin(P):
        q = hq(P) - A(0, -.2075, .040)
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        sh = polygon(q[:, [0, 2]], [(0, .032), (.012, .026), (.026, .028), (.026, .0), (.016, -.020), (0, -.032), (-.016, -.020), (-.026, .0), (-.026, .028), (-.012, .026)])
        d = np.minimum(smax(sh, np.abs(q[:, 1]) - .0065, .003), smax(np.abs(sh + .004) - .0015, np.abs(q[:, 1]) - .0090, .001))
        st = (r - .0125 * (1 + .30 * np.cos(a * 5))) * .7
        return np.minimum(d, smax(st, np.abs(q[:, 1] + .004) - .0060, .001))
    # cord with two acorns lying on the brim
    acorn = lambda P: (lambda q: np.minimum(np.minimum(cone(q, (.028, -.205, .012), (.058, -.262, .0), .0050, .0046), cone(q, (.028, -.205, .012), (.030, -.268, -.004), .0050, .0046)),
                                            np.minimum(ell(q, (.062, -.272, .001), (.0100, .0140, .0095)), ell(q, (.031, -.280, -.003), (.0100, .0140, .0095)))))(hq(P))

    def hat_paint(c):
        P = c.P
        q = hq(P)
        r, a = np.hypot(q[:, 0], q[:, 1]), np.arctan2(q[:, 0], q[:, 1])
        v = fbm(P, 9, 3, 4)
        col = mix(HATC, HATC_LT, step(.50, .75, v) * .45 + c.edge * .5)
        col = mix(col, HATC_DK, step(.46, .28, v) * .40)
        col = mix(col, HATC_LT, step(.6, .9, vnoise(P, 420, 3)) * .25)                                           # felt
        for e in (.294, .303, .312):
            col = mix(col, HATC_DK, stitches(r - e, a * r, .009) * .8)
        sw = bell(q[:, 2] + .012 * (vnoise(P, 14, 2) - .5), .062, .009) * (crown(q) < .004)
        col = mix(col, HATC_DK, sw * .55)
        rain = step(.62, .70, vnoise(P, 24, 9)) * step(.80, .60, vnoise(P, 24, 9))
        col = mix(col, HATC_DK, rain * .22)
        col = mix(col, col * .55, step(-.3, -.8, c.up) * .6)
        return dict(col=grime(col, c, .08 + .2 * step(.68, .84, vnoise(P, 9, 5)), hexc("#5E4A30")), rough=.93)

    def hat_d(P):
        q = hq(P)
        r, a = np.hypot(q[:, 0], q[:, 1]), np.arctan2(q[:, 0], q[:, 1])
        h = .0006 * fbm(P, 180, 2, 3) + .0010 * (fbm(P, 20, 3, 5) - .5)
        for e in (.294, .303, .312):
            h = h + .0009 * stitches(r - e, a * r, .009) - .0006 * bell(r - e, 0, .003)
        return h

    HD.add(Part("hat", hat, ((-.36, -.36, 1.52), (.36, .37, 1.86)), hat_paint, 3000, hat_d, "Head", .0046, uv=1.0, shade=.9))
    many(HD, "hatband", [(hband, lambda c: dict(col=mix(leather(c, hexc("#4A2C1C"), hexc("#A87850"), 5), hexc("#D9B981"), stitches(np.abs(hq(c.P)[:, 2] - .030) - .0140, np.arctan2(hq(c.P)[:, 0], hq(c.P)[:, 1]) * .19, .009) * .9), rough=.46)),
                         (hpin, metal), (acorn, lambda c: dict(col=mix(hexc("#8A5A1E"), hexc("#F0C860"), .5 + .5 * np.sin((c.P[:, 1] * 1.3 + c.P[:, 0]) * 900)), rough=.6))],
         ((-.23, -.33, 1.56), (.24, .24, 1.74)), 1500, "Head", .0028, cast=False, hide=False, uv=1.25)
    many(HD, "aviators", [(rims, lambda c: metal(c, GOLD, GOLD_DK, GOLD_LT, 4, .20)), (lens, lens_paint), (match, match_p)], ((-.215, -.27, 1.33), (.215, .07, 1.55)), 2300, "Head", .0021, cast=False, hide=False, uv=1.5, shade=.4)

    # ---- body parts
    neck = lambda P: smin(cone(P, (0, .055, 1.02), (0, .008, 1.25), .122, .118), cone(mx(P), (.060, .055, 1.20), (.190, .062, 1.07), .040, .052), .06)
    ch.carrier(lambda P: smin(smin(solid0(P), legs(P), .05), neck(P), .04), ((-.80, -.26, .04), (.80, .32, 1.30)), 8, vox=.014, tris=8000, bone_mix=leg_mix(.37, .48))
    ch.add(Part("neck", neck, ((-.24, -.16, 1.02), (.24, .20, 1.30)), lambda c: dict(col=mix(skin(c, SK, 3), RED, step(.0, .12, c.P[:, 1]) * .22), rough=.55), 520,
                lambda P: .0004 * vnoise(P, 200, 2) - .0016 * bell((P[:, 2] / .020) % 1, .5, .12) * step(.0, .06, P[:, 1]) + .0022 * bell(np.abs(P[:, 0]) - .038 - .2 * (P[:, 2] - 1.12), 0, .008) * (P[:, 1] < 0), None, .0060, uv=.9, hide=False))
    ch.add(Part("shirt", shirt, ((-.80, -.24, .62), (.80, .30, 1.19)), shirt_paint, 6000, shirt_d, None, .0056))
    many(ch, "pads", [(pocket, pad_paint(pkd)), (pleat, pad_paint(lambda P: np.abs(pku(P)[:, 0]) - .012)), (flap, pad_paint(fld)), (epaul, pad_paint(ep_reg)), (collar, pad_paint(cold))], ((-.44, -.25, .82), (.44, .22, 1.22)), 2500, None, .0038,
         detail=lambda P: .0004 * cloth_weave(P, 1300) + .0009 * stitches(np.minimum(np.minimum(np.abs(pkd(P) + .0070), np.abs(fld(P) + .0070)), np.abs(np.where(P[:, 2] > 1.0, cold(P), 9) + .0070)), P[:, 0] + P[:, 2], .0095), cast=False, uv=1.15)
    ch.add(Part("tie", knot, ((-.06, -.26, .72), (.06, .02, 1.13)), lambda c: dict(col=mix(cloth(c, hexc("#2E3520"), hexc("#5D6A40"), hexc("#14180D"), 5), hexc("#8A3220"), step(.30, .22, np.abs(((c.P[:, 2] + c.P[:, 0] * .8) / .040) % 1 - .5)) * .75), rough=.55),
                620, lambda P: .0005 * np.sin((P[:, 0] - P[:, 2]) * 1500) + .0012 * rumple(P, (30, 30, 10), 3), None, .0036, cast=False, uv=1.2))
    ch.add(Part("pants", pants, ((-.34, -.21, .03), (.34, .21, .71)), pants_paint, 4100, pants_d, None, .0050))
    many(ch, "belt", [(belt, belt_paint), (tail, belt_paint), (keep, belt_paint)], ((-.25, -.21, .61), (.25, .20, .73)), 1300, None, .0036, cast=False, uv=1.1)
    bk.hang(ch, "buckle", [(bkl, tint(metal)), (prg, tint(metal, rough=.2))], (-.055, -.02, -.045), (.055, .035, .045), 420, vox=.0024)

    small = []
    for z in (.708, .765):
        p, n = front(lambda P: torso(P) - F(.010) - pull(P), 0, z, -.7)
        small.append((p, n, .0095))
    for s in (1, -1):
        small.append((*front(lambda P: sh0(P) - F(.0175), s * PKx, .898, -.7), .0095))
        small.append((*front(lambda P: cb(P) - F(.017), s * .128, 1.056, -.7), .0120))
    pins = [(lambda P, p=p, n=n, r=r: button(P, p + n * F(.002), n, r, .0045), metal) for p, n, r in small]
    pins.append((lambda P: (lambda u, w: smax(np.hypot(u - .020, w) - .0095, np.abs(sh0(P) - .0130) - .0050, .002))(*eu(P)), metal))
    tc, tn = front(tie, 0, .885, -.7)
    TB = basis(tn)
    pins.append((lambda P: box(P, tc + tn * F(.002), (.042, .0045, .0060), .002, TB), metal))
    many(ch, "brass", pins, ((-.44, -.26, .69), (.44, .20, 1.14)), 1000, None, .0023, cast=False, hide=False, uv=1.3)
    # star badge, name plate, medal ribbons
    sf = Frame(sh0, .146, -.16, .990, False, .03, .008)

    def starb(q):
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        d = smax((r - .036 * (1 + .20 * np.cos(a * 6))) * .8, np.abs(q[:, 1]) - .0062 + .06 * r, .002)
        d = np.minimum(d, np.minimum.reduce([sphere(q, (.0425 * math.sin(i * TAU / 6), 0, .0425 * math.cos(i * TAU / 6)), .0052) for i in range(6)]))
        d = np.minimum(d, smax(np.abs(r - .0185) - .0016, np.abs(q[:, 1]) - .0078, .001))
        return np.minimum(d, ell(q, (0, .004, 0), (.0150, .0062, .0150)))

    def starp(c, q):
        m = metal(c, GOLD, GOLD_DK, GOLD_LT, 4)
        r, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 0], q[:, 2])
        en = step(.0160, .0150, r) * (q[:, 1] > .003)
        col = mix(m["col"], hexc("#20407A"), en)
        s_ = step(.0008, -.0004, r - .0085 * (1 + .42 * np.cos(a * 5))) * en
        return dict(col=mix(col, hexc("#FFF3C4"), s_), rough=m["rough"], metal=.9 * (1 - en))
    sf.hang(ch, "badge", [(starb, starp)], (-.052, -.012, -.052), (.052, .022, .052), 620, vox=.0019, uv=1.5)
    nf = Frame(sh0, -.144, -.16, .968, False, .03, .006)
    RIB = [("#8E2A26", "#F0E6CC", "#8E2A26"), ("#20407A", "#E5AE3A", "#20407A"), ("#2E5A34", "#F0E6CC", "#B8322A")]

    def ribp(c, q):
        i = np.clip(np.floor((q[:, 0] + .0405) / .027), 0, 2).astype(int)
        u = ((q[:, 0] + .0405) / .027) % 1
        C = np.array([[hexc(k) for k in r] for r in RIB])
        k = np.where(np.abs(u - .5) < .14, 1, np.where(u < .5, 0, 2))
        col = C[i, k].astype(F) * (.86 + .14 * np.sin(q[:, 2] * 2600))[:, None]
        return dict(col=mix(col, hexc("#1A1410"), step(.44, .48, np.abs(u - .5))), rough=.8)

    def platep(c, q):
        m = metal(c, GOLD, GOLD_DK, GOLD_LT, 4)
        on = (np.abs(q[:, 0]) < .0365) & (np.abs(q[:, 2]) < .0085) & (q[:, 1] > .002)
        sc = np.minimum(np.abs(q[:, 2] - .0030 - .0016 * np.sin(q[:, 0] * 520) * np.sin(q[:, 0] * 190 + 1)), np.abs(q[:, 2] + .0035 - .0010 * np.sin(q[:, 0] * 430 + 2)) + 9 * (q[:, 0] > .012))      # two engraved squiggles, no letters
        col = mix(hexc("#1E1C1B"), hexc("#F4EBCB"), step(.0012, .0006, sc) * (np.abs(q[:, 0]) < .031))
        return dict(col=np.where(on[:, None], col, m["col"]), rough=.35, metal=np.where(on, 0, .85).astype(F))
    nf.hang(ch, "plate", [(lambda q: box(q, (0, .002, -.002), (.041, .0045, .0125), .002), platep), (lambda q: box(q, (0, .002, .023), (.0405, .0045, .0085), .001), ribp)], (-.05, -.01, -.02), (.05, .015, .038), 260, bone=None, vox=.0021, uv=1.6)
    # whistle on a plaited cord, pen in the pocket
    CPT = [front(lambda P: sh0(P), x, z, -.7)[0] + A(0, -.010 - .014 * (x < .05), 0) for x, z in ((.120, 1.085), (.116, 1.030), (.092, .965), (.062, .905), (.032, .855))]
    WH = front(sh0, -.004, .830, -.7)[0] + A(0, -.036, 0)
    WC = curve([*[tuple(p) for p in CPT], tuple(WH + A(.004, .004, .022))], 4)

    def cordw(P):
        q = mx(P)
        return chain(q, WC, [.0046] * len(WC)) - .0008 * np.sin((q[:, 2] + q[:, 0] * .6) * 900)
    wq = lambda P: (P - WH) @ rotm(0, 24, 0)

    def whistle(P):
        w = wq(P)
        b = np.maximum(np.hypot(w[:, 0], w[:, 2]) - .0185, np.abs(w[:, 1]) - .0115)
        b = smin(b, box(w, (.024, 0, .010), (.024, .0100, .0078), .002), .003)
        b = np.minimum(np.maximum(b, -box(w, (.012, 0, .021), (.0060, .0080, .0070), .001)), torus(w, (0, 0, .027), .0075, .0022, rotm(90, 0, 0)))
        return b
    many(ch, "whistle", [(cordw, lambda c: dict(col=mix(hexc("#A89C80"), hexc("#F7F2E2"), .5 + .5 * np.sin((c.P[:, 2] + np.abs(c.P[:, 0]) * .6) * 900)), rough=.85)), (whistle, lambda c: metal(c, **STEEL))], ((-.14, -.27, .78), (.14, .0, 1.12)), 1200, None, .0022, cast=False, hide=False, uv=1.2)
    pf = Frame(sh0, .172, -.15, .945, False, .03, .010)
    pf.hang(ch, "pen", [(lambda q: np.minimum(cone(q, (0, 0, -.03), (0, 0, .020), .0055, .0055), box(q, (0, .0068, .006), (.0020, .0014, .017), .001)), lambda c, q: dict(metal(c), col=np.where((q[:, 2] > .012)[:, None], GOLD, hexc("#1E2A5A")), metal=np.where(q[:, 2] > .012, .8, 0).astype(F))),
                        (lambda q: cone(q, (.013, 0, -.03), (.014, 0, .012), .0050, .0050), lambda c, q: dict(col=hexc("#B8322A"), rough=.35))], (-.012, -.012, -.035), (.025, .015, .030), 240, bone=None, vox=.0019, uv=1.4)
    # belt: radio, keys, stick, handcuffs, clipboard
    WS = lambda P: waist(P) - F(.0195)
    Frame(WS, .205, .010, WZ).hang(ch, "radio", radio_items(), (-.055, -.02, -.12), (.055, .075, .185), 1400, vox=.0030, uv=1.15)
    Frame(WS, -.165, -.085, WZ).hang(ch, "keys", key_items(4), (-.075, -.01, -.180), (.075, .040, .030), 1000, vox=.0021, uv=1.0)
    Frame(WS, -.200, .050, WZ).hang(ch, "stick", baton_items(), (-.035, -.01, -.22), (.035, .065, .115), 700, vox=.0028, uv=1.1)
    Frame(WS, .075, .16, WZ).hang(ch, "handcuffs", cuff_items(), (-.055, -.01, -.105), (.058, .045, .038), 700, vox=.0024)
    Frame(WS, -.080, .16, WZ, lift=.006).hang(ch, "clip", board_items(), (-.075, -.02, -.19), (.085, .045, .042), 620, vox=.0028)
    FOOT = (.200, -.058)
    ch.add(Part("boots", lambda P: boot(mx(P), 1, c=FOOT, w=.074, l=.172, shaft=.078, top=.150, toe=1.05)[0], ((-.32, -.28, -.01), (.32, .16, .19)),
                boots_p(FOOT, .172, hexc("#2C211C"), hexc("#9A7E62")), 2000, lambda P: .0007 * fbm(P, 70, 3, 1) - .0012 * bell((P[:, 1] + .120 + .02 * vnoise(P, 30, 2)) / .012 % 1, .5, .14) * bell(P[:, 1], -.125, .03) * (P[:, 2] > .05), None, .0042, smooth=2, carry=False, uv=.95))
    slim(ch, .79, .59)
    unfold(ch)
    watch(ch, "Left", .86, lambda c: dict(col=leather(c, hexc("#2A1E18"), hexc("#7A5A44")), rough=.5), hexc("#20242A") * 3.6, hexc("#B9B6B0"))
    guard_hands(ch, SK, red=.34, hairy=.22, puff=-.0015)
    return ch, "Guard_2", dict(name="Cavus")


WHO = dict(gardiyan=gardiyan, cavus=cavus)
EXTRA = dict(gardiyan=(((.15, -1, .12), (0, -.05, .82), .90), ((-.8, -.7, .15), (0, 0, .62), .95), ((.9, .5, .2), (0, .0, .60), .95), ((.6, -1, .3), (.76, -.10, .52), .50)),
             cavus=(((.15, -1, .12), (0, -.05, .92), .80), ((.3, -1, .20), (0, -.05, .32), .80), ((-.75, .8, .2), (-.05, 0, .60), .85), ((.6, -1, .3), (.76, -.10, .52), .50)))
FACE = dict(gardiyan=(0, -.10, 1.44), cavus=(0, -.08, 1.45))


def main():
    opt = {a.split("=")[0]: a.split("=")[1] for a in ARGS if "=" in a}
    for who in [a for a in ARGS if a in WHO]:
        clay = "clay" in ARGS
        ch, row, info = WHO[who]()
        ch.build(tex=int(opt.get("tex", 4096)), clay=clay, reuse="paint" in ARGS, only=opt["only"].split(",") if "only" in opt else None)
        r = ch.look(**info)
        r["tris"] = ch.tris
        print("[GUARD]", json.dumps({row: r}), flush=True)
        if not clay and "only" not in opt:
            os.makedirs(os.path.dirname(ROWS), exist_ok=True)
            rows = json.load(open(ROWS, encoding="utf8")) if os.path.exists(ROWS) else {}
            rows[row] = r
            json.dump(dict(sorted(rows.items())), open(ROWS, "w", encoding="utf8"), indent=1)
        if "nosheet" not in ARGS:
            ch.preview(face=FACE[who], fp=False, compare=False, poses="noposes" not in ARGS, extra=EXTRA[who], clay=clay, tile=int(opt.get("tile", 620)))


if __name__ == "__main__":
    main()
