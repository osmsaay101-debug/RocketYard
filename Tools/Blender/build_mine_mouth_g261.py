"""
G-261: SM_Nature_MineMouth, the piece of the volcano that reaches over the mouth of the mine. It comes out of the slope behind the portal, closes
the gap over the roof and beside the walls, and ends in a rock face with the mouth in it.

  blender --background --factory-startup --python Tools/Blender/build_mine_mouth_g261.py [-- <folder for a .blend to look at>]

Made as a solid on a grid (a hill, cut by a rock face, minus the way in), then turned into triangles. Metres on Unreal's axes like
build_main_ground_g34.py; the zero of the file is the zero of the level, so the actor stands at (0, 0, 0). The rock's material is placed by world
position: no UVs are needed and no seam shows. Measured from the models of today: the ground, the portal, the collar and the first tunnel.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
ART = os.path.join(ROOT, "SourceArt", "Art", "MainIsland")
OUT = os.path.join(ART, "Nature")
NAME, SLOT = "SM_Nature_MineMouth", "MI_MainIsland_VolcanoRock"
MX, EYE = -18.0, 6.6                                                                # the middle of the way in: x, and the height its width is measured from
CELL = 0.14
BOX = ((-34.0, -2.0), (-6.0, 19.0), (4.2, 22.0))
LODS = (18000, 4500, 1200)                                                          # triangles


# -- the models that are there ------------------------------------------------------------------------------------------
def load(path, at=(0, 0, 0), yaw=0.0):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(ART, path))
    vs, ts, n = [], [], 0
    for ob in [o for o in bpy.data.objects if o.type == "MESH"]:
        ob.data.calc_loop_triangles()
        vs.append(np.array([ob.matrix_world @ q.co for q in ob.data.vertices]))
        ts.append(np.array([q.vertices[:] for q in ob.data.loop_triangles]) + n)
        n += len(vs[-1])
    v = np.concatenate(vs) * [1, -1, 1]
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return np.stack([v[:, 0] * c - v[:, 1] * s + at[0], v[:, 0] * s + v[:, 1] * c + at[1], v[:, 2] + at[2]], 1), np.concatenate(ts)


def tree(*meshes):
    v, f, n = [], [], 0
    for a, b in meshes:
        v.append(a)
        f.append(b + n)
        n += len(a)
    return BVHTree.FromPolygons(np.concatenate(v).tolist(), np.concatenate(f).tolist())


# -- noise ---------------------------------------------------------------------------------------------------------------
def rnd(i, j, k, seed):
    n = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + k.astype(np.int64) * 2147483647 + seed * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 2246822519) & 0xFFFFFFFF
    return (n ^ (n >> 15)) / 4294967296.0


def noise(p, size, seed):
    """-1..1, features about `size` metres wide"""
    q = [a / s for a, s in zip(p, size if isinstance(size, tuple) else (size,) * 3)]
    i = [np.floor(a) for a in q]
    f = [a - b for a, b in zip(q, i)]
    f = [a * a * (3 - 2 * a) for a in f]
    s = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                s = s + rnd(i[0] + a, i[1] + b, i[2] + c, seed) * (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if c else 1 - f[2])
    return s * 2 - 1


def crags(p, size, seed, tilt=1.1):
    """broken rock: blocks with a flat, tilted face each, about -1..1; a narrow cleft between them"""
    q = [a / s for a, s in zip(p, size)]
    i = [np.floor(a) for a in q]
    best = np.full(q[0].shape, 9.0)
    second, face = best.copy(), np.zeros(q[0].shape)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                j = [i[0] + a, i[1] + b, i[2] + c]
                off = [q[n] - (j[n] + 0.15 + 0.7 * rnd(*j, seed + n)) for n in range(3)]
                d = np.sqrt(sum(o * o for o in off))
                near = d < best
                second = np.where(near, best, np.minimum(second, d))
                plane = rnd(*j, seed + 7) * 1.1 - 0.55 + tilt * sum((rnd(*j, seed + 11 + n) - 0.5) * 2 * off[n] for n in range(3))
                face = np.where(near, plane, face)
                best = np.where(near, d, best)
    return face - 0.35 * (1 - np.clip((second - best) / 0.10, 0, 1))


def fbm2(x, y, seed):
    flat = np.zeros_like(x)
    return noise((x, y, flat), 0.8, seed) + 0.5 * noise((x, y, flat), 0.4, seed + 1)


def soften(a):
    """no step of the picture is narrower than the grid can show"""
    for k in (0, 1):
        q = np.pad(a, [(1, 1) if m == k else (0, 0) for m in (0, 1)], mode="edge")
        n = a.shape[k]
        a = 0.25 * np.take(q, range(n), k) + 0.5 * a + 0.25 * np.take(q, range(2, n + 2), k)
    return a


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def smax(a, b, r):
    """the larger of two distances, with a round edge"""
    h = np.maximum(r - np.abs(a - b), 0) / r
    return np.maximum(a, b) + h * h * r * 0.25


# -- the solid -------------------------------------------------------------------------------------------------------------
def solid():
    ground = tree(load("Nature/SM_Nature_Volcano.fbx"), load("Nature/SM_MainIsland_V2.fbx"))
    portal = tree(load("Mine/SM_Cave_EntrancePortal.fbx", (MX, 2.0, 5.4), 90))
    axes = [np.arange(a, b, CELL) for a, b in BOX]
    X, Y, Z = np.meshgrid(*axes, indexing="ij")
    top = np.full((len(axes[0]), len(axes[1])), np.inf)                               # the ground of today; inf over the hole of the mine
    for i, x in enumerate(axes[0]):
        for j, y in enumerate(axes[1]):
            hit = ground.ray_cast(Vector((x, y, 60)), Vector((0, 0, -1)))
            if hit[0]:
                top[i, j] = hit[0].z
    p, dx = (X, Y, Z), X - MX
    side = np.abs(dx)
    # The rock's shape is a height over the ground on top and a depth into the cliff on the face, so that nothing hangs loose in the air
    x, y = (a[:, :, 0] for a in (X, Y))                                                 # on top: by where one stands
    flat = np.zeros_like(x)
    lean = 0.35 * np.sin(y * 0.5 + 1.0)
    core = np.interp(y, [-5, -2, 3, 8, 12, 14, 19], [12.9, 13.4, 14.5, 15.7, 16.9, 17.3, 18.2])
    core = core - 3.6 * step(4.5, 13.0, np.abs(x - MX - lean)) - 1.6 * step(11.0, 15.5, np.abs(x - MX))
    big = noise((x, y, flat), 7.0, 3)
    q = (x + 0.6 * noise((x, y, flat), 3.0, 4), y + 0.6 * noise((x, y, flat), 3.0, 5), flat)
    edge, calm = step(3.5, -1.5, y), step(13.5, 5.0, y)                                                           # smooth like the volcano behind, broken towards the face
    t = core / 1.5 + 0.5 * big
    top_rock = 0.35 * big + (0.10 + 0.25 * calm + 0.35 * edge) * crags(q, (2.8, 2.4, 9.0), 11, 1.2) + (0.05 + 0.07 * calm + 0.18 * edge) * crags(q, (1.1, 1.1, 9.0), 23, 1.2)
    top_rock = top_rock + (0.08 + 0.20 * calm + 0.30 * edge) * (step(0.55, 0.95, t - np.floor(t)) - (t - np.floor(t)) + 0.2) + 0.06 * fbm2(x, y, 31)
    hill = (core + np.maximum(soften(top_rock), -0.55))[:, :, None]
    over = (Z - hill) * 0.9                                                             # the slope is gentle: nearly a distance
    # the face: it stands back beside the mouth and hangs over it
    x, z = X[:, 0, :], Z[:, 0, :]                                                       # on the face: by the way over and up
    flat, s = np.zeros_like(x), np.abs(x - MX)
    wing = step(5.8, 9.0, s)
    face = -1.45 - 1.1 * wing + (z - 5.4) * (0.13 + 0.42 * wing)
    brow = -3.1 + 0.25 * s * s / 16.0 + 0.25 * (z - 10.0)
    w = step(7.4, 4.4, s) * step(7.2, 9.0, z)
    face = face * (1 - w) + brow * w
    big = noise((x, z, flat), (5.0, 4.0, 1.0), 6)
    q = (x + 0.5 * noise((x, z, flat), 2.5, 7), z + 0.5 * noise((x, z, flat), 2.5, 8) + 0.08 * (x - MX), flat)
    t = z / 1.9 + 0.35 * big + 0.02 * (x - MX)
    beds = step(0.55, 0.95, t - np.floor(t)) - (t - np.floor(t)) + 0.2                 # beds of old lava, as on the volcano
    face_rock = 0.4 * big + 0.75 * crags(q, (2.4, 1.6, 9.0), 13, 1.3) + 0.34 * crags(q, (0.95, 0.65, 9.0), 27, 1.3) + 0.75 * beds + 0.06 * fbm2(x, z, 33)
    before = (face - np.clip(soften(face_rock), -0.7, 1.0))[:, None, :] - Y
    d = smax(over, before, 1.3)
    # the way in: everywhere wider than the portal is today
    angle = np.arctan2(np.maximum(Z - EYE, 0.0), dx)
    out = np.hypot(np.maximum(Z - EYE, 0.0), dx)
    knots = np.radians(np.arange(0, 181, 5.0))
    free = np.zeros(len(knots))
    for y in np.arange(-2.2, 2.4, 0.2):
        for n, a in enumerate(knots):
            hit = portal.ray_cast(Vector((MX, y, EYE)), Vector((math.cos(a), 0, math.sin(a))), 6.0)
            if hit[0]:
                free[n] = max(free[n], min(hit[3], 3.9))
    free = np.maximum(np.convolve(np.pad(free, 2, mode="edge"), np.ones(5) / 5, "valid"), 3.5)
    mouth = np.interp(angle, knots, free) + 0.42 + 0.5 * step(-0.8, -3.6, Y) + 0.16 * noise(p, 1.3, 41) + 0.10 * noise(p, 0.5, 42)
    d = np.maximum(d, (mouth - out))
    way = mouth - out > d - 0.03                                                        # what of the surface belongs to the way in
    # the crates and lanterns before the mouth stay free
    keep = np.maximum.reduce([np.abs(np.abs(dx) - 4.45) - 1.15, Y + 1.75, Z - 7.1])
    d = np.maximum(d, -keep)
    return axes, d, top, way


# -- to triangles ------------------------------------------------------------------------------------------------------------
def surface(axes, d):
    """surface nets: one point per cell the surface passes, a quad across every edge it crosses"""
    s = d < 0
    n = np.array(d.shape) - 1
    corners = [(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)]
    cut = lambda a, o: a[o[0]:o[0] + n[0], o[1]:o[1] + n[1], o[2]:o[2] + n[2]]
    inside = sum(cut(s, o).astype(int) for o in corners)
    live = (inside > 0) & (inside < 8)
    total, count = np.zeros(tuple(n) + (3,)), np.zeros(tuple(n))
    for k in range(3):
        for o in corners:
            if o[k]:
                continue
            e = list(o)
            e[k] = 1
            a, b = cut(d, o), cut(d, e)
            hit = (a < 0) != (b < 0)
            f = np.where(hit, a / np.where(hit, a - b, 1), 0)
            for m in range(3):
                total[..., m] += np.where(hit, f if m == k else o[m], 0)
            count += hit
    where = np.argwhere(live)
    index = np.full(tuple(n), -1)
    index[live] = np.arange(len(where))
    pts = np.array([a[0] for a in axes]) + (where + total[live] / count[live][:, None]) * CELL
    quads = []
    for k in range(3):
        u, v = (k + 1) % 3, (k + 2) % 3
        a, b = np.take(s, range(d.shape[k] - 1), k), np.take(s, range(1, d.shape[k]), k)
        for flip, change in ((False, a & ~b), (True, ~a & b)):
            e = np.argwhere(change)
            e = e[(e[:, u] > 0) & (e[:, v] > 0) & (e[:, u] < n[u]) & (e[:, v] < n[v])]
            q = []
            for du, dv in ((1, 1), (0, 1), (0, 0), (1, 0)):
                c = e.copy()
                c[:, u] -= du
                c[:, v] -= dv
                q.append(index[c[:, 0], c[:, 1], c[:, 2]])
            q = np.stack(q, 1)
            quads.append(q[:, ::-1] if flip else q)
    return pts, np.concatenate(quads)


def at(field, axes, p):
    """the field between the points of its grid"""
    q = [np.clip((p[:, k] - axes[k][0]) / CELL, 0, field.shape[k] - 1.001) for k in range(3)]
    i = [a.astype(int) for a in q]
    f = [a - b for a, b in zip(q, i)]
    s = 0.0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                s = s + field[i[0] + a, i[1] + b, i[2] + c] * (f[0] if a else 1 - f[0]) * (f[1] if b else 1 - f[1]) * (f[2] if c else 1 - f[2])
    return s


def blur(a, r, times=3):
    for _ in range(times):
        for k in range(3):
            c = np.cumsum(np.pad(a, [(r + 1, r) if m == k else (0, 0) for m in range(3)], mode="edge"), axis=k)
            hi, lo = np.take(c, range(2 * r + 1, c.shape[k]), k), np.take(c, range(0, c.shape[k] - 2 * r - 1), k)
            a = (hi - lo) / (2 * r + 1)
    return a


def ground_at(axes, top, x, y):
    i = np.clip(np.round((x - axes[0][0]) / CELL).astype(int), 0, top.shape[0] - 1)
    j = np.clip(np.round((y - axes[1][0]) / CELL).astype(int), 0, top.shape[1] - 1)
    return top[i, j], i, j


def main():
    axes, d, top, way = solid()
    pts, quads = surface(axes, d)
    c = pts[quads].mean(1)
    # nobody sees what lies in the old ground or behind the portal
    known = np.where(np.isfinite(top), top, -99.0)
    low = np.minimum.reduce([ground_at(axes, known, pts[:, 0] + a, pts[:, 1] + b)[0] for a, b in ((0, 0), (0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5))])
    under = (pts[:, 2] < low - 0.35)[quads].all(1)
    w = at(way.astype(float), axes, c) > 0.5
    hidden = under | (c[:, 1] > 17.5) | (w & (c[:, 1] > 2.6)) | (c[:, 2] < 4.7)
    quads = quads[~hidden]
    # only the pieces that are big enough to be rock and not crumbs
    me = bpy.data.meshes.new("raw")
    used = np.unique(quads)
    back = np.full(len(pts), -1)
    back[used] = np.arange(len(used))
    p = pts[used]
    me.from_pydata((p * [1, -1, 1]).tolist(), [], back[quads][:, ::-1].tolist())
    group = np.arange(len(p))
    e = np.array([k.vertices[:] for k in me.edges])
    while True:
        low_ = np.minimum(group[e[:, 0]], group[e[:, 1]])
        new = group.copy()
        np.minimum.at(new, e[:, 0], low_)
        np.minimum.at(new, e[:, 1], low_)
        new = new[new]
        if (new == group).all():
            break
        group = new
    ids, sizes = np.unique(group, return_counts=True)
    small = np.isin(group, ids[sizes < 900])
    print("[MOUTH] raw %d points %d quads, pieces %s" % (len(p), len(quads), sorted(sizes)[-6:]))
    gone = [bool(small[f.vertices[0]]) for f in me.polygons]
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[bm.faces[k] for k, g in enumerate(gone) if g], context="FACES")
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()

    grad = [np.gradient(d, CELL, axis=k) for k in range(3)]
    full = blur((d < 0).astype(float), 4)
    gx, gy = np.gradient(np.where(np.isfinite(top), top, 6.0), CELL)
    for lod, count in enumerate(LODS):
        bpy.ops.object.select_all(action="DESELECT")
        for o in list(bpy.data.objects):
            bpy.data.objects.remove(o)
        ob = bpy.data.objects.new(NAME, me.copy())
        bpy.context.scene.collection.objects.link(ob)
        mod = ob.modifiers.new("d", "DECIMATE")
        mod.ratio = min(1.0, count / len(me.polygons))
        ob.data = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        ob.modifiers.clear()
        m = ob.data
        m.name = NAME
        v = np.array([q.co[:] for q in m.vertices]) * [1, -1, 1]
        n = np.stack([at(g, axes, v) for g in grad], 1)
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        # where it goes into the old ground it takes on the ground's own light, so that the line between them does not show
        t, i, j = ground_at(axes, top, v[:, 0], v[:, 1])
        g = np.stack([-gx[i, j], -gy[i, j], np.ones(len(v))], 1)
        g /= np.linalg.norm(g, axis=1, keepdims=True)
        near = np.where(np.isfinite(t), step(1.3, 0.0, v[:, 2] - np.where(np.isfinite(t), t, 0)), 0) * step(0.3, 0.7, n[:, 2]) * step(6.0, 9.0, v[:, 1])
        n = n * (1 - near[:, None]) + g * near[:, None]
        n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        hollow = np.clip(0.76 - (at(full, axes, v) - 0.47) * 1.6, 0.0, 1.0) * (1 - near) + 0.7 * near      # 0 in a cleft, 1 on an edge
        m.materials.clear()
        m.materials.append(bpy.data.materials.get(SLOT) or bpy.data.materials.new(SLOT))
        m.polygons.foreach_set("use_smooth", np.ones(len(m.polygons), bool))
        idx = np.empty(len(m.loops), int)
        m.loops.foreach_get("vertex_index", idx)
        uv = m.uv_layers.new(name="UVMap")
        uv.data.foreach_set("uv", (v[idx][:, :2] / 4.0).astype(np.float32).ravel())
        ca = m.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        rgba = np.ones((len(idx), 4), np.float32)
        rgba[:, 0] = hollow[idx]
        ca.data.foreach_set("color", rgba.ravel())
        m.normals_split_custom_set((n[idx] * [1, -1, 1]).tolist())
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        path = os.path.join(OUT, NAME + ".fbx") if lod == 0 else os.path.join(OUT, "LOD", "%s_LOD%d.fbx" % (NAME, lod))
        bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                                 colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        print("[MOUTH] LOD %d: %d tris, %s .. %s, hollow %.2f..%.2f mean %.2f" % (lod, len(m.polygons), v.min(0).round(2), v.max(0).round(2), hollow.min(), hollow.max(), hollow.mean()))


if __name__ == "__main__":
    main()
