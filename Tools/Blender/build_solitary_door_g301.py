"""
G-301: SM_SolitaryDoor again, the barred door of a cell, made with the kit, the paint and the material of the cell block round it
(build_dorm_cellblock_g47.py: slot DormB_Steel, colour of the paint and occlusion in the vertex colour, UV0 in metres).

  SourceArt/Art/Props/Gameplay/SM_SolitaryDoor.fbx               near
  SourceArt/Art/Props/Gameplay/SM_SolitaryDoor_LOD1..2.fbx       farther

Metres, Z up. Blender (x, y, z) -> Unreal (x, -y, z). Hinge at the origin, the leaf along +Y; -x is the inside of the cell.
The outer size is that of the first door: x +-0.083, y 0..1.36, z 0..2.20. It slides in front of the fixed bars, nothing may stand out farther.
On the inside ASolitaryCell hangs SM_Lock_Case at (-0.21, 1.10, 1.08); its plate ends 8 cm before the leaf's middle, on the lock's housing.

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_solitary_door_g301.py
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import build_dorm_cellblock_g47 as block  # noqa: E402
from build_dorm_cellblock_g47 import BARS, DARK, DOOR, FRAME, GREY, STEEL, ZINC, V  # noqa: E402
from mathutils import noise  # noqa: E402
from mathutils.bvhtree import BVHTree  # noqa: E402

NAME = "SM_SolitaryDoor"
NEAR = os.path.join(block.ROOT, "SourceArt", "Art", "Props", "Gameplay", NAME + ".fbx")
FAR = os.path.join(block.ROOT, "SourceArt", "Art", "Props", "Gameplay", NAME + "_LOD%d.fbx")
W, H, OUT = 1.36, 2.20, 0.083
STILE, RAILS = 0.075, (0.78, 1.64)                                                 # the flat bars at the height of those of the fixed bars
LOCK = (1.015, 1.345, 0.90, 1.24)                                                  # y and z of the lock's housing
SLOT = (0.36, 0.80, 0.98, 1.16)                                                    # the opening for the plate of food
LEAF = tuple(c * 0.92 for c in DOOR)


def sheet(k, y0, y1, z0, z1, x, side, tint, ny, nz, dent, seed):
    """Sheet metal with dents: the front looks along side"""
    if k.L:
        ny, nz = 2, 1
    off = k.some()
    at = lambda i, j: V((x + side * dent * noise.noise((i / ny * 3.1 + seed, j / nz * 1.7, seed)) * math.sin(math.pi * i / ny) ** 0.5 * math.sin(math.pi * j / nz) ** 0.5, y0 + (y1 - y0) * i / ny, z0 + (z1 - z0) * j / nz))
    for i in range(ny):
        for j in range(nz):
            k.poly([at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)], STEEL, tint, (side, 0, 0), off=off)


def door(lod):
    k = block.Kit(lod)
    k.r = random.Random(301)
    near, mid = lod == 0, lod < 2
    # frame of square tube; its rails run between the stiles
    for y in (STILE / 2, W - STILE / 2):
        k.box((0, y, H / 2), (0.070, STILE, H), STEEL, LEAF, bevel=0.007)
    for z, h in ((0.045, 0.09), (H - 0.045, 0.09)):
        k.box((0, W / 2, z), (0.062, W - 2 * STILE, h), STEEL, LEAF, bevel=0.006, skip="yY")
    # bars through the flat rails, as in the fixed part beside it
    n = 8
    ys = [STILE + (W - 2 * STILE) * (b + 1) / (n + 1) for b in range(n)]
    for i, y in enumerate(ys):
        zs = [0.09, 0.30, 0.55, 0.74, 0.82, 1.05, 1.32, 1.60, 1.68, 1.90, 2.11] if near else [0.09, 0.78, 1.64, 2.11] if mid else [0.09, 2.11]
        cut = SLOT[0] < y < SLOT[1]
        for a, b in ((0.09, SLOT[2]), (SLOT[3], 2.11)) if cut else ((0.09, 2.11),):
            run = [a] + [z for z in zs if a + 0.02 < z < b - 0.02] + [b]
            k.pipe([(0, y + (0.0025 * math.sin(3 * z + i) if near else 0), z) for z in run], 0.0195, tint=BARS, seg=8)
        for z in RAILS if near else ():                                            # a weld round the bar, a rivet through both
            for s in (-1, 1):
                k.pipe([(0, y, z + s * 0.030), (0, y, z + s * 0.040)], 0.027, tint=GREY, seg=8, r2=0.021)
                k.bolt((s * 0.0325, y, z), (s, 0, 0), 0.012, GREY, 6)
        for z, s in ((0.09, 1), (2.11, -1)) if near else ():
            k.pipe([(0, y, z), (0, y, z + s * 0.012)], 0.028, tint=GREY, seg=8, r2=0.021)
    for z in RAILS:
        k.box((0, W / 2, z), (0.065, W - 2 * STILE, 0.060), STEEL, FRAME, bevel=0.005, skip="yY")
    # kick plates of sheet metal, riveted on; the paint is off where the boots hit it
    z0, z1 = 0.105, 0.42
    for s in (-1, 1):
        k.box((s * 0.0275, W / 2, (z0 + z1) / 2), (0.007, W - 2 * STILE - 0.004, z1 - z0), STEEL, LEAF, skip="X" if s > 0 else "x")
        sheet(k, STILE + 0.002, W - STILE - 0.002, z0, z1, s * 0.031, s, LEAF, 16, 5, 0.012, 3 + s)
        for z in (z0 + 0.018, z1 - 0.018):
            k.box((s * 0.034, W / 2, z), (0.006, W - 2 * STILE - 0.01, 0.034), STEEL, FRAME, bevel=0.002)
            for i in range(11):
                k.bolt((s * 0.037, STILE + 0.045 + i * (W - 2 * STILE - 0.09) / 10, z), (s, 0, 0), 0.010, GREY, 6)
    # corner plates
    for s in (-1, 1) if mid else ():
        for y, dy in ((0.012, 1), (W - 0.012, -1)):
            for z, dz in ((0.012, 1), (H - 0.012, -1)):
                L = 0.20
                P = [(y, z), (y + dy * L, z), (y + dy * L, z + dz * 0.055), (y + dy * 0.055, z + dz * L), (y, z + dz * L)]
                off, x = k.some(), 0.041
                k.poly([(s * x, *p) for p in P], STEEL, FRAME, (s, 0, 0), off=off)
                for a, b in zip(P, P[1:] + P[:1]):
                    m = V((0, (a[0] + b[0]) / 2 - (y + dy * 0.07), (a[1] + b[1]) / 2 - (z + dz * 0.07)))
                    k.poly([(s * 0.030, *a), (s * 0.030, *b), (s * x, *b), (s * x, *a)], STEEL, FRAME, m, off=off)
                for p, q in ((0.030, 0.030), (0.100, 0.030), (0.170, 0.030), (0.030, 0.100), (0.030, 0.170)):
                    k.bolt((s * x, y + dy * p, z + dz * q), (s, 0, 0), 0.012, GREY, 6)
    # the opening for the food: a frame of angle iron with a worn tray lip on both sides
    a0, a1, b0, b1 = SLOT
    for z in (b0, b1):
        k.box((0, (a0 + a1) / 2, z), (0.058, a1 - a0 + 0.05, 0.022), STEEL, FRAME, bevel=0.004)
    for y in (a0 - 0.014, a1 + 0.014):
        k.box((0, y, (b0 + b1) / 2), (0.058, 0.022, b1 - b0), STEEL, FRAME, bevel=0.004, skip="zZ")
    k.box((0, (a0 + a1) / 2, b0 + 0.0145), (0.156, a1 - a0 - 0.02, 0.007), STEEL, ZINC, bevel=0.002)
    for s in (-1, 1) if mid else ():
        k.pipe([(s * 0.076, a0 + 0.012, b0 + 0.016), (s * 0.076, a1 - 0.012, b0 + 0.016)], 0.0065, tint=ZINC, seg=6, caps=True)
        for y in (a0 + 0.05, a1 - 0.05):                                           # struts under the lip
            k.poly([(s * 0.029, y, b0 - 0.045), (s * 0.029, y, b0 + 0.011), (s * 0.070, y, b0 + 0.011)], STEEL, FRAME, (0, 1, 0))
            k.poly([(s * 0.029, y - 0.005, b0 - 0.045), (s * 0.029, y - 0.005, b0 + 0.011), (s * 0.070, y - 0.005, b0 + 0.011)], STEEL, FRAME, (0, -1, 0))
            k.poly([(s * 0.029, y, b0 - 0.045), (s * 0.029, y - 0.005, b0 - 0.045), (s * 0.070, y - 0.005, b0 + 0.011), (s * 0.070, y, b0 + 0.011)], STEEL, FRAME, (s, 0, -1))
        for y in (a0 - 0.014, a1 + 0.014):
            for z in (b0 + 0.045, b1 - 0.035):
                k.bolt((s * 0.029, y, z), (s, 0, 0), 0.008, GREY, 6)
    # the lock's housing: a welded box between bar and stile, a plate on the inside (there hangs the lock) and one outside with keyhole and pull
    y0, y1, z0, z1 = LOCK
    ym, zm = (y0 + y1) / 2, (z0 + z1) / 2
    k.box((0, ym, zm), (0.120, y1 - y0 - 0.02, z1 - z0 - 0.02), STEEL, LEAF, bevel=0.009)
    k.box((-0.0665, ym, zm), (0.014, y1 - y0, z1 - z0), STEEL, FRAME, bevel=0.004)
    k.box((0.0630, ym, zm), (0.010, y1 - y0, z1 - z0), STEEL, FRAME, bevel=0.003)
    for y in (y0 + 0.022, y1 - 0.022):
        for z in (z0 + 0.022, zm, z1 - 0.022):
            k.bolt((-0.0735, y, z), (-1, 0, 0), 0.0115, ZINC, 6)
            if z != zm:
                k.bolt((0.068, y, z), (1, 0, 0), 0.0115, ZINC, 6)
    if mid:
        k.pipe([(0.067, 1.115, 1.115), (0.0735, 1.115, 1.115)], 0.030, tint=ZINC, seg=14, caps=True, r2=0.026)          # keyhole
        k.pipe([(0.0732, 1.115, 1.122), (0.0742, 1.115, 1.122)], 0.0085, tint=DARK, seg=8, caps=True)
        k.box((0.0737, 1.115, 1.107), (0.0010, 0.0075, 0.026), STEEL, DARK)
        r = 0.0085                                                                 # the pull, worn bare; it stays inside the door's thickness
        x = OUT - r - 0.0002
        k.pipe([(0.062, 1.245, 0.960), (x - 0.003, 1.245, 0.966), (x, 1.245, 0.985), (x, 1.245, 1.070), (x, 1.245, 1.155), (x - 0.003, 1.245, 1.174), (0.062, 1.245, 1.180)], r, tint=ZINC, seg=8)
        for z in (0.960, 1.180):
            k.pipe([(0.067, 1.245, z), (0.0725, 1.245, z)], 0.019, tint=GREY, seg=10, caps=True, r2=0.016)
        for z in (1.03, 1.11):                                                     # the bolt that goes into the post, in its two guides
            k.box((0, W - 0.004, z), (0.034, 0.008, 0.030), STEEL, ZINC, bevel=0.002, skip="y")
    # hinges: knuckles on the inside edge, straps over the leaf
    for z in (0.52, 1.36, 1.93):
        for s in (-1, 1):
            k.box((s * 0.0385, 0.150, z), (0.007, 0.250, 0.052), STEEL, FRAME, bevel=0.0025)
            for y in (0.075, 0.150, 0.240):
                k.bolt((s * 0.042, y, z), (s, 0, 0), 0.0125, GREY, 6)
        if mid:
            for i, t in enumerate((GREY, ZINC, GREY)):
                c = z - 0.044 + 0.030 * i
                k.pipe([(-0.0560, 0.0245, c), (-0.0560, 0.0245, c + 0.0285)], 0.0235, tint=t, seg=10, caps=True)
            k.pipe([(-0.0560, 0.0245, z + 0.046), (-0.0560, 0.0245, z + 0.058)], 0.012, tint=ZINC, seg=8, caps=True)
    return k


def shaded(k, rays=40, reach=0.16):
    """Occlusion of every corner into its vertex colour: bars go dark where they enter the rails"""
    faces = [f for f in k.f]
    tree = BVHTree.FromPolygons(k.v, faces, epsilon=0.0)
    r = random.Random(7)
    dirs = []
    while len(dirs) < rays:
        d = V((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
        if 0.1 < d.length < 1:
            dirs.append(d.normalized())
    nor = [V((0, 0, 0)) for _ in k.v]
    for f in k.f:
        n = (k.v[f[1]] - k.v[f[0]]).cross(k.v[f[2]] - k.v[f[0]])
        if n.length > 1e-12:
            for i in f:
                nor[i] += n.normalized()
    for f in k.f:
        mid = sum((k.v[i] for i in f), V((0, 0, 0))) / len(f)
        for i in f:
            n = nor[i].normalized()
            o = k.v[i] + (mid - k.v[i]) * 0.02 + n * 0.0015
            hit = tot = 0.0
            for d in dirs:
                d = d if d.dot(n) > 0 else -d
                w = d.dot(n)
                q = tree.ray_cast(o, d, reach)
                tot += w
                if q[0] is not None:
                    hit += w * (1 - 0.6 * q[3] / reach)
            c = k.col[i]
            k.col[i] = (*c[:3], max(0.12, 1 - 0.95 * hit / tot))


def export(k, path):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(NAME)
    me.from_pydata([tuple(v) for v in k.v], [], k.f)
    me.materials.append(bpy.data.materials.get(STEEL) or bpy.data.materials.new(STEEL))
    me.polygons.foreach_set("use_smooth", k.smooth)
    a, b, co = me.uv_layers.new(name="UV0"), me.uv_layers.new(name="UV1"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    li = [0] * len(me.loops)
    me.loops.foreach_get("vertex_index", li)
    a.uv.foreach_set("vector", [q for i in li for q in k.uv[i]])
    b.uv.foreach_set("vector", [q for i in li for q in k.uv1[i]])
    co.data.foreach_set("color", [q for i in li for q in k.col[i]])
    ob = bpy.data.objects.new(NAME, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    lo, hi = ([f(v[i] for v in k.v) for i in range(3)] for f in (min, max))
    print("[G301] LOD%d %d tris, x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f" % (k.L, k.tris(), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    if min(lo[0] + OUT, OUT - hi[0], lo[1], W - hi[1], lo[2], H - hi[2]) < -1e-4:
        raise RuntimeError("the door has outgrown its size")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR", use_triangles=True)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for lod in (0, 1, 2):
        d = door(lod)
        shaded(d)
        export(d, FAR % lod if lod else NEAR)
