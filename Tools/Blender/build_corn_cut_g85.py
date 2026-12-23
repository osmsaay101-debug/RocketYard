"""
G-85: a corn cluster of the field after the sickle: what stays and what falls, and the scraps that fly.

  SM_Farm_CornStubble   the foot of SM_Farm_DenseCornCluster: the same five stalks at the same places, same origin; LOD0 .. 1
  SM_Farm_CornCutTop    all of the cluster above the cut, its origin on the cluster's axis at the height of the cut (CUT); LOD0 .. 2
  SM_Farm_CornShred     a torn scrap of a leaf, 9 cm long, for the effect; SM_Farm_CornChip a crumb of the stalk, 2 cm

  blender --background --factory-startup --python Tools/Blender/build_corn_cut_g85.py

The cluster is read from its own FBX (G-35) and keeps its picture: everything here lies on T_Farm_DenseCornCluster_*. One slot, M_Farm_CornCut
(Tools/UE5/import_corn_cut_g85.py). Vertex colours: R = 1 a fresh cut face (there G = 0 the pith .. 1 the skin), B = 1 a crumb of soil,
G = brightness on all the rest. The normals do not lean to the sky as the cluster's do: the material does that, so a lying plant is lit right.
Lengths in metres. The field sets its clusters 4 cm into the ground and scales them 1.12-1.42 across and 0.72-0.86 in height: CUT x 0.79 - 4 cm = 14 cm.
"""
import math
import os
from collections import defaultdict

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "MapOverhaul", "Farm")
CUT, SOIL, TAU = 0.228, 0.051, 2 * math.pi
rng = np.random.default_rng(85)
unit = lambda v: np.asarray(v, float) / max(np.linalg.norm(v), 1e-9)


class Mesh:
    def __init__(self):
        self.p, self.f, self.uv, self.c = [], [], [], []

    def add(self, pts, faces, uvs, cols, sky=False):
        """uvs, cols: one for each point; sky: leaves show their upper side to the sky"""
        b = len(self.p)
        if sky:
            q = [np.array([pts[i] for i in f], float) for f in faces]
            if sum(np.cross(t[1] - t[0], t[2] - t[0])[2] for t in q) < 0:
                faces = [tuple(f)[::-1] for f in faces]
        self.p += [tuple(map(float, q)) for q in pts]
        for f in faces:
            self.f.append([b + i for i in f])
            self.uv += [uvs[i] for i in f]
            self.c += [cols[i] for i in f]

    def tris(self):
        return sum(len(f) - 2 for f in self.f)

    def save(self, name, drop=0.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x, y, z - drop) for x, y, z in self.p], [], self.f)
        uv, col = me.uv_layers.new(name="UVMap"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        for i, (t, c) in enumerate(zip(self.uv, self.c)):
            uv.data[i].uv = t
            col.data[i].color = (*c, 1.0)
        me.shade_smooth()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.materials.append(bpy.data.materials.get("CornCut") or bpy.data.materials.new("CornCut"))
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        ob.modifiers.new("t", "TRIANGULATE").keep_custom_normals = True
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR")
        a = np.array(self.p) * 100
        print("VV %s: %d triangles, cm %s .. %s" % (name, self.tris(), (a.min(0) - (0, 0, drop * 100)).round(1), (a.max(0) - (0, 0, drop * 100)).round(1)))


# -- the standing cluster, taken apart ---------------------------------------------------------------------------------
def parts():
    """its pieces by their number of triangles: 44 stalks and ears, 22 leaves, 4 tassels and silk. A piece = faces of (points, uvs)"""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, "SM_Farm_DenseCornCluster.fbx"))
    ob = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    me, M = ob.data, np.array(ob.matrix_world)
    P = np.array([v.co for v in me.vertices]) @ M[:3, :3].T + M[:3, 3]
    up = list(range(len(P)))

    def root(a):
        while up[a] != a:
            up[a] = up[up[a]]
            a = up[a]
        return a
    for e in me.edges:
        up[root(e.vertices[0])] = root(e.vertices[1])
    islands, uv = defaultdict(list), me.uv_layers[0].data
    for q in me.polygons:
        islands[root(q.vertices[0])].append((list(q.vertices), [np.array(uv[i].uv) for i in q.loop_indices]))
    out = defaultdict(list)
    for faces in islands.values():
        out[sum(len(f) - 2 for f, _ in faces)].append(faces)
    bpy.data.objects.remove(ob)
    return P, out


