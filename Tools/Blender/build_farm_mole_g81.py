"""G-81: the thief mole of the corn field, sculpted: body, head, nose, one digging arm (the game mirrors it) and its molehills.

Run:   blender -b --factory-startup --python-exit-code 1 -P Tools/Blender/build_farm_mole_g81.py -- [clay] [mesh] [mound] [look]
         clay     only the shapes, grey, in every pose: seconds
         mesh     SM_FarmMole_Body / _Head / _Nose / _Arm with their far versions, T_FarmMole_BC / _N / _ORM.png
         mound    SM_FarmMole_Hill (open, the mole stands in it) and _Trail (closed) with T_FarmMoleHill_*.png
         look     contact sheets of the painted mole in every pose
       (no words = mesh, mound and look). All of it lands in Tools/Blender/Work/g81/, which is not committed.

Every part is built in centimetres round its own pivot, facing +X, Z up. AFarmMole::TickCosmetics poses them;
POSES below holds the same numbers in Unreal's axes (Y to the right), so the sheets show what the game shows.
The tools for the sculpting, the fur and the bake are those of the mine's rat (build_mine_rat_g41.py).
ORM texture: R occlusion, G roughness, B 0.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mine_rat_g41 as R  # noqa: E402
from build_mine_rat_g41 import A, axis_rot, cone, ell, mix, noise, rgb, smax, smin, step, unit  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Work", "g81")
os.makedirs(OUT, exist_ok=True)
R.OUT = OUT
RNG = np.random.default_rng(81)
STRIP = 0.03                         # the bottom of the texture: tufts (left) and whiskers (right)
GAP = 130.0                          # the parts stand this far apart while they are baked


def mirror(x):
    q = np.array(x, float)
    q[:, 1] = np.abs(q[:, 1])
    return q


def box(x, c, half, r, rot=None):
    q = x - np.asarray(c, float)
    if rot is not None:
        q = q @ rot
    d = np.abs(q) - (np.asarray(half, float) - r)
    return np.linalg.norm(np.maximum(d, 0), axis=1) + np.minimum(d.max(1), 0) - r


# =====================================================================================================================
# 1. The sculpt
# =====================================================================================================================

def skull(q):
    d = ell(q, (0.5, 0, 13.5), (16.5, 17.0, 14.5))
    d = smin(d, cone(q, (8, 0, 12.0), (28.5, 0, 14.6), 11.5, 2.7), 6)                          # the pointed snout, turned up a little
    d = smin(d, ell(q, (7.5, 10.8, 8.0), (9.0, 7.6, 7.2)), 4)                                  # chubby cheeks
    return smin(d, cone(q, (-1, 0, 6), (-4, 0, -12), 15.5, 17.0), 6)                           # hardly a neck


def on_skull(way):
    """The place on the skin seen from the middle of the skull in this direction"""
    o, w = A(6, 0, 13.5), unit(A(*way))
    t = 0.0
    for _ in range(60):
        t += float(-skull((o + w * t)[None])[0]) * 0.8
    return o + w * t


EYE_WAY = unit(A(0.76, 0.54, 0.50))
EYE, EYE_R = on_skull(EYE_WAY) - EYE_WAY * 0.35, 2.55
LID = unit(A(-0.25, -0.30, 1.0))                     # a little angry: the lid falls towards the snout


def head_parts(x):
    """fur and skin, eye balls, teeth, tongue"""
    q = mirror(x)
    d = skull(q)
    d = smin(d, ell(q, (24.0, 2.6, 11.0), (4.6, 3.4, 3.1)), 1.6)                               # whisker pads
    d = smin(d, ell(q, (13.5, 0, 6.4), (9.2, 6.6, 4.4)), 2.4)                                  # lower jaw
    d = smax(d, -ell(q, (21.4, 0, 7.6), (5.4, 4.3, 1.7), axis_rot((0, 1, 0), 10)), 0.7)        # the grin
    ball = np.linalg.norm(q - EYE, axis=1) - EYE_R
    d = smax(d, 0.15 - ball, 0.7)
    up = (q - EYE) @ LID
    lid = np.maximum(ball - 0.55, 1.35 - up)                                                   # upper lid
    d = smin(d, lid, 0.4)
    d = smin(d, np.hypot(ball - 0.1, up + 2.0) - 0.42, 0.5)                                    # lower lid
    d = smin(d, ell(q, EYE + A(-1.4, -0.7, 3.1), (3.0, 3.2, 1.2), axis_rot((1, 0, 0), 14)), 2.2)  # brow
    teeth = box(q, (24.3, 1.36, 7.2), (0.55, 1.26, 2.7), 0.45, axis_rot((0, 1, 0), 9))
    tongue = ell(q, (19.6, 0, 6.3), (4.2, 2.6, 1.0))
    return d, ball, teeth, tongue


def head(x, fine=False):
    d, ball, teeth, tongue = head_parts(x)
    if fine:
        bare = 1 - head_fur(x)
        d = d + 0.16 * bare * step(x[:, 0], 23, 26) * np.sin(x[:, 0] * 3.1 + 0.8 * noise(x, 4, 2))   # wrinkles round the snout
        d = d - 0.05 * bare * noise(x, 0.8, 3)
        teeth = teeth + 0.05 * np.sin(x[:, 1] * 7) * step(7.5 - x[:, 2], 0, 2)
    return np.minimum(np.minimum(d, ball), np.minimum(teeth, tongue))


def head_fur(x):
    q = mirror(x)
    m = 1 - step(q[:, 0] + 0.5 * noise(x, 2.5, 1), 24.6, 26.6)                                 # the snout is bare
    m *= step(np.linalg.norm(q - EYE, axis=1), EYE_R + 0.45, EYE_R + 1.0)
    return m * (1 - step(1.32 - ell(q, (21.4, 0, 7.6), (5.4, 4.3, 1.7), axis_rot((0, 1, 0), 10)), 0, 0.6))


def nose(x, fine=False):
    q = mirror(x)
    d = ell(q, (1.6, 0, 0.7), (3.3, 3.7, 3.0))
    d = smin(d, ell(q, (2.0, 2.0, -0.2), (2.3, 1.9, 1.8)), 0.9)                                # wings
    d = smin(d, cone(q, (-3.6, 0, -0.5), (0.5, 0, 0.1), 2.6, 2.6), 1.2)
    d = smax(d, 0.42 - cone(q, (4.4, 2.7, -0.7), (2.2, 2.0, 0.0), 0, 0.15), 0.5)               # nostrils, to the sides
    d = smax(d, 0.18 - cone(q, (5.2, 0, 0.6), (3.6, 0, -2.8), 0, 0), 0.6)                      # the groove
    if fine:
        d = d - 0.035 * noise(x, 0.55, 3) + 0.12 * step(-x[:, 0], -0.4, 1.5) * np.sin(x[:, 0] * 3.4)
    return d


def body(x, fine=False):
    q = mirror(x)
    d = ell(q, (0, 0, 3), (23, 24, 30))
    d = smin(d, ell(q, (8.5, 0, 2), (18, 18, 20)), 6)                                          # belly
    d = smin(d, ell(q, (-1, 0, 29), (17, 21, 14)), 9)                                          # shoulders
    if fine:
        d = d - 0.35 * noise(x * A(1, 1, 0.45), 5.0, 3)                                        # rolls of loose fur
    return smax(d, -30 - x[:, 2], 2)


FINGERS = []
for _i in range(5):
    _f = (_i - 2) / 2
    _tip = A(30.0 - 2.8 * _f * _f, _f * 8.6, -0.6)
    FINGERS.append((A(22.5, _f * 5.6, 0.1), A(27.2 - 2.0 * _f * _f, _f * 7.7, 0.8), _tip, _tip + A(3.4, _f * 1.2, -0.7), _tip + A(6.4 - _f * _f, _f * 1.9, -2.5)))


def arm_parts(x):
    d = cone(x, (0, 0, 0), (13, 0, 0), 8.6, 7.0)
    d = smin(d, ell(x, (14.0, 0, 0), (4.6, 7.6, 6.2)), 2)                                      # cuff of fur
    palm = ell(x, (21.4, 0, -0.2), (7.6, 9.6, 4.2))
    palm = smin(palm, ell(x, (20.5, 0, -2.4), (5.8, 7.6, 2.8)), 1.2)                           # pad
    claws = np.full(len(x), 99.0)
    for base, kn, tip, bend, end in FINGERS:
        f = np.minimum(cone(x, base, kn, 2.7, 2.6), cone(x, kn, tip, 2.6, 2.3))
        palm = smin(palm, smin(f, np.linalg.norm(x - kn, axis=1) - 2.8, 0.6), 1.3)
        claws = np.minimum(claws, smin(cone(x, tip - A(0.6, 0, 0), bend, 1.95, 1.55), cone(x, bend, end, 1.55, 0.55), 0.4))
    return smin(d, palm, 1.4), claws


def arm(x, fine=False):
    d, claws = arm_parts(x)
    if fine:
        bare = 1 - arm_fur(x)
        d = d + 0.035 * bare * np.sin(x[:, 0] * 4.2 + 0.7 * noise(x, 3, 4)) - 0.05 * bare * noise(x, 0.9, 3)
        claws = claws + 0.04 * np.sin(x[:, 1] * 9 + noise(x, 1.5, 2))
    return np.minimum(d, claws)


def arm_fur(x):
    return 1 - step(x[:, 0] + 0.6 * noise(x, 3, 5), 16.6, 18.6)


# =====================================================================================================================
# 2. Colours and fur
# =====================================================================================================================

def coat(x, pale):
    """Velvety cocoa brown, lighter where `pale`"""
    c = mix(rgb("#4A372C"), rgb("#8A6A50"), np.clip(pale, 0, 1))
    c = mix(c, rgb("#33261F"), 0.30 * step(noise(x, 11, 5), -0.4, 1.4))
    return mix(c, rgb("#A07A55"), 0.14 * step(noise(x, 8, 8), -0.2, 1.5))


def head_coat(x):
    q = mirror(x)
    pale = 0.75 * step(13 - q[:, 2], -3, 7) + 0.8 * step(4.5 - np.linalg.norm((q - EYE) * A(1, 1, 1), axis=1), -1.6, 1.0) + 0.5 * step(q[:, 0], 14, 21)
    return coat(x, pale)


def body_coat(x):
    c = coat(x, 0.95 * step(x[:, 0] - 0.35 * np.abs(x[:, 1]) + 1.5 * noise(x, 6, 2), 4, 13))
    return mix(c, rgb("#6A4A30"), 0.7 * step(noise(x, 5, 6) * 4 - x[:, 2], -6, 14))            # soil on the lower half


def arm_coat(x):
    return coat(x, 0.35 * step(x[:, 0], 6, 16))


SKIN, SKIN_DARK = "#DB9384", "#A9594F"


def flesh(x):
    c = mix(rgb(SKIN), rgb(SKIN_DARK), 0.45 * step(noise(x, 2.4, 6), 0.0, 1.2))
    return mix(c, rgb("#EDB09E"), 0.4 * step(noise(x, 1.4, 9), 0.4, 1.2))


def head_skin(x):
    q = mirror(x)
    _, ball, teeth, tongue = head_parts(x)
    c = flesh(x)
    inside = step(1 - ell(q, (21.6, 0, 7.3), (5.0, 3.9, 1.6), axis_rot((0, 1, 0), 10)), 0.2, 1.0)
    c = mix(c, rgb("#5A1D20"), 0.92 * inside)
    c = mix(c, rgb("#7A463C"), 1 - step(ball, 0.2, 1.0))
    c = mix(c, rgb("#C9606A"), step(0.12 - tongue, 0, 0.1))
    ivory = mix(rgb("#F3E8C6"), rgb("#C79B55"), 0.75 * step(q[:, 2], 7.0, 9.6))
    c = mix(c, ivory, step(0.10 - teeth, 0, 0.08))
    eye = mix(rgb("#15100E"), rgb("#4A2A1A"), 0.6 * step((q - EYE) @ unit(A(0.8, 0.5, -0.5)), 1.4, 2.8))
    glint = step(0.62 - np.linalg.norm(q - (EYE + unit(A(0.72, 0.30, 0.62)) * EYE_R), axis=1), 0, 0.12)
    return mix(c, mix(eye, rgb("#FFFFFF"), glint), step(0.10 - ball, 0, 0.08))


def head_rough(x):
    _, ball, teeth, tongue = head_parts(x)
    return np.where(ball < 0.08, 0.07, np.where(teeth < 0.08, 0.28, np.where(tongue < 0.1, 0.3, 0.55)))


def nose_skin(x):
    q = mirror(x)
    c = mix(rgb("#E8727C"), rgb("#B94A56"), 0.5 * step(noise(x, 1.8, 6), 0.1, 1.2) + 0.3 * step(-q[:, 2], 0, 3))
    c = mix(c, rgb("#F6A9A8"), 0.5 * step(q[:, 2], 1.5, 3.6))
    c = mix(flesh(x), c, step(q[:, 0], -2.6, -1.0))
    return mix(c, rgb("#4A1418"), step(0.78 - cone(q, (4.4, 2.7, -0.7), (2.2, 2.0, 0.0), 0, 0.15), 0, 0.4))


def arm_skin(x):
    d, claws = arm_parts(x)
    c = mix(flesh(x), rgb("#6B4630"), 0.55 * step(noise(x, 2.2, 7) * 1.4 + (x[:, 0] - 26) * 0.12, 0.2, 1.4))   # earth on the fingers
    along = step(x[:, 0], 30, 37)
    horn = mix(mix(rgb("#B98F5C"), rgb("#EADBB4"), along), rgb("#5E3E28"), 0.45 * step(noise(x, 1.6, 3), 0.3, 1.1))
    return mix(c, horn, step(d - claws, -0.1, 0.1))


def arm_rough(x):
    d, claws = arm_parts(x)
    return np.where(claws < d, 0.36, 0.60)


ONES, NONE = (lambda x: np.ones(len(x))), (lambda x: np.zeros(len(x)))
# field, box, voxel, triangles, share of rich places, fur mask, coat, skin, skin roughness, way the hair lies, its length, locks
PARTS = {
    "Body": dict(f=body, lo=(-26, -27, -33), hi=(30, 27, 48), vox=0.42, tris=1500, fur=ONES, coat=body_coat, skin=body_coat, rough=lambda x: 0 * x[:, 0] + 0.8,
                 flow=lambda x: np.tile(A(-0.10, 0, -1), (len(x), 1)), long=lambda x: 0 * x[:, 0] + 4.4, locks=30000, rich=NONE, cut=lambda c, n: (c[:, 1] > 0) * 1),
    "Head": dict(f=head, lo=(-23, -23, -32), hi=(33, 23, 31), vox=0.25, tris=3000, fur=head_fur, coat=head_coat, skin=head_skin, rough=head_rough,
                 flow=lambda x: np.stack([-np.ones(len(x)), 0.30 * np.sign(x[:, 1]), -0.35 - 0.05 * np.clip(-x[:, 0], 0, 20)], 1),
                 long=lambda x: 2.0 + 1.9 * step(-x[:, 0], -14, 4), locks=32000,
                 rich=lambda x: step(x[:, 0], 11, 15), cut=lambda c, n: (c[:, 1] > 0) * 1 + (c[:, 0] > 9) * 2),
    "Nose": dict(f=nose, lo=(-9, -7, -6), hi=(8, 7, 6), vox=0.16, tris=420, fur=NONE, coat=nose_skin, skin=nose_skin, rough=lambda x: 0.34 - 0.10 * step(x[:, 0], 2, 5),
                 flow=None, long=None, locks=0, rich=NONE, cut=lambda c, n: (c[:, 1] > 0) * 1),
    "Arm": dict(f=arm, lo=(-10, -18, -11), hi=(45, 18, 11), vox=0.26, tris=1900, fur=arm_fur, coat=arm_coat, skin=arm_skin, rough=arm_rough,
                flow=lambda x: np.tile(A(1, 0, -0.1), (len(x), 1)), long=lambda x: 0 * x[:, 0] + 3.4, locks=15000, rich=lambda x: step(x[:, 0], 17, 20),
                cut=lambda c, n: (c[:, 2] > 0) * 1),
}


def grad(f, x, eps=0.12):
    return np.stack([f(x + e) - f(x - e) for e in np.eye(3) * eps], 1) / (2 * eps)


def locks(p, v, tri):
    """Short dense fur: fine hair and, between it, broad velvety locks. The rat's little roofs, laid on this part."""
    out, k = [], 0
    for count, size in ((int(p["locks"] * 0.80), 0.62), (int(p["locks"] * 0.20), 1.15)):
        a, b, c = v[tri[:, 0]], v[tri[:, 1]], v[tri[:, 2]]
        dens = np.linalg.norm(np.cross(b - a, c - a), axis=1) * p["fur"]((a + b + c) / 3)
        pick = RNG.choice(len(tri), count, p=dens / dens.sum())
        r1, r2 = np.sqrt(RNG.random((count, 1))), RNG.random((count, 1))
        q0 = a[pick] * (1 - r1) + b[pick] * r1 * (1 - r2) + c[pick] * r1 * r2
        n = unit(grad(p["f"], q0, 0.6))
        fl = p["flow"](q0) + 0.38 * np.stack([noise(q0, 7, 3), noise(q0, 7, 6), noise(q0, 7, 8)], 1) + RNG.normal(size=(count, 3)) * 0.10
        fl = unit(fl - (fl * n).sum(1, keepdims=True) * n)
        L = p["long"](q0) * size * RNG.uniform(0.7, 1.25, count)
        W = L * (0.20 if size < 1 else 0.34) * RNG.uniform(0.7, 1.3, count)
        lift = (0.16 + 0.10 * L) * RNG.uniform(0.6, 1.4, count)
        curl = RNG.normal(size=count) * 0.16
        base = p["coat"](q0) * RNG.uniform(0.80, 1.20, (count, 1))
        V, C = [], []
        for t, wide, high, tone in ((0.0, 0.60, 0.15, 0.55), (0.33, 1.0, 0.85, 0.88), (0.70, 0.75, 1.0, 1.12), (1.0, 0.08, 0.7, 1.42)):
            side = unit(np.cross(n, fl))
            q = q0 + fl * (L * t)[:, None] + side * (curl * L * t * t)[:, None]
            g = unit(grad(p["f"], q, 0.6))
            q = q - g * p["f"](q)[:, None]
            for s, up in ((-1, -0.25), (0, 0.16), (1, -0.25)):
                V.append(q + side * (s * W * wide * 0.5)[:, None] + g * (lift * high + up * W * wide)[:, None])
                C.append(base * tone * (1.10 if s == 0 else 0.82))
        quads = np.array([(i, i + 3, i + 4, i + 1) for j in range(3) for i in (j * 3, j * 3 + 1)])
        out.append((np.stack(V, 1).reshape(-1, 3), (np.arange(count)[:, None, None] * 12 + quads[None]).reshape(-1, 4) + k, np.stack(C, 1).reshape(-1, 3)))
        k += count * 12
    return [np.concatenate(z) for z in zip(*out)]


