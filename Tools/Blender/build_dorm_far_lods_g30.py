"""
G-30: far LODs (LOD2 / LOD3) of the dorm island plants, built from the existing FBX files.

  blender --background --factory-startup --python build_dorm_far_lods_g30.py -- build PalmA Fern ...     (no names = all)
  blender --background --factory-startup --python build_dorm_far_lods_g30.py -- check PalmA Fern ...     (pictures + numbers)

Input : SourceArt/Art/DormIsland/SM_Dorm_<name>.fbx (+ Textures/T_Dorm_<name>_BC.png)
Output: SourceArt/Art/DormIsland/LOD/SM_Dorm_<name>_LOD2.fbx and _LOD3.fbx (same axes, scale and object name as the original,
        so the far mesh sits exactly on the near one; UVs point into the same baked sheet).

Method
  * mesh islands <= leafmax triangles are "leaves"; the rest ("structure": trunk, ribs, branches, vines) is decimated hard
    (quadric collapse, smooth normals) so trunk line and thickness stay.
  * leaves are clustered in space (k-means). One leaf per cluster is kept, rebuilt from 1-3 triangles (stations along its own
    centreline, UVs by an affine fit of the original UVs, normals from the nearest original vertex) and scaled around its own
    attachment point (the vertex nearest to the structure, or the lowest vertex) so that it covers the area of the whole
    cluster: wider more than longer.  Total leaf area, silhouette and colour mix stay close to the original.
"""
import math
import os
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
SRC = os.path.join(ROOT, "SourceArt", "Art", "DormIsland")
LODDIR = os.path.join(SRC, "LOD")
TEX = os.path.join(SRC, "Textures")
PREV = os.environ.get("LOD_PREVIEW", "C:/Users/Taha/AppData/Local/Temp/claude/s/600007771678/scratchpad/preview")

# t2/t3: triangle targets; leafmax: islands up to this many triangles are leaves; lt2/lt3: triangles per kept leaf
# sf2/sf3: share of the budget for structure; lcap: longest allowed length scale of a kept leaf; mul2/mul3: area correction
# dist: (LOD2 start, LOD3 start) viewing distance in metres for the checks
CFG = {
    "PalmA":      dict(ribmax=150, t2=5500, t3=1600, leafmax=7, lt2=3, lt3=1, rib2="strip6", rib3="strip3", swcap2=2.2, swcap3=3.5, sf2=0.40, sf3=0.40, lcap=1.5, mul2=0.89, mul3=0.82, dist=(26, 75)),
    "PalmB":      dict(ribmax=150, t2=5500, t3=1600, leafmax=7, lt2=3, lt3=1, rib2="strip6", rib3="strip3", swcap2=2.2, swcap3=3.5, sf2=0.40, sf3=0.40, lcap=1.5, mul2=0.89, mul3=0.83, dist=(26, 75)),
    "PalmYoung":  dict(ribmax=150, t2=1600, t3=450, leafmax=7, lt2=3, lt3=2, sf2=0.40, sf3=0.40, lcap=1.5, mul2=0.87, mul3=0.79, dist=(10, 30)),
    "SeaTree":    dict(tubes2=((300, (8, 9)), (100, (5, 4)), (30, (3, 2))), tubes3=((300, (5, 5)), (100, (4, 2)), (30, (3, 1))), ribmax=60, t2=7000, t3=2600, leafmax=12, lt2=4, lt3=4, sf2=0.30, sf3=0.30, lcap=1.25, swcap2=3.0, swcap3=4.5, clamp=True, mul2=0.93, mul3=1.05, dist=(26, 75)),
    "ShoreBush":  dict(ribmax=30, t2=2200, t3=350, leafmax=8, lt2=3, lt3=2, sf2=0.30, sf3=0.35, lcap=1.5, mul2=0.93, mul3=0.80, dist=(6, 18)),
    "Fern":       dict(ribmax=150, t2=700, t3=180, leafmax=4, lt2=3, lt3=2, sf2=0.30, sf3=0.35, lcap=1.5, mul2=1.0, mul3=1.0, dist=(6, 18)),
    "GrassTuftA": dict(ribmax=0, t2=160, t3=50, leafmax=5, lt2=3, lt3=1, sf2=0.0, sf3=0.0, lcap=1.4, mul2=0.92, mul3=0.88, dist=(6, 18)),
    "GrassTuftB": dict(ribmax=0, t2=260, t3=70, leafmax=14, lt2=3, lt3=1, sf2=0.0, sf3=0.0, lcap=1.4, mul2=0.91, mul3=0.95, dist=(6, 18)),
    "BeachGrass": dict(ribmax=0, t2=180, t3=55, leafmax=9, lt2=3, lt3=1, sf2=0.0, sf3=0.0, lcap=1.4, mul2=1.17, mul3=1.15, dist=(6, 18)),
    "BeachVine":  dict(ribmax=0, t2=900, t3=250, leafmax=14, lt2=3, lt3=2, sf2=0.45, sf3=0.45, lcap=1.5, mul2=0.70, mul3=0.75, dist=(6, 18)),
}


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_fbx(path):
    bpy.ops.import_scene.fbx(filepath=path, axis_forward="X", axis_up="Z")
    return [o for o in bpy.data.objects if o.type == "MESH"][0]


