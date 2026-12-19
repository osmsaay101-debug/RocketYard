"""
The rock of the mine (G-37): cave hall, crystal chamber, tunnel, entrance, pillars, boulders, stalagmites, rubble.

The old low models in SourceArt/Art/Cave stay the measure: the shells get a finer surface with ledges and breaks (walls move a
few centimetres, floors hardly), every old lump becomes a chiselled boulder of the same size. Timber of the hall, the tunnel and
the entrance comes from build_mine_g37_timber.py (run that first). The old shapes go to <mesh>_Col.fbx: they stay the collision.
Vertex colour: R = open (1) to hollow (0), G = dry (1) to wet (0), B = 1 bare rock to 0 trodden floor. No UVs needed: the material
places its pictures by world position.

  blender --background --factory-startup --python Tools/Blender/build_mine_g37_rock.py -- [mesh names]
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_mine_g37_common import OUT, WORK, kit  # noqa: E402
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Vector, noise  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

OLD = os.path.join(kit.ROOT, "SourceArt", "Art", "Cave")
# mesh: (longest edge of the shell in m, triangles per lump, air samples to find what can be seen, has timber)
JOBS = {
    "SM_Cave_CentralHall": (1.30, 520, ((-9, 9), (-9, 9), (0.8, 5.0)), True),
    "SM_Cave_CrystalChamber": (1.30, 520, ((-8, 8), (-6, 6), (0.8, 3.4)), False),
    "SM_Cave_TunnelWide": (0.80, 400, ((-4.6, 4.6), (-1.2, 1.2), (0.9, 2.0)), True),
    "SM_Cave_EntrancePortal": (0.75, 560, None, True),
    "SM_Cave_RockPillar": (0.5, 480, None, False),
    "SM_Cave_FloorBoulders": (0.5, 330, None, False),
    "SM_Cave_StalagmiteCluster": (0.5, 420, None, False),
    "SM_Cave_RubbleCollapse": (0.5, 440, None, False),
}


def load(name):
    """-> {material: [islands]}, an island is (vertices in m, faces)"""
    V, F, mat = [], [], ""
    for line in open(os.path.join(OLD, name + ".obj")):
        p = line.split()
        if not p:
            continue
        if p[0] == "v":
            V.append(Vector([float(x) / 100 for x in p[1:4]]))
        elif p[0] == "usemtl":
            mat = p[1]
        elif p[0] == "f":
            F.append(([int(q.split("/")[0]) - 1 for q in p[1:]], mat))
    key, weld = {}, []
    for v in V:
        weld.append(key.setdefault(tuple(round(c, 3) for c in v), len(key)))
    pos = [None] * len(key)
    for v, k in zip(V, weld):
        pos[k] = v
    par = list(range(len(key)))

    def root(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for q, _ in F:
        for a in q[1:]:
            par[root(weld[q[0]])] = root(weld[a])
    out = {}
    for q, m in F:
        out.setdefault(m, {}).setdefault(root(weld[q[0]]), []).append([weld[i] for i in q])
    res = {}
    for m, isl in out.items():
        for fs in isl.values():
            ids = sorted({i for f in fs for i in f})
            at = {i: n for n, i in enumerate(ids)}
            res.setdefault(m, []).append(([pos[i].copy() for i in ids], [[at[i] for i in f] for f in fs if len(set(f)) == len(f)]))
    return res


def fbm(p, f, oct_=4):
    return noise.fractal(p * f, 1.0, 2.0, oct_, noise_basis="PERLIN_ORIGINAL")


def breaks(p, f, seed):
    """Broken planes: every cell has its own depth and tilt, about -1..1"""
    q = p * f + Vector((seed, seed * 1.7, seed * 0.3))
    q += 0.18 * Vector((noise.noise(q * 1.3), noise.noise(q * 1.3 + Vector((9, 2, 4))), noise.noise(q * 1.3 + Vector((3, 8, 1)))))
    _, pts = noise.voronoi(q)
    c = pts[0]
    r = noise.cell_vector(c * 7.31)
    d = q - c
    return (r.x - 0.5) * 0.9 + (r.y - 0.5) * d.x * 1.3 + (r.z - 0.5) * d.y * 1.3 + (r.x - r.y) * d.z * 0.7


def ledge(p):
    """Level beds that stand out by turns"""
    z = p.z * 1.15 + 0.35 * fbm(p, 0.22, 2)
    k = math.floor(z)
    t = z - k
    a, b = noise.cell(Vector((k + 0.5, 3.5, 1.5))), noise.cell(Vector((k + 1.5, 3.5, 1.5)))
    e = min(1.0, max(0.0, (t - 0.82) / 0.18))
    return a + (b - a) * e * e * (3 - 2 * e)


def shell(isl, edge, see, ends=False):
    """One bmesh from the walls, floor and vaults"""
    bm = bmesh.new()
    for vs, fs in isl:
        new = [bm.verts.new(v) for v in vs]
        for f in fs:
            try:
                bm.faces.new([new[i] for i in f])
            except ValueError:
                pass
    bmesh.ops.triangulate(bm, faces=bm.faces[:])

    def split(limit):
        for _ in range(9):
            long = [e for e in bm.edges if e.calc_length() > limit]
            if not long:
                break
            bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3], quad_method="SHORT_EDGE")
    split(2.2)
    if see:                                                                        # nobody can look behind the rock: drop what no spot in the room sees
        bm.normal_update()
        tree = BVHTree.FromBMesh(bm)
        rng, air = random.Random(5), []
        while len(air) < 90:
            p = Vector([rng.uniform(*r) for r in see])
            up, dn = tree.ray_cast(p, Vector((0, 0, 1))), tree.ray_cast(p, Vector((0, 0, -1)))
            if up[0] and dn[0] and up[1].z < 0 and dn[1].z > 0:
                air.append(p)
        kill = []
        for f in bm.faces:
            c = f.calc_center_median()
            spots = [c + f.normal * 0.01] + [c.lerp(v.co, 0.85) + f.normal * 0.01 for v in f.verts]
            if not any((a - s).dot(f.normal) > 0 and (lambda h: h[0] is None or h[3] > (a - s).length - 0.02)(tree.ray_cast(s, (a - s).normalized())) for a in air for s in spots):
                kill.append(f)
        print("[MINE]   unseen faces dropped: %d of %d" % (len(kill), len(bm.faces)))
        bmesh.ops.delete(bm, geom=kill, context="FACES")
    split(edge)
    bmesh.ops.beautify_fill(bm, faces=bm.faces[:], edges=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(1) < 0.05])
    bm.normal_update()
    rim = [v.co.copy() for v in bm.verts if v.is_boundary]
    from mathutils.kdtree import KDTree
    kd = KDTree(max(1, len(rim)))
    for i, c in enumerate(rim):
        kd.insert(c, i)
    kd.balance()
    floor = bm.verts.layers.float.new("floor")
    moves = []
    for v in bm.verts:
        n = v.normal
        fl = max((f.normal.z for f in v.link_faces), default=0)
        fl = min(1.0, max(0.0, (fl - 0.72) / 0.2))
        v[floor] = fl
        wall = 0.26 * (breaks(v.co, 0.42, 3) + 0.5 * breaks(v.co, 0.95, 11)) + 0.20 * (ledge(v.co) - 0.5) + 0.10 * fbm(v.co, 0.7) - 0.05
        wall = max(-0.34, min(0.12, wall))                                         # minus = into the rock
        ground = 0.016 * fbm(v.co, 0.8) - 0.004
        k = min(1.0, kd.find(v.co)[2] / 0.9) if rim else 1.0
        moves.append(n * ((ground * fl) + wall * (1 - fl)) * k * k * (3 - 2 * k))
    for v, m in zip(bm.verts, moves):
        v.co += m
    if see:
        mend(bm, isl, air + [Vector((sx * x, y, z)) for x in (6.2, 8.5) for sx in (1, -1) for y in (-3, 0, 3) for z in (0.6, 2.6)] if ends else air, ends)
    return bm


def mend(bm, isl, eyes, ends):
    """Walls and floor moved apart here and there: where an eye looks out through a crack, a piece of the old surface is set behind it"""
    old = bmesh.new()
    for vs, fs in isl:
        new = [old.verts.new(v) for v in vs]
        for f in fs:
            try:
                old.faces.new([new[i] for i in f])
            except ValueError:
                pass
    bmesh.ops.triangulate(old, faces=old.faces[:])
    for _ in range(4):
        long = [e for e in old.edges if e.calc_length() > 0.7]
        bmesh.ops.subdivide_edges(old, edges=long, cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(old, faces=[f for f in old.faces if len(f.verts) > 3])
    old.normal_update()
    old.faces.ensure_lookup_table()
    floor = bm.verts.layers.float["floor"]
    n, tot, done = 5000, 0, set()
    for turn in range(3):
        a, b, want = BVHTree.FromBMesh(bm), BVHTree.FromBMesh(old), set()
        for k, p in enumerate(eyes):
            for i in range(n):
                z = 1 - 2 * (i + 0.5) / n
                r, t = math.sqrt(1 - z * z), 2.39996323 * i + k * 0.37 + turn
                d = Vector((r * math.cos(t), r * math.sin(t), z))
                if a.ray_cast(p, d, 60)[0] is None:
                    h = b.ray_cast(p, d, 60)
                    if h[0] and h[1].dot(d) < 0:
                        want.add(h[2])
        for i in want - done:
            f = old.faces[i]
            c, flat = f.calc_center_median(), f.normal.z > 0.75
            front = ends and abs(f.normal.x) > 0.8                                 # the end of a tunnel stays a flat ring
            vs = [bm.verts.new(c + (v.co - c) * (1.02 if front else 1.9) - f.normal * (0.03 if flat or front else 0.16)) for v in f.verts]
            for v in vs:
                v[floor] = 1.0 if flat else 0.0
            bm.faces.new(vs)
        tot += len(want - done)
        done |= want
        if not want:
            break
    bm.normal_update()
    print("[MINE]   cracks closed with %d pieces" % tot)


def boulder(vs, fs, tris, seed):
    """A chiselled rock with the size of the old lump"""
    rng = random.Random(seed)
    old = BVHTree.FromPolygons(vs, fs)
    c = sum(vs, Vector()) / len(vs)
    size = max((v - c).length for v in vs)
    cuts = []
    for _ in range(20):
        d = Vector([rng.gauss(0, 1) for _ in range(3)]).normalized()
        sup = max((v - c).dot(d) for v in vs)
        cuts.append((d, sup * rng.uniform(0.72, 0.96)))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        d = v.co.normalized()
        for t in range(8):                                                         # a ray through an edge may slip by: try beside it
            e = (d + Vector((math.sin(t * 2.1), math.cos(t * 1.7), math.sin(t * 3.3))) * 0.004 * t).normalized()
            h = old.ray_cast(c + e * 50, -e)
            if h[0]:
                break
        r = (h[0] - c).length if h[0] else size * 0.5
        for n, s in cuts:
            k = d.dot(n)
            if k > 1e-3:
                r = min(r, s / k)
        p = c + d * r
        q = p + Vector((seed * 3.1, seed, 0))
        v.co = p + d * (0.035 * size * max(-1.2, min(0.6, breaks(q, 1.3 / size, seed))) + 0.022 * size * fbm(q, 2.2 / size, 4) + 0.02 * size * (ledge(q * 2.2) - 0.6))
    return thin(bm, tris)


def column(lumps, tris, segs=56, rows=80):
    """One pillar of grown-together rock from the stacked old lumps: never thicker than they are"""
    trees = [BVHTree.FromPolygons(vs, fs) for vs, fs in lumps]
    every = [v for vs, _ in lumps for v in vs]
    lo, hi = min(v.z for v in every), max(v.z for v in every)
    R = []
    for i in range(rows + 1):
        z = lo + (hi - lo) * i / rows
        row = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            d, best = Vector((math.cos(a), math.sin(a), 0)), 0.55
            for t in trees:
                h = t.ray_cast(Vector((0, 0, z)) + d * 9, -d, 9)
                if h[0]:
                    best = max(best, 9 - h[3])
            row.append(best)
        R.append(row)
    for _ in range(5):                                                             # fill the waists between the lumps
        R = [[max(R[i][k] * 0.97, (R[max(0, i - 3)][k] + R[min(rows, i + 3)][k] + R[i][k - 2] + R[i][(k + 2) % segs]) / 4) for k in range(segs)] for i in range(rows + 1)]
    bm = bmesh.new()
    V = []
    for i in range(rows + 1):
        z = lo + (hi - lo) * i / rows
        row = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            d = Vector((math.cos(a), math.sin(a), 0))
            p = d * R[i][k] * 1.12 + Vector((0, 0, z))
            row.append(bm.verts.new(p + d * (0.11 * max(-1.4, min(0.7, breaks(p, 0.9, 5))) + 0.16 * (ledge(p * 1.6) - 0.6) + 0.06 * fbm(p, 1.4))))
        V.append(row)
    for r0, r1 in zip(V, V[1:]):
        for k in range(segs):
            bm.faces.new((r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k]))
    return thin(bm, tris)


def thin(bm, tris):
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    if len(bm.faces) > tris:
        dm = bpy.data.meshes.new("t")
        bm.to_mesh(dm)
        ob = bpy.data.objects.new("t", dm)
        bpy.context.scene.collection.objects.link(ob)
        m = ob.modifiers.new("d", "DECIMATE")
        m.ratio = tris / len(bm.faces)
        bpy.context.view_layer.update()
        ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
        bm.clear()
        bm.from_mesh(ev.to_mesh())
        bpy.data.objects.remove(ob)
    return bm


def spike(vs, seed, segs=9, rings=8):
    """A drip stone between the wide and the thin end of the old cone"""
    rng = random.Random(seed)
    lo, hi = min(v.z for v in vs), max(v.z for v in vs)
    ends = []
    for z in (lo, hi):
        near = [v for v in vs if abs(v.z - z) < 0.25 * (hi - lo)]
        c = sum(near, Vector()) / len(near)
        ends.append((Vector((c.x, c.y, z)), max((Vector((v.x, v.y, 0)) - Vector((c.x, c.y, 0))).length for v in near)))
    (a, ra), (b, rb) = sorted(ends, key=lambda e: -e[1])
    bm = bmesh.new()
    rows = []
    for i in range(rings + 1):
        t = i / rings
        p = a.lerp(b, t)
        r = max(0.012, ra * (1 - t) ** 0.8 * (1 + 0.16 * math.sin(t * 17 + seed)) + 0.012)
        off = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * 0.05 * ra * (0 < i)
        rows.append([bm.verts.new(p + off + Vector((math.cos(2 * math.pi * k / segs), math.sin(2 * math.pi * k / segs), 0)) * r * (1 + 0.13 * noise.noise(Vector((k * 0.9, t * 5, seed)))))
                     for k in range(segs)])
    up = b.z > a.z
    for r0, r1 in zip(rows, rows[1:]):
        for k in range(segs):
            f = (r0[k], r0[(k + 1) % segs], r1[(k + 1) % segs], r1[k])
            bm.faces.new(f if up else f[::-1])
    bm.faces.new(rows[-1] if up else rows[-1][::-1])
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    return bm


def crystal(vs, seed):
    """A six-sided crystal along the old one, with a cut tip and a few small ones at its foot"""
    rng = random.Random(seed)
    top = max(vs, key=lambda v: v.z)
    c = sum(vs, Vector()) / len(vs)
    far = max(vs, key=lambda v: (v - top).length)
    tip, foot = (far, top) if abs(far.x) < abs(top.x) else (top, far)
    d0 = (c - top) if (c - top).z < 0 else (top - c)
    tip = min(vs, key=lambda v: v.z)
    foot = c + (c - tip)
    r = sorted((v - c - d0.normalized() * (v - c).dot(d0.normalized())).length for v in vs)[len(vs) * 2 // 3]
    bm = bmesh.new()

    def one(foot, tip, r, tw):
        d = (tip - foot).normalized()
        s = d.orthogonal().normalized()
        u = d.cross(s)
        L = (tip - foot).length
        rows = []
        for t, k in ((0, 0.80), (0.10, 1.0), (0.74, 0.86)):
            rows.append([bm.verts.new(foot + d * L * t + (s * math.cos(tw + a * math.pi / 3) + u * math.sin(tw + a * math.pi / 3)) * r * k * (1 + 0.16 * math.sin(a * 2.2 + seed))) for a in range(6)])
        rows.append([bm.verts.new(foot + d * L * (0.93 + 0.06 * math.sin(a * 1.1 + seed)) + (s * math.cos(tw + a * math.pi / 3) + u * math.sin(tw + a * math.pi / 3)) * r * 0.22 + s * r * 0.18) for a in range(6)])
        for a, b in zip(rows, rows[1:]):
            for k in range(6):
                bm.faces.new((a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k]))
        bm.faces.new(rows[-1])
    one(foot, tip, r, rng.random())
    d = tip - foot
    for k in range(3):
        side = d.orthogonal().normalized()
        side.rotate(__import__("mathutils").Quaternion(d.normalized(), rng.uniform(0, 6.28)))
        f = foot + side * r * 0.9
        one(f, f + (d * rng.uniform(0.28, 0.5) + side * d.length * rng.uniform(0.08, 0.22)), r * rng.uniform(0.35, 0.55), rng.random())
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.normal_update()
    return bm


def old_fbx(file):
    """-> {material: [islands]} of an old FBX, metres"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OLD, "..", "MineElevator", file + ".fbx"))
    res = {}
    for ob in [o for o in bpy.context.scene.objects if o.type == "MESH"]:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.002)
        todo = set(bm.faces)
        while todo:
            stack, isl = [todo.pop()], []
            while stack:
                f = stack.pop()
                isl.append(f)
                for e in f.edges:
                    for g in e.link_faces:
                        if g in todo:
                            todo.remove(g)
                            stack.append(g)
            ids = list({v for f in isl for v in f.verts})
            at = {v: i for i, v in enumerate(ids)}
            m = ob.data.materials[isl[0].material_index].name.split(".")[0]
            res.setdefault(m, []).append(([v.co.copy() for v in ids], [[at[v] for v in f.verts] for f in isl]))
        bpy.data.objects.remove(ob)
    return res


