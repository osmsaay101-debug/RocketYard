"""
G-68: what flies off and what stays behind when an axe hits a tree.

  T_Chop_FreshWood_BC / _N   split wood, one tile = 25 cm, fibres along V; the alpha of _BC is a tile of bark plates (1 = plate, 0 = crack)
  SM_Chop_ChipA / B / C, SM_Chop_Bark, SM_Chop_Leaf, SM_Chop_Scar

  blender --background --factory-startup --python Tools/Blender/build_chop_g68.py [-- tex mesh]

Everything is computed here, nothing is baked. Files go to SourceArt/Art/MainIsland/Nature/Chop; Tools/UE5/import_chop_g68.py takes them in.
Vertex colours: R = bark, G = brightness, B = wetter heartwood. Lengths in cm.
"""
import math
import os
import random
import struct
import sys
import zlib

import bpy
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "SourceArt", "Art", "MainIsland", "Nature", "Chop")
TILE = 25.0
N = 512


# -- textures ----------------------------------------------------------------------------------------------------------
def png(name, a):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w, c = a.shape
    raw = b"".join(b"\0" + a[y].tobytes() for y in range(h))
    part = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    with open(os.path.join(OUT, "Textures", name + ".png"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if c == 4 else 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(raw, 9)) + part(b"IEND", b""))


def noise(seed, fu, fv, soft=1.0):
    """noise that tiles, about fu bumps across and fv along; -1..1"""
    r = np.random.default_rng(seed).normal(size=(N, N))
    k = np.fft.fftfreq(N) * N
    e = (k[None, :] / fu) ** 2 + (k[:, None] / fv) ** 2
    f = np.fft.ifft2(np.fft.fft2(r) * np.exp(-e ** soft)).real
    return np.clip(f / (f.std() * 2.5), -1, 1)


def pick(a, u, v):
    """a read at u, v (0..1, wraps), smooth"""
    x, y = (u * N) % N, (v * N) % N
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = x - i, y - j
    i, j = i % N, j % N
    i1, j1 = (i + 1) % N, (j + 1) % N
    return (a[j, i] * (1 - fx) + a[j, i1] * fx) * (1 - fy) + (a[j1, i] * (1 - fx) + a[j1, i1] * fx) * fy


