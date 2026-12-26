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
        if not z or float(z["t"]) != t or float(z.get("v", 0)) != 3:
            z = self._read(t)
            z["v"] = 3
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
        gx, gy = np.meshgrid(ax[0][half:], ax[1], indexing="ij")
        free[:, :, :16] &= ~(np.hypot(gx, gy - .055) < .115)[..., None]                              # the neck is open below: a plug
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

    def move(self, n, Q):
        """How far shape n moves the skin nearest to each point, from the finished body itself."""
        if n not in self.S:
            return np.zeros((len(Q), 3), F)
        t, S, V, o = self.tree(), self.S[n], self.V, np.empty((len(Q), 3), F)
        for i, p in enumerate(np.asarray(Q, np.float64).tolist()):
            h, _, k, _ = t.find_nearest(p)
            a, b, c = self.T[k]
            w = np.array([1 / (np.linalg.norm(V[j] - h) + 1e-4) for j in (a, b, c)])
            o[i] = (S[[a, b, c]] * w[:, None]).sum(0) / w.sum()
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
    """A closed lens, domed to the front. out: outline (x, z of the lens). one: only its front."""
    def __init__(self, G, out, bulge=.006, th=.0014, y=0., side=0, rings=(1., .60, .25), one=False):
        self.one = one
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
        for f in (-1,) if self.one else (-1, 1):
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
        for j in range(0 if self.one else n):                                                       # the edge
            a, b = j, (j + 1) % n
            q += [(b, a, a + k), (b, a + k, b + k)] if ccw else [(a, b, a + k), (b, b + k, a + k)]
        V, q = np.array(V, F), np.array(q, np.int32)
        if self.side == 1:
            return self.G.turn(V), q
        if self.side == -1:
            return self.G.turn(V * A(-1, 1, 1)), q[:, ::-1]
        return self.G.turn(np.concatenate([V, V * A(-1, 1, 1)])), np.concatenate([q, q[:, ::-1] + len(V)])


class Sheet:
    """A curved piece of even thickness (leather, tin): f(u, v) -> points of its middle, u and v 0..1. at(P): (u, v, height over the middle). out: a point inside; then only the outer side is made."""
    def __init__(self, f, nu=9, nv=7, th=.0018, both=True, out=None):
        self.f, self.one = f, out is not None
        u, v = np.meshgrid(np.linspace(0, 1, nu), np.linspace(0, 1, nv), indexing="ij")
        self.n, self.th, self.both = (nu, nv), th, both
        g = lambda a, b: np.asarray(f(a.ravel(), b.ravel()), np.float64)
        P, e = g(u, v), 1e-3
        Pu, Pv = (g(u + e, v) - g(u - e, v)) / (2 * e), (g(u, v + e) - g(u, v - e)) / (2 * e)
        N = np.cross(Pu, Pv)
        N /= np.linalg.norm(N, axis=1, keepdims=True)
        self.flip = self.one and ((P - out) * N).sum() < 0
        N = -N if self.flip else N
        self.P, self.N, self.u, self.v = P.astype(F), N.astype(F), u.ravel().astype(F), v.ravel().astype(F)
        self.gu, self.gv = (Pu / (Pu ** 2).sum(1, keepdims=True)).astype(F), (Pv / (Pv ** 2).sum(1, keepdims=True)).astype(F)
        Q = P.reshape(nu, nv, 3)
        self.h = float(max(np.linalg.norm(np.diff(Q, axis=0), axis=2).max(), np.linalg.norm(np.diff(Q, axis=1), axis=2).max()))

    def at(self, P):
        if len(P) > 8000:
            return tuple(np.concatenate(r) for r in zip(*(self.at(P[i:i + 8000]) for i in range(0, len(P), 8000))))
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
        h = self.at(P)[2]
        return ((h if self.one else np.abs(h)) - F(self.th)).astype(F)

    def mesh(self):
        nu, nv = self.n
        V = np.concatenate([self.P + self.N * F(self.th), self.P - self.N * F(self.th)][:1 if self.one else 2])
        k, q = nu * nv, []
        ix = lambda i, j: i * nv + j
        for i in range(nu - 1):
            for j in range(nv - 1):
                a, b, c, d = ix(i, j), ix(i + 1, j), ix(i + 1, j + 1), ix(i, j + 1)
                q += [(a, b, c), (a, c, d)]
                if not self.one:
                    q += [(a + k, c + k, b + k), (a + k, d + k, c + k)]
        rim_ = [ix(i, 0) for i in range(nu)] + [ix(nu - 1, j) for j in range(1, nv)] + [ix(i, nv - 1) for i in range(nu - 2, -1, -1)] + [ix(0, j) for j in range(nv - 2, 0, -1)]
        for a, b in zip(rim_, rim_[1:] + rim_[:1]) if not self.one else ():
            q += [(a, a + k, b), (b, a + k, b + k)]
        q = np.array(q, np.int32)
        if self.flip:
            q = q[:, ::-1]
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

    def dir(self, x, z, y=0.):
        """A direction of the lens frame."""
        return self.R @ A(x, y, z)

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
        go = [getattr(p, "go", "front") for p in parts]
        self.go = np.array([g if isinstance(g, str) else "mix" for g in go])[pid]
        self.mixed = np.zeros(len(V), F)
        for i, g in enumerate(go):
            if not isinstance(g, str):
                self.mixed[pid == i] = g(V[pid == i])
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
    THICK = dict(EyeGap=(.0050, .0020, 0), NoseSize=(.0125, -.0080, .0060), NoseWide=(.0100, 0, .0040), NoseLong=(.0015, -.0060, 0), NoseHook=(-.0010, -.0060, 0), NoseUp=(.0040, -.0010, 0))
    LENS = dict(EyeGap=(.0075, .0020, 0), NoseSize=(.0080, -.0080, .0060), NoseWide=(.0070, 0, .0040), NoseLong=(0, -.0060, 0), NoseHook=(-.0025, -.0060, 0), NoseUp=(.0020, -.0010, 0))
    EYE = A(.0915, -.1880, 1.4110)

    def __init__(self, *a, seat=(0, 1.441), hinge=-.172, inner=.0435, **k):
        super().__init__(*a, **k)
        self.seat, self.hinge_y, self.inner, self.touch_y, self.line, self.lines = seat, hinge, inner, -.020, None, {}

    def put(self, name, o, paint, go="front", **kw):
        if name == "bridge":
            q = o.o if isinstance(o, Moved) else o
            self.on_nose(o.G.turn(q.P) if isinstance(o, Moved) else q.P, float(q.b.mean()))
        return super().put(name, o, paint, go, **kw)

    def between(self, V, eye, seat):
        """Between the lenses: from the seat on the nose to the way of the lenses."""
        t = np.clip(np.abs(V[:, 0]) / self.inner, 0, 1)
        k = t * t * (3 - 2 * t)
        return np.stack([np.sign(V[:, 0]) * eye[0] * t, seat[1] + (eye[1] - seat[1]) * k, seat[2] + (eye[2] - seat[2]) * k], 1).astype(F)

    def seat_move(self, n):
        """How the middle of the bridge has to go with the nose so that it lies on it at +1 and at -1: tried out. (A shape is a straight way, the nose is not, so a little is left over at the ends.)"""
        f, eye = face(), A(*self.LENS[n])
        z = self.seat[1]
        y0 = (f.front(self.seat[0], z + eye[2], **{n: 1.}) - f.front(self.seat[0], z - eye[2], **{n: -1.})) / 2
        if self.line is None:
            return A(0, y0, eye[2])
        L, r = self.line
        best = (9e9, None)
        for dy in np.arange(-.014, .0141, .002) + y0:
            for dz in np.arange(-.012, .0121, .004) + eye[2]:
                D, c = self.between(L, eye, A(0, dy, dz)), []
                for w in (1., -1.):
                    g = float((f.dist(L + D * F(w), **{n: w}) - r).min())
                    c.append(-g if g < 0 else .45 * g)
                k = max(c) + .15 * sum(c) + .05 * abs(dz - eye[2])
                if k < best[0]:
                    best = (k, A(0, dy, dz), c)
        print("[G167] %s, seat with %s: %.1f %.1f mm back and up, off by %s" % (self.short, n, best[1][1] * 1000, best[1][2] * 1000, " / ".join("%.1f" % (q * 1000) for q in best[2])), flush=True)
        return best[1]

    def on_nose(self, line, r):
        """The line of the bridge that lies on the nose, and its half thickness."""
        P = np.asarray(line, F)
        self.line = P[(P[:, 0] > -.001) & (P[:, 0] < .032)], r

    def rings(self, n, V, d):
        """The arms go with the ear ring by ring along their line: behind a small ear the two sides of a ring would follow different things and the arm would tear."""
        for s, L in self.lines.items():
            m = np.where((self.go == "arm") & (V[:, 0] * s > 0))[0]
            if len(m):
                c = curve(L, 6)
                l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
                u = np.arange(0, l[-1], .002)
                c = np.stack([np.interp(u, l, c[:, i]) for i in range(3)], 1)
                w = np.exp(-((u[:, None] - u) / .008) ** 2)
                D = (w @ skin_shape(n, c)) / w.sum(1)[:, None]
                d[m] = D[np.linalg.norm(V[m][:, None] - c[None], axis=2).argmin(1)]
        return d

    CUPS = ()                                                                                       # goggles: shapes that also move what lies on the skin

    def carry(self, V):
        s = np.sign(V[:, 0])
        out = dict(HeadSize=skin_shape("HeadSize", V))
        lies = np.isin(self.go, ("skin", "mix")) if self.CUPS else np.zeros(len(V), bool)
        for n in ("HeadWide", "EarSize") + tuple(self.LENS) + self.CUPS:
            if n in self.LENS or n in self.CUPS:
                eye, seat, skin = A(*self.LENS.get(n, (0, 0, 0))), self.seat_move(n) if n in self.LENS else A(0, 0, 0), np.zeros_like(V)
                skin[lies] = face().move(n, V[lies])
            else:
                skin = skin_shape(n, V)
                if n == "EarSize":
                    skin = self.rings(n, V, skin)
                eye = skin_shape(n, self.EYE[None])[0] if n == "HeadWide" else A(0, 0, 0)
                seat = skin_shape(n, A(0, face().front(0, self.seat[1]), self.seat[1])[None])[0] * A(0, 1, 1) if n == "HeadWide" else A(0, 0, 0)
            fr = np.stack([s * eye[0], np.full(len(V), eye[1]), np.full(len(V), eye[2])], 1)
            br = self.between(V, eye, seat)
            u = np.clip((V[:, 1] - self.hinge_y) / (self.touch_y - self.hinge_y), 0, 1)[:, None]
            arm = fr * (1 - u) + skin * u
            d = np.where((self.go == "bridge")[:, None], br, np.where((self.go == "arm")[:, None], arm, np.where((self.go == "skin")[:, None], skin, fr)))
            out[n] = np.where((self.go == "mix")[:, None], fr + (skin - fr) * self.mixed[:, None], d).astype(F)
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
            for g in ("front", "bridge", "arm", "skin", "mix", "dome"):
                m = self.go == g
                if m.any():
                    i = int(np.argmin(np.where(m, d, 9)))
                    if d[i] < -.0015:
                        worst.append("%s %.1f at (%.3f %.3f %.3f)" % (g, -d[i] * 1000, *Q[i]))
            r.append("%s: %s" % (" ".join("%s%+d" % (n, w) for n, w in sh.items()) or "rest", "; ".join(worst) or "clear"))
        print("[G167] %s, mm in the skin | %s" % (self.short, " | ".join(r)), flush=True)


HAIR = .0075                                                                                        # how thick cropped hair lies on the skin


def over_hair(y, lift, half):
    """Middle of an arm over the skin at depth y, half: half its thickness. On the skin in front, on cropped hair from the hairline to the ear."""
    return lift + max(HAIR + .0024 - half - lift, 0) * float(step(-.036, -.012, y) * step(.088, .058, y))


def arm_path(hinge, low, z=1.4460, drop=1.380, half=.003, back=.1125):
    """His left arm of a frame: straight from the hinge to where it meets the head, along it to the root of the ear, over it and down in the groove behind it. low: middle of the arm over bare skin, half: half its thickness."""
    f, h, lift = face(), np.array(hinge, np.float64), lambda y: over_hair(y, low, half)
    zat = lambda y: h[2] + (z - h[2]) * np.clip((y - h[1]) / (.055 - h[1]), 0, 1)
    ys = np.arange(-.110, .040, .005)
    xs = np.array([f.side(y, zat(y)) + lift(y) for y in ys])
    k = (xs - h[0]) / (ys - h[1])
    i = int(np.argmax(k))
    yc, sl = ys[i], k[i]
    pts = [(h[0] + sl * (y - h[1]), y, zat(y)) for y in np.linspace(h[1], yc, 6)]
    pts += [(f.side(y, zat(y)) + lift(y), y, zat(y)) for y in np.arange(yc + .02, .050, .02)]
    e = z - 1.4460
    ear = [(.056, 1.4460), (.074, 1.4455), (.090, 1.4410), (.1025, 1.4310), (.1095, 1.4170), (back, 1.4010), (back - .0005, max(drop, 1.386)), (back - .0035, drop)]
    pts += [(f.side(y, q + e) + lift(y), y, q + e) for y, q in ear if q >= drop - .0001]
    return np.array(pts), float(yc)


