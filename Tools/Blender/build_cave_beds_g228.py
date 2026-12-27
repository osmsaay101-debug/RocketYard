"""
G-228: what shows on a stone of the mine before it is broken.
  SM_CaveBed_Vein_S1..L2   strips of metal ore for each of the six stones (silver and gold wear the same strips in their own colour): the edge of two sheets
                           of ore that run through the stone, raised a little, with broken lumps where they are thick
  SM_CaveBed_Diamond       a nest of pointed eight-sided crystals; origin where it sits on the stone, Z = out of it
  SM_CaveBed_Emerald       a sheaf of six-sided columns, the same way

Vertex colour "Col" as in G-76: R = ore, G = open to hollow, B = tone of the facet. The crystals: rock chips round a glowing seam (R = 1, G = 0).
Metres here, Unreal gets (x, -y, z) in cm. The strips are laid on the stones of SourceArt/Art/DailyCave, in their own space.

  blender --background --factory-startup --python Tools/Blender/build_cave_beds_g228.py -- [fbx] [pictures]
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_cave_ores_g76 as g76  # noqa: E402

OUT = os.path.join(HERE, "Work", "G228")
ART = os.path.join(HERE, "..", "..", "SourceArt", "Art", "DailyCave")
PI = math.pi
clamp = g76.clamp
STONES = ("S1", "S2", "M1", "M2", "L1", "L2")


def load(name):
    bpy.ops.import_scene.fbx(filepath=os.path.join(ART, "SM_BreakRock_%s.fbx" % name))
    got = list(bpy.context.selected_objects)
    ob = next(o for o in got if o.type == "MESH" and not o.name.startswith("UCX"))
    for o in got:
        if o is not ob:
            bpy.data.objects.remove(o)
    ob.data.transform(ob.matrix_world)
    ob.matrix_world = Matrix()
    return ob


class Bed(g76.Ore):
    def __init__(self, name, seed):
        super().__init__(name, seed)
        self.name = "SM_CaveBed_" + name

    def object(self):
        """As it is, not moved to its middle"""
        bmesh.ops.triangulate(self.bm, faces=self.bm.faces)
        for v in [v for v in self.bm.verts if not v.link_faces]:
            self.bm.verts.remove(v)
        me = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(me)
        me.color_attributes.active_color = me.color_attributes["Col"]
        me.materials.append(bpy.data.materials.get("M_CaveBed") or bpy.data.materials.new("M_CaveBed"))
        ob = bpy.data.objects.new(self.name, me)
        bpy.context.scene.collection.objects.link(ob)
        lo = [min(v.co[i] for v in me.vertices) * 100 for i in range(3)]
        hi = [max(v.co[i] for v in me.vertices) * 100 for i in range(3)]
        print("[G228] %s: %d tris, %s .. %s cm" % (self.name, len(me.polygons), [round(x) for x in lo], [round(x) for x in hi]))
        return ob


# ---------------------------------------------------------------- strips of metal
def strips(name, ob, seed):
    b, rng = Bed("Vein_" + name, seed), random.Random(seed)
    tree = BVHTree.FromPolygons([v.co.copy() for v in ob.data.vertices], [tuple(p.vertices) for p in ob.data.polygons])
    lo = Vector([min(v.co[i] for v in ob.data.vertices) for i in range(3)])
    hi = Vector([max(v.co[i] for v in ob.data.vertices) for i in range(3)])
    size, big = hi - lo, (hi.x - lo.x + hi.y - lo.y) / 4                                 # half the width of the stone
    mid = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + size.z * 0.42))
    kind = name[0]
    wide = {"S": 0.030, "M": 0.046, "L": 0.066}[kind]
    step = {"S": 0.028, "M": 0.042, "L": 0.070}[kind]

    def meet(p, d):
        """Where a look towards the inside of the stone meets it"""
        hit = tree.ray_cast(p + d * 3.0, -d, 6.0)
        return (hit[0], hit[1]) if hit[0] else (None, None)

    def ribbon(points, taper_from=False):
        """points: (place, normal). Thick and thin by turns; where it is thin it ends"""
        rows, was = [], None
        shift = rng.uniform(0, 90)
        for i, (p, n) in enumerate(points):
            q = Vector((i * step / big * 1.9 + shift, seed, 0))
            w = wide * clamp(0.62 + 1.15 * noise.noise(q) + 0.35 * noise.noise(q * 3.7), 0.0, 1.35)
            ends = min(i, len(points) - 1 - i)
            w *= clamp((ends + (0.4 if not taper_from else 2)) / 3.0)
            if p.z < 0.015 or w < wide * 0.13 or (was and (p - was).length > step * 3.2):
                lay(rows)
                rows = []
                was = p
                if p.z < 0.015 or w < wide * 0.13:
                    continue
            rows.append((p, n, w))
            was = p
        lay(rows)

    def lay(rows):
        if len(rows) < 3:
            return
        made = []
        for i, (p, n, w) in enumerate(rows):
            if i in (0, len(rows) - 1):
                w *= 0.25
            along = (rows[min(i + 1, len(rows) - 1)][0] - rows[max(i - 1, 0)][0]).normalized()
            side = n.cross(along).normalized()
            up = w * 0.30 + 0.004
            line = []
            for k, (a, h) in enumerate(((-1.0, -0.9), (-0.62, 0.55), (-0.05, 1.0), (0.55, 0.62), (1.0, -0.9))):
                a2 = a + (rng.uniform(-0.16, 0.16) if 0 < k < 4 else rng.uniform(-0.22, 0.22))
                c = p + side * (a2 * w)
                near = tree.find_nearest(c)
                if near[0] is not None and (near[0] - c).length < w * 1.2:
                    c = near[0]                                                          # follow the stone also across
                line.append(b.bm.verts.new(c + n * (h * up * rng.uniform(0.6, 1.25) if h > 0 else -0.012)))
            made.append(line)
        for r, s in zip(made, made[1:]):
            for k in range(4):
                g0, g1 = (0.25, 0.9, 1.0, 0.9, 0.25)[k], (0.25, 0.9, 1.0, 0.9, 0.25)[k + 1]
                for tri, gs in (((r[k], s[k], s[k + 1]), (g0, g0, g1)), ((r[k], s[k + 1], r[k + 1]), (g0, g1, g1))):   # every triangle a facet of its own
                    t = rng.choice((0.2, 0.35, 0.5, 0.65, 0.85, 1.0))
                    b.face(tri, [(1.0, g, t) for g in gs])

    def sheet(normal, offset):
        """The edge of a sheet of ore: where a plane cuts the stone"""
        n = Vector(normal).normalized()
        u = n.orthogonal().normalized()
        v = n.cross(u)
        o = mid + n * offset
        count = max(12, int(2 * PI * big / step))
        ring = []
        for i in range(count + 1):
            a = 2 * PI * i / count
            d = (u * math.cos(a) + v * math.sin(a))
            d = (d + n * 0.16 * noise.noise(Vector((math.cos(a) * 1.7 + seed, math.sin(a) * 1.7, offset * 9)))).normalized()
            p, nn = meet(o, d)
            if p is not None:
                ring.append((p, nn))
        return ring

    tilt = rng.uniform(0, 2 * PI)
    # two sheets that stand steeply and cross on two sides: whoever comes, one of them looks at him
    main = [Vector((math.cos(tilt), math.sin(tilt), 0.42)), Vector((math.cos(tilt + 1.7), math.sin(tilt + 1.7), -0.30))]
    if kind != "S":
        main.append(Vector((math.cos(tilt + 0.5), math.sin(tilt + 0.5), 1.5)))
    for i, n in enumerate(main):
        ring = sheet(n, big * (0.18, -0.12, 0.10)[i])
        ribbon(ring)
        for _ in range({"S": 1, "M": 3, "L": 4}[kind]):                                   # side branches
            if len(ring) < 8:
                break
            k = rng.randrange(2, len(ring) - 2)
            p, nn = ring[k]
            along = (ring[k + 1][0] - ring[k - 1][0]).normalized()
            go = (nn.cross(along) * rng.choice((-1, 1)) + along * rng.uniform(-0.5, 0.9)).normalized()
            line = [(p, nn)]
            for _ in range(rng.randint(4, 8)):
                go = (go + Vector([rng.uniform(-0.35, 0.35) for _ in range(3)])).normalized()
                q = tree.find_nearest(line[-1][0] + (go - nn * go.dot(nn)).normalized() * step)
                if q[0] is None:
                    break
                line.append((q[0], q[1]))
            keep = wide
            wide = keep * 0.6
            ribbon(line, True)
            wide = keep
        # broken lumps where the ore is thick
        for k in range(0, len(ring) - 1):
            p, nn = ring[k]
            if p.z < 0.05 or noise.noise(Vector((k * step / big * 1.9 * 1.3, seed * 3.1, i * 7))) < 0.16 or rng.random() < 0.55:
                continue
            s = wide * rng.uniform(0.30, 0.55)
            q = Vector((0, 0, 1)).rotation_difference(nn).to_matrix() @ Matrix.Rotation(rng.uniform(0, 6), 3, "Z")
            side = nn.cross((ring[k + 1][0] - p).normalized())
            b.rock((s, s * rng.uniform(0.7, 1.0), s * 0.75), 8, tuple(p + nn * s * 0.18 + side * wide * rng.uniform(-0.6, 0.6)), ore=lambda _: 1.0, turn=q)
    return b.object()


# ---------------------------------------------------------------- nests of crystals
def nest(name, seed, grow):
    """Crystals that stand close in a broken hollow of the stone; the seam at their feet and the cracks that run out of it glow"""
    b, rng = Bed(name, seed), random.Random(seed)
    # round it: pieces of rock, and between some of them a narrow crack
    turns, a = [], 0.0
    for k in range(7):
        crack = 0.10 + 0.05 * rng.random()
        piece = (2 * PI - 7 * 0.125) / 7 * rng.uniform(0.75, 1.25)
        turns += [(a, 1), (a + crack, 0), (a + crack + piece * 0.33, 0), (a + crack + piece * 0.68, 0)]
        a += crack + piece
    turns = [(q * 2 * PI / a, c) for q, c in turns]
    n = len(turns)
    ragged = [1 + rng.uniform(-0.10, 0.10) for _ in range(n)]
    rows = []
    for r, z in ((0.050, 0.004), (0.088, 0.012), (0.116, 0.024), (0.148, 0.004), (0.182, -0.045)):
        row = []
        for k, (q, c) in enumerate(turns):
            low = c or turns[k - 1][1]                                                   # both edges of a crack lie deeper
            rr = r * ragged[k] * (1.12 if low and r > 0.14 else 1.0)
            row.append(b.bm.verts.new(Vector((rr * math.cos(q), rr * math.sin(q), z + (rng.uniform(-0.004, 0.010) if r < 0.15 and not low else 0) - (0.010 if low and r > 0.09 else 0)))))
        rows.append(row)
    seam = (1.0, 0.0, 0.5)
    mid = b.bm.verts.new((0, 0, 0.010))
    for k in range(n):
        j = (k + 1) % n
        b.face((mid, rows[0][k], rows[0][j]), [seam] * 3)
        for i, (x, y) in enumerate(zip(rows, rows[1:])):
            if i == 0 or turns[k][1]:
                b.face((x[k], y[k], y[j], x[j]), [seam] * 4)
                continue
            g = [(0.0, clamp(0.35 + 0.35 * i + rng.uniform(-0.1, 0.1)), 0.0)] * 4
            b.face((x[k], y[k], y[j], x[j]), g)
    grow(b, rng)
    for k in range(8):                                                                   # loose chips on the rim
        q, r, s = 2 * PI * k / 8 + rng.uniform(-0.3, 0.3), rng.uniform(0.112, 0.140), rng.uniform(0.016, 0.034)
        b.rock((s * 1.2, s * 1.1, s * 0.8), 12, (r * math.cos(q), r * math.sin(q), 0.018), turn=Matrix.Rotation(q, 3, "Z") @ Matrix.Rotation(rng.uniform(0.2, 0.8), 3, "Y"))
    return b.object()


def diamonds(b, rng):
    def point(at, d, r, length, twist):
        """Eight-sided, broad in the middle, a long point outwards"""
        q = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix() @ Matrix.Rotation(twist, 3, "Z")
        rings = []
        for z, s in ((0.0, 0.72), (0.40 * length, 1.0), (0.47 * length, 0.97), (0.93 * length, 0.17)):
            rings.append([b.bm.verts.new(Vector(at) + q @ Vector((r * s * (1.0 if k % 2 == 0 else 0.90) * math.cos(PI * k / 4), r * s * (1.0 if k % 2 == 0 else 0.90) * math.sin(PI * k / 4), z))) for k in range(8)])
        tones = [rng.choice((0.2, 0.4, 0.6, 0.8, 1.0)) for _ in range(8)]
        for i, (x, y) in enumerate(zip(rings, rings[1:])):
            for k in range(8):
                j, g0, g1 = (k + 1) % 8, (0.45, 0.95, 1.0)[i], (0.95, 1.0, 1.0)[i]
                t = 1.0 if i == 1 else tones[(k + 3 * i) % 8]                            # the broken edge round its middle is light
                b.face((x[k], x[j], y[j], y[k]), ((1, g0, t), (1, g0, t), (1, g1, t), (1, g1, t)))
        tip = b.bm.verts.new(Vector(at) + q @ Vector((0, 0, length)))
        for k in range(8):
            b.face((rings[-1][k], rings[-1][(k + 1) % 8], tip), ((1, 1, 1.0),) * 3)
    for d, r, length, out in (((0.10, -0.06, 1.0), 0.050, 0.235, 0.0), ((0.75, 0.20, 1.0), 0.036, 0.165, 0.046), ((-0.60, 0.42, 1.0), 0.039, 0.180, 0.046), ((-0.28, -0.80, 1.0), 0.034, 0.150, 0.048),
                              ((0.50, -0.75, 0.9), 0.025, 0.112, 0.060), ((0.25, 0.85, 0.9), 0.030, 0.130, 0.054), ((-0.95, -0.25, 0.8), 0.023, 0.100, 0.064), ((0.95, 0.85, 0.7), 0.018, 0.078, 0.070),
                              ((-0.45, 1.0, 0.7), 0.017, 0.072, 0.072), ((1.0, -0.35, 0.6), 0.017, 0.070, 0.074), ((-0.75, -0.80, 0.7), 0.016, 0.070, 0.074)):
        v = Vector((d[0], d[1], 0))
        at = (v.normalized() * out if v.length else v) + Vector((0, 0, -0.012))
        point(at, d, r, length, rng.uniform(0, 1))


def emeralds(b, rng):
    for d, r, length, out in (((0.05, 0.04, 1.0), 0.042, 0.195, 0.0), ((0.42, 0.12, 1.0), 0.034, 0.150, 0.056), ((-0.36, 0.32, 1.0), 0.036, 0.168, 0.056), ((-0.18, -0.50, 1.0), 0.032, 0.130, 0.058),
                              ((0.42, -0.46, 1.0), 0.025, 0.100, 0.070), ((0.18, 0.60, 1.0), 0.029, 0.118, 0.062), ((-0.70, -0.12, 1.0), 0.024, 0.090, 0.070), ((0.75, 0.62, 0.9), 0.018, 0.070, 0.078),
                              ((-0.62, -0.66, 0.9), 0.017, 0.066, 0.080)):
        v = Vector((d[0], d[1], 0))
        b.column((v.normalized() * out if out else Vector()) + Vector((0, 0, -0.012)), d, r, length, rng.uniform(0, 1))


# ---------------------------------------------------------------- pictures
def pictures(stones, veins, nests):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.device = 24, True, "CPU"
    sc.render.threads_mode, sc.render.threads = "FIXED", 6
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    next(n for n in w.node_tree.nodes if n.type == "BACKGROUND").inputs[0].default_value = (0.02, 0.022, 0.028, 1)
    sc.world = w
    grey = bpy.data.materials.new("grey")
    grey.use_nodes = True
    p = next(n for n in grey.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value, p.inputs["Roughness"].default_value = (0.12, 0.118, 0.115, 1), 0.9
    looks = {}
    for kind in ("Silver", "Gold", "Diamond", "Emerald"):
        t = bpy.data.objects.new("t", bpy.data.meshes.new("t"))
        t.data.materials.append(None)
        g76.preview(t, kind)
        looks[kind] = t.data.materials[0]
    x = 0.0

    def put(ob, at, look, scale=1.0, m=None):
        o = bpy.data.objects.new("p", ob.data.copy())
        o.data.materials.clear()
        o.data.materials.append(look)
        o.matrix_world = Matrix.Translation(at) @ (m or Matrix()) @ Matrix.Scale(scale, 4)
        sc.collection.objects.link(o)
    for ob in list(stones.values()) + list(veins.values()) + list(nests.values()):
        ob.hide_render = True
    for i, s in enumerate(STONES):
        for row, kind in enumerate(("Silver", "Gold")):
            at = Vector(((0, 1.0, 2.3, 4.0, 6.2, 9.0)[i], row * 3.2, 0))
            put(stones[s], at, grey)
            put(veins[s], at, looks[kind])
    for i, kind in enumerate(("Diamond", "Emerald")):
        put(nests[kind], Vector((20 + 0.45 * i, 0, 0)), looks[kind], 1.0, Matrix.Rotation(0.5, 4, "X"))
    lamp = bpy.data.lights.new("l", "SPOT")
    lamp.spot_size, lamp.color, lamp.shadow_soft_size = 1.6, (1, 0.92, 0.74), 0.05
    lo = bpy.data.objects.new("l", lamp)
    sc.collection.objects.link(lo)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c"))
    sc.collection.objects.link(cam)
    sc.camera = cam

    def shot(name, eye, to, size, lens, energy):
        cam.data.lens = lens
        cam.location = eye
        cam.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
        lo.location, lo.rotation_euler, lamp.energy = Vector(eye) + Vector((0, 0, 0.2)), cam.rotation_euler, energy
        sc.render.resolution_x, sc.render.resolution_y = size
        sc.render.filepath = os.path.join(OUT, name + ".png")
        bpy.ops.render.render(write_still=True)
    shot("silver", (4.4, -9.5, 2.4), (4.4, 0, 0.7), (1500, 480), 34, 6000)
    shot("gold", (4.4, 12.7, 2.4), (4.4, 3.2, 0.7), (1500, 480), 34, 6000)
    shot("nests", (20.22, -0.95, 0.42), (20.22, 0, 0.05), (1200, 640), 42, 60)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    os.makedirs(OUT, exist_ok=True)
    for x in list(bpy.data.objects):
        bpy.data.objects.remove(x)
    stones = {s: load(s) for s in STONES}
    veins = {s: strips(s, stones[s], 31 + 17 * i) for i, s in enumerate(STONES)}
    nests = {"Diamond": nest("Diamond", 3, diamonds), "Emerald": nest("Emerald", 8, emeralds)}
    if "fbx" in args:
        for ob in list(veins.values()) + list(nests.values()):
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.export_scene.fbx(filepath=os.path.join(ART, ob.name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS", axis_forward="X", axis_up="Z",
                                     mesh_smooth_type="FACE", colors_type="LINEAR", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
    if "pictures" in args:
        pictures(stones, veins, nests)


if __name__ == "__main__":
    main()