def step(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def mix(a, b, f):
    return a + (b - a) * f[..., None]


def slivers(seed, count, wide, long):
    """torn fibres: thin blades along V, free at one end. (height, which part is a blade, shadow at the free end)"""
    R = np.random.default_rng(seed)
    h, sh = np.zeros((N, N)), np.zeros((N, N))
    for _ in range(count):
        cx, cy = R.uniform(0, N, 2)
        w, l, lean, up = R.uniform(*wide), R.uniform(*long), R.uniform(-0.06, 0.06), R.uniform(0.4, 1.0)
        yy, xx = np.arange(-6, int(l) + 7), np.arange(-int(w) - 8, int(w) + 9)
        Y, X = np.meshgrid(yy, xx, indexing="ij")
        t = np.clip(Y / l, 0, 1)
        half = w * np.minimum(1.0, (1 - t) * 1.7 + 0.03) * (Y >= 0)                 # pointed at the free end, t = 1
        d = (half - np.abs(X - lean * Y)) / 1.1
        body = np.clip(d, 0, 1) * (Y <= l) * step(t, 0.0, 0.35)
        below = np.clip((half + 2.6 - np.abs(X - 1.8 - lean * Y)) / 2.6, 0, 1) * (Y >= 0) * step(t, 0.25, 0.8) * (Y <= l + 3)
        iy, ix = (int(cy) + Y) % N, (int(cx) + X) % N
        h[iy, ix] = np.maximum(h[iy, ix], body * up * (0.35 + 0.65 * t))
        sh[iy, ix] = np.maximum(sh[iy, ix], below * up)
    return h, sh * (1 - np.clip(h * 3, 0, 1))


def plates(seed):
    """long bark plates with cracks between them"""
    R = np.random.default_rng(seed)
    v, u = np.mgrid[0:N, 0:N] / N
    u = u + 0.035 * noise(seed + 1, 5, 4) + 0.012 * noise(seed + 2, 18, 10)
    v = v + 0.03 * noise(seed + 3, 6, 4)
    nu, nv = 8, 3
    p = [((i + 0.5 + R.uniform(-0.42, 0.42)) / nu, (j + 0.5 * (i % 2) + 0.25 + R.uniform(-0.3, 0.3)) / nv) for i in range(nu) for j in range(nv)]
    d1, d2 = np.full((N, N), 9.0), np.full((N, N), 9.0)
    for a, b in p:
        du, dv = (u - a + 0.5) % 1 - 0.5, (v - b + 0.5) % 1 - 0.5
        d = np.hypot(du * nu, dv * nv * 0.9)
        d2 = np.where(d < d1, d1, np.minimum(d2, d))
        d1 = np.minimum(d1, d)
    e = d2 - d1
    return np.clip(step(e, 0.03, 0.34) * (0.80 + 0.20 * noise(seed + 4, 60, 14)) + 0.07 * noise(seed + 5, 90, 30), 0, 1)


def textures():
    v, u = np.mgrid[0:N, 0:N] / N
    bend = 0.030 * noise(1, 2.2, 1.6) + 0.006 * noise(2, 9, 4)                      # the grain wanders
    x = u + bend
    # growth lines: 11 a tile, not evenly; each grows darker slowly and ends sharply
    even = x * 11 + 0.33 * np.sin(2 * np.pi * x + 0.6) + 0.25 * np.sin(4 * np.pi * x + 2.0)
    t, ring = even % 1.0, np.floor(even).astype(int) % 11
    strong = np.random.default_rng(5).uniform(0.35, 1.0, 11)[ring]
    late = step(t, 0.45, 0.90) * (1 - step(t, 0.955, 1.0)) * strong
    fine = pick(noise(3, 150, 5), x, v)
    mid = pick(noise(4, 46, 3), x, v)
    big = noise(6, 3, 2)
    blade, shade = slivers(7, 95, (2.2, 6.5), (46, 150))
    hair, _ = slivers(8, 260, (0.9, 1.8), (18, 60))
    pores = np.clip(pick(noise(9, 170, 22), x, v) * 1.8 - 0.95, 0, 1) * (1 - np.clip(blade * 2, 0, 1))

    c = mix(rgb("#EBCF9E")[None, None], rgb("#DBB074")[None, None], step(big + 0.6 * mid, -0.8, 0.9))
    c = mix(c, rgb("#A87040"), late * 0.78)
    c = c * (1 + 0.075 * fine + 0.055 * mid)[..., None]
    c = mix(c, rgb("#8A5427"), pores * 0.55)
    c = mix(c, rgb("#7A4A22"), shade * 0.62)
    c = mix(c, rgb("#FBE6B8"), np.clip(blade * 0.62 + hair * 0.35, 0, 0.8))
    bark = plates(21)
    png("T_Chop_FreshWood_BC", np.concatenate([np.clip(c, 0, 1), bark[..., None]], -1))

    h = 0.9 * fine + 1.3 * mid + 2.0 * late - 1.6 * pores + 7.0 * blade + 2.0 * hair - 2.4 * shade
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5
    n = np.stack([-dx * 0.30, -dy * 0.30, np.ones_like(h)], -1)                     # DirectX: green looks down the picture
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    png("T_Chop_FreshWood_N", n * 0.5 + 0.5)


# -- meshes ------------------------------------------------------------------------------------------------------------
class Mesh:
    def __init__(self, name):
        self.name, self.co, self.f, self.uv, self.col, self.nrm = name, [], [], [], [], []

    def face(self, pts, uv, col, nrm=None):
        """points in order (the face looks where they turn anticlockwise), a UV and a colour for each"""
        i = len(self.co)
        self.co += [tuple(p) for p in pts]
        self.f.append(tuple(range(i, i + len(pts))))
        self.uv += uv
        self.col += col if isinstance(col, list) else [col] * len(pts)
        self.nrm += nrm or [None] * len(pts)

    def save(self, sharp=26.0, centre=True):
        co = np.array(self.co, float)
        if centre:
            co -= (co.min(0) + co.max(0)) / 2
        me = bpy.data.meshes.new(self.name)
        # points on the same spot become one, so the shading runs over them
        ids, pts, where = {}, [], []
        for p in co:
            k = tuple(np.round(p, 4))
            if k not in ids:
                ids[k] = len(pts)
                pts.append(tuple(float(q) / 100 for q in p))
            where.append(ids[k])
        faces, loops = [], []
        for f in self.f:
            q = [(where[i], i) for i in f]
            q = [a for n, a in enumerate(q) if a[0] != q[n - 1][0]]
            if len({a[0] for a in q}) > 2:
                faces.append([a[0] for a in q])
                loops += [a[1] for a in q]
        me.from_pydata(pts, [], faces)
        uv, col = me.uv_layers.new(name="UVMap"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
        for l, i in enumerate(loops):
            uv.data[l].uv = self.uv[i]
            col.data[l].color = (*self.col[i], 1.0)
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(sharp))
        if self.nrm[0] is not None:
            me.normals_split_custom_set([self.nrm[i] for i in loops])
        bad = me.validate(verbose=True)
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.materials.append(bpy.data.materials.get("chop") or bpy.data.materials.new("chop"))
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        m = ob.modifiers.new("t", "TRIANGULATE")
        m.keep_custom_normals = True
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, self.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                 mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR")
        tris = sum(len(f) - 2 for f in faces)
        print("VV", self.name, "tris", tris, "size", np.round(co.max(0) - co.min(0), 2), "changed" if bad else "")


WOOD = lambda g, b=0.0: (0.0, g, b)
BARK = lambda g, b=0.0: (1.0, g, b)


def chip(name, seed, length, width, thick, curl, twist, torn, cut, bark=False):
    """a wedge that split off along the fibres (Y): thick where the axe went in, torn at the other end (torn, cut: how far each corner of an end stands out, in lengths)"""
    R = random.Random(seed)
    m, L, W = Mesh(name), 3, 3
    outline = [0.86, 1.0, 0.86, 0.50]                                               # half widths along it
    ends = ([q * length for q in cut], [q * length for q in torn])
    CLOSE, top, bot = 2.1, [], []                                                   # the grain of a small piece is drawn larger than life
    for i in range(L + 1):
        t = i / L
        a, b = [], []
        for k in range(W + 1):
            s = k / W * 2 - 1
            x = s * width / 2 * outline[i] * R.uniform(0.94, 1.06) + 0.10 * width * math.sin(2.2 * t + seed)
            y = (t - 0.5) * length + (ends[0][k] if i == 0 else ends[1][k] if i == L else R.uniform(-0.03, 0.03) * length)
            th = thick * (1 - t) ** 0.8 * (1.0 - 0.35 * s * s) + 0.10 * (i < L)
            u = y / length + 0.5
            z = curl * (2 * u - 1) ** 2 + twist * s * (u - 0.5) + (0.13 if k in (1, 2) else -0.05) * (1 - 0.6 * t) * (-1) ** (k + seed) + R.uniform(-0.05, 0.05) - (0.22 * width * s * s if bark else 0.0)
            a.append((x, y, z + th / 2))
            b.append((x, y, z - th / 2))
        top.append(a)
        bot.append(b)
    ou, ov = R.random(), R.random()
    uv = lambda p, sh=0.0: ((p[0] + sh) / TILE * CLOSE + ou, p[1] / TILE * CLOSE + ov)
    side = lambda p: ((p[2] + p[0] * 0.3) / TILE * CLOSE + ou + 0.37, p[1] / TILE * CLOSE + ov)
    T, B = (BARK(0.95) if bark else WOOD(1.0)), WOOD(0.94, 0.25)
    S = WOOD(0.66, 0.55)
    for i in range(L):
        for k in range(W):
            q = [top[i][k], top[i][k + 1], top[i + 1][k + 1], top[i + 1][k]]
            m.face(q, [uv(p) for p in q], T if bark or k != seed % 3 else WOOD(0.90, 0.75))
            q = [bot[i][k + 1], bot[i][k], bot[i + 1][k], bot[i + 1][k + 1]]
            m.face(q, [uv(p, 9.0) for p in q], B)
        for k, d in ((0, 1), (W, -1)):
            q = [top[i][k], top[i + 1][k], bot[i + 1][k], bot[i][k]][::d]
            c = [BARK(0.7), BARK(0.7), S, S][::d] if bark else S
            m.face(q, [side(p) for p in q], c)
    for k in range(W):                                                              # the cut end: across the fibres, darker
        q = [bot[0][k], bot[0][k + 1], top[0][k + 1], top[0][k]]
        c = WOOD(0.86, 0.7)
        m.face(q, [(p[0] / TILE + ou, p[2] / TILE * 1.2 + ov) for p in q], [c, c, BARK(0.75), BARK(0.75)] if bark else c)
    m.save()


def flake():
    R = random.Random(4)
    m = Mesh("SM_Chop_Bark")
    n = 3
    top, bot = [], []
    for i in range(n + 1):
        a, b = [], []
        for k in range(n + 1):
            u, v = k / n * 2 - 1, i / n * 2 - 1
            rim = abs(u) == 1 or abs(v) == 1
            jig = 0.26 if rim else 0.12
            x, y = u * 1.55 * (1 - 0.16 * v * v) + R.uniform(-jig, jig), v * 2.45 * (1 - 0.12 * u * u) + R.uniform(-jig, jig) * 1.6
            z = 0.55 - 0.30 * x * x - 0.035 * y * y + 0.12 * math.sin(3 * y)
            a.append((x, y, z + (0.0 if rim else 0.30 + R.uniform(-0.08, 0.08))))
            b.append((x, y, z - (0.0 if rim else 0.12)))
        top.append(a)
        bot.append(b)
    uv = lambda p, o=0.0: (p[0] / TILE * 1.6 + 0.3 + o, p[1] / TILE * 1.6 + 0.2)
    shade = lambda i, k: BARK(0.62 if i in (0, n) or k in (0, n) else 1.0)
    for i in range(n):
        for k in range(n):
            c = [(i, k), (i, k + 1), (i + 1, k + 1), (i + 1, k)]
            m.face([top[a][b] for a, b in c], [uv(top[a][b]) for a, b in c], [shade(a, b) for a, b in c])
            c = c[::-1]
            m.face([bot[a][b] for a, b in c], [uv(bot[a][b], 0.4) for a, b in c], BARK(0.80, 0.75))
    m.save(60.0)


def leaf():
    """the picture is one of six leaves in a row of T_Nature_Forest_BC (pixels of 2048); the material picks one"""
    m = Mesh("SM_Chop_Leaf")
    base, tip = np.array((235.5, 101.5)), np.array((343.0, 233.0))
    ax = tip - base
    px = np.linalg.norm(ax)
    ax /= px
    across, k = np.array((-ax[1], ax[0])), 7.0 / px                                 # to the left of the leaf in the picture
    rows = [(0.0, 0.0), (0.32, 44.0), (0.50, 47.0), (0.67, 43.0), (1.0, 0.0)]
    P = []
    for t, w in rows:
        y = t * 7.0
        droop = 0.9 * math.sin(math.pi * min(1.0, t * 0.9 + 0.05)) - 1.1 * t * t      # bent along the middle
        for s in ((0,) if w == 0 else (-1, 0, 1)):
            z = droop + abs(s) * w * k * 0.42
            p = base + ax * px * t + across * (-s) * w
            P.append(((s * w * k * 0.93, y, z), (p[0] / 2048, 1 - p[1] / 2048)))
    f = [(0, 2, 1), (0, 3, 2)] + [(a, a + 1, a + 4, a + 3) for a in (1, 2, 4, 5)] + [(7, 8, 10), (8, 9, 10)]
    for q in f:
        m.face([P[i][0] for i in q], [P[i][1] for i in q], (0.0, 1.0, 0.0))
    m.save(80.0)


def scar():
    """X looks out of the trunk. The wood may not lie below the bark of the tree (a trunk with flat sides: up to 4 mm off), so the depth is painted: dark crease, normals of a deeper cut"""
    R = random.Random(11)
    m, half, rad = Mesh("SM_Chop_Scar"), 7.5, 30.0
    ys = [-1.0, -0.88, -0.74, -0.58, -0.40, -0.21, -0.02, 0.17, 0.35, 0.54, 0.71, 0.87, 1.0]
    rows, deep = [], []
    for i, t in enumerate(ys):
        y = t * half + (R.uniform(-0.22, 0.22) if 0 < i < len(ys) - 1 else 0.0)
        r = math.sqrt(rad * rad - y * y) - rad
        o = max(0.0, 1 - abs(t) ** 1.7)                                              # how far it is open here
        jag = (-1) ** i * 0.13
        up, dn = 1.42 * o * (1 + jag + R.uniform(-0.08, 0.08)), 0.95 * o * (1 - jag + R.uniform(-0.1, 0.1))
        c = -0.25 + 0.12 * math.sin(3 * t + 1)
        lip1, lip2 = [(R.uniform(0.86, 0.99) if (i + k) % 3 else 0.62) for k in (0, 1)]     # torn: stands up here, broken off there
        e = min(1.0, o * 2.5)
        # height, out, out of the deeper cut the light sees, colour on its outer side, colour on its inner side
        row = [(c - dn - 0.66 * (0.4 + 0.6 * e), -0.5, 0.1, BARK(0.22), BARK(0.22)),
               (c - dn - 0.17, lip2 * e, 0.6, BARK(0.44), BARK(0.40)),
               (c - dn + 0.06, 0.55 * e, 0.1, BARK(0.30), WOOD(1.0)),
               (c - 0.12 * o, 0.44 * e, -0.75, WOOD(0.38, 0.9), WOOD(0.03, 1.0)),
               (c + 0.12 * o, 0.44 * e, -0.75, WOOD(0.03, 1.0), WOOD(0.38, 0.9)),
               (c + up - 0.06, 0.56 * e, 0.2, WOOD(1.0), BARK(0.30)),
               (c + up + 0.17, lip1 * e, 0.7, BARK(0.40), BARK(0.44)),
               (c + up + 0.66 * (0.4 + 0.6 * e), -0.5, 0.1, BARK(0.22), BARK(0.22))]
        if i in (0, len(ys) - 1):
            row = [(c, -0.3, -0.3, a, b) for _, _, _, a, b in row]
        rows.append([((r + x, y, z), a, b) for z, x, _, a, b in row])
        deep.append([np.array((r + d, y, z)) for z, _, d, _, _ in row])
    S, K = len(rows), len(rows[0])

    def nrm(i, j, side):
        """of the deeper cut at a point; side: the face below it or above it (hard at the crease and at the lips)"""
        a, b = (j, min(j + 1, K - 1)) if side > 0 else (max(j - 1, 0), j)
        dz = deep[i][b] - deep[i][a]
        if np.linalg.norm(dz) < 1e-3:
            return (1.0, 0.0, 0.0)
        dy = deep[min(i + 1, S - 1)][j] - deep[max(i - 1, 0)][j]
        n = np.cross(dy, dz)
        n[1] *= 0.5
        n /= np.linalg.norm(n)
        n = n + np.array((0.55, 0, 0))
        n /= np.linalg.norm(n)
        return tuple(float(q) for q in n)
    uv = lambda p: (p[1] / TILE * 1.1 + 0.53, p[2] / TILE * 1.6 + 0.31)
    for i in range(S - 1):
        for j in range(K - 1):
            c = [(i, j, 1), (i + 1, j, 1), (i + 1, j + 1, -1), (i, j + 1, -1)]
            m.face([rows[a][b][0] for a, b, _ in c], [uv(rows[a][b][0]) for a, b, _ in c], [rows[a][b][2 if s > 0 else 1] for a, b, s in c], [nrm(a, b, s) for a, b, s in c])
    m.save(centre=False)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["tex", "mesh"]
    os.makedirs(os.path.join(OUT, "Textures"), exist_ok=True)
    if "tex" in only:
        textures()
    if "mesh" in only:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.scale_length = 1.0
        chip("SM_Chop_ChipA", 3, 6.1, 2.6, 1.25, 0.60, 0.5, (-0.04, 0.24, 0.02, -0.17), (0.10, -0.02, 0.03, -0.07))
        chip("SM_Chop_ChipB", 8, 4.6, 2.1, 0.90, 0.85, -0.7, (-0.22, -0.02, 0.10, 0.26), (-0.05, 0.02, -0.08, 0.10))
        chip("SM_Chop_ChipC", 5, 5.8, 3.0, 1.10, -0.45, 0.3, (0.02, 0.20, -0.06, -0.20), (-0.08, 0.06, -0.04, 0.08), bark=True)
        flake()
        leaf()
        scar()
    print("VV done")
