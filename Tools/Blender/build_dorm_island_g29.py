"""
G-29: the dorm island itself. A natural outline, high rock cliffs on every side but the east, where the beach and the pier are.

  shape    SM_DormIsland_Grass, SM_DormIsland_Beach   ground (one height function, cut in two so footsteps tell sand from grass)
           SM_DormIsland_Cliff_01..08                 the cliff wall, a displaced shell round the coast
  rocks    SM_Dorm_Rock_Crag_A/B/C, _Boulder_A/B/C, _Slab, _Pebbles, _SeaStack
  mask     T_DormIsland_Mask.png                      R grass, G trodden earth, B wet sand (world XY, see MASK_BOX)
  scatter  Tools/UE5/dorm_island_layout_g29.json      where the trees, plants and rocks stand, with the ground height

  blender --background --factory-startup --python Tools/Blender/build_dorm_island_g29.py -- [shape] [rocks] [mask] [scatter]

Everything here is in metres on Unreal's axes (x east, y: -141 is the gate side, -185 the back of the cell block) and is
turned to Blender's (x, -y, z) round ORIGIN when the meshes are written. What stands on the island keeps its height: the
compound inside the fence, the bridge landing and the sand under the pier are the old surface.
"""
import json
import math
import os
import sys

import bpy
import numpy as np

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "DormIsland")
LAYOUT = os.path.join(ROOT, "Tools", "UE5", "dorm_island_layout_g29.json")
ORIGIN = (115.0, -163.0)
FENCE = (87.8, 135.5, -185.5, -141.2)       # x0 x1 y0 y1
MASK_BOX = (65.0, 177.0, -219.0, -107.0)    # x0 x1 y0 y1 of the mask texture
BRIDGE_Y, PIER_Y, SEA = -144.0, -149.0, 0.65

# the cliff's foot line from the north end of the beach, round the west, to its south end
COAST = [(149.5, -133.6), (146.0, -130.6), (141.5, -130.2), (137.0, -127.0), (130.5, -126.2), (125.5, -129.0), (119.5, -127.6), (113.0, -123.4),
         (106.5, -123.0), (101.5, -126.4), (96.0, -126.8), (90.5, -123.8), (84.5, -125.2), (80.8, -130.0), (80.2, -136.0), (81.8, -141.0),
         (82.2, -147.0), (79.6, -152.0), (75.0, -156.0), (73.4, -162.0), (76.2, -167.5), (76.8, -173.0), (73.0, -178.5), (72.6, -185.0),
         (76.2, -190.5), (80.0, -195.0), (86.0, -198.6), (92.5, -197.6), (98.0, -199.8), (103.5, -203.6), (110.0, -203.8), (115.5, -200.2),
         (121.5, -198.8), (127.0, -201.6), (133.0, -202.4), (138.0, -199.4), (143.5, -198.8), (148.0, -195.8), (151.0, -192.6)]
# the sand's height going east through the pier (the old beach) and how far the waterline moves with y
PROFILE = [(134.0, 4.41), (135.5, 4.40), (138.0, 4.33), (142.0, 3.68), (146.0, 2.77), (150.0, 1.89), (151.5, 1.65), (152.0, 1.59), (154.0, 1.46),
           (156.0, 0.97), (158.0, -0.02), (160.0, -1.02), (162.0, -1.70), (166.0, -2.3), (172.0, -2.8), (190.0, -3.4)]
SHORE = [(-205.0, -26.0), (-199.0, -15.0), (-195.0, -8.5), (-190.0, -2.5), (-184.0, 2.6), (-177.0, 5.0), (-170.0, 4.4), (-163.0, 2.2), (-156.0, 0.6),
         (-149.0, 0.0), (-143.0, -1.4), (-138.0, -4.2), (-134.0, -8.5), (-130.0, -15.0), (-124.0, -26.0)]


# -- noise -----------------------------------------------------------------------------------------------------------
def rnd(ix, iy, seed):
    m = np.uint64(0xFFFFFFFF)
    h = (ix.astype(np.int64).astype(np.uint64) * np.uint64(374761393) + iy.astype(np.int64).astype(np.uint64) * np.uint64(668265263)
         + np.uint64(seed * 1442695041 % (1 << 32))) & m
    h = ((h ^ (h >> np.uint64(13))) * np.uint64(1274126177)) & m
    h = ((h ^ (h >> np.uint64(15))) * np.uint64(2246822519)) & m
    return (h ^ (h >> np.uint64(16))).astype(np.float64) / 4294967295.0


def vnoise(x, y, seed=0):
    """-1..1, features about 1 unit wide"""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)
    a, b, c, d = rnd(ix, iy, seed), rnd(ix + 1, iy, seed), rnd(ix, iy + 1, seed), rnd(ix + 1, iy + 1, seed)
    return ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy) * 2 - 1


def fbm(x, y, seed=0, octaves=4, gain=0.5):
    s, a, n = 0.0, 1.0, 0.0
    for o in range(octaves):
        s = s + a * vnoise(np.asarray(x) * 2 ** o, np.asarray(y) * 2 ** o, seed + 17 * o)
        n += a
        a *= gain
    return s / n


def blocks(x, y, seed, tilt=0.8):
    """Broken rock: flat tilted faces (0..1) split by cracks. Returns height and crack (0 in the crack, 1 on the block)."""
    x, y = np.broadcast_arrays(np.asarray(x, float), np.asarray(y, float))
    ix, iy = np.floor(x), np.floor(y)
    f1, f2 = np.full(x.shape, 9.0), np.full(x.shape, 9.0)
    h = np.zeros(x.shape)
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            cx, cy = ix + i, iy + j
            dx, dy = x - cx - 0.1 - 0.8 * rnd(cx, cy, seed), y - cy - 0.1 - 0.8 * rnd(cx, cy, seed + 1)
            d = np.sqrt(dx * dx + dy * dy)
            v = rnd(cx, cy, seed + 2) + tilt * ((rnd(cx, cy, seed + 3) - 0.5) * dx + (rnd(cx, cy, seed + 4) - 0.5) * dy)
            near = d < f1
            f2 = np.where(near, f1, np.minimum(f2, d))
            h = np.where(near, v, h)
            f1 = np.where(near, d, f1)
    return h, step(0.0, 0.14, f2 - f1)