def export_fbx(ob, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                             axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)


# ----------------------------------------------------------------------------------------------------------------- analysis
def islands(me):
    """face index lists of vertex-connected islands"""
    par = list(range(len(me.vertices)))

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x
    for p in me.polygons:
        vs = p.vertices
        r = find(vs[0])
        for v in vs[1:]:
            q = find(v)
            if q != r:
                par[q] = r
    groups = {}
    for p in me.polygons:
        groups.setdefault(find(p.vertices[0]), []).append(p.index)
    return list(groups.values())


def tri_count(me, faces):
    return sum(len(me.polygons[f].vertices) - 2 for f in faces)


def leaf_info(me, faces, V, UV, NRM, att, ribbon=False):
    """local frame, centreline stations and affine UV fit of one leaf; None if degenerate"""
    vids, loops = set(), []
    area = 0.0
    nrm = np.zeros(3)
    for f in faces:
        p = me.polygons[f]
        vids.update(p.vertices)
        loops.extend(range(p.loop_start, p.loop_start + p.loop_total))
        area += p.area
        nrm += np.array(p.normal) * p.area
    vids = sorted(vids)
    pts = V[vids]
    P = att(pts)
    d = np.linalg.norm(pts - P, axis=1)
    tip = int(np.argmax(d))
    if d[tip] < 1e-4:
        return None
    a = (pts[tip] - P) / d[tip]
    n = nrm - a * np.dot(nrm, a)
    if ribbon:   # tubes: the flat ribbon faces up
        n = np.array([0, 0, 1.0]) if abs(a[2]) < 0.95 else np.array([1.0, 0, 0])
        n = n - a * np.dot(n, a)
        nrm = n.copy()
    if np.linalg.norm(n) < 1e-6:
        n = np.cross(a, [0, 0, 1.0] if abs(a[2]) < 0.9 else [1.0, 0, 0])
    n /= np.linalg.norm(n)
    v = np.cross(n, a)
    v /= np.linalg.norm(v)
    rel = pts - P
    loc = np.stack([rel @ a, rel @ v, rel @ n], axis=1)          # (u, vv, h) per vertex
    # affine uv fit uv = [u, vv, 1] @ M
    vmap = {vi: i for i, vi in enumerate(vids)}
    lv = np.array([vmap[me.loops[l].vertex_index] for l in loops])
    Us = max(np.ptp(loc[:, 0]), 1e-6)
    vs = max(np.ptp(loc[:, 1]), 0.15 * Us)
    A = np.concatenate([loc[lv][:, :2] / np.array([Us, vs]), np.ones((len(loops), 1))], axis=1)
    M, *_ = np.linalg.lstsq(A, UV[loops], rcond=1e-3)
    err = np.abs(A @ M - UV[loops]).max()
    vuv = np.zeros((len(vids), 2))
    for l in loops[::-1]:
        vuv[vmap[me.loops[l].vertex_index]] = UV[l]
    # vertex normals (mean of corner normals)
    vn = np.zeros((len(vids), 3))
    for l in loops:
        vn[vmap[me.loops[l].vertex_index]] += NRM[l]
    vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-9)
    fl = np.array([np.mean([loc[vmap[q]] for q in me.polygons[f].vertices], axis=0) for f in faces])
    fu = np.array([np.mean([UV[l] for l in me.polygons[f].loop_indices], axis=0) for f in faces])
    return dict(err=err, fl=fl, fu=fu, vuv=vuv, sc=np.array([Us, vs]), uvlo=UV[loops].min(0), uvhi=UV[loops].max(0), P=P, a=a, v=v, n=n, loc=loc, M=M, vn=vn, area=area, centroid=pts.mean(axis=0), tip=tip, nrm=nrm)


