"""
G-167: what a prisoner wears on the face, in the ear and round the neck; and all other glasses again, because they did not sit on the new face.
  blender -b --factory-startup -P Tools/Blender/avatar_prisongear_g167.py -- <names, Glasses_ Extra_ (a whole group) or all> [clay] [paint] [tex=512] [to=<folder>]      to: writes there instead of SourceArt (for trying things out)

Glasses are built WHERE THEY ARE WORN: on the finished head of the new look (Face reads SK_Av_Body.fbx), not on G-161's base. So nothing has to guess where they end up: the bridge is laid on the bridge of the nose,
the lenses stand in front of the eyes, an arm runs straight from its hinge to where it meets the head, along it over the root of the ear and down behind it.
  Tube     a wire, bar or band along a line, with exact rings (thin wires out of voxels were lumpy)
  Flat     thin flat pieces in the plane of a lens (light on glass, cracks)
  Worn     a part in the new look; Specs: glasses, and how every shape of the face moves them (carry)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from avatar_headgear_g161 import *  # noqa: E402,F403
import avatar_kit_g161 as AK  # noqa: E402
import avatar_headgear_g161 as HG  # noqa: E402
from mathutils import Vector  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

LOOK = AK.LOOK
BODY_FBX = os.path.join(AK.AV_OUT, "SK_Av_Body.fbx")
OPT = {k.split("=", 1)[0]: k.split("=", 1)[1] for k in T.ARGS if "=" in k}
if "to" in OPT:
    AK.AV_OUT, AK.ROWS = OPT["to"], os.path.join(OPT["to"], "rows")
    K.OUT, K.TEX = OPT["to"], os.path.join(OPT["to"], "Textures")
unit = lambda v: np.asarray(v, F) / F(np.sqrt((np.asarray(v, np.float64) ** 2).sum()) + 1e-12)


# ================================================================================================ the head they are fitted to
class Face:
    """Head, eyes and ears of the finished body, after any shapes. sdf(): distance to the skin at rest (a grid; for shade and for things that lie on the skin)."""
    SHAPES = ("HeadSize", "HeadWide", "EyeGap", "EyeSize", "NoseSize", "NoseWide", "NoseLong", "NoseHook", "NoseUp", "EarSize", "EarOut", "Jaw", "Cheeks", "MouthOpen", "MouthSide", "MouthWide", "MouthCurve", "LipThick", "BrowOne",
              "LidLow", "LidTop", "Blink", "Fat", "Bulk", "Thin")
    LO, H = A(-.300, -.300, 1.130), .005
    N = (121, 126, 108)

    def __init__(self):
        cache = os.path.join(AK.SAVE, "_face_g167.npz")
        t = os.path.getmtime(BODY_FBX)
        z = dict(np.load(cache)) if os.path.exists(cache) else {}
        if not z or float(z["t"]) != t:
            z = self._read(t)
            np.savez(cache, **z)
        self.V, self.T, self.eyes, self.D = z["V"], z["T"], z["eyes"], z["D"]
        self.S = {n: z["S_" + n] for n in self.SHAPES if "S_" + n in z}
        self._b = {}

    def _read(self, t):
        old = set(bpy.data.objects)
        bpy.ops.import_scene.fbx(filepath=BODY_FBX)
        new = [o for o in bpy.data.objects if o not in old]
        o = next(q for q in new if q.type == "MESH")
        me, M, n = o.data, np.array(o.matrix_world), len(o.data.vertices)

        def world(get):
            g = np.empty(n * 3, F)
            get(g)
            return (g.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3] - (K.RIGS["prisoner"]["cx"], 0, 0)).astype(F)
        ks = me.shape_keys.key_blocks
        V = world(lambda g: ks[0].data.foreach_get("co", g))
        T_ = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", T_)
        T_ = T_.reshape(-1, 3)
        lab = np.arange(n)
        while True:
            m, w = lab[T_].min(1), lab.copy()
            for c in range(3):
                np.minimum.at(w, T_[:, c], m)
            w = w[w]
            if (w == lab).all():
                break
            lab = w
        ids, cnt = np.unique(lab, return_counts=True)
        head = next(i for i in ids[np.argsort(-cnt)] if V[lab == i, 2].max() > 1.6)
        eye = [i for i, k in zip(ids, cnt) if k > 80 and i != head and V[lab == i, 2].min() > 1.34 and X(V[lab == i]).min() > .02]
        on = (lab == head) | np.isin(lab, eye)
        ix = np.full(n, -1)
        ix[on] = np.arange(on.sum())
        z = dict(t=t, V=V[on], T=ix[T_[on[T_].all(1)]], eyes=np.isin(lab, eye)[on])
        for s in self.SHAPES:
            if s in ks:
                z["S_" + s] = (world(lambda g, s=s: ks[s].data.foreach_get("co", g)) - V)[on]
        for q in new:
            bpy.data.objects.remove(q, do_unlink=True)
        b = BVHTree.FromPolygons(z["V"].tolist(), z["T"].tolist())
        half = self.N[0] // 2
        ax = [self.LO[i] + np.arange(self.N[i]) * self.H for i in range(3)]
        G = np.stack(np.meshgrid(ax[0][half:], ax[1], ax[2], indexing="ij"), -1).reshape(-1, 3)      # he is the same on both sides
        d, near = np.empty(len(G), F), np.empty(len(G), bool)
        for i, p in enumerate(G.tolist()):
            h, nn, _, r = b.find_nearest(p)
            d[i], near[i] = r, (p[0] - h[0]) * nn[0] + (p[1] - h[1]) * nn[1] + (p[2] - h[2]) * nn[2] < 0
        shp = (half + 1, self.N[1], self.N[2])
        d, near = d.reshape(shp), near.reshape(shp)
        free = d > self.H * .52                                                                     # flooded from outside: at the open lids the nearest point does not tell in from out
        free[:, :, :5] &= ~near[:, :, :5]
        air = np.zeros(shp, bool)
        air[-1], air[:, 0] = free[-1], free[:, 0]
        while True:
            n0 = air.sum()
            for _ in range(8):
                w = air.copy()
                w[1:] |= air[:-1]
                w[:-1] |= air[1:]
                w[:, 1:] |= air[:, :-1]
                w[:, :-1] |= air[:, 1:]
                w[:, :, 1:] |= air[:, :, :-1]
                w[:, :, :-1] |= air[:, :, 1:]
                air = w & free
            if air.sum() == n0:
                break
        d = np.where(np.where(free, ~air, near), -d, d)
        z["D"] = np.concatenate([d[:0:-1], d])
        print("[G167] face read: %d points, eyes %d" % (on.sum(), z["eyes"].sum()))
        return z

    def sdf(self, P):
        q = np.clip((P - self.LO) / F(self.H), 0, np.array(self.N) - 1.001)
        i = q.astype(np.int32)
        u = (q - i).astype(F)
        r = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1):
                    r = r + self.D[i[:, 0] + a, i[:, 1] + b, i[:, 2] + c] * np.abs(1 - a - u[:, 0]) * np.abs(1 - b - u[:, 1]) * np.abs(1 - c - u[:, 2])
        return r.astype(F)

    def tree(self, **sh):
        k = tuple(sorted(sh.items()))
        if k not in self._b:
            V = self.V + sum((self.S[n] * F(w) for n, w in sh.items() if n in self.S), np.zeros_like(self.V))
            self._b[k] = BVHTree.FromPolygons(V.tolist(), self.T.tolist())
        return self._b[k]

    def front(self, x, z, **sh):
        """y of the skin seen from the front."""
        h = self.tree(**sh).ray_cast(Vector((x, -.6, z)), Vector((0, 1, 0)))[0]
        return h.y if h else 0.

    def side(self, y, z, **sh):
        """x of his left side of the head, seen from inside: the ear does not count where it stands off."""
        h = self.tree(**sh).ray_cast(Vector((.6, y, z)), Vector((-1, 0, 0)))[0]
        if h and .035 < y < .150:                                                                   # behind the ear: the second hit
            t = self.tree(**sh)
            g = t.ray_cast(Vector((.02, y, z)), Vector((1, 0, 0)))[0]
            while g and g.x < .150:
                g = t.ray_cast(Vector((g.x + .0005, y, z)), Vector((1, 0, 0)))[0]
            return g.x if g else h.x
        return h.x if h else 0.

    def dist(self, P, **sh):
        """Exact distance to the skin after shapes, < 0 inside (seen from inside, the first wall in most directions is a back)."""
        t, o = self.tree(**sh), np.empty(len(P), F)
        ways = [Vector(v) for v in ((0, -1, 0), (.8, -.6, 0), (-.8, -.6, 0), (0, -.6, .8), (0, .3, .95))]
        for i, p in enumerate(np.asarray(P, np.float64).tolist()):
            o[i] = t.find_nearest(p)[3]
            if o[i] < .045:
                k = 0
                for v in ways:
                    h, n, _, _ = t.ray_cast(Vector(p), v)
                    k += h is not None and n.dot(v) > 0
                o[i] *= -1 if k >= 4 else 1
        return o

    def lay(self, pts, lift):
        """Points moved to `lift` over the skin (grid), along its slope."""
        P = np.array(pts, F)
        for _ in range(12):
            P = P - (self.sdf(P) - F(lift))[:, None] * grad(self.sdf, P, .004)
        return P


_face = []


def face():
    if not _face:
        _face.append(Face())
    return _face[0]


def base_of(Q):
    """Points of G-161's bare head that are now at Q."""
    P0 = LOOK.HC + (np.asarray(Q, np.float64) - LOOK.HC) / LOOK.HEAD
    V = P0.copy()
    for _ in range(4):
        V = P0 - LOOK.rest(V, "Body")
    return V.astype(F)


