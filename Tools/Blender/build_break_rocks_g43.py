"""
The rocks that can be broken in the daily cave (G-43): pale, angular, cracked sandstone that stands out from the dark cave wall.

SM_BreakRock_S1/_S2/_M1/_M2/_L1/_L2 and SM_BreakRock_Shards, all in one picture set T_BreakRock_BC / _N / _ORM
(ORM: R occlusion, G roughness, B cracks: 0.5..1 inside a crack, 0..0.5 the stained band beside it) and the small tile
T_BreakRock_Detail (RG normal, B grain, the brightest = mineral specks). Written to SourceArt/Art/DailyCave.

A rock is a formula, not a sculpt file: flat breaks (planes) cut into pieces that sit a little apart, with real clefts between them.
The low model comes from the formula without clefts; every texel then finds the surface of the full formula, so the pictures are as
sharp as they can be. UCX_<mesh>_nn in the FBX = collision hulls (S, M: one, L: three, shards: none).

  blender --background --factory-startup --python Tools/Blender/build_break_rocks_g43.py [-- quick] [look] [save]
     quick = 1024 pictures for a first look, look = pictures by lamp light to DORM_PREVIEW, save = .blend to Tools/Blender/Work
"""
import heapq
import math
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import openvdb  # noqa: E402
from mathutils import Euler, Vector  # noqa: E402

import dorm_detail_kit as kit  # noqa: E402
from build_dorm_fields_g27 import blur, fnoise, hexc, save_png, sm  # noqa: E402

OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "DailyCave")
TEX = os.path.join(OUT, "Textures")
PREVIEW = os.environ.get("DORM_PREVIEW") or os.path.join(kit.ROOT, "Saved", "MinePreview")
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RES, SS = (1024, 1) if "quick" in ARGS else (2048, 2)                              # size of the pictures, drawn SS times larger
SINK = 0.08                                                                        # part under the floor
F32 = np.float32

# name: size x, y, top z (m), triangles, picture density, size of a crack field, width of a cleft, depth of a cleft
ROCKS = {
    "S1": ((0.75, 0.65, 0.55), 690, 1.40, 0.17, 0.013, 0.050),
    "S2": ((0.75, 0.65, 0.55), 690, 1.40, 0.17, 0.013, 0.050),
    "M1": ((1.35, 1.15, 1.10), 1480, 1.18, 0.25, 0.019, 0.085),
    "M2": ((1.35, 1.15, 1.10), 1480, 1.18, 0.25, 0.019, 0.085),
    "L1": ((2.50, 2.00, 2.25), 3150, 0.95, 0.36, 0.028, 0.150),
    "L2": ((2.50, 2.00, 2.25), 3150, 0.95, 0.36, 0.028, 0.150),
    "Shards": ((0.90, 0.90, 0.15), 296, 1.10, 0.12, 0.006, 0.020),
}


# ---------------------------------------------------------------------------------------------------------------------
# noise in space
# ---------------------------------------------------------------------------------------------------------------------
def _volume(n=64, lo=3, hi=11, seed=4):
    rng = np.random.default_rng(seed)
    f = np.sqrt(sum(a ** 2 for a in np.meshgrid(np.fft.fftfreq(n) * n, np.fft.fftfreq(n) * n, np.fft.rfftfreq(n) * n, indexing="ij")))
    v = np.fft.irfftn(np.where((f >= lo) & (f <= hi), 1 / np.maximum(f, 1), 0) * np.exp(2j * np.pi * rng.random(f.shape)), s=(n, n, n))
    return (v / v.std()).astype(F32).ravel()


VOL = _volume()
RND = np.random.default_rng(77).random((65536, 4)).astype(F32)


def noise(p, wave, off=0.0):
    """Smooth noise, mean 0, deviation 1, waves of about that length (m)"""
    q = p * F32(8.0 / wave) + F32(off * 7.31 + 1000)
    i = np.floor(q).astype(np.int32)
    f = q - i
    f = f * f * (3 - 2 * f)
    a, b = i & 63, (i + 1) & 63
    x0, x1, y0, y1, z0, z1 = a[:, 0] << 12, b[:, 0] << 12, a[:, 1] << 6, b[:, 1] << 6, a[:, 2], b[:, 2]
    fx, fy, fz = f[:, 0], f[:, 1], f[:, 2]

    def row(x, y):
        s = VOL[x + y + z0]
        return s + (VOL[x + y + z1] - s) * fz
    u, v = row(x0, y0), row(x1, y0)
    u += (row(x0, y1) - u) * fy
    v += (row(x1, y1) - v) * fy
    return u + (v - u) * fx


def noise3(p, wave, off):
    return np.stack([noise(p, wave, off + k * 1.37) for k in range(3)], 1)


def cells(p, size, seed):
    """Cells of broken stone -> distance to the border (m), direction to the neighbour, random numbers of the cell and the neighbour, place in the cell, distance to its middle"""
    q = p / F32(size) + 500
    base = np.floor(q).astype(np.int64)
    n = len(p)
    f1, f2 = np.full(n, 9.0, F32), np.full(n, 9.0, F32)
    h1, h2 = np.zeros(n, np.int64), np.zeros(n, np.int64)
    c1, c2 = np.zeros((n, 3), F32), np.zeros((n, 3), F32)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = base + (dx, dy, dz)
                h = (c[:, 0] * 73856093 ^ c[:, 1] * 19349663 ^ c[:, 2] * 83492791 ^ seed * 7919)
                h = (h ^ (h >> 13) ^ (h >> 21)) & 65535
                pt = (c - 0).astype(F32) + RND[h, :3] - q
                d = (pt * pt).sum(1)
                a, b = d < f1, (d >= f1) & (d < f2)
                f2, h2 = np.where(a, f1, np.where(b, d, f2)), np.where(a, h1, np.where(b, h, h2))
                c2 = np.where(a[:, None], c1, np.where(b[:, None], pt, c2))
                f1, h1 = np.where(a, d, f1), np.where(a, h, h1)
                c1 = np.where(a[:, None], pt, c1)
    way = c2 - c1
    ln = np.sqrt((way * way).sum(1)) + 1e-6
    return (f2 - f1) / (2 * ln) * F32(size), way / ln[:, None], RND[h1], RND[h2], -c1 * F32(size), np.sqrt(f1) * F32(size)


