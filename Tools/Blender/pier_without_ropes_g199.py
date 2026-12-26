"""
G-199: takes the ropes off SM_Fish_GrandPier (rails, turns round the piles, lashings of the arch, the coil on the deck). Nothing else moves: the baked set T_Fish_GrandPier_* stays.

  blender --background --factory-startup --python Tools/Blender/pier_without_ropes_g199.py -- <old SM_Fish_GrandPier.fbx> <folder with T_Fish_GrandPier_*.png>

Out: SourceArt/Art/WorkZones/SM_Fish_GrandPier.fbx; pictures in Saved/G199. Ropes are loose parts: found by the number of their points and their place, as build_workzones_g35_fish.py
made them. The short hangers of lamps and tyres stay, but get the picture of a rusty rung of the ladder: they are iron now.
The adjusted builder (build_workzones_g35_fish.py) gives the same pier, but with a new bake.
"""
import collections
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT = os.path.join(ROOT, "SourceArt", "Art", "WorkZones", "SM_Fish_GrandPier.fbx")
LOOK = os.path.join(ROOT, "Saved", "G199")
SRC, TEX = sys.argv[sys.argv.index("--") + 1:][:2]


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=path)
    return next(o for o in bpy.data.objects if o.type == "MESH")


def tell(ob, word):
    me = ob.data
    lo, hi = ([round(f(v.co[i] for v in me.vertices), 4) for i in range(3)] for f in (min, max))
    n = sum(len(p.vertices) - 2 for p in me.polygons)
    print("[G199] %s %s: %d tris, %d points, %s..%s, slots %s, uv %s, %s, scale %s" % (word, ob.name, n, len(me.vertices), lo, hi, [m.name for m in me.materials], [u.name for u in me.uv_layers], tuple(ob.location), tuple(ob.scale)))
    return n


def islands(bm):
    """Loose parts by place: points that lie on each other count as one (the FBX splits none, the tyres' seams do)"""
    key = lambda v: tuple(round(x, 5) for x in v.co)
    root = {}

    def find(a):
        while root[a] != a:
            root[a] = root[root[a]]
            a = root[a]
        return a
    for v in bm.verts:
        root.setdefault(key(v), key(v))
    for f in bm.faces:
        a = find(key(f.verts[0]))
        for v in f.verts[1:]:
            root[find(key(v))] = a
    out = collections.defaultdict(list)
    for f in bm.faces:
        out[find(key(f.verts[0]))].append(f)
    res = []
    for fs in out.values():
        P = {key(v): v.co.copy() for f in fs for v in f.verts}
        lo, hi = (Vector([f(p[i] for p in P.values()) for i in range(3)]) for f in (min, max))
        res.append((fs, len(P), lo, hi))
    return res


def kind(n, lo, hi):
    c, s = (lo + hi) / 2, hi - lo
    if n == 90 and s.x > 4.5 and s.y < 0.06 and abs(abs(c.y) - 2.18) < 0.05:
        return "rail"
    if n == 60 and 0.8 < c.z < 1.0 and abs(abs(c.y) - 2.18) < 0.05 and s.x < 0.45:
        return "turns round a pile"
    if n in (116, 60) and abs(c.x + 7.2) < 0.05 and 3.5 < c.z < 3.75:
        return "lashing of the arch"
    if n == 235 and s.x < 0.6 and c.z < 0.3:
        return "coil"
    if n == 8 and abs(c.x + 7.2) < 0.02 and abs(c.z - 3.54) < 0.01 and s.x < 0.02:
        return "+ lamp hanger"
    if n == 15 and abs(c.y - 2.35) < 0.1 and -0.15 < c.z < 0.2:
        return "+ tyre hanger"
    if n == 14 and abs(s.x - 0.42) < 0.01 and abs(c.x - 6.1) < 0.01 and c.y < -2.3:
        return "= rung"


def picture(ob, word):
    """The two views, with the baked set"""
    sc = bpy.context.scene
    for k, m in enumerate(ob.data.materials):
        m.use_nodes = True
        nt = m.node_tree
        bs = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
        for q, sock in (("BC", "Base Color"), ("ORM", None)):
            t = nt.nodes.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load(os.path.join(TEX, "T_Fish_GrandPier_%s.png" % q))
            if sock:
                nt.links.new(t.outputs[0], bs.inputs[sock])
            else:
                t.image.colorspace_settings.name = "Non-Color"
                s = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(t.outputs[0], s.inputs[0])
                nt.links.new(s.outputs[1], bs.inputs["Roughness"])
                nt.links.new(s.outputs[2], bs.inputs["Metallic"])
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import dorm_detail_kit as kit
    kit.PREVIEW = LOOK
    for name, eye, at, lens in (("deck", (-1.6, 0.5, 1.75), (7.5, -0.2, 0.3), 22), ("side", (9.5, -8.5, 1.6), (3.0, 0, 0.0), 26), ("arch", (-11.0, 1.2, 1.8), (-7.2, 0, 3.0), 24), ("tyre", (5.6, 3.9, 0.9), (6.5, 2.3, 0.0), 35)):
        d = Vector(eye) - Vector(at)
        r = d.length * 13.5 / lens / math.sqrt(3)
        kit.shoot("Pier_%s_%s" % (name, word), ((-r, -r, -r), (r, r, r)), tuple(d), size=(1300, 800), lens=lens, target=at)