# =====================================================================================================================
# 3. Game meshes: thin the sculpt, unwrap, bake
# =====================================================================================================================

def thin(v, t, tris, rich=None):
    ob = R.make_mesh("thin", v, t)
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = tris / len(t)
    if rich is not None and rich.max() > 0:
        g = ob.vertex_groups.new(name="keep")
        for val in np.unique(rich.round(1)):
            g.add(np.nonzero(rich.round(1) == val)[0].tolist(), float(1 - 0.80 * val), "REPLACE")
        m.vertex_group, m.vertex_group_factor = "keep", 1.0
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    v2, t2 = np.array([q.co for q in me.vertices], float) * 100, np.array([q.vertices for q in me.polygons if len(q.vertices) == 3])
    bpy.data.objects.remove(ob)
    return R.compact(v2, t2)


def low_part(p, v, t):
    a, b = thin(v, t, p["tris"], p["rich"](v))
    for _ in range(3):                                                        # back onto the sculpt, half sunk into the fur
        g = grad(p["f"], a)
        a = a - ((p["f"](a) - 0.35 * p["fur"](a)) / np.maximum((g * g).sum(1), 0.3))[:, None] * g * 0.8
    return a, R.outward(a - a.mean(0), b)


def unwrap(ob, chart, strip=STRIP):
    """Seams where the chart number changes; one packing for the whole sheet"""
    import bmesh
    me = ob.data
    me.uv_layers.new(name="UVMap")
    bm = bmesh.new()
    bm.from_mesh(me)
    for e in bm.edges:
        e.seam = bool(len(e.link_faces) != 2 or chart[e.link_faces[0].index] != chart[e.link_faces[1].index])
    bm.to_mesh(me)
    bm.free()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.004)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.minimize_stretch(iterations=60)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = R.get_uv(me)
    for few, s in (((12, 13), 1.9), ((20, 21), 1.6), ((30, 31), 1.25)):       # face, nose and hands get more pixels than the trunk
        for c in few:
            if not (chart == c).any():
                continue
            m = chart == c
            mid = uv[m].reshape(-1, 2).mean(0)
            uv[m] = mid + (uv[m] - mid) * s
    R.set_uv(me, uv)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=0.006, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    uv = R.get_uv(me)
    uv = uv / max(1.0, uv.max())
    uv[..., 1] = strip + 0.004 + uv[..., 1] * (1 - strip - 0.006)
    R.set_uv(me, uv)
    return uv


