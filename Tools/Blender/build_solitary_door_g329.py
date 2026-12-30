"""
G-329: the barred door of a cell as a sliding door: it hangs on two wheels from a rail over the doorway and stands, when it is open, in front of
the fixed bars beside it. Made with the kit, the paint and the material of the cell block round it (build_dorm_cellblock_g47.py: slot DormB_Steel,
colour of the paint and occlusion in the vertex colour, UV0 in metres). It takes the place of the door of G-301.

  SourceArt/Art/Props/Gameplay/SM_SolitaryDoor(_LOD1..2).fbx         the leaf
  SourceArt/Art/Props/Gameplay/SM_SolitaryDoorRail(_LOD1).fbx        rail, brackets and floor guide; they never move
  SourceArt/Art/Props/Gameplay/SM_SolitaryDoorWheel(_LOD1).fbx       one wheel, the axle in the origin along x

Metres, Z up. Blender (x, y, z) -> Unreal (x, -y, z). x points out of the cell. In the places of ASolitaryCell::GetDoorPlace the fixed bars stand
at x -0.10 (their post reaches to -0.055, the kerb under them to 0.0), the opening goes from y -0.115 to 1.13, the beam's lip is at z 2.36 and the
number plate hangs down to z 2.26. The leaf stands at x 0.07 and covers y -0.17..1.21; it slides by 1.30 to larger y (cells 1 to 4: turned round,
moved by 0.32, and the other way).

  blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_solitary_door_g329.py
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
FOLDER = os.path.join(block.ROOT, "SourceArt", "Art", "Props", "Gameplay")
W, H, OUT = 1.38, 2.02, 0.083
AT = V((0.07, -0.17, 0.025))                                                       # where the leaf's corner stands when the door is shut
HANGERS, AXLE, WHEEL = (0.235, 1.145), 2.170, 0.045                                # y in the leaf; height of the axles over the floor
TRACK = (-0.19, 2.55)                                                              # y from end to end
STILE, RAILS = 0.075, (0.755, 1.615)                                                 # the flat bars at the height of those of the fixed bars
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
        zs = [0.09, 0.30, 0.55, 0.715, 0.795, 1.05, 1.32, 1.575, 1.655, 1.80, 1.93] if near else [0.09, 0.755, 1.615, 1.93] if mid else [0.09, 1.93]
        cut = SLOT[0] < y < SLOT[1]
        for a, b in ((0.09, SLOT[2]), (SLOT[3], 1.93)) if cut else ((0.09, 1.93),):
            run = [a] + [z for z in zs if a + 0.02 < z < b - 0.02] + [b]
            k.pipe([(0, y + (0.0025 * math.sin(3 * z + i) if near else 0), z) for z in run], 0.0195, tint=BARS, seg=8)
        for z in RAILS if near else ():                                            # a weld round the bar, a rivet through both
            for s in (-1, 1):
                k.pipe([(0, y, z + s * 0.030), (0, y, z + s * 0.040)], 0.027, tint=GREY, seg=8, r2=0.021)
                k.bolt((s * 0.0325, y, z), (s, 0, 0), 0.012, GREY, 6)
        for z, s in ((0.09, 1), (1.93, -1)) if near else ():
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
    # what it hangs on: a strap up from the top rail on the outside, a plate behind it
    for y in HANGERS:
        top = AXLE - AT.z
        k.box((0.0385, y, H - 0.075), (0.008, 0.150, 0.110), STEEL, FRAME, bevel=0.0025)
        k.box((0.0465, y, (H - 0.120 + top + 0.030) / 2), (0.008, 0.060, top + 0.030 - H + 0.120), STEEL, GREY, bevel=0.0025)
        for q in (-0.055, 0.055):
            for z in (H - 0.105, H - 0.045):
                k.bolt((0.0425, y + q, z), (1, 0, 0), 0.0105, ZINC, 6)
        for z in (H - 0.095, H - 0.055):
            k.bolt((0.0505, y, z), (1, 0, 0), 0.0105, ZINC, 6)
        k.pipe([(-0.022, y, top), (0.056, y, top)], 0.0095, tint=ZINC, seg=8, caps=True)
        if mid:
            k.pipe([(0.050, y, top), (0.060, y, top)], 0.017, tint=ZINC, seg=6, caps=True)
    # the shoes that run in the floor's guide
    for y in (0.16, W - 0.16):
        k.box((0, y, -0.0095), (0.012, 0.110, 0.021), STEEL, GREY, bevel=0.002)
    return k


def rail(lod):
    """In the door's own place, not in the leaf's"""
    k = block.Kit(lod)
    k.r = random.Random(329)
    x, (a, b) = AT.x, TRACK
    top = AXLE - WHEEL
    k.box((x, (a + b) / 2, top - 0.025), (0.012, b - a, 0.050), STEEL, GREY, bevel=0.003)
    for y in (a + 0.022, b - 0.022):                                               # what stops the wheels
        k.box((x, y, top + 0.030), (0.034, 0.030, 0.068), STEEL, FRAME, bevel=0.004)
        k.box((x, y + (0.021 if y < 1 else -0.021), top + 0.040), (0.026, 0.012, 0.030), STEEL, DARK, bevel=0.003)
    for y in (a + 0.075, 0.27, 1.18, 2.09, b - 0.075):                             # arms down from the beam's lip, behind the wheels
        k.box((-0.028, y, 2.2165), (0.008, 0.050, 0.277), STEEL, FRAME, bevel=0.002)
        k.box((-0.050, y, 2.351), (0.052, 0.090, 0.010), STEEL, FRAME, bevel=0.002)
        k.pipe([(-0.024, y, top - 0.026), (x - 0.006, y, top - 0.026)], 0.0115, tint=ZINC, seg=8)
        k.bolt((x + 0.006, y, top - 0.026), (1, 0, 0), 0.0125, ZINC, 6)
        k.bolt((-0.032, y, top - 0.026), (-1, 0, 0), 0.0125, ZINC, 6)
        for q in (-0.032, 0.032):
            k.bolt((-0.052, y + q, 2.346), (0, 0, -1), 0.009, ZINC, 6)
        if lod == 0:                                                               # a gusset at the knee
            for s in (-1, 1):
                k.poly([(-0.032, y + s * 0.004, 2.346), (-0.074, y + s * 0.004, 2.346), (-0.032, y + s * 0.004, 2.290)], STEEL, FRAME, (0, s, 0))
            k.poly([(-0.074, y - 0.004, 2.346), (-0.074, y + 0.004, 2.346), (-0.032, y + 0.004, 2.290), (-0.032, y - 0.004, 2.290)], STEEL, FRAME, (-1, 0, -1))
    for s in (-1, 1):                                                              # the guide on the floor: two worn bars with the groove between them
        k.box((x + s * 0.021, (a + b) / 2, 0.000), (0.024, b - a, 0.026), STEEL, ZINC, bevel=0.004, skip="z")
        for i in range(9 if lod == 0 else 0):
            k.bolt((x + s * 0.021, a + 0.10 + i * (b - a - 0.20) / 8, 0.0125), (0, 0, 1), 0.006, GREY, 6)
    k.box((x, (a + b) / 2, -0.004), (0.020, b - a, 0.012), STEEL, DARK, skip="zxX")
    return k


def wheel(lod):
    """A turned wheel with a groove that sits on the rail, five holes in its web and a grease cap"""
    k = block.Kit(lod)
    k.r = random.Random(330)
    seg = 24 if lod == 0 else 10
    ring = lambda r, x: [(x, r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg)) for i in range(seg)]
    shape = [(0.012, -0.013), (0.036, -0.013), (0.038, -0.018), (0.051, -0.018), (0.052, -0.013), (WHEEL, -0.008), (WHEEL, 0.008), (0.052, 0.013), (0.051, 0.018), (0.038, 0.018), (0.036, 0.013), (0.012, 0.013)]
    if lod:
        shape = [(0.004, -0.018), (0.051, -0.018), (WHEEL, 0.0), (0.051, 0.018), (0.004, 0.018)]
    for (r0, x0), (r1, x1) in zip(shape, shape[1:]):
        A, B, off = ring(r0, x0), ring(r1, x1), k.some()
        for i in range(seg):
            j, t = (i + 1) % seg, 2 * math.pi * (i + 0.5) / seg
            n = V((-(r1 - r0), (x1 - x0) * math.cos(t), (x1 - x0) * math.sin(t)))
            k.poly([A[i], A[j], B[j], B[i]], STEEL, ZINC if WHEEL in (r0, r1) else GREY, n, off=off)
    for s in (-1, 1) if lod == 0 else ():
        for i in range(5):
            t = 2 * math.pi * i / 5
            k.pipe([(s * 0.0128, 0.024 * math.cos(t), 0.024 * math.sin(t)), (s * 0.0133, 0.024 * math.cos(t), 0.024 * math.sin(t))], 0.0065, tint=DARK, seg=8, caps=True)
        k.pipe([(s * 0.012, 0, 0), (s * 0.019, 0, 0)], 0.013, tint=ZINC, seg=10, caps=True, r2=0.010)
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


def export(k, path, name, box):
    """box: smallest and largest corner it may reach"""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in k.v], [], k.f)
    me.materials.append(bpy.data.materials.get(STEEL) or bpy.data.materials.new(STEEL))
    me.polygons.foreach_set("use_smooth", k.smooth)
    a, b, co = me.uv_layers.new(name="UV0"), me.uv_layers.new(name="UV1"), me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    li = [0] * len(me.loops)
    me.loops.foreach_get("vertex_index", li)
    a.uv.foreach_set("vector", [q for i in li for q in k.uv[i]])
    b.uv.foreach_set("vector", [q for i in li for q in k.uv1[i]])
    co.data.foreach_set("color", [q for i in li for q in k.col[i]])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    lo, hi = ([f(v[i] for v in k.v) for i in range(3)] for f in (min, max))
    print("[G329] " + name + " LOD%d %d tris, x %.4f..%.4f y %.4f..%.4f z %.4f..%.4f" % (k.L, k.tris(), lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]))
    if any(lo[i] < box[0][i] - 1e-4 or hi[i] > box[1][i] + 1e-4 for i in range(3)):
        raise RuntimeError(name + " has outgrown its size")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE",
                             use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, colors_type="LINEAR", use_triangles=True)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    file = lambda name, lod: os.path.join(FOLDER, name + ("_LOD%d" % lod if lod else "") + ".fbx")
    for lod in (0, 1, 2):
        d = door(lod)
        shaded(d)
        d.v = [p + AT for p in d.v]
        export(d, file(NAME, lod), NAME, ((AT.x - OUT, AT.y, 0.004), (AT.x + OUT, AT.y + W, 2.225)))
    for lod in (0, 1):
        for name, part, box in (("Rail", rail(lod), ((-0.08, TRACK[0], -0.014), (0.11, TRACK[1], 2.357))), ("Wheel", wheel(lod), ((-0.021, -0.053, -0.053), (0.021, 0.053, 0.053)))):
            shaded(part, reach=0.12 if name == "Rail" else 0.03)
            export(part, file(NAME + name, lod), NAME + name, box)
