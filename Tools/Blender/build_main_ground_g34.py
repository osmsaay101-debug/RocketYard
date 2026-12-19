"""
G-34: the ground of the main island, made from the old terrain mesh so that everything stands where it stood.

  shape    SM_MainIsland_V2            the land people walk on (old heights; the road strip is part of it now)
           SM_Nature_Volcano (+ _LOD1) the rock: old heights plus gullies, ledges and outcrops where nobody walks
           SM_Nature_Seabed            what lies under the sea
  scatter  Tools/UE5/main_nature_layout_g34.json: where plants and stones stand (Unreal cm)
  mask     T_Main_GroundMask.png       R grass, G trodden earth, B rock (world XY, BOX)

  blender --background --factory-startup --python Tools/Blender/build_main_ground_g34.py -- [shape] [mask] [scatter]

Everything is in metres on Unreal's axes (x east, y south to north as in the level) and turned to Blender's (x, -y, z) when
a mesh is written. The material slots only name the ground for the footsteps; the look comes from one mask and one shader.
"""
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_dorm_island_g29 import blocks, fbm, rect_dist, step, vnoise            # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OLD = os.path.join(ROOT, "SourceArt", "Art", "MapOverhaul")
OUT = os.path.join(ROOT, "SourceArt", "Art", "MainIsland", "Nature")
LAYOUT = os.path.join(ROOT, "Tools", "UE5", "main_nature_layout_g34.json")
BOX = (-122.0, 56.0, -172.0, 152.0)                                               # x0 x1 y0 y1 of the mask
CELL = 0.25                                                                        # metres per pixel of the working maps
MASK_PX = 2048
SEA = 0.65
CRATER, MOUND = (-18.0, 100.0), (-17.0, 32.0)
SLOTS = ["MI_MainIsland_Beach", "MI_MainIsland_Grass", "MI_MainIsland_DirtRoad", "MI_MainIsland_CliffFoot", "MI_MainIsland_VolcanoRock"]
SAND, GRASS, ROAD, FOOT, ROCK = range(5)
# ground that feet have worn bare: x, y, radius x, radius y, how bare
WORN = [(-18.5, -32.0, 13.5, 11.0, 0.95), (-91.5, -69.5, 6.0, 8.0, 0.5), (-41.0, -95.0, 8.0, 7.0, 0.8), (-41.0, -111.0, 5.5, 6.0, 0.7), (-43.5, -123.0, 2.6, 2.6, 0.7),
        (33.0, -143.5, 8.0, 8.5, 0.85), (29.5, -139.0, 5.0, 4.5, 0.9), (-4.1, -100.5, 5.0, 5.0, 0.75), (-7.5, -26.0, 4.5, 4.5, 0.75), (-18.0, -3.0, 8.0, 8.5, 0.9),
        (9.0, -84.5, 4.0, 4.0, 0.6), (-18.6, -68.0, 3.0, 4.0, 0.6), (-45.2, -104.0, 2.5, 13.0, 0.6), (-40.5, -102.0, 5.0, 5.0, 0.7)]