def round_head(z, lift, a0, a1=180., n=16, y0=.035, ear=False):
    """Points on his left side of the head, `lift` over the skin. a: degrees from the front, z(a): height. ear: over the ear, else between ear and head."""
    o, r = [], np.linspace(.03, .36, 700)
    for a in np.radians(np.linspace(a0, a1, n)):
        q = np.stack([math.sin(a) * r, y0 - math.cos(a) * r, np.full(700, float(z(np.degrees(a))))], 1).astype(F)
        d = face().sdf(q)
        i = int(np.argmax(d < 0))                                                                   # from inside the head outwards
        o.append(q[np.where(d < lift)[0][-1] if ear else i + int(np.argmax(d[i:] > lift))])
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
        p, av.touch_y = arm_path(h, b + .0010, z, drop, b)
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
        av.lines.update({s: p * k} if s else {1: p, -1: p * A(-1, 1, 1)})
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
    av.LENS = Specs.THICK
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
    n = grad(f.sdf, c[None], .009)[0]
    B = np.stack([n, unit(np.cross(A(0, 0, 1), n)), np.cross(n, unit(np.cross(A(0, 0, 1), n)))], 1)
    c = c - n * F(f.dist(Ball(c, r, B, both=False).mesh()[0]).min() + .0006)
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