def skin_shape(n, Q):
    """How far shape n moves the skin at points Q of the new head."""
    return AK.shape_of(n, "Body", base_of(Q)) * F(LOOK.HEAD)


# ================================================================================================ things with exact rings
class Tube:
    """pts: the line. a: half size along `up` (one direction or one per point), b: half size across. soft: 1 round, less: a bar with rounded edges. both: the same on his right."""
    def __init__(self, pts, a, b=None, up=(0, 0, 1), closed=False, soft=1., n=6, both=True, ends=1.):
        P = np.asarray(pts, np.float64)
        m = len(P)
        t = np.roll(P, -1, 0) - np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)
        t = t / np.linalg.norm(t, axis=1, keepdims=True)
        u = np.broadcast_to(np.asarray(up, np.float64), P.shape)
        u = u - (u * t).sum(1, keepdims=True) * t
        u = u / np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-9)
        full = lambda v: np.broadcast_to(np.asarray(v, np.float64), (m,)).astype(F)
        self.P, self.t, self.u, self.w = P.astype(F), t.astype(F), u.astype(F), np.cross(t, u).astype(F)
        self.a, self.b = full(a), full(a if b is None else b)
        self.r = np.minimum(self.a, self.b) * F(soft)
        self.closed, self.soft, self.n, self.both, self.ends = closed, soft, n, both, ends
        self.i1 = (np.arange(m) + 1) % m if closed else np.minimum(np.arange(m) + 1, m - 1)
        self.L = np.sqrt(((self.P[self.i1] - self.P) ** 2).sum(1))
        self.s = np.concatenate([[0], np.cumsum(self.L)[:-1]]).astype(F)
        self.len = float(self.L.sum())

    def near(self, P):
        """(distance along the line, offset along a, offset along b, half sizes a and b, how far past an end)"""
        q = mx(P) if self.both else P
        m = len(self.P) - (0 if self.closed else 1)
        best, k, h = np.full(len(q), 9e9, F), np.zeros(len(q), np.int32), np.zeros(len(q), F)
        for i in range(m):
            ba = self.P[self.i1[i]] - self.P[i]
            pa = q - self.P[i]
            x = np.clip(pa @ ba / F(ba @ ba + 1e-12), 0, 1)
            e = pa - x[:, None] * ba
            d = np.einsum("ij,ij->i", e, e)
            c = d < best
            best[c], k[c], h[c] = d[c], i, x[c]
        j = self.i1[k]
        l = lambda v: v[k] + (v[j] - v[k]) * (h if v.ndim == 1 else h[:, None])
        o = q - l(self.P)
        u, w, t = l(self.u), l(self.w), l(self.t)
        over = np.abs(np.einsum("ij,ij->i", o, t)) if not self.closed else np.zeros(len(q), F)
        over = np.where(((k == 0) & (h <= 0)) | ((k == m - 1) & (h >= 1)), over, 0)
        s = self.s[k] + h * self.L[k]
        return s, np.einsum("ij,ij->i", o, u), np.einsum("ij,ij->i", o, w), l(self.a), l(self.b), over

    def sdf(self, P):
        s, u, w, a, b, over = self.near(P)
        if self.soft >= 1:
            k = np.hypot(u / a, w / b)
            d = k * (k - 1) / (np.hypot(u / a ** 2, w / b ** 2) + F(1e-6))
        else:
            r = np.minimum(a, b) * F(self.soft)
            x, y = np.abs(u) - a + r, np.abs(w) - b + r
            d = np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - r
        e = np.minimum(a, b) * F(max(self.ends, .05))
        return np.where(over > 0, np.hypot(np.maximum(d + e, 0), over) - e, d).astype(F)

    def st(self, P):
        """(metres along the line, angle round it: 0 along a)"""
        s, u, w, a, b, _ = self.near(P)
        return s, np.arctan2(w / b, u / a)

    def ring(self):
        if self.soft >= 1:
            f = np.arange(self.n) / self.n * TAU
            return np.cos(f)[None] * self.a[:, None], np.sin(f)[None] * self.b[:, None]
        k = self.n // 4
        x, y = [], []
        for c, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for g in (np.linspace(0, math.pi / 2, k) if k > 1 else [math.pi / 4]):
                x.append(sx * (self.a - self.r) + self.r * math.cos(g + c * math.pi / 2))
                y.append(sy * (self.b - self.r) + self.r * math.sin(g + c * math.pi / 2))
        return np.stack(x, 1), np.stack(y, 1)

    def mesh(self):
        x, y = self.ring()
        m, n = x.shape
        R = self.P[:, None] + self.u[:, None] * x[..., None] + self.w[:, None] * y[..., None]
        rows = [R[i] for i in range(m)]
        tip = []
        if not self.closed:
            for i, s in ((0, -1), (m - 1, 1)):
                e = min(self.a[i], self.b[i]) * max(self.ends, .05)
                k = lambda f, o: self.P[i] + (self.u[i] * np.maximum(np.abs(x[i]) - e * (1 - f), 0)[:, None] * np.sign(x[i])[:, None] + self.w[i] * np.maximum(np.abs(y[i]) - e * (1 - f), 0)[:, None] * np.sign(y[i])[:, None]) + self.t[i] * F(s * e * o)
                tip.append((k(.72, .70), self.P[i] + self.t[i] * F(s * e)))
            rows = [tip[0][0]] + rows + [tip[1][0]]
        V = np.concatenate(rows)
        M = len(rows)
        q = []
        for i in range(M if self.closed else M - 1):
            for j in range(n):
                a, b, c, d = i * n + j, i * n + (j + 1) % n, ((i + 1) % M) * n + (j + 1) % n, ((i + 1) % M) * n + j
                q += [(a, b, d), (b, c, d)] if (i + j) % 2 else [(a, b, c), (a, c, d)]
        if not self.closed:
            k = len(V)
            V = np.concatenate([V, tip[0][1][None], tip[1][1][None]])
            e = (M - 1) * n
            for j in range(n):
                q += [(k, (j + 1) % n, j), (k + 1, e + j, e + (j + 1) % n)]
        T_ = np.array(q, np.int32)
        V = V.astype(F)
        if self.both:
            T_ = np.concatenate([T_, T_[:, ::-1] + len(V)])
            V = np.concatenate([V, V * A(-1, 1, 1)])
        return V, T_