def bake(low, highs, tex, reach=(0.016, 0.034)):
    """The rat's bake with a longer reach: this fur stands higher"""
    sc = bpy.context.scene
    print("[MOLE] baking on", R.gpu(sc))
    mat = bpy.data.materials.new("bake_low")
    node = R.nodes(mat)[0]("ShaderNodeTexImage")
    mat.node_tree.nodes.active = node
    low.data.materials.append(mat)
    hm = R.high_material()
    bpy.ops.object.select_all(action="DESELECT")
    for h in highs:
        h.data.materials.append(hm)
        h.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    got = []
    for what, samples in (("col", 16), ("orm", 24), ("nrm", 16)):
        img = bpy.data.images.new("b_" + what, tex, tex, float_buffer=True, alpha=True)
        img.colorspace_settings.name = "Non-Color"
        node.image = img
        sc.cycles.samples = samples
        hm.node_tree.nodes["mode"].inputs[0].default_value = 1.0 if what == "nrm" else 0.0
        hm.node_tree.nodes["pick"].inputs[0].default_value = 1.0 if what == "orm" else 0.0
        bpy.ops.object.bake(type="NORMAL" if what == "nrm" else "EMIT", use_selected_to_active=True, cage_extrusion=reach[0], max_ray_distance=reach[1],
                            margin=8, margin_type="EXTEND", normal_space="TANGENT", normal_g="NEG_Y", use_clear=True)
        a = np.empty(tex * tex * 4, np.float32)
        img.pixels.foreach_get(a)
        got.append(a.reshape(tex, tex, 4).astype(float))
    c, orm, nrm = got
    c[..., :3] *= 0.55 + 0.45 * np.clip(orm[..., :1] * 1.25, 0, 1)
    orm[..., 2] = 0
    R.fill_holes(c, orm, nrm)
    return c, orm, nrm