# ---------------------------------------------------------------------------------------------------------------------
# the rocks as formulas
# ---------------------------------------------------------------------------------------------------------------------
def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def boulder(rng, half, at, n=17, q=1.35, low=0.80):
    """Flat breaks round a lump: directions spread evenly, each at its own depth"""
    out = []
    turn = rng.uniform(0, 6.28)
    for i in range(n):
        z = 1 - 1.72 * (i + 0.35) / n
        r, a = math.sqrt(max(0, 1 - z * z)), 2.39996 * i + turn
        d = unit(np.array([r * math.cos(a), r * math.sin(a), z]) + rng.normal(0, 0.16, 3))
        s = float((np.abs(d * half) ** q).sum() ** (1 / q)) * rng.uniform(low, 1.0)
        out.append((d, s + d @ at))
    return out


def slab(rng, half, at, rot):
    """A big split block: six rough sides and broken corners"""
    M = np.array(Euler([math.radians(a) for a in rot]).to_matrix())
    out = []
    for ax in range(3):
        for sg in (1, -1):
            d = np.zeros(3)
            d[ax] = sg
            d = unit(d + rng.normal(0, 0.09, 3))
            out.append((M @ d, half[ax] * rng.uniform(0.92, 1.0) + (M @ d) @ at))
    for sx in (1, -1):
        for sy in (1, -1):
            for sz in (1, -1):
                d = unit(np.array([sx, sy, sz]) / np.array(half) + rng.normal(0, 0.5, 3))
                s = float(np.abs(d * half).sum()) * rng.uniform(0.70, 0.93)
                out.append((M @ d, s + (M @ d) @ at))
    return out


def lumps_of(name, rng):
    """-> [(planes, middle, half size, pieces)]"""
    A = np.array
    if name in ("S1", "S2"):
        h = A((0.42, 0.36, 0.40)) if name == "S1" else A((0.44, 0.34, 0.37))
        c = A((0, 0, 0.17 if name == "S1" else 0.13))
        return [(boulder(rng, h, c, 15), c, h, 5)]
    if name == "M1":
        a, b = A((0.0, 0.05, 0.42)), A((0.38, -0.34, 0.18))
        ha, hb = A((0.68, 0.58, 0.74)), A((0.34, 0.28, 0.36))
        return [(boulder(rng, ha, a, 17), a, ha, 7), (boulder(rng, hb, b, 13), b, hb, 2)]
    if name == "M2":
        a, b = A((-0.12, 0.0, 0.40)), A((0.42, 0.14, 0.26))
        ha, hb = A((0.56, 0.58, 0.72)), A((0.36, 0.44, 0.52))
        return [(slab(rng, A((0.50, 0.52, 0.68)), a, (6, -9, 14)), a, ha, 5), (slab(rng, A((0.30, 0.42, 0.50)), b, (-5, 13, -18)), b, hb, 3)]
    if name == "L1":
        P = [((-0.52, 0.10, 0.90), (0.62, 0.78, 1.28), (4, 9, 8), 5), ((0.62, 0.02, 0.72), (0.52, 0.80, 1.08), (-4, -13, -10), 4),
             ((0.02, -0.66, 0.30), (0.68, 0.34, 0.58), (10, 5, -12), 3), ((0.22, 0.20, 1.55), (0.58, 0.52, 0.42), (-8, 17, 24), 2)]
    elif name == "L2":
        P = [((0.05, 0.05, 0.42), (1.14, 0.86, 0.72), (3, -4, 5), 5), ((-0.38, 0.06, 1.42), (0.72, 0.72, 0.66), (7, -12, -16), 4),
             ((0.68, 0.0, 0.98), (0.40, 0.72, 1.12), (-3, 10, 12), 3), ((-0.52, -0.70, 0.30), (0.46, 0.34, 0.52), (14, 6, 20), 2)]
    else:                                                                          # what is left on the floor
        out = []
        for i in range(6):
            a = i * 1.0472 + rng.uniform(-0.25, 0.25)
            r = rng.uniform(0.27, 0.35) if i else 0.10
            big = (1.0, 1.25, 0.72, 0.95, 0.66, 1.1)[i]
            c, h = A((r * math.cos(a), r * math.sin(a), 0.030 * big)), A((0.115, 0.085, 0.062)) * big
            out.append((slab(rng, h, c, (rng.uniform(-16, 16), rng.uniform(-16, 16), rng.uniform(0, 360))), c, h, 1))
        return out
    return [(slab(rng, A(h), A(c), r), A(c), A(h), k) for c, h, r, k in P]