class Flat:
    """Thin pieces in the plane of a lens. strips: [(points in x, z of the lens; half widths)]. y: how far behind (+) or before (-) its middle plane; side: 1 only his left lens, -1 only his right one."""
    def __init__(self, G, strips, y=-.0010, th=.0007, side=0, dome=None):
        self.G, self.strips, self.y, self.th, self.side, self.dome = G, strips, y, th, side, dome or (lambda x, z: 0 * x)

    def sdf(self, P):
        g = self.G(P)
        return np.abs(g[:, 1] - F(self.y) - self.dome(g[:, 0], g[:, 2])) - F(self.th)

    def mesh(self):
        V, q, want = [], [], []
        for pts, w in self.strips:
            p = np.asarray(pts, np.float64)
            w = np.broadcast_to(np.asarray(w, np.float64), (len(p),))
            t = np.gradient(p, axis=0)
            t /= np.linalg.norm(t, axis=1, keepdims=True)
            s = np.stack([-t[:, 1], t[:, 0]], 1) * w[:, None]
            for y, f in ((self.y - self.th, -1), (self.y + self.th, 1)):                            # one sheet to the front, one to the back
                k = len(V)
                for a, b in zip(p + s, p - s):
                    V += [self.G.at(e[0], e[1], y + float(self.dome(e[:1], e[1:])[0])) for e in (a, b)]
                for i in range(len(p) - 1):
                    a, b, c, d = k + 2 * i, k + 2 * i + 1, k + 2 * i + 3, k + 2 * i + 2
                    q += [(a, b, c), (a, c, d)]
                    want += [f, f]
        V, q, want = np.array(V, F), np.array(q, np.int32), np.array(want)
        n = np.cross(V[q[:, 1]] - V[q[:, 0]], V[q[:, 2]] - V[q[:, 0]]) @ self.G.R[:, 1]
        q[n * want < 0] = q[n * want < 0][:, ::-1]
        R = V * A(-1, 1, 1)
        if self.side == 1:
            return self.G.turn(V), q
        if self.side == -1:
            return self.G.turn(R), q[:, ::-1]
        return self.G.turn(np.concatenate([V, R])), np.concatenate([q, q[:, ::-1] + len(V)])


class Pane:
    """A closed lens, domed to the front. out: outline (x, z of the lens)."""
    def __init__(self, G, out, bulge=.006, th=.0014, y=0., side=0, rings=(1., .60, .25)):
        self.G, self.out, self.bulge, self.th, self.y, self.side, self.rings = G, np.asarray(out, np.float64), bulge, th, y, side, rings
        self.sd, self.R2 = inside(out), float((self.out ** 2).sum(1).max())

    def dome(self, x, z):
        return self.y - self.bulge * (1 - (x * x + z * z) / self.R2)

    def sdf(self, P):
        g = self.G(P)
        return np.maximum(np.abs(g[:, 1] - self.dome(g[:, 0], g[:, 2]).astype(F)) - F(self.th), self.sd(g)).astype(F)

    def mesh(self):
        n, m, V, q = len(self.out), len(self.rings), [], []
        ccw = (np.roll(self.out, -1, 0)[:, 1] * self.out[:, 0] - np.roll(self.out, -1, 0)[:, 0] * self.out[:, 1]).sum() > 0
        for f in (-1, 1):
            k = len(V)
            for r in self.rings:
                V += [self.G.at(x, z, float(self.dome(x, z)) + f * self.th * (1 if r < .99 else .6)) for x, z in self.out * r]
            V.append(self.G.at(0, 0, float(self.dome(0., 0.)) + f * self.th))
            t = []
            for i in range(m):
                for j in range(n):
                    a, b = k + i * n + j, k + i * n + (j + 1) % n
                    t += [(a, b, k + m * n)] if i == m - 1 else [(a, b, b + n), (a, b + n, a + n)]
            q += t if (f < 0) == ccw else [c[::-1] for c in t]
        k = m * n + 1
        for j in range(n):                                                                          # the edge
            a, b = j, (j + 1) % n
            q += [(b, a, a + k), (b, a + k, b + k)] if ccw else [(a, b, a + k), (b, b + k, a + k)]
        V, q = np.array(V, F), np.array(q, np.int32)
        if self.side == 1:
            return self.G.turn(V), q
        if self.side == -1:
            return self.G.turn(V * A(-1, 1, 1)), q[:, ::-1]
        return self.G.turn(np.concatenate([V, V * A(-1, 1, 1)])), np.concatenate([q, q[:, ::-1] + len(V)])


class Sheet:
    """A curved piece of even thickness (leather, tin): f(u, v) -> points of its middle, u and v 0..1. at(P): (u, v, height over the middle)."""
    def __init__(self, f, nu=9, nv=7, th=.0018, both=True):
        u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij")
        self.n, self.th, self.both = (nu, nv), th, both
        g = lambda a, b: np.asarray(f(a.ravel(), b.ravel()), np.float64)
        P, e = g(u, v), 1e-3
        Pu, Pv = (g(u + e, v) - g(u - e, v)) / (2 * e), (g(u, v + e) - g(u, v - e)) / (2 * e)
        N = np.cross(Pu, Pv)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        self.P, self.N, self.u, self.v = P.astype(F), N.astype(F), u.ravel().astype(F), v.ravel().astype(F)
        self.gu, self.gv = (Pu / (Pu ** 2).sum(1, keepdims=True)).astype(F), (Pv / (Pv ** 2).sum(1, keepdims=True)).astype(F)
        Q = P.reshape(nu, nv, 3)
        self.h = float(max(np.linalg.norm(np.diff(Q, axis=0), axis=2).max(), np.linalg.norm(np.diff(Q, axis=1), axis=2).max()))

    def at(self, P):
        q = mx(P) if self.both else P
        w = np.exp(-((q[:, None] - self.P[None]) ** 2).sum(2) / F(2 * (.55 * self.h) ** 2)) + F(1e-12)
        w = w / w.sum(1, keepdims=True)
        o = q[:, None] - self.P[None]
        n = w @ self.N
        n = n / (norm(n)[:, None] + F(1e-9))
        u = (w * (self.u + np.einsum("nkj,kj->nk", o, self.gu))).sum(1)
        v = (w * (self.v + np.einsum("nkj,kj->nk", o, self.gv))).sum(1)
        return u, v, np.einsum("nj,nj->n", np.einsum("nk,nkj->nj", w, o), n)

    def sdf(self, P):
        return np.concatenate([np.abs(self.at(P[i:i + 8000])[2]) - F(self.th) for i in range(0, len(P), 8000)]).astype(F) if len(P) else np.zeros(0, F)

    def mesh(self):
        nu, nv = self.n
        V = np.concatenate([self.P + self.N * F(self.th), self.P - self.N * F(self.th)])
        k, q = nu * nv, []
        ix = lambda i, j: i * nv + j
        for i in range(nu - 1):
            for j in range(nv - 1):
                a, b, c, d = ix(i, j), ix(i + 1, j), ix(i + 1, j + 1), ix(i, j + 1)
                q += [(a, b, c), (a, c, d), (a + k, c + k, b + k), (a + k, d + k, c + k)]
        rim_ = [ix(i, 0) for i in range(nu)] + [ix(nu - 1, j) for j in range(1, nv)] + [ix(i, nv - 1) for i in range(nu - 2, -1, -1)] + [ix(0, j) for j in range(nv - 2, 0, -1)]
        for a, b in zip(rim_, rim_[1:] + rim_[:1]):
            q += [(a, a + k, b), (b, a + k, b + k)]
        q = np.array(q, np.int32)
        if self.both:
            q = np.concatenate([q, q[:, ::-1] + len(V)])
            V = np.concatenate([V, V * A(-1, 1, 1)])
        return V, q