def save_set(name, c, orm, nrm):
    R.save_png(os.path.join(OUT, f"T_{name}_BC.png"), c, True)
    R.save_png(os.path.join(OUT, f"T_{name}_N.png"), nrm)
    R.save_png(os.path.join(OUT, f"T_{name}_ORM.png"), orm)


def game_material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    m = bpy.data.materials.new(name)
    new, L = R.nodes(m)
    out, b = new("ShaderNodeOutputMaterial"), new("ShaderNodeBsdfPrincipled")
    tex = {}
    for s in ("BC", "N", "ORM"):
        tex[s] = new("ShaderNodeTexImage")
        tex[s].image = bpy.data.images.load(os.path.join(OUT, f"T_{name}_{s}.png"))
        tex[s].image.colorspace_settings.name = "sRGB" if s == "BC" else "Non-Color"
    sep, nm, flip, com, inv = (new("ShaderNode" + k) for k in ("SeparateColor", "NormalMap", "SeparateColor", "CombineColor", "Math"))
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1
    for a, q in ((tex["BC"].outputs[0], b.inputs["Base Color"]), (tex["ORM"].outputs[0], sep.inputs[0]), (sep.outputs[1], b.inputs["Roughness"]),
                 (tex["N"].outputs[0], flip.inputs[0]), (flip.outputs[0], com.inputs[0]), (flip.outputs[1], inv.inputs[1]), (inv.outputs[0], com.inputs[1]),
                 (flip.outputs[2], com.inputs[2]), (com.outputs[0], nm.inputs["Color"]), (nm.outputs[0], b.inputs["Normal"]), (b.outputs[0], out.inputs[0])):
        L(a, q)
    return m