def inset(out, d):
    """An outline moved inwards by d."""
    out = np.asarray(out, np.float64)
    t = np.roll(out, -1, 0) - np.roll(out, 1, 0)
    n = np.stack([t[:, 1], -t[:, 0]], 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    if (n * (out - out.mean(0))).sum() < 0:
        n = -n
    return out - n * d


def local(G, rows):
    """Points of a lens frame (x outwards, z up, y back)."""
    return np.array([G.at(*r) for r in rows], F)


def tin(ch=None, seed=0, flakes=.5, paint_="#D8D2C6"):
    """Strip cut from a tin can: dull bright metal with the rest of the can's paint on it (channel ch), rust along the cut."""
    def f(c):
        m = bare_metal(c, None, seed, .55, 1.05, .30, STEEL_M)
        if ch is None:
            return m
        k = step(.62 - .4 * flakes, .70 - .4 * flakes, fbm(c.P, 60, 3, seed + 9) + .10 * vnoise(c.P, 300, seed + 2)) * step(.9, .4, np.clip(c.edge, 0, 1))
        M = np.zeros((len(k), 3), F)
        M[:, ch] = k
        v = .92 + .12 * vnoise(c.P, 120, seed + 4)
        return dict(col=mix(m["col"], hexc(paint_) * v[:, None], k), rough=m["rough"] * (1 - k) + .5 * k, metal=m["metal"] * (1 - k), M=M)
    return f


def rag(seed=0, tone="#CFC6B4", ch=None):
    """A strip of cloth wound round something."""
    def of(o, pitch=.0100):
        def f(c):
            s, a = o.st(c.P)
            g = (s / pitch + a / TAU * .5 + .10 * np.sin(a * 2 + seed)) % 1
            col = hexc(tone) * (.86 + .10 * np.sin(s * 4300) * np.sin(a * 26) + .14 * fbm(c.P, 60, 2, seed))[:, None]
            col = mix(col, hexc("#6E6353"), np.clip(bell(g, .02, .07) + bell(g, 1.02, .07), 0, 1) * .75)
            col = mix(col, hexc("#7A6A50"), step(.52, .78, fbm(c.P, 40, 3, seed + 4)) * .55)
            if ch is None:
                return dict(col=col, rough=.92)
            M = np.zeros(3, F)
            M[ch] = 1
            return dict(col=col, rough=.92, M=M)
        return f
    return of


def rag_h(o, seed=0, pitch=.0100):
    def f(P):
        s, a = o.st(P)
        g = (s / pitch + a / TAU * .5 + .10 * np.sin(a * 2 + seed)) % 1
        return F(.0016) * g ** 1.5 + F(.0008) * vnoise(P, 260, seed)
    return f


def rivet(av, name, c, n, r=.0034, paint=None, go="front", both=True):
    n = unit(n)
    u = unit(np.cross(A(.1, .2, 1), n))
    av.put(name, Ball(c, (r, r, r * .62), np.stack([u, np.cross(n, u), n], 1), both=both, fine=1), paint or (lambda c_: bare_metal(c_, None, 6, .3, 1., .30, STEEL_M)), go=go)


def glasses_issue():
    """The thick frame the prison hands out: riveted, one rim mended with wire staples, a band tied to the arms behind the head. A: frame. B: band."""
    av = Specs("Glasses_Issue", "Hapishane Gözlüğü", ("#7E8478", "#8E4F38"))
    av.LENS = Specs.THICK
    G = Glass((.0920, -.1900, 1.4100), (-4, 0, 9))
    out = closed([(.0465, .0215), (.0330, .0285), (.0050, .0305), (-.0270, .0285), (-.0425, .0175), (-.0435, -.0030), (-.0345, -.0230), (-.0150, -.0345), (.0120, -.0355), (.0360, -.0265), (.0485, -.0060)], 34)
    P, N = G.loop(out)
    a = .0060 + .0018 * step(-.002, .024, out[:, 1])
    pl = old_plastic(0, 5)
    av.put("rim", Tube(P, a, .0060, up=N, closed=True, soft=.5, n=8), pl)
    q, n = G.loop(inset(out, .0066))
    av.put("glass", Tube(q[::2], .0014, .0012, up=n[::2], closed=True, n=3), GLASS_EDGE)
    H = (.1590, -.1690, 1.4290)
    av.put("lug", Tube(curve([G.at(.0470, .0195), (.1515, -.1790, 1.4290), H], 2), .0082, .0054, soft=.5, n=8), pl)
    for i, (x, z) in enumerate(((.0480, .0225), (.0530, .0170))):
        rivet(av, "rivet%d" % i, G.at(x, z, -.0058), G.dir(0, 0, -1), .0027)
    y = bridge_y(1.4430, .0058)
    av.put("bridge", Tube(curve(mirrored([G.at(-.0420, .0140), (.0310, y - .0035, 1.4370), (.0130, y, 1.4440), (0, y, 1.4452)]), 2), .0060, .0058, both=False, soft=.55, n=8), pl, go="bridge")
    ar = arms(av, G, H, .0066, lambda o: pl, b=.0033, soft=.55, n=8, z=1.4510, drop=1.384, size=lambda y: 1.15 if y < -.12 else .92 if y < .05 else 1.02, every=.024)[0][0]
    # the break: a dark line across the rim, two staples of wire over it
    k = int(np.argmin(np.hypot(out[:, 0] + .030, out[:, 1] + .028)))
    t = unit(np.append(out[(k + 1) % len(out)] - out[k - 1], 0))[:2]
    m = np.array([-t[1], t[0]])
    for j, d in enumerate((-.0030, .0030)):
        c = out[k] + m * d + t * .0012 * (j - .5)
        s = Tube(curve(local(G, [(*(c + t * e), y_) for e, y_ in ((-.0068, -.0050), (-.0062, -.0074), (.0062, -.0074), (.0068, -.0050))]), 2), .0013, n=4, both=False)
        av.put("staple%d" % j, s, lambda c_: bare_metal(c_, None, 8, .55, 1., .3, STEEL_M))
    o = Flat(G, [([out[k] - m * .0070, out[k] - m * .002 + t * .0012, out[k] + m * .0025 - t * .0010, out[k] + m * .0072], [.0007, .0010, .0008, .0007])], y=-.0061, th=.0002, side=1)
    av.put("break", o, plain(hexc("#241E18"), None, .9))
    # the band
    b = rubber(6)
    for s in (1, -1):
        k3 = A(s, 1, 1)
        e = ar[ar[:, 2] < 1.4115]
        o = Tube(e * k3, .0092, .0064, both=False, n=7, ends=.5)
        av.put("wrap%+d" % s, o, coil_rubber(o, 1, s + 3), go="arm", detail=coil_h(o, .0042, .0010))
        tail = np.array([ar[-1] + (.002, .002, .004), ar[-1] + (.005, .007, -.010), ar[-1] + (.002, .010, -.026 - .006 * s)])
        av.put("tail%+d" % s, Tube(curve(tail * k3, 2), .0036, .0020, both=False, soft=.8, n=6), b, go="skin")
    tip = ar[-1]
    a0 = math.degrees(math.atan2(tip[0], .035 - tip[1]))
    h = round_head(lambda d: 1.3900 - .0060 * step(a0, 180, d), HAIR + .0024 - .0036, a0 + 6, 180., 9)
    line = curve(mirrored(np.concatenate([[tip + (0, .001, .004)], h])), 2)
    av.put("band", Tube(line, .0044, .0036, up=on_skin(line), both=False, soft=.8, n=6), b, go="skin")
    av.put("shine", shine(G, inside(inset(out, .0068))), SHINE)
    return av


def coil_rubber(o, ch, seed):
    def f(c):
        s, a = o.st(c.P)
        r = rubber(seed, ch)(c)
        g = np.abs(((s / .0042 + a / TAU * .6) % 1) - .5) * 2
        return dict(r, col=mix(r["col"], hexc("#4A443C"), step(.62, .98, g) * .8))
    return f


def on_skin(line):
    """Up along the skin at every point of a line: for flat bands."""
    n = grad(face().sdf, np.asarray(line, F), .006)
    n = n / (norm(n)[:, None] + F(1e-9))
    u = A(0, 0, 1) - n * n[:, 2:3]
    return u / (norm(u)[:, None] + F(1e-9))


def crack_net(c, out, n=7, seed=3):
    """Cracks from one blow at c: long ones to the rim, forks, a few cross pieces near the middle. Strips for Flat, and the long ones."""
    rnd = np.random.default_rng(seed)
    sd = inside(inset(out, .0030))

    def go(p0, d, k=.0016, w=(.0012, .0010, .0009, .0007, .0006)):
        t = np.linspace(.002, .11, 220)
        p = p0 + d * t[:, None]
        L = t[np.where(sd(np.stack([p[:, 0], 0 * t, p[:, 1]], 1).astype(F)) < 0)[0][-1]]
        side = np.cumsum(rnd.uniform(-1, 1, 5)) * k
        side[0] = 0
        return p0 + d * (np.array([.0, .25, .5, .76, 1.]) * L)[:, None] + np.array([-d[1], d[0]]) * side[:, None], np.array(w)
    c = np.array(c)
    a = TAU * (np.arange(n) + rnd.uniform(-.34, .34, n)) / n + .4
    st = [go(c, np.array([math.cos(f), math.sin(f)])) for f in a]
    ray = [q[0] for q in st]
    for i in rnd.permutation(n)[:4]:                                                                # forks
        r, f = ray[i], a[i] + rnd.choice((-1, 1)) * rnd.uniform(.45, .75)
        st.append(go(r[2] if rnd.random() < .5 else r[1], np.array([math.cos(f), math.sin(f)]), .0010, (.0008, .0007, .0006, .0005, .0004)))
    for i in range(n):
        for u, k in ((.20, .75), (.52, .30)):
            if rnd.random() < k:
                at = lambda r, v: np.array([np.interp(v * 4, np.arange(5), r[:, j]) for j in range(2)])
                p0, p1 = at(ray[i], u + rnd.uniform(-.07, .07)), at(ray[(i + 1) % n], u + rnd.uniform(-.09, .09))
                st.append((np.array([p0, (p0 + p1) / 2 + rnd.uniform(-.0012, .0012, 2), p1]), np.array([.0007, .0006, .0007])))
    return st, ray


def glasses_cracked():
    """An old gilt frame: one lens cracked with a splinter gone, a pad lost, the right arm is a piece of wire. A: gilding. B: wire."""
    av = Specs("Glasses_Cracked", "Çatlak Gözlük", ("#B8975A", "#8B8379"))
    G = Glass((.0920, -.1890, 1.4110), (-5, 0, 10), crook=-1.6)
    out = closed([(.0480, .0180), (.0290, .0290), (-.0070, .0305), (-.0330, .0260), (-.0425, .0090), (-.0385, -.0130), (-.0215, -.0335), (.0040, -.0405), (.0280, -.0335), (.0450, -.0120)], 32)
    P, N = G.loop(out)

    def gm(c):
        g = bare_metal(c, 0, 4, .20, 1., .26)
        w = bare_metal(c, None, 9, .75, .92, .40, STEEL_M)
        k = step(.50, .60, fbm(c.P, 46, 3, 13) + .10 * vnoise(c.P, 260, 5))[:, None]                 # the gilding has come off in patches
        return {q: g[q] * (1 - (k if g[q].ndim > 1 else k[:, 0])) + w[q] * (k if g[q].ndim > 1 else k[:, 0]) for q in g}
    H_ = lambda o: hung(o, G)
    av.put("rim", H_(Tube(P, .0030, .0034, up=N, closed=True, n=6)), gm)
    c0 = (.013, -.010)
    net, ray = crack_net(c0, out, 7, 11)
    i0 = 0                                                                                          # the splinter between two cracks is gone
    drop = lambda g: polygon(g[:, [0, 2]], [tuple(p) for p in np.concatenate([ray[i0][2:], ray[i0 + 1][2:][::-1]]).astype(F)])
    in_ = inset(out, .0036)
    q, n = G.loop(in_)
    gone = drop(np.stack([in_[:, 0], 0 * in_[:, 0], in_[:, 1]], 1).astype(F)) < .0035
    k = int(np.argmax(gone & ~np.roll(gone, 1)))
    m = int((~gone).sum())
    left = np.arange(k + gone.sum(), k + gone.sum() + m) % len(q)
    av.put("glassL", H_(Tube(q[left], .0014, .0012, up=n[left], both=False, n=3)), GLASS_EDGE)
    av.put("glassR", H_(Tube(q[::2] * A(-1, 1, 1), .0014, .0012, up=n[::2] * A(-1, 1, 1), closed=True, both=False, n=3)), GLASS_EDGE)
    net = [s for s in net if (drop(np.stack([s[0].mean(0)[:1], [0], s[0].mean(0)[1:]], 1).astype(F)) > -.0008).all()]
    av.put("cracks", Flat(G, net, y=-.0012, side=1), SHINE)
    brk = np.concatenate([ray[i0][:1:-1], ray[i0 + 1][2:]])
    av.put("edge", H_(Tube(np.array([G.at(*p) for p in brk]), .0015, .0014, up=G.dir(0, 0, -1), both=False, n=4)), GLASS_EDGE)
    av.put("bar", H_(Tube(curve(mirrored([G.at(-.0270, .0280), (.0290, -.1975, 1.4490), (0, -.1975, 1.4500)]), 3), .0027, .0024, both=False, n=5)), gm, go="bridge")
    y = bridge_y(1.4370, .0028)
    av.put("bridge", H_(Tube(curve(mirrored([G.at(-.0415, .0030), (.0290, -.1945, 1.4260), (.0130, y - .0005, 1.4360), (0, y, 1.4380)]), 2), .0026, both=False, n=5)), gm, go="bridge")
    pads(av, 1.4230, sides=1)
    av.put("stub", Tube(np.array([(-.0400, -.1900, 1.4290), (-.0285, -.1960, 1.4270), (-.0235, -.1925, 1.4225)]), .0014, both=False, n=4), lambda c: bare_metal(c, None, 3, .8, .9, .4, STEEL_M), go="bridge")
    H = (.1560, -.1740, 1.4285)
    av.put("lug", H_(Tube(curve([G.at(.0475, .0155), (.1480, -.1835, 1.4280), H], 2), .0046, .0034, soft=.5, n=8)), gm)
    p, _ = arms(av, G, H, .0028, lambda o: gm, sides=(1,), name="armL")[1]
    av.put("tip", Tube(p[p[:, 1] > .040], .0052, .0036, soft=.8, n=8, ends=.6, both=False), lambda c: dict(col=mix(hexc("#3A2E26"), hexc("#8A7C6C"), step(.55, .85, fbm(c.P, 40, 3, 2)) * .6), rough=.5), go="arm")
    p, _ = arms(av, G, H, .0024, lambda o: lambda c: bare_metal(c, 1, 23, .6), sides=(-1,), kink=.0034, name="armR")[-1]
    k = A(-1, 1, 1)
    h = G.turn((A(*H) * k)[None])[0]
    q = np.array([G.turn((G.at(.0500, .0150) * k)[None])[0], h + A(.0040, -.0070, 0), h + A(0, .0010, 0), p[1] * k])
    o = Tube(curve(q, 3), .0056, .0048, both=False, ends=.4, n=6)
    av.put("wind", o, coil(o, 1, 7, .0036, .6), detail=coil_h(o, .0036, .0011))
    e = np.array([q[1] + A(0, 0, .003), q[1] + A(-.003, -.004, .010), q[1] + A(-.009, -.003, .013)])
    av.put("wend", Tube(curve(e, 2), .0019, both=False, n=4), lambda c: bare_metal(c, 1, 25, .4))
    av.put("shine", shine(G, inside(in_), side=-1), SHINE)
    return av


def glasses_bottle():
    """The bottoms of two bottles in strips of a tin can, riveted; rag round the arms. A: glass. B: the can's paint."""
    av = Specs("Glasses_Bottle", "Şişe Dibi Gözlük", ("#93AF90", "#A34F3A"))
    G = Glass((.0925, -.1930, 1.4100), (-4, 0, 9))
    P, N = G.loop(round_(.0470, 28, .006, 1.1))
    R0, R1 = .0275, .0462
    ring_ = Tube(G.loop(round_((R0 + R1) / 2, 28))[0], (R1 - R0) / 2, .0056, up=G.loop(round_((R0 + R1) / 2, 28))[1], closed=True, n=7)
    rg = lambda P_: (lambda g: (np.hypot(g[:, 0], g[:, 2]), np.arctan2(g[:, 2], g[:, 0]), g[:, 1]))(G(P_))

    def glass(c):
        r, f, y = rg(c.P)
        t = np.clip((r - R0) / (R1 - R0), 0, 1)
        w = r + .0007 * np.sin(3 * f + 1) + .0005 * np.sin(7 * f)
        col = mix(hexc("#F1F7EA"), hexc("#A9BFA8"), step(0, .75, t))
        col = mix(col, hexc("#6F8B76"), step(.70, 1., t) * .8)
        col = mix(col, hexc("#FFFFFF"), step(.62, .95, np.sin(w * F(TAU / .0034))) * .45)            # rings in the glass
        col = mix(col, hexc("#5F7D68"), step(.70, .98, -np.sin(w * F(TAU / .0034))) * .35)
        sp = np.clip(bell(f, 2.25, .22) + .7 * bell(f, 1.85, .07) + .5 * bell(f, -.75, .16), 0, 1) * step(.05, .3, t) * step(1., .75, t)
        b = step(.90, .95, vnoise(c.P, 230, 4)) * .6                                                # bubbles
        w_ = np.clip(sp + b, 0, 1)
        M = np.zeros((len(r), 3), F)
        M[:, 0] = 1 - w_ * .9
        return dict(col=mix(col, hexc("#FFFFFF"), w_), rough=.08, M=M)

    def glass_h(P_):
        r, f, y = rg(P_)
        w = r + .0007 * np.sin(3 * f + 1) + .0005 * np.sin(7 * f)
        k = bell(r, R0 + .0052, .0016) * step(.1, .8, np.cos(f * 30))                                # the studs of the bottle's foot
        return F(.0006) * np.sin(w * F(TAU / .0034)) + F(.0010) * k
    av.put("glass", ring_, glass, detail=glass_h)
    can = tin(1, 5, .55)
    av.put("rim", Tube(P, .0016, .0086, up=N, closed=True, soft=.6, n=4), can)
    for i, f in enumerate((.35, 1.35, 2.5, 3.7, 4.6, 5.6)):                                          # lugs bent over the glass
        d, t = np.array([math.cos(f), math.sin(f)]), unit(G.R @ A(-math.sin(f), 0, math.cos(f)))
        pt = [(*(d * r), y) for r, y in ((.0476, -.0060), (.0478, -.0090), (.0450, -.0098), (.0385, -.0076))]
        av.put("tab%d" % i, Tube(local(G, pt), .0042, .0011, up=t, soft=.6, n=4), can)
    H = (.1570, -.1710, 1.4260)
    av.put("lug", Tube(curve([G.at(.0478, .0085, -.002), G.at(.0530, .0125, .004), (.1545, -.1770, 1.4255), H], 2), .0058, .0014, soft=.6, n=4), can)
    rivet(av, "rivetL", G.at(.0530, .0125, .0015), G.dir(.4, 0, -1), .0032)
    av.put("pin", Tube([A(*H) + A(.0010, .0012, z) for z in (-.0090, 0, .0090)], .0026, n=6), lambda c: bare_metal(c, None, 4, .5, .9, .34, STEEL_M))
    y = bridge_y(1.4420, .0014)
    br = Tube(curve(mirrored([G.at(-.0470, .0065, -.0020), (.0370, y - .0050, 1.4270), (.0200, y - .0015, 1.4380), (.0080, y, 1.4420), (0, y, 1.4424)]), 2), .0062, .0013, both=False, soft=.6, n=4)
    av.put("bridge", br, tin(1, 11, .35), go="bridge")
    j = int(np.argmin(np.abs(br.P[:, 0] - .0350)))
    rivet(av, "rivetB", br.P[j] + br.w[j] * F(.0012 * np.sign(-br.w[j][1])), br.w[j] * np.sign(-br.w[j][1]), .0030, go="bridge")
    p, _ = arms(av, G, H, .0048, lambda o: can, b=.0016, soft=.6, n=4, z=1.4480, drop=1.382, every=.024)[0]
    e = p[p[:, 1] > .043]
    o = Tube(e, .0066 * (1 + .10 * np.sin(np.arange(len(e)) * 2.2)), .0050, n=8, ends=.4)
    av.put("rag", o, rag(3)(o), go="arm", detail=rag_h(o, 3))
    return av


# ------------------------------------------------------------------------------------------------ goggles: cups on the face, a strap round the head
CUP = ((0, .0660), (30, .0645), (60, .0470), (90, .0405), (120, .0460), (150, .0590), (180, .0560), (210, .0520), (240, .0520), (270, .0520), (300, .0535), (330, .0600), (360, .0660))


def polar(rows, f):
    """Radius at angle f (degrees), smooth through rows [(degrees, radius)] that close at 360."""
    c = curve(np.array(rows[-3:-1] + rows + rows[1:3], F) + np.array([(-360, 0)] * 2 + [(0, 0)] * len(rows) + [(360, 0)] * 2, F), 8)
    return np.interp(np.asarray(f, np.float64) % 360, c[:, 0], c[:, 1])


def on_face(c, rows, n, lift, side=1):
    """A closed line on the face round c (x, z), n points from 0 degrees (outwards) over 90 (up)."""
    f, p = np.arange(n) * 360 / n, []
    r = polar(rows, f)
    for a, q in zip(np.radians(f), r):
        x, z = c[0] + q * math.cos(a), c[1] + q * math.sin(a)
        p.append((side * x, face().front(side * x, z) - lift, z))
    return face().lay(p, lift)


def loop_at(P):
    """A closed line as a function of 0..1."""
    m = len(P)

    def f(u):
        q = (np.asarray(u, np.float64) % 1) * m
        i = np.floor(q).astype(int)
        t = (q - i)[:, None]
        return P[i % m] * (1 - t) + P[(i + 1) % m] * t
    return f


def leather_p(ch, seed=0, tone=1., line=None, holes=()):
    """Leather with a tint: rubbed pale at folds and edges, cracks, grease. line(c) -> (distance from a seam, metres along it)."""
    def f(c):
        P = c.P
        col = GREY * F(tone) * (.76 + .34 * fbm(P, 34, 3, seed))[:, None]
        col = mix(col, GREY * .40, step(.84, .98, ridged(P, (70, 70, 70), seed + 3)) * step(.45, .65, fbm(P, 24, 2, seed + 5)) * .6)
        col = mix(col, hexc("#F3E8D6"), np.clip(np.clip(c.edge, 0, 1) * .5 + step(.60, .80, fbm(P, 28, 3, seed + 7)) * .28, 0, 1))
        col = mix(col, hexc("#4A3E30"), step(.75, .35, c.ao) * .5)
        M = np.zeros((len(P), 3), F)
        M[:, ch] = 1
        if line is not None:
            d, al = line(P)
            col = mix(col, GREY * .42, bell(d, 0, .0016) * .6)
            th = stitches(d, al, .0066, .0009)
            col = mix(col, hexc("#D8CBB0"), th * .9)
            M = M * (1 - th * .9)[:, None]
        for h, r in holes:
            q = step(r + .0006, r - .0006, norm(mx(P) - h))
            col, M = mix(col, hexc("#17130F"), q), M * (1 - q)[:, None]
        return dict(col=col, rough=.62, M=M)
    return f


def leather_h(seed=0, line=None, folds=None):
    def f(P):
        h = F(.0009) * fbm(P, 75, 3, seed) + F(.0004) * vnoise(P, 330, seed)
        if line is not None:
            d, al = line(P)
            h = h - F(.0007) * bell(d, 0, .0020) + F(.0008) * stitches(d, al, .0066, .0011)
        return h if folds is None else h + folds(P)
    return f


def webbing(o, ch, seed=0, a=.0125):
    """Woven strap: ribs along it, a seam at both edges, grease."""
    def f(c):
        s, u, w, _, _, _ = o.near(c.P)
        col = GREY * (.88 + .10 * np.sin(u * F(TAU / .0030)) * np.sin(s * F(TAU / .0046)) + .14 * fbm(c.P, 36, 3, seed))[:, None]
        col = mix(col, GREY * .55, (np.abs(u) > a * .86) * .35)
        th = stitches(np.abs(u) - a * .72, s, .0080, .0010)
        col = mix(col, hexc("#F1E9D8"), th * .8)
        col = mix(col, hexc("#5A4C3A"), step(.55, .80, fbm(c.P, 22, 3, seed + 4)) * .45)
        M = np.zeros((len(s), 3), F)
        M[:, ch] = 1 - th * .8
        return dict(col=col, rough=.88, M=M)
    return f


def strap_line(z, lift, a0, n=20, y0=.035):
    """Round the head, from his left front over the back to his right front. z(degrees from the front): height."""
    h = round_head(z, lift, a0, 180., n, y0)
    return np.concatenate([h, (h * (-1, 1, 1))[::-1][1:]])


def buckle(av, o, i, lx=.0100, pad=.0040, r=.0019, paint=None, prong=True, go="skin", name="buckle", lift=None):
    """A frame with a prong on a strap, at its point i."""
    P, t, u, w, a = o.P[i], o.t[i], o.u[i], o.w[i], o.a[i] + pad
    w = w * np.sign((w * (P - A(0, .035, P[2]))).sum())
    c = P + w * F(float(o.b[i]) + .0009 if lift is None else lift)
    q = [c + t * F(x) + u * F(z) for x, z in closed([(lx, a), (0, a), (-lx, a), (-lx, 0), (-lx, -a), (0, -a), (lx, -a), (lx, 0)], 12)]
    av.put(name, Tube(np.array(q), r, up=w, closed=True, both=False, n=5), paint, go=go)
    if prong:
        av.put(name + "p", Tube(np.array([c - t * F(lx) + w * F(.0006), c + w * F(.0016), c + t * F(lx) + w * F(.0008)]), r * .85, both=False, n=4), paint, go=go)


def goggles(av, G, ring_r, lens_r, cup, cup_p, cup_h, metal, lens_p, strap_a, strap_p, folds=None, welt=None, nu=20, nv=5, z=None, ring_=(.0050, .0075), ring_h=None):
    """Ring, lens, cup and strap of a pair of goggles. Returns (cup, strap)."""
    c2 = (G.c[0], G.c[2])
    skin = on_face(c2, cup, nu * 2, .0022)
    a = np.arange(nu * 2) / (nu * 2) * TAU
    front = np.array([G.at(ring_r * math.cos(f) * .97, ring_r * math.sin(f) * .97, .0045) for f in a])
    S, R = loop_at(skin), loop_at(front)
    mid = G.c + A(0, .035, 0)

    def f(u, v):
        p0, p1 = R(u), S(u)
        d = (p0 + p1) / 2 - mid
        d = d / np.linalg.norm(d, axis=1, keepdims=True)
        k = 4 * v * (1 - v) * .0050 + (folds(v) if folds else 0)
        return p0 * (1 - v)[:, None] + p1 * v[:, None] + d * k[:, None]
    o = Sheet(f, nu + 1, nv, .0011, out=mid)
    av.put("cup", o, cup_p(o), go=lambda V: step(.05, .95, o.at(V)[1]), detail=cup_h(o))
    P, N = G.loop(round_(ring_r, 30))
    av.put("ring", Tube(P, ring_[0], ring_[1], up=N, closed=True, soft=.45, n=8), metal, detail=ring_h)
    av.put("lens", Pane(G, round_(lens_r, 30), .0045, .0012, -.0030, one=True), lens_p)
    if welt:
        av.put("welt", Tube(skin[::2], welt[0], up=on_skin(skin[::2]), closed=True, n=5), welt[1], go="skin")
    e = skin[1]
    a0 = math.degrees(math.atan2(e[0], .035 - e[1]))
    way_ = curve(np.array([(a0, e[2]), (75, 1.4500), (95, 1.4645), (115, 1.4700), (150, 1.4680), (180, 1.4640)]), 8)      # over the ear in one sweep
    z = z or (lambda d: float(np.interp(d, way_[:, 0], way_[:, 1])))
    b = .0040                                                                                       # thick enough to lie over cropped hair
    line = strap_line(z, b + .0003, a0 + 1)
    st = Tube(line, strap_a, b, up=on_skin(line), both=False, soft=.7, n=8)
    av.put("strap", st, strap_p(st), go="skin")
    return o, st, skin


def glasses_welder():
    """Round black glasses for cutting torches: steel rings, leather at the sides with air holes, a leather strap. A: leather. B: strap."""
    av = Specs("Glasses_Welder", "Yuvarlak Kaynak Gözlüğü", ("#6B4A34", "#4C443C"))
    av.LENS, av.CUPS = dict(Specs.LENS, NoseSize=(.0100, -.0080, .0040), NoseWide=(.0090, 0, .0020)), ("EyeSize", "Cheeks")
    G = Glass((.0925, -.1965, 1.4080), (-4, 0, 11))
    ang = lambda P: (lambda g: np.arctan2(g[:, 2], g[:, 0]))(G(P))

    def line(o):
        def f(P):
            v = o.at(P)[1]
            d = np.where(np.abs(v - .16) < np.abs(v - .84), (v - .16), (v - .84)) * F(.040)
            return d, ang(P) * F(.055)
        return f
    eyelets = [G.at(.0560, dz, y) for dz, y in ((.0135, .036), (0, .043), (-.0135, .036))]
    steel = lambda c: bare_metal(c, None, 6, .50, .92, .32, STEEL_M)

    def steel_ring(c):
        m = steel(c)
        g = G(c.P)
        k = step(.2, .9, np.abs(np.sin(np.arctan2(g[:, 2], g[:, 0]) * 26))) * step(.0010, .0030, g[:, 1] + .0015)
        return dict(m, col=mix(m["col"], hexc("#2B2723"), (1 - k) * step(.0010, .0030, g[:, 1] + .0015) * .55))
    knurl = lambda P: (lambda g: F(.0008) * np.abs(np.sin(np.arctan2(g[:, 2], g[:, 0]) * 26)) * step(.0010, .0030, g[:, 1] + .0015))(G(P))

    def lens(c):
        g = G(c.P)
        q = g[:, 0] * .75 + g[:, 2] * .65
        t = np.clip(g[:, 2] / .038 * .5 + .5, 0, 1)
        col = mix(hexc("#0D0F12"), hexc("#3A444C"), t ** 2)
        gl = np.clip(bell(q, .0145, .0055) + .55 * bell(q, .0265, .0022), 0, 1) * step(-.030, -.004, g[:, 2])
        col = mix(col, hexc("#DCE8EE"), gl * .75)
        sp = step(.84, .90, vnoise(c.P, 170, 7))                                                    # spatter
        col = mix(col, hexc("#6A6054"), sp * .75)
        return dict(col=col, rough=(.07 + .6 * sp).astype(F))
    holes = []
    o, st, skin = goggles(av, G, .0440, .0415, CUP, lambda o: leather_p(0, 3, line=line(o), holes=holes), lambda o: leather_h(3, line(o), lambda P: F(.0013) * np.sin(ang(P) * 13) * step(.45, 1., o.at(P)[1])),
                          steel, lens, .0100, lambda s: leather_p(1, 8, .95, line=lambda P: (lambda q: (np.abs(q[1]) - F(.0072), q[0]))(s.near(P))), ring_h=knurl, welt=(.0030, leather_p(0, 11, .80)))
    f, r = face(), []
    for e in eyelets:                                                                               # on the cup's side
        k = int(np.argmin(np.linalg.norm(o.P - e, axis=1)))
        r.append((o.P[k] + o.N[k] * F(.0012), o.N[k]))
    u = np.linspace(0, 1, 60)
    side = [(o.f(np.array([a]), np.array([.50]))[0], a) for a in (.955, .015, .075)]
    for i, (p, a) in enumerate(side):
        e = 1e-3
        n = unit(np.cross(o.f(np.array([a + e]), np.array([.5]))[0] - o.f(np.array([a - e]), np.array([.5]))[0], o.f(np.array([a]), np.array([.5 + e]))[0] - o.f(np.array([a]), np.array([.5 - e]))[0]))
        n = n * np.sign((n * (p - (G.c + A(0, .035, 0)))).sum())
        u1 = unit(np.cross(n, A(0, 0, 1)))
        u2 = np.cross(n, u1)
        p = p + n * .0014
        holes.append((A(*p), .0036))
        q = np.array([p + (u1 * math.cos(t) + u2 * math.sin(t)) * .0043 for t in np.arange(8) / 8 * TAU])
        av.put("eyelet%d" % i, Tube(q, .0014, up=n, closed=True, n=4), steel, go=lambda V: np.full(len(V), .5, F))
    # leather over the nose
    zn = 1.4350
    pts = np.array([(x, f.front(x, zn) - .0030, zn + .0015 * (x < .02)) for x in (.0420, .0330, .0230, .0120, 0)])
    line_ = curve(mirrored(f.lay(pts, .0026)), 2)
    ns = Tube(line_, .0072 - .0014 * np.exp(-(line_[:, 0] / .012) ** 2), .0017, both=False, soft=.7, n=8)
    av.put("bridge", ns, leather_p(0, 5, .92, line=lambda P: (lambda q: (np.abs(q[1]) - F(.0042), q[0]))(ns.near(P))), go="bridge")
    j = 2
    rivet(av, "rivet", ns.P[j] + ns.w[j] * F(.0018 * np.sign(-ns.w[j][1])), ns.w[j] * np.sign(-ns.w[j][1]), .0030, steel, go="bridge")
    buckle(av, st, 4, paint=steel)
    return av


def glasses_goggles():
    """The welder's big goggles of G-161: brass rings with teeth, folded leather cups, green glass, a woven strap with a brass buckle. A: strap. B: glass."""
    av = Specs("Glasses_Goggles", "Kaynakçı Gözlüğü", (dye("#5A3A24"), "#2E5A3C"))
    av.LENS, av.CUPS = dict(Specs.LENS, NoseSize=(.0120, -.0080, .0040), NoseWide=(.0110, 0, .0020), EyeGap=(.0060, .0020, 0)), ("EyeSize", "Cheeks")
    G = Glass((.0945, -.2030, 1.4070), (-4, 0, 12))
    ang = lambda P: (lambda g: np.arctan2(g[:, 2], g[:, 0]))(G(P))
    WAVES = 3.5

    def brass(c):
        m = bare_metal(c, None, 5, .25, 1., .28, (hexc("#B88A42"), hexc("#5A3E1C"), hexc("#F2D592")))
        g = G(c.P)
        d = step(.9, .45, c.ao) * .5 + step(.55, .75, fbm(c.P, 45, 3, 6)) * .35                     # grown dark
        green = step(.70, .84, fbm(c.P, 60, 2, 12)) * step(.9, .5, c.ao)
        return dict(m, col=mix(mix(m["col"], hexc("#33261A"), d), hexc("#5E8A78"), green * .55))
    teeth = lambda P: (lambda g: F(.0011) * step(-.35, .35, np.sin(np.arctan2(g[:, 2], g[:, 0]) * 18)) * step(-.0005, .0010, g[:, 1]))(G(P))

    def lens(c):
        g = G(c.P)
        q = g[:, 0] * .75 + g[:, 2] * .65
        gl = np.clip(bell(q, .0160, .0062) + .6 * bell(q, .0295, .0026), 0, 1) * .80 * step(-.032, -.006, g[:, 2])
        col = mix(hexc("#7E7B76"), hexc("#ECE8E2"), step(-.045, .040, g[:, 2]))
        sp = step(.86, .92, vnoise(c.P, 150, 7)) * .7                                               # spatter
        M = np.zeros((len(q), 3), F)
        M[:, 1] = (1 - gl) * (1 - sp)
        return dict(col=mix(mix(col, hexc("#FFFFFF"), gl), hexc("#3A352E"), sp), rough=(.06 + .7 * sp).astype(F), M=M)

    def cup_p(o):
        def f(c):
            v = o.at(c.P)[1]
            w = np.cos(v * F(TAU * WAVES))
            col = T.leather(c, hexc("#50341F"), hexc("#9C7650"), 4)
            col = mix(col, hexc("#1E140D"), step(.15, -.85, w) * .75)
            col = mix(col, hexc("#C79F70"), step(.55, 1., w) * (.30 + .4 * step(.4, .7, fbm(c.P, 40, 2, 9))))
            return dict(col=col, rough=.6)
        return f
    cup = tuple((a, r * (1.02 if 40 < a < 140 else 1.0)) for a, r in CUP)
    o, st, skin = goggles(av, G, .0480, .0440, cup, cup_p, lambda o: lambda P: F(.0011) * np.cos(o.at(P)[1] * F(TAU * WAVES)) + F(.0006) * fbm(P, 90, 2, 3), brass, lens, .0130, lambda s: webbing(s, 0, 6, .0130),
                          folds=lambda v: .0016 * np.cos(v * TAU * WAVES), nv=9, nu=18, ring_=(.0056, .0085), ring_h=teeth, welt=(.0034, lambda c: dict(col=T.leather(c, hexc("#452C1B"), hexc("#8E6A48"), 9), rough=.62)))
    # what holds the two rings together: a brass link with a screw
    q = np.array([G.at(-.0500, .0120, -.001), (.0320, -.2050, 1.4260), (.0140, -.2030, 1.4310), (0, -.2025, 1.4320)])
    av.put("link", Tube(curve(mirrored(q), 2), .0048, .0022, both=False, soft=.7, n=8), brass, go="bridge")
    av.put("nut", Ball((0, -.2055, 1.4320), (.0062, .0040, .0062), both=False, fine=1), brass, go="bridge")
    # brass plate where the strap begins, and its buckle
    p = Tube(st.P[:3], .0165, .0056, up=st.u[:3], soft=.45, n=8, ends=.4)
    av.put("plate", p, brass, go="skin")
    buckle(av, st, 6, .0085, .0040, .0021, brass, name="buckle")
    return av


def glasses_halfstring():
    """Half glasses low on the nose, on a string that hangs round the neck: he looks over them. One hinge is wound with thread. A: frame. B: string."""
    av = Specs("Glasses_HalfString", "İpli Okuma Gözlüğü", ("#5F6656", "#B59A6A"), seat=(0, 1.4130))
    G = Glass((.0955, -.1990, 1.3790), (-9, 0, 9))
    pl = old_plastic(0, 3)
    out, H = half_moons(av, pl, G)
    q, n = G.loop(inset(out, .0040))
    av.put("glass", Tube(q[::2], .0013, .0011, up=n[::2], closed=True, n=3), GLASS_EDGE)
    av.put("shine", shine(G, inside(inset(out, .0040)), ((.0260, .0032), (.0165, .0014)), low=-.03), SHINE)
    p, _ = arms(av, G, H, .0040, lambda o: pl, b=.0029, n=6, size=lambda y: 1. if y < .05 else 1.2)[0]
    th = lambda seed: (lambda o: (lambda c: dict(coil(o, 1, seed, .0022, 0.)(c), metal=0., rough=.85)))
    o = Tube(curve(np.array([G.at(.0480, .0068), (.1500, -.1815, 1.3950), H]) * (-1, 1, 1), 2), .0062, .0054, both=False, n=6, ends=.5)
    av.put("thread", o, th(5)(o), detail=coil_h(o, .0022, .0007))
    return string(av, p[-1])


def string(av, tip):
    """The string from one arm to the other: hangs down behind the ears and over the nape, clear of collars."""
    r = .0027
    line = curve(mirrored([tip + (0, 0, .004), tip + (.0005, .009, -.014), (.1860, .1310, 1.3450), (.1500, .1660, 1.3010), (.0850, .1960, 1.2730), (0, .2060, 1.2630)]), 3)
    o = Tube(line, r, both=False, n=5)

    def hang(V, W, ix):
        k = step(1.345, 1.275, V[:, 2])[:, None] * F(.6)
        W = W * (1 - k)
        W[:, ix["Neck"]] += k[:, 0]
        return W

    def cord(c):
        s, a = o.st(c.P)
        g = np.abs(((s / .0062 + a / TAU) % 1) - .5) * 2
        col = GREY * (.98 - .34 * step(.70, .98, g))[:, None] * (.9 + .2 * vnoise(c.P, 170, 3))[:, None]
        return dict(col=mix(col, hexc("#6C5D48"), step(.55, .8, fbm(c.P, 30, 3, 5)) * .5), rough=.9, M=A(0, 1, 0))
    av.put("string", o, cord, go="skin", bone_mix=hang, detail=lambda P: (lambda q: F(.0008) * np.sqrt(np.clip(1 - (np.abs(((q[0] / .0062 + q[1] / TAU) % 1) - .5) * 2) ** 2, 0, 1)))(o.st(P)))
    for s in (1, -1):
        k = A(s, 1, 1)
        q = Tube(np.array([tip + (0, -.003, .012), tip + (0, -.0005, .003), tip + (0, .001, -.004)]) * k, .0052, both=False, n=6, ends=.5)
        av.put("knot%+d" % s, q, cord, go="arm")
    return av


PATCH = ((0, .0600), (30, .0590), (60, .0455), (90, .0395), (120, .0440), (150, .0530), (180, .0500), (210, .0470), (240, .0480), (270, .0500), (300, .0510), (330, .0555), (360, .0600))


class Patch(Specs):
    """The eye patch is stiff. Shapes of the face carry it: its edge (rim, a line) goes with the skin it lies on, its middle with the middle of the edge.
    Lids do not carry it, they only push it out where the skin rises under it. In no shape does the leather lie deeper in the skin than at rest."""
    rim, LIDS = None, ("Blink", "LidLow", "LidTop")

    def carry(self, V):
        f, out, L = face(), super().carry(V), np.asarray(self.rim, np.float64)
        c, m = L.mean(0), np.where(self.go == "dome")[0]
        turn, far = (lambda P: np.arctan2(P[:, 2] - c[2], P[:, 0] - c[0])), (lambda P: np.hypot(P[:, 0] - c[0], P[:, 2] - c[2]))
        aL, a = turn(L), turn(V[m])
        v = np.clip(far(V[m]) / np.interp(a, aL, far(L), period=TAU), 0, 1)[:, None]
        for n in self.CUPS:
            R = f.move(n, L).astype(np.float64)
            for _ in range(2):
                R = .25 * np.roll(R, 1, 0) + .5 * R + .25 * np.roll(R, -1, 0)
            out[n][m] = R.mean(0) * (1 - v) + np.stack([np.interp(a, aL, R[:, i], period=TAU) for i in range(3)], 1) * v
        for n in ("HeadWide", "EarSize"):
            out[n][m] = skin_shape(n, V[m])
        near = np.where(np.linalg.norm(V[:, None] - L[None], axis=2).min(1) < .030)[0]
        near = np.union1d(near, m)
        Q = V[near].astype(np.float64)
        N = grad(f.sdf, Q.astype(F), .006).astype(np.float64)
        N /= np.linalg.norm(N, axis=1)[:, None] + 1e-9
        keep = np.minimum(f.dist(Q), .0034)
        round_ = np.clip(1 - np.linalg.norm(Q[:, None] - Q[None], axis=2) / .016, 0, 1)              # what is pushed takes its neighbours along
        for n in self.CUPS + self.LIDS + ("HeadWide",):
            d = np.zeros_like(Q) if n in self.LIDS else out[n][near].astype(np.float64)
            push = np.zeros(len(Q))
            for w in (1., -1.)[:1 if n in AK.ONE_WAY else 2]:
                k = np.zeros(len(Q))
                for _ in range(3):
                    k += np.maximum(keep - f.dist(Q + d * w + N * k[:, None], **{n: w}), 0)
                push += w * (round_ * k).max(1)
            out.setdefault(n, np.zeros_like(V))[near] = d + N * push[:, None]
        return out


def glasses_eyepatch():
    """A leather patch over his right eye; its strap runs up between the brows, round the head and back over the right ear. A: leather."""
    av = Patch("Glasses_Eyepatch", "Göz Bandı", (dye("#2B2422", 1.0),))
    av.LENS, av.CUPS = {}, tuple(n for n in Face.SHAPES if n not in AK.ONE_WAY + ("HeadSize", "HeadWide", "EarSize", "MouthWide", "MouthCurve", "LipThick", "LidTop", "LidLow", "Fat", "Bulk", "Thin"))
    f, n = face(), 32
    skin = av.rim = on_face((.0915, 1.4105), PATCH, n, .0026, -1)
    S, E0 = loop_at(skin), A(-.0913, -.1145, 1.4105)
    ctr = A(-.0913, -.1790, 1.4105)

    def form(u, v):
        e, v = S(u), .004 + .996 * np.asarray(v, np.float64)
        q = ctr * (1 - v)[:, None] + e * v[:, None]
        rho = np.hypot(q[:, 0] - E0[0], q[:, 2] - E0[2])
        ball = E0[1] - np.sqrt(np.maximum(.0612 ** 2 - rho ** 2, 0))
        y = np.minimum(ctr[1] + (e[:, 1] - ctr[1]) * v ** 2.2, ball)
        q[:, 1] = e[:, 1] + (y - e[:, 1]) * (1 - v ** 7)
        near = np.array([[f.front(float(a) + .006 * math.cos(t) * k, float(b) + .006 * math.sin(t) * k) for t, k in [(0, 0)] + [(i * TAU / 6, 1) for i in range(6)]] for a, b in q[:, [0, 2]]])
        skin_y = near[:, 0] * v ** 14 + near.min(1) * (1 - v ** 14)                                   # clear of lids and the corner of the eye
        q[:, 1] = np.minimum(q[:, 1], skin_y - .0004 - .0056 * (1 - v ** 16))
        return q
    o = Sheet(form, n + 1, 9, .0012, both=False, out=E0 + A(0, .03, 0))
    P2 = np.concatenate([skin, skin[:1]])
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P2, axis=0), axis=1))])

    def rim_(P):
        """(how far inside the edge, metres along it)"""
        u, v, _ = o.at(P)
        a = np.arctan2(P[:, 2] - ctr[2], -(P[:, 0] - ctr[0]))
        return (1 - v) * F(.050), a * F(.050)
    line = lambda P: (lambda q: (q[0] - F(.0068), q[1]))(rim_(P))
    av.put("patch", o, leather_p(0, 3, 1.0, line=line), go="dome", detail=leather_h(3, line))
    av.put("welt", Tube(skin, .0031, up=on_skin(skin), closed=True, both=False, n=5), leather_p(0, 9, .86), go="dome")
    front_ = [(x, f.front(x, z) - .002, z) for x, z in ((-.0420, 1.4430), (-.0300, 1.4485), (-.0170, 1.4585), (0, 1.4725), (.0200, 1.4890), (.0420, 1.5040), (.0720, 1.5180), (.1050, 1.5290))]

    def at(a, z, s):
        return round_head(lambda _: z, .0036, a, a, 1)[0] * (s, 1, 1)
    side = [at(a, z, 1) for a, z in ((62, 1.5370), (80, 1.5400), (100, 1.5370), (125, 1.5270), (150, 1.5120))] + [at(180, 1.4960, 1)] + [at(a, z, -1) for a, z in ((150, 1.4820), (125, 1.4740), (104, 1.4690), (84, 1.4640), (68, 1.4565), (57, 1.4480))] + [skin[2] * (.985, 1, 1)]
    path = even(np.array([list(p) for p in front_] + [list(p) for p in side]), .020)
    hair = np.maximum(step(-.045, -.012, path[:, 1]), np.where(path[:, 0] > 0, step(.045, .080, path[:, 0]), 0))
    path = f.lay(path, .0036 + (HAIR + .0024 - .0033 - .0036) * hair)
    st = Tube(path, .0058, .0033, up=on_skin(path), both=False, soft=.7, n=8)
    av.put("strap", st, leather_p(0, 12, .92, line=lambda P: (lambda q: (np.abs(q[1]) - F(.0036), q[0]))(st.near(P))), go="skin")
    i = int(np.argmax(path[:, 1]))                                                                  # tied at the back
    K0 = path[i] + st.w[i] * np.sign(st.w[i][1]) * F(.0052)
    lp = leather_p(0, 15, .90)
    av.put("knot", Ball(K0, (.0095, .0058, .0080), both=False, fine=1), lp, go="skin")
    for s in (1, -1):
        t = np.array([K0 + A(s * .004, .002, -.002), K0 + A(s * .013, .004, -.014), K0 + A(s * .017, .003 - .001 * s, -.033 - .006 * s)])
        t = f.lay(curve(t, 2), .0084)
        av.put("tail%+d" % s, Tube(t, .0042, .0013, up=np.cross(np.gradient(t, axis=0), A(0, 1, 0)), both=False, soft=.7, n=4), lp, go="skin")
    return av


