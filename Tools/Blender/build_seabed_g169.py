"""
G-169, G-174: the sea floor that was missing. The ground of both islands ended in open water like a cut sheet: a diver saw its edge and got under it,
and the rocks, the pier and the bridge hung in the water.

  SM_DormIsland_Seabed     round the dorm island. The beach runs on under water (the same height function, the same points where it was cut), a shelf
                           lies at the foot of the cliffs, under the pier and the bridge, every rock stands on it, and further out it falls into the deep
  SM_Nature_Seabed_Slope   the main island's sea floor (G-34) falls off where its square was cut

  blender --background --factory-startup --python Tools/Blender/build_seabed_g169.py -- [dorm] [main] [src=<a checkout with SourceArt>] [look=<folder>]

Metres on Unreal's axes, written at the origin of the world. Then Tools/UE5/import_seabed_g169.py; URYIslandSafety lays both out when the level begins.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_island_g29 as isle  # noqa: E402
from build_dorm_island_g29 import ROOT, blocks, fbm, step, vnoise  # noqa: E402

DORM = os.path.join(ROOT, "SourceArt", "Art", "DormIsland")
MAIN = os.path.join(ROOT, "SourceArt", "Art", "MainIsland", "Nature")
ROCKS = json.load(open(os.path.join(ROOT, "Tools", "UE5", "dorm_rocks_in_water_g169.json")))["rocks"]
ST = 0.3                                    # the grid of the dorm island's ground
PIER = ((150.0, -149.0), (194.0, -149.0), -2.40)        # from, to, how high the sand is at the posts
BRIDGE = ((40.0, -144.0), (88.0, -144.0), -1.40)
FALL = 11.0                                 # so far beyond the shelf the slope goes on: 14 m deeper, nobody sees that far


def write(name, folder, co, faces, uv, col, slots, slot=None):
    """as the ground meshes of G-29 and G-34 are written: y is mirrored on the way to Blender"""
    me = bpy.data.meshes.new(name)
    a, b, c = (co[[f[k] for f in faces]] for k in range(3))
    up = np.cross(b - a, c - a)[:, 2]
    me.from_pydata((co * [1, -1, 1]).tolist(), [], [list(f)[::-1] if u > 0 else list(f) for f, u in zip(faces, up)])
    for s in slots:
        me.materials.append(bpy.data.materials.get(s) or bpy.data.materials.new(s))
    if slot is not None:
        me.polygons.foreach_set("material_index", np.asarray(slot, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    me.uv_layers.new(name="UVMap")
    c = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", np.concatenate([col, np.ones((len(co), 1))], 1).astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def finish(ob, folder, uv_size, name=None):
    me = ob.data
    idx = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", idx)
    v = isle.verts(ob)
    me.uv_layers[0].data.foreach_set("uv", (v[idx][:, :2] * [1, -1] / uv_size).astype(np.float32).ravel())
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                             axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[SEABED] %s: %d tris, %s .. %s" % (ob.name, sum(len(p.vertices) - 2 for p in me.polygons), (v.min(0) * [1, 1, 1]).round(1), v.max(0).round(1)))


# -- round the dorm island ---------------------------------------------------------------------------------------------
def to_line(x, y, a, b):
    d = np.array(b) - a
    t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1]) / (d @ d), 0, 1)
    return np.hypot(x - a[0] - t * d[0], y - a[1] - t * d[1])


def outside(x, y, poly):
    """metres outside of a closed outline, minus inside"""
    best, odd = np.full(x.shape, 1e9), np.zeros(x.shape, bool)
    for p, q in zip(poly, np.roll(poly, -1, 0)):
        best = np.minimum(best, to_line(x, y, p, q))
        if p[1] != q[1]:
            odd ^= ((p[1] > y) != (q[1] > y)) & (x < (q[0] - p[0]) * (y - p[1]) / (q[1] - p[1]) + p[0])
    return np.where(odd, -best, best)


def smax(a, b, k=0.35):
    return 0.5 * (a + b + np.sqrt((a - b) ** 2 + k * k)) - 0.5 * k * np.exp(-np.abs(a - b) / k)


def do_dorm():
    C = isle.Coast()

    class Mirrored:                         # the sand out at sea is what it is on the inner side of the cut: no land is lifted there
        width, rim = C.width, C.rim

        @staticmethod
        def nearest(x, y):
            i, d = C.nearest(x, y)
            return i, np.abs(d)
    xs, ys = 70.0 + ST * np.arange(-110, 476), -208.0 + ST * np.arange(-62, 356)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z, D, _ = isle.ground(C, X, Y)
    beach = isle.under_deck(X, Y, Z - 0.9 * step(1.7, 0.55, D))
    keep = (D > 0.55) & (beach > -2.75) & (X > 69.9) & (X < 176.05) & (Y > -208.05) & (Y < -118.05)     # what SM_DormIsland_Grass and _Beach have
    i, _ = C.nearest(X, Y)
    end = np.minimum(C.s[i], C.length - C.s[i]).reshape(X.shape)
    sandy = 1 - step(0.0, 10.0, end)        # 1 off the beach, 0 off the cliffs

    a, b = C.p[-1], C.p[0]                  # the beach was cut along the last bit of coast at both ends, and where it got deep
    ta, tb = a - C.p[-12], b - C.p[11]
    ta, tb = ta / np.hypot(*ta), tb / np.hypot(*tb)
    far = lambda p, t: p + t * (171.5 - p[0]) / t[0]
    out = outside(X, Y, np.concatenate([C.p, [far(a, ta), far(b, tb)]]))
    pier, bridge = to_line(X, Y, *PIER[:2]), to_line(X, Y, *BRIDGE[:2])
    s = np.minimum(np.minimum(out - 7.0, pier - 8.0), bridge - 5.0)

    natural = isle.ground(Mirrored, X, Y)[0]
    foot = np.where(D > 0, 0.0, -D)
    shelf = -1.6 - 0.32 * np.maximum(foot - 1.0, 0)
    z = shelf + (np.minimum(natural, 0.6) - shelf) * sandy
    z = smax(z, PIER[2] - 0.28 * np.maximum(pier - 3.5, 0))
    z = smax(z, BRIDGE[2] - 0.34 * np.maximum(bridge - 3.0, 0))
    z = z - np.where(s > 0, 0.40 * s + 0.085 * s * s, 0.0)
    rubble = np.zeros(X.shape)
    for x, y, low, high, half in ROCKS:     # a rock sits in a mound of its own rubble: a third of it, but nobody can stand on the mound
        q = np.hypot(X - x, Y - y) + 0.45 * half * fbm(X / 2.6, Y / 2.6, 206, 2)
        top = max(low + 0.1, min(low + 0.33 * min(high - low, 5.5), -0.7))
        heap = top - 0.50 * np.maximum(q - 0.95 * half, 0) ** 1.1
        rubble = np.maximum(rubble, step(-0.6, 0.4, heap - z))
        z = smax(z, heap, 0.5)

    cut = keep & (sandy > 0.5)
    near = np.where(cut, 0.0, 99.0)         # metres from the cut, up to 3
    for _ in range(12):
        for ax in (0, 1):
            for r in (1, -1):
                near = np.minimum(near, np.roll(near, r, ax) + ST)
    free = np.where(sandy > 0.5, step(0.0, 2.4, near), 1.0)
    rock = np.maximum(np.maximum((1 - sandy) * step(6.5, 2.0, foot), step(1.0, 4.5, s)) * 1.25, rubble * 0.9)
    rock = np.clip(rock + 0.55 * fbm(X / 3.4, Y / 3.4, 203, 3) - 0.1, 0, 1) * free
    big, crack = blocks(X / 2.3, Y / 2.3, 204, 0.9)
    small, crack2 = blocks(X / 0.85, Y / 0.85, 205, 0.9)
    z = z + free * (0.30 * fbm(X / 5.0, Y / 5.0, 201, 3) + 0.05 * vnoise(X / 1.1, Y / 1.1, 202))
    z = z + rock * (0.95 * (big - 0.5) + 0.32 * (small - 0.5) - 0.30 * (1 - crack))
    z = np.where(sandy > 0.5, natural + (z - natural) * free, z)
    z = np.where(cut, beach, np.minimum(z, 0.5))                                  # 15 cm under water: none of it is to be seen from the land

    use = (s <= FALL) & (cut | np.where(sandy > 0.5, ~keep, D <= 2.5))
    q = isle.grid_faces(len(xs), len(ys))
    u, c = use.ravel()[q], cut.ravel()[q]
    q = q[u.all(1) & ~c.all(1)]
    t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    ids = np.unique(t)
    back = np.full(X.size, -1)
    back[ids] = np.arange(len(ids))
    co = np.stack([X, Y, z], -1).reshape(-1, 3)[ids]
    shade = 1 - 0.55 * rock * (1 - np.minimum(crack, crack2 * 0.5 + 0.5))
    col = np.stack([rock, shade, np.zeros_like(rock)], -1).reshape(-1, 3)[ids]
    ob = write("SM_DormIsland_Seabed", DORM, co, back[t], None, col, ["MI_DormIsland_Seabed"])
    g = ob.vertex_groups.new(name="free")   # the points at the cut stay, the rest is thinned out
    stay = near.ravel()[ids] < 0.4
    g.add(np.nonzero(~stay)[0].tolist(), 1.0, "REPLACE")
    isle.apply(ob, "DECIMATE", ratio=0.13, vertex_group="free", use_collapse_triangulate=True)
    ob.data.shade_smooth()
    left = isle.verts(ob) * [1, -1, 1]
    want = co[stay & (near.ravel()[ids] == 0)]
    gap = max(np.abs(left - p).sum(1).min() for p in want)
    print("[SEABED] %d points of the cut, the worst is off by %.4f m; %.0f m2" % (len(want), gap, len(q) * ST * ST))
    finish(ob, DORM, 2.5)
    return ob


# -- round the main island ---------------------------------------------------------------------------------------------
def source(folder, name):
    """a worktree may be without SourceArt: then the other meshes are read from another checkout"""
    return os.path.join(folder.replace(ROOT, SRC), name + ".fbx")


def load(folder, name):
    bpy.ops.import_scene.fbx(filepath=source(folder, name), axis_forward="X", axis_up="Z")
    ob = bpy.context.selected_objects[0]
    m = np.array(ob.matrix_world)
    v = isle.verts(ob) @ m[:3, :3].T + m[:3, 3]
    f = [tuple(p.vertices) for p in ob.data.polygons]
    bpy.data.objects.remove(ob)
    return v * [1, -1, 1], f


def do_main():
    pts, faces = {}, []
    for name in ("SM_MainIsland_V2", "SM_Nature_Seabed", "SM_Nature_Volcano"):
        v, f = load(MAIN, name)
        print("[SEABED] %s %s .. %s" % (name, v.min(0).round(1), v.max(0).round(1)))
        key = [pts.setdefault(tuple(p), len(pts)) for p in np.round(v, 2).tolist()]
        faces += [[key[i] for i in p] for p in f]
    P = np.array(list(pts), float)
    edges = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            if a != b:
                edges.setdefault((min(a, b), max(a, b)), []).append((a, b, f))
    nxt, inner = {}, {}
    for e in edges.values():
        if len(e) == 1 and max(P[e[0][0]][2], P[e[0][1]][2]) < 0.3:
            a, b, f = e[0]
            nxt.setdefault(a, []).append(b)
            inner[(a, b)] = P[f].mean(0)
    lines = []
    starts = [a for a in nxt if not any(a in v for v in nxt.values())] + list(nxt)
    for a in starts:
        line = [a]
        while nxt.get(line[-1]):
            line.append(nxt[line[-1]].pop())
        if len(line) > 4:
            lines.append(line)
    print("[SEABED] cut lines of the main island: %s" % [(len(l), P[l[0]].round(1).tolist(), P[l[-1]].round(1).tolist()) for l in lines])
    co, tri, col = [], [], []
    for line in lines:
        p = P[line]
        loop = line[0] == line[-1]
        seg = np.diff(p, axis=0)
        side = np.array([inner[(a, b)] for a, b in zip(line, line[1:])]) - (p[:-1] + p[1:]) / 2
        n = np.stack([-seg[:, 1], seg[:, 0]], 1)
        n *= np.where((n * side[:, :2]).sum(1) > 0, -1, 1)[:, None]
        n /= np.maximum(np.hypot(*n.T), 1e-6)[:, None]
        arc = np.concatenate([[0], np.cumsum(np.hypot(seg[:, 0], seg[:, 1]))])
        mid = (arc[1:] + arc[:-1]) / 2
        num = max(4, int(arc[-1] / 1.7))
        S = np.linspace(0, arc[-1], num + 1)
        w = np.diff(arc)
        d = np.empty((num + 1, 2))
        for k, at in enumerate(S):          # which way is out: the mean over a few metres of the edge
            off = np.abs(mid - at)
            off = np.minimum(off, arc[-1] - off) if loop else off
            g = np.exp(-(off / 1.6) ** 2) * w
            d[k] = (n * g[:, None]).sum(0)
        d /= np.hypot(*d.T)[:, None]
        base = np.stack([np.interp(S, arc, p[:, k]) for k in range(3)], 1)
        first = len(co)
        co += p.tolist()
        rings = [0.7, 1.6, 2.7, 4.0, 5.5, 7.2, 9.1, 11.2, 13.5]
        at = []
        for r in rings:
            q = base.copy()
            q[:, :2] += d * r
            rough = fbm(q[:, 0] / 4.0, q[:, 1] / 4.0, 211, 3)
            q[:, 2] -= 0.22 * r + 0.075 * r * r * (1 + 0.35 * rough) - 0.5 * step(0, 4, r) * fbm(q[:, 0] / 2.2, q[:, 1] / 2.2, 212, 2)
            q[:, :2] += d * (0.10 * r * fbm(S / 5.0, r / 3.0, 213, 2))[:, None]
            if loop:
                q[-1] = q[0]
            at.append(len(co))
            co += q.tolist()
        i = k = 0                           # the edge as it is, sewn to the first even ring
        while i < len(p) - 1 or k < num:
            if k >= num or (i < len(p) - 1 and arc[i + 1] <= S[k + 1]):
                tri.append((first + i, first + i + 1, at[0] + k))
                i += 1
            else:
                tri.append((first + i, at[0] + k + 1, at[0] + k))
                k += 1
        for u, v in zip(at, at[1:]):
            for k in range(num):
                tri += [(u + k, u + k + 1, v + k + 1), (u + k, v + k + 1, v + k)]
    co = np.array(co)
    ob = write("SM_Nature_Seabed_Slope", MAIN, co, np.array(tri), None, np.ones((len(co), 3)), ["MI_MainIsland_Beach"])
    finish(ob, MAIN, 4.0)
    return ob


def look(obs, folder):
    """what a diver sees, without water: grey pictures to check the shapes"""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light, sc.display.shading.show_cavity, sc.display.shading.color_type = "STUDIO", True, "VERTEX"
    sc.render.resolution_x, sc.render.resolution_y = 960, 540
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.lens, cam.data.clip_end = 20, 900
    from mathutils import Vector
    v = json.load(open(os.path.join(folder, "views.json")))
    for name, eye, to in v:
        e, t = Vector((eye[0], -eye[1], eye[2])), Vector((to[0], -to[1], to[2]))
        cam.location, cam.rotation_euler = e, (t - e).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, name + ".png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    want = [a for a in args if "=" not in a] or ["dorm", "main"]
    SRC = os.path.normpath(next((a[4:] for a in args if a.startswith("src=")), ROOT))
    for d in (DORM, MAIN):
        os.makedirs(d, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    made = [f() for k, f in (("dorm", do_dorm), ("main", do_main)) if k in want]
    show = next((a[5:] for a in args if a.startswith("look=")), None)
    if show:
        for k, folder in [("SM_DormIsland_%s" % n, DORM) for n in ["Grass", "Beach"] + ["Cliff_0%d" % i for i in range(1, 9)]] + [("SM_MainIsland_V2", MAIN), ("SM_Nature_Seabed", MAIN)]:
            before = set(bpy.data.objects)
            bpy.ops.import_scene.fbx(filepath=source(folder, k), axis_forward="X", axis_up="Z")
            if folder == DORM:
                for o in set(bpy.data.objects) - before:
                    o.location.x, o.location.y = o.location.x + isle.ORIGIN[0], o.location.y - isle.ORIGIN[1]
        look(made, show)
