"""G-41: shared tools of two mine creatures, the stone crab (build_mine_crab_g41.py) and the cave bat (build_mine_bat_g41.py).

Units are centimetres (scene unit scale 0.01, so the FBX holds no scale at all); the creatures face +X, Z up, root at the origin.
  mesh     implicit surfaces (numpy + OpenVDB) -> detailed mesh -> reduced mesh -> one 1024 texture set (BC, N, ORE)
           ORE = R ambient occlusion, G roughness, B eye glint. Saved in Work/g41/<Name>_mesh.blend
  anim     rig, clips (posed by code: planted legs through IK, springs for follow-through), FBX files
  preview  contact sheets from the real rig and the baked textures (with anim)

Run: blender -b --factory-startup -P Tools/Blender/build_mine_crabbat_g41.py -- crab|bat [mesh] [anim] [preview]
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
WORK = os.path.join(HERE, "Work", "g41")
ROCK_BC = os.path.join(ROOT, "SourceArt", "Art", "MainIsland", "Mine", "Textures", "T_Mine_Rock_BC.png")
FPS, SIZE = 30, 1024
X, Y, Z = np.eye(3)
os.makedirs(WORK, exist_ok=True)


# =====================================================================================================================
# 1. Small maths: noise, distance fields, rotations, timelines
# =====================================================================================================================
def A(*v):
    return np.array(v, float)


def unit(v):
    v = np.asarray(v, float)
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def step(x, lo, hi):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def srgb(h):
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def hash3(q, seed=0):
    q = q.astype(np.int64)
    h = (q[..., 0] * 73856093 ^ q[..., 1] * 19349663 ^ q[..., 2] * 83492791 ^ (seed * 2654435 + 977)) & 0xFFFFFFFF
    h = ((h ^ (h >> 15)) * 2246822519) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 3266489917) & 0xFFFFFFFF
    return (h ^ (h >> 16)) / 4294967296.0


def noise(p, seed=0):
    """Smooth value noise, -1..1"""
    p = np.asarray(p, float)
    i = np.floor(p)
    f = p - i
    f = f * f * (3 - 2 * f)
    out = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                w = (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2])
                out = out + w * hash3(i + (a, b, c), seed)
    return out * 2 - 1


def noise3(p, seed=0):
    return np.stack([noise(p + 5.3 * i, seed + i) for i in range(3)], 1)


def fbm(p, octaves=4, seed=0):
    return sum(noise(p * 2.03 ** o, seed + o) * 0.5 ** o for o in range(octaves))


def worley(p, seed=0):
    """Distance to the nearest and the second nearest cell point and a random number of the nearest cell"""
    i = np.floor(p)
    f1, f2, cid = np.full(len(p), 9.0), np.full(len(p), 9.0), np.zeros(len(p))
    for o in np.stack(np.meshgrid(*[(-1, 0, 1)] * 3, indexing="ij"), -1).reshape(-1, 3):
        c = i + o
        d = np.sqrt(sum((c[:, k] + hash3(c, seed + 11 * (k + 1)) - p[:, k]) ** 2 for k in range(3)))
        nearer = d < f1
        f2 = np.where(nearer, f1, np.minimum(f2, d))
        cid = np.where(nearer, hash3(c, seed + 77), cid)
        f1 = np.where(nearer, d, f1)
    return f1, f2, cid


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0.0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def smax(a, b, k):
    return -smin(-a, -b, k)


def join(*parts, k=1.0):
    d = parts[0]
    for p in parts[1:]:
        d = smin(d, p, k)
    return d


def cone(x, a, b, ra, rb):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab, ap = b - a, x - a
    t = np.clip(ap @ ab / max(float(ab @ ab), 1e-9), 0, 1)
    return np.linalg.norm(ap - t[:, None] * ab, axis=1) - (ra + (rb - ra) * t)


def tube(x, pts, radii, k=0.6):
    return join(*[cone(x, pts[i], pts[i + 1], radii[i], radii[i + 1]) for i in range(len(pts) - 1)], k=k)


def blob(x, c, r, turn=None):
    """Ellipsoid (good distance near the surface)"""
    q = x - np.asarray(c, float)
    if turn is not None:
        q = q @ turn
    r = np.broadcast_to(np.asarray(r, float), 3)
    k0 = np.linalg.norm(q / r, axis=1)
    k1 = np.linalg.norm(q / (r * r), axis=1)
    return np.where(k0 < 1e-3, -r.min(), k0 * (k0 - 1) / np.maximum(k1, 1e-6))


def rot(axis, deg):
    a, n = math.radians(float(deg)), unit(axis)
    k = np.array([(0, -n[2], n[1]), (n[2], 0, -n[0]), (-n[1], n[0], 0)])
    return np.eye(3) + math.sin(a) * k + (1 - math.cos(a)) * k @ k


def euler(roll=0, pitch=0, yaw=0):
    """roll about +X (left side up), pitch nose UP, yaw to the left (degrees)"""
    return rot(Z, yaw) @ rot(Y, -pitch) @ rot(X, roll)


def frame(d, up):
    d = unit(d)
    s = unit(np.cross(up, d))
    return np.stack([d, s, np.cross(d, s)], 1)


def aim(a, b):
    """The smallest turn that takes direction a to direction b"""
    a, b = unit(a), unit(b)
    c = np.cross(a, b)
    s = np.linalg.norm(c)
    if s < 1e-6:
        return np.eye(3) if a @ b > 0 else rot(np.cross(a, (0.3, 0.5, 0.8)), 180)
    return rot(c, math.degrees(math.atan2(s, a @ b)))


def blend_rot(a, b, t):
    q, r = Matrix(np.asarray(a).tolist()).to_quaternion(), Matrix(np.asarray(b).tolist()).to_quaternion()
    return np.array(q.slerp(r, min(max(float(t), 0.0), 1.0)).to_matrix())


def ease(t, kind):
    return {"l": t, "s": t * t * (3 - 2 * t), "i": t ** 2.5, "o": 1 - (1 - t) ** 2.5,
            "b": 1 + 2.7 * (t - 1) ** 3 + 1.7 * (t - 1) ** 2}[kind]


def tl(f, *keys):
    """Value at frame f of keys (frame, value[, ease into this key]); ease: s smooth, i speeding up, o slowing down, b overshoot"""
    if f <= keys[0][0]:
        return np.asarray(keys[0][1], float)
    for a, b in zip(keys, keys[1:]):
        if f <= b[0]:
            t = ease((f - a[0]) / (b[0] - a[0]), b[2] if len(b) > 2 else "s")
            return np.asarray(a[1], float) * (1 - t) + np.asarray(b[1], float) * t
    return np.asarray(keys[-1][1], float)


def spring(target, hz, damp=0.35, loop=False):
    """Follow-through: a mass on a spring chasing the target, one value (or vector) per frame"""
    tg = np.asarray(target, float)
    n, w, sub = len(tg), 2 * math.pi * hz, 8
    x, v, out = np.array(tg[0]), np.zeros_like(tg[0]), []
    rounds = 8 if loop else 1
    for i in range(n * rounds):
        goal = tg[i % n]
        for _ in range(sub):
            v = v + (w * w * (goal - x) - 2 * damp * w * v) / (FPS * sub)
            x = x + v / (FPS * sub)
        if i >= n * (rounds - 1):
            out.append(np.array(x))
    return np.array(out)


# =====================================================================================================================
# 2. Mesh building and bake
# =====================================================================================================================
def surface(field, lo, hi, voxel):
    """Iso-surface of the field; only the blocks near the skin are evaluated at full resolution"""
    import openvdb
    lo, hi = np.array(lo, float), np.array(hi, float)
    c = voxel * 4
    n = np.ceil((hi - lo) / c).astype(int) + 1
    ijk = np.stack(np.meshgrid(*[np.arange(v) for v in n], indexing="ij"), -1).reshape(-1, 3)
    val = field(lo + ijk * c)
    near = np.abs(val) < c * 2.2
    m = n * 4
    grid = np.repeat(np.repeat(np.repeat(np.sign(val.reshape(n)) * voxel * 3, 4, 0), 4, 1), 4, 2).astype(np.float32)
    off = np.stack(np.meshgrid(*[np.arange(-2, 2)] * 3, indexing="ij"), -1).reshape(-1, 3)
    fine = (ijk[near][:, None] * 4 + off[None]).reshape(-1, 3)
    fine = fine[((fine >= 0) & (fine < m)).all(1)]
    grid = np.roll(grid, (-2, -2, -2), (0, 1, 2))
    grid[-2:], grid[:, -2:], grid[:, :, -2:] = voxel * 3, voxel * 3, voxel * 3
    vals = np.concatenate([field(lo + part * voxel) for part in np.array_split(fine, max(1, len(fine) // 300000))])
    grid[fine[:, 0], fine[:, 1], fine[:, 2]] = np.clip(vals, -voxel * 3, voxel * 3)
    g = openvdb.FloatGrid(voxel * 3)
    g.copyFromArray(grid)
    v, t, q = g.convertToPolygons(0.0, 0.0)
    tri = np.concatenate(([t] if len(t) else []) + [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]).astype(np.int64)
    v = lo + v * voxel
    p = v[tri]
    if np.einsum("ij,ij->i", p[:, 0], np.cross(p[:, 1], p[:, 2])).sum() < 0:
        tri = tri[:, ::-1]
    return v, tri


def normals(v, tri):
    n = np.zeros_like(v)
    f = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]])
    for k in range(3):
        for a in range(3):
            n[:, a] += np.bincount(tri[:, k], f[:, a], len(v))
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def mesh_from(name, v, faces, attrs=None, uv=None):
    me = bpy.data.meshes.new(name)
    faces = np.asarray(faces)
    k = faces.shape[1]
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", np.asarray(v, np.float32).ravel())
    me.loops.add(faces.size)
    me.loops.foreach_set("vertex_index", faces.ravel().astype(np.int32))
    me.polygons.add(len(faces))
    me.polygons.foreach_set("loop_start", np.arange(0, faces.size, k, dtype=np.int32))
    for n, a in (attrs or {}).items():
        a = np.asarray(a, np.float32)
        if a.shape[1] == 4:
            me.attributes.new(n, "FLOAT_COLOR", "POINT").data.foreach_set("color", a.ravel())
        else:
            me.attributes.new(n, "FLOAT_VECTOR", "POINT").data.foreach_set("vector", a.ravel())
    if uv is not None:
        me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    me.update(calc_edges=True)
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def arrays(ob):
    """Vertices, triangles and UVs (per corner) of an object with its modifiers applied"""
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    v, t, lo = np.zeros(len(me.vertices) * 3), np.zeros(n * 3, np.int32), np.zeros(n * 3, np.int32)
    me.vertices.foreach_get("co", v)
    me.loop_triangles.foreach_get("vertices", t)
    me.loop_triangles.foreach_get("loops", lo)
    uv = None
    if me.uv_layers:
        u = np.zeros(len(me.loops) * 2)
        me.uv_layers[0].data.foreach_get("uv", u)
        uv = u.reshape(-1, 2)[lo].reshape(-1, 3, 2)
    bpy.data.meshes.remove(me)
    return v.reshape(-1, 3), t.reshape(-1, 3).astype(np.int64), uv


def reduced(v, tri, count, uv=None):
    ob = mesh_from("tmp", v, tri, uv=None if uv is None else uv.reshape(-1, 2))
    m = ob.modifiers.new("d", "DECIMATE")
    m.ratio = min(1.0, count / len(tri))
    m.use_collapse_triangulate = True
    out = arrays(ob)
    bpy.data.objects.remove(ob)
    return out


class Part:
    """One sculpted piece: detailed mesh with colours, a light mesh, and its share of the texture"""

    def __init__(self, name, v, tri, col, rough=0.8, count=200, share=1.0, rock=0.0, fur=0.0, glow=0.0, low=None, flow=None, uv=None):
        n = len(v)
        full = lambda a: np.broadcast_to(np.asarray(a, float), n)  # noqa: E731
        self.name, self.v, self.tri, self.share, self.uv = name, v, tri, share, uv
        self.col = np.concatenate([np.broadcast_to(col, (n, 3)), np.ones((n, 1))], 1)
        self.msk = np.stack([full(rock), full(rough), full(glow), full(fur)], 1)
        self.flow = v if flow is None else flow
        self.low = low if low is not None else reduced(v, tri, count)[:2]


def nodes_for_bake():
    """Colour, occlusion/roughness/glint and fine bumps of the detailed meshes; returns a function that picks what is output"""
    m = bpy.data.materials.new("Bake")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()

    def node(kind, **kw):
        n = t.nodes.new("ShaderNode" + kind)
        ins = kw.pop("ins", {})
        for k, v in kw.items():
            setattr(n, k, v)
        for k, v in ins.items():
            if isinstance(v, bpy.types.NodeSocket):
                t.links.new(v, n.inputs[k])
            else:
                n.inputs[k].default_value = v
        return n

    def math_(op, a, b=0.0, c=0.0, clamp=False):
        return node("Math", operation=op, use_clamp=clamp, ins={0: a, 1: b, 2: c}).outputs[0]

    def mix(fac, a, b, how="MIX"):
        return node("MixRGB", blend_type=how, ins={0: fac, 1: a, 2: b}).outputs[0]

    grey = lambda s: node("CombineColor", ins={0: s, 1: s, 2: s}).outputs[0]  # noqa: E731
    col = node("Attribute", attribute_name="Col").outputs["Color"]
    msk = node("Attribute", attribute_name="Msk")
    sep = node("SeparateColor", ins={0: msk.outputs["Color"]})
    rock, rough, glow, fur = sep.outputs[0], sep.outputs[1], sep.outputs[2], msk.outputs["Alpha"]
    p = node("Attribute", attribute_name="Spot").outputs["Vector"]
    flow = node("Attribute", attribute_name="Strand").outputs["Vector"]
    # the mine's own rock picture, from three sides
    img = node("TexImage", projection="BOX", projection_blend=0.25, interpolation="Cubic", image=bpy.data.images.load(ROCK_BC),
               ins={"Vector": node("VectorMath", operation="SCALE", ins={0: p, "Scale": 1 / 170.0}).outputs[0]}).outputs["Color"]
    img_h = node("RGBToBW", ins={0: img}).outputs[0]
    mottle = node("TexNoise", ins={"Vector": p, "Scale": 0.35, "Detail": 6.0}).outputs[0]
    blotch = node("MapRange", ins={0: mottle, 1: 0.36, 2: 0.64}).outputs[0]
    grain = node("TexNoise", ins={"Vector": p, "Scale": 2.2, "Detail": 5.0}).outputs[0]
    pits = node("TexVoronoi", ins={"Vector": p, "Scale": 1.1}).outputs[0]
    hairs = node("TexNoise", ins={"Vector": flow, "Scale": 1.0, "Detail": 4.0, "Roughness": 0.65}).outputs[0]
    ao = node("AmbientOcclusion", samples=16, only_local=True, ins={"Distance": 9.0}).outputs["AO"]

    v = math_("MULTIPLY_ADD", blotch, 0.85, 0.55)
    v = math_("MULTIPLY", v, math_("MULTIPLY_ADD", grain, 0.5, 0.75))
    plain = mix(1.0, col, grey(v), "MULTIPLY")
    strand = node("MapRange", ins={0: hairs, 1: 0.33, 2: 0.67}).outputs[0]
    hair = mix(1.0, col, grey(math_("MULTIPLY_ADD", strand, 1.15, 0.38)), "MULTIPLY")
    bright = mix(1.0, img, (1.55, 1.55, 1.55, 1), "MULTIPLY")
    stone = mix(1.0, col, bright, "MULTIPLY")
    c = mix(rock, mix(fur, plain, hair), stone)
    c = mix(glow, mix(1.0, c, grey(math_("MULTIPLY_ADD", ao, 0.55, 0.45)), "MULTIPLY"), col)
    orm = node("CombineColor", ins={0: ao, 1: math_("ADD", rough, math_("MULTIPLY_ADD", grain, 0.16, -0.08), clamp=True), 2: glow}).outputs[0]
    h_plain = math_("ADD", math_("MULTIPLY", grain, 0.10), math_("MULTIPLY", pits, 0.10))
    h_rock = math_("ADD", math_("MULTIPLY", img_h, 1.5), math_("MULTIPLY", grain, 0.22))
    h = math_("ADD", math_("MULTIPLY", h_plain, math_("SUBTRACT", 1.0, fur)), math_("MULTIPLY", hairs, math_("MULTIPLY", fur, 0.55)))
    h = math_("ADD", math_("MULTIPLY", h, math_("SUBTRACT", 1.0, rock)), math_("MULTIPLY", h_rock, rock))
    h = math_("MULTIPLY", h, math_("SUBTRACT", 1.0, glow))
    bump = node("Bump", ins={"Strength": 1.0, "Distance": 1.0, "Height": h}).outputs[0]
    out = node("OutputMaterial")
    pick = {"BC": node("Emission", ins={0: c}), "ORE": node("Emission", ins={0: orm}), "N": node("BsdfDiffuse", ins={"Normal": bump})}

    def choose(which):
        t.links.new(pick[which].outputs[0], out.inputs[0])
    return m, choose


def select(obs, active=None):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or obs[0]


def bake(parts, name, extrude=1.0):
    """Unwraps the light meshes into one square and bakes; fills part.low_uv. Parts stand far apart, so none catches another."""
    sc = bpy.context.scene
    mat, choose = nodes_for_bake()
    highs, lows = [], []
    for i, p in enumerate(parts):
        shift = A(200.0 * (i % 5), 200.0 * (i // 5), 0)
        hi = mesh_from(p.name + "_hi", p.v + shift, p.tri, {"Col": p.col, "Msk": p.msk, "Spot": p.v, "Strand": p.flow})
        hi.data.materials.append(mat)
        highs.append(hi)
        lows.append(mesh_from(p.name, p.low[0] + shift, p.low[1], uv=None if p.uv is None else p.uv.reshape(-1, 2)))
    for p, lo in zip(parts, lows):
        if p.uv is None:
            select([lo])
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_all(action="SELECT")
            bpy.ops.uv.smart_project(angle_limit=math.radians(72), island_margin=0.0)
            bpy.ops.object.mode_set(mode="OBJECT")
        # the same number of picture points per square centimetre, times the part's share
        v, t, uv = arrays(lo)
        area = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1).sum()
        a, b = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        k = math.sqrt(area / max(np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum(), 1e-9)) * p.share * 0.002
        u = np.zeros(len(lo.data.loops) * 2, np.float32)
        lo.data.uv_layers[0].data.foreach_get("uv", u)
        lo.data.uv_layers[0].data.foreach_set("uv", u * np.float32(k))
    select(lows)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method="FRACTION", margin=0.003, shape_method="CONCAVE")
    bpy.ops.object.mode_set(mode="OBJECT")
    full = 0
    for p, lo in zip(parts, lows):
        p.low_uv = arrays(lo)[2]
        a, b = p.low_uv[:, 1] - p.low_uv[:, 0], p.low_uv[:, 2] - p.low_uv[:, 0]
        full += np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2
    print("[UV] %s: %.0f%% of the square used" % (name, full * 100))

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"                                                        # a few seconds; the GPU is shared with the editor
    lm = bpy.data.materials.new("Target")
    lm.use_nodes = True
    tex = lm.node_tree.nodes.new("ShaderNodeTexImage")
    lm.node_tree.nodes.active = tex
    for lo in lows:
        lo.data.materials.append(lm)
    b = sc.render.bake
    b.use_selected_to_active, b.cage_extrusion, b.max_ray_distance = True, extrude, extrude * 2.5
    b.margin, b.margin_type, b.normal_g = 8, "EXTEND", "NEG_Y"
    select(lows)
    bpy.ops.object.join()
    target = bpy.context.view_layer.objects.active
    for kind, spp in (("BC", 12), ("N", 6), ("ORE", 12)):
        choose(kind)
        im = bpy.data.images.new("T_%s_%s" % (name, kind), SIZE, SIZE, alpha=False, is_data=kind != "BC")
        tex.image = im
        sc.cycles.samples = spp
        select(highs + [target], target)
        bpy.ops.object.bake(type="NORMAL" if kind == "N" else "EMIT")
        im.filepath_raw = os.path.join(WORK, im.name + ".png")
        im.file_format = "PNG"
        im.save()
    for o in highs + [target]:
        bpy.data.objects.remove(o)


def game_material(name):
    """The baked textures as they will look in the game (preview only; the FBX just carries the slot name)"""
    m = bpy.data.materials.new("Preview_" + name)
    m.use_nodes = True
    t = m.node_tree
    bsdf = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    pic = {}
    for k in ("BC", "N", "ORE"):
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(WORK, "T_%s_%s.png" % (name, k)))
        n.image.colorspace_settings.name = "sRGB" if k == "BC" else "Non-Color"
        pic[k] = n.outputs[0]
    t.links.new(pic["BC"], bsdf.inputs["Base Color"])
    sep = t.nodes.new("ShaderNodeSeparateColor")
    t.links.new(pic["ORE"], sep.inputs[0])
    t.links.new(sep.outputs[1], bsdf.inputs["Roughness"])
    # green was baked the Unreal way round
    s2, c2, inv = t.nodes.new("ShaderNodeSeparateColor"), t.nodes.new("ShaderNodeCombineColor"), t.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    t.links.new(pic["N"], s2.inputs[0])
    t.links.new(s2.outputs[1], inv.inputs[1])
    t.links.new(s2.outputs[0], c2.inputs[0])
    t.links.new(inv.outputs[0], c2.inputs[1])
    t.links.new(s2.outputs[2], c2.inputs[2])
    nm = t.nodes.new("ShaderNodeNormalMap")
    t.links.new(c2.outputs[0], nm.inputs["Color"])
    t.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    mul = t.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = 1.2
    t.links.new(sep.outputs[2], mul.inputs[0])
    t.links.new(pic["BC"], bsdf.inputs["Emission Color"])
    t.links.new(mul.outputs[0], bsdf.inputs["Emission Strength"])
    return m


# =====================================================================================================================
# 3. Rig, clips, export, pictures
# =====================================================================================================================
class Rig:
    """Bones as (name, parent, head, tail). A pose is a dict: bone -> (turn 3x3, shift, scale), all in the axes of the rest pose."""

    def __init__(self, bones):
        self.bones = [(n, p, np.asarray(h, float), np.asarray(t, float)) for n, p, h, t in bones]
        self.head = {n: h for n, p, h, t in self.bones}
        self.tail = {n: t for n, p, h, t in self.bones}
        self.last = {}

    def solve(self, pose):
        """Where each bone takes the points of the rest pose (4x4)"""
        d = {}
        for n, p, h, _ in self.bones:
            r, s, k = pose.get(n, (np.eye(3), np.zeros(3), 1.0))
            m = np.eye(4)
            m[:3, :3] = np.asarray(r) * k
            m[:3, 3] = h + s - m[:3, :3] @ h
            d[n] = (d[p] if p else np.eye(4)) @ m
        return d

    def build(self):
        data = bpy.data.armatures.new("Armature")
        ob = bpy.data.objects.new("Armature", data)
        bpy.context.scene.collection.objects.link(ob)
        select([ob])
        bpy.ops.object.mode_set(mode="EDIT")
        for n, p, h, t in self.bones:
            b = data.edit_bones.new(n)
            b.head, b.tail = h, t
            if p:
                b.parent = data.edit_bones[p]
        bpy.ops.object.mode_set(mode="OBJECT")
        self.ob = ob
        self.rest = {b.name: np.array(b.matrix_local) for b in data.bones}
        return ob

    def key(self, pose, at):
        d = self.solve(pose)
        world = {n: d[n] @ self.rest[n] for n in d}
        for n, p, _, _ in self.bones:
            a = np.linalg.inv(self.rest[p]) @ self.rest[n] if p else self.rest[n]
            b = np.linalg.inv(world[p]) @ world[n] if p else world[n]
            pb = self.ob.pose.bones[n]
            loc, q, sc = Matrix((np.linalg.inv(a) @ b).tolist()).decompose()
            pb.rotation_mode = "QUATERNION"
            if n in self.last and self.last[n].dot(q) < 0:
                q.negate()
            self.last[n] = q.copy()
            pb.location, pb.rotation_quaternion, pb.scale = loc, q, sc
            for ch in ("location", "rotation_quaternion", "scale"):
                pb.keyframe_insert(ch, frame=at)

    def clip(self, name, poses):
        """Keys every frame of the clip on the rig as its own action"""
        self.ob.animation_data_clear()
        self.last = {}
        for i, p in enumerate(poses):
            self.key(p, i)
        act = self.ob.animation_data.action
        act.name = name
        act.use_fake_user = True
        return act


def assemble(name, instances, lod=1.0):
    """One skinned mesh from (part, place 4x4, weights) pieces; weights: bone name or a function of the points -> {bone: weight}"""
    vs, fs, us, groups, at = [], [], [], {}, 0
    for p, m, w in instances:
        v, t, uv = p.low[0], p.low[1], p.low_uv
        if lod < 1:
            v, t, uv = reduced(v, t, max(10, int(len(t) * lod)), uv)
        rest = v
        v = v @ m[:3, :3].T + m[:3, 3]
        if np.linalg.det(m[:3, :3]) < 0:
            t, uv = t[:, ::-1], uv[:, ::-1]
        w = {w: np.ones(len(v))} if isinstance(w, str) else w(rest)
        total = sum(w.values())
        for b, x in w.items():
            groups.setdefault(b, []).append((at, x / total))
        vs.append(v)
        fs.append(t + at)
        us.append(uv)
        at += len(v)
    ob = mesh_from(name, np.concatenate(vs), np.concatenate(fs), uv=np.concatenate(us).reshape(-1, 2))
    for b, lst in groups.items():
        g = ob.vertex_groups.new(name=b)
        for start, x in lst:
            for i in np.nonzero(x > 0.004)[0]:
                g.add([int(start + i)], float(x[i]), "REPLACE")
    return ob


def fbx(path, obs, anim=False):
    select(obs)
    bpy.ops.export_scene.fbx(
        filepath=path, use_selection=True, object_types={"ARMATURE"} if anim else {"ARMATURE", "MESH"}, add_leaf_bones=False,
        bake_anim=anim, bake_anim_use_all_bones=True, bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
        bake_anim_force_startend_keying=True, bake_anim_step=1.0, bake_anim_simplify_factor=0.0, mesh_smooth_type="FACE",
        axis_forward="-Y", axis_up="Z", apply_unit_scale=True, apply_scale_options="FBX_SCALE_NONE", path_mode="STRIP")


def scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.unit_settings.system, sc.unit_settings.scale_length = "METRIC", 0.01
    sc.render.fps = FPS
    return sc


def picture(path, tiles, middle, span, res=(1500, 1000), floor=True, look=28):
    """Contact sheet in one render: tiles = rows of (frozen mesh, yaw in degrees); span = width and height of a tile in cm"""
    sc = bpy.context.scene
    w, h = span
    made = []
    cols, rows = max(len(r) for r in tiles), len(tiles)
    tilt = math.radians(90 - look)
    for j, row in enumerate(tiles):
        for i, (ob, yaw) in enumerate(row):
            ob.matrix_world = Matrix.Translation((i * w, -j * h / math.sin(math.radians(look)), 0)) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
            made.append(ob)
    if floor:
        fm = bpy.data.materials.new("Floor")
        fm.use_nodes = True
        next(n for n in fm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.16, 0.14, 0.12, 1)
        fl = mesh_from("Floor", A((-3000, -3000, 0), (3000, -3000, 0), (3000, 3000, 0), (-3000, 3000, 0)), [(0, 1, 2, 3)])
        fl.data.materials.append(fm)
        made.append(fl)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.clip_end = "ORTHO", 20000
    cam.data.ortho_scale = max(cols * w, rows * h * res[0] / res[1])
    cam.matrix_world = Matrix.Translation(((cols - 1) * w / 2, -(rows - 1) * h / math.sin(math.radians(look)) / 2, middle)) @ \
        Matrix.Rotation(tilt, 4, "X") @ Matrix.Translation((0, 0, 3000))
    for rxz, e in (((50, 0, 35), 3.4), ((60, 0, -70), 0.9), ((40, 0, 170), 1.2)):
        s = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN"))
        s.data.energy, s.data.angle = e, 0.15
        s.rotation_euler = [math.radians(v) for v in rxz]
        sc.collection.objects.link(s)
        made.append(s)
    sc.world = bpy.data.worlds.new("W")
    sc.world.use_nodes = True
    bg = next((n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"), None)
    if bg:
        bg.inputs[0].default_value, bg.inputs[1].default_value = (0.5, 0.55, 0.65, 1), 0.35
    sc.camera = cam
    sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 16
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = "Standard"
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    for o in made + [cam]:
        bpy.data.objects.remove(o)


def frozen(ob, act, f):
    """The skinned mesh as it stands at a frame of a clip"""
    arm = ob.parent
    if act is None:
        arm.animation_data_clear()
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix()
    else:
        arm.animation_data_create()
        arm.animation_data.action = act
        arm.animation_data.action_slot = act.slots[0]
    bpy.context.scene.frame_set(int(f))
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o = bpy.data.objects.new("tile", me)
    bpy.context.scene.collection.objects.link(o)
    return o


def move(shift=(0, 0, 0), r=np.eye(3)):
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = r, shift
    return m


FLIP = move(r=np.diag((1.0, -1.0, 1.0)))


def make_mesh(name, parts, instances_fn, lods, extrude=1.0):
    for p in parts:
        print("[PART] %-10s detailed %6d, light %5d" % (p.name, len(p.tri), len(p.low[1])))
    bake(parts, name, extrude)
    inst = instances_fn({p.name: p for p in parts})
    mat = bpy.data.materials.new("M_" + name)
    for i, k in enumerate((1.0,) + lods):
        ob = assemble("SK_" + name + ("_LOD%d" % i if i else ""), inst, k)
        ob.data.materials.append(mat)
        v = arrays(ob)
        print("[MESH] %s %d triangles, x %.1f..%.1f y %.1f..%.1f z %.1f..%.1f" % ((ob.name, len(v[1])) + tuple(
            np.stack([v[0].min(0), v[0].max(0)], 1).ravel())))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WORK, name + "_mesh.blend"))


def make_anim(name, rig, clips, sheets):
    """Loads the saved mesh, binds it, writes the FBX files; sheets(main, acts) gives the contact sheets"""
    bpy.ops.wm.open_mainfile(filepath=os.path.join(WORK, name + "_mesh.blend"))
    sc = bpy.context.scene
    arm = rig.build()
    obs = [o for o in bpy.data.objects if o.name.startswith("SK_")]
    for o in obs:
        o.parent = arm
        o.modifiers.new("Armature", "ARMATURE").object = arm
    for o in obs:
        fbx(os.path.join(WORK, o.name + ".fbx"), [arm, o])
    acts = {}
    for n, poses in clips.items():
        acts[n] = rig.clip("Anim_%s_%s" % (name, n), poses)
        sc.frame_start, sc.frame_end = 0, len(poses) - 1
        fbx(os.path.join(WORK, acts[n].name + ".fbx"), [arm], anim=True)
        print("[CLIP] %s %.3f s" % (acts[n].name, (len(poses) - 1) / FPS))
        for f in (0, len(poses) // 2, len(poses) - 1):                     # where the skin really is
            o = frozen(next(o for o in obs if "LOD" not in o.name), acts[n], f)
            v = arrays(o)[0]
            bpy.data.objects.remove(o)
            print("[CLIP]    frame %d: x %.0f..%.0f y %.0f..%.0f z %.1f..%.1f" % ((f,) + tuple(np.stack([v.min(0), v.max(0)], 1).ravel())))
    if "preview" in sys.argv:
        main = next(o for o in obs if "LOD" not in o.name)
        main.data.materials[0] = game_material(name)
        for o in obs:
            o.hide_render = True
        sheets(main, acts)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    for who in ("crab", "bat"):
        if who in sys.argv:
            __import__("build_mine_%s_g41" % who).main()