# ================================================================================================ small things
class Pinned(Worn):
    """Something small fixed at one spot of the skin: it goes along whole. at: points round the spot (new look)."""
    MOVE = ("HeadSize", "HeadWide", "EarSize", "EarOut", "Jaw", "Cheeks", "Fat", "Bulk", "Thin")

    def __init__(self, *a, at, move=None, **k):
        super().__init__(*a, **k)
        self.at, self.move = np.atleast_2d(np.asarray(at, F)), move or self.MOVE

    def carry(self, V):
        out, m = {}, self.at.mean(0)
        for n in self.move:
            d = skin_shape(n, self.at).mean(0)
            out[n] = np.tile(d, (len(V), 1)).astype(F)
            if n == "HeadSize":
                out[n] = out[n] + (V - m) * F(.12)
        return out

    def check(self, V, out):
        f, r = face(), []
        for sh in [{}] + [{n: w} for n in out for w in ((1., -1.) if n not in AK.ONE_WAY else (1.,))]:
            Q = V + sum((out[n] * F(w) for n, w in sh.items()), np.zeros_like(V))
            d = f.dist(Q, **sh)
            r.append("%s %.1f" % (" ".join("%s%+d" % (n, w) for n, w in sh.items()) or "rest", -min(d.min(), 0) * 1000))
        print("[G167] %s, mm in the skin: %s" % (self.short, ", ".join(r)), flush=True)