def ore():
    """The iron node: one broken rock with lumps of ore in its face"""
    old = old_fbx("SM_MineOreNode_Iron")
    for k, v in old.items():
        print("[MINE]  ", k, [len(f) for _, f in v])
    parts = []
    for m, isl in old.items():
        for i, (vs, fs) in enumerate(isl):
            iron = "Iron" in m
            size = max((v - sum(vs, Vector()) / len(vs)).length for v in vs)
            parts.append((boulder(vs, fs, (36 if size < 0.25 else 60) if iron else (700 if size > 0.4 else 160), i + (40 if iron else 3)), m))
    full = bmesh.new()
    for bm, _ in parts:
        t = bpy.data.meshes.new("t")
        bm.to_mesh(t)
        full.from_mesh(t)
    for bm, _ in parts:
        colours(bm, full)
    ob = to_object("SM_MineOreNode_Iron", parts)
    write(ob, "SM_MineOreNode_Iron")
    look(ob, "SM_MineOreNode_Iron", [((1.8, -2.2, 1.3), (0, 0, 0.45), 40)])


def block():
    """The soil and bedrock block: the old outline with a tenth of the triangles (hundreds of them stand round the shaft)"""
    old = old_fbx("SM_MineBlock_Dirt")
    (m, isl), = old.items()
    bm = bmesh.new()
    for vs, fs in isl:
        new = [bm.verts.new(v) for v in vs]
        for f in fs:
            bm.faces.new([new[i] for i in f])
    ob = to_object("SM_MineBlock_Dirt", [(thin(bm, 150), m)])
    write(ob, "SM_MineBlock_Dirt")