class Ball:
    """An egg: middle, half sizes, turn. both: the same on his right."""
    def __init__(self, c, r, R=None, both=True, fine=2):
        self.c, self.r, self.R, self.both, self.fine = A(*c), A(*np.broadcast_to(r, (3,))), np.eye(3, dtype=F) if R is None else np.asarray(R, F), both, fine

    def sdf(self, P):
        return ell(mx(P) if self.both else P, self.c, self.r, self.R)

    def mesh(self):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=self.fine, radius=1.)
        V = np.array([v.co[:] for v in bm.verts], F)
        T_ = np.array([[v.index for v in f.verts] for f in bm.faces], np.int32)
        bm.free()
        V = (V * self.r) @ self.R.T + self.c
        if self.both:
            T_ = np.concatenate([T_, T_[:, ::-1] + len(V)])
            V = np.concatenate([V, V * A(-1, 1, 1)])
        return V, T_


class Moved:
    """The same thing hanging askew."""
    def __init__(self, o, G):
        self.o, self.G = o, G

    def sdf(self, P):
        return self.o.sdf(self.G.straight(P))

    def st(self, P):
        return self.o.st(self.G.straight(P))

    def mesh(self):
        V, T_ = self.o.mesh()
        return self.G.turn(V), T_


class Glass(Lens):
    """The frame of his left lens (Lens of G-161), hung on the new nose."""
    PIVOT = A(0, -.189, 1.440)

    def straight(self, P):
        return P if self.K[0, 0] == 1 else (P - self.PIVOT) @ self.K + self.PIVOT

    def turn(self, V):
        return V if self.K[0, 0] == 1 else ((V - self.PIVOT) @ self.K.T + self.PIVOT).astype(F)

    def loop(self, out, y=0., dome=None):
        """Points of an outline (x, z of the lens) and the direction outwards at each."""
        out = np.asarray(out, np.float64)
        t = np.roll(out, -1, 0) - np.roll(out, 1, 0)
        n = np.stack([t[:, 1], -t[:, 0]], 1)
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        if (n * (out - out.mean(0))).sum() < 0:
            n = -n
        P = np.array([self.at(x, z, y + (0 if dome is None else float(dome(np.array([x]), np.array([z]))[0]))) for x, z in out], F)
        return P, np.stack([n[:, 0], 0 * n[:, 0], n[:, 1]], 1).astype(F) @ self.R.T


def closed(pts, n):
    """n points at even distances on the smooth closed line through pts (2D)."""
    p = np.asarray(pts, np.float64)
    c = curve(np.concatenate([p[-2:], p, p[:3]]), 16)[2 * 16:-2 * 16].astype(np.float64)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    t = np.linspace(0, s[-1], n, endpoint=False)
    return np.stack([np.interp(t, s, c[:, i]) for i in range(2)], 1)


def round_(r, n, wob=0., seed=0., tall=1.):
    a = np.arange(n) / n * TAU
    k = r * (1 + wob * np.sin(2 * a + seed) + wob * .7 * np.sin(3 * a + 2.1 * seed + 1))
    return np.stack([k * np.cos(a), k * np.sin(a) * tall], 1)


def inside(out):
    """Signed distance of lens points g to an outline."""
    o = [tuple(p) for p in np.asarray(out, F)]
    return lambda g: polygon(g[:, [0, 2]], o)


# ================================================================================================ worn on the new head
class Worn(Gear):
    """A part modelled in the new look, on the finished head. carry(V) says how the shapes move it."""
    def __init__(self, name, title, colours=(), npc=False, tex=1024):
        face()
        super().__init__(name, title, colours, npc, (), tex)
        self.ghosts = [Part("head", lambda P: face().sdf(P), ((-.29, -.29, 1.14), (.29, .31, 1.655)), None)]

    def put(self, name, o, paint, go="front", detail=None, uv=1.3, shade=.45, **kw):
        """One Part out of an object with .sdf and .mesh; go: how it moves (Specs.move)."""
        p = Part(name, o.sdf, ((-9, -9, -9), (9, 9, 9)), paint, 0, detail, kw.pop("bone", "Head"), .003, uv=uv, shade=shade, cast=False, hide=False, **kw)
        p.mesh, p.go = o.mesh, go
        self.add(p)
        return o

    def lump(self, name, items, box, tris, vox=.0025, go="front", uv=1.3, shade=.45, bone="Head", **kw):
        """Voxels, for what is round and soft: [(sdf, paint)] in one Part."""
        T.many(self, name, items, box, tris, bone, vox, cast=False, hide=False, uv=uv, shade=shade, **kw)
        self.parts[-1].go = go

    def _mesh_part(self, p):
        return p.mesh() if getattr(p, "mesh", None) else AK.Avatar._mesh_part(self, p)

    def _shapes(self, V, pid, parts):
        self.go = np.array([getattr(p, "go", "front") for p in parts])[pid]
        return {}

    def _build(self, *a):
        old = LOOK.apply

        def here(V, slot, name, moved, fixed=None):
            out = {n: d for n, d in self.carry(V).items() if np.abs(d).max() > 2e-4}
            self.check(V, out)
            return V, out
        LOOK.apply = here
        try:
            return super()._build(*a)
        finally:
            LOOK.apply = old

    def carry(self, V):
        return {n: skin_shape(n, V) for n in ("HeadSize", "HeadWide")}

    def check(self, V, out):
        pass