a = load(SRC)
was = tell(a, "before")
ob_name, me_name = a.name, a.data.name
me = a.data
for u in me.uv_layers:
    u.active = u.active_render = u.name == me.uv_layers[0].name
nor = [c.vector.copy() for c in me.corner_normals]
bm = bmesh.new()
bm.from_mesh(me)
at = bm.loops.layers.float_vector.new("keep_n")                                                    # the normals travel with the corners
for f in bm.faces:
    for l in f.loops:
        l[at] = nor[l.index]
found, iron, rung = [], [], None
for fs, n, lo, hi in islands(bm):
    k = kind(n, lo, hi)
    if k is None:
        if n in (90, 60, 116, 235):
            print("[G199] stays:", n, [round(x, 2) for x in (*lo, *hi)])
        continue
    if k[0] == "+":
        iron.append((k, fs))
    elif k[0] == "=":
        rung = rung or fs
    else:
        found.append((k, fs))
    if k[0] != "=":
        print("[G199] %-22s %4d points, middle %s" % (k, n, [round(x, 2) for x in (lo + hi) / 2]))
for uv in bm.loops.layers.uv.values():                                                              # each side of a hanger wears one whole side of the rung
    long = max((f for f in rung if len(f.verts) == 4), key=lambda f: f.calc_area())
    E = sorted(long.loops, key=lambda l: l.vert.co.x)
    q = [l[uv].uv.copy() for l in E]                                                               # two at one end, two at the other
    a0, a1 = q[0], q[1]
    b0, b1 = sorted((q[2], q[3]), key=lambda p: (p - a0).length)
    for k, fs in iron:
        P = [v.co for f in fs for v in f.verts]
        ax = 2 if "lamp" in k else max(range(3), key=lambda i: max(p[i] for p in P) - min(p[i] for p in P))
        lo, hi = min(p[ax] for p in P), max(p[ax] for p in P)
        for f in fs:
            L = sorted(f.loops, key=lambda l: l.vert.co[ax])
            half = len(L) // 2
            for g, end in ((L[:half], 0), (L[half:], 1)):
                for j, l in enumerate(sorted(g, key=lambda l: (f.calc_tangent_edge().cross(f.normal)).dot(l.vert.co) if len(f.verts) == 4 else l.index)):
                    u = 0.15 + 0.7 * (l.vert.co[ax] - lo) / max(1e-6, hi - lo)
                    p, r = a0.lerp(b0, u), a1.lerp(b1, u)
                    l[uv].uv = p.lerp(r, 0.1 + 0.8 * (j / max(1, len(g) - 1)))
for k, fs in iron:                                                                                 # the tyres' hangers stuck out over the water: now they reach over the edge of the deck
    if "tyre" in k:
        vs = sorted({v for f in fs for v in f.verts}, key=lambda v: v.co.z)
        for ring, to in ((vs[5:10], (2.345, 0.098)), (vs[10:], (2.268, 0.112))):
            c = sum((v.co for v in ring), Vector()) / 5
            for v in ring:
                v.co += Vector((0, to[0] - c.y, to[1] - c.z))
        for ring in (vs[:5], vs[5:10], vs[10:]):
            c = sum((v.co for v in ring), Vector()) / 5
            for v in ring:
                for l in v.link_loops:
                    if len(l.face.verts) == 4:
                        l[at] = (v.co - c).normalized()
gone = [f for k, fs in found for f in fs]
print("[G199] gone:", collections.Counter(k for k, fs in found), "iron now:", collections.Counter(k for k, fs in iron))
bmesh.ops.delete(bm, geom=gone, context="FACES")
bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
bm.to_mesh(me)
bm.free()
n = [tuple(d.vector) for d in me.attributes["keep_n"].data]
me.normals_split_custom_set(n)
me.attributes.remove(me.attributes["keep_n"])
bpy.ops.object.select_all(action="DESELECT")
a.select_set(True)
bpy.context.view_layer.objects.active = a
os.makedirs(os.path.dirname(OUT), exist_ok=True)
bpy.ops.export_scene.fbx(filepath=OUT, use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
b = load(OUT)
now = tell(b, "after")
print("[G199] %d triangles went; names %s %s -> %s %s" % (was - now, ob_name, me_name, b.name, b.data.name))
picture(b, "after")
picture(load(SRC), "before")