class Rock:
    def __init__(self, name):
        self.name, (self.size, self.tris, self.dens, self.field, self.gap, self.depth) = name, ROCKS[name]
        self.seed = 11 + 7 * list(ROCKS).index(name)
        rng = np.random.default_rng(self.seed)
        poly, self.lump, self.bed, self.tone = [], [], [], []
        self.base = []                                                             # planes of the lumps as a whole
        for li, (planes, mid, half, k) in enumerate(lumps_of(name, rng)):
            self.base.append(planes)
            N, S = np.array([p[0] for p in planes]), np.array([p[1] for p in planes])
            pts = mid + rng.uniform(-1, 1, (4000, 3)) * half * 1.1
            pts = pts[((pts @ N.T - S) < 0).all(1) & (pts[:, 2] > -SINK)]
            c = pts[rng.integers(len(pts), size=1)]                                # middles of the pieces: far from each other
            while len(c) < k:
                far = np.linalg.norm(pts[:, None] - c[None], axis=2).min(1) * rng.uniform(0.75, 1, len(pts))
                c = np.vstack([c, pts[far.argmax()]])
            own = np.linalg.norm(pts[:, None] - c[None], axis=2).argmin(1)
            for i in range(k):
                cut = [(unit(n + rng.normal(0, 0.055, 3)), s) for n, s in planes]  # every piece broke a little differently
                cut = [(n, s + (n - o) @ mid + rng.uniform(-0.30, 0.10) * self.depth) for (n, s), (o, _) in zip(cut, planes)]
                mine = pts[own == i]
                for _ in range(3 if k > 1 else 2):                                 # chipped corners
                    d = unit(unit(c[i] - mid + 1e-3) + rng.normal(0, 0.75, 3))
                    e = mine @ d
                    cut.append((d, float(e.max() - rng.uniform(0.07, 0.17) * (e.max() - e.min()))))
                cell = []
                for j in range(k):
                    if j != i:
                        d = c[j] - c[i]
                        cell.append((unit(d), float(unit(d) @ (c[i] + c[j]) / 2)))
                poly.append((cut, cell))
                self.lump.append(li)
                self.bed.append(unit(np.array((0, 0, 1.0)) + rng.normal(0, 0.16, 3)))
                self.tone.append(rng.uniform(-1, 1))
        self.poly, self.lump = poly, np.array(self.lump)
        self.bed, self.tone = np.array(self.bed, F32), np.array(self.tone, F32)
        self.pack()

    def pack(self):
        """All planes in flat tables: [pieces' breaks][pieces' borders][lumps]"""
        def table(groups):
            fl = [p for g in groups for p in g]
            at = np.cumsum([0] + [len(g) for g in groups])[:-1]
            return np.array([p[0] for p in fl], F32).T, np.array([p[1] for p in fl], F32), at
        far = [(np.array((0, 0, 1.0)), 1e3)]                                       # a lump of one piece has no borders
        self.P, self.C, self.B = table([p for p, _ in self.poly]), table([c or far for _, c in self.poly]), table(self.base)

    def fit(self, lo, hi):
        """Scale and move all planes so that the rock fills its size exactly"""
        want_lo, want_hi = np.array((-self.size[0] / 2, -self.size[1] / 2, 0)), np.array((self.size[0] / 2, self.size[1] / 2, self.size[2]))
        lo, hi = np.array((lo[0], lo[1], 0.0)), np.array(hi)
        k = (want_hi - want_lo) / (hi - lo)
        t = want_lo - lo * k

        def turn(g):
            out = []
            for n, s in g:
                m = n / k
                ln = np.linalg.norm(m)
                out.append((m / ln, (s + m @ t) / ln))
            return out
        self.poly = [(turn(p), turn(c)) for p, c in self.poly]
        self.base = [turn(b) for b in self.base]
        self.pack()

    def parts(self, p):
        """Distance to the breaks and to the borders of every piece, and to every lump"""
        w = p + noise3(p, self.field * 1.3, 3) * F32(0.030 * self.field) + noise3(p, self.field * 0.30, 5) * F32(0.012 * self.field)
        a = np.maximum.reduceat(p @ self.P[0] - self.P[1], self.P[2], axis=1)
        c = np.maximum.reduceat(w @ self.C[0] - self.C[1], self.C[2], axis=1)
        b = np.maximum.reduceat(p @ self.B[0] - self.B[1], self.B[2], axis=1)
        return a, c, b

    def bumps(self, p):
        f = self.field
        n = noise(p, f * 1.1, 1)
        bite = np.maximum(0, noise(p, f * 0.45, 2) - 0.9)
        return 0.018 * f * n + 0.050 * f * bite + 0.0045 * f * noise(p, f * 0.22, 6)

    def width(self, p):
        """Half the width of a cleft: wide here, closed there"""
        return self.gap * 0.5 * np.clip(0.75 + 0.75 * noise(p, self.field * 1.9, 8), 0.10, 1.7)

    def low(self, p, voxel):
        a, c, b = self.parts(p)
        return np.minimum(np.maximum(a, c - 0.8 * voxel).min(1), b.min(1) + self.depth) + self.bumps(p)

    def full(self, p):
        a, c, b = self.parts(p)
        g = self.width(p)
        deep = self.depth * np.clip(0.75 + 0.35 * noise(p, self.field, 9), 0.3, 1.3)
        return np.minimum(np.maximum(a, c + g[:, None]).min(1), b.min(1) + deep) + self.bumps(p)

    def clefts(self, p):
        """-> distance beyond the edge of the nearest cleft (m; below 0 = inside), number of the piece"""
        a, c, _ = self.parts(p)
        d = np.maximum(a, c)
        me = d.argmin(1)
        mine = self.lump[me][:, None] == self.lump[None, :]
        o = np.where(mine, c, d)                                                   # same lump: distance to the border, another lump: to its surface
        o[np.arange(len(p)), me] = 9
        return np.abs(o).min(1) - self.width(p), me


def many(fn, p, size=60000):
    """fn over a long list of points, in pieces on a few cores"""
    parts = [p[i:i + size] for i in range(0, len(p), size)]
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(fn, parts))
    if isinstance(res[0], tuple):
        return tuple(np.concatenate(r) for r in zip(*res))
    return np.concatenate(res)


# ---------------------------------------------------------------------------------------------------------------------
# meshes
# ---------------------------------------------------------------------------------------------------------------------
def surface(r, voxel):
    """-> points and quads of the surface without clefts"""
    m = 3 * voxel
    lo = np.array((-r.size[0] * 0.66 - m, -r.size[1] * 0.66 - m, -SINK - 2 * voxel))
    n = [int(math.ceil(e / voxel)) for e in (r.size[0] * 1.32 + 2 * m, r.size[1] * 1.32 + 2 * m, r.size[2] * 1.5 + SINK + 2 * m)]
    ax = [(lo[i] + np.arange(n[i]) * voxel).astype(F32) for i in range(3)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1).reshape(-1, 3)
    phi = many(lambda q: r.low(q, voxel).astype(F32), g)
    under = (-SINK if r.name != "Shards" else -0.010) - g[:, 2]
    phi = np.maximum(phi, under).reshape(n)
    grid = openvdb.FloatGrid(9.0)
    grid.copyFromArray(phi)
    v, q = grid.convertToQuads(0.0)
    return v * voxel + lo, q