def station(loc, u0, hw):
    sel = np.abs(loc[:, 0] - u0) <= hw
    while sel.sum() < 2 and hw < 1e3:
        hw *= 1.5
        sel = np.abs(loc[:, 0] - u0) <= hw
    s = loc[sel]
    return s[:, 1].max(), s[:, 1].min(), s[:, 2].mean()


def leaf_shape(inf, mode):
    """list of local points (u, vv, h) and triangles (index triples), unscaled"""
    loc = inf["loc"]
    u_min, u_max = loc[:, 0].min(), loc[:, 0].max()
    U = max(u_max - u_min, 1e-6)
    tipp = loc[inf["tip"]]
    if mode == "tri3":
        w0 = station(loc, u_min + 0.12 * U, 0.22 * U)
        w1 = station(loc, u_min + 0.5 * U, 0.3 * U)
        pts = [(u_min + 0.0 * U, w0[0], w0[2]), (u_min, w0[1], w0[2]), (u_min + 0.5 * U, w1[0], w1[2]), (u_min + 0.5 * U, w1[1], w1[2]), tuple(tipp)]
        tris = [(0, 1, 3), (0, 3, 2), (2, 3, 4)]
    elif mode == "kite2":
        w1 = station(loc, u_min + 0.42 * U, 0.3 * U)
        wb = station(loc, u_min, 0.15 * U)
        pts = [(u_min, 0.5 * (wb[0] + wb[1]), wb[2]), (u_min + 0.42 * U, w1[0], w1[2]), (u_min + 0.42 * U, w1[1], w1[2]), tuple(tipp)]
        tris = [(0, 2, 1), (1, 2, 3)]
    elif mode.startswith("strip"):
        n = int(mode[5:])
        pts, tris = [], []
        for i in range(n):
            w = station(loc, u_min + (i + 0.3) / n * U if i else u_min + 0.1 * U / n, 0.6 * U / n)
            uu = u_min + (i / n) * U
            pts += [(uu, w[0], w[2]), (uu, w[1], w[2])]
        pts.append(tuple(tipp))
        for i in range(n - 1):
            a0 = 2 * i
            tris += [(a0, a0 + 1, a0 + 3), (a0, a0 + 3, a0 + 2)]
        tris.append((2 * n - 2, 2 * n - 1, 2 * n))
    elif mode == "round4":
        w1 = station(loc, u_min + 0.4 * U, 0.25 * U)
        w2 = station(loc, u_min + 0.75 * U, 0.2 * U)
        wb = station(loc, u_min, 0.12 * U)
        pts = [(u_min, 0.5 * (wb[0] + wb[1]), wb[2]), (u_min + 0.4 * U, w1[0], w1[2]), (u_min + 0.4 * U, w1[1], w1[2]),
               (u_min + 0.75 * U, 0.8 * w2[0] + 0.2 * w1[0], w2[2]), (u_min + 0.75 * U, 0.8 * w2[1] + 0.2 * w1[1], w2[2]), (u_min + 0.97 * U, 0.5 * (w2[0] + w2[1]), w2[2])]
        tris = [(0, 2, 1), (1, 2, 4), (1, 4, 3), (3, 4, 5)]
    else:   # tri1
        w0 = station(loc, u_min + 0.2 * U, 0.35 * U)
        pts = [(u_min, w0[0], w0[2]), (u_min, w0[1], w0[2]), tuple(tipp)]
        tris = [(0, 1, 2)]
    pts = np.array(pts)
    area = 0.0
    for t in tris:
        a, b, c = pts[list(t)]
        area += 0.5 * np.linalg.norm(np.cross(b - a, c - a))
    return pts, tris, area


