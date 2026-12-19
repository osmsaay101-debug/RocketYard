"""
Dorm island trees (G-29): three coconut palms and a wind-swept sea tree, built on dorm_detail_kit.

  blender --background --factory-startup --python Tools/Blender/build_dorm_trees_g29.py -- [PalmA PalmB PalmYoung SeaTree] [tex=512]

Thousands of leaflets can not each have their own place in a 2048 texture. So every tree is made in two steps:
  1. a "sheet" goes through the kit: the trunk at its real place and, far away, a few dozen template leaves (all tones from
     fresh green to dead brown). The kit unwraps and bakes that.
  2. the real tree is put together from it: each leaf has its own bent shape and borrows the UVs of one template.

Origin: middle of the trunk at ground level; roots go down to z = -0.4. Leaves are single-sided (two-sided material).
"""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dorm_detail_kit as kit
from dorm_detail_kit import Asset, lin, shoot

UP = Vector((0, 0, 1))
GOLD = math.radians(137.508)


def lerp(a, b, t):
    return a + (b - a) * t


def step(x, a, b):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


# -- materials (picked up by name by the kit) -----------------------------------------------------------------------
class Nodes:
    """Short way to write a node tree that ends in a Principled shader."""

    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.nt = self.m.node_tree
        self.nt.nodes.clear()
        self.geo = self.n("ShaderNodeNewGeometry")
        self.pc = self.n("ShaderNodeAttribute", attribute_name="pc").outputs["Vector"]
        self.pr = self.n("ShaderNodeAttribute", attribute_name="pr").outputs["Fac"]
        self.x, self.y, self.z = self.n("ShaderNodeSeparateXYZ", {0: self.pc}).outputs

    def n(self, t, ins=None, **props):
        x = self.nt.nodes.new(t)
        for k, v in props.items():
            setattr(x, k, v)
        for k, v in (ins or {}).items():
            if hasattr(v, "is_output"):
                self.nt.links.new(v, x.inputs[k])
            else:
                x.inputs[k].default_value = v
        return x

    def f(self, op, a, b=0.0):
        return self.n("ShaderNodeMath", {0: a, 1: b}, operation=op).outputs[0]

    def ramp(self, v, lo, hi, to=(0.0, 1.0)):
        return self.n("ShaderNodeMapRange", {"Value": v, "From Min": lo, "From Max": hi, "To Min": to[0], "To Max": to[1]}).outputs[0]

    def vec(self, x, y, z):
        return self.n("ShaderNodeCombineXYZ", {0: x, 1: y, 2: z}).outputs[0]

    def mul(self, v, k):
        return self.n("ShaderNodeVectorMath", {0: v, 1: k}, operation="MULTIPLY").outputs[0]

    def noise(self, v, scale, detail=5.0, rough=0.6, dist=0.0):
        return self.n("ShaderNodeTexNoise", {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist}).outputs[0]

    def mix(self, f, a, b, mode="MIX"):
        x = self.n("ShaderNodeMix", data_type="RGBA", blend_type=mode)
        cols = [i for i in x.inputs if i.type == "RGBA"]
        for s, v in ((x.inputs[0], f), (cols[0], a), (cols[1], b)):
            if hasattr(v, "is_output"):
                self.nt.links.new(v, s)
            else:
                s.default_value = lin(v) if isinstance(v, str) else v
        return next(o for o in x.outputs if o.type == "RGBA")

    def shade(self, col, k):
        return self.mix(1.0, col, self.n("ShaderNodeCombineColor", {0: k, 1: k, 2: k}).outputs[0], "MULTIPLY")

    def tones(self, v, stops):
        r = self.n("ShaderNodeValToRGB", {0: v})
        e = r.color_ramp.elements
        while len(e) < len(stops):
            e.new(0.5)
        for x, (p, c) in zip(e, stops):
            x.position, x.color = p, lin(c)
        return r.outputs[0]

    def cavity(self, col, dist):
        ao = self.n("ShaderNodeAmbientOcclusion", {"Distance": dist}, samples=12).outputs["AO"]
        return self.mix(self.ramp(ao, 0.75, 0.2, (0.0, 0.8)), col, "#231A13")

    def end(self, col, rough, height, dist):
        b = self.n("ShaderNodeBump", {"Strength": 1.0, "Distance": dist, "Height": height})
        s = self.n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": rough, "Metallic": 0.0, "Normal": b.outputs[0]})
        self.nt.links.new(s.outputs[0], self.n("ShaderNodeOutputMaterial").inputs[0])


PALM_TONES = [(0.0, "#A9BE57"), (0.25, "#7C9E3C"), (0.45, "#557F30"), (0.6, "#3F6A2C"), (0.74, "#8C9140"), (0.87, "#B4935A"), (1.0, "#7A5B3C")]
SEA_TONES = [(0.0, "#A3BC55"), (0.25, "#6F9640"), (0.45, "#4C7A35"), (0.62, "#35602E"), (0.78, "#A79A3F"), (0.9, "#B4582B"), (1.0, "#7B4428")]