def leaf_rows(P, faces):
    """a leaf from its foot to its tip: 6 rows of (left, middle, right) and the tip; and its picture.
    The atlas is cut into islands: the halves of a leaf lie side by side only for a few rows, elsewhere each half (or the tip) has a place of its own.
    Only the longest stretch where both halves hang together is used, drawn out over the whole leaf: its ribs run along the leaf, so that is not seen.
    -> rows, tip, look(t, side): the picture's place at t = 0 (tip) .. 1 (foot), side 0 left, 1 middle, 2 right"""
    tri, quad = [f for f in faces if len(f[0]) == 3], [f for f in faces if len(f[0]) == 4]
    mid = set(tri[0][0]) & set(tri[1][0])
    tip = next(v for v in mid if not any(v in f for f, _ in quad))
    at = lambda f, v: f[1][f[0].index(v)]
    halves, edge = [], []
    for t in tri:                                                                                # each half from the tip down: ((outer, middle) at its near end, at its far end)
        o, m = next(v for v in t[0] if v not in mid), next(v for v in mid if v != tip)
        verts, seq, left = [(o, m)], [((at(t, tip), at(t, tip)), (at(t, o), at(t, m)))], list(quad)
        while True:
            f = next((f for f in left if o in f[0] and m in f[0]), None)
            if f is None:
                break
            left = [g for g in left if g is not f]
            i, j = f[0].index(m), f[0].index(o)
            step = -1 if (i + 1) % 4 == j else 1                                                 # away from the row's edge
            m2, o2 = f[0][(i + step) % 4], f[0][(j - step) % 4]
            seq.append(((at(f, o), at(f, m)), (at(f, o2), at(f, m2))))
            o, m = o2, m2
            verts.append((o, m))
        halves.append(seq)
        edge.append(verts)
    rows = [(a[0], a[1], b[0]) for a, b in zip(*edge)]
    same = lambda a, b: np.allclose(a, b, atol=2e-3)
    A, B = halves
    joined = [same(a[0][1], b[0][1]) and same(a[1][1], b[1][1]) for a, b in zip(A, B)]           # do the halves share their midrib here?
    runs = []
    for i in range(len(A)):
        for j in range(i, len(A)):
            if not joined[j] or (j > i and not all(same(h[j - 1][1], h[j][0]) for h in halves)):
                break
            runs.append((j - i, -i, j))
    long, i, j = max(runs)
    i = -i
    pic = [(A[i][0][0], A[i][0][1], B[i][0][0])] + [(A[k][1][0], A[k][1][1], B[k][1][0]) for k in range(i, j + 1)]
    n = len(pic) - 1

    def look(t, side):
        q = float(np.clip(t, 0, 1)) * n
        k = min(int(q), n - 1)
        return pic[k][side] + (pic[k + 1][side] - pic[k][side]) * (q - k)
    return [[P[v] for v in r] for r in rows][::-1], P[tip], look


def stalk_rings(P, faces):
    """rings from the ground up, corners one after the other"""
    vs = sorted({v for f, _ in faces for v in f}, key=lambda v: P[v][2])
    rings = []
    for v in vs:
        if rings and abs(P[v][2] - P[rings[-1][0]][2]) < 0.05:
            rings[-1].append(v)
        else:
            rings.append([v])
    order = next(f for f, _ in faces if len(f) == 6 and P[f[0]][2] < 0.2)
    at = [P[v] for v in order]
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip([p - at[0] for p in at], [p - at[0] for p in at[1:] + at[:1]])) < 0:
        order = order[::-1]                                                                      # round to the left, seen from above
    ups = {}                                                                                     # the corner above each corner
    for f, _ in faces:
        if len(f) == 4:
            for i in range(4):
                a, b = f[i], f[(i + 1) % 4]
                if abs(P[a][2] - P[b][2]) > 0.05:
                    lo, hi = (a, b) if P[a][2] < P[b][2] else (b, a)
                    ups[lo] = hi
    out = [list(order)]
    while out[-1][0] in ups:
        out.append([ups[v] for v in out[-1]])
    return out