def extra_nutring():
    """A hex nut on a bent bit of wire through the left ear lobe. A: nut. B: wire."""
    lobe = lobe_point()
    av = Pinned("Extra_NutRing", "Somun Küpe", ("#A7A39A", "#8A5A36"), at=lobe[None], tex=512)
    r, w = .0135, .0019
    C = lobe + A(0, 0, -r + .0035)
    X_ = unit(A(.985, .17, 0))                                                                       # through the lobe
    p = [C + X_ * F(math.sin(t) * r) + A(0, 0, 1) * F(math.cos(t) * r) for t in np.radians(np.linspace(-38, 332, 22))]
    p += [p[-1] + X_ * F(.0030) + A(0, .0022, .0032), p[-1] + X_ * F(.0052) + A(0, .0010, .0070)]     # its end is bent up
    loop_ = Tube(np.array(p), w, both=False, n=6)
    av.put("wire", loop_, lambda c: bare_metal(c, 1, 5, .30, 1., .30), go="skin")
    R, r0, h = .0182, .0083, .0060
    N0 = C + A(0, 0, -r - (r0 - w))
    B = np.stack([X_, unit(np.cross(A(0, 0, 1), X_)), A(0, 0, 1)], 1) @ rotm(17, 0, 0)

    def nut(P):
        q = (P - N0) @ B
        y, z, x = q[:, 1], q[:, 2], q[:, 0]
        rr = np.hypot(y, z)
        hexa = np.maximum.reduce([np.abs(y * math.cos(a) + z * math.sin(a)) for a in np.radians((0, 60, 120))]) - F(R * math.cos(math.pi / 6))
        d = np.maximum(hexa, np.abs(x) - F(h))
        d = np.maximum(d, (rr + np.abs(x) * .55 - (R + h * .55 - .0021)) * .87)                       # rounded corners as nuts have them
        return smax(d, r0 + F(.0003) * np.sin(x * F(TAU / .0019)) - rr, .0010)

    def nut_p(c):
        m = bare_metal(c, 0, 9, .55, 1., .30, PALE_M)
        q = (c.P - N0) @ B
        rr = np.hypot(q[:, 1], q[:, 2])
        d = step(r0 + .0022, r0 - .0002, rr) * .55 + bell(rr, r0 + .0012, .0006) * .3
        th = step(.2, .9, np.sin(q[:, 0] * F(TAU / .0019))) * step(r0 + .0008, r0, rr)
        return dict(m, col=mix(m["col"], hexc("#2C241C"), np.clip(d + th * .3, 0, 1)))
    av.lump("nut", [(nut, nut_p)], (tuple(N0 - .024), tuple(N0 + .024)), 260, .0012, go="skin", uv=1.2, smooth=0)
    return av