class Specs(Worn):
    """Glasses. Everything in front is one piece and stays before the eyes; between the lenses the bridge follows the nose; the arms go from their hinges to the head and the ears."""
    # how far a shape moves his left lens (x outwards, y back, z up; metres at 1): out of the way of the nose, and with the eyes
    LENS = dict(EyeGap=(.0075, .0020, 0), NoseSize=(.0080, -.0080, .0060), NoseWide=(.0070, 0, .0040), NoseLong=(0, -.0060, 0), NoseHook=(-.0025, -.0060, 0), NoseUp=(.0020, -.0010, 0))
    EYE = A(.0915, -.1880, 1.4110)

    def __init__(self, *a, seat=(0, 1.441), hinge=-.172, inner=.0435, **k):
        super().__init__(*a, **k)
        self.seat, self.hinge_y, self.inner, self.touch_y = seat, hinge, inner, -.020

    def seat_move(self, n):
        """How the bridge goes with the nose: half the way between its places at +1 and -1."""
        dz = self.LENS[n][2]
        z = self.seat[1]
        f = face()
        return A(0, (f.front(self.seat[0], z + dz, **{n: 1.}) - f.front(self.seat[0], z - dz, **{n: -1.})) / 2, dz)

    def carry(self, V):
        s, ax = np.sign(V[:, 0]), np.abs(V[:, 0])
        out = dict(HeadSize=skin_shape("HeadSize", V))
        for n in ("HeadWide", "EarSize") + tuple(self.LENS):
            if n in self.LENS:
                eye, seat, skin = A(*self.LENS[n]), self.seat_move(n), np.zeros_like(V)
            else:
                skin = skin_shape(n, V)
                eye = skin_shape(n, self.EYE[None])[0] if n == "HeadWide" else A(0, 0, 0)
                seat = skin_shape(n, A(0, face().front(0, self.seat[1]), self.seat[1])[None])[0] * A(0, 1, 1) if n == "HeadWide" else A(0, 0, 0)
            fr = np.stack([s * eye[0], np.full(len(V), eye[1]), np.full(len(V), eye[2])], 1)
            t = np.clip(ax / self.inner, 0, 1)
            k = t * t * (3 - 2 * t)
            br = np.stack([s * eye[0] * t, seat[1] + (eye[1] - seat[1]) * k, seat[2] + (eye[2] - seat[2]) * k], 1)
            u = np.clip((V[:, 1] - self.hinge_y) / (self.touch_y - self.hinge_y), 0, 1)[:, None]
            arm = fr * (1 - u) + skin * u
            d = np.where((self.go == "bridge")[:, None], br, np.where((self.go == "arm")[:, None], arm, np.where((self.go == "skin")[:, None], skin, fr)))
            out[n] = d.astype(F)
        return out

    def check(self, V, out):
        """Prints how deep anything lies in the skin, for every shape at both ends."""
        f = face()
        r = []
        sets = [{}] + [{n: w} for n in f.SHAPES if n in out or n in ("EyeSize", "EarOut", "Cheeks", "Jaw", "BrowOne", "Blink") for w in ((1., -1.) if n not in AK.ONE_WAY else (1.,))]
        for sh in sets:
            Q = V + sum((out[n] * F(w) for n, w in sh.items() if n in out), np.zeros_like(V))
            d = f.dist(Q, **sh)
            worst = []
            for g in ("front", "bridge", "arm", "skin"):
                m = self.go == g
                if m.any():
                    i = int(np.argmin(np.where(m, d, 9)))
                    if d[i] < -.0015:
                        worst.append("%s %.1f at (%.3f %.3f %.3f)" % (g, -d[i] * 1000, *Q[i]))
            r.append("%s: %s" % (" ".join("%s%+d" % (n, w) for n, w in sh.items()) or "rest", "; ".join(worst) or "clear"))
        print("[G167] %s, mm in the skin | %s" % (self.short, " | ".join(r)), flush=True)


def arm_path(hinge, lift, z=1.4460, drop=1.380, touch=None, back=.1125):
    """His left arm of a frame: straight from the hinge to where it meets the head, along it to the root of the ear, over it and down in the groove behind it. lift: middle of the arm over the skin."""
    f, h = face(), np.array(hinge, np.float64)
    zat = lambda y: h[2] + (z - h[2]) * np.clip((y - h[1]) / (.055 - h[1]), 0, 1)
    ys = np.arange(-.110, .040, .005)
    xs = np.array([f.side(y, zat(y)) + lift for y in ys])
    k = (xs - h[0]) / (ys - h[1])
    i = int(np.argmax(k))
    yc, sl = ys[i], k[i]
    pts = [(h[0] + sl * (y - h[1]), y, zat(y)) for y in np.linspace(h[1], yc, 6)]
    pts += [(f.side(y, zat(y)) + lift, y, zat(y)) for y in np.arange(yc + .02, .050, .02)]
    e = z - 1.4460
    ear = [(.056, 1.4460), (.074, 1.4455), (.090, 1.4410), (.1025, 1.4310), (.1095, 1.4170), (back, 1.4010), (back - .0005, max(drop, 1.386)), (back - .0035, drop)]
    pts += [(f.side(y, q + e) + lift, y, q + e) for y, q in ear if q >= drop - .0001]
    return np.array(pts), float(yc)


def round_head(z, lift, a0, a1=180., n=16, y0=.035):
    """Points on his left side of the head, `lift` over the skin. a: degrees from the front, z(a): height."""
    o, r = [], np.linspace(.03, .36, 700)
    for a in np.radians(np.linspace(a0, a1, n)):
        q = np.stack([math.sin(a) * r, y0 - math.cos(a) * r, np.full(700, float(z(np.degrees(a))))], 1).astype(F)
        o.append(q[np.where(face().sdf(q) < lift)[0][-1]])
    return np.array(o, np.float64)


def even(pts, step_, sharp=None):
    """A smooth line through pts with a point about every step_ metres, closer together where it bends."""
    c = curve(pts, 10).astype(np.float64)
    d = np.diff(c, axis=0)
    l = np.linalg.norm(d, axis=1)
    t = d / np.maximum(l[:, None], 1e-9)
    b = np.concatenate([[0], np.arccos(np.clip((t[1:] * t[:-1]).sum(1), -1, 1))])
    w = l / step_ + b / .45
    s = np.concatenate([[0], np.cumsum(w)])
    n = max(int(round(s[-1])), 2)
    q = np.linspace(0, s[-1], n + 1)
    return np.stack([np.interp(q, s, c[:, i]) for i in range(3)], 1)


# ================================================================================================ paint
RUST, RUST_LT = hexc("#6E3F22"), hexc("#A8672F")


def bare_metal(c, ch=None, seed=0, rust=.5, tone=1., rough=.34, m=PALE_M):
    """Metal of thin things (the kit's edge light would cover a wire all over): light on top, dark patches, rust in spots. ch: tint channel."""
    P = c.P
    v = fbm(P, 70, 3, seed)
    col = mix(m[0], m[1], step(.52, .30, v) * .55)
    col = mix(col, m[2], np.clip(.5 + .7 * c.up, 0, 1) * (.35 + .4 * step(.45, .7, v)))
    scr = step(.86, .95, vnoise(P @ rotm(20, 35, 15), (320, 40, 60), seed + 3))
    col = mix(col, m[2], scr * .5) * F(tone)
    r = np.clip(step(1.0 - .62 * rust, 1.12 - .50 * rust, fbm(P, 34, 3, seed + 7) * 1.25 + .12 * step(.7, .3, c.ao)), 0, 1)
    spots = step(.80, .90, vnoise(P, 210, seed + 11)) * rust
    r = np.clip(r + spots * .7, 0, 1)
    col = mix(col, mix(RUST, RUST_LT, vnoise(P, 160, seed + 5)), r * .9)
    M = np.zeros((len(P), 3), F)
    if ch is not None:
        M[:, ch] = 1 - r
    return dict(col=col, rough=(rough + .35 * r + .12 * step(.5, .3, v)).astype(F), metal=(.85 * (1 - .8 * r)).astype(F), M=M)


GLASS_EDGE = lambda c: dict(col=mix(hexc("#A9C2BE"), hexc("#E6F2EF"), np.clip(.5 + .6 * c.up + .5 * (vnoise(c.P, 90, 3) - .5), 0, 1)), rough=.10)


def shine(G, sd, at=((.036, .0036), (.0245, .0015)), inset=.0045, low=.004, side=0, y=-.0012):
    """The light on clear glass: two slanting strips in the upper outer corner, cut at the rim. Everything else stays open, so the eyes are seen."""
    d, k = np.array([-.62, .78]), np.array([.78, .62])
    out = []
    for o, w in at:
        t = np.linspace(-.08, .08, 401)
        p = k * o + d * t[:, None]
        g = np.stack([p[:, 0], 0 * t, p[:, 1]], 1).astype(F)
        ok = np.where((sd(g) < -inset) & (p[:, 1] > low))[0]
        if len(ok) > 8:
            q = p[np.linspace(ok[0], ok[-1], 5).astype(int)]
            out.append((q, w * np.array([.55, 1, 1, 1, .6])))
    return Flat(G, out, y, side=side)


# ================================================================================================ glasses
def mirrored(half):
    """A line across the middle out of its left half (from his left to x = 0)."""
    h = np.asarray(half, np.float64)
    return np.concatenate([h, (h * (-1, 1, 1))[::-1][1:]])