P, PIECES = parts()
STALKS = [f for f in PIECES[44] if min(P[v][2] for q, _ in f for v in q) < 0.1]
EARS = [f for f in PIECES[44] if min(P[v][2] for q, _ in f for v in q) > 0.5]
LEAVES = [leaf_rows(P, f) for f in PIECES[22]]
GOLD = PIECES[4]
STALKS.sort(key=lambda f: round(P[f[0][0][0]][0] * 7 + P[f[0][0][0]][1], 3))
print("VV cluster: %d stalks, %d ears, %d leaves, %d golden pieces, %d triangles" % (
    len(STALKS), len(EARS), len(LEAVES), len(GOLD), sum(len(q) - 2 for g in PIECES.values() for f in g for q, _ in f)))

# one sweep of the blade: every stalk is cut slantwise, nearly the same way
CUTS = []
for i in range(len(STALKS)):
    turn, lean = 0.5 + rng.uniform(-0.45, 0.45), math.radians(rng.uniform(27, 39))
    CUTS.append((unit((math.sin(lean) * math.cos(turn), math.sin(lean) * math.sin(turn), math.cos(lean))), CUT + rng.uniform(-0.014, 0.014)))


def skin(faces, lo, hi):
    """the picture's strip of one side of the stalk that has the lowest foot: (left, right) at the ring lo and hi"""
    best = None
    for f, uv in faces:
        z = [P[v][2] for v in f]
        if len(f) == 4 and min(z) < lo + 0.1 and max(z) > hi - 0.1:
            i = next(k for k in range(4) if z[k] < min(z) + 0.05 and z[(k + 1) % 4] < min(z) + 0.05)
            q = [uv[(i + k) % 4] for k in range(4)]                                              # low, low, high, high
            if best is None or q[0][0] > best[0][0]:
                best = q
    return best


def cap(m, ring, centre, n, down, slivers, seed):
    """the pale cut face, a little hollow, with torn fibres of the skin at its rim"""
    r = np.random.default_rng(seed)
    side = unit(np.cross(n, (0.3, 1, 0)))
    fwd = np.cross(n, side)
    place = lambda p: (float((p - centre) @ side) * 20, float((p - centre) @ fwd) * 20)          # 1 on the picture = 5 cm
    pts, k = list(ring) + [centre - n * 0.002 * (-1 if down else 1)], len(ring)
    f = [(i, (i + 1) % k, k) for i in range(k)]
    m.add(pts, [t[::-1] for t in f] if down else f, [place(p) for p in pts], [(1.0, 1.0, 0.0)] * k + [(1.0, 0.0, 0.0)])
    for _ in range(slivers):
        i = int(r.integers(k))
        a, b = ring[i], ring[(i + 1) % k]
        q, w = a + (b - a) * r.uniform(0.2, 0.5), (b - a) * r.uniform(0.28, 0.45)
        out = unit(q - centre) * r.uniform(0.004, 0.014)
        tip = q + w * 0.5 + out + np.array((0, 0, -1 if down else 1)) * r.uniform(0.018, 0.038)
        m.add([q, q + w, tip], [(0, 1, 2)], [place(q), place(q + w), place(tip)], [(1.0, 0.86, 0.0), (1.0, 0.86, 0.0), (1.0, 0.35, 0.0)])


def ring_at(faces_rings, z):
    """the stalk's corners at a height"""
    for lo, hi in zip(faces_rings, faces_rings[1:]):
        if P[hi[0]][2] >= z:
            t = [(z - P[a][2]) / (P[b][2] - P[a][2]) for a, b in zip(lo, hi)]
            return np.array([P[a] + (P[b] - P[a]) * q for a, b, q in zip(lo, hi, t)])