def mat_leaf(name, tones, broad):
    """pc = (along 0..1, across -1..1, seed), pr = age 0..1. broad: side veins instead of long fibres."""
    q = Nodes(name)
    av = q.f("ABSOLUTE", q.y)
    streak = q.noise(q.vec(q.f("MULTIPLY", q.x, 1.6), q.f("MULTIPLY", q.y, 3.0 if broad else 7.0), q.z), 1.5, 4.0, 0.65)
    blot = q.noise(q.vec(q.f("MULTIPLY", q.x, 6.0), q.y, q.f("ADD", q.z, 9.0)), 1.0, 5.0, 0.65)
    rnd = q.n("ShaderNodeTexWhiteNoise", {"W": q.z}, noise_dimensions="1D").outputs["Value"]
    age = q.f("ADD", q.pr, q.f("MULTIPLY", q.f("SUBTRACT", blot, 0.5), 0.35))
    col = q.tones(age, tones)
    col = q.shade(col, q.ramp(streak, 0.3, 0.7, (0.78, 1.2)))
    # dry tip and rim, different on every leaf
    tip0 = q.ramp(rnd, 0.0, 1.0, (0.84, 1.5) if broad else (0.62, 1.12))
    dry = q.f("ADD", q.f("ADD", q.x, q.f("MULTIPLY", q.f("SUBTRACT", streak, 0.5), 0.5)), q.f("MULTIPLY", av, 0.06))
    dry = q.f("MULTIPLY", q.ramp(q.f("SUBTRACT", dry, tip0), 0.0, 0.10), 0.9)
    col = q.mix(dry, col, q.mix(q.ramp(blot, 0.4, 0.6), "#B08F55", "#73512F"))
    spots = q.ramp(q.noise(q.vec(q.f("MULTIPLY", q.x, 9.0), q.f("MULTIPLY", q.y, 2.0), q.z), 2.2, 3.0, 0.5), 0.66, 0.70)
    col = q.mix(q.f("MULTIPLY", spots, 0.6), col, "#7D6136")
    vein = q.ramp(av, 0.14, 0.05)
    h = q.f("SUBTRACT", q.f("MULTIPLY", streak, 0.6), q.f("MULTIPLY", vein, 0.7))
    if broad:
        w = q.f("SINE", q.f("MULTIPLY", q.f("SUBTRACT", q.x, q.f("MULTIPLY", av, 0.16)), 50.0))
        side = q.ramp(w, 0.75, 1.0)
        vein = q.f("MAXIMUM", vein, q.f("MULTIPLY", side, 0.55))
        h = q.f("SUBTRACT", h, q.f("MULTIPLY", side, 0.4))
    col = q.mix(q.f("MULTIPLY", vein, 0.45), col, "#C9C885")
    col = q.shade(col, q.ramp(q.x, 0.0, 0.22, (0.6, 1.0)))  # shadow where the leaf leaves the stem
    q.end(col, q.ramp(streak, 0.3, 0.7, (0.46, 0.66)), h, 0.0025)


def mat_stem(name):
    """Midribs: pc = (around 0..1, -, along in metres), pr = age."""
    q = Nodes(name)
    g = q.noise(q.mul(q.pc, (9.0, 9.0, 0.9)), 2.0, 6.0, 0.65)
    col = q.tones(q.f("ADD", q.pr, q.f("MULTIPLY", q.f("SUBTRACT", g, 0.5), 0.3)),
                  [(0.0, "#B9C06A"), (0.35, "#94A04A"), (0.6, "#9C8F4A"), (0.8, "#9A7848"), (1.0, "#6E5136")])
    col = q.mix(q.ramp(q.z, 0.75, 0.05), col, q.mix(q.ramp(g, 0.35, 0.65), "#8F6C42", "#5E4429"))
    q.end(col, 0.6, g, 0.004)


def mat_palm_bark(name):
    """pc = (round the trunk x, y, along), pr = ring number (whole number = leaf scar)."""
    q = Nodes(name)
    pos = q.geo.outputs["Position"]
    fib = q.noise(q.mul(q.pc, (28.0, 28.0, 2.6)), 2.4, 8.0, 0.68, 0.5)
    patch = q.noise(q.mul(q.pc, (4.8, 4.8, 1.1)), 1.7, 5.0, 0.6)
    ph = q.f("FRACT", q.f("ADD", q.pr, q.f("MULTIPLY", q.f("SUBTRACT", q.noise(q.mul(q.pc, (8.0, 8.0, 5.0)), 2.0, 4.0), 0.5), 0.22)))
    groove = q.f("MULTIPLY", q.ramp(ph, 0.0, 0.05), q.ramp(ph, 0.30, 0.10))
    lip = q.ramp(ph, 0.70, 0.97)
    col = q.mix(q.ramp(fib, 0.34, 0.66), "#5F5346", "#A79A87")
    col = q.mix(q.f("MULTIPLY", q.ramp(patch, 0.42, 0.6), 0.7), col, "#7E6A52")
    col = q.mix(q.f("MULTIPLY", q.ramp(q.noise(pos, 2.3, 5.0, 0.65), 0.5, 0.62), 0.45), col, "#54493D")  # damp dark patches
    col = q.mix(q.f("MULTIPLY", lip, 0.5), col, "#BDB19C")
    col = q.mix(q.f("MULTIPLY", groove, q.ramp(patch, 0.3, 0.7, (0.85, 0.35))), col, "#3A2F26")
    crack = q.ramp(q.noise(q.mul(q.pc, (36.0, 36.0, 1.5)), 1.5, 5.0, 0.6, 1.2), 0.37, 0.32)
    col = q.mix(q.f("MULTIPLY", crack, 0.85), col, "#2C231C")
    lich = q.ramp(q.noise(pos, 9.0, 8.0, 0.7), 0.60, 0.66)
    col = q.mix(q.f("MULTIPLY", lich, 0.5), col, q.mix(q.ramp(patch, 0.4, 0.6), "#C2C0AC", "#7F8A62"))
    z = q.n("ShaderNodeSeparateXYZ", {0: pos}).outputs[2]
    foot = q.f("MULTIPLY", q.ramp(z, 0.75, 0.05), q.ramp(fib, 0.25, 0.6))
    col = q.cavity(q.mix(q.f("MULTIPLY", foot, 0.7), col, "#6B4C34"), 0.12)
    h = q.f("SUBTRACT", q.f("ADD", q.f("MULTIPLY", fib, 0.7), q.f("MULTIPLY", lip, 0.5)), q.f("ADD", q.f("MULTIPLY", groove, 0.7), q.f("MULTIPLY", crack, 0.8)))
    q.end(col, q.ramp(fib, 0.3, 0.7, (0.95, 0.78)), h, 0.012)


def mat_sea_bark(name):
    """pc = (x, y around the branch, along) in metres."""
    q = Nodes(name)
    pos = q.geo.outputs["Position"]
    warp = q.noise(q.mul(q.pc, (9.0, 9.0, 4.0)), 1.0, 5.0, 0.6)
    v = q.n("ShaderNodeVectorMath", {0: q.mul(q.pc, (24.0, 24.0, 3.4)), 1: q.mul(q.vec(warp, warp, warp), (2.2, 1.6, 1.8))}, operation="ADD").outputs[0]
    ridge = q.ramp(q.n("ShaderNodeTexVoronoi", {"Vector": v, "Scale": 1.0}, feature="DISTANCE_TO_EDGE").outputs["Distance"], 0.02, 0.26)
    fine = q.noise(q.mul(q.pc, (30.0, 30.0, 7.0)), 1.6, 8.0, 0.7)
    patch = q.noise(pos, 2.6, 5.0, 0.6)
    col = q.mix(q.ramp(fine, 0.35, 0.66), "#66584A", "#A39380")
    col = q.mix(q.ramp(ridge, 0.45, 0.0, (0.0, 0.7)), col, "#33281F")
    col = q.mix(q.f("MULTIPLY", q.ramp(patch, 0.5, 0.66), 0.45), col, "#8A6C50")
    lich = q.f("MULTIPLY", q.ramp(q.noise(pos, 11.0, 8.0, 0.7), 0.58, 0.63), ridge)
    col = q.mix(q.f("MULTIPLY", lich, 0.55), col, q.mix(q.ramp(patch, 0.4, 0.55), "#C6C8B4", "#8C9568"))
    z = q.n("ShaderNodeSeparateXYZ", {0: pos}).outputs[2]
    col = q.mix(q.f("MULTIPLY", q.ramp(z, 0.5, 0.0), q.ramp(fine, 0.3, 0.6, (0.2, 0.7))), col, "#8B7756")
    q.end(q.cavity(col, 0.15), q.ramp(fine, 0.3, 0.7, (0.95, 0.78)), q.f("ADD", ridge, q.f("MULTIPLY", fine, 0.45)), 0.016)


