"""
Textures the prisoner (SK_Prisoner_V3_Clean) straight from its reference pictures, and cleans its sculpt.

The sculpt was generated from the four T-pose pictures in Tools/Blender/Reference (front, back, left, right):
its silhouette matches them to about 97%. So instead of repainting it by guesswork, this script projects the
pictures themselves onto it:

  1. Mesh (always from Tools/Blender/SourceMeshes/SK_Prisoner_V3_Clean_Raw.fbx, so re-running is safe): drops
     the baked custom normals, straightens folded fins, smooths the crumpled eye sockets and the band under the
     cap (brows, nose and brim keep their shape), and lays out new, denser UVs. Weights and skeleton untouched.
  2. Fits each picture to the mesh's silhouette (scale and offset, best overlap), then for every texel takes the
     colour from the pictures that see that point head-on and unblocked, blended by how squarely each sees it;
     the side and back pictures are colour-matched to the front where they overlap.
  3. What no picture sees (under the arms, the soles, the top of the cap, deep folds) is filled smoothly from
     the colours around it on the mesh. A light blur softens the result.
  4. Island padding, a flat normal map, roughness per material, no metal.

  blender -b --factory-startup -P Tools/Blender/texture_prisoner_from_reference.py
"""

import math
import os

import bpy
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
TEX_DIR = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Textures")
MESH_FBX = os.path.join(ROOT, "SourceArt", "Art", "Characters", "Rigged", "SK_Prisoner_V3_Clean.fbx")
SRC_FBX = os.path.join(ROOT, "Tools", "Blender", "SourceMeshes", "SK_Prisoner_V3_Clean_Raw.fbx")
REF_DIR = os.path.join(ROOT, "Tools", "Blender", "Reference")
SIZE = 2048
SOFTEN = float(os.environ.get("PRISONER_SOFTEN", "0"))  # 0 = as projected, 1 = fully softened
CX, CY = 0.0325, 0.0044  # the skeleton's centre line (x) and the head's axis (y)
EYES = ((0.1425, 1.457), (-0.0775, 1.457))  # eye socket centres (x, z)
COLLAR_EDGES = (  # (start, end, also on the other side, only on this bone) of collar edges with stray colour
    ((0.182, -0.050, 1.045), (0.199, 0.030, 1.108), True, None),  # the flaps' outer edges
    ((0.085, -0.054, 1.066), (0.117, 0.023, 1.155), False, "LeftShoulder"),  # the +x flap's inner edge, by the neck
)
COLLAR_RADIUS = 0.02
# picture -> (world direction of the picture's right edge, direction toward its camera)
VIEWS = {
    "front": (np.array([1.0, 0, 0]), np.array([0, -1.0, 0])),
    "back": (np.array([-1.0, 0, 0]), np.array([0, 1.0, 0])),
    "left": (np.array([0, 1.0, 0]), np.array([1.0, 0, 0])),
    "right": (np.array([0, -1.0, 0]), np.array([-1.0, 0, 0])),
}
DARK, WHITE, ORANGE, BROWN, SKIN = range(5)
# Paint colours (sRGB), starting points: each is nudged toward the pictures' own colour before use.
PALETTE = {
    "suit": (212, 104, 50), "skin": (228, 186, 156), "nose": (214, 140, 126), "hair": (104, 78, 62),
    "brow": (84, 58, 44), "black": (58, 58, 62), "white": (218, 214, 202), "belt": (78, 58, 46),
    "brass": (166, 132, 72), "eyewhite": (238, 236, 232), "iris": (108, 70, 46), "pupil": (30, 22, 20),
}
FLAT_SIGMA = float(os.environ.get("PRISONER_FLAT_SIGMA", "0.03"))  # how softly neighbouring paints blend
EVEN = float(os.environ.get("PRISONER_EVEN", "1.0"))  # 0 = light and shade as in the pictures, 1 = fully evened
EVEN_RADIUS = 14  # texels; light and shade broader than this is evened out
STROKE = float(os.environ.get("PRISONER_STROKE", "0.1"))  # how much of the pictures' brush strokes is kept
GRAIN = float(os.environ.get("PRISONER_GRAIN", "0.25"))  # extra finest grain (stitching, wear) put back
STROKE_RADIUS = 7  # texels; brush strokes are about this wide
STROKE_EDGE = float(os.environ.get("PRISONER_STROKE_EDGE", "22"))  # brightness steps weaker than this are strokes
AO_FLOOR = 0.86  # brightness of the deepest crease (the pictures hold most of the creases already)

# ----------------------------------------------------------------------------------------------- images