# ------------------------------------------------------------------------------------------------------------------ tubes
def tube_shape(me, faces):
    """G-254: (first vertex, sides, rings) of a trunk or branch: they were made ring by ring, and the file keeps that order"""
    vs = sorted({v for fi in faces for v in me.polygons[fi].vertices})
    sides = len(vs) - tri_count(me, faces) // 2
    if sides < 3 or len(vs) % sides or vs[-1] - vs[0] + 1 != len(vs):
        return None
    return vs[0], sides, len(vs) // sides


def thin_tube(bm, uvn, me, V, UV, faces, want):
    """the same tube with fewer sides and rings: still round and as thick as before, where a flat strip vanishes from the side"""
    first, S, n = tube_shape(me, faces)
    ks = sorted({int(round(i * S / min(want[0], S))) % S for i in range(min(want[0], S))})
    rs = sorted({int(round(i * (n - 1) / min(want[1], n - 1))) for i in range(min(want[1], n - 1) + 1)})
    at = {}
    for fi in faces:
        p = me.polygons[fi]
        q = [((v - first) // S, (v - first) % S) for v in p.vertices]
        r0 = min(r for r, _ in q)
        cols = {k for _, k in q}
        left = next(k for k in cols if (k + 1) % S in cols)
        for (r, k), li in zip(q, p.loop_indices):
            at[(r0, left, r - r0, 0 if k == left else 1)] = UV[li]
    def run(cells, joined):
        """the longest stretch of neighbours whose picture goes on without a seam"""
        best = cur = [cells[0]]
        for a, b in zip(cells, cells[1:]):
            cur = cur + [b] if joined(a, b) else [b]
            best = cur if len(cur) > len(best) else best
        return best
    same = lambda p, q: p in at and q in at and abs(at[p] - at[q]).max() < 2e-4
    grow = (math.pi / S / math.tan(math.pi / S) / (math.pi / len(ks) / math.tan(math.pi / len(ks)))) ** 0.5 * 1.04
    ring = []
    for r in rs:
        P = V[first + r * S: first + (r + 1) * S]
        c = P.mean(axis=0)
        ring.append([bm.verts.new(Vector((c + (P[k] - c) * grow).tolist())) for k in ks])
    cnt = 0
    for i in range(len(rs) - 1):
        for j in range(len(ks)):
            k0, k1 = ks[j], (ks[(j + 1) % len(ks)] - 1) % S
            r0, r1 = rs[i], rs[i + 1] - 1
            j1 = (j + 1) % len(ks)
            fc = bm.faces.new([ring[i][j], ring[i][j1], ring[i + 1][j1], ring[i + 1][j]])
            fc.smooth = True
            cols = [(k0 + q) % S for q in range((k1 - k0) % S + 1)]
            up = run(list(range(r0, r1 + 1)), lambda a, b: all(same((a, k, 1, e), (b, k, 0, e)) for k in cols for e in (0, 1)))
            cols = run(cols, lambda a, b: all(same((r, a, e, 1), (r, b, e, 0)) for r in up for e in (0, 1)))
            r0, r1, k0, k1 = up[0], up[-1], cols[0], cols[-1]
            for lp, key in zip(fc.loops, ((r0, k0, 0, 0), (r0, k1, 0, 1), (r1, k1, 1, 1), (r1, k0, 1, 0))):
                lp[uvn].uv = tuple(float(x) for x in at[key])
            cnt += 2
    return cnt


# ----------------------------------------------------------------------------------------------------------------- build
def add_piece(bm, uvn, inf, pts, tris, sl, sw, norms, clampf=None):
    """add one simplified leaf / ribbon, scaled around its attachment point; returns triangle count"""
    P, a, v, n = inf["P"], inf["a"], inf["v"], inf["n"]
    verts = []
    for (u, vv, h) in pts:
        pos = P + a * (u * sl) + v * (vv * sw) + n * (h * sl)
        if clampf is not None:
            pos = clampf(pos)
        uv = np.array([u / inf["sc"][0], vv / inf["sc"][1], 1.0]) @ inf["M"]
        pad = 0.04 * (inf["uvhi"] - inf["uvlo"])
        uv = np.clip(uv, inf["uvlo"] + pad, inf["uvhi"] - pad)
        if inf["err"] > 0.02:
            uv = inf["vuv"][int(np.argmin(((inf["loc"] - np.array([u, vv, h])) ** 2).sum(1)))]
        k = int(np.argmin(((inf["loc"] - np.array([u, vv, h])) ** 2).sum(1)))
        verts.append((bm.verts.new(Vector(pos.tolist())), uv, inf["vn"][k]))
    ref = inf["nrm"]
    cnt = 0
    for t in tris:
        tv = [verts[i] for i in t]
        p0, p1, p2 = [np.array(x[0].co) for x in tv]
        if np.dot(np.cross(p1 - p0, p2 - p0), ref) < 0:
            tv = [tv[0], tv[2], tv[1]]
        try:
            fc = bm.faces.new([x[0] for x in tv])
        except ValueError:
            continue
        fc.smooth = True
        # a curved blade on the sheet: a straight triangle would reach over its edge into the black, so it takes the colour of
        # the middle of the original triangle nearest to it
        mid = inf["fu"][int(np.argmin(((inf["fl"] - np.mean([pts[i] for i in t], axis=0)) ** 2).sum(1)))] if inf["err"] > 0.004 else None
        for lp, x in zip(fc.loops, tv):
            q = x[1] if mid is None else mid + 0.1 * (x[1] - mid)
            lp[uvn].uv = (float(q[0]), float(q[1]))
            norms.append(x[2])
        cnt += 1
    return cnt


def build_lod(name, level):
    cfg = CFG[name]
    T = cfg["t%d" % level]
    lt = cfg["lt%d" % level]
    sf = cfg["sf%d" % level]
    mul = cfg["mul%d" % level]
    clear()
    ob = import_fbx(os.path.join(SRC, "SM_Dorm_%s.fbx" % name))
    me = ob.data
    V = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3)
    UV = np.empty(len(me.loops) * 2)
    me.uv_layers[0].data.foreach_get("uv", UV)
    UV = UV.reshape(-1, 2)
    NRM = np.empty(len(me.loops) * 3)
    me.corner_normals.foreach_get("vector", NRM)
    NRM = NRM.reshape(-1, 3)

    isl = islands(me)
    lm, rm = cfg["leafmax"], max(cfg["ribmax"], cfg["leafmax"])
    leaf_faces = [f for f in isl if tri_count(me, f) <= lm]
    rib_faces = [f for f in isl if lm < tri_count(me, f) <= rm]
    body_faces = [f for f in isl if tri_count(me, f) > rm]
    body_tris = sum(tri_count(me, f) for f in body_faces)
    N = len(leaf_faces)
    sv = np.array(sorted({v for f in body_faces for fi in f for v in me.polygons[fi].vertices}), dtype=int)
    SV = V[sv] if len(sv) else None
    if SV is not None:
        SVs = SV[::max(1, len(SV) // 800)]

        def att(pts):
            d = ((pts[:, None, :] - SVs[None, :, :]) ** 2).sum(-1)
            return pts[int(np.argmin(d.min(axis=1)))]
    else:
        def att(pts):
            return pts[int(np.argmin(pts[:, 2]))]

    infos = [leaf_info(me, f, V, UV, NRM, att) for f in leaf_faces]
    ok = [i for i, x in enumerate(infos) if x is not None]
    clampf = None
    if cfg.get("clamp"):   # keep every piece inside the original crown (radius per direction bin)
        LV = np.concatenate([V[sorted({v for fi in f for v in me.polygons[fi].vertices})] for f in leaf_faces])
        cc = LV.mean(axis=0)
        def binof(vec):
            r = np.linalg.norm(vec) + 1e-9
            az = math.atan2(vec[1], vec[0])
            el = math.asin(max(-1, min(1, vec[2] / r)))
            return int((az + math.pi) / (2 * math.pi) * 24) % 24, min(11, int((el + math.pi / 2) / math.pi * 12))
        rmax = np.zeros((24, 12))
        for p in LV:
            vec = p - cc
            i, j = binof(vec)
            rmax[i, j] = max(rmax[i, j], np.linalg.norm(vec))
        rs = np.zeros_like(rmax)
        for i in range(24):
            for j in range(12):
                rs[i, j] = max(rmax[(i + di) % 24, min(11, max(0, j + dj))] for di in (-1, 0, 1) for dj in (-1, 0, 1))

        def clampf(pos):
            vec = np.asarray(pos) - cc
            i, j = binof(vec)
            r = np.linalg.norm(vec)
            lim = 0.97 * rs[i, j]
            return cc + vec * (lim / r) if lim > 0 and r > lim else np.asarray(pos)
    rinfos = [leaf_info(me, f, V, UV, NRM, att, ribbon=True) for f in rib_faces]
    rinfos = [x for x in rinfos if x is not None]
    rmode = cfg.get("rib%d" % level, "tri3" if level == 2 else "tri1")
    rshapes = [leaf_shape(x, rmode) for x in rinfos]
    R = sum(len(s[1]) for s in rshapes)

    # ---- body (trunk, thick branches): decimated copy
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    kill = [bm.faces[fi] for f in leaf_faces + rib_faces for fi in f]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    sm = bpy.data.meshes.new("struct")
    bm.to_mesh(sm)
    bm.free()
    body_target = max(T * sf - R, 0.45 * T * sf) if body_tris else 0
    tubes = cfg.get("tubes%d" % level)
    if tubes:                                                                     # G-254: (least triangles of the original, (sides, rings))
        bm = bmesh.new()
        uvn = bm.loops.layers.uv.verify()
        for f in rib_faces + body_faces:
            want = next((w for least, w in tubes if tri_count(me, f) >= least), None)
            if want:
                thin_tube(bm, uvn, me, V, UV, f, want)
        sm = bpy.data.meshes.new("struct_tubes")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(sm)
        bm.free()
        rinfos, rshapes, R = [], [], 0
    elif len(sm.polygons):
        so = bpy.data.objects.new("struct", sm)
        bpy.context.scene.collection.objects.link(so)
        bpy.context.view_layer.objects.active = so
        so.select_set(True)
        sm.shade_smooth()
        try:
            bpy.ops.mesh.customdata_custom_splitnormals_clear()
        except Exception:
            pass
        ratio = min(1.0, body_target / body_tris)
        if ratio < 1.0:
            md = so.modifiers.new("dec", "DECIMATE")
            md.decimate_type = "COLLAPSE"
            md.ratio = max(0.01, ratio)
            md.use_collapse_triangulate = True
            bpy.ops.object.modifier_apply(modifier="dec")
        sm = so.data
    body_now = sum(len(p.vertices) - 2 for p in sm.polygons)

    # ---- leaves: k-means clusters, one representative each
    K = int(min(len(ok), max(1, (T - R - body_now) // lt)))
    mode = {4: "round4", 3: "tri3", 2: "kite2", 1: "tri1"}[lt]
    C = np.array([infos[i]["centroid"] for i in ok])
    rng = np.random.default_rng(7)
    cen = C[rng.choice(len(C), K, replace=False)]
    for _ in range(10):
        d = (C ** 2).sum(1)[:, None] - 2 * C @ cen.T + (cen ** 2).sum(1)[None, :]
        lab = d.argmin(axis=1)
        for k in range(K):
            m = lab == k
            if m.any():
                cen[k] = C[m].mean(axis=0)
    d = (C ** 2).sum(1)[:, None] - 2 * C @ cen.T + (cen ** 2).sum(1)[None, :]
    lab = d.argmin(axis=1)
    areas = np.array([infos[i]["area"] for i in ok])
    reps = []
    for k in range(K):
        m = np.where(lab == k)[0]
        if len(m):
            reps.append((m[np.argmin(d[m, k])], areas[m].sum()))

    # ---- assemble
    bm = bmesh.new()
    if len(sm.polygons):
        bm.from_mesh(sm)
    uvn = bm.loops.layers.uv.verify()
    n_struct_loops = sum(len(f.loops) for f in bm.faces)
    norms = []
    for inf, (pts, tris, _) in zip(rinfos, rshapes):
        add_piece(bm, uvn, inf, pts, tris, 1.0, 1.0, norms)
    n_leaf = 0
    for j, carea in reps:
        inf = infos[ok[j]]
        pts, tris, sarea = leaf_shape(inf, mode)
        m = max(mul * carea / max(sarea, 1e-9), 0.3)
        sl = min(m ** 0.4, cfg["lcap"])
        sl = max(sl, 1.0) if m >= 1 else sl
        add_piece(bm, uvn, inf, pts, tris, sl, min(m / sl, cfg.get("swcap%d" % level, 99)), norms, clampf)
        n_leaf += 1
    out = bpy.data.meshes.new(name="SM_Dorm_%s_far" % name)
    bm.to_mesh(out)
    bm.free()
    for p in out.polygons:
        p.use_smooth = True
    nr = np.empty(len(out.loops) * 3)
    out.corner_normals.foreach_get("vector", nr)
    nr = nr.reshape(-1, 3)
    nr[n_struct_loops:n_struct_loops + len(norms)] = np.array(norms)
    out.normals_split_custom_set([tuple(x) for x in nr])
    for m in me.materials:
        out.materials.append(m)
    out.name = me.name
    me.name = me.name + "_orig"
    ob.data = out
    tris_total = sum(len(p.vertices) - 2 for p in out.polygons)
    export_fbx(ob, os.path.join(LODDIR, "SM_Dorm_%s_LOD%d.fbx" % (name, level)))
    print("BUILD %s LOD%d: tris %d (target %d) body %d ribbons %d leaves %d/%d" % (name, level, tris_total, T, body_now, R, n_leaf, N))
    return tris_total


# ----------------------------------------------------------------------------------------------------------------- check
def render(fbx, name, center, D, az, el, size=(1920, 1080), lens=18.0):
    clear()
    ob = import_fbx(fbx)
    img = bpy.data.images.load(os.path.join(TEX, "T_Dorm_%s_BC.png" % name))
    img.colorspace_settings.name = "sRGB"
    mat = bpy.data.materials.new("m")
    mat.use_nodes = True
    nt = mat.node_tree
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.nodes.active = tx
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "TEXTURE"
    sc.display.shading.show_backface_culling = False
    sc.display.render_aa = "8"
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = size
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    cam.data.lens = lens
    cam.data.sensor_width = 36
    cam.data.clip_end = 500
    sc.collection.objects.link(cam)
    sc.camera = cam
    c = Vector(center)
    dirv = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
    cam.location = c + dirv * D
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    tmp = os.path.join(PREV, "_tmp.png")
    sc.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(tmp)
    im.colorspace_settings.name = "Non-Color"
    px = np.array(im.pixels[:], dtype=np.float32).reshape(size[1], size[0], 4)
    return px[::-1]   # top row first


def stats(px):
    al = px[..., 3]
    s = al.sum()
    col = (px[..., :3] * al[..., None]).sum((0, 1)) / max(s, 1e-9)
    return s, col


def crop_box(px, pad=6):
    ys, xs = np.where(px[..., 3] > 0.02)
    if len(ys) == 0:
        return 0, 1, 0, 1
    return max(ys.min() - pad, 0), ys.max() + pad, max(xs.min() - pad, 0), xs.max() + pad


def comp(tiles, bg=(0.80, 0.90, 1.0)):
    """tiles: list of RGBA arrays (cropped); lay in a row"""
    h = max(t.shape[0] for t in tiles)
    w = sum(t.shape[1] for t in tiles) + 8 * (len(tiles) + 1)
    out = np.ones((h + 16, w, 4), np.float32)
    out[..., :3] = bg
    x = 8
    for t in tiles:
        a = t[..., 3:4]
        hh = t.shape[0]
        out[8:8 + hh, x:x + t.shape[1], :3] = t[..., :3] * a + out[8:8 + hh, x:x + t.shape[1], :3] * (1 - a)
        x += t.shape[1] + 8
    return out


def save_png(arr, path):
    h, w = arr.shape[:2]
    im = bpy.data.images.new("o", w, h, alpha=True)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(arr[::-1].ravel())
    im.filepath_raw = path
    im.file_format = "PNG"
    im.save()


def check(name):
    cfg = CFG[name]
    orig = os.path.join(SRC, "SM_Dorm_%s.fbx" % name)
    clear()
    ob = import_fbx(orig)
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    center = sum(bb, Vector()) / 8
    H = max(c.z for c in bb) - min(c.z for c in bb)
    views = [(0.0, math.radians(15)), (math.radians(50), math.radians(50))]
    res = []
    rows = []
    for lvl, D in ((2, cfg["dist"][0]), (3, cfg["dist"][1])):
        lod = os.path.join(LODDIR, "SM_Dorm_%s_LOD%d.fbx" % (name, lvl))
        tiles = []
        for vi, (az, el) in enumerate(views):
            po = render(orig, name, center, D, az, el)
            pl = render(lod, name, center, D, az, el)
            so, co = stats(po)
            sl_, cl = stats(pl)
            iou = ((po[..., 3] > 0.4) & (pl[..., 3] > 0.4)).sum() / max(((po[..., 3] > 0.4) | (pl[..., 3] > 0.4)).sum(), 1)
            res.append((lvl, vi, sl_ / so, np.abs(cl - co).max() * 255, iou))
            y0, y1, x0, x1 = crop_box(po)
            ya, yb, xa, xb = crop_box(pl)
            y0, y1, x0, x1 = min(y0, ya), max(y1, yb), min(x0, xa), max(x1, xb)
            tiles += [po[y0:y1, x0:x1], pl[y0:y1, x0:x1]]
        save_png(comp(tiles), os.path.join(PREV, "lod_%s_LOD%d.png" % (name, lvl)))
    # enlarged
    tiles = []
    Dc = max(H * 1.3, 1.5) if H > 1 else 1.4
    Dc = max(Dc, cfg["dist"][0] * 0.35)
    for f in (orig, os.path.join(LODDIR, "SM_Dorm_%s_LOD2.fbx" % name), os.path.join(LODDIR, "SM_Dorm_%s_LOD3.fbx" % name)):
        px = render(f, name, center, Dc, math.radians(25), math.radians(25))
        tiles.append(px)
    y0 = min(crop_box(t)[0] for t in tiles)
    y1 = max(crop_box(t)[1] for t in tiles)
    x0 = min(crop_box(t)[2] for t in tiles)
    x1 = max(crop_box(t)[3] for t in tiles)
    save_png(comp([t[y0:y1, x0:x1] for t in tiles]), os.path.join(PREV, "lod_%s_close.png" % name))
    for lvl, vi, ar, dc, iou in res:
        print("CHECK %s LOD%d view%d area %.3f  colour max dRGB %.1f/255 IoU %.3f" % (name, lvl, vi, ar, dc, iou))


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = args[0] if args else "build"
    names = args[1:] or list(CFG)
    for n in names:
        if mode == "build":
            for lvl in (2, 3):
                build_lod(n, lvl)
        else:
            check(n)


main()