def mat_husk(name):
    """Dry fibre: roots, old leaf stubs, fibre cloth. pc = (x, y, along) in metres, pr = tone."""
    q = Nodes(name)
    f = q.noise(q.mul(q.pc, (70.0, 70.0, 5.0)), 1.5, 6.0, 0.65, 0.4)
    col = q.tones(q.f("ADD", q.pr, q.f("MULTIPLY", q.f("SUBTRACT", f, 0.5), 1.3)), [(0.0, "#3B2A1D"), (0.4, "#73543A"), (0.7, "#9B7B55"), (1.0, "#BFA67C")])
    q.end(q.cavity(col, 0.1), 0.92, f, 0.006)


def mat_root(name):
    """Grey-brown root skin, sandy near the ground."""
    q = Nodes(name)
    f = q.noise(q.mul(q.pc, (60.0, 60.0, 9.0)), 1.5, 7.0, 0.7, 0.6)
    col = q.tones(q.f("ADD", q.pr, q.f("MULTIPLY", q.f("SUBTRACT", f, 0.5), 1.2)), [(0.0, "#3A2E25"), (0.35, "#64513F"), (0.7, "#8C7861"), (1.0, "#AA9A83")])
    q.end(q.cavity(col, 0.08), 0.95, f, 0.008)


def mat_coco(name):
    q = Nodes(name)
    f = q.noise(q.mul(q.pc, (14.0, 14.0, 5.0)), 2.0, 6.0, 0.65)
    col = q.tones(q.f("ADD", q.pr, q.f("MULTIPLY", q.f("SUBTRACT", f, 0.5), 0.45)), [(0.0, "#6E8A36"), (0.4, "#A09A42"), (0.65, "#B5793A"), (1.0, "#6B4A30")])
    col = q.mix(q.ramp(q.z, 0.085, 0.125, (0.0, 0.9)), col, "#4A3522")  # the cap at the stalk
    q.end(col, 0.55, f, 0.004)


# -- shapes ---------------------------------------------------------------------------------------------------------
def tube(pts, rad, sides):
    """rad: list of radii or function (ring, side angle) -> radius. Returns (coords, faces, pc)."""
    P = [Vector(p) for p in pts]
    co, faces, pc, up, run = [], [], [], None, 0.0
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if up is None:
            up = Vector((1, 0, 0)) if abs(d.x) < 0.8 else UP
        up = (up - d * up.dot(d)).normalized()
        side = d.cross(up)
        run += (p - P[i - 1]).length if i else 0.0
        for k in range(sides):
            a = 2 * math.pi * k / sides
            r = rad(i, a) if callable(rad) else rad[i]
            co.append(p + (up * math.cos(a) + side * math.sin(a)) * r)
            pc.append((math.cos(a) * r, math.sin(a) * r, run))
    for i in range(len(P) - 1):
        for k in range(sides):
            j = (k + 1) % sides
            faces.append((i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k))
    return co, faces, pc


def strip(p, d, w, length, width, shape, bend, n_up):
    """A leaf blade: stations of `shape` [(along, width)], the last one is the tip. bend(d, along) -> new direction.
    Returns left/right points; the face normal looks to n_up."""
    if w.cross(d).dot(n_up) < 0:
        w = -w
    co, last = [], 0.0
    for t, hw in shape:
        p = p + d * (t - last) * length
        last = t
        d = bend(d, t)
        w = (w - d * w.dot(d)).normalized()
        co += [p.copy()] if hw <= 0 else [p - w * hw * width * 0.5, p + w * hw * width * 0.5]
    return co


def strip_faces(shape):
    """Same order for every blade, so they can share UVs. A zero width is one point (base or tip)."""
    rows, c = [], 0
    for _, hw in shape:
        k = 1 if hw <= 0 else 2
        rows.append(list(range(c, c + k)))
        c += k
    return [tuple(a + b[::-1]) for a, b in zip(rows, rows[1:])]


LEAFLET = [(0.0, 0.45), (0.22, 1.0), (0.55, 0.9), (0.82, 0.5), (1.0, 0.0)]
BROAD = [(0.0, 0.0), (0.34, 0.72), (0.72, 1.0), (1.0, 0.36)]  # sea almond: widest near the end
CLOTH = [(0.0, 1.0), (0.3, 1.1), (0.62, 0.75), (0.85, 0.5), (1.0, 0.0)]