def part_of(P, N, i, j):
    """A piece of a closed line, from point i to j."""
    k = np.arange(i, j + 1) % len(P)
    return P[k], N[k]


def hung(o, G):
    return o if G.K[0, 0] == 1 else Moved(o, G)


def arms(av, G, H, a, paint, b=None, z=1.4460, drop=1.380, soft=1., n=5, every=.019, sides=(0,), size=None, name="arm", kink=0., **kw):
    """Both arms (sides=(0,)), or one: 1 his left, -1 his right. H: hinge of the left one. size(y): how thick along it. Returns {side: (line of his left side, Tube)}."""
    b, out = b or a, {}
    for s in sides:
        k = A(s or 1, 1, 1)
        h = G.turn((A(*H) * k)[None])[0] * k
        p, av.touch_y = arm_path(h, b + .0010, z, drop)
        av.hinge_y = float(h[1])
        if kink:                                                                                    # bent by hand
            t = np.arange(len(p))
            f = np.clip((av.touch_y - p[:, 1]) / .03, 0, 1) * np.clip((p[:, 1] - h[1]) / .02, 0, 1)
            p = p + np.stack([.35 * np.abs(np.sin(t * 1.9)) * f, 0 * f, np.sin(t * 2.3 + 1) * f], 1) * kink
        p = even(p, every)
        q = np.ones(len(p)) if size is None else np.array([size(y) for y in p[:, 1]])
        o = Tube(p * k, a * q, b * np.sqrt(q), both=s == 0, soft=soft, n=n)
        av.put("%s%+d" % (name, s), o, paint(o), go="arm", **kw)
        out[s] = p, o
    return out


def bridge_y(z, r):
    """Middle of a bridge of half depth r that lies on the nose at height z."""
    return face().front(0, z) - r


def tape_p(o, seed=0, pitch=.0085, tone="#E3DAC6"):
    """Cloth tape wound round something: edges of the turns, dirt in them, a rubbed side."""
    def paint(c):
        s, f = o.st(c.P)
        g = (s / pitch + f / TAU * .35 + .08 * np.sin(f * 2 + seed)) % 1
        col = mix(hexc(tone), hexc("#B9AC8E"), step(.35, .75, vnoise(c.P, 130, seed)) * .5)
        col = col * (.95 + .07 * np.sin(s * 5200))[:, None]
        col = mix(col, hexc("#7C6D53"), np.clip(bell(g, .02, .055) + bell(g, 1.02, .055), 0, 1) * .75)
        col = mix(col, hexc("#6E5F49"), step(.56, .80, fbm(c.P, 52, 3, seed + 4)) * .45)
        return dict(col=col, rough=.88)
    return paint


def tape_h(o, seed=0, pitch=.0085):
    def f(P):
        s, a = o.st(P)
        g = (s / pitch + a / TAU * .35 + .08 * np.sin(a * 2 + seed)) % 1
        return F(.0011) * g + F(.0005) * vnoise(P, 320, seed)
    return f


def bandage(line, a, b=None, seed=0, up=(0, 0, 1), both=False, n=7, fat=.12):
    """A few turns of tape round a line: a thick uneven tube."""
    m = len(line)
    w = 1 + fat * np.sin(np.arange(m) * 2.4 + seed)
    w[0] *= .86
    w[-1] *= .86
    return Tube(line, a * w, (b or a) * w, up=up, both=both, n=n, ends=.35)


def coil(o, ch=0, seed=0, pitch=.0032, rust=.5):
    """Wire wound round something: rings in the relief, dark between them."""
    def paint(c):
        s, f = o.st(c.P)
        r = bare_metal(c, ch, seed, rust)
        g = np.abs(((s / pitch + f / TAU * .6) % 1) - .5) * 2
        return dict(r, col=mix(r["col"], hexc("#3A322A"), step(.62, .98, g) * .85))
    return paint


def coil_h(o, pitch=.0032, h=.0009):
    def f(P):
        s, a = o.st(P)
        return F(h) * np.sqrt(np.clip(1 - (np.abs(((s / pitch + a / TAU * .6) % 1) - .5) * 2) ** 2, 0, 1))
    return f


def rubber(seed=0, ch=1, tone=1.):
    """Soft tube (old cable cover, hose): dull, scuffed, dusty."""
    def paint(c):
        v = fbm(c.P, 46, 3, seed)
        col = GREY * F(1.02 * tone) * (.88 + .22 * v)[:, None]
        col = mix(col, hexc("#F2EEE6"), step(.80, .93, vnoise(c.P @ rotm(20, 35, 15), (300, 40, 60), seed + 2)) * .45)
        col = mix(col, hexc("#8A7A64"), step(.55, .8, fbm(c.P, 26, 3, seed + 4)) * .30)
        M = np.zeros(3, F)
        M[ch] = 1
        return dict(col=col, rough=.72, M=M)
    return paint


def old_plastic(ch=0, seed=0, tone=1.05, horn=False):
    """Frame plastic that has been through many hands: rubbed pale at the edges, scratches, dull behind."""
    def paint(c):
        P = c.P
        col = GREY * F(tone) * (.90 + .16 * fbm(P, 40, 2, seed))[:, None]
        if horn:
            col = col * mix(F(.68), F(1.12), step(.42, .70, vnoise(P, (95, 95, 60), seed + 8)))[:, None]
        col = mix(col, hexc("#FFFFFF"), np.clip(c.edge * 1.2, 0, 1) * (.30 + .35 * step(.4, .7, fbm(P, 30, 2, seed + 1))))
        scr = step(.84, .94, vnoise(P @ rotm(20, 35, 15), (340, 36, 60), seed + 3)) * step(.42, .62, fbm(P, 24, 2, seed + 5))
        col = mix(col, hexc("#FFFFFF"), scr * .55)
        d = step(.60, .30, c.ao) * .35
        M = np.zeros((len(P), 3), F)
        M[:, ch] = 1
        return dict(col=mix(col, hexc("#6E6250"), d), rough=np.where(X(P) > .170, .60, .30).astype(F) + .2 * scr, M=M)
    return paint


def glasses_wire():
    """Round lenses, held by fence wire bent by hand; the ends are wound round the rims, old cable cover on the nose and behind the ears. A: wire. B: cable cover."""
    av = Specs("Glasses_Wire", "Tel Gözlük", ("#B9A78A", "#7C3B2C"))
    G = Glass(Specs.EYE, (-4, 0, 9))
    w = .0027
    H = (.1548, -.1740, 1.4275)
    lp = np.array([(math.cos(t) * .0052, 0, math.sin(t) * .0052) for t in np.linspace(0, TAU, 8, endpoint=False)])
    for s in (1, -1):
        k = A(s, 1, 1)
        P, N = G.loop(round_(.0468, 32, .008, .6 + 1.9 * s))
        av.put("rim%+d" % s, Tube(P * k, w, up=N * k, closed=True, both=False, n=5), lambda c, s=s: bare_metal(c, 0, 3 + s, .55))
        av.put("glass%+d" % s, Tube(G.loop(round_(.0444, 26, .008, .6 + 1.9 * s))[0] * k, .0014, .0011, up=(G.loop(round_(.0444, 26, .008, .6 + 1.9 * s))[1]) * k, closed=True, both=False, n=3), GLASS_EDGE)
        for i in (12, 1):                                                                           # bridge and hinge are tied on
            q, _ = part_of(P, N, i, i + 2)
            o = Tube(curve(q * k, 2), .0044, both=False, ends=.5, n=5)
            av.put("tie%+d%d" % (s, i), o, coil(o, 0, 5 + i), detail=coil_h(o))
        a = P[2]
        o = Tube(curve(np.array([a, a + A(.0070, .0014, .0014), A(*H) + A(-.0030, -.0020, .0002)]) * k, 2), .0036, both=False, n=5)
        av.put("stub%+d" % s, o, coil(o, 0, 9, .0046), detail=coil_h(o, .0046, .0007))
        av.put("eye%+d" % s, Tube((A(*H) + A(.0012, .0006, 0) + lp @ rotm(0, 0, 60).T) * k, .0021, closed=True, both=False, up=(0, 1, 0), n=4), lambda c: bare_metal(c, 0, 12, .4))
        p, _ = arms(av, G, H, w * .93, lambda o, s=s: lambda c: bare_metal(c, 0, 21 + s, .45), sides=(s,), kink=.0016)[s]
        o = Tube(p[p[:, 1] > .046] * k, .0043, both=False, ends=.4, n=6)
        av.put("cover%+d" % s, o, rubber(4 + s), go="arm")
    r = .0046
    line = curve(mirrored([G.at(*round_(.0468, 32, .008, 2.5)[13]), (.0335, -.1930, 1.4435), (.0200, bridge_y(1.4430, r) - .0005, 1.4465), (.0080, bridge_y(1.4430, r), 1.4437), (0, bridge_y(1.4430, r), 1.4430)]), 2)
    av.put("bridge", Tube(line, w * 1.05, both=False, n=5), lambda c: bare_metal(c, 0, 31, .5), go="bridge")
    av.put("pad", Tube(line[np.abs(line[:, 0]) < .0150], r, both=False, ends=.4), rubber(9), go="bridge")
    av.put("shine", shine(G, inside(round_(.0445, 32))), SHINE)
    return av