def lobe_point():
    """The middle of his left ear lobe."""
    f = face()
    z0 = min(z for z in np.arange(1.325, 1.400, .001) for y in (.088,) if f.side(y, z) and ear_x(y, z) - f.side(y, z) > .006)
    ys = [y for y in np.arange(.066, .112, .002) if ear_x(y, z0 + .006) - f.side(y, z0 + .006) > .006]
    y = float(np.mean(ys))
    x = ear_x(y, z0 + .008)
    return A(x - .004, y, z0 + .008)


def ear_x(y, z):
    h = face().tree().ray_cast(Vector((.6, y, z)), Vector((-1, 0, 0)))[0]
    return h.x if h else 0.


def extra_eardefenders():
    """Ear defenders of the mine: padded cups on the ears, a steel band behind the head, so any hat fits over it. A: cups. B: pads and wrapping."""
    av = Defenders("Extra_EarDefenders", "Madenci Kulaklığı", ("#B0803C", "#4B443E"))
    C, B = CUPS_C, CUPS_B
    at = lambda x, y, z: C + B @ A(x, y, z)                                                           # x out of the head, y back, z up
    a = np.arange(26) / 26 * TAU
    ov = lambda ry, rz: [(ry * np.sign(math.cos(t)) * abs(math.cos(t)) ** .86, rz * np.sign(math.sin(t)) * abs(math.sin(t)) ** .86) for t in a]
    pad = np.array([at(0, y, z) for y, z in ov(.0480, .0620)])
    out = np.array([B @ A(0, y, z) for y, z in ov(1, 1)])
    cushion = Tube(pad, .0125, .0135, up=out, closed=True, n=8)

    def pad_p(c):
        o = leather_p(1, 5, .95)(c)
        s, f = cushion.st(c.P)
        g = np.abs(((s / .0150) % 1) - .5) * 2
        return dict(o, col=mix(o["col"], GREY * .42, step(.80, .99, g) * .5))
    av.put("cushion", cushion, pad_p, go="cup", detail=lambda P: (lambda q: F(.0010) * np.cos(q[0] * F(TAU / .0150)) + F(.0007) * fbm(P, 80, 2, 4))(cushion.st(P)))

    def shell(u, v):
        t = u * TAU
        k = np.cos(np.clip(v, 0, 1) * math.pi / 2) ** .62
        ry, rz = .0515 * k + .0005, .0655 * k + .0005
        return np.stack([at(.0100 + .0370 * np.sin(v_ * math.pi / 2) ** .80, a_ * math.cos(tt), b_ * math.sin(tt)) for v_, a_, b_, tt in zip(np.clip(v, 1e-6, 1), ry, rz, t)])
    sh = Sheet(shell, 25, 7, .0010, out=C - B @ A(.02, 0, 0))
    lc = lambda P: (mx(P) - C) @ B

    def shell_p(c):
        q = lc(c.P)
        rr = np.hypot(q[:, 1] / .0515, q[:, 2] / .0655)
        col = GREY * (.98 + .10 * fbm(c.P, 34, 3, 3))[:, None]
        chip = step(.60, .66, fbm(c.P, 52, 3, 17) + .22 * bell(rr, .97, .07) + .12 * bell(rr, .50, .03))
        scr = step(.86, .94, vnoise(c.P @ rotm(20, 35, 15), (260, 26, 40), 3)) * step(.45, .6, fbm(c.P, 20, 2, 8))
        col = mix(col, hexc("#FFFFFF"), scr * .35)
        m = bare_metal(c, None, 11, .85, .85, .45, STEEL_M)
        col = mix(col, m["col"], chip)
        col = mix(col, hexc("#3B3025"), step(.55, .8, fbm(c.P, 24, 3, 21)) * .35 + bell(rr, .50, .012) * .45 + bell(rr, .925, .012) * .5)
        M = np.zeros((len(rr), 3), F)
        M[:, 0] = 1 - chip
        return dict(col=col, rough=(.45 + .25 * chip).astype(F), metal=.6 * chip, M=M)

    def shell_h(P):
        q = lc(P)
        rr = np.hypot(q[:, 1] / .0515, q[:, 2] / .0655)
        dent = -F(.0022) * np.exp(-(((q[:, 1] - .018) / .012) ** 2 + ((q[:, 2] - .020) / .016) ** 2))
        return F(.0016) * step(.52, .47, rr) - F(.0009) * bell(rr, .925, .012) + dent
    av.put("shell", sh, shell_p, go="cup", detail=shell_h)
    steel = lambda c: bare_metal(c, None, 6, .55, .95, .32, STEEL_M)
    # the fork that holds the cup, and the band behind the head
    y0 = [at(.0400, -.0220, .0), at(.0475, -.0050, .0), at(.0480, .0100, .0), at(.0330, .0500, -.0020), at(.0150, .0640, -.0050)]
    f = face()
    path = [y0[3], y0[4]]
    d0 = math.degrees(math.atan2(path[-1][0], .035 - path[-1][1]))
    back = round_head(lambda d: float(np.interp(d, [d0, 180], [path[-1][2], 1.4080])), .0100, max(d0 + 9, 128), 180., 8)
    line = curve(mirrored(np.concatenate([[y0[2], y0[3], y0[4]], back])), 2)
    n = np.stack([line[:, 0], line[:, 1] - .035, 0 * line[:, 0]], 1)
    band = Tube(line, .0085, .0013, both=False, soft=.6, n=8)
    av.put("band", band, steel, go="band")
    mid = line[np.abs(line[:, 0]) < .092]
    wr = Tube(mid, .0125, .0050, both=False, soft=.8, n=8, ends=.6)
    av.put("wrap", wr, rag(5, "#C9C1B0", 1)(wr, .0125), go="band", detail=rag_h(wr, 5, .0125))
    av.put("fork", Tube(curve(np.array(y0[:3]), 3), .0075, .0015, up=B[:, 2], soft=.6, n=8), steel, go="cup")
    for i, (y, z) in enumerate(((-.0160, 0), (.0080, 0))):
        x = .0470 if i else .0432
        rivet(av, "rivet%d" % i, at(x + .0022, y, z), B[:, 0] + B[:, 1] * F(-.25 + .25 * i), .0042, steel, go="cup")
    return av


CUPS_C = A(.2120, .0930, 1.3930)
CUPS_B = np.stack([unit(A(.965, .26, .03)), unit(np.cross(A(0, 0, 1), unit(A(.965, .26, .03)))), np.cross(unit(A(.965, .26, .03)), unit(np.cross(A(0, 0, 1), unit(A(.965, .26, .03)))))], 1)


class Defenders(Worn):
    """The cups go whole with the side of the head and grow with the ears; the band lies behind the head."""
    def carry(self, V):
        k = A(-1, 1, 1)
        out, s = {}, V[:, 0] >= 0
        cup = np.isin(self.go, ("cup",))
        for n in ("HeadSize", "HeadWide", "EarSize", "EarOut"):
            c = (skin_shape(n, CUPS_C + CUPS_B @ A(-.008, y, z)) if False else skin_shape(n, (CUPS_C + CUPS_B @ A(-.010, y, z))[None])[0] for y in (-.040, .040) for z in (-.045, .045))
            d = np.mean(list(c), 0) if n in ("HeadSize", "HeadWide") else np.zeros(3)
            D = np.where(s[:, None], d, d * k).astype(F)
            q = V * np.where(s[:, None], A(1, 1, 1), k) - CUPS_C
            if n == "HeadSize":
                g = q * F(.12)
            elif n == "EarSize":
                g = ((q @ CUPS_B) * A(.45, .34, .34)) @ CUPS_B.T
            elif n == "EarOut":
                g = (np.clip((q @ CUPS_B)[:, 0:1], 0, None) * F(.55)) @ CUPS_B[:, :1].T
            else:
                g = 0 * q
            D = D + g * np.where(s[:, None], A(1, 1, 1), k)
            band = skin_shape(n, V) if n in ("HeadSize", "HeadWide") else 0 * V
            t = np.clip((V[:, 1] - .120) / .050, 0, 1)[:, None]
            out[n] = np.where(cup[:, None], D, D * (1 - t) + band * t).astype(F)
        return out

    def check(self, V, out):
        f = face()
        ear = f.V[(f.V[:, 0] > .150) & (np.abs(f.V[:, 1] - .09) < .06) & (np.abs(f.V[:, 2] - 1.392) < .062)]
        ix = np.where((f.V[:, 0] > .150) & (np.abs(f.V[:, 1] - .09) < .06) & (np.abs(f.V[:, 2] - 1.392) < .062))[0]
        for sh in [{}] + [{n: w} for n in out for w in (1., -1.)] + [dict(EarSize=1., EarOut=1.), dict(EarSize=1., HeadWide=-1.)]:
            E = ear + sum((f.S[n][ix] * F(w) for n, w in sh.items()), np.zeros_like(ear))
            m = (skin_shape("HeadSize", CUPS_C[None])[0] * F(sh.get("HeadSize", 0)) + np.mean([skin_shape("HeadWide", (CUPS_C + CUPS_B @ A(-.010, y, z))[None])[0] for y in (-.04, .04) for z in (-.045, .045)], 0) * F(sh.get("HeadWide", 0)))
            g = 1 + A(.12, .12, .12) * F(sh.get("HeadSize", 0)) + A(.45, .34, .34) * F(sh.get("EarSize", 0))
            q = ((E - CUPS_C - m) @ CUPS_B) / g
            off = q[:, 0] > .002
            rr = np.hypot(q[:, 1] / .0480, q[:, 2] / .0620)
            lim = .0100 + .0370 * (1 + .55 * sh.get("EarOut", 0)) * np.sqrt(np.clip(1 - np.clip(rr, 0, 1) ** 3, 0, 1))
            Q = V + sum((out[n] * F(w) for n, w in sh.items()), np.zeros_like(V))
            d = f.dist(Q, **sh)
            print("[G167] %s %s: ear up to %.2f of the cup's opening, %.1f mm through its wall; %.1f mm in the skin" % (self.short, sh or "rest", rr[off].max() if off.any() else 0, max((q[:, 0] - lim)[off].max() if off.any() else 0, 0) * 1000, -min(d.min(), 0) * 1000), flush=True)