def low_mesh(r):
    voxel = max(r.size) / 60
    for _ in range(2):
        v, _q = surface(r, voxel)
        r.fit(v.min(0), v.max(0))
    v, q = surface(r, max(r.size) / (150 if r.name != "Shards" else 200))
    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in v]
    for f in q:
        bm.faces.new([vs[i] for i in f[::-1]])
    bm.normal_update()
    if sum(f.normal.dot(f.calc_center_median() - Vector((0, 0, 0.2 * r.size[2]))) for f in bm.faces) < 0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    left = set(bm.verts)                                                           # loose crumbs away
    groups = []
    while left:
        st, seen = [left.pop()], []
        while st:
            a = st.pop()
            seen.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b in left:
                    left.remove(b)
                    st.append(b)
        groups.append(seen)
    big = max(len(g) for g in groups)
    bmesh.ops.delete(bm, geom=[x for g in groups if len(g) < 0.12 * big for x in g], context="VERTS")
    floor = (-SINK if r.name != "Shards" else -0.010) + 0.35 * max(r.size) / 150
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if all(x.co.z < floor for x in f.verts)], context="FACES")      # nobody sees the underside
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("SM_BreakRock_" + r.name)
    bm.to_mesh(me)
    ob = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(ob)
    many_tris = len(me.polygons)
    mod = ob.modifiers.new("d", "DECIMATE")
    mod.ratio = r.tris / many_tris
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    new = bpy.data.meshes.new_from_object(ev)
    ob.modifiers.clear()
    ob.data = new
    new.name = me.name
    # the thinning moves the outline a few millimetres: pull it back to the exact size
    co = np.empty(len(new.vertices) * 3, F32)
    new.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    print("[ROCK] %s: %d -> %d tris, %d pieces, x %.3f %.3f y %.3f %.3f z %.3f %.3f" % (r.name, many_tris, len(new.polygons), len(r.poly), *np.stack([co.min(0), co.max(0)], 1).ravel()))
    return ob


def charts(me, flat=0.26):
    """Cut the surface into few pieces that lie nearly flat: neighbours grow together as long as no face turns too far away -> seams"""
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    N, A = np.array([f.normal for f in bm.faces]), np.array([f.calc_area() for f in bm.faces])
    of = list(range(len(N)))                                                       # chart of a face
    mem = {i: [i] for i in of}
    link = {i: {} for i in of}
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = (f.index for f in e.link_faces)
            link[a][b] = link[b][a] = link[a].get(b, 0) + e.calc_length()
    small = A.sum() * 0.012

    def cost(a, b):
        ids = mem[a] + mem[b]
        n = (N[ids] * A[ids][:, None]).sum(0)
        n /= np.linalg.norm(n) + 1e-12
        d = N[ids] @ n
        tiny = min(A[mem[a]].sum(), A[mem[b]].sum()) < small
        if d.min() < (0.08 if tiny else flat):
            return None
        return float((A[ids] * (1 - d)).sum()) / (link[a][b] + 1e-6)
    heap, age = [], dict.fromkeys(mem, 0)

    def push(a, b):
        c = cost(a, b)
        if c is not None:
            heapq.heappush(heap, (c, a, b, age[a], age[b]))
    for a in mem:
        for b in link[a]:
            if a < b:
                push(a, b)
    while heap:
        c, a, b, i, j = heapq.heappop(heap)
        if a not in mem or b not in mem or age[a] != i or age[b] != j:
            continue
        for f in mem[b]:
            of[f] = a
        mem[a] += mem.pop(b)
        for k, ln in link.pop(b).items():
            link[k].pop(b, None)
            if k != a:
                link[a][k] = link[k][a] = link[a].get(k, 0) + ln
        age[a] += 1
        for k in link[a]:
            push(a, k)
    for e in bm.edges:
        e.seam = len(e.link_faces) == 2 and of[e.link_faces[0].index] != of[e.link_faces[1].index]
    bm.to_mesh(me)
    bm.free()
    return len(mem)


def unwrap(rocks, obs):
    """One UV map for all of them"""
    C = bpy.context
    for i, ob in enumerate(obs):
        at = ob.data.attributes.new("rock", "INT", "FACE")
        at.data.foreach_set("value", np.full(len(ob.data.polygons), i, np.int32))
        ob.data.polygons.foreach_set("use_smooth", np.ones(len(ob.data.polygons), bool))
        for u in list(ob.data.uv_layers):
            ob.data.uv_layers.remove(u)
        ob.data.uv_layers.new(name="UVMap")
        print("[ROCK] %s: %d islands" % (ob.name, charts(ob.data)))
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    C.view_layer.objects.active = obs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", fill_holes=True, correct_aspect=False, margin=0.0)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    for r, ob in zip(rocks, obs):                                                  # smaller rocks are seen from nearer: finer pictures
        uv = ob.data.uv_layers[0].uv
        a = np.empty(len(uv) * 2, F32)
        uv.foreach_get("vector", a)
        uv.foreach_set("vector", a * F32(r.dens))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=0.0020, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    for ob in obs:                                                                 # hard edges only where the UV map is cut anyway
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        uv = bm.loops.layers.uv[0]
        cut = 0
        for e in bm.edges:
            e.smooth = True
            if len(e.link_faces) == 2:
                a, b = e.link_loops
                seam = (a[uv].uv - b.link_loop_next[uv].uv).length > 1e-5 or (a.link_loop_next[uv].uv - b[uv].uv).length > 1e-5
                e.seam = seam
                cut += seam
                e.smooth = not (seam and e.calc_face_angle(0) > math.radians(28))
        bm.to_mesh(ob.data)
        bm.free()
        ob.data.attributes.remove(ob.data.attributes["rock"])