def colours(bm, full):
    """Light reach by rays, damp by noise and height"""
    bm.normal_update()
    tree = BVHTree.FromBMesh(full)
    rng = random.Random(2)
    dirs = [Vector([rng.gauss(0, 1) for _ in range(3)]).normalized() for _ in range(40)]
    col = bm.loops.layers.color.new("Col")
    fl = bm.verts.layers.float.get("floor")
    zs = [v.co.z for v in bm.verts]
    res = {}
    for v in bm.verts:
        n, hit, tot = v.normal, 0.0, 0.0
        for d in dirs:
            k = d.dot(n)
            if k < 0:
                d, k = -d, -k
            tot += k
            h = tree.ray_cast(v.co + n * 0.03, d, 1.6)
            if h[0]:
                hit += k * (1 - h[3] / 1.6)
        open_ = max(0.0, min(1.0, 1 - 1.25 * hit / tot))
        curve = sum((e.other_vert(v).co - v.co).normalized().dot(n) for e in v.link_edges) / max(1, len(v.link_edges))
        open_ = max(0.0, min(1.0, open_ - 0.5 * curve))
        wet = noise.noise(Vector((v.co.x * 0.45, v.co.y * 0.45, v.co.z * 0.10 + 7))) * 1.1 + 0.25 * noise.noise(v.co * 1.4) - 0.22
        res[v] = (open_, 1 - max(0.0, min(1.0, wet * 2.6)), 1 - (v[fl] if fl else 0.0))
    for f in bm.faces:
        for l in f.loops:
            a, b, c = res[l.vert]
            l[col] = (a, b, c, 1)
    return zs