# -- the old meshes ----------------------------------------------------------------------------------------------------
def load_fbx(name):
    """vertices on Unreal's axes (metres), triangles seen from above anticlockwise in Blender, material numbers"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=os.path.join(OLD, name + ".fbx"))
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    me = ob.data
    me.calc_loop_triangles()
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    mw = np.array(ob.matrix_world)
    v = v.reshape(-1, 3) @ mw[:3, :3].T + mw[:3, 3]
    t, m = np.empty(len(me.loop_triangles) * 3, int), np.empty(len(me.loop_triangles), int)
    me.loop_triangles.foreach_get("vertices", t)
    me.loop_triangles.foreach_get("material_index", m)
    return v * [1, -1, 1], t.reshape(-1, 3), m


def shape_of(a):
    return int(round((BOX[3] - BOX[2]) / a)), int(round((BOX[1] - BOX[0]) / a))


def centres(h, w):
    return np.meshgrid(BOX[0] + (np.arange(w) + 0.5) * (BOX[1] - BOX[0]) / w, BOX[2] + (np.arange(h) + 0.5) * (BOX[3] - BOX[2]) / h)


def raster(v, tri, value, top=False):
    """draws triangles into a map of CELL metres; value: per vertex (interpolated) or per triangle"""
    H, W = shape_of(CELL)
    out = np.full((H, W), np.nan)
    per_tri = len(value) == len(tri) and len(value) != len(v)
    px, py = (v[:, 0] - BOX[0]) / CELL - 0.5, (v[:, 1] - BOX[2]) / CELL - 0.5
    for i, t in enumerate(tri):
        x, y = px[t], py[t]
        x0, x1, y0, y1 = max(0, int(np.ceil(x.min()))), min(W - 1, int(np.floor(x.max()))), max(0, int(np.ceil(y.min()))), min(H - 1, int(np.floor(y.max())))
        d = (x[1] - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (y[1] - y[0])
        if x1 < x0 or y1 < y0 or abs(d) < 1e-9:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        a = ((gx - x[0]) * (y[2] - y[0]) - (x[2] - x[0]) * (gy - y[0])) / d
        b = ((x[1] - x[0]) * (gy - y[0]) - (gx - x[0]) * (y[1] - y[0])) / d
        ok = (a > -1e-6) & (b > -1e-6) & (a + b < 1 + 1e-6)
        z = value[i] if per_tri else value[t[0]] + a * (value[t[1]] - value[t[0]]) + b * (value[t[2]] - value[t[0]])
        old = out[y0:y1 + 1, x0:x1 + 1]
        out[y0:y1 + 1, x0:x1 + 1] = np.where(ok, np.fmax(old, z) if top else z, old)
    return out


def sample(a, x, y):
    """bilinear; a covers BOX"""
    h, w = a.shape
    fx, fy = np.clip((x - BOX[0]) / (BOX[1] - BOX[0]) * w - 0.5, 0, w - 1.001), np.clip((y - BOX[2]) / (BOX[3] - BOX[2]) * h - 0.5, 0, h - 1.001)
    i, j = fx.astype(int), fy.astype(int)
    u, v = fx - i, fy - j
    return (a[j, i] * (1 - u) + a[j, i + 1] * u) * (1 - v) + (a[j + 1, i] * (1 - u) + a[j + 1, i + 1] * u) * v


def blur(a, metres):
    """gaussian, edges repeated"""
    s = metres / CELL
    r = int(3 * s) + 1
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / s) ** 2)
    k /= k.sum()
    for ax in (0, 1):
        p = [(0, 0), (0, 0)]
        p[ax] = (r, r)
        b = np.pad(a, p, "edge")
        a = sum(c * np.take(b, np.arange(i, i + a.shape[ax]), axis=ax) for i, c in enumerate(k))
    return a


def distance(on, limit=12.0):
    """metres to the nearest pixel that is on (up to limit)"""
    d = np.where(on, 0.0, 1e6)
    n = int(limit / CELL)
    for ax in (1, 0):                                                              # exact: rows first, then columns over squares
        best = d.copy()
        for k in range(1, n + 1):
            for s in (-k, k):
                q = np.full_like(d, 1e6)
                a, b = [slice(None)] * 2, [slice(None)] * 2
                a[ax], b[ax] = (slice(s, None), slice(None, -s)) if s > 0 else (slice(None, s), slice(-s, None))
                q[tuple(a)] = d[tuple(b)]
                best = np.minimum(best, q + (k * CELL) ** 2)
        d = best
    return np.minimum(np.sqrt(d), limit)


class Maps:
    """what the old island tells: heights, where grass, sand and rock were, the road strips, the cornfield"""

    def __init__(self):
        self.v, self.t, self.m = load_fbx("SM_MainIsland_V2")
        H, W = shape_of(CELL)
        self.x, self.y = centres(H, W)
        self.z = raster(self.v, self.t, self.v[:, 2])
        self.hole = ~np.isfinite(self.z)
        self.z = np.where(self.hole, -4.0, self.z)
        mat = raster(self.v, self.t, self.m.astype(float))
        rv, rt, _ = load_fbx("SM_MainIsland_V2_Roads")
        self.road_z = raster(rv, rt, rv[:, 2], top=True)
        self.road = np.isfinite(self.road_z)
        self.road_d = distance(self.road)
        self.road_in = distance(~self.road, 3.0)                                   # how far inside the strip
        fv, ft, _ = self.field_mesh()
        self.field = np.isfinite(raster(fv, ft, fv[:, 2]))
        self.field_d = distance(self.field)
        self.rock0 = mat == 2
        wob = 0.30 * fbm(self.x / 4.2, self.y / 4.2, 51, 4) + 0.22 * fbm(self.x / 13.0, self.y / 13.0, 52, 2)
        gy, gx = np.gradient(blur(self.z, 0.5), CELL)
        self.nz = 1.0 / np.sqrt(1 + gx * gx + gy * gy)
        steep = step(0.80, 0.68, self.nz) * step(0.9, 1.6, self.z)
        steep *= 1 - step(1.5, 0.5, self.road_d)
        rock = blur(self.rock0.astype(float), 1.5)
        self.rock = np.maximum(step(0.36, 0.64, rock + wob), steep * step(-0.35, 0.1, wob + 0.15))
        inland = blur((mat == 1).astype(float), 1.1)
        land = np.maximum(inland, blur(self.rock0.astype(float), 1.1))
        wob2 = 0.26 * fbm(self.x / 3.1, self.y / 3.1, 53, 4) + 0.28 * fbm(self.x / 11.0, self.y / 11.0, 54, 2)
        self.grass = step(0.30, 0.72, land + wob2) * step(1.15, 1.75, self.z + 0.5 * wob2)
        r = np.hypot(self.x - CRATER[0], self.y - CRATER[1])
        self.rock = np.where(r < 18.0, 1.0, self.rock)                             # inside the crater: rock and ash

    @staticmethod
    def field_mesh():
        for d in (os.path.join(OLD, "Farm"), OLD):
            p = os.path.join(d, "SM_Farm_OrganicSoilField.fbx")
            if os.path.exists(p):
                return load_fbx(os.path.relpath(p, OLD)[:-4])
        raise FileNotFoundError("SM_Farm_OrganicSoilField.fbx")

    def ground(self, x, y):
        """height of the new walkable ground: the old one, lifted to the road strip"""
        return sample(self.lifted, x, y)

    def lift(self):
        """the road strip lay 18 cm above the ground: now the ground itself comes up to it"""
        up = np.where(self.road, self.road_z - self.z, 0.0)
        near, w = up.copy(), self.road.astype(float)
        for _ in range(3):                                                         # spread the strip's height sideways
            near, w = blur(near, 0.6), blur(w, 0.6)
            near, w = np.where(self.road, up, near), np.where(self.road, 1.0, w)
        side = near / np.maximum(w, 1e-3)
        self.up = np.where(self.road, up, side * step(1.7, 0.0, self.road_d))
        self.up = np.where(self.hole, 0.0, self.up)
        # the checkpoint's floor (G-36) lies at 4.03 m: the ground under it and under its west ramp must stay below
        out = np.hypot(np.maximum(np.abs(self.x - 34.8) - 4.4, 0), np.maximum(np.abs(self.y + 144.0) - 3.6, 0))
        self.up -= np.maximum(self.z + self.up - 4.0, 0.0) * step(3.5, 0.3, out)
        self.lifted = self.z + self.up
        return self.lifted


# -- trodden earth -------------------------------------------------------------------------------------------------------
def earth(M, trees):
    """0..1: how bare the ground is"""
    x, y = M.x, M.y
    n1, n2, n3 = fbm(x / 1.7, y / 1.7, 61, 4), fbm(x / 6.0, y / 6.0, 62, 3), fbm(x / 0.6, y / 0.6, 63, 2)
    # roads: two wheel tracks, some grass left between them, torn edges
    edge = M.road_in - M.road_d + 0.75 * n1 + 0.25 * n3
    road = step(-0.35, 0.75, edge)
    mid = step(0.95, 1.55, M.road_in + 0.2 * n1) * step(-0.45, 0.15, n2 + 0.35 * n1)
    g = road * (1.0 - 0.72 * mid)
    for cx, cy, rx, ry, k in WORN:
        d = np.hypot((x - cx) / rx, (y - cy) / ry)
        g = np.maximum(g, k * step(1.15, 0.55, d + 0.28 * n2 + 0.22 * n1))
    g = np.maximum(g, 0.95 * step(1.6, 0.2, M.field_d + 0.9 * n1 + 0.5 * n2))
    near = np.zeros_like(x)
    for tx, ty in trees:
        i, j = int((tx - BOX[0]) / CELL), int((ty - BOX[2]) / CELL)
        r = int(4 / CELL)
        s = (slice(max(0, j - r), j + r), slice(max(0, i - r), i + r))
        d = np.hypot(x[s] - tx, y[s] - ty)
        near[s] = np.maximum(near[s], step(3.6, 0.3, d))
    g = np.maximum(g, near * np.clip(0.50 + 0.55 * n1 + 0.25 * n2, 0, 0.9))         # under the trees the grass is thin
    g = np.maximum(g, 0.6 * step(0.40, 0.62, n2 + 0.3 * n1))                      # a bare patch here and there
    foot = blur(M.rock, 1.2)
    g = np.maximum(g, 0.8 * step(0.16, 0.5, foot + 0.25 * n1))                   # grit that fell off the rock
    return np.clip(g, 0, 1) * step(0.1, 0.8, blur(M.grass, 0.8) + 0.2 * n1) ** np.where(M.road_d < 1.5, 0.0, 1.0)     # earth is under turf, not on the sand


def do_mask(M, trees):
    H = W = MASK_PX
    x, y = centres(H, W)
    fine = 0.10 * fbm(x / 0.55, y / 0.55, 71, 3)                                   # the working maps are coarser than the picture
    g = earth(M, trees)
    out = np.ones((H, W, 4), np.float32)
    for c, a in enumerate((M.grass, g, M.rock)):
        s = sample(a, x, y)
        out[..., c] = np.clip(s + fine * 4 * s * (1 - s), 0, 1)
    im = bpy.data.images.new("T_Main_GroundMask", W, H)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(out[::-1].ravel())                                       # the first row of the texture is the smallest y
    os.makedirs(os.path.join(OUT, "Textures"), exist_ok=True)
    im.filepath_raw, im.file_format = os.path.join(OUT, "Textures", "T_Main_GroundMask.png"), "PNG"
    im.save()
    np.savez_compressed(os.path.join(ROOT, "Tools", "Blender", "Work", "main_ground_g34.npz"), z=M.lifted, grass=M.grass, earth=g, rock=M.rock, nz=M.nz,
                        road_d=np.where(M.road, -M.road_in, M.road_d), field_d=M.field_d, hole=M.hole)
    print("[GROUND] mask written, mean grass %.2f earth %.2f rock %.2f" % (M.grass.mean(), g.mean(), M.rock.mean()))


# -- the volcano ----------------------------------------------------------------------------------------------------------
def relief(M, x, y, z):
    """how far the rock moves up (metres); nothing where people walk, at the cave mouth and inside the crater"""
    solid = sample(blur(M.rock0.astype(float), 1.3), x, y)
    w = step(0.70, 1.0, solid)
    r = np.hypot(x - CRATER[0], y - CRATER[1])
    w = w * step(15.5, 20.5, r) * step(2.0, 9.0, rect_dist(x, y, (-24.5, -11.5, -8.0, 9.0)))
    w = w * step(2.5, 7.0, sample(M.road_d, x, y))
    cone = step(46.0, 66.0, y + 3.0 * vnoise(x / 9.0, 0.5, 81))
    h = np.zeros_like(x)
    for (cx, cy), k, amp, n in ((CRATER, cone, 2.0, 15), (MOUND, 1 - cone, 0.85, 13)):
        a, d = np.arctan2(y - cy, x - cx), np.hypot(x - cx, y - cy)
        c, s = np.cos(a) * n / 6.283, np.sin(a) * n / 6.283
        bend = 0.55 * fbm(x / 14.0, y / 14.0, 83, 3)
        q = vnoise(c * 1.6 + bend, s * 1.6 + bend, 84) + 0.5 * vnoise(c * 3.7 + bend * 2, s * 3.7 + 7, 85)
        ridge = 1 - np.abs(np.clip(q * 1.15, -1, 1)) * 2.0                        # sharp ribs between the gullies
        h = h + k * amp * ridge * step(3.0, 22.0, d)
    t = z / 2.7 + 0.8 * fbm(x / 10.0, y / 10.0, 86, 3)
    f = t - np.floor(t)
    h = h + (0.8 + 0.25 * cone) * (step(0.60, 0.94, f) - f) * 1.9               # beds of old lava: ledges
    b, crack = blocks(x / 3.4 + 0.3 * vnoise(x / 2, y / 2, 87), y / 3.4, 88, 1.4)
    crag = step(0.0, 0.4, fbm(x / 12.0, y / 12.0, 89, 3))
    h = h + crag * ((b - 0.25) * 2.1 - 0.9 * (1 - crack)) * (0.8 + 0.4 * cone)
    h = h + 0.22 * fbm(x / 1.9, y / 1.9, 90, 2)
    cave = rect_dist(x, y, (-36.0, 1.5, 2.0, 92.0)) < 3.0                           # rooms below: never thinner than before
    return np.maximum(h, np.where(cave, -0.25, -1.1)) * w


# -- meshes -----------------------------------------------------------------------------------------------------------------
def refine(v, t, m, mark):
    """splits the marked triangles in four; neighbours are cut so that no edge is left open. mark: per edge midpoint -> bool"""
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), axis=1)
    edges, at = np.unique(e, axis=0, return_inverse=True)
    at = at.ravel().reshape(3, -1).T
    cut = mark(v[edges].mean(1))
    new = np.full(len(edges), -1)
    new[cut] = len(v) + np.arange(cut.sum())
    v2 = np.concatenate([v, v[edges[cut]].mean(1)])
    tri, mat = [], []
    for (a, b, c), k, (ab, bc, ca) in zip(t.tolist(), m.tolist(), new[at].tolist()):
        n = (ab >= 0) + (bc >= 0) + (ca >= 0)
        if n == 0:
            q = [(a, b, c)]
        elif n == 3:
            q = [(a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)]
        else:
            while not (ab >= 0 and (n == 1 or ca < 0)):                             # turn it until the cut edges are ab (and bc)
                a, b, c, ab, bc, ca = b, c, a, bc, ca, ab
            q = [(a, ab, c), (ab, b, c)] if n == 1 else [(ab, b, bc), (a, ab, bc), (a, bc, c)]
        tri += q
        mat += [k] * len(q)
    return v2, np.array(tri), np.array(mat)


def normals(v, t):
    """smooth vertex normals on Unreal's axes"""
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n *= np.sign(n[:, 2:3] + 1e-12)                                              # a height field: up is out
    out = np.zeros_like(v)
    for k in range(3):
        np.add.at(out, t[:, k], n)
    return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def write(name, v, t, slot, nrm, col, slots=SLOTS, folder=OUT, obj=None):
    used = np.unique(t)
    back = np.full(len(v), -1)
    back[used] = np.arange(len(used))
    p = v[used]
    f = back[t]
    q = np.cross(p[f[:, 1]] - p[f[:, 0]], p[f[:, 2]] - p[f[:, 0]])
    f = np.where(q[:, 2:3] > 0, f[:, ::-1], f)                                     # y is mirrored on the way to Blender
    me = bpy.data.meshes.new(obj or name)
    me.from_pydata((p * [1, -1, 1]).tolist(), [], f.tolist())
    have = [k for k in range(len(slots)) if (slot == k).any()]
    for k in have:
        me.materials.append(bpy.data.materials.get(slots[k]) or bpy.data.materials.new(slots[k]))
    me.polygons.foreach_set("material_index", np.array([have.index(k) for k in slot], np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    idx = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", idx)
    uv = me.uv_layers.new(name="UVMap")
    uv.data.foreach_set("uv", (p[idx][:, :2] / 4.0).astype(np.float32).ravel())
    c = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    rgba = np.ones((len(idx), 4), np.float32)
    rgba[:, 0] = np.clip(col[used][idx], 0, 1)
    c.data.foreach_set("color", rgba.ravel())
    me.normals_split_custom_set((nrm[used][idx] * [1, -1, 1]).tolist())
    ob = bpy.data.objects.new(obj or name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    os.makedirs(folder, exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(folder, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                             axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    print("[GROUND] %s: %d tris, slots %s, %s .. %s" % (name, len(f), [slots[k] for k in have], p.min(0).round(2), p.max(0).round(2)))
    bpy.data.objects.remove(ob)


def do_shape(M):
    v, t, m = M.v.copy(), M.t, M.m
    rock0 = blur(M.rock0.astype(float), 1.3)
    near_road = lambda p: sample(M.road_d, p[:, 0], p[:, 1]) < 1.6
    v, t, m = refine(v, t, m, near_road)
    # pieces: by the triangle's middle. The volcano piece ends inside the rock, where its two levels of detail still agree
    c = v[t].mean(1)
    solid = sample(rock0, c[:, 0], c[:, 1])
    far = np.hypot(c[:, 0] - CRATER[0], c[:, 1] - CRATER[1]) < 16.0
    volcano = (m == 2) & (solid > 0.86) & ~far & (rect_dist(c[:, 0], c[:, 1], (-24.5, -11.5, -8.0, 4.0)) > 1.5)
    under = (v[t][..., 2].max(1) < -0.55)

    def lifted(p):
        q = p.copy()
        q[:, 2] += sample(M.up, p[:, 0], p[:, 1])
        return q

    def rocky(p):
        d = relief(M, p[:, 0], p[:, 1], p[:, 2])
        q = p.copy()
        q[:, 2] += d
        return q, d
    # LOD 1 of the volcano: the old grid, moved. LOD 0: every triangle away from the border in four
    edge_v = np.zeros(len(v), bool)
    edge_v[np.intersect1d(np.unique(t[volcano]), np.unique(t[~volcano]))] = True
    vol_t = t[volcano]
    free = ~edge_v[vol_t].any(1)
    base, _ = rocky(lifted(v))
    e = np.sort(np.concatenate([vol_t[:, [0, 1]], vol_t[:, [1, 2]], vol_t[:, [2, 0]]]), axis=1)
    inner = np.zeros(len(e), bool)
    key = e[:, 0].astype(np.int64) * len(v) + e[:, 1]
    ok = np.tile(free, 3)
    bad = np.unique(key[~ok])
    fine_keys = np.setdiff1d(np.unique(key), bad)
    mids = {}
    for k in fine_keys:
        mids[k] = True
    ek = np.unique(key)
    all_mid = v[np.stack([ek // len(v), ek % len(v)], 1)].mean(1)
    table = {tuple(np.round(q, 4)): (k in mids) for k, q in zip(ek, all_mid)}
    fv, ft, _ = refine(v, vol_t, np.zeros(len(vol_t), int), lambda p: np.array([table.get(tuple(np.round(q, 4)), False) for q in p]))
    del inner
    fine, _ = rocky(lifted(fv))
    n_base = normals(base, t)
    n_fine = normals(fine, ft)
    n_fine[:len(v)][edge_v] = n_base[edge_v]                                        # no seam where the pieces meet

    def hollow(p, tri):
        """0 in a gully, 1 in the open: height against the neighbours'"""
        s, n = np.zeros(len(p)), np.zeros(len(p))
        for a, b in ((0, 1), (1, 2), (2, 0)):
            for i, j in ((a, b), (b, a)):
                np.add.at(s, tri[:, i], p[tri[:, j], 2])
                np.add.at(n, tri[:, i], 1)
        d = s / np.maximum(n, 1) - p[:, 2]
        return np.clip(0.75 - d * 1.6, 0.0, 1.0)
    col0, col1 = hollow(base, t), hollow(fine, ft)
    col1[:len(v)][edge_v] = col0[edge_v]
    write("SM_Nature_Volcano", fine, ft, np.full(len(ft), ROCK), n_fine, col1)
    write("SM_Nature_Volcano_LOD1", base, vol_t, np.full(len(vol_t), ROCK), n_base, col0, folder=os.path.join(OUT, "LOD"), obj="SM_Nature_Volcano")

    # the land: which ground a triangle is called decides the footstep and which textures its shader reads
    g, r = sample(M.grass, v[:, 0], v[:, 1])[t], sample(M.rock, v[:, 0], v[:, 1])[t]
    rd = sample(np.where(M.road, -M.road_in, M.road_d), c[:, 0], c[:, 1])
    wet = v[t][..., 2].min(1) < 1.9
    slot = np.full(len(t), GRASS)
    slot[(rd < -0.1)] = ROAD
    slot[(g.min(1) < 0.995) | wet] = SAND
    sandy = (slot == SAND) & (g.mean(1) > 0.5) & ~wet
    slot[r.max(1) > 0.005] = FOOT
    slot[(r.min(1) > 0.995)] = ROCK
    land = ~volcano & ~under
    write("SM_MainIsland_V2", base, t[land], slot[land], n_base, np.where(sample(M.rock, v[:, 0], v[:, 1]) > 0.5, col0, 1.0))
    write("SM_Nature_Seabed", base, t[under & ~volcano], np.full((under & ~volcano).sum(), SAND), n_base, np.ones(len(v)))
    old = M.v[:, 2]
    walk = sample(M.rock0.astype(float), M.v[:, 0], M.v[:, 1]) < 0.01
    d = base[:len(old), 2] - old
    off = walk & (sample(M.road_d, M.v[:, 0], M.v[:, 1]) > 1.8)
    print("[GROUND] ground away from road and rock moved by at most %.3f m; beside and on roads by %.3f..%.3f; sandy grass tris %d" % (
        np.abs(d[off]).max(), d[walk & ~off].min(), d[walk & ~off].max(), sandy.sum()))


# -- plants and stones ----------------------------------------------------------------------------------------------------
def do_scatter(M, data):
    rng = np.random.default_rng(34)
    x, y = M.x, M.y
    g = earth(M, [(a["loc"][0] / 100, a["loc"][1] / 100) for a in data["trees"]])
    top = M.lifted + relief(M, x, y, M.z)
    gy, gx = np.gradient(blur(top, 0.35), CELL)
    flat = 1.0 / np.sqrt(1 + gx * gx + gy * gy)

    def dots(pts):
        on = np.zeros(x.shape, bool)
        for px, py in pts:
            on[int((py - BOX[2]) / CELL), int((px - BOX[0]) / CELL)] = True
        return distance(on, 14.0)
    tree_d = dots([(a["loc"][0] / 100, a["loc"][1] / 100) for a in data["trees"]])
    rock_d = dots([(a["loc"][0] / 100, a["loc"][1] / 100) for a in data["rocks"]])
    stone_d = dots([(a["loc"][0] / 100, a["loc"][1] / 100) for k in ("stones", "bushes") for a in data[k]])
    wall_d = np.full(x.shape, 50.0)                                                # distance to buildings and things to use
    for b in data["boxes"]:
        if any(k in b["label"] for k in ("Boat", "Ship", "Patrol", "Cave_", "Cornfield")):
            continue
        ox, oy, ex, ey = b["o"][0] / 100, b["o"][1] / 100, b["e"][0] / 100, b["e"][1] / 100
        wall_d = np.minimum(wall_d, np.hypot(np.maximum(np.abs(x - ox) - ex, 0), np.maximum(np.abs(y - oy) - ey, 0)))
    cave_d = rect_dist(x, y, (-25.0, -11.0, -9.0, 9.0))
    free = step(0.25, 0.7, wall_d) * (cave_d > 0) * (M.field_d > 1.3) * (M.road_d > 0.35) * ~M.hole * (rock_d > 2.6) * (stone_d > 0.9) * (tree_d > 0.45)
    n1, n2, n3 = fbm(x / 5.0, y / 5.0, 101, 3), fbm(x / 14.0, y / 14.0, 102, 2), fbm(x / 3.0, y / 3.0, 103, 3)
    bare = np.clip(g, 0, 1)
    lawn = free * step(0.55, 0.9, M.grass) * (1 - M.rock) * (1 - 0.85 * bare) * step(0.72, 0.85, flat)
    side = step(0.35, 0.8, M.road_d) * step(4.5, 1.0, M.road_d)                   # the strip along the roads
    wood = step(8.0, 2.5, tree_d)
    edge = step(0.3, 1.0, wall_d) * step(3.0, 0.8, wall_d)
    shore = free * step(0.15, 0.4, M.grass) * step(0.95, 0.7, M.grass) * (1 - M.rock) * step(1.25, 1.5, top)
    foot = step(0.04, 0.3, M.rock) * step(0.95, 0.6, M.rock) * free
    beach = free * (top > 0.4) * (M.grass < 0.15) * (M.rock < 0.1) * (1 - bare)
    want = {                                                                       # per square metre, nearest neighbour
        "GrassTuftA": (lawn * (0.08 + 0.30 * step(-0.1, 0.35, n1) + 0.35 * side + 0.35 * edge + 0.12 * wood), 0.45),
        "MeadowGrass": (lawn * (0.02 + 0.32 * step(0.08, 0.4, n2) + 0.22 * side + 0.25 * edge) * (1 - 0.6 * wood), 0.5),
        "Weed": (free * (1 - M.rock) * step(0.3, 0.7, M.grass) * (0.015 + 0.10 * side + 0.12 * edge + 0.05 * wood), 0.6),
        "Fern": (lawn * wood * 0.20 * step(-0.05, 0.25, n1), 0.9),
        "FlowersA": (lawn * (1 - 0.8 * wood) * 0.22 * step(0.18, 0.4, n3 * 0.5 + n2 * 0.7) + lawn * side * 0.02, 0.5),
        "FlowersB": (lawn * 0.20 * step(0.2, 0.42, 0.5 * n3 - 0.7 * n2) + lawn * wood * 0.012, 0.5),
        "LeafLitter": (free * step(0.3, 0.7, M.grass) * step(0.6, 0.2, M.rock) * step(4.2, 1.8, tree_d) * 0.16, 1.1),
        "Twigs": (free * step(0.3, 0.7, M.grass) * step(0.6, 0.2, M.rock) * step(4.5, 2.0, tree_d) * 0.05, 1.6),
        "Pebbles": (foot * 0.16 + beach * 0.010 + free * step(1.8, 0.7, M.road_d) * 0.035, 1.8),
        "BeachGrass": (shore * (0.10 + 0.35 * step(0.0, 0.3, n1)), 0.8),
        "BeachVine": (shore * 0.05 * step(0.0, 0.3, -n1), 2.5),
        "SeaWrack": (free * step(0.80, 0.9, top) * step(1.25, 1.05, top) * (M.rock < 0.1) * 0.06, 3.0),
    }
    far_path = (M.road_d > 4.5) & (cave_d > 4.0) & (wall_d > 4.0) & (M.field_d > 3.5) & (tree_d > 2.2) & (rock_d > 5.0) & (stone_d > 3.0)
    crater = np.hypot(x - CRATER[0], y - CRATER[1]) > 22.0
    coast = step(0.2, 0.5, top) * step(3.2, 1.8, top) * far_path
    stones = {
        "Rock_Boulder_A": (far_path * crater * foot * step(0.0, 0.3, n2 + 0.2) * 0.05 + coast * (M.rock > 0.5) * 0.04, 6.0),
        "Rock_Boulder_B": (far_path * crater * foot * 0.06 + coast * 0.012, 4.0),
        "Rock_Crag_B": (coast * step(0.62, 0.45, flat) * 0.05, 9.0),
        "Rock_Crag_A": (coast * step(0.55, 0.4, flat) * 0.03, 13.0),
        "Rock_Slab": (far_path * crater * foot * 0.015 + coast * step(0.5, 0.8, flat) * 0.010, 8.0),
    }
    out, taken = {}, {}
    sizes = {"GrassTuftA": (0.8, 1.35), "MeadowGrass": (0.75, 1.2), "Weed": (0.7, 1.3), "Fern": (0.8, 1.3), "Pebbles": (0.5, 1.0), "Rock_Boulder_A": (0.6, 1.25), "Rock_Boulder_B": (0.6, 1.5),
             "Rock_Crag_B": (0.8, 1.4), "Rock_Crag_A": (0.9, 1.4), "Rock_Slab": (0.7, 1.2)}
    for name, (dens, gap) in list(stones.items()) + list(want.items()):
        dens = np.clip(dens, 0, None) * CELL * CELL
        j, i = np.nonzero(rng.random(dens.shape) < dens)
        order = rng.permutation(len(i))
        cells, rows = {}, []
        big = name.startswith("Rock_")
        for k in order:
            px, py = x[j[k], i[k]] + rng.uniform(-0.5, 0.5) * CELL, y[j[k], i[k]] + rng.uniform(-0.5, 0.5) * CELL
            key = (int(px // gap), int(py // gap))
            if any(np.hypot(px - a, py - b) < gap for u in (-1, 0, 1) for v in (-1, 0, 1) for a, b in cells.get((key[0] + u, key[1] + v), ())):
                continue
            if any(np.hypot(px - a, py - b) < r for a, b, r in taken.get((int(px // 4), int(py // 4)), ())):
                continue                                                           # not inside a boulder
            cells.setdefault(key, []).append((px, py))
            s = rng.uniform(*sizes.get(name, (0.85, 1.2)))
            if big:
                for u in (-1, 0, 1):
                    for v in (-1, 0, 1):
                        taken.setdefault((int(px // 4) + u, int(py // 4) + v), []).append((px, py, (2.6 if "Crag" in name else 1.3) * s))
            lean = 0.35 if big or name in ("MeadowGrass", "Fern", "BeachGrass") else 1.0
            z = float(sample(top, px, py)) - (0.18 * s if big else 0.0)
            if big and z < 6.0 and np.hypot(px - CRATER[0], py - CRATER[1]) < 17.0:  # the floor of the crater is the rocket site
                continue
            rows.append([round(float(px) * 100, 1), round(float(py) * 100, 1), round(z * 100, 1), round(float(rng.uniform(0, 360)), 1), round(float(-sample(gx, px, py) * lean), 3),
                         round(float(-sample(gy, px, py) * lean), 3), round(float(s), 3)])
        out[name] = rows
    at = lambda px, py: round(float(sample(top, px, py)) * 100, 1)
    feet = [(a["loc"][0] / 100, a["loc"][1] / 100) for a in data["trees"]]
    out["ground_at"], moved = {}, []                                              # where the old stones and bushes go: not into a tree
    for kind, clear in (("rocks", 3.6), ("stones", 1.9), ("bushes", 1.5)):
        for a in data[kind]:
            px, py = a["loc"][0] / 100, a["loc"][1] / 100
            near = lambda u, v: min(np.hypot(u - c, v - d) for c, d in feet)
            if near(px, py) < clear:
                ways = [(r, near(px + r * np.cos(q), py + r * np.sin(q)), px + r * np.cos(q), py + r * np.sin(q)) for r in np.arange(0.4, 7.0, 0.4) for q in np.arange(0, 6.28, 0.39)]
                _, _, px, py = next(w for w in ways if w[1] >= clear and sample(M.road_d, w[2], w[3]) > 4.0 and sample(wall_d, w[2], w[3]) > 2.0)
                moved.append(a["label"])
            out["ground_at"][a["label"]] = [round(float(px) * 100), round(float(py) * 100), at(px, py)]
    print("[GROUND] moved out of the way of a tree:", moved)
    # trees that stood on one of those stones come down
    out["tree_down"] = {a["label"]: at(*f) - 20.0 for a, f in zip(data["trees"], feet) if a["loc"][2] - at(*f) > 10.0}
    print("[GROUND] trees down:", out["tree_down"])
    walk = ~M.hole & (blur(M.rock0.astype(float), 0.5) < 0.01) & (M.z > 0.0)                         # for `check`: the old ground, every 2 m
    out["old_ground"] = [[round(float(x[j, i]) * 100), round(float(y[j, i]) * 100), round(float(M.z[j, i]) * 100, 1), int(M.road_d[j, i] < 1.9)]
                         for j in range(4, x.shape[0], 8) for i in range(4, x.shape[1], 8) if walk[j, i]]
    json.dump(out, open(LAYOUT, "w"), separators=(",", ":"))
    print("[GROUND] scatter", {k: len(v) for k, v in out.items()})


def old_things():
    return json.load(open(os.path.join(ROOT, "Tools", "UE5", "main_trees_g34.json")))


if __name__ == "__main__":
    want = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
    want = want or ["shape", "mask", "scatter"]
    maps, old = Maps(), old_things()
    maps.lift()
    if "shape" in want:
        do_shape(maps)
    if "mask" in want:
        do_mask(maps, [(a["loc"][0] / 100, a["loc"][1] / 100) for a in old["trees"]])
    if "scatter" in want:
        do_scatter(maps, old)