def on_plane(rings, n, z):
    """the corners where the cut goes through the stalk, and the middle of the cut"""
    r = ring_at(rings, z)
    c = r.mean(0)
    out = []
    for i, v in enumerate(r):
        d = unit(ring_at(rings, z + 0.1)[i] - v)
        out.append(v + d * (((c - v) @ n) / (d @ n)))
    return np.array(out), c


def tube(m, rows, vs, strip, bright):
    """rows of corners -> sides; every side shows the same strip of the stalk's picture. vs: how far up the strip each row lies, 0 .. 1 (a number or one per corner)"""
    k = len(rows[0])
    for (a, va, ga), (b, vb, gb) in zip(zip(rows, vs, bright), zip(rows[1:], vs[1:], bright[1:])):
        va, vb = np.broadcast_to(va, k), np.broadcast_to(vb, k)
        for i in range(k):
            j = (i + 1) % k
            pic = lambda side, v: tuple(strip[0 + side] + ((strip[3] if side == 0 else strip[2]) - strip[0 + side]) * v)
            m.f.append([len(m.p) + q for q in range(4)])
            m.p += [tuple(map(float, q)) for q in (a[i], a[j], b[j], b[i])]
            m.uv += [pic(0, va[i]), pic(1, va[j]), pic(1, vb[j]), pic(0, vb[i])]
            m.c += [(0.0, ga, 0.0)] * 2 + [(0.0, gb, 0.0)] * 2


def weld(m):
    """points that lie on each other become one, but a cut face keeps its own rim"""
    key, new, move = {}, [], []
    of = {}
    n = 0
    for f in m.f:
        for i in f:
            of[i] = m.c[n][0] > 0.5
            n += 1
    for i, p in enumerate(m.p):
        k = (round(p[0], 5), round(p[1], 5), round(p[2], 5), of.get(i, False))
        if k not in key:
            key[k] = len(new)
            new.append(p)
        move.append(key[k])
    m.p, m.f = new, [[move[i] for i in f] for f in m.f]


def blade(m, path, wide, side, look, t0, t1, fold=0.25, torn=0.0, g0=1.0, g1=1.0, mid=True):
    """a piece of a leaf along a path; t0 .. t1 the part of the picture it shows (0 = the leaf's tip); torn: its far end is ripped"""
    pts, uvs, cols, k = [], [], [], 3 if mid else 2
    n = len(path)
    for i, (p, w, s) in enumerate(zip(path, wide, side)):
        d = unit(np.subtract(path[min(i + 1, n - 1)], path[max(i - 1, 0)]))
        up = unit(np.cross(d, s))
        up = up if up[2] >= 0 else -up
        t, g = t0 + (t1 - t0) * i / (n - 1), g0 + (g1 - g0) * i / (n - 1)
        for j in ((0, 1, 2) if mid else (0, 2)):
            q = np.array(p) + np.array(s) * w * 0.5 * (j - 1) + (up * w * fold * 0.5 if j != 1 else 0)
            if i == n - 1 and torn:
                q = q + d * torn * (1.0, -0.5, 0.45)[j]
            pts.append(q)
            uvs.append(tuple(look(t, j)))
            cols.append((0.0, g, 0.0))
    m.add(pts, [(k * i + j, k * i + j + 1, k * (i + 1) + j + 1, k * (i + 1) + j) for i in range(n - 1) for j in range(k - 1)], uvs, cols, True)


def soil(m, at, size, seed, sides):
    """a crumb of earth: a small lump without a floor"""
    r = np.random.default_rng(seed)
    a = np.sort((np.arange(sides) + r.uniform(-0.25, 0.25, sides)) * TAU / sides)
    rim = [np.array((math.cos(q) * size * r.uniform(0.8, 1.2), math.sin(q) * size * r.uniform(0.8, 1.2), -0.25 * size)) + at for q in a]
    top = np.array((r.uniform(-0.3, 0.3) * size, r.uniform(-0.3, 0.3) * size, size * r.uniform(0.75, 1.15))) + at
    g = r.uniform(0.62, 1.0)
    uv = [(r.uniform(0, 1), r.uniform(0, 1)) for _ in range(sides + 1)]
    m.add(rim + [top], [(i, (i + 1) % sides, sides) for i in range(sides)], uv, [(0.0, 0.55 * g, 1.0)] * sides + [(0.0, g, 1.0)])