class Tree:
    def __init__(self, name, seed):
        self.a, self.rng = Asset(name, seed), random.Random(seed)
        mat_leaf("palm_leaf", PALM_TONES, False)
        mat_leaf("sea_leaf", SEA_TONES, True)
        mat_stem("palm_stem")
        mat_palm_bark("palm_bark")
        mat_sea_bark("sea_bark")
        mat_husk("husk")
        mat_coco("coco")
        mat_root("root")
        self.parts, self.real, self.nv, self.nf, self.slot = [], [], 0, 0, 0

    # step 1: the sheet
    def part(self, co, faces, mat, pc, pr, density=1.0, here=True):
        """here: a one-off part that is also in the tree at this place. Otherwise a template, moved out of the way."""
        a = self.a
        if mat not in a.mats:
            a.mats.append(mat)
        off = Vector()
        if not here:
            off = Vector((60 + (self.slot % 12) * 0.9, 60 + (self.slot // 12) * 4.0, 5))
            self.slot += 1
        vs = []
        for i, c in enumerate(co):
            v = a.bm.verts.new(Vector(c) + off)
            v[a.pc], v[a.pr] = Vector(pc[i]), pr[i] if isinstance(pr, list) else pr
            vs.append(v)
        for i, f in enumerate(faces):
            g = a.bm.faces.new([vs[k] for k in f])
            g.material_index, g.smooth, g[a.td] = a.mats.index(mat), len(f) < 5, density[i] if isinstance(density, list) else density
        self.parts.append((self.nv, self.nf, faces, len(co)))
        self.nv += len(co)
        self.nf += len(faces)
        if here:
            self.put(len(self.parts) - 1, co)
        return len(self.parts) - 1

    def put(self, tid, co):
        assert len(co) == self.parts[tid][3]
        self.real.append((tid, co))

    def blades(self, mat, shape, ages, length, width, density):
        """Flat template leaves, one per age value."""
        out = []
        for age in ages:
            co = strip(Vector(), Vector((0, 1, 0)), Vector((1, 0, 0)), length, width, shape, lambda d, t: d, UP)
            pc, seed = [], self.rng.uniform(0, 90)
            for t, hw in shape:
                pc += [(t, 0.0, seed)] if hw <= 0 else [(t, -1.0, seed), (t, 1.0, seed)]
            out.append((age, self.part(co, strip_faces(shape), mat, pc, age, density, here=False)))
        return out

    def near(self, lib, age):
        """A random template close to this age."""
        return self.rng.choice(sorted(lib, key=lambda x: abs(x[0] - age))[:5])[1]

    # step 2: bake the sheet, then build the tree
    def finish(self, tex, shots):
        sheet = self.a.finish(tex=tex, preview=False)
        sm, uv0 = sheet.data, sheet.data.uv_layers.active.data
        co, faces, uvs, smooth = [], [], [], []
        for tid, pts in self.real:
            v0, f0, fs, _ = self.parts[tid]
            b = len(co)
            co += [tuple(p) for p in pts]
            for i, f in enumerate(fs):
                p = sm.polygons[f0 + i]
                at = {sm.loops[li].vertex_index - v0: uv0[li].uv.copy() for li in p.loop_indices}
                faces.append([b + k for k in f])
                uvs += [at[k] for k in f]
                smooth.append(p.use_smooth)
        name, mat = self.a.name, sm.materials[0]
        bpy.data.objects.remove(sheet)
        sm.name = "sheet"
        me = bpy.data.meshes.new(name)
        me.from_pydata(co, [], faces)
        me.materials.append(mat)
        layer = me.uv_layers.new(name="UVMap")
        for i, u in enumerate(uvs):
            layer.data[i].uv = u
        me.polygons.foreach_set("use_smooth", smooth)
        me.update()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                 axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
        lo = [min(c[i] for c in co) for i in range(3)]
        hi = [max(c[i] for c in co) for i in range(3)]
        print("[TREE] %s: %d tris, box %s..%s, %d parts from %d templates" % (
            name, sum(len(f) - 2 for f in faces), [round(x, 2) for x in lo], [round(x, 2) for x in hi], len(self.real), len(self.parts)))
        lo[2] = 0.0
        mid = [(a + b) / 2 for a, b in zip(lo, hi)]
        half = [(b - a) * 0.3 for a, b in zip(lo, hi)]
        shoot(name, ([m - h for m, h in zip(mid, half)], [m + h for m, h in zip(mid, half)]), cam=(0.5, -1.6, 0.12), size=(1000, 1000), lens=50, target=mid)
        for tag, target, r, cam in shots:
            t = Vector(target)
            shoot(name + "_" + tag, (t - Vector((r, r, r)), t + Vector((r, r, r))), cam=cam, size=(1000, 760), target=target)


def check_trunk(name, pts, rad):
    """The chopping spot needs a straight round column."""
    for z0, z1, lim in ((0.0, 1.7, 0.10), (1.7, 2.5, 0.35)):
        off = max(math.hypot(p[0], p[1]) for p in pts if z0 - 0.01 <= p[2] <= z1 + 0.05)
        rr = [r for p, r in zip(pts, rad) if z0 <= p[2] <= z1]
        print("[TREE] %s z %.1f-%.1f: centre off by %.3f (limit %.2f), radius %.3f-%.3f" % (name, z0, z1, off, lim, min(rr), max(rr)))


# -- palms ----------------------------------------------------------------------------------------------------------
def palm(name, seed, tex, top, lean, fronds, leaflets, length, trunk_r, dead=0, nuts=0, young=False, roots=50, kink=0.0, shots=()):
    """top: height of the trunk; lean: slope of the trunk above the chopping spot (tan); length: of a full-grown frond."""
    t = Tree(name, seed)
    R = t.rng

    def centre(z):
        x, y, n = 0.0, 0.0, 40
        for i in range(n if z > 0 else 0):
            u = z * (i + 0.5) / n
            x += lean * step(u, 1.3, lerp(1.3, top, 0.75)) * (1 - 0.45 * step(u, top * 0.7, top * 1.02)) * z / n
            y += kink * step(u, 1.6, 3.0) * math.sin((u - 1.6) * 1.1) * z / n
        return Vector((x, y, z))

    def base_r(z):
        r = lerp(trunk_r[0], trunk_r[1], step(z, 0.1, 0.5 if young else 1.3))
        r = lerp(r, trunk_r[2], step(z, 0.2 if young else 1.7, top))
        return r + 0.035 * step(z, 0.16, -0.05) + 0.006 * math.sin(z * 2.9 + seed) * step(z, 1.6, 2.4)

    # trunk with a ledge at every leaf scar (higher up only at every second one; the texture has them all)
    rows, z, ring = [(-0.4, 0, 0.4, 0, 0), (-0.12, 0, 0.5, 0, 0), (0.04, 0, 0.6, 0, 0)], 0.14, 1  # z, ledge, ring number, slant
    while z < top - 0.06:
        gap = (R.choice((0.07, 0.095, 0.115, 0.15)) * R.uniform(0.9, 1.1) if z < 2.6 else R.uniform(0.19, 0.25)) * (0.75 if young else 1.0)
        lip, sl, sa = R.uniform(0.003, 0.012), R.uniform(0, 0.014), R.uniform(0, 6.28)
        n = 1 if z < 2.6 else 2
        rows += [(z, lip, ring, sl, sa), (z + 0.03, -lip * 0.5, ring + n * 0.03 / gap, sl, sa)]
        ring += n
        z += gap
    rows.append((top, 0, ring, 0, 0))
    zs, sides = [r[0] for r in rows], 14
    pts, rad = [centre(z) for z in zs], [base_r(r[0]) + r[1] for r in rows]
    co, faces, pc = tube(pts, lambda i, a: rad[i] * (1 + 0.025 * math.sin(2 * a + zs[i] * 0.7) + 0.015 * math.sin(3 * a - zs[i])), sides)
    for i, r in enumerate(rows):  # scars are never level
        for k in range(sides):
            co[i * sides + k].z += r[3] * math.sin(2 * math.pi * k / sides + r[4])
    pc = [(x / rad[i // sides] * 0.25, y / rad[i // sides] * 0.25, zs[i // sides]) for i, (x, y, _) in enumerate(pc)]
    dens = [1.0 if zs[i // sides] < 2.2 else 0.5 if zs[i // sides] < 4 else 0.36 for i in range(len(faces))]
    t.part(co, faces, "palm_bark", pc, [float(rows[i // sides][2]) for i in range(len(co))], dens)
    if not young:
        check_trunk(name, pts, rad)

    # roots: a skirt of finger-thick roots that run down into the ground
    def root_tube(path, r):
        return tube(path, [r * 0.9, r * 1.1, r, r * 0.85, r * 0.6], 5)

    lib = []
    for i in range(5):
        c, f, p = root_tube([Vector((0, 0.13 * k, 0)) for k in range(5)], 0.022)
        lib.append(t.part(c, f, "root", [(x, y, s + i * 3) for x, y, s in p], 0.22 + 0.1 * i, 0.9, here=False))
    for i in range(roots):
        a = 2 * math.pi * (i + R.uniform(-0.35, 0.35)) / roots
        z0, out, r0 = R.uniform(0.13, 0.36) * (0.7 if young else 1), R.uniform(0.0, 0.2), base_r(0.15)
        rr = [base_r(z0) - 0.015, base_r(z0 * 0.6) + 0.012, r0 + 0.03 + out * 0.45, r0 + 0.04 + out, r0 + 0.06 + out * 1.4]
        zz = [z0, z0 * 0.66, 0.05, -0.12, -0.4]
        tw = R.uniform(-0.55, 0.55)
        an = [a + tw * k / 4 + R.uniform(-0.09, 0.09) for k in range(5)]
        path = [Vector((math.cos(b) * q, math.sin(b) * q, h)) for b, q, h in zip(an, rr, zz)]
        t.put(lib[i % 5], root_tube(path, R.uniform(0.010, 0.024))[0])

    # crown frame: the trunk's own direction, half turned upright
    head = pts[-1]
    axis = ((pts[-1] - pts[-4]).normalized() + UP * 0.8).normalized()
    tilt = UP.rotation_difference(axis).to_matrix()
    rt = base_r(top)

    # old leaf stubs round the neck
    def stub(p, d, side, w, l):
        nrm, c = side.cross(d).normalized(), []
        for s, ws, th in ((0.0, 1.0, 0.25), (0.45, 0.72, 0.22), (1.0, 0.5, 0.2)):
            m = p + d * l * s + nrm * (0.18 * l * s * s)
            c += [m - side * w * ws * 0.5, m + nrm * w * th * 0.45, m + side * w * ws * 0.5, m - nrm * w * th * 0.55]
        f = [(r * 4 + k, r * 4 + k2, r * 4 + 4 + k2, r * 4 + 4 + k) for r in (0, 1) for k, k2 in ((0, 1), (1, 2), (2, 3), (3, 0))]
        return c, f + [(8, 9, 10, 11)]

    lib = []
    for i in range(4):
        c, f = stub(Vector(), Vector((0, 1, 0)), Vector((1, 0, 0)), 0.14, 0.34)
        lib.append(t.part(c, f, "husk", [(v.x, v.z, v.y + i) for v in c], R.uniform(0.3, 0.75), 0.6, here=False))
    for i in range(10 if young else 18):
        a, h = i * GOLD, 0.02 - 0.42 * i / 17.0
        out = tilt @ Vector((math.cos(a), math.sin(a), 0))
        p = centre(top + h) + out * (base_r(min(top, top + h)) - 0.02)
        d = (axis + out * R.uniform(0.35, 0.95)).normalized()
        t.put(lib[i % 4], stub(p, d, axis.cross(out).normalized(), R.uniform(0.11, 0.17), R.uniform(0.16, 0.36))[0])

    # ragged fibre cloth between the stubs
    lib = []
    for i in range(3):
        c = strip(Vector(), Vector((0, 1, 0)), Vector((1, 0, 0)), 0.5, 0.14, CLOTH, lambda d, u: d, UP)
        lib.append(t.part(c, strip_faces(CLOTH), "husk", [(v.x, i * 2.0, v.y) for v in c], 0.35 + 0.12 * i, 0.6, here=False))
    for i in range(8 if young else 14):
        a = i * GOLD + 0.7
        out = tilt @ Vector((math.cos(a), math.sin(a), 0))
        p = head + out * (rt + 0.015) + axis * R.uniform(-0.05, 0.16)
        g = R.uniform(0.1, 0.5)
        t.put(lib[i % 3], strip(p, (out * 0.5 - axis).normalized(), axis.cross(out), R.uniform(0.25, 0.6) * (0.5 if young else 1), R.uniform(0.08, 0.16), CLOTH,
                                lambda d, u: (d + Vector((0, 0, -1)) * g - out * 0.12).normalized(), out))

    # frond midribs: four-sided, broad and clasping at the base
    NR = 10
    prof = [(1.0, 0.45), (0.62, 0.5), (0.42, 0.6), (0.34, 0.7), (0.28, 0.75), (0.22, 0.8), (0.17, 0.85), (0.12, 0.9), (0.08, 1.0), (0.04, 1.0)]

    def rib(path, frame, w):
        c = []
        for (pw, pt), p, (T, S, U) in zip(prof, path, frame):
            s = S if S.cross(U).dot(T) > 0 else -S
            c += [p + s * w * pw * 0.5, p + U * w * pw * pt * 0.4, p - s * w * pw * 0.5, p - U * w * pw * pt * 0.5]
        return c

    rib_faces = [(r * 4 + k, r * 4 + (k + 1) % 4, r * 4 + 4 + (k + 1) % 4, r * 4 + 4 + k) for r in range(NR - 1) for k in range(4)]
    ribs = []
    for age in (0.0, 0.2, 0.4, 0.6, 1.0):
        c = rib([Vector((0, length * i / (NR - 1), 0)) for i in range(NR)], [(Vector((0, 1, 0)), Vector((1, 0, 0)), UP)] * NR, 0.12)
        ribs.append((age, t.part(c, rib_faces, "palm_stem", [((i % 4) / 4.0, age * 5, v.y) for i, v in enumerate(c)], age, 0.4, here=False)))

    ages = [i / 33.0 for i in range(34)] + [0.30, 0.34, 0.38, 0.42, 0.45, 0.48, 0.5, 0.53, 0.56, 0.4, 0.46, 0.52]
    lib = t.blades("palm_leaf", LEAFLET, ages, 0.72, 0.052, 1.15)
    for i in range(fronds + dead):
        is_dead = i >= fronds
        old = 1.0 if is_dead else i / (fronds - 1)
        az = math.radians(245 + 105 * (i - fronds) + R.uniform(-20, 20)) if is_dead else i * GOLD + R.uniform(-0.18, 0.18)
        if is_dead:
            p0, p1, L = -48, -87, length * 0.82
        elif young:
            p0, p1, L = lerp(86, 22, old ** 0.9), lerp(62, -48, old ** 0.8), length * lerp(0.75, 1.0, math.sin(old * 2.4))
        else:
            p0, p1, L = lerp(88, -14, old ** 0.85), lerp(66, -78, old ** 0.62), length * lerp(0.62, 1.0, step(old, 0.0, 0.35))
        p0, p1, L = p0 + R.uniform(-7, 7), p1 + R.uniform(-3, 3) * (1 if is_dead else 3), L * R.uniform(0.92, 1.05)
        az1 = az + R.uniform(-0.28, 0.28)
        roll0, roll1 = R.uniform(-0.15, 0.15), R.uniform(-0.75, 0.75)
        out = tilt @ Vector((math.cos(az), math.sin(az), 0))
        p = head + axis * lerp(0.14, -0.16, old) + out * rt * lerp(0.15, 0.85, min(1, old * 2.5))
        path, frame, fine = [], [], 60
        for k in range(fine + 1):
            u = k / fine
            pit, b = math.radians(lerp(p0, p1, u ** 1.15)), lerp(az, az1, u)
            T = tilt @ Vector((math.cos(b) * math.cos(pit), math.sin(b) * math.cos(pit), math.sin(pit)))
            S = tilt @ Vector((-math.sin(b), math.cos(b), 0))
            U = tilt @ Vector((-math.cos(b) * math.sin(pit), -math.sin(b) * math.sin(pit), math.cos(pit)))
            q = Matrix.Rotation(lerp(roll0, roll1, u), 3, T)
            path.append(p.copy())
            frame.append((T, q @ S, q @ U))
            p = p + T * L / fine
        at = [round(k * fine / (NR - 1)) for k in range(NR)]
        tone = 1.0 if is_dead else lerp(0.08, 0.62, old ** 0.6) if old < 0.86 else R.uniform(0.62, 0.78)
        t.put(min(ribs, key=lambda x: abs(x[0] - tone))[1], rib([path[k] for k in at], [frame[k] for k in at], R.uniform(0.105, 0.13) * (0.8 if young else 1.0)))
        # leaflets
        n = int(leaflets * (0.8 if is_dead else 1.0) * lerp(0.72, 1.0, step(old, 0.0, 0.3))) // 2
        torn = 0.22 if is_dead else lerp(0.0, 0.12, old)
        hole = R.uniform(0.3, 0.9) if old > 0.45 and R.random() < 0.6 else -1  # a bite the wind took
        hole_side = R.choice((-1, 1))
        start = 0.10 if young else 0.17
        for j in range(n):
            for sd in (-1, 1):
                u = start + (0.985 - start) * (j + 0.5 * (sd > 0) + R.uniform(-0.2, 0.2)) / n
                if R.random() < torn or (abs(u - hole) < 0.035 and sd == hole_side):
                    continue
                u = min(0.995, max(start, u))
                k = min(fine - 1, int(u * fine))
                T, S, U = frame[k]
                q = path[k].lerp(path[k + 1], u * fine - k)
                v = (u - start) / (1 - start)
                ll = 0.74 * (length / 3.3) ** 0.7 * (0.42 + 0.58 * math.sin(math.pi * min(1, v * 0.86 + 0.16)) ** 0.8 if v * 0.86 + 0.16 < 1 else 0.42) * R.uniform(0.86, 1.1)
                if R.random() < 0.05 + 0.1 * old:
                    ll *= R.uniform(0.35, 0.7)  # torn off
                fwd = math.radians(lerp(22, 66, v ** 1.3) + R.uniform(-6, 6))
                lift = lerp(0.55, 0.12, old) + R.uniform(-0.12, 0.12)
                d = (S * sd * math.cos(fwd) + T * math.sin(fwd) + U * lift).normalized()
                sag = lerp(0.12, 0.42, old) * R.uniform(0.7, 1.4) + (0.5 if is_dead else 0)
                w = Matrix.Rotation(R.uniform(-0.5, 0.5) + sd * 0.35, 3, d) @ T
                tid = t.near(lib, min(1, max(0, tone + R.uniform(-0.09, 0.09) + (0.22 if R.random() < 0.05 else 0))))
                t.put(tid, strip(q, d, w, ll, 0.062 * R.uniform(0.8, 1.15) * (0.75 + 0.25 * ll / 0.74), LEAFLET,
                                 lambda d, x: (d + Vector((0, 0, -1)) * sag * (0.5 + x)).normalized(), U))

    # coconuts on their stalks
    if nuts:
        A, V = 10, 7
        unit, faces = [], []
        for a in range(V):
            th = math.pi * (a + 0.12) / (V - 0.76)
            for b in range(A):
                ph = 2 * math.pi * b / A
                r = 0.105 * math.sin(th) * (1 + 0.07 * math.cos(3 * ph))
                unit.append(Vector((r * math.cos(ph), r * math.sin(ph), 0.13 * math.cos(th))))
        for a in range(V - 1):
            for b in range(A):
                faces.append((a * A + b, (a + 1) * A + b, (a + 1) * A + (b + 1) % A, a * A + (b + 1) % A))
        faces += [tuple(range(A)), tuple(range((V - 1) * A, V * A))[::-1]]
        lib = [t.part(unit, faces, "coco", [(v.x + i, v.y, v.z) for v in unit], tone, 0.6, here=False) for i, tone in enumerate((0.1, 0.22, 0.45, 0.6, 0.92))]
        c, f, sp = tube([Vector((0, 0.15 * k, 0)) for k in range(4)], [0.016, 0.013, 0.011, 0.009], 4)
        stalk = t.part(c, f, "husk", sp, 0.7, 0.5, here=False)
        for i in range(nuts):
            a = math.radians(((-70, 60, 170) if lean < 0.5 else (-85, -15, 65))[i % 3]) + R.uniform(-0.5, 0.5)  # not into a leaning trunk
            out = tilt @ Vector((math.cos(a), math.sin(a), 0))
            s = head + out * rt * 0.8 + axis * 0.02
            e = head + out * (rt + R.uniform(0.09, 0.24)) - UP * (0.16 + 0.17 * (i // 3) + R.uniform(0, 0.06))
            t.put(stalk, tube([s, s.lerp(e, 0.4) + out * 0.10, s.lerp(e, 0.8) + out * 0.06, e], [0.016, 0.013, 0.011, 0.012], 4)[0])
            q = Matrix.Rotation(R.uniform(0, 6.28), 3, "Z") @ Matrix.Rotation(R.uniform(-0.5, 0.5), 3, "X")
            k = R.uniform(0.88, 1.1)
            t.put(lib[i % 5 if i % 7 else 4], [e - UP * 0.10 + q @ v * k for v in unit])
    t.finish(tex, shots)


# -- sea tree -------------------------------------------------------------------------------------------------------
def sea_tree(tex):
    name = "SM_Dorm_SeaTree"
    t = Tree(name, 11)
    R = t.rng

    def curve(a, b, start, n, wild=0.05):
        """From a (leaving in direction start) to b, with some crooked growth."""
        a, b = Vector(a), Vector(b)
        l = (b - a).length
        c1, c2 = a + Vector(start).normalized() * l * 0.42, b - ((b - a).normalized() * 0.6 + UP * 0.35) * l * 0.3
        out = []
        for i in range(n + 1):
            u = i / n
            p = a * (1 - u) ** 3 + c1 * 3 * u * (1 - u) ** 2 + c2 * 3 * u * u * (1 - u) + b * u ** 3
            if 0 < i < n:
                p += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * wild * l
            out.append(p)
        return out

    def limb(path, r0, r1, sides, dens):
        n = len(path) - 1
        rad = [lerp(r0, r1, (i / n) ** 0.8) * (1.18 if i == 0 else 1.0) * R.uniform(0.95, 1.06) for i in range(n + 1)]
        c, f, p = tube(path, lambda i, a: rad[i] * (1 + 0.07 * math.sin(2 * a + i * 1.3) + 0.05 * math.sin(3 * a - i * 0.9)), sides)
        o = R.uniform(0, 40)
        t.part(c, f, "sea_bark", [(x, y, s + o) for x, y, s in p], 0.5, dens)

    # trunk with buttress ridges that run into the roots
    zs = [-0.4, -0.2, -0.05, 0.08, 0.2, 0.34, 0.5, 0.7, 0.9, 1.1, 1.3, 1.5, 1.7, 1.9, 2.08, 2.2, 2.28, 2.31]
    pts = [Vector((0.16 * step(z, 1.4, 2.6) + 0.03 * math.sin(z * 2.2) * step(z, 0.2, 0.8), 0.03 * math.sin(z * 1.7 + 1) * step(z, 0.2, 0.8), z)) for z in zs]
    rad = [lerp(0.285, 0.25, step(z, 0.2, 1.5)) * (1.0 - 0.96 * step(z, 2.1, 2.33)) for z in zs]
    lobes = [0.35, 1.5, 2.7, 3.75, 5.15]

    def tr(i, a):
        z, k = zs[i], 0.0
        for b in lobes:
            d = math.atan2(math.sin(a - b - 0.12 * z), math.cos(a - b - 0.12 * z))
            k = max(k, math.exp(-(d / 0.27) ** 2))
        flare = 0.20 * step(z, 0.42, -0.1) + 0.055 * step(z, 1.9, 0.3)
        return rad[i] * (0.97 + 0.03 * math.sin(7 * a + z * 2) - 0.05 * step(z, 0.3, 1.2)) + (flare * k - 0.018 * (1 - k)) * 0.9

    c, f, p = tube(pts, tr, 20)
    t.part(c, f, "sea_bark", p, 0.5, [1.0 if zs[i // 20] < 2.2 else 0.7 for i in range(len(f))])
    check_trunk(name, pts, rad)
    for b in lobes:  # roots that show on slopes
        s, d = R.uniform(-0.2, 0.2), Vector((math.cos(b), math.sin(b), 0))
        e = Vector((math.cos(b + s), math.sin(b + s), 0))
        limb([d * 0.22 + UP * 0.12, d * 0.38 + UP * 0.02, d * 0.5 + e * 0.1 - UP * 0.08, e * 0.82 - UP * 0.24, e * 1.0 - UP * 0.42], 0.085, 0.03, 7, 0.7)

    # forks and the leaf pads they carry: everything is pushed to +X by the sea wind
    top = pts[-3]
    forks = [(Vector((0.95, -0.28, 3.35)), (0.75, -0.2, 0.9), 0.17), (Vector((-0.28, 0.42, 3.45)), (-0.5, 0.5, 1.0), 0.14), (Vector((0.35, -0.75, 3.3)), (0.0, -0.8, 0.9), 0.115)]
    pads = [  # centre, size, parent fork
        ((2.1, 0.35, 4.35), (1.15, 1.0, 0.5), 0), ((1.75, -1.05, 4.15), (1.05, 0.95, 0.45), 0), ((1.25, 0.0, 5.15), (1.2, 1.05, 0.6), 0),
        ((2.95, -0.35, 4.75), (1.0, 0.95, 0.45), 0), ((-0.35, 0.35, 4.75), (1.0, 0.95, 0.5), 1), ((0.75, 1.35, 4.3), (1.1, 0.95, 0.45), 1),
        ((-0.7, -0.25, 4.0), (0.75, 0.7, 0.35), 1), ((0.35, -1.25, 4.45), (1.0, 0.9, 0.48), 2)]
    ends = []
    for e, d, r in forks:
        path = curve(top - UP * 0.35 - Vector((0.05, 0, 0)), e, d, 8, 0.02)
        limb(path, r, r * 0.66, 10, 0.75)
        ends.append((path, r * 0.66))

    c, f, p = tube([Vector((0, 0.15 * k, 0)) for k in range(3)], [0.011, 0.009, 0.006], 3)
    twig = [t.part(c, f, "sea_bark", [(x, y, s + i * 2) for x, y, s in p], 0.5, 0.6, here=False) for i in range(3)]
    ages = [i / 23.0 for i in range(24)] + [0.28, 0.33, 0.38, 0.42, 0.46, 0.5, 0.54, 0.58, 0.62, 0.36, 0.44, 0.52]
    lib = t.blades("sea_leaf", BROAD, ages, 0.27, 0.15, 2.0)
    crown = Vector((1.1, 0, 4.0))
    for ctr, size, pi in pads:
        ctr, size = Vector(ctr), Vector(size)
        ppath, pr = ends[pi]
        root = ppath[-1] if R.random() < 0.6 else ppath[-2]
        main = curve(root, ctr - UP * size.z * 0.75, (ppath[-1] - ppath[-3]).normalized() + UP * 0.2, 6, 0.035)
        limb(main, pr * 0.85, 0.045, 7, 0.6)
        subs = []
        for j in range(6):
            a = 2 * math.pi * (j + R.uniform(-0.25, 0.25)) / 6
            e = ctr + Vector((math.cos(a) * size.x * 0.72, math.sin(a) * size.y * 0.72, size.z * R.uniform(-0.25, 0.35)))
            s = main[-1] if j % 3 else main[-2]
            sp = curve(s, e, (e - s).normalized() + UP * 0.35, 4, 0.05)
            limb(sp, 0.036, 0.012, 5, 0.45)
            subs += sp[1:]
        subs.append(main[-1])
        # leaf bunches: evenly over the pad, thin below, more on top
        spots, tries, want = [], 0, int(42 * size.x * size.y)
        while len(spots) < want and tries < 4000:
            tries += 1
            v = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0.45, 0.9))).normalized() * R.uniform(0.55, 1.05) ** 0.7
            s = ctr + Vector((v.x * size.x, v.y * size.y, v.z * size.z))
            if v.z < -0.45 or any((s - o).length < 0.24 * (1 - tries / 6000) for o, _ in spots):
                continue
            spots.append((s, v))
        for s, v in spots:
            b = min(subs, key=lambda q: (q - s).length)
            ax = (Vector((v.x * 0.7, v.y * 0.7, 0.55 + 0.5 * max(0, v.z))) + Vector((0.35, 0, 0)) + (s - b).normalized() * 0.35).normalized()
            if (s - b).length > 0.06:
                mid = b.lerp(s, 0.55) + UP * 0.03 + Vector((R.uniform(-1, 1), R.uniform(-1, 1), 0)) * 0.03
                t.put(R.choice(twig), tube([b, mid, s], [0.011, 0.009, 0.006], 3)[0])
            side = ax.orthogonal().normalized()
            light = step((s - crown).length, 0.8, 2.6)  # fresh leaves outside, dark ones inside
            base = lerp(0.62, 0.36, light) + R.uniform(-0.08, 0.08)
            m, a0 = R.randint(9, 12), R.uniform(0, 6.28)
            for k in range(m):
                out = Matrix.Rotation(a0 + k * GOLD, 3, ax) @ side
                op = lerp(0.15, 1.25, (k + 1) / m) + R.uniform(-0.12, 0.12)  # inner leaves stand up, outer ones lie flat
                d = (ax * math.cos(op) + out * math.sin(op)).normalized()
                w = Matrix.Rotation(R.uniform(-0.45, 0.45), 3, d) @ ax.cross(out)
                age = base + lerp(-0.22, 0.06, k / m) + R.uniform(-0.05, 0.05)
                if R.random() < 0.035:
                    age = R.uniform(0.76, 1.0)
                sag = R.uniform(0.10, 0.35)
                ll = R.uniform(0.21, 0.31) * lerp(0.7, 1.0, min(1, 2 * k / m))
                nrm = ax - out * 0.2
                bl = strip(s + ax * 0.012 * (m - k) * 0.5, d, w, ll, ll * R.uniform(0.5, 0.62), BROAD, lambda d, x: (d - UP * sag).normalized(), nrm)
                n = w.cross(d).normalized()
                n = n if n.dot(nrm) > 0 else -n
                for i in (1, 2, 3, 4):  # the two halves fold up a little
                    bl[i] = bl[i] + n * ll * 0.07
                t.put(t.near(lib, min(1, max(0, age))), bl)
    t.finish(tex, [("base", (0, 0, 1.0), 0.95, (0.7, -1.3, 0.25)), ("crown", (1.0, 0, 3.9), 1.7, (0.4, -1.4, -0.45)), ("side", (1.1, 0, 3.0), 3.2, (-1.3, 0.7, 0.2))])


BUILD = {
    "PalmA": lambda tex: palm("SM_Dorm_PalmA", 3, tex, top=6.35, lean=0.30, fronds=23, leaflets=94, length=3.3, trunk_r=(0.295, 0.245, 0.145), nuts=9, kink=0.06,
                              shots=[("base", (0, 0, 0.9), 0.9, (0.7, -1.3, 0.25)), ("crown", (0.75, 0.1, 6.3), 1.5, (0.5, -1.4, -0.45))]),
    "PalmB": lambda tex: palm("SM_Dorm_PalmB", 8, tex, top=4.6, lean=0.95, fronds=20, leaflets=94, length=3.0, trunk_r=(0.29, 0.243, 0.135), nuts=7, dead=2, kink=-0.10,
                              shots=[("base", (0, 0, 0.9), 0.9, (0.7, -1.3, 0.25)), ("crown", (1.6, -0.1, 4.5), 1.5, (0.5, -1.4, -0.45))]),
    "PalmYoung": lambda tex: palm("SM_Dorm_PalmYoung", 5, tex, top=0.55, lean=0.0, fronds=14, leaflets=76, length=2.4, trunk_r=(0.17, 0.15, 0.12), young=True, roots=24,
                                  shots=[("base", (0, 0, 0.6), 0.75, (0.7, -1.3, 0.35))]),
    "SeaTree": sea_tree,
}

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    size = next((int(x[4:]) for x in args if x.startswith("tex=")), 2048)
    for key in [x for x in args if "=" not in x] or list(BUILD):
        BUILD[key](size)
