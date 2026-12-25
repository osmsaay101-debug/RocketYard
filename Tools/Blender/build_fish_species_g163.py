"""
G-163: seven kinds of fish and the shark, each closed and with its belly slit open for the gutting game.

  blender --background --factory-startup --python Tools/Blender/build_fish_species_g163.py -- [names] [look] [draft]
      names  HorseMackerel Mullet SeaBass Puffer Tuna MackerelB SnapperB Shark Flesh   (none: all)
      look   only the pictures of what is already exported      side   only the pictures from the side (Side/<Name>.png)      draft  no ambient occlusion

  SourceArt/Art/Fishing/G163/SM_Fish_<Name>[_Open].fbx, SM_Shark[_Open].fbx, Textures/T_Fish_<Name>_{BC,N,ORM}.png, T_Fish_Flesh_*, cavities.json
  Pictures: Saved/FishG163

Axes as in SM_Fish_Mackerel (build_fishing_catches.py), the same export settings: head at +X, back at +Z, origin in the middle of the body.
In Unreal (x, -y, z), so length along X, height along Z.

How: the skin is a grid (rows from the inside of the mouth to the tail, columns from the back over the side to the belly); fins, eyes, teeth hang on that
grid by (t, q): t along the body, q 0 on the back .. 1 on the belly. The textures are painted texel by texel in numpy from those same numbers (scales, gill
covers, lateral line, fin rays), the relief becomes the normal map, and only the ambient occlusion is baked. The open one is the same grid with the belly's
edges folded outwards, so it wears the same textures; its inside has slot 1 with T_Fish_Flesh, one rib every second row.
All lengths in cm; metres at the export.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "Fishing", "G163")
TEX = os.path.join(OUT, "Textures")
LOOK = os.path.join(ROOT, "Saved", "FishG163")
PI = math.pi
F = np.float32


# ---- small things -----------------------------------------------------------------------------------------------------------
def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)], dtype=F)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def bump(x, c, w):
    return np.exp(-((x - c) / w) ** 2)


def unit(v):
    v = np.asarray(v, dtype=float)
    return v / max(1e-9, np.linalg.norm(v))


def lerp(a, b, k):
    k = np.asarray(k)
    if k.ndim == 1 and np.ndim(a) == 2:
        k = k[:, None]
    return a + (b - a) * k


def ramp(x, stops):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(x, xs, [rgb(s[1])[c] for s in stops]) for c in range(3)], 1).astype(F)


def pchip(xs, ys):
    """A smooth curve through points that never overshoots"""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h, d = np.diff(xs), np.diff(ys) / np.diff(xs)
    m = np.zeros(len(xs))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])

    def f(x):
        x = np.clip(np.asarray(x, float), xs[0], xs[-1])
        i = np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2)
        t = (x - xs[i]) / h[i]
        return (2 * t ** 3 - 3 * t ** 2 + 1) * ys[i] + (t ** 3 - 2 * t ** 2 + t) * h[i] * m[i] + (3 * t ** 2 - 2 * t ** 3) * ys[i + 1] + (t ** 3 - t ** 2) * h[i] * m[i + 1]
    return f


_TAB = np.random.default_rng(7).random((64, 64, 64)).astype(F)


def noise(P, f, seed=0):
    p = P.astype(F) * f + seed * 7.31
    i = np.floor(p).astype(np.int32)
    u = p - i
    u = u * u * (3 - 2 * u)
    i &= 63
    j = (i + 1) & 63
    x0, y0, z0, x1, y1, z1 = i[:, 0], i[:, 1], i[:, 2], j[:, 0], j[:, 1], j[:, 2]
    ux, uy, uz = u[:, 0], u[:, 1], u[:, 2]
    a = _TAB[x0, y0, z0] * (1 - ux) + _TAB[x1, y0, z0] * ux
    b = _TAB[x0, y1, z0] * (1 - ux) + _TAB[x1, y1, z0] * ux
    c = _TAB[x0, y0, z1] * (1 - ux) + _TAB[x1, y0, z1] * ux
    d = _TAB[x0, y1, z1] * (1 - ux) + _TAB[x1, y1, z1] * ux
    return (a * (1 - uy) + b * uy) * (1 - uz) + (c * (1 - uy) + d * uy) * uz


def fbm(P, f, n=3, seed=0):
    s, k, t = 0.0, 1.0, 0.0
    for o in range(n):
        s, t = s + k * noise(P, f * 2 ** o, seed + o), t + k
        k *= 0.5
    return s / t


def flat(s, v):
    return np.stack([s, v, np.zeros_like(s)], 1)


def hash2(i, j):
    return _TAB[(i * 7 + j * 3) & 63, (j * 11 + 5) & 63, (i + j * 17) & 63]


def scales(s, v, a):
    """Rows of overlapping scales, their free ends towards the tail -> relief 0..1, edge 0..1, a number per scale"""
    p, r = 0.56 * a, 0.64 * a
    first = np.ceil((s - r) / p).astype(np.int32)
    h, e, n = (np.zeros_like(s) for _ in range(3))
    for k in (2, 1, 0):
        i = first + k
        off = 0.5 * (i & 1)
        j = np.floor(v / a - off + 0.5).astype(np.int32)
        ds, dv = s - i * p, v - (j + off) * a
        d = np.sqrt(ds * ds + dv * dv) / r
        on = d < 1
        hh = (0.35 + 0.65 * np.clip(ds / r, -1, 1)) * (1 - smooth(0.86, 1.0, d))
        h, e, n = np.where(on, hh, h), np.where(on, smooth(0.66, 0.98, d) * smooth(-0.3, 0.3, ds / r), e), np.where(on, hash2(i, j), n)
    return h, e, n


def cells(s, v, a, jit=0.8):
    """Spots: distance to the nearest of scattered points (in units of a) and a number for that point"""
    i0, j0 = np.floor(s / a).astype(np.int32), np.floor(v / a).astype(np.int32)
    best, num = np.full_like(s, 9.0), np.zeros_like(s)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            i, j = i0 + di, j0 + dj
            x, y = hash2(i, j), hash2(i + 31, j + 17)
            d = np.hypot(s / a - i - 0.5 - (x - 0.5) * jit, v / a - j - 0.5 - (y - 0.5) * jit)
            on = d < best
            best, num = np.where(on, d, best), np.where(on, hash2(i + 9, j + 40), num)
    return best, num


# ---- the mesh and its charts --------------------------------------------------------------------------------------------------
class Mesh:
    def __init__(self):
        self.v, self.f, self.fuv, self.fat, self.fch, self.fmat, self.funi = [], [], [], [], [], [], []
        self.charts = {}

    def verts(self, P):
        P = np.asarray(P, float).reshape(-1, 3)
        n = len(self.v)
        self.v.extend(map(tuple, P))
        return np.arange(n, n + len(P))

    def chart(self, name, paint, weight=1.0):
        self.charts.setdefault(name, dict(paint=paint, weight=weight))

    def grid(self, ids, uv, at, chart, hint, uniq=True, mat=0, where=None, fin=False):
        """ids, uv, at: rows x columns; hint: the way its faces look at 'where' (row, column), by default in the middle"""
        n, m = ids.shape
        w = where or (n // 2 - (n > 1), m // 2 - (m > 1))
        V = lambda i, j: np.array(self.v[ids[i, j]])
        w = (min(w[0], n - 2), min(w[1], m - 2))
        nr = np.cross(V(w[0] + 1, w[1] + 1) - V(*w), V(w[0], w[1] + 1) - V(w[0] + 1, w[1]))
        flip = nr.dot(np.asarray(hint, float)) < 0
        for i in range(n - 1):
            for j in range(m - 1):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
                a, b, c, d = (V(*x) for x in q)
                tris = ((0, 1, 2), (0, 2, 3)) if np.linalg.norm(a - c) <= np.linalg.norm(b - d) else ((0, 1, 3), (1, 2, 3))
                if fin and i == n - 2 and j in (0, m - 2):                                  # no triangle of the two sheets may lie in the other
                    tris = ((0, 1, 3), (1, 2, 3)) if j == 0 else ((0, 1, 2), (0, 2, 3))
                for t in tris:
                    k = [q[x] for x in (t if not flip else t[::-1])]
                    vi = [int(ids[x]) for x in k]
                    if len(set(vi)) < 3:
                        continue
                    self.f.append(vi)
                    self.fuv.append([tuple(uv[x]) for x in k])
                    self.fat.append([tuple(at[x]) for x in k])
                    self.fch.append(chart), self.fmat.append(mat), self.funi.append(uniq)

    def pack(self, gap=0.004):
        """Shelves; every chart keeps its scale in cm x weight"""
        uv, ch = np.array(self.fuv, float), np.array(self.fch)
        box = {}
        for c in self.charts:
            p = uv[ch == c].reshape(-1, 2)
            box[c] = (p.min(0), (p.max(0) - p.min(0)) * self.charts[c]["weight"])
        order = sorted(box, key=lambda c: -box[c][1][1])

        def lay(k):
            x = y = row = 0.0
            at = {}
            for c in order:
                w, h = box[c][1] * k + gap
                if w > 1:
                    return None
                if x + w > 1:
                    x, y, row = 0.0, y + row, 0.0
                at[c], x, row = (x, y), x + w, max(row, h)
                if y + h > 1:
                    return None
            return at
        lo, hi = 0.0, 1.0
        for _ in range(40):
            k = (lo + hi) / 2
            lo, hi = (k, hi) if lay(k) else (lo, k)
        at = lay(lo)
        self.scale = lo
        for c in self.charts:
            self.charts[c].update(at=np.array(at[c]) + gap / 2, lo=box[c][0], k=lo * self.charts[c]["weight"])

    def atlas(self, uv, ch):
        c = self.charts[ch]
        return c["at"] + (np.asarray(uv, float) - c["lo"]) * c["k"]


# ---- the skin -----------------------------------------------------------------------------------------------------------------
class Skin:
    """G rows x (K+1) x 3, the left half (+Y) from the back (q 0) to the belly (q 1); t and m (mouth: 0 skin, 1 lips, 3 throat) per row; cut = (row, row)"""
    def __init__(self, G, t, m, cut, gape=1.10):
        self.G, self.t, self.m, self.cut, self.gape = G, np.array(t, float), np.array(m, float), cut, gape
        self.K = G.shape[1] - 1
        self.first = int(np.argmax(self.m <= 0))
        mid = np.linalg.norm(np.diff(G, axis=0), axis=2).mean(1)
        self.s = np.concatenate([[0], np.cumsum(mid)])
        seg = np.linalg.norm(np.diff(G, axis=1), axis=2)
        arc = np.concatenate([np.zeros((len(G), 1)), np.cumsum(seg, 1)], 1)
        self.w = arc - arc[:, [self.K // 2]]
        self.q = np.linspace(0, 1, self.K + 1)
        self.open = self._opened()

    def _opened(self):
        G, (a, b) = self.G.copy(), self.cut
        top_w = max(self.G[i, :, 1].max() for i in range(a, b + 1))
        self.wide = top_w
        for i in range(a, b + 1):
            u = (self.s[i] - self.s[a]) / (self.s[b] - self.s[a])
            l = max(0.0, 1 - abs(2 * u - 1) ** 2.5) ** 0.72
            C = self.G[i]
            wi, kc = C[:, 1].max(), int(C[:, 1].argmax())
            zc, zb = C[kc, 2], C[-1, 2]
            wn = wi + 0.45 * (top_w - wi) * l
            for k in range(self.K + 1):
                om, ph = smooth(0.18, 0.5, self.q[k]), np.clip((self.q[k] - self.q[kc]) / (1 - self.q[kc]), 0, 1)
                y, z = C[k, 1] + (wn - wi) * om, C[k, 2]
                if k > kc:
                    y, z = lerp(y, wn * (1 + (self.gape - 1) * ph ** 1.6), l), lerp(z, zc + (zb - zc) * 0.86 * math.sin(ph * 1.45), l)
                G[i, k, 1:] = y, z
        self.lens = [max(0.0, 1 - abs(2 * (self.s[i] - self.s[a]) / (self.s[b] - self.s[a]) - 1) ** 2.5) ** 0.72 for i in range(a, b + 1)]
        return G

    def at(self, t, q, G=None):
        """A point of the skin and the way it looks"""
        G = self.G if G is None else G
        T, f = self.t[self.first:], self.first

        def p(t, q):
            i = min(max(int(np.searchsorted(T, t)) - 1, 0), len(T) - 2)
            u = min(max((t - T[i]) / (T[i + 1] - T[i]), 0), 1)
            x = min(max(q, 0), 1) * self.K
            k = min(int(x), self.K - 1)
            A, B = G[f + i], G[f + i + 1]
            return (A[k] * (1 - x + k) + A[k + 1] * (x - k)) * (1 - u) + (B[k] * (1 - x + k) + B[k + 1] * (x - k)) * u
        e, g = 0.012 * (T[-1] - T[0]), 0.03
        n = np.cross(p(t + e, q) - p(t - e, q), p(t, q + g) - p(t, q - g))
        P = p(t, q)
        n = unit(n) if np.linalg.norm(n) > 1e-9 else np.array([0, 0, 1.0 if q < 0.5 else -1.0])
        mid = np.array([P[0], 0, 0.0])
        i = min(max(int(np.searchsorted(T, t)) - 1, 0), len(T) - 1)
        mid[2] = G[f + i, self.K // 2, 2]
        if q < 0.03 or q > 0.97:
            n = unit([n[0], 0, n[2]])
        return P, (n if n.dot(P - mid) >= 0 else -n)


def fish_rows(tg, c0, c1, ncut=16, after=6):
    head = [0.03, 0.055, 0.09, 0.125, 0.165, tg - 0.045, tg - 0.004, tg + 0.008, tg + 0.035]
    head = [t for i, t in enumerate(head) if i > 4 or t < tg - 0.055]
    return head + list(np.linspace(c0, c1, ncut + 1)) + list(np.linspace(c1, 1, after + 1)[1:]), len(head), len(head) + ncut


def fish_skin(sp):
    """sp: L, body (its part of the length), table (t, top, bottom, half width in % of L), gill, cut, mouth"""
    L, K = sp["L"], sp.get("K", 10)
    Lb = L * sp["body"]
    T = np.array(sp["table"], float)
    top, bot, wid = (pchip(T[:, 0], T[:, c] * L / 100) for c in (1, 2, 3))
    rows, ia, ib = fish_rows(sp["gill"], *sp["cut"])
    M = dict(dict(lip=0.9, open=0.45, pull=0.045, smile=0.0, jut=0.0, deep=6.0, drop=0.0), **sp["mouth"])
    q = np.linspace(0, 1, K + 1) * PI
    sn, cs = np.sin(q), np.cos(q)
    sn[0] = sn[-1] = 0
    tg, ex = sp["gill"], sp.get("round", 2.15)

    def ring(t):
        a, b, w = top(t), bot(t), wid(t)
        zc = (a + b) / 2 + sp.get("low", 0.0) * (a - b)
        out = 1 + 0.045 * smooth(tg - 0.10, tg - 0.004, t) * (t < tg) - 0.012 * (t > tg) * (1 - smooth(tg, tg + 0.09, t))
        y = w * out * np.sign(sn) * np.abs(sn) ** (2 / ex)
        z = np.where(cs > 0, zc + (a - zc) * np.abs(cs) ** (2 / ex), zc + (b - zc) * np.abs(cs) ** (2 / ex))
        x = np.full(K + 1, -t * Lb)
        x -= Lb * 0.045 * math.exp(-((t - tg) / 0.065) ** 2) * (sn ** 1.6 - 0.3 - 0.9 * np.clip(-cs, 0, 1) ** 2)
        f = max(0.0, 1 - t / 0.16) ** 2
        x += f * (-M["pull"] * L * sn ** 3 + M["jut"] * L * np.clip(-cs, 0, 1) - M["jut"] * 0.4 * L * np.clip(cs, 0, 1))
        z = z + f * M["smile"] * L * sn ** 4
        return np.stack([x, y, z], 1)
    G = [ring(t) for t in rows]
    C, mid = G[0], G[0].mean(0)
    r = M["lip"] * L / 100

    def lip(dx, ky, kz, add):
        R = C.copy()
        d = np.stack([np.zeros(K + 1), sn, cs], 1)
        R[:, 1], R[:, 2] = C[:, 1] * ky, mid[2] + (C[:, 2] - mid[2]) * kz
        return R + d * add + np.array([dx, 0, M["drop"] * 0])
    o = M["open"]
    pre = [lip(0.55 * r, 1, 1, 0.55 * r), lip(1.35 * r, 0.98, 0.85, 0.15 * r), lip(1.0 * r, 0.86, o + 0.12, -0.18 * r), lip(-2.6 * r, 0.8, o + 0.05, -0.2 * r)]
    end = np.repeat([[mid[0] - M["deep"] * L / 100, 0, mid[2]]], K + 1, 0)
    pre = [end] + pre[::-1]
    G = np.array(pre + G)
    G[:, 0, 1] = G[:, -1, 1] = 0
    t = [-0.05, -0.04, -0.03, -0.02, -0.01] + rows
    m = [3.0, 2.3, 1.5, 1.0, 0.45] + [0.0] * len(rows)
    tail = np.repeat([[G[-1, :, 0].mean() - 0.3, 0, G[-1, :, 2].mean()]], K + 1, 0)
    G, t, m = np.concatenate([G, tail[None]]), t + [1.004], m + [0.0]
    sk = Skin(G, t, m, (ia + 5, ib + 5), sp.get("gape", 1.10))
    sk.Lb = Lb
    return sk


# ---- parts ----------------------------------------------------------------------------------------------------------------------
class Fish:
    def __init__(self, name, sp, skin, opened):
        self.name, self.sp, self.skin, self.o, self.me = name, sp, skin, opened, Mesh()
        self.G = skin.open if opened else skin.G

    def S(self, t, q):
        return self.skin.at(t, q, self.G)

    def body(self, paint, both=False):
        sk, me, G = self.skin, self.me, self.G
        n, K = len(G), sk.K
        left = me.verts(G).reshape(n, K + 1)
        R = G * [1, -1, 1]
        right = me.verts(R).reshape(n, K + 1)
        a, b = sk.cut
        for i in range(n):
            right[i, 0] = left[i, 0]
            if not (self.o and a < i < b):
                right[i, K] = left[i, K]
        for i in (0, n - 1):
            left[i, :] = right[i, :] = left[i, 0]
        uv = np.stack([np.repeat(sk.s[:, None], K + 1, 1), sk.w], 2)
        at = np.stack([np.repeat(sk.t[:, None], K + 1, 1), np.repeat(sk.q[None], n, 0), np.repeat(sk.m[:, None], K + 1, 1), np.ones((n, K + 1))], 2)
        me.chart("body", paint)
        w = ((a + b) // 2, 2)
        nr = sk.at(sk.t[w[0]], sk.q[2])[1]
        me.grid(left, uv, at, "body", nr, where=w)
        if both:
            me.chart("bodyR", paint)
            at = at * [1, 1, 1, -1]
        me.grid(right, uv, at, "bodyR" if both else "body", nr * [1, -1, 1], uniq=both, where=w)
        if self.o:
            self.flesh(left, right)

    def flesh(self, left, right):
        """Lips and the hollow: rows shared with the skin, a rib every second row; u = row / 8, v from the skin's edge 0 to the backbone 1"""
        sk, me, G = self.skin, self.me, self.G
        a, b = sk.cut
        K, W = sk.K, sk.wide
        lipv, wallv = [0, 0.05, 0.10, 0.15, 0.20, 0.25], [0.40, 0.55, 0.70, 0.85, 1.0]
        P = np.zeros((b - a + 1, 11, 3))
        roof = self.sp.get("roof", 0.5)
        for i in range(a, b + 1):
            l, E, C = sk.lens[i - a], G[i, K], sk.G[i]
            kc = int(C[:, 1].argmax())
            r = self.sp.get("lips", 0.21) * W * (0.3 + 0.7 * l) * min(1.0, l * 3)
            prof = [(0, 0), (0.34, -0.42), (0.10, -0.98), (-0.62, -1.12), (-1.18, -0.62), (-1.32, 0.10)]
            for j, (dy, dz) in enumerate(prof):
                P[i - a, j] = E + np.array([0, dy * r, dz * r])
            yi = max(E[1] - 1.32 * r, 0.12 * W * min(1.0, l * 3))
            P[i - a, 4, 1], P[i - a, 5, 1] = max(P[i - a, 4, 1], yi), yi
            z0 = P[i - a, 5, 2]
            top_z = min(C[kc, 2] + roof * (C[0, 2] - C[kc, 2]), z0 + 2.15 * yi / max(l, 0.35))                    # not deeper than wide
            zr = lerp(z0, max(top_z, z0 + 0.6), min(1.0, l) ** 0.7)
            rib = (0.055 if (i - a) % 2 else -0.03) * W * l
            for j, (ky, kz, kr) in enumerate(((1.0, 0.30, 1), (0.98, 0.62, 1), (0.82, 0.88, 0.8), (0.42, 1.0, 0.4), (0.0, 0.90, 0.3))):
                P[i - a, 6 + j] = (E[0], max(0, yi * ky - rib * kr * (ky > 0)), lerp(z0, zr, kz) - rib * (1 - ky) * 0.6)
        n = len(P)
        uv = np.zeros((n, 11, 2))
        uv[..., 0], uv[..., 1] = np.arange(n)[:, None] / 8.0, np.array(lipv + wallv)[None]
        at = np.zeros((n, 11, 4))
        me.chart("flesh", None)
        for side, skin in ((1, left), (-1, right)):
            ids = me.verts(P * [1, side, 1]).reshape(n, 11)                 # its own edge: the cut stays crisp
            if side > 0:
                spine = ids[:, 10].copy()
            ids[:, 10] = spine
            for i in (0, n - 1):
                ids[i, :] = spine[i] if side < 0 else ids[i, 10]
                me.v[int(spine[i])] = tuple(P[i, 0] * [1, 0, 1])
            me.grid(ids, uv, at, "flesh", (0, 0, -1), mat=1, where=(n // 2, 8), uniq=side > 0)
        c = n // 2
        lo, hi = P[c, 5, 2], P[c, 10, 2]
        deep = P[c, 9, 2] - P[:, 3, 2].min()
        xs = P[:, 0, 0]
        self.cavity = dict(centre=[(xs[0] + xs[-1]) / 2, 0.0, (lo + P[c, 9, 2]) / 2], half_length=abs(xs[0] - xs[-1]) / 2, half_width=P[c, 5, 1], depth=deep,
                           lip_z=P[:, 3, 2].min(), floor_z=P[c, 9, 2], half_width_outer=P[c, 1, 1])

    def fin(self, chart, base, tip, side, thick, paint, rows=2, bow=None, two=False, uniq=True, weight=1.0, edge=0.42, attr=None):
        """base, tip: points of the rays; two sheets that meet at the edge. side: the way the first one looks"""
        me = self.me
        B, T = np.asarray(base, float), np.asarray(tip, float)
        n, side = len(B), unit(side)
        r = np.linspace(0, 1, rows + 1)
        a = np.linspace(0, 1, n)
        bow = np.zeros((n, 3)) if bow is None else np.asarray(bow, float)
        P = B[None] + (T - B)[None] * r[:, None, None] + bow[None] * (4 * r * (1 - r))[:, None, None]
        th = thick * (1 - r[:, None]) ** 0.75 * np.clip(4 * a * (1 - a), 0, 1)[None] ** edge / 2
        wide = 0.5 * (np.linalg.norm(np.diff(B, axis=0), axis=1).sum() + np.linalg.norm(np.diff(T, axis=0), axis=1).sum())
        high = np.linalg.norm(T - B, axis=1).mean()
        uv = np.stack([np.repeat(a[None] * wide, rows + 1, 0), np.repeat(r[:, None] * high, n, 1)], 2)
        at = np.stack([np.repeat(a[None], rows + 1, 0), np.repeat(r[:, None], n, 1), np.ones((rows + 1, n)), np.ones((rows + 1, n))], 2)
        me.chart(chart, paint, weight)
        if two:
            me.chart(chart + "B", paint, weight)
        for k, sgn in enumerate((1, -1)):
            ids = me.verts(P + side * sgn * th[..., None]).reshape(rows + 1, n)
            me.grid(ids, uv, at * [1, 1, sgn, 1], chart + ("B" if two and k else ""), side * sgn, uniq=uniq and (k == 0 or two), fin=True)

    def median(self, chart, t0, t1, high, paint, rays, q=0, lean=35, sink=0.12, thick=0.5, wave=0.0, scallop=0.0, rows=2, bow=0.12, fan=0.0, weight=1.0, uniq=True):
        """A fin on the back (q 0) or below (q 1). high: function of 0..1 or table; lean, fan: degrees backwards, more towards the end"""
        n = 2 * rays - 1
        h = pchip(*zip(*high)) if not callable(high) else high
        hs = np.array([float(h(i / (n - 1))) for i in range(n)])
        for i in range(1, n, 2):
            hs[i] = (hs[i - 1] + hs[i + 1]) / 2 * (1 - scallop)
        B, T, W = [], [], []
        up = 1 if q < 0.5 else -1
        for i in range(n):
            a = i / (n - 1)
            p, _ = self.S(t0 + (t1 - t0) * a, q)
            g = math.radians(lean + fan * a)
            d = np.array([-math.sin(g), 0, up * math.cos(g)])
            p = np.array([p[0], 0, p[2]])
            B.append(p - np.array([0, 0, up]) * (sink * max(h(0.3), h(0.6))))
            T.append(p + d * hs[i] + np.array([0, wave * math.sin(i * 1.9), 0]))
            W.append(np.array([-1, 0, up * 0.6]) * -bow * hs[i] * 0.5)
        self.fin(chart, B, T, (0, 1, 0), thick, paint, rows, W, weight=weight, uniq=uniq)

    def pair(self, chart, t, q0, q1, dt, length, paint, rays, out=35, a0=25, a1=-55, thick=0.45, two=False, rows=2, scallop=0.0, sink=0.6, weight=1.0, bow=0.10, down=0.0, flat_=False):
        """Two fins at the sides. length: table over 0..1 (upper ray to lower); out: degrees off the body; a0..a1: the fan, 0 = straight back"""
        n = 2 * rays - 1
        h = pchip(*zip(*length))
        hs = [float(h(i / (n - 1))) for i in range(n)]
        for i in range(1, n, 2):
            hs[i] = (hs[i - 1] + hs[i + 1]) / 2 * (1 - scallop)
        P0, N = self.S(t + dt / 2, (q0 + q1) / 2)
        o, dn = math.radians(out), math.radians(down)
        e1 = np.array([-math.cos(o), math.sin(o) * math.cos(dn), -math.sin(o) * math.sin(dn)])
        e2 = np.array([0, math.sin(dn), math.cos(dn)]) if not flat_ else np.array([math.sin(o), math.cos(o) * math.cos(dn), -math.cos(o) * math.sin(dn)])     # flat: like a wing
        e2 = unit(e2 - e1 * e2.dot(e1))
        B, T, W = [], [], []
        for i in range(n):
            a = i / (n - 1)
            p, nn = self.S(t + dt * a, q0 + (q1 - q0) * a)
            g = math.radians(a0 + (a1 - a0) * a)
            d = e1 * math.cos(g) + e2 * math.sin(g)
            B.append(p - nn * sink - d * sink * 0.5)
            T.append(p + d * hs[i])
            W.append(np.cross(e1, e2) * bow * hs[i])
        s = np.cross(e1, e2)
        s = s if s[1] > 0 or (abs(s[1]) < 0.2 and s[2] > 0) else -s
        m = np.array([1, -1, 1])
        self.fin(chart, B, T, s, thick, paint, rows, W, two=two, weight=weight)
        self.fin(chart, np.array(B) * m, np.array(T) * m, s * m, thick, paint, rows, np.array(W) * m, two=two, uniq=False, weight=weight)

    def tail(self, chart, half, tips, paint, rays=11, rows=3, thick=1.0, x0=None, low=None, weight=1.0, scallop=0.0, sink=1.0, bow=0.0):
        """tips: from the upper end to the middle, (dx behind the body's end, z); low: the lower half from the middle down (None: mirrored)"""
        G = self.G[-2]
        x, z = (G[:, 0].mean() if x0 is None else x0), G[:, 2].mean()
        pts = list(tips) + ([(a, -b) for a, b in tips[::-1]][1:] if low is None else list(low)[1:])
        pts = np.array(pts, float)
        d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
        n = 2 * rays - 1
        u = np.linspace(0, d[-1], n)
        tx, tz = pchip(d, pts[:, 0])(u), pchip(d, pts[:, 1])(u)
        B, T, W = [], [], []
        for i in range(n):
            a = 1 - 2 * i / (n - 1)
            b = np.array([x + sink, 0, z + half * a])
            p = np.array([x - tx[i], 0, z + tz[i]])
            if i % 2 and scallop:
                p = b + (p - b) * (1 - scallop)
            B.append(b), T.append(p), W.append(np.array([bow * 0.5, 0, bow * a]) * abs(a))
        self.fin(chart, B, T, (0, 1, 0), thick, paint, rows, W, weight=weight)

    def eye(self, t, q, R, paint, skin_paint, gaze=((0, 0), (0, 0)), sunk=0.30, lid=None, low_lid=None, fwd=0.28, up=0.10, rim=1.0, segs=12, weight=2.4):
        """gaze: (forward, up) for the left and the right eye; lid: (how far it comes down 0..1, its tilt in degrees)"""
        me = self.me
        P, N = self.S(t, q)
        for side, uniq, g in ((1, True, gaze[0]), (-1, False, gaze[1])):
            m = np.array([1, side, 1])
            n = N * m
            d = unit(n + np.array([fwd, 0, up]))
            C = P * m - n * sunk * R
            look = unit(d + np.array([g[0], 0, g[1]]))
            h = unit(np.array([1.0, 0, 0]) - look * look[0])                                                    # forward along the head
            v = np.cross(look, h)
            v = v if v[2] > 0 else -v
            cap, rings = 2.0, 4
            ids, uv, at = np.zeros((rings + 1, segs + 1), int), np.zeros((rings + 1, segs + 1, 2)), np.zeros((rings + 1, segs + 1, 4))
            for i in range(rings + 1):
                b = cap * (i / rings) ** 1.0
                ps = [C + R * (look * math.cos(b) + (h * math.cos(2 * PI * j / segs) + v * math.sin(2 * PI * j / segs)) * math.sin(b)) for j in range(segs)]
                k = me.verts(ps if i else [ps[0]])
                ids[i, :segs] = k if i else k[0]
                ids[i, segs] = ids[i, 0]
                for j in range(segs + 1):
                    w = (b / cap * math.cos(2 * PI * j / segs), b / cap * math.sin(2 * PI * j / segs))
                    uv[i, j], at[i, j] = (w[0] * R * 1.2, w[1] * R * 1.2), (w[0], w[1], 0, 0)
            me.chart("eye", paint, weight)
            me.grid(ids, uv, at, "eye", look, uniq=uniq, where=(0, 1))
            # the rim it sits in
            h0 = unit(np.array([1.0, 0, 0]) - d * d[0])
            v0 = np.cross(d, h0)
            v0 = v0 if v0[2] > 0 else -v0
            prof = [(1.42, -0.42), (1.24, 0.22), (1.02, 0.42), (0.90, 0.22)]
            ids, uv, at = (np.zeros((4, segs + 1) + x, y) for x, y in (((), int), ((2,), float), ((4,), float)))
            for i, (a, b) in enumerate(prof):
                k = me.verts([C + R * ((h0 * math.cos(2 * PI * j / segs) + v0 * math.sin(2 * PI * j / segs)) * (1 + (a - 1) * rim if i < 3 else a) + d * b * (sunk + 0.55)) for j in range(segs)])
                ids[i, :segs], ids[i, segs] = k, k[0]
                for j in range(segs + 1):
                    uv[i, j], at[i, j] = (j / segs * 2 * PI * R, i * 0.35 * R), (j / segs, i / 3, 0, 0)
            me.chart("rim", skin_paint)
            hint = unit(d + h0 * math.cos(2 * PI * 2.5 / segs) + v0 * math.sin(2 * PI * 2.5 / segs))
            me.grid(ids, uv, at, "rim", hint, uniq=uniq, where=(1, 2))
            for name, L, s in (("lid", lid, 1), ("lidlow", low_lid, -1)):
                if not L:
                    continue
                w = math.radians(L[1])
                hh, vv = h0 * math.cos(w) + v0 * math.sin(w) * s, (v0 * math.cos(w) - h0 * math.sin(w) * s) * s
                b0 = math.radians(78 - 78 * L[0])
                ids, uv, at = (np.zeros((5, 7) + x, y) for x, y in (((), int), ((2,), float), ((4,), float)))
                for i in range(5):
                    r = R * (0.98 if i == 0 else 1.13 if i == 1 else 1.12)
                    b = b0 if i < 2 else b0 + (math.radians(118) - b0) * (i - 1) / 3
                    for j in range(7):
                        g2 = math.radians(-88 + 176 * j / 6)
                        ids[i, j] = me.verts([C + r * (math.cos(g2) * (math.cos(b) * d + math.sin(b) * vv) + math.sin(g2) * hh)])[0]
                        uv[i, j], at[i, j] = (j / 6 * 2.6 * R, i / 4 * 1.7 * R), (j / 6, i / 4, 0, 1)
                me.chart("lid", skin_paint)
                me.grid(ids, uv, at, "lid", unit(d + vv), uniq=uniq and s > 0, where=(2, 2))

    def cone(self, chart, P, d, r, h, paint, sides=3, flat_=1.0, across=(1, 0, 0), curl=(0, 0, 0), mid=False, uniq=False, weight=1.0, belly=1.25):
        """Teeth, spines: one chart for all"""
        me = self.me
        d = unit(d)
        x = unit(np.asarray(across, float) - d * d.dot(across))
        y = np.cross(d, x)
        lv = [(0, 1.0)] + ([(0.5, 0.62 * belly)] if mid else []) + [(1, 0)]
        n = len(lv)
        ids, uv, at = (np.zeros((n, sides + 1) + q, k) for q, k in (((), int), ((2,), float), ((4,), float)))
        for i, (a, k) in enumerate(lv):
            c = np.asarray(P, float) + d * h * a + np.asarray(curl, float) * a * a * h
            ps = [c + (x * math.cos(2 * PI * j / sides) + y * math.sin(2 * PI * j / sides) * flat_) * r * k for j in range(sides)]
            v = me.verts(ps if k else [c])
            ids[i, :sides] = v if k else v[0]
            ids[i, sides] = ids[i, 0]
            for j in range(sides + 1):
                uv[i, j], at[i, j] = (j / sides * 4 * r, a * h), (j / sides, a, 0, 0)
        first = chart not in me.charts
        me.chart(chart, paint, weight)
        me.grid(ids, uv, at, chart, unit(y + x * 0.5 + d * 0.1), uniq=first or uniq, where=(0, 0))

    def tube(self, chart, pts, r, paint, sides=5, uniq=True, weight=1.0):
        me, pts = self.me, np.asarray(pts, float)
        n = len(pts)
        rs = r if hasattr(r, "__len__") else [r] * n
        ids, uv, at = (np.zeros((n, sides + 1) + q, k) for q, k in (((), int), ((2,), float), ((4,), float)))
        run, x = 0.0, None
        for i in range(n):
            d = unit(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
            x = unit(np.cross(d, [0.3, 1, 0.2])) if x is None else unit(x - d * d.dot(x))
            y = np.cross(d, x)
            run += np.linalg.norm(pts[i] - pts[i - 1]) if i else 0
            k = me.verts([pts[i] + (x * math.cos(2 * PI * j / sides) + y * math.sin(2 * PI * j / sides)) * rs[i] for j in range(sides)])
            ids[i, :sides], ids[i, sides] = k, k[0]
            for j in range(sides + 1):
                uv[i, j], at[i, j] = (run, j / sides * 2 * PI * max(rs)), (run, j / sides, i / (n - 1), 0)
        me.chart(chart, paint, weight)
        i = n // 2
        g = 2 * PI * 0.5 / sides
        d = unit(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        mid = np.mean([me.v[k] for k in ids[i, :sides]], 0)
        me.grid(ids, uv, at, chart, (np.array(me.v[ids[i, 0]]) + np.array(me.v[ids[i, 1]])) / 2 - mid, uniq=uniq, where=(min(i, n - 2), 0))

    def blob(self, chart, C, size, paint, u=10, v=5, uniq=True, weight=1.0, bend=0.0):
        """An egg: the tongue"""
        ids, uv, at = (np.zeros((v + 1, u + 1) + q, k) for q, k in (((), int), ((2,), float), ((4,), float)))
        for i in range(v + 1):
            b = PI * i / v
            ps = [np.asarray(C) + np.array([math.cos(b) * size[0], math.sin(b) * math.cos(2 * PI * j / u) * size[1], math.sin(b) * math.sin(2 * PI * j / u) * size[2] + bend * math.cos(b) ** 2 * (math.cos(b) > 0)]) for j in range(u)]
            k = self.me.verts(ps if 0 < i < v else [ps[0]])
            ids[i, :u] = k if 0 < i < v else k[0]
            ids[i, u] = ids[i, 0]
            for j in range(u + 1):
                uv[i, j], at[i, j] = (i / v * 2 * size[0], j / u * PI * (size[1] + size[2])), (i / v, j / u, 0, 0)
        self.me.chart(chart, paint, weight)
        self.me.grid(ids, uv, at, chart, (0, math.cos(2 * PI / u * 1.5), math.sin(2 * PI / u * 1.5)), uniq=uniq, where=(v // 2, 1))


# ---- painting ---------------------------------------------------------------------------------------------------------------------
def paint_fin(c0, c1, edge, rays, ray=None, spots=None, soft=True, foot=None, hard=0.05, dark=0.72):
    c0, c1, edge = rgb(c0), rgb(c1), rgb(edge)
    ray = rgb(ray) if ray else None

    def f(d):
        a, r = d["at"][:, 0], d["at"][:, 1]
        x = a * (rays - 1)
        dd = np.abs(x - np.round(x))
        split = np.clip((r - 0.35) * 0.45, 0, 0.21) if soft else 0
        rd = np.exp(-((dd - split) / 0.085) ** 2)
        n = fbm(d["P"], 0.55 * d["f"], 3, 4)
        col = lerp(np.repeat(c0[None], len(a), 0), c1, smooth(0.05, 0.85, r + 0.25 * (n - 0.5)))
        mem = 1 - rd
        col = col * (1 - 0.20 * mem * smooth(0.0, 0.5, r) + 0.0)[:, None]
        col = lerp(col, (ray if ray is not None else np.clip(c1 * 1.22 + 0.04, 0, 1)), 0.62 * rd * smooth(0.02, 0.25, r))
        col = lerp(col, edge, 0.75 * smooth(0.80, 0.97, r + 0.10 * (n - 0.5)))
        if spots:
            e, k = cells(d["uv"][:, 0], d["uv"][:, 1], spots[1])
            col = lerp(col, rgb(spots[0]), 0.7 * (1 - smooth(0.20, 0.32, e)))
        if foot is not None:
            col = lerp(col, rgb(foot), 1 - smooth(0.04, 0.26, r + 0.1 * (n - 0.5)))
        col = col * (dark + (1 - dark) * smooth(0.0, 0.18, r))[:, None] * (0.92 + 0.16 * n)[:, None]
        seg = 0.35 * smooth(0.35, 0.6, r) * (np.sin(r * 90) > 0.72) if soft else 0
        H = hard * d["cm"] * (rd * (1 - 0.6 * r) * (1 - seg) + 0.25 * n)
        return col, H, 0.34 + 0.12 * mem, np.full_like(a, 0.03)
    return f


def paint_eye(white, iris, iris2, ri=0.52, rp=0.30, ring="#1C1714", glint=(0.16, 0.22), off=(0, 0)):
    white, iris, iris2, ring = rgb(white), rgb(iris), rgb(iris2), rgb(ring)

    def f(d):
        x, y = d["at"][:, 0] - off[0], d["at"][:, 1] - off[1]
        r, g = np.hypot(x, y), np.arctan2(y, x)
        k = fbm(flat(np.cos(g) * 3.1 + 5, np.sin(g) * 3.1 + 5), 1.6, 3)
        w = 0.012
        full = np.hypot(d["at"][:, 0], d["at"][:, 1])
        col = np.repeat(white[None], len(r), 0) * (1 - 0.35 * smooth(0.5, 0.95, full))[:, None]
        vein = smooth(0.62, 0.70, fbm(flat(x * 5, y * 5), 1.7, 3, 8)) * smooth(0.5, 0.8, full)
        col = lerp(col, rgb("#C8604E"), 0.30 * vein)
        ir = lerp(np.repeat(iris2[None], len(r), 0), iris, smooth(rp, ri, r + 0.22 * (k - 0.5)))
        ir = ir * (0.86 + 0.30 * smooth(-0.2, 0.5, -y / max(ri, 0.01)))[:, None]
        col = lerp(col, ir, 1 - smooth(ri - w, ri + w, r))
        col = lerp(col, ring, 0.85 * bump(r, ri, 0.035))
        col = lerp(col, rgb("#0B0A0D"), 1 - smooth(rp - w, rp + w, r))
        gl = 1 - smooth(0.075, 0.100, np.hypot(x - glint[0], y - glint[1]))
        gl2 = 1 - smooth(0.028, 0.045, np.hypot(x + glint[0] * 0.75, y + glint[1] * 0.75))
        col = lerp(col, np.array([1, 1, 1], F), np.maximum(gl, 0.7 * gl2))
        return col, np.zeros_like(r), np.full_like(r, 0.07), np.zeros_like(r)
    return f


def paint_skin(c, c2, wr=1.0):
    """Lids and the rims of the eyes"""
    c, c2 = rgb(c), rgb(c2)

    def f(d):
        a, b = d["at"][:, 0], d["at"][:, 1]
        n = fbm(d["P"], 1.1 * d["f"], 3, 2)
        col = lerp(np.repeat(c[None], len(a), 0), c2, smooth(0.35, 0.65, n) * 0.6)
        lid = d["at"][:, 3]
        fold = np.where(lid > 0.5, bump(b, 0.52, 0.045) + bump(b, 0.68, 0.035), bump(b, 0.45, 0.07))
        col = col * (1 - 0.35 * fold * wr)[:, None]
        col = lerp(col, rgb("#2A1B1A"), np.where(lid > 0.5, 1 - smooth(0.10, 0.26, b), smooth(0.80, 1.0, b)) * 0.75)
        return col, d["cm"] * (-0.10 * fold + 0.05 * n), np.full_like(a, 0.30), np.zeros_like(a)
    return f


def paint_tooth(root="#B99A6A", c="#F1E9D2", line=True):
    root, c = rgb(root), rgb(c)

    def f(d):
        a, b = d["at"][:, 0], d["at"][:, 1]
        n = fbm(flat(a * 7, b * 3), 1.5, 3)
        col = lerp(np.repeat(root[None], len(a), 0), c, smooth(0.0, 0.42, b + 0.25 * (n - 0.5)))
        col = col * (0.94 + 0.10 * n)[:, None]
        return col, 0.02 * d["cm"] * n * line, np.full_like(a, 0.20), np.zeros_like(a)
    return f


def paint_tongue(d):
    a, b = d["at"][:, 0], d["at"][:, 1]
    n = fbm(d["P"], 2.2 * d["f"], 3)
    col = lerp(np.repeat(rgb("#C9545A")[None], len(a), 0), rgb("#E58C86"), n)
    col = col * (1 - 0.35 * bump(b, 0.25, 0.03))[:, None] * (1 - 0.5 * smooth(0.45, 0.9, a))[:, None]
    return col, 0.06 * d["cm"] * n, np.full_like(a, 0.16), np.zeros_like(a)


def paint_rust(d):
    n = fbm(d["P"], 1.3 * d["f"], 4)
    col = lerp(np.repeat(rgb("#6F6A64")[None], len(n), 0), rgb("#9A4E22"), smooth(0.42, 0.58, n))
    col = lerp(col, rgb("#4A2716"), smooth(0.60, 0.72, n))
    return col, 0.12 * n, 0.45 + 0.35 * smooth(0.42, 0.58, n), 0.8 * (1 - smooth(0.42, 0.58, n))


def paint_fish(sp, skin):
    """The skin of the seven; sp['coat'] adds what is special"""
    L, tg = sp["L"], sp["gill"]
    c = sp["paint"]
    lat = pchip(*zip(*c.get("lateral", ((0, 0.40), (0.25, 0.36), (0.6, 0.47), (1, 0.5)))))

    def f(d):
        pn = [skin.at(t, q)[0] for t, q in c.get("nostrils", ((0.055, 0.28), (0.075, 0.27)))]
        t, q, m = d["at"][:, 0], d["at"][:, 1], d["at"][:, 2]
        s, v, P, cm = d["uv"][:, 0], d["uv"][:, 1], d["P"], d["cm"]
        n1, n2 = fbm(P, 0.10 * d["f"], 3), fbm(P, 0.7 * d["f"], 3, 5)
        col = ramp(np.clip(q + 0.09 * (n1 - 0.5) + 0.03 * (n2 - 0.5), 0, 1), c["ramp"])
        silver = smooth(0.30, 0.46, q)
        head = 1 - smooth(tg - 0.01, tg + 0.01, t)
        H = np.zeros_like(t)
        extra = {}
        d.update(n1=n1, n2=n2, head=head)
        if "coat" in sp:
            col, H = sp["coat"](d, col, H, extra)
        # scales
        a = c.get("scale", 1.15) * cm
        if a > 0:
            h, e, r = scales(s, v, a)
            ms = smooth(tg + 0.012, tg + 0.05, t) * (1 - 0.7 * smooth(0.90, 1.0, t)) * c.get("scaly", 1.0)
            ms = np.maximum(ms, 0.35 * head * smooth(0.10, 0.17, t) * (1 - smooth(tg - 0.05, tg - 0.02, t)) * c.get("cheek", 1.0))
            shade = 1 + ms * (0.24 * (r - 0.5) + 0.16 * (h - 0.45) - 0.34 * e)
            col = col * shade[:, None]
            tint = lerp(np.repeat(rgb(c.get("shine", ("#E9B9C8", "#A9E4DC"))[0])[None], len(t), 0), rgb(c.get("shine", ("#E9B9C8", "#A9E4DC"))[1]), smooth(0.3, 0.7, r))
            col = lerp(col, tint, 0.16 * ms * smooth(0.25, 0.7, h) * (0.35 + 0.65 * silver))
            H = H + ms * a * 0.13 * h
        # the line along the side
        if c.get("line", True):
            dl = (q - lat(t)) * d["girth"]
            ml = smooth(tg + 0.01, tg + 0.04, t) * (1 - smooth(0.96, 1, t))
            dash = 0.55 + 0.45 * np.cos(2 * PI * s / (0.62 * max(a, 0.6 * cm)))
            line = bump(dl, 0, 0.16 * cm) * ml
            col = lerp(col, rgb(c.get("lines", "#4B5559")), 0.62 * line * dash)
            H = H + 0.07 * cm * line * dash
        # gill cover: its edge is the row where the cover ends
        dg = (t - tg) * skin.Lb
        win = smooth(0.10, 0.22, q) * (1 - smooth(0.82, 0.95, q))
        gap = smooth(-0.05 * cm, 0.10 * cm, dg) * (1 - smooth(0.30 * cm, 1.1 * cm, dg)) * win
        col = lerp(col, rgb(c.get("gap", "#5A1620")), 0.88 * gap)
        lipg = bump(dg, -0.28 * cm, 0.26 * cm) * win
        col = lerp(col, np.clip(col * 1.25 + 0.05, 0, 1), 0.8 * lipg)
        H = H + cm * (0.16 * smooth(-1.6 * cm, -0.1 * cm, dg) * (dg < 0.05 * cm) * win - 0.22 * gap)
        # bones of the cover: a second crescent and rays on the plate
        d2 = dg + 0.36 * tg * skin.Lb + 0.7 * cm * np.cos(q * PI * 1.1)
        cres = bump(d2, 0, 0.15 * cm) * smooth(0.24, 0.34, q) * (1 - smooth(0.80, 0.9, q))
        col = col * (1 - 0.32 * cres)[:, None]
        H = H - 0.12 * cm * cres
        plate = smooth(0, 0.5 * cm, d2) * (1 - smooth(-0.6 * cm, -0.2 * cm, dg)) * win
        fan = np.cos(np.arctan2((q - 0.42) * d["girth"], d2 + 1.2 * cm) * 16)
        H = H + 0.035 * cm * plate * fan
        col = col * (1 + 0.05 * plate * fan)[:, None]
        # head: pores, blush, nostrils
        col = lerp(col, rgb(c.get("blush", "#E59A8E")), c.get("blushing", 0.30) * bump(t, tg * 0.62, 0.05) * bump(q, 0.60, 0.10))
        for p in pn:
            x = np.sqrt(((P - p) ** 2).sum(1))
            col = lerp(col, rgb("#1B1518"), 0.9 * (1 - smooth(0.16 * cm, 0.26 * cm, x)))
            H = H + cm * (0.07 * bump(x, 0.36 * cm, 0.10 * cm) - 0.12 * bump(x, 0, 0.16 * cm))
        # lips, the crease behind them, the mouth inside
        cr = bump(t, 0.030, 0.010) * (m <= 0.4)
        col = col * (1 - 0.30 * cr)[:, None]
        lips = smooth(0.05, 0.45, m) * (1 - smooth(1.2, 1.55, m))
        col = lerp(col, lerp(np.repeat(rgb(c["lip"])[None], len(t), 0), np.clip(rgb(c["lip"]) * 1.25, 0, 1), n2), 0.92 * lips)
        H = H + lips * 0.035 * cm * np.cos(q * 60 + 9 * n1) * smooth(0.35, 0.65, n2)
        ins = smooth(1.2, 1.6, m)
        col = lerp(col, lerp(np.repeat(rgb("#A8434A")[None], len(t), 0), rgb("#260A10"), smooth(1.5, 2.6, m)), ins)
        col = col * (0.93 + 0.14 * n2)[:, None]
        rough = 0.30 - 0.07 * silver + 0.10 * (n2 - 0.5) + 0.05 * head - 0.12 * ins
        metal = c.get("metal", 0.22) * silver * (1 - ins) * (1 - lips)
        rough, metal = rough + extra.get("rough", 0), metal
        return np.clip(col, 0, 1), H, np.clip(rough, 0.08, 1), np.clip(metal, 0, 1)
    return f


# ---- texels -----------------------------------------------------------------------------------------------------------------------
def textures(fish, name, size, ss, skin, ao=None):
    """Paints every chart at size x ss, makes the normals from the relief, shrinks and spreads over the borders, saves"""
    me, W = fish.me, size * ss
    uni = [i for i, u in enumerate(me.funi) if u and me.fmat[i] == 0]
    V = np.array(me.v)
    BC, HH, RM = np.zeros((W * W, 3), F), np.zeros(W * W, F), np.zeros((W * W, 2), F)
    own = np.zeros(W * W, bool)
    SX, SY = np.ones(W * W, F), np.ones(W * W, F)
    girth_t, girth = skin.t, (skin.w[:, -1] - skin.w[:, 0])
    for ch, c in me.charts.items():
        if ch == "flesh":
            continue
        pix, atl, pos, sx, sy = [], [], [], [], []
        for i in (i for i in uni if me.fch[i] == ch):
            uv = np.array([me.atlas(u, ch) for u in me.fuv[i]]) * W
            P, A = V[me.f[i]], np.array(me.fat[i])
            det = (uv[1, 0] - uv[0, 0]) * (uv[2, 1] - uv[0, 1]) - (uv[2, 0] - uv[0, 0]) * (uv[1, 1] - uv[0, 1])
            if abs(det) < 1e-6:
                continue
            e1, e2, p1, p2 = uv[1] - uv[0], uv[2] - uv[0], P[1] - P[0], P[2] - P[0]
            du, dv = (p1 * e2[1] - p2 * e1[1]) / det, (p2 * e1[0] - p1 * e2[0]) / det
            x0, y0 = np.maximum(np.floor(uv.min(0) - 1), 0).astype(int)
            x1, y1 = np.minimum(np.ceil(uv.max(0) + 1), W - 1).astype(int)
            X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
            px, py = X.ravel() + 0.5, Y.ravel() + 0.5
            b1 = ((px - uv[0, 0]) * e2[1] - (py - uv[0, 1]) * e2[0]) / det
            b2 = ((py - uv[0, 1]) * e1[0] - (px - uv[0, 0]) * e1[1]) / det
            on = (b1 >= -1e-4) & (b2 >= -1e-4) & (b1 + b2 <= 1.0001)
            if not on.any():
                continue
            b1, b2 = b1[on, None], b2[on, None]
            pix.append((Y.ravel()[on] * W + X.ravel()[on]).astype(np.int64))
            atl.append((A[0] * (1 - b1 - b2) + A[1] * b1 + A[2] * b2).astype(F))
            pos.append((P[0] * (1 - b1 - b2) + P[1] * b1 + P[2] * b2).astype(F))
            k = len(b1)
            sx.append(np.full(k, max(np.linalg.norm(du), 1e-5), F)), sy.append(np.full(k, max(np.linalg.norm(dv), 1e-5), F))
        if not pix:
            continue
        pix, atl, pos, sx, sy = (np.concatenate(x) for x in (pix, atl, pos, sx, sy))
        pix, first = np.unique(pix, return_index=True)
        atl, pos, sx, sy = atl[first], pos[first], sx[first], sy[first]
        loc = (np.stack([pix % W, pix // W], 1) + 0.5) / W
        d = dict(at=atl, P=pos, uv=((loc - c["at"]) / c["k"] + c["lo"]).astype(F), cm=fish.sp.get("cm", fish.sp["L"] / 50.0), f=50.0 / fish.sp["L"], chart=ch,
                 px=1.0 / (c["k"] * W))
        if ch.startswith("body"):
            d["girth"] = np.interp(atl[:, 0], girth_t, girth).astype(F)
        col, h, ro, mt = c["paint"](d)
        BC[pix], HH[pix], RM[pix, 0], RM[pix, 1] = col, h, ro, mt
        SX[pix], SY[pix], own[pix] = sx, sy, True
    # relief -> normals; beyond the border the relief goes on level
    H, O = HH.reshape(W, W), own.reshape(W, W)
    for _ in range(2):
        for ax, k in ((0, 1), (0, -1), (1, 1), (1, -1)):
            HR, OR = np.roll(H, k, ax), np.roll(O, k, ax)
            new = OR & ~O
            H = np.where(new, HR, H)
            O = O | new
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) / 2 / SX.reshape(W, W)
    gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) / 2 / SY.reshape(W, W)
    k = fish.sp.get("relief", 1.6)
    N = np.stack([-gx * k, -gy * k, np.ones_like(gx)], 2)
    ln = np.sqrt((N[..., :2] ** 2).sum(2))
    N[..., :2] *= np.minimum(1, 1.4 / np.maximum(ln, 1e-6))[..., None]
    N /= np.linalg.norm(N, axis=2, keepdims=True)
    cav = np.clip(H - (np.roll(H, 3 * ss, 0) + np.roll(H, -3 * ss, 0) + np.roll(H, 3 * ss, 1) + np.roll(H, -3 * ss, 1)) / 4, -1, 1) / (0.05 * fish.sp["L"] / 50)
    BC = BC.reshape(W, W, 3) * (1 + 0.28 * np.clip(cav, -1, 1))[..., None]
    own2 = own.reshape(W, W)

    def shrink(A):
        A = A.reshape(W, W, -1) * own2[..., None]
        B = A.reshape(size, ss, size, ss, -1).sum((1, 3))
        w = own2.reshape(size, ss, size, ss).sum((1, 3))
        return B / np.maximum(w, 1)[..., None], w > 0
    out, mask = {}, None
    for key, A in (("BC", BC), ("N", N * [1, -1, 1]), ("ORM", np.concatenate([np.ones((W * W, 1), F), RM], 1))):
        out[key], mask = shrink(A)
    out["N"] = out["N"] / np.maximum(np.linalg.norm(out["N"], axis=2, keepdims=True), 1e-6) * 0.5 + 0.5
    if ao is not None:
        k = np.repeat(np.repeat(ao, size // len(ao), 0), size // len(ao), 1) if len(ao) != size else ao
        out["ORM"][..., 0] = np.clip(k, 0, 1)
        out["BC"] = out["BC"] * (0.52 + 0.48 * np.clip(k, 0, 1))[..., None]
    for key in out:
        out[key] = save("T_Fish_%s_%s" % (name, key), spread(out[key], mask, key))


def spread(A, mask, key="BC", n=10):
    A, M = A.copy(), mask.copy()
    A[~M] = 0
    for _ in range(n):
        s, w = np.zeros_like(A), np.zeros(M.shape, F)
        for ax, k in ((0, 1), (0, -1), (1, 1), (1, -1)):
            s += np.roll(A, k, ax)
            w += np.roll(M, k, ax)
        new = (w > 0) & ~M
        A[new] = s[new] / w[new][:, None]
        M |= new
    A[~M] = (0.5, 0.5, 1.0) if key == "N" else A[mask].mean(0)
    return A


def save(name, A):
    h, w = A.shape[:2]
    im = bpy.data.images.new(name, w, h, alpha=False)
    im.colorspace_settings.name = "sRGB" if name.endswith("_BC") else "Non-Color"
    px = np.ones((h, w, 4), F)
    px[..., :3] = np.clip(A, 0, 1)
    im.pixels.foreach_set(px.ravel())
    im.filepath_raw, im.file_format = os.path.join(TEX, name + ".png"), "PNG"
    im.save()
    return im


def flesh(size=1024):
    """The inside of all of them: u goes round every 8 rows (4 ribs, on the odd rows), v from the skin's edge over the lip and the wall to the backbone"""
    y, x = np.mgrid[0:size, 0:size].astype(F)
    u, v = ((x + 0.5) / size).ravel(), ((y + 0.5) / size).ravel()
    ring = lambda k, r, s=0: np.stack([np.cos(2 * PI * u) * r + 9 + s, np.sin(2 * PI * u) * r + 9, v * k], 1)
    n1, n2, n3 = fbm(ring(5, 1.3), 1.7, 4), fbm(ring(16, 5.0, 3), 1.5, 3), fbm(ring(40, 13.0, 1), 1.6, 3)
    wall = smooth(0.24, 0.32, v)
    base = ramp(v + 0.05 * (n1 - 0.5), ((0.0, "#F4DDD0"), (0.022, "#F2C3B4"), (0.05, "#E88C84"), (0.13, "#DC6A6A"), (0.22, "#C44A50"), (0.31, "#B53C46"), (0.6, "#AB3344"), (0.86, "#98293C"), (1.0, "#7C1D32")))
    col = lerp(base, rgb("#F0A79C"), 0.42 * smooth(0.5, 0.75, n2) * (1 - wall))
    # ribs
    wob = 0.10 * (n1 - 0.5)
    rib = np.abs(((u * 4 + wob) % 1) - 0.5) * 2
    on = smooth(0.27, 0.34, v) * (1 - smooth(0.88, 0.95, v))
    rr = (1 - smooth(0.18, 0.42, rib)) * on
    col = lerp(col, lerp(np.repeat(rgb("#E79A90")[None], len(u), 0), rgb("#F6D6C4"), smooth(0.35, 0.7, n2)), 0.66 * rr)
    shade = bump(rib, 0.55, 0.13) * on
    col = col * (1 - 0.38 * shade)[:, None]
    # skin over it: threads of fat, veins
    vein = 1 - smooth(0.012, 0.045, np.abs(fbm(ring(7, 2.4, 6), 1.8, 4) - 0.5))
    col = lerp(col, rgb("#6C0F26"), 0.55 * vein * smooth(0.06, 0.2, v))
    fat = 1 - smooth(0.01, 0.05, np.abs(fbm(ring(9, 3.0, 12), 1.8, 4) - 0.52))
    col = lerp(col, rgb("#F7DFC9"), 0.38 * fat * (1 - 0.6 * rr))
    # backbone: knobs and the dark blood line beside it
    knob = (0.5 + 0.5 * np.cos(2 * PI * u * 8)) * smooth(0.945, 0.975, v)
    col = lerp(col, rgb("#4A0B1E"), 0.75 * bump(v, 0.925, 0.022))
    col = lerp(col, rgb("#EFC3B0"), 0.70 * knob)
    fringe = bump(v, 0.028, 0.012)
    col = lerp(col, rgb("#FBEDE2"), 0.5 * fringe)
    col = col * (0.90 + 0.20 * n3)[:, None]
    H = 0.55 * rr + 0.30 * n1 + 0.14 * n2 + 0.05 * n3 + 0.10 * vein + 0.12 * fat + 0.5 * knob + 0.10 * np.cos(2 * PI * u * 22 + 5 * n1) * (1 - wall) * smooth(0.03, 0.10, v)
    H = H.reshape(size, size)
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 11
    gy = np.gradient(H, axis=0) * 2 * 11
    N = np.stack([-gx, gy, np.ones_like(gx)], 2)
    N = N / np.linalg.norm(N, axis=2, keepdims=True) * 0.5 + 0.5
    ao = 1 - 0.30 * smooth(0.28, 0.6, v) - 0.18 * smooth(0.6, 1.0, v) * (1 - knob) - 0.22 * shade
    rough = 0.15 + 0.16 * n2 + 0.10 * rr + 0.08 * fat
    save("T_Fish_Flesh_BC", col.reshape(size, size, 3))
    save("T_Fish_Flesh_N", N)
    save("T_Fish_Flesh_ORM", np.stack([ao, rough, np.zeros_like(ao)], 1).reshape(size, size, 3))


# ---- Blender side --------------------------------------------------------------------------------------------------------------------
def to_mesh(fish, name, pick=None, k=0.01):
    me = fish.me
    fi = range(len(me.f)) if pick is None else [i for i in range(len(me.f)) if pick(i)]
    used = sorted({v for i in fi for v in me.f[i]})
    new = {v: i for i, v in enumerate(used)}
    m = bpy.data.meshes.new(name)
    m.from_pydata([tuple(c * k for c in me.v[v]) for v in used], [], [[new[v] for v in me.f[i]] for i in fi])
    uv = m.uv_layers.new(name="UVMap")
    co = []
    for i in fi:
        co += [tuple(me.atlas(u, me.fch[i])) if me.fmat[i] == 0 else tuple(u) for u in me.fuv[i]]
    uv.data.foreach_set("uv", np.array(co, F).ravel())
    m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
    m.polygons.foreach_set("material_index", [me.fmat[i] for i in fi])
    m.update()
    ob = bpy.data.objects.new(name, m)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def gpu(sc):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dorm_detail_kit as kit
    kit._gpu(sc)


def bake_ao(fish, size):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    one = to_mesh(fish, "one", lambda i: fish.me.funi[i] and fish.me.fmat[i] == 0)
    to_mesh(fish, "rest", lambda i: not fish.me.funi[i])
    im = bpy.data.images.new("ao", size, size)
    im.colorspace_settings.name = "Non-Color"
    mt = bpy.data.materials.new("m")
    mt.use_nodes = True
    n = mt.node_tree.nodes.new("ShaderNodeTexImage")
    n.image = im
    mt.node_tree.nodes.active = n
    one.data.materials.append(mt)
    sc.render.engine = "CYCLES"
    gpu(sc)
    sc.cycles.samples = 48
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = fish.sp["L"] * 0.01 * 0.12
    sc.render.bake.margin = 6
    bpy.context.view_layer.objects.active = one
    one.select_set(True)
    bpy.ops.object.bake(type="AO")
    a = np.empty(size * size * 4, F)
    im.pixels.foreach_get(a)
    a = a.reshape(size, size, 4)[..., 0]
    return (a * 4 + np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)) / 8


def export(fish, asset):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ob = to_mesh(fish, asset)
    ob.data.materials.append(bpy.data.materials.new("M_" + asset[3:].replace("_Open", "")))
    if fish.o:
        ob.data.materials.append(bpy.data.materials.new("M_Fish_Flesh"))
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, asset + ".fbx"), use_selection=True, object_types={"MESH"}, axis_forward="-Y", axis_up="Z",
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", add_leaf_bones=False, bake_anim=False)
    V = np.array([fish.me.v[i] for i in {v for f in fish.me.f for v in f}])
    lo, hi = V.min(0), V.max(0)
    print("VV %s: %d tris, %s..%s cm" % (asset, len(fish.me.f), np.round(lo, 1), np.round(hi, 1)))
    return lo, hi


def make(name, sp, draft=False):
    skin = sp["now"] = sp["skin"](sp)
    paint = sp["painter"](sp, skin) if "painter" in sp else paint_fish(sp, skin)
    res = {}
    for opened in (False, True):
        f = Fish(name, sp, skin, opened)
        f.body(paint, sp.get("both", False))
        sp["parts"](f)
        res[opened] = f
    V = np.array([res[False].me.v[i] for f in res[False].me.f for i in f])
    x, k = (V[:, 0].min() + V[:, 0].max()) / 2, sp["L"] / (V[:, 0].max() - V[:, 0].min())                   # exactly L long, its middle at 0
    asset = sp.get("asset", "SM_Fish_" + name)
    for f in res.values():
        f.me.v = [((p[0] - x) * k, p[1] * k, p[2] * k) for p in f.me.v]
        f.me.pack()
    for G in (skin.G, skin.open):
        G[...] = (G - [x, 0, 0]) * k
    res[True].me.charts = {**res[False].me.charts, "flesh": {}}
    ao = None if draft else bake_ao(res[False], 1024)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    textures(res[False], name, sp.get("tex", 1024), 2, skin, ao)
    box = {o: export(f, asset + ("_Open" if o else "")) for o, f in res.items()}
    a, b = skin.cut
    cav = res[True].cavity
    cav["centre"][0] -= x
    cav = {q: [c * k for c in v] if isinstance(v, list) else v * k for q, v in cav.items()}
    i = np.linspace(a, b, 6)
    line = [[float(np.interp(j, range(len(skin.G)), skin.G[:, -1, 0])), float(np.interp(j, range(len(skin.G)), skin.G[:, -1, 2]))] for j in i]
    r = lambda v: [round(float(k), 2) for k in v] if hasattr(v, "__len__") else round(float(v), 2)
    ue = lambda lo, hi: dict(min=r([lo[0], -hi[1], lo[2]]), max=r([hi[0], -lo[1], hi[2]]))
    info = dict(closed=dict(mesh=asset, **ue(*box[False]), tris=len(res[False].me.f)), open=dict(mesh=asset + "_Open", **ue(*box[True]), tris=len(res[True].me.f)),
                cavity={k: r(v) for k, v in cav.items()}, belly_line=[r(p) for p in line])
    path = os.path.join(OUT, "cavities.json")
    al = json.load(open(path)) if os.path.exists(path) else {}
    al[name] = info
    json.dump(al, open(path, "w"), indent=1)


# ---- the kinds ------------------------------------------------------------------------------------------------------------------------
def hz(L, *p):
    return [(a, b * L / 100) for a, b in p]


def finlets(f, chart, paint, ts, q, high, L):
    for i, t in enumerate(ts):
        f.median(chart, t, t + 0.022, hz(L, (0, high), (1, high * 0.6)), paint, 2, q=q, lean=48, fan=20, thick=0.012 * L, rows=1, sink=0.25, uniq=i == 0)


def mackerel(f):
    L = 48
    p1, p2 = paint_fin("#2E6F7E", "#7FB4B4", "#1C4352", 6, ray="#CFE3D6", foot="#1F5A70"), paint_fin("#8FA9A6", "#D9D6BE", "#6F8F92", 6, foot="#C9D3CE")
    f.median("dorsal", 0.34, 0.50, hz(L, (0, 8.5), (0.3, 9.5), (1, 3.2)), p1, 6, lean=28, scallop=0.32, thick=0.5, wave=0.25)
    f.median("dorsal2", 0.63, 0.74, hz(L, (0, 6.0), (0.4, 4.0), (1, 2.6)), p1, 5, lean=42, thick=0.4)
    f.median("anal", 0.805, 0.875, hz(L, (0, 5.4), (0.4, 3.6), (1, 2.4)), p2, 4, q=1, lean=42, thick=0.4)
    finlets(f, "finlet", p1, np.linspace(0.77, 0.94, 5), 0, 3.0, L)
    finlets(f, "finlet2", p2, np.linspace(0.895, 0.95, 3), 1, 2.7, L)
    f.tail("tail", 1.5, [(6.6, 9.2), (5.6, 7.0), (3.6, 3.2), (2.4, 0)], paint_fin("#2B6475", "#6FA3A0", "#193B4B", 11, foot="#2A6C82"), thick=1.3, bow=0.4)
    f.pair("pec", 0.285, 0.44, 0.56, 0.012, hz(L, (0, 11), (0.35, 10.5), (1, 4.6)), p2, 5, out=36, a0=16, a1=-42)
    f.pair("pel", 0.36, 0.80, 0.88, 0.03, hz(L, (0, 7), (1, 3.6)), p2, 4, out=40, a0=8, a1=-34, down=48, thick=0.35)
    f.eye(0.118, 0.36, 1.85, paint_eye("#EFE6C6", "#E9C766", "#9A6A1E", 0.56, 0.31), paint_skin("#5F8C94", "#A9BDB4"), gaze=((0.10, 0.05), (-0.16, 0.22)))


def coat_mackerel(d, col, H, extra):
    """Dark wavy bars over the back"""
    s, v, q, cm, t = d["uv"][:, 0], d["uv"][:, 1], d["at"][:, 1], d["cm"], d["at"][:, 0]
    w = s / (2.05 * cm) + 0.42 * np.sin(v / (1.05 * cm) + 0.09 * s / cm) + 0.9 * (d["n1"] - 0.5) + 0.5 * (d["n2"] - 0.5)
    b = np.abs((w % 1) - 0.5) * 2
    on = smooth(0.52, 0.40, b + 0.55 * smooth(0.24, 0.42, q)) * smooth(0.09, 0.14, t) * (1 - smooth(0.36, 0.43, q + 0.05 * (d["n2"] - 0.5)))
    col = lerp(col, rgb("#0F2A3D"), 0.90 * on)
    e, _ = cells(s, v, 0.9 * cm)
    spots = (1 - smooth(0.16, 0.26, e)) * smooth(0.42, 0.45, q) * (1 - smooth(0.52, 0.58, q)) * smooth(0.25, 0.3, t)
    return lerp(col, rgb("#2B5566"), 0.6 * spots), H


def horse_mackerel(f):
    L = 32
    p1 = paint_fin("#6F8F7E", "#C9CDA0", "#55705F", 6, ray="#E9E6C4", foot="#5E8577")
    p2 = paint_fin("#BFC8AE", "#E6DDAE", "#9AA383", 6, foot="#DDE2D4")
    f.median("dorsal", 0.33, 0.47, hz(L, (0, 7), (0.25, 12.5), (1, 4.5)), p1, 6, lean=22, scallop=0.38, thick=0.42, wave=0.2)
    f.median("dorsal2", 0.52, 0.93, hz(L, (0, 9.5), (0.25, 6.4), (1, 3.4)), p1, 8, lean=40, thick=0.36, scallop=0.10)
    f.median("anal", 0.81, 0.94, hz(L, (0, 7.0), (0.4, 5.0), (1, 3.2)), p2, 5, q=1, lean=40, thick=0.36)
    f.tail("tail", 0.9, [(6.0, 7.4), (5.0, 5.4), (2.9, 2.4), (2.2, 0)], paint_fin("#8E9A66", "#D9C767", "#7C7A3C", 10, foot="#7E9B8A"), thick=1.0, bow=0.3)
    f.pair("pec", 0.285, 0.45, 0.57, 0.012, hz(L, (0, 21), (0.3, 18), (1, 6)), p2, 5, out=30, a0=10, a1=-44, thick=0.35, sink=0.4)
    f.pair("pel", 0.36, 0.80, 0.89, 0.03, hz(L, (0, 9), (1, 4.6)), p2, 4, out=40, a0=6, a1=-34, down=48, thick=0.3, sink=0.4)
    f.eye(0.128, 0.36, 1.95, paint_eye("#F1EACF", "#D9B44A", "#7A5A1C", 0.60, 0.36), paint_skin("#7F9E90", "#C3CDBB"), gaze=((0.12, 0.10), (0.02, -0.22)), rim=0.8)
    lat = pchip(*zip(*KINDS["HorseMackerel"]["paint"]["lateral"]))
    for t in np.linspace(0.50, 0.95, 12):                                                                   # the row of thorns
        P, n = f.S(t, float(lat(t)))
        k = 0.45 + 0.55 * math.sin(PI * (t - 0.42) / 0.62)
        for s in (1, -1):
            m = np.array([1, s, 1])
            f.cone("thorn", (P - n * 0.12) * m, unit(n * 0.75 + np.array([-1, 0, 0])) * m, 0.36 * k + 0.08, 1.05 * k, paint_tooth("#7C8C72", "#EDEBC9"), across=(0, 0, 1), weight=2.0)


def coat_horse(d, col, H, extra):
    s, v, q, cm, t, P = d["uv"][:, 0], d["uv"][:, 1], d["at"][:, 1], d["cm"], d["at"][:, 0], d["P"]
    sk = KINDS["HorseMackerel"]["now"]
    x = np.sqrt(((P - sk.at(0.262, 0.31)[0]) ** 2).sum(1))
    col = lerp(col, rgb("#17231F"), 0.9 * (1 - smooth(0.55, 0.85, x + 0.3 * (d["n2"] - 0.5))))
    gold = bump(q, 0.44, 0.06) * smooth(0.25, 0.3, t)
    return lerp(col, rgb("#E4D58C"), 0.35 * gold), H


def mullet(f):
    L = 52
    p = paint_fin("#6B7880", "#A9B2AE", "#4C575E", 6, ray="#D5D8CC", foot="#74828A")
    p2 = paint_fin("#B9BDB2", "#DDD6BC", "#8D9693", 6, foot="#D5D8D2")
    f.median("dorsal", 0.42, 0.54, hz(L, (0, 11.5), (0.35, 10.5), (1, 4.0)), p, 4, lean=24, scallop=0.36, thick=0.6, wave=0.2)
    f.median("dorsal2", 0.72, 0.85, hz(L, (0, 9.5), (0.4, 6.8), (1, 4.6)), p, 6, lean=36, thick=0.45, scallop=0.08)
    f.median("anal", 0.815, 0.905, hz(L, (0, 8.6), (0.4, 6.4), (1, 4.2)), p2, 5, q=1, lean=36, thick=0.45, scallop=0.08)
    f.tail("tail", 2.0, [(8.6, 10.2), (7.4, 7.6), (4.9, 3.4), (4.0, 0)], paint_fin("#6A777F", "#A3ABA6", "#3D484F", 11, foot="#7C8990"), thick=1.7, bow=0.7)
    f.pair("pec", 0.285, 0.36, 0.48, 0.012, hz(L, (0, 13), (0.35, 12.5), (1, 5.5)), p2, 5, out=42, a0=26, a1=-34)
    f.pair("pel", 0.38, 0.78, 0.87, 0.03, hz(L, (0, 9), (1, 4.6)), p2, 4, out=42, a0=6, a1=-34, down=48, thick=0.4)
    skin = paint_skin("#8D9A9E", "#B9BFB8")
    f.eye(0.115, 0.42, 1.95, paint_eye("#EDE3C2", "#D9A94E", "#7C4F1B", 0.60, 0.33), skin, gaze=((0.05, -0.12), (0.12, -0.02)), lid=(0.62, 8), low_lid=(0.16, 0), rim=1.0)


def coat_mullet(d, col, H, extra):
    """Dark stripes from head to tail"""
    v, q, cm, t = d["uv"][:, 1], d["at"][:, 1], d["cm"], d["at"][:, 0]
    y = (q - 0.20) / 0.068 + 0.5 * (d["n1"] - 0.5) + 0.5 * (d["n2"] - 0.5)
    b = np.abs((y % 1) - 0.5) * 2
    on = (1 - smooth(0.30, 0.52, b)) * smooth(0.15, 0.20, q) * (1 - smooth(0.58, 0.64, q)) * smooth(0.25, 0.31, t)
    return lerp(col, rgb("#3D4A54"), 0.72 * on), H


def sea_bass(f):
    L = 62
    p = paint_fin("#59656B", "#A8AFA6", "#333D43", 8, ray="#E3E1D0", foot="#46535C", spots=("#38434A", 1.5))
    p2 = paint_fin("#8D9893", "#CFCDB8", "#55615F", 6, foot="#C6CBC6")
    f.median("dorsal", 0.33, 0.575, hz(L, (0, 6.5), (0.25, 12.5), (0.55, 10.5), (1, 3.4)), p, 9, lean=18, fan=14, scallop=0.42, thick=0.75, wave=0.35)
    f.median("dorsal2", 0.61, 0.82, hz(L, (0, 9.0), (0.4, 8.4), (1, 4.4)), p, 7, lean=30, fan=8, thick=0.5, scallop=0.06)
    f.median("anal", 0.815, 0.90, hz(L, (0, 7.0), (0.35, 8.4), (1, 4.4)), p2, 5, q=1, lean=34, thick=0.5, scallop=0.06)
    f.tail("tail", 2.5, [(9.6, 11.6), (9.0, 8.4), (6.9, 3.8), (6.0, 0)], paint_fin("#59666D", "#99A19C", "#2E383F", 11, foot="#64727A"), thick=1.9, bow=0.8)
    f.pair("pec", 0.285, 0.46, 0.58, 0.012, hz(L, (0, 12), (0.4, 13), (1, 6.5)), p2, 5, out=38, a0=24, a1=-44)
    f.pair("pel", 0.34, 0.80, 0.88, 0.03, hz(L, (0, 10), (1, 5)), p2, 4, out=38, a0=6, a1=-34, down=50, thick=0.5)
    f.eye(0.135, 0.33, 2.35, paint_eye("#F0E3B8", "#E5B93A", "#8A5A12", 0.62, 0.33), paint_skin("#5A6970", "#98A4A3"), gaze=((0.12, -0.05), (0.10, -0.16)), lid=(0.46, 24), rim=1.0)
    G = f.G
    x = G[2]
    f.blob("tongue", (x[5, 0] - 0.5, 0, x[-1, 2] + 0.35), (2.9, x[5, 1] * 0.72, 0.5), paint_tongue, u=8, v=4, bend=0.35, weight=1.5)


def coat_bass(d, col, H, extra):
    s, v, q, cm, t = d["uv"][:, 0], d["uv"][:, 1], d["at"][:, 1], d["cm"], d["at"][:, 0]
    e, n = cells(s, v, 2.1 * cm)
    dots = (1 - smooth(0.10, 0.17, e)) * (n > 0.45) * smooth(0.12, 0.16, q) * (1 - smooth(0.36, 0.40, q)) * smooth(0.27, 0.3, t)
    col = lerp(col, rgb("#1C262D"), 0.75 * dots)
    sk = KINDS["SeaBass"]["now"]
    x = np.sqrt(((d["P"] - sk.at(0.235, 0.34)[0]) ** 2).sum(1))
    return lerp(col, rgb("#1B2329"), 0.8 * (1 - smooth(0.9, 1.7, x + 0.6 * (d["n2"] - 0.5)))), H


def puffer(f):
    L = 38
    p = paint_fin("#C99A3E", "#EBCB72", "#8F6420", 6, ray="#F6E3A6", foot="#A87A2C")
    f.median("dorsal", 0.70, 0.82, hz(L, (0, 11), (0.4, 14), (1, 7)), p, 6, lean=38, fan=14, thick=0.6, sink=0.2, scallop=0.10, wave=0.25)
    f.median("anal", 0.892, 0.965, hz(L, (0, 8), (0.4, 11), (1, 6)), p, 5, q=1, lean=40, fan=10, thick=0.55, sink=0.2, scallop=0.10, wave=0.25)
    f.tail("tail", 1.6, [(5.2, 5.0), (6.6, 3.4), (7.1, 0)], paint_fin("#C4923A", "#EBCB72", "#8F6420", 9, foot="#A87A2C"), thick=1.7, scallop=0.10)
    f.pair("pec", 0.29, 0.44, 0.60, 0.015, hz(L, (0, 12), (0.45, 15.5), (1, 11)), p, 7, out=62, a0=48, a1=-46, thick=0.5, scallop=0.12, sink=0.5, bow=0.16)
    f.eye(0.150, 0.30, 2.95, paint_eye("#FBF6E6", "#F0B93A", "#B06A18", 0.42, 0.20), paint_skin("#C79A44", "#E7C77A"), gaze=((0.10, 0.10), (-0.12, -0.04)), sunk=0.10, fwd=0.45, up=0.22, rim=1.0, segs=14)
    G = f.G
    top, bot = G[2][0], G[2][-1]
    tooth = paint_tooth("#D9BE86", "#FFF7E2")
    for s in (1, -1):                                                                                      # two up, two small ones below
        for P, d, w, h in ((top + [-0.30, s * 0.62, -0.05], (0.42, s * 0.02, -1), 0.60, 1.8), (bot + [-0.60, s * 0.50, -0.05], (0.04, 0, 1), 0.46, 0.95)):
            box(f, "tooth", P, d, w, h, 0.42, tooth)
    rng = np.random.default_rng(5)
    a, b = f.skin.cut
    n = 0
    for i in range(9):                                                                                    # its thorns, in crooked rows
        for j in range(9):
            t, q = 0.30 + 0.60 * (i + 0.5 * (j % 2) + rng.uniform(-0.2, 0.2)) / 9, 0.05 + 0.86 * (j + rng.uniform(-0.2, 0.2)) / 8.4
            if t > 0.88 or (0.40 < q < 0.68 and t < 0.44) or (t < 0.36 and q < 0.40):
                continue
            P, N = f.S(t, q)
            h = 2.0 * (1.0 if q > 0.4 else 0.8) * rng.uniform(0.8, 1.15)
            for s in (1, -1):
                m = np.array([1, s, 1])
                f.cone("thorn", (P - N * 0.25) * m, unit(N + np.array([-0.38, 0, 0])) * m, 0.46, h, paint_tooth("#D8B66A", "#FFF6DC"), across=(0, 0.3, 1), weight=1.6)


def box(f, chart, P, d, w, h, thick, paint):
    """A chisel tooth: a box a little wider at its end"""
    P, d = np.asarray(P, float), unit(d)
    y = unit(np.array([0, 1.0, 0]) - d * d[1])
    x = np.cross(y, d)
    lv = [(-0.25, 0.92, 1.0), (0.45, 1.0, 1.0), (0.93, 1.02, 0.8), (1.0, 0.90, 0.45), (1.0, 0, 0)]
    ids, uv, at = np.zeros((5, 9), int), np.zeros((5, 9, 2)), np.zeros((5, 9, 4))
    sq = [(1, 0.55), (0.55, 1), (-0.55, 1), (-1, 0.55), (-1, -0.55), (-0.55, -1), (0.55, -1), (1, -0.55)]
    for i, (a, k, e) in enumerate(lv):
        ps = [P + d * h * a + y * sq[j][0] * w * k + x * sq[j][1] * thick * e for j in range(8)]
        v = f.me.verts(ps if k else [ps[0] * 0 + P + d * h * a])
        ids[i, :8] = v if k else v[0]
        ids[i, 8] = ids[i, 0]
        for j in range(9):
            uv[i, j], at[i, j] = (j / 8 * 4 * w, (a + 0.25) * h + (0.3 * w if i == 4 else 0)), (j / 8, np.clip(a + 0.1, 0, 1), 0, 0)
    first = chart not in f.me.charts
    f.me.chart(chart, paint, 1.5)
    f.me.grid(ids, uv, at, chart, unit(x * 1 + y * 0.0), uniq=first, where=(1, 1))


def coat_puffer(d, col, H, extra):
    s, v, q, cm, t = d["uv"][:, 0], d["uv"][:, 1], d["at"][:, 1], d["cm"], d["at"][:, 0]
    w = flat(s, v)
    e, n = cells(s + 1.6 * (d["n1"] - 0.5) * cm, v + 1.6 * (d["n2"] - 0.5) * cm, 4.0 * cm, 0.9)
    k = 0.24 + 0.16 * n
    up = 1 - smooth(0.44, 0.52, q + 0.06 * (d["n2"] - 0.5))
    ring = bump(e, k + 0.07, 0.05) * up
    spot = (1 - smooth(k - 0.05, k + 0.01, e)) * up
    col = lerp(col, rgb("#F4D98C"), 0.65 * ring)
    col = lerp(col, lerp(np.repeat(rgb("#5B3713")[None], len(t), 0), rgb("#7E5220"), d["n2"]), 0.92 * spot)
    e2, n2 = cells(s, v, 1.25 * cm)
    small = (1 - smooth(0.14, 0.24, e2)) * (n2 > 0.35) * up * (1 - spot) * (1 - ring)
    col = lerp(col, rgb("#8A5E22"), 0.6 * small)
    g = fbm(flat(s * 1.0, v * 1.0), 0.95 / cm, 3, 6)                                                        # stretched skin: a fine grain and folds
    H = H + 0.10 * cm * g + 0.05 * cm * spot
    fold = bump((v / (2.4 * cm) + 0.6 * (d["n1"] - 0.5)) % 1, 0.5, 0.07) * smooth(0.60, 0.7, q) * smooth(0.2, 0.3, t)
    return col * (1 - 0.10 * fold)[:, None] * (0.94 + 0.12 * g)[:, None], H - 0.05 * cm * fold


def tuna(f):
    L = 110
    yel = paint_fin("#D79A1E", "#F6CB3C", "#8E5C12", 4, ray="#FFE98C", foot="#5E6A6A")
    dk = paint_fin("#1F3558", "#5C7391", "#101E36", 7, ray="#9DB2C4", foot="#1B2F52")
    f.median("dorsal", 0.30, 0.52, hz(L, (0, 10.5), (0.2, 9.4), (0.5, 4.6), (1, 1.8)), dk, 8, lean=30, scallop=0.22, thick=1.1, wave=0.4)
    f.median("sickle", 0.55, 0.64, hz(L, (0, 15.5), (0.3, 9.5), (0.7, 4.2), (1, 3.0)), yel, 5, lean=44, fan=22, thick=1.1, bow=0.22)
    f.median("sickle2", 0.805, 0.875, hz(L, (0, 14.0), (0.3, 8.8), (0.7, 4.0), (1, 2.8)), yel, 5, q=1, lean=46, fan=20, thick=1.1, bow=0.22)
    finlets(f, "finlet", yel, np.linspace(0.67, 0.95, 8), 0, 2.9, L)
    finlets(f, "finlet2", yel, np.linspace(0.885, 0.955, 4), 1, 2.8, L)
    f.tail("tail", 1.5, [(13.6, 20.5), (9.4, 15.0), (5.2, 7.2), (3.6, 0)], paint_fin("#22385A", "#506A88", "#0F1B30", 11, foot="#24406A"), thick=2.7, bow=3.4)
    f.pair("pec", 0.285, 0.44, 0.53, 0.02, hz(L, (0, 22), (0.3, 18), (1, 5.0)), dk, 5, out=26, a0=4, a1=-30, thick=1.0, sink=1.0, bow=0.12)
    f.pair("pel", 0.335, 0.82, 0.89, 0.03, hz(L, (0, 7.5), (1, 3.6)), dk, 4, out=36, a0=6, a1=-34, down=50, thick=0.8, sink=0.8)
    for s in (1, -1):                                                                                      # the keels before the tail
        P, n = f.S(0.90, 0.5)
        Q, _ = f.S(0.985, 0.5)
        m = np.array([1, s, 1])
        x = np.linspace(0, 1, 5)
        B = np.array([(P * (1 - u) + Q * u) * m - np.array([0, s * 0.5, 0]) for u in x])
        T = B + np.array([[0, s * 2.3 * math.sin(PI * u) ** 0.8 + s * 0.1, 0] for u in x])
        f.fin("keel", B, T, (0, 0, 1), 1.3, dk, 1, uniq=s > 0)
    f.eye(0.125, 0.40, 3.7, paint_eye("#EFE8D2", "#C9B27A", "#5F5A4A", 0.62, 0.36), paint_skin("#33496A", "#8494A4"), gaze=((0.10, -0.03), (-0.10, 0.18)), lid=(0.30, 16), rim=0.8)


def coat_tuna(d, col, H, extra):
    s, v, q, cm, t = d["uv"][:, 0], d["uv"][:, 1], d["at"][:, 1], d["cm"], d["at"][:, 0]
    gold = bump(q + 0.03 * (d["n1"] - 0.5), 0.385, 0.022) * smooth(0.10, 0.2, t) * (1 - smooth(0.9, 1, t))
    col = lerp(col, rgb("#E0B53C"), 0.55 * gold)
    b = np.abs(((s / (3.1 * cm) + 0.5 * (d["n1"] - 0.5) + 0.05 * np.sin(v / cm)) % 1) - 0.5) * 2                 # pale broken bars on the belly
    bars = (1 - smooth(0.12, 0.30, b)) * (0.35 + 0.65 * smooth(0.3, 0.6, d["n2"])) * smooth(0.50, 0.58, q) * (1 - smooth(0.88, 0.97, q)) * smooth(0.32, 0.38, t)
    col = lerp(col, np.array([1, 1, 1], F), 0.55 * bars)
    corselet = smooth(0.0, 0.06, 0.40 + 0.10 * np.cos(q * 9) - t) * smooth(0.25, 0.28, t)
    e, n = cells(s, v, 0.55 * cm)
    H = H + 0.05 * cm * corselet * (1 - smooth(0.2, 0.5, e))
    return col * (1 - 0.10 * corselet * smooth(0.3, 0.6, e))[:, None], H


def snapper(f):
    L = 56
    p = paint_fin("#D2491F", "#F2A93A", "#8E2016", 8, ray="#FFD873", foot="#B93320")
    p2 = paint_fin("#E27A3C", "#F7C462", "#B7431F", 6, ray="#FFE79A", foot="#E8A27C")
    f.median("dorsal", 0.27, 0.66, hz(L, (0, 7), (0.16, 13.5), (0.5, 11.0), (0.8, 9.5), (1, 8.5)), p, 10, lean=14, fan=18, scallop=0.40, thick=0.85, wave=0.35)
    f.median("dorsal2", 0.665, 0.83, hz(L, (0, 10), (0.45, 12.5), (1, 6)), p, 6, lean=32, fan=16, thick=0.55, scallop=0.06)
    f.median("anal", 0.81, 0.915, hz(L, (0, 9), (0.4, 13), (1, 6)), p2, 5, q=1, lean=36, fan=12, thick=0.55, scallop=0.08)
    f.tail("tail", 2.6, [(9.0, 11.8), (8.7, 8.4), (6.9, 3.8), (6.0, 0)], paint_fin("#CF4420", "#EE9A34", "#8E2016", 11, ray="#FFD36A", foot="#C83E22"), thick=2.0, bow=0.8)
    f.pair("pec", 0.29, 0.50, 0.61, 0.012, hz(L, (0, 20), (0.35, 17), (1, 7)), p2, 6, out=34, a0=22, a1=-42, thick=0.5)
    f.pair("pel", 0.34, 0.82, 0.89, 0.035, hz(L, (0, 13.5), (1, 5)), p2, 4, out=34, a0=4, a1=-36, down=54, thick=0.5)
    f.eye(0.165, 0.30, 2.9, paint_eye("#FFF3CF", "#F4B92E", "#C2571A", 0.58, 0.28, ring="#5A1710"), paint_skin("#D8542E", "#F08E50"), gaze=((0.02, 0.18), (0.16, -0.10)), lid=(0.34, -10), rim=1.0)


def coat_snapper(d, col, H, extra):
    s, v, q, cm, t = d["uv"][:, 0], d["uv"][:, 1], d["at"][:, 1], d["cm"], d["at"][:, 0]
    y = (q - 0.40) / 0.075 + 0.6 * (d["n1"] - 0.5)
    b = np.abs((y % 1) - 0.5) * 2
    on = (1 - smooth(0.15, 0.55, b)) * smooth(0.30, 0.40, q) * (1 - smooth(0.72, 0.8, q)) * smooth(0.27, 0.33, t)
    col = lerp(col, rgb("#FFC659"), 0.42 * on)
    e, n = cells(s, v, 1.15 * cm)
    blue = (1 - smooth(0.10, 0.19, e)) * (n > 0.4) * smooth(0.10, 0.14, t) * (1 - smooth(0.20, 0.24, t)) * bump(q, 0.44, 0.13)
    return lerp(col, rgb("#8FD9E0"), 0.75 * blue), H


# -- the shark
SLITS = [0.10 + 0.10 * (0.09 + 0.2 * j) for j in range(5)]


def shark_skin(sp):
    K = 16
    top = pchip([-88, -72, -50, -25, 0, 20, 40, 64, 84, 103, 118, 125], [6.6, 9.4, 16.5, 25, 30.5, 32.5, 32, 29.5, 26, 20.5, 14, 7])
    bot = pchip([-88, -70, -45, -15, 15, 45, 70, 86, 95], [-6, -10.5, -21, -29.5, -32.5, -32, -31, -29.5, -27.5])
    wid = pchip([-88, -72, -50, -25, 0, 25, 46, 58, 66], [5.2, 8.2, 15.5, 23.5, 28.5, 30, 29, 27, 25])
    q = np.linspace(0, PI, K + 1)
    sn, cs = np.sin(q), np.cos(q)
    sn[0] = sn[-1] = 0
    up = cs > 0

    def ring(U, C, Lw, nu=2.2, nl=2.2, pu=1.25, pl=1.1):
        c = np.abs(cs)
        n = np.where(up, nu, nl)
        x = np.where(up, C[0] + (U[0] - C[0]) * c ** pu, C[0] + (Lw[0] - C[0]) * c ** pl)
        z = np.where(up, C[2] + (U[1] - C[2]) * c ** (2 / n), C[2] + (Lw[1] - C[2]) * c ** (2 / n))
        return np.stack([x, C[1] * sn ** (2 / n), z], 1)

    def sil(xu, xc, xl):
        return ring((xu, float(top(xu))), (xc, float(wid(xc)), 0.0), (xl, float(bot(xl))), pu=1.9, pl=1.9)
    M = [ring((62, -9), (62, 2, -9), (62, -9)), ring((86, -4), (64, 14, 0.5), (84, -17)), ring((100, -6.0), (68, 20.5, 3.8), (97.5, -19.5)), ring((103.5, -5.2), (68.5, 22.4, 4.6), (101, -21.5)),
         ring((106, -2.2), (66.5, 24.2, 4.4), (100.5, -25))]
    H = [ring((115, 0.0), (64, 25.2, 3.6), (95, -27.6)), ring((124.5, 6), (61.5, 26.0, 2.4), (88, -29.2)), sil(117, 59, 79), sil(103, 56, 70)]
    gill = lambda g: sil(88 + (45 - 88) * g, 54.5 + (36 - 54.5) * g, 63 + (36 - 63) * g)
    rows, t, m = list(M), [-0.05, -0.04, -0.03, -0.02, -0.01], [3.0, 2.4, 1.5, 1.0, 0.45]
    knots = [M[4]] + H + [gill(0.0)]
    tk = [-0.01, 0.01, 0.03, 0.06, 0.085, 0.10]

    def spline(i, u):
        a, b, c, d = (knots[min(max(i + k, 0), len(knots) - 1)] for k in (-1, 0, 1, 2))
        return 0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3)
    for i in range(1, 5):
        for u in ((0, 0.5) if i in (1, 2) else (0,)):
            rows.append(spline(i, u)), t.append(tk[i] + (tk[i + 1] - tk[i]) * u), m.append(0.0)
    win = smooth(0.27, 0.36, q / PI) * (1 - smooth(0.62, 0.72, q / PI))
    for j in range(5):
        for dg, o in ((-0.035, 1.5), (0.035, -0.5)):
            g = 0.09 + 0.2 * j + dg
            R = gill(g)
            R[:, 1] += win * o * 0.95
            rows.append(R), t.append(0.10 + 0.10 * g), m.append(0.0)
    xs = np.linspace(33, -88, 28)
    for x in xs:
        rows.append(sil(x, x, x)), t.append(0.2 + 0.8 * (33 - x) / 121), m.append(0.0)
    e = rows[-1]
    rows.append(np.repeat([[-88.6, 0, e[:, 2].mean()]], K + 1, 0)), t.append(1.004), m.append(0.0)
    G = np.array(rows)
    G[:, 0, 1] = G[:, -1, 1] = 0
    G[0, :, :] = G[0].mean(0) * [1, 0, 1]
    a = len(G) - 29
    sk = Skin(G, t, m, (a + 1, a + 23), sp["gape"])
    sk.Lb = 121 / 0.8
    return sk


def shark(f):
    sk, G = f.skin, f.G
    fin = paint_shark_fin
    T = lambda x: 0.2 + 0.8 * (33 - x) / 121
    notch = pchip([0, 0.2, 0.36, 0.42, 0.5, 0.7, 1], [40, 35, 27, 17.5, 21, 13, 8])
    f.median("dorsal", T(24), T(-13), notch, fin, 10, lean=40, fan=40, thick=5.0, rows=4, sink=0.10, bow=-0.16, wave=0.4)
    f.median("dorsal2", T(-52), T(-62), hz(100, (0, 9.5), (0.5, 6), (1, 4)), fin, 4, lean=46, fan=34, thick=2.0, rows=2, sink=0.2)
    f.median("anal", T(-71), T(-80), hz(100, (0, 10.5), (0.5, 6), (1, 4)), fin, 4, q=1, lean=46, fan=34, thick=2.0, rows=2, sink=0.2)
    f.pair("pec", T(31), 0.655, 0.70, T(8) - T(31), hz(100, (0, 58), (0.25, 48), (0.55, 28), (1, 12)), fin, 9, out=46, a0=16, a1=-34, thick=4.6, two=True, rows=4, sink=2.6, bow=-0.08, down=24, flat_=True)
    f.pair("pel", T(-37), 0.80, 0.83, T(-49) - T(-37), hz(100, (0, 17), (0.5, 11), (1, 6)), fin, 4, out=42, a0=10, a1=-30, thick=2.4, two=True, rows=2, sink=1.4, down=36, flat_=True)
    f.tail("tail", 6.2, [(38, 50), (31, 41), (20, 22), (13.5, 3)], fin, rays=11, rows=4, thick=8.5, low=[(13.5, 3), (15.5, -9), (24, -27)], sink=3, bow=5.5)
    dark = paint_skin("#41525F", "#5F7280")
    f.eye(0.077, 0.315, 4.1, paint_eye("#F4EFDC", "#C9D26A", "#5E7A2C", 0.44, 0.22, off=(0.02, 0)), dark, gaze=((0.30, -0.10), (0.02, 0.26)), lid=(0.44, 20), low_lid=(0.14, 0), sunk=0.22, fwd=0.42, up=0.05, rim=1.05, weight=1.6)

    def gum(q, r0, r1):
        k = min(int(q * sk.K), sk.K - 1)
        x = q * sk.K - k
        return ((G[r0][k] + G[r1][k]) * (1 - x) + (G[r0][k + 1] + G[r1][k + 1]) * x) / 2
    tooth = paint_tooth("#C9A877", "#FBF5E2")
    rng = np.random.default_rng(3)
    for low, qs in ((0, np.array([0.035, 0.105, 0.17, 0.23, 0.285, 0.335, 0.38, 0.42])), (1, 1 - np.array([0.03, 0.10, 0.17, 0.235, 0.295, 0.35, 0.40]))):
        for i, q in enumerate(qs):
            for s in (1, -1):
                h = (7.0 if not low else 5.9) * (1 - 0.075 * i) * rng.uniform(0.86, 1.12)
                if (low, i, s) == (0, 2, 1):                                                              # one is gone, one broken
                    continue
                if (low, i, s) == (1, 3, -1):
                    h *= 0.45
                m = np.array([1, s, 1])
                P = gum(q, 2, 3)
                g = gum(min(max(q + 0.03, 0), 1), 2, 3) - gum(max(q - 0.03, 0), 2, 3)
                d = np.array([0.10, 0.10, 1 if low else -1]) + np.array([rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0])
                f.cone("tooth", (P - np.array([0.9, 0, (0.3 if low else -0.8)])) * m, d * m, 0.40 * h * (1.12 if h > 3 else 1.8), h, tooth, sides=4, flat_=0.42, across=g * m, curl=np.array([-0.12, 0, 0]), mid=True, weight=1.5)
    c = G[1]
    f.blob("tongue", (c[8, 0] + 11, 0, -14.8), (17, 10.5, 2.4), paint_tongue, u=10, v=6, bend=2.2)
    # an old hook in the lip, on its left
    P = gum(0.70, 3, 4)
    n = unit([0.35, 0.94, 0])
    w = [P + n * a + np.array([-0.10 * abs(b), 0, b]) for a, b in [(-2.4, 0.4), (-1.6, 3.4), (0.8, 4.8), (3.0, 3.4), (3.7, -0.4), (3.4, -6.0), (3.1, -9.6), (3.1, -10.4), (3.1, -10.7)]]
    f.tube("rust", w, [0.10, 0.55, 0.62, 0.62, 0.62, 0.60, 0.95, 0.90, 0.12], paint_rust, sides=5)
    e = w[-1]
    f.tube("line", [e, e + [-1, 0.6, -4], e + [-3.5, 0.9, -7], e + [-4.5, -0.6, -11], e + [-8, 0.4, -13]], 0.17, paint_line, sides=3, weight=0.8)


def paint_line(d):
    n = len(d["P"])
    return np.repeat(rgb("#C9CFC4")[None], n, 0), np.zeros(n), np.full(n, 0.4), np.zeros(n)


def strokes(x, z, lines):
    """Old cuts: depth 0..1 and the raised rim"""
    cut, rim = np.zeros_like(x), np.zeros_like(x)
    for pts, w in lines:
        for i, ((x0, z0), (x1, z1)) in enumerate(zip(pts, pts[1:])):
            dx, dz = x1 - x0, z1 - z0
            u = np.clip(((x - x0) * dx + (z - z0) * dz) / (dx * dx + dz * dz), 0, 1)
            r = np.hypot(x - x0 - u * dx, z - z0 - u * dz)
            a = (i + u) / (len(pts) - 1)
            ww = w * np.maximum(1 - np.abs(2 * a - 1) ** 3, 0.12)
            cut, rim = np.maximum(cut, np.exp(-(r / ww) ** 2)), np.maximum(rim, np.exp(-((r - 1.9 * ww) / (0.8 * ww)) ** 2))
    return cut, rim


SCARS = {1: [([(6, 17), (-1, 8), (-9, -5)], 0.75), ([(-1, 18), (-8, 8), (-16, -5)], 0.85), ([(-8, 17), (-14, 8), (-22, -3)], 0.65), ([(-47, 9), (-58, 0)], 0.5), ([(-49, -1), (-56, 9)], 0.45),
             ([(80, 21), (72, 16), (66, 9)], 0.5)],
         -1: [([(98, 20), (88, 11), (78, 2)], 0.75), ([(30, 14), (12, 18), (-4, 14)], 0.7), ([(-30, 10), (-44, 3)], 0.55)]}


def paint_shark(sp, sk):
    def f(d):
        t, q, m, side = (d["at"][:, i] for i in range(4))
        s, v, P = d["uv"][:, 0], d["uv"][:, 1], d["P"]
        X, Z = P[:, 0], P[:, 2]
        n1, n2, n3 = fbm(P, 0.045, 3), fbm(P, 0.24, 4, 3), fbm(P, 1.1, 2, 9)
        wave = 0.030 * np.sin(X * 0.16 + 1.5 * np.sin(X * 0.05)) + 0.10 * (n1 - 0.5) + 0.10 * (n2 - 0.5)
        k = q + wave + 0.05 * smooth(60, 110, X)
        k = np.where((q < 0.5) & (t < 0.034), np.maximum(k, 0.80 * (1 - smooth(0.020, 0.032, t + 0.02 * (n2 - 0.5)))), k)
        col = ramp(np.clip(k, 0, 1), ((0.0, "#33475A"), (0.18, "#466076"), (0.42, "#6A8799"), (0.535, "#7E98A5"), (0.56, "#C9CDC4"), (0.62, "#EAE4D2"), (1.0, "#F3EBDA")))
        dark = 1 - smooth(0.50, 0.56, k)
        patch = smooth(0.52, 0.66, fbm(P, 0.075, 3, 12)) * dark
        col = lerp(col, rgb("#2C3F52"), 0.42 * patch)
        e, nn = cells(s, v, 7.0)
        spot = (1 - smooth(0.10, 0.24, e + 0.10 * (n3 - 0.5))) * (nn > 0.45) * dark
        col = lerp(col, lerp(np.repeat(rgb("#93A9B2")[None], len(t), 0), rgb("#2A3B4C"), (nn > 0.72).astype(F)), 0.38 * spot)
        e2, nn2 = cells(s, v, 3.4)
        fleck = (1 - smooth(0.12, 0.22, e2)) * (nn2 > 0.5) * bump(k, 0.59, 0.035)
        col = lerp(col, rgb("#6A8799"), 0.7 * fleck)
        grain = fbm(np.stack([s * 0.35, v * 1.9, side], 1), 1.0, 3)
        H = 0.10 * grain + 0.16 * n2 + 0.05 * n3
        # gills
        for j, tj in enumerate(SLITS):
            dg = s - np.interp(tj, sk.t, sk.s)
            w = smooth(0.30 - 0.005 * j, 0.37, q) * (1 - smooth(0.60, 0.68 - 0.01 * j, q))
            gap = smooth(-0.35, 0.1, dg) * (1 - smooth(0.5, 1.5, dg)) * w
            col = lerp(col, rgb("#3E0F18"), 0.93 * gap)
            col = lerp(col, np.clip(col * 1.22 + 0.05, 0, 1), 0.75 * bump(dg, -0.9, 0.55) * w)
            H = H - 0.6 * gap + 0.35 * bump(dg, -0.9, 0.9) * w
        # nose: pores and nostrils
        e3, nn3 = cells(s, v, 1.9)
        por = (1 - smooth(0.11, 0.20, e3)) * (nn3 > 0.25) * smooth(0.012, 0.03, t) * (1 - smooth(0.055, 0.085, t + 0.03 * (n1 - 0.5))) * (q < 0.42)
        col = lerp(col, rgb("#22303D"), 0.65 * por)
        H = H - 0.12 * por
        p0, p1 = sk.at(0.016, 0.245)[0], sk.at(0.026, 0.30)[0]
        ax = p1 - p0
        Q = P * np.stack([np.ones_like(X), side, np.ones_like(X)], 1)
        u = np.clip(((Q - p0) @ ax) / ax.dot(ax), 0, 1)
        nr = np.sqrt(((Q - p0 - u[:, None] * ax) ** 2).sum(1))
        col = lerp(col, rgb("#1D1417"), 0.95 * (1 - smooth(0.55, 1.05, nr)))
        H = H - 0.5 * (1 - smooth(0.4, 1.2, nr)) + 0.25 * bump(nr, 1.7, 0.6)
        # the grin: lip, gums, throat; the fold behind the corner of the mouth
        lip = smooth(0.04, 0.4, m) * (1 - smooth(0.72, 0.95, m))
        col = lerp(col, rgb("#5C6A72"), 0.75 * lip)
        gum = smooth(0.68, 0.92, m) * (1 - smooth(1.9, 2.3, m))
        g = lerp(np.repeat(rgb("#D4676B")[None], len(t), 0), rgb("#A93B47"), smooth(0.35, 0.65, n2))
        col = lerp(col, g * (0.9 + 0.2 * n3)[:, None], gum)
        H = H + 0.22 * gum * np.cos(v * 1.3 + 3 * n2)
        throat = smooth(1.7, 2.35, m)
        col = lerp(col, lerp(np.repeat(rgb("#7A2230")[None], len(t), 0), rgb("#22070D"), smooth(2.2, 2.9, m)), throat)
        fold = (bump(s, np.interp(0.022, sk.t, sk.s), 0.8) + 0.7 * bump(s, np.interp(0.045, sk.t, sk.s), 0.7)) * bump(q, 0.5, 0.075) * (m <= 0.05)
        col = col * (1 - 0.42 * fold)[:, None]
        H = H - 0.4 * fold
        # shadow round the eye, scars
        E = sk.at(0.077, 0.315)[0]
        er = np.sqrt(((Q - E) ** 2).sum(1))
        col = lerp(col, rgb("#2B3A48"), 0.55 * (1 - smooth(4.5, 8.5, er + 2 * (n2 - 0.5))))
        for sg in (1, -1):
            on = side * sg > 0
            c, r = strokes(X + 1.2 * (n2 - 0.5), Z + 1.2 * (n1 - 0.5), SCARS[sg])
            c, r = c * on * (t > 0.03), r * on * (t > 0.03) * (1 - 0.8 * c)
            col = lerp(col, rgb("#C9BDBB"), 0.55 * r)
            col = lerp(col, lerp(np.repeat(rgb("#D8B3AB")[None], len(t), 0), rgb("#A8736F"), smooth(0.55, 1.0, c)), 0.85 * smooth(0.15, 0.6, c))
            H = H - 0.5 * c + 0.28 * r
        # a big old bite on its right: two arcs of tooth marks
        th = np.arctan2(Z - 4, X + 17)
        rr = np.hypot((X + 17) / 1.25, Z - 4)
        nt = 21
        bit = np.exp(-((rr - 12) / (0.5 + 1.0 * np.abs(np.cos(th * nt / 2)))) ** 2 * 1.3) * smooth(0.55, 0.85, np.abs(np.cos(th * nt / 2))) * (side < 0) * (np.abs(np.sin(th)) > 0.30)
        col = lerp(col, rgb("#D3B9B2"), 0.70 * smooth(0.15, 0.5, bit))
        col = lerp(col, rgb("#9C6A69"), 0.65 * smooth(0.6, 0.98, bit))
        H = H - 0.45 * bit
        col = col * (0.92 + 0.10 * n2 + 0.08 * grain)[:, None]
        rough = 0.36 - 0.06 * (1 - dark) + 0.10 * (n2 - 0.5) - 0.18 * gum - 0.15 * throat
        return np.clip(col, 0, 1), H, np.clip(rough, 0.1, 1), np.zeros_like(t)
    return f


def paint_shark_fin(d):
    a, r, sd = d["at"][:, 0], d["at"][:, 1], d["at"][:, 2]
    P = d["P"]
    n1, n2 = fbm(P, 0.075, 3), fbm(P, 0.30, 4, 5)
    under = (sd < 0) & d["chart"].endswith("B")
    col = ramp(np.clip(r + 0.25 * (n2 - 0.5), 0, 1), ((0, "#4C677C"), (0.35, "#55718A"), (0.75, "#41596D"), (1, "#263746")))
    lo = ramp(np.clip(r + 0.20 * (n2 - 0.5), 0, 1), ((0, "#F0E8D6"), (0.62, "#E5DECD"), (0.80, "#7F929C"), (1, "#33485A")))
    col = np.where(under[:, None], lo, col)
    edge = smooth(0.93, 1.0, r + 0.05 * (n2 - 0.5))
    col = lerp(col, rgb("#8C5B5C"), 0.35 * edge * smooth(0.45, 0.6, n1))
    ln = np.exp(-(((a * 26 + 1.5 * n1) % 1 - 0.5) / 0.14) ** 2) * smooth(0.45, 0.8, r)
    col = col * (1 - 0.10 * ln)[:, None] * (0.90 + 0.20 * n2)[:, None]
    lead = 1 - smooth(0.0, 0.10, a)
    col = lerp(col, rgb("#8FA5B0"), 0.30 * lead * ~under)
    return np.clip(col, 0, 1), 0.10 * ln + 0.18 * n2, 0.38 + 0.08 * n2, np.zeros_like(a)


KINDS = {
    "HorseMackerel": dict(L=32, body=0.81, gill=0.255, cut=(0.30, 0.80), parts=horse_mackerel, coat=coat_horse, mouth=dict(lip=1.0, open=0.55, pull=0.045, jut=0.014, smile=-0.012, deep=9),
        table=[(0, 1.7, -2.0, 2.0), (0.05, 4.8, -4.6, 3.8), (0.14, 9.0, -8.2, 6.0), (0.27, 12.0, -11.4, 7.6), (0.42, 12.6, -12.4, 8.0), (0.60, 10.4, -10.6, 6.7), (0.76, 6.4, -6.6, 4.3), (0.90, 2.8, -2.8, 2.1), (1, 1.9, -1.9, 1.2)],
        paint=dict(ramp=((0, "#3B6E66"), (0.16, "#4F8C80"), (0.30, "#8DB8A4"), (0.42, "#C9D8C6"), (0.60, "#E6EAE0"), (1, "#F6F3E6")), lip="#9DAA97", scale=1.35, lateral=((0, 0.38), (0.25, 0.33), (0.42, 0.36), (0.52, 0.47), (1, 0.5)), lines="#5E7466",
                   shine=("#F2D9A8", "#A6E3C9"), blushing=0.22)),
    "Mullet": dict(L=52, body=0.83, gill=0.255, cut=(0.30, 0.80), parts=mullet, coat=coat_mullet, mouth=dict(lip=1.65, open=0.30, pull=0.035, smile=-0.004, deep=7),
        table=[(0, 2.9, -2.7, 3.7), (0.04, 5.2, -4.8, 5.3), (0.12, 8.2, -7.8, 7.0), (0.27, 10.8, -10.8, 8.6), (0.45, 11.6, -12.0, 9.0), (0.62, 10.2, -10.6, 7.8), (0.78, 7.4, -7.4, 5.4), (0.91, 4.8, -4.6, 3.0), (1, 3.9, -3.7, 1.9)],
        paint=dict(ramp=((0, "#4A5860"), (0.18, "#65757E"), (0.34, "#A9B6BA"), (0.46, "#CDD5D6"), (0.62, "#E9EAE4"), (1, "#F8F4E8")), lip="#C98F84", scale=1.7, line=False, blushing=0.45, shine=("#F0D3C0", "#B5DDE6"))),
    "SeaBass": dict(L=62, body=0.84, gill=0.265, cut=(0.305, 0.80), parts=sea_bass, coat=coat_bass, mouth=dict(lip=1.05, open=0.72, pull=0.075, jut=0.020, smile=-0.020, deep=10),
        table=[(0, 2.2, -2.8, 2.6), (0.05, 4.8, -5.6, 4.4), (0.14, 8.8, -9.0, 6.4), (0.27, 12.6, -12.0, 8.3), (0.42, 13.8, -13.0, 8.8), (0.60, 11.6, -11.2, 7.5), (0.77, 7.6, -7.4, 5.0), (0.90, 5.0, -4.8, 3.0), (1, 4.4, -4.2, 2.0)],
        paint=dict(ramp=((0, "#2C3942"), (0.18, "#46555F"), (0.32, "#7E8D94"), (0.45, "#BAC3C3"), (0.62, "#DEDFD6"), (1, "#F3EEDF")), lip="#A08F86", scale=1.45, blushing=0.18, lines="#3A464D", shine=("#EAD9B0", "#B8D6E2"))),
    "Puffer": dict(L=38, body=0.87, K=12, gill=0.222, cut=(0.262, 0.875), gape=0.73, round=2.05, parts=puffer, coat=coat_puffer, lips=0.13, roof=0.35, mouth=dict(lip=2.7, open=0.72, pull=0.018, smile=-0.004, deep=9),
        table=[(0, 3.3, -3.3, 4.0), (0.045, 6.2, -7.0, 6.8), (0.13, 14.5, -15.5, 14.5), (0.27, 23.5, -25.0, 23.5), (0.45, 27.5, -30.5, 28), (0.62, 24, -28, 24.5), (0.78, 14.5, -17, 14.5), (0.90, 7.2, -7.6, 6.8), (1, 4.8, -4.6, 3.6)],
        paint=dict(ramp=((0, "#A4741F"), (0.20, "#C4942F"), (0.38, "#E0B957"), (0.48, "#F0DBA0"), (0.58, "#F8F0DC"), (1, "#FDF8EC")), lip="#E2A184", scale=0, line=False, blushing=0.55, metal=0.0, gap="#6A3A1C", nostrils=((0.07, 0.20), (0.085, 0.21)))),
    "Tuna": dict(L=110, body=0.87, gill=0.25, cut=(0.295, 0.79), parts=tuna, coat=coat_tuna, mouth=dict(lip=0.75, open=0.62, pull=0.055, jut=0.006, smile=-0.018, deep=9),
        table=[(0, 1.6, -1.9, 2.0), (0.05, 5.2, -5.2, 4.6), (0.14, 9.8, -9.6, 7.8), (0.28, 13.6, -13.4, 10.8), (0.42, 14.4, -14.6, 11.4), (0.60, 11.8, -12.2, 9.4), (0.77, 6.6, -6.8, 5.2), (0.90, 2.6, -2.6, 2.4), (1, 1.6, -1.6, 1.7)],
        paint=dict(ramp=((0, "#101F3F"), (0.18, "#1A3160"), (0.32, "#2E5186"), (0.385, "#6F8FAE"), (0.44, "#B9C7CF"), (0.62, "#DADFDE"), (1, "#F1F0E8")), lip="#6C7684", scale=0.62, scaly=0.55, cheek=0.0, lines="#2C4870", blushing=0.12, metal=0.28, shine=("#F1C9D6", "#A9D6F0"))),
    "MackerelB": dict(L=48, body=0.86, gill=0.25, cut=(0.295, 0.79), parts=mackerel, coat=coat_mackerel, mouth=dict(lip=0.95, open=0.62, pull=0.055, smile=0.004, deep=9),
        table=[(0, 1.6, -1.6, 1.9), (0.05, 4.2, -4.0, 3.6), (0.14, 7.6, -7.4, 6.0), (0.27, 10.0, -10.0, 7.8), (0.42, 10.8, -11.0, 8.3), (0.60, 9.2, -9.6, 7.1), (0.76, 6.0, -6.2, 4.7), (0.90, 2.8, -2.8, 2.3), (1, 1.8, -1.8, 1.3)],
        paint=dict(ramp=((0, "#1D5870"), (0.16, "#2A7A92"), (0.30, "#4FA3A8"), (0.40, "#A9CFC6"), (0.50, "#DCE5E0"), (1, "#F6F4EA")), lip="#8FA6A2", scale=0.85, scaly=0.7, cheek=0.4, blushing=0.25, shine=("#F1C3D2", "#A2E6DE"))),
    "SnapperB": dict(L=56, body=0.82, gill=0.27, cut=(0.31, 0.80), parts=snapper, coat=coat_snapper, mouth=dict(lip=1.75, open=0.52, pull=0.045, jut=0.010, smile=-0.012, deep=9),
        table=[(0, 2.6, -2.8, 3.0), (0.05, 7.0, -6.2, 4.9), (0.13, 13.6, -10.4, 7.2), (0.26, 19.4, -15.2, 9.6), (0.42, 20.2, -17.2, 10.2), (0.60, 16.8, -15.0, 8.7), (0.77, 10.2, -9.2, 5.6), (0.90, 5.8, -5.4, 3.2), (1, 4.9, -4.7, 2.1)],
        paint=dict(ramp=((0, "#A31F1C"), (0.18, "#CC3A22"), (0.36, "#E55F2E"), (0.52, "#F08A4E"), (0.70, "#F7BE94"), (1, "#FBE3CB")), lip="#E98A6A", scale=1.75, blushing=0.35, metal=0.10, gap="#4E0B12", lines="#8E2A1C", shine=("#FFD27A", "#FFB3A0"))),
    "Shark": dict(L=250, asset="SM_Shark", skin=shark_skin, painter=paint_shark, parts=shark, both=True, tex=2048, cm=1.6, relief=1.5, lips=0.20, roof=0.35, gape=1.10),
}
for k_ in KINDS.values():
    k_.setdefault("skin", fish_skin)


# ---- pictures ---------------------------------------------------------------------------------------------------------------------------
def material(short):
    m = bpy.data.materials.get(short)
    if m:
        return m
    m = bpy.data.materials.new(short)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tx = {}
    for k in ("BC", "N", "ORM"):
        tx[k] = nt.nodes.new("ShaderNodeTexImage")
        tx[k].image = bpy.data.images.load(os.path.join(TEX, "T_Fish_%s_%s.png" % (short, k)))
        tx[k].image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
    s, g = nt.nodes.new("ShaderNodeSeparateColor"), nt.nodes.new("ShaderNodeSeparateColor")
    inv, cb, nm = nt.nodes.new("ShaderNodeMath"), nt.nodes.new("ShaderNodeCombineColor"), nt.nodes.new("ShaderNodeNormalMap")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    for a, c in ((tx["BC"].outputs[0], b.inputs["Base Color"]), (tx["ORM"].outputs[0], s.inputs[0]), (s.outputs[1], b.inputs["Roughness"]), (s.outputs[2], b.inputs["Metallic"]),
                 (tx["N"].outputs[0], g.inputs[0]), (g.outputs[0], cb.inputs[0]), (g.outputs[1], inv.inputs[1]), (inv.outputs[0], cb.inputs[1]), (g.outputs[2], cb.inputs[2]),
                 (cb.outputs[0], nm.inputs["Color"]), (nm.outputs[0], b.inputs["Normal"])):
        nt.links.new(a, c)
    return m


def shot(asset, name, view, size=(1000, 560), roll=0.0, zoom=1.0, at=None, samples=40):
    """The exported model with its textures; view: from where, at: which part of it (cm)"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, asset + ".fbx"))
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    ob.data.materials[0] = material(asset.replace("SM_Fish_", "").replace("SM_", "").replace("_Open", ""))
    if len(ob.data.materials) > 1:
        ob.data.materials[1] = material("Flesh")
    ob.matrix_world = Matrix.Rotation(math.radians(roll), 4, "X") @ ob.matrix_world
    bpy.context.view_layer.update()
    pts = [ob.matrix_world @ v.co for v in ob.data.vertices]
    d = Vector(view).normalized()
    turn = d.to_track_quat("Z", "Y").to_matrix().to_4x4()
    loc = [turn.inverted() @ p for p in pts]
    lo, hi = (Vector([f(p[i] for p in loc) for i in range(3)]) for f in (min, max))
    mid = turn @ ((lo + hi) / 2) if at is None else Matrix.Rotation(math.radians(roll), 4, "X") @ (Vector(at) * 0.01)
    wide = max(hi.x - lo.x, (hi.y - lo.y) * size[0] / size[1]) * 1.08 / zoom
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.data.lens = 70
    c.data.clip_start = 0.01
    c.matrix_world = Matrix.Translation(mid + d * wide * 70 / 36) @ turn
    sc.collection.objects.link(c)
    sc.camera = c
    r = (hi - lo).length / 2 / zoom ** 0.5
    for e, power, wd, co in (((-0.9, 1.5, 1.3), 62, 1.1, (1, 0.94, 0.84)), ((1.7, 0.3, 1.0), 26, 1.2, (0.78, 0.89, 1)), ((0.2, 1.4, -1.6), 60, 1.0, (1, 0.93, 0.82))):
        l = bpy.data.objects.new("l", bpy.data.lights.new("l", "AREA"))
        l.data.energy, l.data.size, l.data.color = power * r * r * 3.0, wd * r, co
        w = (turn.to_3x3() @ Vector(e))
        l.matrix_world = Matrix.Translation(mid + w * r * 1.6) @ w.to_track_quat("Z", "Y").to_matrix().to_4x4()
        sc.collection.objects.link(l)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    bg = next((x for x in sc.world.node_tree.nodes if x.type == "BACKGROUND"), None)
    if bg is None:
        bg, o = sc.world.node_tree.nodes.new("ShaderNodeBackground"), sc.world.node_tree.nodes.new("ShaderNodeOutputWorld")
        sc.world.node_tree.links.new(bg.outputs[0], o.inputs[0])
    bg.inputs[0].default_value, bg.inputs[1].default_value = (0.36, 0.40, 0.44, 1), 0.75
    sc.render.engine = "CYCLES"
    gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = samples, True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = size
    path = os.path.join(LOOK, name + ".png")
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return path


def sheet(paths, name, cols=2):
    ims = []
    for p in paths:
        im = bpy.data.images.load(p)
        a = np.empty(im.size[0] * im.size[1] * 4, F)
        im.pixels.foreach_get(a)
        ims.append(a.reshape(im.size[1], im.size[0], 4))
    while len(ims) % cols:
        ims.append(np.ones_like(ims[0]) * 0.4)
    rows = [np.concatenate(ims[i:i + cols], 1) for i in range(0, len(ims), cols)]
    A = np.concatenate(rows[::-1], 0)
    im = bpy.data.images.new(name, A.shape[1], A.shape[0])
    im.pixels.foreach_set(A.ravel())
    im.filepath_raw, im.file_format = os.path.join(LOOK, name + ".png"), "PNG"
    im.save()
    print("VV picture", im.filepath_raw)


def side(name):
    """From the side, the nose to the left, on nothing: the pictures of the board beside the scale"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, KINDS[name].get("asset", "SM_Fish_" + name) + ".fbx"))
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    ob.data.materials[0] = material(name)
    bpy.context.view_layer.update()
    P = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    lo, hi = P.min(0), P.max(0)
    long, high = (hi[0] - lo[0]) * 1.02, (hi[2] - lo[2]) + (hi[0] - lo[0]) * 0.02
    c = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    c.data.type, c.data.ortho_scale, c.data.clip_start = "ORTHO", max(long, high), 0.01
    c.matrix_world = Matrix.Translation(((lo[0] + hi[0]) / 2, hi[1] + 2, (lo[2] + hi[2]) / 2)) @ Vector((0, 1, 0)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    sc.collection.objects.link(c)
    sc.camera = c
    l = bpy.data.objects.new("l", bpy.data.lights.new("l", "SUN"))
    l.data.energy, l.data.angle = 1.3, 2.4
    l.matrix_world = Vector((0.25, 1, 0.9)).to_track_quat("Z", "Y").to_matrix().to_4x4()
    sc.collection.objects.link(l)
    sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True
    nt = sc.world.node_tree
    bg = next((x for x in nt.nodes if x.type == "BACKGROUND"), None)
    if bg is None:
        bg = nt.nodes.new("ShaderNodeBackground")
        nt.links.new(bg.outputs[0], nt.nodes.new("ShaderNodeOutputWorld").inputs[0])
    bg.inputs[0].default_value, bg.inputs[1].default_value = (1, 1, 1, 1), 0.75
    sc.render.engine = "CYCLES"
    gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 64, True
    sc.view_settings.view_transform = "Standard"
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 1024, int(round(1024 * high / long))
    sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
    sc.render.filepath = os.path.join(OUT, "Side", name + ".png")
    bpy.ops.render.render(write_still=True)
    print("VV side", name, sc.render.resolution_x, sc.render.resolution_y)


def look(names):
    side, under = (0.34, -1, 0.20), (0.10, -1, 0.42)
    a, b = [], []
    for n in names:
        s = KINDS[n].get("asset", "SM_Fish_" + n)
        a.append(shot(s, "one_" + n, side))
        b.append(shot(s + "_Open", "open_" + n, under, roll=-118))
    tag = "" if len(names) > 3 else "_" + "_".join(names)
    sheet(a, "sheet_closed" + tag)
    sheet(b, "sheet_open" + tag)
    if "Shark" in names:
        shot("SM_Shark", "shark_side", (0.30, -1, 0.16), (1800, 900), samples=64)
        shot("SM_Shark", "shark_face", (1, -0.55, 0.05), (1200, 1000), zoom=2.6, at=(92, 0, 0), samples=64)
        shot("SM_Shark", "shark_left", (0.35, 1, 0.10), (1800, 900), samples=64)
        shot("SM_Shark_Open", "shark_open", (0.10, -1, 0.42), (1800, 900), roll=-125, samples=64)


if __name__ == "__main__":
    os.makedirs(TEX, exist_ok=True)
    os.makedirs(LOOK, exist_ok=True)
    words = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    names = [w for w in words if w in KINDS or w == "Flesh"] or list(KINDS) + ["Flesh"]
    if "look" not in words and "side" not in words:
        for n_ in names:
            if n_ == "Flesh":
                flesh()
            else:
                make(n_, KINDS[n_], "draft" in words)
    names = [n for n in names if n != "Flesh"] or list(KINDS)
    if "side" in words:
        for n_ in names:
            side(n_)
    else:
        look(names)