def glasses_taped():
    """An old round frame, broken in the middle and at one hinge, mended with tape; hangs askew. A: frame."""
    av = Specs("Glasses_Taped", "Bantlı Gözlük", (dye("#6A3A20", 1.05),))
    G = Glass((.0915, -.1890, 1.4100), (-4, 0, 9), crook=2.6)
    t = np.arange(34) / 34 * TAU
    r = 1 / ((np.abs(np.cos(t)) / .0490) ** 2.4 + (np.abs(np.sin(t)) / .0440) ** 2.4) ** (1 / 2.4)
    out = np.stack([r * np.cos(t), r * np.sin(t)], 1)
    P, N = G.loop(out)
    av.put("rim", hung(Tube(P, .0054, .0046, up=N, closed=True, soft=.75, n=8), G), old_plastic(0, 5))
    P, N = G.loop(out * .90)
    av.put("glass", hung(Tube(P[::2], .0013, .0011, up=N[::2], closed=True, n=3), G), GLASS_EDGE)
    H = (.1565, -.1730, 1.4255)
    av.put("lug", hung(Tube(curve([G.at(.0480, .0130), (.1490, -.1815, 1.4245), H], 2), .0062, .0050, soft=.6, n=8), G), old_plastic(0, 6))
    ar = arms(av, G, H, .0052, lambda o: old_plastic(0, 7), b=.0030, soft=.7, n=8, sides=(1, -1), z=1.4500, drop=1.386, size=lambda y: 1.12 if y < -.13 else .92 if y < .05 else 1.10, every=.024)
    y0 = bridge_y(1.4420, .0088)
    line = curve(mirrored([G.at(-.0460, .0150), (.0300, y0 - .0012, 1.4385), (.0130, y0, 1.4420), (0, y0, 1.4425)]), 2)
    av.put("bridge", hung(Tube(line, .0052, .0046, both=False, soft=.7, n=8), G), old_plastic(0, 8), go="bridge")
    o = hung(bandage(line[np.abs(line[:, 0]) < .0290], .0094, .0088, 1), G)
    av.put("tape", o, tape_p(o, 1), go="bridge", detail=tape_h(o, 1))
    p = ar[-1][0]
    k = A(-1, 1, 1)
    q = np.concatenate([(G.turn((np.array([G.at(.0520, .0128), (.1500, -.1800, 1.4243)], F) * k)) * k), p[(p[:, 1] < -.135)]])
    o = bandage(curve(q * k, 2), .0082, .0068, 4)
    av.put("tape2", o, tape_p(o, 5, .0075), detail=tape_h(o, 5, .0075))
    crack = [([(.040, -.016), (.024, -.011), (.016, -.018), (.004, -.011)], [.0011, .0010, .0009, .0004]), ([(.024, -.011), (.020, .003), (.026, .012)], [.0009, .0007, .0004]), ([(.016, -.018), (.011, -.036)], [.0009, .0010])]
    av.put("crack", Flat(G, crack, side=-1), SHINE)
    av.put("shine", shine(G, inside(out * .90)), SHINE)
    return av


def pads(av, z=1.4270, x=.0195, r=(.0030, .0060, .0092), sides=0, paint=GLASS_EDGE, out=.0400):
    """Two little plates that lie on the flanks of the nose, each on a thin wire from the rim."""
    f = face()
    c = f.lay([(x, f.front(x, z) - .002, z)], .0022)[0]
    n = grad(f.sdf, c[None], .004)[0]
    B = np.stack([n, unit(np.cross(A(0, 0, 1), n)), np.cross(n, unit(np.cross(A(0, 0, 1), n)))], 1)
    for s in ((1, -1) if sides == 0 else (sides,)):
        k = A(s, 1, 1)
        o = Ball(c, r, B, both=False, fine=1)
        m = Moved(o, _Mirror()) if s < 0 else o
        av.put("pad%+d" % s, m, paint, go="bridge")
        av.put("padw%+d" % s, Tube(np.array([c + n * F(.002), c + n * F(.0065) + A(.0040, 0, .0020), (out, -.1900, z + .006)]) * k, .0013, both=False, n=4), lambda c_: bare_metal(c_, 0, 3, .3), go="bridge")


class _Mirror:
    straight = staticmethod(lambda P: P * A(-1, 1, 1))
    turn = staticmethod(lambda V: V * A(-1, 1, 1))


AVIATOR = [(.0475, .0200), (.0300, .0310), (-.0050, .0335), (-.0320, .0295), (-.0420, .0130), (-.0390, -.0120), (-.0235, -.0335), (.0010, -.0425), (.0260, -.0365), (.0440, -.0140)]


def glasses_aviator():
    """Guard 1's mirrored sunglasses. A: metal."""
    av = Specs("Glasses_Aviator", "Aynalı Pilot Gözlüğü", ("#F2B63C",), True)
    G = Glass((.0920, -.1890, 1.4110), (-5, 0, 10))
    out = closed(AVIATOR, 32)
    P, N = G.loop(out)
    gm = lambda c: bare_metal(c, 0, 4, .06, rough=.20)
    av.put("rim", Tube(P, .0028, .0032, up=N, closed=True, n=6), gm)

    def lens_p(c):
        g = G(c.P)
        t = g[:, 2] / .038 + .22 * g[:, 0] / .05
        l = mix(hexc("#D88A34"), hexc("#6A3018"), step(-.10, -.95, t))
        l = mix(l, mix(hexc("#F5DCA4"), hexc("#2E6EA8"), step(-.05, .75, t)), step(-.12, -.06, t))
        l = mix(l, hexc("#1E3A5C"), step(-.02, -.10, t + .06 * np.sin(g[:, 0] * 190)) * step(-.20, -.12, t) * .85)       # skyline
        q = g[:, 0] * .75 + g[:, 2] * .65
        l = mix(l, A(1, 1, 1), np.clip(bell(q, -.012, .0055) + .6 * bell(q, .004, .0024), 0, 1) * .75)
        scr = step(.0007, .0002, np.abs(g[:, 0] + .4 * g[:, 2] - .020 - .004 * np.sin(g[:, 2] * 90))) * (np.abs(g[:, 2] + .012) < .010)
        return dict(col=mix(l, hexc("#F4E9D0"), scr * .7), rough=.07, metal=.40)
    av.put("lens", Pane(G, out[::1] * .985, .006), lens_p)
    av.put("bar", Tube(curve(mirrored([G.at(-.0290, .0300), (.0300, -.1985, 1.4480), (0, -.1985, 1.4495)]), 3), .0028, .0024, both=False), gm, go="bridge")
    y = bridge_y(1.4380, .0028)
    av.put("bridge", Tube(curve(mirrored([G.at(-.0405, .0040), (.0290, -.1945, 1.4270), (.0130, y - .0005, 1.4365), (0, y, 1.4385)]), 2), .0026, both=False, n=5), gm, go="bridge")
    pads(av, 1.4230)
    H = (.1560, -.1740, 1.4290)
    av.put("lug", Tube(curve([G.at(.0470, .0175), (.1480, -.1835, 1.4285), H], 2), .0046, .0034, soft=.5, n=8), gm)
    p, _ = arms(av, G, H, .0026, lambda o: gm)[0]
    o = Tube(p[p[:, 1] > .040], .0052, .0036, soft=.8, n=8, ends=.6)
    av.put("tips", o, lambda c: dict(col=mix(hexc("#2A2422"), hexc("#6E625A"), step(.6, .85, fbm(c.P, 40, 3, 2)) * .5), rough=.45), go="arm")
    return av