def step(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def catmull(P, per):
    P = [np.array(p, float) for p in P]
    out = []
    for i in range(len(P) - 1):
        a, b, c, d = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
        for k in range(per):
            u = k / per
            out.append(0.5 * (2 * b + (c - a) * u + (2 * a - 5 * b + 4 * c - d) * u * u + (3 * b - a - 3 * c + d) * u ** 3))
    return np.array(out + [P[-1]])


# -- the coast and the ground ----------------------------------------------------------------------------------------
class Coast:
    def __init__(self, spacing=0.25):
        c = catmull(COAST, 40)
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(c, axis=0).T))])
        self.length = s[-1]
        self.s = np.linspace(0, self.length, int(self.length / spacing) + 1)
        p = np.stack([np.interp(self.s, s, c[:, k]) for k in (0, 1)], 1)
        n = self.normals(p, 8)
        p = p + n * (0.9 * fbm(self.s / 6.0, 0.0, 3, 3))[:, None]       # coves and noses
        self.p, self.n = p, self.normals(p, 10)
        e = np.minimum(self.s, self.length - self.s)
        rim = 8.5 + 1.7 * vnoise(self.s / 15.0, 5.5, 7) + 0.9 * vnoise(self.s / 6.0, 1.5, 8)
        rim = rim + 1.1 * np.round(1.2 * vnoise(self.s / 4.5, 9.5, 9)) * 0.7    # the top breaks in steps
        near = np.hypot(p[:, 0] - 82.0, p[:, 1] - BRIDGE_Y)
        west = p[:, 0] < 92
        rim = np.where(west, 3.86 + (rim - 3.86) * step(4.6, 12.0, near), rim)  # the bridge lands in a gap
        self.rim = 0.2 + (rim - 0.2) * step(0.0, 15.0, e) ** 0.8                # it sinks into the beach at both ends
        self.rim = np.convolve(np.pad(self.rim, 3, "edge"), np.ones(7) / 7, "valid")
        self.near_bridge = np.where(west, near, 99.0)
        self.width = np.clip(rect_dist(p[:, 0], p[:, 1], FENCE) - 1.4, 3.0, 11.0)

    @staticmethod
    def normals(p, k):
        q = np.pad(p, ((k, k), (0, 0)), "edge")
        t = q[2 * k:] - q[:-2 * k]
        t /= np.hypot(t[:, 0], t[:, 1])[:, None]
        return np.stack([-t[:, 1], t[:, 0]], 1) * -1.0                           # out to sea

    def nearest(self, x, y):
        """index of the nearest coast point and the distance inland (minus: out at sea)"""
        x, y = np.asarray(x, float).ravel(), np.asarray(y, float).ravel()
        idx, dist = np.empty(x.size, int), np.empty(x.size)
        for a in range(0, x.size, 20000):
            b = slice(a, a + 20000)
            d = (x[b, None] - self.p[None, :, 0]) ** 2 + (y[b, None] - self.p[None, :, 1]) ** 2
            idx[b] = d.argmin(1)
            dist[b] = np.sqrt(d[np.arange(d.shape[0]), idx[b]])
        side = (x - self.p[idx, 0]) * self.n[idx, 0] + (y - self.p[idx, 1]) * self.n[idx, 1]
        return idx, np.where(side > 0, -dist, dist)


def rect_dist(x, y, r):
    return np.hypot(np.maximum(np.maximum(r[0] - x, 0), x - r[1]), np.maximum(np.maximum(r[2] - y, 0), y - r[3]))


def smooth_interp(x, pts):
    """piecewise cubic without overshoot"""
    px, py = np.array([p[0] for p in pts], float), np.array([p[1] for p in pts], float)
    d = np.diff(py) / np.diff(px)
    m = np.concatenate([[d[0]], np.where(d[:-1] * d[1:] > 0, 2 * d[:-1] * d[1:] / (d[:-1] + d[1:] + 1e-12), 0), [d[-1]]])
    x = np.clip(x, px[0], px[-1])
    i = np.clip(np.searchsorted(px, x, "right") - 1, 0, len(px) - 2)
    h = px[i + 1] - px[i]
    t = (x - px[i]) / h
    return ((2 * t ** 3 - 3 * t ** 2 + 1) * py[i] + (t ** 3 - 2 * t ** 2 + t) * h * m[i] + (3 * t ** 2 - 2 * t ** 3) * py[i + 1] + (t ** 3 - t ** 2) * h * m[i + 1])


def old_compound(x, y):
    """the old surface near the bridge: the landing lies 40 cm lower than the yard"""
    d = rect_dist(x, y, (85.5, 92.0, -148.0, -140.0))
    return 4.41 - 0.40 * (1 - step(0.0, 4.5, d))


def ground(C, x, y, rough=True):
    x, y = np.asarray(x, float), np.asarray(y, float)
    shp = np.broadcast(x, y).shape
    x, y = np.broadcast_to(x, shp).ravel(), np.broadcast_to(y, shp).ravel()
    shift = smooth_interp(y, SHORE)
    xs = x - shift * step(136.0, 151.0, x)
    z = np.where(x > 134.0, smooth_interp(xs, PROFILE), old_compound(x, y))
    df = rect_dist(x, y, FENCE)
    if rough:
        calm = step(4.0, 9.0, np.abs(y - PIER_Y)) * step(1.0, 5.0, df)
        dune = np.where(x > 134.0, 1.0, 0.0) * step(0.3, 1.6, z)
        z = z + calm * dune * (0.22 * fbm(x / 7.0, y / 9.0, 21, 3) + 0.05 * vnoise(x / 1.3, y / 1.3, 22))
    i, d = C.nearest(x, y)
    w = C.width[i]
    lift = step(0.0, 1.0, 1 - np.clip(d, 0, None) / w) * step(0.9, 3.2, df)
    top = C.rim[i]
    up = np.maximum(top - z, 0.0) * lift
    z = z + up
    if rough:
        z = z + step(0.2, 1.5, up) * (0.20 * fbm(x / 2.6, y / 2.6, 31, 3) + 0.35 * fbm(x / 6.0, y / 6.0, 32, 2))
    return z.reshape(shp), d.reshape(shp), up.reshape(shp)


