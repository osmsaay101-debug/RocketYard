"""
G-34: trees, stump, log and ground plants of the main island, built on dorm_detail_kit and the tree tools of G-29.

  forest   SM_Nature_TreeA / TreeB / TreeC (one shared texture set T_Nature_Forest)
  stump    SM_Nature_Stump, SM_Nature_Log (T_Nature_Stump)
  ground   SM_Nature_FlowersA / FlowersB / MeadowGrass / Weed / LeafLitter / Twigs (T_Nature_Ground)
  lods     the far versions of all plants -> SourceArt/Art/MainIsland/Nature/LOD

  blender --background --factory-startup --python Tools/Blender/build_main_nature_g34.py -- [forest stump ground lods] [tex=1024]

A "sheet" with a few one-off parts and many template leaves is baked once; the plants are put together from it, each piece
with its own shape and the UVs of its template. The trunks are round, 27 cm thick (radius) up to 1.7 m: AChoppableTree cuts
its notch there. Origin: middle of the trunk on the ground.
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_dorm_trees_g29 as dorm                                               # noqa: E402
import dorm_detail_kit as kit                                                     # noqa: E402
from build_dorm_trees_g29 import GOLD, UP, Nodes, lerp, step, strip, tube         # noqa: E402

kit.OUT = os.path.join(kit.ROOT, "SourceArt", "Art", "MainIsland", "Nature")
kit.TEX = os.path.join(kit.OUT, "Textures")
LODS = os.path.join(kit.OUT, "LOD")
WOODS = [(0.0, "#93A852"), (0.22, "#6C8C40"), (0.42, "#4C7034"), (0.6, "#36582B"), (0.74, "#2A4A27"), (0.86, "#9A8A3E"), (1.0, "#7B5430")]
LEAF = [(0.0, 0.0), (0.32, 0.92), (0.68, 0.86), (1.0, 0.0)]
BLADE = [(0.0, 0.8), (0.4, 1.0), (0.75, 0.62), (1.0, 0.0)]
PETAL = [(0.0, 0.3), (0.6, 1.0), (1.0, 0.0)]


# -- materials ---------------------------------------------------------------------------------------------------------
def mat_bark(name, dark, light, moss=True):
    """pc = (x, y round the trunk, along) in metres: long plates with deep cracks between them, moss at the foot"""
    q = Nodes(name)
    pos = q.geo.outputs["Position"]
    warp = q.noise(q.mul(q.pc, (7.0, 7.0, 3.0)), 1.0, 5.0, 0.6)
    v = q.n("ShaderNodeVectorMath", {0: q.mul(q.pc, (21.0, 21.0, 4.2)), 1: q.mul(q.vec(warp, warp, warp), (2.4, 1.8, 2.2))}, operation="ADD").outputs[0]
    edge = q.n("ShaderNodeTexVoronoi", {"Vector": v, "Scale": 1.0}, feature="DISTANCE_TO_EDGE").outputs["Distance"]
    ridge = q.ramp(edge, 0.015, 0.22)
    fine = q.noise(q.mul(q.pc, (34.0, 34.0, 8.0)), 1.6, 8.0, 0.7)
    patch = q.noise(pos, 2.2, 5.0, 0.6)
    col = q.mix(q.ramp(fine, 0.34, 0.67), dark, light)
    col = q.mix(q.ramp(ridge, 0.5, 0.0, (0.0, 0.85)), col, "#221A14")
    col = q.mix(q.f("MULTIPLY", q.ramp(patch, 0.5, 0.66), 0.4), col, "#7C6148")
    lich = q.f("MULTIPLY", q.ramp(q.noise(pos, 9.0, 8.0, 0.7), 0.60, 0.65), ridge)
    col = q.mix(q.f("MULTIPLY", lich, 0.45), col, "#A9AD94")
    z = q.n("ShaderNodeSeparateXYZ", {0: pos}).outputs[2]
    if moss:
        m = q.f("MULTIPLY", q.ramp(z, 1.1, 0.0), q.ramp(q.noise(pos, 4.0, 6.0, 0.65), 0.42, 0.56))
        col = q.mix(q.f("MULTIPLY", m, 0.7), col, q.mix(q.ramp(fine, 0.35, 0.65), "#3C4A22", "#6B7A36"))
        col = q.mix(q.f("MULTIPLY", q.ramp(z, 0.28, 0.0), q.ramp(fine, 0.3, 0.6, (0.3, 0.85))), col, "#5A4530")
    q.end(q.cavity(col, 0.14), q.ramp(fine, 0.3, 0.7, (0.96, 0.82)), q.f("ADD", ridge, q.f("MULTIPLY", fine, 0.4)), 0.02)


def mat_cut(name):
    """fresh cut wood: pc = (x, y) from the heart in metres, pr = 1 on torn fibres"""
    q = Nodes(name)
    r = q.n("ShaderNodeVectorMath", {0: q.vec(q.x, q.y, 0.0)}, operation="LENGTH").outputs["Value"]
    wob = q.noise(q.vec(q.x, q.y, 0.0), 7.0, 5.0, 0.6)
    rr = q.f("ADD", r, q.f("MULTIPLY", q.f("SUBTRACT", wob, 0.5), 0.05))
    ring = q.f("SINE", q.f("MULTIPLY", rr, 420.0))
    wide = q.noise(q.vec(rr, 0.0, 0.0), 45.0, 3.0, 0.6)
    ang = q.f("ARCTAN2", q.y, q.x)
    col = q.mix(q.ramp(wide, 0.35, 0.65), "#D6B07A", "#B98850")
    col = q.mix(q.f("MULTIPLY", q.ramp(ring, 0.25, 1.0), 0.5), col, "#8A5C32")
    col = q.mix(q.ramp(rr, 0.10, 0.02, (0.0, 0.5)), col, "#8C5A34")                 # the dark heart
    col = q.mix(q.ramp(rr, 0.235, 0.262, (0.0, 0.8)), col, "#E3C796")                # sapwood
    rays = q.noise(q.vec(q.f("MULTIPLY", ang, 9.0), q.f("MULTIPLY", rr, 2.0), 3.0), 2.2, 4.0, 0.6)
    crack = q.f("MULTIPLY", q.ramp(rays, 0.335, 0.30), q.ramp(rr, 0.02, 0.07))
    col = q.mix(q.f("MULTIPLY", crack, 0.9), col, "#3B2616")
    saw = q.noise(q.mul(q.vec(q.x, q.y, 0.0), (14.0, 160.0, 1.0)), 1.0, 4.0, 0.6)    # marks of the blade
    col = q.shade(col, q.ramp(saw, 0.3, 0.7, (0.84, 1.08)))
    fib = q.noise(q.mul(q.pc, (90.0, 90.0, 6.0)), 1.5, 5.0, 0.65)
    col = q.mix(q.ramp(q.pr, 0.4, 0.6), col, q.mix(q.ramp(fib, 0.35, 0.65), "#C99A5E", "#E7CB98"))
    q.end(q.cavity(col, 0.05), 0.82, q.f("SUBTRACT", q.f("MULTIPLY", saw, 0.6), q.f("ADD", q.f("MULTIPLY", crack, 1.2), q.f("MULTIPLY", q.ramp(ring, 0.2, 1.0), 0.15))), 0.006)


def mat_petal(name, stops):
    """pc = (along, across, seed), pr = which colour"""
    q = Nodes(name)
    col = q.tones(q.pr, stops)
    col = q.shade(col, q.ramp(q.x, 0.0, 0.55, (0.62, 1.05)))
    streak = q.noise(q.vec(q.x, q.f("MULTIPLY", q.y, 5.0), q.z), 2.0, 3.0, 0.6)
    col = q.shade(col, q.ramp(streak, 0.3, 0.7, (0.88, 1.08)))
    q.end(col, 0.6, streak, 0.001)


# -- the sheet ---------------------------------------------------------------------------------------------------------
class Sheet(dorm.Tree):
    """one baked sheet, several plants"""

    def __init__(self, name, seed):
        super().__init__(name, seed)
        self.groups, self.to = {}, None

    def into(self, name):
        self.to = name
        self.groups.setdefault(name, [])

    def put(self, tid, co, nrm=None):
        assert len(co) == self.parts[tid][3]
        self.groups[self.to].append((tid, co, nrm))

    def template(self, *a, **k):
        return self.part(*a, here=False, **k)

    def solid(self, name):
        """simple collision pieces that go into the file"""
        return []

    def bake(self, tex, shots):
        """shots: {plant: [(tag, target, radius, camera)]}"""
        sheet = self.a.finish(tex=tex, preview=False)
        if self.a.name not in self.groups:                                         # the sheet itself is not a thing for the game
            os.remove(os.path.join(kit.OUT, self.a.name + ".fbx"))
        sm, uv0 = sheet.data, sheet.data.uv_layers.active.data
        out = {}
        for name, real in self.groups.items():
            co, faces, uvs, smooth, bent = [], [], [], [], []
            for tid, pts, nrm in real:
                v0, f0, fs, _ = self.parts[tid]
                b = len(co)
                co += [tuple(p) for p in pts]
                for i, f in enumerate(fs):
                    p = sm.polygons[f0 + i]
                    at = {sm.loops[li].vertex_index - v0: uv0[li].uv.copy() for li in p.loop_indices}
                    faces.append([b + k for k in f])
                    uvs += [at[k] for k in f]
                    smooth.append(p.use_smooth)
                    bent += [nrm[k] if nrm else None for k in f]
            me = bpy.data.meshes.new(name)
            me.from_pydata(co, [], faces)
            me.materials.append(sm.materials[0])
            layer = me.uv_layers.new(name="UVMap")
            for i, u in enumerate(uvs):
                layer.data[i].uv = u
            me.polygons.foreach_set("use_smooth", smooth)
            me.update()
            if any(n is not None for n in bent):
                me.normals_split_custom_set([tuple(n.normalized()) if n is not None else tuple(c.vector) for n, c in zip(bent, me.corner_normals)])
            out[name] = (me, co)
        bpy.data.objects.remove(sheet)
        for name, (me, co) in out.items():
            ob = bpy.data.objects.new(name, me)
            bpy.context.scene.collection.objects.link(ob)
            extra = self.solid(name)
            bpy.ops.object.select_all(action="DESELECT")
            bpy.context.view_layer.objects.active = ob
            for o in [ob] + extra:
                o.select_set(True)
            bpy.ops.export_scene.fbx(filepath=os.path.join(kit.OUT, name + ".fbx"), use_selection=True, apply_scale_options="FBX_SCALE_UNITS",
                                     axis_forward="X", axis_up="Z", mesh_smooth_type="FACE", use_mesh_modifiers=True, add_leaf_bones=False, bake_anim=False)
            for o in extra:
                bpy.data.objects.remove(o)
            lo, hi = [min(c[i] for c in co) for i in range(3)], [max(c[i] for c in co) for i in range(3)]
            print("[NATURE] %s: %d tris, box %s..%s" % (name, sum(len(p.vertices) - 2 for p in me.polygons), [round(x, 2) for x in lo], [round(x, 2) for x in hi]))
            for tag, target, r, cam in shots.get(name, []):
                t = Vector(target)
                kit.shoot(name + tag, (t - Vector((r, r, r)), t + Vector((r, r, r))), cam=cam, size=(1000, 800), target=target)
            bpy.data.objects.remove(ob)


# -- broadleaf trees -----------------------------------------------------------------------------------------------------
class Forest(Sheet):
    def setup(self):
        dorm.mat_leaf("wood_leaf", WOODS, True)
        mat_bark("bark_brown", "#4E4034", "#8A7763")
        mat_bark("bark_grey", "#5B5348", "#9C907F")
        self.limbs, self.arms, self.twigs = [], [], []
        for i in range(4):
            c, f, p = tube([Vector((0, 0.42 * k, 0)) for k in range(9)], [lerp(0.15, 0.06, k / 8) for k in range(9)], 8)
            self.limbs.append(self.template(c, f, "bark_grey" if i == 3 else "bark_brown", [(x, y, s + i * 5) for x, y, s in p], 0.5, density=0.6))
        for i in range(4):
            c, f, p = tube([Vector((0, 0.3 * k, 0)) for k in range(5)], [lerp(0.045, 0.016, k / 4) for k in range(5)], 5)
            self.arms.append(self.template(c, f, "bark_brown", [(x, y, s + i * 5) for x, y, s in p], 0.5, density=0.6))
        for i in range(3):
            c, f, p = tube([Vector((0, 0.17 * k, 0)) for k in range(3)], [0.012, 0.010, 0.006], 3)
            self.twigs.append(self.template(c, f, "bark_brown", [(x, y, s + i * 2) for x, y, s in p], 0.5, density=0.6))
        ages = [i / 29.0 for i in range(30)] + [0.25 + 0.5 * i / 15 for i in range(16)]
        self.lib = self.blades("wood_leaf", LEAF, ages, 0.36, 0.20, 1.5)

    def curve(self, a, b, start, n, wild):
        a, b, R = Vector(a), Vector(b), self.rng
        l = (b - a).length
        c1, c2 = a + Vector(start).normalized() * l * 0.42, b - ((b - a).normalized() * 0.6 + UP * 0.4) * l * 0.3
        out = []
        for i in range(n + 1):
            u = i / n
            p = a * (1 - u) ** 3 + c1 * 3 * u * (1 - u) ** 2 + c2 * 3 * u * u * (1 - u) + b * u ** 3
            if 0 < i < n:
                p += Vector((R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(-1, 1))) * wild * l
            out.append(p)
        return out

    def limb(self, a, b, start, r0, r1, wild=0.014, grey=False):
        path, R = self.curve(a, b, start, 8, wild), self.rng
        rad = [lerp(r0, r1, (i / 8) ** 0.8) * (1.15 if i == 0 else 1.0) * R.uniform(0.95, 1.06) for i in range(9)]
        self.put(self.limbs[3] if grey else R.choice(self.limbs[:3]), tube(path, lambda i, a: rad[i] * (1 + 0.06 * math.sin(2 * a + i)), 8)[0])
        return path, r1

    def arm(self, a, b, start, r0, r1):
        path = self.curve(a, b, start, 4, 0.05)
        self.put(self.rng.choice(self.arms), tube(path, [lerp(r0, r1, i / 4) for i in range(5)], 5)[0])
        return path

    def trunk(self, zs, centre, radius, lobes, mat, sides=18):
        """round up to 1.7 m, roots spread below 0.4 m"""
        pts, rad = [centre(z) for z in zs], [radius(z) for z in zs]

        def tr(i, a):
            z, k = zs[i], 0.0
            for b in lobes:
                d = math.atan2(math.sin(a - b - 0.15 * z), math.cos(a - b - 0.15 * z))
                k = max(k, math.exp(-(d / 0.30) ** 2))
            flare = 0.24 * step(z, 0.45, -0.12) + 0.03 * step(z, 1.4, 0.3)
            return rad[i] * (1 + 0.02 * math.sin(5 * a + z * 2)) + flare * k - 0.01 * (1 - k) * step(z, 0.6, 0.2)
        c, f, p = tube(pts, tr, sides)
        self.part(c, f, mat, p, 0.5, [1.0 if zs[i // sides] < 2.1 else 0.45 for i in range(len(f))])
        dorm.check_trunk(self.to, pts, rad)
        for b in lobes:
            s, d = self.rng.uniform(-0.25, 0.25), Vector((math.cos(b), math.sin(b), 0))
            e = Vector((math.cos(b + s), math.sin(b + s), 0))
            path = [d * 0.24 + UP * 0.13, d * 0.42 + UP * 0.03, d * 0.5 + e * 0.12 - UP * 0.05, e * 0.80 - UP * 0.16, e * 0.98 - UP * 0.34]
            self.put(self.rng.choice(self.arms), tube(path, [0.085, 0.07, 0.055, 0.04, 0.02], 5)[0])
        return pts

    def pad(self, ctr, size, tip, tip_r, crown, tone, per=33):
        """a cloud of leaf bunches on its own little branches"""
        R = self.rng
        ctr, size = Vector(ctr), Vector(size)
        subs = [tip]
        for j in range(5):
            a = 2 * math.pi * (j + R.uniform(-0.25, 0.25)) / 5
            e = ctr + Vector((math.cos(a) * size.x * 0.7, math.sin(a) * size.y * 0.7, size.z * R.uniform(-0.25, 0.4)))
            subs += self.arm(tip, e, (e - tip).normalized() + UP * 0.4, min(0.04, tip_r * 0.8), 0.012)[1:]
        spots, tries, want = [], 0, int(per * (size.x * size.y) ** 0.9)
        while len(spots) < want and tries < 4000:
            tries += 1
            v = Vector((R.gauss(0, 1), R.gauss(0, 1), R.gauss(0.4, 0.9))).normalized() * R.uniform(0.5, 1.08) ** 0.6
            s = ctr + Vector((v.x * size.x, v.y * size.y, v.z * size.z))
            if v.z < -0.5 or any((s - o).length < 0.30 * (1 - tries / 6000) for o, _ in spots):
                continue
            spots.append((s, v))
        for s, v in spots:
            b = min(subs, key=lambda q: (q - s).length)
            ax = (Vector((v.x * 0.8, v.y * 0.8, 0.5 + 0.5 * max(0, v.z))) + (s - b).normalized() * 0.35).normalized()
            if (s - b).length > 0.08:
                mid = b.lerp(s, 0.55) + UP * 0.03
                self.put(R.choice(self.twigs), tube([b, mid, s], [0.012, 0.010, 0.006], 3)[0])
            side = ax.orthogonal().normalized()
            light = step((s - crown).length, 0.9, 3.0)
            base = lerp(tone[1], tone[0], light) + R.uniform(-0.07, 0.07)
            outward = ((s - crown).normalized() + (s - ctr).normalized() * 0.8 + UP * 0.35).normalized()
            m, a0 = R.randint(8, 10), R.uniform(0, 6.28)
            for k in range(m):
                out = Matrix.Rotation(a0 + k * GOLD, 3, ax) @ side
                op = lerp(0.2, 1.4, (k + 1) / m) + R.uniform(-0.12, 0.12)
                d = (ax * math.cos(op) + out * math.sin(op)).normalized()
                w = Matrix.Rotation(R.uniform(-0.45, 0.45), 3, d) @ ax.cross(out)
                age = base + lerp(-0.16, 0.06, k / m) + R.uniform(-0.05, 0.05)
                if R.random() < 0.02:
                    age = R.uniform(0.82, 1.0)
                sag = R.uniform(0.12, 0.4)
                ll = R.uniform(0.30, 0.42) * lerp(0.75, 1.0, min(1, 2 * k / m))
                nrm = ax - out * 0.2
                bl = strip(s + ax * 0.012 * (m - k) * 0.5, d, w, ll, ll * R.uniform(0.52, 0.64), LEAF, lambda d, x: (d - UP * sag).normalized(), nrm)
                n = w.cross(d).normalized()
                n = n if n.dot(nrm) > 0 else -n
                for i in (1, 2, 3, 4):
                    bl[i] = bl[i] + n * ll * 0.08
                self.put(self.near(self.lib, min(1, max(0, age))), bl, [(n + outward * 0.9).normalized()] * len(bl))   # soft light on the crown


def forest(tex):
    t = Forest("SM_Nature_Forest", 34)
    t.setup()
    R = t.rng
    low = [-0.4, -0.18, -0.03, 0.08, 0.2, 0.34, 0.55, 0.85, 1.2, 1.55, 1.9]

    # A: broad and round, the trunk opens into five limbs at 3 m
    t.into("SM_Nature_TreeA")
    cen = lambda z: Vector((0.10 * step(z, 1.6, 3.2), 0.05 * math.sin(z) * step(z, 1.2, 2.5), z))
    top = t.trunk(low + [2.3, 2.7, 3.05, 3.25], cen, lambda z: lerp(0.275, 0.21, step(z, 1.5, 3.1)) * (1 - 0.85 * step(z, 2.95, 3.3)), [0.3, 1.45, 2.6, 3.9, 5.2], "bark_brown")[-2]
    crown = Vector((0.1, 0, 4.9))
    pads = [((0.15, 0.1, 7.35), (1.45, 1.4, 0.75))]
    for k in range(5):
        a = 2 * math.pi * (k + R.uniform(-0.15, 0.15)) / 5 + 0.4
        pads.append(((math.cos(a) * 1.95, math.sin(a) * 1.95, 5.35 + R.uniform(-0.3, 0.4)), (1.3, 1.25, 0.72)))
    for k in range(4):
        a = 2 * math.pi * (k + R.uniform(-0.15, 0.15)) / 4 + 1.0
        pads.append(((math.cos(a) * 1.25, math.sin(a) * 1.25, 6.45 + R.uniform(-0.15, 0.25)), (1.2, 1.2, 0.65)))
    mains = []
    for k in range(5):
        c = Vector(pads[1 + k][0])
        mains.append(t.limb(top - UP * 0.35, c - UP * 0.55, Vector((c.x, c.y, 1.9)), 0.135, 0.06))
    mains.append(t.limb(top - UP * 0.3, (0.15, 0.05, 6.5), (0.05, 0.1, 1), 0.15, 0.06))
    for i, (c, s) in enumerate(pads):
        path, r = mains[5] if i == 0 else mains[i - 1] if i < 6 else (mains[5][0][:7], 0.06)
        t.pad(c, s, path[-1], r, crown, (0.40, 0.70))

    # B: tall and slender, one leader with storeys of branches
    t.into("SM_Nature_TreeB")
    cen = lambda z: Vector((0.12 * math.sin(z * 0.55) * step(z, 1.6, 4.0), 0.14 * math.sin(z * 0.8 + 1) * step(z, 1.6, 4.0), z))
    t.trunk(low + [2.5, 3.2, 4.0, 4.9, 5.8, 6.7, 7.5, 8.1], cen, lambda z: lerp(0.272, 0.045, step(z, 1.5, 8.6) ** 0.75), [0.9, 2.2, 3.4, 4.6, 5.9], "bark_grey")
    crown = Vector((0, 0, 5.6))
    storeys = [(3.55, 1.75, 4, 1.02), (4.75, 1.6, 4, 0.98), (5.95, 1.3, 4, 0.9), (7.1, 0.85, 3, 0.8)]
    for h, reach, n, s in storeys:
        for k in range(n):
            a = 2 * math.pi * (k + R.uniform(-0.18, 0.18)) / n + h * 1.7
            c = Vector((math.cos(a) * reach, math.sin(a) * reach, h + 0.75 + R.uniform(-0.2, 0.25)))
            path, r = t.limb(cen(h), c - UP * 0.3, Vector((c.x, c.y, 0.9)), lerp(0.085, 0.05, (h - 3.5) / 3.6), 0.035, grey=True)
            t.pad(c, (s, s * R.uniform(0.85, 1.05), 0.5), path[-1], r, crown, (0.34, 0.62), per=31)
    t.pad((0.05, 0.0, 8.5), (0.75, 0.75, 0.75), cen(8.0), 0.04, crown, (0.28, 0.5), per=38)

    # C: old and crooked, forked low, wide flat crown
    t.into("SM_Nature_TreeC")
    cen = lambda z: Vector((0.16 * step(z, 1.5, 2.6), -0.08 * step(z, 1.5, 2.6), z))
    top = t.trunk(low + [2.15, 2.4, 2.6], cen, lambda z: lerp(0.28, 0.24, step(z, 1.6, 2.4)) * (1 - 0.85 * step(z, 2.3, 2.65)), [0.0, 1.1, 2.5, 3.6, 4.9], "bark_brown")[-2]
    crown = Vector((0.2, 0, 4.0))
    forks = [t.limb(top - UP * 0.35, (1.35, -0.45, 3.9), (0.9, -0.3, 0.8), 0.18, 0.10, 0.02), t.limb(top - UP * 0.35, (-0.9, 0.75, 4.05), (-0.7, 0.5, 0.9), 0.165, 0.095, 0.022),
             t.limb(top - UP * 0.35, (0.1, -1.0, 4.3), (0.0, -0.4, 1.0), 0.14, 0.08, 0.02)]
    for i, (c, s, f) in enumerate((((2.5, -0.3, 4.75), (1.35, 1.2, 0.55), 0), ((1.35, 0.9, 5.15), (1.3, 1.2, 0.6), 0), ((1.5, -1.5, 5.0), (1.2, 1.1, 0.55), 0), ((-1.9, 1.35, 4.8), (1.3, 1.2, 0.55), 1),
                                   ((-0.7, 0.6, 5.65), (1.4, 1.3, 0.62), 1), ((-2.1, -0.4, 4.6), (1.1, 1.05, 0.5), 1), ((-0.7, -1.7, 5.05), (1.25, 1.15, 0.55), 2), ((0.5, -0.5, 6.0), (1.35, 1.3, 0.6), 2))):
        path, r = forks[f]
        p2, r2 = t.limb(path[-1] if i % 2 else path[-2], Vector(c) - UP * s[2] * 0.8, (path[-1] - path[-3]).normalized() + UP * 0.3, r * 0.75, 0.045)
        t.pad(c, s, p2[-1], r2, crown, (0.30, 0.60))
    shots = {"SM_Nature_Tree" + k: [("", (0, 0, 4.2), 5.0, (0.5, -1.6, 0.12)), ("_base", (0, 0, 0.8), 0.95, (0.7, -1.3, 0.3)), ("_crown", (0.4, 0, z), 1.9, (0.4, -1.4, -0.5))]
             for k, z in (("A", 5.2), ("B", 5.2), ("C", 4.8))}
    t.bake(tex, shots)


# -- stump and log --------------------------------------------------------------------------------------------------------
class Cut(Sheet):
    def solid(self, name):
        """what one bumps into: a plain round block (UCX names make it the collision)"""
        st = name.endswith("Stump")
        r, z0, z1 = (0.30, -0.1, 0.53) if st else (0.16, -0.575, 0.575)
        c = [(math.cos(a) * r, math.sin(a) * r, z) for z in (z0, z1) for a in [2 * math.pi * k / 12 for k in range(12)]]
        if not st:
            c = [(z, x, y) for x, y, z in c]                                       # a turn, so the faces still look out
        me = bpy.data.meshes.new("u")
        me.from_pydata(c, [], [tuple(range(12))[::-1], tuple(range(12, 24))] + [(k, (k + 1) % 12, 12 + (k + 1) % 12, 12 + k) for k in range(12)])
        ob = bpy.data.objects.new("UCX_%s_00" % name, me)
        bpy.context.scene.collection.objects.link(ob)
        return [ob]

    def face(self, place, radius, sides, dome):
        """an end face with rings; place(x, y, height) -> point"""
        rows = [0.0, 0.22, 0.45, 0.66, 0.84, 1.0]
        co, pc = [place(0, 0, dome(0, 0))], [(0.0, 0.0, 0.0)]
        for q in rows[1:]:
            for k in range(sides):
                a = 2 * math.pi * k / sides
                x, y = math.cos(a) * radius(a) * q, math.sin(a) * radius(a) * q
                co.append(place(x, y, dome(x, y)))
                pc.append((x, y, 0.0))
        f = [(0, 1 + k, 1 + (k + 1) % sides) for k in range(sides)]
        for j in range(len(rows) - 2):
            for k in range(sides):
                a, b = 1 + j * sides + k, 1 + j * sides + (k + 1) % sides
                f.append((a, a + sides, b + sides, b))
        self.part(co, f, "cut", pc, 0.0, 1.6)


def stump(tex):
    t = Cut("SM_Nature_Stump", 7)
    mat_bark("bark_brown", "#4E4034", "#8A7763")
    mat_bark("bark_dry", "#57483A", "#94806A", moss=False)
    mat_cut("cut")
    R = t.rng
    t.into("SM_Nature_Stump")
    S = 26
    lobes = [0.2, 1.35, 2.5, 3.7, 4.95]
    ph = [R.uniform(0, 6.28) for _ in range(4)]

    def shape(a, z):
        k = max(math.exp(-(math.atan2(math.sin(a - b), math.cos(a - b)) / 0.30) ** 2) for b in lobes)
        return 0.287 + 0.008 * math.sin(3 * a + ph[0]) + 0.006 * math.sin(7 * a + ph[1]) + (0.22 * step(z, 0.34, -0.1) + 0.015) * k
    zs = [-0.25, -0.1, 0.0, 0.07, 0.16, 0.27, 0.39, 0.485, 0.505]
    dome = lambda x, y: 0.505 + 0.012 * math.sin(6 * x + ph[2]) + 0.021 * x + 0.014 * step(y, -0.10, -0.2)      # two axe cuts met here
    co, pc = [], []
    for i, z in enumerate(zs):
        for k in range(S):
            a = 2 * math.pi * k / S
            r = shape(a, z) + (0.006 if i == len(zs) - 2 else 0.0)
            x, y = math.cos(a) * r, math.sin(a) * r
            co.append(Vector((x, y, z if i < len(zs) - 1 else dome(x, y) + 0.004 * math.sin(9 * a + ph[3]))))
            pc.append((x, y, z))
    f = [(i * S + k, i * S + (k + 1) % S, (i + 1) * S + (k + 1) % S, (i + 1) * S + k) for i in range(len(zs) - 1) for k in range(S)]
    t.part(co, f, "bark_brown", pc, 0.5, 1.2)
    t.face(lambda x, y, h: Vector((x, y, h)), lambda a: shape(a, 0.5) - 0.002, S, dome)
    for i in range(15):                                                            # the hinge that tore: splinters in a row
        x, y = R.uniform(-0.22, 0.22), -0.13 + R.uniform(-0.018, 0.018)
        h, w = R.uniform(0.018, 0.062), R.uniform(0.008, 0.02)
        b = Vector((x, y, dome(x, y) - 0.01))
        lean = Vector((R.uniform(-0.2, 0.2), R.uniform(-0.35, 0.1), 1)).normalized()
        c = [b + Vector((-w, 0, 0)), b + Vector((0, -w * 0.5, 0)), b + Vector((w, 0, 0)), b + Vector((0, w * 0.5, 0)), b + lean * h]
        t.part(c, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], "cut", [(0.1 + v.x, v.y, v.z) for v in c], 1.0, 1.0)
    for b in lobes:
        s, d = R.uniform(-0.25, 0.25), Vector((math.cos(b), math.sin(b), 0))
        e = Vector((math.cos(b + s), math.sin(b + s), 0))
        path = [d * 0.32 + UP * 0.07, d * 0.44 + UP * 0.0, d * 0.5 + e * 0.1 - UP * 0.04, e * 0.75 - UP * 0.10, e * 0.9 - UP * 0.22]
        c, f, p = tube(path, [0.10, 0.085, 0.065, 0.045, 0.02], 7)
        t.part(c, f, "bark_brown", p, 0.5, 0.7)

    t.into("SM_Nature_Log")
    S = 18
    ph = [R.uniform(0, 6.28) for _ in range(4)]
    rr = lambda a, x: 0.152 + 0.006 * math.sin(2 * a + ph[0] + x) + 0.004 * math.sin(5 * a + ph[1]) + 0.006 * math.sin(3.1 * x + ph[2])
    sway = lambda x: 0.012 * math.sin(2.2 * x)
    xs = [-0.575, -0.565, -0.35, -0.12, 0.12, 0.35, 0.565, 0.575]
    co, pc = [], []
    for i, x in enumerate(xs):
        for k in range(S):
            a = 2 * math.pi * k / S
            r = rr(a, x) - (0.010 if i in (0, len(xs) - 1) else 0.0)
            co.append(Vector((x, math.cos(a) * r, math.sin(a) * r + sway(x))))
            pc.append((math.cos(a) * r, math.sin(a) * r, x))
    f = [(i * S + k, i * S + (k + 1) % S, (i + 1) * S + (k + 1) % S, (i + 1) * S + k) for i in range(len(xs) - 1) for k in range(S)]
    t.part(co, f, "bark_dry", pc, 0.5, 1.2)
    for sg in (-1, 1):                                                             # the end at -x is mirrored, so that it looks out too
        t.face(lambda x, y, h, sg=sg: Vector((sg * (0.575 + h), x * sg, y + sway(sg * 0.575))), lambda a, sg=sg: rr(a if sg > 0 else math.pi - a, sg * 0.575) - 0.010, S,
               lambda x, y: 0.004 * math.sin(9 * x + y * 5) * (1 - min(1.0, math.hypot(x, y) / 0.14)))
    for x, a, l in ((0.18, 1.1, 0.085), (-0.27, 2.6, 0.06), (0.33, 4.4, 0.05)):      # stubs of branches
        d = Vector((0.35, math.cos(a), math.sin(a))).normalized()
        b = Vector((x, math.cos(a) * 0.13, math.sin(a) * 0.13))
        c, f, p = tube([b, b + d * l * 0.6, b + d * l], [0.036, 0.028, 0.026], 9)
        t.part(c, f, "bark_dry", p, 0.5, 1.0)
        t.part([Vector(q) for q in c[-9:]], [tuple(range(9))], "cut", [(0.03 * math.cos(k * 0.7), 0.03 * math.sin(k * 0.7), 0) for k in range(9)], 0.0, 1.0)
    t.bake(tex, {"SM_Nature_Stump": [("", (0, 0, 0.25), 0.62, (0.8, -1.3, 0.8)), ("_top", (0, 0, 0.45), 0.36, (0.3, -0.7, 1.4))],
                 "SM_Nature_Log": [("", (0, 0, 0), 0.62, (0.9, -1.2, 0.6)), ("_end", (-0.5, 0, 0), 0.3, (-1.2, -0.5, 0.4))]})


# -- ground plants ---------------------------------------------------------------------------------------------------------
def ground(tex):
    t = Sheet("SM_Nature_Ground", 5)
    dorm.mat_leaf("leaf", [(0.0, "#A3B458"), (0.25, "#7A9444"), (0.5, "#587837"), (0.7, "#44612F"), (0.85, "#A8964E"), (1.0, "#8B6A3E")], True)
    dorm.mat_leaf("blade", [(0.0, "#A9B563"), (0.3, "#84994A"), (0.55, "#62803B"), (0.7, "#B3A663"), (0.85, "#C9B67C"), (1.0, "#A58A57")], False)
    dorm.mat_leaf("dead", [(0.0, "#C09A55"), (0.3, "#A9713A"), (0.5, "#8A5430"), (0.7, "#6E4A2E"), (1.0, "#4A3524")], True)
    mat_petal("petal", [(0.0, "#F1EEE2"), (0.24, "#EDE6CF"), (0.26, "#E3B83C"), (0.49, "#D9A22C"), (0.51, "#8F6FB5"), (0.74, "#7457A0"), (0.76, "#D0604A"), (1.0, "#B94A3C")])
    mat_bark("bark_brown", "#4E4034", "#8A7763", moss=False)
    R = t.rng
    leaves = t.blades("leaf", LEAF, [i / 11 for i in range(12)], 0.14, 0.06, 2.0)
    blades = t.blades("blade", BLADE, [i / 13 for i in range(14)], 0.5, 0.012, 1.6)
    dead = t.blades("dead", LEAF, [i / 15 for i in range(16)], 0.15, 0.085, 1.8)
    petals = {c: t.blades("petal", PETAL, [c + 0.02, c + 0.08, c + 0.14, c + 0.2], 0.03, 0.016, 5.0) for c in (0.0, 0.26, 0.52, 0.78)}
    c, f, p = tube([Vector((0, 0.1 * k, 0)) for k in range(4)], [0.0035, 0.003, 0.0026, 0.002], 3)
    stalk = t.template(c, f, "blade", [(s * 2, math.copysign(0.6, x), 4.0) for x, y, s in p], 0.4, density=1.0)
    ring = [Vector((math.cos(k * 1.2566), math.sin(k * 1.2566), 0)) for k in range(5)]
    eye = t.template([Vector((0, 0, 0.006))] + [q * 0.011 for q in ring], [(0, 1 + k, 1 + (k + 1) % 5) for k in range(5)], "petal", [(0.8, 0.0, 1.0)] * 6, 0.30, density=4.0)
    c, f, p = tube([Vector((0, 0.16 * k, 0)) for k in range(5)], [0.013, 0.012, 0.010, 0.008, 0.005], 5)
    stick = [t.template(c, f, "bark_brown", [(x, y, s + i) for x, y, s in p], 0.5, density=0.8) for i in range(3)]

    def blade(lib, p, az, tilt, length, width, age, shape, sag):
        out = Vector((math.cos(az), math.sin(az), 0))
        d = (out * math.sin(tilt) + UP * math.cos(tilt)).normalized()
        co = strip(Vector(p), d, UP.cross(out).normalized(), length, width, shape, lambda d, x: (d - UP * sag * x).normalized(), UP)
        t.put(t.near(lib, min(1, max(0, age))), co, [(UP + d * 0.3 + out * 0.35).normalized()] * len(co))

    def flower(p, h, colour, size, n, droop):
        top = Vector(p) + Vector((R.uniform(-0.05, 0.05), R.uniform(-0.05, 0.05), h))
        mid = Vector(p).lerp(top, 0.6) + Vector((R.uniform(-0.015, 0.015), R.uniform(-0.015, 0.015), 0))
        t.put(stalk, tube([Vector(p), Vector(p).lerp(mid, 0.5), mid, top], [0.0035, 0.003, 0.0026, 0.002], 3)[0])
        ax = (UP + Vector((R.uniform(-0.45, 0.45), R.uniform(-0.45, 0.45), 0))).normalized()
        s0 = ax.orthogonal().normalized()
        for k in range(n):
            out = Matrix.Rotation(2 * math.pi * (k + R.uniform(-0.1, 0.1)) / n, 3, ax) @ s0
            co = strip(top + out * 0.006, (out + ax * droop).normalized(), ax.cross(out), size * R.uniform(0.9, 1.1), size * 0.62, PETAL, lambda d, x: (d - ax * 0.25).normalized(), ax)
            t.put(t.near(petals[colour], colour + R.uniform(0.02, 0.2)), co, [(ax + UP * 0.6).normalized()] * len(co))
        q = UP.rotation_difference(ax).to_matrix()
        t.put(eye, [top + q @ v for v in [Vector((0, 0, 0.006))] + [r * 0.011 for r in ring]], [ax] * 6)

    for name, colours, hs, n in (("SM_Nature_FlowersA", (0.0, 0.26), (0.16, 0.34), 9), ("SM_Nature_FlowersB", (0.52, 0.78), (0.2, 0.42), 5)):
        t.into(name)
        for i in range(13):
            a, r = i * GOLD, 0.30 * math.sqrt((i + 0.5) / 13)
            p = (math.cos(a) * r, math.sin(a) * r, -0.01)
            flower(p, R.uniform(*hs), colours[0] if i % 5 else colours[1], R.uniform(0.028, 0.040), n, 0.25 if n > 6 else 0.7)
            for k in range(3):
                blade(leaves, p, R.uniform(0, 6.28), R.uniform(0.6, 1.2), R.uniform(0.08, 0.16), R.uniform(0.025, 0.045), R.uniform(0.2, 0.7), LEAF, 0.3)
        for i in range(26):
            a, r = R.uniform(0, 6.28), R.uniform(0.02, 0.34)
            blade(blades, (math.cos(a) * r, math.sin(a) * r, -0.01), R.uniform(0, 6.28), R.uniform(0.1, 0.6), R.uniform(0.16, 0.34), 0.011, R.uniform(0.2, 0.75), BLADE, 0.8)
    t.into("SM_Nature_MeadowGrass")
    for i in range(96):
        a, r = R.uniform(0, 6.28), 0.26 * math.sqrt(R.random())
        tall = R.random() < 0.3
        blade(blades, (math.cos(a) * r, math.sin(a) * r, -0.02), a + R.uniform(-0.9, 0.9), R.uniform(0.08, 0.5), R.uniform(0.5, 0.78) if tall else R.uniform(0.28, 0.5), R.uniform(0.010, 0.016),
              R.uniform(0.62, 0.95) if tall else R.uniform(0.1, 0.6), BLADE, 0.5 if tall else 0.9)
    t.into("SM_Nature_Weed")                                                       # broad low leaves beside paths
    for j in range(3):
        c = Vector((math.cos(j * 2.2) * 0.17, math.sin(j * 2.2) * 0.17, 0))
        for i in range(11):
            blade(leaves, c, i * GOLD + j, lerp(0.35, 1.35, i / 10), R.uniform(0.15, 0.26), R.uniform(0.07, 0.11), lerp(0.2, 0.75, i / 10) + R.uniform(-0.1, 0.1), LEAF, 0.35)
    t.into("SM_Nature_LeafLitter")
    for i in range(95):
        a, r = R.uniform(0, 6.28), 0.85 * R.random() ** 0.6
        b, l = R.uniform(0, 6.28), R.uniform(0.09, 0.17)
        d = Vector((math.cos(b), math.sin(b), R.uniform(-0.12, 0.22))).normalized()
        w = (Vector((-math.sin(b), math.cos(b), 0)) + UP * R.uniform(-0.3, 0.3)).normalized()
        co = strip(Vector((math.cos(a) * r, math.sin(a) * r, R.uniform(0.008, 0.028))), d, w, l, l * R.uniform(0.5, 0.65), LEAF, lambda d, x: (d + UP * R.uniform(-0.25, 0.2)).normalized(), UP)
        t.put(t.near(dead, R.random() ** 1.3), co, [UP] * len(co))
    t.into("SM_Nature_Twigs")
    for i in range(7):
        a, b = R.uniform(0, 6.28), R.uniform(0, 6.28)
        p, d, l = Vector((math.cos(a), math.sin(a), 0)) * R.uniform(0, 0.4), Vector((math.cos(b), math.sin(b), 0)), R.uniform(0.28, 0.62)
        path = [p + d * l * (k / 4 - 0.5) + Vector((R.uniform(-1, 1), R.uniform(-1, 1), 0)) * 0.025 + UP * (0.012 + 0.02 * R.random()) for k in range(5)]
        t.put(R.choice(stick), tube(path, [s * R.uniform(0.8, 1.2) for s in (0.013, 0.012, 0.010, 0.008, 0.005)], 5)[0])
    for i in range(14):
        a, b, r = R.uniform(0, 6.28), R.uniform(0, 6.28), R.uniform(0, 0.5)
        co = strip(Vector((math.cos(a) * r, math.sin(a) * r, 0.012)), Vector((math.cos(b), math.sin(b), 0.08)), Vector((-math.sin(b), math.cos(b), 0.1)), 0.13, 0.075, LEAF, lambda d, x: d, UP)
        t.put(t.near(dead, R.random()), co, [UP] * len(co))
    cam = (0.6, -1.2, 0.55)
    t.bake(tex, {n: [("", (0, 0, 0.12), r, cam)] for n, r in (("SM_Nature_FlowersA", 0.36), ("SM_Nature_FlowersB", 0.36), ("SM_Nature_MeadowGrass", 0.45), ("SM_Nature_Weed", 0.36),
                                                               ("SM_Nature_LeafLitter", 0.7), ("SM_Nature_Twigs", 0.45))})


# -- far versions ------------------------------------------------------------------------------------------------------------
def far(names):
    """build_dorm_far_lods_g30.py does the work; it runs as a script, so it is read and pointed at this folder."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_dorm_far_lods_g30.py"), encoding="utf-8").read().rstrip()
    assert src.endswith("main()")
    src = src[:-len("main()")].replace("SM_Dorm_", "SM_Nature_").replace("T_Dorm_", "T_Nature_")
    m = {"__file__": os.path.abspath(__file__), "__name__": "far"}
    exec(compile(src, "far_lods", "exec"), m)
    m["SRC"], m["LODDIR"] = kit.OUT, LODS
    os.makedirs(LODS, exist_ok=True)
    tree, low = dict(ribmax=130, leafmax=6, clamp=True, lcap=1.35), dict(ribmax=20, leafmax=6, lcap=1.4)
    load, skip = m["import_fbx"], [0]

    def import_fbx(path):
        """twigs (12 triangles) and later the small branches (40) are hidden by the leaves from afar"""
        ob = load(path)
        me = ob.data
        gone = {i for f in m["islands"](me) if 6 < m["tri_count"](me, f) <= skip[0] for i in f}
        if gone:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.index in gone], context="FACES")
            bm.to_mesh(me)
            bm.free()
        return ob
    m["import_fbx"] = import_fbx
    # level: (triangles, per leaf, stem share, leaf growth, widest)
    trees = {1: (9000, 3, 0.16, 1.0, 1.9), 2: (3900, 2, 0.16, 1.0, 2.8), 3: (1650, 2, 0.16, 1.03, 4.2), 4: (620, 1, 0.16, 1.25, 6.5)}
    tree.update(tubes1=((300, (9, 14)), (100, (8, 4)), (30, (5, 2))), tubes2=((300, (7, 8)), (100, (5, 4)), (30, (3, 2))),
                tubes3=((300, (5, 5)), (100, (4, 3)), (30, (3, 1))), tubes4=((300, (4, 3)), (100, (3, 2))))
    cfg = {"TreeA": (tree, trees), "TreeB": (tree, trees), "TreeC": (tree, trees),
           "FlowersA": (low, {1: (320, 2, 0.1, 1.0, 2.0), 2: (90, 1, 0.1, 1.1, 3.0)}), "FlowersB": (low, {1: (260, 2, 0.1, 1.0, 2.0), 2: (80, 1, 0.1, 1.1, 3.0)}),
           "MeadowGrass": (low, {1: (170, 2, 0.0, 1.0, 2.0), 2: (48, 1, 0.0, 1.0, 3.0)}), "Weed": (low, {1: (70, 2, 0.0, 1.0, 1.8), 2: (26, 1, 0.0, 1.0, 2.5)}),
           "LeafLitter": (low, {1: (120, 2, 0.0, 0.95, 1.8), 2: (40, 1, 0.0, 0.95, 2.5)})}
    for n, (common, levels) in cfg.items():
        if names and n not in names:
            continue
        c = dict(common)
        for k, (tris, per, share, mul, cap) in levels.items():
            rib = {1: "strip4", 2: "strip3"}.get(k, "tri1") if common is tree else "tri1"
            c.update({"t%d" % k: tris, "lt%d" % k: per, "sf%d" % k: share, "mul%d" % k: mul, "swcap%d" % k: cap, "rib%d" % k: rib})
        m["CFG"][n] = c
        for k in levels:
            skip[0] = 0 if common is low else {1: 12, 2: 12}.get(k, 40)
            m["build_lod"](n, k)


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    size = next((int(x[4:]) for x in args if x.startswith("tex=")), 0)
    todo = [x for x in args if x in ("forest", "stump", "ground", "lods")] or ["forest", "stump", "ground", "lods"]
    for key in todo:
        if key == "lods":
            far([x for x in args if x not in todo and "=" not in x])
        else:
            {"forest": forest, "stump": stump, "ground": ground}[key](size or {"forest": 2048, "stump": 1024, "ground": 1024}[key])