# -- what stays --------------------------------------------------------------------------------------------------------
def stubble(name, far):
    m = Mesh()
    for i, (faces, (n, z)) in enumerate(zip(STALKS, CUTS)):
        rings = stalk_rings(P, faces)
        top, c = on_plane(rings, n, z)
        strip, high = skin(faces, 0.0, 0.9), P[rings[1][0]][2]
        rows = [np.array([P[v] for v in rings[0]])]
        if not far:                                                                              # a knuckle, where the picture has its pale band
            knot = ring_at(rings, 0.118)
            mid = knot.mean(0)
            rows += [mid + (knot - mid) * 1.17, ring_at(rings, 0.142)]
        rows.append(top)
        if far:
            rows, top = [r[[0, 2, 3, 5]] for r in rows], top[[0, 2, 3, 5]]
        tube(m, rows, [np.clip((r[:, 2] + 0.02) / (high + 0.02), 0, 1) for r in rows], strip, [0.5] + [0.86] * (len(rows) - 2) + [1.0])
        cap(m, top, c, n, False, 0 if far else 3, 300 + i)
    feet = [np.array([P[v] for v in stalk_rings(P, f)[0]]).mean(0) for f in STALKS]
    r = np.random.default_rng(852)
    look = lambda i: LEAVES[(7 * i + 2) % len(LEAVES)][2]
    for i in range(7):                                                                           # torn leaves: three still hang on a stalk's foot, the others lie there
        foot, a = feet[(2 * i + 1) % 5], TAU * (i * 0.381966 + 0.13)
        out, s = np.array((math.cos(a), math.sin(a), 0)), np.array((-math.sin(a), math.cos(a), 0))
        hang, long, w, curve = i < 3, r.uniform(0.17, 0.26), r.uniform(0.066, 0.092), r.uniform(-0.05, 0.05)
        torn, dark = r.uniform(0.02, 0.04), r.uniform(0.72, 0.95)
        if hang:
            z = (0.115, 0.165, 0.100)[i]
            path = [foot + out * 0.020 + (0, 0, z), foot + out * (0.02 + 0.45 * long) + (0, 0, z + 0.045), foot + out * (0.02 + long) + s * curve + (0, 0, SOIL + 0.040)]
            wide = (0.55 * w, w, 0.72 * w)
        else:
            q = foot + out * r.uniform(0.05, 0.13)
            path = [q + (0, 0, SOIL + 0.014), q + out * long * 0.5 + s * curve + (0, 0, SOIL + r.uniform(0.045, 0.070)), q + out * long + s * curve * 2.4 + (0, 0, SOIL + 0.022)]
            wide = (0.70 * w, w, 0.62 * w)
        if far and i not in (0, 3, 4):
            continue
        t = r.uniform(0.35, 0.55)
        if far:
            blade(m, [path[0], path[2]], (w, w), (s, s), look(i), t, t + 0.4, mid=False, g0=dark, g1=dark)
        else:
            blade(m, path, wide, (s, s, s), look(i), t, t + 0.45, 0.30, torn, 0.7 * dark, dark)
    if not far:
        for i in range(13):
            foot, a = feet[i % 5], TAU * (i * 0.381966 + 0.31)
            d = 0.035 + 0.075 * ((i * 0.618) % 1)
            soil(m, foot + np.array((math.cos(a) * d, math.sin(a) * d, SOIL - foot[2])), (0.011, 0.018, 0.014, 0.024)[i % 4], 900 + i, 5)
    weld(m)
    m.save(name)