def extra_neckrag():
    """A strip torn from old striped prison cloth, rolled and knotted round the neck, over any collar. A: cloth. B: stripes. (Built on G-161's base like all tops; avatar_look_g167 takes it to the new neck.)"""
    av = Gear("Extra_NeckRag", "Boyun Bezi", ("#B4AE9F", "#56616C"), follow=("OverCoat",))
    C0 = A(0, .084, 1.167)
    ROLL = lambda a, t, P: t * 1.5 + a * 2.5 + 1.1 * vnoise(P, 11, 5)                                 # where the strip's edge winds round the roll

    def ring(P):
        q = P - C0
        a = np.arctan2(q[:, 0], -q[:, 1])
        r = np.hypot(q[:, 0], q[:, 1])
        fr = .5 + .5 * np.cos(a)
        zz = q[:, 2] + .032 * fr ** 2 - .010 * (1 - fr)
        x = r - (.137 + .015 * fr)
        x, z = x * .90 + zz * .44, zz * .90 - x * .44                                                 # lies on the shoulders
        t = np.arctan2(z, x)
        w = 1 + .10 * np.sin(a * 3 + 1) + .07 * np.sin(a * 7 + 2)
        d = np.hypot(x / 1.16, z / .92) - .0300 * w
        e = np.abs(np.sin(ROLL(a, t, P)))
        d = d + .0085 * np.exp(-(e / .20) ** 2) - .0030 * np.sin(t * 5 + a * 7 + 2 * vnoise(P, 16, 8)) - .0018 * np.sin(t * 11 - a * 9)
        return d, a, t, e

    KA = math.radians(20)
    KP = C0 + A(math.sin(KA) * .178, -math.cos(KA) * .178, -.032)
    KB = basis((math.sin(KA), -math.cos(KA), .15)) @ rotm(0, 24, 0)
    kq = lambda P: (P - KP) @ KB

    def body_d(P):
        return smax(ring(P)[0], -(lay(P) + F(.034)), .006)

    def knot(P):
        q = kq(P)
        d = smin(ell(q, (.004, 0, .002), (.031, .025, .024)), ell(q, (-.016, -.003, -.007), (.021, .020, .027)), .006)
        return d + .0040 * np.exp(-(np.sin(q[:, 0] * 75 + q[:, 2] * 105 + 1) / .28) ** 2) - .0016 * np.sin(q[:, 0] * 210 - q[:, 2] * 120)
    x0 = KP[0]
    pol = [[(x0 - .022, 1.128), (x0 + .012, 1.130), (x0 + .024, 1.060), (x0 + .018, 1.004), (x0 + .006, .981), (x0 - .010, .990), (x0 - .030, .972), (x0 - .044, .985), (x0 - .040, 1.050)],
           [(x0 - .002, 1.128), (x0 + .028, 1.126), (x0 + .058, 1.074), (x0 + .084, 1.036), (x0 + .066, 1.018), (x0 + .046, 1.012), (x0 + .026, 1.000), (x0 + .016, 1.040)]]
    axis = [((x0 - .004, 1.128), (x0 - .014, .975)), ((x0 + .012, 1.128), (x0 + .058, 1.012))]
    torn = lambda P: .0042 * vnoise(P, (150, 0, 150), 7) + .0030 * vnoise(P, (420, 0, 260), 9)
    pd = lambda P, i: polygon(P[:, [0, 2]], pol[i]) + torn(P) - .002

    def along(P, i):
        (ax, az), (bx, bz) = axis[i]
        d = np.array([bx - ax, bz - az])
        L = float(np.hypot(*d))
        d = d / L
        return ((P[:, 0] - ax) * d[0] + (P[:, 2] - az) * d[1]).astype(F), ((P[:, 0] - ax) * d[1] - (P[:, 2] - az) * d[0]).astype(F), L

    def ends(P):
        o = []
        for i in (0, 1):
            s, x, L = along(P, i)
            t = np.clip(s / L, 0, 1)
            sh = np.abs(lay(P) - .012 - .014 * i - .020 * (1 - t) - (.0055 * np.sin(x * 120 / (1 + t) + i * 2) + .0020 * np.sin(x * 260 + s * 40)) * step(0, .25, t)) - .0060
            o.append(np.where(P[:, 1] < .06, smax(sh, pd(P, i), .004), 9))
        return np.minimum(*o)

    def stripes(u):
        """Two dark bands and a thin one, worn."""
        k = (u / .046) % 1
        return np.maximum(step(.10, .13, k) * step(.42, .39, k), step(.60, .62, k) * step(.70, .68, k))

    def cloth(c, u, fray, extra=0.):
        col = weft(c, 4, .16, 1.04)[0]
        k = stripes(u + .0030 * (vnoise(c.P, 60, 3) - .5)) * (1 - .45 * step(.50, .74, fbm(c.P, 42, 3, 6)))
        k = k * (1 - fray * .85)
        col = mix(col, GREY * F(.98), k * .35)
        col = mix(col, hexc("#F3EEE2"), fray * .75)                                                  # threads along the torn edge
        col = mix(col, hexc("#6D5A41"), np.clip(step(.56, .80, fbm(c.P, 17, 3, 21)) * .42 + extra, 0, 1))
        col = mix(col, hexc("#4C4032"), step(.62, .25, c.ao) * .40)
        return tinted(col, (1 - k) * (1 - fray * .6), k * (1 - fray * .6), rough=.94)

    def ring_p(c):
        _, a, t, e = ring(c.P)
        s = np.sin(ROLL(a, t, c.P)) * np.cos(ROLL(a, t, c.P))
        fr = np.clip(step(.30, .17, e) * (s > 0) * (.45 + .75 * vnoise(c.P @ rotm(10, 0, 30), (420, 420, 60), 3)), 0, 1)
        o = cloth(c, a * .150 + t * .013, fr, step(.12, .02, e) * .35)
        # a patch sewn on with a few big stitches
        q = np.maximum(np.abs(a + 1.05) * .150 - .019, np.abs(t - .55) * .032 - .017)
        in_ = step(.0006, -.0006, q)
        p = weft(c, 9, .10, .98)[0]
        o = dict(o, col=mix(o["col"], mix(p, GREY * .80, .55), in_), M=np.where(in_[:, None] > .5, A(1, 0, 0) * F(.55), o["M"]))
        th = stitches(q + .0032, np.where(np.abs(np.abs(a + 1.05) * .150 - .019) < np.abs(np.abs(t - .55) * .032 - .017), t * .032, a * .150), .0105, .0013)
        return over(o, dict(col=hexc("#2F2A26"), rough=.9), np.maximum(th, bell(q, 0, .0010) * .5))

    def knot_p(c):
        q = kq(c.P)
        return cloth(c, q[:, 0] * .8 + q[:, 2] * .6 + .012, 0 * q[:, 0], step(.4, 1., np.exp(-(np.sin(q[:, 0] * 75 + q[:, 2] * 105 + 1) / .28) ** 2)) * .35)

    def ends_p(c):
        P = c.P
        i = (pd(P, 1) < pd(P, 0)).astype(int)
        d = np.minimum(pd(P, 0), pd(P, 1))
        s = np.where(i == 0, along(P, 0)[0], along(P, 1)[0])
        L = np.where(i == 0, along(P, 0)[2], along(P, 1)[2])
        fr = np.clip(step(-.0075, -.0015, d) * (.35 + .9 * vnoise(P, (300, 300, 300), 3)) + step(-.022, -.004, s - L) * step(.42, .60, vnoise(P, (420, 420, 40), 5)) * .9, 0, 1) * step(.012, .030, s)
        return cloth(c, s + .010, fr, step(.55, .95, s / L) * .18)
    det = lambda P: .0006 * cloth_weave(P, 1200) + .0012 * (fbm(P, 60, 2, 4) - .5)
    av.add(Part("ring", body_d, ((-.23, -.18, 1.05), (.23, .32, 1.26)), ring_p, 1500, det, None, .0044, uv=1.1, hide=False, smooth=3))
    T.many(av, "ends", [(knot, knot_p), (ends, ends_p)], ((-.05, -.24, .95), (.20, .0, 1.18)), 1000, None, .0034, detail=det, uv=1.1, hide=False, smooth=3)
    return av


class Stuck(Worn):
    """Lies on the skin and goes along with every shape that moves it."""
    def carry(self, V):
        return {n: face().move(n, V) for n in face().SHAPES}


def extra_plaster():
    """A cross of sticking plaster on his left cheekbone; its edges are pressed to the skin. (On the old base it sat on the crown, where any hair and hat hid it.)"""
    av = Stuck("Extra_Plaster", "Yara Bandı", tex=512)
    f, x0, z0 = face(), .1270, 1.3440
    c0 = A(x0, f.front(x0, z0), z0)
    n0 = unit(grad(f.sdf, c0[None], .012)[0])
    a0 = unit(np.cross(A(0, 0, 1), n0))
    B = np.stack([a0, n0, np.cross(n0, a0) * -1], 1)
    B[:, 2] = B[:, 2] * np.sign(B[2, 2])
    L, W = .0355, .0118
    R = [rotm(0, a, 0) for a in (24, -58)]
    width = lambda s: W * np.sqrt(np.clip(1 - np.clip((np.abs(s) - (L - W)) / W, 0, 1) ** 2, 0, 1))

    def skin_at(q):
        p = c0 + q @ B.T
        o = []
        for v in p:
            h = f.tree().ray_cast(Vector(v + n0 * .06), Vector(-n0))[0]
            o.append(h if h else v)
        return np.array([list(h) for h in o], np.float64)
    local_ = lambda P, i: ((P - c0) @ B) @ R[i]

    def strip(i):
        def g(u, v):
            s, k = L * np.sin((np.asarray(u) * 2 - 1) * 1.50) / math.sin(1.50), np.asarray(v) * 2 - 1
            q = np.stack([s, 0 * s, k * np.maximum(width(s), .0022)], 1)
            e = np.maximum(np.abs(k) ** 5, (np.abs(s) / L) ** 14)
            up = .0031 * (1 - e) - .0012 * e
            if i:
                o = (q @ R[1].T) @ R[0]
                up = up + .0024 * step(.0045, -.0015, np.maximum(np.abs(o[:, 0]) - L, np.abs(o[:, 2]) - W)) * (1 - e)
            return skin_at(q @ R[i].T) + n0 * up[:, None]
        return Sheet(g, 13, 6, .0002, both=False, out=c0 - n0 * .05)

    def paint(i):
        def p(c):
            q = local_(c.P, i)
            s, t = q[:, 0], q[:, 2]
            wv = np.sin(s * F(TAU / .0016)) * np.sin(t * F(TAU / .0016))
            col = mix(hexc("#D9C3A0"), hexc("#EADBBE"), fbm(c.P, 60, 2, 3)) * (1 + .05 * wv)[:, None]
            g = np.hypot(((s / .0058 + .5 * (np.floor(t / .0040) % 2)) % 1 - .5) * .0058, ((t / .0040) % 1 - .5) * .0040)
            pad = np.maximum(np.abs(s) - .0125, np.abs(t) - .0098)
            col = mix(col, hexc("#8A6A4C"), step(.0011, .0005, g) * .75 * step(0, .0014, pad))
            col = mix(col, hexc("#F3EAD6"), step(.0006, -.0006, pad) * (.55 if i else .3))                     # the gauze pressed through
            col = mix(col, hexc("#A98C68"), bell(pad, 0, .0010) * .7)
            e = np.maximum(np.abs(t) - width(s), np.abs(s) - L)
            d = step(-.0052, -.0004, e) * (.35 + .75 * fbm(c.P, 130, 2, 8 + i))
            col = mix(col, hexc("#5B4A38"), np.clip(d, 0, .8))                                       # dirt sticks to the edges
            col = mix(col, hexc("#7A6A54"), step(.58, .80, fbm(c.P, 55, 3, 15 + i)) * .45)
            cr = np.abs(s - (.0200 if i else -.0215) + .0016 * np.sin(t * 400))
            col = mix(col, col * F(.62), bell(cr, 0, .0009) * .8)
            return dict(col=col, rough=.78)
        return p

    def lift(i):
        def h(P):
            q = local_(P, i)
            s, t = q[:, 0], q[:, 2]
            pad = np.maximum(np.abs(s) - .0125, np.abs(t) - .0098)
            cr = np.abs(s - (.0200 if i else -.0215) + .0016 * np.sin(t * 400))
            return F(.0010) * step(.0015, -.0015, pad) - F(.0008) * bell(cr, 0, .0014) + F(.0002) * np.sin(s * F(TAU / .0016)) * np.sin(t * F(TAU / .0016))
        return h
    for i in (0, 1):
        av.put("strip%d" % i, strip(i), paint(i), go="skin", detail=lift(i), uv=1.6)
    return av


class Perched(Pinned):
    """Something long that lies on his right ear, against the head. Its place is tried out anew for every shape of the ear."""
    def __init__(self, *a, axis, r, half, y0, **k):
        self.d, self.r, self.y0 = unit(axis), r, y0
        self.t = np.linspace(-half, half, 25)
        f = face()
        V = f.V
        near = (V[:, 0] < -.185) & (np.abs(V[:, 1] - .092) < .048) & (V[:, 2] > 1.400) & (V[:, 2] < 1.460)
        self.ix = np.where(near)[0]
        self.C = self.seek()
        super().__init__(*a, at=self.C, **k)

    def rim(self, **sh):
        """The top of the ear: (how far out, how high, y moved)."""
        f = face()
        E = f.V[self.ix] + sum((f.S[n][self.ix] * F(w) for n, w in sh.items() if n in f.S), np.zeros((len(self.ix), 3), F))
        off = np.array([-p[0] - f.side(float(p[1]), float(p[2]), **sh) for p in E])
        m = off > .005
        top = E[m][:, 2].max()
        k = np.where(m)[0][E[m][:, 2] > top - .004]
        return float(-E[k, 0].mean()), float(top), float((E - f.V[self.ix])[k, 1].mean())

    def seek(self, **sh):
        f = face()
        xr, zr, dy = self.rim(**sh)
        best = (9e9, None)
        for x in np.arange(xr - .016, xr + .0021, .002):
            for z in np.arange(zr - .012, zr + .026, .002):
                c = A(-x, self.y0 + dy, z)
                d = f.dist(c + self.t[:, None] * self.d, **sh).min() - self.r
                if d > -.0014 and z + .35 * x < best[0]:
                    best = (z + .35 * x, c, d)
        if best[1] is None:
            print("[G167] no place on the ear with", sh)
            return A(-xr, self.y0 + dy, zr + self.r)
        return best[1]

    def carry(self, V):
        out = super().carry(V)
        for n in ("HeadSize", "HeadWide", "EarSize", "EarOut"):
            a, b = self.seek(**{n: 1.}), self.seek(**{n: -1.})
            print("[G167] %s with %s: %s / %s mm" % (self.short, n, np.round((a - self.C) * 1000, 1).tolist(), np.round((self.C - b) * 1000, 1).tolist()), flush=True)
            out[n] = np.tile((a - b) / 2, (len(V), 1)).astype(F) + ((V - self.C) * F(.12) if n == "HeadSize" else 0)
        return out