def to_object(name, parts, timber=None):
    """parts: [(bmesh, slot)] -> one object with the slots, normals split at sharp breaks"""
    me = bpy.data.meshes.new(name)
    slots, bm = [], bmesh.new()
    uv, col = bm.loops.layers.uv.new("UVMap"), bm.loops.layers.color.new("Col")
    for part, slot in parts:
        if slot not in slots:
            slots.append(slot)
        pc = part.loops.layers.color.get("Col")
        new = {v: bm.verts.new(v.co) for v in part.verts}
        for f in part.faces:
            try:
                g = bm.faces.new([new[v] for v in f.verts])
            except ValueError:
                continue
            g.smooth, g.material_index = slot not in ("Crystal", "M_OreNode_Iron"), slots.index(slot)
            for a, b in zip(f.loops, g.loops):
                b[uv].uv = (b.vert.co.x / 4 + b.vert.co.y / 4, b.vert.co.z / 4)
                b[col] = a[pc] if pc else (1, 1, 1, 1)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(48):
            e.smooth = False
    bm.to_mesh(me)
    bm.free()
    for s in slots:
        me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if timber:
        bpy.ops.object.select_all(action="DESELECT")
        timber.select_set(True)
        bpy.context.view_layer.objects.active = timber
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        tm = timber.data
        if "Col" not in tm.color_attributes:
            tm.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        for d in tm.color_attributes["Col"].data:
            d.color = (1, 1, 1, 1)
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.join()
    return ob