# -- what falls --------------------------------------------------------------------------------------------------------
def top_part(name, lod):
    m = Mesh()
    for i, (faces, (n, z)) in enumerate(zip(STALKS, CUTS)):
        rings = stalk_rings(P, faces)
        cut, c = on_plane(rings, n, z)
        strips = [skin(faces, 0.0, 0.9), skin(faces, 0.92, 1.9), skin(faces, 1.94, 2.6)]
        rows = [cut] + [np.array([P[v] for v in q]) for q in rings[1:]]
        pick = (range(6), (0, 2, 4), (0, 3))[lod]
        if lod:
            rows, cut = [rows[0], rows[-1]], cut[list(pick)]
        rows = [q[list(pick)] for q in rows]
        if lod == 2:                                                                             # one flat band
            rows = [q.mean(0) + (q - q.mean(0)) * 1.15 for q in rows]
        if lod == 0:
            foot = P[rings[0][0]][2]
            v0 = np.clip((cut[:, 2] - foot) / (P[rings[1][0]][2] - foot), 0, 1)
            for k in range(3):
                tube(m, rows[k:k + 2], [v0 if k == 0 else 0.0, 1.0], strips[k], (1.0, 1.0))
        elif lod == 1:
            tube(m, rows, [0.3, 1.0], strips[1], (1.0, 1.0))
        else:
            a, b = rows
            q = strips[1]
            m.add([a[0], a[1], b[1], b[0]], [(0, 1, 2, 3)], [tuple(t) for t in q], [(0.0, 1.0, 0.0)] * 4)
        if lod < 2:
            cap(m, cut, c, n, True, 2 if lod == 0 else 0, 400 + i)
    for i, (rows, tip, look) in enumerate(LEAVES):                                               # rows 0 (foot) .. 5, then the tip
        if lod == 2 and i % 5 in (1, 3):
            continue
        keep = ((0, 2, 4), (0, 3), (1, 3))[lod]
        fat = (1.0, 1.10, 1.45)[lod]
        pts, uvs = [], []
        sides = (0, 1, 2) if lod == 0 else (0, 2)
        for r in keep:
            mid = (rows[r][0] + rows[r][2]) / 2
            for s in sides:
                pts.append(rows[r][s] if s == 1 else mid + (rows[r][s] - mid) * (fat if r else 1.0))
                uvs.append(tuple(look(1 - r / 6, s)))
        k, n = len(sides), len(keep)
        f = [(k * a + j, k * a + j + 1, k * (a + 1) + j + 1, k * (a + 1) + j) for a in range(n - 1) for j in range(k - 1)]
        pts.append(tip)
        uvs.append(tuple(look(0.0, 1)))
        f += [(k * (n - 1) + j, k * (n - 1) + j + 1, k * n) for j in range(k - 1)]
        if lod == 2:                                                                             # one long triangle
            f = [(0, 1, k * n)]
        m.add(pts, f, uvs, [(0.0, 1.0, 0.0)] * len(pts), True)
    if lod < 2:
        for faces in EARS:
            for f, uv in faces:
                if len(f) == 4:
                    if lod == 1:
                        continue
                    m.add([P[v] for v in f], [range(4)], [tuple(t) for t in uv], [(0.0, 1.0, 0.0)] * 4)
            if lod == 1:                                                                         # two crossing flat pieces are enough
                ends = [f for f in faces if len(f[0]) == 6]
                lo, hi = sorted((np.array([P[v] for v in f]).mean(0) for f, _ in ends), key=lambda p: p[2])
                strip = next(uv for f, uv in faces if len(f) == 4)
                for s in (np.array((0.030, 0, 0)), np.array((0, 0.030, 0))):
                    mid = lo + (hi - lo) * 0.45
                    m.add([lo, mid + s, hi, mid - s], [(0, 1, 2, 3)], [tuple(t) for t in strip], [(0.0, 1.0, 0.0)] * 4)
    seen, count = set(), 0
    for faces in GOLD:
        c = tuple(np.round(np.mean([P[v] for f, _ in faces for v in f], 0), 3))
        silk = c[2] < 2.0
        if c in seen or (silk and lod):
            continue
        seen.add(c)
        count += 1
        if lod == 2 and count % 2:
            continue
        # two quads one after the other: the outer one runs to a point
        (fa, ua), (fb, ub) = faces
        shared = set(fa) & set(fb)
        if len(shared) != 2:                                                                     # its halves lie side by side
            for f, uv in faces:
                m.add([P[v] for v in f], [range(len(f))], [tuple(t) for t in uv], [(0.0, 1.0, 0.0)] * len(f))
            continue
        far_ = max((fa, ua), (fb, ub), key=lambda q: np.linalg.norm(np.mean([P[v] for v in q[0] if v not in shared], 0) - np.mean([P[v] for v in q[0]], 0)) + (0 if silk else 1e-6)
                   + 10 * np.mean([P[v][2] for v in q[0]]))
        near = (fb, ub) if far_[0] is fa else (fa, ua)
        ends = [v for v in far_[0] if v not in shared]
        pin, puv = np.mean([P[v] for v in ends], 0), np.mean([far_[1][far_[0].index(v)] for v in ends], 0)
        a, b = [v for v in far_[0] if v in shared]
        if lod == 0:
            m.add([P[v] for v in near[0]], [range(4)], [tuple(t) for t in near[1]], [(0.0, 1.0, 0.0)] * 4)
        else:                                                                                    # one triangle from its foot
            low = [v for v in near[0] if v not in shared]
            mid = (P[a] + P[b]) / 2
            m.add([mid + (P[a] - mid) * 1.4, mid + (P[b] - mid) * 1.4, np.mean([P[v] for v in low], 0)], [(0, 1, 2)], [tuple(far_[1][far_[0].index(a)]), tuple(far_[1][far_[0].index(b)]), tuple(puv)],
                  [(0.0, 1.0, 0.0)] * 3)
        m.add([P[a], P[b], pin], [(0, 1, 2)], [tuple(far_[1][far_[0].index(a)]), tuple(far_[1][far_[0].index(b)]), tuple(puv)], [(0.0, 1.0, 0.0)] * 3)
    weld(m)
    m.save(name, CUT)