def load(path):
    image = bpy.data.images.load(path, check_existing=False)
    image.colorspace_settings.name = "Non-Color"
    w, h = image.size
    pixels = np.array(image.pixels[:], dtype=np.float32).reshape(h, w, image.channels)[::-1, :, :3]
    bpy.data.images.remove(image)
    return pixels * 255.0


def save(pixels, path):
    h, w = pixels.shape[:2]
    image = bpy.data.images.new("out", w, h, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    rgba = np.concatenate([np.clip(pixels, 0, 255)[::-1] / 255.0, np.ones((h, w, 1), np.float32)], axis=2)
    image.pixels[:] = rgba.astype(np.float32).ravel()
    image.filepath_raw = path
    image.file_format = "PNG"
    image.save()
    bpy.data.images.remove(image)


def neighbours_sum(a):
    out = np.zeros_like(a)
    out[1:] += a[:-1]
    out[:-1] += a[1:]
    out[:, 1:] += a[:, :-1]
    out[:, :-1] += a[:, 1:]
    return out


def push_pull(img, known):
    if known.all() or min(img.shape[:2]) <= 1:
        return img
    h, w = img.shape[:2]
    weight = known.astype(np.float32)
    small_w = weight.reshape(h // 2, 2, w // 2, 2).sum(axis=(1, 3))
    small = (img * weight[..., None]).reshape(h // 2, 2, w // 2, 2, -1).sum(axis=(1, 3)) / np.maximum(small_w, 1e-6)[..., None]
    small = push_pull(small, small_w > 0)
    up = np.repeat(np.repeat(small, 2, axis=0), 2, axis=1)
    out = img.copy()
    out[~known] = up[~known]
    return out


def pad_islands(images, valid, grow=16):
    """Grows every island outward by averaging painted neighbours, then fills the rest from coarser levels."""
    filled = valid.copy()
    images = [img * filled[..., None] for img in images]
    for _ in range(grow):
        weight = neighbours_sum(filled.astype(np.float32))
        ring = (~filled) & (weight > 0)
        if not ring.any():
            break
        for img in images:
            avg = neighbours_sum(img) / np.maximum(weight, 1e-6)[..., None]
            img[ring] = avg[ring]
        filled |= ring
    return [push_pull(img, filled) for img in images]


def material_of(c):
    """Rough material of a generated-texture colour (only used to find where the big regions are)."""
    r, g, b = c[:, 0], c[:, 1], c[:, 2]
    hi, lo = c.max(1), c.min(1)
    lab = np.full(len(c), SKIN, np.int64)
    lab[(hi < 140) & (r - b > 20)] = BROWN
    lab[(r - b > 85) & (r > 120) & (g < r * 0.75)] = ORANGE
    lab[(lo > 165) & (hi - lo < 40)] = WHITE
    lab[(hi - lo < 28) & (hi >= 150)] = WHITE
    lab[(hi - lo < 28) & (hi < 150)] = DARK
    lab[hi < 80] = DARK
    return lab


# ----------------------------------------------------------------------------------------------- mesh

class Mesh:
    def __init__(self, obj):
        me = obj.data
        me.calc_loop_triangles()
        self.obj = obj
        self.n = len(me.vertices)
        self.co = np.array([v.co[:] for v in me.vertices])
        self.edges = np.array([e.vertices[:] for e in me.edges])
        self.tris = np.array([t.vertices[:] for t in me.loop_triangles])
        self.tri_loops = np.array([t.loops[:] for t in me.loop_triangles])
        self.tri_poly = np.array([t.polygon_index for t in me.loop_triangles])
        groups = [g.name.split(":")[-1] for g in obj.vertex_groups]
        self.vbone = np.array([groups[max(v.groups, key=lambda g: g.weight).group] for v in me.vertices])
        self.deg = np.zeros(self.n)
        np.add.at(self.deg, self.edges.ravel(), 1)

    def uv(self):
        uv = np.zeros((len(self.obj.data.loops), 2), np.float32)
        self.obj.data.uv_layers.active.data.foreach_get("uv", uv.ravel())
        return uv

    def nb_mean(self, f):
        acc = np.zeros_like(f)
        np.add.at(acc, self.edges[:, 0], f[self.edges[:, 1]])
        np.add.at(acc, self.edges[:, 1], f[self.edges[:, 0]])
        d = np.maximum(self.deg, 1)
        return acc / (d[:, None] if f.ndim > 1 else d)

    def diffuse(self, f, steps, keep=0.5):
        for _ in range(steps):
            f = keep * f + (1 - keep) * self.nb_mean(f)
        return f

    def vertex_normals(self, co):
        a, b, c = co[self.tris[:, 0]], co[self.tris[:, 1]], co[self.tris[:, 2]]
        fn = np.cross(b - a, c - a)
        vn = np.zeros_like(co)
        for k in range(3):
            np.add.at(vn, self.tris[:, k], fn)
        return vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)


def fix_folds(m, co, max_fold_dot=0.15, rounds=20):
    """Smooths vertices on edges whose two faces fold back on each other (fins), with their 1-ring half as hard."""
    e = np.sort(np.concatenate([m.tris[:, [0, 1]], m.tris[:, [1, 2]], m.tris[:, [2, 0]]]), 1)
    f = np.tile(np.arange(len(m.tris)), 3)
    order = np.lexsort((e[:, 1], e[:, 0]))
    e, f = e[order], f[order]
    pair = np.nonzero((e[1:] == e[:-1]).all(1))[0]

    def folded(p):
        fn = np.cross(p[m.tris[:, 1]] - p[m.tris[:, 0]], p[m.tris[:, 2]] - p[m.tris[:, 0]])
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        bad = np.zeros(m.n, bool)
        bad[e[pair][(fn[f[pair]] * fn[f[pair + 1]]).sum(1) < max_fold_dot].ravel()] = True
        return bad

    p = co.copy()
    first = folded(p).sum()
    for _ in range(rounds):
        bad = folded(p)
        if not bad.any():
            break
        w = bad.astype(float)
        w = np.maximum(w, 0.5 * (m.nb_mean(w) > 0))[:, None]
        for _ in range(3):
            p = p + 0.6 * w * (m.nb_mean(p) - p)
    print(f"[MESH] folded vertices {first} -> {folded(p).sum()}")
    return p


def smooth_face(m, co, vlab, eyes):
    """Smooths the crumpled eye sockets and the band under the cap; brows and nose are held in place."""
    x, y, z = co.T
    head = np.isin(m.vbone, ["Head", "HeadTop_End"])
    w = np.zeros(m.n)
    for ex, ez in eyes:
        d = np.sqrt(((x - ex) / 0.065) ** 2 + ((y + 0.176) / 0.06) ** 2 + ((z - ez) / 0.042) ** 2)
        w = np.maximum(w, np.clip((1.25 - d) / 0.35, 0, 1))
    r = np.hypot(x - CX, y - CY)
    w = np.maximum(w, np.clip((0.022 - np.abs(z - 1.555)) / 0.010, 0, 1) * (z < 1.575) * (r < 0.205))
    w *= head
    brow = (head & (vlab == BROWN) & (z > 1.46) & (z < 1.57) & (y < -0.12) & (np.abs(x - CX) > 0.02)).astype(float)
    for _ in range(2):
        brow = np.maximum(brow, (m.nb_mean(brow) > 0).astype(float))
    nose = np.sqrt((x - 0.035) ** 2 + (y + 0.26) ** 2 + (z - 1.395) ** 2) < 0.075
    w *= (1 - brow) * ~nose
    w = np.clip(w * 1.6, 0, 1)
    for _ in range(2):
        w = 0.5 * w + 0.5 * m.nb_mean(w)
    p = co.copy()
    for _ in range(30):
        p = p + 0.5 * w[:, None] * (m.nb_mean(p) - p)
    moved = np.linalg.norm(p - co, axis=1)
    print(f"[MESH] face smoothing moved {(moved > 1e-4).sum()} vertices, at most {moved.max() * 100:.1f} cm")
    return p


def new_uvs(obj, m):
    """Smart-projects the head and the body apart, gives the head 1.7x the texel density, and packs it all."""
    me = obj.data
    head_poly = np.zeros(len(me.polygons), bool)
    head_v = np.isin(m.vbone, ["Head", "HeadTop_End"])
    for p in me.polygons:
        head_poly[p.index] = head_v[list(p.vertices)].mean() > 0.5
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.object.mode_set(mode="OBJECT")
    for part in (True, False):
        for v in me.vertices:
            v.select = False
        for e in me.edges:
            e.select = False
        for p in me.polygons:
            p.select = bool(head_poly[p.index]) == part
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.0, area_weight=0.0,
                                 correct_aspect=True, scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.zeros((len(me.loops), 2), np.float32)
    me.uv_layers.active.data.foreach_get("uv", uv.ravel())
    head_loop = np.zeros(len(me.loops), bool)
    for p in me.polygons:
        if head_poly[p.index]:
            head_loop[p.loop_start:p.loop_start + p.loop_total] = True
    uv[head_loop] *= 1.7  # islands keep their shape; packing below lays them out again
    me.uv_layers.active.data.foreach_set("uv", uv.ravel())
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")


def raster(m, uv, size):
    """Every texel the UV layout covers: its triangle and barycentric weights."""
    rows, cols, tri, bary = [], [], [], []
    tuv = uv[m.tri_loops] * size
    for t, (a, b, c) in enumerate(tuv):
        lo = np.maximum(np.floor(np.minimum(np.minimum(a, b), c)).astype(int), 0)
        hi = np.minimum(np.ceil(np.maximum(np.maximum(a, b), c)).astype(int), size - 1)
        if (hi < lo).any():
            continue
        xs, ys = np.meshgrid(np.arange(lo[0], hi[0] + 1) + 0.5, np.arange(lo[1], hi[1] + 1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(d) < 1e-12:
            continue
        l1 = ((b[1] - c[1]) * (xs - c[0]) + (c[0] - b[0]) * (ys - c[1])) / d
        l2 = ((c[1] - a[1]) * (xs - c[0]) + (a[0] - c[0]) * (ys - c[1])) / d
        l3 = 1.0 - l1 - l2
        tol = -0.6 / max(1.0, abs(d) ** 0.5)
        inside = (l1 >= tol) & (l2 >= tol) & (l3 >= tol)
        if not inside.any():
            continue
        rows.append(size - 1 - (ys[inside] - 0.5).astype(int))
        cols.append((xs[inside] - 0.5).astype(int))
        tri.append(np.full(inside.sum(), t))
        bary.append(np.clip(np.stack([l1[inside], l2[inside], l3[inside]], 1), 0, 1))
    rows, cols, tri, bary = map(np.concatenate, (rows, cols, tri, bary))
    bary /= bary.sum(1, keepdims=True)
    # a texel touched by two triangles keeps the last one
    key = rows * size + cols
    _, last = np.unique(key[::-1], return_index=True)
    keep = len(key) - 1 - last
    return rows[keep], cols[keep], tri[keep], bary[keep]


class Texels:
    def __init__(self, m, co, uv, size):
        self.rows, self.cols, self.tri, self.bary = raster(m, uv, size)
        self.m = m
        self.pos = self.lerp(co)
        a, b, c = co[m.tris[:, 0]], co[m.tris[:, 1]], co[m.tris[:, 2]]
        fn = np.cross(b - a, c - a)
        fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
        self.fnor = fn[self.tri]
        self.nor = self.lerp(m.vertex_normals(co))
        self.nor /= np.maximum(np.linalg.norm(self.nor, axis=1, keepdims=True), 1e-12)
        self.bone = m.vbone[m.tris[self.tri, 0]]

    def lerp(self, f):
        v = f[self.m.tris[self.tri]]  # (T, 3, ...)
        return np.einsum("tk,tk...->t...", self.bary, v)


# ----------------------------------------------------------------------------------------------- projection

def clean_face(m, co):
    """Smooths the crumpled eye sockets and the band under the cap; brows (raised ridges) and nose are held."""
    x, y, z = co.T
    head = np.isin(m.vbone, ["Head", "HeadTop_End"])
    smooth = co.copy()
    for _ in range(40):
        smooth = 0.5 * smooth + 0.5 * m.nb_mean(smooth)
    rise = ((co - smooth) * m.vertex_normals(co)).sum(1)
    w = np.zeros(m.n)
    for ex, ez in EYES:
        d = np.sqrt(((x - ex) / 0.065) ** 2 + ((y + 0.176) / 0.06) ** 2 + ((z - ez) / 0.042) ** 2)
        w = np.maximum(w, np.clip((1.25 - d) / 0.35, 0, 1))
    r = np.hypot(x - CX, y - CY)
    w = np.maximum(w, np.clip((0.022 - np.abs(z - 1.555)) / 0.010, 0, 1) * (z < 1.575) * (r < 0.205)) * head
    brow = (head & (rise > 0.005) & (z > 1.46) & (z < 1.58) & (y < -0.12)).astype(float)
    for _ in range(2):
        brow = np.maximum(brow, (m.nb_mean(brow) > 0).astype(float))
    nose = np.sqrt((x - 0.035) ** 2 + (y + 0.26) ** 2 + (z - 1.395) ** 2) < 0.075
    w *= (1 - brow) * ~nose
    w = np.clip(w * 1.6, 0, 1)
    for _ in range(2):
        w = 0.5 * w + 0.5 * m.nb_mean(w)
    p = co.copy()
    for _ in range(30):
        p = p + 0.5 * w[:, None] * (m.nb_mean(p) - p)
    moved = np.linalg.norm(p - co, axis=1)
    print(f"[MESH] face smoothing moved {(moved > 1e-4).sum()} vertices, at most {moved.max() * 100:.1f} cm")
    return p


def min_filter(a, r):
    out = a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out = np.minimum(out, np.roll(np.roll(a, dy, 0), dx, 1))
    return out


def edge_distance(mask, steps=10):
    """Pixels from the picture's silhouette edge, up to `steps`."""
    dist = np.zeros(mask.shape, np.float32)
    cur = mask.copy()
    for i in range(steps):
        cur = cur & np.roll(cur, 1, 0) & np.roll(cur, -1, 0) & np.roll(cur, 1, 1) & np.roll(cur, -1, 1)
        dist += cur
    return dist


def fit_view(P, img, right):
    """Scale and offset that lay the mesh's silhouette over the picture's (best overlap)."""
    H, W = img.shape[:2]
    mask = img.min(2) < 225
    rows, cols = np.nonzero(mask.any(1))[0], np.nonzero(mask.any(0))[0]
    u, v = P @ right, P[:, 2]
    s0 = (rows[-1] - rows[0]) / (v.max() - v.min())
    uc = (u.max() + u.min()) / 2
    best = None
    for sc in s0 * np.linspace(0.96, 1.04, 17):
        for du in range(-12, 13, 2):
            for dv in range(-12, 13, 2):
                ou = (cols[0] + cols[-1]) / 2 + du - uc * sc
                ov = rows[-1] + dv + v.min() * sc
                px, py = np.round(u * sc + ou).astype(int), np.round(ov - v * sc).astype(int)
                ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
                sil = np.zeros((H, W), bool)
                sil[py[ok], px[ok]] = True
                iou = (sil & mask).sum() / (sil | mask).sum()
                if best is None or iou > best[0]:
                    best = (iou, sc, ou, ov)
    return best, mask


def sample(img, px, py):
    """Bilinear lookup."""
    H, W = img.shape[:2]
    px, py = np.clip(px, 0, W - 1.001), np.clip(py, 0, H - 1.001)
    x0, y0 = px.astype(int), py.astype(int)
    fx, fy = (px - x0)[:, None], (py - y0)[:, None]
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x0 + 1] * fx * (1 - fy)
            + img[y0 + 1, x0] * (1 - fx) * fy + img[y0 + 1, x0 + 1] * fx * fy)


def project(tx):
    P, N = tx.pos, tx.nor
    cols, weights, wide, figure_mean = {}, {}, {}, {}
    for name, (right, toward) in VIEWS.items():
        img = load(os.path.join(REF_DIR, f"{name}.png"))
        (iou, sc, ou, ov), mask = fit_view(P[::4], img, right)
        H, W = img.shape[:2]
        px, py = P @ right * sc + ou, ov - P[:, 2] * sc
        ix, iy = np.clip(np.round(px).astype(int), 0, W - 1), np.clip(np.round(py).astype(int), 0, H - 1)
        depth = -(P @ toward)  # smaller is nearer the camera
        zbuf = np.full((H, W), np.inf, np.float32)
        np.minimum.at(zbuf, (iy, ix), depth)
        near = min_filter(zbuf, 2)[iy, ix]
        visible = np.clip((near + 0.014 - depth) / 0.008, 0, 1)  # soft, so grazing surfaces do not flicker
        facing = np.clip(N @ toward, 0, 1)
        edge = np.clip(edge_distance(mask)[iy, ix] / 8.0, 0, 1)
        seen = visible * edge * mask[iy, ix]
        if abs(toward[0]) > 0.5:  # the side pictures see the T-pose arms end-on, in perspective: keep them to the body
            seen = seen * np.clip((0.36 - np.abs(P[:, 0] - CX)) / 0.08, 0, 1)
        figure_mean[name] = img[mask].mean(0)
        cols[name] = sample(img, px, py)
        weights[name] = (facing ** 14 * seen).astype(np.float32)  # detail: the picture that sees it most squarely
        wide[name] = (facing ** 1.5 * seen).astype(np.float32)  # broad colour: every picture that sees it
        print(f"[VIEW] {name}: overlap {iou:.3f}, {sc:.0f} px/m, sees {(weights[name] > 0.05).mean() * 100:.0f}% of the texels")
    for k in VIEWS:  # smooth the weights a little over the surface: neighbouring texels pick the same pictures
        weights[k] = uv_blur(tx, weights[k], 3)
        wide[k] = uv_blur(tx, wide[k], 3)
    # One exposure per picture, from the figure's mean colour in each (the side pictures hold more shade under the
    # arms, so only half the difference is taken).
    for name in VIEWS:
        g = np.sqrt(figure_mean["front"] / figure_mean[name])
        cols[name] = cols[name] * g
        print(f"[VIEW] exposure {name}: {np.round(g, 3)}")
    # Two bands, so the light baked into each picture blends gently instead of leaving seams: the broad colour
    # (blurred over the surface) is an average of every picture that sees a spot; the detail on top comes only
    # from the picture that sees it most squarely.
    low_sum, low_w = 0.0, 0.0
    high_sum, high_w = 0.0, 0.0
    for k in VIEWS:
        low_k = spread(tx, cols[k] * wide[k][:, None], wide[k], steps=30)
        low_sum = low_sum + low_k * wide[k][:, None]
        low_w = low_w + wide[k]
        high_sum = high_sum + (cols[k] - low_k) * weights[k][:, None]
        high_w = high_w + weights[k]
    colour = low_sum / np.maximum(low_w, 1e-6)[:, None] + high_sum / np.maximum(high_w, 1e-6)[:, None]
    if os.environ.get("PRISONER_REF_DEBUG") == "views":  # which picture each texel takes its detail from
        names = list(VIEWS)
        best = np.argmax(np.stack([weights[k] for k in names], 1), 1)
        tint = np.array([(255, 60, 60), (60, 60, 255), (60, 220, 60), (240, 220, 40)], np.float32)[best]
        lum = (colour.mean(1, keepdims=True) / 255) * 0.6 + 0.4
        colour = np.where(high_w[:, None] > 1e-4, tint * lum, 128)
    return np.clip(colour, 0, 255), low_w


def uv_blur(tx, values, r):
    """Blurs a per-texel value within the UV layout (texels outside the layout do not count)."""
    img = np.zeros((SIZE, SIZE), np.float32)
    has = np.zeros((SIZE, SIZE), np.float32)
    img[tx.rows, tx.cols] = values
    has[tx.rows, tx.cols] = 1
    return (blur(img, r) / np.maximum(blur(has, r), 1e-6))[tx.rows, tx.cols]


def spread(tx, num, den, steps=60):
    """Weighted average per vertex, then smoothed over the mesh into a gentle field; back on the texels."""
    m = tx.m
    vn, vd = np.zeros((m.n, 3)), np.zeros(m.n)
    for k in range(3):
        idx = m.tris[tx.tri, k]
        np.add.at(vn, idx, num * tx.bary[:, k:k + 1])
        np.add.at(vd, idx, den * tx.bary[:, k])
    for _ in range(steps):
        vn = 0.5 * vn + 0.5 * m.nb_mean(vn)
        vd = 0.5 * vd + 0.5 * m.nb_mean(vd)
    field = vn / np.maximum(vd, 1e-6)[:, None]
    field[vd < 1e-4] = 0
    return tx.lerp(field).astype(np.float32)


def collar_strays(tx, colour):
    """The collar's edges sit where the pictures, slightly off the mesh, still show the striped shirt and the
    neck's shade: a pale, ragged strip at the outer edge and a dark one at the inner edge. Texels there that are
    not suit orange (on the collar's own bone where given, so not the neck or the shirt) are marked, to be filled
    from the orange around them."""
    lab = material_of(colour)
    stray = np.zeros(len(colour), bool)
    for a, b, mirrored, bone in COLLAR_EDGES:
        for side in ((1, -1) if mirrored else (1,)):
            p, q = np.array(a, float), np.array(b, float)
            if side < 0:
                p[0], q[0] = 2 * CX - p[0], 2 * CX - q[0]
            d = q - p
            t = np.clip(((tx.pos - p) @ d) / (d @ d), 0, 1)
            near = np.linalg.norm(tx.pos - (p + t[:, None] * d), axis=1) < COLLAR_RADIUS
            if bone:
                near &= tx.bone == bone
            stray |= near & (lab != ORANGE)
    print(f"[COLLAR] {stray.sum()} stray texels on the collar edges refilled")
    return stray


def fill_unseen(m, tx, colour, total):
    """Texels no picture sees take a smooth blend of what is around them on the mesh."""
    seen = np.clip(total / 0.15, 0, 1)
    vc, vw = np.zeros((m.n, 3)), np.zeros(m.n)
    for k in range(3):
        idx = m.tris[tx.tri, k]
        w = tx.bary[:, k] * seen
        np.add.at(vc, idx, colour * w[:, None])
        np.add.at(vw, idx, w)
    known = vw > 0.5
    vc = vc / np.maximum(vw, 1e-6)[:, None]
    for _ in range(300):
        if known.all():
            break
        acc = m.nb_mean(vc * known[:, None])
        cnt = m.nb_mean(known.astype(float))
        new = (~known) & (cnt > 0)
        vc[new] = acc[new] / cnt[new, None]
        known |= new
    for _ in range(3):  # soften what was filled
        vc = np.where(vw[:, None] > 2, vc, 0.5 * vc + 0.5 * m.nb_mean(vc))
    filled = tx.lerp(vc)
    print(f"[FILL] {(seen < 1).mean() * 100:.0f}% of the texels partly or fully filled from around them")
    return colour * seen[:, None] + filled * (1 - seen[:, None])


def soften(img, amount, radius=2, sigma_space=1.6, sigma_colour=14.0):
    """Edge-keeping blur: evens out grain and specks, keeps lines such as the cap stripes and the belt."""
    acc = np.zeros_like(img)
    wsum = np.zeros(img.shape[:2], np.float32)
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            sh = np.roll(np.roll(img, dy, 0), dx, 1)
            w = np.exp(-(dx * dx + dy * dy) / (2 * sigma_space ** 2)) * np.exp(-((sh - img) ** 2).sum(2) / (2 * sigma_colour ** 2))
            acc += sh * w[..., None]
            wsum += w
    smooth = acc / wsum[..., None]
    return img * (1 - amount) + smooth * amount


def oklab(rgb):
    """sRGB 0..255 -> OKLab."""
    c = np.clip(rgb / 255.0, 0, 1)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    lms = c @ np.array([[0.4122214708, 0.2119034982, 0.0883024619],
                        [0.5363325363, 0.6806995451, 0.2817188376],
                        [0.0514459929, 0.1073969566, 0.6299787005]], np.float32)
    lms = np.cbrt(lms)
    return lms @ np.array([[0.2104542553, 1.9779984951, 0.0259040371],
                           [0.7936177850, -2.4285922050, 0.7827717662],
                           [-0.0040720468, 0.4505937099, -0.8086757660]], np.float32)


def blur(img, r):
    """Roughly Gaussian blur (three box passes) of an H x W (x C) image."""
    out = img.astype(np.float32)
    for _ in range(3):
        for axis in (0, 1):
            pad = [(0, 0)] * out.ndim
            pad[axis] = (r + 1, r)
            c = np.cumsum(np.pad(out, pad, mode="edge"), axis=axis, dtype=np.float32)
            hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
            lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
            out = (hi - lo) / (2 * r + 1)
    return out


def flatten(img):
    """Takes only the layout from the projected pictures: every pixel becomes a soft blend of a few clean paint
    colours (fitted to the pictures), the light and shade baked into the pictures is dropped, and only the fine
    detail (seams, stitching, creases, wear) is kept, faintly."""
    H, W = img.shape[:2]
    names = list(PALETTE)
    rgb = np.array([PALETTE[n] for n in names], np.float32)
    scale = np.array([0.8, 2.0, 2.0], np.float32)  # colour matters more than brightness
    lab = oklab(img.reshape(-1, 3)) * scale
    sample, sample_rgb = lab[::29], img.reshape(-1, 3)[::29]
    cents = oklab(rgb) * scale
    for _ in range(3):  # nudge the palette a little toward the pictures' own (lit, so upper-half) colours
        nearest = ((sample[:, None] - cents[None]) ** 2).sum(2).argmin(1)
        for k in range(len(names)):
            members = nearest == k
            if members.sum() > 300:
                cents[k] = 0.7 * cents[k] + 0.3 * np.median(sample[members], 0)
                rgb[k] = 0.7 * rgb[k] + 0.3 * np.percentile(sample_rgb[members], 65, axis=0)
    for n, c in zip(names, rgb):
        print(f"[FLAT] {n:10s} {np.round(c).astype(int)}")
    d = np.zeros((H * W, len(names)), np.float32)
    for k in range(len(names)):
        d[:, k] = ((lab - cents[k]) ** 2).sum(1)
    w = np.exp(-(d - d.min(1, keepdims=True)) / (2 * FLAT_SIGMA ** 2))
    w = blur(w.reshape(H, W, -1), 1)  # no single-pixel specks
    w /= w.sum(2, keepdims=True)
    flat = (w @ rgb).reshape(H, W, 3)
    # Pixel by pixel the paint guess is fooled by highlights and shade, but over a few centimetres it is right.
    # So only the broad light and shade is evened out toward the paint colours; edges and detail stay as projected.
    luma = np.array([0.299, 0.587, 0.114], np.float32)
    ratio = (blur(flat, EVEN_RADIUS) + 4) / (blur(img, EVEN_RADIUS) + 4)
    ratio = np.clip(ratio, 0.7, 1.45) ** EVEN
    out = img * ratio
    # The oil-paint look is the pictures' own brush strokes: faint ripples a few texels wide. Real edges (stripes,
    # belt, brows, eyes, mouth, seams) are strong. An edge-keeping (guided) filter flattens the faint ripples and
    # leaves the strong edges; then a little of the finest grain (stitching, wear) goes back on.
    grain = out - blur(out, 1)
    smooth = guided(out, STROKE_RADIUS, STROKE_EDGE)
    out = smooth * (1 - STROKE) + out * STROKE + GRAIN * grain
    return np.clip(out, 0, 255)


def guided(img, r, edge):
    """Edge-keeping smoothing (guided filter, guided by brightness): ripples weaker than about `edge` levels are
    flattened, stronger edges stay sharp."""
    I = img @ np.array([0.299, 0.587, 0.114], np.float32)
    mI = blur(I, r)
    var = blur(I * I, r) - mI * mI
    out = np.empty_like(img)
    for c in range(img.shape[2]):
        p = img[..., c]
        mp = blur(p, r)
        a = (blur(I * p, r) - mI * mp) / (var + edge * edge)
        b = mp - a * mI
        out[..., c] = blur(a, r) * I + blur(b, r)
    return out


def roughness_of(c):
    lab = material_of(c)
    rough = np.choose(lab, [0.62, 0.45, 0.85, 0.65, 0.55]).astype(np.float32)
    return rough


def bake_ao(obj, size, samples=96, distance=0.08):
    img = bpy.data.images.new("ao", size, size, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    mat = bpy.data.materials.new("ao")
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node
    old = list(obj.data.materials)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = distance
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="AO", margin=2, use_clear=True)
    ao = np.array(img.pixels[:], np.float32).reshape(size, size, 4)[::-1, :, 0]
    obj.data.materials.clear()
    for mt in old:
        obj.data.materials.append(mt)
    return ao


# ----------------------------------------------------------------------------------------------- main

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=SRC_FBX)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    obj = next(o for o in bpy.data.objects if o.type == "MESH")
    m = Mesh(obj)
    co = clean_face(m, fix_folds(m, m.co))
    obj.data.vertices.foreach_set("co", co.ravel())
    with bpy.context.temp_override(object=obj, active_object=obj):
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in obj.data.polygons:
        p.use_smooth = True
    new_uvs(obj, m)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=MESH_FBX, use_selection=True, object_types={"ARMATURE", "MESH"}, use_mesh_modifiers=False,
                             add_leaf_bones=False, bake_anim=False, axis_forward="-Y", axis_up="Z",
                             apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="FACE", path_mode="STRIP")
    m.co = co
    tx = Texels(m, co, m.uv(), SIZE)
    colour, total = project(tx)
    total = np.where(collar_strays(tx, colour), 0, total)
    colour = fill_unseen(m, tx, colour, total)

    covered = np.zeros((SIZE, SIZE), bool)
    covered[tx.rows, tx.cols] = True
    base = np.zeros((SIZE, SIZE, 3), np.float32)
    base[tx.rows, tx.cols] = colour
    orm = np.zeros((SIZE, SIZE, 3), np.float32)
    orm[tx.rows, tx.cols, 0] = 255.0
    orm[tx.rows, tx.cols, 1] = roughness_of(colour) * 255.0
    ao = np.zeros((SIZE, SIZE, 3), np.float32)
    ao[...] = bake_ao(obj, SIZE)[..., None]
    base, orm, ao = pad_islands([base, orm, ao], covered)
    base = flatten(base)
    base = base * (AO_FLOOR + (1 - AO_FLOOR) * np.clip(ao, 0, 1) ** 0.8)
    orm[..., 1] = (roughness_of(base.reshape(-1, 3)) * 255.0).reshape(SIZE, SIZE)
    if SOFTEN > 0:
        base = soften(base, SOFTEN)
    normal = np.zeros((SIZE, SIZE, 3), np.float32)
    normal[...] = (127.5, 127.5, 255.0)
    save(base, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_BaseColor.png"))
    save(normal, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_Normal.png"))
    save(orm, os.path.join(TEX_DIR, "T_SK_Prisoner_V3_ORM.png"))
    print(f"[TEX] done: UV footprint {covered.mean() * 100:.0f}%")


if __name__ == "__main__":
    main()
