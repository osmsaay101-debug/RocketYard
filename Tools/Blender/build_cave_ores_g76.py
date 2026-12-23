"""
G-76: the four finds of the mine, each with a shape of its own: silver (cubes grown into each other out of a rock), gold (a lumpy solid nugget),
diamond (a big eight-sided crystal in a rock), emerald (a sheaf of six-sided columns).

Vertex colour "Col": R = ore, G = open to hollow, B = tone of the facet (on rock: pale quartz). One slot, M_CaveOre; the colour comes
from DT_CaveLuck. Metres here, Unreal gets (x, -y, z) in cm. Origin = middle; about 18 cm across.

  blender --background --factory-startup --python Tools/Blender/build_cave_ores_g76.py -- [fbx] [pictures]
The meshes go to SourceArt/Art/MainIsland/Mine, pictures to Tools/Blender/Work/G76 (not in the repository).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Work", "G76")
MESHES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "SourceArt", "Art", "MainIsland", "Mine")
SLOT = "M_CaveOre"
COLORS = {"Silver": (0.75, 0.85, 1.0), "Gold": (1.0, 0.62, 0.08), "Diamond": (0.25, 0.9, 1.0), "Emerald": (0.05, 1.0, 0.25)}
METAL = {"Silver": 1.0, "Gold": 1.0, "Diamond": 0.0, "Emerald": 0.0}
PI = math.pi


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


class Ore:
    def __init__(self, name, seed):
        self.name, self.rng, self.bm = "SM_CaveOre_" + name, random.Random(seed), bmesh.new()
        self.col = self.bm.loops.layers.float_color.new("Col")
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, pts, cols, smooth=False):
        """pts: vertices of self.bm; cols: one colour for each"""
        try:
            f = self.bm.faces.new(pts)
        except ValueError:
            return None
        f.smooth = smooth
        f.normal_update()
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        for l, c in zip(f.loops, cols):
            l[self.col] = (c[0], c[1], c[2], 1.0)
            q = [l.vert.co[i] for i in range(3) if i != ax]
            l[self.uv].uv = (q[0] / 0.22, q[1] / 0.22)
        return f

    def rock(self, size, cuts=22, at=(0, 0, 0), quartz=0.0, ore=False, turn=None):
        """A chipped stone: hull of points on a sphere, broken edges, uneven faces"""
        rng, t = self.rng, bmesh.new()
        for i in range(cuts):
            z = 1 - 2 * (i + 0.5) / cuts
            a = 2.39996 * i + rng.uniform(-0.3, 0.3)
            r = math.sqrt(1 - z * z)
            t.verts.new(Vector((r * math.cos(a), r * math.sin(a), z)) * rng.uniform(0.82, 1.06))
        res = bmesh.ops.convex_hull(t, input=t.verts)
        bmesh.ops.delete(t, geom=[g for g in res["geom_interior"] if isinstance(g, bmesh.types.BMVert)], context="VERTS")
        bmesh.ops.dissolve_limit(t, angle_limit=math.radians(9), verts=t.verts, edges=t.edges)
        bmesh.ops.bevel(t, geom=list(t.edges), offset=0.055, segments=1, affect="EDGES", profile=0.5)
        bmesh.ops.triangulate(t, faces=t.faces)
        t.transform(Matrix.Translation(at) @ (turn or Matrix()).to_4x4() @ Matrix.Diagonal((size[0], size[1], size[2], 1)))
        t.normal_update()
        hull = [(f.normal.copy(), f.verts[0].co.copy()) for f in t.faces]
        new = {v: self.bm.verts.new(v.co + v.normal * 0.0016 * noise.noise(v.co * 60)) for v in t.verts}
        for f in t.faces:
            small = f.calc_area() < 0.00006                                             # the chipped edges are lighter
            pale = quartz and noise.noise(f.calc_center_median() * 22 + Vector((3, 1, 7))) > 0.45 - quartz
            cols = [(0.0, clamp((0.95 if small else 0.62) + 0.25 * noise.noise(v.co * 45)), 1.0 if pale else 0.0) for v in f.verts]
            if ore:
                tone = 1.0 if small else 0.30 + 0.55 * (0.5 + 0.5 * noise.noise(f.normal * 5 + Vector(at) * 90))
                cols = [(1.0, clamp(ore(v.co)), tone) for v in f.verts]
            self.face([new[v] for v in f.verts], cols)
        t.free()
        return hull

    @staticmethod
    def leave(hull, d, origin=Vector()):
        """Where a ray out of the stone leaves it"""
        return min((n.dot(p - origin) / n.dot(d) for n, p in hull if n.dot(d) > 0.05), default=0.05)

    def cube(self, at, s, rot):
        t = bmesh.new()
        bmesh.ops.create_cube(t, size=s)
        bmesh.ops.bevel(t, geom=list(t.edges), offset=s * 0.07, segments=1, affect="EDGES")
        big = [f for f in t.faces if f.calc_area() > s * s * 0.4]
        if s > 0.018:                                                                    # stepped faces, as silver and lead ore grow
            bmesh.ops.inset_individual(t, faces=big, thickness=s * 0.10, depth=-s * 0.022)
            bmesh.ops.inset_individual(t, faces=big, thickness=s * 0.10, depth=-s * 0.022)
        t.transform(Matrix.Translation(at) @ rot.to_4x4())
        mid = Vector(at)
        self.take(t, lambda f, v: (1.0, clamp(((v.co - mid).length / s - 0.42) * 2.6 + 0.25), 1.0 if f.calc_area() < s * s * 0.12 else self.rng.choice((0.35, 0.55, 0.75))))

    def take(self, t, col, smooth=False):
        t.normal_update()
        new = {v: self.bm.verts.new(v.co) for v in t.verts}
        for f in t.faces:
            c = [col(f, v) for v in f.verts]
            if not smooth:
                c = [(q[0], q[1], c[0][2]) for q in c]                                   # one tone for the whole facet
            self.face([new[v] for v in f.verts], c, smooth)
        t.free()

    def gem(self, at, r, rot, stretch=1.12):
        """Eight-sided diamond: every face stepped inwards twice, broken edges; the steps catch the light one after the other"""
        t = bmesh.new()
        v = [t.verts.new(q) for q in ((1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (0, 0, stretch), (0, 0, -stretch))]
        for a in range(4):
            t.faces.new((v[a], v[(a + 1) % 4], v[4]))
            t.faces.new((v[(a + 1) % 4], v[a], v[5]))
        bmesh.ops.bevel(t, geom=list(t.edges), offset=0.075, segments=1, affect="EDGES")
        big = [f for f in t.faces if f.calc_area() > 0.25]
        for thick, depth in ((0.085, 0.022), (0.10, 0.026)):
            bmesh.ops.inset_individual(t, faces=big, thickness=thick, depth=depth)
        tone = {}
        for f in t.faces:
            f.normal_update()
        for f in big:                                                                    # the middle breaks into three planes
            c = f.calc_center_median() + f.normal * 0.035
            m = t.verts.new(c)
            ring = list(f.verts)
            for i in range(len(ring)):
                tone[t.faces.new((ring[i], ring[(i + 1) % len(ring)], m))] = (0.25, 0.95, 0.6, 0.4, 0.8, 0.5)[i % 6]
        bmesh.ops.delete(t, geom=big, context="FACES_ONLY")
        rng = self.rng
        flat = {f: tone.get(f, rng.choice((0.35, 0.55, 0.75, 1.0))) for f in t.faces}
        low = 0.35
        t.transform(Matrix.Translation(at) @ rot.to_4x4() @ Matrix.Scale(r, 4))
        self.take(t, lambda f, v: (1.0, 1.0 if v.co.z > at[2] - r * low else 0.6, flat[f]))

    def column(self, base, d, r, length, twist):
        """Six-sided emerald column, flat end with a broken edge, long grooves"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix() @ Matrix.Rotation(twist, 3, "Z")
        n, rng = 12, self.rng
        shape = [(1.0 if k % 2 == 0 else 0.905) for k in range(n)]                       # corner, middle of the side: slightly hollow
        tilt = rng.uniform(-0.12, 0.12)
        rows = []
        for z, s in ((0.0, 0.93), (0.45 * length, 0.985), (length - 0.24 * r, 1.0), (length, 0.80)):
            rows.append([self.bm.verts.new(Vector(base) + q @ Vector((r * s * shape[k] * math.cos(PI * k / 6), r * s * shape[k] * math.sin(PI * k / 6),
                                                                     z + (tilt * r * math.cos(PI * k / 6) if z > 0 else 0)))) for k in range(n)])
        tones = [rng.choice((0.25, 0.45, 0.6, 0.8, 0.95)) for _ in range(n)]
        for i, (a, b) in enumerate(zip(rows, rows[1:])):
            for k in range(n):
                j, g0, g1 = (k + 1) % n, (0.35, 0.85, 1.0)[i], (0.85, 1.0, 1.0)[i]
                t = 1.0 if i == 2 else tones[k]
                self.face((a[k], a[j], b[j], b[k]), ((1, g0, t), (1, g0, t), (1, g1, t), (1, g1, t)))
        mid = self.bm.verts.new(Vector(base) + q @ Vector((0, 0, length + 0.05 * r)))
        for k in range(n):
            self.face((rows[-1][k], rows[-1][(k + 1) % n], mid), ((1, 1, (0.55, 0.9, 0.7)[k // 2 % 3]),) * 3)

    def object(self):
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces)
        for v in [v for v in self.bm.verts if not v.link_faces]:
            self.bm.verts.remove(v)
        lo = Vector([min(v.co[i] for v in self.bm.verts) for i in range(3)])
        hi = Vector([max(v.co[i] for v in self.bm.verts) for i in range(3)])
        self.bm.transform(Matrix.Translation(-(lo + hi) / 2))
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.materials.append(bpy.data.materials.get(SLOT) or bpy.data.materials.new(SLOT))
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        print("[G76] %s: %d tris, %.1f x %.1f x %.1f cm" % (self.name, len(me.polygons), *((hi - lo) * 100)))
        return ob


def silver():
    o = Ore("Silver", 7)
    base = Vector((0, 0, -0.036))
    hull = o.rock((0.076, 0.062, 0.040), 22, tuple(base))
    rng = o.rng
    turn = lambda a, b, c: Matrix.Rotation(c, 3, "Z") @ Matrix.Rotation(a, 3, "X") @ Matrix.Rotation(b, 3, "Y")
    main = turn(0.42, 0.30, 0.5)
    o.cube((-0.004, 0.002, 0.028), 0.062, main)
    for x, y, z, s in ((0.030, 0.020, 0.012, 0.040), (-0.034, 0.012, -0.008, 0.038), (0.010, -0.030, -0.004, 0.036), (0.008, 0.012, 0.036, 0.032), (-0.018, -0.026, 0.022, 0.026), (0.034, -0.014, 0.026, 0.022)):
        o.cube(tuple(Vector((-0.004, 0.002, 0.028)) + main @ Vector((x, y, z))), s, main)          # grown together: the same way up
    for d, s in (((0.95, -0.35, 0.35), 0.026), ((-0.9, -0.5, 0.4), 0.024), ((0.5, 0.95, 0.3), 0.022), ((-0.6, 0.85, 0.2), 0.018), ((0.2, -1.0, 0.0), 0.017), ((1.0, 0.5, -0.1), 0.015), ((-1.0, 0.1, -0.2), 0.014)):
        d = Vector(d).normalized()
        o.cube(tuple(base + d * (o.leave(hull, d, base) - 0.1 * s)), s, turn(rng.uniform(-0.7, 0.7), rng.uniform(-0.7, 0.7), rng.uniform(0, 3)))
    return o.object()


def gold():
    """Broken lumps that melted into each other: dark where they meet"""
    o = Ore("Gold", 11)
    lumps = [(Vector(c), Vector(s)) for c, s in (((-0.030, 0.004, 0.002), (0.046, 0.041, 0.036)), ((0.034, -0.008, 0.000), (0.042, 0.040, 0.034)), ((0.004, 0.030, 0.008), (0.034, 0.028, 0.030)),
                                               ((0.062, 0.018, 0.010), (0.025, 0.023, 0.022)), ((-0.068, -0.014, -0.008), (0.024, 0.026, 0.020)), ((-0.006, -0.034, 0.012), (0.030, 0.022, 0.025)),
                                               ((0.012, 0.004, 0.034), (0.027, 0.024, 0.019)), ((-0.046, 0.030, 0.018), (0.020, 0.018, 0.018)))]

    def open_(i):
        def g(p):
            near = min((Vector([(p[k] - c[k]) / s[k] for k in range(3)]).length for j, (c, s) in enumerate(lumps) if j != i), default=2)
            return 0.12 + (near - 0.92) * 2.4
        return g
    for i, (c, s) in enumerate(lumps):
        o.rock(tuple(s), 17 if i < 3 else 13, tuple(c), ore=open_(i), turn=Matrix.Rotation(o.rng.uniform(0, 6), 3, "Z") if i > 2 else None)
    return o.object()


def diamond():
    o = Ore("Diamond", 3)
    hull = o.rock((0.076, 0.064, 0.040), 24, (0, 0, -0.030))
    turn = lambda x, y, z: Matrix.Rotation(z, 3, "Z") @ Matrix.Rotation(x, 3, "X") @ Matrix.Rotation(y, 3, "Y")
    o.gem((-0.006, 0.002, 0.034), 0.050, turn(0.30, 0.16, 0.5))
    for x, y, r, a in ((0.054, -0.012, 0.022, 0.6), (-0.050, -0.034, 0.018, -0.5), (0.020, 0.048, 0.017, 0.8), (-0.056, 0.026, 0.014, 0.3), (0.034, -0.046, 0.013, -0.8)):
        d = Vector((x, y, 0.030)).normalized()
        o.gem(tuple(Vector((0, 0, -0.030)) + d * (o.leave(hull, d, Vector((0, 0, -0.030))) + r * 0.12)), r, turn(a, -a * 0.7, a * 3))
    return o.object()


def emerald():
    o = Ore("Emerald", 5)
    hull = o.rock((0.070, 0.058, 0.034), 22, (0, 0, -0.045), quartz=0.42)
    c = Vector((0, 0, -0.045))
    for d, r, length in (((-0.10, 0.05, 1.0), 0.0235, 0.112), ((0.42, -0.10, 1.0), 0.0180, 0.088), ((-0.55, -0.20, 1.0), 0.0165, 0.078), ((0.10, 0.60, 1.0), 0.0150, 0.070),
                         ((0.15, -0.72, 1.0), 0.0140, 0.062), ((0.95, 0.40, 0.8), 0.0115, 0.052), ((-0.95, 0.45, 0.75), 0.0110, 0.048), ((-0.5, -0.95, 0.6), 0.0095, 0.040)):
        d = Vector(d).normalized()
        o.column(c + d * (o.leave(hull, d, c) - 0.012), d, r, length, o.rng.uniform(0, 1))
    return o.object()


# ---------------------------------------------------------------- pictures
def preview(ob, kind):
    m = bpy.data.materials.new("P_" + kind)
    m.use_nodes = True
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    a, s = nt.nodes.new("ShaderNodeVertexColor"), nt.nodes.new("ShaderNodeSeparateColor")
    a.layer_name = "Col"
    nt.links.new(a.outputs[0], s.inputs[0])

    def math_(op, x, y):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        for i, v in enumerate((x, y)):
            if isinstance(v, (int, float)):
                n.inputs[i].default_value = v
            else:
                nt.links.new(v, n.inputs[i])
        return n.outputs[0]

    def mix(f, x, y):
        n = nt.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        for i, v in zip([n.inputs[0]] + [i for i in n.inputs if i.type == "RGBA"], (f, x, y)):
            if isinstance(v, tuple):
                i.default_value = v
            else:
                nt.links.new(v, i)
        return next(q for q in n.outputs if q.type == "RGBA")
    r, g, t = s.outputs
    c = COLORS[kind]
    lit = math_("MULTIPLY", math_("ADD", math_("MULTIPLY", math_("POWER", t, 1.8), 0.9), 0.10), math_("ADD", math_("MULTIPLY", g, 0.8), 0.2))
    ore = mix(lit, tuple(q * 0.06 for q in c) + (1,), c + (1,))
    stone = mix(math_("MULTIPLY", g, 1.0), (0.012, 0.011, 0.012, 1), mix(t, (0.085, 0.078, 0.080, 1), (0.62, 0.60, 0.55, 1)))
    nt.links.new(mix(r, stone, ore), b.inputs["Base Color"])
    nt.links.new(math_("MULTIPLY", r, 0.85 * METAL[kind]), b.inputs["Metallic"])
    nt.links.new(math_("SUBTRACT", 0.8, math_("MULTIPLY", r, 0.52 if METAL[kind] else 0.70)), b.inputs["Roughness"])
    nt.links.new(ore, b.inputs["Emission Color"])
    nt.links.new(math_("MULTIPLY", r, 0.08 if METAL[kind] else 0.16), b.inputs["Emission Strength"])
    ob.data.materials[0] = m


def pictures(obs):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = 24, True, "CPU"
    sc.render.threads_mode, sc.render.threads = "FIXED", 10
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.10, 0.12, 0.16, 1)
    sc.world = w
    bpy.ops.mesh.primitive_plane_add(size=4)
    g = bpy.context.object
    gm = bpy.data.materials.new("floor")
    gm.use_nodes = True
    next(x for x in gm.node_tree.nodes if x.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (0.07, 0.065, 0.06, 1)
    g.data.materials.append(gm)
    for i, ob in enumerate(obs):
        ob.location = ((i - 1.5) * 0.225, 0, -min(v.co.z for v in ob.data.vertices))
        ob.rotation_euler = (0, 0, 0)
    for at, e, col, size in (((-0.5, -0.9, 0.9), 14, (1, 0.90, 0.74), 0.15), ((0.9, 0.5, 0.7), 9, (0.65, 0.8, 1), 0.5), ((0.1, -1.0, 0.15), 2.5, (1, 0.8, 0.6), 0.6)):
        l = bpy.data.lights.new("l", "AREA")
        l.energy, l.color, l.size = e, col, size
        lo = bpy.data.objects.new("l", l)
        lo.location = at
        lo.rotation_euler = (Vector((0, 0, 0.06)) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        sc.collection.objects.link(lo)
    cam = bpy.data.cameras.new("c")
    cam.lens = 60
    co = bpy.data.objects.new("c", cam)
    sc.collection.objects.link(co)
    sc.camera = co

    def shot(name, eye, to, size):
        co.location = eye
        co.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = os.path.join(OUT, name + ".png")
        bpy.ops.render.render(write_still=True)
        print("[G76] picture", sc.render.filepath)
    shot("ores_row", (0, -1.45, 0.62), (0, 0, 0.065), (1300, 520))
    for ob in obs:
        ob.rotation_euler = (0, 0, 2.5)
    shot("ores_back", (0, -1.3, 0.95), (0, 0, 0.055), (1300, 520))


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    for x in list(bpy.data.objects):
        bpy.data.objects.remove(x)
    made = [("Silver", silver()), ("Gold", gold()), ("Diamond", diamond()), ("Emerald", emerald())]
    if "fbx" in args:
        for _, ob in made:
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.export_scene.fbx(filepath=os.path.join(MESHES, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                     mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    if "pictures" in args:
        for kind, ob in made:
            preview(ob, kind)
        pictures([ob for _, ob in made])


if __name__ == "__main__":
    main()