def spikes(p, f, spots):
    """Tufts that break the outline: three sided cones lying in the coat. spots: (place, way, length, width)"""
    V, T, U = [], [], []
    for at, way, long, wide in spots:
        at = A(*at)
        for _ in range(12):
            at = at - unit(grad(f, at[None]))[0] * f(at[None])[0]
        n = unit(grad(f, at[None], 0.6))[0]
        w = unit(unit(A(*way)) + n * 0.55)
        s = unit(np.cross(w, n))
        o = np.cross(s, w)
        k = len(V)
        root = at - w * long * 0.25
        ring = [root + s * wide, root - s * wide, root + o * wide * 0.8]
        belly = [root + w * long * 0.55 + s * wide * 0.75 + n * wide * 0.2, root + w * long * 0.55 - s * wide * 0.75 + n * wide * 0.2, root + w * long * 0.55 + o * wide * 0.9]
        V += ring + belly + [root + w * long * 1.25 - n * long * 0.12]
        for i in range(3):
            j = (i + 1) % 3
            for f3, u3 in (((k + i, k + j, k + 3 + j), ((0.02, 0), (0.12, 0), (0.12, 0.5))), ((k + i, k + 3 + j, k + 3 + i), ((0.02, 0), (0.12, 0.5), (0.02, 0.5))),
                           ((k + 3 + i, k + 3 + j, k + 6), ((0.02, 0.5), (0.12, 0.5), (0.07, 1)))):
                c = np.cross(V[f3[1]] - V[f3[0]], V[f3[2]] - V[f3[0]])
                mid = (V[f3[0]] + V[f3[1]] + V[f3[2]]) / 3 - (root + w * long * 0.5)
                flip = c @ mid < 0
                T.append(f3[::-1] if flip else f3)
                U.append(u3[::-1] if flip else u3)
    U = np.array(U, float)
    U[..., 1] = 0.003 + U[..., 1] * (STRIP - 0.008)
    U[..., 0] *= 3.0
    return np.array(V), np.array(T), U


def both(spots):
    return [q for s in spots for q in (s, ((s[0][0], -s[0][1], s[0][2]), (s[1][0], -s[1][1], s[1][2]), s[2], s[3]))]


TUFTS = {  # a cowlick, and a little ruff under the cheeks
    "Head": [((-1, 0.2, 29), (-0.75, 0.05, 1), 5.2, 0.95), ((1.2, 1.4, 29), (-0.35, 0.30, 1), 4.4, 0.85), ((0.8, -1.5, 29), (-0.45, -0.35, 1), 4.0, 0.85), ((-3.2, 1.6, 28), (-1, 0.25, 0.7), 4.6, 0.95),
             ((-3.6, -1.4, 28), (-1, -0.30, 0.6), 4.2, 0.95)]
    + both([((0, 17.6, 9.5), (-1, 0.15, -0.35), 3.6, 0.9), ((-1, 17.8, 7.4), (-1, 0.15, -0.6), 4.2, 1.0), ((0, 17.4, 5.0), (-0.9, 0.10, -0.9), 3.6, 0.9)]),
}