def extra_cigear():
    """A cigarette behind his right ear: it lies on the ear against the head, the tip forward and a little away from the hair."""
    r, half = .0082, .0580
    av = Perched("Extra_CigEar", "Kulak Arkası Sigara", tex=512, axis=A(-.155, -1, -.075), r=r, half=half, y0=.0400)
    D = av.d
    C = av.C
    X_ = unit(np.cross(D, A(0, 0, 1)))

    def rod_(P):
        q = P - C
        t = q @ D
        q = q - t[:, None] * D - F(.0022) * np.sin(t * 42 + 1.2)[:, None] * X_                       # rolled by hand: a little crooked
        return t, norm(q), q

    def cig(P):
        t, a, q = rod_(P)
        w = r - .0007 * step(-.018, -.026, t) + .0006 * np.sin(t * 95 + 2) * step(-.02, 0, t) + .0005 * (vnoise(P, 120, 3) - .5)
        return smax(a - w, np.abs(t) - half, .0010)

    def paint(c):
        t, a, q = rod_(c.P)
        an = np.arctan2(q @ X_, q[:, 2])
        col = mix(hexc("#EFE9DA"), hexc("#CFC4AC"), fbm(c.P, 60, 2, 3) * .8)
        col = mix(col, hexc("#A89A7E"), step(.84, .97, ridged(c.P, (110, 110, 110), 4)) * .35 + step(.62, .85, fbm(c.P, 45, 2, 9)) * .25)
        col = mix(col, hexc("#B7AB92"), bell(an + .25 * np.sin(t * 60), 1.9, .06) * .7)                 # where the paper is glued
        f = step(-.0215, -.0225, t)
        fl = mix(hexc("#C98436"), hexc("#E2AE6C"), step(.55, .75, vnoise(c.P, 420, 5)))
        col = mix(mix(col, fl, f), hexc("#8E6526"), bell(t, -.0212, .0010))
        col = mix(col, hexc("#C9B48E"), step(-half + .0012, -half + .0004, t) * .8)
        end = step(half - .0014, half - .0006, t) * step(r - .0006, r - .0016, a)
        return dict(col=mix(col, mix(hexc("#6E4320"), hexc("#A8743A"), vnoise(c.P, 900, 3)), end), rough=.85)
    e = np.abs(D) * F(half + .006) + F(r + .006)
    av.lump("cig", [(cig, paint)], (tuple(C - e), tuple(C + e)), 320, .0017, go="skin", uv=1.2)
    return av


def extra_towel():
    """A towel of the prison laundry round the neck, both ends on the chest: washed thin and grey, torn and mended. A: cloth. B: stripes. (Built on G-161's base like all tops.)"""
    av = Gear("Extra_Towel", "Havlu", ("#A9A89E", "#58646E"), follow=("OverCoat",))
    half = [(0, .235, 1.176), (.062, .222, 1.182), (.112, .172, 1.186), (.134, .100, 1.180), (.132, .030, 1.150), (.124, -.040, 1.090), (.117, -.080, 1.020), (.113, -.110, .940), (.111, -.115, .850)]
    C = np.array([snap(lambda P: lay(P) - F(.011), p[None], 12, .03)[0] for p in curve(half, 5)], F)
    W = .056
    HOLE = ((.128, 1.012, .0105), (.103, .985, .0060))                                               # x, z, size: on his left end

    def uv(P):
        q = mx(P)
        d, al, _, _ = T.tube3(q, C)
        i = np.argmin(np.stack([norm(q - c) for c in C[::3]]), 0)
        T_ = np.gradient(C, axis=0)[::3][i]
        n = grad(lay, q, .006)
        sd = np.cross(n, T_)
        sd = sd / (norm(sd)[:, None] + F(1e-6))
        return ((q - C[::3][i]) * sd).sum(1), al, q

    def low(P):
        x = P[:, 0]
        left = .936 + .34 * np.clip(x - .108, 0, .05) + .012 * step(.4, .8, vnoise(P, (70, 0, 0), 5))
        return np.where(x > 0, left, .902 + .010 * step(.55, .75, vnoise(P, (90, 0, 0), 8))) + .005 * np.sin(x * 45)

    def holes(P):
        o = np.full(len(P), 9., F)
        for x, z, r in HOLE:
            o = np.minimum(o, np.hypot((P[:, 0] - x) * 1.15, (P[:, 2] - z) * .82) - r - .0030 * vnoise(P, (260, 0, 260), 7) + .0015)
        return np.where(P[:, 1] < .05, o, 9)

    def towel(P):
        u, al, q = uv(P)
        fold_ = .0085 * np.cos(u * F(TAU / .060) + 1.1 * np.sin(al * 11) + .8) + .0040 * np.cos(u * F(TAU / .026) + 2 * vnoise(P, 14, 5))
        lift = .0125 + fold_ * step(W + .004, W - .02, np.abs(u)) + .004 * vnoise(P, 11, 4)
        w = W + .006 * np.sin(al * 23) + .004 * np.sin(al * 51 + 1) - .0055 * step(.60, .85, vnoise(P, (60, 60, 60), 9))
        k = np.abs((u / .0095) % 1 - .5) * 2                                                         # the fringe, half of it gone
        fr = step(.30, .65, k) * (.0045 + .0080 * step(.45, .75, vnoise(P, (110, 0, 0), 3)))
        e = low(P) - P[:, 2] + fr * (P[:, 1] < .05)
        d = smax(np.abs(lay(P) - lift) - F(.0062), np.maximum(np.abs(u) - w, np.where(P[:, 1] < .05, e, -9)), .005)
        return smax(d, -holes(P), .002)

    def patch(P):
        """A square of other cloth sewn on his right end: (distance from its edge, along it)."""
        q = (P - A(-.118, 0, 1.030)) @ rotm(0, 9, 0)
        a, b = np.abs(q[:, 0]) - .024, np.abs(q[:, 2]) - .029
        return np.where((P[:, 1] < .05) & (P[:, 0] < 0), np.maximum(a, b), 9), np.where(a > b, q[:, 2], q[:, 0])

    def paint(c):
        P = c.P
        u, al, q = uv(P)
        col = weft(c, 4, .10, 1.10)[0] * (.80 + .30 * vnoise(P, 520, 5))[:, None]
        col = mix(col, GREY * F(.74), step(.46, .70, fbm(P, 13, 3, 31)) * .45)                          # washed thin
        v = np.where(P[:, 1] < .05, P[:, 2] - low(P), 9)
        s = np.zeros(len(P), F)
        for a_, t in ((.056, .0125), (.082, .0035), (.030, .0035)):
            s = np.maximum(s, step(t, t - .0014, np.abs(v - a_ + .0016 * np.sin(u * 160))))
        s = s * (1 - .55 * step(.46, .70, fbm(P, 38, 3, 12)))
        col = mix(col, GREY * (.84 + .22 * vnoise(P, 420, 3))[:, None], s)
        col = mix(col, col * .70, bell(v, .0165, .0014) * .8)
        M = tinted(col, 1 - s, s)["M"]
        d, l = patch(P)
        in_ = step(.0008, -.0008, d)
        col = mix(col, weft(c, 9, .12, .80)[0], in_)
        M = M * (1 - in_)[:, None] + A(.35, .55, 0) * in_[:, None]
        th = np.maximum(stitches(d + .0042, l, .0105, .0014), stitches(d - .0030, l + .004, .0105, .0014))
        col, M = mix(col, hexc("#2C2824"), np.maximum(th, bell(d, 0, .0012) * .6)), M * (1 - th)[:, None]
        h = holes(P)
        fray = step(.0060, .0005, h) * (h < 1) * (.4 + .7 * vnoise(P, (420, 420, 420), 4))
        edge_ = step(.012, .001, v) * step(.40, .62, vnoise(P, (420, 420, 60), 5))
        col = mix(col, hexc("#EDE7DA"), np.clip(np.maximum(fray, edge_), 0, 1) * .7)
        col = stains(col, c, 23, .34, hexc("#7C6A4C"))
        for x, z, r in ((-.105, .965, .020), (.095, 1.085, .017)):                                    # hands wiped on it
            g = np.hypot(P[:, 0] - x, P[:, 2] - z) - r - .010 * (vnoise(P, (55, 0, 55), 6) - .5)
            col = mix(col, hexc("#4A4238"), step(.006, -.010, g) * (P[:, 1] < .05) * (.30 + .35 * fbm(P, 70, 2, 6)))
        col = mix(col, hexc("#6E6250"), step(.5, .1, c.ao) * .35)
        return dict(col=col, rough=.96, M=M)
    det = lambda P: .0011 * vnoise(P, 480, 5) + .0006 * vnoise(P, 230, 6) + .0016 * step(.0010, -.0010, patch(P)[0])
    av.add(Part("towel", towel, ((-.24, -.25, .83), (.24, .32, 1.27)), paint, 2200, det, None, .0044, uv=1.05, hide=False, smooth=5))
    return av


class Pair(Pinned):
    """The same thing on both sides; `at` is on his left."""
    def carry(self, V):
        k = np.where(V[:, :1] < 0, A(-1, 1, 1), A(1, 1, 1)).astype(F)
        return {n: d * k for n, d in super().carry(V * k).items()}


def extra_dealer_face():
    """The dealer's dice (out of build_traders_b_g50.py) on the lobes of the new head: a stud, a chain of beads and the dice just below the hem of her bob, which would hide them higher up."""
    import avatar_traders_g161 as TR
    lobe, k = lobe_point(), F(.90)
    av = Pair("Extra_DealerFace", "Zar Küpe", npc=True, at=lobe[None])
    p = TR.Old(av, "casino")["earrings"]
    was, low = A(.180, -.012, 1.352), A(.012, 0, -.026)                                              # the lobe there; how much lower and further out the dice hang now

    def side(P):
        s = np.where(P[:, :1] < 0, A(-1, 1, 1), A(1, 1, 1)).astype(F)
        return (was + (P * s - lobe - low) / k) * s
    box = ((-lobe[0] - .040, lobe[1] - .035, lobe[2] - .100), (lobe[0] + .040, lobe[1] + .035, lobe[2] - .020))
    av.lump("dice", [(lambda P: (lambda q: np.maximum(p.sdf(q), q[:, 2] - F(1.3365)) * k)(side(P)), lambda c: p.paint(TR.like(c, side(c.P))))], box, 560, .0018, go="skin", uv=1.5)
    gold = lambda c: dict(col=mix(hexc("#A9741F"), hexc("#F6D982"), np.clip(.45 + .6 * c.up + .4 * (vnoise(c.P, 260, 4) - .5), 0, 1)), rough=.26, metal=.85)
    top = lobe + low + (A(.176, -.012, 1.3345) - was) * k
    line = curve([lobe + A(.0010, 0, -.0010), lobe + A(.0060, 0, -.0110), top], 12)
    t = np.linspace(0, 1, 25)
    line = np.stack([np.interp(t, np.linspace(0, 1, len(line)), line[:, i]) for i in range(3)], 1)
    av.put("chain", Tube(line, np.where(np.arange(25) % 2, .0031, .0011), up=(0, 1, 0), n=6), gold, go="skin")
    av.put("stud", Ball(lobe + A(.0052, 0, .0020), (.0050, .0050, .0050), fine=1), gold, go="skin")
    return av


ITEMS = dict(Glasses_Wire=glasses_wire, Glasses_Issue=glasses_issue, Glasses_Cracked=glasses_cracked, Glasses_Welder=glasses_welder, Glasses_Bottle=glasses_bottle, Glasses_HalfString=glasses_halfstring,
             Glasses_Taped=glasses_taped, Glasses_Goggles=glasses_goggles, Glasses_Eyepatch=glasses_eyepatch, Glasses_Aviator=glasses_aviator, Glasses_Shades=glasses_shades, Glasses_Hippie=glasses_hippie, Glasses_Reading=glasses_reading,
             Extra_NutRing=extra_nutring, Extra_NeckRag=extra_neckrag, Extra_EarDefenders=extra_eardefenders, Extra_Plaster=extra_plaster, Extra_CigEar=extra_cigear, Extra_Towel=extra_towel, Extra_DealerFace=extra_dealer_face)

if __name__ == "__main__":
    run(ITEMS)