def write(ob, file):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, file + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                             mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    me = ob.data
    lo, hi = [min(v.co[i] for v in me.vertices) * 100 for i in range(3)], [max(v.co[i] for v in me.vertices) * 100 for i in range(3)]
    print("[MINE] %s: %d tris, slots %s, Unreal cm x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f" % (
        file, sum(len(p.vertices) - 2 for p in me.polygons), [m.name for m in me.materials], lo[0], hi[0], -hi[1], -lo[1], lo[2], hi[2]))


def look(ob, name, views):
    """Preview with a plain grey rock, coloured by the vertex colours"""
    for m in ob.data.materials:
        if m.name in ("Rock", "Crystal"):
            m.use_nodes = True
            nt = m.node_tree
            b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
            b.inputs["Roughness"].default_value = 0.85
            if m.name == "Rock" and not b.inputs["Base Color"].is_linked:
                a = nt.nodes.new("ShaderNodeVertexColor")
                a.layer_name = "Col"
                s = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(a.outputs[0], s.inputs[0])
                nt.links.new(s.outputs[0], b.inputs["Base Color"])
    for i, (eye, to, fov) in enumerate(views):
        sc = bpy.context.scene
        cam = bpy.data.cameras.new("c")
        cam.angle = math.radians(fov)
        co = bpy.data.objects.new("c", cam)
        sc.collection.objects.link(co)
        co.location = eye
        co.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        li = bpy.data.lights.new("l", "POINT")
        li.energy, li.shadow_soft_size = 900 if fov > 60 else 500, 0.15
        lo = bpy.data.objects.new("l", li)
        lo.location = Vector(eye) + Vector((1.5, 0.5, 1.2))
        sc.collection.objects.link(lo)
        w = sc.world or bpy.data.worlds.new("w")
        sc.world = w
        w.use_nodes = True
        w.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.27, 1)
        sc.camera, sc.render.engine, sc.cycles.samples = co, "CYCLES", 24
        sc.render.resolution_x, sc.render.resolution_y = 960, 600
        sc.render.filepath = os.path.join(WORK, "%s_%d.png" % (name, i))
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(lo)
        bpy.data.objects.remove(co)