def glasses_shades():
    """The club trader's sunglasses. A: frame. B and C: lower and upper half of the lens (make both dark for plain sunglasses)."""
    av = Specs("Glasses_Shades", "Güneş Gözlüğü", (dye("#1E1A24", 1.05), "#FF8A1E", "#C8208A"), True)
    G = Glass((.0935, -.1900, 1.4110), (-5, 0, 11))
    out = closed([(.0480, .0265), (.0150, .0310), (-.0260, .0300), (-.0420, .0180), (-.0405, -.0070), (-.0270, -.0290), (.0050, -.0340), (.0360, -.0285), (.0500, -.0050)], 32)
    P, N = G.loop(out)
    av.put("rim", Tube(P, .0056, .0058, up=N, closed=True, soft=.6, n=8), old_plastic(0, 7))
    av.put("lens", Pane(G, out * .97, .009), shades_paint(G, .032, "#F4F0EA", "#D9D4CE", (1, 2)))
    y = bridge_y(1.4420, .0050)
    av.put("bridge", Tube(curve(mirrored([G.at(-.0410, .0150), (.0300, -.1965, 1.4370), (0, y, 1.4430)]), 3), .0066, .0050, both=False, soft=.6, n=8), old_plastic(0, 8), go="bridge")
    H = (.1600, -.1700, 1.4310)
    av.put("lug", Tube(curve([G.at(.0480, .0190), (.1520, -.1800, 1.4310), H], 2), .0074, .0052, soft=.55, n=8), old_plastic(0, 9))
    arms(av, G, H, .0060, lambda o: old_plastic(0, 10), b=.0031, soft=.6, n=8, z=1.4510, drop=1.388, size=lambda y: 1.15 if y < -.12 else .90 if y < .05 else 1.05, every=.024)
    return av


def glasses_hippie():
    """The stoner's round glasses, slipped down a little; one hinge is held by tape. A: wire. B: lens."""
    av = Specs("Glasses_Hippie", "Hippi Gözlüğü", ("#D9A63E", "#8E46C8"), True, seat=(0, 1.4330))
    G = Glass((.0905, -.1930, 1.4020), (-8, 0, 8))
    out = round_(.0420, 32)
    P, N = G.loop(out)
    gm = lambda c: bare_metal(c, 0, 4, .15, rough=.26)
    av.put("rim", Tube(P, .0028, .0030, up=N, closed=True, n=6), gm)
    av.put("lens", Pane(G, out * .97, .008), shades_paint(G, .042, "#FFE9F6", "#C9C2D4"))
    y = bridge_y(1.4330, .0027)
    av.put("bridge", Tube(curve(mirrored([G.at(-.0395, .0130), (.0330, -.1965, 1.4260), (.0150, y - .0010, 1.4345), (0, y, 1.4335)]), 2), .0027, both=False, n=5), gm, go="bridge")
    pads(av, 1.4190, .0190)
    H = (.1530, -.1750, 1.4160)
    av.put("lug", Tube(curve([G.at(.0415, .0090), (.1450, -.1850, 1.4150), H], 2), .0038, .0034, n=6), gm)
    p, o = arms(av, G, H, .0026, lambda o: gm)[0]
    q = np.concatenate([[(.1470, -.1830, 1.4152)], p[p[:, 1] < -.140]]) * (-1, 1, 1)
    o = bandage(curve(q, 2), .0068, .0062, 3)
    av.put("tape", o, tape_p(o, 3, .0070), detail=tape_h(o, 3, .0070))
    return av


HALF = [(.0425, .0080), (.0250, .0118), (0, .0126), (-.0250, .0118), (-.0415, .0080), (-.0390, -.0060), (-.0245, -.0200), (0, -.0260), (.0245, -.0205), (.0400, -.0060)]
LOW = dict(Specs.LENS, NoseSize=(.0080, -.0130, .0050), NoseLong=(0, -.0120, 0), NoseUp=(.0010, -.0040, .0060), NoseHook=(-.0010, -.0040, -.0050))


def half_moons(av, frame_p, G, r=(.0034, .0040)):
    """Half lenses low on the nose, the bridge over the top of its ball: he looks over them."""
    av.LENS = LOW
    out = closed(HALF, 30)
    P, N = G.loop(out)
    av.put("rim", Tube(P, r[0], r[1], up=N, closed=True, soft=.8, n=8), frame_p)
    f = face()
    br = [G.at(-.0400, .0095)] + [tuple(f.lay([q], r[1] + .0003)[0]) for q in ((.0330, -.1990, 1.4010), (.0180, -.2060, 1.4100), (0, -.2060, 1.4130))]
    av.put("bridge", Tube(curve(mirrored(br), 3), r[0], both=False, n=6), frame_p, go="bridge")
    H = (.1580, -.1720, 1.3990)
    av.put("lug", Tube(curve([G.at(.0425, .0075), (.1480, -.1840, 1.3945), H], 2), .0048, .0040, soft=.6, n=8), frame_p)
    return out, H


def glasses_reading():
    """The guard ship trader's half moons. A: frame."""
    av = Specs("Glasses_Reading", "Okuma Gözlüğü", (dye("#7A4424", 1.05),), True, seat=(0, 1.4130))
    G = Glass((.0955, -.1990, 1.3800), (-9, 0, 9))
    horn = old_plastic(0, 3, horn=True)
    out, H = half_moons(av, horn, G)

    def lens_p(c):
        g = G(c.P)
        q = g[:, 0] * .7 + g[:, 2] * .7
        col = mix(hexc("#BFD8DA"), hexc("#8FB4BC"), step(.02, -.03, g[:, 2]))
        return dict(col=mix(col, hexc("#FFFFFF"), (bell(q, .004, .0050) + .6 * bell(q, .016, .0022)) * .8), rough=.07)
    av.put("lens", Pane(G, out * .96, .003), lens_p)
    arms(av, G, H, .0036, lambda o: horn, b=.0028, n=6, size=lambda y: 1. if y < .05 else 1.25)
    return av


ITEMS = dict(Glasses_Wire=glasses_wire, Glasses_Taped=glasses_taped, Glasses_Aviator=glasses_aviator, Glasses_Shades=glasses_shades, Glasses_Hippie=glasses_hippie, Glasses_Reading=glasses_reading)

if __name__ == "__main__":
    run(ITEMS)