# -- what flies --------------------------------------------------------------------------------------------------------
def scraps():
    m = Mesh()
    look = LEAVES[2][2]
    n = 4                                                                                        # a curled, ragged scrap; x = along the leaf, its middle in the origin
    path = [np.array((0.030 * (i - 1.5), 0.004 * math.sin(2.2 * i), 0.010 * math.cos(1.5 * (i - 1.5)) - 0.006)) for i in range(n)]
    y = np.array((0.0, 1.0, 0.0))
    side = [unit(y + np.array((0.0, 0.0, 0.35 * (i - 1.5)))) for i in range(n)]
    blade(m, path, (0.016, 0.036, 0.033, 0.020), side, look, 0.45, 0.85, 0.35, 0.014, 0.85, 1.0)
    m.save("SM_Farm_CornShred")
    m = Mesh()                                                                                   # a slice of the stalk: skin on one side, pale pith on the other
    faces = STALKS[0]
    strip = skin(faces, 0.0, 0.9)
    a = np.array([(-0.010, -0.005, 0.0), (0.009, -0.006, 0.001), (0.011, 0.004, -0.001), (-0.006, 0.006, 0.001)])
    ridge = np.array([(-0.004, 0.0, 0.0045), (0.005, 0.0, 0.0040)])
    pic = lambda q: tuple(strip[0] + (strip[1] - strip[0]) * (q[1] * 60 + 0.5) + (strip[3] - strip[0]) * (0.35 + q[0] * 3))
    m.add([*a, *ridge], [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)], [pic(q) for q in [*a, *ridge]], [(0.0, 1.0, 0.0)] * 6)
    m.add(a, [(3, 2, 1, 0)], [(q[0] * 20, q[1] * 20) for q in a], [(1.0, 0.75, 0.0)] * 4)
    m.save("SM_Farm_CornChip")


stubble("SM_Farm_CornStubble", False)
stubble("SM_Farm_CornStubble_LOD1", True)
for lod in range(3):
    top_part("SM_Farm_CornCutTop" + ("_LOD%d" % lod if lod else ""), lod)
scraps()