VIEWS = {"SM_Cave_CentralHall": [((-5, 8, 1.7), (3, -5, 2.5), 80)], "SM_Cave_CrystalChamber": [((6, -5, 1.7), (-5, 5, 2.5), 80)],
         "SM_Cave_TunnelWide": [((-4.6, 0.3, 2.0), (3, 0, 0.6), 80)], "SM_Cave_EntrancePortal": [((-9, 2, 1.7), (0, 0, 2.6), 60)]}


def do(name):
    edge, per, see, wood = JOBS[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    old = load(name)
    walls, lumps, spikes = [], [], []
    for vs, fs in old["Rock"]:
        ext = Vector([max(v[i] for v in vs) - min(v[i] for v in vs) for i in range(3)])
        cone = len(fs) in (12, 28) and max(ext.x, ext.y) < 1.5 and ext.z > max(ext.x, ext.y) * 1.02
        (spikes if cone else lumps if len(fs) in (64, 68) and max(ext) < 6 else walls).append((vs, fs))
    parts = []
    if walls:
        parts.append((shell(walls, edge, see, name == "SM_Cave_TunnelWide"), "Rock"))
    if name == "SM_Cave_RockPillar":
        parts.append((column(lumps, 1500), "Rock"))
        lumps = []
    for i, (vs, fs) in enumerate(lumps):
        parts.append((boulder(vs, fs, per, i + 1 + len(name)), "Rock"))
    for i, (vs, fs) in enumerate(spikes):
        parts.append((spike(vs, i + 1), "Rock"))
    full = bmesh.new()
    for bm, _ in parts:
        t = bpy.data.meshes.new("t")
        bm.to_mesh(t)
        full.from_mesh(t)
    for bm, _ in parts:
        colours(bm, full)
    for i, (vs, _) in enumerate(old.get("Crystal", [])):
        parts.append((crystal(vs, i + 1), "Crystal"))
    timber = None
    f = os.path.join(WORK, name + "_Timber.fbx")
    if wood and os.path.exists(f):
        bpy.ops.import_scene.fbx(filepath=f)
        timber = bpy.context.selected_objects[0]
    elif wood:
        print("[MINE]   NO TIMBER YET: run build_mine_g37_timber.py first")
    ob = to_object(name, parts, timber)
    write(ob, name)
    lo, hi = Vector([min(v.co[i] for v in ob.data.vertices) for i in range(3)]), Vector([max(v.co[i] for v in ob.data.vertices) for i in range(3)])
    size = (hi - lo).length
    look(ob, name, VIEWS.get(name) or [((lo + hi) / 2 + Vector((0.7, -0.95, 0.35)) * size, (lo + hi) / 2, 50)])
    # the old shape, timber included, as collision
    bm = bmesh.new()
    for isl in old.values():
        for vs, fs in isl:
            new = [bm.verts.new(v) for v in vs]
            for q in fs:
                try:
                    bm.faces.new([new[i] for i in q])
                except ValueError:
                    pass
    bpy.data.objects.remove(ob)
    write(to_object(name + "_Col", [(bm, "Rock")]), name + "_Col")


if __name__ == "__main__":
    names = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for n in names or list(JOBS) + ["ore", "block"]:
        {"ore": ore, "block": block}[n]() if n in ("ore", "block") else do(n)