def whiskers():
    """Three a side, thin blades bent downwards; part of the head"""
    V, T, U = [], [], []
    for s in (1, -1):
        for i in range(3):
            a = A(23.6 - i * 1.3, s * (5.2 + 0.4 * i), 11.8 - 0.8 * i)
            w = unit(A(0.10 - 0.42 * i, s, 0.24 - 0.22 * i))
            pts = [a + w * L + A(0, 0, -0.020 * L * L * 0.5) for L in (0, 5.5, 11.5)]
            for k, up in ((0, A(0, 0, 1)), (1, A(1, 0, 0))):
                b = len(V)
                for q, r in zip(pts, (0.16, 0.12, 0.03)):
                    V += [q + up * r, q - up * r]
                for j in (0, 2):
                    for f in ((b + j, b + j + 1, b + j + 3), (b + j, b + j + 3, b + j + 2)):
                        T += [f, f[::-1]]
                        U += [((0.8, STRIP / 2), (0.82, STRIP / 2), (0.81, STRIP / 2 + 0.004))] * 2
    return np.array(V), np.array(T), np.array(U)


def finished(name, v, t, uv, mat, smooth=60):
    ob = R.make_mesh(name, v, t)
    ob.data.uv_layers.new(name="UVMap")
    R.set_uv(ob.data, uv)
    ob.data.materials.append(game_material(mat))
    ob.data.validate()
    return ob


def lods(name, v, t, uv, extra, mat, ratios):
    """The near mesh with its small parts, then the far ones: the same skin decimated with its uv"""
    def join(v, t, uv, more):
        for a, b, c in more:
            t, uv, v = np.concatenate([t, b + len(v)]), np.concatenate([uv, c]), np.concatenate([v, a])
        return v, t, uv
    obs = [finished(name, *join(v, t, uv, extra), mat)]
    for i, r in enumerate(ratios):
        tmp = finished("tmp", v, t, uv, mat)
        tmp.modifiers.new("d", "DECIMATE").ratio = r
        me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        a, b, c = np.array([q.co for q in me.vertices], float) * 100, np.array([q.vertices for q in me.polygons]), R.get_uv(me)
        bpy.data.objects.remove(tmp)
        obs.append(finished(f"{name}_LOD{i + 1}", *join(a, b, c, extra[:1] if i == 0 else []), mat))
    for ob in obs:
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, ob.name + ".fbx"), use_selection=True, object_types={"MESH"}, axis_forward="-Y", axis_up="Z", mesh_smooth_type="FACE",
                                 use_tspace=False, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_NONE")
    print("[MOLE] %s: %s triangles" % (name, [len(o.data.polygons) for o in obs]))
    return obs


def build_mole():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lows, highs, n = [], [], 0
    for k, (name, p) in enumerate(PARTS.items()):
        v, t = R.surface(lambda x: p["f"](x, True), p["lo"], p["hi"], p["vox"])
        t = R.outward(v - v.mean(0), t)
        a, b = low_part(p, v, t)
        mid = a[b].mean(1)
        lows.append((name, a, b, 10 * k + p["cut"](mid, None)))
        off = A(k * GAP, 0, 0)
        fur = p["fur"](v)
        skin = R.make_mesh("h_" + name, v + off, t)
        R.point_colours(skin, "Col", mix(p["skin"](v), p["coat"](v) * 0.45, step(fur, 0.15, 0.6)))
        R.point_colours(skin, "Mask", np.stack([np.where(fur > 0.4, 0.88, p["rough"](v)), np.clip(1 - fur, 0, 1) * (p["rough"](v) > 0.5) * 0.7, 0 * fur], 1))
        highs.append(skin)
        if p["locks"]:
            sv, sq, sc = locks(p, v, t)
            coat_ = R.make_mesh("f_" + name, sv + off, sq)
            R.point_colours(coat_, "Col", sc)
            g = np.repeat(RNG.uniform(0.74, 0.90, len(sv) // 12), 12)
            R.point_colours(coat_, "Mask", np.stack([g, 0 * g, 0 * g], 1))
            highs.append(coat_)
        print(f"[MOLE] {name}: sculpt {len(t)}, game {len(b)} triangles")
    V = np.concatenate([a + A(k * GAP, 0, 0) for k, (_, a, _, _) in enumerate(lows)])
    sizes = np.cumsum([0] + [len(a) for _, a, _, _ in lows])
    T = np.concatenate([b + s for (_, _, b, _), s in zip(lows, sizes)])
    low = R.make_mesh("low", V, T)
    chart = np.concatenate([c for *_, c in lows])
    uv = unwrap(low, chart)
    c, orm, nrm = bake(low, highs, 1024)
    h = int(1024 * STRIP)
    ramp = np.linspace(0, 1, h)[:, None, None]
    streak = R.flat_noise(h, 512, 90, 2, 5)[..., None] * 0.12
    c[:h, :512, :3] = mix(rgb("#3A2B22"), rgb("#8E6D52"), np.clip(ramp[..., 0] + streak[..., 0], 0, 1))
    c[:h, 512:, :3] = rgb("#1E1714")
    orm[:h, :, :3], nrm[:h, :, :3] = (1, 0.8, 0), (0.5, 0.5, 1)
    save_set("FarmMole", c, orm, nrm)
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.data.orphans_purge()
    at = 0
    for (name, a, b, _), p in zip(lows, PARTS.values()):
        extra = [spikes(p, p["f"], TUFTS[name])] if name in TUFTS else []
        if name == "Head":
            extra.append(whiskers())
        lods("SM_FarmMole_" + name, a, b, uv[at:at + len(b)], extra, "FarmMole", (0.42, 0.13))
        at += len(b)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "mole.blend"))