def under_deck(x, y, z):
    """rock and turf stay below the planks of the bridge (top at 4.00, the mesh ends at x 87.56)"""
    return np.where((np.abs(y + 144.0) < 3.7) & (x < 87.2), np.minimum(z, 3.80), z)


# -- mesh writing ----------------------------------------------------------------------------------------------------
def to_blender(x, y, z, o=ORIGIN):
    return np.stack([x - o[0], -(y - o[1]), z], -1)


def grid_faces(nx, ny, flip=False):
    i, j = np.meshgrid(np.arange(nx - 1), np.arange(ny - 1), indexing="ij")
    a = (i * ny + j).ravel()
    q = np.stack([a, a + ny, a + ny + 1, a + 1], 1)
    return q[:, ::-1] if flip else q


def make_mesh(name, co, faces, uv=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(co.tolist(), [], faces.tolist())
    if uv is not None:
        l = me.uv_layers.new(name="UVMap")
        idx = np.empty(len(me.loops), int)
        me.loops.foreach_get("vertex_index", idx)
        l.data.foreach_set("uv", uv[idx].astype(np.float32).ravel())
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def apply(ob, kind, **kw):
    m = ob.modifiers.new("m", kind)
    for k, v in kw.items():
        setattr(m, k, v)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)


def verts(ob):
    a = np.empty(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def paint(ob, shade):
    """shade: one 0..1 value per vertex, how much light reaches it (red; green and blue are free)"""
    me = ob.data
    c = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
    idx = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", idx)
    rgba = np.ones((len(idx), 4), np.float32)
    rgba[:, 0] = shade[idx]
    c.data.foreach_set("color", rgba.ravel())


def keep_part(ob, name, face_mask):
    """a copy of ob with only those faces, normals as they were (so the pieces meet without a seam)"""
    import bmesh
    src = ob.data
    nrm = np.empty(len(src.loops) * 3, np.float32)
    src.corner_normals.foreach_get("vector", nrm)
    nrm = nrm.reshape(-1, 3)
    start = np.empty(len(src.polygons), int)
    count = np.empty(len(src.polygons), int)
    src.polygons.foreach_get("loop_start", start)
    src.polygons.foreach_get("loop_total", count)
    keep = np.nonzero(face_mask)[0]
    loops = np.concatenate([np.arange(start[f], start[f] + count[f]) for f in keep])
    me = src.copy()
    me.name = name
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[f for f, k in zip(list(bm.faces), face_mask) if not k], context="FACES")
    bm.to_mesh(me)
    bm.free()
    me.normals_split_custom_set(nrm[loops].tolist())
    new = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(new)
    return new


def export(ob):
    bpy.ops.object.select_all(action="DESELECT")
    if not ob.data.materials:
        ob.data.materials.append(bpy.data.materials.get("M") or bpy.data.materials.new("M"))
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X",
                             axis_up="Z", mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    v = verts(ob)
    print("[ISLAND] %s: %d tris, %s .. %s" % (ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons), v.min(0).round(2), v.max(0).round(2)))


def shade_angle(ob, deg):
    ob.data.shade_smooth()
    ob.data.set_sharp_from_angle(angle=math.radians(deg))


# -- ground ----------------------------------------------------------------------------------------------------------
def grass_edge(y):
    """x where the grass gives way to sand"""
    return 140.6 + 1.6 * vnoise(y / 5.0, 0.5, 41) + 0.8 * vnoise(y / 1.9, 0.5, 42) + 4.0 * step(-150.0, -136.0, y) + 4.0 * step(-178.0, -192.0, y)


def do_ground(C):
    st = 0.3
    xs, ys = np.arange(70.0, 176.01, st), np.arange(-208.0, -118.0, st)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    Z, D, _ = ground(C, X, Y)
    keep = (D > 0.55) & (Z > -2.75)
    Z = Z - 0.9 * step(1.7, 0.55, D)                                               # the turf curls down into the rock
    Z = under_deck(X, Y, Z)
    uv = np.stack([X / 2.5, Y / 2.5], -1).reshape(-1, 2)
    q = grid_faces(len(xs), len(ys), flip=True)
    q = q[keep.ravel()[q].all(1)]
    ob = make_mesh("ground", to_blender(X, Y, Z).reshape(-1, 3), q, uv)
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    apply(ob, "DECIMATE", ratio=0.17)
    ob.data.shade_smooth()
    ob.data.update()
    if ob.data.polygons[0].normal.z < 0:
        ob.data.flip_normals()
    v = verts(ob)
    paint(ob, np.ones(len(v)))
    cen = np.empty(len(ob.data.polygons) * 3)
    ob.data.polygons.foreach_get("center", cen)
    cen = cen.reshape(-1, 3)
    wx, wy = cen[:, 0] + ORIGIN[0], -cen[:, 1] + ORIGIN[1]
    sand = wx > grass_edge(wy)
    for name, m in (("SM_DormIsland_Grass", ~sand), ("SM_DormIsland_Beach", sand)):
        export(keep_part(ob, name, m))


# -- cliffs ----------------------------------------------------------------------------------------------------------
def cliff_offset(s, z, rim):
    """metres the rock stands out from the coast line, and the light in its cracks"""
    z2 = z + 0.5 * vnoise(s / 9.0, 0.5, 51)                                       # the layers rise and fall
    warp = 0.35 * vnoise(s / 3.0, z2 / 2.0, 52)
    big, c1 = blocks(s / 5.2 + warp, z2 / 3.3 + 0.3 * warp, 53, 0.9)
    mid, c2 = blocks(s / 1.55 + 0.25 * z2 + warp, z2 / 0.82 + 0.4 * warp, 56, 1.0)
    low, c3 = blocks(s / 0.55 + 0.3 * z2, z2 / 0.33, 60, 1.0)
    band = np.floor(z2 / 0.95 + 0.35 * vnoise(s / 14.0, 3.5, 61))
    hard = rnd(band, np.zeros_like(band), 62)
    out = 1.35 * (big - 0.5) + 0.50 * (mid - 0.5) + 0.12 * (low - 0.5) + 0.45 * (hard - 0.5)
    out += 0.9 * fbm(s / 11.0, z / 7.0, 63, 2)
    out -= 0.30 * (1 - c1) + 0.16 * (1 - c2) + 0.05 * (1 - c3)
    out += 0.17 * np.clip(rim - z, 0, 12)                                         # it leans back
    out -= 0.55 * np.exp(-((z - 0.95) / 0.45) ** 2)                               # the sea has eaten a groove
    out += 0.5 * step(0.2, -1.5, z)
    light = (0.45 + 0.55 * c1) * (0.55 + 0.45 * c2) * (0.75 + 0.25 * c3) * (0.8 + 0.2 * mid)
    return out, light