def raster(ob, n):
    """Where every texel lies on the low model -> index of the texel, place, normal, tangent (with the sign of the third axis)"""
    me = ob.data
    me.calc_tangents(uvmap=me.uv_layers[0].name)
    nl = len(me.loops)

    def get(col, attr, k):
        a = np.empty(nl * k, F32)
        col.foreach_get(attr, a)
        return a.reshape(nl, k) if k > 1 else a
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, F32)
    me.vertices.foreach_get("co", co)
    P, N, T, S = co.reshape(-1, 3)[vi], get(me.loops, "normal", 3), get(me.loops, "tangent", 3), get(me.loops, "bitangent_sign", 1)
    U = get(me.uv_layers[0].uv, "vector", 2) * n - 0.5
    at, W, tri = [], [], []
    for t in range(nl // 3):
        a, b, c = U[3 * t], U[3 * t + 1], U[3 * t + 2]
        lo, hi = np.floor(np.minimum(np.minimum(a, b), c) - 1).astype(int), np.ceil(np.maximum(np.maximum(a, b), c) + 1).astype(int)
        lo, hi = np.maximum(lo, 0), np.minimum(hi, n - 1)
        x, y = np.meshgrid(np.arange(lo[0], hi[0] + 1), np.arange(lo[1], hi[1] + 1))
        x, y = x.ravel(), y.ravel()
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        v = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / det
        w = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / det
        u = 1 - v - w
        h = [abs(det) / max(1e-6, float(np.hypot(*(q - p)))) for p, q in ((b, c), (c, a), (a, b))]
        k = (u * h[0] > -0.75) & (v * h[1] > -0.75) & (w * h[2] > -0.75)            # a little over the edge
        at.append(y[k] * n + x[k])
        W.append(np.stack([u[k], v[k], w[k]], 1))
        tri.append(np.full(k.sum(), t))
    at, W, tri = np.concatenate(at), np.concatenate(W).astype(F32), np.concatenate(tri)
    out = W.min(1) < 0                                                             # a texel really inside a triangle wins
    o = np.lexsort((out, at))
    at, first = np.unique(at[o], return_index=True)
    W, tri = W[o][first], tri[o][first]

    def mix(A):
        return (A[3 * tri] * W[:, :1] + A[3 * tri + 1] * W[:, 1:2] + A[3 * tri + 2] * W[:, 2:])
    return at, mix(P), mix(N), mix(T), S[3 * tri]


# ---------------------------------------------------------------------------------------------------------------------
# pictures
# ---------------------------------------------------------------------------------------------------------------------
BEDS = np.convolve(np.tile(np.random.default_rng(3).normal(0, 1, 512), 3), np.hanning(7) / np.hanning(7).sum(), "same")[512:1024].astype(F32)
BEDS /= BEDS.std()


def beds(s):
    """Uneven lines along the layers of the stone, 1.4 to 5 cm apart"""
    q = s + 1000
    i = np.floor(q).astype(np.int64)
    f = (q - i).astype(F32)
    return BEDS[i & 511] * (1 - f) + BEDS[(i + 1) & 511] * f


def nrm(v):
    return v / (np.sqrt((v * v).sum(1, keepdims=True)) + 1e-9)


def dot(a, b):
    return (a * b).sum(1)


def shade(r, px):
    """-> function (place, normal, tangent, sign) of low-model texels -> colour (linear), normal in the picture, occlusion, roughness, cracks; px = size of a texel (m)"""
    f = r.field
    far, step = 0.085 * max(r.size) ** 0.75, 0.0015

    def go(args):
        p0, n0, t0, sg = args[:, :3], args[:, 3:6], args[:, 6:9], args[:, 9]
        nn = nrm(n0)
        t = np.zeros(len(p0), F32)
        for _ in range(16):                                                        # along the normal to the full surface
            t = np.clip(t - 0.85 * r.full(p0 + nn * t[:, None]), -far - r.depth, far)
        p = p0 + nn * t[:, None]
        e = F32(max(step, px * 0.6))
        n = nrm(np.stack([r.full(p + np.eye(3, dtype=F32)[k] * e) - r.full(p - np.eye(3, dtype=F32)[k] * e) for k in range(3)], 1))
        n = nrm(np.where((dot(n, nn) < -0.2)[:, None], nn, n))
        # hollows and edges
        occ = sum(w * np.clip(1 - r.full(p + n * F32(h)) / h, 0, 1) for h, w in ((0.10 * f, 0.25), (0.30 * f, 0.35), (0.9 * f, 0.40)))
        he = F32(0.0035 + 0.022 * f)
        edge = np.clip(1.0 + r.full(p - n * he) / he, 0, 1)
        away, me = r.clefts(p)
        # small breaks: flat chips with a tilt of their own
        q = p + noise3(p, 0.5 * f, 21) * F32(0.05 * f)
        g = np.zeros_like(p)
        d1, w1, a1, b1, _, _ = cells(q, 0.62 * f, r.seed)
        k1 = sm(noise(p, 2.2 * f, 31), -0.9, 0.5)
        g += (a1[:, :3] - 0.5) * F32(0.62) * k1[:, None]
        g += w1 * ((b1[:, 3] - a1[:, 3]) * 0.55 * np.exp(-(d1 / (0.0035 + 0.4 * px)) ** 2) * k1)[:, None]
        d2, w2, a2, b2, _, _ = cells(q, 0.19 * f, r.seed + 1)
        k2 = sm(noise(p, 1.1 * f, 33), -0.2, 1.1)
        g += (a2[:, :3] - 0.5) * F32(0.50) * k2[:, None]
        g += w2 * ((b2[:, 3] - a2[:, 3]) * 0.40 * np.exp(-(d2 / (0.002 + 0.4 * px)) ** 2) * k2)[:, None]
        # cracks that run over the pieces: jagged, they open and close
        jag = noise3(p, 1.1 * f, 41) * F32(0.050 * f) + noise3(p, 0.20 * f, 43) * F32(0.0075 * f)
        d3, w3, _, _, _, _ = cells(p + jag, 0.95 * f, r.seed + 2)
        lie = np.sqrt(np.maximum(1e-4, 1 - dot(w3, n) ** 2))                       # a crack that runs flat under the surface would be a blot
        d3 = d3 / lie
        o3 = sm(noise(p, 2.0 * f, 45), -0.25, 1.1) * sm(lie, 0.25, 0.55)
        wide = (0.0012 + 0.0125 * f) * o3 + 1e-5
        in3 = (1 - sm(d3, wide * 0.55, wide + 0.9 * px)) * sm(o3, 0.03, 0.25)
        g -= w3 * (1.5 * in3 * np.minimum(1, d3 / wide + 0.15) + 0.35 * np.exp(-(d3 / (wide * 3)) ** 2) * o3)[:, None]
        d4, w4, _, _, _, _ = cells(p + jag * F32(0.6), 0.36 * f, r.seed + 3)
        lie = np.sqrt(np.maximum(1e-4, 1 - dot(w4, n) ** 2))
        d4 = d4 / lie
        by = np.exp(-np.maximum(d3 - wide, 0) / (0.13 * f)) * sm(o3, 0.1, 0.4) + np.exp(-np.maximum(away, 0) / (0.13 * f))
        o4 = sm(noise(p, 1.3 * f, 47) + 1.1 * np.minimum(by, 1), 1.15, 2.2) * sm(lie, 0.3, 0.6)      # splinters beside the big cracks
        thin = (0.0008 + 0.0035 * f) * o4 + 1e-5
        in4 = (1 - sm(d4, thin * 0.5, thin + 0.9 * px)) * sm(o4, 0.05, 0.4)
        g -= w4 * (0.8 * in4)[:, None]
        # layers, pores, grain
        s = dot(p, r.bed[me]) + 0.012 * noise(p, 0.9 * f, 51) + 0.0015 * noise(p, 0.12 * f, 52)
        lay = 0.55 * beds(s / 0.016 + me * 37) + 0.6 * beds(s / 0.047 + me * 91)
        k5 = sm(noise(p, 1.8 * f, 53), -0.6, 0.8)
        g += r.bed[me] * (0.13 * (0.55 * (beds((s + 0.003) / 0.016 + me * 37) - beds((s - 0.003) / 0.016 + me * 37)) + 0.6 * (beds((s + 0.003) / 0.047 + me * 91) - beds((s - 0.003) / 0.047 + me * 91))) * k5)[:, None]
        _, _, a6, _, c6, m6 = cells(p, 0.030, r.seed + 4)
        rad = np.maximum(0.0015 + 0.0050 * a6[:, 0] ** 2, 0.7 * px)
        pore = np.exp(-(m6 / rad) ** 2) * (a6[:, 3] > 0.72) * sm(noise(p, 1.0 * f, 55), 0.0, 1.0)
        g += c6 / (m6[:, None] + 1e-5) * (1.1 * pore)[:, None]
        for wave, amp in ((0.045, 0.0016), (0.017, 0.0008), (0.0075, 0.00036)):
            if wave > 3 * px:
                h0 = noise(p, wave, 61)
                g += np.stack([noise(p + np.eye(3, dtype=F32)[k] * F32(wave * 0.06), wave, 61) - h0 for k in range(3)], 1) * F32(amp / (wave * 0.06))
        # specks of mineral in and beside the cracks
        inside = np.maximum(1 - sm(away, -0.15 * r.gap, 0.0025 + 0.6 * px), np.maximum(in3, 0.75 * in4))
        near = np.maximum(np.exp(-np.maximum(away, 0) / (0.055 * f)), np.maximum(0.8 * o3 * np.exp(-np.maximum(d3 - wide, 0) / (0.030 * f)), 0.5 * o4 * np.exp(-d4 / (0.014 * f))))
        _, _, a7, _, _, m7 = cells(p, 0.0125, r.seed + 5)
        speck = np.clip(1.6 - m7 / max(0.0011, 0.5 * px), 0, 1) * (a7[:, 3] > 0.62) * sm(near, 0.25, 0.7) * sm(noise(p, 0.6 * f, 57), -0.3, 0.8)
        g = g * (1 - 0.6 * speck)[:, None] + (a7[:, :3] - 0.5) * (1.5 * speck)[:, None]
        n2 = nrm(n - (g - n * dot(g, n)[:, None]))
        # colour
        tone = 0.5 + 0.5 * np.tanh(0.75 * r.tone[me] + 0.42 * noise(p, 2.4 * f, 71) + 0.95 * (a1[:, 3] - 0.5) * k1 + 0.30 * lay * k5)
        col = hexc("#CDB384") + (hexc("#EFDFBA") - hexc("#CDB384")) * tone[:, None]

        def to(c, k):
            nonlocal col
            col = col + (hexc(c) - col) * np.clip(k, 0, 1)[:, None]
        to("#BC8A4E", 0.42 * sm(noise(p, 1.5 * f, 73) + 0.35 * lay, 0.55, 1.9))      # rusty seams
        to("#BDB8A8", 0.45 * sm(noise(p, 1.9 * f, 75), 0.35, 1.7))                   # cooler lime
        col = col * (1 + 0.045 * noise(p, 0.05, 77) + 0.040 * noise(p, 0.013, 79) + 0.05 * lay * k5 + 0.07 * (a2[:, 3] - 0.5) * k2)[:, None]
        wear = sm(edge * (1 + 0.45 * noise(p, 0.16 * f, 81)), 0.16, 0.62) * (1 - inside)
        to("#FBF1DA", 0.62 * wear)
        to("#7A5C38", 0.46 * near * (1 - wear * 0.6) * (0.75 + 0.25 * np.tanh(noise(p, 0.2 * f, 83))))
        to("#6E563A", 0.75 * pore)
        dust = sm(noise(p, 0.5 * f, 85) * 0.05 + p[:, 2] / max(0.18, 0.16 * r.size[2]), 0.0, 1.0)
        col = col * (0.72 + 0.28 * dust)[:, None]
        col = col * (1 - 0.50 * np.clip(occ, 0, 1) ** 1.2)[:, None]
        to("#241A11", 0.94 * np.maximum(inside, 0))
        to("#FFF3DA", 0.70 * speck)
        rough = 0.86 + 0.03 * noise(p, 0.02, 87) - 0.05 * wear + 0.05 * inside - 0.60 * speck
        # into the space of the low model
        bt = np.cross(n0, t0) * sg[:, None]
        # n2 = x*t0 + y*bt + z*n0: solve it exactly, the axes are not square to each other after mixing
        c1, c2, c3 = np.cross(bt, n0), np.cross(n0, t0), np.cross(t0, bt)
        det = dot(t0, c1)
        det = np.where(np.abs(det) < 1e-4, 1e-4, det)
        nt = np.stack([dot(n2, c1), dot(n2, c2), dot(n2, c3)], 1) / det[:, None]
        nt[:, 2] = np.maximum(nt[:, 2], 0.12)
        nt = nrm(nt)
        crack = np.where(inside > 0.02, 0.5 + 0.5 * inside, 0.5 * np.clip(near, 0, 1))
        return np.concatenate([np.clip(col, 0, 1) ** 2.2, nt, (1 - 0.85 * np.clip(occ, 0, 1))[:, None], np.clip(rough, 0.05, 1)[:, None], crack[:, None]], 1).astype(F32)
    return go


def grow(img, have, turns):
    """Fill the space between the islands with the colours at their rim"""
    for _ in range(turns):
        if have.all():
            break
        s, k = np.zeros_like(img), np.zeros(have.shape, F32)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)):
            h = np.roll(have, d, ax)
            s += np.roll(img, d, ax) * h[..., None]
            k += h
        new = ~have & (k > 0)
        img[new] = s[new] / k[new][:, None]
        have = have | new
    img[~have] = img[have][::97].mean(0)
    return img