# =====================================================================================================================
# 4. Molehills
# =====================================================================================================================

CLODS = [(math.radians(a), r, s) for a, r, s in zip(RNG.uniform(0, 360, 46), RNG.uniform(27, 47, 46), RNG.uniform(1.6, 4.4, 46))]


def heap(x, y, hole):
    r = np.hypot(x, y)
    a = np.arctan2(y, x)
    w = 1 + 0.07 * np.sin(3 * a + 1) + 0.05 * np.sin(5 * a + 2.2)
    if hole:
        return np.maximum(18.0 * np.exp(-((r / w - 31) / 10.5) ** 2) - 14 * step(27 - r / w, 0, 9), 7.5) - 29 * step(r / w, 41, 55)   # the field's ground would show in a real pit
    else:
        z = 21 * np.clip(1 - (r / w / 52) ** 2, 0, 1) ** 1.25
    return z - 22 * step(r / w, 42, 55)                                                        # a skirt: the furrows go up and down


def hill(hole):
    def f(x, fine=False):
        z = heap(x[:, 0], x[:, 1], hole)
        k = 1.0 + 0.5 * noise(x * A(1, 1, 0), 9, 4) + 0.35 * noise(x * A(1, 1, 0), 4, 6)
        d = (x[:, 2] - z - k * step(52 - np.hypot(x[:, 0], x[:, 1]), 0, 12)) * 0.72
        for i, (a, r, s) in enumerate(CLODS):
            if not hole:
                r = r * 1.1 - 9
            c = A(math.cos(a) * r, math.sin(a) * r, 0)
            c[2] = heap(c[:1], c[1:2], hole)[0] + 0.55 * s
            near = np.linalg.norm(x - c, axis=1) < s * 2.4
            if near.any():
                d[near] = smin(d[near], ell(x[near], c, (s * 1.15, s, s * 0.85), axis_rot((0.3, 0.2, 1), i * 47)) + 0.20 * s * noise(x[near], s * 0.9, i % 9), 0.6)
        if fine:
            d = d - 0.22 * noise(x, 1.7, 2) - 0.10 * noise(x, 0.8, 5)
        return smax(smax(d, np.hypot(x[:, 0], x[:, 1]) - 54, 1.0), -(x[:, 2] + 19), 1.0)
    return f


def soil(x):
    c = mix(rgb("#5E4A36"), rgb("#423224"), step(noise(x, 6, 3), -0.4, 0.9))
    c = mix(c, rgb("#7C654A"), 0.6 * step(noise(x, 2.2, 7), 0.4, 1.1))
    return mix(c, rgb("#A58A68"), 0.7 * step(noise(x, 1.3, 9), 1.45, 1.6))                          # little stones


def build_hills():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lows, highs = [], []
    for k, (name, hole, tris) in enumerate((("Hill", True, 1700), ("Trail", False, 620))):
        f = hill(hole)
        v, t = R.surface(lambda x: f(x, True), (-57, -57, -22), (57, 57, 30), 0.62)
        t = R.outward(v - A(0, 0, -5), t)
        keep = (v[t][:, :, 2] > -17.5).all(1)                                # no underside
        v, t = R.compact(v, t[keep])
        a, b = thin(v, t, tris)
        lows.append((name, a, b))
        o = R.make_mesh("h_" + name, v + A(k * GAP, 0, 0), t)
        R.point_colours(o, "Col", mix(soil(v), rgb("#130B07"), (0.96 * step(27.5 - np.hypot(v[:, 0], v[:, 1]), 0, 8)) if hole else 0 * v[:, 0]))
        R.point_colours(o, "Mask", np.stack([0.92 + 0 * v[:, 0], 0.35 + 0 * v[:, 0], 0 * v[:, 0]], 1))
        highs.append(o)
    V = np.concatenate([a + A(k * GAP, 0, 0) for k, (_, a, _) in enumerate(lows)])
    T = np.concatenate([lows[0][2], lows[1][2] + len(lows[0][1])])
    low = R.make_mesh("low", V, T)
    uv = unwrap(low, np.repeat([10, 40], [len(b) for *_, b in lows]), strip=0.0)
    save_set("FarmMoleHill", *bake(low, highs, 1024, (0.02, 0.05)))
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.data.orphans_purge()
    at = 0
    for name, a, b in lows:
        lods("SM_FarmMole_" + name, a, b, uv[at:at + len(b)], [], "FarmMoleHill", (0.40, 0.12))
        at += len(b)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "hill.blend"))


# =====================================================================================================================
# 5. Poses, in Unreal's axes and rotators (the same numbers as AFarmMole::TickCosmetics)
# =====================================================================================================================

NECK, SHOULDER, SNOUT = A(4, 0, 36), A(-1, 18.5, 31), A(29.8, 0, 14.4)
# lift, lean (pitch of the whole mole), head (pitch, yaw, roll), arms (pitch, yaw outwards, roll)
POSES = {
    "ortaya cikti": dict(lift=23, lean=0, head=(4, 0, 0), arm=(100, 4, -35), loot=True),
    "bakiniyor": dict(lift=23, lean=0, head=(10, 42, 0), arm=(100, 4, -35), loot=True),
    "kaciyor": dict(lift=-3, lean=-74, head=(58, 0, 0), arm=(34, 38, 12), loot=False),
    "yakalandi": dict(lift=4, lean=6, head=(-8, 16, 22), arm=(-28, 34, 10), loot=False),
    "kaziyor A": dict(lift=6, lean=-22, head=(-10, 0, 0), arm=(18, 10, 0), loot=True),
    "kaziyor B": dict(lift=0, lean=-30, head=(-26, 0, 0), arm=(-42, 16, 0), loot=True),
}