def do_cliff(C):
    ds = 0.11
    S = np.arange(0, C.length, ds)
    px, py = np.interp(S, C.s, C.p[:, 0]), np.interp(S, C.s, C.p[:, 1])
    nx, ny = np.interp(S, C.s, C.n[:, 0]), np.interp(S, C.s, C.n[:, 1])
    l = np.hypot(nx, ny)
    nx, ny, rim = nx / l, ny / l, np.interp(S, C.s, C.rim)
    wall, cap = 96, 26
    v = np.linspace(0, 1, wall)
    Sg = np.repeat(S[:, None], wall, 1)
    Zg = rim[:, None] * (1 - v) - 3.0 * v
    off, light = cliff_offset(Sg, Zg, rim[:, None])
    edge = step(0.0, 0.06, v)                                                     # a rounded, broken lip
    X, Y = px[:, None] + nx[:, None] * off, py[:, None] + ny[:, None] * off
    Z = Zg - 0.25 * (1 - edge) + 0.12 * vnoise(Sg / 0.8, Zg / 0.8, 65)
    # the rock runs on under the grass and breaks through it here and there
    u = np.linspace(0, 1, cap + 1)[1:]
    back = off[:, :1] * (1 - u) ** 2 - 3.6 * u
    Xc, Yc = px[:, None] + nx[:, None] * back, py[:, None] + ny[:, None] * back
    G = ground(C, Xc, Yc)[0]
    hb, cb = blocks(Xc / 1.5, Yc / 1.5, 71, 0.9)
    hs, cs = blocks(Xc / 0.6, Yc / 0.6, 74, 0.9)
    show = step(-0.15, 0.45, vnoise(Xc / 4.5, Yc / 4.5, 77))                       # outcrops here, plain grass there
    rise = -0.22 + show * (0.12 + 0.8 * hb + 0.14 * (hs - 0.5) - 0.12 * (1 - cb) - 0.04 * (1 - cs)) * (1 - 0.6 * u)
    gate = step(8.5, 5.5, np.interp(S, C.s, C.near_bridge))[:, None]              # nothing sticks up where the bridge lands
    rise = rise * (1 - gate) - 0.08 * gate
    Zc = G + rise * step(0.0, 0.12, u) - 1.2 * step(0.5, 1.0, u)
    Zc = Zc * step(0.0, 0.10, u) + (Z[:, :1]) * (1 - step(0.0, 0.10, u))
    Lc = (0.5 + 0.5 * cb) * (0.75 + 0.25 * cs)
    X, Y, Z = np.hstack([Xc[:, ::-1], X]), np.hstack([Yc[:, ::-1], Y]), np.hstack([Zc[:, ::-1], Z])
    L = np.hstack([Lc[:, ::-1], light])
    n = wall + cap
    run = np.concatenate([np.zeros((len(S), 1)), np.cumsum(np.sqrt(np.diff(X, axis=1) ** 2 + np.diff(Y, axis=1) ** 2 + np.diff(Z, axis=1) ** 2), 1)], 1)
    run = run - run[:, cap:cap + 1]                                               # V follows the surface, 0 at the lip
    V = np.where(np.arange(n)[None, :] >= cap, -(rim[:, None] - Z), -run)
    uv = np.stack([np.repeat(S[:, None], n, 1) / 4.0, V / 4.0], -1)
    ob = make_mesh("cliff", to_blender(X, Y, Z).reshape(-1, 3), grid_faces(len(S), n, flip=False), uv.reshape(-1, 2))
    tris = len(ob.data.polygons) * 2
    apply(ob, "DECIMATE", ratio=150000.0 / tris)
    co = verts(ob)
    co[:, 2] = under_deck(co[:, 0] + ORIGIN[0], -co[:, 1] + ORIGIN[1], co[:, 2])
    ob.data.vertices.foreach_set("co", co.astype(np.float32).ravel())
    ob.data.update()
    # which way is out: the wall's faces must look to sea
    f = ob.data.polygons[len(ob.data.polygons) // 2]
    wx, wy = f.center.x + ORIGIN[0], -f.center.y + ORIGIN[1]
    k = C.nearest([wx], [wy])[0][0]
    cen = np.empty(len(ob.data.polygons) * 3)
    nrm = np.empty(len(ob.data.polygons) * 3)
    ob.data.polygons.foreach_get("center", cen)
    ob.data.polygons.foreach_get("normal", nrm)
    cen, nrm = cen.reshape(-1, 3), nrm.reshape(-1, 3)
    i = C.nearest(cen[:, 0] + ORIGIN[0], -cen[:, 1] + ORIGIN[1])[0]
    if (nrm[:, 0] * C.n[i, 0] - nrm[:, 1] * C.n[i, 1]).mean() < 0:
        ob.data.flip_normals()
    # flat ledges and the top take the rock from above, the wall keeps (along the coast, height)
    l, flat = ob.data.uv_layers.active.data, np.abs(nrm[:, 2]) > 0.74
    for p in ob.data.polygons:
        if flat[p.index]:
            for li, vi in zip(p.loop_indices, p.vertices):
                l[li].uv = (co[vi][0] / 4.0, co[vi][1] / 4.0)
    shade_angle(ob, 38)
    # the light in the cracks, looked up on the fine grid
    from mathutils.kdtree import KDTree
    fine = to_blender(X, Y, Z).reshape(-1, 3)[::3]
    kd = KDTree(len(fine))
    for a, p in enumerate(fine):
        kd.insert(p, a)
    kd.balance()
    lf = L.reshape(-1)[::3]
    paint(ob, np.array([lf[kd.find(p)[1]] for p in co]))
    part = np.clip(C.s[i] / C.length * 8, 0, 7.999).astype(int)
    for a in range(8):
        export(keep_part(ob, "SM_DormIsland_Cliff_%02d" % (a + 1), part == a))


# -- loose rocks -----------------------------------------------------------------------------------------------------
def rock(name, size, seed, cuts=16, layers=0.35, tris=2600, sub=6, flat_base=0.0):
    """A block broken along planes. size: its box in metres; it stands on z = 0 and goes flat_base deeper."""
    import bmesh
    rng = np.random.RandomState(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    v = verts(ob)
    for _ in range(cuts):
        n = rng.normal(size=3) * (1, 1, 0.75)
        n /= np.linalg.norm(n)
        d = rng.uniform(0.56, 0.86)
        over = np.maximum(v @ n - d, 0)
        v -= over[:, None] * n * 0.96
    v = v / np.abs(v).max(0) * np.array(size) * 0.5
    a, h, z = np.arctan2(v[:, 1], v[:, 0]), np.hypot(v[:, 0], v[:, 1]), v[:, 2]
    per = a * max(size[0], size[1]) * 0.5
    b1, c1 = blocks(per / 1.2 + seed, z / 0.6 + 0.2 * per, seed + 5, 1.0)
    b2, c2 = blocks(per / 0.42 + seed, z / 0.24, seed + 9, 1.0)
    k = min(size) / 3.0
    band = rnd(np.floor(z / 0.5 + 0.3 * vnoise(per / 3, 0.5, seed)), np.zeros_like(z), seed + 13)
    push = k * (0.30 * (b1 - 0.5) + 0.09 * (b2 - 0.5) + layers * (band - 0.5) * 0.6 - 0.14 * (1 - c1) - 0.05 * (1 - c2))
    r = np.maximum(h, 1e-3)
    v[:, 0] += v[:, 0] / r * push * np.minimum(h / (0.25 * size[0]), 1)
    v[:, 1] += v[:, 1] / r * push * np.minimum(h / (0.25 * size[1]), 1)
    v[:, 2] += 0.5 * push
    v[:, 2] += size[2] * 0.5 - flat_base
    light = (0.5 + 0.5 * c1) * (0.7 + 0.3 * c2) * np.clip(0.55 + 0.6 * (v[:, 2] + flat_base) / size[2], 0, 1)
    ob.data.vertices.foreach_set("co", v.ravel())
    from mathutils.kdtree import KDTree
    kd = KDTree(len(v))
    for i, p in enumerate(v):
        kd.insert(p, i)
    kd.balance()
    apply(ob, "DECIMATE", ratio=tris / len(ob.data.polygons))
    shade_angle(ob, 34)
    paint(ob, np.array([light[kd.find(p)[1]] for p in verts(ob)]))
    return ob


def box_uv(ob, tile=4.0):
    me = ob.data
    l = me.uv_layers.active or me.uv_layers.new(name="UVMap")
    for p in me.polygons:
        n = p.normal
        ax = 2 if abs(n.z) > 0.72 else (0 if abs(n.x) > abs(n.y) else 1)
        for li in p.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            l.data[li].uv = ((c.x, c.y) if ax == 2 else (c.y, c.z) if ax == 0 else (c.x, c.z))
            l.data[li].uv = (l.data[li].uv[0] / tile + 0.37 * ax, l.data[li].uv[1] / tile)


def join(name, obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    obs[0].name = name
    return obs[0]


def at(ob, loc, rot=(0, 0, 0)):
    ob.location, ob.rotation_euler = loc, rot
    return ob


def do_rocks():
    R = []
    R.append(rock("SM_Dorm_Rock_Boulder_A", (2.6, 2.1, 1.9), 11, flat_base=0.35))
    R.append(rock("SM_Dorm_Rock_Boulder_B", (1.7, 1.4, 1.1), 23, cuts=12, tris=1500, sub=5, flat_base=0.2))
    R.append(rock("SM_Dorm_Rock_Slab", (3.6, 2.4, 1.0), 37, layers=0.6, tris=2600, flat_base=0.3))
    a = rock("c1", (3.2, 2.6, 4.6), 41, layers=0.5, tris=4200, flat_base=0.9)
    b = at(rock("c2", (2.3, 2.0, 2.7), 47, tris=2200, flat_base=0.6), (1.7, 0.7, 0), (0.1, -0.12, 0.6))
    c = at(rock("c3", (1.6, 1.5, 1.4), 53, tris=1200, sub=5, flat_base=0.4), (-1.5, -1.2, 0), (0, 0.1, 2.0))
    R.append(join("SM_Dorm_Rock_Crag_A", [a, b, c]))
    a = rock("c1", (4.6, 2.3, 3.1), 61, layers=0.7, tris=4600, flat_base=0.9)
    b = at(rock("c2", (2.4, 1.8, 1.9), 67, tris=2000, flat_base=0.6), (-2.2, 0.9, 0), (0.05, 0.1, 1.1))
    R.append(join("SM_Dorm_Rock_Crag_B", [a, b]))
    a = rock("c1", (2.0, 1.8, 3.4), 71, layers=0.4, tris=2800, flat_base=0.7)
    b = at(rock("c2", (1.5, 1.3, 2.1), 73, tris=1500, sub=5, flat_base=0.5), (1.1, -0.5, 0), (0.08, 0.14, 0.3))
    R.append(join("SM_Dorm_Rock_Crag_C", [a, b]))
    a = rock("c1", (6.0, 5.2, 9.5), 81, cuts=18, layers=0.8, tris=8000, flat_base=3.0)
    b = at(rock("c2", (4.0, 3.4, 5.0), 83, layers=0.5, tris=3200, flat_base=2.6), (3.2, 1.2, 0), (0, 0.06, 0.7))
    c = at(rock("c3", (2.8, 2.4, 3.8), 87, tris=1800, flat_base=2.6), (-2.6, -2.4, 0), (0, 0, 1.7))
    R.append(join("SM_Dorm_Rock_SeaStack", [a, b, c]))
    rng = np.random.RandomState(5)
    P = []
    for i in range(26):
        q = 0.10 + 0.28 * rng.rand() ** 2
        o = rock("p%d" % i, (q * 1.4, q * 1.1, q * 0.8), 100 + i, cuts=9, layers=0.1, tris=90, sub=3, flat_base=q * 0.25)
        e, t = 1.25 * math.sqrt(rng.rand()), rng.uniform(0, 6.28)
        P.append(at(o, (e * math.cos(t) * 1.2, e * math.sin(t) * 0.8, 0), (rng.uniform(-.2, .2), rng.uniform(-.2, .2), rng.uniform(0, 6.28))))
    R.append(join("SM_Dorm_Rock_Pebbles", P))
    for o in R:
        o.data.name = o.name
        box_uv(o)
        export(o)


# -- ground mask -----------------------------------------------------------------------------------------------------
def path_dist(x, y, pts):
    d = np.full(x.shape, 99.0)
    c = catmull(pts, 12)
    for a, b in zip(c[:-1], c[1:]):
        t = np.clip(((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / max((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2, 1e-9), 0, 1)
        d = np.minimum(d, np.hypot(x - a[0] - t * (b[0] - a[0]), y - a[1] - t * (b[1] - a[1])))
    return d


PATHS = [([(88.5, -144.0), (93.0, -144.6), (99.0, -145.3), (104.0, -145.2), (110.0, -145.6)], 1.1),       # gate to the yard
         ([(135.0, -151.3), (138.5, -151.8), (143.0, -150.6), (148.0, -149.2), (153.0, -149.0)], 0.75),   # the hole in the fence to the pier
         ([(101.0, -146.0), (103.2, -152.0), (104.0, -158.0), (105.0, -163.0)], 0.6)]                     # past the court to the kitchen


def masks(C, x, y):
    z, d, up = ground(C, x, y)
    j = 0.8 * fbm(x / 1.1, y / 1.1, 81, 3)
    grass = step(1.2, -1.2, x - grass_edge(y) + 1.5 * j)
    spot = step(0.18, 0.42, fbm(x / 3.2, y / 3.2, 83, 3)) * step(147.5, 142.0, x + 2 * j)                  # tongues of grass in the upper sand
    grass = np.maximum(grass, 0.85 * spot * (x > 136))
    bare = step(0.20, 0.50, fbm(x / 4.5, y / 4.5, 85, 4)) * 0.75
    for pts, w in PATHS:
        bare = np.maximum(bare, step(w * 1.9, w * 0.35, path_dist(x, y, pts) + 0.5 * j))
    edge = step(1.5, 0.1, np.abs(np.minimum(np.minimum(x - FENCE[0], FENCE[1] - x), np.minimum(y - FENCE[2], FENCE[3] - y))) + 0.7 * j)
    bare = np.maximum(bare, 0.55 * edge)
    wet = step(1.35, 0.95, z + 0.22 * fbm(x / 6.0, y / 3.0, 87, 3)) * (x > 134)
    return grass, np.clip(bare, 0, 1), wet, z, d, up


def do_mask(C, n=2048):
    x0, x1, y0, y1 = MASK_BOX
    xs, ys = x0 + (np.arange(n) + 0.5) / n * (x1 - x0), y0 + (np.arange(n) + 0.5) / n * (y1 - y0)
    X, Y = np.meshgrid(xs, ys)
    h = n // 2                                                                    # worked out at half size, then doubled
    g, b, w = masks(C, X[::2, ::2], Y[::2, ::2])[:3]
    px = np.ones((h, h, 4), np.float32)
    px[..., 0], px[..., 1], px[..., 2] = g, b, w
    im = bpy.data.images.new("T_DormIsland_Mask", h, h)
    im.colorspace_settings.name = "Non-Color"
    im.pixels.foreach_set(px[::-1].ravel())                                      # Unreal: V grows with y, the picture's top row is y0
    im.filepath_raw = os.path.join(OUT, "Textures", "T_DormIsland_Mask.png")
    im.file_format = "PNG"
    im.save()
    print("[ISLAND] mask, grass %.2f bare %.2f wet %.2f" % (g.mean(), b.mean(), w.mean()))


# -- scatter ---------------------------------------------------------------------------------------------------------
def do_scatter(C):
    rng = np.random.RandomState(290)
    P = {}
    solid = []                                                                    # (x, y, radius) of what others must keep off

    def info(x, y):
        z, d, up = ground(C, np.array([x]), np.array([y]))
        e = 0.35
        zx = ground(C, np.array([x - e, x + e, x, x]), np.array([y, y, y - e, y + e]))[0]
        return float(z[0]), float(d[0]), float((zx[1] - zx[0]) / (2 * e)), float((zx[3] - zx[2]) / (2 * e))

    def put(name, x, y, yaw=None, scale=1.0, sink=0.0, tilt=0.0, r=0.0, z=None, pitch=0.0, roll=0.0):
        gz, _, gx, gy = info(x, y)
        yaw = rng.uniform(0, 360) if yaw is None else yaw
        if tilt:                                                                  # lean with the ground (Unreal pitch and roll for that yaw)
            a = math.radians(yaw)
            fwd, side = gx * math.cos(a) + gy * math.sin(a), -gx * math.sin(a) + gy * math.cos(a)
            pitch, roll = pitch + tilt * math.degrees(math.atan(fwd)), roll - tilt * math.degrees(math.atan(side))
        P.setdefault(name, []).append([round(x * 100, 1), round(y * 100, 1), round(((gz if z is None else z) - sink) * 100, 1),
                                       round(yaw, 1), round(pitch, 1), round(roll, 1), round(scale, 3)])
        if r:
            solid.append((x, y, r))

    def free(x, y, r):
        return all(math.hypot(x - a, y - b) > r + c for a, b, c in solid)

    for x, y in ((149, PIER_Y), (152, PIER_Y), (155, PIER_Y), (158, PIER_Y), (161, PIER_Y)):
        solid.append((x, y, 3.0))
    for t in np.linspace(0, 1, 8):
        solid.append((135.5 + 13 * t, -151.3 + 2.3 * t, 1.3))                     # the way from the hole to the pier stays open

    # palms: groups by hand, so they frame the pier and the view from the fence
    for k, (x, y) in enumerate(((146.2, -139.8), (144.4, -144.1), (150.6, -141.9), (147.4, -156.8), (151.8, -160.4), (144.9, -162.3), (150.6, -167.6), (154.6, -171.8),
                                (146.8, -173.2), (151.5, -179.6), (145.6, -181.8), (149.0, -186.4), (142.4, -188.4), (141.2, -155.3), (142.2, -137.1))):
        name = ("PalmA", "PalmB", "PalmA", "PalmB", "PalmA")[k % 5]
        lean = (0 if x > 148 else 40) + rng.uniform(-35, 35)
        put(name, x, y, yaw=lean, scale=rng.uniform(0.9, 1.12), sink=0.05, r=1.2)
    for x, y in ((143.6, -141.2), (149.2, -164.0), (148.2, -176.6), (144.6, -185.4), (142.9, -167.2), (139.4, -183.6)):
        put("PalmYoung", x, y, scale=rng.uniform(0.85, 1.2), sink=0.04, tilt=0.4, r=0.9)

    # the cliff tops: crags on the rim, trees between them
    s = 13.0
    k = 0
    while s < C.length - 11:
        i = int(np.searchsorted(C.s, s))
        p, n, rim = C.p[i], C.n[i], C.rim[i]
        gap = math.hypot(p[0] - 82, p[1] - BRIDGE_Y) < 8.5
        if not gap:
            kind = ("Crag_B", "Boulder_A", "Crag_A", "Slab", "Crag_B", "Crag_C")[k % 6]
            q, along = rng.uniform(1.1, 2.3), math.degrees(math.atan2(n[0], -n[1]))   # the long side runs with the edge
            crag = "Crag" in kind
            put("Rock_" + kind, p[0] - n[0] * q, p[1] - n[1] * q, yaw=along + rng.uniform(-25, 25) + 180 * rng.randint(2), scale=rng.uniform(0.85, 1.3),
                sink=0.85 if crag else 0.45, tilt=0.6, r=1.9 if crag else 1.4)
            if crag:                                                              # broken pieces lie round it
                for _ in range(3):
                    a, e = rng.uniform(0, 6.28), rng.uniform(1.7, 2.9)
                    x, y = p[0] - n[0] * q + e * math.cos(a), p[1] - n[1] * q + e * math.sin(a)
                    if info(x, y)[1] > 0.3 and rect_dist(x, y, FENCE) > 1.5:
                        put("Rock_" + ("Boulder_B", "Pebbles", "Boulder_B")[rng.randint(3)], x, y, scale=rng.uniform(0.45, 1.0), sink=0.16, tilt=0.8, r=0.7)
        k += 1
        s += rng.uniform(4.4, 8.2)
    tries = 0
    trees = []
    while len(trees) < 16 and tries < 4000:
        tries += 1
        i = rng.randint(50, len(C.s) - 50)
        q = rng.uniform(3.4, 8.0)
        x, y = C.p[i] - C.n[i] * q
        z, d, gx, gy = info(x, y)
        if d < 3.0 or math.hypot(gx, gy) > 0.75 or rect_dist(x, y, FENCE) < 5.5 or rect_dist(x, y, (82, 92, -151, -137)) < 2.2 or not free(x, y, 1.6) \
                or any(math.hypot(x - a, y - b) < 6.4 for a, b in trees) or x > 140:
            continue
        trees.append((x, y))
        inland = math.degrees(math.atan2(-C.n[i][1], -C.n[i][0]))                  # the wind comes from the sea: the crown points inland
        put("SeaTree", x, y, yaw=inland + rng.uniform(-35, 35), scale=rng.uniform(0.8, 1.15), sink=0.1, r=0.8)

    # rocks in the sea under the cliffs and where the cliffs run into the beach
    s = 1.0
    while s < C.length - 1:
        i = int(np.searchsorted(C.s, s))
        p, n = C.p[i], C.n[i]
        end = min(s, C.length - s)
        if math.hypot(p[0] - 80, p[1] - BRIDGE_Y) > 5.5:
            kind = ("Boulder_A", "Slab", "Boulder_B", "Boulder_A", "Crag_B")[rng.randint(5)]
            q = rng.uniform(1.6, 4.2) if end > 14 else rng.uniform(-1.5, 2.5)
            sc = rng.uniform(0.8, 1.7) * (0.9 if end < 14 else 1.0)
            x, y = p + n * q
            if end < 14 and x > 139:
                gz = info(x, y)[0]
                put("Rock_" + kind, x, y, scale=sc * 0.9, z=max(gz, -0.6), sink=0.25, pitch=rng.uniform(-9, 9), roll=rng.uniform(-9, 9), r=1.2 * sc)
            else:
                put("Rock_" + kind, x, y, scale=sc, z=rng.uniform(-0.55, 0.25), pitch=rng.uniform(-14, 14), roll=rng.uniform(-14, 14))
        s += rng.uniform(2.6, 5.5) if end > 14 else rng.uniform(1.5, 2.8)
    for x, y, sc, z in ((66.5, -169.5, 1.0, 0.0), (71.0, -199.5, 0.8, -0.3), (96.0, -116.0, 0.85, -0.2), (120.5, -210.5, 0.7, -0.4), (139.5, -119.5, 0.6, -0.5)):
        put("Rock_SeaStack", x, y, scale=sc, z=z)
    # stones on the beach
    for x, y in ((141.0, -146.2), (139.6, -171.0), (152.8, -176.2), (147.8, -189.8), (150.4, -137.6)):
        put("Rock_Boulder_B", x, y, scale=rng.uniform(0.6, 1.1), sink=0.1, tilt=0.6, r=0.9)
    for _ in range(26):
        x, y = rng.uniform(138, 158), rng.uniform(-194, -133)
        z, d, _, _ = info(x, y)
        if 0.5 < z < 4.2 and d > 1 and free(x, y, 0.8):
            put("Rock_Pebbles", x, y, scale=rng.uniform(0.6, 1.2), sink=0.02, tilt=1.0)
    for i in range(60, len(C.s) - 60, 34):
        q = rng.uniform(1.0, 6.5)
        x, y = C.p[i] - C.n[i] * q
        if rect_dist(x, y, FENCE) > 1.0 and rect_dist(x, y, (80, 92, -150, -138)) > 0.5:
            put("Rock_Pebbles", x, y, scale=rng.uniform(0.6, 1.3), sink=0.03, tilt=1.0)

    # what the sea leaves behind
    for name, x, y, yaw in (("Driftwood_A", 153.9, -158.4, 70), ("Driftwood_A", 155.2, -182.0, 115), ("Driftwood_B", 152.6, -143.6, 20), ("Driftwood_B", 157.0, -173.2, 200),
                            ("Driftwood_A", 147.9, -138.6, 35)):
        put(name, x, y, yaw=yaw, scale=rng.uniform(0.9, 1.1), sink=0.03, tilt=1.0, r=1.3)
    for a, b in ((147.2, -158.3), (151.0, -161.9), (150.2, -169.0), (145.9, -140.9), (147.5, -174.6)):
        put("Coconuts", a, b, scale=1.0, sink=0.01, tilt=1.0)
    for y in np.arange(-191.0, -134.0, 2.6):
        if abs(y - PIER_Y) < 3.2 or rng.rand() < 0.22:
            continue
        xs = np.linspace(140, 165, 300)                                           # the tide line: where the sand is at 1.05 m
        zz = ground(C, xs, np.full(300, y))[0]
        x = xs[np.argmin(np.abs(zz - rng.uniform(0.95, 1.15)))]
        slope = smooth_interp(np.array([y + 1]), SHORE)[0] - smooth_interp(np.array([y - 1]), SHORE)[0]
        put("SeaWrack", x, y + rng.uniform(-0.5, 0.5), yaw=90 - math.degrees(math.atan(slope / 2)) + rng.uniform(-12, 12), scale=rng.uniform(0.8, 1.15), sink=0.005, tilt=1.0)

    # plants, by the mask
    def sow(name, count, r, test, scale, sink, tilt, box=(72, 158, -204, -122)):
        done = tries = 0
        while done < count and tries < 60:
            tries += 1
            x, y = rng.uniform(box[0], box[1], 600), rng.uniform(box[2], box[3], 600)
            g, b, w, z, d, up = masks(C, x, y)
            e = ground(C, x + 0.4, y)[0] - z, ground(C, x, y + 0.4)[0] - z
            ok = test(x, y, g, b, w, z, d, up, np.hypot(*e) / 0.4, rect_dist(x, y, FENCE))
            for q in np.nonzero(ok)[0]:
                if done < count and free(x[q], y[q], r) and rect_dist(x[q], y[q], (78, 92, -147.6, -140.4)) > 0.4:
                    put(name, float(x[q]), float(y[q]), scale=rng.uniform(*scale), sink=sink, tilt=tilt, r=r * 0.55 if r > 0.5 else 0)
                    done += 1
        print("[ISLAND] %s: %d" % (name, done))

    outside = lambda x, y, g, d, s, f: (g > 0.55) & (d > 0.5) & (f > 0.8) & (s < 0.95)
    sow("ShoreBush", 80, 0.6, lambda x, y, g, b, w, z, d, up, s, f: outside(x, y, g, d, s, f) & (f > 1.7) & (x < 144), (0.7, 1.25), 0.06, 0.7)
    sow("Fern", 60, 0.7, lambda x, y, g, b, w, z, d, up, s, f: outside(x, y, g, d, s, f) & (f > 1.4) & (up > 0.2), (0.7, 1.2), 0.04, 0.8)
    sow("BeachVine", 16, 1.4, lambda x, y, g, b, w, z, d, up, s, f: (x > 139) & (g < 0.5) & (z > 1.9) & (z < 3.9) & (d > 3) & (s < 0.5), (0.8, 1.2), 0.05, 1.0)
    sow("BeachGrass", 210, 0.35, lambda x, y, g, b, w, z, d, up, s, f: (x > 137.5) & (z > 2.0) & (d > 0.6) & (s < 0.9) & (fbm(x / 4, y / 4, 91, 2) > 0.02), (0.7, 1.25), 0.03, 0.6)
    sow("GrassTuftA", 1500, 0.2, lambda x, y, g, b, w, z, d, up, s, f: outside(x, y, g, d, s, f) & (b < 0.7), (0.6, 1.25), 0.03, 0.9)
    sow("GrassTuftB", 1700, 0.2, lambda x, y, g, b, w, z, d, up, s, f: outside(x, y, g, d, s, f) & (b < 0.8), (0.7, 1.3), 0.02, 1.0)

    def inside(x, y, g, b, f):
        """short grass inside the fence: along the fence and between the fields, never on what is built there"""
        fields = [(88.4, 103.4, -183.0, -160.8), (89.6, 103.1, -158.6, -146.8), (103.0, 136.0, -185.6, -141.0), (88.0, 112.0, -146.6, -142.6)]
        ok = (f <= 0) & (b < 0.6) & (x < 109)
        for r in fields[:2] + fields[3:]:
            ok &= rect_dist(x, y, r) > 0.25
        return ok & (rect_dist(x, y, (103.2, 110.0, -181.8, -162.8)) > 0.2)
    sow("GrassTuftB", 260, 0.2, lambda x, y, g, b, w, z, d, up, s, f: inside(x, y, g, b, f), (0.6, 1.0), 0.02, 1.0, (87.9, 110, -185.4, -141.3))
    sow("GrassTuftA", 90, 0.2, lambda x, y, g, b, w, z, d, up, s, f: inside(x, y, g, b, f) & (np.minimum(x - FENCE[0], np.minimum(FENCE[3] - y, y - FENCE[2])) < 0.9),
        (0.5, 0.9), 0.02, 1.0, (87.9, 110, -185.4, -141.3))
    json.dump({"origin": [ORIGIN[0] * 100, ORIGIN[1] * 100, 0], "mask_box": [v * 100 for v in MASK_BOX], "place": P}, open(LAYOUT, "w"), separators=(",", ":"))
    print("[ISLAND] scatter", {k: len(v) for k, v in P.items()})


if __name__ == "__main__":
    want = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["shape", "rocks", "mask", "scatter"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    coast = Coast()
    print("[ISLAND] coast %.0f m, rim %.1f..%.1f m" % (coast.length, coast.rim.min(), coast.rim.max()))
    if "shape" in want or "ground" in want:
        do_ground(coast)
    if "shape" in want or "cliff" in want:
        do_cliff(coast)
    if "rocks" in want:
        do_rocks()
    if "mask" in want:
        do_mask(coast)
    if "scatter" in want:
        do_scatter(coast)