def pictures(rocks, obs):
    n = RES * SS
    img, have = np.zeros((n * n, 9), F32), np.zeros(n * n, bool)
    for r, ob in zip(rocks, obs):
        t = time.time()
        at, P, N, T, S = raster(ob, n)
        area = sum(q.area for q in ob.data.polygons)
        px = math.sqrt(area / max(1, len(at)))
        img[at] = many(shade(r, px), np.concatenate([P, N, T, S[:, None]], 1))
        have[at] = True
        print("[ROCK] %s: %d texels, %.0f per m, %.0f s" % (r.name, len(at) // SS ** 2, 1 / px / SS, time.time() - t))
    print("[ROCK] used part of the picture %.2f" % have.mean())
    img, have = img.reshape(n, n, 9), have.reshape(n, n)
    ok = have & (img[..., 8] < 0.3)
    mean = (img[ok][:, :3].mean(0)) ** (1 / 2.2) * 255
    img[~have] = 0
    if SS == 2:
        w = have.astype(F32)
        img = sum(img[a::2, b::2] * w[a::2, b::2, None] for a in (0, 1) for b in (0, 1))
        w = sum(w[a::2, b::2] for a in (0, 1) for b in (0, 1))
        have = w > 0
        img[have] /= w[have][:, None]
    img = grow(img, have, 14)
    v = nrm(img[..., 3:6].reshape(-1, 3)).reshape(RES, RES, 3)
    print("[ROCK] stone colour away from the cracks (sRGB)", mean.round())
    save_png("T_BreakRock_BC", np.clip(img[..., :3], 0, 1) ** (1 / 2.2), True, TEX)
    save_png("T_BreakRock_N", np.stack([v[..., 0], -v[..., 1], v[..., 2]], -1) * 0.5 + 0.5, False, TEX)        # DirectX
    save_png("T_BreakRock_ORM", img[..., 6:9], False, TEX)


def detail():
    """Grain for the last metre: 512 texels, laid many times over the UV map"""
    n = 512
    h = 0.9 * fnoise(n, 0.9, 6, 256, 1) + 0.5 * fnoise(n, 0.2, 40, 256, 2)
    pit = sm(fnoise(n, 0.6, 14, 90, 3), 1.2, 2.2)
    h = h - 2.6 * pit
    dx, dy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.16, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.16
    ln = np.sqrt(dx * dx + dy * dy + 1)
    grain = np.clip(0.42 + 0.085 * h, 0.05, 0.72)
    rng = np.random.default_rng(8)
    s = np.zeros((n, n), F32)
    for x, y, a in zip(rng.integers(n, size=420), rng.integers(n, size=420), rng.uniform(0.5, 1, 420)):
        s[y, x] = a
        if a > 0.8:
            s[y, (x + 1) % n] = s[(y + 1) % n, x] = a * 0.9
    s = np.clip(blur(s, 0.6) * 2.2, 0, 1)
    save_png("T_BreakRock_Detail", np.stack([-dx / ln * 0.5 + 0.5, dy / ln * 0.5 + 0.5, np.maximum(grain, s)], -1), False, TEX)


# ---------------------------------------------------------------------------------------------------------------------
# collision, export, pictures to look at
# ---------------------------------------------------------------------------------------------------------------------
def hulls(r, ob):
    """Simple closed bodies round the rock: S and M one, L one per big slab (the small one on top or in front joins its neighbour)"""
    if r.name == "Shards":
        return []
    p = np.array([v.co for v in ob.data.vertices], F32)
    if r.name[0] == "L":
        a, c, _ = r.parts(p)
        who = r.lump[np.maximum(a, c).argmin(1)]
        sets = [p[who == 0], p[who == 1], p[who >= 2]] if r.name == "L2" else [p[(who == 0)], p[(who == 1) | (who == 3)], p[who == 2]]
        if r.name == "L2":
            sets = [p[who == 0], p[(who == 1)], p[who == 2]]                       # the chunk in front lies almost inside the lower slab
            sets[0] = p[(who == 0) | (who == 3)]
    else:
        sets = [p]
    out = []
    for i, s in enumerate(sets):
        d = []
        for k in range(34):                                                        # the farthest points in 34 directions
            z = 1 - 2 * (k + 0.5) / 34
            q = math.sqrt(1 - z * z)
            d.append((q * math.cos(2.39996 * k), q * math.sin(2.39996 * k), z))
        ids = sorted(set((s @ np.array(d, F32).T).argmax(0).tolist()))
        bm = bmesh.new()
        for j in ids:
            bm.verts.new(s[j])
        res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
        bmesh.ops.delete(bm, geom=list({g for g in res["geom_interior"] + res["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new("UCX_%s_%02d" % (ob.name, i))
        bm.to_mesh(me)
        bm.free()
        h = bpy.data.objects.new(me.name, me)
        bpy.context.scene.collection.objects.link(h)
        out.append(h)
        print("[ROCK]   hull %s: %d points" % (h.name, len(me.vertices)))
    return out


def export(ob, hull):
    bpy.ops.object.select_all(action="DESELECT")
    for o in [ob] + hull:
        o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


def material():
    m = bpy.data.materials.new("M_BreakRock")
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")

    def img(name, srgb):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(os.path.join(TEX, name + ".png"))
        t.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        return t.outputs[0]
    nt.links.new(img("T_BreakRock_BC", True), b.inputs["Base Color"])
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(img("T_BreakRock_ORM", False), sep.inputs[0])
    nt.links.new(sep.outputs[1], b.inputs["Roughness"])
    sn, inv, com, nm = (nt.nodes.new(x) for x in ("ShaderNodeSeparateColor", "ShaderNodeInvert", "ShaderNodeCombineColor", "ShaderNodeNormalMap"))
    nt.links.new(img("T_BreakRock_N", False), sn.inputs[0])
    nt.links.new(sn.outputs[1], inv.inputs["Color"])
    for s, i in ((sn.outputs[0], 0), (inv.outputs[0], 1), (sn.outputs[2], 2)):
        nt.links.new(s, com.inputs[i])
    nt.links.new(com.outputs[0], nm.inputs["Color"])
    nt.links.new(nm.outputs[0], b.inputs["Normal"])
    return m


def look(obs):
    """Lamp light in the dark, from the eyes of a player"""
    sc = bpy.context.scene
    place = {"S1": (-2.2, -0.9), "S2": (-1.1, -1.2), "M1": (-2.3, 0.6), "M2": (0.05, 0.1), "L1": (2.1, 0.5), "L2": (5.0, 0.7), "Shards": (0.3, -1.4)}
    for ob in obs:
        x, y = place[ob.name.split("_")[-1]]
        ob.location = (x, y, 0)
    dark = bpy.data.materials.new("dark")
    dark.use_nodes = True
    b = next(x for x in dark.node_tree.nodes if x.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value = (0.045, 0.045, 0.05, 1), 0.8
    for loc, rot in (((0, 0, 0), (0, 0, 0)), ((0, 2.2, 0), (math.pi / 2, 0, 0))):
        bpy.ops.mesh.primitive_plane_add(size=40, location=loc, rotation=rot)
        bpy.context.object.data.materials.append(dark)
    lamp = bpy.data.lights.new("lamp", "SPOT")
    lamp.energy, lamp.color, lamp.spot_size, lamp.spot_blend, lamp.shadow_soft_size = 420, (1, 0.92, 0.74), math.radians(72), 0.6, 0.02
    lo = bpy.data.objects.new("lamp", lamp)
    cam = bpy.data.cameras.new("c")
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(lo)
    sc.collection.objects.link(co)
    sc.camera = co
    sc.render.engine = "CYCLES"
    kit._gpu(sc)
    sc.cycles.samples, sc.cycles.use_denoising = 64, True
    sc.view_settings.view_transform = "Standard"
    os.makedirs(PREVIEW, exist_ok=True)
    for name, eye, to, lens, size in (("small", (-1.2, -4.4, 1.65), (-1.2, 0, 0.45), 24, (1500, 860)), ("large", (3.4, -4.0, 1.7), (3.4, 0.5, 0.95), 24, (1500, 860)),
                                      ("near", (0.0, -1.75, 1.4), (0.05, 0.1, 0.5), 26, (1300, 900))):
        co.location, cam.lens = eye, lens
        co.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        lo.location = Vector(eye) + Vector((0.05, 0, 0.12))
        lo.rotation_euler = co.rotation_euler
        lamp.energy = 420 if name != "near" else 130
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = os.path.join(PREVIEW, "g43_blender_%s.png" % name)
        bpy.ops.render.render(write_still=True)
    for ob in obs:
        ob.location = (0, 0, 0)


def main():
    t0 = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    os.makedirs(TEX, exist_ok=True)
    rocks = [Rock(n) for n in ROCKS]
    obs = [low_mesh(r) for r in rocks]
    print("[ROCK] meshes %.0f s" % (time.time() - t0))
    unwrap(rocks, obs)
    pictures(rocks, obs)
    detail()
    m = material()
    for r, ob in zip(rocks, obs):
        ob.data.materials.clear()
        ob.data.materials.append(m)
        export(ob, hulls(r, ob))
    if "save" in ARGS:
        os.makedirs(os.path.join(kit.ROOT, "Tools", "Blender", "Work"), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(kit.ROOT, "Tools", "Blender", "Work", "break_rocks_g43.blend"))
    if "look" in ARGS:
        for o in bpy.data.objects:
            if o.name.startswith("UCX_"):
                o.hide_render = True
        look(obs)
    print("[ROCK] done %.0f s" % (time.time() - t0))


if __name__ == "__main__":
    main()