def ue(pitch, yaw, roll):
    """FRotationMatrix as a column matrix"""
    p, y, r = (math.radians(a) for a in (pitch, yaw, roll))
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, cp * sy, sp], [sr * sp * cy - cr * sy, sr * sp * sy + cr * cy, -sr * cp], [-(cr * sp * cy + sr * sy), cy * sr - cr * sp * sy, cr * cp]]).T


def place(meshes, pose, x0=0.0):
    """meshes: part name -> mesh data, in Blender's axes (Unreal's Y turned round)"""
    F = np.diag([1.0, -1.0, 1.0])
    B, b = ue(pose["lean"], 0, 0), A(0, 0, pose["lift"])
    pitch, yaw, roll = pose["arm"]
    H, h = B @ ue(*pose["head"]), b + B @ NECK
    todo = [("Body", B, b, 1), ("Head", H, h, 1), ("Nose", H, h + H @ SNOUT, 1)]
    todo += [("Arm", B @ ue(pitch, yaw * s, roll * s), b + B @ (SHOULDER * A(1, s, 1)), s) for s in (1, -1)]
    if "Hill" in meshes:
        todo.append(("Hill", np.eye(3), A(0, 0, 0), 1))
    out = []
    for name, rot, at, s in todo:
        ob = bpy.data.objects.new(name, meshes[name])
        bpy.context.scene.collection.objects.link(ob)
        m = F @ rot @ np.diag([1.0, -s if name == "Arm" else 1.0, 1.0]) @ F                    # the arm mesh is the left one (-Y in Unreal)
        ob.matrix_world = Matrix.Translation((F @ at + A(0, x0, 0)) / 100) @ Matrix(m.tolist()).to_4x4()
        out.append(ob)
    if pose["loot"] and "Loot" in meshes:
        ob = bpy.data.objects.new("Loot", meshes["Loot"])
        bpy.context.scene.collection.objects.link(ob)
        ob.location = (-0.12, x0 / 100, 0.92 - (0.10 if pose["lift"] < 10 else 0))
        out.append(ob)
    return out


def sheet(name, meshes):
    R.stage_lights()
    bpy.data.objects.remove(bpy.data.objects["floor"])
    f = R.make_mesh("ground", np.array([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)], float) if "Hill" not in meshes else
                    np.array([(x, y, 0) for x, y in ((-400, -400), (400, -400), (400, -35), (-400, -35), (-400, 35), (400, 35), (400, 400), (-400, 400), (-35, -35), (-35, 35), (35, -35), (35, 35))], float),
                    [(0, 1, 2, 3)] if "Hill" not in meshes else [(0, 1, 2, 3), (4, 5, 6, 7), (3, 8, 9, 4), (10, 2, 5, 11)])
    m = bpy.data.materials.new("ground")
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.13, 0.075, 0.04, 1)
    f.data.materials.append(m)
    lo = bpy.data.meshes.new("loot")
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, segments=16, radius1=0.05, radius2=0.09, depth=0.5, cap_ends=True, matrix=Matrix.Translation((0, 0, 0.25)))
    bm.to_mesh(lo)
    bm.free()
    g = bpy.data.materials.new("lootm")
    g.use_nodes = True
    next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.12, 0.45, 0.10, 1)
    lo.materials.append(g)
    meshes = dict(meshes, Loot=lo)
    s, rows = (520, 520), [[], [], []]
    for i, pose in enumerate(POSES.values()):
        obs = place(meshes, pose)
        rows[i // 3].append(R.shot((175, -105, 95), (4, 0, 48), 42, s))
        if i in (0, 2, 4):
            rows[2].append(R.shot(((40, -200, 80), 0, (150, 60, 90), 0, (95, 95, 150))[i], (4, 0, 48 if i != 2 else 20), 42, s))
        for o in obs:
            bpy.data.objects.remove(o)
    place(meshes, POSES["ortaya cikti"])
    R.save_sheet(name, rows)
    R.save_sheet(name + "_yuz", [[R.shot((120, -52, 78), (16, 0, 66), 62, (780, 700)), R.shot((130, 0, 60), (16, 0, 64), 62, (780, 700))]])


def clay():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    meshes = {}
    for name, p in PARTS.items():
        v, t = R.surface(lambda x: p["f"](x, True), p["lo"], p["hi"], p["vox"] * 1.6)
        o = R.make_mesh(name, v, R.outward(v - v.mean(0), t))
        R.point_colours(o, "Col", mix(p["skin"](v), p["coat"](v), step(p["fur"](v), 0.3, 0.6)))
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        nt = m.node_tree
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = "Col"
        b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        nt.links.new(a.outputs["Color"], b.inputs["Base Color"])
        o.data.materials.append(m)
        meshes[name] = o.data
        bpy.data.objects.remove(o)
    sheet("mole_clay", meshes)


def look():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "mole.blend"))
    with bpy.data.libraries.load(os.path.join(OUT, "hill.blend")) as (src, dst):
        dst.meshes = [m for m in src.meshes if m == "SM_FarmMole_Hill"]
    meshes = {n: bpy.data.objects["SM_FarmMole_" + n].data for n in PARTS}
    meshes["Hill"] = dst.meshes[0]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sheet("mole_look", meshes)


if __name__ == "__main__":
    words = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for w in words or ["mesh", "mound", "look"]:
        {"clay": clay, "mesh": build_mole, "mound": build_hills, "look": look}[w]()
